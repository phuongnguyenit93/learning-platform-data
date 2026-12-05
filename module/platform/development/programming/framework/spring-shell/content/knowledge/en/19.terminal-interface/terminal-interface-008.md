# Basic JDK Console vs. Capabilities Requiring the JLine Module

Spring Shell can interact with the terminal using the built-in `java.io.Console` API in the JDK or using JLine. Both allow an application to read and write text, yet the level of support for the command-entry experience differs greatly.

In Spring Shell 4.x, module changes make this distinction explicit: `spring-shell-core` no longer depends on JLine and defaults to the JDK console. If you need command history, line editing, tab completion, and rich text formatting, the application requires the `spring-shell-jline` module.

This lesson uses Spring Shell 4.0.4 as the primary baseline while explaining differences from the 3.3.x line to avoid misapplying dependency guidance when upgrading.

## 1. What Is a Terminal Interface?

The terminal interface is the communication layer between a command-line application and the terminal environment where it runs. This layer is responsible for receiving typed characters, displaying output, and handling terminal capabilities such as cursor movement, screen dimensions, colors, or control keys.

A simple CLI application may only need to:

- Display a message line.
- Read a line of text.
- Print processing results.
- Read a password without echoing typed characters.

A feature-rich interactive shell may additionally need to:

- Move the cursor and edit content in the middle of a line.
- Browse command history with up/down arrow keys.
- Suggest commands or option values when pressing Tab.
- Display colors, text styles, and formatted text.
- Detect terminal dimensions and adapt display layout.
- Handle key bindings and terminal signals.

The JDK includes `java.io.Console` for basic input/output needs. JLine adds a terminal handling layer and an advanced line reader for building an interactive shell experience.

## 2. What Does the JDK Console Provide?

`java.io.Console` is a standard API since JDK 6 for reading and writing character-based data to the console attached to the JVM.

Obtain the console object via:

```java
Console console = System.console();
```

Some commonly used methods:

| Method | Function |
|---|---|
| `System.console()` | Get the console attached to the JVM; may return `null` |
| `readLine()` | Read a line of text |
| `readLine(format, args...)` | Display a prompt and then read a line |
| `readPassword()` | Read a password without echoing characters |
| `writer()` | Get a `PrintWriter` to write output |
| `printf()` / `format()` | Write formatted text |
| `flush()` | Flush buffered data to the console |

Example of a standalone Java program:

```java
import java.io.Console;
import java.util.Arrays;

public class ConsoleExample {

    public static void main(String[] args) {
        Console console = System.console();

        if (console == null) {
            throw new IllegalStateException(
                "No interactive console found"
            );
        }

        String username = console.readLine("Username: ");
        char[] password = console.readPassword("Password: ");

        if (password == null) {
            return; // User ended input.
        }

        try {
            console.printf("Hello %s%n", username);

            // Authenticate username and password here.
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

`readPassword()` returns `char[]` instead of `String`. After use, overwrite the character array to reduce how long sensitive data remains in memory.

### 2.1. System.console() Can Return Null

Not every Java process has a console. The JDK may return `null` if the JVM is launched without an attached console, for example:

- The application runs from a background job or scheduler.
- Standard input/output is redirected or piped.
- Certain run configurations from an IDE or test runner.
- The process is launched in an environment that does not provide a terminal.

Therefore, do not call `System.console().readLine()` without checking for null first.

Safe handling example:

```java
import java.io.Console;

Console console = System.console();

if (console == null) {
    System.err.println(
        "This command requires an interactive terminal. Please pass data via options."
    );
    return;
}

String value = console.readLine("Value: ");
```

When running Spring Shell in an automated environment, use non-interactive mode and pass data via options or arguments rather than relying on `Console`.

### 2.2. Limitations of Console

`Console` is suitable for line-based input/output operations. This API does not provide a built-in command-line editor with history, tab completion, or rich text formatting.

| Capability | JDK Console |
|---|---|
| Reading a line | Yes |
| Printing prompts and output | Yes |
| Reading passwords without echo | Yes |
| Basic output formatting | Yes |
| Command history | Not built-in |
| Line editing with arrow keys | No built-in line editor |
| Tab completion | Not built-in |
| Custom key bindings | Not built-in |
| Rich text and advanced terminal control | Limited |

These limitations do not make `Console` less useful. If a CLI only needs to accept commands or read a few simple values, the standard API reduces dependencies and keeps the application lightweight.

## 3. What Capabilities Does JLine Add?

JLine is a Java library dedicated to terminal handling and interactive line input. Spring Shell uses JLine to provide an enhanced REPL experience.

Key capabilities include:

- **Line editing:** move the cursor, insert/delete characters, and edit content right within the current line.
- **History:** store and browse previously entered commands.
- **Tab completion:** display suggestions for commands, options, or values that can be entered next.
- **Key bindings:** assign actions to key combinations.
- **Terminal capabilities:** work with terminal characteristics and their corresponding control sequences.
- **Styled output:** support colors and text formatting.
- **Terminal size:** read size information to lay out output appropriately.

For example, in a shell with JLine, the user can:

```text
shell:>proj<Tab>
project

