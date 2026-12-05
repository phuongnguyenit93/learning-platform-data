# CommandContext and Per-Execution Information

When a command starts running, Spring Shell provides **CommandContext** so the command method can access information about the current invocation. The context bundles parsed input data, the command registry, the output writer stream, and the input reader into a single object. As a result, a command can inspect options/arguments, prompt for additional information, display results, and interact with the set of registered commands.

In Spring Shell 4.x, **CommandContext** is a record in the **org.springframework.shell.core.command** package. It has four components: **ParsedInput**, **CommandRegistry**, **PrintWriter**, and **InputReader**. The corresponding accessors are **parsedInput()**, **commandRegistry()**, **outputWriter()**, and **inputReader()**.

The context describes the environment of a single command invocation. It is not a place to store long-lived business state. Data that needs to persist across multiple invocations should be managed by a service or component with an appropriate lifecycle.

## 1. Where Does CommandContext Fit in the Execution Flow?

The runner receives the command line, the parser parses it into a **ParsedInput** structure, the registry looks up the command to run, and then the executor invokes the command with a **CommandContext**. The command method receives mapped parameters or reads additional information through the context.

~~~mermaid
flowchart TD
    A["Runner receives command line"] --> B["CommandParser"]
    B --> C["ParsedInput"]
    C --> D["CommandRegistry looks up command"]
    D --> E["Executor invokes command"]
    E --> F["CommandContext"]
    F --> G["Command method"]
    G --> H["Application service"]
    F --> I["InputReader reads additional data"]
    F --> J["PrintWriter writes output"]
    F --> K["CommandRegistry looks up commands"]
~~~

**CommandContext** contains the information needed for the execution, whereas **CommandRegistry** is the set of commands managed by the shell application. These two components have different scopes: the context is passed into the current invocation; the registry lives across the application and can be accessed by many commands.

## 2. The Four Components of CommandContext

| Component | Data Type | Role |
|---|---|---|
| **parsedInput()** | ParsedInput | Parser output: command name, subcommands, options, and arguments |
| **commandRegistry()** | CommandRegistry | Looks up currently registered commands |
| **outputWriter()** | PrintWriter | Writes content to the shell-managed output |
| **inputReader()** | InputReader | Reads input lines or passwords from the shell |

Because the accessors are record components, they are called using method syntax:

~~~java
import java.io.PrintWriter;
import org.springframework.shell.core.InputReader;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.command.ParsedInput;

ParsedInput parsedInput = context.parsedInput();
CommandRegistry registry = context.commandRegistry();
PrintWriter output = context.outputWriter();
InputReader input = context.inputReader();
~~~

You do not need to create a context manually in a typical annotated command. Spring Shell passes the context into the method when a parameter has type **CommandContext**. For commands built with the programmatic API, the execution callback also receives the corresponding context.

## 3. Reading Parsed Data

### 3.1. ParsedInput Describes the Command Line

**ParsedInput** is a record containing four parts:

- **commandName()**: the recognized command name.
- **subCommands()**: the list of subcommands.
- **options()**: the list of parsed options.
- **arguments()**: the list of parsed positional arguments.

For example, suppose the user enters:

~~~text
artifact-inspect report.csv --format=json
~~~

ParsedInput stores the command name, subcommands, and the corresponding options/arguments. This is parser-level data, useful when a command needs to inspect the input structure or handle dynamic metadata.

~~~java
import java.util.List;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.ParsedInput;

ParsedInput parsed = context.parsedInput();

String commandName = parsed.commandName();
List<String> subCommands = parsed.subCommands();
List<CommandOption> options = parsed.options();
List<CommandArgument> arguments = parsed.arguments();
~~~

### 3.2. Retrieving an Option by Name

**CommandContext** provides three methods to retrieve options:

| Method | Usage |
|---|---|
| **getOptionByLongName(String)** | Look up by long name, for example format |
| **getOptionByShortName(char)** | Look up by short name, for example 'f' |
| **getOptionByName(String)** | Look up by either long name or short name |

The name passed in does not include dashes. For example, use "format" instead of "--format".

These methods return a **CommandOption** or null if not found. **CommandOption** contains metadata and runtime values such as short name, long name, description, required, defaultValue, value, and type.

~~~java
CommandOption format = context.getOptionByLongName("format");

if (format != null) {
    String rawValue = format.value();
    if (rawValue != null) {
        context.outputWriter().println("Parsed format: " + rawValue);
    }
}
~~~

### 3.3. Retrieving a Positional Argument by Index

**getArgumentByIndex(int)** retrieves an argument by its 0-based index. The method returns a **CommandArgument** or null if no corresponding argument exists.

~~~java
CommandArgument source = context.getArgumentByIndex(0);

