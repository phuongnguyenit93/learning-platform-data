# Separating Preview and Incubator Configuration from Default Release Configuration

A Java 25 project may simultaneously use stable APIs, preview features, and incubator modules. These three groups have different lifecycles and activation mechanisms. Putting all flags into the default build configuration risks making the release artifact accidentally depend on unstable APIs or experimental modules; enabling flags only at compile time while forgetting runtime prevents the application or tests from starting.

This lesson belongs to the **Build and Deployment** chapter of the **JAVA_VERSION_JAVA25** module. The goal is to establish a default release configuration that uses only stable Java SE APIs, while providing separate opt-in configurations for preview and incubator features when the development team intentionally experiments. Compile, test, packaging, and runtime configurations must remain consistent; experimental artifacts must be clearly identified before deployment.

> **Scope:** examples use JDK 25. Preview features must be compiled and run with JDK 25. Incubator modules are enabled separately via the module system. When moving to another JDK, check the target release's JEPs and APIs, then recompile source using the target toolchain.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish stable APIs, preview features, incubator modules, and experimental features.
2. Identify the preview features and incubator modules present in JDK 25.
3. Keep the default release configuration free of preview flags and incubator modules.
4. Enable preview properly at both compiler and runtime.
5. Enable incubator modules properly at compile time and runtime.
6. Combine preview and incubator without mixing up the meaning of the two flags.
7. Organize Maven profiles and Gradle properties for opt-in configurations.
8. Separate source sets, output directories, artifacts, and container images by purpose.
9. Package custom runtimes with jlink/jpackage when needed.
10. Design CI to test default configuration and experimental configurations separately.
11. Detect preview class files accidentally included in a release artifact.
12. Plan migration away from preview/incubator when APIs change or become stable.

## 2. Four feature categories to distinguish

Not every new feature in the JDK is enabled with the same flag.

| Category | Meaning | How to use | Stability level |
|---|---|---|---|
| **Stable API/feature** | Standardized and integrated into the Java SE platform | Use normal APIs; no preview flag needed | Permanent in the release |
| **Preview feature** | Designed and implemented, but subject to change or removal | **--enable-preview** at compile and runtime | Tied to a single JDK release |
| **Incubator module** | API/module included for experimentation, feedback gathering, and subject to change or removal | Explicitly add the module, e.g., **--add-modules** | Not a stable API |
| **Experimental feature** | Experimental feature at the implementation/JVM level, with its own activation mechanism per feature documentation | Use the specific options described by the JEP/JDK | Not synonymous with preview or incubator |

### 2.1. Preview is not synonymous with incubator

A preview feature can be a language feature or preview API belonging to Java SE. In JDK 25, examples include Structured Concurrency and PEM Encodings of Cryptographic Objects.

An incubator module is a separate module in the module graph. JDK 25 includes **jdk.incubator.vector**. Adding this module to the module graph does not turn it into a preview API, and **--enable-preview** does not automatically add this module to the application.

### 2.2. Experimental is a separate category

JDK 25 also includes JEP 509 — JFR CPU-Time Profiling (Experimental). Do not classify this JEP as a preview feature or an incubator module. If an application needs an experimental feature, read that JEP's specific activation options and record them in the runtime inventory; do not assume **--enable-preview** or **--add-modules** is required.

## 3. List of preview features in JDK 25

JDK 25 has four main preview features:

| JEP | Name | Preview type | Build notes |
|---|---|---|---|
| **JEP 470** | PEM Encodings of Cryptographic Objects | Preview API | **PEMEncoder**, **PEMDecoder**, **PEMRecord**, **DEREncodable**, and certain key encoding methods require preview |
| **JEP 502** | Stable Values | Preview API | JDK 25's **StableValue** API is preview; when targeting newer JDKs, check replacement APIs |
| **JEP 505** | Structured Concurrency (Fifth Preview) | Preview API | **StructuredTaskScope** and related types require preview |
| **JEP 507** | Primitive Types in Patterns, instanceof, and switch (Third Preview) | Language preview | Pattern matching syntax for primitives requires preview |

The features above are a snapshot of JDK 25. A preview feature may be re-previewed with changes, become permanent, or be removed in a subsequent release. Do not carry JDK 25 preview class files to another JDK expecting them to run.