shell:>project <Tab>
create  delete  list  show

shell:>project li<Tab>
shell:>project list
```

Specific completion values depend on the commands and `CompletionProvider` registered by the application. JLine provides the mechanism for reading keys and displaying suggestions; the application still declares the appropriate completion data or logic.

### 3.1. JLine Does Not Replace the Command Parser

Three responsibilities should be distinguished:

1. **JLine** reads and edits the line entered by the user, handles keys, and interacts with the terminal.
2. **Spring Shell command parser** parses the command line into command name, options, and arguments.
3. **Command handler** executes business logic after parameters are bound.

JLine makes entering commands more convenient for users. Syntax checking, type conversion, validation, and execution remain handled by Spring Shell and the application.

## 4. Module Changes in Spring Shell 4.x

In Spring Shell 4.x, `spring-shell-core` no longer depends on JLine. Core uses the standard JDK console to provide a basic interactive shell.

The two primary interactive runners available are:

| Runner | Technology | Characteristics |
|---|---|---|
| `SystemShellRunner` | JDK `java.io.Console` | Basic shell functionality, no JLine dependency required |
| `JLineShellRunner` | JLine | Line editing, history, completion, and advanced terminal support |

`NonInteractiveShellRunner` is the runner for executing commands from arguments, scripts, and automation; it does not open an interactive REPL.

When JLine is not on the classpath, Spring Shell uses `SystemShellRunner`. When the application includes JLine and the corresponding configuration, `JLineShellRunner` is selected. With Spring Shell's Spring Boot starter, JLine is integrated to provide a rich interactive experience.

### 4.1. Selection Diagram

```text
Spring Shell 4.x
       |
       v
Is JLine on classpath?
       |
   +---+---+
   |       |
  No      Yes
   |       |
   v       v
System   JLine
Shell    Shell
Runner   Runner
   |       |
   v       v
Basic    Advanced
JDK      JLine
Console  Terminal
```

Key takeaway when upgrading: no longer assume JLine is always pulled in merely because the project depends on `spring-shell-core`. Inspect the dependency tree and choose the module matching the terminal experience your application requires.

## 5. Configuring the JDK Console in Spring Shell 4.x

If an application only needs a basic shell, you can use `spring-shell-core` together with the autoconfigure module in a Spring Boot application:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-core</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-core-autoconfigure</artifactId>
</dependency>
```

These dependencies are version-managed via the `spring-shell-dependencies` BOM or your project's corresponding dependency management.

With this setup, Spring Shell can use `SystemShellRunner` backed by the JDK console. There is no need to add JLine just to display a prompt, read lines, and execute basic commands.

Suitable when:

- The application only has a few simple commands.
- Users enter commands line by line and do not need history.
- You want to minimize runtime dependencies.
- The deployment environment provides a terminal supporting Java Console.
- A lightweight shell is preferred for an internal tool.

If using Spring Boot, ensure `spring-shell-core-autoconfigure` or the corresponding starter is included to auto-configure Spring Shell beans.

## 6. Adding JLine with spring-shell-jline

