# InteractiveShellRunner, NonInteractiveShellRunner, and ScriptShellRunner in 3.x

Spring Shell 3.x can run commands in three ways: opening an interactive shell session, receiving commands directly from startup arguments, or reading a script file and executing the commands inside it. These three execution modes are implemented by **InteractiveShellRunner**, **NonInteractiveShellRunner**, and **ScriptShellRunner**.

All three runners execute commands through the shell and the current registry, but differ in their input source and process lifecycle. The interactive runner keeps the session open so the user can enter subsequent commands; the non-interactive runner processes the command passed at startup and exits; the script runner takes a list of commands from a file and exits upon completion.

One important change to watch for when upgrading from Spring Shell 3.2 to 3.3: before 3.3, all three runners were enabled by default; from 3.3.x onward, only **NonInteractiveShellRunner** is enabled by default. Therefore, a 3.3 application must explicitly enable the interactive or script runner if you want to use those modes.

## 1. Three runners for three usage patterns

| Runner | Command source | Lifecycle | Use case |
|---|---|---|---|
| **InteractiveShellRunner** | User input at the prompt | Runs in a loop until exit or end of input | CLI for operators, command exploration, and multi-step workflows |
| **NonInteractiveShellRunner** | Process arguments at startup | Executes the command and exits | Running a single operation from a terminal, CI, or automation |
| **ScriptShellRunner** | File specified by an argument starting with `@` | Reads and runs the script, then exits | Running a prepared sequence of operations |

All three runners implement the **ShellRunner** interface. In Spring Boot, **ShellApplicationRunner** receives the startup arguments and dispatches to the appropriate runner. By default, the application uses **DefaultShellApplicationRunner** to invoke runners in priority order and pick the runner capable of handling the current input.

~~~mermaid
flowchart TD
    A["Spring Boot starts application"] --> B["ShellApplicationRunner"]
    B --> C["ShellRunner list in priority order"]
    C --> D{"Has @file argument?"}
    D -->|Yes| E["ScriptShellRunner"]
    D -->|No| F{"Has command input?"}
    F -->|Yes| G["NonInteractiveShellRunner"]
    F -->|No| H["InteractiveShellRunner"]
    E --> I["Read and execute script"]
    G --> J["Execute command from args"]
    H --> K["Open prompt and REPL loop"]
    I --> L["Terminate process"]
    J --> L
    K --> M["User enters next command"]
    M --> K
~~~

The diagram illustrates the typical flow when the corresponding runners are enabled. The actual runner selected depends on argument-handling capability and priority order, not on the command method itself.

## 2. InteractiveShellRunner: running a REPL session

**InteractiveShellRunner** initializes an interactive shell. The user sees a prompt, enters a command, receives the result, and continues entering other commands within the same process.

In Spring Shell 3.x, this runner resides in the **org.springframework.shell.jline** package and uses JLine to read command lines. JLine provides terminal features such as command history, line editing, and Tab completion when the corresponding components are configured.

A session might look like this:

~~~text
$ ./my-shell

my-shell:> help
AVAILABLE COMMANDS
...

my-shell:> project list
...

my-shell:> project status --id=42
...

my-shell:> exit
~~~

Commands are executed multiple times without restarting the application. This mode fits scenarios where users need to explore commands, perform sequential steps, or respond to prompts for additional data.

### 2.1. Enabling the interactive runner in Spring Shell 3.3

Starting in Spring Shell 3.3, **InteractiveShellRunner** is no longer enabled by default. Enable it with the property:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
~~~

If using Spring Shell 3.2.x or earlier, all three runners are enabled by default under standard configuration. When upgrading to 3.3.x, if the application suddenly stops showing a prompt, check the **spring.shell.interactive.enabled** property before investigating command registration.

### 2.2. When should interactive mode be avoided?

The interactive runner requires an interactive input source. It is not suitable for tasks invoked from a pipeline or CI without a human to enter responses. If a command needs to run automatically, pass complete options/arguments and use the non-interactive runner or script runner.

A command might request confirmation or prompt for additional data when run in an interactive session. For automated tasks, design explicit options so callers can pass decisions instead of waiting for a prompt.

## 3. NonInteractiveShellRunner: running a command from startup arguments

**NonInteractiveShellRunner** executes the command passed when launching the application without opening a prompt loop. When the command completes, the application exits.

Example:

~~~text
$ ./my-shell help
$ ./my-shell project-list
$ ./my-shell project-create --name=demo
~~~

The runner takes the process arguments and converts them into one or more commands to execute. The runner's API also lets you customize how arguments are mapped into a list of commands via the **setCommandsFromArgs(...)** method. A parser is used to parse the command string before the shell executes it.

In Spring Shell 3.3.x, **NonInteractiveShellRunner** is the only runner enabled by default. The corresponding configuration property is **spring.shell.noninteractive.enabled**:

~~~yaml
spring:
  shell:
    noninteractive:
      enabled: true
~~~

This property defaults to enabled in 3.3.x auto-configuration. You can still set it explicitly to **true** in the configuration file to make the application's intent clear.

### 3.1. Running a command from a CI script

A CI step can invoke the application directly:

~~~text
./my-shell project-deploy --environment=staging --version=1.8.2
~~~

The application receives the command and options, executes it, and exits. There is no need to keep a terminal open waiting for an operator to enter the next command.

In non-interactive mode, commands should receive all required data via options or arguments. Do not rely on prompts, keyboard input, or state that only existed in a previous REPL session.

## 4. ScriptShellRunner: running a script file at startup

**ScriptShellRunner** looks for a process argument starting with the **@** character. The part after that character is treated as the path to a script file. The runner reads the file, executes the commands inside it, and exits the application.

Example:

~~~text
$ ./my-shell @./scripts/prepare-environment.shell
~~~

The **prepare-environment.shell** file might contain commands:

~~~text
project status --id=42
environment select --name=staging
project deploy --id=42
project verify --id=42
~~~

The script runner is useful when a workflow consists of multiple commands in a fixed order. Operators can store the workflow in a file, commit it to version control, and rerun it whenever needed.

### 4.1. Enabling ScriptShellRunner

In Spring Shell 3.3.x, the script runner is not enabled by default. Enable it with:

~~~yaml
spring:
  shell:
    script:
      enabled: true
~~~

If the application needs both a REPL and startup scripts, you can enable both:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
~~~

In the configuration above, non-interactive is still explicitly enabled for readability; in Spring Shell 3.3.x it is already the default runner. When multiple runners are enabled simultaneously, the dispatching mechanism and priority order determine which runner handles the arguments.

### 4.2. ScriptShellRunner vs. the built-in script command

Distinguish between two ways of running a file:

- **ScriptShellRunner** operates at application startup. It accepts an **@file** argument, runs the script, and exits.
- The built-in **script** command is invoked from an already running shell. The user enters the script command to read a file and execute its commands directly within the current session.

Example of invoking the built-in command inside the shell:

While at the prompt, use **help script** to view the exact syntax of the script command for your running version. This command is useful when the user has already opened a REPL and wants to execute a sequence of operations without exiting the session. ScriptShellRunner is suitable when the script file itself is the startup input.

The Spring Shell 3.3 documentation notes that files for the built-in script command are read similarly to interactive shell input: lines starting with **//** are comments, and lines ending with a backslash can continue onto the next line. This allows a long command to be formatted across multiple lines in a file.

~~~text
// Pre-deployment checks
project status --id=42
project deploy --id=42 --environment=staging
~~~

Script files should be verified before running: the path exists, the contents follow valid syntax, and required options are present. Do not put real passwords or tokens in shared or repository-committed script files; use the runtime environment's secret mechanism.

## 5. Priority order of runners

Runners are ordered by priority. In the 3.x JLine API, the typical order is:

| Runner | @Order value | Role |
|---|---:|---|
| **ScriptShellRunner** | -100 | Queried first; handles `@file` arguments |
| **NonInteractiveShellRunner** | -50 | Handles commands from process arguments |
| **InteractiveShellRunner** | 0 | Opens the REPL when higher-priority runners do not claim handling |

**DefaultShellApplicationRunner** iterates through the runner list in order and delegates to the first runner that can handle the shell. Therefore, if both the script runner and the non-interactive runner are enabled, an **@file** argument is prioritized and handled first by the script runner.

Do not assume a runner will definitely execute solely because it is enabled. You must check the startup arguments, priority order, and whether the runner can handle the current input.

## 6. Enabling/disabling runners per environment

You can use Spring profiles to configure different execution modes between developer machines and automation environments.

Example **application-dev.yml** file enabling interactive mode:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: false
~~~

Example **application-ci.yml** file enabling non-interactive and script modes:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: true
~~~