### 3.1. Checking preview APIs from the JDK

JDK 25 provides a Preview API List in the Java SE API documentation. This page lists types and methods marked as preview, such as:

- **java.lang.StableValue**.
- **java.security.DEREncodable**, **PEMEncoder**, **PEMDecoder**, **PEMRecord**.
- **java.util.concurrent.StructuredTaskScope** and nested types.
- Certain preview methods in **javax.crypto.EncryptedPrivateKeyInfo**.

When reviewing source code, check both imports and preview method calls. Not every preview feature appears as an easily recognizable class name; JEP 507 is a language change.

### 3.2. Do not enable preview for finalized features

JDK 25 also has many features that became permanent. For example:

| JEP | Feature | Needs preview flag? |
|---|---|---|
| JEP 506 | Scoped Values | No |
| JEP 510 | Key Derivation Function API | No |
| JEP 511 | Module Import Declarations | No |
| JEP 512 | Compact Source Files and Instance Main Methods | No |
| JEP 513 | Flexible Constructor Bodies | No |
| JEP 514/515 | Ahead-of-Time Command-Line Ergonomics / Method Profiling | Not a preview API |

If source only uses these finalized features, the default release configuration still compiles with **--release 25** without needing **--enable-preview**.

## 4. Incubator module in JDK 25

JDK 25 provides **Vector API (Tenth Incubator)** via JEP 508 in module:

```text
jdk.incubator.vector
```

The Vector API expresses computations over data lanes so the runtime can compile them into hardware-appropriate SIMD instructions, such as AVX on x64 or NEON on AArch64.

Key points to understand:

- This is an incubator module, not a preview feature.
- The module is named **jdk.incubator.vector**.
- The API may change or be removed in a future release.
- Performance depends on CPU, vector species, JIT compiler, and workload.
- A scalar fallback exists when the runtime cannot compile operations into vector instructions.
- Benchmark on deployment hardware; do not assume Vector API is always faster than scalar code.

JDK 25 documentation states clearly that this module is an incubating feature and may be removed in a future release. Therefore, isolate Vector API dependencies and maintain an appropriate fallback execution path.

## 5. Default release configuration principles

The default configuration should reflect the artifact the team intends to release regularly.

**Default release profile:**

- Compile with **--release 25**.
- Do not pass **--enable-preview**.
- Do not add **jdk.incubator.vector** to the module graph if the application does not use that module.
- Do not use sources or dependencies relying on preview/incubator.
- Tests and runtime execute under normal configuration.
- Artifacts are packaged into the release configuration's own output directory.

This configuration can still use all finalized Java 25 features.

### 5.1. Why separate output directories?

If a preview build writes class files into the same directory as the release build, old files may remain after switching profiles. The resulting artifact might then contain preview classes even though the current build command does not enable preview.

Use separate output directories, for example:

```text
build/
  release/
    classes/
    test-classes/
    app.jar
  preview-jdk25/
    classes/
    test-classes/
    app-preview.jar
  vector-jdk25/
    classes/
    test-classes/
    app-vector.jar
```

With Maven, you can use separate modules or profiles/source layouts and always run clean when switching build modes. With Gradle, use separate source sets/tasks/outputs when a project produces multiple artifacts. Never reuse one mode's output for another mode.

### 5.2. Naming artifacts to reflect stability level

Example:

| Artifact | Contents | Usage |
|---|---|---|
| **orders-service.jar** | Stable APIs only | Default release artifact |
| **orders-service-preview25.jar** | Uses JDK 25 preview features | Only for testing on JDK 25 with preview enabled |
| **orders-service-vector25.jar** | Depends on Vector API incubator | Only runs on runtimes containing the Vector module |
| **orders-service-preview-vector25.jar** | Uses both preview and incubator | Only for explicitly configured testing/benchmarking |

Names are illustrative conventions only. What matters is that the registry, image tag, and deployment manifest accurately express which features an artifact depends on.

## 6. Default configuration with javac and java

For source using only stable APIs:

```bash
javac --release 25 \
      -d build/release/classes \
      src/main/java/example/Main.java

java -cp build/release/classes example.Main
```

Do not add **--enable-preview** or **--add-modules jdk.incubator.vector** if source does not need them.