If you want an enhanced terminal experience, add the `spring-shell-jline` dependency:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
```

`spring-shell-jline` provides the APIs and configurations for Spring Shell to integrate with JLine. This module depends on `spring-shell-core` and the JLine library.

If the project uses a Spring Shell starter that already includes JLine, do not declare this module again. If assembling modules manually, add `spring-shell-jline` explicitly.

Certain specialized starters select a terminal provider for JLine:

| Starter | Terminal Provider |
|---|---|
| `spring-shell-starter-jansi` | JLine Jansi |
| `spring-shell-starter-jni` | JLine JNI |
| `spring-shell-starter-jna` | JLine JNA |
| `spring-shell-starter-ffm` | JLine FFM, requires JDK 22+ |

These providers relate to how JLine interacts with the terminal at the OS level. For most applications, start with the basic JLine configuration; only select a specialized provider when there are specific terminal compatibility or native access requirements.

### 6.1. Choosing Dependencies by Setup Approach

| Application Setup | Appropriate Dependency |
|---|---|
| Using basic JDK Console | `spring-shell-core` and `spring-shell-core-autoconfigure` |
| Manual assembly wanting JLine | Add `spring-shell-jline` |
| Using Spring Boot starter with JLine | `spring-shell-starter` |
| Need JLine Jansi provider | `spring-shell-starter-jansi` |
| Need JLine JNI/JNA provider | Corresponding starter |

Spring Shell 4.x is based on Spring Framework 7 and Spring Boot 4. When migrating from Spring Shell 3.x, upgrade the underlying platform accordingly before adopting the new modules.

## 7. Using the Output Writer from Shell Context

Inside commands, write output via Spring Shell's API so output goes through the exact terminal layer used by the active runner.

Example with a Spring Shell 4.x annotated command:

```java
import java.io.PrintWriter;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greet")
    public void greet(CommandContext context) {
        PrintWriter writer = context.outputWriter();

        writer.println("Hello from Spring Shell");
        writer.flush();
    }
}
```

This keeps output bound to the command context. When the shell uses JLine, output goes through the corresponding writer rather than writing directly to a stream unmanaged by the shell.

For small examples or standalone Java programs, `System.out` remains the standard way to write output. However, inside interactive commands, do not arbitrarily mix `System.out`, `System.err`, and the shell's writer because output can interleave while JLine is redrawing the prompt or input line.

### 7.1. Writing Output in Programmatic Commands

For commands created via the builder, `CommandContext` also provides the writer:

```java
Command.builder()
    .name("status")
    .execute(context -> {
        context.outputWriter().println("Application is ready");
        context.outputWriter().flush();
    });
