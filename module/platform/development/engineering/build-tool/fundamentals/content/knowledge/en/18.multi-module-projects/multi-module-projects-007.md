# Sharing Versions, Configuration, and Conventions in a Controlled Manner

When a Java application grows into multiple modules, each module typically has its own build script, dependencies, and responsibilities. If every module picks its own library versions, declares its own repositories, and configures compilers, tests, or packaging independently, the build quickly becomes difficult to manage. Conversely, dumping everything into a single global configuration can force modules to receive dependencies or rules they do not need.

The goal of a multi-module build is **to share only the policies that must be standardized while keeping each module's responsibilities clear**. In Gradle, you can use Settings to manage build structure and repositories, a Version Catalog or platform to manage versions, convention plugins to package conventions, and project dependencies to express inter-module relationships. Maven provides parent POMs, `dependencyManagement`, `pluginManagement`, properties, and BOMs to organize configuration in a similar way.

There is no single mechanism suited for every kind of configuration. You must determine what belongs to the entire build, what belongs to a group of modules, and what belongs only to a specific module. This lesson explains how to define those boundaries and apply them in a multi-module project.

## 1. Why Share Configuration in a Controlled Manner?

Suppose a system has the following modules:

```text
order-platform/
├── settings.gradle.kts
├── build.gradle.kts
├── api/
├── application/
├── domain/
├── persistence/
└── reporting/
```

The modules may need shared conventions:

- The same Java toolchain version.
- The same dependency repository sources.
- The same JUnit or logging library version.
- The same way of running tests and generating reports.
- The same quality checks and code formatting rules.
- The same conventions for `group`, `version`, and artifact metadata.

However, not every module needs every library. `domain` might only need the Java Library plugin and a few small libraries; `application` needs the plugin to run the application; `persistence` needs a database driver; `reporting` might need a reporting library. If the root project adds every dependency to all modules, the build creates bloated classpaths and blurs module boundaries.

Controlled sharing solves two problems simultaneously:

1. **Consistency:** modules follow the same policies for versions, toolchains, repositories, and build quality.
2. **Independence:** each module applies only the plugins, dependencies, and tasks suited to its role.

## 2. Classifying Configuration Scope Before Sharing

Before deciding where to place configuration, classify it by scope:

| Scope | Examples | Typically appropriate location in Gradle |
|---|---|---|
| Entire build | Root project name, project list, plugin repositories, dependency repositories, repository rules | `settings.gradle(.kts)` |
| Organization-wide or multi-repo | Standard version catalog, shared convention plugins, published platform | Version Catalog, build logic plugins, or separate platform artifact |
| Group of modules with same role | Toolchain, test framework, quality checks for Java libraries | Convention plugin |
| Single module | Module-specific dependencies, custom tasks, database adapter config | Module's `build.gradle(.kts)` |
| Single task | Input/output files, execution options, cache and incremental behavior | Corresponding task type or task configuration |

For example, the Maven Central repository is usually a build-wide policy. Jackson's version can be managed centrally, while only modules that actually use Jackson declare it. A Java library convention can set the toolchain and shared test configuration for library modules. A code generation task belongs only to the module that needs to generate code.

Placing configuration at the right scope helps readers see why a module receives a plugin or dependency. Global configuration should be reserved for things that genuinely apply to the entire build; role-based configuration should be encapsulated into named conventions.

## 3. Settings Manages Build Structure and Build-Wide Policy

### 3.1. Declaring Modules Once

In Gradle, `settings.gradle` or `settings.gradle.kts` defines which projects make up the build:

```kotlin
// settings.gradle.kts
rootProject.name = "order-platform"

include(
    "api",
    "application",
    "domain",
    "persistence",
    "reporting"
)
```

Each project has its own path such as `:domain` or `:persistence`. Gradle uses this path to identify projects in the build. Including a project does not automatically apply the Java plugin, add dependencies, or make other projects depend on it. Those relationships are declared separately.

