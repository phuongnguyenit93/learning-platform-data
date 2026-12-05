# Core Modules, Terminal Integration, Auto-Configuration, and Testing

Spring Shell brings a command-line application model into the Spring ecosystem. Instead of manually reading lines from `System.in`, tokenizing input, converting argument types, and managing an input loop, an application can declare commands as Spring beans. The framework handles registration, parsing, command invocation, terminal input, and writing output to the screen.

To organize a maintainable Spring Shell application, you need to understand four interconnected parts: the core command-processing module, the terminal integration layer, Spring Boot auto-configuration, and the testing toolkit. These parts also changed significantly between 3.x and 4.x, so version selection and dependency configuration should be decided together.

## 1. Versions and Compatibility

Spring Shell follows the corresponding Spring Framework and Spring Boot generations. The Spring Shell 4 line is built on Spring Framework 7 and requires Spring Boot 4 or higher when integrated with Spring Boot. Projects still using Spring Boot 3 should continue selecting the Spring Shell 3.4.x line compatible with their Boot version. Do not upgrade Spring Shell alone to 4.x while the application remains on Boot 3.

At the time this lesson was updated, the official documentation lists Spring Shell 4.0.4 and 3.4.3 among stable releases. Before upgrading, check the release page and compatibility matrix for your exact version rather than copying version numbers from another project.

Notable changes when moving from 3.x to 4.x:

| Area | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Spring Boot integration | Core components remained coupled to Boot integration | `spring-shell-core` is independent of Spring Boot; Boot apps use a starter or `spring-shell-core-autoconfigure` |
| Terminal | JLine was more tightly coupled to the older module structure | `spring-shell-core` does not depend on JLine; add `spring-shell-jline` if a JLine terminal is needed |
| Command annotations | New annotations existed; legacy annotations were retained during transition | `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related legacy annotations were removed; use `@Component`, `@Command`, `@Argument`, `@Option` |
| Built-in command modules | Separate modules such as `spring-shell-standard` and `spring-shell-standard-commands` | These modules were merged into `spring-shell-core` |
| Tables and terminal UI | Separate `spring-shell-table` module | Table support moved into `spring-shell-jline` |
| Auto-configuration | Module named `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` |

When upgrading, bring the application to the latest patch release of the 3.4.x line first, address deprecated API warnings, and only then move dependencies and source code to 4.x. Beyond changing annotations, audit package imports, terminal configuration, the table module, test annotations, and native image builds.

## 2. Core Modules and Responsibilities

Spring Shell is split into modules so an application only pulls in the capabilities it uses. The module names below describe the 4.x organization.

| Module or Starter | Responsibility | When Needed |
|---|---|---|
| `spring-shell-core` | Command model, command parser, command registry, execution context, exit status, and core APIs | Foundational component of every Spring Shell application |
| `spring-shell-jline` | JLine integration: line reading, line editing, history, completion suggestions, highlighting, and terminal UI components | When a rich interactive REPL experience is needed |
| `spring-shell-core-autoconfigure` | Creates beans needed for the command registry, shell runner, standard commands, and Spring Shell configuration | When integrating the core module with Spring Boot without a convenience starter |
| `spring-shell-test` | Testing APIs such as `ShellTestClient`, `ShellScreen`, `ShellAssertions`, and `ShellInputProvider` | When testing commands and terminal interactions |
| `spring-shell-test-autoconfigure` | Supports setting up the Spring context for testing, including the `@ShellTest` annotation | When writing Spring Shell tests in the Spring Boot style |
| `spring-shell-starter` | Starter bundling basic dependencies for creating a Spring Shell application | Convenient default for Spring Boot applications |
| `spring-shell-starter-jansi`, `spring-shell-starter-jni`, `spring-shell-starter-jna`, `spring-shell-starter-ffm` | Starters selecting the corresponding JLine terminal provider | When choosing how JLine accesses the terminal per deployment environment |
| `spring-shell-starter-test` | Starter providing dependencies for testing | When writing tests for an application using a Spring Shell starter |

A key aspect of the 4.x design is that `spring-shell-core` does not require Spring Boot or JLine. An application can use the core API with `java.io.Console`; add auto-configuration or a starter when Spring Boot is needed, and add `spring-shell-jline` or an appropriate provider starter when a JLine-based terminal experience is required.

Spring Shell starters already bring `spring-boot-starter` into the dependency graph. Therefore, when using a Spring Shell starter, you generally do not need to declare `spring-boot-starter` separately just to bootstrap the application.

## 3. Command Processing Architecture

A shell session receives input from the keyboard or from process arguments. `ShellRunner` coordinates the execution mode, `CommandParser` parses the syntax, and `CommandRegistry` provides the list of registered commands. The framework then converts argument values to Java types, invokes the command method or `Command` object, and sends the result to terminal output.

```mermaid
flowchart TD
    A[User or process arguments] --> B[Terminal and input provider]
    B --> C[ShellRunner]
    C --> D[CommandParser]
    D <--> E[CommandRegistry]
    D --> F[Command target]
    F --> G[Services and application business logic]
    G --> F
    F --> H[Result and execution status]
    H --> I[Output writer and terminal]