Run the application with the appropriate profile:

~~~text
./my-shell --spring.profiles.active=dev
./my-shell --spring.profiles.active=ci @./scripts/ci-checks.shell
~~~

Check how the launcher and deployment environment pass arguments. Spring Boot options such as profiles must be recognized properly as application configuration; Spring Shell command tokens must be forwarded to the appropriate runner.

## 7. InteractionMode: restricting commands by shell mode

The runner determines how the shell receives input and executes. **InteractionMode** determines which commands are considered appropriate for the current mode.

Spring Shell 3.x has three values:

| Value | Meaning |
|---|---|
| **ALL** | Command is available in both modes |
| **INTERACTIVE** | Command is only suitable for interactive sessions |
| **NONINTERACTIVE** | Command is only suitable when running non-interactively |

By default, a command has **InteractionMode.ALL**. You can set the mode in the **@ShellMethod** annotation:

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class ModeSpecificCommands {

    @ShellMethod(
            key = "choose-from-menu",
            value = "Open a menu to choose an action.",
            interactionMode = InteractionMode.INTERACTIVE
    )
    public String chooseFromMenu() {
        return "Opening interactive menu";
    }

    @ShellMethod(
            key = "import-batch",
            value = "Import data in batch.",
            interactionMode = InteractionMode.NONINTERACTIVE
    )
    public String importBatch() {
        return "Data import request received";
    }
}
~~~

With programmatic registration, you can configure the same via **CommandRegistration.Builder**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.context.InteractionMode;

@Configuration
class ImportBatchCommandConfiguration {

    @Bean
    CommandRegistration importBatchCommand() {
        return CommandRegistration.builder()
                .command("import-batch")
                .interactionMode(InteractionMode.NONINTERACTIVE)
                .build();
    }
}
~~~

InteractionMode is metadata about command availability, not a toggle to enable or disable a runner. For example, setting a command to **INTERACTIVE** does not automatically enable **InteractiveShellRunner**. The application still needs to configure the appropriate runner.

## 8. ShellRunner and ShellApplicationRunner in 3.3

**ShellRunner** is the common contract for runners. **ShellApplicationRunner** is the component that integrates with the Spring Boot lifecycle and selects a runner to execute.

Spring Shell 3.3 adds the method:

~~~java
default boolean run(String[] args) throws Exception {
    return false;
}
~~~

The method takes the raw process arguments. The return value indicates whether the runner handled the run:

- Returns **true** when the runner has executed and no subsequent runner is needed.
- Returns **false** when the runner does not handle the current input so the coordinator can try the next runner.

The older methods accepting **ApplicationArguments**, namely **canRun(ApplicationArguments)** and **run(ApplicationArguments)**, were deprecated in 3.3.0 and marked for removal. When implementing your own **ShellRunner**, use **run(String[])**.

**DefaultShellApplicationRunner** is the default implementation. It receives the list of **ShellRunner** beans and dispatches to the first runner that can handle the shell. An application context should have only one **ShellApplicationRunner**; only replace it when the application truly requires custom dispatching rules.

There is no need to create custom runners for standard scenarios. The three built-in runners cover REPL, single-command execution, and script execution. Customization should only be considered when the application needs a different input source, argument parsing strategy, or dispatch rules.

## 9. Choosing the right mode

| Scenario | Recommended runner | Reason |
|---|---|---|
| Operator opens a terminal and enters multiple commands | InteractiveShellRunner | Keeps the session and prompt open |
| CI invokes a command and retrieves the result | NonInteractiveShellRunner | No prompt needed and exits after the command |
| A workflow has a fixed sequence of commands | ScriptShellRunner | Reads commands sequentially from a file |
| Want to run a script within an already open REPL session | Built-in script command | No need to restart the application |
| Command opens a menu or prompts the user | Interactive mode and InteractionMode.INTERACTIVE | Requires operator input |
| Command imports data in batch | Non-interactive mode and InteractionMode.NONINTERACTIVE | Can pass complete options/arguments |

A single CLI can support both human operators and automation. Keep business logic in shared services, while commands simply forward input to services and format the output. That way, the same business logic can be invoked from the REPL, direct commands, or scripts without duplicating code.

## 10. Common issues when configuring execution modes

