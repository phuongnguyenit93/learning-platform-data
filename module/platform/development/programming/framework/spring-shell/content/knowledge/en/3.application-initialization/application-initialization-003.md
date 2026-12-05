# Choosing Starters and Terminal Modules Based on Real Needs

Spring Shell provides modules and starters to build command-line applications following the Spring model. Starters help you quickly add commonly used components; individual modules let you choose how to integrate Spring Boot, how to read commands from the terminal, and which interactive features to include. Selecting the right dependencies from the start gives the application everything it needs without pulling in unused native libraries or terminal components.

A CLI application might only need to accept a single command, process data, and return an exit code for a calling script. Another application might require an interactive prompt, command history, Tab auto-completion, colors, tables, and a terminal UI. These two scenarios have different runtime requirements. Therefore, when choosing a starter, first determine what environment the application runs in and how users interact with it.

## 1. Distinguishing Starters, Modules, and Terminal Providers

These three concepts are related, yet they solve different problems:

- **Starter** is a dependency that aggregates commonly used modules and configurations to quickly start a specific type of application. In a Spring Boot project, a starter also brings in auto-configuration integration.
- **Module** contains a specific group of APIs or functionality. You can add modules directly when you need custom configuration or are not using Spring Boot.
- **Terminal provider** is the implementation JLine uses to communicate with the operating system terminal. The provider affects how the terminal is accessed and which native libraries are required at runtime.

A starter is not a type of terminal. For example, `spring-shell-starter-jansi` both pulls in the basic Spring Shell starter and adds JLine integration along with the Jansi provider. When selecting dependencies, examine both the functionality a starter provides and the libraries it brings in.

## 2. Spring Shell Starters

The Spring Shell Reference Documentation lists the following starters:

| Artifact | Role | When to Choose |
|---|---|---|
| `spring-shell-starter` | Core Spring Shell modules | Spring Boot application needing basic commands and shell using the standard JDK console |
| `spring-shell-starter-jansi` | Basic starter with JLine Jansi provider | Need a JLine-based shell and the Jansi provider |
| `spring-shell-starter-jni` | Basic starter with JLine JNI provider | Deployment environment has chosen the JNI provider and meets its native requirements |
| `spring-shell-starter-jna` | Basic starter with JLine JNA provider | Deployment environment has chosen the JNA provider |
| `spring-shell-starter-ffm` | Basic starter with JLine FFM provider | Want to use the Foreign Function and Memory API and have JDK 22 or later |
| `spring-shell-starter-test` | Testing support for Spring Shell applications | Used in test scope to test commands and shell interactions |

Spring Shell starters include `spring-boot-starter`; once you use a Spring Shell starter, you do not need to declare `spring-boot-starter` separately just for the core Spring Boot foundation. Inspect the dependency tree to see which artifacts a starter brings in.

### Basic Starter

For a Spring Boot application that only needs to receive commands and execute business logic, you can start with `spring-shell-starter`:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
</dependency>
```

In Spring Shell 4, the core module no longer depends on Spring Boot or JLine. Core provides the Spring Shell API and runtime; `spring-shell-core-autoconfigure` handles auto-configuration with Spring Boot. The basic starter places the components needed for a Boot application on the classpath.

If the shell only needs to read commands, output text, and does not need command history, completion, or rich text formatting, the standard JDK console may be sufficient. This approach also reduces the number of dependencies related to native terminals.

### Starters with JLine

When an application needs a richer interactive experience, choose a starter paired with a JLine provider, for example:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter-jansi</artifactId>
</dependency>
```

The `jansi`, `jni`, `jna`, and `ffm` starters add their respective providers for JLine. Choose one provider suited to your JDK, operating system, and application packaging method. Do not add multiple provider starters simultaneously without an explicit reason; JLine detects providers on the classpath and selects the terminal implementation to use.

JLine is useful when the CLI needs command history, auto-completion, cursor control, colors, table rendering, or interactive terminal components. If you need an advanced terminal UI, also check the `spring-shell-jline` module and the TUI APIs offered by the Spring Shell version you are using.

### Test Starter

