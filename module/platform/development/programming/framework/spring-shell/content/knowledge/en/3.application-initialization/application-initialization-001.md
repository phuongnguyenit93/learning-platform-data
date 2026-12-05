# Creating a Spring or Spring Boot Application Matching the Target Version

To build a CLI with Spring Shell, you first need to create a Spring application whose runtime matches the version of Spring Shell you intend to use. For a new project, Spring Boot is usually the most convenient choice because the Spring Shell starter is designed to integrate with the Spring Boot ecosystem: dependencies are managed centrally, configuration is loaded automatically, and the application has a clear entry point.

Initializing a project is not just about creating a class with a `main` method. You need to select the right combination of JDK, Spring Boot, Spring Framework, and Spring Shell versions; declare dependencies; organize packages so components are discovered; and run the application to confirm that the shell starts up.

## 1. Choosing the Application Type and Target Version

Before creating the project, identify which scenario your application falls into:

| Scenario | Appropriate Initialization Approach |
|---|---|
| Creating a new CLI | Create a Spring Boot project and add a compatible Spring Shell starter |
| Existing Spring Boot application | Keep the current platform if compatible, add the Spring Shell starter, and configure commands |
| Existing non-Boot Spring Framework application | Check the integration and bootstrap approach documented for the exact supported Spring Shell version before adding dependencies |
| Upgrading an older Spring Shell application | Identify the current JDK, Boot, Framework, and Shell versions in use; plan the upgrade according to the compatibility matrix |

Spring Shell has different release lines, and platform requirements can vary across release lines. Do not choose a version simply because it is the latest one visible in a dependency repository. Check the release notes and compatibility guidelines for the target version.

### 1.1. Checking the Four Version Components

Four components need to be reviewed together:

- **JDK:** the minimum Java version required by the target Spring Boot and Spring Shell versions.
- **Spring Boot:** the application platform version and auto-configuration mechanism.
- **Spring Framework:** the underlying framework version managed by Spring Boot.
- **Spring Shell:** the version providing commands, parser, prompt, help, and completion.

For projects using Spring Boot, Spring Boot manages the Spring Framework version through dependency management. Therefore, you should normally let Boot select the corresponding Spring Framework version and avoid overriding an individual Spring module unless you have a reason and have verified compatibility.

You can use the following table as a checklist before creating the project:

| Component | What to Confirm |
|---|---|
| JDK | The right version is installed and both the IDE and build tool use the same JDK |
| Spring Boot | Supports the selected JDK and is compatible with the target Spring Shell release line |
| Spring Framework | Managed by Spring Boot's version set or following the official integration guide |
| Spring Shell | Has a starter and configuration guide for the chosen platform |
| Maven or Gradle | Wrapper and build plugins are compatible with the JDK, Boot, and dependency declarations |

If a project uses an older Spring Boot version and adds a newer Spring Shell version without checking compatibility, errors may appear during dependency resolution, when creating the ApplicationContext, or during command initialization. Locking in the version set upfront helps reduce these hard-to-trace issues.

### 1.2. Why Is Spring Boot Usually Suitable for a New CLI?

Spring Boot provides useful mechanisms for a command-line application:

- Initializing the ApplicationContext and managing bean lifecycles.
- Dependency injection so commands can call application services.
- Loading configuration from files, environment variables, and startup arguments.
- Auto-configuration based on dependencies present on the classpath.
- Packaging the application into an artifact that can be run with `java -jar`.

Spring Shell adds CLI capabilities on top of a Spring application. When using the appropriate starter, the application can focus on commands and business logic instead of manually wiring startup components.

A non-Boot Spring Framework application manages contexts and dependencies differently. Do not assume that merely adding `spring-shell-starter` will make all auto-configuration and shell lifecycle mechanisms work automatically in any arbitrary Spring context. If you must integrate into an existing non-Boot application, explicitly verify the bootstrap method, required dependencies, and limitations published in the target release documentation. Unless there is a special architectural requirement, creating a new CLI with Spring Boot is usually simpler.

## 2. Creating a Project with Spring Initializr

Spring Initializr helps generate a project skeleton with the directory structure, build file, and initial entry-point class.

General workflow:

1. Open Spring Initializr at `https://start.spring.io/` or use the corresponding project creation feature in your IDE.
2. Choose Maven or Gradle according to your development team's standard.
3. Choose Java as the language and a JDK version matching your target version set.
4. Choose a compatible Spring Boot version.
5. Set Group, Artifact, Name, and Package according to the project's conventions.
6. Select the required dependencies. If Spring Shell does not appear in Initializr's dependency list, generate the project first and then add the starter according to the Spring Shell documentation.
7. Generate the project, extract it, and open the root directory in your IDE.

Example identifying metadata:

| Field | Sample Value | Meaning |
|---|---|---|
| Group | `com.example` | Organization namespace |
| Artifact | `project-cli` | Build artifact name |
| Name | `project-cli` | Application name |
| Package | `com.example.projectcli` | Root package for component scanning |
| Packaging | `Jar` | Executable Java application packaging |
| Language | `Java` | Implementation language |

