# Reusing Build Conventions Across Multiple Projects

When an organization maintains multiple Java projects, builds often repeat the same rules: Java version, encoding, test execution setup, source code checks, JAR packaging, repository configuration, and artifact naming. If every project declares these rules individually, they tend to diverge over time. One project uses JDK 21 while another stays on an older JDK; one enables the test platform while another forgets; one team updates compiler options and must hunt down and update dozens of build scripts.

Gradle supports packaging shared rules into **convention plugins**. Each project applies the appropriate plugin to receive the same centrally managed configuration. When conventions need to change, the team updates one place and controls how projects adopt the new version.

Reusing build conventions does not mean every project must have an identical configuration. The goal is to standardize genuinely shared policies while letting each project declare its own specific settings clearly.

## 1. Why Are Shared Build Conventions Needed?

Suppose an organization has projects `inventory-api`, `inventory-core`, `billing-service`, and `notification-service`. Each project needs the same Java toolchain version, UTF-8 for source files, consistent compiler and testing options, quality checks before building, predictable artifact packaging, and standardized shared dependency/plugin versions.

If configuration is copied directly into each `build.gradle`, the team runs into several problems:

- **Duplication:** the same configuration block appears in multiple places.
- **Configuration drift:** copies gradually diverge as projects evolve over time.
- **Costly updates:** a new policy must be edited manually across many repositories or modules.
- **Poor visibility:** it is hard to tell which projects adopted the new rule and which still use old configuration.
- **Cluttered intent:** module build scripts fill up with infrastructure details unrelated to the module's actual function.

For example, two projects might accidentally use different Java versions despite nearly identical configurations:

```groovy
// inventory-api/build.gradle
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

```groovy
// billing-service/build.gradle
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

When rules are moved into a convention plugin, each project explicitly applies a plugin with a clear name and meaning.

## 2. What Is a Convention and How Does It Differ from Project-Specific Configuration?

A **convention** is a default set of rules agreed upon by a team for a given project type. For example:

- `java-library-conventions`: rules for Java libraries.
- `java-application-conventions`: rules for Java applications.
- `spring-service-conventions`: shared rules for Spring Boot services.
- `quality-conventions`: source code quality check rules.
- `publishing-conventions`: artifact publishing configuration per organizational policy.

A convention plugin can apply required Gradle plugins, configure toolchains, tasks, shared dependencies, and default properties. Projects applying it can still configure permitted project-specific details.

| Content | Where Should It Live? | Examples |
|---|---|---|
| Rules applying to all Java libraries | Library convention plugin | Toolchain, encoding, test task |
| Rules specific to one service | Service build script or specialized plugin | Port, image name, custom tasks |
| Shared plugin versions | Plugin management or versioned build logic | Spring Boot plugin version |
| Shared library versions | Version catalog, platform, or dependency constraints | JUnit, Jackson |
| Build-wide policies | Settings plugin or settings file | Repository policy, project inclusion |
| Personal machine settings | User-level Gradle configuration when truly needed | Cache location, local credentials |

Not every shared value requires a plugin. Version catalogs fit managing dependency/plugin aliases and versions; platforms or dependency constraints fit managing dependency compatibility; convention plugins fit packaging build behavior and configuration. Choosing the right mechanism prevents turning a single plugin into a dumping ground for every type of data.

## 3. Ways to Share Configuration in Gradle

Gradle provides several mechanisms to reuse build logic:

| Mechanism | Usage Scope | When Appropriate |
|---|---|---|
| Copying config into each project | Individual project | Only for tiny, temporary config; unsuitable for long-term rules |
| Script plugin | Within one build or from applied scripts | Sharing simple, well-scoped configuration snippets |
| `buildSrc` | One build | Small builds or simple internal build logic |
| Included build such as `build-logic` | One build, with separate build boundaries | Structured suite of convention plugins developed independently of main projects |
| Published binary plugin | Multiple builds/repositories | Organizations needing to share plugins across repositories or versions |
| Settings plugin | Settings evaluation phase | Build-wide rules such as project/repository policies |

