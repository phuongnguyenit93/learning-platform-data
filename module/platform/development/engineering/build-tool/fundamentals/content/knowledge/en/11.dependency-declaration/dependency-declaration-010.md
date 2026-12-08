# Centralizing Version Declarations and Reducing Duplicate Configuration

When a Java project has multiple modules, the same library may be declared across many `build.gradle` or `pom.xml` files. If each module writes its own versions, repositories, and identical options, configuration quickly becomes duplicated. A single library upgrade can require editing multiple files; if one module is missed, parts of the application may end up using different versions.

Build tools provide multiple mechanisms for organizing shared configuration. In Gradle, a **Version Catalog** centralizes dependency names and versions, a **platform/BOM** aligns versions across a group of libraries, and Settings configuration or convention plugins unify repositories and conventions across modules. In Maven, you can use properties, `dependencyManagement`, BOMs, and a parent POM to achieve similar goals.

What matters is distinguishing which problem each mechanism solves. Centralizing declarations avoids repeating information; managing versions in the dependency graph ensures compatible libraries are chosen together; convention plugins or a parent POM help modules follow a common configuration rule set.

## 1. Why Centralize Version Management?

Suppose a build has three modules `api`, `worker`, and `admin`. All three use Jackson:

```groovy
// api/build.gradle
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}

// worker/build.gradle
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}

// admin/build.gradle
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

These three declarations repeat the exact same coordinates and version. When upgrading Jackson to a new version, a maintainer must locate and edit all three places. If one module retains the old version, the build can resolve different graphs per module or produce unpredictable behavior.

Common problems when configuration is duplicated:

- **Harder upgrades:** a single version change requires editing many files.
- **Version drift:** modules accidentally use different versions.
- **Harder reviews:** readers must check multiple places to know the project's version policy.
- **Scattered configuration:** repositories, exclusions, dependency constraints, or shared options may be declared inconsistently.
- **Harder to reproduce:** local machines and CI can receive different configurations if each place adds its own values.

Centralizing configuration gives shared versions and conventions one clear place to be managed. Modules still declare the dependencies they themselves use, yet can reference the same version source or shared policy.

## 2. Levels of Configuration Centralization

Not every kind of configuration should be lumped into the same mechanism. You can distinguish three layers:

| Layer | Question to Answer | Typical Mechanism |
|---|---|---|
| Declaration and naming | Which dependency is used, what is its alias, where is the version referenced? | Gradle Version Catalog, Maven properties |
| Version alignment and resolution | Which versions should related library modules use in the dependency graph? | Gradle platform/BOM, dependency constraints, Maven BOM and `dependencyManagement` |
| Shared build conventions | Which repositories, plugins, toolchains, or test settings do modules use? | Gradle Settings, convention plugins, root build logic; Maven parent POM |

For example, a Version Catalog can define the alias `jackson-databind` and version `jackson`. Yet the catalog does not automatically place the library on the classpath, nor does it replace a BOM for aligning a group of libraries. Projects still must declare dependencies in the appropriate configurations.

## 3. Gradle Version Catalog

### 3.1. What Is a Version Catalog?

A Version Catalog is a central catalog of aliases, coordinates, and versions for dependencies or plugins. Gradle's default catalog is typically placed at `gradle/libs.versions.toml`. Gradle automatically loads this default file as a catalog named `libs`.

Build scripts can use generated accessors to reference dependencies without repeating coordinates and versions.

### 3.2. Declaring Versions and Libraries in TOML

Example `gradle/libs.versions.toml` file:

```toml
[versions]
jackson = "2.17.2"
slf4j = "2.0.13"
junit = "5.10.3"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
jackson-core = { module = "com.fasterxml.jackson.core:jackson-core", version.ref = "jackson" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

This file has two primary sections:

- `[versions]` defines named versions for reuse.
- `[libraries]` defines module aliases and references versions via `version.ref`.

`module` holds the `group:artifact` coordinates. When the version is referenced via `version.ref`, the alias uses the version declared in the `[versions]` section.

### 3.3. Using Aliases in Build Scripts

With Kotlin DSL (`build.gradle.kts`):

```kotlin
dependencies {
    implementation(libs.jackson.databind)
    implementation(libs.slf4j.api)
    testImplementation(libs.junit.jupiter)
}
```

With Groovy DSL (`build.gradle`):

```groovy
dependencies {
    implementation libs.jackson.databind
    implementation libs.slf4j.api
    testImplementation libs.junit.jupiter
}
```

Gradle generates accessors from aliases. Hyphens in an alias name become nested accessor segments; for instance, `jackson-databind` can be accessed via `libs.jackson.databind`.

When Jackson needs an upgrade, simply update the version:

```toml
[versions]
jackson = "2.18.0"
```

Aliases using `version.ref = "jackson"` will reference the new version. There is no need to edit every module using the alias.

### 3.4. An Alias Does Not Automatically Add a Dependency to the Project

An entry in the catalog is merely a referenceable definition. Declaring an alias in TOML does not mean all projects automatically receive that library. A project needing to use it still must declare it:

```groovy
dependencies {
    implementation libs.jackson.databind
}
```

Configurations such as `implementation`, `testImplementation`, `runtimeOnly`, or others continue to determine usage scope. The catalog only centralizes how dependencies are described.

### 3.5. Using Inline Versions or Version References

A library alias can contain a version directly:

```toml
[libraries]
some-library = { module = "com.example:some-library", version = "1.4.0" }
```

Or reference a shared version:

```toml
[versions]
some-library = "1.4.0"

[libraries]
some-library = { module = "com.example:some-library", version.ref = "some-library" }
```

If multiple modules of the same library or multiple aliases need to share one version, `version.ref` reduces duplication. If an artifact has an independent version and is used in only one place, an inline version can also be clear. What matters is keeping the version policy clear and avoiding creating excessive unnecessary version names.

### 3.6. Using Bundles to Group Dependencies Often Used Together

Catalogs support bundles, allowing multiple aliases to be grouped into a named collection:

```toml
[versions]
jackson = "2.17.2"
slf4j = "2.0.13"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }

[bundles]
json-logging = ["jackson-databind", "slf4j-api"]
```

Projects can declare the bundle:

```groovy
dependencies {
    implementation libs.bundles.json.logging
}
```

Bundles reduce declaration lines when a group of libraries is routinely used together. However, a bundle is still merely a way to group dependency declarations. It does not create a platform and does not guarantee the libraries have mutually compatible versions.

Do not create overly broad bundles or lump together dependencies that merely happen to appear together. A bundle should represent a meaningful grouping in how the project uses them.

### 3.7. Using a Catalog Across Multiple Modules

Projects in the same Gradle build can use the default `libs` catalog. When each module has its own build script, they can still reference the same aliases:

```groovy
// api/build.gradle
dependencies {
    implementation libs.jackson.databind
}

// worker/build.gradle
dependencies {
    implementation libs.jackson.databind
    testImplementation libs.junit.jupiter
}
```

Both modules use the same alias and therefore the same version definition in the catalog. Each module still decides which dependencies it actually needs.

### 3.8. Additional Catalogs or Catalogs from Other Files

Gradle lets you create additional version catalogs in Settings:

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    versionCatalogs {
        create("testLibs") {
            from(files("gradle/test-libs.versions.toml"))
        }
    }
}
```

Build scripts can then use the `testLibs` catalog with its corresponding accessor. Usually, one clear `libs` catalog is enough for most projects. Only create multiple catalogs when there is a sensible management boundary, such as a separate testing tools catalog or a shared catalog imported from build conventions.

## 4. Using Platforms and BOMs to Align Versions

### 4.1. Catalogs and BOMs Solve Two Different Problems

A Version Catalog centralizes coordinates, aliases, and versions so build scripts do not repeat dependency strings. A BOM (Bill of Materials) or platform describes a compatible set of versions across multiple modules.

For example, a framework has multiple modules such as core, web, security, and test. The framework publisher can provide a BOM to specify versions designed to work together. If you set each module's version manually in a catalog, the project could still accidentally mix incompatible versions.

In that case, the BOM/platform is the source of version policy for the dependency graph. The catalog can still be used to assign aliases to the dependencies the project declares.

### 4.2. Importing a Maven BOM in Gradle

Gradle can consume a Maven BOM via `platform(...)`:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.3.5')
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
```

