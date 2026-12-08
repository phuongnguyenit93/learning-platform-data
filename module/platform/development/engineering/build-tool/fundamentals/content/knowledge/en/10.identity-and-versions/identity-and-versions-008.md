# Distinguishing Project, Build Tool, Plugin, and Library Versions

In a Java project, you can encounter many version numbers at the same time: the version of the application itself, the Gradle or Maven version, the Spring Boot plugin version, the JUnit version, the Jackson version, and the versions of transitive libraries pulled in by other dependencies. These numbers may look similar, yet they belong to different components and are managed in different places.

If version types are confused, a development team might bump the application version while accidentally altering the build tool, update a plugin without checking JDK requirements, or assume declaring one dependency fixes every library in use. To control a build, first identify **which component a version refers to**, who owns it, and which tool uses that value.

## 1. Four Version Groups to Distinguish

A project typically has at least four independent version groups:

| Version Group | Identified Entity | Example | Typical Declaration Location |
|---|---|---|---|
| Project version | Application, library, or module developed by the team | `1.4.0` | Gradle `version`, Maven `<version>` |
| Build tool version | Gradle or Maven used to configure and run the build | Gradle `8.5`, Maven `3.9.x` | Gradle/Maven Wrapper |
| Plugin version | Extension adding tasks, goals, or build integrations | Spring Boot Gradle Plugin `3.3.5` | Gradle plugin DSL/catalog, Maven plugin declaration |
| Library version | Dependency used by source code or runtime | JUnit `5.10.2`, Jackson `2.17.2` | Gradle dependency/catalog, Maven dependency/BOM |

Beyond these four groups, a project may also manage the JDK version, target Java release, container image version, schema version, or auxiliary tool versions. Those values must also be distinguished by their roles.

For example, a single project might simultaneously use:

- Project version: `1.4.0`.
- Gradle Wrapper: `8.5`.
- JDK running Gradle: `21`.
- Target Java release: `17`.
- Spring Boot Gradle Plugin: `3.3.5`.
- JUnit Jupiter: `5.10.2`.
- Jackson Databind: `2.17.2`.

These values do not need to match. Each answers a different question: which version of our product is this, which tool runs the build, which plugins extend the build, and which libraries enter the classpath.

```mermaid
flowchart TD
    A["Java Project"] --> B["Project version"]
    A --> C["Build tool version"]
    A --> D["Plugin versions"]
    A --> E["Library versions"]
    A --> F["Java/JDK versions"]
    B --> G["Project artifact"]
    C --> H["Gradle or Maven"]
    D --> H
    E --> I["Compile/runtime/test classpath"]
    F --> H
    F --> I
```

## 2. Project Version

The project version identifies the version of the application, library, or module the team is developing. It typically appears in artifact filenames, metadata, repository coordinates, manifests, or release information.

### 2.1. Project Version in Gradle

In `build.gradle`:

```groovy
plugins {
    id 'java-library'
}

group = 'com.example'
version = '1.4.0'
```

Here:

- `group` is the publishing namespace or group.
- `version` is the project's version.
- The Java / Java Library plugin uses these values in metadata and default archive configurations.

If the project produces a JAR, the default archive name usually combines the project name and version, such as `my-library-1.4.0.jar`. The exact name also depends on `rootProject.name`, subproject names, and archive settings.

You can read the version in build scripts via `project.version`. In a multi-project build, each project can have its own version if the build is designed that way; not all modules are required to share the same version.

### 2.2. Project Version in Maven

In `pom.xml`:

```xml
<groupId>com.example</groupId>
<artifactId>customer-domain</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

The three components `groupId`, `artifactId`, and `version` form the GAV coordinates identifying an artifact version in a Maven repository:

```text
com.example:customer-domain:1.4.0
```

`packaging` indicates the package type Maven produces, such as `jar`, `war`, or `pom`. In a multi-module Maven build, a parent POM can manage shared versions via parent inheritance and properties, while individual modules can still have distinct coordinates if configured.

### 2.3. Project Version Is Not Build Tool Version

Changing the project version from `1.4.0` to `1.5.0` does not upgrade Gradle or Maven. Likewise, upgrading the Gradle Wrapper from `8.5` to `8.7` does not change the application's version.

Both changes can happen within the same release cycle, yet they must be reviewed and controlled independently. For instance, a team can release application `1.5.0` using the same Gradle `8.5`, or upgrade Gradle to `8.7` in a technical change while keeping the current project version.

### 2.4. Project Version and Published Artifact Version

The project version typically participates in artifact coordinates, though a release workflow may transform or enrich metadata. A versioning plugin might derive the version from a Git tag, commit, or environment variable. CI might also attach a build number or commit SHA to filenames or release labels.

Therefore, when tracing a product, distinguish:

- The version declared in the build descriptor.
- The actual published artifact coordinates.
- The Git tag/commit that produced the artifact.
- The CI build number or release identifier.

This information should be linked together in release metadata so you know exactly which source produced the artifact.

## 3. Build Tool Version (Gradle/Maven Version)

Gradle and Maven are build orchestration tools. Their versions affect build syntax and capabilities, plugin APIs, dependency resolution behavior, task/goal behavior, and JDK requirements.

### 3.1. The Gradle Wrapper Determines the Project's Gradle Version

A Gradle project typically commits the Wrapper files:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

In `gradle/wrapper/gradle-wrapper.properties`, the `distributionUrl` property specifies the Gradle distribution to use, for example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.5-bin.zip
```

When running:

```bash
./gradlew --version
./gradlew build
```

the Wrapper downloads or uses the specified distribution and runs that Gradle version. On Windows:

```powershell
.\gradlew.bat --version
.\gradlew.bat build
```

Calling `gradle build` directly may invoke a globally installed Gradle on the machine. That version might differ from the project's Wrapper. Therefore, team guidelines and CI should prefer the committed Wrapper.

### 3.2. The Maven Wrapper Determines the Maven Version

The Maven Wrapper also stores the Maven version in the repository, typically via configuration in `.mvn/wrapper/` and the `mvnw`/`mvnw.cmd` scripts.

```bash
./mvnw --version
./mvnw verify
```

On Windows:

```powershell
.\mvnw.cmd --version
.\mvnw.cmd verify
```

The `--version` output identifies the Maven and Java versions in use. Running `mvn verify` directly may use a globally installed Maven version that differs from the Wrapper version.

### 3.3. Upgrading Build Tool Versions Requires Compatibility Review

When upgrading Gradle or Maven, check:

- Which JDKs can run the new tool version.
- Whether plugin versions are compatible with the new build tool.
- Whether used APIs or DSL constructs are deprecated or changed.
- Whether custom tasks and convention plugins still work.
- Whether CI, IDEs, and local scripts use the new Wrapper.

Upgrading the build tool does not equate to upgrading the application's Java release. For example, a newer Gradle can run on JDK 21 while the project still compiles targeting Java 17 if toolchains/release flags are configured accordingly.

## 4. Build Plugin Versions

Plugins extend the build tool. A plugin can add tasks, configure source sets, introduce goals, integrate compilers/test frameworks, package applications, or publish artifacts.

A plugin has its own version because it is an independently released software component. A plugin's version is neither the project version nor the version of a library used by the application.

### 4.1. Plugin Versions in Gradle Plugins DSL

Example in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

`org.springframework.boot` is the plugin ID; `3.3.5` here is the version of the Spring Boot Gradle plugin. It does not automatically mean our project is version `3.3.5` or that every Spring library is at that version.

Plugin versions can be declared centrally in `settings.gradle` via `pluginManagement`, or in a version catalog. Example `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }

    plugins {
        id 'org.springframework.boot' version '3.3.5'
    }
}
```

