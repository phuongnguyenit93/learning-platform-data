# Direct Dependencies, Starters, and BOM in the Spring Shell Ecosystem

When adding Spring Shell to a Java project, you need to choose libraries that provide the command API, Spring Boot integration, terminal handling, and testing support. Spring Shell provides dedicated modules for these roles, along with starters that pre-assemble a common setup. The BOM (Bill of Materials) keeps versions synchronized across Spring Shell modules.

Within the `SPRING_SHELL` module, understanding the dependency structure is foundational for building a CLI with Spring Shell: declaring commands, handling arguments, validation, help, auto-completion, interactive or script execution, exit-code management, output formatting, testing, and application packaging. Picking the right dependencies from the start keeps the classpath controllable and reduces errors caused by mixing incompatible versions.

## 1. Viewing the Dependency Structure by Role

A Spring Shell application can be viewed in functional layers:

```mermaid
flowchart TD
    APP[CLI application and commands] --> CORE[spring-shell-core]
    CORE --> REG[Command registry and parser]
    AUTO[spring-shell-core-autoconfigure] --> CORE
    AUTO --> BOOT[Spring Boot integration]
    JLINE[spring-shell-jline] --> CORE
    JLINE --> TERM[JLine and interactive terminal]
    STARTER[spring-shell-starter] --> AUTO
    STARTER --> JLINE
    STARTER --> BOOT
    BOM[spring-shell-dependencies BOM] -. manages versions .-> CORE
    BOM -. manages versions .-> AUTO
    BOM -. manages versions .-> JLINE
```

The diagram shows the layering of Spring Shell 4.x. In older release lines, module names and boundaries may differ; do not apply the 4.x diagram or dependencies verbatim to 3.x.

| Component | Role | When to Declare |
| --- | --- | --- |
| `spring-shell-core` | Core APIs for defining, registering, parsing, and executing commands | When the application uses core APIs directly or assembles the shell itself |
| `spring-shell-core-autoconfigure` | Spring Boot auto-configuration for core components | When using Spring Boot without choosing a composite starter |
| `spring-shell-jline` | Integrates Spring Shell with JLine to read commands and provide a rich terminal experience | When JLine is needed or its module APIs are used directly |
| `spring-shell-starter` | Bundles core modules to quickly create a Spring Shell application | Standard choice for Spring Boot applications |
| `spring-shell-starter-test` | Components supporting testing of Spring Shell applications | When writing command tests or interactive shell tests |
| `spring-shell-dependencies` | BOM managing versions of Spring Shell artifacts | When a project has multiple Spring Shell dependencies or needs centralized version management |

These dependencies do not serve the same function. `core` provides APIs; the autoconfigure module connects APIs to Spring Boot's configuration mechanism; JLine handles the terminal layer; starters package common selections; and the BOM manages versions only.

## 2. What Is a Starter?

In the Spring ecosystem, a starter is an opinionated dependency that bundles libraries commonly used together for a specific purpose. Rather than hunting down and declaring each module individually, you add the matching starter to get a working setup with minimal configuration.

For Spring Shell 4.x, the main starters include:

| Artifact | Purpose |
| --- | --- |
| `spring-shell-starter` | Core Spring Shell modules for an application |
| `spring-shell-starter-jansi` | Selects the JLine Jansi provider |
| `spring-shell-starter-jni` | Selects the JLine JNI provider |
| `spring-shell-starter-jna` | Selects the JLine JNA provider |
| `spring-shell-starter-ffm` | Selects the JLine FFM provider; requires JDK 22 or higher |
| `spring-shell-starter-test` | Supports testing Spring Shell applications |

Provider starters serve different terminal environments. JLine can use native providers to interact with the operating system's terminal. Choose a provider based on your JDK, operating system, packaging approach, and actual runtime environment. Do not add multiple provider starters at once without a specific reason; doing so can place multiple terminal implementations on the classpath and make provider selection unpredictable.