The BOM supplies dependency constraints so Spring Boot modules have aligned versions. The starters still must be declared if the project wants to use them. Merely importing the BOM does not automatically place every dependency in the BOM onto the classpath.

If you want to centralize the BOM version in a catalog, you can declare:

```toml
[versions]
spring-boot = "3.3.5"

[libraries]
spring-boot-bom = { module = "org.springframework.boot:spring-boot-dependencies", version.ref = "spring-boot" }
spring-boot-web = { module = "org.springframework.boot:spring-boot-starter-web" }
spring-boot-validation = { module = "org.springframework.boot:spring-boot-starter-validation" }
```

Then use them in the build script:

```groovy
dependencies {
    implementation platform(libs.spring.boot.bom)
    implementation libs.spring.boot.web
    implementation libs.spring.boot.validation
}
```

In the example, the catalog holds the BOM's coordinates and version, while the BOM provides managed versions for the starters. The two mechanisms work together without replacing each other.

### 4.3. Creating an Internal Platform for Your Organization

If an organization has multiple projects that need to use a shared set of versions, it can create a Gradle platform project using the `java-platform` plugin:

```groovy
// platform/build.gradle
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'org.slf4j:slf4j-api:2.0.13'
        api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
        api 'org.junit.jupiter:junit-jupiter:5.10.3'
    }
}
```