If a physical directory differs from the project path, it can be mapped explicitly:

```kotlin
include("application")
project(":application").projectDir = file("apps/order-service")
```

The project path remains `:application`, even though the contents reside in `apps/order-service`.

### 3.2. Managing Dependency Repositories in Settings

If all modules use the same repositories, declare them at the build level:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven {
            url = uri("https://repo.example.com/releases")
        }
    }
}
```

Projects in the build can use repositories managed in Settings. To prevent modules from adding off-policy repositories on their own, you can choose this mode:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

With `FAIL_ON_PROJECT_REPOS`, the build fails if any project declares its own repositories. This enforces a clear centralized policy. If the organization needs to allow specific projects to add extra repositories, choose the appropriate `repositoriesMode` and document when exceptions are allowed.

Do not add internal repositories to every module just to work around resolution errors. Define which repositories are trusted, which host releases/snapshots, and their authentication policies. Credentials should come from environment variables or a secret store; never commit passwords or tokens into build scripts.

### 3.3. Distinguishing Plugin Repositories from Dependency Repositories

Gradle has two distinct repository groups:

```kotlin
// settings.gradle.kts
pluginManagement {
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
```

`pluginManagement.repositories` is used to resolve plugins requested in `plugins` blocks. `dependencyResolutionManagement.repositories` is used to resolve project libraries. Configuring one group does not automatically configure the other.

### 3.4. Setting Plugin Version Rules at the Build Level

Settings can also provide default versions for plugins:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }

    plugins {
        id("org.springframework.boot") version "3.3.5"
        id("com.diffplug.spotless") version "6.25.0"
    }
}
```

Modules can request a plugin by ID without repeating the version:

```kotlin
plugins {
    id("org.springframework.boot")
}
```

Default versions in `pluginManagement.plugins` apply to plugin requests that do not specify their own version. This is useful when multiple modules need the same plugin version. For a plugin used in only one module, declaring it locally may still be worth considering if that makes the configuration easier to follow.

## 4. Centralizing Version Declarations with a Version Catalog

### 4.1. A Single Source of Names and Versions

The default Gradle Version Catalog lives at `gradle/libs.versions.toml`. Projects within the same build can use the `libs` catalog to reference dependency and plugin aliases.

For example:

```toml
[versions]
jackson = "2.17.2"
slf4j = "2.0.13"
junit = "5.10.3"
spring-boot = "3.3.5"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
```

Modules use aliases:

```kotlin
dependencies {
    implementation(libs.jackson.databind)
    implementation(libs.slf4j.api)
    testImplementation(libs.junit.jupiter)
}
```

When Jackson needs to be upgraded, maintainers update the version in the catalog. Modules referencing the alias receive the updated definition without editing coordinates in every build script.

### 4.2. A Catalog Does Not Automatically Add Dependencies to Every Project

A catalog only defines aliases and versions. It does not automatically add dependencies to every module's classpath. Each module still declares the libraries it actually needs:

```kotlin
// domain/build.gradle.kts
dependencies {
    implementation(libs.slf4j.api)
}
```

```kotlin
// reporting/build.gradle.kts
dependencies {
    implementation(libs.jackson.databind)
}
```

If `domain` does not use Jackson, do not add `libs.jackson.databind` to that module just because the alias exists. This keeps the dependency graph small and accurately reflects each module's responsibilities.

### 4.3. Centralizing Plugin Aliases

A catalog can also declare plugins:

```toml
[versions]
spring-boot = "3.3.5"

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
```

In the root project, you can declare the plugin without applying it:

```kotlin
// root build.gradle.kts
plugins {
    alias(libs.plugins.spring.boot) apply false
}
```

Modules that need the plugin apply the alias:

```kotlin
// application/build.gradle.kts
plugins {
    alias(libs.plugins.spring.boot)
}
```

`apply false` lets the root manage the plugin request and version without applying that plugin to the root project. Child modules can then use the same alias. Choose one consistent plugin version management mechanism across Version Catalog, `pluginManagement`, and root `plugins` to avoid scattered, hard-to-trace declarations.

### 4.4. Catalogs and Platforms/BOMs Serve Different Roles

A Version Catalog reduces repetition of coordinates and versions in build scripts. A platform or BOM aligns the versions of a compatible group of libraries.

For example:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

A platform supplies version constraints; the project still declares the starters it actually uses. You can declare BOM coordinates in the catalog and use `platform(libs.spring.boot.bom)` to centralize the BOM version. Catalogs and platforms complement each other rather than replacing one another.

When multiple modules use the same Spring library suite, a dedicated platform module or framework-published BOM keeps versions synchronized. Do not try to solve every conflict by repeating the same version across many independent aliases without an alignment policy.

## 5. Convention Plugins: Sharing Configuration by Role

### 5.1. Why Not Just Use the Root Build Script?

Some repeated configuration goes beyond versions. Many Java libraries may need the same toolchain, test framework, compiler options, and quality checks. Copying the same block into every `build.gradle` forces edits across many files for every change.

You could put configuration inside `subprojects { ... }`, but that easily applies settings to modules that do not share the same role. For instance, a project solely for managing versions or an application packaging project may not need full Java library configuration.

A convention plugin packages a named set of rules and is applied only to modules that need it. Plugin names express roles such as `company.java-library` or `company.spring-service`.

### 5.2. Build Logic Structure

A common pattern is placing convention plugins in an included build named `build-logic`:

```text
order-platform/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── company.java-library.gradle.kts
├── domain/
├── persistence/
└── application/
```

In main Settings:

```kotlin
// settings.gradle.kts
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "order-platform"
include("domain", "persistence", "application")
```

`includeBuild("build-logic")` brings the plugin build into plugin resolution. Build logic is compiled as a separate build and supplies plugins to the main build.

### 5.3. Defining a Convention Plugin

`build-logic/build.gradle.kts` can use the Kotlin DSL plugin to compile build logic:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}