if (source != null) {
    String value = source.value();
    if (value != null) {
        context.outputWriter().println("Input file: " + value);
    }
}
~~~

**CommandArgument** contains index, description, defaultValue, value, type, and whether the argument is variadic. value() is the string value stored in the parse structure; type() indicates the declared type.

The value() accessors are marked nullable in the API. Therefore, check both the metadata object and its value before using it; finding an option or argument does not guarantee that a runtime value is always present.

### 3.4. When Should You Read ParsedInput Directly?

If the command method already declares typed parameters, prefer using those parameters directly:

~~~java
@Command(name = "artifact-inspect")
public String inspect(
        @Option(longName = "format", defaultValue = "text") String format,
        @Argument(index = 0) String file) {

    return "File: " + file + ", format: " + format;
}
~~~

Method parameters are mapped and converted by Spring Shell according to their declarations. There is no need to access **CommandContext** just to read the same value again.

Accessing through the context is useful when:

- A command needs to iterate over the list of options or arguments dynamically.
- Logic depends on metadata such as option name, declared type, or index.
- A programmatic command processes input based on command metadata.
- You need to inspect parser information for diagnostics or error messages.

The following example combines typed parameters with parsed data to display invocation details:

~~~java
import java.io.PrintWriter;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.ParsedInput;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ArtifactInspectionCommands {

    @Command(name = "artifact-inspect")
    public void inspect(
            @Option(longName = "format", required = true) String format,
            @Argument(index = 0) String file,
            CommandContext context) {

        ParsedInput parsed = context.parsedInput();
        CommandOption parsedFormat = context.getOptionByLongName("format");
        String parsedFormatValue =
                parsedFormat == null ? null : parsedFormat.value();

        PrintWriter out = context.outputWriter();
        out.println("Command: " + parsed.commandName());
        out.println("Bound format: " + format);
        out.println("Parser format: "
                + (parsedFormatValue == null ? "(none)" : parsedFormatValue));
        out.println("File: " + file);
        out.println("Positional argument count: " + parsed.arguments().size());
        out.flush();
    }
}
~~~

In real applications, you should not unconditionally log the entire **ParsedInput**, **CommandOption.value()**, or **CommandArgument.value()**. Those values may contain passwords, tokens, or sensitive data passed by users on the command line. Only log necessary metadata and mask secret values.

## 4. CommandRegistry in Context

**commandRegistry()** returns the registry currently used by the shell. A command can look up another command by name or inspect available commands:

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class CommandLookupCommands {

    @Command(name = "describe-command")
    public void describeCommand(CommandContext context) {
        var statusCommand =
                context.commandRegistry().getCommandByName("status");

        if (statusCommand != null) {
            context.outputWriter().println(statusCommand.getDescription());
        }
        else {
            context.outputWriter().println("Command status is not registered.");
        }
    }
}
~~~

The registry is useful when a command needs to discover registered capabilities, such as displaying information about helper commands. However, the registry is not a store for business state. Do not store login sessions, running workflows, or user data in the registry.

Dynamic command registration and unregistration should be managed by a dedicated module or plugin component. A command should only modify the registry when that is explicitly designed behavior; do not use the registry as a substitute for dependency injection or a business service.

## 5. Reading Additional Input with InputReader

A command sometimes needs to prompt for more data after receiving options and arguments. **InputReader** provides these methods:

| Method | Result |
|---|---|
| **readInput()** | Reads one line of input and returns a String |
| **readInput(String prompt)** | Displays a prompt and then reads one line |
| **readPassword()** | Reads a password and returns a char[] |
| **readPassword(String prompt)** | Displays a prompt and then reads a password |

Input-reading methods can throw Exception, so the command method typically declares throws Exception or handles errors appropriately.

Example asking for confirmation before deletion:

~~~java
import java.io.PrintWriter;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ArtifactCommands {

    private final ArtifactService artifactService;

    ArtifactCommands(ArtifactService artifactService) {
        this.artifactService = artifactService;
    }

    @Command(name = "artifact-delete", description = "Delete an artifact.")
    public void delete(
            @Option(longName = "id", required = true) String id,
            @Option(longName = "yes", defaultValue = "false") boolean yes,
            CommandContext context) throws Exception {

        PrintWriter out = context.outputWriter();

        if (!yes) {
            String answer = context.inputReader()
                    .readInput("Delete artifact " + id + "? [y/N] ");

            if (!"y".equalsIgnoreCase(answer.strip())) {
                out.println("Operation cancelled.");
                out.flush();
                return;
            }
        }

        artifactService.delete(id);
        out.println("Deleted artifact " + id);
        out.flush();
    }
}
~~~

Prompts should have a safe default option and clearly explain the action to be performed. The example above only proceeds when the user enters y; any other input cancels the operation.

### 5.1. Reading Passwords