The names above are only examples. In a real project, use your organization's namespace and naming conventions.

After extraction, the initial structure usually looks similar to:

```text
project-cli/
├── mvnw
├── mvnw.cmd
├── pom.xml                 # or build.gradle
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/projectcli/
    │   │       └── ProjectCliApplication.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/
```

Keep the Maven Wrapper or Gradle Wrapper in the repository so team members and CI use the same build tool version. The wrapper also ensures new machines do not need Maven or Gradle installed globally before building.

## 3. Adding the Spring Shell Starter

For a Spring Boot application, the starter dependency is the primary integration point. The commonly used artifact name is `org.springframework.shell:spring-shell-starter`. The specific version must be chosen according to the documentation for the target Spring Shell and Spring Boot release lines.

### 3.1. Declaring with Maven

In `pom.xml`, keep the Spring Boot parent selected by the project and add the Spring Shell dependency. The example below uses placeholders for versions; replace them with verified compatible versions before building:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>BOOT_COMPATIBLE_VERSION</version>
    <relativePath/>
</parent>

<properties>
    <java.version>JDK_VERSION</java.version>
    <spring-shell.version>SHELL_COMPATIBLE_VERSION</spring-shell.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
        <version>${spring-shell.version}</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The values `BOOT_COMPATIBLE_VERSION`, `JDK_VERSION`, and `SHELL_COMPATIBLE_VERSION` are illustrative placeholders, not valid Maven version numbers. Replace them with concrete values before running the build. If the project manages the Spring Shell version using a BOM or dedicated dependency management as specified by the release documentation in use, follow that configuration instead of repeating versions on individual dependencies.

If the project uses the Spring Boot parent, the Spring Boot packaging plugin version is usually already managed. You can declare the plugin in the `build` section to make how the executable JAR is created explicit:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

### 3.2. Declaring with Gradle

With Gradle, add the starter to `dependencies`. The Spring Boot plugin version needs to be compatible with the chosen platform version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'BOOT_COMPATIBLE_VERSION'
    id 'io.spring.dependency-management' version 'DEPENDENCY_MANAGEMENT_PLUGIN_VERSION'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(JDK_VERSION)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.shell:spring-shell-starter:SHELL_COMPATIBLE_VERSION'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

The strings `BOOT_COMPATIBLE_VERSION`, `DEPENDENCY_MANAGEMENT_PLUGIN_VERSION`, `JDK_VERSION`, and `SHELL_COMPATIBLE_VERSION` are also placeholders. Replace them with concrete versions according to the compatibility matrix and your project's plugin configuration. If using Gradle Kotlin DSL, the plugin and dependency declarations will use the corresponding Kotlin syntax.

Do not add multiple versions of the same Spring library simultaneously to "force" a build to pass. When the dependency tree has conflicts, identify which dependency pulls in the unwanted version and resolve it at the appropriate dependency management layer.

## 4. Creating the Spring Boot Entry Point

A minimal Spring Boot application has a class annotated with `@SpringBootApplication` that calls `SpringApplication.run(...)`.

```java
package com.example.projectcli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProjectCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProjectCliApplication.class, args);
    }
}
```

`@SpringBootApplication` combines configuration, auto-configuration, and component scanning. Place this class in the root package, above the packages containing commands, services, and repositories, so Spring can discover them within its default scan scope.

Example structure as the application starts adding commands and services:

```text
com.example.projectcli
├── ProjectCliApplication.java
├── command/
│   └── GreetingCommands.java
├── service/
│   └── GreetingService.java
└── domain/
    └── Greeting.java
```

If you place the entry-point class in a subpackage that is too deep, components in sibling or parent packages may not be scanned as expected. When necessary, you can explicitly configure `scanBasePackages`, but the first choice should be placing the entry-point class in a sensible root package.

## 5. Registering the First Command to Verify the Shell

After adding the starter and entry point, create a simple command. The following example illustrates the annotation style of modern Spring Shell versions; verify the annotation names and attributes against the version you are using.

```java
package com.example.projectcli.command;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.shell.command.annotation.ShellComponent;

@ShellComponent
public class GreetingCommands {

    @Command(command = "hello", description = "Display a greeting")
    public String hello(@Option(longNames = "name") String name) {
        return "Hello, " + name + "!";
    }
}
```

When the application starts, component scanning discovers `GreetingCommands`; Spring Shell registers the command from the declared metadata. In an interactive shell session, the user can enter:

```text
hello --name Linh
```

Expected output:

```text
Hello, Linh!
```

Some older Spring Shell release lines use different packages or annotations, such as `@ShellMethod` and `@ShellOption`. Do not copy examples verbatim from the documentation of one release line into a project using another. When the IDE cannot find an annotation or the application does not recognize a command, check the dependencies and API of the exact release before changing the source code.

This command only serves to verify three things: the Spring application starts, components are discovered, and Spring Shell registers the command. Only after that should you expand into business services, validation, prompts, and output.

