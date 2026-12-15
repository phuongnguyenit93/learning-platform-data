# Pinning Dependency, Plugin, and Annotation Processor Versions

A Java build can produce different results between a developer's machine and CI even when the source code has not changed. The cause often lies in inputs external to the source code: direct libraries, transitive dependencies, build tool plugins, annotation processors, the JDK version, or Gradle/Maven itself. If a build resolves the latest version dynamically at run time, a build today may pull a different set of components than a build tomorrow.

For a Java 26 project, these inputs must be explicitly controlled. The goal is for the team to know exactly which components the build uses, reproduce results, update intentionally, and verify artifact provenance. This article focuses on current practices with Gradle and Maven; configurations using JDK 26 must be cross-checked against each build tool's and plugin's compatibility matrix.

## 1. Distinguishing What Needs to Be Pinned

| Component | Examples | How to Control |
|---|---|---|
| Build JDK | JDK 26 from a specific vendor and update | Java toolchain, Maven toolchains, or CI image with a pinned digest |
| Build tool | Gradle or Maven | Gradle Wrapper or Maven Wrapper, distribution URL and checksum |
| Application dependencies | HTTP, JSON, logging, test libraries | Version catalog/BOM, dependency constraints, and dependency locking or dependency management |
| Transitive dependencies | Libraries pulled in by direct dependencies | Lock the entire graph, BOM, check conflicts, and inspect dependency tree |
| Build plugins | Java, code quality, packaging, framework plugins | Declare explicit ID and version; control repositories and artifacts |
| Annotation processors | Code generators driven by annotations | Declare separately on processor path/configuration, pin versions, and allow only needed processors |
| Artifact contents | Downloaded JARs, ZIPs, POM metadata, or plugins | Verify SHA-256 and signatures when available; trust only verified release sources |

These mechanisms complement one another. **Version declarations** express the intended versions; **dependency locking** records the actual resolved versions; **dependency verification** checks the contents of downloaded artifacts. They answer three different questions and should be used together.

## 2. General Rules for Version Management

### Pin Explicit Versions

In release builds, avoid declarations whose resolution can change over time:

- Gradle: `1.+`, `latest.release`, version ranges, or dependencies marked changing.
- Maven: version ranges, `LATEST`, `RELEASE`, and `SNAPSHOT` dependencies used as release inputs.
- Plugins: never omit versions for third-party plugins and never use dynamic versions.

For example, `com.example:client:4.2.1` states the intended version far more clearly than `com.example:client:4.+`. Nor does a `SNAPSHOT` coordinate guarantee immutable content: a repository can replace the JAR at the same coordinate. For reproducible builds, use published release versions and repositories with immutable artifact policies.

Not every library needs its version number repeated in every module. Centralize versions in one place using a BOM or version catalog, then use locking to pin the resolved result including transitive dependencies.

### Declare Dependencies That Source Code Uses Directly

If your source code imports a library, declare that library directly. Do not rely on another dependency happening to pull it in transitively. When an intermediate dependency changes or drops a transitive dependency, your build will not silently lose a library your source code uses.

### Pin the JDK and Build Tool Environment

Gradle Wrapper and Maven Wrapper keep the team on the same build tool version. They do not automatically guarantee that every machine uses the same JDK patch, vendor, OS, or environment variables. Pin the JDK in CI using a digest-pinned image or explicit JDK provisioning step; also configure the toolchain and Java release level in the build.

For Gradle, the current compatibility matrix notes Gradle 9.4.0 as the minimum version supporting running Gradle on JDK 26 and using JDK 26 as a toolchain. Choose a newer stable Gradle release if compatible with your plugins, and pin that exact version in the Wrapper. Do not assume all older plugins are compatible simply because Gradle supports JDK 26.

## 3. Practices with Gradle

### 3.1. Centralized Dependency and Plugin Declarations

A Gradle Version Catalog at `gradle/libs.versions.toml` manages library and plugin versions in one place. Kotlin DSL example:

```toml
# gradle/libs.versions.toml
[versions]
json = "2.4.0" # Example: replace with a release approved by the project
processor = "1.8.0"
quality-plugin = "2.1.0"

[libraries]
json = { module = "com.example:json-client", version.ref = "json" }
my-annotations = { module = "com.example:my-annotations", version.ref = "processor" }
my-processor = { module = "com.example:my-processor", version.ref = "processor" }

[plugins]
quality = { id = "com.example.quality", version.ref = "quality-plugin" }
```

Version numbers in the example illustrate TOML structure only; replace them with actual release versions verified for compatibility and approved by the project. In `build.gradle.kts`:

```kotlin
plugins {
    java
    alias(libs.plugins.quality)
}

dependencies {
    implementation(libs.json)

    // Processor resides on the annotation processing classpath only.
    annotationProcessor(libs.my.processor)
    testAnnotationProcessor(libs.my.processor)
}
```

If multiple modules share plugins, you can declare plugin versions once in `pluginManagement { plugins { ... } }` inside `settings.gradle.kts`, or declare plugins in the root build with `apply false` and apply them as needed per module. Use `plugins {}` and `pluginManagement {}` to manage plugins using the current mechanism. `buildscript { dependencies { classpath(...) } }` and `apply(plugin = ...)` are legacy ways to apply plugins; keep them only when a specific integration genuinely requires them.

A Version Catalog centralizes declared versions, but by itself does not enforce the final selected version during conflict resolution. Therefore, do not treat `libs.versions.toml` as a lockfile. Combine it with platforms/BOMs, dependency constraints, and dependency locking.

### 3.2. Pinning the Compilation JDK

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(26))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(26)
}
```

The Java toolchain selects the JDK used by toolchain-aware Java tasks. `options.release` constrains Java language, bytecode, and APIs to release 26. These two configurations serve different purposes: the toolchain selects the compiler/JDK; `release` defines the Java platform the source code is allowed to use. A language-version toolchain does not necessarily pin the exact JDK vendor and patch number, so CI must still provide a well-defined JDK 26.

### 3.3. Enabling Dependency Locking

Add to `build.gradle.kts` in each project that needs locking:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}

configurations.configureEach {
    resolutionStrategy {
        failOnDynamicVersions()
        failOnChangingVersions()
    }
}
```

`lockAllConfigurations()` enables locking for resolvable configurations, including configurations such as `runtimeClasspath`, `testRuntimeClasspath`, and `annotationProcessor`. After configuring, run tasks that actually resolve the configurations to be locked, for example:

```bash
./gradlew build --write-locks
```

Gradle writes the resolved dependency state into `gradle.lockfile` in each project. Commit the lockfiles into source control. In multi-project builds, ensure the executed tasks cover all needed modules and variants; running a `dependencies` command at the root may resolve only the root project rather than automatically covering every subproject.

Dependency locking here manages project dependency configurations; do not assume it automatically pins plugin versions requested in `plugins {}`. Declare plugin versions explicitly via a Version Catalog or `pluginManagement`, and use dependency verification to verify plugin and related artifacts.

When upgrading a direct version or updating a BOM, update locks intentionally with `--write-locks`, inspect the lockfile diff, and re-run checks. Do not edit lockfiles by hand. If a build reports that a declared version does not match the lock state, identify which dependency needs updating and regenerate the lock state in a controlled manner.

### 3.4. Verifying Artifact Contents

Dependency locking verifies versions, yet the same coordinate can still be served by a repository with different contents. Gradle Dependency Verification adds checksum or signature checks for artifacts and metadata. Generate initial metadata with:

```bash
./gradlew --write-verification-metadata sha256 build
```

Gradle generates `gradle/verification-metadata.xml`. Before committing this file, inspect every new dependency and cross-check checksums/signatures against a trusted release source. If publishers provide PGP signatures and a trusted key-verification process exists, you can generate metadata with `sha256,pgp`. Do not blindly trust a checksum simply because it was generated from the very download being verified; bootstrapping metadata requires an independent trust source.

Once the metadata file is committed to the repository, Gradle automatically verifies dependencies in subsequent builds. This mechanism applies to plugin artifacts as well. When upgrading versions, update verification metadata alongside the dependency change and review the diff as part of the update workflow.

