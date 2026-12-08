# Managing Plugin Versions and Build Tool Compatibility

Plugins extend a build tool by providing tasks, configurations, extensions, and conventions for a project type. For example, the Java plugin adds compilation and testing tasks; the Spring Boot plugin adds tasks for packaging and running Spring Boot applications; quality-checking plugins can add source-code analysis tasks.

Because plugins participate directly in build configuration and execution, plugin versions must be compatible with the Gradle or Maven version, the JDK in use, and sometimes other plugins in the same project. If versions are incompatible, the build may fail during configuration, fail during task execution, or produce unexpected behavior.

Plugin version management has three goals: explicitly identifying the version in use, keeping modules within the same build consistent, and upgrading in a controlled manner after verifying compatibility.

## 1. Plugin Versions and Build Tool Versions Are Different Versions

A Gradle project usually has at least two version groups to track:

- **Gradle version:** determines the build tool and APIs on which build scripts and plugins run.
- **Plugin version:** determines the extension providing tasks, extensions, or build rules.

In addition, there is the JDK version running Gradle, the Java toolchain version used for compilation, and application dependency versions. These versions relate to one another, but none of them replaces the others.

For example, the following setup specifies the Gradle version via the Wrapper and the Spring Boot plugin version in the build script:

```text
gradle/wrapper/gradle-wrapper.properties
    -> Gradle distribution version

build.gradle
    -> Spring Boot plugin version

java.toolchain
    -> JDK version used by Java tasks
```

If you only upgrade a plugin version without checking Gradle, the plugin may require a newer Gradle API than the current Wrapper version provides. Conversely, upgrading Gradle may expose removed APIs or alter plugin behavior.

## 2. How Does Gradle Resolve Plugins?

### 2.1. The `plugins` Block

The modern way to declare plugins in Gradle is the `plugins` block:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

`id` is the plugin identifier. For plugins outside Gradle core, this block typically requires an explicit version or a default version configured at the Settings level. Gradle uses the plugin request to locate the plugin marker and plugin implementation artifact in plugin repositories.

Core plugins such as `java`, `java-library`, or `application` are bundled with Gradle, so they do not require specifying a version in the `plugins` block.

### 2.2. Plugin Repositories

Repositories used to locate plugins are configured under `pluginManagement.repositories` in `settings.gradle` or `settings.gradle.kts`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = 'order-platform'
```

`gradlePluginPortal()` is the standard repository for locating Gradle plugins published on the Plugin Portal. Private Maven repositories can be added if an organization publishes internal plugins there.

Do not confuse plugin repositories with application dependency repositories:

```groovy
// settings.gradle
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven { url = uri('https://repo.example.com/gradle-plugins') }
    }
}
```

```groovy
// build.gradle
repositories {
    mavenCentral()
    maven { url = uri('https://repo.example.com/libraries') }
}
```

`pluginManagement.repositories` resolves plugins requested in `plugins` blocks. Project `repositories` resolves project dependencies such as logging, JSON, or database driver libraries. Configuring one group of repositories does not automatically substitute for the other.

### 2.3. Plugin Markers and Implementation Artifacts

For plugins published according to the Plugins DSL mechanism, Gradle typically looks up a plugin marker artifact based on the plugin ID and version. The marker points to the artifact containing the actual implementation.

Therefore, when Gradle reports that a plugin cannot be found, the cause may lie in several places:

- The plugin ID is misspelled.
- The version does not exist or has not been published.
- The plugin repository is not configured.
- The repository requires authentication credentials that the build has not provided.
- Network or proxy settings prevent reaching the repository.
- The plugin was published differently and needs custom resolution configuration.

Plugin resolution errors usually appear during the configuration phase, before any compile or test tasks execute.

## 3. Ways to Declare and Manage Plugin Versions in Gradle

### 3.1. Declaring Versions Directly

For small projects, you can declare plugins and their versions directly in the build script:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
    id 'io.spring.dependency-management' version '1.1.6'
}
```

This is easy to read because viewers immediately see which plugin versions the project uses. However, if multiple modules use the same plugin, repeating the version across many build scripts increases the risk of version drift.

Avoid using different versions across modules in the same build without a clear reason. Plugins can create interacting tasks or extensions; inconsistent configuration makes upgrades and troubleshooting harder.

### 3.2. Declaring Default Versions in `pluginManagement`

You can centralize plugin versions in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }

    plugins {
        id 'org.springframework.boot' version '3.3.5'
        id 'io.spring.dependency-management' version '1.1.6'
    }
}

