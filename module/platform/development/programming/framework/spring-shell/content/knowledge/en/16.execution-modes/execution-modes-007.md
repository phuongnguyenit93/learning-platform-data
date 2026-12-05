# Selecting One Execution Runner and Mode at Startup in 4.x

Spring Shell 4.x requires an application to choose how the shell runs right from startup. The application can open an interactive session for users to enter multiple commands, or execute a command passed via process arguments and exit. The class that implements this lifecycle is **ShellRunner**.

Spring Shell 4.x has three built-in runners: **SystemShellRunner**, **JLineShellRunner**, and **NonInteractiveShellRunner**. The application uses only one runner per ApplicationContext. The **spring.shell.interactive.enabled** property decides between the interactive group and non-interactive mode; the presence of JLine determines whether the interactive runner uses the standard Console or JLine.

A key point to remember when upgrading from 3.x is that Spring Shell 4.x does not automatically switch to non-interactive mode just because the process receives command-line arguments. Interactive mode is enabled by default. If you want to run a single command and exit, you must disable interactive mode before the runner starts.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of ShellRunner in the Spring Shell 4.x application lifecycle.
- Distinguish between SystemShellRunner, JLineShellRunner, and NonInteractiveShellRunner.
- Choose interactive or non-interactive mode via configuration before startup.
- Understand how Spring Boot automatically invokes the runner via ApplicationRunner.
- Run a command from process arguments and run a script file.
- Distinguish the `script --file` command from a separate runner.
- Recognize the runner and InteractionMode changes when migrating from Spring Shell 3.x to 4.x.
- Properly test the runner, mode, command arguments, and scripts for your deployment environment.

## 1. What is a Runner?

ShellRunner is the abstraction responsible for putting the shell into action. It accepts a string array of arguments, reads input or parses a command, forwards commands to the command registry, and controls the corresponding execution lifecycle.

In Spring Shell 4.x, the interface has the primary method:

    public interface ShellRunner {
        void run(String[] args) throws Exception;
    }

args are the raw arguments the runner receives when the application starts. Interactive runners use an input provider to read multiple lines from the user. The non-interactive runner parses the command from arguments, executes it, and exits.

You can visualize the startup flow as follows:

    flowchart TD
        A[Application starts booting] --> B[Read Spring Shell configuration]
        B --> C{spring.shell.interactive.enabled?}
        C -->|true or unset| D{Is JLine on classpath?}
        D -->|Yes| E[JLineShellRunner]
        D -->|No| F[SystemShellRunner]
        C -->|false| G[NonInteractiveShellRunner]
        E --> H[ShellRunner.run args]
        F --> H
        G --> H
        H --> I[Read input or execute command]

The runner is selected while creating the ApplicationContext. Changing the property after the shell has already started running is not a way to switch a live session from interactive to non-interactive.

## 2. The three built-in runners in Spring Shell 4.x

| Runner | Input method | Use case |
|---|---|---|
| SystemShellRunner | Java System.console() | Basic interactive session without needing JLine |
| JLineShellRunner | JLine input provider | Interactive session needing history, completion, and advanced terminal features |
| NonInteractiveShellRunner | Process arguments or script | Running a single command, automation, batch, and pipelines |

### 2.1. SystemShellRunner

SystemShellRunner is an interactive runner based on java.io.Console. It belongs to the core module and does not require a JLine dependency.

This runner fits when the application needs a basic prompt and wants to keep dependencies minimal. It provides a command-input loop and prints results, but lacks JLine's advanced features such as command history, tab completion, and rich terminal formatting.

Spring Shell 4.x uses SystemShellRunner when interactive mode is enabled but JLine configuration is not on the classpath. It is also the default choice in certain plain Spring context setups that do not use the Boot starter.

### 2.2. JLineShellRunner

JLineShellRunner is an interactive runner that uses JLine to read and process input. This is the right option for frequently used interactive CLIs that need command history, completion, highlighters, and richer terminal capabilities.

Spring Shell 4.x separates JLine from core. The spring-shell-core module does not automatically pull JLine as a transitive dependency. If you want to use JLine, you need spring-shell-jline on the classpath or a starter that brings this module into the dependency graph.

