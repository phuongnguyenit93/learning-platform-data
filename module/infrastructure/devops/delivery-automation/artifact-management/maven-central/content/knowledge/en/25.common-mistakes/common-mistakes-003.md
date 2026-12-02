# Publishing an Executable JAR Instead of a Properly Structured Library Artifact

A common design mistake when releasing a JVM library is using a JAR runnable via `java -jar` as the main artifact for consumers to declare in Maven or Gradle. An executable JAR is usually packaged to launch an application on its own: it has a `Main-Class` entry point, may embed all dependencies into an uber JAR, and may relocate packages. Meanwhile, a library artifact needs to provide a stable API, accurate dependency metadata, and a structure that consumers' build tools can resolve.

Both types of JARs are ZIP files containing classes and resources, yet they serve two different usage contracts. If an executable/fat JAR is mistakenly published under a library's coordinates, consumers may run into duplicate classes, inaccurate transitive dependencies, version conflicts, difficulty auditing licenses/CVEs, or an inability to use the API as intended.

This lesson belongs to the **Common Mistakes** chapter of the Maven Central artifact management module. The module covers the workflow for consuming and publishing JVM libraries to Maven Central: GAV identification, namespace verification, POM preparation, artifact signing, and release verification, as well as hands-on Maven, Gradle, and CI/CD integration to distribute libraries with clear provenance.

After this lesson, you will be able to:

- Distinguish a library JAR, an executable JAR, and an uber/fat JAR.
- Design separate GAV coordinates and modules for library APIs and CLI applications.
- Configure Maven and Gradle to publish the proper library component.
- Keep dependency metadata in the POM/Gradle Module Metadata instead of embedding dependencies into the library JAR.
- Package a separate executable distribution without replacing the library artifact.
- Inspect JAR contents, POM, sources/Javadoc, and how consumers resolve dependencies.

## 1. Understanding the three artifact types

| Type | Purpose | Typical characteristics | How consumers use it |
|---|---|---|---|
Library JAR | Provide classes/APIs for other applications to call | Contains library classes and resources; dependencies are described via POM or Gradle metadata | Add dependency by GAV in Maven/Gradle |
Executable JAR | Run a JVM application | May have `Main-Class` in manifest; has an entry point and runtime configuration | Launch with `java -jar` or a script |
Uber/fat JAR | Package an application together with its dependencies in one file | Contains classes/resources of multiple dependencies; may relocate packages and merge service descriptors | Run the application as a bundle; not suitable by default as a library dependency |

Executable JARs are not banned from Maven Central. A CLI application or command-line tool can still be published under its own coordinates. The mistake is using an artifact optimized for standalone execution as the main library API that consumers are instructed to declare.

### The manifest is not dependency metadata

An executable JAR's manifest may contain:

```text
Manifest-Version: 1.0
Main-Class: com.acme.cli.Main
```

`Main-Class` tells the JVM which class is the starting point when running `java -jar`. It does not declare dependency versions, does not replace the POM, and does not help Maven/Gradle download transitive dependencies.

The manifest `Class-Path` entry also does not replace dependency metadata. This field references files via relative paths or URLs per manifest rules; it easily depends on deployment layout and does not provide Maven/Gradle version conflict resolution.

A single JAR can contain both an API and a main class, but if the artifact is intended to be used as a library, design its contents, dependency metadata, and consumer documentation around the library contract. When there is a need to distribute a separate CLI, split the module or artifact to avoid confusing consumers.

## 2. Why mistakenly publishing an executable/fat JAR causes errors

### Embedding dependencies removes version management boundaries

Suppose the `date-utils` library uses `jackson-databind`. A proper library JAR contains `date-utils` classes; the POM declares Jackson as a dependency. When a consumer adds the GAV, Maven/Gradle resolves dependencies automatically via the graph.

If an uber JAR with Jackson embedded is published:

- Consumers may receive Jackson inside the JAR where the dependency graph cannot manage it as a separate dependency.
- If the POM still declares Jackson, consumers may simultaneously have embedded Jackson classes and Jackson classes from the dependency graph.
- If the POM omits Jackson, it is hard for consumers to know and audit the components inside the JAR.
- When consumers need to upgrade Jackson due to a CVE or compatibility issue, the embedded Jackson cannot be overridden using normal dependency constraints.

### Duplicate classes and runtime conflicts