For a multi-module build, an included build `build-logic` is a popular way to organize convention plugins. When multiple independent repositories need to share the same plugin, you can build the plugin into an artifact and publish it to a plugin repository or internal Maven repository.

## 4. Organizing Convention Plugins with an Included Build `build-logic`

An included build is a separate Gradle build connected to the main build. It has its own settings, build script, and sources, yet can supply plugins to the build that includes it.

An illustrative structure:

```text
workspace/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       ├── com.example.java-library-conventions.gradle.kts
│       └── com.example.java-application-conventions.gradle.kts
├── inventory-core/
│   └── build.gradle.kts
└── inventory-api/
    └── build.gradle.kts
```

In the main build's `settings.gradle.kts`, add `build-logic` under `pluginManagement`:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "inventory-system"
include(":inventory-core", ":inventory-api")
```

`pluginManagement { includeBuild("build-logic") }` tells Gradle that build logic is developed in the same workspace and can supply plugins to the main build. Plugins inside the included build are discovered via the plugin IDs they provide.

### Configuring Build Logic

In `build-logic/build.gradle.kts`, apply the `kotlin-dsl` plugin to write precompiled script plugins in Kotlin DSL:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
```

`kotlin-dsl` provides support for compiling and developing Kotlin-based Gradle plugins inside build logic. When a convention plugin needs to apply an external plugin, build logic must declare a dependency on that plugin's implementation on its own classpath.

For example, if a convention plugin needs to apply the Spring Boot Gradle Plugin and the Dependency Management Plugin, declare those dependencies in build logic:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-gradle-plugin:3.3.5")
    implementation("io.spring.gradle:dependency-management-plugin:1.1.6")
}
```

These versions are illustrative examples compatible with the Spring Boot 3.3.x line. Real projects must select versions compatible with their Java, Gradle, and Spring Boot versions and manage them centrally.

The included build's settings can configure repositories specifically for build logic:

```kotlin
// build-logic/settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "build-logic"
```

Because build logic is its own build, it requires attention to its own repositories and dependencies. Repository configurations in the root build do not automatically replace all repository configurations in an included build.

## 5. Creating a Precompiled Script Convention Plugin

A precompiled script plugin is a Gradle plugin generated from a Kotlin DSL or Groovy DSL script placed in the build logic source directory. The filename determines the plugin ID.

Create the file:

```text
build-logic/src/main/kotlin/com.example.java-library-conventions.gradle.kts
```

Contents:

```kotlin
plugins {
    `java-library`
}

group = "com.example.learning"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

The plugin ID for this file is `com.example.java-library-conventions`. Conventions are consolidated in one place:

- Applies the Java Library Plugin.
- Selects Java toolchain 21.
- Uses UTF-8 for the compiler.
- Sets the release target for bytecode.
- Configures `Test` tasks to use JUnit Platform.

When a library module applies the convention plugin, it receives these rules:

```kotlin
// inventory-core/build.gradle.kts
plugins {
    id("com.example.java-library-conventions")
}

dependencies {
    // Dependencies specific to inventory-core.
}
```

The module's build script is shorter and clearly expresses the project type. Readers immediately know `inventory-core` follows the organization's Java library policy and only need to inspect module-specific configuration.

### Creating Conventions for Applications

An application may need the Java Application Plugin instead of the Java Library Plugin. Create the file:

```text
build-logic/src/main/kotlin/com.example.java-application-conventions.gradle.kts
```

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

The application module applies the corresponding plugin:

```kotlin
plugins {
    id("com.example.java-application-conventions")
}

application {
    mainClass.set("com.example.inventory.Application")
}
```

The convention plugin establishes shared policies; the module still provides project-specific details such as the main class.

## 6. Splitting Convention Plugins by Project Type and Responsibility

