# CLI, Terminal, Operating System Shell, and Spring Shell Applications

When you open PowerShell or Bash, type `java -jar support-cli.jar`, and see a prompt such as `support:>`, you are working across multiple distinct layers. The terminal captures keystrokes and displays output. The operating system shell parses the command that launches the program. Once the Java program starts, Spring Shell takes over and handles commands specific to the application.

Distinguishing these layers helps you understand where a command is processed, why syntax changes across environments, and what work Spring Shell actually performs.

## Learning objectives

After this lesson, you will be able to:

- Explain what a CLI is as a command-based interaction interface and recognize common CLI forms.
- Distinguish between a terminal, an operating system shell, and a shell built inside an application.
- Describe the flow from the moment a user enters the command to launch Java until Spring Shell executes a command.
- Identify commands, arguments, options, input, output, and exit codes in a CLI program.
- Determine which layer is responsible for the prompt, syntax parsing, help, and command auto-completion.

## 1. What is a CLI?

CLI stands for *Command-Line Interface*. It is a way for users to interact with a program by entering lines of text containing a command name, arguments, and options, and then reading the output returned by the program.

Familiar examples:

```text
git status
java -version
docker ps
```

In these examples, the user describes an action in text. The program parses the input, performs the work, and displays the result. A CLI is often suitable for work that requires speed, repeatability, automation, or operations on servers without a graphical interface.

CLI describes **how a user communicates with a program**. The concept itself does not mandate that the program be written in Java, run in a specific terminal, or maintain a continuous interactive loop.

### 1.1. One-shot CLIs and interactive CLIs

A CLI can operate in multiple ways.

**One-shot command execution** (*one-shot command*) typically receives the entire request at startup:

```text
tool report --input sales.csv --format json
```

The program reads the arguments, generates the report, returns the result, and exits. This approach is convenient for OS scripts, pipelines, and automation systems.

**Interactive session execution** (*REPL*) opens a prompt, waits for the user to enter a command, executes it, and continues waiting:

```text
app:> help
app:> report list
app:> report show --id 42
app:> exit
```

REPL stands for *Read–Eval–Print Loop*: read input, parse and execute, print the output, and repeat. Spring Shell is commonly used to build this type of application. An application can also support a non-interactive mode or accept commands from other input sources if configured and implemented accordingly.

### 1.2. Components of a command line

A command line typically contains the following components:

```text
customer find 42 --include-disabled --format json
```

| Component | Example | Meaning |
|---|---|---|
| Command name | `customer find` | The action provided by the application |
| Positional argument | `42` | A value received based on its position in the command syntax |
| Option | `--include-disabled` | A named option, often enabling a behavior or flag |
| Option value | `json` | A value associated with an option, here the output format |

This syntax is illustrative. Command names, option conventions, and required or optional rules are defined by each application. A good CLI needs consistent syntax, clear error messages, and searchable usage documentation.

## 2. Terminal: where text is entered and displayed

A terminal is the text-based communication environment between a user and a running process. On modern computers, the terminal application is typically a *terminal emulator*—a program that emulates a terminal device so command-line applications can receive input data and send output data.

A terminal emulator typically provides:

- An area for displaying text, colors, and a cursor.
- The ability to capture keystrokes and control keys and send data to the process receiving input.
- Windows, tabs, scrollback history, copy, and paste.
- Configuration for fonts, window dimensions, and certain display behaviors.

Applications such as Windows Terminal, Terminal on macOS, and many terminal emulators on Linux serve this role. They do not necessarily understand the business meaning of the command `customer find`; they primarily forward input data and render output data.

### 2.1. A terminal is not a shell

Terminals and shells appear together so often that they are easily confused. You can distinguish them by asking:

- **Terminal:** Where do I type and see the data?
- **Shell:** Who parses the command line I just typed and decides what to do?

When you open Windows Terminal and see the prompt `PS C:\>`, Windows Terminal is the terminal application, while PowerShell is the shell running inside that window. If you open another tab running Ubuntu with Bash, the terminal emulator may still be Windows Terminal, but the shell has changed.

