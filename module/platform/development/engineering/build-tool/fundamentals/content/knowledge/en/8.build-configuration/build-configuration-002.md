# Project Model, Properties, and Default Values

When reading a `build.gradle` file, we often see declarations such as `group`, `version`, `repositories`, `dependencies`, `tasks`, or a `java { ... }` block. These names are not isolated lines of configuration. They are parts of the **Project model** that Gradle constructs during build configuration.

The project model provides a place for plugins and build scripts to describe the project's identity, working directories, tasks, dependencies, repositories, and specialized options. Each project has default properties; plugins can extend the model and establish additional conventions. When a default value needs to be changed, a developer needs to know whether that value comes from Gradle core, a plugin, or project-specific configuration.

## 1. What Is the Project Model?

Gradle represents a build with objects that have distinct responsibilities. Three key objects are:

| Object | Role |
|---|---|
| `Gradle` | Represents the build execution and provides build-level information, listeners, and lifecycle hooks |
| `Settings` | Describes the build structure: the root project, subprojects, and included builds |
| `Project` | Represents a project in the build; holds properties, plugins, tasks, dependencies, repositories, and extensions for that project |

A `settings.gradle` or `settings.gradle.kts` file is evaluated in the context of `Settings`. Each project's `build.gradle` or `build.gradle.kts` file is evaluated in the context of the corresponding `Project`.

In a simple build, there is usually one root project. In a multi-module build, the root project contains multiple subprojects. Each project has its own `Project` instance and may have its own build script.

```mermaid
flowchart TD
    G["Gradle build"] --> S["Settings"]
    S --> R["Root Project :"]
    R --> A["Project :domain"]
    R --> B["Project :service"]
    R --> C["Project :web"]
    A --> A1["Plugin, tasks, dependencies, extensions"]
    B --> B1["Plugin, tasks, dependencies, extensions"]
    C --> C1["Plugin, tasks, dependencies, extensions"]
```

The diagram illustrates a multi-project build. Projects belonging to the same build can reference each other using project dependencies. The root project is a real project, not merely a directory holding subprojects.

## 2. Declaring Build Structure with Settings

### 2.1. Root Project and Subprojects

Gradle reads `settings.gradle` to determine which projects participate in the build. Example:

```groovy
rootProject.name = 'shop-platform'

include 'domain', 'service', 'web'
```

This declaration creates a root project named `shop-platform` and three subprojects with paths `:domain`, `:service`, and `:web`. By default convention, Gradle looks for the corresponding subproject directories under the root directory.

A common directory structure:

```text
shop-platform/
├── settings.gradle
├── build.gradle
├── domain/
│   └── build.gradle
├── service/
│   └── build.gradle
└── web/
    └── build.gradle
```

`include` adds projects to the build; it does not automatically apply the Java plugin or create dependencies between projects. Those are configured separately in build scripts.

### 2.2. Naming and Project Paths

The root project name defaults to the root directory name if `rootProject.name` is not set. It should be set explicitly in `settings.gradle` so the build name does not change simply because the checkout directory is renamed.

A subproject can be placed in a location other than the default directory:

```groovy
rootProject.name = 'shop-platform'

include 'domain', 'service'
project(':service').projectDir = file('apps/order-service')
```

In this example, Gradle still identifies the project by the path `:service`, while the project contents reside in `apps/order-service`. The project path is the identifier within the build; the project directory is the physical location of the build script and project contents.

For nested projects, the path can have multiple segments, such as `:backend:order`. When nested projects are included, Gradle uses the path to identify relationships in the project tree. Do not assume the path and physical directory path always match if the build has customized `projectDir`.

### 2.3. Project Dependencies

Once projects are included, one project can depend on another:

```groovy
// service/build.gradle
plugins {
    id 'java'
}

dependencies {
    implementation project(':domain')
}
```

This declaration indicates that `service` uses the outputs and appropriate dependencies exposed by the `domain` project. Gradle can determine the required tasks of the depended-on project and place its artifact into the dependency graph.

`include` and `project(...)` have different meanings: `include` specifies which projects belong to the build; `project(...)` declares a dependency relationship between projects.

## 3. Identifying Properties of a Project

Each `Project` object has properties that help identify the project being configured.