gradlePlugin {
    plugins {
        register("javaLibraryConventions") {
            id = "company.java-library"
            implementationClass = "com.example.build.JavaLibraryConventionPlugin"
        }
    }
}
```

The plugin implementation can configure a Java library:

```kotlin
package com.example.build

import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.plugins.JavaLibraryPlugin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion

class JavaLibraryConventionPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.pluginManager.apply(JavaLibraryPlugin::class.java)

        project.extensions.configure(JavaPluginExtension::class.java) {
            toolchain.languageVersion.set(JavaLanguageVersion.of(21))
        }

        project.tasks.withType(Test::class.java).configureEach {
            useJUnitPlatform()
        }
    }
}
```

This plugin applies `java-library`, selects Java toolchain 21, and configures `Test` tasks to use JUnit Platform. Modules applying the plugin receive the same conventions.

In real build logic, declare the plugins and libraries needed by the implementation inside `build-logic`'s own build. Do not assume the main build's Version Catalog automatically appears inside an included build; an included build has its own Settings and dependency resolution configuration. If you want to share a catalog, import or configure it explicitly.

### 5.4. Applying Conventions by Module Role

The `domain` module:

```kotlin
// domain/build.gradle.kts
plugins {
    id("company.java-library")
}

dependencies {
    // Only dependencies domain truly needs
}
```

The `persistence` module:

```kotlin
// persistence/build.gradle.kts
plugins {
    id("company.java-library")
}

dependencies {
    implementation(project(":domain"))
    // Add persistence-specific drivers and libraries here
}
```

The `application` module can use a different plugin:

```kotlin
// application/build.gradle.kts
plugins {
    application
}

application {
    mainClass.set("com.example.order.OrderApplication")
}