For a new Spring Boot application, `spring-shell-starter` is usually the right starting point. If your application needs a specific provider, swap in the corresponding provider starter. When writing tests, add `spring-shell-starter-test` with test scope.

Example Maven configuration for a Spring Boot app using Spring Shell 4.x:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Starting in Spring Shell 4, Spring Shell starters already import `spring-boot-starter`; therefore, applications using a Spring Shell starter do not need to declare `spring-boot-starter` separately just to initialize the Boot foundation. If your project needs another Boot starter, such as Web or Actuator, declare that starter according to your application's features.

## 3. When Should You Declare Dependencies Directly?

Starters are convenient, but not every application needs to use one. Declaring modules directly is useful when you want tight control over what enters the classpath, when integrating Spring Shell into an existing Spring application, or when building a shell without Spring Boot.

### Spring Shell 4.x Decouples Core from Boot and JLine

An important architectural change in Spring Shell 4 is that `spring-shell-core` no longer depends on Spring Boot or JLine. Core uses the JDK's `java.io.Console` for a basic shell. If Spring Boot integration is needed, add `spring-shell-core-autoconfigure` or a starter. If a JLine-based console with command history, auto-completion, and advanced terminal features is needed, add `spring-shell-jline` or choose an appropriate starter.

| Need | Declaration Approach in Spring Shell 4.x |
| --- | --- |
| Using Spring Boot with default configuration | `spring-shell-starter` |
| Using Spring Boot while selecting modules manually | `spring-shell-core-autoconfigure` and required modules |
| Using Core APIs in a self-managed Spring context | `spring-shell-core` |
| Using JLine integration directly | `spring-shell-jline` along with required core components |
| Testing commands and shell behavior | `spring-shell-starter-test` in test scope |

Example Maven setup for a Spring Boot application that prefers explicit module declarations over a composite starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-core-autoconfigure</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-jline</artifactId>
    </dependency>