| Property | Meaning |
|---|---|
| `name` | Project name, usually derived from the last segment of the project path |
| `path` | Project identifier within the build, e.g., `:` or `:service` |
| `rootProject` | The root project object of the current build |
| `rootDir` | The root directory of the current build |
| `projectDir` | The physical directory of the project under consideration |
| `buildDir` | Traditional build directory of the project; this API has been progressively replaced by the layout API |
| `group` | Artifact or project identifier group |
| `version` | Project/artifact version |
| `description` | Short description of the project |

In modern configurations, use `layout.buildDirectory` to work with the output directory instead of relying on the legacy `buildDir` API:

```groovy
tasks.register('showProjectInfo') {
    doLast {
        println "name        = ${project.name}"
        println "path        = ${project.path}"
        println "rootDir     = ${project.rootDir}"
        println "projectDir  = ${project.projectDir}"
        println "buildDir    = ${project.layout.buildDirectory.get().asFile}"
        println "group       = ${project.group}"
        println "version     = ${project.version}"
        println "description = ${project.description}"
    }
}
```

Run the task in the corresponding project:

```bash
./gradlew :service:showProjectInfo
```

The project path and task name are joined with a `:` separator. If the task is in the root project, you can invoke `./gradlew showProjectInfo`.

## 4. Default Values of a Project

Not every property needs to be assigned immediately in a build script. Gradle provides several default values so a project can participate in a build even with minimal configuration.

### 4.1. Common Default Values

| Property or Convention | Common Default Value | Meaning |
|---|---|---|
| Root project name | Root directory name if `rootProject.name` is unset | Helps identify the build |
| Subproject name | Project name based on path/include | May differ from physical directory when `projectDir` is configured |
| `group` | Empty string (`''`) | Identifying group not yet assigned |
| `version` | `unspecified` | Project version not yet assigned |
| `description` | `null` | No description yet |
| `projectDir` | Directory based on project convention | Can be changed in Settings |
| Build directory | `build` directory inside the project by default layout | Location holding outputs generated during the build |

These values can be printed for inspection. In particular, `version` defaults to `unspecified`; if artifacts are published externally, a meaningful version should be assigned instead of letting that default value ship with the product.

### 4.2. Gradle Core and Plugins Provide Different Defaults

Gradle core provides the project model, task container, dependency configurations API, and foundational APIs. However, conventions such as `src/main/java`, the `compileJava`, `test`, and `jar` tasks, or the `implementation` configuration come from the Java plugin and related plugins.

Example:

```groovy
plugins {
    id 'java'
}
```

After applying the Java plugin, the project gains Java source sets and tasks by convention. The default source directories include:

```text
src/main/java
src/main/resources
src/test/java
src/test/resources
```

Without applying the Java plugin, Gradle core does not automatically turn a `src/main/java` directory into a Java source set or create `compileJava`, `test`, or `jar` tasks according to Java plugin conventions.

Plugins can also provide extensions with default values. For example, the Java plugin provides the `java` extension, where toolchains, source compatibility, and related options are configured. Those default values are plugin conventions, not all fundamental properties of `Project`.

### 4.3. Default Output Directories

Gradle uses the `build/` directory inside a project to store generated files. The Java plugin further subdivides this directory by output type, for example:

```text
service/
└── build/
    ├── classes/
    │   └── java/main/
    ├── resources/
    │   └── main/
    ├── reports/
    │   └── tests/test/
    ├── test-results/
    └── libs/
        └── service-1.0.0.jar
```

Exact paths depend on plugins and configuration. Do not hard-code output paths in custom tasks when you can use the layout API:

```groovy
def generatedFile = layout.buildDirectory.file('generated/info.txt')
```

The layout API returns a provider, enabling lazy path configuration and centralized build directory changes without having to edit every task.

## 5. Project Properties and Value Sources

### 5.1. What Is a Project Property?

A project property is a named configuration value that a build script can read to control build behavior. Examples:

- `releaseVersion`: release version.
- `targetEnvironment`: target environment.
- `enableIntegrationTests`: whether to run the integration test suite.
- `artifactLabel`: label used when creating artifacts.

Project properties are suitable for non-sensitive configuration values that need to be passed from a developer machine or CI into a build. They prevent build scripts from hard-coding values that vary across environments.

### 5.2. Declaring in `gradle.properties`

A `gradle.properties` file in the root project can contain key-value pairs:

```properties
releaseVersion=1.4.0
targetEnvironment=dev
enableIntegrationTests=false
```

In a build script, project properties can be read via the Provider API:

```groovy
def releaseVersion = providers.gradleProperty('releaseVersion')
    .getOrElse('0.1.0-SNAPSHOT')

def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .getOrElse('dev')
```