```

Pick a consistent output mechanism inside commands. When errors need to be reported, use the error writer or Spring Shell's result/error mechanism for your version; avoid printing raw stack traces directly to the console as regular output.

## 8. Reading User Input: Command Input vs. Console API

In Spring Shell, regular command data should be accepted via arguments and options. For example:

```text
user create --name=Lan --role=admin
```

Declaring command parameters allows Spring Shell to parse, convert, and validate input before calling the handler.

Avoid calling `System.console().readLine()` inside a command just to prompt for a value the command could receive via an option. This can conflict with the reader controlling the REPL and fails in environments without a console.

If the application genuinely needs an interactive prompt step, use the prompt/input API supported by your Spring Shell version and terminal implementation. With JLine, you can build rich Q&A interactions; with JDK Console, stick to the basic input/output operations the console provides.

For sensitive data such as passwords, never print values to output or logs. When using JDK Console directly, `readPassword()` disables echo and returns `char[]`; clear the array contents after use. When using JLine, use the password-reading mechanism or secure prompt configured by your application.

## 9. Is Console Enough for Your Application?

Choose based on the required user experience, not merely the number of commands.

| Requirement | JDK Console | JLine |
|---|---|---|
| Read a line and print results | Sufficient | Sufficient |
| Simple prompt | Sufficient | Sufficient |
| Read password without echo | Has `readPassword()` API | Can configure secure input |
| Line editing with arrow keys | Not built-in | Yes |
| Command history | Not built-in | Yes |
| Tab completion | Not built-in | Has completion support |
| Colors and styled text | Basic, output-dependent | Richer support |
| Custom key bindings | Not built-in | Yes |
| Terminal UI and advanced rendering | Limited | Additional modules/tools available |
| Minimal dependencies | Good | Requires additional module |

If the CLI is only for an engineering team and is mainly invoked with one-shot commands, JDK Console or a non-interactive runner may suffice. If the CLI is a daily interactive tool with many commands where users need completion/history, JLine delivers a better experience.

## 10. Notes When Running in IDEs, Containers, and CI

Terminal capabilities depend on how the JVM is launched and how the environment provides standard input/output.

**In an IDE:** the Run window may not provide a Java Console like a real terminal. If `System.console()` returns `null`, a JDK Console–based shell cannot perform normal console reads. Run from the integrated terminal or test in an environment matching production deployment.

**In a container:** allocate a pseudo-terminal if interactive usage is desired. When a container runs in the background or stdin is closed, do not expect prompts to work.

**In CI/CD:** a REPL is normally not needed. Use `NonInteractiveShellRunner`, pass all options/arguments explicitly, and let the process exit after execution. Never leave a job waiting for input.

**When output is redirected:** the terminal may not expose capabilities such as colors or cursor control. For machine-readable output, prefer stable formats such as JSON or CSV and avoid terminal control characters.

When using JLine, also test behavior on the actual terminals of target operating systems. Having JLine on the classpath does not mean every terminal supports the same control sequences or native features.

## 11. Differences Between Spring Shell 3.3 and 4.x

Keep these module changes in mind when upgrading:

| Aspect | Spring Shell 3.3.x | Spring Shell 4.x |
|---|---|---|
| JLine in core | JLine was bundled in the standard Spring Shell stack | Core no longer depends on JLine |
| Interactive shell | `InteractiveShellRunner` based on JLine | `SystemShellRunner` or `JLineShellRunner` |
| JDK Console | JDK API could be used directly, though default interactive experience relied on JLine | Core defaults to `java.io.Console` |
| Adding JLine separately | Typically used 3.x starters/modules | Add `spring-shell-jline` or a starter including JLine |
| Table module | `spring-shell-table` was a separate module | Merged into `spring-shell-jline` |
| Runner configuration | Multiple `ShellRunner` beans could participate in dispatch | Only one `ShellRunner` is selected in the application context |

Therefore, when upgrading from 3.3 to 4.x, inspect the dependency tree. If the application relies on JLine's history, tab completion, styled output, or terminal UI, ensure `spring-shell-jline` remains present after migrating to the new modules.

In Spring Shell 4.x, an application does not run multiple `ShellRunner` instances concurrently as in 3.x. Choose the required implementation at startup time.

## 12. Common Mistakes

**Calling `System.console()` without a null check.** A console may not exist in IDEs, background jobs, or when streams are redirected. Check before reading.

**Assuming JLine is always available in `spring-shell-core`.** Starting in Spring Shell 4, core does not depend on JLine. Add `spring-shell-jline` or an appropriate starter.

**Adding the JLine library without checking which runner is selected.** Verify auto-configuration and classpath to confirm whether the application uses `SystemShellRunner` or `JLineShellRunner`.

**Expecting Console to provide history and completion.** `java.io.Console` only offers line-based I/O APIs. Line editing, history, and completion require JLine or a custom mechanism.

**Mixing `System.out` with the shell's writer.** Output can interleave with the prompt or input line. Use the writer from `CommandContext` for command output.

**Reading stdin directly in a command handler.** This can conflict with the shell's reader and breaks in non-interactive runs. Use options, arguments, or an input abstraction.

**Treating JLine as a guarantee that all terminals share identical features.** Native capabilities and control sequences depend on the terminal emulator, OS, and provider. Test in target environments.

**Adding JLine to an automation-only app that needs no REPL.** If a job simply invokes a command and exits, there is no need to add interactive terminal dependencies.

## 13. Selection and Configuration Checklist

- [ ] Determine whether users need basic line I/O or an enhanced interactive shell.
- [ ] Confirm the Spring Shell version in use.
- [ ] For Spring Shell 4.x, remember that `spring-shell-core` does not pull in JLine.
- [ ] Choose `SystemShellRunner` if a basic console suffices and the environment provides a JDK Console.
- [ ] Add `spring-shell-jline` or a suitable starter if JLine is needed.
- [ ] Verify the actual runner selected when the application starts.
- [ ] Handle `System.console()` potentially returning `null`.
- [ ] Use `CommandContext.outputWriter()` for command output in the 4.x API.
- [ ] Accept input via options/arguments instead of reading stdin directly in commands.
- [ ] Use `readPassword()` or an equivalent mechanism for sensitive data.
- [ ] Avoid mixing direct output with the shell writer while the REPL is active.
- [ ] Test on real terminals, IDEs, containers, and CI environments.
- [ ] Do not add JLine dependencies if the application only runs non-interactively and needs no advanced terminal features.

## 14. Official References

- [Spring Shell 4.0.4 — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): module changes, separating JLine from core, `SystemShellRunner`, `JLineShellRunner`, and differing capabilities.
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html): choosing interactive vs. non-interactive runners.
- [Spring Shell 4.0.3 — Building](https://docs.spring.io/spring-shell/reference/building.html): starters, terminal providers, and JLine dependencies.
- [Spring Shell — Writing](https://docs.spring.io/spring-shell/reference/3.3-SNAPSHOT/commands/writing.html): writing output via `System.out`, `Terminal`, and command context.
- [JDK 21 — java.io.Console](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Console.html): console API, `System.console()`, `readLine()`, and `readPassword()`.
- [Spring Shell 4.0.3 API — SystemShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/SystemShellRunner.html): interactive runner based on the JDK console.
- [Spring Shell 4.0.3 API — JLineShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/JLineShellRunner.html): interactive runner using JLine.

JDK Console fits CLIs with basic input/output needs that want to keep dependencies minimal. JLine fits interactive shells needing line editing, history, completion, and rich terminal formatting. In Spring Shell 4.x, make an explicit choice of runner and dependencies since JLine has been separated from `spring-shell-core`.