Build scripts can then apply the plugin without repeating the version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
}
```

`pluginManagement` controls locating and resolving plugins; plugins still must be applied to the appropriate projects. In a multi-project build, you can use `apply false` at the root to declare plugins and versions without applying them to the root project, then apply them in subprojects that need them.

### 4.2. Plugin Versions in Maven

Maven plugins are declared in the `build/plugins` section of the POM. For example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`3.13.0` is the version of the Maven Compiler Plugin. The `release` setting specifies the target Java release. These are two different version/configuration values despite appearing in the same configuration block.

### 4.3. `pluginManagement` in Maven

In a parent POM, `pluginManagement` can manage plugin versions and configuration for child modules:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` supplies managed configuration for plugins used by inheriting child projects. It does not mean every listed plugin runs automatically simply by appearing in `pluginManagement`. Projects must apply or invoke plugins according to the lifecycle and configuration.

### 4.4. Plugins Are Not Library Dependencies

Plugins are loaded by the build tool to alter or extend the build process. Library dependencies are placed on source set, test, or runtime classpaths according to configurations or scopes.

For example:

```groovy
plugins {
    id 'org.springframework.boot' version '3.3.5'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web:3.3.5'
}
```

Both lines contain `3.3.5`, yet the first is the Gradle plugin version and the second is the starter library version. They may be managed together by an ecosystem or BOM, yet conceptually they remain two separate artifacts resolved through two separate mechanisms.

## 5. Library / Dependency Versions

A library version identifies an artifact used by the application or module. For example, JUnit is a testing library, Jackson is a JSON processing library, and the PostgreSQL JDBC Driver is a database connectivity driver.

### 5.1. Declaring Dependencies in Gradle

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

In the `group:artifact:version` coordinates:

- `group` identifies the namespace/publisher.
- `artifact` is the module/library name.
- `version` is the requested dependency version.

`implementation` and `testImplementation` are Gradle dependency configurations, not versions. They determine the dependency's usage scope in the build.

### 5.2. Declaring Dependencies in Maven

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`<version>` identifies the library version. `<scope>` defines the dependency scope in Maven, such as `compile`, `provided`, `runtime`, or `test`. Scope is not a kind of version.

### 5.3. Transitive Dependencies

A library can depend on other libraries. When you declare a direct dependency, the build tool can resolve additional transitive dependencies based on the artifact's metadata.

Conceptual illustration:

```mermaid
flowchart TD
    A["Application"] --> B["library-a:1.0"]
    B --> C["library-b:2.0"]
    B --> D["library-c:3.0"]
    A --> E["library-d:1.5"]
    E --> C
```

The application directly declares `library-a` and `library-d`, yet both may pull `library-c` into the graph. The build tool must resolve multiple version requests for the same module according to ecosystem rules and project configuration.

Therefore, the version written on a direct dependency is not necessarily the final version of every runtime library. Inspect the dependency graph or resolved dependency report to see actual results.

## 6. Centralized Version Management

When a project has multiple modules, repeating version declarations easily leads to inconsistencies. Both Gradle and Maven provide centralized version management mechanisms.

### 6.1. Gradle Version Catalog

A Gradle Version Catalog is typically stored in `gradle/libs.versions.toml`:

```toml
[versions]
spring-boot = "3.3.5"
junit = "5.10.2"
jackson = "2.17.2"

[libraries]
spring-boot-starter-web = { module = "org.springframework.boot:spring-boot-starter-web", version.ref = "spring-boot" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
```

Build scripts can then use aliases:

```groovy
plugins {
    alias(libs.plugins.spring.boot)
}

dependencies {
    implementation libs.spring.boot.starter.web
    implementation libs.jackson.databind
    testImplementation libs.junit.jupiter
}
```

Version catalogs reduce duplication and gather aliases and versions in one place. Plugin aliases and library aliases still represent different artifact types. Referencing the same version key does not turn a plugin and a library into a single artifact.

### 6.2. Maven `dependencyManagement`

