# Configuring Interactive Mode Explicitly Based on Version Defaults

Spring Shell can run as an interactive terminal where users enter multiple commands in a single session, or participate in an automated run to execute commands passed at startup. These two execution styles serve different situations. A terminal for operators needs a prompt, help, and the ability to keep entering commands; a process running in CI, a container, or a script usually needs to process known input and exit without waiting for a user.

When initializing an application, explicitly determine the desired execution mode and configure it according to the exact Spring Shell version in use. Do not rely on a default value that the team has not verified, because default behavior and configuration options can change across release lines. Explicit configuration makes the application's intent easy to understand, easy to test, and less fragile when upgrading dependencies.

## Understanding the Two Operating Modes

### Interactive Mode

In interactive mode, the application starts a loop reading commands from the terminal. Users can perform multiple operations consecutively without restarting the process for each command.

Example session:

```text
shell:> help
shell:> customer list
shell:> customer show --id 42
shell:> exit
```

This mode suits administrative tools, CLIs for operations staff, development environments, and workflows that require discovering commands via help. The prompt, command history, auto-completion, and session exit behavior are part of the interactive experience; exact capabilities depend on configuration and version.

### Non-Interactive Mode

In non-interactive mode, the process does not open a loop waiting for the user to enter further commands. A command or script supplied according to your Spring Shell version's startup mechanism is executed, after which the process returns output and exits.

Example of invoking a single command from a script:

```text
java -jar customer-cli.jar customer show --id 42
```

This execution style fits CI/CD pipelines, cron jobs, container jobs, and operational scripts. It requires explicit inputs, machine-processable output, and exit codes reflecting success or failure. If an application enters an interactive loop inside a pipeline without a terminal, the process may wait indefinitely or cause the job to hang.

The two modes describe how the application receives and processes commands. They do not determine which commands are registered, what commands are allowed to do, or how business rules are executed.

## Identifying Properties by Version

In Spring Shell versions that support a configuration property for interactive mode, the commonly used key is:

```properties
spring.shell.interactive.enabled=true
```

A value of `true` indicates the application is allowed to start an interactive loop; `false` disables that mode. Before using it, check whether this key is supported by your project's actual version. Do not assume every Spring Shell version shares the same key, the same default value, or the same command-line argument handling.

Verify the version in the following order:

1. Check the resolved dependencies, including Spring Shell versions managed indirectly via the Spring Boot BOM or dependency management.
2. Open the configuration documentation for that exact Spring Shell release and look up the interactive mode or application properties section.
3. Inspect the configuration metadata provided by the dependency, such as `META-INF/spring-configuration-metadata.json`, or use your IDE's configuration suggestions.
4. Run the application with the intended configuration to confirm whether a prompt appears and whether the process waits for command input.

A syntactically valid property in `application.yml` can still have no effect if the current version does not support that key. Therefore, the application starting without errors is not enough to prove the mode is configured properly.

## Declaring the Mode Explicitly in Application Configuration

For versions supporting `spring.shell.interactive.enabled`, you can declare interactive mode in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

This configuration signals that the application is used as an interactive terminal. When running in an automated environment, you can disable interactive mode with a separate configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

If the project requires both execution styles, organize configuration by profiles so each environment has a clearly identifiable option. For example, `application.yml` for interactive development:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

And `application-automation.yml` for automated processes:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Activate the corresponding profile at launch time:

```bash
# Run an interactive terminal session using the default configuration
java -jar customer-cli.jar

# Run with the configuration for automation
java -jar customer-cli.jar --spring.profiles.active=automation
```

Profiles only select the configuration source. For non-interactive mode, how commands or scripts are passed must still follow the launch mechanism supported by your Spring Shell version.

## Overriding Configuration per Environment

Spring Boot allows passing configuration properties from multiple sources. This is useful when the same artifact runs on developer workstations and in pipelines without packaging two separate builds.

You can override properties at launch time:

```bash
java -jar customer-cli.jar --spring.shell.interactive.enabled=false
```

Or use environment variables in a container or pipeline:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false
```

In PowerShell, you can set an environment variable for the current process before running the application:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar customer-cli.jar
```

Normally, command-line properties take precedence over file configuration; environment variables can also override file configuration under Spring Boot's property source mechanism. When investigating an application with multiple configuration sources, check the active profile and the final bound value instead of looking only at a single `application.yml` file.

Avoid setting conflicting values across multiple sources unintentionally. For instance, having a configuration file enable interactive mode while a container environment variable disables it can confuse operators running directly on a workstation. Document clearly which source governs the mode in each environment.

## Choosing the Mode Matching the Invocation Style

