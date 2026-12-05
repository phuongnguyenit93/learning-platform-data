# Separating Spring Boot Configuration Arguments from Command Arguments

A Spring Shell application can receive arguments at multiple stages: the JVM receives arguments when creating the Java process, Spring Boot receives arguments when initializing `SpringApplication`, and Spring Shell receives the command name along with its arguments and options. All of these layers can appear together in a single command line launching the application. Without clear separation, a command option such as `--format=csv` can simultaneously become a property in Spring Boot's `Environment`.

This article explains how to classify each group of arguments, how Spring Boot and Spring Shell process arguments, and how to configure Spring Shell to run commands non-interactively while still managing application configuration separately. Examples use the Spring Shell 4.0.x command API; if your project uses Spring Shell 3.4.x, check the documentation for that exact version because runner mechanisms and interactive mode defaults differ across major releases.

## 1. Three Argument Layers in a CLI Process

Start by looking at the position of arguments on the launch command line:

```bash
java -Xmx512m -Dspring.profiles.active=prod \
  -jar target/catalog-cli.jar export monthly --format=csv
```

This command line contains three groups of information:

| Group | Example | Handling Component | Purpose |
|---|---|---|---|
| JVM arguments | `-Xmx512m`, `-Dspring.profiles.active=prod` | JVM | Tune memory or set Java System Properties before the application runs |
| Spring Boot configuration | `spring.profiles.active`, `server.port`, `app.export.directory` | Spring `Environment` and externalized configuration mechanism | Select profile, port, endpoints, data directories, and environment settings |
| Spring Shell command arguments | `export monthly --format=csv` | `ShellRunner` and command parser | Select the command, positional arguments, and options for the invocation |

JVM arguments appear before `-jar` because the JVM must read them before loading the application. A `-D` flag placed after the JAR filename is only an application argument, not a Java System Property. Tokens placed after the JAR filename are passed into `main(String[] args)` and `SpringApplication.run(...)` as application arguments. Both Spring Boot and Spring Shell can read these tokens for their respective purposes.

### Do Not Equate Application Arguments with Command Options

`String[] args` in `main` is the raw string array of the process. When this array is passed to `SpringApplication.run(...)`, Spring Boot creates `ApplicationArguments`, providing both the raw string list and a classification of option versus non-option arguments. Spring Shell can also receive the raw argument array to parse into command name, arguments, and options.

Three concepts need to be distinguished:

- **Application arguments:** all strings passed into the application after the JAR filename.
- **Spring Boot command-line properties:** application arguments starting with `--` that Spring Boot converts into properties in `Environment` by default.
- **Spring Shell command arguments/options:** tokens that Spring Shell's parser binds to a registered command.

A single token can belong to both views simultaneously. For example, `--format=csv` can be an option of the `export` command while also being interpreted by Spring Boot as a property named `format` with value `csv` if the command-line property source remains enabled.

## 2. How Does Spring Boot Handle Configuration Arguments?

Spring Boot supports externalized configuration so the same codebase can run across multiple environments. Configuration can come from `application.properties`, `application.yml`, profile-specific files, environment variables, Java System Properties, configuration JSON, and command-line arguments.

By default, Spring Boot turns every command-line option starting with `--` into a property in `Environment`. For example:

```bash
java -jar catalog-cli.jar --spring.profiles.active=prod --server.port=9090
```

After startup, beans can read those values via `@Value`, `Environment`, or `@ConfigurationProperties`. Command-line properties have higher precedence than file-based configuration, so they can override application defaults.

Configuration example:

```yaml
app:
  export:
    directory: ./exports
    max-rows: 5000
```

Reading configuration with a typed object:

```java
@ConfigurationProperties(prefix = "app.export")
public record ExportProperties(String directory, int maxRows) {
}
```

When configuration properties scanning is enabled, Spring Boot binds values under the `app.export` prefix to `ExportProperties`. Commands can use this object to know the export directory and default row limit.

### Configuration Sources and Precedence

Configuration sources have a precedence order. Among sources commonly used in CLI applications, the order from lowest to highest is:

1. Default values declared by the application.
2. `application.yml` or `application.properties` packaged inside the JAR.
3. Profile-specific configuration files packaged inside the JAR.
4. `application.yml` or `application.properties` outside the JAR.
5. Profile-specific configuration files outside the JAR.
6. Operating system environment variables.
7. Java System Properties, typically set with the JVM `-D` flag.
8. `SPRING_APPLICATION_JSON`.
9. Spring Boot command-line properties, i.e., application arguments starting with `--` when this mechanism is enabled.

