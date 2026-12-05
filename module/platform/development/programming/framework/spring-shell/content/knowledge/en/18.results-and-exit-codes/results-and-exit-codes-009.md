# Distinguishing Command-Not-Found Errors from Handler-Method Errors

When running a Spring Shell application, two invalid command lines can fail at completely different stages. If the user mistypes the command name, the shell cannot find a command to invoke. If the user types the right name but the handler method fails, the command was found and the method already started running. These two cases have different causes, handling mechanisms, and diagnostic approaches.

In the legacy annotation model of Spring Shell 3.x, a command-not-found error is represented by `CommandNotFound` and handled by `CommandNotFoundResultHandler`. Exceptions thrown inside a command method go through exception resolving and result handling. Understanding this boundary helps you choose the right place to customize messages, map exit codes, and write tests.

This lesson belongs to the SPRING_SHELL scope: building CLIs with commands, parameters, validation, help, completion, results, and exit codes. The content focuses on Spring Shell 3.1.x while highlighting key changes in Spring Shell 4.x to avoid mixing APIs across the two generations.

## 1. Lifecycle of processing a command

Before classifying errors, it helps to understand which steps a command goes through:

~~~mermaid
flowchart TD
    A["User enters command line"] --> B["Parser analyzes tokens and options"]
    B --> C["Find CommandRegistration"]
    C --> D{"Matching command?"}
    D -- "No" --> E["CommandNotFound"]
    E --> F["CommandNotFoundResultHandler"]
    D -- "Yes" --> G{"Command available?"}
    G -- "No" --> H["CommandNotCurrentlyAvailable"]
    G -- "Yes" --> I["Resolve and convert parameters"]
    I --> J{"Parameters valid?"}
    J -- "No" --> K["Parser / conversion / validation error"]
    J -- "Yes" --> L["Invoke command method"]
    L --> M{"Method succeeded?"}
    M -- "No" --> N["ExceptionResolver / ThrowableResultHandler"]
    M -- "Yes" --> O["ResultHandler renders result"]
~~~

Errors can be grouped into four main categories:

1. **Command not found:** the shell cannot find a command registration matching the name the user entered.
2. **Unable to prepare parameters:** the command exists, but an option, argument, data type, or validation constraint is invalid; the method may not be invoked at all.
3. **Command unavailable:** the command exists, but an application state condition does not allow execution yet.
4. **Error inside the handler method:** the command was found, parameters were prepared, and the method throws an exception while running business logic.

This lesson focuses on group 1 and group 4. The other two groups are covered so readers do not confuse them with those two cases.

## 2. What is a command-not-found error?

A command-not-found error occurs when Spring Shell cannot map the input line to any registered command. The command method is not invoked because the shell has not found a target to execute.

Suppose an application has the command:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(value = "List projects.", key = "project list")
    public String list() {
        return "Project list";
    }
}
~~~

The user enters a misspelled name:

~~~text
shell:> projcet list
No command found for 'projcet list'
~~~

The name `projcet list` does not match the `project list` command, so Spring Shell treats this situation as a non-existent command.

### 2.1. CommandNotFound in Spring Shell 3.x

In the Spring Shell 3.1.x API, `org.springframework.shell.CommandNotFound` is a `RuntimeException` created when no command maps to the input.

This exception stores several useful pieces of information:

| Information | Method |
|---|---|
| Parsed words | `getWords()` |
| Known registrations at the time of error creation | `getRegistrations()` |
| Raw user input line | `getText()` |
| Error message | `getMessage()` |

Although `CommandNotFound` extends `RuntimeException`, do not treat it as an exception thrown by a command method. It is a framework signal indicating that command lookup failed.

### 2.2. Default result handler

Spring Shell 3.x registers `CommandNotFoundResultHandler` to handle results of type `CommandNotFound`. The default message has the form:

~~~text
shell:>missing
No command found for 'missing'
~~~

`CommandNotFoundResultHandler` is a `ResultHandler<CommandNotFound>`. It uses `CommandNotFoundMessageProvider` to produce the displayed message.

This mechanism separates command lookup from message formatting. Therefore, when you want to change the "command not found" message, customize the corresponding message provider. Do not use a command method's `@ExceptionResolver` for this case.