| Scenario | Typically Appropriate Mode | What to Confirm |
| --- | --- | --- |
| Staff open a terminal and enter multiple commands | Interactive | Prompt, help, auto-completion, and session exit behavior |
| Developers test commands manually | Interactive | Development environment configuration enables interactive mode |
| Pipeline invokes one command and collects results | Non-interactive | Command is passed with valid syntax and process terminates |
| Cron or container job running periodically | Non-interactive | Does not wait for a TTY, logs are readable, and exit code is accurate |
| Script executes multiple sequential operations | Follows the version's script mechanism | Script support is enabled and errors follow the release documentation |

In particular, do not equate interactive mode with script execution capability. An application can disable the prompt yet still require a separately supported script mechanism. Similarly, enabling interactive mode does not automatically give every command help or auto-completion; those capabilities also depend on command declarations and related configuration.

## Example Configuration Organization for Two Environments

Suppose `customer-cli` is used by support staff and by a deployment pipeline. The two environments have different requirements:

- Support staff run the application on their workstations, enter `customer list`, then `customer show`, and other commands. The application must keep the terminal session open.
- The pipeline runs a customer check command after deployment. The job needs to receive output, check the exit code, and terminate so the pipeline can advance to the next step.

You can organize configuration with profiles as follows:

```text
src/main/resources/
  application.yml
  application-automation.yml
```

`application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

`application-automation.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Support staff run the artifact with the default configuration. The pipeline activates the `automation` profile and passes commands using the project version's non-interactive invocation style. When reviewing logs, both environments should clearly indicate the selected configuration so operators can easily tell why the application displays a prompt or exits after a single execution.

In real deployments, avoid placing sensitive data on the command line or in logs. Interactive mode configuration is not the place to store credentials; authentication secrets should be supplied via a secret management mechanism appropriate to the environment.

## Testing Startup Behavior

Checking configuration values inside the ApplicationContext is necessary but insufficient. You must verify process behavior in both modes, because the goal is controlling whether the application opens a loop waiting for command input.

| Test Case | How to Test | Expected Result |
| --- | --- | --- |
| Interactive enabled | Launch in a terminal with a TTY | Prompt appears and accepts multiple commands in the same session |
| Interactive disabled | Launch with property set to false | Does not open an interactive prompt loop |
| Automated command call | Pass command according to version syntax | Command executes and process terminates |
| Missing required input | Invoke command with a required option omitted | Error is reported clearly and exit code reflects failure |
| Environment without TTY | Run in a pipeline or pseudo-terminal | Process does not unexpectedly wait for input |
| Configuration override | Set property via profile, env var, or CLI flag | Final value matches the higher-precedence configuration source |

In automated testing, run the application as a child process with a timeout. If configuration accidentally enables a prompt in a non-interactive environment, the timeout catches the hung job instead of letting the test suite wait indefinitely. For interactive tests, provide a pseudo-terminal or suitable TTY input to verify the command loop and exit behavior.

Check exit codes as well. A command that prints an error message yet exits with code `0` can cause a pipeline to mark the step as successful. Conversely, a succeeding command must return a success exit code so scripts can proceed along the happy path.

## Common Misconceptions

| Misconception | Consequence | Resolution |
| --- | --- | --- |
| Assuming defaults are identical across versions | Upgrading dependencies can change startup behavior | Consult the documentation for the exact release and declare explicitly |
| Adding a property without checking version support | Configuration may have no effect | Check configuration metadata and actual runtime behavior |
| Using interactive config to enable/disable scripts | Scripts may still not be supported as expected | Check the version's dedicated script configuration |
| Running interactive app in CI without a TTY | Job may hang waiting for command input | Disable interactive mode in the automation profile |
| Checking only the YAML file without checking overrides | Runtime value differs from developer expectations | Inspect active profiles, environment variables, and CLI arguments |
| Checking only the prompt and ignoring exit codes | Pipeline fails to detect failed commands | Test both output and process exit codes |

## Pre-Release Configuration Workflow

1. Determine whether the application is primarily used as an interactive terminal, a single-run command, or both.
2. Confirm the actual Spring Shell version and corresponding property in that release's documentation.
3. Explicitly declare the mode in the configuration file or profile for each environment.
4. Define how commands or scripts are passed in non-interactive mode for that version.
5. Test the prompt, command acceptance, termination behavior, and exit codes.
6. Document which configuration sources have override precedence so operators can diagnose unexpected startup behavior.

Configuring interactive mode explicitly ensures a Spring Shell application launches appropriately for its execution environment. As framework defaults evolve across versions, clear configuration and testing keep both the terminal experience and automated workflows predictable.