**--release 25** sets language, Java SE API, and bytecode target to Java 25. It neither enables preview nor automatically adds incubator modules.

## 7. Separate preview configuration for JDK 25

To compile source using a JDK 25 preview feature, you must use the JDK 25 compiler and enable preview:

```bash
javac --enable-preview --release 25 -Xlint:preview \
      -d build/preview-jdk25/classes \
      src/preview25/java/example/PreviewMain.java
```

Run with the JDK 25 runtime using the same preview mode:

```bash
java --enable-preview \
     -cp build/preview-jdk25/classes \
     example.PreviewMain
```

### 7.1. Meaning of each option

| Option | Role |
|---|---|
| **--enable-preview** | Enables preview feature support for the JDK release in use |
| **--release 25** | Restricts source/API/bytecode to Java SE 25 |
| **-Xlint:preview** | Shows detailed warnings about preview usage |
| **-d** | Places class files into a separate output directory |

Preview must be enabled at both compiler and runtime. If enabled only at compile time, the JVM will reject preview-dependent class files at execution.

### 7.2. Preview is tied to the release

Use the JDK 25 compiler to compile JDK 25 preview features. Do not use JDK 26 or newer compilers with **--enable-preview --release 25** to reproduce JDK 25 previews. **--enable-preview** only enables preview features of the release supported by the current compiler.

Preview-dependent class files have minor version **65535**. Per the JVM Specification, such class files are bound to the release that defined that preview and cannot be loaded by another release, even if the newer runtime also has preview enabled.

### 7.3. Do not enable preview globally

Avoid placing **--enable-preview** in global environment variables such as **JDK_JAVA_OPTIONS** for every process on a host or container. Doing so forces unrelated tests, administrative tools, and applications to receive preview settings.

Pass the flag through specific tasks/profiles so it can be audited and disabled easily.

## 8. Separate incubator module configuration

For applications using the Vector API on the classpath or unnamed module, add the module during compilation:

```bash
javac --release 25 \
      --add-modules jdk.incubator.vector \
      -d build/vector-jdk25/classes \
      src/vector25/java/example/VectorMain.java
```

When running, also add the module:

```bash
java --add-modules jdk.incubator.vector \
     -cp build/vector-jdk25/classes \
     example.VectorMain
```

**--add-modules** instructs the module system to include the specified module in the module graph. The compiler may need this option when source is not inside a named module yet references APIs of the additional module.

### 8.1. With modular applications

If the application has a module descriptor, declare the dependency directly:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

When compiling a named module, the module descriptor expresses the dependency. At runtime, the module system resolves the module via the requires relationship. If source lives on the classpath/unnamed module, use **--add-modules jdk.incubator.vector** as in the prior example.

Do not add requires for the Vector API to the default module if the release code does not use the Vector API.

### 8.2. Incubator warnings

The compiler/runtime may emit warnings about using an incubator module. Keep these warnings in build and test logs so reviewers recognize that the artifact carries an experimental dependency.

Do not globally suppress warnings just to keep logs cleaner. If suppression is necessary, limit its exact scope and still record the module in the inventory.

## 9. Combining preview and incubator when genuinely needed

An application might use both a preview API and the Vector API. In that case, enable both separate mechanisms:

```bash
javac --enable-preview --release 25 \
      --add-modules jdk.incubator.vector \
      -Xlint:preview \
      -d build/preview-vector-jdk25/classes \
      src/preview-vector25/java/example/Main.java
```

Runtime:

```bash
java --enable-preview \
     --add-modules jdk.incubator.vector \
     -cp build/preview-vector-jdk25/classes \
     example.Main
```

The two flags serve different purposes:

| Flag | What does it enable? | What does it NOT do? |
|---|---|---|
| **--enable-preview** | JDK 25 preview features | Does not automatically add the Vector module |
| **--add-modules jdk.incubator.vector** | Adds the incubator module to the module graph | Does not enable preview APIs |

Do not use **--enable-preview** in place of **--add-modules**, and do not use **--add-modules** in place of the preview flag.

## 10. Separating profiles in Maven

Maven should have a default configuration using stable APIs and profiles activated only when developers or CI request them.

### 10.1. Default configuration