Add `spring-shell-starter-test` in test scope to get Spring Shell testing utilities:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

This dependency is for testing, not a terminal provider for production applications. Use it to verify commands, inputs, outputs, and required interactions in automated tests.

## 3. Understanding the Core Modules

When using a starter, Maven or Gradle pulls in the related modules automatically. When not using Spring Boot or when fine-grained dependency control is needed, you can declare modules directly.

| Module | Primary Responsibility | Selection Notes |
|---|---|---|
| `spring-shell-core` | Core APIs, command model, and shell runtime | Does not automatically bring in Spring Boot or JLine in the 4.x line |
| `spring-shell-core-autoconfigure` | Auto-configuration to integrate Spring Shell with Spring Boot | Needed for Boot applications assembling modules manually instead of using a starter |
| `spring-shell-jline` | JLine integration, JLine-based runner, and related terminal components | Add when JLine features are needed; not required just because the app has commands |
| `spring-shell-test` and related test modules | Support for testing commands and shell applications | Use only on the test classpath when corresponding testing capabilities are needed |

High-level diagram for a Spring Boot application:

```text
                    Spring Boot Application
                             |
               +-------------+-------------+
               |                           |
      spring-shell-starter       JLine provider starter
               |                           |
       core-autoconfigure        spring-shell-starter
               |                           |
         spring-shell-core        spring-shell-jline
                                           |
                                 JLine terminal provider
```

The diagram illustrates functional relationships; the dependency tree of each specific version is the authoritative reference for determining the exact resolved artifacts.

### Module Structure Changes in Spring Shell 4

When upgrading from Spring Shell 3 to 4, do not copy the old module list as-is. The Migration Guide describes the following changes:

| Structure in 3.x | Structure in 4.x |
|---|---|
| `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` |
| `spring-shell-standard` and `spring-shell-standard-commands` | Merged into `spring-shell-core` |
| `spring-shell-table` | Merged into `spring-shell-jline` |
| `spring-shell-core` depends on JLine | Core no longer depends on JLine; add `spring-shell-jline` if JLine is needed |

Spring Shell 4 is based on Spring Framework 7; Spring Boot support requires Spring Boot 4 or higher. Check Spring Boot, Spring Framework, and JDK compatibility before upgrading. If the application is still on Spring Shell 3, follow the documentation and BOM for the 3.x branch instead of directly applying the 4.x dependency structure.

## 4. Choosing a Terminal Runner Before Choosing a Provider

Terminal providers and shell runners are two separate layers. The runner determines how Spring Shell reads and executes a session; the provider is what JLine uses to communicate with the terminal.

Spring Shell 4 has three main runners:

| Runner | How It Works | Use Case |
|---|---|---|
| `SystemShellRunner` | Interactive shell based on the JDK's `java.io.Console` | Simple CLI without needing advanced JLine features |
| `JLineShellRunner` | Interactive shell based on JLine | Needs history, completion, rich text, or terminal UI |
| `NonInteractiveShellRunner` | Runs a command and exits without opening an interactive prompt | Scripts, automation, pipelines, and scheduled jobs |

`SystemShellRunner` can run without additional terminal dependencies, though it does not provide advanced features such as command history, Tab completion, and rich text formatting. `JLineShellRunner` requires `spring-shell-jline`. With Spring Boot, an appropriate JLine provider starter can configure the runner for the application. If building an application context manually or without Boot, you must configure the corresponding runner yourself.

Spring Shell 4 runs in interactive mode by default. To switch to non-interactive mode, you can set:

```properties
spring.shell.interactive.enabled=false
```

In this mode, the application executes the command passed at startup and exits. Design commands for scripts following the principles of receiving all required data via arguments/options, writing structured output if needed, and returning appropriate exit codes. Do not require the caller to enter additional input via prompts in an automated job.

## 5. Choosing a JLine Terminal Provider

JLine can use native code to access and understand the active terminal environment. The traditional `jansi`, `jni`, and `jna` providers target the same group of terminal capabilities; Spring Shell starters let you pick a specific provider.