When reading secrets, use **readPassword()** instead of **readInput()**. The API returns char[], allowing you to clear the array contents after authentication:

~~~java
import java.util.Arrays;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class LoginCommands {

    private final AuthenticationService authenticationService;

    LoginCommands(AuthenticationService authenticationService) {
        this.authenticationService = authenticationService;
    }

    @Command(name = "login")
    public void login(
            @Option(longName = "username", required = true) String username,
            CommandContext context) throws Exception {

        char[] password = context.inputReader().readPassword("Password: ");
        try {
            authenticationService.authenticate(username, password);
        }
        finally {
            Arrays.fill(password, (char) 0);
        }
    }
}
~~~

Do not print passwords, do not write them to logs, and avoid converting them to String unless necessary. Java strings are immutable, so you cannot actively overwrite the contents of a String object after it is created.

### 5.2. Interactive Input and Script Execution

**InputReader** is the abstraction for commands to read from the shell. In an interactive terminal, prompts can ask the user while the command is running. In scripts or non-interactive mode, you should not assume a person is available to answer prompts.

If a command needs to run automatically, prefer passing all required data via options and arguments:

~~~text
artifact-delete --id=artifact-42 --yes
~~~

When interactive confirmation is needed, the command can display a prompt; when running automatically, an explicit confirmation flag such as --yes lets the script express intent. You should define behavior when input is unavailable: reject the operation, return an error, or require the caller to supply a confirmation option. Never leave a command waiting indefinitely because a script has no user.

## 6. Writing Output with PrintWriter

**outputWriter()** returns a **PrintWriter** to write content to the output stream managed by Spring Shell. This is the recommended way inside commands instead of writing directly with **System.out**.

~~~java
import java.io.PrintWriter;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class StatusCommands {

    @Command(name = "show-status")
    public void showStatus(CommandContext context) {
        PrintWriter out = context.outputWriter();
        out.println("Application: running");
        out.println("Database: connected");
        out.flush();
    }
}
~~~

Call **flush()** when written content must be pushed out immediately, such as after a progress message before starting a long-running task. If you are only writing a single final result, you can let the normal output mechanism handle its lifecycle.

### 6.1. When to Use Return Values vs. outputWriter?

When a command method returns a value, Spring Shell processes that result through the shell's result handling mechanism. For example, a method returning **String** can be used to display a single line of output.

Use **outputWriter()** when you need to:

- Print multiple lines in an order controlled by the command.
- Display progress while work is in progress.
- Write content incrementally instead of waiting for the method to finish.
- Produce interactive output such as prompts or confirmation messages.

Choose one consistent presentation approach for each command. If you both write the full result via the writer and return the same content, the user may see duplicated output.

Do not use **System.out.println()** for regular command output. Writing through the context's writer routes output through the configured shell stream and makes testing easier.

## 7. Combined Example of Data, Input, and Output

The following example accepts an archive name, asks for confirmation, and prints progress:

~~~java
import java.io.PrintWriter;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ArchiveCommands {

    private final ArchiveService archiveService;

    ArchiveCommands(ArchiveService archiveService) {
        this.archiveService = archiveService;
    }

    @Command(name = "archive-create", description = "Create an archive.")
    public void create(
            @Option(longName = "name", required = true) String name,
            CommandContext context) throws Exception {

        PrintWriter out = context.outputWriter();

        out.println("Preparing to create archive: " + name);
        out.flush();

        String answer = context.inputReader()
                .readInput("Continue? [y/N] ");

        if (!"y".equalsIgnoreCase(answer.strip())) {
            out.println("Cancelled.");
            out.flush();
            return;
        }

        out.println("Creating archive...");
        out.flush();

        ArchiveResult result = archiveService.create(name);

        out.println("Created: " + result.location());
        out.println("Size: " + result.sizeInBytes() + " bytes");
        out.flush();
    }
}
~~~

The command uses the **name** parameter for declared data, **InputReader** for the confirmation step arising at runtime, and **PrintWriter** to display progress. **ArchiveService** is responsible for creating the archive; the context only provides shell interaction capabilities.

In a command that does not need prompts, you can omit **InputReader** and use only method parameters and services. There is no need to add **CommandContext** to every method just because the framework supports it.

## 8. Scope and Lifecycle of the Context

**CommandContext** is created for a single command execution. Therefore:

- Do not store the context in a field of a Spring singleton for reuse in later invocations.
- Do not retain **InputReader** or **PrintWriter** for use after the command finishes.
- Do not pass the context into a long-running background task after the method has returned, unless the application explicitly manages the lifecycle of those I/O resources.
- Do not use **ParsedInput** as a long-lived business model.
- Extract only the values you need and pass them into application services.

For example, instead of passing the entire context to a service:

~~~java
// Do not let a business service depend on the shell context.
archiveService.create(context);
~~~

pass the business data:

~~~java
ArchiveResult result = archiveService.create(name);
~~~

The service can then be reused from a REST API, background job, or another interface without requiring Spring Shell.

## 9. How Does CommandContext Differ from Command Parameters?

| Need | Appropriate Approach |
|---|---|
| Receive a declared string, number, or enum | Method parameter with **@Option** or **@Argument** |
| Read the list of parsed options/arguments | **context.parsedInput()** |
| Look up an option by name | **getOptionByLongName()**, **getOptionByShortName()**, or **getOptionByName()** |
| Look up a positional argument by index | **getArgumentByIndex()** |
| Read an additional line from the user | **context.inputReader().readInput()** |
| Read a password | **context.inputReader().readPassword()** |
| Print messages or progress | **context.outputWriter()** |
| Look up registered commands | **context.commandRegistry()** |
| Persist business data across invocations | Appropriate application service or repository |

Method parameters express the static input contract of a command. The context provides access to runtime information and interactive resources. When each is used for its intended role, command methods remain readable and services stay decoupled from the shell.

## 10. API Differences Between Spring Shell 3.x and 4.x

Spring Shell 4 changed the command model and context API. In 4.x, **CommandContext** is a record in **org.springframework.shell.core.command**, with the accessors:

- **parsedInput()**
- **commandRegistry()**
- **inputReader()**
- **outputWriter()**
- **getOptionByName()**
- **getOptionByLongName()**
- **getOptionByShortName()**
- **getArgumentByIndex()**

Some older 3.x examples use names like **getRawArgs()**, **getOptionValue()**, **getParserResults()**, or **getTerminal()**. Do not copy those calls verbatim into 4.x code. Verify the packages and API of the exact Spring Shell version your project uses.

## 11. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| NullPointerException when reading an option | getOptionByLongName() did not find it and returned null | Check for null before reading value() |
| Reading the wrong positional argument | Wrong index or assuming 1-based indexing | Use 0-based indexing |
| Output does not appear immediately | Written but not flushed when progress output is needed | Call outputWriter().flush() where output should be pushed |
| Output appears twice | Writing to the writer and also returning the same content | Pick one presentation mechanism for the result |
| Script hangs at a prompt | Command waits for interactive input in an unattended environment | Provide a confirmation option and define non-interactive behavior |
| Passwords appear in logs | Logging the entire ParsedInput or option value | Mask sensitive data and use readPassword() |
| Service depends on Spring Shell | Passing the whole context into the business layer | Extract data and call the service with business types |
| Background task writes to a closed terminal | Retaining writer/context after the command ends | Manage a separate notification channel and task lifecycle |
| Old context API fails to compile | Copying 3.x examples into 4.x | Use the 4.x record accessors and lookup methods |

## 12. Testing Commands That Use Context

Tests should verify both the data and interactions of a command invocation:

1. **ParsedInput:** command name, subcommands, options, and arguments are parsed correctly.
2. **Option lookup:** options are found by long/short name; missing options are handled safely.
3. **Argument lookup:** index 0 maps to the first value; missing arguments do not cause unexpected errors.
4. **InputReader:** valid confirmation continues; other answers cancel; input read errors are handled clearly.
5. **Password:** uses the password-reading path, does not write values to output/logs, and clears the array after use.
6. **OutputWriter:** messages appear in the right order and are flushed where needed.
7. **CommandRegistry:** looks up existing commands and handles missing ones.
8. **Non-interactive:** commands run in scripts are not blocked by unexpected prompts.
9. **Service boundary:** services only accept business data and do not depend on **CommandContext**.

You can test the service independently of the shell, then run integration tests for the command using Spring Shell's testing utilities to verify that the parser, context, and output work together properly. For commands with prompts, supply mocked input in tests instead of letting tests wait for real keyboard input.

## 13. References

- [Spring Shell 4.0.4 API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html) — record containing runtime information for a command invocation.
- [Spring Shell 4.0.4 API — ParsedInput](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ParsedInput.html) — parsed command name, subcommands, options, and arguments.
- [Spring Shell 4.0.4 API — CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html) — option metadata and runtime value.
- [Spring Shell 4.0.4 API — CommandArgument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandArgument.html) — positional argument metadata and runtime value.
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html) — how to access context in commands.
- [Spring Shell 4.0.3 — Reading Input](https://docs.spring.io/spring-shell/reference/commands/reading.html) — reading input lines and passwords with InputReader.
- [Spring Shell 4.0.3 — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html) — writing output via the context's PrintWriter.
- [Spring Shell 4.0.4 API — InputReader](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputReader.html) — contract for reading input and passwords.
- [Spring Shell 4.0.4 API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html) — looking up and managing the command set.