When interactive mode is enabled and JLine configuration is loaded, Spring Shell creates JLineShellRunner. If the application does not have JLine, the interactive runner falls back to SystemShellRunner.

### 2.3. NonInteractiveShellRunner

NonInteractiveShellRunner executes a command without opening a prompt to wait for further user input. It is suitable for:

- Commands invoked from OS scripts.
- Batch jobs or scheduled runs.
- CI/CD pipelines.
- Tools that take arguments, output results, and terminate the process.
- Running a sequence of commands from a script file.

For example, an administration tool can be invoked to export a report:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar report export --format csv --output reports/daily.csv

The application starts, runs the `report export` command with the passed options, and then exits instead of displaying a prompt.

NonInteractiveShellRunner's API also supports passing a script file by placing the `@` character before the filename in the arguments array. In addition to this runner-level mechanism, Spring Shell also has the built-in `script --file` command to read and execute a file; these two approaches are not two separate runners.

## 3. Selecting mode with spring.shell.interactive.enabled

In Spring Shell 4.x, the primary property for selecting the mode is:

    spring.shell.interactive.enabled

| Value | Selected runner | Behavior |
|---|---|---|
| true | JLineShellRunner if JLine is present; otherwise SystemShellRunner | Opens an interactive session and keeps waiting for input |
| false | NonInteractiveShellRunner | Runs the command or script from arguments and exits |
| Unset | Defaults to true | Runs in interactive mode |

It can be configured in application.yml:

    spring:
      shell:
        interactive:
          enabled: true

This configuration suits an application typically opened as a REPL. The user runs the JAR and continues entering commands at the prompt.

To run a command from process arguments, set:

    spring:
      shell:
        interactive:
          enabled: false

Spring Shell then selects NonInteractiveShellRunner.

**Note:** in Spring Shell 4.x, interactive mode remains enabled by default even when the process receives arguments. Do not rely on the presence of arguments to assume the runner will automatically switch to non-interactive.

## 4. Choosing mode per deployment environment

An application may need interactive mode when running on a developer workstation, but require non-interactive mode when running in CI or batch schedules. You can separate configurations using Spring profiles.

Example application.yml for normal interactive usage:

    spring:
      shell:
        interactive:
          enabled: true

File application-batch.yml:

    spring:
      shell:
        interactive:
          enabled: false

Launch the batch profile:

    java -Dspring.profiles.active=batch -jar support-cli.jar report export --format csv --output reports/daily.csv

Spring Boot loads application-batch.yml, sets interactive to false, and creates the non-interactive runner for that launch.

You can use an environment variable instead of a profile:

    SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar support-cli.jar report export --format csv

In PowerShell:

    $env:SPRING_SHELL_INTERACTIVE_ENABLED = 'false'
    java -jar support-cli.jar report export --format csv

Or use a Java system property placed before -jar:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar report export --format csv

Set the configuration before the process initializes the ApplicationContext so auto-configuration chooses the right runner.

## 5. Running in interactive mode

When interactive mode is enabled, the application opens a prompt and waits for the user to enter commands. Example:

    java -jar support-cli.jar

Sample prompt:

    support:> help
    support:> customer list
    support:> report export --format csv
    support:> quit

In this session, the runner stays alive after each command completes. The user can run the next command without restarting the JVM.

If JLine is on the classpath, the interactive session can use history, completion, and terminal features provided by JLine. Without JLine, SystemShellRunner provides a basic interactive loop.

### 5.1. Having arguments does not mean non-interactive

A common point of confusion when upgrading is the command:

    java -jar support-cli.jar customer list --limit 20

In Spring Shell 4.x, if spring.shell.interactive.enabled is still true, the application still initializes in interactive mode. Do not treat the line above as a guarantee to run one command and exit. To execute a command from arguments, you must set interactive to false before startup.

## 6. Running a command in non-interactive mode

When interactive is disabled, the runner reads the command and options from process arguments. Example:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar customer list --limit 20

Or on Windows:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar customer list --limit 20