The full order includes additional sources for tests and other deployment environments. When a value is unexpected, identify which property is winning and which source supplied it. Spring Boot Actuator has `env` and `configprops` endpoints useful for diagnostics when enabled and appropriately secured.

## 3. How Does Spring Shell Handle Command Arguments?

In an interactive session, the user types commands at the prompt. The Spring Shell parser reads the command line and binds tokens to the parameters declared on the command method.

Example with Spring Shell 4:

```java
@Component
public class ExportCommands {

    private final ExportProperties properties;

    public ExportCommands(ExportProperties properties) {
        this.properties = properties;
    }

    @Command(name = "export", description = "Export a report")
    public String export(
            @Argument(index = 0, defaultValue = "daily") String reportName,
            @Option(longName = "format", defaultValue = "csv") String format) {
        return "Export " + reportName
                + " as " + format
                + " into " + properties.directory()
                + " (max rows: " + properties.maxRows() + ")";
    }
}
```

At the interactive prompt, the user enters:

```text
shell:>export monthly --format=json
Export monthly as json into ./exports (max rows: 5000)
```

In this example:

- `export` is the command name.
- `monthly` is the first positional argument, bound to `reportName`.
- `--format=json` is a command option, bound to `format`.
- `properties.directory()` and `properties.maxRows()` are application configuration values bound from Spring's `Environment`.

Because this is a Spring Boot application using the Spring Shell starter, Spring Shell's auto-configuration handles command registration. The command class still must be a Spring bean discovered by component scanning; `@EnableCommand` is not required in this Spring Boot setup.

Spring Shell supports long options as `--key=value` or `--key value`, and short options as `-k=value` or `-k value`. Positional arguments are zero-indexed. For commands with many parameters, prefer clearly named options so commands are readable and less prone to positional mistakes.

## 4. Why Can the Two Parsers Overlap?

The issue becomes most apparent when invoking a command directly from a terminal instead of opening an interactive prompt. Suppose you run:

```bash
java -jar catalog-cli.jar export monthly --format=csv
```

Spring Shell needs the entire sequence to locate the `export` command and bind `monthly` and `--format=csv`. However, Spring Boot by default also converts `--format=csv` into the property `format=csv` in `Environment`.

This can lead to several consequences:

- A bean using `@Value("${format:json}")` may receive `csv` even though `format` was only intended as a command option.
- A `@ConfigurationProperties` object with a property matching the full option name, such as `--app.export.directory=...`, can be overridden unexpectedly.
- An `ApplicationRunner` or `CommandLineRunner` that inspects `ApplicationArguments` may see the command option and mistake it for startup configuration.
- An operator may assume `--format` affects only a single command invocation, while that property exists in the `Environment` of the entire ApplicationContext.

The key takeaway is that the `--` prefix does not uniquely determine which component owns a token. Spring Boot uses it to recognize command-line properties; Spring Shell uses it to recognize command options. When running a command via process arguments, both mechanisms can observe the same token.

## 5. Isolating Command Options from the Spring Boot Environment

If the application is primarily designed to run a single command and exit, you can instruct Spring Boot not to add command-line arguments to `Environment` using the `SpringApplication.setAddCommandLineProperties(false)` API.

Example:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class CatalogCliApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(CatalogCliApplication.class);

        application.setAddCommandLineProperties(false);
        application.run(args);
    }
}
```

This setting has specific effects:

- Spring Boot still receives application arguments when calling `application.run(args)`.
- `ApplicationArguments` can still provide source arguments, option names, and non-option arguments to startup code.
- Spring Shell can still receive raw arguments through `ShellRunner` to parse commands.
- Spring Boot does not register command-line arguments as a `CommandLinePropertySource` in `Environment`.

As a result, `--format=csv` can still be bound by Spring Shell to `@Option`, yet it no longer automatically becomes a `format` property in Spring Boot's `Environment`.

### Moving Startup Configuration to Appropriate Sources

After disabling the command-line property source, stop using `--spring.*` or `--app.*` arguments after the JAR filename to configure Spring Boot. Move those values to configuration files, environment variables, or Java System Properties.

Example `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false

app:
  export:
    directory: ${APP_EXPORT_DIRECTORY:./exports}
    max-rows: ${APP_EXPORT_MAX_ROWS:5000}