Base configuration section in pom.xml:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>25</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Do not place **--enable-preview** or **--add-modules jdk.incubator.vector** in the base configuration.

Pin compatible versions of Maven Compiler Plugin, Surefire, and Failsafe in a real project; do not rely on old plugin versions implicitly inherited from the super POM. Also verify that Maven runs on JDK 25 or that the compiler toolchain points to JDK 25.

### 10.2. Preview profile

Add an opt-in profile:

```xml
<profiles>
    <profile>
        <id>preview-jdk25</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <configuration>
                        <release>25</release>
                        <compilerArgs>
                            <arg>--enable-preview</arg>
                            <arg>-Xlint:preview</arg>
                        </compilerArgs>
                    </configuration>
                </plugin>

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <configuration>
                        <argLine>--enable-preview</argLine>
                    </configuration>
                </plugin>

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-failsafe-plugin</artifactId>
                    <configuration>
                        <argLine>--enable-preview</argLine>
                    </configuration>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

Activate intentionally:

```bash
mvn -Ppreview-jdk25 clean verify
```

Both compiler and test JVMs need preview. If using another plugin to launch the application or integration tests, pass **--enable-preview** to the JVM spawned by that plugin.

### 10.3. Vector API incubator profile

Separate profile for the Vector API:

```xml
<profile>
    <id>vector-jdk25</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <configuration>
                    <release>25</release>
                    <compilerArgs>
                        <arg>--add-modules</arg>
                        <arg>jdk.incubator.vector</arg>
                    </compilerArgs>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <argLine>--add-modules=jdk.incubator.vector</argLine>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <configuration>
                    <argLine>--add-modules=jdk.incubator.vector</argLine>
                </configuration>
            </plugin>
        </plugins>
    </build>
</profile>
```

Activate:

```bash
mvn -Pvector-jdk25 clean verify
```

If a build needs both preview and the Vector API, create a combined profile or merge compiler arguments and runtime arguments into one explicit configuration. Do not let one profile's configuration overwrite flags needed by the other. Inspect the effective POM and the actual test JVM command line.

### 10.4. Combined preview + incubator profile

When a use case requires both, declare a dedicated profile:

```xml
<profile>
    <id>preview-vector-jdk25</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <configuration>
                    <release>25</release>
                    <compilerArgs>
                        <arg>--enable-preview</arg>
                        <arg>-Xlint:preview</arg>
                        <arg>--add-modules</arg>
                        <arg>jdk.incubator.vector</arg>
                    </compilerArgs>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <argLine>--enable-preview --add-modules=jdk.incubator.vector</argLine>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <configuration>
                    <argLine>--enable-preview --add-modules=jdk.incubator.vector</argLine>
                </configuration>
            </plugin>
        </plugins>
    </build>
</profile>
```

This is an experimental profile. Do not activate it in the default release pipeline.

## 11. Separating configuration in Gradle

Gradle can toggle each group via project properties. The configuration below uses Kotlin DSL in build.gradle.kts.

### 11.1. Default configuration and opt-in properties

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

val useJdk25Preview =
    providers.gradleProperty("jdk25Preview").isPresent

val useJdk25Vector =
    providers.gradleProperty("jdk25Vector").isPresent

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)

    if (useJdk25Preview) {
        options.compilerArgs.add("--enable-preview")
        options.compilerArgs.add("-Xlint:preview")
    }

    if (useJdk25Vector) {
        options.compilerArgs.addAll(
            listOf("--add-modules", "jdk.incubator.vector")
        )
    }
}

tasks.withType<Test>().configureEach {
    if (useJdk25Preview) {
        jvmArgs("--enable-preview")
    }

    if (useJdk25Vector) {
        jvmArgs("--add-modules=jdk.incubator.vector")
    }
}

tasks.withType<JavaExec>().configureEach {
    if (useJdk25Preview) {
        jvmArgs("--enable-preview")
    }

    if (useJdk25Vector) {
        jvmArgs("--add-modules=jdk.incubator.vector")
    }
}
```

When no property is passed, the build uses the default release configuration: only **--release 25**.

### 11.2. Running each mode

Default release build/test:

```bash
./gradlew clean test
```

Preview build/test:

```bash
./gradlew clean test -Pjdk25Preview
```

Vector API build/test:

```bash
./gradlew clean test -Pjdk25Vector
```

Combined build/test:

```bash
./gradlew clean test -Pjdk25Preview -Pjdk25Vector
```

With Groovy DSL, apply the same principle: read project properties, add compiler args to JavaCompile, and add JVM args to Test and JavaExec. Do not place the two experimental flags into global configuration if not all tasks need them.

### 11.3. Checking tasks created by plugins

Some plugins spawn their own JVMs to run integration tests, applications, benchmarks, or code generators. **Test** and **JavaExec** do not cover every third-party plugin launcher. Inspect the task graph, command lines, and logs to confirm the actual JVM receives the right flags.

## 12. Separating source sets and modules by stability

If a project has multiple categories of code, separate sources so the release configuration does not accidentally compile experimental parts.

An illustrative structure:

```text
src/
  main/
    java/                 # Stable APIs, default artifact
  preview25/
    java/                 # Sources using JDK 25 preview features
  vector25/
    java/                 # Sources using jdk.incubator.vector
  preview-vector25/
    java/                 # Sources needing both
```

This organization helps:

- Reviewers recognize sources depending on preview/incubator.
- CI build each configuration separately.
- Release artifacts avoid compiling experimental sources by mistake.
- Vector API or preview API adapters can be swapped without changing the application's public API.
- Experimental sources can be easily removed once features finalize or the team decides not to proceed.

For large projects, consider separating into distinct Maven/Gradle subprojects. Experimental modules can depend on the stable core module, while the core module must not depend back on preview/incubator modules.

### 12.1. Keeping experimental APIs behind an adapter

For example, numeric processing might have a stable interface:

```java
public interface DistanceCalculator {
    double distance(double[] left, double[] right);
}
```

One implementation using ordinary scalar Java can live in the default artifact. Another implementation using the Vector API lives in the experimental module. The application selects the implementation via wiring/configuration when running benchmarks.

Do not expose FloatVector, VectorSpecies, or StructuredTaskScope types in the public API of the core module if consumers cannot accept experimental dependencies.

## 13. Packaging incubator modules with jlink

For a modular application with module-info.java declaring **requires jdk.incubator.vector**, jlink can create a runtime image containing the required modules.

Example:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:mods" \
  --add-modules com.example.vectorapp \
  --output build/runtime-vector25
```

Because the application module declares **requires jdk.incubator.vector**, the module dependency is resolved in the graph and included in the runtime image.

If the application uses the classpath/unnamed module instead of a module descriptor, explicitly declare the modules to add to jlink's root set:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,jdk.incubator.vector \
  --output build/runtime-vector25
```

The second example only illustrates a minimal module set; real applications also need other JDK modules such as java.logging, java.sql, or java.net.http if used. Determine required modules via dependency analysis and test the runtime image.

Do not include jdk.incubator.vector in the default release runtime image if that artifact does not use the module.

## 14. Packaging applications with jpackage

jpackage can create an application image or installer using a generated runtime image.

Default artifact:

```bash
jpackage \
  --type app-image \
  --name orders-release \
  --input target \
  --main-jar orders.jar \
  --runtime-image build/runtime-release
```

Experimental artifact with preview:

```bash
jpackage \
  --type app-image \
  --name orders-preview25 \
  --input target \
  --main-jar orders-preview25.jar \
  --runtime-image build/runtime-preview25 \
  --java-options "--enable-preview"
```

Artifact using the Vector API:

```bash
jpackage \
  --type app-image \
  --name orders-vector25 \
  --input target \
  --main-jar orders-vector25.jar \
  --runtime-image build/runtime-vector25 \
  --java-options "--add-modules=jdk.incubator.vector"
```

If the application needs both, pass both **--enable-preview** and **--add-modules=jdk.incubator.vector** in the launcher's java options. Test the generated launcher on the exact target OS/architecture; an installer or app image does not make preview/incubator APIs stable.

## 15. Runtime configuration at deployment

Compile success does not guarantee proper runtime configuration. Deployment manifests, service managers, or launchers must preserve the right flags for the corresponding artifact.

### 15.1. Default release

Example running the stable artifact:

```bash
java -Xms512m -Xmx2g -jar orders.jar
```

No preview flags and no extra incubator modules.

### 15.2. Preview artifact

