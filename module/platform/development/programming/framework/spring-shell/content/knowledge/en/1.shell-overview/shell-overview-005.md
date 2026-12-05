# Prompt, Interactive Sessions, and One-Shot Command Execution

Spring Shell allows a command-line application to operate in two common ways: opening a session where the user enters multiple commands, or accepting a single command at startup, executing it, and exiting. Both modes use the commands registered in the Spring Shell application. The difference lies in where input comes from and the lifetime of the process.

In the `SPRING_SHELL` module, this topic belongs to the Overview chapter and builds the foundation for declaring commands, handling arguments, validation, help, and auto-completion. These concepts are also essential when practicing interactive CLIs or running scripts, managing exit codes, formatting output, testing, and packaging applications for distribution.

Understanding prompts, the interactive loop, and one-shot execution helps you design a CLI that is convenient to use in a terminal while also callable from scripts, scheduled jobs, or CI/CD pipelines.

## 1. Two operating modes of a Spring Shell application

### Interactive session

In interactive mode, the application starts up, displays a prompt, and waits for the user to enter a command. After a command finishes, the shell prints the output and the prompt reappears. The user can continue entering other commands within the same process.

Example of a working session:

```text
shell:> help
Available commands:
  greet  Greet someone

shell:> greet --name Lan
Hello, Lan!

shell:> greet
Hello, friend!

shell:>
```

The `shell:>` prompt indicates that the shell is ready to accept commands. The lines `help` and `greet` are user input; the prompt is not part of the command.

### One-shot command program

In non-interactive mode, the caller passes the command name and arguments when launching the application. Spring Shell parses the input, invokes the corresponding command, writes the result to standard output, and exits the process. There is no loop waiting for the user to enter another command.

Example:

```bash
java -jar target/cli.jar greet --name Lan
```

The application executes `greet` with the value `Lan`, prints the result, and exits. This execution style is suitable when a task needs to be invoked from a script, cron job, CI/CD pipeline, or another program.

### Running a sequence of commands via script

Scripts are an option when you need to execute multiple commands sequentially without the user typing each line. Each line in the script represents a command; the application processes them according to the scripting mechanism configured for the Spring Shell version in use. This sits between a single command and an interactive session: input is prepared in advance, yet can consist of multiple commands.

| Execution mode | Input source | Typical lifecycle | Use cases |
| --- | --- | --- | --- |
| Interactive | User typing after each prompt | Keeps process open until the user exits | Administration, exploring commands, manual tasks |
| One-shot | Startup arguments | Runs command and exits | Task automation, CI/CD, scheduled jobs |
| Script | File containing multiple commands | Runs commands in the file sequentially | Workflows with multiple repeatable steps |

The diagram below illustrates the general flow. The actual runner is configured by Spring Shell according to the application's version and properties.

```mermaid
flowchart TD
    A[Start application] --> B{Command input provided?}
    B -->|No, run interactively| C[Display prompt]
    C --> D[Read and parse command line]
    D --> E[Execute command]
    E --> F[Display result]
    F --> C
    B -->|Command or script provided| G[Select non-interactive or script runner]
    G --> H[Parse and execute input]
    H --> I[Return result and exit per runner]
```

## 2. What is a prompt and how is it used?

A prompt is the marker displayed by the shell when waiting for a command. It helps the user identify which application is receiving input or which context they are operating in. Prompts are usually short, recognizable, and end with a character such as `>` or `$`.

The prompt is neither a command nor an argument sent to a command. When documentation shows:

```text
orders:> order list
```

the user only types `order list`; the `orders:>` part is the prompt displayed by the shell.

Spring Shell provides the `PromptProvider` extension point to customize the prompt. The following example sets the prompt to `inventory>`:

```java
import org.jline.utils.AttributedString;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.PromptProvider;

@Configuration
class ShellPromptConfiguration {

    @Bean
    PromptProvider promptProvider() {
        return () -> new AttributedString("inventory> ");
    }
}
```

`PromptProvider` returns the prompt content as an `AttributedString`, the JLine data type used by Spring Shell for the terminal. Depending on the Spring Shell version, package locations or APIs may vary; use the API corresponding to the version declared in your project.

A prompt can also reflect the current context, such as the selected environment or workspace name:

```text
inventory[development]>
inventory[staging]>
```

If generating a dynamic prompt, only read data already available in the application. Avoid calling network services or running expensive queries every time the prompt is rendered, as that forces the user to wait before every command. Avoid placing passwords, tokens, or sensitive information in the prompt, since that content may appear on screen and in terminal screenshots.

## 3. Lifecycle of an interactive session

An interactive session typically proceeds in the following order:

1. **Application startup:** Spring creates the application context, initializes beans, and registers discovered commands.
2. **Terminal setup:** the shell sets up input reading, displays the banner if enabled, and requests the current prompt.
3. **Receiving a command line:** the user types a command with arguments and presses Enter.
4. **Parsing and conversion:** Spring Shell identifies the command, parses options, and converts text values to the corresponding parameter types.
5. **Execution:** the command is invoked; application validation rules and business logic are applied.
6. **Displaying output:** the shell writes the result or error message, then returns to displaying the prompt.
7. **Session termination:** the user invokes a provided exit command or closes the input stream. When the process terminates, the application context is also closed.

