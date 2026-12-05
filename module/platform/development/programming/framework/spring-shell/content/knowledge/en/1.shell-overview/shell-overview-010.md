# Learning Path from First Command to Testable and Distributable Tool

Spring Shell turns a Spring application into a command-line tool (CLI). Users can open the shell to enter commands interactively, or invoke commands from a terminal and scripts to automate work. A good CLI requires more than a few annotated methods: commands must be easy to remember, parameters must be clear, errors must be actionable, output must suit both human readers and downstream programs, and all behavior must be tested before distribution.

This lesson follows a small project from start to finish. At each stage, you build another piece of a task-management CLI, from the first `hello` command to an application that can run automatically, be tested, and be packaged.

## 1. Define the work the CLI needs to solve

Before creating commands, describe the users and the tasks they need to accomplish. CLIs are usually well suited for tasks with clear inputs, repeatability, fast execution, or integration into automated workflows. For example: creating tasks, listing open tasks, marking a task as done, and exporting a report.

Draft a syntax outline upfront:

| Need | Planned command | Expected outcome |
| --- | --- | --- |
| Create task | `task-add --title "Write documentation"` | Creates a task and returns an identifier |
| List tasks | `task-list --status OPEN` | Displays currently open tasks |
| Complete task | `task-done --id 42` | Updates the status of task #42 |
| Export report | `task-export --format csv` | Exports data in CSV format |

Each command should express a single clear action. Use consistent naming, favoring verbs and nouns; give options clear names; and clearly specify which options are required and which have default values. Avoid making a single command read data, mutate data, and export reports all at once, as users will struggle to predict its effects.

Decide early how the commands will be used:

- **Interactive:** users open the shell, see a prompt, type commands, and receive suggestions.
- **Non-interactive:** a command is passed from the terminal, a script, or a CI system, returns output, and exits.
- **Scripted:** multiple commands execute in a prepared sequence.

These execution modes should share the same business logic. The difference lies only in how input is received and how results are presented.

## 2. Create the Spring Shell application and run the first command

Create a Spring Boot application using a JDK and Spring Boot version supported by your chosen Spring Shell release. Add the `org.springframework.shell:spring-shell-starter` dependency to the project. With Maven, the dependency looks like:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
    <version>${spring-shell.version}</version>
</dependency>
```

Declare the `spring-shell.version` property matching a Spring Shell version compatible with your project's Spring Boot version. Do not mix arbitrary versions merely because they are the latest; verify the compatibility matrix and release notes for the release you are using.

The application still starts like a standard Spring Boot application:

```java
@SpringBootApplication
public class TaskCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(TaskCliApplication.class, args);
    }
}
```

Create a command class and annotate it with `@ShellComponent`. Each method annotated with `@ShellMethod` is registered by Spring Shell as a command:

```java
@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "hello", value = "Send a greeting")
    public String hello(
            @ShellOption(value = {"--name", "-n"}, defaultValue = "friend")
            String name) {
        return "Hello, " + name + "!";
    }
}
```

In this example:

- `@ShellComponent` tells Spring Shell that this class contains commands.
- `@ShellMethod` declares a command named `hello` along with the description displayed in help.
- `@ShellOption` declares the `--name` option, its short alias `-n`, and the default value `friend`.
- The return value is the content Spring Shell displays to the user.

While the shell is running, enter `hello` to use the default value or `hello --name Ada` to pass a name. You can use `-n` instead of `--name`. Try invoking `help` and `help hello` to inspect the command list and command documentation. Help should be part of command design, not documentation tacked on at the end.

**Target outcome:** the application starts, the command appears in help, options receive the expected values, and default values work as intended.

## 3. Design parameters and validation rules

As a CLI grows, parameters commonly include strings, numbers, booleans, dates, paths, or lists of values. Spring Shell works with Spring's type conversion mechanism to convert user input into the corresponding Java types. Declare concrete types instead of accepting everything as `String` and parsing manually in multiple places.

For example, the command to add a task can accept a title and a priority:

```java
@ShellComponent
public class TaskCommands {

    private final TaskService taskService;

    public TaskCommands(TaskService taskService) {
        this.taskService = taskService;
    }