In the operating system model, data between the terminal and a process typically flows through standard streams such as `stdin`, `stdout`, and `stderr`. On Unix systems, a terminal emulator is usually connected to a process via a pseudo-terminal (PTY). Implementation details vary across operating systems, but the general idea remains that the terminal provides input and output channels for the process.

## 3. Operating system shell

An operating system shell is a program that receives a command line from the user, parses its syntax, and performs the corresponding action. Depending on the command, the shell may handle an operation itself or launch another program.

Some common shells:

| Operating system / environment | Common shell | Example prompt |
|---|---|---|
| Windows | PowerShell | `PS C:\work>` |
| Windows | Command Prompt (`cmd.exe`) | `C:\work>` |
| Linux | Bash, Zsh, and other shells | `$` or `user@host:~$` |
| macOS | Zsh, Bash, and other shells | `%` or `$` |

An operating system shell typically handles tasks such as:

1. Reading the command line entered by the user.
2. Parsing the program name, arguments, and options according to that shell's syntax.
3. Processing environment variables, quotes, wildcards, redirection, and pipelines according to the shell's rules.
4. Locating the program to run, spawning a process, and passing arguments and environment to the process.
5. Waiting for the process to finish when appropriate, then displaying results and the exit code.

For example, when you enter:

```powershell
PS C:\tools> java -jar .\support-cli.jar
```

PowerShell parses the command to launch `java`, passing the `-jar` argument and the JAR path to the Java process. The JVM then loads the application. If the application initializes Spring Shell and opens a prompt, subsequent command lines will be handled by the running application.

### 3.1. Built-in commands and external programs

Not every command typed into a shell is a standalone executable file. Some commands are provided directly by the shell, such as `cd` in many shells. Others are external programs, such as `java`, `git`, or `docker`, if they are installed and discoverable via the executable path configuration.

This explains why the same goal can have different syntax across PowerShell, Bash, and `cmd.exe`. For instance, setting an environment variable before running a program differs:

```powershell
# PowerShell
$env:APP_ENV = "dev"
java -jar .\app.jar
```

```bash
# Bash
APP_ENV=dev java -jar ./app.jar
```

These lines belong to the operating system shell's syntax. Spring Shell does not automatically turn `$env:APP_ENV` or `APP_ENV=dev` syntax into application command syntax.

### 3.2. Standard streams and exit codes

A CLI process typically works with three standard streams:

- `stdin` (*standard input*): where the process receives input data.
- `stdout` (*standard output*): where the process writes normal output.
- `stderr` (*standard error*): where the process writes error or diagnostic messages.

The shell can connect these streams to the terminal, redirect them to files, or connect the output of one process to the input of another via a pipeline. Therefore, a CLI program can run interactively in a terminal or run automatically without a user seeing a prompt.

When finished, the process returns an **exit code** to the operating system. A common convention is that `0` indicates success and a non-zero value indicates an error or special outcome. The specific meaning of each code must be defined and documented by the application. The shell can use this code to decide the next step in a script.

## 4. What is a shell inside an application?

An application can provide its own command environment inside its own process. This environment has its own prompt, syntax parser, command list, and input processing rules. The user still enters text through the terminal, but the application program is what interprets those commands.

For example, an administration tool might provide commands such as:

```text
admin:> user list
admin:> user disable --id 42
admin:> backup create --target /data/archive
```

These commands describe the application's domain operations. They are not default commands of PowerShell, Bash, or `cmd.exe`. They only have meaning once the `admin` program is running and has registered the corresponding commands.

This is a key distinction between an operating system shell and an application shell:

- The operating system shell helps users launch, connect, and coordinate processes.
- The application shell helps users invoke operations provided specifically by that application.

Both layers may use identical words such as `help`, `exit`, or `status`, but their meaning depends on which program is receiving the command line at that moment.

