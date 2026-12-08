# Pinning Build Tools, JDK, Plugins, and Library Versions

A Java project can build successfully on one person's machine and fail on another's, even though both checked out the same commit. The cause usually lies in uncontrolled inputs: Maven or Gradle version, JDK, plugins, transitive libraries, repositories, operating system, or environment configuration.

For a build to be repeatable, the team must clearly identify inputs that affect the outcome and manage them alongside source code or in a version-pinned CI environment. Pinning only direct dependencies is not enough. Build tools, the JDK, plugins, and transitive dependencies can also change the result.

This lesson explains which components must be pinned, how to configure Maven and Gradle, how to manage library versions, how to verify the environment, and how to upgrade tools in a controlled way.

## 1. What Is a Repeatable Build?

A repeatable build is a build where, using the same source code and the same set of controlled inputs, the team can reliably recreate an equivalent result.

The input set of a build does not consist only of Java files. It can include:

- The commit or source archive being built.
- The Maven or Gradle version.
- The JDK running the build and the JDK used for compilation.
- Plugin and extension versions.
- Direct and transitive dependencies.
- Repositories providing artifacts.
- Configuration, environment variables, and build parameters.
- Operating system, CPU architecture, and system tools.
- Files generated or downloaded during the build.

This can be visualized as:

```mermaid
flowchart TD
    A["Source commit"] --> F["Build process"]
    B["Build tool version"] --> F
    C["JDK and toolchain"] --> F
    D["Plugins and dependency graph"] --> F
    E["Environment and configuration"] --> F
    F --> G["Artifact"]
```

If one of the inputs changes without being recorded, the artifact can differ even though the source commit has not changed.

### 1.1. Repeatable Does Not Always Mean Byte-for-Byte Identical

Two levels are commonly referenced:

- **Repeatable build:** the same controlled inputs produce results with equivalent behavior or content according to project criteria.
- **Reproducible build in the strict sense:** independent builds can produce byte-for-byte identical artifacts.

A JAR can behave identically while having a different hash due to timestamps, file ordering in the archive, or metadata written into the artifact. Therefore, if byte-for-byte reproducibility is required, the team must also normalize archive creation and eliminate non-deterministic sources.

### 1.2. Repeatable vs. Hermetic Build

A hermetic build is a build that uses only declared and controlled inputs, never silently pulling data from unspecified external state.

A build can run offline and still not be hermetic if a task reads files outside the repository or depends on machine-specific environment variables. Conversely, fully controlling inputs and environment brings you closer to both goals: a repeatable build and a hermetic build.

## 2. Which Versions Need to Be Pinned?

When pinning a Java build environment, consider at least four main version groups.

| Component | What to Control? | Common Approach |
|---|---|---|
| Build tool | Maven or Gradle version | Maven Wrapper or Gradle Wrapper |
| JDK | JVM running the build and compiler/toolchain JDK | CI image, JAVA_HOME, Java toolchain, Maven Toolchains |
| Plugins | Compilation, testing, packaging, verification, and external plugins | Explicit version declarations |
| Libraries | Direct and transitive dependencies | Explicit versions, BOM/platform, constraints, lockfiles |

In addition, the team must control repositories, operating system, environment variables, configuration files, and auxiliary tools.

A useful practical rule is: if changing a component can change the dependency graph, bytecode, artifact content, or test results, define how its version is recorded.

## 3. Pinning the Build Tool Version with a Wrapper

### 3.1. Why Is a Wrapper Needed?

If every developer installs a different version of Gradle or Maven, builds may use different plugin APIs, defaults, or dependency resolution rules.

A Wrapper places launch scripts and build tool version configuration inside the repository. Everyone uses the same wrapper to launch the version specified by the project.

Examples:

```bash
./gradlew clean build
./mvnw clean verify
```

On Windows:

```powershell
.\gradlew.bat clean build
.\mvnw.cmd clean verify
```

Team members should not be instructed to run global commands if the project provides a wrapper.

### 3.2. Gradle Wrapper

Wrapper files typically committed:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