rootProject.name = 'order-platform'
include 'api', 'worker'
```

Projects can then request plugins without repeating the version:

```groovy
// api/build.gradle
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'io.spring.dependency-management'
}
```

The `plugins` block inside `pluginManagement` supplies a default version for plugin requests with the same ID when the request does not specify a version itself. This works well when multiple projects need to share plugin versions.

`pluginManagement` is evaluated during the Settings phase, before Gradle configures projects. Hence, it is a suitable place to manage repositories, default versions, and plugin resolution rules for the entire build.

### 3.3. Using `apply false` in the Root Project

Another common approach is declaring plugin versions in the root build script with `apply false`, then applying the plugins in individual modules:

```groovy
// build.gradle in root project
plugins {
    id 'org.springframework.boot' version '3.3.5' apply false
    id 'io.spring.dependency-management' version '1.1.6' apply false
}
```

```groovy
// api/build.gradle
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'io.spring.dependency-management'
}
```

`apply false` tells Gradle to resolve the plugin and bring its version into the build's managed scope without applying it to the root project. Subprojects can request the same plugin without redeclaring the version.

This approach fits certain multi-module builds. For newer builds, consider managing versions via `pluginManagement` or a version catalog for more centralized rules. Pick one clear, consistent mechanism so readers easily know where versions come from.

### 3.4. Using a Version Catalog for Plugins

Gradle supports Version Catalogs to centralize dependency and plugin names and versions in a TOML file. The default catalog usually resides at `gradle/libs.versions.toml`.

Example:

```toml
[versions]
spring-boot = "3.3.5"
dependency-management = "1.1.6"

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
spring-dependency-management = { id = "io.spring.dependency-management", version.ref = "dependency-management" }
```

In build scripts, use aliases:

```kotlin
plugins {
    alias(libs.plugins.spring.boot)
    alias(libs.plugins.spring.dependency.management)
}
```

For aliases in a Version Catalog, Gradle generates accessors based on the alias names. In the example, the `spring-boot` alias is accessed as `libs.plugins.spring.boot` in Kotlin DSL. In Groovy DSL, accessor syntax follows Gradle's generated accessors accordingly.

Advantages of a Version Catalog:

- Centralizes plugin and dependency versions in one place.
- Uses version references so multiple aliases can share the same version.
- Alias names make build scripts easier to read than long ID strings.
- When upgrading, you can edit the version in the catalog instead of searching and editing multiple files.

A Version Catalog manages version declarations; it does not automatically guarantee plugin compatibility with Gradle or the JDK. After updating versions in the catalog, you still need to check compatibility and run the build.

### 3.5. Choosing the Right Management Approach

| Declaration Approach | Suitable When | Caveats |
|---|---|---|
| Version directly in project | Small project or plugin used in only one place | Easily duplicates versions across multiple modules |
| `pluginManagement.plugins` | Want default versions at the Settings level | Requires understanding plugin requests and Settings scope |
| Root `plugins { ... apply false }` | Multiple projects share plugins and root manages versions | Avoid mixing multiple management mechanisms unnecessarily |
| Version Catalog | Want centralized management of plugins and dependencies via aliases | Catalog only manages versions/aliases, not compatibility verification |
| Convention plugin | Want to standardize both plugin application and configuration across modules | Requires managing build logic and convention plugin lifecycle separately |

For large builds, Version Catalogs are often useful as a catalog of versions, while convention plugins are useful for application and configuration rules. Both mechanisms can work together: the catalog supplies versions, and convention plugins package how projects are configured.

## 4. Plugin Resolution Strategies and Internal Plugins

### 4.1. When Plugin ID Mapping Is Needed

Sometimes an organization has internal or legacy plugins distributed at Maven coordinates without default marker artifacts. `pluginManagement.resolutionStrategy` can map a plugin request to an implementation module:

```groovy
pluginManagement {
    repositories {
        maven { url = uri('https://repo.example.com/gradle-plugins') }
        gradlePluginPortal()
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == 'com.example.company-build') {
                useModule('com.example.build:company-gradle-plugin:2.4.0')
            }
        }
    }
}
```

`useModule` specifies the module containing the plugin implementation for the matching request. Ensure the repository hosts that artifact and the version is managed intentionally. Avoid overly broad mapping rules that could accidentally redirect valid plugin IDs to another module.

### 4.2. Internal Plugins as an Included Build

For build logic managed in the same repository, Gradle supports composite builds and convention plugins. A common layout places a `build-logic` directory included in Settings:

```groovy
// settings.gradle
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

The `build-logic` build can define convention plugins, such as `com.example.java-library-conventions`, so modules apply a unified set of rules. A convention plugin can apply the Java plugin, set the toolchain, configure tests, and add shared rules.