A single plugin containing every rule for every project soon becomes hard to follow. Split conventions by project type or responsibility.

```text
build-logic/src/main/kotlin/
├── com.example.java-base-conventions.gradle.kts
├── com.example.java-library-conventions.gradle.kts
├── com.example.java-application-conventions.gradle.kts
├── com.example.spring-service-conventions.gradle.kts
├── com.example.testing-conventions.gradle.kts
└── com.example.publishing-conventions.gradle.kts
```

Plugins can be layered:

- `java-base-conventions`: shared configuration genuinely applicable to every Java project.
- `java-library-conventions`: applies the Java Library Plugin and library policies.
- `java-application-conventions`: applies the Application Plugin and application rules.
- `spring-service-conventions`: applies Spring Boot and service rules.
- `testing-conventions`: configures shared test frameworks or test suites.
- `publishing-conventions`: configures publications, metadata, and repositories per policy.

One convention plugin can apply another convention plugin. For example:

```kotlin
// com.example.java-library-conventions.gradle.kts
plugins {
    id("com.example.java-base-conventions")
    `java-library`
}
```

When splitting plugins, avoid creating too many layers merely to rename minor settings. Each plugin should represent a policy or project type meaningful to its users.

## 7. Version Catalogs and Convention Plugins Solve Different Problems

A Version Catalog usually lives in `gradle/libs.versions.toml`. It manages dependency/plugin aliases and versions so build scripts do not repeat coordinates and versions in multiple places.

Example:

```toml
[versions]
junit = "5.10.2"
jackson = "2.17.1"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

Modules can use the aliases:

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    implementation(libs.jackson.databind)
}
```

A Version Catalog answers: **which dependency or plugin to use, under what alias and version?**

A convention plugin answers: **which plugins, tasks, and build rules should a project apply?**

Both mechanisms complement one another. For instance, a convention plugin can configure the test framework and dependency configurations; the Version Catalog supplies aliases/versions for test libraries. With an included build `build-logic`, the root build's Version Catalog does not automatically appear inside the included build. If you want to share a catalog, explicitly import or configure the catalog for build logic, or manage plugin/dependency versions via another shared mechanism.

When managing compatibility across a group of dependencies, consider a Gradle platform or dependency constraints. That is also a separate responsibility from convention plugins: platforms manage version alignment; convention plugins establish how projects use the build.

## 8. Sharing Plugins Across Multiple Repositories

Included builds work well when modules live within the same build or workspace. If projects span multiple independent repositories, each repository cannot simply reference another repository's `build-logic` folder without creating checkout-path dependencies.

In that scenario, package conventions into binary plugins and publish them to an internal repository.

```mermaid
flowchart TD
    A[Build conventions source] --> B[Build and test plugin]
    B --> C[Publish plugin version]
    C --> D[Repository A]
    C --> E[Repository B]
    C --> F[Repository C]
```

Consuming repositories configure the plugin repository in `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.com/gradle-plugins")
        }
        gradlePluginPortal()
    }
}
```

Projects then declare the plugin ID and version according to the plugin's publishing mechanism:

```kotlin
plugins {
    id("com.example.java-library-conventions") version "1.4.0"
}
```

This example illustrates consuming a published plugin that has a corresponding plugin marker. Exact publishing setup depends on plugin configuration, repository layout, and organizational authentication workflows.

When releasing shared convention plugins, maintain stable plugin IDs with clear applicability scopes, identifiable and traceable versions, release notes, compatibility verification against supported Gradle/JDK versions, deprecation rules, and controlled version upgrades across consuming repositories.

Never silently change the behavior of an already-published plugin version. When rules must change, publish a new version so projects can upgrade deliberately and roll back if needed.

## 9. `buildSrc` and Included Build `build-logic`

`buildSrc` is a special Gradle mechanism: Gradle automatically recognizes a `buildSrc` directory at the build root and compiles its contents to provide classes/plugins to the main build.

