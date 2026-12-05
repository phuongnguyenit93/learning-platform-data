# Declaring Dependencies with Maven or Gradle

To build a command-line application with Spring Shell, a Java project needs the Spring Boot and Spring Shell libraries on the classpath. Both Maven and Gradle manage declaring, downloading, resolving versions, and including these libraries during compilation and runtime.

This lesson belongs to the **Application Initialization** chapter of Spring Shell. It guides you through selecting the appropriate starter, managing versions with a BOM, declaring dependencies in Maven or Gradle, and verifying the application after adding the libraries.

After this lesson, you will be able to:

- Identify the primary dependencies required to initialize a Spring Shell 3.x application.
- Declare `spring-shell-starter` in `pom.xml` or a Gradle build file.
- Manage Spring Shell module versions using the `spring-shell-dependencies` BOM.
- Inspect the dependency tree, build, and run the application to catch configuration errors.
- Recognize changes regarding interactive mode across Spring Shell 3.x versions.

## Components to Add to the Project

Spring Shell integrates with Spring Boot to initialize the application context, load configuration, and provide the necessary components for the command line. For a typical Spring Boot application, the core dependencies include:

| Dependency | Role |
| --- | --- |
| `org.springframework.boot:spring-boot-starter` | Provides the Spring Boot foundation and basic components for application initialization. |
| `org.springframework.shell:spring-shell-starter` | Aggregates the Spring Shell modules needed to build a shell application. |
| `org.springframework.boot:spring-boot-starter-test` | Provides testing libraries for application code and integration tests. This dependency belongs to the test configuration. |

If the project was generated from Spring Initializr with Spring Boot, `spring-boot-starter` is usually already in the configuration. In that case, the main task is adding `spring-shell-starter` and managing its version accordingly.

Do not add individual internal Spring Shell modules separately unless there is a clear need. The starter is the right starting point because it bundles the core components and helps reduce the risk of missing a required dependency.

## Managing Spring Shell Versions

Spring Shell 3.x is built on Spring Boot 3.x and requires JDK 17 as the baseline for this release line. A specific Spring Shell version is also tied to corresponding Spring Boot and Spring Framework versions. Therefore, you should choose a compatible version set rather than upgrading individual Spring libraries in isolation.

Spring Shell provides a BOM with the coordinates:

```text
org.springframework.shell:spring-shell-dependencies:<spring-shell-version>
```

A BOM (Bill of Materials) centralizes version information for Spring Shell dependencies. When you import the BOM, dependencies managed by the BOM can be declared without repeating the version on every line. This ensures Spring Shell modules use versions that have been tested together.

In the examples below, `3.x.y` is a placeholder for a released Spring Shell 3.x version. Replace it with an actual version compatible with your project's Spring Boot and JDK versions. Do not put `3.x.y` literally into your build file, as it is not a real artifact version.

## Declaring Dependencies with Maven

Maven reads project configuration from `pom.xml`. The `dependencies` section declares libraries used by the application; the `dependencyManagement` section manages dependency versions and metadata.

### Importing the Spring Shell BOM

The following example assumes the project already declares a suitable Spring Boot parent or dependency management. The Spring Shell BOM is imported to manage Spring Shell module versions:

```xml
<properties>
    <java.version>17</java.version>
    <spring-shell.version>3.x.y</spring-shell.version>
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Key parts:

1. `spring-shell.version` keeps the Spring Shell version in one place for easier upgrades.
2. `spring-shell-dependencies` is imported with `type` as `pom` and `scope` as `import`. This is how Maven imports dependency management rules from a BOM.
3. `spring-shell-starter` does not need a separate version declaration because the BOM manages its version.
4. `spring-boot-starter-test` has scope `test`, so it is only used when compiling and running tests.

When a project does not import the BOM, you can declare the version directly on `spring-shell-starter`:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
    <version>${spring-shell.version}</version>
</dependency>
```

Choose one clear version management strategy. If you have imported the BOM, do not repeat the same version on individual Spring Shell dependencies unless you intentionally want to override a version.

### Building and Verifying with Maven

With the Maven Wrapper included in the project, you can run the following commands from the directory containing `pom.xml`:

```bash
# Show dependencies belonging to Spring Shell
./mvnw dependency:tree -Dincludes=org.springframework.shell

# Compile, run tests, and package
./mvnw clean package

# Run the application in the development environment
./mvnw spring-boot:run
```

`dependency:tree` shows which starter and Spring Shell modules are pulled in through transitive dependencies. If your project runs on Windows, you can run `mvnw.cmd` instead of `./mvnw`. The `spring-boot:run` command requires the project to have the Spring Boot Maven Plugin configured.

## Declaring Dependencies with Gradle

Gradle declares libraries in the `dependencies` block. For libraries needed by application code at both compile time and runtime, the standard configuration is `implementation`. You can import the BOM using `platform(...)` for centralized version management.

### Gradle Groovy DSL

In `build.gradle`:

```groovy
dependencies {
    implementation platform("org.springframework.shell:spring-shell-dependencies:3.x.y")

    implementation "org.springframework.boot:spring-boot-starter"
    implementation "org.springframework.shell:spring-shell-starter"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
}
```

### Gradle Kotlin DSL

In `build.gradle.kts`:

```kotlin
dependencies {
    implementation(platform("org.springframework.shell:spring-shell-dependencies:3.x.y"))

    implementation("org.springframework.boot:spring-boot-starter")
    implementation("org.springframework.shell:spring-shell-starter")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

In both DSLs, `platform(...)` brings the BOM into Gradle's dependency graph. Spring Shell dependencies have their versions managed by the BOM, so there is no need to add a separate version to `spring-shell-starter`.

If you are not using a BOM, you can specify the version directly:

```kotlin
dependencies {
    implementation("org.springframework.shell:spring-shell-starter:3.x.y")
}
```

As with Maven, replace `3.x.y` with a real version and maintain the same version management strategy across the entire project.

### Building and Verifying with Gradle

With the Gradle Wrapper available, run commands from the directory containing `build.gradle` or `build.gradle.kts`:

```bash
# View the dependency tree of the runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# See why a specific Spring Shell version was selected
./gradlew dependencyInsight --dependency spring-shell-starter --configuration runtimeClasspath

# Build and run tests
./gradlew clean build

# Run the application in the development environment
./gradlew bootRun
```

`dependencyInsight` is helpful when multiple transitive dependencies request different versions. The `bootRun` task requires the project to have the Spring Boot Gradle Plugin configured. On Windows, use `gradlew.bat`.

## Choosing the Right Configuration

| Criterion | Maven | Gradle |
| --- | --- | --- |
| Configuration file | `pom.xml` | `build.gradle` or `build.gradle.kts` |
| Library declaration | `dependency` element in `dependencies` | `implementation(...)` in `dependencies` |
| BOM import | `dependencyManagement` with `type=pom`, `scope=import` | `platform(...)` or the corresponding dependency management plugin |
| Dependency inspection | `dependency:tree` | `dependencies`, `dependencyInsight` |
| Common build | `./mvnw clean package` | `./gradlew clean build` |

Both tools share the goal of creating a consistent classpath for the project. Choosing Maven or Gradle usually depends on the tool your team already uses, the existing build structure, and the degree of customization needed.

## Running the Application After Adding Dependencies

Once dependencies resolve successfully, Spring Boot can create the application context and Spring Shell registers the shell components. You can package the application into an executable JAR and invoke the built-in `help` command to verify:

```bash
# Maven: after packaging
java -jar target/<app-name>.jar help

# Gradle: after building
java -jar build/libs/<app-name>.jar help
```

The actual JAR filename depends on `artifactId`, `version`, and the project's archive configuration. If the application starts up successfully and displays the list of built-in commands, the core dependencies have been loaded. Even before any custom application commands exist, the list can still contain Spring Shell's built-in commands.

### Interactive Mode in Spring Shell 3.x

When initializing the application, it is important to distinguish single-command execution mode from the interactive REPL. A REPL (Read-Eval-Print Loop) reads commands from the terminal, executes them, and displays results within the same session.

Spring Shell 3.x has a change in defaults between minor branches:

- Up through the 3.2.x line, shell runners are enabled by default.
- Starting in the 3.3.x line, `NonInteractiveShellRunner` is enabled by default; to open a REPL, you need to enable `InteractiveShellRunner`.

To enable interactive mode in the 3.3.x line, add configuration to `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

When running `java -jar <file.jar>` in a terminal, the application can display a prompt for the user to enter multiple commands. When passing a command name after the JAR filename, such as `java -jar <file.jar> help`, the application executes in non-interactive mode and then exits.

In automated tests, do not enable the interactive REPL if the test only needs to initialize the application context or invoke a command non-interactively. If an integration test hangs or does not terminate, check which runners are enabled and review the test profile configuration before concluding that dependencies are broken.

## Common Dependency Declaration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `spring-shell-starter` not found | Incorrect group ID, artifact ID, or unreleased version. | Check the `org.springframework.shell:spring-shell-starter` coordinates and version in the BOM. |
| Maven reports missing version | Dependency is not managed by a BOM and has no direct version. | Import `spring-shell-dependencies` or declare a version for the dependency. |
| Gradle cannot resolve version | BOM not imported with `platform(...)` or direct version missing. | Check the `dependencies` block and BOM coordinates. |
| Spring Boot or Java compatibility error | Selected Spring Shell, Spring Boot, or JDK are not from a compatible set. | Consult the documentation and release notes for the intended Spring Shell version. |
| Multiple Spring Shell versions in dependency tree | Transitive dependency pulls in another version or project overrides the version. | Use `dependency:tree` or `dependencyInsight` to identify the source and adjust the BOM/constraint. |
| Application runs single commands but shows no prompt | Interactive runner is not enabled in the 3.3.x branch. | Check `spring.shell.interactive.enabled` and runtime environment configuration. |
| Integration test never finishes | Interactive runner is enabled in the test environment or test initializes the shell inappropriately. | Separate test configuration and disable the REPL when tests do not require an interactive terminal. |

## Recommended Practice Workflow

When creating a new Spring Shell project, you can follow this sequence:

1. Identify the JDK version and Spring Boot version used by the project.
2. Select a Spring Shell 3.x version compatible with that platform set.
3. Add `spring-shell-starter` and import the `spring-shell-dependencies` BOM in Maven or Gradle.
4. Sync dependencies and inspect the dependency tree to confirm the exact versions selected.
5. Build the application, then run the JAR with the `help` command to verify initialization.
6. If a REPL is needed, check the interactive runner configuration for the Spring Shell branch in use.
7. Keep test configuration non-interactive so automated tests run and terminate reliably.

Declaring dependencies is the first step for Spring Shell to participate in the application context. Once the starter and BOM are properly configured, the project can use the APIs for declaring commands, handling input, help, and auto-completion in subsequent lessons.

## References

- [Spring Shell 3.3 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): examples of Maven/Gradle dependency declarations, BOM, and interactive runner configuration.
- [Spring Shell Reference Documentation](https://docs.spring.io/spring-shell/reference/): reference documentation and guides by Spring Shell version.