The benefit is that modules only declare intent:

```groovy
plugins {
    id 'com.example.java-library-conventions'
}
```

Instead of repeating dozens of configuration lines in each `build.gradle`, shared logic lives in a plugin that can be controlled and tested independently. However, this build logic also has Gradle/JDK version requirements and must be maintained as part of the build system.

## 5. Legacy Mechanism: `buildscript` Classpath and `apply plugin`

Gradle used to be configured primarily through a `buildscript` block and `apply plugin`:

```groovy
buildscript {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    dependencies {
        classpath 'com.example:legacy-gradle-plugin:1.8.0'
    }
}

apply plugin: 'com.example.legacy'
```

`buildscript.repositories` and `buildscript.dependencies` declare the classpath for running the build script/plugins. Then `apply plugin` applies a plugin already present on that classpath to the project.

This mechanism still exists in older builds and certain specialized cases. For new plugins, the `plugins` block is usually preferred because it declares IDs/versions explicitly, supports structured resolution, and is easier to manage centrally.

Do not confuse `buildscript.dependencies` with application `dependencies`:

| Configuration | Used For |
|---|---|
| `buildscript.dependencies { classpath ... }` | Classpath of the build script and plugins loaded via the legacy mechanism |
| `dependencies { implementation ... }` | Libraries used by application source code |
| `plugins { id ... version ... }` | Requesting plugins via the Plugins DSL |

Build plugins typically execute inside the Gradle process and can affect the entire configuration phase. Thus, plugins should be treated as part of the build environment, not ordinary runtime application dependencies.

## 6. Compatibility Between Plugins, Gradle, and JDK

### 6.1. Compatibility with Gradle Versions

Plugins use Gradle APIs to register tasks, create extensions, read configuration, or interact with the lifecycle. A plugin developed and tested against a certain range of Gradle versions may fail on versions that are too old or newer versions that have removed APIs the plugin uses.

Signs of incompatibility can include:

- Missing Gradle API classes or methods.
- `NoSuchMethodError`, `NoClassDefFoundError`, or `ClassNotFoundException` when applying the plugin.
- Configuration failures due to removed legacy APIs.
- The plugin requiring a minimum Gradle version newer than the project's Wrapper.
- The plugin working on one Gradle version while its tasks fail on another.

Do not assume a newer plugin version always works on an older Gradle version. Check plugin documentation, release notes, and minimum/maximum supported Gradle versions if published by the authors.

### 6.2. Compatibility with the JVM Running Gradle

Gradle runs inside a JVM. The Java version used to launch Gradle must fall within the range supported by that Gradle version itself.

This differs from the Java toolchain:

| Component | Role |
|---|---|
| JVM running Gradle | Loads Gradle, build scripts, and plugins |
| Java toolchain | Selects the JDK/compiler/runtime for Java tasks configured to use the toolchain |
| `sourceCompatibility` / `targetCompatibility` or `options.release` | Controls target language/bytecode/API level per compiler configuration |

For example, a project might use a newer JDK to run Gradle while selecting a Java 17 toolchain to compile the application. That does not mean plugins can run on any JDK or any Gradle version. Plugins must still be compatible with the JVM running Gradle and the Gradle APIs being used.

### 6.3. Compatibility with Other Plugins

Two plugins may both create extensions or tasks, configure source sets, dependency configurations, or lifecycle hooks. One plugin might require another plugin or assume it has already been applied.

For example, the Spring Boot plugin typically coordinates with the Java plugin and dependency management plugins. A quality plugin may need access to source sets and the compile classpath. When changing one plugin's version, review release notes to see whether related plugins also require version upgrades or configuration adjustments.

Do not upgrade interdependent plugins piecemeal when they form a version-constrained suite. For plugins within the same ecosystem, check the compatibility matrix published by the maintainers.

### 6.4. Compatibility with Application Dependencies

Plugins can add dependencies, modify configurations, or manage versions via BOMs/platforms. When upgrading a framework plugin, runtime dependencies may become managed under a different version set.

For example, the Spring Boot Gradle plugin is normally released alongside a Spring Boot release. When upgrading the Spring Boot plugin, review the dependency set managed by Spring Boot and related supporting plugins. Avoid changing only the plugin version while keeping arbitrary custom dependency overrides without checking compatibility.

## 7. Gradle Wrapper and Java Toolchains in Compatibility Management

### 7.1. Wrapper Pins the Gradle Version

The Gradle Wrapper lets the repository define the exact Gradle version to use. Distribution details usually live in:

```text
gradle/wrapper/gradle-wrapper.properties
```