```text
project/
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── JavaConventionsPlugin.kt
├── settings.gradle.kts
└── service-a/build.gradle.kts
```

`buildSrc` can fit small builds containing minimal internal build logic. As logic grows, an included build such as `build-logic` provides clearer boundaries:

| Criterion | `buildSrc` | Included build `build-logic` |
|---|---|---|
| Discovery | Gradle automatically recognizes the special directory | Declared via `includeBuild(...)` in settings plugin management |
| Boundary | Tightly coupled to the root build | Separate build with its own settings and build scripts |
| Plugin organization | Can hold plugins and helpers | Can hold multiple plugins in a dedicated source tree |
| Independent development | Less isolated | Clearer dependency and build boundaries |
| Best suited for | Small, simple internal logic | Suites of convention plugins growing and scaling long-term |

You do not need to move away from `buildSrc` merely because a project has a few helper lines. Consider switching when build logic contains multiple plugins, its own dependencies, needs structure, or requires isolated development control. Both mechanisms require managing dependencies and avoiding implicit dependencies on the main project.

## 10. Script Plugins, Precompiled Script Plugins, and Binary Plugins

These three concepts frequently arise when structuring build logic.

### Script Plugins

A script plugin is a script file applied from a build script or another script. It can group simple shared configuration:

```groovy
apply from: "$rootDir/gradle/java-common.gradle"
```

Script plugins work for small configurations or legacy builds already using this pattern. However, when you need a plugin with a stable ID, type-safe accessors, testing structure, and publishing capability, precompiled script plugins or binary plugins are usually easier to manage.

### Precompiled Script Plugins

A precompiled script plugin is compiled from a `.gradle.kts` or `.gradle` file inside build logic's source set. The filename determines the plugin ID. This is a convenient way to write convention plugins without manually implementing a plugin class for routine configurations.

### Binary Plugins

A binary plugin is implemented in Kotlin, Groovy, or Java via the Gradle Plugin API. It is appropriate when you need more complex logic, custom APIs, dedicated task types, validation, or thorough plugin testing.

You can start with precompiled script plugins. When logic grows to require advanced APIs or structure, migrating parts to binary plugins is a natural progression.

## 11. Avoid Overly Broad Cross-Project Configuration

In multi-project builds, `allprojects {}` and `subprojects {}` blocks can apply configuration across multiple projects from the root build script. They are helpful in some situations, but when they accumulate heavy logic, readers struggle to see which project actually receives which rules.

Example of cross-project configuration:

```groovy
subprojects {
    apply plugin: 'java'

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
```

Every subproject is affected by the root script configuration. This can be inappropriate for documentation-only projects, platform projects, or modules with different plugin types.

Convention plugins allow projects to opt in via plugin ID:

```kotlin
plugins {
    id("com.example.java-library-conventions")
}
```

From the build script, readers immediately see which conventions the project opts into. The plugin can verify required plugins, configure tasks via appropriate APIs, and evolve independently.

Not every `subprojects` block must be deleted. If a rule genuinely applies build-wide, configuring it in root or settings can make sense. For conventions tied to project types, however, convention plugins usually make intent clearer and prevent accidentally applying rules to mismatched modules.

## 12. Designing Maintainable Convention Plugins

A good convention plugin has a narrow scope, an intuitive name, and predictable behavior.

### Name by Policy or Project Type

Names like `java-library-conventions` communicate both the project type and the rule set. Avoid overly generic names such as `common`, `default`, or `everything` because users cannot tell what the plugin will alter.

### Do Not Hide Module-Specific Configuration

Plugins should supply shared defaults. Modules must still declare specific details such as main class, application ID, image name, entry point, or dedicated dependencies. If a convention plugin contains numerous conditionals based on module names, directory layouts, or secret environment variables, policies become opaque.

### Use Lazy Configuration APIs