An application may already have its own version of logging, JSON, HTTP, or Guava. When adding a fat JAR containing similar classes, the classpath may encounter duplicate classes, unpredictable class loading order, or `NoSuchMethodError`/`LinkageError`.

Shade Plugin relocation reduces some conflicts by renaming packages in bytecode. However, if relocated types appear in the public API, consumers become coupled to the bundle's private package names. That API becomes hard to interoperate with the original library and leaks implementation details into the public contract.

### Overwritten service loaders and resources

Dependencies may provide files such as:

```text
META-INF/services/*
META-INF/spring/*
META-INF/native-image/*
META-INF/LICENSE*
META-INF/NOTICE*
```

When merging multiple JARs, files with colliding paths can overwrite each other unless an appropriate transformer/merge strategy is used. Service providers may disappear; frameworks may fail to find implementations; licenses or notices may be omitted.

### Difficult provenance tracking and security assessment

When dependencies are embedded into one large file, it is harder for scanners and operators to know precisely which components are used, which versions have vulnerabilities, and who owns updates. Releasing a fat JAR does not automatically eliminate auditability, but it makes dependency inventory and upgrade workflows less transparent.

## 3. Designing GAVs and module boundaries

Separate the reusable library and executable program into artifacts with clear coordinates:

```text
com.acme.platform:date-utils-core:1.2.0
com.acme.platform:date-utils-cli:1.2.0
```

| Artifact | Contents | Users |
|---|---|---|
`date-utils-core` | Date/time APIs, logic, and reusable resources | Other JVM applications |
`date-utils-cli` | Entry point, command parser, and program runner integration; depends on core | Users running the tool |

Example multi-module Maven structure:

```text
date-utils/
├── pom.xml
├── date-utils-core/
│   ├── pom.xml
│   └── src/main/java/com/acme/date/
└── date-utils-cli/
    ├── pom.xml
    └── src/main/java/com/acme/cli/Main.java
```

The root POM can act as a parent/aggregator for internal builds. The core module builds the library JAR; the CLI module builds the application. Splitting modules clarifies releases, the dependency graph, versioning, and usage documentation.

If the CLI is simply a way to invoke the library's functionality, keep business logic in core and have the CLI call the core API. Do not duplicate logic across both modules.

### When is a single artifact appropriate?

If a small library has an API and a convenience main class for demos, you can keep a single JAR if:

- Consumers can still use the API without depending on application runtime configuration.
- Dependency metadata is complete and does not unintentionally embed dependencies.
- The main class does not force consumers to pull in a CLI framework or unnecessary runtime resources.
- Documentation clearly states the artifact's purpose and usage.

When the executable distribution has its own dependencies or runtime setup, splitting artifacts is usually easier to maintain.

## 4. Configuring Maven for a library JAR

A Maven project with `packaging=jar` creates a JAR from compile/package outputs. A library module does not need `Main-Class` for consumers to call its API.

Minimal POM example for a core library:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>date-utils-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Date Utils Core</name>
    <description>Reusable date and time utilities for JVM applications.</description>
    <url>https://example.org/date-utils</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>
    <developers>
        <developer>
            <id>acme-maintainers</id>
            <name>Acme Maintainers</name>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://github.com/acme/date-utils.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/date-utils.git</developerConnection>
        <url>https://github.com/acme/date-utils</url>
        <tag>v1.2.0</tag>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
        </dependency>
    </dependencies>
</project>
```

The coordinates and URLs in the example are for illustration only. For an actual release, use a verified namespace and accurate project metadata. The POM is part of the consumer contract: dependencies must be declared clearly, with managed versions and appropriate scopes.

### Sources and Javadoc

A library artifact should provide sources/Javadoc so consumers and IDE tools can read the API. With Maven, use the corresponding plugins to attach both JARs:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Plugin versions need to be checked and pinned according to the project's toolchain. Before publishing, run the Javadoc goal and fix doclint errors or broken references instead of disabling checks wholesale without reason.

## 5. Placing the executable JAR in a separate module

The CLI module depends on core:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils-core</artifactId>
        <version>1.2.0</version>
    </dependency>
    <dependency>
        <groupId>info.picocli</groupId>
        <artifactId>picocli</artifactId>
        <version>4.7.6</version>
    </dependency>
</dependencies>
```

Only the CLI module declares the main class in the manifest:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.acme.cli.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