Example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
```

When running `./gradlew`, the Wrapper downloads or uses the specified Gradle distribution. Consequently, team machines will not accidentally run different Gradle versions due to varying global installations.

When upgrading Gradle, use the Wrapper task or update Wrapper configuration per project procedure, commit the modified Wrapper files, and re-run verification steps. Do not merely edit one number while skipping checksum verification, distribution URL checks, or accompanying Wrapper files.

### 7.2. Toolchains Control the JDK for Java Tasks

Example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchains select the JDK for compiling, testing, or other Java tasks configured to use toolchains. They solve a different layer of compatibility than the Wrapper.

A stable setup typically specifies both:

- The Wrapper specifies the Gradle version.
- The toolchain specifies the Java version needed for Java tasks.

The JDK running Gradle must also match the Gradle version. You cannot use a toolchain to work around a JVM launching Gradle that Gradle itself does not support.

## 8. Safe Workflow for Selecting and Upgrading Plugins

When adding a new plugin or upgrading a version, follow a verifiable process:

### Step 1: Identify the Need

Determine what capability the plugin provides, which projects use it, and whether it is truly needed or already covered by Gradle core or existing plugins.

### Step 2: Verify the Release Source

Verify the plugin ID, repository, version, and publishing method. Prefer official documentation or trusted repositories. For internal plugins, confirm the repository and authentication mechanism.

### Step 3: Check Compatibility

Cross-check at least these factors:

- Current Gradle Wrapper version.
- JVM used to run Gradle.
- Java toolchain and target Java level required by the project.
- Plugin version and related plugins.
- Framework/dependency versions managed by the plugin.
- Breaking changes or deprecated APIs noted in release notes.

### Step 4: Centralize Version Management

Choose a consistent version management mechanism such as `pluginManagement`, `apply false`, a Version Catalog, or convention plugins. Keep modules on the same version unless there is a documented technical reason.

### Step 5: Upgrade in a Controlled Manner

Update a related group of versions together, read migration guides, resolve deprecated configuration, and run verification tasks. For large upgrades, break changes into smaller steps to isolate build failures more easily.

### Step 6: Verify on CI

Run the same Wrapper and toolchain on CI. Verify compilation, tests, packaging, and plugin-specific tasks. A plugin that merely configures successfully without executing its main tasks cannot be considered fully verified.

## 9. Managing Plugin Versions in Maven

Maven also has plugins and dedicated versions. Maven plugins execute goals bound to lifecycle phases. Plugin versions can be declared directly in `build/plugins` or managed centrally in `build/pluginManagement`.

### 9.1. Declaring Plugins Directly

Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>21</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This declaration adds the Maven Compiler Plugin to the build with an explicit version and configuration. `release` controls the Java level targeted by the compiler; it is not the Maven version or the plugin version.

### 9.2. Managing Versions with `pluginManagement`

In multi-module projects, a parent POM can manage shared plugin versions and configurations:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Child modules can declare the plugin in `build/plugins` to activate the managed configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

`pluginManagement` defines default versions and configurations for plugins when declared in the corresponding build scope; it does not automatically activate every plugin listed. Distinguish this from `<plugins>`, where plugins are added to the project's build.

### 9.3. Maven Wrapper and JDK

The Maven Wrapper (`mvnw` or `mvnw.cmd`) locks the Maven version for a project via configuration in `.mvn/wrapper/`. The Wrapper ensures local machines and CI use the same Maven distribution.

Maven still runs inside a JVM, so the JDK launching Maven must be compatible with the Maven version and plugins in use. Compiler properties such as `maven.compiler.release` determine the Java target for compiled code; they do not replace the JDK requirement for running Maven or plugins.

## 10. Common Errors When Managing Plugins

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Plugin ... was not found` | Wrong ID/version or missing plugin repository | Check plugin ID, version, and `pluginManagement.repositories` |
| Plugin requires newer Gradle | Current Wrapper is too old | Check plugin requirements and upgrade Wrapper carefully |
| `NoSuchMethodError` or `NoClassDefFoundError` | Plugin incompatible with Gradle API/JVM or classpath conflict | Check compatibility matrix, release notes, and plugin dependencies |
| Build passes locally but fails elsewhere | Different Gradle/JDK or version source | Use Wrapper, toolchain, and centralized config; check Gradle User Home |
| Modules use different plugin versions | Decentralized version declarations | Centralize versions in Settings, catalog, or root build logic |
| Plugin upgrade breaks or drops tasks | Breaking changes or deprecated configuration | Read migration guide and update configuration for new version |
| Plugin fails to download in CI | Private repository, proxy, or missing credentials | Check CI network settings and repository secrets/credentials |
| Plugins DSL cannot find internal plugin | Missing marker or un-included build | Configure resolution strategy, repository, or included build appropriately |

