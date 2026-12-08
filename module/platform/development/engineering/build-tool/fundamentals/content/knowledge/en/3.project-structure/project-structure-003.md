# Role of Build Descriptors, Configuration Files, and Build Wrappers

A Java project usually has many files in its root directory and subdirectories. Some files describe how the project should be built, some provide configuration values, and the build wrapper ensures every team member uses the same version of the build tool. Understanding the exact role of each file helps you know where to make edits when adding dependencies, changing tasks, configuring the Java version, or resolving differences between a local machine and CI.

In this lesson, we focus on two popular ecosystems: Gradle and Maven. Both use configuration that can be managed in source control, though their filenames, organization, and conventions differ.

## 1. Distinguishing Three File Groups

First, separate three responsibilities that are often confused:

| Group | Question the File Group Answers | Examples |
|---|---|---|
| Build descriptor | What parts does the project consist of, which plugins/dependencies does it need, and how are artifacts produced? | Gradle `build.gradle` / `build.gradle.kts`; Maven `pom.xml` |
| Configuration file | Which values, options, or environmental settings affect how the build is executed? | Gradle `gradle.properties`, Maven `settings.xml`, `.mvn/maven.config`, `.mvn/jvm.config` |
| Build wrapper | Which version of the build tool should be used, and how is it launched on machines without a globally installed build tool? | Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/`); Maven Wrapper (`mvnw`, `mvnw.cmd`, `.mvn/wrapper/`) |

The three groups are related, but they do not replace one another. The build descriptor defines how the project is built; configuration files tune parameters for that process; the wrapper selects and launches the Gradle or Maven version specified by the project.

For example, changing the Gradle version a project uses typically involves the wrapper configuration. Adding a Java library typically involves the build descriptor. Adjusting the Gradle daemon's memory typically involves `gradle.properties`. If you confuse these three responsibilities, you may edit the right syntax in the wrong file and find that behavior does not change as expected.

## 2. Common Files in a Gradle Project

A simple Gradle project may have the following structure:

```text
my-java-project/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── src/
    ├── main/java/
    └── test/java/
```

The names and number of files can vary. Gradle supports both Groovy DSL (`.gradle`) and Kotlin DSL (`.gradle.kts`); a project typically picks one style for its build files.

### 2.1. `settings.gradle` or `settings.gradle.kts`

The settings file describes the overall structure of a Gradle build. It is read during the initialization phase, before Gradle configures each individual project.

Common responsibilities include:

- Naming the root project.
- Declaring subprojects participating in a multi-project build.
- Specifying how to locate plugins and dependencies at the build level when needed.
- Configuring certain policies or behaviors that apply to the entire build.

Example `settings.gradle.kts`:

```kotlin
rootProject.name = "order-system"

include(":api")
include(":domain")
include(":infrastructure")
```

With this configuration, Gradle recognizes a root project named `order-system` and three subprojects. Each subproject can have its own directory and `build.gradle.kts`.

Settings can also declare repositories for resolving plugins:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

In builds with centralized dependency repository management, settings can also use `dependencyResolutionManagement` to define repositories for all projects. Whether repositories are placed in settings or build scripts must be consistent with the project's policy.

**When should you edit settings?** When adding/removing subprojects, renaming the root project, or changing build-wide plugin/repository resolution. Adding a library used only in a single module typically belongs in that module's build file.

### 2.2. `build.gradle` or `build.gradle.kts`

The build file describes how a project is built. This is usually where you see plugins, dependencies, compilation settings, source sets, and tasks.

Example `build.gradle.kts` for a Java application:

```kotlin
plugins {
    java
    application
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.guava:guava:33.3.1-jre")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.test {
    useJUnitPlatform()
}
```

This example shows that the project applies the Java and Application plugins, uses Maven Central to resolve dependencies, declares libraries for main source and testing, selects Java toolchain 21, and configures JUnit Platform for the test task.

Important configuration blocks:

- `plugins`: applies plugins that add build tasks and conventions, such as Java, Application, or Spring Boot.
- `repositories`: declares where Gradle looks for dependencies.
- `dependencies`: declares libraries needed for compiling, running, and testing.
- `java`: Java-related configuration, including toolchain and certain compiler options.
- `tasks`: configures built-in or plugin-provided tasks; can also register new tasks.
- `group`, `version`: identification and artifact version metadata for the project.

In a multi-module project, the root `build.gradle(.kts)` may contain shared configuration, while each module's build file declares module-specific parts. Do not put every module's dependencies into the root just to consolidate files; configuration should accurately reflect each project's ownership and needs.

### 2.3. `gradle.properties`

`gradle.properties` contains Gradle properties and options that affect the build process. This file is often used to configure the Gradle daemon, performance, execution modes, or build values that may vary by environment.

Example:

```properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.parallel=true
org.gradle.caching=true