## 5. What is Spring Shell?

Spring Shell is a framework in the Spring ecosystem for building CLI applications in Java. Instead of writing the entire line-reading loop, syntax parser, command registration mechanism, and help display from scratch, developers can use Spring Shell components to define the operations the application provides.

A Spring Shell application typically includes the following components:

- **Command:** an operation a user can invoke, such as checking status, finding a record, or generating a report.
- **Command method:** the Java method that performs that operation.
- **Argument and option:** data passed by the user to the command.
- **Command registration:** the mechanism for Spring Shell to recognize a command and add it to the callable list.
- **Parsing and conversion:** parsing the command line, extracting values, and converting them to the appropriate Java types.
- **Help and completion:** assisting users in discovering syntax and completing commands while typing.
- **Result handling:** receiving the result from a command and presenting it to the user.

Spring Shell integrates with the Spring application model. As a result, commands can be organized as beans and collaborate with services, repositories, and other application components. Business logic should still reside in the appropriate layers; command methods serve as the interface layer between the CLI user and the business logic.

### 5.1. Defining commands with annotations

A common way to declare commands is to use `@ShellComponent` on the class containing commands and `@ShellMethod` on methods that can be invoked from the shell.

Example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "hello", value = "Send a greeting")
    public String hello(
            @ShellOption(value = "--name", defaultValue = "friend") String name) {
        return "Hello, " + name + "!";
    }
}
```

In this example:

- `@ShellComponent` marks the class containing commands so Spring manages it and Spring Shell discovers it.
- `@ShellMethod` registers the `hello` method as a command with the key `hello`.
- `@ShellOption` declares the `--name` option and its default value if the user omits the option.
- The return value is a string that Spring Shell can display in the session.

Once the application has started, the user can enter:

```text
app:> hello
Hello, friend!

app:> hello --name "Lan"
Hello, Lan!
```

This example illustrates the annotation model. Package names, annotation attributes, and configuration details may vary across Spring Shell versions; use the API corresponding to your project's dependency version.

### 5.2. What happens when a command is invoked?

Conceptually, command execution typically proceeds through these steps:

1. Spring Shell receives an input line from the session.
2. The parser identifies the command and separates arguments and options.
3. Values are converted to the required Java parameter types.
4. Input constraints are validated; if values are missing or have the wrong type, the application returns an appropriate error message.
5. Spring Shell invokes the registered command method.
6. The method collaborates with business services and returns a result.
7. Spring Shell presents the result or error details, then waits for the next command if running in interactive mode.

For example, with the command `hello --name "Lan"`, Spring Shell identifies the `hello` command, extracts the string `Lan` for the `--name` option, passes that value to the `name` parameter, calls the Java method, and displays the returned string.

Thanks to this mechanism, developers can focus on command behavior and underlying business logic. Shared concerns such as command discovery, help, argument parsing, and the interactive loop are supported by the framework.

### 5.3. Spring Shell does not replace the operating system shell

Spring Shell runs inside a Java application. Users typically need an operating system shell to launch that application first:

```powershell
PS C:\tools> java -jar .\support-cli.jar
support:> help
support:> hello --name "Lan"
support:> exit
PS C:\tools>
```

This example has two phases:

1. `java -jar .\support-cli.jar` is parsed by PowerShell and used to launch the Java process.
2. Once the `support:>` prompt appears, the Spring Shell application receives and processes commands such as `help` or `hello`.

When the application exits, control returns to PowerShell and the `PS C:\tools>` prompt reappears. The prompt name can be configured, so you should not rely solely on prompt appearance to identify the framework; inspect the context of the running program.

A command such as `cd` typically belongs to the operating system shell. It does not automatically work at the Spring Shell prompt unless the application defines a command with similar functionality. Likewise, the `user list` command of the Spring Shell application is not automatically available at the PowerShell prompt after the application exits.

## 6. Overall execution flow

The following diagram illustrates the layers involved when starting and using a Spring Shell application:

```mermaid
flowchart TD
    U[User] -->|Enters keys and command lines| T[Terminal emulator]
    T -->|Input data| OS[Operating system shell<br/>PowerShell, Bash, cmd]
    OS -->|Launches java -jar app.jar| JVM[JVM and Spring application]
    JVM --> SS[Spring Shell runtime]
    SS -->|Reads commands via stdin| T
    SS -->|Writes output via stdout / stderr| T
    T -->|Displays output| U