When errors occur, identify whether the failure happens during plugin resolution, plugin application, project configuration, or task execution. Each stage has different causes and requires different investigation steps.

## 11. Useful Gradle Investigation Commands

```bash
# View Gradle version and the JVM running Gradle
./gradlew --version

# View projects and tasks after plugins are applied
./gradlew projects
./gradlew tasks --all

# Inspect a specific task
./gradlew help --task test

# Run build with detailed logs
./gradlew build --info

# Force tasks to re-run to inspect behavior
./gradlew build --rerun-tasks
```

`./gradlew --version` shows the Gradle version and the JVM currently running Gradle. It does not necessarily indicate every Java toolchain that tasks will select. To understand toolchains, inspect `java.toolchain` configuration and the logs of relevant tasks.

When verifying a specific plugin, combine build logs with plugin documentation and release notes. Avoid concluding a plugin is incompatible solely from a final error message before identifying the first failing step.

## 12. Example of Centralized Plugin Management in a Multi-Module Build

Suppose two modules `api` and `worker` both use the Java plugin and the Spring Boot plugin. A Version Catalog can manage the version:

`gradle/libs.versions.toml`:

```toml
[versions]
spring-boot = "3.3.5"

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
```

Root `build.gradle`:

```kotlin
plugins {
    alias(libs.plugins.spring.boot) apply false
}
```

`api/build.gradle`:

```kotlin
plugins {
    java
    alias(libs.plugins.spring.boot)
}
```

`worker/build.gradle`:

```kotlin
plugins {
    java
    alias(libs.plugins.spring.boot)
}
```

Both modules use the same alias and therefore the same plugin version. When upgrading, the team changes the version reference in the catalog, checks compatibility documentation, and runs the pipeline to verify both modules.

In a real project, if the Spring Boot plugin does not need to be applied to the root project, `apply false` lets the root simply manage the version. If modules also share extensive configuration, you can create a convention plugin to apply Java, configure the toolchain, tests, and internal rules in one place.

## 13. Principles for Long-Term Plugin Management

- **Specify versions explicitly.** Avoid relying on implicit or dynamic versions for reproducible builds.
- **Centralize versions.** Use Settings, Version Catalogs, or convention build logic to minimize divergence across modules.
- **Separate plugins from application dependencies.** Plugins serve the build; application dependencies serve compile/runtime/test of the software.
- **Separate plugin repositories from dependency repositories.** Configure both where Gradle finds plugins and where it finds project libraries.
- **Pin the Gradle version with the Wrapper.** Do not rely on globally installed Gradle distributions across machines.
- **Manage the JDK separately.** Specify the JVM running Gradle and the Java toolchain for Java tasks.
- **Verify compatibility before upgrading.** Read the plugin's Gradle/JDK requirements, release notes, and migration guides.
- **Upgrade in a controlled manner.** Update related version groups together and run compile, test, package, and plugin-specific tasks.
- **Use convention plugins for repeated rules.** Keep module build scripts short, clear in purpose, and consistent.
- **Verify on CI.** Use the same Wrapper and managed configuration to catch environment differences.

## 14. Practice Exercise

A build has three modules: `api`, `worker`, and `admin`. All three use the Java plugin, while `api` and `worker` also use a framework plugin. Analyze:

1. If each module declares a different framework plugin version, what risks can arise?
2. Should the plugin version be placed in `pluginManagement`, root `plugins { ... apply false }`, or a Version Catalog in this scenario? Why?
3. Which repositories need to be configured for Gradle to find plugins? Which ones find application dependencies?
4. If a new plugin requires a higher Gradle version than the current Wrapper, what needs to be changed and checked before upgrading?
5. If Gradle runs on JDK 21 while the project compiles with a Java 17 toolchain, what do these two versions mean?
6. How do you verify that a plugin is compatible with other plugins in the same build?
7. When an internal plugin has no marker artifact, what ways allow Gradle to resolve its implementation?

You can practice with a small multi-module build: centralize plugin versions using one mechanism, run `./gradlew --version`, `./gradlew projects`, `./gradlew tasks --all`, and `./gradlew build`. Then change versions in the catalog or Settings, read release notes, and observe configuration/task errors if an unsupported version combination is selected.

When managing plugins, always answer three questions: **which plugin is being applied, where does its version come from, and which plugin–Gradle–JDK combination is supported?** Answering these three questions keeps builds reproducible, upgrades controlled, and environment-induced failures minimal.