Prefer `tasks.register(...)`, `tasks.named(...)`, and `configureEach` when configuring tasks. Avoid unnecessary eager realization and avoid accessing every task/project upfront merely to tweak one property.

Example:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

`configureEach` applies configuration lazily as matching tasks are configured, supporting configuration avoidance. This is better than iterating and eagerly configuring every task created in the project.

### Avoid Side Effects During the Configuration Phase

Do not download files, call remote services, or write outputs simply because a project applies a plugin. Convention plugins should configure tasks and providers; task actions execute actual work when requested.

### Declare Inputs/Outputs for Custom Tasks

If a convention plugin registers custom tasks, those tasks must fully declare inputs, outputs, and dependencies. Projects using the plugin can then benefit from incremental builds, up-to-date checking, and the build cache when eligible.

### Leave Clear Extension Points for Modules

Convention plugins should allow modules to configure project-specific properties via Gradle extensions, task properties, or standard APIs of applied plugins. Avoid forcing modules to reach into plugin internals.

## 13. Managing Versions and Upgrading Conventions

When a convention plugin is used by multiple projects, changing the plugin can impact many builds. Treat its version lifecycle like an internal product.

An upgrade process can include:

1. Modifying the convention plugin inside build logic.
2. Testing the plugin against representative project types.
3. Updating documentation or release notes regarding behavioral changes.
4. Publishing a new version if shared across repositories.
5. Upgrading the version in a few pilot projects.
6. Observing CI outcomes and resolving discrepancies.
7. Rolling out the upgrade to remaining projects.

If a change breaks old configuration, keep the older behavior for a transition period, emit deprecation warnings, and document migration steps. Never modify a published plugin in place without incrementing its version, as consuming projects will struggle to reproduce builds.

With an included build, plugin code lives in the same workspace and typically evolves alongside the repository. This is convenient for a multi-project build, though changes still require code review and CI verification.

## 14. Testing and Inspecting Convention Plugins

Convention plugins are code and must be tested. At minimum, the team should verify:

- The plugin resolves and applies cleanly under its expected ID.
- The plugin applies the intended foundational plugins.
- Toolchains, compiler options, and test configuration match expected values.
- Tasks are registered with proper dependencies.
- Unrelated project types do not accidentally receive mismatched rules.
- Custom tasks declare proper inputs/outputs and behave correctly when data changes.
- Configuration is compatible with the Gradle and JDK versions supported by the organization.

You can use Gradle TestKit to test plugins by creating a temporary project, applying the plugin, and running verification tasks. TestKit tests plugin behavior inside an actual Gradle build rather than just calling an isolated method.

For simple convention plugins in an included build, you can also maintain representative fixture projects in your test suite to confirm different module types apply the plugins properly.

When investigating a project, these commands help identify plugins and tasks:

```bash
./gradlew tasks --all
./gradlew help --info
./gradlew build --dry-run
```

`tasks --all` lists provided tasks; `help --info` surfaces configuration details; `--dry-run` previews the planned task graph. These commands aid inspection, though verifying exact configuration still requires reading the plugins and build scripts.

## 15. End-to-End Example: Multiple Modules Sharing Conventions

Suppose a build has two modules: `inventory-core` as a library and `inventory-api` as an application. Both use Java 21, UTF-8, and JUnit Platform, yet each module has its own plugin type and dependencies.

```text
inventory-system/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       ├── com.example.java-base-conventions.gradle.kts
│       ├── com.example.java-library-conventions.gradle.kts
│       └── com.example.java-application-conventions.gradle.kts
├── inventory-core/
│   └── build.gradle.kts
└── inventory-api/
    └── build.gradle.kts
```

Root settings:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "inventory-system"
include(":inventory-core", ":inventory-api")
```

Shared base convention:

```kotlin
// com.example.java-base-conventions.gradle.kts
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Library convention:

```kotlin
// com.example.java-library-conventions.gradle.kts
plugins {
    id("com.example.java-base-conventions")
    `java-library`
}
```

Application convention:

```kotlin
// com.example.java-application-conventions.gradle.kts
plugins {
    id("com.example.java-base-conventions")
    application
}
```

Library module:

```kotlin
// inventory-core/build.gradle.kts
plugins {
    id("com.example.java-library-conventions")
}

dependencies {
    // Library-specific API and implementation dependencies.
}
```

Application module:

```kotlin
// inventory-api/build.gradle.kts
plugins {
    id("com.example.java-application-conventions")
}

application {
    mainClass.set("com.example.inventory.api.InventoryApiApplication")
}

dependencies {
    implementation(project(":inventory-core"))
    // Application-specific dependencies.
}
```

As a result, shared Java policies are managed in `build-logic`, while modules express their project type and specific settings. If the team needs to change the Java toolchain or encoding, they update the shared convention and verify its impact across all consuming modules.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Version catalogs replace convention plugins | Catalogs manage aliases/versions; convention plugins package build behavior and rules. |
| A convention plugin should hold every configuration of every module | Plugins should hold shared rules by project type or responsibility; modules keep project-specific config. |
| `buildSrc` and included builds are identical | Both share build logic, but included builds have separate build boundaries and explicit declarations. |
| One `common.gradle` file is enough for an entire organization | Script plugins can help, but large convention suites need plugin IDs, structure, versioning, and testing. |
| Every project must apply the exact same convention plugin | Only matching project types should opt in; applications, libraries, and docs projects need different rules. |
| Editing a shared plugin does not affect other modules | Modules applying the plugin inherit behavioral changes; verify compatibility and manage versions. |
| With convention plugins, modules do not need build scripts | Modules still declare their own dependencies, main class, and specific configuration. |
| `subprojects {}` is always wrong | Cross-project configuration still has valid uses; convention plugins are usually clearer for module-type rules. |

## 17. Roadmap for Adopting Shared Conventions in an Organization

You can roll out conventions step by step:

1. **Inventory existing builds:** compare plugins, Java toolchains, compiler options, tests, dependencies, and publishing across projects.
2. **Identify what is genuinely shared:** distinguish mandatory policies from module-specific choices.
3. **Pick the right mechanisms:** Version Catalogs for versions, platforms for dependency alignment, convention plugins for configuration and tasks, settings plugins for build-wide rules.
4. **Create build logic:** start with an included build `build-logic` in multi-project builds or binary plugins when sharing across repositories.
5. **Split plugins by project type:** library, application, service, testing, or publishing.
6. **Migrate one pilot module:** apply the plugin while retaining necessary module-specific configuration.
7. **Verify behavior:** inspect the task graph, compiler options, test configuration, and outputs.
8. **Expand gradually:** migrate similar modules and document justified exceptions.
9. **Manage versions:** publish new versions or update build logic through code review.
10. **Maintain documentation:** document plugin IDs, applicability scope, default rules, and extension points.

Do not start by stuffing every duplicated line into one giant plugin. First understand why projects share configuration and whether they are genuinely the same project type. Two rules happening to share a value do not necessarily belong to the same responsibility.

## 18. Key Principles to Remember

Convention plugins help organizations reuse build rules without duplicating configuration across every module. Within a single build, an included build `build-logic` provides a clean way to develop multiple convention plugins. Across multiple independent repositories, binary plugins can be published so each project declares the plugin ID and version it needs.

Use Version Catalogs for dependency aliases and versions, platforms or constraints for dependency alignment, convention plugins for build behavior, and settings plugins for build-wide rules. Split plugins by project type or responsibility, keep project-specific settings in modules, use lazy configuration APIs, and test plugins as part of build infrastructure.

When conventions are managed centrally, teams can raise build standards version by version, track which projects have adopted them, and reduce unintended drift across modules. That makes builds easier to maintain while keeping each project extensible.