Modules consuming the platform:

```groovy
dependencies {
    implementation platform(project(':platform'))
    implementation 'org.slf4j:slf4j-api'
    implementation 'com.fasterxml.jackson.core:jackson-databind'
}
```

The platform publishes version constraints. Consuming modules declare the dependencies they actually use yet can omit repeating versions because the platform already manages them.

A platform is a project dedicated to version management, not a normal application. It is useful when an organization wants to publish a standard version set across many modules or repositories.

### 4.4. Dependency Constraints

When a full BOM is unnecessary, Gradle lets you declare constraints:

```groovy
dependencies {
    constraints {
        implementation('com.fasterxml.jackson.core:jackson-core:2.17.2') {
            because 'Align Jackson modules to the same release line'
        }
    }
}
```

A constraint influences the selected version if that module appears in the graph. The constraint itself does not necessarily add the module to the graph. This differs from a dependency declaration:

- A dependency declaration requests the module be present in the configuration.
- A dependency constraint provides a version rule for the module when it is requested.

Do not use a constraint in place of a dependency declaration when the project directly needs the library's API.

### 4.5. Standard Platform and enforcedPlatform

Gradle has `platform(...)` and `enforcedPlatform(...)`. A standard platform brings constraints into resolution; other requests in the graph can still affect the selected version according to Gradle's rules. `enforcedPlatform` enforces versions more strongly and can propagate that influence to consuming projects.

Use `enforcedPlatform` only when a mandatory version policy is genuinely needed and the impact on consumers is understood. For libraries published for other projects to consume, an enforced platform can impose choices that consumers do not want. In many cases, a standard platform or constraints are a more flexible choice.

## 5. Centralizing Repositories and Dependency Configuration in Gradle

### 5.1. Declaring Repositories in Settings

In a multi-module build, if every `build.gradle` declares `mavenCentral()` on its own, repository configuration is duplicated. Gradle lets you manage dependency repositories at the Settings level:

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

rootProject.name = "order-platform"
include("api", "worker", "admin")
```

When repositories are managed in Settings, projects can share the repository list. `dependencyResolutionManagement` also supports `repositoriesMode` to decide how to handle projects that declare repositories themselves.

Example:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

`FAIL_ON_PROJECT_REPOS` fails the build if a project declares its own repositories, helping enforce centralized policy. Other modes behave differently; choose according to the level of control the organization wants.

### 5.2. Distinguishing Plugin Repositories from Dependency Repositories

Plugin repositories are configured in `pluginManagement.repositories`. Repositories for project libraries are configured in `dependencyResolutionManagement.repositories` or a project's `repositories`.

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

Centralizing repositories ensures every module uses the same artifact sources, reducing cases where one module looks up a library in a private repository unknown to other modules. For internal repositories, manage credentials through the build environment's secure mechanisms; never write tokens or passwords into committed files.

## 6. Maven Properties to Reduce Version Duplication

### 6.1. Using Properties for Versions

In Maven, versions can be declared under `<properties>`:

```xml
<properties>
    <jackson.version>2.17.2</jackson.version>
    <slf4j.version>2.0.13</slf4j.version>
</properties>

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
```

When upgrading Jackson, you only need to change `<jackson.version>`. Every dependency referencing this property will use the new version.

Properties help reduce repeated version strings, though each module may still have to declare dependency coordinates and reference the property. In multi-module builds, a parent POM and `dependencyManagement` can centralize further.

### 6.2. Parent POM and dependencyManagement

A parent POM can manage dependency versions for child modules:

```xml
<!-- Parent pom.xml -->
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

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

    <modules>
        <module>api</module>
        <module>worker</module>
    </modules>