```

Each component handles distinct responsibilities:

- **Terminal and input provider** reads characters, command lines, or data supplied by scripts. The provider determines how the program interacts with the operating system's terminal.
- **`ShellRunner`** runs the interactive loop or executes commands in non-interactive mode. Each application context has only one active `ShellRunner`.
- **`CommandParser`** extracts the command name, subcommands, options, and arguments; applies quoting rules; performs type conversion; and prepares data for the command target.
- **`CommandRegistry`** stores the set of commands callable by the application. The default registry is populated from command beans in the Spring context and can be customized or updated dynamically.
- **Command target** is an annotated method or a bean implementing the `Command` API. This layer should delegate calls to services rather than containing all business logic itself.
- **Output writer and terminal** displays results. For annotated commands, the method's return value is written to output; for programmatic commands, output can be written through `CommandContext.outputWriter()`.

This separation keeps commands from managing the terminal directly. The same business logic can be invoked from an interactive shell, a one-off script command, or automated tests.

### 3.1. Two Ways to Register Commands

The annotation model fits most applications. Place command methods inside a Spring bean, then use `@Command` to declare the name and description. In a Spring Boot application, auto-configuration handles registering command beans automatically.

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Component
class GreetingCommands {

    @Command(name = "greet", description = "Greet a user", group = "Greetings")
    public String greet(
            @Argument(index = 0, description = "User name", defaultValue = "friend") String name,
            @Option(shortName = 's', longName = "suffix", description = "Greeting suffix", defaultValue = "!") String suffix) {
        return "Hello " + name + suffix;
    }
}
```

Users can invoke:

```text
shell:> greet
Hello friend!

shell:> greet Lan --suffix=!!!
Hello Lan!!!
```

`@Argument` describes positional values, whereas `@Option` describes named values. Options can be passed as `--key=value`, `--key value`, `-k=value`, or `-k value`. When a value contains spaces, wrap it in single or double quotes. Prefer named options for parameters that are easy to confuse or whose order might change.

For Spring applications not using Spring Boot, place `@EnableCommand` on a configuration class to enable registration of classes containing `@Command` methods. In a Spring Boot application using auto-configuration, you do not need to add this annotation.

The programmatic model fits when commands are generated dynamically, require custom registration logic, or do not fit annotated methods:

```java
@Bean
Command statusCommand() {
    return Command.builder()
            .name("status")
            .execute(context -> {
                context.outputWriter().println("Application is ready.");
            });
}
```

Choose a model according to each command's needs. For typical commands, annotations keep code readable; for commands needing low-level execution control, a `Command` bean allows more direct customization.

## 4. Terminal Integration with JLine

A terminal is not just a place to print text. An interactive application needs to handle the cursor, arrow keys, backspace/delete keys, command history, ANSI colors, screen dimensions, and terminal signals. Implementing all of these behaviors directly with `System.in` and `System.out` easily leads to discrepancies across Windows, Linux, macOS, IDE-integrated terminals, and CI environments.

JLine provides the abstraction layer for Spring Shell to work with terminals. When JLine is on the classpath, Spring Shell can use `JLineShellRunner`, `LineReader`, parsers, completers, and highlighters. The interactive experience can include:

- Editing command lines with navigation and deletion keys.
- Storing and browsing command history.
- Completing command names, options, and valid values when the user presses Tab.
- Highlighting syntax or components of the command line.
- Rendering prompts and interactive terminal interfaces.
- Using TUI components to build selections, forms, or multi-step interactive flows.