Because commands run within the same process and the same application context, singleton beans persist across command invocations. This is useful when the CLI maintains working state, such as the currently selected workspace or active connection settings. However, state should be represented explicitly in a bean or state-management service; you should not rely on local variables of a single command invocation to store data for subsequent calls.

Spring Shell integrates terminal capabilities such as command history and auto-completion through the JLine ecosystem. Specific capabilities depend on configuration and enabled components. History makes it easy to recall previously entered commands; auto-completion helps discover commands, options, or valid values without memorizing the entire syntax.

In typical terminals, `Ctrl+C` is commonly used to interrupt the current operation; `Ctrl+D` sends EOF to close input. Exact handling also depends on the terminal, operating system, and currently running command. When documenting how users should exit the shell, clearly state the exit command provided by the application and how interruption behaves while a command is running.

## 4. Declaring a command that works in both modes

You do not need two separate versions of a command for interactive and non-interactive modes. Declare the command once, and let Spring Shell invoke it from the appropriate input source.

Example of a greeting command:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "greet", value = "Greet someone")
    public String greet(
            @ShellOption(value = "--name", defaultValue = "friend") String name) {
        return "Hello, " + name + "!";
    }
}
```

`@ShellComponent` marks the bean containing commands. `@ShellMethod` registers the method with the key `greet`; `@ShellOption` declares the `--name` option and its default value when omitted by the user.

In an interactive session, the user enters:

```text
shell:> greet --name Lan
Hello, Lan!
shell:> greet
Hello, friend!
```

When running a one-shot command, the caller passes the same command and option at startup:

```bash
java -jar target/cli.jar greet --name Lan
```

Both invocations route to the same `greet` method. Therefore, business logic should live in the command handler or, for larger applications, in a service called by the command. Do not place critical logic in prompt rendering or execute it only during manual input.

## 5. Configuration and selecting the execution mode

Spring Shell provides settings to enable or disable interactive and non-interactive runners. In versions that support these properties, the YAML configuration looks like this:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
```

Keeping both runners enabled allows the application to support both terminal sessions and direct command invocations. If the application is used strictly for automation, you can disable the interactive runner according to your version's configuration. Property names and runner selection mechanisms must be verified against the documentation for the exact Spring Shell version in your project; do not copy configuration from another version without verifying it.

When deciding the execution mode, base it on the person or system invoking the application:

- **Operators needing to explore and invoke multiple commands:** use an interactive session. Prompts, help, history, and auto-completion make work convenient.
- **A system needing to perform a well-defined task:** use one-shot command mode. Pass all parameters upfront so the process does not wait for input.
- **Workflows requiring multiple predetermined commands:** consider scripting. Order the steps sequentially, specify how failures are handled, and avoid requiring manual confirmation.

For commands running in CI/CD or scheduled jobs, design them to operate autonomously: provide all required options, choose sensible defaults, write progress information to standard output, and avoid depending on users answering terminal prompts. If a command mutates data, consider idempotency so re-runs do not produce unintended results.

Do not pass passwords or tokens directly as command-line arguments. Arguments can appear in shell history, logs, or operating system process listings. Use configuration and secrets-management mechanisms appropriate for the deployment environment.

## 6. Common issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Application runs but no prompt appears | Interactive runner is disabled, the application already received command input, or the environment lacks an interactive terminal | Check startup arguments, runner configuration, and terminal input availability |
| Passed a command but the application still waits for input | Non-interactive runner is not enabled or interactive runner was selected by current configuration | Check your Spring Shell version's configuration and how the application selects runners |
| Shell reports command not found | Command bean is not registered, package is not scanned, or command key differs from what was typed | Check `@ShellComponent`, component scanning, and `key` in `@ShellMethod` |
| Value with spaces is split into multiple arguments | Input string was not quoted properly for the operating system shell | Quote the value as a single string, e.g., `--keyword "spring shell"` |
| Script stops partway or continues after an unexpected error | Error-handling rules and stop conditions are not clearly defined | Check how the script runner handles errors and define desired behavior per step |

When integrating commands into a pipeline, verify both displayed output and process exit codes. The application needs to map business or execution errors to appropriate exit codes if the calling system relies on them to determine success or failure. Do not assume that every printed error message automatically causes the process to return a non-`0` exit code.

## 7. Checklist when building a CLI

- Commands can be invoked with the same syntax in interactive sessions and one-shot mode.
- The prompt is concise, recognizable, and contains no sensitive data.
- Required parameters, default values, and validation messages are clearly defined.
- Automated commands do not depend on manual typing or interactive confirmation.
- State shared across command invocations is explicitly managed in the application context.
- Session exit rules, interrupt handling, and exit codes are tested in the target deployment environment.

Once these points are addressed, a Spring Shell application can effectively serve both operators working interactively in a terminal and automated systems invoking commands on demand.