```bash
java --enable-preview \
     -Xms512m -Xmx2g \
     -jar orders-preview25.jar
```

The runtime must be JDK 25. Check the flag in the process command line and startup logs.

### 15.3. Vector artifact

```bash
java --add-modules=jdk.incubator.vector \
     -Xms512m -Xmx2g \
     -jar orders-vector25.jar
```

Ensure the runtime image contains **jdk.incubator.vector**. If running from a custom runtime missing the module, the JVM will be unable to resolve the module dependency.

### 15.4. Preview + Vector artifact

```bash
java --enable-preview \
     --add-modules=jdk.incubator.vector \
     -Xms512m -Xmx2g \
     -jar orders-preview-vector25.jar
```

Do not merge experimental flags into a shared deployment manifest across all services. Each workload should only receive the flags needed by its own artifact.

## 16. Designing a matrix CI pipeline

A pipeline can be split into the following jobs:

| Job | Compiler | Compile args | Runtime args | Artifact |
|---|---|---|---|---|
| **release-default** | JDK 25 | **--release 25** | No preview/incubator | **app.jar** |
| **preview-jdk25** | JDK 25 | **--enable-preview --release 25** | **--enable-preview** | **app-preview25.jar** |
| **vector-jdk25** | JDK 25 | **--release 25 --add-modules jdk.incubator.vector** | **--add-modules jdk.incubator.vector** | **app-vector25.jar** |
| **preview-vector-jdk25** | JDK 25 | Both flag groups | Both flag groups | **app-preview-vector25.jar** |

The **release-default** job must be mandatory before publishing the default artifact. The preview/incubator jobs are opt-in or run in a separate experimental pipeline.

### 16.1. What to check in CI

- Log **java --version** and **javac --version**.
- Log actual compiler args and runtime args.
- Do not share output directories across jobs.
- Run unit tests and integration tests with exact JDK 25.
- Check preview/incubator warnings.
- Verify artifact name, checksum, and metadata.
- Verify deployment launchers/containers receive the right flags.
- Keep experimental artifacts in a separate registry or repository if policy requires.
- Do not publish preview/incubator artifacts under the default stable tag.

### 16.2. Checking preview class files

Preview-dependent class files have minor version **65535**. You can use **javap -verbose** to inspect representative classes in an artifact:

```bash
javap -verbose -classpath target/app.jar com.example.Main
```

Read the **minor version** field. For normal release class files, minor version is not **65535**. If the default artifact contains preview classes, re-check source sets and output directories before publishing.

Do not inspect only the main class. If another class in the dependency graph was compiled with preview, the application may still depend on preview.

### 16.3. Checking incubator dependencies

Use **jdeps** to inspect module dependencies of an artifact:

```bash
jdeps --multi-release 25 --list-deps --recursive target/app-vector25.jar
```

If the default artifact does not intentionally use the Vector API, verify that **jdk.incubator.vector** does not appear in its module/dependency graph.

For classpath applications or artifacts with dynamic dependencies, combine dependency scanning with integration tests and runtime logs.

## 17. Rules when upgrading to another JDK

Preview and incubator features are dependency points that can change across releases.

### 17.1. Preview APIs

When moving from JDK 25 to a new release:

1. Check the preview feature's JEP in the target release.
2. Determine whether the feature became final, was re-previewed, changed APIs, or was removed.
3. Update source code to match the target release's API.
4. Recompile using the target release's compiler.
5. Run tests using the target release's runtime.
6. Remove **--enable-preview** if the feature finalized and source uses no other previews.

Do not carry JDK 25 preview class files to JDK 26 or newer runtimes.

### 17.2. Incubator modules

When moving the Vector API to a new JDK:

- Read the latest Vector API JEP.
- Compare methods, vector species, and module name.
- Update code and benchmarks.
- Check deployed CPU architectures.
- Rebuild custom runtime images.
- Check scalar fallback and performance on real workloads.
- Keep an adapter so implementations can be swapped when the API changes.

Do not assume an incubator module keeps the same signatures or package names across all releases.

### 17.3. Removing experimental configuration when no longer needed

When a preview API has finalized or an incubator module is no longer used:

- Remove unneeded profiles.
- Remove corresponding runtime flags.
- Remove the module from module descriptors and custom runtime images.
- Remove end-of-life experimental source sets and artifacts.
- Add tests confirming the default artifact no longer carries the dependency.
- Update operational documentation and CI.

## 18. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| javac reports preview feature disabled | Missing **--enable-preview** | Add the flag only in the preview profile |
| Compile succeeds but runtime rejects class | Runtime lacks **--enable-preview** | Enable preview for the launching JVM |
| Preview class fails on a newer JDK | Preview class file is tied to the older release | Recompile and update APIs |
| package jdk.incubator.vector does not exist | Compiler did not resolve incubator module | Add **--add-modules jdk.incubator.vector** or declare **requires** |
| Runtime reports vector module not found | Runtime image lacks module or module graph not resolved | Add module to jlink image and runtime graph |
| Only tests fail, compile passes | Surefire/Failsafe/Test JVM lacks runtime args | Configure JVM args on test tasks |
| Runs locally but fails in CI | Compiler/runtime JDKs are not the same release | Pin JDK toolchain and print versions in logs |
| Release artifact contains preview classes | Shared output directory or source set | Separate outputs and run clean builds |
| Stable artifact emits incubator warning | Experimental dependency leaked into graph | Audit sources/dependencies and module descriptors |
| Only one service needs preview yet all enable it | Global JVM flags used | Configure per process/artifact |
| Vector API is no faster than scalar | CPU lacks shape support, workload too small, or JIT did not vectorize | Use preferred species and run real benchmarks |
| Maven preview profile drops vector flags | Plugin configurations merged/overwritten | Use a combined profile and check effective POM |
| Gradle tests pass but JavaExec fails | Runtime task did not receive flags | Configure **JavaExec** and plugin-created tasks separately |
| jpackage app fails on preview at startup | Launcher lacks Java option | Add **--java-options "--enable-preview"** |

## 19. Acceptance matrix

| ID | Scenario | Expected result |
|---|---|---|
| BUILD-FLAG-01 | Default build with **--release 25** | Succeeds without preview/incubator |
| BUILD-FLAG-02 | Inspect release compiler command | No **--enable-preview** |
| BUILD-FLAG-03 | Inspect release runtime command | No unnecessary preview/incubator flags |
| BUILD-FLAG-04 | Compile preview source without flag | Compiler rejects preview usage |
| BUILD-FLAG-05 | Compile preview with JDK 25 and **--enable-preview** | Succeeds |
| BUILD-FLAG-06 | Run preview class without preview enabled | Runtime rejects preview-dependent class |
| BUILD-FLAG-07 | Run preview class with JDK 25 and preview flag | Succeeds |
| BUILD-FLAG-08 | Compile Vector API without resolving module | Compiler does not find module/package |
| BUILD-FLAG-09 | Compile Vector API with **--add-modules** | Succeeds with incubator warning |
| BUILD-FLAG-10 | Run Vector API with module resolved | Runtime finds the module |
| BUILD-FLAG-11 | Modular app declaring **requires jdk.incubator.vector** | Module dependency is resolved |
| BUILD-FLAG-12 | Build with both preview and Vector API | Both flag groups present at compile/runtime |
| BUILD-FLAG-13 | Maven default profile | Neither preview nor incubator enabled |
| BUILD-FLAG-14 | Maven preview profile | Compiler and Surefire/Failsafe all enable preview |
| BUILD-FLAG-15 | Maven vector profile | Compiler and test JVM resolve Vector module |
| BUILD-FLAG-16 | Gradle default task | No experimental flags added |
| BUILD-FLAG-17 | Gradle preview/vector properties | Only corresponding tasks receive flags |
| BUILD-FLAG-18 | jlink runtime image | Contains only required modules |
| BUILD-FLAG-19 | jpackage preview launcher | Launcher has preview runtime option |
| BUILD-FLAG-20 | Inspect class files in release artifact | No preview classes with minor version **65535** |
| BUILD-FLAG-21 | Inspect module dependencies of release artifact | No Vector module unless intentionally used |
| BUILD-FLAG-22 | Switch JDK release | Preview/incubator sources are evaluated and rebuilt |

## 20. Comprehensive hands-on exercises

### Exercise A — Create default release configuration