Maven can manage dependency versions in `<dependencyManagement>` of a parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Child projects can declare dependencies without repeating versions:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`dependencyManagement` manages versions and certain dependency attributes; it does not automatically add every dependency to the project. Each module must still declare the dependencies it actually uses.

### 6.3. Comparing Management Mechanisms

| Need | Gradle | Maven |
|---|---|---|
| Centralize library versions | Version Catalog, constraints, platform | `dependencyManagement`, BOM |
| Manage plugin versions | `pluginManagement`, version catalog | `pluginManagement` |
| Use a dependency in a module | `dependencies { ... }` | `<dependencies>` |
| Select dependency scope | Configurations such as `implementation`, `runtimeOnly`, `testImplementation` | Scopes such as `compile`, `runtime`, `provided`, `test` |
| Inspect resolved dependencies | `dependencies`, `dependencyInsight` | `dependency:tree` |

Centralized management reduces version-skew errors across modules, yet you still need to understand which dependencies each module actually uses. Do not declare every library in every module just because it exists in the catalog or dependency management.

## 7. BOMs and Platforms: Managing a Compatible Group of Libraries

An ecosystem can release multiple libraries tested together. Selecting individual versions independently can easily create incompatible combinations. A BOM (Bill of Materials) or platform publishes a coordinated set of versions and constraints.

### 7.1. BOMs in Maven

Example importing a BOM into `dependencyManagement`:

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

Dependencies covered by the BOM can then omit explicit versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

Versions in the BOM manage dependency versions according to the list published by that BOM. Importing a BOM does not mean every library in the world is managed; only modules included in the BOM or managed via corresponding inheritance receive those versions/constraints.

### 7.2. Platforms in Gradle

Gradle can consume a BOM as a platform:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.3.5')
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

A platform provides dependency constraints so Gradle selects appropriate versions. `enforcedPlatform(...)` forces versions more strongly and can affect consumers when published; use it only when your version policy specifically requires that behavior. For libraries published to external consumers, consider the impact of constraints on consumers' dependency graphs.

### 7.3. Plugin Version and BOM Version Are Not Automatically Identical

A Spring Boot Gradle Plugin version may be released alongside the Spring Boot ecosystem, yet dependency management still operates through its own mechanism. If a plugin or dependency-management plugin automatically supplies a BOM, understand the conventions it applies. Do not see plugin version `3.3.5` and assume every Spring library automatically gets that exact version in every build configuration.

## 8. Semantic Versioning and How to Read Versions

Many projects use the Semantic Versioning (SemVer) convention formatted as:

```text
MAJOR.MINOR.PATCH
```

- **MAJOR:** backward-incompatible changes per the project's versioning policy.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

For instance, `2.4.1` can be read as major 2, minor 4, patch 1 if the project declares SemVer compliance. However, not every project or library applies SemVer strictly. Read the product's versioning policy and release notes rather than inferring solely from the numbers.

### 8.1. Pre-Release and Build Metadata

SemVer allows pre-release suffixes, such as:

```text
2.0.0-alpha.1
2.0.0-beta.2
2.0.0-rc.1
2.0.0+build.45
```

`alpha`, `beta`, and `rc` typically indicate stages prior to official release. Build metadata after `+` adds build information and does not affect SemVer precedence. How repositories store, compare, and publish these versions still depends on tooling and project policy.

### 8.2. Snapshots and In-Development Versions

In Maven, the `-SNAPSHOT` suffix is commonly used for in-development versions, such as `1.5.0-SNAPSHOT`. Repositories can store snapshots by timestamp/build number and metadata to locate the latest build. Snapshots can change content over time, so they are not equivalent to immutable releases.

Gradle also has the concept of changing modules and cache policies for dependencies whose content can vary. If using a snapshot version or a module marked as changing, understand caching and refresh timing to avoid surprises during resolution.

### 8.3. Do Not Infer Compatibility Solely from Version Numbers

