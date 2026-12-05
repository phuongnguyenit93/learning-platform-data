# Pinning Versions for Reproducible Models in CI

Spring Modulith builds the application module model from the packages, classes, and dependencies the application sees on the classpath. The same source code using different versions of Spring Modulith, Spring Boot, libraries, or the JDK can produce different analysis results and architectural documentation. Therefore, for CI to produce the same model across runs, teams need to control direct versions, transitive versions, and the build environment.

The goal of this lesson is to establish a reproducible version set: using a BOM to synchronize Spring Modulith artifacts, locking resolved dependencies, pinning build tools and the JDK, and running architectural checks against that exact configuration. Upgrades are still necessary, but they should be deliberate and reviewable changes.

## 1. Why Do Versions Affect the Application Module Model?

`ApplicationModules.of(ShopApplication.class)` analyzes the application from the classes and dependencies provided by the build. The model is used to detect modules, API packages, named interfaces, cross-module dependencies, event listeners, and related structures.

Results can change when:

- A Spring Modulith version changes module detection logic, dependency types, or verification rules.
- A Spring Framework or Spring Boot version changes APIs, annotations, or how beans used by the application are registered.
- A transitive dependency is upgraded and introduces additional types, annotations, or listeners onto the classpath.
- The JDK, compiler, or build plugin version changes how classes are compiled and packaged.
- Component scanning, test runtime configuration, or a source set's dependencies change.

Consequently, model reproducibility requires controlling multiple layers:

| Layer to pin | Examples | Impact if left unpinned |
|---|---|---|
| Spring Modulith release train | `spring-modulith-core`, `spring-modulith-starter-test`, `spring-modulith-docs` | APIs and analysis rules may diverge. |
| Spring platform | Spring Boot and Spring Framework | Changes to APIs, metadata, and integrations. |
| Transitive dependencies | ArchUnit, jMolecules, and other runtime libraries | Classpath and structure detection results can change. |
| Build tools and plugins | Gradle/Maven, compiler, test plugins | Resolution, compilation, and test execution can differ. |
| JDK | JDK distribution and version used in CI | Differences in compiler, runtime, and toolchain. |

A diagram or report generated from the model is only reproducible when source code, the dependency graph, configuration, and the build environment are controlled tightly enough.

## 2. Using a BOM to Synchronize Spring Modulith Artifacts

Spring Modulith publishes multiple artifacts under the same release train. If each artifact declares its own version, a project can accidentally mix incompatible versions. A BOM (`Bill of Materials`) supplies a centrally managed, consistent set of versions.

With Maven, import `spring-modulith-bom` in `dependencyManagement`. The following example illustrates the structure; version `1.4.0` is merely an illustrative milestone—choose a release compatible with your project's Spring Boot version per the official compatibility matrix:

```xml
<properties>
    <java.version>21</java.version>
    <spring-modulith.version>1.4.0</spring-modulith.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

When the BOM manages versions, dependencies do not need to repeat version numbers. If you need to add `spring-modulith-docs` or another starter, let the BOM manage that artifact's version as well. Do not place artifacts from the same release train on different versions without a verified compatibility reason.

With Gradle, you can import the BOM via a native platform:

```kotlin
val springModulithVersion = "1.4.0" // Illustrative version; choose one compatible with Spring Boot.