</dependencies>
```

This configuration illustrates module assembly; real projects should only keep dependencies required for their deployment model. `spring-shell-core-autoconfigure` provides Boot integration, while `spring-shell-jline` adds the JLine console. If the application does not use Spring Boot, you must manually create the Spring context, enable command registration, and launch `ShellRunner` according to the API of your version; adding `core` alone does not auto-bootstrap the entire application.

### Avoiding Accidental Coupling to Implementation Details

Maven and Gradle routinely bring transitive dependencies onto the classpath. That does not mean your application should treat every transitive library as part of its own public API. If your source code directly imports types from a module, consider declaring that module explicitly so your application's dependencies remain clear.

Conversely, there is no need to redundantly declare `spring-shell-core`, `spring-shell-jline`, and modules already provided by a starter simply because they appear in the dependency tree. Inspect the dependency tree before adding an artifact to avoid duplicate configuration.

## 4. How Does the BOM Manage Versions?

A BOM is a POM containing a centrally managed list of versions. For Spring Shell, the BOM coordinates are:

```text
groupId:    org.springframework.shell
artifactId: spring-shell-dependencies
type:       pom
```

The BOM ensures artifacts within the Spring Shell ecosystem use versions that the project has tested and coordinated together. When importing the BOM, you generally specify the version in one place and then declare Spring Shell dependencies without repeating the version on each artifact.

The BOM does not add libraries to your application by itself. It only supplies version rules for dependencies declared elsewhere. Therefore, `spring-shell-dependencies` does not replace `spring-shell-starter`, `spring-shell-core`, or any runtime dependency.

A project may use multiple version-management sources simultaneously:

- The Spring Boot parent or BOM manages Spring Boot and Boot-platform library versions.
- The Spring Shell BOM manages Spring Shell artifact versions.
- Another library's BOM may manage a separate group of dependencies.

BOMs must be mutually compatible. Do not assume that Spring Shell 4.0.x forces Spring Boot to share the exact same 4.0.x version number; the two projects release independently. Pick version pairs according to the published compatibility requirements.

## 5. Configuring the BOM with Maven

The example below demonstrates centralized version management for Spring Shell 4.0.3. This version illustrates the syntax; when creating a project, substitute the release matching your project's Spring Boot and JDK versions.

The POM snippet below focuses on the Spring Shell BOM and dependency; real Maven projects also need a Spring Boot parent or an imported `spring-boot-dependencies` BOM to manage Spring Boot library versions.

```xml
<properties>
    <spring-shell.version>4.0.3</spring-shell.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>${spring-shell.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>
</dependencies>
```

Key details to note:

1. `spring-shell.version` is a project-defined property specifying the BOM version.
2. `type` must be `pom` because a BOM is a POM.
3. `scope` must be `import` so Maven imports dependency management rules from the BOM.
4. Declaring `spring-shell-starter` inside `<dependencies>` is what puts the starter on the classpath; the BOM inside `<dependencyManagement>` does not do that by itself.
5. You do not need to write `<version>` on `spring-shell-starter` once the BOM manages this artifact's version.

If your project uses the Spring Boot parent, you can still import the Spring Shell BOM inside `dependencyManagement`. Check the compatibility matrix before upgrading Spring Shell or Spring Boot, especially when changing major versions.

## 6. Configuring the BOM with Gradle

Gradle supports importing a BOM via `platform`. Example with Groovy DSL:

```groovy
def springShellVersion = '4.0.3'

dependencies {
    implementation platform("org.springframework.shell:spring-shell-dependencies:${springShellVersion}")

    implementation 'org.springframework.shell:spring-shell-starter'
    testImplementation 'org.springframework.shell:spring-shell-starter-test'
}
```

`platform(...)` brings the BOM's version rules into dependency resolution. Spring Shell dependencies can then omit their version numbers. With Kotlin DSL, the equivalent syntax is:

```kotlin
val springShellVersion = "4.0.3"

dependencies {
    implementation(platform("org.springframework.shell:spring-shell-dependencies:$springShellVersion"))

    implementation("org.springframework.shell:spring-shell-starter")
    testImplementation("org.springframework.shell:spring-shell-starter-test")
}
```

A Gradle project may also use the `io.spring.dependency-management` plugin and declare the BOM inside `dependencyManagement { imports { mavenBom(...) } }`. Choose one consistent management approach within a project; avoid configuring overlapping version alignment mechanisms unless intentional.

## 7. Coordinating Spring Shell and Spring Boot Versions

Spring Shell depends on the Spring platform it integrates with. When upgrading, treat Spring Boot, Spring Framework, and the JDK as a compatible set rather than bumping a single artifact's version number in isolation.

| Spring Shell Line | Spring Boot Platform | Points to Keep in Mind |
| --- | --- | --- |
| 3.x | Spring Boot 3.x | Use guides and artifacts for the matching 3.x minor version; do not apply 4.x module changes mechanically |
| 4.x | Spring Boot 4.x or higher | Built on Spring Framework 7; core is decoupled from Boot and JLine; re-check modules, starters, and command APIs when upgrading |

Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or higher when running with Spring Boot integration. The official migration guide recommends updating applications to the latest Spring Shell 3.4.x release before moving to 4.x. This provides an intermediate step to address 3.x changes before taking on the larger 4.x changes.

Notable changes when moving from 3.x to 4.x:

- `spring-shell-core` no longer depends on Spring Boot; Boot applications need `spring-shell-core-autoconfigure` or a starter.
- `spring-shell-core` no longer depends on JLine; add `spring-shell-jline` if a JLine console is needed.
- `spring-shell-autoconfigure` was renamed to `spring-shell-core-autoconfigure`.
- `spring-shell-standard` and `spring-shell-standard-commands` were merged into `spring-shell-core`.
- `spring-shell-table` was merged into `spring-shell-jline`.
- Legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption` were removed in 4.x; use the version 4 command APIs.

Consequently, when encountering `ClassNotFoundException`, `NoSuchMethodError`, or application context creation errors after an upgrade, inspect both the dependency tree and source-code APIs. Errors may stem from renamed modules, dependencies no longer pulled transitively, or code still using removed APIs.

## 8. Inspecting the Dependency Tree

Once configuration is complete, inspect the actual dependencies resolved by your build tool. This is a quick way to spot duplicate versions, unwanted terminal providers, or libraries pulled in by other dependencies.

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.shell
```

To inspect conflicting or excluded dependencies, view the full tree:

```bash
mvn dependency:tree
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Or inspect a specific dependency:

```bash
./gradlew dependencyInsight --dependency spring-shell --configuration runtimeClasspath
```

When reading the output, check the following points:

- Whether `org.springframework.shell` artifacts share the expected version.
- Whether multiple versions of the same module appear in the tree.
- Which starter brought `spring-shell-core`, `spring-shell-core-autoconfigure`, and `spring-shell-jline` onto the classpath.
- Whether multiple JLine providers or differing JLine versions were pulled in by another dependency.
- Whether test-only dependencies reside in the proper test scope/configuration.

Do not resolve conflicts by forcing an arbitrary version onto the classpath before knowing which module requested that version. First identify the originating dependency, then adjust the BOM or integration library versions accordingly.

## 9. Common Configuration Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Maven reports missing version for a Spring Shell artifact | BOM is not imported or BOM does not manage the declared artifact | Check `dependencyManagement`, BOM coordinates, and artifact names |
| BOM does not put libraries on the classpath | A BOM only manages versions; it does not add dependencies | Declare the required starter or modules in `dependencies` |
| `ClassNotFoundException` for JLine APIs | Only core is present without the JLine module in a manual assembly | Add `spring-shell-jline` or use a starter providing JLine |
| No Spring Boot auto-configuration for the shell | Only `spring-shell-core` is declared in a Boot 4 application | Add `spring-shell-core-autoconfigure` or a starter |
| Compatibility errors after upgrading to 4.x | App still uses Boot 3, old modules, or legacy annotations | Select Boot 4+ and follow the Spring Shell 4 migration steps |
| Terminal does not work as expected | Selected provider does not match JDK or deployment environment | Check the JLine provider, OS, native access permissions, and JDK |
| Tests unexpectedly launch the interactive shell | Interactive runner config is active in the test context | Use test support and configure a runner suitable for tests |

A specific note for `spring-shell-starter-ffm`: this provider requires JDK 22 or higher. If your application runs on an older JDK, choose a compatible provider instead of swapping dependencies without changing the runtime environment.

## 10. Dependency Selection Workflow for a New Project

You can follow this sequence to avoid adding libraries by guesswork:

1. **Identify the foundation:** determine whether the project uses Spring Boot 3.x or 4.x, which JDK version is targeted, and which Spring Shell version is compatible.
2. **Choose the integration model:** standard Boot apps should start with `spring-shell-starter`; apps needing explicit classpath control can select modules directly.
3. **Choose the terminal layer:** use the default setup or pick a JLine provider matching your deployment OS and JDK.
4. **Manage versions:** import the `spring-shell-dependencies` BOM so Spring Shell modules stay aligned.
5. **Add test dependencies:** place `spring-shell-starter-test` in test scope/configuration.
6. **Inspect the dependency tree:** verify actual versions, modules, and providers after build-tool resolution.

Checklist before committing configuration:

- Spring Shell version is compatible with Spring Boot, Spring Framework, and the JDK.
- Spring Shell BOM is imported with the right coordinates and version.
- Runtime starter or modules are actually declared in dependencies.
- Modules already provided by a starter are not redundantly declared without reason.
- JLine provider fits the runtime environment; `ffm` is used only when the JDK meets requirements.
- Test dependencies reside in test scope/configuration.
- Dependency tree contains no conflicting Spring Shell versions or unintended providers.

## References

- [Spring Shell 4.x — Building and Starters List](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell 3.3 — Getting Started and BOM Import Example](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html)
- [Spring Shell — Migration Guide from 3.x to 4.x](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