Spring Shell provides starters for selecting the JLine provider:

| Starter | Provider |
|---|---|
| `spring-shell-starter-jansi` | JLine Jansi |
| `spring-shell-starter-jni` | JLine JNI |
| `spring-shell-starter-jna` | JLine JNA |
| `spring-shell-starter-ffm` | JLine FFM |

These providers share the same goal but differ in how they access native capabilities and their environment requirements. FFM uses the Foreign Function and Memory API and requires JDK 22 or higher. When using this provider, you may need to grant native access to the JVM with the `--enable-native-access=ALL-UNNAMED` option. Choose a provider based on your JDK, operating system, and actual application packaging.

If an application does not include JLine, Spring Shell 4 can use `SystemShellRunner` with `java.io.Console`. With a JLine starter, interactive mode uses `JLineShellRunner`. You can customize the prompt via `PromptProvider` or adjust terminal settings via `TerminalCustomizer` when your application's requirements go beyond the defaults.

## 5. Auto-Configuration and Application Configuration

In a Spring Boot application, starters let Spring Shell automatically create foundational beans. When the application starts, auto-configuration sets up the command registry, parser, shell runner, standard commands, and related properties. An `ApplicationRunner` named `springShellApplicationRunner` invokes the selected shell runner.

Example Maven dependencies for an application using Spring Shell 4.0.4:

```xml
<properties>
    <spring-shell.version>4.0.4</spring-shell.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
        <version>${spring-shell.version}</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter-test</artifactId>
        <version>${spring-shell.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If you want to select a specific JLine provider, use the starter matching your environment instead of the basic starter. Keep all Spring Shell dependencies on the same version to avoid loading incompatible APIs.

The Spring Boot entry-point class can keep its standard structure:

```java
@SpringBootApplication
public class ShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShellApplication.class, args);
    }
}
```

Command beans within component-scanned packages are registered automatically. Standard commands such as `help`, `clear`, `version`, and `script` are also configured via auto-configuration; each command can be enabled or disabled with its corresponding property.

Example configuration in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    debug:
      enabled: false
    command:
      help:
        enabled: true
      clear:
        enabled: true
      version:
        enabled: true
      script:
        enabled: true
```

Commonly used properties:

| Property | Effect |
|---|---|
| `spring.shell.interactive.enabled` | Selects interactive or non-interactive shell; defaults to `true` |
| `spring.shell.debug.enabled` | Enables debug information, including stack traces when commands fail in interactive mode |
| `spring.shell.command.help.enabled` | Enables or disables the `help` command |
| `spring.shell.command.clear.enabled` | Enables or disables the `clear` command |
| `spring.shell.command.version.enabled` | Enables or disables the `version` command |
| `spring.shell.command.script.enabled` | Enables or disables the `script` command |

In interactive mode, users enter multiple commands sequentially until exiting. In non-interactive mode, the application receives a command from process arguments, executes it, and terminates. This mode suits cron jobs, CI/CD pipelines, deployment scripts, and automated tasks:

```bash
java -jar catalog-cli.jar --spring.shell.interactive.enabled=false greet Lan
```

Do not leave the application waiting at an interactive prompt in an automated pipeline. Set `spring.shell.interactive.enabled=false` for batch runs or end-to-end tests that execute a command from process arguments.

## 6. Testing Spring Shell Applications

Command testing needs to verify both business logic and how users interact with the shell. Divide tests into layers:

1. **Service unit tests** verify business rules, data access, and error handling without starting a terminal.
2. **Command tests** verify command names, option/argument parsing, type conversion, error messages, and displayed output.
3. **Interactive tests** verify prompts, history, follow-up input, control keys, and screen updates.
4. **End-to-end tests** start the application as a process to verify configuration, dependencies, and command invocation from process arguments.

Spring Shell provides `ShellTestClient` to send commands and read screen contents. `ShellScreen` represents the display output, while `ShellAssertions` provides assertions for that content. `@ShellTest` sets up the test context for a Spring Boot application.

Example test for the `greet` command:

```java
@ShellTest
@ContextConfiguration(classes = ShellApplication.class)
class GreetingCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void greetsTheGivenName() throws Exception {
        ShellScreen screen = client.sendCommand("greet Lan --suffix=?");

        ShellAssertions.assertThat(screen).containsText("Hello Lan?");
    }
}
```

`ShellTestClient` also helps test non-existent commands and invalid input cases. For commands that read additional input during execution, use `ShellInputProvider` to pre-supply input rather than waiting for interactive typing.

For interactive tests, create an interactive session, send key sequences or commands, and wait for the screen to reach the expected state. You can use Awaitility to await results because terminal screen updates may occur asynchronously. When asserting, prefer checking visible text content over comparing full ANSI escape sequences, as terminal formatting can vary across operating systems and providers.

End-to-end tests can use Spring Boot's `@SpringBootTest` and `OutputCaptureExtension`. Disable interactive mode so the process does not wait for input:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        useMainMethod = SpringBootTest.UseMainMethod.ALWAYS,
        classes = ShellApplication.class,
        properties = "spring.shell.interactive.enabled=false",
        args = "greet Lan")
@ExtendWith(OutputCaptureExtension.class)
class ShellApplicationEndToEndTests {

    @Test
    void printsTheCommandOutput(CapturedOutput output) {
        assertThat(output).contains("Hello Lan!");
    }
}
```

Do not use end-to-end tests for every scenario. `ShellTestClient` is more convenient when testing multiple commands in the same test class; end-to-end tests are suited for verifying that the application actually boots and receives process arguments properly.

## 7. Common Issues and How to Resolve Them

| Symptom | Common Cause | How to Check or Fix |
|---|---|---|
| Command does not appear in `help` | Command class is not a Spring bean, is outside component scan, or is excluded by `excludeFilters` | Check `@Component`, package scanning, and command registration configuration |
| Non-Boot Spring app does not detect annotated commands | Command target registration is not enabled | Add `@EnableCommand` on a configuration class |
| No command history or completion | JLine/provider is missing from the classpath or the starter is unsuitable | Check the JLine dependency and choose an appropriate provider starter |
| Tests hang waiting for input | Shell is still running in interactive mode | Set `spring.shell.interactive.enabled=false` for tests running from process arguments |
| Value containing spaces is split into multiple arguments | Value is not enclosed in quotes | Wrap the value in single or double quotes |
| Command works on dev machine but fails in CI | Differences in terminal, native permissions, or JDK | Check the provider, TTY, JDK version, and native access permissions |
| Fails to compile after upgrading to 4.x | Still using legacy annotations or old package imports | Switch to `@Command`, `@Argument`, `@Option`, and update packages per the 4.x API |
| Boot 3 app hits compatibility errors with Shell 4 | Selected the wrong version line | Use Spring Shell 3.4.x compatible with Boot 3, or upgrade the entire platform to Boot 4 first |

If you need to compile into a GraalVM native image, check the limitations of the version in use. According to the 4.x migration guide, as of release 4.0.0, annotation-based command registration is not yet supported for native compilation; programmatic command registration is the supported option. Native terminal libraries may also require separate metadata or access permissions.

## 8. Configuration Selection Workflow for a Real Application

When starting a new CLI project, follow this sequence:

1. Determine the Spring Boot version in use, then select Spring Shell 3.4.x or 4.0.x according to the compatibility matrix.
2. Add the Spring Shell starter and test starter of the same version. Select a specific JLine provider only when the application needs the corresponding terminal features.
3. Organize commands in Spring beans by functional group; let commands invoke services for business logic.
4. Verify `help`, argument/option parsing, and output in an actual terminal.
5. Configure interactive mode for human users and non-interactive mode for scripts, CI, or automated jobs.
6. Write unit tests for services, command tests with `ShellTestClient`, and end-to-end tests for packaging and startup.
7. When upgrading versions, review removed APIs, module dependencies, terminal providers, and the test harness before deployment.

A well-designed Spring Shell application runs smoothly in both interactive terminals and automated pipelines, keeps business logic in standard Spring services, and lets the framework manage command input, parsing, registration, and output. Understanding the boundaries between `spring-shell-core`, JLine, auto-configuration, and test support enables accurate dependency choices, easier troubleshooting, and controlled version upgrades.

## References

- [Spring Shell – Building and Starters](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell – Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell – Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell – Migration Guide from 3.x to 4.x](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