```

Here:

- `spring.shell.interactive.enabled: false` selects `NonInteractiveShellRunner` so Spring Shell executes the command from process arguments and exits.
- `APP_EXPORT_DIRECTORY` and `APP_EXPORT_MAX_ROWS` allow deployment environments to change settings without modifying the JAR.
- The value after `:` in the placeholder is the default if the environment variable is unset.

When you need to select a profile or set JVM memory, use Java System Properties and JVM flags before `-jar`:

```bash
java -Xmx512m -Dspring.profiles.active=prod \
  -jar target/catalog-cli.jar export monthly --format=csv
```

In this command, `-Xmx512m` is handled by the JVM, `-Dspring.profiles.active=prod` becomes a Java System Property read by Spring Boot, and `export monthly --format=csv` is passed to the application and parsed by Spring Shell as a command. `spring.shell.interactive.enabled=false` has already been read from `application.yml` before the Shell runner is chosen.

If you want to use environment variables in PowerShell, set them before running:

```powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
$env:APP_EXPORT_DIRECTORY = ".\reports"
java -jar .\target\catalog-cli.jar export monthly --format=csv
```

## 6. Choosing Interactive vs. Non-Interactive Execution

The two execution styles serve different purposes. Explicitly choose the mode when designing how the application starts.

| Mode | How Commands Are Entered | Spring Shell Configuration | Use Case |
|---|---|---|---|
| Interactive | Typed line by line at the prompt | `spring.shell.interactive.enabled=true` or version-appropriate default | Users need to run multiple commands in a session, using help and auto-completion |
| Non-interactive | Pass command name and options after JAR name | `spring.shell.interactive.enabled=false` | Scripts, automation, CI, or single-run commands |

Interactive example:

```bash
java -jar target/catalog-cli.jar --spring.profiles.active=dev
```

After the application opens the prompt, enter:

```text
shell:>export monthly --format=csv
```

The tokens the user types at the prompt are parsed by Spring Shell; they are not application arguments at Spring Boot startup.

Non-interactive example:

```bash
java -Dspring.profiles.active=prod -jar target/catalog-cli.jar export monthly --format=csv
```

With Spring Shell 4.0.x, interactive mode is enabled by default even when command-line arguments are present. To execute a command from process arguments, you must set `spring.shell.interactive.enabled=false`. Otherwise, the application may open a prompt instead of running the command once. When Boot's command-line property source is disabled, set the mode selection property in `application.yml`, an environment variable, or a Java System Property—do not pass it as `--spring.shell.interactive.enabled=false` after the JAR name.

### Notes When Using Spring Shell 3.4.x

Spring Shell 3.3.x and later have separate runners for interactive, non-interactive, and script modes; enabling/disabling each runner is controlled by `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`. Documentation for the 3.3 line notes that only `NonInteractiveShellRunner` is enabled by default starting in 3.3.x, whereas versions up through 3.2.x enabled all runners by default. Spring Shell 4 changes mode selection: interactive mode is enabled by default and must be explicitly disabled to execute commands from process arguments. Always check the documentation for the exact release line in use before migrating configuration between 3.x and 4.x.

## 7. When Should Spring Boot Command-Line Properties Be Kept?

Not every application needs to disable `setAddCommandLineProperties`. If the application uses the command line primarily to select startup configuration—such as `--spring.profiles.active=prod`, `--server.port=9090`, or `--app.export.directory=/data/out`—keeping Spring Boot's default is reasonable.

You can apply the following guidelines:

- For interactive applications, prefer letting Spring Boot receive startup configuration via files, environment variables, `-D`, or command-line properties. Commands typed at the prompt are handled separately by Spring Shell.
- For non-interactive applications, if you want options after the command name to belong exclusively to the command, consider disabling the command-line property source and moving Boot configuration to files, environment variables, or `-D`.
- If keeping the command-line property source, name command options clearly and avoid collisions with properties bound by Spring beans. Even so, Boot still adds `--...` options to `Environment`.
- Do not blindly disable the command-line property source if your deployment workflow relies on `--spring.profiles.active`, `--spring.config.location`, or other Boot configuration flags.

`setAddCommandLineProperties(false)` only disables registering command-line properties in `Environment`. It does not strip application arguments, does not change how the JVM processes `-D`, and does not stop `ApplicationRunner`/`CommandLineRunner` beans from reading the argument array. If the application has custom runners, clearly define which runner owns which arguments and avoid having multiple components execute the same work.

## 8. Verifying the Application After Separating Arguments

You can use `ApplicationArguments` to observe application arguments during startup:

```java
@Component
public class StartupArgumentsLogger implements ApplicationRunner {

    private static final Logger log =
            LoggerFactory.getLogger(StartupArgumentsLogger.class);