`providers.gradleProperty(...)` returns a `Provider<String>`. A Provider represents a value that can be supplied later and evaluated when needed. `getOrElse(...)` supplies a default value when the property does not exist.

With this approach, the build script can run even when the user has not declared the property. When CI passes a release value, the build uses the provided value instead of the default.

### 5.3. Passing Properties from the Command Line

A project property can be overridden with the `-P` flag:

```bash
./gradlew build -PreleaseVersion=2.0.0 -PtargetEnvironment=staging
```

This is a convenient way to test configuration or pass values from a pipeline. Keep consistent spelling between the property name on the command line and the name read by the build script.

Gradle also supports project properties via system properties prefixed with `org.gradle.project.`:

```bash
./gradlew build -Dorg.gradle.project.releaseVersion=2.0.0
```

Additionally, CI can supply project properties via environment variables following the `ORG_GRADLE_PROJECT_` convention:

```text
ORG_GRADLE_PROJECT_releaseVersion=2.0.0
ORG_GRADLE_PROJECT_targetEnvironment=staging
```

When using environment variables, Gradle maps the name after the prefix to the project property name. This is useful in CI because configuration values do not have to be written into repository files.

### 5.4. Precedence of `gradle.properties`

Gradle can read `gradle.properties` from multiple locations. When the same property is declared in multiple places, the higher-precedence source determines the final value. For `gradle.properties` files, the precedence order from highest to lowest is:

1. `gradle.properties` in Gradle User Home, typically `~/.gradle/gradle.properties`.
2. `gradle.properties` in the root project.
3. `gradle.properties` in the Gradle installation directory.

Project properties passed via `-P` or `org.gradle.project.*` system properties can override values from these files; the `-P` command-line flag is an explicit way to choose a value for a single run.

This has practical implications when a developer's machine has `~/.gradle/gradle.properties` setting `targetEnvironment=local`. If the root project also declares `targetEnvironment=dev`, the value in Gradle User Home may be used on that machine. Another team member without personal settings will use the value in the root project. When investigating local/CI differences, inspect both Gradle User Home and CI configuration, not just files in the repository.

### 5.5. Distinguishing Project Properties from System Properties

Project properties and JVM system properties are two distinct kinds of configuration:

| Kind | How Passed | Common Way to Read |
|---|---|---|
| Gradle project property | `-Pname=value` | `providers.gradleProperty('name')` |
| JVM system property | `-Dname=value` | `providers.systemProperty('name')` or `System.getProperty('name')` |
| Environment variable | `NAME=value` before running Gradle | `providers.environmentVariable('NAME')` or `System.getenv('NAME')` |

Note: `-Dorg.gradle.project.name=value` is a special system property that Gradle maps to project property `name`. Meanwhile, a regular `-Dname=value` is a JVM system property named `name`.

When a value affects task output, pass it into a task input property instead of reading it directly from the environment inside `@TaskAction`. Doing so helps Gradle detect changes and make accurate `UP-TO-DATE` or build cache decisions.

## 6. Extra Properties and Extension Properties

### 6.1. Extra Properties

Gradle allows adding arbitrary values to a project object using extra properties. In Groovy DSL:

```groovy
ext {
    serviceLabel = 'order-service'
    supportLegacyMode = false
}

println "Service: ${project.ext.serviceLabel}"
```

Extra properties are useful for small values shared within a build script. However, they do not replace a typed, well-documented configuration model. If a plugin or convention plugin needs to expose a long-lived group of options, create an appropriate extension rather than accumulating unstructured extra properties.

### 6.2. Plugin-Provided Extensions

An extension is a configuration object that a plugin adds to a project. For example, the Java plugin creates the `java` extension:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

In this example, `java` is an extension provided by the plugin. The `toolchain` block configures part of the Java plugin's model. When applying the Spring Boot plugin, the project may have a `springBoot` extension; other plugins can also provide their own extensions.

Extensions keep configuration organized by feature. Readers can recognize `java { ... }` as Java plugin configuration rather than an arbitrary project property.

### 6.3. Distinguishing Property Types

Concepts with similar names have different origins and purposes:

| Concept | Origin | Example |
|---|---|---|
| Project property (attribute) | Gradle core | `name`, `path`, `group`, `version` |
| Gradle project property | File, command line, special system property, or convention environment variable | `releaseVersion` |
| Extra property | Added to project by build script | `ext.serviceLabel` |
| Extension property | Plugin creates an extension and typed properties | `java.toolchain.languageVersion` |
| Task property | Task type declares inputs/outputs/configuration | `targetEnvironment` of a custom task |