dependencies {
    implementation(project(":domain"))
    implementation(project(":persistence"))
}
```

The two library modules share the convention. `application` has its own configuration suited to running an application. If `application` also needs shared rules, create a separate `company.application` convention plugin rather than forcing it to apply the Java library convention.

### 5.5. What Should a Convention Plugin Contain?

A good convention plugin typically contains stable, meaningful rules for a group of projects:

- Applying necessary foundational plugins.
- Configuring Java toolchain and compiler options.
- Configuring test frameworks and test logging.
- Registering shared quality check tasks.
- Setting packaging or publishing rules suited to the module's role.
- Configuring dependency constraints or genuinely mandatory shared dependencies.

Do not put optional dependencies into a convention plugin. For example, a PostgreSQL driver should be declared only in the `persistence` module if other modules do not need it. A convention plugin for all Java libraries should not silently add HTTP client, JSON, or database libraries to every module.

## 6. Sharing Configuration with `allprojects` and `subprojects`

Gradle provides convenience blocks in the root project:

```groovy
allprojects {
    group = 'com.example.order'
    version = '1.0.0'
}

subprojects {
    repositories {
        mavenCentral()
    }
}
```

- `allprojects` configures the root project and child projects.
- `subprojects` configures only child projects.

These blocks can work for simple properties or rules that genuinely apply broadly. However, if they contain extensive plugin logic, dependencies, tasks, or callbacks, the root build script becomes a source of hidden side effects.

Common risks:

- A module that does not need the Java plugin gets general Java configuration applied to it.
- New modules automatically inherit unrelated dependencies or tasks.
- It becomes hard to tell whether configuration comes from the root file or the module's own build script.
- Configuration logic is hard to reuse outside the current build.
- Cross-project configuration can increase coupling between projects and hinder configuration cache optimization.

For large builds, convention plugins usually make intent clearer: whichever module needs the Java library convention actively applies that plugin. `allprojects`/`subprojects` remain useful when the scope is genuinely uniform, provided their contents are kept short and predictable.

## 7. Sharing Dependencies While Preserving Module Boundaries

### 7.1. Project Dependencies Express Usage Relationships

If `persistence` uses `domain`'s API, declare that relationship:

```kotlin
// persistence/build.gradle.kts
dependencies {
    implementation(project(":domain"))
}
```

Do not add `domain`'s outputs via a raw file path or copy classes into `persistence`. A project dependency helps Gradle understand project relationships, resolve variants, and schedule required tasks.

### 7.2. Choosing `api` vs. `implementation`

With `java-library`, `api` is used for dependencies whose types or APIs are exposed through the library's public API; `implementation` is used for internal dependencies.

```kotlin
plugins {
    `java-library`
}

dependencies {
    api(project(":domain-api"))
    implementation("org.slf4j:slf4j-api:2.0.13")
}
```

If a public method of the library returns a type from `domain-api`, consumers need to see that dependency on their compile classpath, so `api` may be appropriate. If SLF4J is only used inside the implementation, `implementation` is usually the right choice.

Do not use `api` for every dependency just to avoid compile errors. Doing so leaks internal dependencies to consumers and widens the compile classpath. Conversely, using `implementation` for a type that appears in the public API can prevent consumers from compiling.

### 7.3. Avoiding Circular Dependencies Between Projects

An undesirable example:

```text
domain  ---> persistence
   ^             |
   |             v
   +----------- application
```

If `domain` needs `persistence` while `persistence` also needs `domain`, the two modules form a circular relationship. This usually signals unclear architectural boundaries. You can extract interfaces/ports into an intermediate module or invert dependencies so implementations depend on abstractions.

A structure that is usually easier to control:

```text
application ---> persistence ---> domain-api
      |                              ^
      +------------------------------+
```

This diagram illustrates one option. Actual architecture may differ, but the dependency graph should express deliberate dependency directions and avoid unnecessary cycles.

## 8. Sharing Tasks and Execution Rules Lazily

When multiple projects need to configure tasks of the same type, use lazy configuration APIs:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    testLogging {
        events("failed", "skipped")
    }
}
```

