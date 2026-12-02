# Pinning Plugin Versions and Checking Compatibility with Gradle and JDK

A Gradle project may build successfully today yet fail on another runner after a plugin is updated, the Gradle Wrapper changes, or the JDK running the build is no longer compatible. For JVM libraries released to Maven Central, this error can disrupt generating the POM, sources/Javadoc, signatures, or the deployment bundle.

For repeatable releases, a team must manage three versions simultaneously: **the Gradle version used to run the build, the JDK running Gradle, and the version of each external plugin**. In addition, you must define the JDK toolchain used to compile/test source code and the Java release that the artifact commits to supporting. These values are interrelated but not synonymous.

This lesson belongs to the **Publishing with Gradle** chapter, focusing on how to pin plugin versions, manage the Gradle Wrapper, verify plugin–Gradle–JDK compatibility, and set up checks before publishing a JVM library to Maven Central.

## 1. Distinguishing versions in a Gradle build

A pipeline may use multiple Java and Gradle versions for different purposes:

| Component | Role | Example |
|---|---|---|
| Gradle Wrapper version | Gradle version chosen by the project to run the build | Gradle 8.10.2 |
| Gradle runtime JDK | JDK running the Gradle daemon and build plugins | JDK 21 |
| Java toolchain | JDK selected for compile, test, or Javadoc tasks | JDK 21 |
| Java release/target | Bytecode and platform Java APIs the artifact is allowed to use | Java 17 |
| External plugin version | Version of plugins adding functionality to the build | Publishing plugin 0.30.0 |

For example: Gradle 8.10.2 runs on JDK 21, the Java toolchain also selects JDK 21, but the compiler uses release 17. In that case, Gradle and the compiler run using JDK 21, while the artifact is built against the Java 17 baseline if dependencies and source code satisfy it.

**Pinning a plugin version does not pin Gradle or the JDK.** Conversely, pinning the Gradle Wrapper does not automatically fix third-party plugin versions if the build script uses dynamic versions.

~~~mermaid
flowchart TD
    A["Gradle Wrapper version"] --> B["Gradle runtime on JDK"]
    B --> C["Resolve pinned plugin version"]
    C --> D["Plugins and build logic"]
    D --> E["Java toolchain for compile/test"]
    E --> F["Compiler release / bytecode baseline"]
    F --> G["Build, sign, and publish artifacts"]
~~~

When investigating errors, identify the exact version layer in conflict. For instance, daemon startup failures usually involve the Gradle runtime JDK; plugin resolution failures may involve plugin repositories or plugin markers; source compilation errors may involve the toolchain and Java release.

## 2. Core plugins and third-party plugins

Gradle has two common groups of plugins:

- **Core plugins** distributed with Gradle, such as `java`, `java-library`, `maven-publish`, and `signing`.
- **Third-party plugins** distributed via the Gradle Plugin Portal or other plugin repositories, such as plugins supporting metadata standardization, publishing, or dependency checking.

Core plugins are determined by the Gradle Wrapper version. When using the `plugins` DSL, a version is normally not declared for core plugins:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}
~~~

Third-party plugins require an explicit version:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "0.30.0"
}
~~~

Version `0.30.0` here is only an illustrative example of pinning an external plugin, not a recommendation to choose that version for every project. Before using it, check the documentation and release notes of that exact plugin version to confirm Gradle and JDK requirements and how it integrates with the Central Publishing Portal.

### 2.1. Why should dynamic versions not be used?

Declarations such as `latest.release`, `1.+`, or version ranges can cause the exact same commit to produce different build results over time. A new plugin version may change Gradle requirements, JDK requirements, configuration, or default behavior.

Example to avoid:

~~~kotlin
plugins {
    id("com.example.release-plugin") version "1.+"
}
~~~

Pin a concrete, reviewed version:

~~~kotlin
plugins {
    id("com.example.release-plugin") version "1.4.2"
}
~~~

The ID and version in the second example only illustrate syntax. When upgrading versions, update intentionally in a pull request, read release notes, run compatibility checks, and record the reason for the change.

### 2.2. A plugin version is not the library version

The plugin version determines the build tooling used. The library version is the artifact version declared by consumers via GAV. The two values have separate lifecycles:

- You can upgrade a publishing plugin without changing the library API.
- You can release a new library version without upgrading the plugin if the plugin still meets requirements.
- Do not automatically synchronize the plugin version with the library version merely because both appear in the build script.

Separating the two version types makes release notes, dependency updates, and rollbacks clearer.

## 3. Pinning plugins with the plugins DSL

With modern Gradle, `plugins {}` is the most direct and inspectable way to declare plugins. Example:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
    id("com.vanniktech.maven.publish") version "0.30.0"
}
~~~

Where:

- `java-library`, `maven-publish`, and `signing` are core plugins provided by Gradle.
- `com.vanniktech.maven.publish` is an example external plugin with a concrete version.
- The external plugin version is resolved when Gradle configures the build.

If a plugin is only needed for certain modules, declare it in the corresponding modules or use a convention plugin to centralize shared configuration. Avoid applying publishing plugins to all modules if only some modules are released publicly.

### 3.1. Declaring where to find plugins in settings

Plugin resolution repositories are configured in `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

`pluginManagement.repositories` is used to find plugin markers and plugin implementations. It differs from `repositories` in the project, which is used to find application/library dependencies.

If the organization uses a private plugin repository, declare that endpoint in `pluginManagement` per environment policy. For public builds, confirm that runners and consumer builds can reach the required repositories.

Do not place credentials inside repository URLs. Credentials for accessing private repositories should come from a secret store or protected environment configuration.

### 3.2. Understanding plugin markers and plugin implementations

When declaring a plugin by ID in `plugins {}`, Gradle typically looks up the corresponding plugin marker artifact, then resolves the implementation referenced by the marker. Therefore, a plugin might exist in a Maven repository yet fail to resolve if the plugin marker has not been published to that repository or mapping has not been configured.

If plugin resolution fails:

1. Check if the plugin ID is accurate.
2. Check if the pinned version exists.
3. Check `pluginManagement.repositories`.
4. Verify the repository contains the plugin marker or appropriate mapping configuration.
5. Check proxies, mirrors, and access permissions if the build runs inside a corporate network.

Do not immediately fall back to `buildscript` just to mask a repository resolution error. First identify how the plugin is distributed and its proper resolution mechanism.

## 4. Managing plugin versions with a Version Catalog

In multi-module projects, declaring versions across many build files can produce inconsistent values. Gradle Version Catalogs allow centralizing plugin aliases and versions in `gradle/libs.versions.toml`.

Example:

~~~toml
[versions]
maven-publish-plugin = "0.30.0"

[plugins]
maven-publish-convention = { id = "com.vanniktech.maven.publish", version.ref = "maven-publish-plugin" }
~~~

Modules use the alias:

~~~kotlin
plugins {
    alias(libs.plugins.maven.publish.convention)
}
~~~

The alias and version above illustrate centralized management. A project may choose other names according to its conventions.

### 4.1. Benefits of a Version Catalog

- A single place to manage shared plugin versions.
- Multiple modules can use the same alias.
- Pull requests upgrading a plugin clearly show the version change.
- Reduces the risk of module A and module B using two different publishing configurations.
- Aliases can be reused across multiple build scripts within the same build.

A Version Catalog does not automatically guarantee plugin compatibility. Centralized versions must still be checked against the project's Gradle Wrapper, JDK runtime, and toolchain.

### 4.2. When to use pluginManagement to manage versions?

`pluginManagement.plugins` in `settings.gradle.kts` can be used to set default versions for plugin IDs:

~~~kotlin
pluginManagement {
    plugins {
        id("com.example.release-plugin") version "1.4.2"
    }
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

Modules can apply the plugin without repeating the version:

~~~kotlin
plugins {
    id("com.example.release-plugin")
}
~~~

This is another way to centralize versions. Choose Version Catalog or `pluginManagement` based on build structure and project conventions; avoid specifying the same plugin version in multiple places with different values.

## 5. Pinning the Gradle Wrapper to control the build runtime

The Gradle Wrapper ensures every developer and CI runs the exact same Gradle version without relying on globally installed Gradle on the machine.

The `gradle/wrapper/gradle-wrapper.properties` file typically contains:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

The version in the URL is an example. The project must choose a tested Gradle version and commit the complete set of Wrapper files.

Do not commit only `gradle-wrapper.properties`; retain the Wrapper scripts and Wrapper JAR generated by Gradle's process. Never replace the Wrapper JAR with a file from an unknown source.

### 5.1. Verifying the Gradle distribution checksum

The Gradle Wrapper supports the `distributionSha256Sum` property. When using it, obtain the official checksum matching the exact distribution file from a trusted Gradle source:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<official SHA-256 of the exact distribution>
~~~

The value inside angle brackets is a placeholder to replace with the actual checksum; do not commit placeholders. The checksum verifies that the downloaded distribution matches the approved value.

### 5.2. Upgrading the Gradle Wrapper in a controlled manner

The Wrapper can be updated via a Gradle task:

~~~bash
./gradlew wrapper --gradle-version 8.10.2 --distribution-type bin
~~~

After running, review all changes under `gradle/wrapper/` and the Wrapper scripts. Next, run `./gradlew --version`, `help`, `check`, and local publish tasks to confirm the new build works.

Do not upgrade the Gradle Wrapper and publishing plugins simultaneously without good reason. If both change at once, when the build fails it becomes hard to isolate whether the cause belongs to Gradle or the plugin.

## 6. Gradle runtime JDK and Java toolchain are two different things

The Gradle daemon runs on a JDK. This JDK can be determined from the `JAVA_HOME` environment, `org.gradle.java.home` configuration, IDE, or runner settings. Build plugins also run inside Gradle's JVM environment, so they must be compatible with this JDK.

Java Toolchains allow choosing a JDK for compile/test/Javadoc tasks without necessarily changing the JDK running Gradle.

Example in `build.gradle.kts`:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

In this configuration:

- The Gradle runtime JDK is determined by the environment running Gradle.
- The toolchain selects JDK 21 for the corresponding Java tasks.
- The compiler uses `release=17`, generating bytecode and restricting platform Java APIs to Java 17.

If a library needs to support Java 17, setting toolchain 21 alone is not enough. You must configure `release` and test on an actual Java 17 runtime. Conversely, if the Gradle daemon cannot run on the chosen JDK, a compile toolchain cannot fix the daemon issue.

### 6.1. Determining which JDK Gradle is using

Run:

~~~bash
./gradlew --version
~~~

The output shows the Gradle version and JVM being used. If the result differs from the expected JDK, inspect:

- `JAVA_HOME` of the runner or shell;
- `org.gradle.java.home` in `gradle.properties`;
- JDK selected in the IDE;
- toolchain and task launcher configurations;
- environment variables of the service/agent running CI.

Do not infer the Gradle runtime JDK from `java.toolchain`. These two settings can differ.

### 6.2. Checking Gradle compatibility with JDK

Gradle maintains separate compatibility matrices for the JDK running Gradle and the JDK used as a toolchain. Some reference milestones:

| Java used to run Gradle | Minimum supported Gradle version |
|---|---:|
| Java 17 | Gradle 7.3 |
| Java 21 | Gradle 8.4 |

These milestones are reference information for the Java lines listed above. When upgrading the JDK or Gradle, check the official compatibility matrix of the chosen Gradle version, as newer releases may add or drop support.

If using a newer JDK than the Gradle Wrapper supports, Gradle may refuse to start or raise errors while executing build logic. Toolchains do not make an older Gradle daemon compatible with a newer JVM.

## 7. Checking plugin compatibility with Gradle and JDK

A third-party plugin has at least three constraint groups:

1. **Gradle API:** the plugin may require an API introduced only from a specific Gradle version.
2. **Java runtime:** bytecode and libraries used by the plugin must run on the Gradle daemon's JDK.
3. **Plugin dependencies:** the plugin's transitive libraries must also be compatible with Gradle/JDK and resolvable from configured repositories.

In addition, a plugin may have specific requirements regarding Kotlin DSL, Android Gradle Plugin, configuration cache, or other plugins in the build.

### 7.1. Reading compatibility info for the exact plugin version

Before upgrading a version:

- Read the plugin's release notes.
- Check the minimum Gradle version and minimum JDK if published by the author.
- Check breaking changes in extension/task configurations.
- Check whether the plugin supports Gradle configuration cache or build modes used by the project.
- Check known issues related to the project's JDK/toolchain.
- Confirm the plugin version is still maintained and comes from a trusted distribution source.

Do not take the requirements of the latest version to infer the requirements of the version currently in use. Also do not treat a passing build on a personal machine as proof that the plugin is compatible with every JDK/Gradle in CI.

### 7.2. Pinning plugins still requires checking transitive dependencies

Declaring a specific plugin version fixes the starting point of plugin resolution, but a plugin can depend on many other artifacts. Those dependencies can also change if repository metadata or resolution rules are uncontrolled.

Gradle dependency verification can be used to validate downloaded artifacts against approved checksums or signatures. The `gradle/verification-metadata.xml` file stores verification metadata for dependency/plugin artifacts used by the build.

Initial metadata can be generated with:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

This is an initialization step to collect checksums, not an action to accept blindly without review. Inspect the generated file, verify checksums against trusted sources per organizational policy, and then commit the approved metadata.

Version pinning and dependency verification solve two different problems: version pinning selects the version; verification checks whether the downloaded artifact's contents match trusted data.

## 8. Structuring publishing configuration to reduce plugin conflicts

Gradle core `maven-publish` provides the publication model and mechanism to publish to Maven-compatible repositories. The `signing` plugin supports signing publications. To release to Maven Central, the project must use a workflow or plugin compatible with the Central Publishing Portal and configure it per the selected plugin's documentation.

Basic publication section example:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example"
version = "2.1.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Order Client")
                description.set("JVM client for order service APIs")
                url.set("https://example.org/order-client")
            }
        }
    }
}
~~~

This example creates a Maven publication from the Java component and attaches sources/Javadoc. POM fields such as license, SCM, developers, and dependency metadata must be added according to the real project.

### 8.1. `maven-publish` does not automatically publish to the Maven Central Portal

A Maven repository can be declared in Gradle:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://artifacts.example.org/repository/releases/")
            credentials {
                username = providers.environmentVariable("MAVEN_REPO_USER").orNull
                password = providers.environmentVariable("MAVEN_REPO_PASSWORD").orNull
            }
        }
    }
}
~~~

This configuration illustrates publishing to a standard Maven-compatible repository. The Central Publishing Portal has its own deployment bundle ingestion mechanism and deployment states. Do not assume simply placing a Portal URL into `maven {}` is sufficient.

If using a third-party plugin for Central integration, pin that plugin's version, read the documentation for that exact version, verify Gradle/JDK compatibility, and configure tokens via a secret store. Do not confuse Portal-supporting plugins with the core `maven-publish` plugin.

### 8.2. Avoiding two unintentionally overlapping publishing mechanisms

A build may have Gradle Maven Publish's `publish` task alongside a dedicated task from a Central Publishing plugin. Clearly distinguish which task builds publications, which submits the bundle, which signs artifacts, and which monitors Portal status.

If a single command triggers publishing to both Nexus and Central, make sure that is intentional. Do not let an environment configuration accidentally push a release to an unintended repository.

## 9. Verifying plugin configuration and tasks before publishing

Before running tasks that can send artifacts externally, verify that plugins resolve properly and the task graph is accurate.

Useful commands:

~~~bash
# Confirm Gradle and JVM in use
./gradlew --version

# View available tasks, including publishing tasks
./gradlew tasks --all

# Check build script and configuration
./gradlew help --warning-mode all

# Run tests and verification tasks
./gradlew clean check

# Publish to local Maven repository to inspect the publication
./gradlew publishToMavenLocal
~~~

`publishToMavenLocal` is typically created by core `maven-publish` and writes publications to the local Maven repository. It is useful for inspecting the POM, artifacts, and classifiers without uploading remotely. It does not verify Central tokens or Portal publish status.

### 9.1. Inspecting the task graph

You can preview the task graph via dry run:

~~~bash
./gradlew publish --dry-run
~~~

Dry run shows which tasks will be scheduled, but does not prove artifact contents are right or credentials are valid. If the `publish` task has a remote repository, only run it for real after confirming endpoints, publications, and secret scopes.

Check specific tasks:

- Are there tasks creating the Sources JAR and Javadoc JAR?
- Does the signing task depend on the publications/artifacts needing signatures?
- Does the publish task target the right repository?
- Do any upload tasks run unexpectedly?
- Are verification/test tasks ordered before publish in the dependency graph?

### 9.2. Inspecting the local POM and artifacts

After `publishToMavenLocal`, find the GAV in the local Maven repository and check:

- Does the POM have the right `groupId`, `artifactId`, and `version`?
- Are dependencies, scopes, `optional`, and exclusions accurate?
- Are Sources/Javadoc classifiers generated?
- Does the POM contain any parent or private repository unresolvable by public consumers?
- Do artifacts contain the right classes/resources and no secret files?

If the project uses a dedicated Central bundle-building plugin, local Maven publication only tests part of the model. Also run tasks/validations supported by the Central plugin in an environment without production credentials if possible.

## 10. Gradle, JDK, and plugin test matrix

Not every Gradle/JDK combination needs to be supported. The team should clearly define a matrix fitting the development, CI, and consumer environments.

Example for a library with a Java 17 baseline, using Gradle 8.10.2 and tested on JDK 17/21:

| Job | Gradle Wrapper | JDK running Gradle | Java toolchain | Objective |
|---|---|---|---|---|
| `build-java17` | 8.10.2 | 17 | 17 | Verify runtime build and tests on baseline |
| `build-java21` | 8.10.2 | 21 | 21 | Verify build on newer JDK |
| `consumer-java17` | 8.10.2 | 17 | 17 | Resolve publication and run consumer on baseline |
| `plugin-compat` | Version within supported range | Corresponding JDK | Per project | Test plugins/convention plugins across Gradle versions |

This is an illustrative matrix. If the release pipeline only supports one Gradle Wrapper version, pin that single version for releases. Other Gradle versions can be tested in separate compatibility jobs if the project commits to supporting multiple versions.

### 10.1. Separating build runtime checks from artifact runtime checks

A job running Gradle on JDK 21 does not prove the library runs on Java 17. An actual consumer test using JDK 17 and downloading the published/locally-published artifact is required.

If compiling with JDK 21, set `options.release` appropriately and inspect the bytecode. Then run tests/consumers on the Java baseline. This catches API or dependency errors that only surface when running on an older runtime.

### 10.2. Testing convention plugins with Gradle TestKit

If a team writes its own plugins or shared convention plugins, Gradle TestKit helps create build fixtures and run the plugin on specific Gradle versions.

Tests can be designed to verify:

- The plugin applies the right core plugins.
- Publishing tasks are created.
- The publication has the right GAV and metadata.
- Sources/Javadoc are attached.
- Configuration is compatible with supported Gradle versions.
- No secrets are required when running configuration-only tests.

For third-party plugins, it is not always necessary to write TestKit tests for the entire implementation yourself. You can create a small sample project to smoke-test the configuration and tasks the project actually uses.

## 11. Safe plugin version upgrade workflow

When a new plugin release is available, proceed in order:

1. **Identify the reason for upgrading:** bug fix, security patch, new Gradle/JDK support, or needed publishing feature.
2. **Read release notes:** check breaking changes, minimum Gradle/JDK, and configuration changes.
3. **Update one version-management location:** `plugins` DSL, Version Catalog, or `pluginManagement` per convention.
4. **Check the Gradle Wrapper:** confirm current Gradle meets the plugin's requirements; only upgrade the Wrapper if justified.
5. **Run dependency verification:** update checksum/signature metadata after verifying artifact sources.
6. **Run build/tests:** `help`, `check`, `publishToMavenLocal`, and inspect the task graph.
7. **Inspect the release bundle:** POM, JAR, sources, Javadoc, and signatures.
8. **Run consumer smoke tests:** use the local Maven repository or an appropriate staging environment.
9. **Record changes:** old/new plugin versions, tested Gradle/JDK, and results.

Do not upgrade a plugin directly during a production release without running compatibility checks first. If an upgrade fails, you can revert just the plugin version while keeping unrelated source changes.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Solution |
|---|---|---|
| Gradle daemon fails to start | Gradle Wrapper does not support runtime JDK | Choose a JDK supported by the Gradle version or upgrade the Wrapper in a controlled way |
| Plugin fails to resolve | Wrong plugin ID/version, plugin marker missing from repository | Check `plugins` DSL, version, and `pluginManagement.repositories` |
| Plugin reports missing Gradle API | Plugin version requires a newer Gradle | Cross-check plugin requirements, upgrade Wrapper, or use a compatible plugin version |
| `UnsupportedClassVersionError` loading plugin | Plugin or dependency compiled with newer Java than JDK running Gradle | Upgrade runtime JDK appropriately or choose a plugin version supporting current JDK |
| Source compilation fails even though Gradle runs | Wrong toolchain/JDK compiler or incompatible release API | Check toolchain, `options.release`, and Java baseline |
| `publishToMavenLocal` succeeds but Central publish fails | Local publication does not validate tokens/Portal/validation | Check Central plugin, credentials, bundle, and Portal status |
| Sources/Javadoc missing | `withSourcesJar`/`withJavadocJar` not enabled or plugin did not attach | Inspect publication component and output archives |
| Build changes between two runs | Dynamic versions, unverified dependencies/plugins, or unpinned Wrapper | Pin versions, use Wrapper, dependency verification, and appropriate locking |
| CI and developer machines yield different results | Different JDK runtime, Gradle Wrapper, or environment | Compare `gradlew --version`, toolchain, and environment variables |

When errors occur, collect Gradle/JDK versions, plugin ID/version, running task, and the first error message. Do not enable overly verbose logging in jobs containing tokens or private keys unless secret redaction is in place.

## 13. Example CI pipeline checking before publish

A pipeline can be split into two layers: credential-free checks and a protected publish job.

~~~yaml
jobs:
  verify:
    strategy:
      matrix:
        java: [17, 21]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - name: Verify Gradle build
        run: ./gradlew --no-daemon clean check publishToMavenLocal

  publish:
    if: startsWith(github.ref, 'refs/tags/')
    environment: maven-central-release
    needs: verify
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: 21
      - name: Publish
        run: ./gradlew --no-daemon <central-publishing-task>
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
~~~

This is an illustrative structure, not a complete workflow to paste verbatim into every project:

- `verify` runs across the JDK matrix and receives no Central token.
- `publish` only runs on tags, after `verify` succeeds and through a protected environment.
- `<central-publishing-task>` must be replaced with the actual task of the Central plugin chosen by the project.
- Plugin configuration, signing keys, and other secrets must follow the plugin's documentation; not every plugin uses the same variable or task names.
- Pin actions per the organization's supply-chain policy; do not use privileged workflows to run unreviewed code from forks.

For real releases, verify that the published artifacts match the artifacts from the tested commit/tag. If rebuilding in the publish job, keep the exact same commit, Wrapper, plugin versions, JDK, and configuration to avoid discrepancies.

## 14. Practical exercise

An `order-client` library has the following configuration:

- The Gradle Wrapper is not committed; developers use globally installed Gradle.
- The publishing plugin declares version `1.+`.
- The Gradle daemon runs on JDK 11.
- The Java toolchain selects JDK 21.
- `options.release` is not set.
- CI only runs on a single JDK 21 runner and publishes immediately after compile.

Evaluate:

1. Why might two developers run two different Gradle versions?
2. What risk does plugin version `1.+` pose to release repeatability?
3. Is JDK 11 suitable for running a Gradle version that requires JDK 17?
4. Does toolchain 21 automatically guarantee the artifact is compatible with Java 17?
5. What additional checks are needed to know the plugin version is compatible with Gradle/JDK?
6. How should CI separate `verify` and `publish` so that the Central token is only granted to the release job?

**Hints:** Commit the Gradle Wrapper and pin a specific distribution; pin the plugin version; check the Gradle runtime JDK against the compatibility matrix; set `options.release` to the published baseline; test on the minimum runtime; verify plugin dependencies; separate a tokenless verify job from a protected publish job.

A reliable Gradle release workflow requires **pinning plugin versions, pinning the Gradle Wrapper, and verifying the JDK running Gradle independently of the artifact's Java toolchain**. Combining dependency verification, compatibility matrices, local publication checks, and consumer smoke tests helps teams catch errors early before submitting deployment bundles to Maven Central.