## 3. What is an error inside the handler method?

An error inside the handler method occurs after Spring Shell has found the command and begun calling the registered method.

Example:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(value = "Show a project.", key = "project show")
    public String show(@ShellOption("--id") long id) {
        if (id == 404) {
            throw new IllegalStateException("Project service is unavailable");
        }

        return "Project " + id;
    }
}
~~~

The user enters:

~~~text
shell:> project show --id 404
~~~

The command name is valid, and the `--id` option converts to `long` as well. Spring Shell calls `show(404)`, and then the method throws `IllegalStateException`.

This is an error during command execution. It is not `CommandNotFound`, because the `project show` command was found.

Common causes:

- Record not found in the repository.
- External service not responding.
- Unable to read or write a file.
- Business data violates a condition.
- Programming errors such as `NullPointerException` or `IllegalStateException`.
- An exception from the service layer propagated directly or wrapped in another exception.

## 4. Distinguishing the two error types

| Criterion | Command not found | Exception in command method |
|---|---|---|
| Stage where it occurs | Looking up command registration | After invoking the method |
| Does the command exist? | No registration matches the input | A command registration exists |
| Does the handler method run? | No | Yes |
| Signal in Spring Shell 3.x | `CommandNotFound` | Exception thrown by the method or business layer |
| Default handler | `CommandNotFoundResultHandler` | Exception resolvers and `ThrowableResultHandler` |
| Where to customize the message | `CommandNotFoundMessageProvider` | `@ExceptionResolver` or `CommandExceptionResolver` |
| Investigation direction | Command name, alias, registration, component scan | Stack trace, cause, service, data, and business logic |

Side-by-side example:

~~~text
shell:> project sho
No command found for 'project sho'

shell:> project show --id 404
Project 404 was not found
~~~

The first line matches no registered command. The second line successfully invokes the command and receives a business error message handled by an exception resolver.

## 5. Similar cases that are neither of the two errors above

When diagnosing issues, also distinguish unavailable commands and parameter errors.

### 5.1. Command exists but is not currently available

Spring Shell can register a command yet temporarily disallow calling it based on application state.

For example, a `download` command only works after connecting:

~~~java
@ShellComponent
public class RemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the server.")
    public String connect() {
        connected = true;
        return "Connected";
    }

    @ShellMethod("Download data.")
    public String download() {
        return "Download completed";
    }

    public Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

Before connecting:

~~~text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
~~~

The `download` command still exists and is registered. It is simply unavailable. Spring Shell 3.x represents this case with `CommandNotCurrentlyAvailable`.

Do not treat this case as command-not-found or as a business error inside the method. Check `Availability` and application state.

### 5.2. Command exists but an option or argument is invalid

Example:

~~~text
shell:> project show --id abc
~~~

If the `id` parameter is of type `long`, the string `abc` cannot be converted to a number. The error occurs during parameter parsing or resolution, before the method is invoked.

Similarly, the following situations are not command-not-found errors:

- Missing required option.
- Using an undeclared option.
- Unable to convert a string to a Java type.
- Parameter validation failure.
- Wrong number of arguments (arity mismatch).

Spring Shell 3.x has resolvers and result handlers dedicated to parsing, conversion, and validation errors. Do not try to catch these errors with a `catch` inside the command method, because the method may not have been invoked.

For Bean Validation errors on parameters, Spring Shell 3.x has `ParameterValidationExceptionResultHandler` to display validation errors on the terminal. This is still a failure at the parameter-preparation step, before the command method executes.

### 5.3. Error during application startup

If Spring fails to create a bean containing `@ShellComponent`, its commands may not be registered. A user entering that command after the application starts may see a command-not-found error.

In that case, the root cause lies in startup or component scanning. Check startup logs, scanned packages, auto-configuration conditions, and bean status.

## 6. Customizing the command-not-found message

In Spring Shell 3.x, you can register a `CommandNotFoundMessageProvider` bean to change the default message.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.result.CommandNotFoundMessageProvider;

@Configuration
public class ShellErrorConfiguration {