The command executes without opening a prompt. This works well for invocations from PowerShell, Bash, a scheduler, or a pipeline.

A non-interactive command should receive complete input via arguments, options, or configuration. Do not design a business flow that forces waiting for additional user input if the command is used in automation.

### 6.1. Using explicit arguments and options

Example command:

    customer find --customer-id C-100 --include-disabled false

It can be run with:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar customer find --customer-id C-100 --include-disabled false

Use the option syntax declared by the command. Process arguments pass through Spring Shell's command parser; they are not arbitrary OS shell commands.

### 6.2. Configuring at the right layer

Two groups of arguments are commonly confused:

- JVM options such as `-Dspring.shell.interactive.enabled=false` go before `-jar`.
- Application arguments such as `customer list --limit 20` go after the JAR name.

Example:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar customer list --limit 20

If `-D...` is placed after `-jar`, the Java launcher treats it as an application argument instead of a JVM system property. Therefore, place JVM options before `-jar`.

## 7. Running multiple commands from a script file

Spring Shell 4.x provides the built-in `script` command to read and execute a sequence of commands from a file. Each line contains one command; lines execute in order of appearance. You can add comments by starting a line with `//`.

Example `daily-report.shell` file:

    // Select working environment
    environment select staging
    customer list --limit 100
    report export --format csv --output reports/daily.csv

The `script` command accepts the file path via the `--file` option. The path can be an absolute filesystem path or a Spring resource reference:

    script --file /absolute/path/daily-report.shell
    script --file file:/absolute/path/daily-report.shell
    script --file classpath:scripts/daily-report.shell

In an interactive session, type:

    support:> script --file file:/opt/jobs/daily-report.shell

Spring Shell reads the file and runs the commands in sequence. The user can continue the interactive session after the script command finishes, depending on error handling and application execution flow.

### 7.1. Running a script on non-interactive startup

You can invoke the `script` command from process arguments:

    java -Dspring.shell.interactive.enabled=false -jar support-cli.jar script --file file:/opt/jobs/daily-report.shell

The non-interactive runner executes the `script` command, which reads the file and runs its lines. This is useful when you want to use the same script file in both interactive sessions and automation.

### 7.2. NonInteractiveShellRunner's @file syntax

NonInteractiveShellRunner's Javadoc describes another way to pass a script: prefixing the filename with `@` in the runner's arguments. Illustrative example:

    @/opt/jobs/daily-report.shell

This is a runner-level syntax, not the `script` command and not a separate `ScriptShellRunner`. When invoking from a specific launcher or wrapper, ensure the `@file` argument is passed intact to Spring Shell. If you want clear, readable syntax used consistently across environments, the `script --file` command is often easier to document.

## 8. ShellRunner and Spring Boot startup

In a Spring Boot application, Spring Shell auto-configuration registers an ApplicationRunner bean named `springShellApplicationRunner`. This bean invokes the configured ShellRunner after the ApplicationContext initializes.

You can think of the flow as follows:

    flowchart TD
        A[SpringApplication.run] --> B[Initialize ApplicationContext]
        B --> C[Auto-configuration creates ShellRunner]
        C --> D[Register springShellApplicationRunner]
        D --> E[Spring Boot invokes ApplicationRunner]
        E --> F[ShellRunner.run args]
        F --> G[Interactive or NonInteractive]

In a standard Spring Boot application, you do not need to call the runner manually from `main` if the starter/auto-configuration already handles it.

If you need to customize startup logic, the Spring Shell documentation allows providing an ApplicationRunner bean named `springShellApplicationRunner` to replace the default bean. The custom runner must pass appropriate arguments to the selected ShellRunner. Do not create a second ApplicationRunner and accidentally launch the same shell twice.

## 9. Using Spring Shell without Spring Boot

In a plain Spring application, the app can initialize the context, retrieve ShellRunner, and invoke it directly:

    @EnableCommand(SpringShellApplication.class)
    public class SpringShellApplication {

        public static void main(String[] args) throws Exception {
            ApplicationContext context =
                    new AnnotationConfigApplicationContext(SpringShellApplication.class);
            ShellRunner runner = context.getBean(ShellRunner.class);
            runner.run(args);
        }

        @Command
        public void hi() {
            System.out.println("Hello world!");
        }
    }