The output can be run via `java -jar date-utils-cli-1.2.0.jar` if runtime dependencies are supplied according to the designed execution setup. The `Main-Class` manifest entry alone does not package dependencies into the JAR.

If a standalone file is needed for users to download and run, create a separate distribution (e.g., a ZIP containing the app JAR, dependency JARs, and a launcher script) or a shaded classifier. Do not replace the library JAR of `date-utils-core` with a fat JAR.

### If a shaded executable is needed

The Maven Shade Plugin can create a separate artifact classifier. Configure `shadedArtifactAttached=true` and `shadedClassifierName=all` to keep the main artifact and attach the shaded version:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <shadedArtifactAttached>true</shadedArtifactAttached>
                <shadedClassifierName>all</shadedClassifierName>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.acme.cli.Main</mainClass>
                    </transformer>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This configuration should only live in the executable/distribution module. Check transformers for service descriptors and colliding resource paths; handle licenses/notices and package relocation according to legal and runtime requirements. If the shaded JAR is intended solely for execution, state the classifier clearly and do not instruct consumers to declare it as the default library dependency.

## 6. Configuring Gradle for a library

With Gradle, use `java-library` to clearly declare which dependencies belong to the public API and which are only implementation details. This plugin applies the Java plugin and provides the `java` component for publishing.

Example `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    // Use api when the dependency's types appear in the public API.
    api("com.google.guava:guava:33.3.1-jre")

    // Use implementation when the dependency is only used internally.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Acme Date Utils Core")
                description.set("Reusable date and time utilities for JVM applications.")
                url.set("https://example.org/date-utils")
                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }
                scm {
                    url.set("https://github.com/acme/date-utils")
                    connection.set("scm:git:https://github.com/acme/date-utils.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme/date-utils.git")
                }
            }
        }
    }
}
```

`from(components["java"])` publishes the Java library component along with appropriate dependency metadata. `withSourcesJar()` and `withJavadocJar()` create the sources/javadoc classifier artifacts. When publishing to Maven Central, integrate the publication with the Central publishing plugin/flow chosen by the project and meet current metadata, signing, and artifact requirements.

### Choosing api vs. implementation

| Configuration | When to use |
|---|---|
`api` | Types from the dependency appear in public method signatures, superclasses, interfaces, or public APIs that consumers need to compile |
`implementation` | Dependency is only used inside the library's implementation |
`runtimeOnly` | Dependency is only needed at runtime, not at compile time |
`compileOnly` | Dependency is needed at compile time but should not be placed in the runtime dependency graph normally |

Declaring too many dependencies with `api` bloats the public dependency graph. Using `implementation` for internal dependencies reduces coupling and allows changing implementations with minimal impact on consumers.

## 7. Gradle Application plugin for CLI applications

The CLI module can use `application`:

```kotlin
plugins {
    id("application")
}

dependencies {
    implementation(project(":date-utils-core"))
    implementation("info.picocli:picocli:4.7.6")
}

application {
    mainClass.set("com.acme.cli.Main")
}
```

The Application plugin provides `run`, `installDist`, `distZip`, and `distTar` tasks to build a distribution with runtime dependencies and a launcher script. This is an appropriate pattern for a CLI application; the core module still publishes the Java library component separately.

If you need to publish the CLI JAR itself, give it a distinct `artifactId` such as `date-utils-cli` and clearly document it as executable. If a ZIP distribution is needed, publish it through an appropriate distribution channel and provide checksums/provenance. Do not use the CLI artifact in place of `date-utils-core` in consumer dependency instructions.

## 8. Consumers declaring dependencies properly

### Maven consumer

