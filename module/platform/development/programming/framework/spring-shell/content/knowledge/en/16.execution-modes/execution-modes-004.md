# Runner Enable Properties and Default Changes Since 3.3

Spring Shell 3.x uses **runners** to determine how an application receives and executes commands at startup. The three built-in runners are `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner`. Each runner serves a different usage pattern and has its own configuration property.

An important change appeared in Spring Shell 3.3: versions up to 3.2.x enabled all three runners by default, whereas from 3.3.x onward only `NonInteractiveShellRunner` is enabled by default. Consequently, an application upgraded from 3.2 to 3.3 may no longer open an interactive prompt after startup unless the interactive runner is explicitly enabled.

This lesson focuses on the three properties `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`, how to combine them for your deployment needs, and the `ShellRunner` API changes in 3.3.

## 1. What is a Runner?

A runner determines how Spring Shell receives input and starts the command-processing lifecycle. A runner can open an input loop, execute a command from launch arguments, or read a script file.

Spring Shell organizes this through two components:

- `ShellApplicationRunner` is the integration point with Spring Boot. It receives `ApplicationArguments` after the ApplicationContext starts.
- `ShellRunner` performs a specific execution mode. Spring Shell provides implementations corresponding to interactive, non-interactive, and script modes.

In the default configuration, `DefaultShellApplicationRunner` dispatches through the list of `ShellRunner` beans in priority order. It invokes the runner matching the current input; once a runner handles the run, subsequent runners do not need to run.

The priority order of the three built-in implementations in Spring Shell 3.3.0 is:

| Order | Runner | `@Order` | Meaning |
|---:|---|---:|---|
| 1 | `ScriptShellRunner` | `-100` | Checks for an `@file` argument first |
| 2 | `NonInteractiveShellRunner` | `-50` | Attempts to process a command passed via arguments |
| 3 | `InteractiveShellRunner` | `0` | Opens the REPL if prior runners do not handle the input |

This order explains why multiple runners can be enabled simultaneously: scripts get the first chance to process input, followed by single-command execution, and finally the interactive runner can open a prompt when there is no input suitable for the first two runners.

You can visualize this as:

```text
Spring Boot starts ApplicationContext
                 |
                 v
       ShellApplicationRunner
                 |
                 v
        List of ShellRunners
                 |
                 v
     Select runner matching input
          /        |         \
         v         v          v
    Interactive  Non-interactive  Script
       REPL      Single command  Command file
```

An application usually needs only one `ShellApplicationRunner` as the coordinator, but can have multiple `ShellRunner` beans to support different execution modes. Spring Shell also lets you replace the coordinator if the application has custom execution requirements.

## 2. The three runners and configuration properties

Each runner has its own enable/disable property:

| Runner | Property | Default from 3.3.x | Role |
|---|---|---:|---|
| `InteractiveShellRunner` | `spring.shell.interactive.enabled` | `false` | Opens a REPL so users can enter multiple commands sequentially |
| `NonInteractiveShellRunner` | `spring.shell.noninteractive.enabled` | `true` | Executes a command passed at launch and exits |
| `ScriptShellRunner` | `spring.shell.script.enabled` | `false` | Reads and executes commands from a script file and exits |

The defaults in the table apply to Spring Shell 3.3.x runner configuration. If the project has its own configuration files, environment variables, or command-line arguments overriding a property, the effective value follows the loaded configuration.

### 2.1. InteractiveShellRunner

The interactive runner starts a REPL (Read-Eval-Print Loop). The application displays a prompt, waits for the user to enter a command, executes it, and returns to the prompt for the next command.

Example session:

```text
shell:>help
AVAILABLE COMMANDS
...

shell:>project list
...

shell:>project create --name demo
...

shell:>exit
```

To enable this runner in Spring Shell 3.3.x, configure:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

This property only enables the interactive runner. Terminal features such as the prompt, command history, and completion depend on terminal configuration and the components the application includes on the classpath.

### 2.2. NonInteractiveShellRunner

The non-interactive runner takes a command from the arguments passed when launching the application, executes the command, and terminates the process. This works well for OS scripts, CI/CD, cron jobs, or automated invocations.

Example:

```bash
java -jar project-cli.jar project list
java -jar project-cli.jar project create --name demo
java -jar project-cli.jar project delete --id 42
```

In Spring Shell 3.3.x, this runner is enabled by default:

```yaml
spring:
  shell:
    noninteractive:
      enabled: true
```

If the application only needs to accept one command and exit, you can keep this runner enabled and disable the interactive runner. If you want the same artifact to support both an interactive prompt and single-command execution, enable both runners.

### 2.3. ScriptShellRunner

The script runner looks for process arguments starting with the `@` character. The part following `@` is interpreted as the path to a file containing commands to run. The runner reads and executes the script and then exits.

Example `commands.shell` file:

```text
project list
project create --name demo
project show --name demo
```

Invoke the application:

```bash
java -jar project-cli.jar @commands.shell
```

Enable the script runner with:

```yaml
spring:
  shell:
    script:
      enabled: true
```

Do not confuse `ScriptShellRunner` with the built-in `script` command. This runner accepts a script file via a startup argument prefixed with `@`; the `script` command is a command a user can invoke inside the shell using its own mechanism.

Scripts should contain verified commands. If a script runs in CI/CD, clearly define how failures of individual commands are handled, what output is recorded, and what exit code external callers observe.

## 3. Default changes starting in Spring Shell 3.3

Key change to remember:

| Version | Interactive | Non-interactive | Script |
|---|---:|---:|---:|
| Up to 3.2.x | Enabled | Enabled | Enabled |
| From 3.3.x | Disabled | Enabled | Disabled |

Before 3.3, new applications typically opened a prompt right after startup because the interactive runner was enabled by default. Starting in 3.3, applications default to prioritizing single-command invocation via launch arguments.

For example, an older project with the launch command:

```bash
java -jar project-cli.jar
```

After upgrading dependencies to 3.3.x, that command may no longer open a REPL. To restore the prompt experience, add:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

Non-interactive remains enabled by default, so this configuration allows the application to open a prompt when no command input is given while still retaining the ability to execute commands via launch arguments through the runner mechanism.

If you only want a one-shot application for automation, keep `interactive.enabled` set to `false`. If script file processing is not needed, keep `script.enabled` set to `false`.

## 4. Choosing configuration by use case

### 4.1. Providing an interactive prompt only

If the application is primarily used directly by humans in a terminal, enable interactive and disable the other two runners:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: false
    script:
      enabled: false
```

The application then boots into the REPL. Users enter multiple commands and exit with the appropriate exit command.

### 4.2. Single-command execution only

If the CLI is invoked from a pipeline or OS script, you can configure:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

Example:

```bash
java -jar project-cli.jar project list
```

The application executes the command and exits. This is appropriate when you do not want the process waiting for input.

### 4.3. Supporting both prompt and single commands

A single application can serve both direct users and automation. Enable interactive and non-interactive:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: false
```

When run with no command input, the interactive runner can open a prompt. When a command is passed at startup, the non-interactive runner can process that command and exit.

This is a useful configuration when distributing a single CLI used both manually and in pipelines.

### 4.4. Supporting script file execution

If you want to support both single commands and script files, enable non-interactive and script:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: true
```

You can invoke:

```bash
java -jar project-cli.jar project list
java -jar project-cli.jar @commands.shell
```

If the application also needs a prompt, you can also enable `interactive.enabled`. Spring Shell will use the runner dispatch mechanism to choose the handler matching the input arguments.

## 5. Configuring via application.properties

The three properties can also be declared in key-value format:

```properties
spring.shell.interactive.enabled=true
spring.shell.noninteractive.enabled=true
spring.shell.script.enabled=false
```

Example configuration for non-interactive only:

```properties
spring.shell.interactive.enabled=false
spring.shell.noninteractive.enabled=true
spring.shell.script.enabled=false
```

Choose a single primary configuration format per environment to avoid confusion over which value overrides another. When differences are needed across local, staging, and production, use Spring Boot profiles or environment variables.

## 6. Overriding properties per environment

Spring Boot allows setting properties via configuration files, profiles, environment variables, or command-line arguments. This is helpful when the same artifact is run in multiple ways.

Example in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

In a development environment, create `application-dev.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
```

When running with the dev profile:

```bash
java -jar project-cli.jar --spring.profiles.active=dev
```

In automation environments, keep the non-interactive configuration. Avoid enabling a prompt in a CI process without an interactive terminal, because the process may wait for input or fail to exit as expected.

You can override a property directly on the Spring Boot command line:

```bash
java -jar project-cli.jar --spring.shell.interactive.enabled=true
```

When using startup arguments, distinguish Spring Boot properties from Spring Shell commands and options. Both may appear in the same invocation, but they are processed at different layers.

## 7. ShellApplicationRunner and how runners are selected

`ShellApplicationRunner` is the hook into the Spring Boot lifecycle. The default implementation `DefaultShellApplicationRunner` receives the list of `ShellRunner` beans and dispatches to the runner that can handle the current arguments.

Starting in Spring Shell 3.3, `ShellRunner` has the method:

```java
default boolean run(String[] args) throws Exception
```

The method takes the raw argument array and returns a boolean:

- Returns `true` when the runner handled execution; the coordinator does not need to call subsequent runners.
- Returns `false` when the runner does not handle the current input; the coordinator can try another runner.

This is the recommended API for custom runners starting in 3.3. The two older methods taking `ApplicationArguments`—`canRun(ApplicationArguments)` and `run(ApplicationArguments)`—were deprecated in 3.3.0 and marked for removal in a future version.

When writing a custom runner, implement `run(String[])` behavior and return `true` only after the runner actually claims handling. Returning `true` too early prevents remaining runners from being called; always returning `false` may leave the command unhandled as intended.

Normally, an application only needs to configure the built-in runners. Create a custom `ShellRunner` only when you have an input type or execution flow that the default runners cannot satisfy.

## 8. Distinguishing runners from command InteractionMode

Runners determine how the entire shell is launched. `InteractionMode` in the legacy annotation model controls which commands are allowed in each mode.

For example:

- `InteractiveShellRunner` opens the REPL.
- `NonInteractiveShellRunner` executes a command from arguments and exits.
- `@ShellMethod(interactionMode = ...)` restricts a legacy command to interactive mode, non-interactive mode, or both.

These two mechanisms do not replace one another. Enabling `interactive.enabled` does not automatically make a command restricted to non-interactive mode available in the REPL. Likewise, setting `InteractionMode.ALL` on a command does not automatically enable the interactive runner.

When a project uses the newer annotation model instead of `@ShellMethod`, check the API of your specific Spring Shell version before applying `InteractionMode` examples from legacy documentation.

## 9. Impact on testing and automated environments

The 3.3 default change can affect integration tests. When a test creates an ApplicationContext, if the interactive runner is enabled, the application may open a REPL and wait for input. Some tests generated automatically by Spring Initializr may hang or fail when the context initializes without an interactive terminal.

For tests that do not need to verify the REPL, disable the interactive runner in test configuration:

```yaml
# application-test.yml
spring:
  shell:
    interactive:
      enabled: false
    script:
      enabled: false