1. Create a Java 25 program using only stable APIs.
2. Configure Maven or Gradle with **--release 25**.
3. Do not enable preview and do not add incubator modules.
4. Build, test, and package the artifact.
5. Save compiler/runtime command lines as evidence.

**Deliverable:** default release artifact and build log.

### Exercise B — Create preview profile

1. Create a separate source using a JDK 25 preview feature.
2. Build without the preview flag and confirm compilation fails.
3. Enable **--enable-preview** for the compiler.
4. Enable the same flag for test/runtime.
5. Inspect the preview class files and artifact name.

**Deliverable:** separate preview artifact, build profile, and test report.

### Exercise C — Create Vector API profile

1. Create an implementation using **jdk.incubator.vector**.
2. Add **--add-modules jdk.incubator.vector** at compile and run time.
3. If using a named module, declare **requires**.
4. Compare results against a scalar implementation.
5. Benchmark on the target CPU and record JDK/CPU metadata.

**Deliverable:** separate vector artifact, benchmark, and module graph.

### Exercise D — Create combined profile

1. Combine preview source and the Vector API.
2. Pass both flag groups at compile/test/runtime.
3. Confirm default release receives no experimental flags.
4. Use a separate output directory.
5. Package an appropriate runtime image.

**Deliverable:** combined experimental artifact and deployment manifest.

### Exercise E — Verify CI and rollback

1. Create release-default, preview-jdk25, and vector-jdk25 jobs.
2. Run independent tests.
3. Inspect preview class files and module dependencies.
4. Publish artifacts with distinct names/tags.
5. Rehearse rolling back to the default stable artifact.
6. Record the owner and conditions permitting execution of experimental artifacts.

**Deliverable:** CI pipeline, artifact inventory, and rollback procedure.

## 21. Self-assessment questions

1. How do preview features and incubator modules differ?
2. Which preview features are in JDK 25?
3. Which module does the Vector API belong to in JDK 25, and what is its status?
4. Why does **--enable-preview** not automatically resolve **jdk.incubator.vector**?
5. Why does **--add-modules** not make an incubator API stable?
6. Does **--release 25** automatically enable preview?
7. Why do both compiler and runtime need the preview flag?
8. What special minor version do preview class files have?
9. Why are preview class files tied to the release that compiled them?
10. When should a modular application declare **requires jdk.incubator.vector**?
11. Why must output directories be separated between release and preview builds?
12. What configuration do Maven Surefire/Failsafe need when running preview code?
13. Which runtime tasks does Gradle need configured?
14. When is a combined preview and incubator profile needed?
15. Which modules does jlink need to include in the runtime image of an application using the Vector API?
16. Why must experimental artifacts have distinct names and tags?
17. How do you verify a release artifact does not contain preview classes?
18. When a new JDK is released, what needs to be done with preview/incubator sources?

**Completion criteria:** You can establish a default release configuration using only stable APIs, enable preview and incubator via separate profiles, configure compile/test/runtime consistently, package the right modules, and verify that artifacts do not carry unintended experimental dependencies.

## 22. Official references

- [Oracle Java SE 25 — Preview API List](https://docs.oracle.com/en/java/javase/25/docs/api/preview-list.html)
- [Oracle Java SE 25 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html)
- [Java Virtual Machine Specification, Java SE 25 — Preview Features and Class Files](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html)
- [OpenJDK JEP 12 — Preview Features](https://openjdk.org/jeps/12)
- [OpenJDK JEP 470 — PEM Encodings of Cryptographic Objects (Preview)](https://openjdk.org/jeps/470)
- [OpenJDK JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502)
- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505)
- [OpenJDK JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507)
- [OpenJDK JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508)
- [Oracle Java SE 25 — jdk.incubator.vector Module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html)
- [Oracle Java SE 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [Oracle Java SE 25 — java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle Java SE 25 — jlink Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html)
- [Oracle Java SE 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html)
- [Oracle JDK 25 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)

**Key takeaway:** The default release configuration should not enable preview or add incubator modules. On JDK 25, preview requires **--enable-preview** at both compile and runtime; the Vector API requires resolving **jdk.incubator.vector** via the module system. Separating profiles, source sets, output directories, artifacts, and deployment options allows teams to experiment intentionally without altering the stable release configuration.