In a convention plugin, you can use `configureEach` to configure tasks as they are created or requested. For new tasks, prefer `tasks.register` over eager task creation:

```kotlin
tasks.register("printModuleName") {
    group = "help"
    description = "Prints the current project path."

    doLast {
        logger.lifecycle("Project: ${project.path}")
    }
}
```

Lazy task registration saves Gradle from creating and configuring every task upfront when not used. In multi-module builds, this can improve configuration time and support the configuration cache.

Avoid accessing another project's tasks by probing containers or using `afterEvaluate` to wait for configuration. When one project needs outputs from another, model the dependency via project dependencies or proper task inputs/outputs. From there, the build tool can establish ordering and pass data cleanly.

## 9. Do Not Confuse Multi-Project Builds with Composite Builds

Gradle has two ways of organizing multiple build parts that are often confused:

| Concept | Characteristics | Example Use Case |
|---|---|---|
| Multi-project build | Multiple projects belong to a single build, declared in Settings with `include` | An application consisting of `domain`, `persistence`, `api`, and `application` |
| Composite build | Multiple independent builds combined using `includeBuild` | Consuming internal build plugins or replacing a repository dependency with a source build during development |

A multi-project build has one main Settings file and project paths such as `:domain` and `:api`. A composite build can combine multiple independent builds, each with its own Settings and lifecycle.

Example included build for build logic:

```kotlin
pluginManagement {
    includeBuild("build-logic")
}
```

Here `build-logic` is a separate build brought into plugin resolution. It is not an ordinary subproject of the root project. This is useful for developing convention plugins, while also meaning it has its own dependency resolution and configuration.

If a library's source is developed in another repository, a composite build can also substitute a published module dependency with a project from an included build via dependency substitution. Use that mechanism deliberately so local builds reflect the dependencies that CI or production will actually use.

## 10. Maven: Sharing via Parent POM, dependencyManagement, and pluginManagement

Maven organizes multi-module configuration primarily through a parent POM and inheritance.

### 10.1. Parent POM and Aggregator

A POM can serve both as a parent for child modules and as an aggregator listing modules in a reactor build:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.order</groupId>
    <artifactId>order-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>domain</module>
        <module>persistence</module>
        <module>application</module>
    </modules>