The example above illustrates how to invoke the API. With this plain Spring configuration, the default runner is SystemShellRunner; if JLine is needed, the corresponding JLine configuration and dependency must be registered.

When using Spring Boot, the starter/auto-configuration handles creating and calling the runner. When using plain Spring, the application directly controls when `run(args)` is called.

## 10. Choosing JLine or System Console?

Selecting the interactive runner depends on the classpath and application configuration.

| Need | Choice |
|---|---|
| Basic prompt, minimal dependencies | SystemShellRunner |
| Need command history | JLineShellRunner |
| Need tab completion | JLineShellRunner |
| Need highlighters and rich terminal experience | JLineShellRunner |
| Run commands in CI or a scheduler | NonInteractiveShellRunner |
| Run a script file and exit | NonInteractiveShellRunner combined with the script command |

In Spring Shell 4.x, spring-shell-core does not depend on JLine. If JLine is required, inspect the dependency tree and verify spring-shell-jline is present. Without the JLine module, enabling interactive mode does not automatically provide JLine-specific features; the application uses SystemShellRunner.

Do not add JLine solely because the application has commands running non-interactively. NonInteractiveShellRunner does not need a feature-rich terminal session to execute commands from arguments.

## 11. One runner per ApplicationContext

Spring Shell 4.x is designed around using only one ShellRunner per ApplicationContext. Do not simultaneously run an interactive runner and a non-interactive runner to accept input within the same application.

The reason is that the two runners represent two different lifecycle control models:

- Interactive runner keeps the command-input loop open and waits for the user.
- Non-interactive runner processes the provided command and exits.

If an application needs both operating modes, select the mode via profile or property at each launch. For example, the same JAR can run interactively on an operator's workstation and non-interactively in CI, but each process selects only one mode at startup.

Do not register an additional ShellRunner bean alongside the auto-configured runner without replacing the default configuration. Having multiple beans can cause ambiguous injection or result in multiple components trying to drive the shell simultaneously.

## 12. Choosing a custom runner

Because ShellRunner is an interface, an application can implement its own runner for special needs, such as reading input from a non-console source or integrating with an external coordinator.

Before writing a custom runner, determine:

- Whether the input source is process arguments, a file, a socket, or another adapter.
- How the runner determines when to stop.
- How parse errors and execution errors are handled.
- How output is written and flushed.
- How the process exits or returns control to Spring Boot.
- How to ensure only one runner is used in the ApplicationContext.

A custom runner must fulfill the `ShellRunner.run(String[] args)` contract. If the Spring Boot application uses auto-configuration, configure it so the default runner is not created at the same time or properly replace the startup bean used by Spring Shell.

You do not need to write a new runner just to choose between interactive and non-interactive modes. The `spring.shell.interactive.enabled` property already handles that choice.

## 13. Key changes from Spring Shell 3.x to 4.x

The 4.x runner model differs from several 3.x guides. Do not copy old properties or classes verbatim into new projects.

| Item | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Runners | Had InteractiveShellRunner, NonInteractiveShellRunner, ScriptShellRunner in the 3.x model | Has SystemShellRunner, JLineShellRunner, NonInteractiveShellRunner |
| Mode selection | Separate per-runner properties existed in 3.x versions | Select interactive/non-interactive via spring.shell.interactive.enabled |
| Default | Differed across minor versions; from 3.3 onward only the non-interactive runner was enabled by default per 3.3 docs | Interactive mode is enabled by default |
| Arguments at startup | Runner selection rules changed across 3.x versions | Arguments present still stay interactive unless the property is disabled |
| JLine | Commonly included in config/starters of 3.x apps | Split into the spring-shell-jline module |
| Command interactivity | Had InteractionMode to restrict commands by mode | InteractionMode removed; commands are no longer marked interactive/non-interactive |
| Scripts | Had a dedicated runner in the 3.x model | Uses NonInteractiveShellRunner or the built-in `script` command |