    @ShellMethod(key = "task-add", value = "Create a new task")
    public String add(
            @ShellOption(value = "--title") String title,
            @ShellOption(value = "--priority", defaultValue = "3") int priority) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("--title must not be blank");
        }
        if (priority < 1 || priority > 5) {
            throw new IllegalArgumentException("--priority must be between 1 and 5");
        }

        Task task = taskService.add(title.trim(), priority);
        return "Created task " + task.getId() + ": " + task.getTitle();
    }
}
```

This example illustrates two layers of checks. Spring Shell handles receiving and converting parameters; the command checks constraints tied to CLI invocation; `TaskService` must still protect business rules so other callers cannot create invalid data either. If the project uses Jakarta Bean Validation, you can add constraints and configure method validation appropriately, making sure to verify that validation is actually active in the application.

When designing options, apply these consistent rules:

- Use named options for parameters that are easy to confuse or likely to grow, such as `--from`, `--to`, and `--format`.
- Only set default values when those values are safe and meaningful in most scenarios.
- Validate numeric bounds, date formats, existing paths, and cross-parameter relationships before calling business logic.
- Error messages must clearly indicate the invalid parameter and how to fix it. Do not force users to read a stack trace to understand an input error.
- Do not pass secrets such as passwords or tokens directly in options if terminal history or process listings could expose them. Prefer environment variables, secret stores, or secure input mechanisms.

For commands that are only usable after connecting or signing in, Spring Shell provides a command availability mechanism. You can use `@ShellMethodAvailability` with an `Availability` result to mark a command ready or explain why it cannot currently run. This condition lets users know which step they need to perform before invoking the command.

## 4. Refine help and auto-completion

Command names, descriptions, and option metadata shape the help experience. Descriptions should start with a verb, clearly state the impact, and avoid repeating the command name. For options, explain units, formats, default values, and examples when usage is not self-evident.

Auto-completion (tab completion) helps users discover syntax and reduces typing errors. Spring Shell lets you provide value suggestions via a `ValueProvider` attached to an option. For example, a `--project` option can suggest names of projects the current user is permitted to access. Suggestion sources should fetch data from a service, reflect the current state, and avoid exposing resources the user lacks permission to view.

Avoid returning an entire dataset in the suggestion list if that list could be huge. Limit or filter results based on what the user has already typed. For fixed values, use a short list of suggestions; for dynamic data, use a provider that queries a service on demand.

Test help and completion alongside the actual command. An option may function properly yet remain hard to use if its name, description, or suggestions fail to reflect its behavior.

## 5. Build interactive flows and script mode

Not every task should force the user to type answers one by one. Use interactive prompts when users need guidance through choices or when a wrong choice carries significant consequences. For multi-step flows, Spring Shell provides interactive components and `ComponentFlow` to organize questions, selections, confirmations, and results.

For instance, a data deletion flow might ask the user to choose a scope, display the count of affected records, and ask for confirmation. The flow should clearly state the impending action and allow the user to cancel. For tasks frequently automated, provide explicit options so scripts can supply all data without waiting on prompts.

A command should obey the same business rules across both invocation modes:

```text
# Inside an interactive shell session
task-add --title "Write documentation" --priority 2