Consumers only declare the library GAV:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils-core</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
```

Maven reads the POM to resolve the core library's dependencies. Consumers do not need to download an uber JAR or separately add dependencies already declared in the POM, unless they need to override versions or configure otherwise per project policy.

### Gradle consumer

```kotlin
dependencies {
    implementation("com.acme.platform:date-utils-core:1.2.0")
}
```

Gradle reads the published metadata (Gradle Module Metadata if available, or POM) to resolve the dependency graph. If the library's public API uses types from another dependency, ensure that dependency is properly exported via metadata.

### Running the CLI application

CLI users should not be instructed to add `date-utils-cli` to their application's `implementation` as if it were a library API. CLI installation instructions can show how to download the distribution, extract it, configure PATH, or run the launcher script. If the CLI is provided as an executable JAR alongside dependencies, documentation must state how to obtain the dependencies and run it accurately.

## 9. Inspecting artifacts before publishing

Do not only check that the build succeeded. Inspect the actual generated files and metadata that consumers will receive.

### Inspecting JAR contents

```sh
jar tf date-utils-core/target/date-utils-core-1.2.0.jar
jar tf date-utils-cli/target/date-utils-cli-1.2.0.jar
unzip -p date-utils-cli/target/date-utils-cli-1.2.0.jar META-INF/MANIFEST.MF
```

For the core library, confirm:

- Expected API packages/classes are present.
- It does not contain external dependency classes unless intentional.
- It has no CLI main class or unrelated runtime resources.
- Required licenses/notices and resources needed by the API are present.

For the CLI, confirm the manifest has the right main class and that dependencies/distributions can run in a clean environment.

### Inspecting POM and dependency graph

```sh
mvn -pl date-utils-core help:effective-pom
mvn -pl date-utils-core dependency:tree
```

For Gradle:

```sh
./gradlew :date-utils-core:dependencies --configuration runtimeClasspath
./gradlew :date-utils-core:outgoingVariants
```

Check versions, scopes, classifiers, and ensure dependencies are not lost due to confusion between the library and shaded artifacts. If publishing Gradle Module Metadata alongside the POM, test both Maven and Gradle consumers to catch metadata differences.

### Inspecting the Central bundle

A typical library JAR release requires at minimum:

```text
date-utils-core-1.2.0.jar
date-utils-core-1.2.0.pom
date-utils-core-1.2.0-sources.jar
date-utils-core-1.2.0-javadoc.jar
```

Files must be signed per Maven Central requirements and properly included in the publishing bundle. Separately published executable artifacts also need metadata and the required files corresponding to that component type. Do not use the ability to run `java -jar` as the sole criterion for deciding an artifact is ready to publish.

## 10. Testing with a clean consumer

Create a small consumer project declaring only the library GAV and the release repository. Do not add JARs directly to the classpath, do not use `mavenLocal()` as the sole source, and do not manually copy dependencies into the project directory.

Check:

1. The consumer resolves the exact GAV from the repository.
2. The consumer compiles when calling the public API.
3. Runtime receives transitive dependencies according to POM/Gradle metadata.
4. The dependency graph does not contain duplicate classes caused by an uber JAR and separate dependencies.
5. Sources/Javadoc are downloaded properly by the IDE.
6. The application does not need a `Main-Class` manifest entry on the library to call the API.
7. The CLI distribution, if any, runs as documented in a clean environment.

A Maven smoke test:

```sh
mvn --batch-mode clean verify
mvn dependency:tree
```

A Gradle smoke test:

```sh
./gradlew clean test
./gradlew dependencyInsight --dependency date-utils-core --configuration runtimeClasspath
```

For a Central release, re-download the POM/JAR after publishing, verify checksums/signatures, and re-run the consumer smoke test from the public repository.

## 11. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
Publishing a fat JAR under the library GAV | Embedded dependencies, duplicate classes, broken dependency graph | Publish a thin library JAR; keep the fat JAR in a separate module/classifier |
Having only `Main-Class` without POM dependencies | `java -jar` may work in the build environment, but Maven consumers cannot resolve dependencies | Declare dependencies in POM/Gradle metadata |
Embedding all dependencies into the core JAR | Hard for consumers to override versions and audit components | Use transitive dependency metadata; bundle only for application distributions |
Shade Plugin replacing the main artifact | Main artifact is no longer the intended library JAR | Use a separate classifier or split an executable module |
Publishing CLI and library with the same artifactId/version but unclear classifiers | Consumers pick the wrong artifact | Use distinct artifactIds or clearly document classifiers and usage contracts |
Using manifest `Class-Path` instead of POM | Paths depend on environment; Maven/Gradle cannot manage dependencies | Declare dependencies in metadata |
Gradle using `implementation` for types exposed in the API | Consumers may fail to compile when using that API | Move public dependencies to `api` |
Gradle using `api` for every dependency | Bloated public dependency graph and high coupling | Only use `api` for types actually exposed in the public API |
Not publishing sources/Javadoc | Hard for consumers to debug and read the API | Attach sources/Javadoc per Central requirements |
Not inspecting resources when shading | Service loaders, licenses, or framework metadata are lost | Use transformers/merge strategies and inspect archive contents |
Not testing an external consumer | Internal build passes but GAV/POM is unusable | Create a clean consumer resolving only from the repository |

## 12. Design and release checklist

### Artifact design

- [ ] Clearly identify whether the artifact is a library, CLI application, or distribution.
- [ ] Library has its own GAV, appropriate packaging/type, and stable API.
- [ ] CLI/application has a separate artifactId/module when needed.
- [ ] Do not embed dependencies into the library JAR without a clear technical reason.
- [ ] Manifest only contains necessary information; `Main-Class` resides in the executable module.

### Build and metadata

- [ ] POM/Gradle metadata declares accurate dependencies and versions.
- [ ] Maven scope or Gradle configuration reflects public API/runtime.
- [ ] Sources/Javadoc artifacts are present as required.
- [ ] Metadata for name, description, URL, license, developers, and SCM is complete.
- [ ] Shaded artifact uses a separate classifier or separate GAV.
- [ ] Service descriptors, licenses, and notices are handled during packaging.

### Publishing and consumer verification

- [ ] Bundle contains only the expected artifacts.
- [ ] Artifacts and POM are signed and checksummed per Central workflow.
- [ ] JAR inspected with `jar tf` and manifest checked.
- [ ] Dependency graph inspected with Maven/Gradle.
- [ ] Clean consumer resolves the exact GAV and succeeds at compile/runtime.
- [ ] Re-download artifacts after publishing, verify signatures/checksums, and record release evidence.

## 13. Self-check exercises

**Exercise 1.** Does a JAR with `Main-Class` in its manifest automatically become unsuitable for publishing to Maven Central?

**Answer:** No. Maven Central can store executable artifacts. The issue is using an executable/fat JAR as a library dependency without an API contract and proper dependency metadata. If both CLI and library needs exist, split the artifacts or clearly document usage.

**Exercise 2.** A library embeds Jackson into a fat JAR, yet the POM still declares Jackson. What issue might consumers encounter?

**Answer:** There may be two sets of Jackson classes: one embedded in the fat JAR and one resolved separately by Maven/Gradle. This can cause class shadowing, version conflicts, or unpredictable behavior.

**Exercise 3.** Why can `Main-Class` not replace the POM?

**Answer:** `Main-Class` only specifies the entry point for `java -jar`. POM/Gradle metadata describes coordinates, dependencies, and how build tools resolve the graph for consumers.

**Exercise 4.** In Gradle, should a dependency appearing in a public method signature use `api` or `implementation`?

**Answer:** Use `api` so the dependency is represented in the library's public compile contract. If the dependency is only used inside the implementation, use `implementation`.

**Exercise 5.** The Shade Plugin is replacing the main JAR of the core module. What is the proper fix?

**Answer:** Do not shade in the core module. Split an executable module or attach the shaded JAR using a separate classifier like `all`, keeping the thin library JAR as the main artifact.

**Exercise 6.** Does a successful library build in a reactor prove that external consumers can use it?

**Answer:** Not yet. You need to test a clean consumer project declaring only the GAV, resolving from the repository, compiling/running, and checking the dependency tree and sources/Javadoc.

## 14. Recommended operational workflow

1. **Identify the users.** Is the artifact called as an API by other applications or downloaded to run as a CLI?
2. **Split modules.** Separate the core library from the executable/application if they have distinct dependencies and runtime setups.
3. **Finalize GAVs.** Choose artifactIds that reflect each role and use a verified namespace.
4. **Build a thin library.** Package the module's classes/resources; declare dependencies in POM/Gradle metadata.
5. **Build the executable separately.** Add a main class, launcher, or shaded classifier for standalone execution needs.
6. **Inspect contents.** Read the JAR, manifest, POM, sources/Javadoc, and dependency graph.
7. **Test a consumer.** Resolve from a clean repository, compile the API, and run a smoke test.
8. **Prepare the Central bundle.** Ensure metadata, signatures, checksums, and artifact inventory are correct.
9. **Publish and post-verify.** Re-download the GAV from Central, verify files, and test a public consumer.
10. **Document usage.** Provide dependency instructions for the library and install/run instructions for the CLI as two distinct paths.

## References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/)
- [Apache Maven — Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)

A library artifact should be optimized for resolution and integration into a dependency graph; an executable should be optimized for running and distribution. Clearly separating the two contracts, keeping dependency metadata in POM/Gradle publications, and testing with a clean consumer before publishing will make your library easier to use, easier to upgrade, and clearly traceable.