In 4.x, `InteractionMode.INTERACTIVE` or `InteractionMode.NONINTERACTIVE` are no longer used on commands. All commands are registered with the shell and run in the mode the application selected at startup.

If a command only makes sense in one mode of operation, design appropriate behavior and messaging for both environments or organize command sets via application configuration. Do not use 3.x `InteractionMode` APIs in 4.x code.

## 14. Debugging runner selection

Spring Shell can enable debug mode with the property:

    spring:
      shell:
        debug:
          enabled: true

When enabled, Spring Shell provides additional debug information in interactive mode, including error stack traces to assist development and troubleshooting.

When the expected runner is not selected, check:

- The actual value of spring.shell.interactive.enabled.
- Which profiles and configuration files are being loaded.
- Whether environment variables are overriding configuration.
- Whether spring-shell-jline is on the classpath.
- Whether any custom ShellRunner or ApplicationRunner bean is replacing auto-configuration.
- Whether multiple components are attempting to launch the shell simultaneously.

If the application still opens a prompt when expecting to run a single command, check the interactive property first. If the application only has a basic prompt lacking history or completion, check the JLine module.

## 15. Testing runners and execution modes

Testing individual command methods is not enough to confirm the right runner is selected. You should have integration or process tests for each launch mode.

### 15.1. Testing interactive mode

- Start the context with `spring.shell.interactive.enabled=true`.
- Verify the expected runner is created based on the classpath.
- Send a command via an input provider or test client.
- Verify the command executes and the prompt continues waiting for input.
- If using JLine, test history and completion in an appropriate terminal environment.

### 15.2. Testing non-interactive mode

- Start the process with `spring.shell.interactive.enabled=false`.
- Pass a valid command via process arguments.
- Verify the command is executed.
- Verify the application terminates instead of waiting at a prompt.
- Check output and exit status against the CLI contract.

### 15.3. Testing scripts

- Create a file with multiple commands, one command per line.
- Add comments starting with `//`.
- Invoke `script --file` with a filesystem path.
- Invoke again with a `classpath:` resource.
- Verify execution order and how failures in a command are handled.
- Test nonexistent or unreadable files.

Test matrix:

| Configuration | Arguments | Expected result |
|---|---|---|
| Default interactive | No command | Opens prompt |
| Default interactive | Command arguments present | Still opens interactive mode per 4.x config |
| Interactive = false | A valid command | Runs command and exits |
| Interactive = false | Nonexistent command | Reports execution error per command mechanism |
| Interactive = false | `script --file file:/...` | Runs lines in script and exits |
| Interactive = true, with JLine | No command | Opens JLine shell |
| Interactive = true, without JLine | No command | Opens System Console shell |

### 15.4. Testing in an environment close to deployment

A test running inside an IDE can behave differently from running the JAR from a terminal or container. For interactive runners, test a process with an appropriate console/terminal. For non-interactive runners, test arguments, encoding, file paths, and output when stdout/stderr are redirected.

Do not treat successful application startup as sole proof that the right runner was selected. Verify actual behavior: whether a prompt appears, whether the command executes, whether the process terminates, and whether scripts run in order.

## 16. Common mistakes

### Passing command arguments yet the application still opens a prompt

In 4.x, interactive mode is enabled by default even when the process has arguments. Set `spring.shell.interactive.enabled=false` before startup to use NonInteractiveShellRunner.

### Using old ScriptShellRunner properties

Do not copy 3.x runner-specific properties to 4.x. In 4.x, use non-interactive mode and the `script --file` command when running script files.

### No tab completion even with interactive enabled

Check whether spring-shell-jline is on the classpath. Interactive mode may be using SystemShellRunner if JLine is absent; this runner does not provide JLine's advanced features.

### Multiple ShellRunner beans present

Inspect custom configuration and auto-configuration. Spring Shell 4.x requires one runner to be used per ApplicationContext.

### 3.x command with InteractionMode fails to compile in 4.x

InteractionMode was removed in 4.x. Remove command-level mode configuration and design commands to suit the mode the application selects at startup.

### Script works at the prompt but does not run at startup