When reading a line like `version = '1.0.0'`, identify it as a `Project` property. When reading `providers.gradleProperty('releaseVersion')`, that retrieves a Gradle project property. When reading `java { ... }`, that is a plugin extension. Distinguishing sources accurately prevents confusion when a property name appears in multiple scopes.

## 7. Setting Defaults and Allowing Overrides

### 7.1. What Is a Default?

A default value is used when the user does not supply custom configuration. For example, a build might use the `dev` environment when `targetEnvironment` is absent, or use a snapshot version when `releaseVersion` is absent.

In Gradle, a Provider can be combined with `orElse`:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('dev')

def releaseVersion = providers.gradleProperty('releaseVersion')
    .orElse('0.1.0-SNAPSHOT')
```

Users do not have to supply these two properties for the build script to configure. If `-PtargetEnvironment=staging` is passed, the staging value is used.

### 7.2. Defaults in Task Properties

For custom tasks, you can set a convention on a property. Example:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintEnvironment extends DefaultTask {
    @Input
    abstract Property<String> getTargetEnvironment()

    PrintEnvironment() {
        targetEnvironment.convention('dev')
    }

    @TaskAction
    void printEnvironment() {
        logger.lifecycle("Target environment: ${targetEnvironment.get()}")
    }
}
```

A convention supplies a default value when no explicit value has been set. The build script can still override it:

```groovy
tasks.register('printEnvironment', PrintEnvironment) {
    targetEnvironment.set(
        providers.gradleProperty('targetEnvironment').orElse('dev')
    )
}
```

Setting a convention in the task type is useful when multiple projects use the same task and need a shared default. Setting a provider in the build script is useful when the value depends on project configuration or the execution environment. Avoid defining two conflicting default sources that make it hard for readers to tell which value is in effect.

### 7.3. Default Does Not Mean Right for Every Environment

A default convenient for local development can be dangerous if accidentally used in a release. For instance, `targetEnvironment=dev` may make sense when running a config-generation task for testing. However, a production pipeline should explicitly pass `targetEnvironment=prod` and validate that value.

For required values, do not invent a fake default. You can require the property to exist:

```groovy
def releaseVersion = providers.gradleProperty('releaseVersion')
    .orNull

if (releaseVersion == null || releaseVersion.trim().isEmpty()) {
    throw new GradleException('Missing required property: releaseVersion')
}
```

This snippet is appropriate when a release build requires a version supplied by the pipeline or user. If local builds should run without a release version, place the check in the release task or step rather than failing every task in the project during configuration.

### 7.4. Do Not Store Secrets in Committed Project Properties

Values such as environment names, versions, or feature flags are generally not secrets. Tokens, passwords, and private keys are sensitive data; do not write them into a `gradle.properties` committed to Git or print them into logs.

CI should supply secrets through a secret store and expose them only to steps that need them. If a secret is only used to authenticate a publish operation, scope it to the publish task or step and do not include it in artifacts. Also avoid dumping the entire environment or system properties into logs when diagnosing builds.

## 8. Shared Configuration Across Multiple Projects

In multi-module builds, values such as group, version, repositories, or Java toolchains often need to be unified. The root project can configure them for subprojects.

Example:

```groovy
// build.gradle in root project
allprojects {
    group = 'com.example.shop'
    version = providers.gradleProperty('releaseVersion')
        .getOrElse('1.0.0-SNAPSHOT')
}

subprojects {
    repositories {
        mavenCentral()
    }
}
```

`allprojects` applies configuration to the root project and all subprojects. `subprojects` applies only to subprojects. In the example, every project shares the same group and version; the Maven Central repository is declared for subprojects.

For larger builds, consider convention plugins to package shared configuration. Convention plugins define conventions by role, such as a plugin for Java libraries or Spring Boot services. This keeps each module's build script short and makes it clear which module applies which policy.

Do not put all configuration into `allprojects` or `subprojects` just because you can. Overly broad global configuration can cause a module to receive unnecessary plugins, repositories, or dependencies. Scope configuration according to each project's actual responsibilities.

## 9. Complete Example: Multi-Module Project with Properties and Defaults

Suppose a build has a `domain` module and a `service` module. The root project manages group, version, and repositories; the `service` module depends on `domain`.

```text
shop-platform/
├── settings.gradle
├── gradle.properties
├── build.gradle
├── domain/
│   └── build.gradle
└── service/
    └── build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'shop-platform'
include 'domain', 'service'
```