Two libraries sharing the same major version are not guaranteed to be compatible with every plugin or JDK. A plugin might require a minimum Gradle version, minimum Maven version, or specific Java runtime. A library might remove an API in a minor release if its versioning policy does not strictly follow SemVer.

Before upgrading a version, review release notes, compatibility matrices, JDK/build tool requirements, and significant API changes.

## 9. Fixed Versions, Dynamic Versions, and Dependency Locking

Declared versions can be an exact value or a selector allowing the build tool to pick a version by rule.

### 9.1. Fixed Versions

For example:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

Declaring a specific version shows readers the direct request. However, transitive dependencies can still be influenced by conflict resolution, constraints, platforms, resolution rules, or other dependencies. Thus, a fixed direct version does not automatically lock the entire graph.

### 9.2. Dynamic Versions and Version Ranges

Some common selectors:

```groovy
dependencies {
    implementation 'com.example:library:1.+'
}
```

The `1.+` selector lets Gradle choose a matching version in the 1.x branch according to repository metadata and Gradle rules. Maven also supports version ranges in certain declarations. `latest.release` or other dynamic selectors can cause the same source to resolve to different versions at different times.

Dynamic versions are useful in certain experimental or controlled update workflows, yet reduce reproducibility if resolved results are not recorded. For release builds, fixed versions and dependency locking are usually easier to control.

### 9.3. Dependency Locking in Gradle

Dependency locking records resolved versions for configurations with locking enabled. Example in `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run dependency-resolving tasks with the flag to write lock state, for example:

```bash
./gradlew build --write-locks
```

Gradle can generate or update lock files for configurations resolved during the run. Commit lockfiles according to repository policy and update them deliberately when upgrading dependencies. Locking pins resolution outcomes; it does not replace compatibility testing or security updates.

### 9.4. Controlled Dependency Updates

A safe update workflow typically includes:

1. Identify the direct dependency to upgrade and the reason for upgrading.
2. Read release notes and compatibility requirements.
3. Update the version catalog, BOM, dependency management, or relevant declaration.
4. Update the lock state if the project uses locking.
5. Inspect the dependency graph to see transitive versions as well.
6. Run tests and appropriate quality gates.
7. Document the change and release according to team workflow.

Do not mass-upgrade plugins and libraries simply by replacing every matching version string. The same numeric string can belong to unrelated components.

## 10. Viewing the Actual Versions Used by a Build

Reading configuration files shows where versions are requested or declared. To see which tools actually ran and which dependencies actually resolved, use inspection commands.

### 10.1. Gradle

View Gradle and the JVM running the Wrapper:

```bash
./gradlew --version
```

View dependencies of a configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trace the version of a specific dependency:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

View the build script/plugin dependency classpath:

```bash
./gradlew buildEnvironment
```

`buildEnvironment` inspects the buildscript classpath of the current project; plugins resolved via the Plugins DSL may have different resolution paths and require checking settings/plugin management accordingly.

### 10.2. Maven

View Maven and Java runtime:

```bash
./mvnw --version
```

View dependency graph:

```bash
./mvnw dependency:tree
```

View the effective POM after parent inheritance, properties, and profiles:

```bash
./mvnw help:effective-pom
```

The effective POM helps locate final configured and inherited plugin/dependency versions. For Maven settings/mirrors, inspect effective configuration as appropriate, without sharing output containing credentials or secrets.

### 10.3. Inspecting Produced Artifacts

After building, check artifact filenames and metadata inside JARs/WARs or published repositories. For a JAR, inspect `META-INF/MANIFEST.MF` if the build records versions in the manifest. Filenames are not always the sole evidence because archive tasks can be configured to rename or omit versions from filenames.

When investigating a release, cross-check project version, artifact coordinates, commit/tag, and checksums. That distinguishes "which version the source declared" from "which file was actually published."

## 11. Comprehensive Example: Independent Versions in a Gradle Project

Suppose a Java library has project version `1.4.0`, uses Gradle Wrapper `8.5`, Java toolchain 17, a quality-checking plugin, and JUnit for testing. A condensed configuration could be:

```groovy
plugins {
    id 'java-library'
    id 'org.springframework.boot' version '3.3.5' apply false
}