    @Bean
    CommandNotFoundMessageProvider commandNotFoundMessageProvider() {
        return context -> {
            String input = context.text();

            return "Unknown command '" + input
                    + "'. Run 'help' to see available commands.";
        };
    }
}
~~~

When a user enters a non-existent command, the message provider receives a `ProviderContext` containing details about the input and known command registrations.

Information available in the context includes:

- `commands()`: parsed command words.
- `error()`: the corresponding error, typically `CommandNotFound`.
- `registrations()`: registrations known at handling time.
- `text()`: raw input line.

Include only helpful information for the user in the message. There is no need to print the entire registration list or a stack trace when the user merely mistyped a command name.

Customizing `CommandNotFoundMessageProvider` only changes the command-not-found error message. It does not catch exceptions thrown by command methods and does not replace `CommandExceptionResolver`.

## 7. Handling exceptions from command methods with @ExceptionResolver

For commands declared with `@ShellComponent` and `@ShellMethod`, Spring Shell 3.x lets you declare exception-handling methods with `@ExceptionResolver`.

Example of a business exception:

~~~java
public class ProjectNotFoundException extends RuntimeException {

    private final long projectId;

    public ProjectNotFoundException(long projectId) {
        super("Project " + projectId + " was not found");
        this.projectId = projectId;
    }

    public long getProjectId() {
        return projectId;
    }
}
~~~

Command throwing an exception when the project is not found:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod(value = "Show a project.", key = "project show")
    public String show(@ShellOption("--id") long id) {
        return projectService.findById(id)
                .map(Project::toString)
                .orElseThrow(() -> new ProjectNotFoundException(id));
    }
}
~~~

Add an exception resolver in the same `@ShellComponent`:

~~~java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public CommandHandlingResult handleProjectNotFound(
        ProjectNotFoundException exception) {

    return CommandHandlingResult.of(
            "Project " + exception.getProjectId() + " was not found",
            4);
}
~~~

When `show()` throws `ProjectNotFoundException`, a matching resolver can turn the exception into a friendly message and exit code `4` for non-interactive mode.

Key points:

- A resolver method is not a command; do not mark it with `@ShellMethod`.
- Declare the exact exception parameter type to handle.
- `@ExceptionResolver` applies to methods within the command component.
- If an exception is wrapped inside another exception, Spring Shell can search along the cause chain.
- When multiple resolvers match, a root-level match is normally prioritized over a match appearing only as a cause.

Avoid writing a resolver that catches every `Throwable` and returns a generic message for all errors. Doing so easily hides programming bugs and loses diagnostic details.

## 8. Choosing the result and exit code in @ExceptionResolver

In Spring Shell 3.x, `@ExceptionResolver` supports several return types:

| Return type | Meaning |
|---|---|
| `String` | String displayed on the shell; default exit code is `1` |
| `CommandHandlingResult` | Allows returning an explicit message and exit code |
| `void` | Resolver is considered to have handled the exception; default exit code is `0` |

Example returning a string with a custom exit code:

~~~java
import org.springframework.shell.command.annotation.ExitCode;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
@ExitCode(code = 4)
public String handleProjectNotFound(ProjectNotFoundException exception) {
    return "Project " + exception.getProjectId() + " was not found";
}
~~~

Or returning `CommandHandlingResult`:

~~~java
@ExceptionResolver
public CommandHandlingResult handleProjectNotFound(
        ProjectNotFoundException exception) {

    return CommandHandlingResult.of(
            "Project " + exception.getProjectId() + " was not found",
            4);
}
~~~

Pay special attention when a resolver returns `void`: Spring Shell considers the exception handled and defaults the exit code to `0`. If this is still an error that must be reported to CI or scripts, specify `@ExitCode` or use `CommandHandlingResult` with a non-zero exit code.

`CommandHandlingResult.exitCode()` only matters in non-interactive mode. In the interactive REPL, the shell keeps running and the user can enter the next command.

## 9. Using CommandExceptionResolver at application or command registration scope

In addition to `@ExceptionResolver`, Spring Shell 3.x provides the `CommandExceptionResolver` interface to handle exceptions during command processing.

A resolver can be registered:

- Globally as a Spring bean.
- Specifically for a `CommandRegistration`.

Example of a global resolver:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

@Configuration
public class CommandErrorConfiguration {

    @Bean
    CommandExceptionResolver projectExceptionResolver() {
        return exception -> {
            if (exception instanceof ProjectNotFoundException notFound) {
                return CommandHandlingResult.of(
                        "Project " + notFound.getProjectId() + " was not found",
                        4);
            }

            // Return null so the next resolver or default handling continues.
            return null;
        };
    }
}
~~~

When only one command needs a dedicated resolver, attach the resolver to `CommandRegistration`:

~~~java
CommandExceptionResolver projectExceptionResolver = exception -> {
    if (exception instanceof ProjectNotFoundException notFound) {
        return CommandHandlingResult.of(
                "Project " + notFound.getProjectId() + " was not found",
                4);
    }
    return null;
};

CommandRegistration.builder()
        .command("project show")
        .withErrorHandling()
            .resolver(projectExceptionResolver)
            .and()
        .build();
~~~

A resolver declared on a command is evaluated before global resolvers. This fits when error rules apply only to a single command or command group.

Avoid registering multiple resolvers at the same scope handling the same exception unless necessary. Define clear precedence so a broad resolver does not shadow a specialized resolver.

## 10. Unhandled exceptions and ThrowableResultHandler

If an exception is not handled by a resolver, it continues through `ResultHandlerService` and is rendered by a matching `ResultHandler`.

Spring Shell 3.x has `ThrowableResultHandler` to handle `Throwable` objects.

According to its Javadoc:

- The exception message is displayed in red.
- The handler stores the most recent exception it handled.
- In interactive mode, users can run the `stacktrace` command to inspect details.
- In non-interactive mode, the stack trace is printed because there is no shell session left to run an inspection command.

Example:

~~~text
shell:> project show --id 404
Project service is unavailable

shell:> stacktrace
java.lang.IllegalStateException: Project service is unavailable
    at com.example.ProjectService.findById(ProjectService.java:42)
    ...
~~~

`stacktrace` is a built-in command in the Spring Shell 3.x model. It displays the stack trace of the most recent error, which is helpful when a short message is not enough to identify the cause.

In production environments, consider what information is safe to show users. Stack traces can contain class names, file paths, connection info, or internal details. You can keep user-facing messages brief and write details to protected logs.

## 11. Default exit codes in Spring Shell 3.x

Exit codes are most meaningful when commands run in non-interactive mode, because the process exits and returns a code to the OS shell or CI runner.

According to the Spring Shell 3.1.6 documentation, the defaults are:

| Outcome | Exit code |
|---|---:|
| Error when parsing command options | `2` |
| General error | `1` |
| No error | `0` |

The documentation also supports configuring exception-to-exit-code mappings per `CommandRegistration`.

Distinguish clearly:

- Option parsing errors happen before the method runs.
- Exceptions in the method are execution errors.
- Command not found is handled through a specialized result handler.
- `CommandHandlingResult` lets resolvers return explicit exit codes in non-interactive mode.

The documentation clearly describes default codes for option parsing errors, general errors, and success; do not guess a custom code for `CommandNotFound` solely from its message text. Verify exit codes for your actual version and runner with a process-level test.

### 11.1. Mapping exceptions on command registration

For commands registered via builder, Spring Shell 3.x supports mapping exceptions to exit codes:

~~~java
CommandRegistration.builder()
        .command("project show")
        .withExitCode()
            .map(ProjectNotFoundException.class, 4)
            .and()
        .build();
~~~

You can use a mapping function to read codes from exceptions or handle multiple exception types. The 3.1.6 documentation states that this style of exit code configuration is not declared directly via command annotations.

For annotated commands, use `@ExceptionResolver`, `@ExitCode`, or `CommandHandlingResult` to control exception handling.

### 11.2. Checking exit codes at the OS level

Do not check only terminal messages. In CI, check the actual process exit code.

Bash:

~~~bash
java -jar customer-cli.jar project show --id 404
echo $?
~~~

PowerShell:

~~~powershell
java -jar customer-cli.jar project show --id 404
$LASTEXITCODE
~~~