    @Override
    public void run(ApplicationArguments args) {
        log.info("Raw arguments: {}", Arrays.toString(args.getSourceArgs()));
        log.info("Option names: {}", args.getOptionNames());
        log.info("Non-option arguments: {}", args.getNonOptionArgs());
    }
}
```

For example, when running `export monthly --format=csv`, `ApplicationArguments` can still show these tokens according to Spring Boot's option/non-option parsing. This data is for startup code; Spring Shell binding `monthly` to `@Argument` and `csv` to `@Option` is a separate command-processing step.

After configuring, verify the following points:

1. In interactive mode, the application opens a prompt and commands entered at the prompt execute properly.
2. In non-interactive mode, the command after the JAR filename executes once and the process terminates.
3. Configuration values `app.export.*` come from `application.yml`, profiles, or environment variables as expected.
4. When `setAddCommandLineProperties(false)` is enabled, command options such as `--format=csv` do not appear as a command-line property in `Environment`.
5. `ApplicationArguments` and custom runners do not accidentally reprocess options that belong to the command.
6. Check output and exit codes when running commands from scripts or CI.

In Spring Shell tests, you can use `ShellTestClient` to create interactive or non-interactive sessions and assert that commands receive the expected arguments and options. Starting with Spring Shell 3.4.2, the non-interactive testing API uses `nonInteractive(String...)`; check the testing documentation for your exact version to pick the corresponding API.

## 9. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Command passed after JAR, yet application opens prompt | Spring Shell 4 still enables interactive mode by default | Set `spring.shell.interactive.enabled=false` in startup configuration |
| `@Value("${format}")` receives value from `--format=csv` | Boot command-line property source is enabled | For non-interactive CLIs, consider `setAddCommandLineProperties(false)` |
| After disabling command-line properties, profile does not switch to `prod` | `--spring.profiles.active=prod` is no longer added to Environment | Use `-Dspring.profiles.active=prod`, `SPRING_PROFILES_ACTIVE`, or appropriate profile config |
| Disabled command-line properties, yet Shell does not switch to non-interactive | Runner selection property was passed as `--spring.shell.interactive.enabled=false` and excluded from Environment | Set the property in YAML, an environment variable, or a Java System Property |
| `ApplicationRunner` still sees `--format` | `ApplicationArguments` still contains application arguments | Do not treat disabling the property source as deleting arguments; only let runners read arguments they actually own |
| `app.export.directory` has wrong value | A higher-precedence config source overrides the file value | Check environment variables, Java System Properties, JSON, and command-line properties |

## 10. Argument Boundary Design Checklist

- [ ] Identified which arguments belong to the JVM, Spring Boot, and Spring Shell.
- [ ] Grouped environment configuration under a dedicated prefix, such as `app.export`.
- [ ] Placed multi-environment configuration in files/profiles or environment variables.
- [ ] Commands use `@Argument` for positional data and `@Option` for named options.
- [ ] Decided explicitly whether the application runs interactively or non-interactively.
- [ ] For Spring Shell 4 running commands from process arguments, set `spring.shell.interactive.enabled=false`.
- [ ] If isolating command options from Spring Boot `Environment` is needed, considered `setAddCommandLineProperties(false)`.
- [ ] After disabling the command-line property source, Boot parameters previously passed with `--...` were moved to YAML, environment variables, or `-D`.
- [ ] `ApplicationRunner` and `CommandLineRunner` beans do not mistakenly process command options.
- [ ] Verified both interactive and non-interactive modes along with output and exit codes.

## References

1. [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) – configuration sources, precedence order, and how Spring Boot handles command-line properties.
2. [Spring Boot – SpringApplication](https://docs.spring.io/spring-boot/reference/features/spring-application.html) – `ApplicationArguments`, `ApplicationRunner`, `CommandLineRunner`, and customizing `SpringApplication`.
3. [Spring Shell 4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html) – interactive/non-interactive mode and `ShellRunner`.
4. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – command argument and option syntax.
5. [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – annotation-based command registration and component scanning requirements.
6. [Spring Shell 4 – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – changes between Spring Shell 3 and 4.
7. [Spring Shell 3.3 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html) – runners and run-mode configuration in the 3.x line.
8. [Spring Shell – Testing](https://docs.spring.io/spring-shell/reference/testing/basics.html) – testing commands in interactive and non-interactive modes.

When designing a CLI, keep environment configuration stable and deployable independently of the command the user is invoking. A command should receive arguments describing the current task; Spring Boot should receive values controlling how the application initializes and connects to its runtime environment.