</project>
```

`<modules>` defines which projects participate in the reactor build. `<parent>` in a child POM defines which POM the module inherits from. The two concepts are often used together but have distinct meanings: an aggregator orchestrates building multiple modules; a parent supplies inherited configuration.

### 10.2. Managing Dependency Versions

A parent POM can set properties and `dependencyManagement`:

```xml
<properties>
    <jackson.version>2.17.2</jackson.version>
    <slf4j.version>2.0.13</slf4j.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>${slf4j.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Child modules declare the dependencies they need without repeating versions:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

`dependencyManagement` manages versions and certain dependency attributes when a module declares the dependency. It does not automatically add every listed dependency onto every module's classpath.

### 10.3. Importing a BOM

A parent POM can import a BOM to manage a compatible group of libraries:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.3.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Child modules can declare starters without repeating versions. The BOM centralizes framework versions; the parent POM centralizes policies for modules in the system. Do not manually specify versions on individual starters when the BOM already manages them and the project has no reason to override them.

### 10.4. Managing Plugin Versions with pluginManagement

A parent POM can also manage plugin versions and configuration:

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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` manages default versions and configuration of plugins when those plugins are activated in an appropriate build. It does not mean every plugin listed there executes automatically. The `<build><plugins>` section is what binds plugins into a project's build.

### 10.5. Limits of Maven Inheritance

A parent POM helps reduce repetition, but an oversized parent can saddle every module with hard-to-understand configuration. Some modules may need custom configuration or a different parent. Keep the parent focused on truly shared rules and use separate profiles/plugins when needs diverge by environment or role.

## 11. End-to-End Example: Organizing a Gradle Multi-Project Build

Suppose a system consists of a `domain` library, a `persistence` library, and an `application`. The goal is to standardize Java 21, JUnit Platform, repositories, and dependency versions while letting each module declare its own libraries.

### 11.1. Directory Structure

```text
order-platform/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── build-logic/
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── company.java-library.gradle.kts
├── domain/
│   └── build.gradle.kts
├── persistence/
│   └── build.gradle.kts
└── application/
    └── build.gradle.kts
```

### 11.2. Settings

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "order-platform"
include("domain", "persistence", "application")
```

### 11.3. Version Catalog

```toml
[versions]
slf4j = "2.0.13"
junit = "5.10.3"
jackson = "2.17.2"

[libraries]
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

### 11.4. Convention Plugin for Java Libraries

```kotlin
// build-logic/src/main/kotlin/company.java-library.gradle.kts
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

For the convention plugin to have ID `company.java-library`, build logic needs to register the plugin with the corresponding ID and implementation or use Gradle's precompiled script plugin mechanism. The precompiled script file above derives its ID from its filename if build logic enables the Kotlin DSL plugin.

### 11.5. The domain Module

```kotlin
plugins {
    id("company.java-library")
}

dependencies {
    testImplementation(libs.junit.jupiter)
}
```

### 11.6. The persistence Module

```kotlin
plugins {
    id("company.java-library")
}

dependencies {
    implementation(project(":domain"))
    implementation(libs.slf4j.api)
    testImplementation(libs.junit.jupiter)
}
```

### 11.7. The application Module

```kotlin
plugins {
    application
}

application {
    mainClass.set("com.example.order.OrderApplication")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencies {
    implementation(project(":domain"))
    implementation(project(":persistence"))
    implementation(libs.jackson.databind)
}
```

In this example:

- Settings manages projects, plugin repositories, and dependency repositories.
- The Version Catalog manages version aliases.
- The convention plugin applies Java library conventions to `domain` and `persistence`.
- Each module declares dependencies matching its role.
- `application` uses the Application plugin to run and distribute the application.
- Project dependencies express relationships between modules.

The root build is not the place to declare every dependency for every module. Each piece of configuration has a clear scope and responsibility.

## 12. Sharing Configuration Across Multiple Repositories

An organization may have multiple independent repositories that still want to share build conventions. In that case, placing `build-logic` inside one multi-project build is not enough, because an included build belongs only to the build that includes it.

You can choose one of these approaches:

1. **Publish convention plugins:** package build logic as plugins and publish them to an internal plugin repository. Other repositories declare the plugin ID/version and apply it.
2. **Use an included build from a separate repository:** suitable while actively developing plugins or when build logic and consuming projects need simultaneous changes. Manage source checkouts and versions in CI.
3. **Share a Version Catalog:** publish or import a shared catalog to standardize aliases/versions; each build still decides which dependencies to use.
4. **Publish a platform/BOM:** provide a set of dependency constraints so multiple projects align library versions.
5. **Use a parent POM or Maven BOM:** in the Maven ecosystem, publish a parent POM or BOM for repositories to inherit/import.

When sharing across repositories, version the convention plugins and platforms themselves. Build logic is a product that must be released, tested, and upgraded intentionally. Do not have every repository point directly at a mutable source branch without change control.

## 13. Sharing Across Environments Without Duplicating Build Scripts

Some configuration varies between local, CI, staging, or production. Do not create separate build scripts for each environment if only configuration values differ.

You can use a Gradle project property or environment variable:

```kotlin
val targetEnvironment = providers.gradleProperty("targetEnvironment")
    .orElse("dev")

tasks.register("printTargetEnvironment") {
    doLast {
        logger.lifecycle("Target environment: ${targetEnvironment.get()}")
    }
}
```

Run:

```bash
./gradlew printTargetEnvironment -PtargetEnvironment=staging
```

Or use an environment variable following Gradle conventions:

```text
ORG_GRADLE_PROJECT_targetEnvironment=production
```

For sensitive values such as tokens or passwords, use your CI secret store and pass them only to steps that need them. Do not place secrets in a Version Catalog, build scripts, or committed config files.

If a property affects a task's output, declare it as a task input so Gradle knows when the task must re-run. Do not read an implicit environment variable directly inside a task action and expect incremental builds or the build cache to always detect changes.

## 14. Sharing Patterns That Easily Cause Problems

### 14.1. Putting Every Dependency in Root and Applying It to All Modules

This gives modules unnecessary dependencies, bloats compile/runtime classpaths, and obscures which module actually uses a library. Centralize versions via catalogs/platforms while keeping dependency declarations in consuming modules.

### 14.2. Repeating the Same Configuration Block Across Many Build Scripts

Copying toolchains, test logging, compiler options, and task registrations creates multiple places to maintain. When modules share a role, create a clearly named convention plugin.

### 14.3. Using `subprojects` to Apply Plugins Regardless of Role

Not every subproject is a Java library. A platform, build-logic, application, or documentation project may need different configuration. Apply convention plugins by role rather than pushing one broad configuration onto every project.

### 14.4. Putting Too Much Logic in the Root Build Script

The root script can turn into a home for other modules' tasks, `afterEvaluate`, cross-project access, and complex conditionals. This makes builds hard to understand and can impede the configuration cache. Extract stable logic into convention plugins or task types.

### 14.5. Sharing Versions Without Checking Compatibility

A catalog ensures modules use the same version, but it does not automatically guarantee libraries are compatible with each other. Use a BOM/platform when publishers provide compatible version sets; read release notes and run tests after upgrading.

### 14.6. Using One Convention Plugin for Different Roles

If application, library, and platform projects have different needs, one giant plugin full of conditionals on project names becomes hard to maintain. Split conventions by role so each plugin has one clear purpose.

### 14.7. Using File Paths Instead of Project Dependencies

Adding another project's output via a file path prevents Gradle from understanding project relationships and variants. Use `implementation(project(":domain"))` or `api(project(...))` depending on how the API is exposed.

## 15. Verifying That Shared Configuration Takes Effect

After organizing configuration, inspect the resulting build model.

### 15.1. Viewing Project Structure and Tasks

```bash
# View projects in the build
./gradlew projects

# View available tasks
./gradlew tasks --all

# View details for a specific task
./gradlew help --task test
```

`projects` confirms Settings included the right modules. `tasks --all` shows which tasks plugins and conventions created. `help --task` displays details of a specific task.

### 15.2. Viewing the Dependency Graph per Module

```bash
# Dependencies of domain
./gradlew :domain:dependencies

# Runtime classpath of application
./gradlew :application:dependencies --configuration runtimeClasspath

# Trace why a version was selected
./gradlew :application:dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

Inspecting each module helps catch misapplied dependencies or unexpected versions. If a library is only needed for tests, verify it does not appear on the application's main runtime classpath.

### 15.3. Running the Right Tasks

```bash
# Run tests for one module
./gradlew :domain:test

# Run build for one module
./gradlew :persistence:build

# Run the entire build
./gradlew build
```

Gradle executes only the requested task and its required prerequisite tasks. When running `:application:build`, Gradle can execute tasks for project dependencies such as `domain` or `persistence` according to the task graph.

### 15.4. Maven Equivalents

```bash
# View reactor modules
./mvnw -pl :order-platform help:evaluate -Dexpression=project.artifactId -q -DforceStdout

# View dependency tree
./mvnw -pl application dependency:tree

# Run reactor build
./mvnw verify
```

With Maven, you can use `-pl` to select a project in the reactor and `-am` to also build projects that the selected project depends on. For example:

```bash
./mvnw -pl application -am verify
```

`-am` (also make) instructs Maven to build the projects in the reactor that the selected project depends on. This is useful when checking a single module in a multi-module build.

## 16. Workflow for Designing Shared Configuration

When starting a multi-module build or refactoring an existing one, follow this sequence:

1. **List module roles.** Identify libraries, applications, platforms, adapters, test fixtures, and build logic.
2. **Define build-wide policies.** Decide which projects belong to the build, which repositories are permitted, and where plugin versions are resolved.
3. **Centralize versions.** Use a Version Catalog for aliases/versions and a BOM/platform for library groups needing alignment.
4. **Group conventions by role.** Create convention plugins for Java libraries, applications, or modules with special requirements.
5. **Keep dependencies where they are used.** Each module declares dependencies and project dependencies reflecting actual needs.
6. **Keep tasks lazy and boundaries clear.** Use proper task registration/configuration and avoid unnecessary cross-project logic.
7. **Manage environment configuration.** Pass values via properties or environment variables; keep secrets in a secret store.
8. **Inspect the actual model.** Review projects, tasks, and dependency graphs module by module.
9. **Upgrade under control.** Change versions centrally, read compatibility notes, and run tests/builds for affected modules.
10. **Document conventions.** Explain which convention plugin serves which role and how modules apply it.

## 17. Applied Exercise

A system has five modules: `domain`, `persistence`, `api`, `worker`, and `application`. All Java modules must use Java 21. All use JUnit Platform to run tests. Only `api` and `application` use Jackson; only `persistence` uses a JDBC driver; `application` depends on `api`, and `worker` depends on `domain` and `persistence`.

Design how to share configuration:

1. Which settings should be placed in `settings.gradle.kts`?
2. Where should the versions of Jackson, JUnit, and the JDBC driver be declared?
3. Should Jackson be added as a dependency to all projects to unify its version? Why or why not?
4. What convention plugin could be created for the Java libraries? Which modules should apply it?
5. Where should the Application plugin be applied?
6. How should project dependencies between modules be declared?
7. If the public API of `api` uses types from `domain`, should you consider `api` or `implementation`?
8. If you want to share configuration with another repository, when should you publish a convention plugin, a catalog, or a platform?
9. Which command verifies that `application`'s runtime classpath contains only necessary dependencies?
10. If CI uses a `staging` environment, how do you pass the property without creating a separate build script?

You can practice with a small Gradle multi-project build: declare Settings, create a Version Catalog, add a convention plugin in an included build, and apply the plugin to two Java libraries. Then run `./gradlew projects`, `./gradlew tasks --all`, `./gradlew :application:dependencies --configuration runtimeClasspath`, and `./gradlew build` to observe the effect of each configuration layer.

## 18. Principles for Long-Term Maintenance

- **Share policies, not dependencies blindly.** Versions can be centralized; dependencies still belong to the modules that use them.
- **Use Settings for build-wide decisions.** Project structure and repositories should have one clear source of control.
- **Use a Version Catalog for names and versions.** Use a platform/BOM when aligning a group of compatible libraries.
- **Use convention plugins for role-based rules.** Plugin names should communicate the project type and applied behavior.
- **Keep project dependencies explicit.** Inter-module relationships must be expressed with dependency declarations rather than file paths or manual build order.
- **Avoid overly broad global configuration.** Keep `allprojects` and `subprojects` short; role-based logic belongs in convention plugins.
- **Keep tasks lazy with explicit inputs/outputs.** This makes builds easier to optimize and reduces cross-project coupling.
- **Treat build logic like production source code.** Convention plugins need versioning, testing, and documentation.
- **Do not mix environment configuration and secrets.** Use project properties, environment variables, and secret stores for their intended purposes.
- **Verify module by module after changes.** Inspect the dependency graph and task graph, and run appropriate tests/builds.

In a multi-module project, good configuration is not the one that crams the most lines into the root project. Good configuration makes clear which policies are shared, which modules apply which conventions, and which dependencies truly belong to each module. Clear boundaries allow the team to upgrade, scale, and maintain the build without coupling modules to rules outside their responsibility.