appVersion=1.4.0
```

Several points to distinguish:

- `org.gradle.jvmargs` configures the JVM running the Gradle daemon. It does not directly set the heap for the Java application being built or an application launched by another task.
- `org.gradle.parallel` allows Gradle to execute certain work in parallel when the build and build structure permit.
- `org.gradle.caching` enables the build cache mechanism; effectiveness depends on whether tasks declare appropriate inputs/outputs and are cacheable.
- `appVersion` is a custom Gradle project property, which can be read by build scripts if the project uses it.

Gradle can read `gradle.properties` at the project level or in the user's Gradle user home directory. Values can also be passed on the command line, for example `-PappVersion=1.5.0`. When a property comes from multiple sources, understand Gradle's precedence rules rather than assuming every file applies its value simultaneously.

Do not store passwords, tokens, or access keys in a `gradle.properties` file committed to Git. Use environment variables, CI secret stores, or uncommitted local configuration following project conventions.

### 2.4. `gradle/libs.versions.toml`

Gradle Version Catalog allows centralized declaration of plugin and dependency versions in a TOML file, typically located at `gradle/libs.versions.toml`.

Example:

```toml
[versions]
junit = "5.11.0"
guava = "33.3.1-jre"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }

[plugins]
```

Build scripts can reference the catalog through accessors generated by Gradle, for example:

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    implementation(libs.guava)
}
```

A Version Catalog helps avoid repeating dependency names and version strings across multiple modules. It is a place to manage the version catalog; declaring which dependencies a module actually uses still resides in that module's build file or corresponding configuration.

## 3. Gradle Wrapper: Using the Same Gradle Version

The Gradle Wrapper is a set of scripts and supporting files for running Gradle at the version configured by the project. New team members do not need to manually install the exact global Gradle version before building.

Common wrapper files:

| File | Role |
|---|---|
| `gradlew` | Wrapper launch script on Linux/macOS |
| `gradlew.bat` | Wrapper launch script on Windows |
| `gradle/wrapper/gradle-wrapper.jar` | Wrapper bootstrap code that downloads and invokes the configured Gradle distribution |
| `gradle/wrapper/gradle-wrapper.properties` | Configuration of the Gradle distribution the wrapper should use |

Example `gradle-wrapper.properties`:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.5-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

The most important property is `distributionUrl`: it specifies the Gradle distribution the wrapper will download and run. The remaining values control where the distribution is stored, network timeouts, and related checks.

When running:

```bash
# Linux/macOS
./gradlew build

# Windows
gradlew.bat build
```

the wrapper checks whether the distribution already exists in Gradle user home. If not, it downloads the distribution from the URL, then launches Gradle using that version. Subsequent runs generally reuse the downloaded distribution.

### What Does the Wrapper Solve and What Does It Not Solve?

The wrapper standardizes the **Gradle version** across developer machines and CI. This reduces errors caused by different people using different Gradle versions.

The wrapper does not automatically guarantee that all environment components are identical:

- It does not install or pin the JDK version Gradle needs to run.
- It does not guarantee that external Maven dependencies are always available or repositories are always reachable.
- It does not replace Java toolchain configuration in the build.
- It does not guarantee identical operating systems, environment variables, permissions, or external services.

Therefore, a reliable build typically combines the wrapper with a Java toolchain, explicitly declared dependencies, and consistent CI configuration.

### Updating the Gradle Wrapper Version

When the project intentionally upgrades Gradle, the wrapper can be updated using the `wrapper` task:

```bash
./gradlew wrapper --gradle-version 8.5
```

After updating, inspect the changed wrapper files, verify that `distributionUrl` points to the desired version, and run a build using the new wrapper. Commit the wrapper scripts, wrapper JAR, and properties file managed by the project into version control.

If the project uses checksums for the Gradle distribution, update the corresponding checksum when changing distributions. Do not disable integrity checks just to get a build to pass.

## 4. Common Files in a Maven Project

A simple Maven project typically has the following structure:

```text
my-maven-project/
├── pom.xml
├── .mvn/
│   ├── wrapper/
│   │   ├── maven-wrapper.properties
│   │   └── maven-wrapper.jar        # depending on wrapper type
│   ├── maven.config                 # optional
│   └── jvm.config                   # optional
├── mvnw
├── mvnw.cmd
└── src/
    ├── main/java/
    ├── main/resources/
    └── test/java/
```

Maven uses a Project Object Model (POM) to describe the project. User/machine-level configurations typically live outside the POM.

### 4.1. `pom.xml`

`pom.xml` is the primary descriptor file of a Maven project. It contains project identification, inheritance/module relationships, dependencies, plugins, and build configuration.

Abbreviated example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>order-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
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
        </plugins>
    </build>
</project>
```

Important elements:

- `groupId`, `artifactId`, `version`: coordinates identifying the Maven artifact.
- `packaging`: type of artifact produced, such as `jar` or `pom`.
- `properties`: reusable values within the POM.
- `dependencies`: libraries the project needs, along with scopes such as `compile`, `runtime`, `test`, or `provided`.
- `build/plugins`: plugins performing build steps such as compiling, testing, packaging, or verification.
- `modules`: declares child modules in a Maven reactor build.
- `parent`: inherits configuration from a parent POM.

A POM can grow significantly longer when a project configures plugins, profiles, dependency management, or multiple modules. Not every value has to be repeated in each module: a parent POM and `dependencyManagement`/`pluginManagement` can provide shared configuration.

### 4.2. Distinguishing `dependencies` and `dependencyManagement`

In Maven, `dependencies` declares libraries that the project actually uses. `dependencyManagement` in a parent POM or the current POM manages default versions and configurations for dependencies when modules declare that they use them.

Example parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child module wanting to use the library still needs to declare the dependency:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
```

Declaring an item in `dependencyManagement` does not automatically add the dependency to every module. It provides management rules so that modules using that dependency can inherit the defined version and attributes.

Similarly, `pluginManagement` manages default plugin configurations; plugins typically still need to be declared under `build/plugins` to be applied to the build as the project intends.

### 4.3. `settings.xml`

Maven's `settings.xml` contains configuration for the user environment or Maven installation, for example:

- Mirror URLs replacing repositories.
- Credentials for accessing private repositories.
- Network proxies.
- Location of the local repository.
- Configuration profiles for the user environment.

The file is usually located in one of two places:

```text
${maven.home}/conf/settings.xml       # Maven installation-level configuration
${user.home}/.m2/settings.xml         # user-level configuration
```

Example mirror configuration:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.com/maven-public</url>
        </mirror>
    </mirrors>
</settings>
```

`settings.xml` is not a replacement for `pom.xml`. The POM describes the project and the dependencies the project requires; settings adjust how the user's/machine's Maven accesses repositories and executes in that environment.

Do not commit passwords or tokens into shared POMs or settings files. Credentials should be provided through secure machine/CI mechanisms; when configuring `<server>`, the `<id>` value must match the corresponding repository or mirror.

### 4.4. Optional Files in `.mvn/`

Maven supports several additional configuration files in the `.mvn/` directory at the project root:

- `maven.config`: contains default Maven command-line options for the project's build.
- `jvm.config`: contains JVM options used when launching Maven, such as memory limits or encoding.
- `wrapper/`: contains configuration and supporting files for the Maven Wrapper.

Example `.mvn/jvm.config`:

```text
-Xms256m
-Xmx2g
-Dfile.encoding=UTF-8
```

Options in `jvm.config` affect the JVM running Maven. They do not automatically configure the heap for the application produced by Maven.

## 5. Maven Wrapper: Using the Project's Maven Version

The Maven Wrapper has a similar goal to the Gradle Wrapper: allowing Maven to be launched at the version declared in the project without requiring users to install the exact Maven version globally.

Common files:

| File | Role |
|---|---|
| `mvnw` | Launch script on Linux/macOS |
| `mvnw.cmd` | Launch script on Windows |
| `.mvn/wrapper/maven-wrapper.properties` | Declares the Maven distribution and certain wrapper options |
| `.mvn/wrapper/maven-wrapper.jar` | Wrapper supporting component in some distribution types; not every wrapper type uses the same set of files |

Example `maven-wrapper.properties`:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
wrapperUrl=https://repo.maven.apache.org/maven2/org/apache/maven/wrapper/maven-wrapper/3.3.2/maven-wrapper-3.3.2.jar
```