If a test only asserts that the screen contains "Project not found", it has not yet proven that the process returned the expected exit code.

## 12. Do not use exceptions to replace normal business outcomes

Not every "no data" outcome needs to throw an exception.

Examples:

- User looks up a non-existent project: may be a business error requiring explicit handling.
- User runs `project list` when no projects exist yet: may be a valid result returning an empty list.
- User types a wrong command name: a framework command-resolution error.
- User passes an invalid option: a parse or validation error.

Decide based on business semantics. An exception should represent a situation where normal flow cannot continue or an error condition that the caller must handle.

Example of a valid empty result:

~~~java
@ShellMethod("List projects.")
public String list() {
    List<Project> projects = projectService.findAll();

    if (projects.isEmpty()) {
        return "No projects found";
    }

    return projects.stream()
            .map(Project::getName)
            .collect(Collectors.joining("\n"));
}
~~~

If the method returns a message string like the one above, Spring Shell treats it as a normal command result. It does not generate an error code just because the string contains "No projects found".

If you want CI to treat a condition as a failure, throw an exception or use an intentional result/exit-code mechanism.

## 13. Designing exceptions for easy diagnostics

Exceptions in command methods should carry enough context to diagnose the issue without exposing sensitive data.

A business exception can include:

- A dedicated exception type, such as `ProjectNotFoundException`.
- The related resource ID or identifier.
- A short, clear message.
- The original `cause` if wrapped from a lower layer.

Example:

~~~java
public class ProjectImportException extends RuntimeException {