| Provider | Starter | Considerations |
|---|---|---|
| Jansi | `spring-shell-starter-jansi` | A JLine provider option supported by Spring Shell; verify behavior on the target terminal and OS |
| JNI | `spring-shell-starter-jni` | Need to verify native libraries and library loading in the deployment environment |
| JNA | `spring-shell-starter-jna` | Need to verify native libraries and packaging behavior on the target OS |
| FFM | `spring-shell-starter-ffm` | Requires JDK 22 or later and native access configuration |

No single provider is optimal for every operating system and packaging model. Decide based on the production JDK, target OS, artifact distribution format, runtime security constraints, and real terminal testing results. Native libraries can behave differently between a developer workstation and a deployment target.

### Special Note on FFM

The Foreign Function and Memory API (FFM) is a JDK API for interacting with native code. Spring Shell provides the `spring-shell-starter-ffm` starter, but this provider requires JDK 22 or higher. At runtime, JLine may require enabling native access:

```bash
java --enable-native-access=ALL-UNNAMED -jar target/cli-app.jar
```

You can set the corresponding attribute in the executable JAR's manifest:

```text
Enable-Native-Access: ALL-UNNAMED
```

Do not pick FFM just because its name sounds newer. Check the JDK version on every machine running the application, native access policies, JVM warnings, and packaging setup. If the environment still runs a JDK older than 22, the FFM starter is unsuitable.

## 6. Configuration Examples by Requirement

### Spring Boot Application with Basic Shell

Declare the basic starter when the application only needs commands and standard console:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
</dependency>
```

### Interactive Application with JLine

Replace the basic starter with a provider starter. The following example uses Jansi:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter-jansi</artifactId>
</dependency>
```

If switching to JNI, JNA, or FFM, replace the starter artifact with the corresponding provider and check that provider's runtime requirements. Do not declare both the basic starter and a provider starter at the same time just to get two entries for the same dependency; the provider starter already includes the basic starter.

### Non-Spring Boot Application

For an application creating its own Spring context, you can declare `spring-shell-core` and configure command discovery using `@EnableCommand`. If a JLine-based runner is needed, add `spring-shell-jline` along with a suitable JLine provider and configure `JLineShellRunner`. Assembling modules this way requires you to take responsibility for wiring beans and compatible versions.

### Maven Project Using BOM

It is best practice to manage Spring Shell module versions consistently with the BOM. The example below uses version `4.0.4`, which was released at the time of writing; update it to the stable release and compatibility matrix selected by your project:

```xml
<properties>
    <spring-shell.version>4.0.4</spring-shell.version>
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
        <artifactId>spring-shell-starter-jansi</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This example assumes the project already manages a compatible Spring Boot version via a parent or Spring Boot BOM. Spring Shell starters already import `spring-boot-starter`, so there is no need to add that dependency again solely for basic auto-configuration.

### Gradle Project Using BOM

```groovy
dependencies {
    implementation(platform("org.springframework.shell:spring-shell-dependencies:4.0.4"))
    implementation("org.springframework.shell:spring-shell-starter-jansi")

    testImplementation("org.springframework.shell:spring-shell-starter-test")
}
```

If using the Spring Dependency Management plugin or Spring Boot plugin to manage BOMs, make sure there is only one clear source of version management. Avoid declaring individual versions on specific Spring Shell modules, as doing so can create a classpath with mismatched artifact versions.

## 7. Verifying Selected Dependencies

The build file shows the requested dependencies; the dependency tree shows the actual artifacts and versions present on the classpath. After adding a starter, inspect both Spring Shell and JLine.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell,org.jline
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-shell-jline --configuration runtimeClasspath
```

Compare the output against your requirements:

- Using `spring-shell-starter` without needing JLine: verify that no JLine provider was pulled in unexpectedly.
- Using `jansi`, `jni`, `jna`, or `ffm` starter: confirm that `spring-shell-jline` and the corresponding provider appear on the runtime classpath.
- Using `spring-shell-starter-test`: confirm that test dependencies are not packaged into the production artifact.
- Using multiple starters: locate duplicate or conflicting dependencies and keep only intentional choices.

## 8. Testing in a Production-Like Environment