# Invoked from the terminal in configured non-interactive mode
java -jar task-cli.jar task-add --title "Write documentation" --priority 2
```

Non-interactive and script invocation syntax depend on your Spring Shell configuration and version. When implementing, verify the corresponding properties to enable/disable modes in the documentation for your release, then document the exact invocation in the README. Do not assume that a script configuration from an older version still applies to a newer version.

When designing for scripts:

- Do not prompt for manual input if all required values are already present in parameters.
- Avoid blocking indefinitely on prompts when standard input is not attached to a terminal.
- Use exit codes so scripts can distinguish success from failure.
- Keep output stable, without mixing prompts, banners, or diagnostic messages into machine-readable data.
- Ensure commands are safe to re-run, or clearly document the impact if repeated runs produce duplicate data.

## 6. Exit code conventions and error handling

A command running in a terminal must communicate its outcome to the calling program. A common convention is exit code `0` for success and non-zero codes for failure. A project should standardize the meanings of remaining codes, for example:

| Code | Suggested meaning | How scripts should react |
| --- | --- | --- |
| `0` | Command completed | Proceed to the next step |
| `1` | Unexpected execution error | Stop and record the error |
| `2` | Invalid parameters or invocation | Show usage and ask to fix input |
| `3` | Dependent service unavailable | May retry according to workflow policy |

This is a project convention, not a mandatory set of codes from Spring Shell. Configure the error-to-exit-code mapping mechanism using the API of your version and test exit codes at the process level. Do not check only displayed message strings, because scripts typically decide the next step based on exit codes.

Classify errors to respond at the right level:

- **Input errors:** name the wrong option or value and how to correct it.
- **Business errors:** explain why the request was rejected, such as a task already being completed.
- **Dependency errors:** report that a required service, database, or file is unreachable.
- **System errors:** log enough detail for investigation while displaying a concise message to the user.

Do not catch all exceptions and return a success string. If a command fails, the process status must also reflect failure. Avoid putting all retry, connection, or transaction policies inside the command layer; move those behaviors into services for easier testing.

## 7. Design output for humans and programs

Output is part of the CLI contract. Interactive users usually need readable tables, clear statuses, and confirmation messages. Scripts need structured, stable data that does not depend on terminal column alignment.

Choose formats by purpose:

| Format | Suitable use case | Notes |
| --- | --- | --- |
| Plain text | Success messages, guidance, and errors | Concise, clearly stating the action taken |
| Table | Listing or comparing data in a terminal | Include column headers and sensible width limits |
| JSON | Integrating with other programs | Keep field names and data types stable |
| CSV | Exchanging tabular data with other tools | Escape commas, quotes, and newlines properly |

For `task-list`, you can support `--format table` for human users and `--format json` for pipelines. For `task-export`, clearly define whether data goes to a file or standard output, how existing files are handled, and what exit code is returned when writing fails.

Separate result data from diagnostic logs. If output is fed as input to another command, logs, banners, colors, and prompts must not corrupt the data. Use consistent field names, sort results deterministically when appropriate, and state units for values. For large outputs, consider pagination or streaming directly to a file instead of buffering everything in memory.

## 8. Organize code for extensibility

Commands form the interface layer communicating with the terminal. They should read parameters, validate CLI-syntax conditions, call services, and translate results into output. Business logic should not depend on Spring Shell.

A simple structure might look like this:

```text
src/main/java/com/example/taskcli/
├── TaskCliApplication.java
├── command/
│   ├── GreetingCommands.java
│   └── TaskCommands.java
├── service/
│   └── TaskService.java
├── domain/
│   └── Task.java
└── config/
    └── ShellConfiguration.java

src/test/java/com/example/taskcli/
├── command/
└── service/
```

While the project is small, there is no need to create a package for every single class. Keep boundaries understandable: commands depend on services; services enforce business rules; the domain models data; shell configuration centralizes shared settings. This structure lets you swap the CLI layer or invoke the same business logic from another API without rewriting logic.

## 9. Test from individual methods to the real process

CLI testing needs to cover both business logic and how Spring Shell interprets commands. Partition tests by scope to locate failures quickly.

**Unit tests for services** verify business rules without starting the shell: creating tasks, enforcing priority bounds, transitioning states, filtering, and exporting data. This is the right place to cover numerous edge cases.

**Unit tests for commands** verify translating service outcomes into messages and how commands handle already-converted inputs. For example:

```java
class GreetingCommandsTest {