The `gradle-wrapper.properties` file contains the URL of the Gradle distribution:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
distributionSha256Sum=<sha256-of-corresponding-distribution>
```

In this example, the selected Gradle version is 8.14.3. The checksum value is a placeholder; an actual configuration must use the official checksum of that exact distribution file.

Principles:

- Commit the scripts, wrapper JAR, and properties generated by Gradle.
- Use an explicit distribution URL pointing to a trusted source.
- Optionally configure a checksum to verify the distribution.
- Do not commit Gradle User Home or distribution caches.
- Inspect the wrapper diff when upgrading versions.

Check the wrapper version:

```bash
./gradlew --version
```

Upgrade the wrapper using the `wrapper` task:

```bash
./gradlew wrapper --gradle-version 8.14.3 --distribution-type bin
```

Then inspect changed files and re-run the build. Depending on the current wrapper state, you may need to run the `wrapper` task once more to fully update all wrapper components. Check the actual diff.

### 3.3. Maven Wrapper

Commonly seen files:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
.mvn/wrapper/maven-wrapper.jar
```

The `maven-wrapper.properties` file specifies the Maven distribution, typically via the `distributionUrl` property:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
```

Run the wrapper:

```bash
./mvnw -v
./mvnw clean verify
```

On Windows:

```powershell
.\mvnw.cmd -v
.\mvnw.cmd clean verify
```

The Maven Wrapper can be generated using the Maven Wrapper Plugin. When updating, use the plugin version and generation method appropriate for the project, then commit the generated wrapper files.

### 3.4. A Wrapper Does Not Pin Everything

The Wrapper pins the Maven or Gradle version launched by the script. It does not automatically pin:

- The JDK used to run the build tool.
- The JDK used to compile if a toolchain is configured separately.
- Plugin versions.
- Library versions.
- Operating system or CPU architecture.
- Environment variables and external services.

Therefore, the Wrapper is the first layer of a repeatable environment, not the complete solution.

## 4. Pinning the Build Runtime JDK and Compiler JDK

A Java project can involve multiple JDK concepts. Distinguish them to avoid misconfiguration.

### 4.1. JVM Running the Build Tool

Both Maven and Gradle need a JVM to start. This JDK version must meet the requirements of the build tool version in use.

Check the Java runtime used by the tools:

```bash
java -version
./gradlew --version
./mvnw -version
```

Gradle can use one JVM to run the Gradle daemon while the Java toolchain selects a different JDK to compile source code.

### 4.2. JDK/Toolchain Used for Compilation

The toolchain determines the JDK used for Java tasks such as compile or test according to the build configuration.

For example, a team can run Gradle with JDK 21 while using JDK 17 as the compiler toolchain. Selecting a toolchain reduces reliance on the default JDK on each machine.

### 4.3. Target Java Release

The target Java release defines the language level, bytecode, and Java SE APIs that source code is allowed to use.

With modern compilers, use `--release` to constrain all three:

```bash
javac --release 17 -d out src/main/java/com/example/Main.java
```

In Maven you can use `maven.compiler.release`; in Gradle you can use `options.release`.

Do not confuse a Java 21 toolchain with a target release of 17. The toolchain selects the compiler JDK, while `release` defines the output compatibility level.

### 4.4. Pinning the JDK in CI

A common approach is to choose a CI image with a clear JDK version and verify the version before building.

Conceptual example:

```bash
java -version
./gradlew clean build
```

Do not use floating image tags like `latest` if strict reproducibility is required. Use an explicit version tag or an immutable container image digest according to your CI platform's policy.

If using a manually installed JDK, document the required vendor, release, patch level, and architecture. Setting only `languageVersion` in a Gradle toolchain usually determines the major Java release; it does not necessarily pin patch builds or all vendor details. When requirements are strict, control the JDK distribution in CI or via a team-managed provisioning tool.

## 5. Configuring the Java Toolchain in Gradle

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

Kotlin DSL example:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

The configuration above requests a Java 17 toolchain and compiles targeting release 17. If you want a newer JDK compiler while keeping output compatible with Java 17, you can select toolchain 21 and keep `options.release` at 17, provided the compiler supports that release.

Gradle can locate installed JDKs or use a provisioning mechanism if configured. For offline or repeatable builds, prepare the exact JDK and avoid letting automatic toolchain downloads become an uncontrolled input.

You can specify a vendor when needed:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
```

A vendor constraint selects the right JDK family, though if you need to pin the exact patch build as well, control the specific distribution in CI.

## 6. Pinning the Compiler JDK in Maven

Maven typically runs using the JDK selected via `JAVA_HOME` or the launch environment. The Maven Compiler Plugin can use that JDK's compiler.