`gradle.properties`:

```properties
releaseVersion=1.4.0
targetEnvironment=dev
```

Root `build.gradle`:

```groovy
allprojects {
    group = 'com.example.shop'
    version = providers.gradleProperty('releaseVersion')
        .getOrElse('1.0.0-SNAPSHOT')
}

subprojects {
    repositories {
        mavenCentral()
    }
}
```

`domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

`service/build.gradle`:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation project(':domain')
}

tasks.register('printBuildSettings') {
    doLast {
        def environment = providers.gradleProperty('targetEnvironment')
            .getOrElse('dev')

        println "Project: ${project.path}"
        println "Group: ${project.group}"
        println "Version: ${project.version}"
        println "Environment: ${environment}"
        println "Output directory: ${layout.buildDirectory.get().asFile}"
    }
}
```

Run the commands:

```bash
# View configuration info for service
./gradlew :service:printBuildSettings

# Override environment and version for this run
./gradlew :service:printBuildSettings -PtargetEnvironment=staging -PreleaseVersion=2.0.0

# Build projects according to the task graph
./gradlew build
```

This example shows each component has a clear responsibility:

- `settings.gradle` defines the root project and subprojects.
- `gradle.properties` provides initial configuration values.
- Root `build.gradle` sets shared group/version and repositories.
- Plugins add the tasks, configurations, source sets, and extensions needed for each project type.
- The `service` module declares its dependency on `domain` and defines a task reading a project property with a default.
- The `-P` flag overrides the default value for a single run.

## 10. Commands and Ways to Inspect the Model

When you need to understand a build's project model, the following commands are helpful:

```bash
# List projects in the build
./gradlew projects

# List available tasks
./gradlew tasks --all

# View detailed info for a task
./gradlew help --task build

# View the dependency graph
./gradlew :service:dependencies

# Run a task that prints project info
./gradlew :service:printBuildSettings
```

`projects` confirms the structure created from `settings.gradle`. `tasks --all` shows which tasks plugins have added. `dependencies` shows how dependency configurations are resolved. These commands let you compare the model you think the build has against the model Gradle actually configures.

## 11. Relation to Maven's Project Model

Gradle and Maven both have a project model, properties, and default values, though they express them differently.

| Aspect | Gradle | Maven |
|---|---|---|
| Project model | `Project` objects in the build | Project Object Model (POM) |
| Primary configuration | `build.gradle` or `build.gradle.kts` | `pom.xml` |
| Artifact identity | `group`, `name`/artifact, and `version` | `groupId`, `artifactId`, and `version` |
| Custom properties | Gradle project properties, extensions, and task properties | `<properties>` in POM |
| Multi-module setup | `settings.gradle` with `include` | Parent POM with `<modules>` |
| Default values | Gradle core and plugin conventions | POM inheritance, Super POM, and plugin defaults |

Maven properties example:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <app.environment>dev</app.environment>
</properties>
```

Maven provides standard properties such as `${project.groupId}`, `${project.artifactId}`, and `${project.version}` to reference project information. Some values may be inherited from a parent POM or the Super POM. When you need to change a default, inspect inheritance sources and the relevant plugin configuration.

In Gradle, the model is more flexible through `Project` objects, plugins, and extensions. In Maven, the POM has an XML structure and values are merged through inheritance/profile mechanisms. Regardless of which tool is used, you still need to determine whether a value comes from the current configuration, from a parent/convention, or from tool defaults.

## 12. How to Think When Reading Build Configuration

When encountering a value in a build script, determine step by step:

1. Which object does it belong to: `Settings`, `Project`, an extension, a task, or a project property?
2. Which component created it: Gradle core, a plugin, a convention plugin, or the project's build script?
3. If undeclared, what is its default value?
4. Is there any source overriding that value, such as the command line, Gradle User Home, root `gradle.properties`, or CI environment?
5. Does the value affect task output, and if so, has it been modeled as an input?

For example, `version` is a `Project` property; `java.toolchain.languageVersion` belongs to the Java plugin's extension; `releaseVersion` may be a Gradle project property; `targetEnvironment` in a task may be a task input. These values can coexist in the same build while being managed by different parts of the model.

Understanding the project model and default values helps determine which configuration is actually in effect, why two machines might yield different results, and whether a value belongs at the project, plugin, task, or CI environment level. This is the foundation for building readable, consistent, and controllable build configuration as a project grows into multiple modules.