A CLI application can behave differently when executed in an IDE, a real terminal, a container, or a pipeline. After a successful build, test the following scenarios:

1. **Interactive startup:** run the JAR in the target terminal, enter commands, and check the prompt and exit behavior.
2. **History and completion:** if using JLine, run multiple commands, press arrow keys and Tab to verify history and completion.
3. **Terminal output:** check colors, tables, Unicode characters, and column alignment in the target terminal.
4. **Script mode:** disable interactive mode, pass a command via startup arguments, and confirm the program exits promptly.
5. **Exit code:** run a succeeding command and a failing command from a shell script or CI to verify the exit code returned by the process.
6. **Packaging:** check that the actual JAR or image contains the required provider and native libraries; do not verify only against the IDE classpath.
7. **Automated testing:** use `spring-shell-starter-test` to verify command behavior without relying on manual keyboard input.

In particular, when using a native provider, test on the operating system and CPU architecture to which the application will be distributed. Successful testing on a developer machine does not guarantee native libraries can load in a container or on end-user machines.

## 9. Quick Selection Flow

```mermaid
flowchart TD
    A[Spring Shell Application] --> B{Using Spring Boot?}
    B -->|No| C[Choose spring-shell-core]
    C --> D{Need JLine?}
    D -->|No| E[Use JDK Console-based runner]
    D -->|Yes| F[Add spring-shell-jline and provider]
    B -->|Yes| G{Need advanced interactive features?}
    G -->|No| H[spring-shell-starter]
    G -->|Yes| I{JDK 22 or higher?}
    I -->|Yes and need FFM| J[spring-shell-starter-ffm]
    I -->|No or FFM not needed| K[Choose one starter: jansi / jni / jna]
    H --> L[Inspect dependency tree and test run]
    E --> L
    F --> L
    J --> L
    K --> L
    L --> M[Add spring-shell-starter-test in test if needed]
```

This flow is a starting point. If the application must run both interactively and in automation, select the mode at launch time and design commands to work properly in each mode. JLine is not required simply because an application supports script execution.

## 10. Hands-On Exercise

You need to build two applications based on Spring Shell 4:

- **Application A:** an internal tool running in employees' terminals. Users enter multiple commands and need history, Tab completion, colors, and result tables.
- **Application B:** a CLI running in CI. The pipeline passes a command and arguments at startup, reads output, checks the exit code, and proceeds to the next step. The CI environment uses JDK 17.

Complete the following:

1. Select the starter and modules for Application A. Explain why the standard JDK console does not fully meet the requirements.
2. Select the starter and runner for Application B. Specify how to disable interactive mode and how to pass commands.
3. State why `spring-shell-starter-ffm` is not chosen for Application B on JDK 17.
4. Add `spring-shell-starter-test` to the test classpath of both applications and write one passing command test and one failing command test.
5. Run the dependency tree and record the resolved Spring Shell and JLine artifacts.
6. Test running Application A's JAR in the target terminal; run Application B in a script and verify the exit code.

**Deliverables:** a dependency decision table for both applications, configured build files, dependency trees, test results, and an explanation of the runtime constraints considered.

## 11. Pre-Packaging Checklist

- [ ] Determined whether the application uses Spring Boot or creates its own Spring context.
- [ ] Selected the runner based on requirements: standard console, JLine, or non-interactive.
- [ ] If using JLine, selected one provider suited to the target JDK and operating system.
- [ ] If using FFM, runtime is JDK 22+ and native access is configured.
- [ ] Verified module structure matches the Spring Shell version in use.
- [ ] Spring Shell artifacts have versions managed consistently via a BOM or dependency management.
- [ ] `spring-shell-starter-test` is only on the test classpath.
- [ ] Dependency tree contains no unexpected providers or modules.
- [ ] Tested interactive mode, script mode, output, completion, and exit codes per product requirements.
- [ ] Verified the JAR/container in a production-like environment.

## References

- [Spring Shell Reference Documentation — Building](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell Reference Documentation — Getting Started](https://docs.spring.io/spring-shell/reference/getting-started.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell on Maven Central](https://central.sonatype.com/namespace/org.springframework.shell)