Set the Java release in the POM:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Declare the Maven Compiler Plugin version explicitly:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
```

If you need a compiler JDK different from the JDK running Maven, you can configure Maven Toolchains. Toolchains allow a project to request an appropriate JDK without relying entirely on the current `JAVA_HOME`.

Example toolchain requirement snippet in the POM:

```xml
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
                <version>17</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Developer machines or CI must have a `toolchains.xml` declaring the corresponding JDK. This file usually lives in the Maven user settings area and may contain local installation paths; do not commit machine-specific paths into the project.

Check both versions:

- The JDK running Maven.
- The JDK selected by Maven Toolchains for the compiler or toolchain-aware plugins.

## 7. Pinning Plugin Versions

Plugins are part of the build logic. A new plugin can change how code is compiled, tests are run, resources are processed, JARs are created, or source is analyzed. Therefore, plugins also need explicit version management.

### 7.1. Plugins in Gradle

For external plugins, declare explicit versions:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.3'
}
```

Core plugins like `java` are supplied by Gradle and do not need a separate version in the `plugins` block. External plugins must be managed explicitly.

You can centralize plugin versions in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }

    plugins {
        id 'org.springframework.boot' version '3.4.3'
    }
}
```

Modules can then apply the plugin using the managed configuration:

```groovy
plugins {
    id 'org.springframework.boot'
}
```

With legacy `buildscript` classpath usage or convention plugins in `build-logic`, you also need to pin versions of plugin dependencies. Do not control only plugins declared in the main module while forgetting `buildSrc` or included builds.

### 7.2. Plugins in Maven

Declare explicit versions in `build/plugins`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
```

In multi-module projects, the parent POM can use `pluginManagement` to manage default versions and shared configuration:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` manages default versions/configuration for plugins when they are declared or activated in a module. It does not mean every plugin listed in `pluginManagement` runs automatically.

Maven binds default lifecycle plugins based on Maven configuration and packaging type. If strict build repeatability is needed, consider explicitly declaring versions for key lifecycle plugins rather than relying on defaults that can change with the environment or Maven version.

### 7.3. Do Not Overlook Auxiliary Plugins

Commonly overlooked plugins:

- Compiler plugins.
- Test plugins.
- Resource plugins.
- JAR/WAR plugins.
- Code generation plugins.
- Static analysis and formatting plugins.
- Coverage plugins.
- Packaging or shading plugins.
- Deployment or release plugins.
- Plugins used in CI that do not appear in ordinary build tasks.

A build that pins only the compiler plugin while letting test or packaging plugins drift can still yield different results.

## 8. Pinning Direct Library Versions

Directly declared libraries should use explicit versions or be managed by a centralized version mechanism.

Gradle example:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.3'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
```

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.18.3</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Avoid flexible version declarations for release builds, such as:

- `2.+`
- `latest.release`
- Version ranges.
- `SNAPSHOT`s whose content can change.

These forms can be useful in certain development workflows, but they allow resolution results to change with time or repository metadata.

## 9. Managing Versions with BOMs, Platforms, and Version Catalogs

When a project uses multiple libraries from the same ecosystem, declaring separate versions per module easily leads to version skew.

### 9.1. Maven BOM

A Maven BOM manages a set of versions in `dependencyManagement`.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Modules then declare dependencies without repeating versions:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

A BOM ensures related components use compatible versions per the publisher's policy. When upgrading a BOM, test all modules using libraries from the BOM because many versions can change at once.

### 9.2. Gradle Platform

Gradle can consume a Maven BOM as a platform:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.18.3')
    implementation 'com.fasterxml.jackson.core:jackson-databind'
}
```

A platform provides constraints for dependencies belonging to the corresponding ecosystem.

### 9.3. Gradle Version Catalog

File `gradle/libs.versions.toml`:

```toml
[versions]
jackson = "2.18.3"
junit = "5.11.4"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

Used in `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.jackson.databind)
    testImplementation(libs.junit.jupiter)
}
```

Version catalogs centralize versions and aliases. They do not automatically lock the entire dependency graph and do not replace dependency locking.

## 10. Controlling Transitive Dependencies

Pinning direct dependency versions is not enough to guarantee the dependency graph stays identical. A direct library can pull in many transitive dependencies, and those dependencies can change with the parent library's version.

### 10.1. Gradle Dependency Locking

Enable locking for configurations that need management:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Generate or update lock state:

```bash
./gradlew build --write-locks
```

Selectively update a single module:

```bash
./gradlew build --update-locks org.slf4j:slf4j-api
```

The lockfile is typically `gradle.lockfile`. Commit lockfiles alongside build configuration and review the diff on every update.

Locking records the selected versions for locked configurations. It does not store JAR contents and does not replace artifact verification.

### 10.2. Inspecting Dependency Resolution in Gradle

View the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

See why a version was selected:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

These commands uncover transitive dependencies, conflict resolution, and constraints affecting the final version.

### 10.3. Maven `dependencyManagement` and Enforcer

Maven typically manages dependency versions via `dependencyManagement` or BOMs. To detect branches requesting differing versions, use the Maven Enforcer Plugin with the `dependencyConvergence` rule.

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>dependency-convergence</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

View the dependency tree:

```bash
./mvnw dependency:tree
```

Maven `dependencyManagement`, BOMs, and Enforcer help control versions and catch conflicts. They are not automatic lockfiles equivalent to Gradle dependency locking. Therefore, manage explicit versions and inspect the dependency tree according to team workflow.

## 11. Pinning Repositories and Artifact Sources

The same dependency coordinates can be found across multiple repositories. Repository metadata, mirrors, repository order, and artifacts can change over time.

To reduce uncertainty:

- Declare trusted repositories.
- Use internal repositories or team-managed mirrors when appropriate.
- Avoid repositories of unknown origin.
- Avoid `SNAPSHOT`s or mutable artifacts in release builds.
- Do not allow the same release coordinates to be overwritten with different content.
- Control credentials via settings or a secret store.
- Verify artifact checksums or signatures when required by the workflow.

### 11.1. Gradle Repository Configuration

Example:

```groovy
repositories {
    mavenCentral()
}
```

In multi-project builds, centralize repositories in `settings.gradle` to avoid each module declaring different sources:

```groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

Centralized configuration should match the project's `repositoriesMode`. If a project allows modules to add repositories individually, control them to prevent dependencies from resolving from unintended sources.

### 11.2. Maven Mirrors

Maven can declare mirrors in `settings.xml` to route requests to an internal repository:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.org/maven-public</url>
        </mirror>
    </mirrors>
</settings>
```

The URL is only an example. Actual configuration must use an organization-managed repository address. Do not commit passwords or tokens into sample settings.

## 12. Verifying Artifact Integrity

Pinning a version states which artifact the build tool selects, but does not by itself prove the downloaded file has the right content.

Gradle dependency verification supports checking checksums or signatures. You can initialize checksum metadata:

```bash
./gradlew --write-verification-metadata sha256 help
```

Gradle creates or updates `gradle/verification-metadata.xml`. Review sources and checksums before committing. Do not accept a new checksum simply because the build reports missing metadata.

With Maven, use trusted repositories and checksum/signature verification policies suitable for your infrastructure. If the organization operates a repository manager, verification and artifact storage can be enforced centrally.

Three layers of control to distinguish:

| Mechanism | Question Answered |
|---|---|
| Version declaration/lockfile | Which version is selected? |
| Repository policy | From which source is the artifact fetched? |
| Checksum/signature verification | Does the downloaded artifact match the expected content or signature? |

## 13. Pinning the CI Environment

Even when build files pin dependencies and plugins, CI can still produce different results if the runner environment changes.

Components to control:

- Runner image or container image.
- Required JDK vendor, release, and patch level.
- Operating system and architecture.
- Locale and timezone.
- Default encoding.
- Environment variables.
- Working directory.
- System tools such as `zip`, shell, native compilers, or Docker.
- Network and repository configuration.
- Exact commit checked out.

### 13.1. Using Explicitly Versioned Images

In CI, choose images with explicit versions or immutable digests instead of `latest`. If using image tags, understand the registry's tag-update policy.

Example pre-build verification commands:

```bash
java -version
./gradlew --version
git rev-parse HEAD
```

Record this information in build logs or build metadata to trace which commit and environment produced an artifact.

### 13.2. Controlling Environment Variables

Do not let builds implicitly depend on personal environment variables. Values affecting the build should be explicitly declared or placed in CI configuration.

Examples:

- `TZ` to standardize timezone.
- `LANG` or appropriate encoding.
- `JAVA_HOME` or toolchain.
- Build profile.
- Feature flags affecting artifact generation.

Secrets must be injected securely and not written to artifacts or logs.

### 13.3. Avoiding Tasks That Download Uncontrolled Data

Custom tasks may download schemas, code generators, frontend bundles, or configuration files from URLs. If a URL points to content that changes over time, the build can yield different results.

You should:

- Pin the version or commit of downloaded data.
- Verify checksums.
- Store artifacts in a managed repository.
- Declare task inputs and outputs.
- Avoid depending on content from mutable URLs.

## 14. Normalizing Artifact Content

Even when source, JDK, plugins, and dependencies are pinned, artifacts can still differ byte-for-byte due to non-deterministic metadata.

Examples:

- File timestamps inside ZIP/JAR.
- File ordering inside the archive.
- Build timestamps written into the manifest.
- Absolute paths from the build machine.
- Generated file contents containing the current time.
- Locale or timezone affecting output formatting.

### 14.1. Gradle Archive Tasks

Gradle archive tasks can configure file ordering and timestamps:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

This configuration reduces differences caused by timestamps and entry order in archives. However, other tasks or generated file contents may still contain non-deterministic data.

### 14.2. Maven Output Timestamp

Some Maven archive plugins support the `outputTimestamp` property. You can declare a fixed timestamp in the POM:

```xml
<properties>
    <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Packaging plugins must support this property and have appropriate versions managed. Not every plugin automatically uses the property merely because it is present in the POM.