group = 'com.example'
version = '1.4.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}

tasks.test {
    useJUnitPlatform()
}
```

Reading each value:

| Value | Meaning |
|---|---|
| `1.4.0` | Version of the project/artifact developed by the team |
| `8.5` in Wrapper properties | Gradle version downloaded and run by the Wrapper |
| `17` in toolchain | JDK selected for toolchain-aware Java tasks |
| `3.3.5` after plugin ID | Version of the Spring Boot Gradle Plugin |
| `5.10.2` | JUnit Jupiter dependency version |
| `2.17.2` | Jackson Databind dependency version |

In the example, `apply false` declares the plugin without applying it to the current project. An application subproject can apply the plugin if needed. The configuration above illustrates how version groups sit side by side; real projects must choose plugins suited to the project type and verify compatibility matrices across Gradle, JDK, and plugins.

## 12. Comprehensive Example: Independent Versions in a Maven Project

A POM can declare its project version, compiler plugin version, and library versions separately:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>customer-service</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
        <jackson.version>2.17.2</jackson.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Here, `1.4.0` is the project version; `3.13.0` is the Maven Compiler Plugin version; `17` is the Java release; `5.10.2` and `2.17.2` are library versions. The Maven version is selected in the Maven Wrapper, not inside the project's `<version>` or the compiler plugin's `<version>`.

## 13. Common Confusions

| Confusion | Reality to Understand |
|---|---|
| Changing project version upgraded Gradle | Project version and Gradle Wrapper version are independent |
| Spring Boot plugin `3.3.5` means the app is version `3.3.5` | That is the plugin version; project version is declared separately |
| Dependency declares `2.17.2` so all transitive dependencies are fixed | Transitive dependencies must be resolved, managed via BOM/constraints/locking, and checked in the graph |
| `implementation` is a library version | It is a Gradle configuration specifying dependency scope |
| Maven `<scope>test</scope>` is a version | Scope determines where the dependency is used |
| `pluginManagement` automatically applies every plugin | It manages resolution/versions; projects must still apply plugins per configuration |
| Using a BOM means no more version management is needed | A BOM only manages dependencies it declares; plugins and external libraries still require management |
| Direct fixed versions guarantee absolute build reproducibility | Plugins, transitive dependencies, toolchains, resolution rules, and other inputs still affect outcomes |
| Bumping every `3.3.5` string at once is safe | Identical strings can belong to unrelated plugins, BOMs, dependencies, or projects |
| Newer versions are always compatible | Always inspect release notes, JDK/build tool requirements, and compatibility matrices |

## 14. Controlled Version Change Workflow

When asked to upgrade a version, first identify the component category:

1. If it is a **project version**, verify artifact name, metadata, publish coordinates, Git tag, and versioning policy.
2. If it is a **Gradle/Maven version**, update the Wrapper and check JDK, plugins, build scripts, and CI/IDEs.
3. If it is a **plugin version**, check build tool compatibility, plugin API/DSL, and tasks provided by the plugin.
4. If it is a **library version**, check API changes, transitive dependencies, BOM/constraints, runtime, and tests.
5. If it is a **JDK/toolchain version**, check the JVM running the build, compiler release, test runtime, and deployment environment.

After identifying the right group, update the corresponding management source, inspect the dependency graph or effective POM, run appropriate checks, and record the change. For release builds, pin or lock dependencies per policy so future builds can reproduce the results.

Versions in a project collaborate to produce the final product, yet each version has its own owner and impact. Project version describes the product your team builds; Gradle/Maven version describes the orchestration tool; plugin version describes build extensions; library version describes consumed dependencies. Properly distinguishing these groups enables deliberate upgrades, prevents unintended side effects, and ensures accurate traceability of generated artifacts.