    public ProjectImportException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

When wrapping an exception:

~~~java
try {
    importService.importFile(file);
}
catch (IOException exception) {
    throw new ProjectImportException(
            "Unable to import project file",
            exception);
}
~~~

Preserve `cause` so the stack trace still points to the root error. Never create a new exception with only a message and drop the cause when incident investigation will need it.

Avoid:

- Catching `Exception` and ignoring it.
- Catching `Throwable` to hide every failure.
- Returning an error string as a normal success result without setting exit status.
- Logging the same exception at multiple layers, duplicating stack traces.
- Putting passwords, tokens, or personal information into messages.
- Calling `System.exit()` inside a command method to force the process to terminate.

## 14. Symptom-based diagnostic workflow

When a user reports that a command does not run, follow this order.

### Step 1: Check the command name

Verify registered names and aliases. Use `help` to list commands:

~~~text
shell:> help
~~~

If the shell returns `No command found`, check the command name, aliases, and whether the component was scanned.

### Step 2: Check availability status

If the command appears in help yet does not run, check the availability method or application state. An unavailable command returns a reason rather than reporting that the command does not exist.

### Step 3: Check options and arguments

Verify option names, required values, data types, and validation rules. If the method is never invoked, the error likely occurred in the parser or parameter resolver.

### Step 4: Check whether the method was invoked

Set a breakpoint or log at the start of the method. If the method ran before failing, investigate the service, repository, file system, network, or business logic.

### Step 5: Inspect the exception and cause

In the REPL, use `stacktrace` to inspect the latest error. In non-interactive mode, inspect printed stack traces and logs.

### Step 6: Check resolvers

Verify whether the exception matches an `@ExceptionResolver` or `CommandExceptionResolver`. If a resolver returns `null`, the exception continues through the handling chain.

### Step 7: Check exit codes

Run the command in non-interactive mode and read `$?` or `$LASTEXITCODE`. Verify the exit code matches application policy.

## 15. Testing command-not-found and handler-method errors

Test both scenarios separately. Spring Shell 3.1.x provides `spring-shell-test`, `@ShellTest`, and `ShellTestClient` to simulate the shell.

Example interactive test:

~~~java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class ProjectCommandErrorTests {

    @Autowired
    ShellTestClient client;

    @Test
    void reportsUnknownCommand() {
        InteractiveShellSession session = client
                .interactive()
                .run();

        session.write(
                session.writeSequence()
                        .text("project sho")
                        .carriageReturn()
                        .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("No command found"));
    }

    @Test
    void reportsExceptionFromCommandMethod() {
        InteractiveShellSession session = client
                .interactive()
                .run();

        session.write(
                session.writeSequence()
                        .text("project show --id 404")
                        .carriageReturn()
                        .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Project 404 was not found"));
    }
}
~~~

In the first test, the command does not exist and the method is not invoked. In the second test, the command was resolved and the exception resolver converted the business exception into a message.

Add further test cases:

| Scenario | What to verify |
|---|---|
| Command typo | Command-not-found message is shown |
| Valid alias | Alias resolves just like the command |
| Unavailable command | Reason from availability is shown |
| Invalid option | Method has not run and parser reports an error |
| Validation failure | Validation details are shown |
| Method throws exception | Throwable handler or exception resolver handles it |
| Exception caught by resolver | Message and exit code are correct |
| Exception not caught by resolver | Stack trace or default message is correct |
| Non-interactive command fails | Process returns the expected exit code |
| Interactive command fails | Shell can still accept the next command |

Simulated terminal tests verify displayed content. To verify the JVM exit code, run a non-interactive process and read the OS exit code or write a process-level integration test.

## 16. Differences in Spring Shell 4.x

Spring Shell 4.x changes the exception-handling API alongside the command programming model.

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| `CommandNotFound` in the legacy model | `CommandNotFoundException` in `CommandExecutor` of the new command model |
| `CommandExceptionResolver` | `ExitStatusExceptionMapper` |
| `CommandHandlingResult` | `ExitStatus` |
| `@ExceptionResolver` for component methods | `@Command(exitStatusExceptionMapper = "...")` or builder configuration |
| `CommandNotFoundMessageProvider` | This customization hook was removed in the 4.0 redesign |

In Spring Shell 4.0.x's new command API, `CommandExecutor.execute()` can throw:

- `CommandNotFoundException` if the command is not found.
- `CommandExecutionException` if an error occurs while executing the command.

`CommandExecutionException` has constructors taking a message, cause, and from 4.0.2 onward can accept an exit code directly.

Spring Shell 4.x uses `ExitStatusExceptionMapper` to map exceptions to `ExitStatus`. `ExitStatus` describes the command's code and status; it does not automatically equal the JVM process exit code.

In particular, the migration guide notes that 3.x's `CommandNotFoundMessageProvider` and `CommandNotFoundResultHandler` were removed in the 4.0 redesign. Therefore, do not copy 3.x custom message provider configurations directly to 4.x.

Example declaring a mapper for the new annotation command:

~~~java
@Command(
        name = "project show",
        exitStatusExceptionMapper = "projectExitStatusMapper")
public void show(@Option(longName = "id") long id) {
    projectService.findById(id)
            .orElseThrow(() -> new ProjectNotFoundException(id));
}

@Bean
ExitStatusExceptionMapper projectExitStatusMapper() {
    return exception -> {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(4, "Project was not found");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
~~~

This is the API of the new annotation model in Spring Shell 4.x. Do not copy this example verbatim into a 3.x application using `@ShellComponent` and `@ShellMethod`.

## 17. Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Wrong command name, yet business resolver does not run | `CommandNotFound` happens before the method is called | Use `CommandNotFoundMessageProvider` in 3.x |
| Command exists, yet method is not called | Option parsing, conversion, or validation error | Check the parser and parameter resolvers |
| Command does not run due to state | Availability returned unavailable | Check the availability method and state |
| Method throws exception, yet message is too generic | No dedicated resolver | Create an exception type and `@ExceptionResolver` |
| Resolver fails to catch the exception | Exception type mismatch or exception is inside a cause | Check root/cause and resolver parameter type |
| Resolver returns `null` | Resolver intentionally delegates to the next resolver | Check resolver ordering and default handling |
| Exception handled, yet exit code is 0 | Resolver returns `void` or omits an exit code | Return `CommandHandlingResult` or use `@ExitCode` |
| CI receives an unexpected exit code | Only tested terminal output, not process status | Run a non-interactive process-level test |
| Using `@ExceptionResolver` for command not found | Wrong handling stage | Customize the dedicated result handler/provider |
| Using 3.x APIs in Spring Shell 4 | Exception handling API changed | Use `ExitStatusExceptionMapper` and the new API |

## 18. Hands-on exercise: classifying and handling project errors

Create a Spring Shell application with commands:

~~~text
project list
project show --id <id>
~~~

Requirements:

1. Register both commands with `@ShellMethod`.
2. Enter a wrong command name and observe `CommandNotFound`.
3. Throw `ProjectNotFoundException` when the ID does not exist.
4. Create an `@ExceptionResolver` handling `ProjectNotFoundException`.
5. Return a friendly message along with exit code `4`.
6. Try entering a non-numeric ID to observe the conversion error before the method runs.
7. Create an unavailable command using `Availability`.
8. Write separate tests for command not found, method exception, parse error, and unavailable.
9. Run the command non-interactively and check the exit code.
10. Run the interactive REPL, trigger an error once, and then run `stacktrace`.

Expected scenario:

~~~text
shell:> project sho
No command found for 'project sho'

shell:> project show --id abc
Invalid value for option --id

shell:> project show --id 404
Project 404 was not found

shell:> stacktrace
...
~~~

After the exercise, explain why the first three lines belong to three different stages and why a single exception resolver should not be used to handle all of them.

## 19. Implementation checklist

- [ ] Determine whether the command has a registration.
- [ ] Distinguish `CommandNotFound` from exceptions thrown by a command method.
- [ ] Check whether a command is unavailable before investigating method logic.
- [ ] Test parsing, conversion, and validation separately from execution errors.
- [ ] Use `CommandNotFoundMessageProvider` for command-not-found messages in 3.x.
- [ ] Use `@ExceptionResolver` or `CommandExceptionResolver` for exceptions from command processing.
- [ ] Keep dedicated exception types for predictable business errors.
- [ ] Preserve `cause` when wrapping exceptions.
- [ ] Never catch and swallow programming bugs.
- [ ] Return a non-zero exit code only when the command actually fails.
- [ ] Do not let a default `void` resolver accidentally turn an error into exit code 0.
- [ ] Test command not found and method exceptions separately.
- [ ] Check exit codes at the process level in non-interactive mode.
- [ ] Use the exception-handling API matching your Spring Shell version.

## 20. Conclusion

A command-not-found error occurs when Spring Shell cannot map input to a command registration. In Spring Shell 3.x, the framework creates `CommandNotFound` and uses `CommandNotFoundResultHandler` to display a message. The command method is never invoked in this situation.

An exception inside the handler method occurs after the command has been found and the method has started running. The exception flows through `CommandExceptionResolver`, `@ExceptionResolver`, and `ResultHandler`; if unhandled, `ThrowableResultHandler` displays an error message and provides a stack trace.

Identify the exact stage where an error occurs before choosing how to handle it. Separating command-not-found, command-unavailable, parameter errors, and business exceptions keeps messages accurate, exit codes reliable, and tests easy to understand.

## References

- [Spring Shell 3.1.6 Reference: Exception Handling](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Command Not Found](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: `CommandNotFound`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/CommandNotFound.html)
- [Spring Shell 3.1 API: `CommandNotFoundMessageProvider`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/result/CommandNotFoundMessageProvider.html)
- [Spring Shell 3.1 API: `CommandNotFoundResultHandler`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/result/CommandNotFoundResultHandler.html)
- [Spring Shell 3.1 API: `ThrowableResultHandler`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/result/ThrowableResultHandler.html)
- [Spring Shell 3.1 API: `CommandExceptionResolver`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandExceptionResolver.html)
- [Spring Shell 3.1 API: `CommandHandlingResult`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandHandlingResult.html)
- [Spring Shell 3.1 API: `@ExceptionResolver`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/ExceptionResolver.html)
- [Spring Shell 3.1 API: `@ExitCode`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/ExitCode.html)
- [Spring Shell 3.1 API: `CommandNotCurrentlyAvailable`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/CommandNotCurrentlyAvailable.html)
- [Spring Shell v4 Migration Guide: Command exception handling changes](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0.3 API: `CommandExecutor`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html)
- [Spring Shell 4.0.3 API: `CommandExecutionException`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html)
- [Spring Shell 4.0.4 Reference: Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