### 14.3. Do Not Write Machine Paths into Artifacts

Avoid generating resources or manifests containing paths such as:

```text
C:\Users\developer\workspace\project
/home/alice/work/project
```

If build metadata is needed, prefer recording commit ID, version, and general metadata rather than personal machine paths.

## 15. Verifying Repeatability with Two Builds

A practical way to confirm is to produce the artifact from the same commit in two clean environments or two independent builds with controlled inputs.

Workflow:

1. Check out the exact commit.
2. Use the same wrapper, JDK, plugins, and dependency state.
3. Run a clean build.
4. Save the artifact and compute its checksum.
5. Delete the workspace or use a second clean environment.
6. Repeat the build.
7. Compare checksums and investigate differences if any.

Example:

```bash
sha256sum build/libs/my-app.jar
```

On Windows PowerShell:

```powershell
Get-FileHash build/libs/my-app.jar -Algorithm SHA256
```

If the hashes match, the two files are byte-for-byte identical according to the hash algorithm used, with negligible collision probability. If the hashes differ, do not immediately conclude the build is broken; inspect archive contents, timestamps, metadata, and generated files to locate the source of divergence.

A build is only confirmed repeatable within the scope of the tested inputs and environments. It does not automatically prove every machine, operating system, or future build will yield identical results.

## 16. Controlled Version Change Process

You should not pin versions and never update them. Tools and libraries must be upgraded to receive security patches, bug fixes, and new platform support.

What matters is upgrading intentionally:

```mermaid
flowchart TD
    A["Select component to upgrade"] --> B["Read release notes and compatibility requirements"]
    B --> C["Create a dedicated version change"]
    C --> D["Update wrapper, toolchain, plugin, or dependency"]
    D --> E["Update lock state/verification metadata if needed"]
    E --> F["Review dependency graph and diff"]
    F --> G["Run compile, tests, and package"]
    G --> H{"Result acceptable?"}
    H -->|No| I["Investigate or roll back"]
    H -->|Yes| J["Commit and record new environment"]
```

When updating, record:

- Old and new versions.
- Reason for upgrade.
- Relevant release notes or advisories.
- Transitive dependency changes.
- JDK/toolchain changes.
- Test and build results.
- Remaining risks.

Do not mix multiple large unrelated changes into one commit. If the build fails, a smaller change scope makes finding the root cause easier.

## 17. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Developer machine builds, CI fails | Different JDK or build tool used | Use wrapper and pin JDK/toolchain |
| Same commit, different dependency versions | Dynamic versions, SNAPSHOTs, or unlocked graph | Use explicit versions, BOM/constraints, and lockfiles |
| Plugins behave differently across machines | Plugin versions not explicitly declared | Pin plugin versions in Gradle or Maven |
| Same wrapper, build still differs | Different JDK, OS, environment, or repositories | Record and control remaining inputs |
| Dependency version pinned, JAR still changes | Transitive dependencies or mutable artifacts changed | Inspect graph, locking, and verification |
| Toolchain auto-downloads JDK offline | Required JDK not provisioned | Pre-install the right JDK or prepare toolchain cache |
| Artifact hash differs though tests pass | Timestamps, file order, or generated metadata differ | Normalize archives and generation inputs |
| Maven modules use different plugin versions | Parent POM does not manage plugins centrally | Use `pluginManagement` and declare plugins to run |
| Gradle subprojects use separate repositories | Repositories declared across modules | Centralize repository policy in settings when appropriate |
| Build requires network even in offline mode | Custom task or subprocess accesses network directly | Control tasks and supply data locally |