The exact set of properties can vary depending on the version and type of Maven Wrapper generated. `distributionUrl` specifies the Maven distribution the wrapper will use. The wrapper can download the distribution when needed and run commands with that version.

Running the build:

```bash
# Linux/macOS
./mvnw clean verify

# Windows
mvnw.cmd clean verify
```

When adding the Maven Wrapper to a project or upgrading the Maven version, use the wrapper generation/update method appropriate for the project's Maven Wrapper version, then inspect the generated scripts and configuration files. Commit the wrapper files used by the project so every machine and CI can invoke the same entry point.

The Maven Wrapper also does not pin the JDK automatically. The Maven version and the Java version running Maven are two separate factors; the project still needs to specify and verify a suitable JDK.

## 6. Tracing a Build from Command to Artifact

When running a build via a wrapper, you can trace the high-level steps as follows:

```text
User / CI
      |
      v
gradlew or mvnw
      |
      v
Read wrapper configuration
      |
      v
Select / download the right Gradle or Maven distribution
      |
      v
Launch the build tool with a suitable JDK
      |
      v
Read settings and build descriptor
      |
      v
Resolve plugins, dependencies, and configure tasks/phases
      |
      v
Compile -> Test -> Package
      |
      v
Artifacts in build or target directory
```

This diagram is a conceptual model. Gradle has initialization, configuration, and execution phases; Maven executes lifecycle phases along with plugin goals. Despite different terminology, both must read the project descriptor and configuration before executing the steps that produce artifacts.

A simple wrapper command:

```bash
./gradlew clean build
```

or:

```bash
./mvnw clean verify
```

allows the user to start the build with the tool version selected by the project. `clean`, `build`, and `verify` have meanings defined by each ecosystem's lifecycle/task model; do not assume the two commands perform the exact same set of steps.

## 7. Multi-Module Projects: Root-Level vs. Module-Level Configuration

When a project has multiple modules, identify the scope of each file.

With Gradle:

```text
root/
├── settings.gradle.kts          # declares projects participating in the build
├── build.gradle.kts             # shared configuration at root if needed
├── gradle.properties            # Gradle properties for the build
├── gradlew
├── gradlew.bat
├── gradle/wrapper/              # Gradle Wrapper version
├── api/
│   └── build.gradle.kts         # configuration specific to api
└── domain/
    └── build.gradle.kts         # configuration specific to domain
```

`settings.gradle.kts` determines which projects participate in the build. The root build file can apply shared rules; a module's build file describes that module's specific plugins, dependencies, and tasks. A module does not participate in a build simply because its directory exists; in a Gradle multi-project build, it must be included in settings.

With Maven, a root aggregator POM can declare:

```xml
<packaging>pom</packaging>

<modules>
    <module>api</module>
    <module>domain</module>
</modules>
```

Each module usually has its own POM. The root POM can act as both an aggregator (bringing modules into a reactor build) and a parent (providing inherited configuration), though these two concepts are distinct. A POM may serve one role or both depending on project structure.

When editing configuration, determine whether the change applies to the entire build, a group of modules, or a specific module. Placing configuration at the right scope prevents unrelated modules from changing behavior.

## 8. Java Version Configuration and Build Tool Version

These are two types of versions that are frequently confused:

**Build tool version** is the version of Gradle or Maven launched by the wrapper. The Gradle Wrapper stores the distribution URL in `gradle-wrapper.properties`; the Maven Wrapper stores the Maven distribution URL in `maven-wrapper.properties`.

**Java version** relates to the JVM running the build tool and the Java version that source code is compiled with/targeted for. For example, in Gradle, a Java toolchain can select the compiler JDK for Java tasks; in Maven, the compiler plugin can configure `release`. Build tools also have their own minimum JDK requirements for their version.

Therefore, when you see a compatibility error message, determine whether the error is saying:

- The current JDK is not new enough to run Gradle/Maven.
- The compiler in use does not support the target option or language level.
- Bytecode was produced by a newer JDK than the runtime the application uses.
- A plugin or dependency requires a different Java version.

Changing only the wrapper's `distributionUrl` will not automatically resolve every JDK- or bytecode-related issue.

## 9. Conventions for Tracking Build Files in Git

Typically, build descriptors and wrappers are part of the project source and should be committed:

- Gradle: `settings.gradle(.kts)`, `build.gradle(.kts)`, shared `gradle.properties`, version catalog, wrapper scripts, wrapper JAR, and wrapper properties.
- Maven: `pom.xml`, shared `.mvn/` files, and wrapper scripts/supporting files used by the project.

Reproducible build outputs such as Gradle's `build/` or Maven's `target/` generally do not need to be committed, unless the project has a special convention.

Personal configuration files or files containing sensitive data generally should not be committed. For example, `~/.m2/settings.xml` belongs to the user environment; it may contain credentials or internal mirrors. Likewise, local config and CI secrets must be managed separately.

Wrapper scripts and wrapper JARs are components that affect code executed on build machines. Obtain them from trusted sources, review changes during upgrades, and use checksum/verification when supported by the project. Do not accept wrapper changes from unknown origins just because a build prompts for an update.

## 10. How to Identify the Right File to Edit

When you need to change a part of the build, you can start by identifying the goal:

| Need | File or Location Usually Inspected |
|---|---|
| Add a dependency for a Gradle module | Module's `build.gradle(.kts)` or catalog alongside the build file using an alias |
| Add/remove a Gradle subproject | `settings.gradle(.kts)` |
| Change the Gradle version | `gradle/wrapper/gradle-wrapper.properties` and updated wrapper files |
| Tune the JVM running the Gradle daemon | `gradle.properties` or corresponding environment configuration |
| Centrally manage dependency versions in Gradle | `gradle/libs.versions.toml` if the project uses Version Catalog |
| Add a dependency for a Maven project | `pom.xml` of the project needing the dependency |
| Manage shared dependency versions across Maven modules | `dependencyManagement` in the appropriate parent/aggregator POM |
| Change the Maven Wrapper version | `.mvn/wrapper/maven-wrapper.properties` and related wrapper files |
| Configure Maven mirrors or credentials | `settings.xml` in the Maven/user/CI environment |
| Tune the JVM running Maven | `.mvn/jvm.config` or corresponding environment configuration |

After editing, run the build using the project's wrapper to verify the configuration actually took effect. If an error occurs only in CI or on a specific machine, compare the JDK, environment variables, repository access permissions, and user configuration before concluding the POM/build script is wrong.

## 11. Common Mistakes

**Confusing the build file with wrapper properties.** The build file describes what the project needs to do; wrapper properties select the build tool version. Adding a dependency to wrapper properties will not add that dependency to the project.

**Confusing the wrapper with the JDK toolchain.** The wrapper selects Gradle/Maven. The toolchain or compiler configuration specifies the Java used for compilation. Both may need to be configured for a consistent build.

**Confusing Gradle `settings.gradle` with `build.gradle`.** Settings define build-level structure and policies; build files configure projects and tasks. Adding a module directory without including it in settings will not automatically make Gradle build it.

**Confusing Maven `settings.xml` with `pom.xml`.** The POM describes the project; settings adjust the user's/machine's Maven environment. Application dependencies belong in the POM, whereas repository credentials belong in secure environment configuration.

**Assuming having a wrapper means the build will always run offline.** The wrapper may need to download the build tool distribution; dependencies and plugins may also need to be downloaded. Only when the distribution and required dependencies are fully cached can a build run offline.

**Committing secrets in shared configuration files.** Sensitive values must go through secret management or environment variables, never into build files or publicly shared configuration files.

## 12. Takeaways

- Build descriptors define project structure, plugins, dependencies, tasks, or lifecycles to execute.
- Configuration files supply values and options affecting the build, scoped at the project, user, or environment level.
- Build wrappers provide an entry point so everyone and CI use the same Gradle/Maven version chosen by the project.
- Gradle commonly uses `settings.gradle(.kts)`, `build.gradle(.kts)`, `gradle.properties`, version catalogs, and `gradle/wrapper/`.
- Maven commonly uses `pom.xml`, `settings.xml`, optional files in `.mvn/`, and `.mvn/wrapper/`.
- Wrappers pin the build tool version; JDK/toolchain and bytecode version configuration are separate responsibilities that must be clearly specified.
- Edit files at the right scope, never commit secrets, and verify changes using the project's wrapper command.

When opening a new Java project, look at the build file first to understand how the project is built, check settings to see the module structure, inspect configuration files to understand environmental parameters, and read wrapper properties to see which build tool version will be used. That sequence gives you a clear picture of the build structure before modifying it.