</project>
```

Child modules can declare dependencies without repeating versions:

```xml
<!-- api/pom.xml -->
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

`dependencyManagement` supplies the managed version and configuration when a child module declares a dependency. It does not automatically add the dependency to every module's classpath. Any module needing Jackson still must declare it in `<dependencies>`.

### 6.3. Importing a BOM in Maven

When a framework provides a BOM, the parent POM can import the BOM inside `dependencyManagement`:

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

Modules can then declare starters without repeating versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

A BOM centralizes versions for a library ecosystem. A parent POM centralizes configuration for the project's child modules. The two mechanisms can be combined: the parent POM imports the BOM and child modules inherit from the parent.

### 6.4. `dependencies` and `dependencyManagement` Are Different

| POM Section | Function |
|---|---|
| `<dependencies>` | Declares actual dependencies of the project |
| `<dependencyManagement>` | Manages default version, scope, and configuration for dependencies when declared or inherited within the appropriate scope |
| `<properties>` | Defines named values to reference elsewhere in the POM |
| BOM import | Imports a set of dependency management rules from another POM |

A dependency appearing in `dependencyManagement` does not automatically become a direct dependency. This resembles the difference between a version catalog/constraint and a dependency declaration in Gradle: where versions are managed is not necessarily where libraries are requested to appear on the classpath.

## 7. Centralizing Plugins and Shared Build Configuration

Beyond dependency versions, multi-module builds often repeat repositories, Java toolchains, test options, and plugins. These parts can be organized at an appropriate scope.

### 7.1. Gradle Convention Plugins

A convention plugin packages shared configuration for a category of modules. For instance, Java libraries in an organization all need Java 21, JUnit Platform, and certain check rules.

A convention plugin can apply the Java Library plugin, configure the toolchain, and configure tests. Modules simply apply the convention plugin instead of repeating all configuration.

```groovy
// In build-logic/src/main/groovy/company.java-library-conventions.gradle
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Module applies it:

```groovy
plugins {
    id 'company.java-library-conventions'
}
```

Convention plugins are suited for sharing **how builds are configured**. Version Catalogs are suited for sharing **dependency names and versions**. Both can be used together: a convention plugin applies standard configuration and references dependency aliases from the catalog.

### 7.2. Maven Parent POM

A parent POM can manage:

- Shared `properties`.
- `dependencyManagement`.
- `pluginManagement`.
- Compiler, test, and other plugin configurations.
- Repositories or distribution management per organizational policy.

Modules inheriting from the parent can reuse that configuration without copying every section into each POM. However, a parent POM that is too large or holds many unrelated settings can make child modules hard to understand. Keep the parent focused on genuinely shared conventions.

## 8. Avoiding Duplicate Configuration While Keeping Dependencies Clear

Centralizing versions does not mean lumping all dependencies of every module into one list and applying it to all of them. Each module should still declare only the libraries it uses.

For example, `api` needs Jackson while `worker` only needs SLF4J. Both can use the same catalog:

```groovy
// api/build.gradle
dependencies {
    implementation libs.jackson.databind
}

// worker/build.gradle
dependencies {
    implementation libs.slf4j.api
}
```

The catalog lets both share the same version source. It does not force worker to receive Jackson or api to receive JUnit if unneeded.

Principles to keep:

- **Centralize versions, keep dependency declarations per module.** Each module declares what it actually uses.
- **Use a BOM/platform for groups of libraries needing alignment.** Do not artificially synchronize unrelated versions just because they appear in the same catalog.
- **Use convention plugins for repeated configuration.** Avoid copying task blocks, toolchains, and test options.
- **Keep repositories under shared policy.** Avoid individual modules adding arbitrary repositories without reason.
- **Avoid excessive aliases or bundles.** Names should reflect the component and intended usage.
- **Do not declare versions at multiple layers without understanding precedence.** If a catalog, platform, and constraint all act on one module, check the actual resolution outcome.

## 9. Common Errors When Centralizing Version Management

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `libs.some.library` is not recognized | Wrong alias or catalog not loaded | Check TOML, alias name, and generated accessor |
| Module still uses the old version | Build script still declares an explicit version or uses another catalog | Search all declarations, identify the effective version source |
| BOM does not add libraries to the classpath | BOM only manages versions, does not declare used dependencies | Declare the library in `dependencies` or `<dependencies>` |
| Modules still resolve different versions | Platform not applied to the required configuration or graphs differ | Check configurations and dependencyInsight |
| A module has excess dependencies | Overly broad shared bundle or convention | Keep dependency declarations tailored to module needs |
| Gradle reports project repositories are forbidden | `repositoriesMode` enforces Settings repositories | Move repositories to Settings or adjust policy intentionally |
| Maven module does not pick up managed version | Module does not inherit parent or import BOM at the right scope | Check parent relationship and `dependencyManagement` |
| Version overridden unexpectedly | Constraints, platforms, or dependency declarations interact | Inspect the dependency graph and reason the version was chosen |

## 10. Inspecting Dependencies After Centralizing Configuration

After moving versions to a catalog or BOM, confirm the dependency graph remains accurate.

### 10.1. Gradle

```bash
# View dependencies of a module
./gradlew :api:dependencies