## 6. Configuring the Application

Non-sensitive configuration that varies by environment can be placed in `src/main/resources/application.yml` or `application.properties`.

Example:

```yaml
spring:
  application:
    name: project-cli
```

For a CLI, subsequent configuration may include service endpoints, timeouts, profiles, log levels, or data paths. Environment-specific values should be separated from source code and provided using environment variables or an appropriate configuration mechanism at deployment time.

Do not write passwords, access tokens, private keys, or secrets directly into committed files. If the application needs to authenticate with external services, use a secret manager or an organization-approved secret-provisioning mechanism.

Only add Spring Shell configuration properties when there is a specific requirement and the property name has been confirmed in the documentation for the target version. Properties can change across release lines; avoid copying a configuration key from an old example and concluding the framework is broken when that key is ignored.

## 7. Building and Running the Application

After creating the project, verify everything sequentially from building to running.

With Maven Wrapper:

```bash
# Linux or macOS
./mvnw clean package

# Windows
mvnw.cmd clean package
```

With Gradle Wrapper:

```bash
# Linux or macOS
./gradlew clean build

# Windows
gradlew.bat clean build
```

If the build succeeds, run the executable JAR generated in the `target` directory (Maven) or `build/libs` directory (Gradle):

```bash
java -jar target/project-cli-0.0.1-SNAPSHOT.jar
```

The actual filename depends on `artifactId`, `version`, and the build configuration. When an interactive terminal is supported and the shell is enabled according to the default configuration of the version in use, the application will provide a prompt to enter commands. Try the `help` command to see registered commands and run `hello --name Linh` to test the command you just created.

If the application exits immediately, does not display a prompt, or does not accept commands, check the startup logs and review the interactive mode configuration, terminal settings, and execution behavior described in that version's documentation. Do not rush to conclude that a dependency was not loaded just because no prompt appears; environments running in an IDE, CI, or a non-interactive terminal may behave differently.

## 8. Verifying the Project After Initialization

A new project should only be considered ready once the following basic points have been checked:

| Check | Passing Indicator |
|---|---|
| JDK and build tool | Wrapper runs using the correct JDK version |
| Dependencies | Resolve cleanly with no unwanted version conflicts |
| ApplicationContext | Application starts with no bean creation errors |
| Component scanning | Spring discovers the command component |
| Command registration | Help lists the declared command |
| Command execution | Command returns the expected result for test input |
| Packaging | Produces a runnable artifact |
| Configuration | Environment values load from expected sources, with no secrets in source code |

If you want to automate verification, you can add an application context startup test and command tests using the testing API supported by your Spring Shell version. During initial setup, there must be at least one build and test run on the exact target JDK.

## 9. Common Initialization Mistakes

**Choosing Spring Shell without checking Spring Boot compatibility.** Dependencies may resolve, yet fail at runtime due to incompatible APIs or Spring versions. Confirm the compatibility matrix first and keep the dependency set consistent.

**Overriding the Spring Framework version managed by Spring Boot.** Upgrading a single Spring module independently can produce an inconsistent set of libraries. Only override when there is an explicit requirement and the entire dependency tree has been checked.

**Adding the wrong artifact or missing the starter.** A core library does not necessarily provide all of the starter's auto-configuration. Cross-check dependencies against the installation guide for the Spring Shell version in use.

**Placing the entry-point class in the wrong package.** Command components will not be discovered if they lie outside the scanning scope. Place the `@SpringBootApplication` class in the root package or configure the scan scope explicitly.

**Using annotations from a different version.** The IDE reporting that `@Command` or `@ShellComponent` cannot be found may indicate imports or APIs mismatching the dependency. Check the packages and examples for the exact release before modifying build configuration.

**Running with a different JDK than the build JDK.** The IDE may use one JDK while the terminal or CI uses another. Check `JAVA_HOME`, toolchains, and project SDK settings.

**Confusing application startup with having an interactive prompt.** A process that starts successfully is not necessarily running in interactive terminal mode. Check the launch method and terminal conditions required by the runtime.

**Putting secrets in committed configuration files.** Local configuration is convenient, but it can expose credentials. Separate secrets from the repository right from the start when designing configuration.

## 10. Recommended Initialization Sequence

You can follow this concise sequence:

1. Choose the JDK and Spring Boot release line suited to the deployment environment.
2. Check the Spring Shell release compatible with that platform set.
3. Create a Maven or Gradle project using Spring Initializr or your IDE.
4. Add the exact compatible version of `spring-shell-starter`.
5. Place the `@SpringBootApplication` class in the root package.
6. Create a test command to confirm component scanning and command registration.
7. Build, run the application, and test the command in the terminal.
8. Confirm that the configuration, artifact, and JDK match the target environment.

Once these steps are complete, the application has a foundation for CLI development. Features such as command group organization, validation, prompts, completion, error handling, exit codes, and output formatting should be added according to specific business needs, while preserving the principle of choosing APIs matching the exact target Spring Shell version.