```

The diagram shows two command-parsing roles at two different times. Initially, the operating system shell parses the command used to launch the program. While the Spring Shell application is running in interactive mode, the application runtime receives subsequent command lines via process input and processes them against registered commands.

The flow can be described with a concrete example:

1. The user opens a terminal emulator.
2. The terminal runs PowerShell, Bash, or another operating system shell.
3. The user types `java -jar app.jar`.
4. The operating system shell locates Java and launches the JVM with the JAR file and arguments.
5. The Spring application initializes, commands are registered, and Spring Shell opens an interactive session if configured to do so.
6. The user types `hello --name "Lan"` at the application prompt.
7. Spring Shell parses the command line, invokes the command method, and sends the result to the output stream.
8. When the user exits the application, the Java process terminates and the operating system shell resumes accepting commands.

## 7. Interactive mode and running scripts

A CLI serving both direct users and automation needs to clearly define both usage modes.

### 7.1. Interactive session

In an interactive session, the application maintains a loop that accepts commands. Users can invoke multiple commands consecutively, view help, explore syntax, and handle results step by step.

```text
app:> help
app:> customer find --id 42
app:> report generate --format csv
app:> exit
```

Interactive sessions are useful when users need to explore data, perform a sequence of operations with intermediate decisions, or get immediate feedback after each command. Prompts, help, and auto-completion reduce the need to memorize syntax.

### 7.2. Running commands from scripts or non-interactive mode

In script mode, a sequence of commands is prepared in advance for execution without the user typing each line. For example, the contents of a hypothetical command file might be:

```text
customer find --id 42
report generate --format csv
```

The file above is only an example of command content. To execute it, the application must support loading commands from a file, `stdin`, startup arguments, or another non-interactive mechanism. Not every Spring Shell application automatically executes a text file simply because the file contains valid commands.

When designing script mode, decide and document:

- How commands are passed into the program.
- Whether the prompt is displayed.
- When a command fails, whether the program stops immediately or continues to subsequent commands.
- Where results are written and in what format.
- Whether the exit code reflects the success of the entire script or the status of the last command.
- How invalid input, missing data, and high-impact operations are handled.

Interactive mode and script mode can share business commands, but input ingestion, output formatting, and exit status reporting must be designed appropriately for each environment. How non-interactive mode is enabled specifically depends on the Spring Shell version and configuration in use.

## 8. Distinguishing the layers through a practical scenario

Suppose a development team builds an administration tool named `support-cli` using Spring Shell.

| Scenario | Primary handling component | Reason |
|---|---|---|
| Opening the Windows Terminal window | Terminal emulator | Provides the text input and display environment |
| Typing `java -jar support-cli.jar` at `PS C:\>` | PowerShell | Parses and launches the Java process |
| Application displays `support:>` | Spring Shell application | Prompt of the command session inside the application |
| Typing `ticket list --status open` at `support:>` | Spring Shell | Parses the command and invokes the registered operation |
| Command calls `TicketService` to fetch data | Application business code | Executes rules and retrieves data |
| Results are written to the screen | Application and terminal | The application writes output; the terminal displays output |
| Typing `exit` to end the application session | Spring Shell / application | Handles the request to terminate the process as configured |
| The `PS C:\>` prompt reappears | PowerShell | The Java process has exited, and the parent shell resumes |

If the `ticket list` command reports that it does not exist when entered in PowerShell, that does not necessarily mean the command is broken. The user may be entering an application command at the wrong layer: the command is only registered inside the Spring Shell session.

## 9. Common misconceptions

### Confusing the terminal with the shell

The terminal provides the input and display interface. The shell parses the command line. A single terminal emulator can run different kinds of shells.

### Confusing the operating system shell with Spring Shell

PowerShell or Bash manages commands at the operating system level. Spring Shell processes commands registered by the Java application. Appearing in the same window does not make them the same program.

### Assuming all commands share the same syntax

PowerShell, Bash, and the application's command parser may have different rules for quotes, variables, special characters, and options. When moving a command from the OS terminal into the application prompt, check the syntax of the layer receiving the command.

### Assuming Spring Shell provides business logic by itself

Spring Shell provides the infrastructure for building a CLI. Operations such as finding customers, generating reports, or locking accounts must still be implemented by the application and connected to the appropriate business services.

### Assuming application commands can always run directly from an OS script

PowerShell or Bash scripts are interpreted by the operating system shell. Spring Shell commands belong to the application. To automate those commands, the application must provide a compatible command-ingestion mode or expose an interface to invoke commands externally.

## 10. When should you use Spring Shell?

Spring Shell is a good fit when a Java application needs to provide its own set of commands, especially in cases such as:

- System administration or internal operations tools.
- Tools supporting development, testing, and troubleshooting.
- Data import, export, transformation, or validation tools.
- Maintenance workflows requiring multiple structured operations with built-in help.
- Applications needing to combine interactive sessions with automation via scripts or non-interactive mechanisms.

If the requirement is merely running a simple task with a few parameters, a program that reads startup arguments may suffice. If users need a session with multiple commands, help, auto-completion, and integration with Spring beans, Spring Shell provides a more suitable foundation.

## 11. Checklist for identifying where a command is handled

When encountering a command line, ask yourself:

1. Which prompt is the command line being entered at: PowerShell, Bash, or the application's prompt?
2. Who registered that command: the operating system shell or the Spring Shell application?
3. Who is responsible for parsing quotes, environment variables, and pipelines?
4. Is data passed via arguments, options, or `stdin`?
5. Does output go through `stdout` or `stderr`?
6. When the process exits, what exit code is returned to the calling shell?

Answering these questions helps isolate errors more quickly. For example, a `command not found` error can occur because the current shell does not recognize the command, because the program is not installed, or because the user is invoking an application command outside the application session.

## 12. Self-check

**Question 1.** How do a terminal emulator and an operating system shell differ?

**Suggested answer:** A terminal provides the input and display channels; a shell reads and interprets the command line, then performs an action or launches a process.

**Question 2.** When entering `java -jar app.jar`, which component parses the command first?

**Suggested answer:** The operating system shell running inside the terminal parses the launch command and creates the Java process.

**Question 3.** When the `app:>` prompt appears and the user enters `customer list`, which component handles the command?

**Suggested answer:** The Spring Shell runtime inside the application processes the command line, looks up the registered command, and invokes the corresponding method.

**Question 4.** Why might `cd` work in PowerShell but not at the Spring Shell prompt?

**Suggested answer:** `cd` is an operating system shell command in that environment. Spring Shell only accepts commands provided by the application; it does not automatically inherit PowerShell commands.

**Question 5.** Is a file containing Spring Shell command lines guaranteed to run with `bash file.sh`?

**Suggested answer:** No. Bash will interpret the file contents according to Bash syntax. To run the application's commands, you need to launch the application and use a mechanism supported by the application to feed those command lines into Spring Shell.

## Conclusion

CLI is a way of interacting via commands. A terminal is where data is entered and displayed. An operating system shell interprets commands at the OS level and launches processes. Spring Shell is a framework that helps a Java application build its own shell with commands serving the application's business domain.

When a Spring Shell application runs in a terminal, these layers work together while maintaining distinct roles. Understanding those boundaries is the foundation for building commands, handling arguments and options, assisting users, running scripts, and managing output and exit codes in the upcoming lessons of the Spring Shell module.