Verify the application is in non-interactive mode and that the arguments invoke the `script --file` command with valid syntax. The `script` command is a normal command executed by the selected runner.

### Confusing a JVM option with a command option

Place `-Dspring.shell.interactive.enabled=false` before `-jar`. Spring Shell commands and options go after the JAR filename.

### JLine dependency included yet runner is still not JLine

Inspect actual dependencies, starters, and auto-configuration conditions. Also check whether a custom runner configuration exists or the interactive property is disabled.

## 17. Pre-release runner selection checklist

- [ ] Decided whether the application needs an interactive prompt or runs a command and exits.
- [ ] Set `spring.shell.interactive.enabled` before startup.
- [ ] Understood that interactive defaults to true in Spring Shell 4.x.
- [ ] Chose JLineShellRunner if history, completion, and advanced terminal features are needed.
- [ ] Accepted SystemShellRunner if only basic Console is needed.
- [ ] Chose NonInteractiveShellRunner for command arguments and automation.
- [ ] Avoided registering multiple runners to run concurrently in the same ApplicationContext.
- [ ] If using Spring Boot, understood the role of `springShellApplicationRunner`.
- [ ] If scripts are needed, selected `script --file` or runner-level script syntax.
- [ ] Distinguished the `script` command from the 3.x model's ScriptShellRunner.
- [ ] Removed old `InteractionMode` configuration when upgrading to 4.x.
- [ ] Tested prompt, process arguments, scripts, output, and exit status.

## 18. Self-check

**Question 1.** What is ShellRunner primarily responsible for?

**Suggested answer:** It controls how the shell receives input and executes commands in a specific mode via the `run(String[] args)` method.

**Question 2.** What are the three built-in runners in Spring Shell 4.x?

**Suggested answer:** SystemShellRunner, JLineShellRunner, and NonInteractiveShellRunner.

**Question 3.** Which property selects interactive or non-interactive mode?

**Suggested answer:** `spring.shell.interactive.enabled`. The default is `true`; set `false` to use the non-interactive runner.

**Question 4.** Why do command arguments not automatically switch the application to non-interactive in 4.x?

**Suggested answer:** Because interactive mode is enabled by default and stays enabled even when the process has arguments. To run a command and exit, interactive must be disabled before the runner starts.

**Question 5.** When should you use JLineShellRunner instead of SystemShellRunner?

**Suggested answer:** When you need history, tab completion, highlighters, or advanced terminal features. JLine must be on the classpath, typically via the `spring-shell-jline` module or an appropriate starter.

**Question 6.** Is `script --file` a separate ShellRunner in 4.x?

**Suggested answer:** No. It is a built-in command executed by the selected runner. Spring Shell 4.x no longer has a separate `ScriptShellRunner` as in the 3.x model.

**Question 7.** Is command-level InteractionMode still used in 4.x?

**Suggested answer:** No. This API has been removed; the application chooses the mode at the runner level on startup, and commands are no longer tagged as interactive/non-interactive.

## Conclusion

Spring Shell 4.x chooses how the shell operates right when the application starts. SystemShellRunner provides a basic prompt via Java Console; JLineShellRunner adds an advanced terminal experience; NonInteractiveShellRunner executes a command or script and exits. Each ApplicationContext uses only one runner.

`spring.shell.interactive.enabled` is the master switch: true by default, set to false to run commands from process arguments. Having arguments does not automatically switch the application to non-interactive. When scripts are needed, you can invoke the `script --file` command; this command runs on the selected runner and is not a separate runner.

When upgrading from 3.x, remove old per-runner configurations and command-level InteractionMode. Choose the mode based on the deployment environment, verify the JLine dependency if needed, and test actual process and script behavior. This setup allows a single CLI to serve operators, automation, and pipelines with a clear lifecycle.

## References

- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0.4 — ShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ShellRunner.html)
- [Spring Shell 4.0.4 — SystemShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/SystemShellRunner.html)
- [Spring Shell 4.0.4 — JLineShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/JLineShellRunner.html)
- [Spring Shell 4.0.4 — NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.0.4 — Script command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.x — Migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