    @Test
    void greetsTheGivenName() {
        GreetingCommands commands = new GreetingCommands();

        assertEquals("Hello, Ada!", commands.hello("Ada"));
    }
}
```

The method is called directly in this unit test, so the test does not verify whether Spring Shell applies default values or parses options. Verify those behaviors in integration tests.

**Integration tests with Spring Shell** boot the Spring context and use `ShellTestClient` provided by Spring Shell to run commands in an environment close to the real application. Verify that commands are registered, options are converted, default values apply, help renders accurately, validation errors are reported, and completion produces appropriate suggestions. Exact test client syntax should follow the documentation for your project's Spring Shell version.

**End-to-end tests** launch the packaged JAR as a child process using `ProcessBuilder`. Check exit codes, standard output, standard error, Vietnamese character encoding, handling of paths containing spaces, and behavior when parameters are missing. This catches defects that only surface after packaging or when running in a real terminal environment.

A minimum test matrix should include:

| Group | Cases to verify |
| --- | --- |
| Syntax | Valid commands, nonexistent commands, missing required options |
| Conversion | Numbers, booleans, dates, paths, and default values |
| Validation | Blank strings, out-of-range values, invalid parameter combinations |
| Help | Command listing, per-command help, and option descriptions |
| Completion | Static suggestions, dynamic suggestions, and empty-result cases |
| Interactive flows | Selection, confirmation, cancellation, and behavior without a terminal |
| Scripts | Multi-command execution, mid-run failures, and exit codes |
| Output | Table, JSON, CSV, Unicode, and empty datasets |
| Packaging | Running the JAR in a clean environment with required configuration |

Do not merely assert that a command returns a string. Verify side effects on data, process status, and integration with programs invoking the CLI.

## 10. Package and distribute

Once tests pass, package the application as an executable JAR using the Spring Boot Maven Plugin. With Maven Wrapper on macOS/Linux:

```bash
./mvnw clean verify
```

On Windows PowerShell:

```powershell
.\mvnw.cmd clean verify
```

After a successful build, run the JAR produced in the `target` directory:

```bash
java -jar target/task-cli.jar
```

The actual artifact name depends on your project's Maven configuration. Use the exact generated filename and verify that the JAR contains the required dependencies. Re-run critical commands from the JAR to ensure behavior works outside the IDE as well.

A distribution package should include:

- The executable JAR and a clear version number.
- A README describing JDK requirements, installation steps, launch usage, commands, options, and exit codes.
- A sample configuration file containing no secrets.
- Launch scripts if you need to standardize JVM flags, environment variables, or configuration paths.
- Upgrade notes and configuration compatibility guidance across versions.

If users do not want to install a JDK themselves or need a uniform runtime environment, you can distribute via container. If startup time and footprint are strict requirements, you can evaluate native images once the JAR build works reliably; in that case, also verify library compatibility, reflection, resources, and native build configuration. This is an optional deployment choice, not a prerequisite for completing a standard Spring Shell CLI.

Before releasing, test installing and running the package in a clean environment matching user machines. Verify configuration, file permissions, encoding, logs, exit codes, and help output. Record the application version and bug-reporting instructions so users can supply useful details when requesting support.

## 11. Capstone practice exercise

Build a complete task-management CLI meeting the following requirements:

1. Create `task-add` accepting `--title` and `--priority`; title must not be blank, and priority must be between 1 and 5.
2. Create `task-list` supporting filtering by `--status` and limiting row count with `--limit`.
3. Create `task-done` accepting `--id`; if the task is not found, return a clear message and a failure exit code.
4. Add help and auto-completion for task statuses or project names.
5. Build a confirmation flow before a bulk delete operation; also provide a way to pass complete flags so scripts do not have to answer prompts.
6. Allow `task-list` to output tables for humans and JSON for other programs.
7. Write unit tests for services, integration tests for commands, and end-to-end tests running the JAR.
8. Package the app, write a README, and test running it in a clean environment.

Upon completion, you should be able to explain how each command receives data, how errors map to messages and exit codes, which output targets humans vs. scripts, which tests guard each behavior, and how users install the release package.

## 12. Learning path self-assessment

| Stage | Completion criteria |
| --- | --- |
| First command | Command is registered and callable from the shell |
| Parameters | Options, data types, and default values work accurately |
| Validation | Invalid input is rejected with helpful messages |
| Help and completion | Users can discover syntax and valid values |
| Interactive and script | Same business logic works across both usage modes |
| Exit codes and output | Scripts detect outcomes; output has a stable format |
| Testing | Unit, integration, and end-to-end tests cover key behaviors |
| Distribution | JAR installs and runs in a clean environment |

Complete each stage before adding more complexity. Once a command has a clear contract, understandable errors, stable output, and tests running against the JAR, you have the foundation to grow the CLI into a dependable tool for both users and automated workflows.