# View runtime classpath
./gradlew :api:dependencies --configuration runtimeClasspath

# Trace why a version was selected
./gradlew :api:dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath

# Run build checks
./gradlew build
```

`dependencies` displays the configuration's graph. `dependencyInsight` shows version requests, paths, and why Gradle chose a specific version. Run these commands per module when confirming that modules actually receive the same version policy.

### 10.2. Maven

```bash
# View dependency tree
./mvnw dependency:tree

# View dependency tree of a specific module in a reactor build
./mvnw -pl api dependency:tree

# Run checks through verify
./mvnw verify
```

`dependency:tree` helps confirm direct dependencies, transitive dependencies, scopes, and selected versions. When versions are managed through a parent POM or BOM, inspect the tree of each consuming module.

## 11. Managing Version Upgrades and Reproducibility

Centralizing versions makes changes easier, yet upgrades still need verification. A new version can change APIs, behavior, or transitive dependencies.

### 11.1. Upgrading by Related Groups

If multiple modules belong to the same ecosystem, upgrade their BOM/platform or shared version reference. Read release notes for breaking changes and new JDK/Gradle requirements. Run compile, test, and package for affected modules.

Avoid upgrading all dependencies at once if the project has many independent libraries and lacks an adequate testing plan. Grouping changes makes it easier to pinpoint causes when builds or tests fail.

### 11.2. Dependency Locking

Gradle dependency locking can record resolved versions for locked configurations. That way, builds do not automatically shift to new versions merely because repository metadata changed.

Locking complements Version Catalogs or platforms:

- Catalogs centralize versions and aliases.
- Platforms/BOMs align related versions.
- Locking records the selected resolution outcomes.

When intentionally upgrading, the team updates the lock state and reviews the diff to see exactly which modules changed versions.

### 11.3. Dependency Verification

Gradle dependency verification supports checking checksums or signatures of downloaded artifacts. This mechanism helps detect artifacts that do not match trusted data. It addresses artifact integrity and does not replace catalogs, BOMs, or locking.

### 11.4. Avoid Dynamic Versions for Reproducible Builds

Declarations such as `1.+` or `latest.release` can cause subsequent runs to select different versions when new releases appear in repositories. Even when centralized in one file, dynamic versions can still make results vary over time.

For builds needing reproducibility, prefer explicit versions, platforms/BOMs with clear versions, and dependency locking where appropriate. Updates should be reviewed and tested changes.

## 12. Complete Example: Gradle Multi-Project Using Catalog and Platform

Suppose a build has three projects:

```text
order-platform/
├── settings.gradle
├── build.gradle
├── gradle/
│   └── libs.versions.toml
├── platform/
│   └── build.gradle
├── api/
│   └── build.gradle
└── worker/
    └── build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'order-platform'
include 'platform', 'api', 'worker'

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

`gradle/libs.versions.toml`:

```toml
[versions]
jackson = "2.17.2"
slf4j = "2.0.13"
junit = "5.10.3"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

`platform/build.gradle`:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api libs.jackson.databind
        api libs.slf4j.api
        api libs.junit.jupiter
    }
}
```

`api/build.gradle`:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation platform(project(':platform'))
    implementation libs.jackson.databind
    implementation libs.slf4j.api
}
```

`worker/build.gradle`:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation platform(project(':platform'))
    implementation libs.slf4j.api
    testImplementation libs.junit.jupiter
}
```

In this example:

- The catalog centralizes coordinates and versions for Jackson, SLF4J, and JUnit.
- The platform project publishes shared constraints for the modules.
- `api` declares only the dependencies it needs: Jackson and SLF4J.
- `worker` declares only SLF4J and JUnit in test scope.
- The Maven Central repository is configured centrally in Settings.

When upgrading Jackson, change the version in the catalog, then inspect the graph and run the build. Modules referencing the catalog and platform will pick up the new version policy per configuration.

## 13. Complete Example: Maven Parent POM and BOM

A multi-module Maven structure can use a parent POM:

```text
order-platform/
├── pom.xml
├── api/
│   └── pom.xml
└── worker/
    └── pom.xml
```

The parent POM manages versions and imports the BOM:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <spring-boot.version>3.3.5</spring-boot.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>${spring-boot.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <modules>
        <module>api</module>
        <module>worker</module>
    </modules>
</project>
```

The `api` module declares needed dependencies without repeating versions:

```xml
<project>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>order-platform</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>api</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>
</project>
```

The `worker` module can declare other starters from the same BOM. The Spring Boot version is managed only in the parent POM, while each module declares the dependencies it actually needs.

## 14. Which Mechanism to Choose for Which Situation?

| Need | Gradle | Maven |
|---|---|---|
| Centralize coordinates and versions | Version Catalog | Properties and dependencyManagement |
| Set versions for a group of compatible libraries | Platform/BOM | Import BOM in dependencyManagement |
| Manage resolved versions | Dependency locking | Manage versions in parent/BOM and suitable build mechanisms |
| Centralize repositories | `dependencyResolutionManagement` in Settings | Repositories in parent POM or Maven Settings per organizational policy |
| Share build configuration rules | Convention plugins | Parent POM and pluginManagement |
| Inspect dependency graph | `dependencies`, `dependencyInsight` | `dependency:tree` |

No single mechanism solves every problem. Choose the tool by its purpose: catalogs/properties reduce duplicate declarations; BOMs/platforms align versions; parent/convention plugins share conventions; locking keeps resolution outcomes stable.

## 15. Principles for Maintaining Centralized Configuration

- **Have one easy-to-find source of versions.** Maintainers should know which file to edit when upgrading a library.
- **Let modules declare their own needs.** Do not add unnecessary dependencies to every module just to reduce configuration lines.
- **Use a BOM/platform for related library suites.** Do not hand-assemble a shared version list without evidence of compatibility.
- **Do not confuse version management with dependency declaration.** Catalogs, constraints, and dependencyManagement do not necessarily make a library appear on the classpath.
- **Centralize repositories by policy.** Restrict arbitrary repositories and manage credentials securely.
- **Use convention plugins or a parent POM for repeated configuration.** Avoid duplicating toolchains, test options, and plugin configurations.
- **Avoid unclear multi-layer overrides.** If a catalog, BOM, constraint, and direct declaration all act together, inspect which version is actually selected.
- **Review version changes.** Read release notes, check compatibility, and run tests after upgrading.
- **Keep builds reproducible.** Use explicit versions, locking, or verification when the project's stability level requires it.

## 16. Practice Exercise

A system has four modules: `api`, `worker`, `admin`, and `reporting`. All four use SLF4J; `api` and `reporting` use Jackson; `worker` uses JUnit in tests. The team wants to upgrade SLF4J and Jackson without editing multiple files.

Determine:

1. Which versions should be centralized in the Gradle Version Catalog?
2. Which dependencies does each module still need to declare in its own configurations?
3. If the Jackson modules need the same release line, when should a BOM/platform be used?
4. Why does a Version Catalog not automatically guarantee Jackson modules are mutually compatible?
5. How can Settings be used to manage shared repositories?
6. If using Maven, when should versions be placed in properties, parent `dependencyManagement`, or an imported BOM?
7. After upgrading versions, which commands verify the dependency graph and selected versions?
8. What two different problems do dependency locking and dependency verification solve?

You can practice by creating `libs.versions.toml`, declaring aliases, and referencing them in two modules. Then add a platform, and run `./gradlew dependencies` and `./gradlew dependencyInsight` to observe the effects of the catalog and platform. With Maven, try moving versions to a parent POM and running `./mvnw dependency:tree`.

When build configuration starts repeating across multiple modules, identify which parts are versions, which are dependency alignment policies, and which are build conventions. Placing each kind of information in the right mechanism provides a clear point of control for upgrades, while each module still explicitly states the libraries it actually needs.