| Symptom | Common cause | Resolution |
|---|---|---|
| 3.3 application starts and exits without a prompt | InteractiveShellRunner is not enabled | Set **spring.shell.interactive.enabled=true** |
| `@file` argument does not run | ScriptShellRunner is not enabled or path is wrong | Enable **spring.shell.script.enabled** and check the file |
| Command runs and the application exits immediately | Using NonInteractiveShellRunner | Enable interactive mode if you need to keep the session open |
| Interactive command does not appear in non-interactive mode | Command is restricted by InteractionMode.INTERACTIVE | Change the mode if the command actually supports both |
| Unsuitable command still appears in another mode | InteractionMode metadata is not declared properly | Set ALL, INTERACTIVE, or NONINTERACTIVE according to behavior |
| Script is treated as a normal command | Argument does not start with `@` or script runner is disabled | Check the argument syntax and script property |
| Custom runner is not invoked | A higher-priority runner claimed the arguments | Check priority order and the return value of run(String[]) |
| New code still uses run(ApplicationArguments) | API not updated since 3.3 | Migrate to run(String[]) |
| `exit` command has no effect in automated runs | Exit is designed to end a REPL session | Only use exit in interactive mode |

## 11. Testing execution modes

Do not test only command methods. You should also test how the application selects its runner:

1. **Interactive:** enable the interactive runner, start the shell, send multiple commands in the same session, and verify the session exits only when requested.
2. **Non-interactive:** pass a command via startup arguments, verify the command executes, and verify the process exits.
3. **Script:** enable the script runner, pass an `@file` argument, and verify the commands in the file execute in order.
4. **Runner disabled:** disable a runner and verify the corresponding mode is not selected.
5. **InteractionMode:** verify that an interactive-only command is unavailable in non-interactive mode and vice versa.
6. **Priority:** when multiple runners are enabled, verify `@file` is handled first by the script runner.
7. **Invalid input:** test nonexistent files, invalid command syntax, and missing options.
8. **Exit code:** verify the exit code reflects success or failure according to application design.
9. **Spring profiles:** verify that dev and CI configurations enable the right runners.
10. **Custom ShellRunner:** if present, verify run(String[]) returns true when handled and false when yielding to the next runner.

Spring Shell provides **ShellTestClient** for testing interactive and non-interactive sessions. For the script runner, write an integration test at the application startup level to confirm that the `@file` argument is recognized and the file is executed.

## 12. Differences to remember between Spring Shell 3.2 and 3.3

| Item | Spring Shell up to 3.2.x | Spring Shell 3.3.x |
|---|---|---|
| Default runners | All three runners enabled under standard config | Only NonInteractiveShellRunner enabled by default |
| Interactive REPL | Works out of the box with default config | Requires **spring.shell.interactive.enabled=true** |
| Script startup runner | Enabled by default | Requires **spring.shell.script.enabled=true** |
| Non-interactive runner | Enabled by default | Still enabled by default |
| ShellRunner API | Uses methods taking ApplicationArguments | Adds **run(String[])**; ApplicationArguments API deprecated |

When upgrading from 3.2.x to 3.3.x, review your runner configuration before debugging commands. An application that previously opened a prompt automatically may switch to running only non-interactively because the interactive runner is no longer enabled by default.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html) — the three runners, enable/disable properties, and changes from 3.2 to 3.3.
- [Spring Shell 3.3.4 — Built-in Script Command](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/script.html) — reading and running script files in a shell session, comments, and line continuation.
- [Spring Shell 3.3.0 API — InteractiveShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/InteractiveShellRunner.html) — runner that opens an interactive shell session.
- [Spring Shell 3.3.0 API — NonInteractiveShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/NonInteractiveShellRunner.html) — executing commands from process arguments and customizing args mapping.
- [Spring Shell 3.3.0 API — ScriptShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/ScriptShellRunner.html) — accepting `@`-prefixed arguments to run script files.
- [Spring Shell 3.3.0 API — ShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/ShellRunner.html) — the `run(String[])` contract and deprecated ApplicationArguments methods.
- [Spring Shell 3.3.0 API — DefaultShellApplicationRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/DefaultShellApplicationRunner.html) — dispatches to the first runner capable of handling the shell.
- [Spring Shell 3.3.4 — Interaction Mode](https://spring-shell.spring-doc.cn/docs/3.3.4/commands_interactionmode.en.html) — restricting commands by ALL, INTERACTIVE, and NONINTERACTIVE.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html) — examples of running the application in interactive and non-interactive modes.