### 3.5. Inspecting the Dependency Graph

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency json-client --configuration runtimeClasspath
./gradlew build
```

The `dependencies` command displays the dependency tree; `dependencyInsight` explains why a version was selected and which component pulled it into the graph. Also inspect the annotation processor configuration when needed. This helps catch transitive versions bumped by conflict resolution, duplicate libraries serving the same role, or dependencies that are no longer required.

## 4. Practices with Maven

### 4.1. Managing Dependencies with `dependencyManagement` and BOMs

In Maven, `dependencyManagement` centralizes dependency versions for child modules and transitive dependencies. A BOM is a POM dedicated to describing a compatible set of versions; import a BOM using `import` scope inside `dependencyManagement`:

```xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <maven-compiler-plugin.version>3.16.0</maven-compiler-plugin.version>
    <platform-bom.version>REPLACE_WITH_APPROVED_RELEASE</platform-bom.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>${platform-bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>json-client</artifactId>
        <!-- Version inherited from imported BOM. -->
    </dependency>
</dependencies>
```

Replace placeholder values with real coordinates and BOM versions. If no suitable BOM exists, declare each managed dependency in `dependencyManagement`. A BOM aligns libraries within the same ecosystem; you still need to check dependencies outside the BOM.

Maven `dependencyManagement` manages project dependencies, not transitive dependencies of Maven plugins. Plugin versions and plugin dependency versions are a separate scope.

### 4.2. Pinning Plugin Versions

Declare plugin versions in `build/pluginManagement` of the parent or root POM. Modules that need a plugin declare it under `build/plugins`; the managed version is applied automatically:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven-compiler-plugin.version}</version>
                <configuration>
                    <release>26</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.7.0</version>
            </plugin>
        </plugins>
    </pluginManagement>

    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

`maven-compiler-plugin.version` must be defined in `properties` with a specific release version verified to support JDK 26; do not leave this property blank or use a version range. `pluginManagement` defines default configuration and versions, while `plugins` activates the plugin in the build. Do not confuse `dependencyManagement` with `pluginManagement`.

### 4.3. Pinning the JDK and Maven Wrapper

`maven.compiler.release` sets the Java level accepted by the compiler and the generated bytecode level. It does not choose the JDK installed on the machine. If a project needs to ensure the compiler comes from a specific JDK, use Maven Toolchains and configure CI to provision the exact JDK 26; run `mvnw -v` to check which JDK Maven is running on.

Commit the Maven Wrapper (`mvnw`, `mvnw.cmd`, and `.mvn/wrapper`) so everyone invokes the same Maven distribution. In `.mvn/wrapper/maven-wrapper.properties`, pin a specific distribution URL and a verified SHA-256 checksum:

```properties
distributionUrl=https\://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.10.2/apache-maven-3.10.2-bin.zip
distributionSha256Sum=REPLACE_WITH_VERIFIED_SHA256
```

Maven 3.10.2 is the current GA release at the time of this update (27-11-2026). Maven 4.0.0-rc-7 remains a preview release and Apache does not yet recommend it for production; therefore the example selects the stable Maven 3 line. Check the Maven download page before each Wrapper upgrade to pick the latest GA release compatible with the project. Maven Wrapper supports `distributionSha256Sum`; compatible Wrapper versions also support `wrapperSha256Sum` to verify the wrapper JAR itself. Apache release pages publish SHA-512 checksums and signatures; verify the release signature/checksum from Apache, then supply the verified SHA-256 to the Wrapper property. Do not compute a checksum from an unverified download.

### 4.4. Checking Dependency Conflicts

Maven uses mediation to choose a transitive dependency when multiple paths bring in different versions. To detect conflicts instead of silently accepting the mediated version, enable the Maven Enforcer `dependencyConvergence` rule:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <executions>
        <execution>
            <id>enforce-dependency-convergence</id>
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

Place this configuration in `build/plugins` and manage the Enforcer version in `pluginManagement` as in the previous example. When the rule reports a conflict, inspect each dependency path, then adjust the BOM or `dependencyManagement`, upgrade the parent dependency, or exclude a transitive dependency if there is a clear compatibility rationale. Do not add exclusions solely to make the build green without checking affected functionality.

`dependencyConvergence` checks that paths to the same dependency coordinate use the same version. It is not a lockfile, does not pin every aspect of the graph, and does not verify JAR checksums. You still need explicit version declarations, BOMs, plugin pinning, the Wrapper, and artifact source verification.

Inspect the graph and effective POM after Maven merges parents, profiles, and plugin management using:

```bash
./mvnw dependency:tree
./mvnw help:effective-pom
./mvnw verify
```

`dependency:tree` shows direct and transitive dependencies; `help:effective-pom` shows the actual versions and configurations after applying parents and profiles. Run these with the same profiles and properties as CI so the results reflect the release build.

## 5. Declaring Annotation Processors Explicitly

An annotation processor is a program that runs during compilation to inspect annotations and optionally generate source code or resources. Examples include processors generating metamodels, mappers, or boilerplate helpers. Because processors execute code during the build, they require the same trust level as build plugins: versions must be pinned, provenance checked, and execution restricted to approved processors.

Since JDK 23, `javac` no longer automatically runs every annotation processor found on the classpath unless the build explicitly requests annotation processing. This change prevents a dependency from inadvertently bringing along an unwanted processor and executing it during compilation. On JDK 26, declare processors explicitly rather than relying on legacy auto-discovery.

### Gradle

Add processors to `annotationProcessor` and `testAnnotationProcessor` as needed for each source set. If source code also needs annotation APIs at compile time, declare those APIs in `compileOnly` or an appropriate configuration; do not ship the processor implementation in the application runtime without reason.

```kotlin
dependencies {
    compileOnly(libs.my.annotations)
    annotationProcessor(libs.my.processor)

    testCompileOnly(libs.my.annotations)
    testAnnotationProcessor(libs.my.processor)
}
```

Add only necessary processors to the annotation processing configuration. Dependency locking records the versions of this configuration when `lockAllConfigurations()` is enabled and the configuration is resolved. Do not add untrusted processors to `implementation` expecting the compiler to discover them automatically.

### Maven 3 with Maven Compiler Plugin 3.x

With the current GA Maven line and Compiler Plugin 3.x, use `annotationProcessorPaths` to separate processors from the application dependency classpath. You can explicitly list allowed processor class names:

```xml
<configuration>
    <annotationProcessors>
        <annotationProcessor>com.example.codegen.MyProcessor</annotationProcessor>
    </annotationProcessors>
    <annotationProcessorPaths>
        <path>
            <groupId>com.example</groupId>
            <artifactId>my-processor</artifactId>
            <version>${my-processor.version}</version>
        </path>
    </annotationProcessorPaths>
</configuration>
```

Place this configuration inside the version-pinned `maven-compiler-plugin` plugin. At the time of this update, Maven Compiler Plugin 3.16.0 is the current 3.x release. Maven 4 and Compiler Plugin 4.x remain in preview/beta, so do not use the 4.x branch's new processor declaration style as a foundation for production builds requiring stability. Avoid enabling `<proc>full</proc>` just to scan the entire classpath: doing so can activate hidden or unapproved processors.

## 6. Safe Version Upgrade Workflow

When upgrading a dependency, plugin, or processor, follow these steps in order:

1. **Identify the reason for upgrading.** For example, a security patch, bug fix, JDK 26 support, or a new feature. Check release notes, JDK support policy, and minimum requirements of parent dependencies.
2. **Choose an explicit release version.** Prefer a supported stable release. Check compatibility across libraries, plugins, annotation processors, build tools, and JDK 26.
3. **Update the version management source.** Update the version catalog or BOM/`dependencyManagement`; for plugins, update the plugin catalog/`pluginManagement` or Maven's `pluginManagement`; for processors, update the appropriate configuration or processor dependency.
4. **Resolve and inspect the graph.** Use Gradle's `dependencyInsight`/`dependencies` or Maven's `dependency:tree`/`effective-pom` to understand transitive changes and conflicts.
5. **Update locks and verification.** For Gradle, regenerate lock state and verification metadata, then review the diff. For Maven, update the BOM and managed versions, verify convergence, and validate Wrapper/artifact checksums per your organization's repository process.
6. **Run verification on the pinned JDK 26.** Run a clean build, tests, packaging checks, and smoke tests. If a processor changed, confirm generated code is updated and no longer relies on stale outputs in the build directory.
7. **Record the change.** Commit the build scripts, lockfiles, verification metadata, Wrapper, and related configuration files together. Document the reason for the upgrade so it can be evaluated again later.

## 7. Checklist for Java 26 Builds

- [ ] JDK 26 and build tool are explicitly selected; the Wrapper pins a specific distribution.
- [ ] Build tools/plugins have been verified compatible with JDK 26 against official documentation.
- [ ] Direct dependencies have explicit versions or are managed via a BOM/version catalog.
- [ ] No dynamic versions, version ranges, or `SNAPSHOT`s are used in release builds.
- [ ] Transitive dependencies are checked; Gradle has lock state or Maven has BOMs and appropriate convergence checks.
- [ ] Build plugins have their own pinned versions; application dependency management is not confused with plugin dependencies.
- [ ] Annotation processors are declared separately, version-pinned, and restricted to approved processors.
- [ ] Artifacts and distributions are verified with checksums/signatures from trusted sources.
- [ ] CI performs clean builds and tests on the designated JDK; lockfile/verification diffs are reviewed on upgrades.

There is no single version number suitable for every project. Choose a supported release compatible with JDK 26 and your project ecosystem at the time of upgrade, then pin that exact choice in configuration and source control.

## References

- [Gradle: Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle: Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle: Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle: Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle: Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle: Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Maven: Introduction to the Dependency Mechanism and BOMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven: Annotation Processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Maven Enforcer: Dependency Convergence](https://maven.apache.org/components/enforcer/enforcer-rules/dependencyConvergence.html)
- [Apache Maven Wrapper: Checksum Verification](https://maven.apache.org/tools/wrapper/)
- [Apache Maven: Current Downloads and Release Status](https://maven.apache.org/download.cgi)
- [Apache Maven Compiler Plugin: Current Plugin Releases](https://maven.apache.org/plugins/)
- [JDK 26: The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