```

If a test needs to verify non-interactive commands, keep `noninteractive.enabled` configured appropriately and pass command input via the test client. If a test needs to verify the prompt or REPL behavior, use the corresponding shell testing tools rather than letting the real runner wait on a terminal inside a standard test context.

In CI/CD, explicitly specify which runners are enabled. A job running `java -jar app.jar command ...` needs non-interactive; a job running a command file needs script; a terminal session for an operator needs interactive.

## 10. Common configuration mistakes

**Upgrading to 3.3 and forgetting to enable interactive.** The application no longer opens a REPL as it did before 3.3. Add `spring.shell.interactive.enabled=true` if a prompt is needed.

**Disabling non-interactive while running commands via arguments.** When `noninteractive.enabled=false`, the runner does not accept one-shot commands. Re-enable the runner or choose an appropriate execution mode.

**Enabling script but forgetting the `@` character.** `ScriptShellRunner` looks for an argument prefixed with `@` to recognize a file. Passing a file path as a plain argument does not trigger this mechanism.

**Enabling all three runners without testing execution paths.** Multiple runners can coexist; the coordinator selects the appropriate runner based on input and order. Separately test no arguments, a direct command, and `@script-file`.

**Using `InteractionMode` to enable a runner.** `InteractionMode` applies to legacy commands; the `spring.shell.*.enabled` properties determine which runners are created and participate in dispatching.

**Keeping the old `ShellRunner` API when writing custom runners.** From 3.3 onward, use `run(String[])`. Methods taking `ApplicationArguments` are deprecated and marked for removal.

**Enabling interactive in CI without a terminal.** The runner may wait for input and cause the job never to exit. Disable interactive in automation profiles.

## 11. Runner configuration checklist

- [ ] Determine whether the application needs a REPL, single commands, scripts, or a combination.
- [ ] Check the Spring Shell version; from 3.3.x onward, only the non-interactive runner is enabled by default.
- [ ] Set `spring.shell.interactive.enabled` according to prompt requirements.
- [ ] Set `spring.shell.noninteractive.enabled` according to argument-based command requirements.
- [ ] Set `spring.shell.script.enabled` according to `@`-prefixed file execution requirements.
- [ ] Check runner order when multiple runners are enabled.
- [ ] Use `run(String[])` if implementing a custom `ShellRunner`.
- [ ] Do not use `InteractionMode` as a substitute for runner enable properties.
- [ ] Disable interactive mode in CI or tests without a terminal.
- [ ] Test all three invocation patterns: no arguments, direct command, and script file.
- [ ] Document runner configuration per deployment profile.

## 12. Official references

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): the three runners, enable/disable properties, and default changes starting in 3.3.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): examples of enabling the interactive runner to open a REPL and running commands non-interactively.
- [Spring Shell 3.3.0 API — ShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/ShellRunner.html): the `run(String[])` method and deprecated `ApplicationArguments` APIs.
- [Spring Shell 3.3.0 API — ShellRunnerAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/ShellRunnerAutoConfiguration.NonePrimaryCommandConfiguration.html): property-based conditions for creating each runner.
- [Spring Shell 3.3.0 API — InteractiveShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/InteractiveShellRunner.html) and [NonInteractiveShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/NonInteractiveShellRunner.html): runner roles and priority order.
- [Spring Shell 3.3.0 API — ScriptShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/ScriptShellRunner.html): how `@`-prefixed script arguments are recognized.

When upgrading Spring Shell from 3.2.x to 3.3.x, check the runner configuration first. If you need a REPL, enable interactive; if you need to run commands from arguments, keep non-interactive; if you need to execute command files, enable script. Explicit per-environment configuration ensures predictable startup behavior across terminals, scripts, and CI/CD.