dependencies {
    implementation(platform(
        "org.springframework.modulith:spring-modulith-bom:$springModulithVersion"
    ))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

A BOM only manages dependencies included in that BOM. Libraries outside the Spring Modulith release train and build plugins still need to be managed via dependency management, a version catalog, or explicit version declarations.

## 3. Selecting Compatible Versions Before Locking

Do not pick a version simply because it is the latest. Before upgrading, determine:

1. The Spring Boot and Spring Framework versions the application uses.
2. The Spring Modulith release train that supports that Spring platform.
3. The minimum JDK version and the JDK version CI will run.
4. Which starters and integration modules the application actually needs.
5. Any API or architectural rule changes that could affect `verify()` results.

Once a compatible release is selected, record the version as a concrete value in a property or version catalog. Avoid floating declarations such as `1.+`, `latest.release`, version ranges, or `SNAPSHOT` in pipelines requiring stable results. Such declarations allow the same commit to resolve different dependencies at different times.

## 4. Locking Resolved Dependencies in Gradle

A BOM aligns managed versions, yet a dependency can pull in many transitive libraries. Gradle dependency locking records the actual resolved versions for each configuration so subsequent builds use the same set of versions.

In `build.gradle.kts`, enable locking for all configurations:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After configuring dependencies, run the required tasks with `--write-locks`:

```bash
./gradlew test --write-locks
```

Gradle writes the lock state, typically in `gradle.lockfile`. Run tasks corresponding to the configurations the project needs—such as tests, integration tests, or documentation tasks—so those configurations' dependencies are resolved and captured in the lock state. Commit the lockfile alongside build script changes.

During normal CI runs, do not pass `--write-locks`. CI uses the reviewed lock state committed in the repository. When intentionally changing dependencies, update the lockfile with `--write-locks`, inspect the diff, and commit the change along with the upgrade rationale.

Locking pins the resolved versions. It does not verify whether downloaded JAR files match the exact artifact contents trusted by the team. For projects that also need artifact integrity verification, additionally use Gradle dependency verification.

## 5. Verifying Dependency Checksums in Gradle

Gradle dependency verification stores trusted checksums or signatures in `gradle/verification-metadata.xml`. You can generate initial metadata with:

```bash
./gradlew --write-verification-metadata sha256 build
```

This command resolves dependencies for the executed tasks and records SHA-256 checksums. Review artifact origins and checksums before accepting the metadata; do not blindly trust every checksum just because the command generated the file. Commit `gradle/verification-metadata.xml` so CI verifies artifacts on subsequent builds.

The two mechanisms serve different purposes:

| Mechanism | What does it protect? |
|---|---|
| Dependency locking (`gradle.lockfile`) | Resolved versions per configuration. |
| Dependency verification (`verification-metadata.xml`) | Downloaded artifact contents match trusted checksums or signatures. |

For plugin dependencies, declare explicit plugin versions in `plugins {}` or `pluginManagement` inside `settings.gradle(.kts)`. Do not assume application dependency locking automatically replaces pinning every build plugin's version.

## 6. Managing Versions in Maven

Maven does not have a built-in dependency lockfile mechanism equivalent to Gradle dependency locking in core. The standard approach is importing BOMs, declaring explicit plugin versions, and using Maven Enforcer to catch dependency conflicts or unmet environment requirements.

Example Enforcer configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.5.0</version>
            <executions>
                <execution>
                    <id>enforce-build-environment</id>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <requireJavaVersion>
                                <version>[21,22)</version>
                            </requireJavaVersion>
                            <dependencyConvergence/>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The `3.5.0` plugin version in the example also needs to be managed as a fixed version. `dependencyConvergence` detects cases where the same artifact appears with multiple versions in the dependency graph. The `requireJavaVersion` rule checks the major version against the declared range; for stricter reproducibility, CI still needs to use the same JDK distribution and patch version.

With the Maven Wrapper, commit the wrapper files and pin the Maven distribution in `.mvn/wrapper/maven-wrapper.properties`. You can declare the distribution checksum if supported by your wrapper version:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=<verified-maven-package-sha256>
```

The checksum value in the example is a placeholder for the real checksum obtained from a trusted distribution source. Never copy fake strings or skip checksum checks in high-reliability pipelines. Pin Maven plugin versions in `build/plugins` or `pluginManagement`; do not rely on default versions that can shift across environments or parent POMs.

To inspect the actual dependency graph resolved by Maven, use `mvnw dependency:tree`. Note that this command helps inspect and review the graph; it does not create a lockfile or lock all transitive dependencies.

## 7. Pinning Build Tools, Plugins, and the JDK

Even with application dependencies locked, builds can still vary if Gradle, Maven, the compiler, or test plugins change. Therefore, manage the following:

**Gradle:** commit the Gradle Wrapper and specify a concrete distribution version in `gradle/wrapper/gradle-wrapper.properties`. Declare `distributionSha256Sum` to verify the Gradle archive. Pin versions of the Spring Boot Gradle plugin, dependency management plugin, and other plugins in `plugins {}` or `pluginManagement`.

**Maven:** commit the Maven Wrapper, pin `distributionUrl`, set the distribution checksum where supported, and declare versions for build plugins such as compiler, surefire, enforcer, and the Spring Boot Maven plugin.

**JDK:** use a Java toolchain to declare the language version. Gradle example:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

With Maven, declare `maven.compiler.release` so the compiler emits bytecode targeting the intended Java release:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Toolchains or `maven.compiler.release` standardize the target Java version, yet they do not pin the JDK distribution or runtime patch level. CI should select the same pinned container image or JDK installation instead of using floating environment tags.

## 8. Running Module Checks in CI

After locking dependencies and build tools, run architectural checks on the exact classpath the application uses. A simple test can verify the module model:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModuleModelShouldBeValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With Gradle, CI can run:

```bash
./gradlew clean test
```

With the Maven Wrapper:

```bash
./mvnw clean verify
```

Architecture tests must reside in the source set and task that CI actually executes. If the test only lives in a separate integration test task, the pipeline must invoke that task; running `test` alone will not guarantee the test was executed.

A pipeline can follow this sequence:

```mermaid
flowchart TD
    A[Check out source and lockfile] --> B[Select pinned JDK and build tool]
    B --> C[Resolve dependencies via BOM and lock state]
    C --> D[Verify artifact checksums]
    D --> E[Compile and run tests]
    E --> F["ApplicationModules.verify()"]
    F --> G[Generate docs if pipeline requires]
    G --> H[Review results and store artifacts]
```

Dependency caching in CI can reduce download and resolution time, but caching does not replace lockfiles, checksums, or wrappers. The build must still verify that the dependency graph and artifacts conform to the committed configuration.

## 9. Controlled Upgrade Process

When upgrading Spring Modulith or Spring Boot, treat it as a change that impacts the model:

1. Select a compatible version pair using release documentation and the compatibility matrix.
2. Update the BOM or central version property; do not upgrade individual Modulith artifacts piecemeal.
3. Update the lockfile if using Gradle and review the entire transitive dependency diff.
4. Update checksum verification metadata once new artifacts are verified.
5. Run tests and `ApplicationModules.verify()` on the pinned JDK, wrapper, and CI image.
6. Regenerate diagrams or Module Canvases if the project tracks those docs in the repository.
7. Review changes in the dependency graph, architectural violations, and generated documentation before merging.

If the model changes after a version upgrade, determine whether the change came from source code, the dependency graph, new analysis rules, or build configuration. Never accept a differing result merely because the pipeline still passed; architectural changes must be understood and reviewed.

## 10. Common Mistakes When Pinning Versions

| Mistake | Consequence | Resolution |
|---|---|---|
| Declaring individual versions per Spring Modulith artifact | Risk of mixing artifacts from different release trains | Use `spring-modulith-bom`. |
| Using `1.+`, `LATEST`, version ranges, or `SNAPSHOT` | Same commit may resolve different versions over time | Pin a concrete release. |
| Locking only direct dependencies | Transitive dependencies can still shift | Use Gradle dependency locking or inspect Maven's graph with Enforcer and version management practices. |
| Having a lockfile without updating it on dependency changes | CI fails or uses stale lock state | Update the lock state intentionally and review the diff. |
| Having a lockfile without verifying checksums | Artifacts may differ from trusted contents | Use Gradle dependency verification or an equivalent artifact verification mechanism. |
| Pinning libraries while leaving build plugins floating | Builds can differ despite identical application dependencies | Pin plugins and build tools via wrappers. |
| Pinning only the Java release | Local machines and CI may use different JDK patches | Pin the JDK distribution and patch in CI. |
| Upgrading Spring Modulith without reviewing the model | Module detection or dependency rules may shift unnoticed | Run architecture tests and review generated documentation. |

## 11. Self-Assessing a CI Configuration

A project using Gradle has imported the Spring Modulith BOM, enabled `lockAllConfigurations()`, and committed `gradle.lockfile`. However, CI still uses `gradle:latest`, a JDK image tag `21` without a pinned patch, and has no dependency verification metadata. This configuration is not sufficiently reproducible: dependency versions are locked, yet the build tool and JDK environment still float, and artifact checksums remain unverified.

To complete it, the team needs to use the Gradle Wrapper with a specific distribution version and checksum, pin plugins, pick a fixed JDK image, generate and review `gradle/verification-metadata.xml`, and run full architectural tests. When upgrading, update the BOM, lockfile, and checksums in one reviewable change.

## References

- [Spring Modulith – Reference Documentation](https://docs.spring.io/spring-modulith/reference/)
- [Spring Modulith – Getting Started](https://docs.spring.io/spring-modulith/reference/getting-started.html)
- [Spring Boot – Dependency Versions](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Gradle – Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle – Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Maven – Dependency Management](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