## 18. Sample Configuration for a Gradle Project

A concise example illustrating how wrapper, toolchain, release, plugins, dependencies, and locking fit together.

File `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.3'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass = 'com.example.Main'
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

Items to manage alongside the repository:

- Gradle Wrapper scripts and distribution URL.
- Build scripts.
- Version catalog if used.
- `gradle.lockfile` after generating lock state.
- `gradle/verification-metadata.xml` if dependency verification is enabled.
- CI configuration and JDK requirements.

The example above does not pin every detail of the OS or JDK patch level. CI must still select the JDK distribution and runner environment according to project policy.

## 19. Sample Configuration for a Maven Project

Minimal POM example:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This configuration demonstrates pinning Java release, direct dependencies, plugins, and timestamps for archive plugins supporting the property. Real projects also need the Maven Wrapper, parent POM/BOM, repository policies, JDK provisioning, and other lifecycle plugins used.

## 20. Checklist for a Repeatable Build

Before declaring a build environment pinned, the team can review:

- [ ] Repository has a Maven Wrapper or Gradle Wrapper.
- [ ] Wrapper distribution URL points to a specific version.
- [ ] Wrapper scripts and configuration are committed.
- [ ] Build runtime JDK is documented.
- [ ] Compiler JDK/toolchain is configured.
- [ ] Target Java release is defined.
- [ ] Key plugins have explicit versions.
- [ ] Direct dependencies have explicit versions or a clear version policy.
- [ ] Transitive dependencies are controlled via BOM, constraints, or appropriate locking.
- [ ] Dynamic versions or SNAPSHOTs are not used in release artifacts without justification.
- [ ] Repositories and mirrors are controlled.
- [ ] Artifact checksums or signatures are verified when needed.
- [ ] CI runner/image and environment variables are managed.
- [ ] Custom tasks do not depend on unspecified external data.
- [ ] Archives are normalized if byte-for-byte reproducibility is needed.
- [ ] Build can be re-run from a clean commit and artifacts compared.

This checklist helps spot missing inputs. A project should only claim the level of repeatability matching the environments and conditions actually verified.

## 21. Key Takeaways

- Repeatable builds require controlling source, build tool, JDK, plugins, dependencies, and environment.
- Maven Wrapper and Gradle Wrapper pin the build tool version, not automatically the JDK.
- The JDK running the build and the JDK/toolchain used for compilation can differ.
- Java toolchain selects the JDK; target release controls language level, bytecode, and Java SE APIs.
- Plugins are part of build logic and need explicit versions.
- Direct dependencies need explicit versions or clear policies; transitive dependencies must be controlled via BOM, constraints, or appropriate lock state.
- Gradle dependency locking records resolved versions; Maven commonly uses BOMs, `dependencyManagement`, Enforcer, and dependency trees.
- Repositories, artifact checksums, and distribution sources also affect build reliability.
- CI must control JDK, runner image, OS, locale, timezone, and environment variables.
- Byte-for-byte reproducibility additionally requires normalizing timestamps, archive order, and generated data.
- Pinning versions does not mean stopping upgrades; upgrade in a controlled manner and re-test.

## 22. Self-Check

1. What is a repeatable build?
2. How does a repeatable build differ from a byte-for-byte reproducible build?
3. Why is a wrapper not enough to pin the entire build environment?
4. How does the JDK running Gradle/Maven differ from the Java toolchain?
5. Why should `javac --release` or the corresponding release setting be used?
6. How can plugin versions affect build results?
7. How do BOMs and version catalogs help manage library versions?
8. Which part of the dependency graph does dependency locking control?
9. Why must repositories and artifact checksums also be controlled?
10. Which environmental inputs can cause artifacts to differ even when the source commit does not change?
11. Why does an offline build not by itself prove a build is hermetic?
12. How do you compare two artifacts produced from the same commit?

When you can pin the build tool, JDK, plugins, dependencies, and environment, and verify artifacts recreated from the same inputs, you have the foundation for building a repeatable Java build process.
