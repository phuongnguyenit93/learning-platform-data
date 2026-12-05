# Never Concatenate User Input into Operating System Shell Commands

A Spring Shell command might accept a filename, search keyword, or repository name entered by the user. If the command uses that data to invoke an external program, directly concatenating strings into a shell command can allow the user to alter the command the application intended to run. This is an **OS command injection** vulnerability.

For example, suppose an application intends to run **grep** to search for a keyword, but concatenates the keyword into a **sh -c** string. If the value contains command separators or shell syntax, the shell can execute an additional command. The result may be reading files outside the allowed scope, modifying or deleting data, downloading other programs, or executing operations under the privileges of the account running the application.

The core principle is **never turn user data into command syntax**. Whenever possible, use Java APIs to process files or data. When you genuinely need to run an external program, use **ProcessBuilder** with separate arguments, restrict permitted programs and parameters, validate paths, enforce timeouts, and manage the process lifecycle.

## 1. Distinguishing Spring Shell commands from OS shell commands

Spring Shell provides a parser and command registry for users to invoke application commands, for example:

~~~text
repo status --path=./projects/demo
log search --text="connection failed"
~~~

The strings above follow Spring Shell application syntax. Simply entering a semicolon, pipe, or quotes inside an argument does not mean Spring Shell runs them as Bash or PowerShell syntax.

Risk arises when command code passes input to an operating system interpreter, such as:

- **sh -c** or **bash -c** on Unix-like systems.
- **cmd.exe /c** on Windows.
- **powershell -Command** or **pwsh -Command**.
- Another script or executable that interprets arguments as commands, expressions, or options.

For example, a Spring Shell command calls a service, and that service executes **bash -c** with a string concatenated from input. At that point, input has crossed two parser layers: Spring Shell's parser and the OS shell's parser. Protection must be enforced at the process invocation boundary where data becomes actual arguments.

## 2. Why is string concatenation into commands so dangerous?

The following code is vulnerable:

~~~java
new ProcessBuilder(
        "sh",
        "-c",
        "grep " + searchText + " " + fileName
).start();
~~~

The application expects **searchText** to be only a keyword and **fileName** to be only a filename. However, input data may contain quotes, semicolons, pipes, command substitutions, or other shell syntax. When the string is passed to the shell for parsing, characters in the data can become control syntax.

A benign example payload illustrating execution-flow alteration is:

~~~text
error; echo injected
~~~

If concatenated directly into the command position of a **sh -c** string, the shell can interpret **echo injected** as a second command. In a real application, the second command could perform actions far beyond searching.

Commonly exploited syntax forms include:

| Character or syntax | Typical meaning in shells |
|---|---|
| **;** | Ends one command and starts the next |
| **&&** and **\|\|** | Runs the next command conditionally based on the prior command's result |
| **\|** | Connects stdout of the previous process to stdin of the next process |
| **$()** and backticks | Executes command substitution |
| **>** and **>>** | Redirects output to a file |
| **&** | Runs a process in the background in many shells |
| **\***, **?**, **[]** | Expands filename glob patterns in the shell |
| Quotes | Changes how the shell tokenizes arguments |

Do not try to strip a few dangerous characters and continue concatenating strings. Shells have complex quoting, escaping, expansion rules, and cross-platform differences. A manual filter easily misses syntax or corrupts valid data.

## 3. Prefer Java APIs over external programs

If the goal is reading files, searching text, renaming files, deleting files, or creating directories, Java already has corresponding APIs. There is no need to invoke **grep**, **find**, **mkdir**, **copy**, or **del** just to perform routine file operations.

Example of searching for a string in a file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class LogSearchService {

    public List<String> search(Path file, String text) throws IOException {
        try (Stream<String> lines =
                     Files.lines(file, StandardCharsets.UTF_8)) {
            return lines
                    .filter(line -> line.contains(text))
                    .toList();
        }
    }
}
~~~

**Files.lines()** returns a stream backed by the file. The **try-with-resources** block ensures the stream closes even if processing throws an exception. This approach does not depend on a shell, requires no command string escaping, and is much easier to test.

Some Java APIs that replace shell operations:

| Need | Java API to consider |
|---|---|
| Reading or writing files | **Files.readString()**, **Files.writeString()** |
| Traversing directories | **Files.list()**, **Files.walk()** |
| Creating directories | **Files.createDirectories()** |
| Copying files | **Files.copy()** |
| Moving or renaming | **Files.move()** |
| Deleting files | **Files.delete()** or **Files.deleteIfExists()** |
| Searching text | **String.contains()**, Java regex, or line streams |
| Compressing and extracting ZIPs | **ZipInputStream**, **ZipOutputStream** |
| Fetching HTTP content | **HttpClient** |
| Reading environment variables | **System.getenv()** |

Java APIs do not automatically make every operation safe. You still need to validate paths, restrict directory scope, verify permissions, and prevent path traversal. However, they eliminate an unnecessary shell command-interpretation layer.

## 4. Using ProcessBuilder with an argument list

When you must invoke an external program, pass the executable and each argument separately:

~~~java
ProcessBuilder processBuilder = new ProcessBuilder(
        "/usr/bin/git",
        "-C",
        repository.toString(),
        "status",
        "--short"
);
~~~

Each element in the list is a distinct argument. **ProcessBuilder** launches the program directly; it does not automatically invoke Bash, PowerShell, or **cmd.exe** to parse a string. Spaces, semicolons, or pipes inside an element are passed as literal data for that argument.

ProcessBuilder also does not expand wildcards like **\***, environment variables like **$HOME**, pipes, or redirects like **>**. If you need to connect two processes, Java provides **ProcessBuilder.startPipeline()**; if you need to read files or redirect output, use Java APIs or explicit redirect configuration.

Never wrap individual elements in shell quotes. For example, an argument whose content is **"my file.txt"** is already a single argument. **ProcessBuilder** does not need shell quoting; adding quote characters to the string passes those quotes literally as data.

Example searching a file with **grep** using separate arguments:

~~~java
ProcessBuilder processBuilder = new ProcessBuilder(
        "/usr/bin/grep",
        "--",
        searchText,
        file.toString()
);
~~~

**--** is the end-of-options convention supported by many Unix programs. It tells the program to treat subsequent arguments as operands even if a string starts with **-**. However, not every executable supports **--**; check the target program's documentation and validate each argument individually.

**ProcessBuilder eliminates shell parsing of data, but does not eliminate all forms of argument injection.** The child program still has its own parser and may interpret an argument as an option, subcommand name, expression, or special path.

## 5. Distinguishing shell injection from argument injection

These two issues are related but not identical:

| Type | How it happens | Primary defense |
|---|---|---|
| Shell injection | Data is concatenated into a string for a shell like **sh -c** | Never invoke a shell with strings containing data; use a ProcessBuilder list |
| Argument injection | Target program interprets data as an option or internal command | Allowlists, type/value validation, **--** delimiter if supported |
| Path traversal | Path escapes the allowed directory via **..** or symlinks | Normalize, resolve real path, and verify root |
| Executable hijacking | Program name is resolved via an untrusted PATH | Use trusted executable paths and a controlled environment |

For example, calling **ProcessBuilder("grep", userInput, file)** does not invoke a shell. Yet if **userInput** is a special option, **grep** can change behavior. Place **--** before the pattern if the program supports it, and allow only the input shapes required by business logic.

If users are allowed to pick an execution mode, never pass an arbitrary string to the command. Map choices from an allowlist:

~~~java
import java.util.List;
import java.util.Map;

Map<String, List<String>> modes = Map.of(
        "short", List.of("--short"),
        "verbose", List.of("--verbose")
);

List<String> modeArguments = modes.get(mode);
if (modeArguments == null) {
    throw new IllegalArgumentException("Unsupported mode.");
}
~~~

Then append the mapped arguments to **ProcessBuilder**. Users can only pick a known business value; they cannot supply arbitrary flags to the program.

## 6. Never invoke a shell with strings containing input

Avoid the following patterns:

~~~java
// Insecure: data is concatenated into a shell command
new ProcessBuilder("sh", "-c", "grep " + query + " " + file).start();

// Insecure: PowerShell parses the command string
new ProcessBuilder("powershell", "-Command",
        "Get-Content " + file + " | Select-String " + query).start();

// Insecure: cmd.exe parses the command string
new ProcessBuilder("cmd.exe", "/c", "type " + file).start();
~~~

Do not try to patch this by wrapping input in quotes or escaping a few characters with backslashes. Escaping rules depend on the shell, argument position, and syntactic context. A string safe in one context may be unsafe in another.

**Runtime.exec(String)** is not a good solution either. The single-string overload does not automatically launch a shell across all platforms; it tokenizes the string using Java's own rules, which easily breaks argument boundaries and can still allow argument injection. Use **ProcessBuilder** with an argument list to express intent unambiguously.

### 6.1. If a shell script is genuinely unavoidable

The best approach is replacing the shell with Java APIs or calling executables directly. If an environment strictly requires running a script, the script must be a fixed string controlled by the application; user data must be passed as separate positional arguments and properly quoted inside that shell.

The Bash example below only illustrates parameter passing principles, not a default choice for cross-platform applications:

~~~java
ProcessBuilder processBuilder = new ProcessBuilder(
        "/bin/bash",
        "-c",
        "exec grep -- \"$1\" \"$2\"",
        "grep-wrapper",
        searchText,
        file.toString()
);
~~~

The script string is a constant. Bash receives **searchText** and the path as **$1** and **$2**; double quotes preserve each variable as a single argument when invoking **grep**. **--** prevents patterns or filenames starting with **-** from being mistaken for **grep** options.

This pattern still depends on Bash and **grep** syntax; test it on the exact target platform. Never construct script strings from input, never use **eval**, never drop quotes around variables, and never assume Bash syntax runs unchanged in PowerShell or **cmd.exe**.

## 7. Validating paths before passing them to external programs

User-supplied paths can contain **..**, absolute paths, or symlinks pointing outside the allowed directory. Even without shell injection, the program could still read or modify out-of-scope files.

Example verifying that a repository resides inside an allowed root directory:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class RepositoryPathPolicy {

    private final Path allowedRoot;

    public RepositoryPathPolicy(Path allowedRoot) throws IOException {
        this.allowedRoot = allowedRoot.toRealPath();
    }

    public Path resolveExistingRepository(String userInput) throws IOException {
        Path requested = Path.of(userInput);
        Path candidate = requested.isAbsolute()
                ? requested
                : allowedRoot.resolve(requested);
        Path realPath = candidate.toRealPath();

        if (!realPath.startsWith(allowedRoot)) {
            throw new SecurityException("Path is outside the allowed area.");
        }

        if (!Files.isDirectory(realPath)) {
            throw new IllegalArgumentException("Path is not a directory.");
        }

        return realPath;
    }
}
~~~

**toRealPath()** resolves the path to its canonical real path and resolves symlinks for existing targets. Comparing against the normalized root detects paths escaping the permitted area. Never rely on string prefix checks on directory names; string comparison can confuse **projects-safe** with **projects**.

If an operation creates a new file, the target file might not exist yet so **toRealPath()** cannot be called directly on it. Canonicalize the parent directory, verify the real parent directory is inside the allowed root, and then create the file inside that directory. Consider symlinks and race conditions if another process can modify the directory between validation and use.

## 8. Allow only predefined executables and actions

Never let users enter arbitrary executables or subcommands:

~~~java
// Avoid: user controls the executable
new ProcessBuilder(executableFromUser, argument).start();
~~~

Instead, configure trusted executables in the application or deployment environment, then select actions from an allowlist:

~~~java
import java.util.List;

enum RepositoryAction {
    STATUS,
    DIFF
}

List<String> argumentsFor(RepositoryAction action) {
    return switch (action) {
        case STATUS -> List.of("status", "--short");
        case DIFF -> List.of("diff", "--stat");
    };
}
~~~

Do not let users pass raw flags such as **--upload**, **--delete**, **--config**, or output paths unless business logic requires them. Validate child program options against a readable, understandable allowlist; do not try to build a universal filter for arbitrary executables.

External programs run with the Spring Shell process's privileges. Run the application under an account with least-privilege permissions; never run a CLI shell as administrator/root merely to avoid permission errors.

## 9. Managing working directory and environment

**ProcessBuilder** lets you configure the child process's working directory and environment variables:

~~~java
ProcessBuilder processBuilder = new ProcessBuilder(
        configuredGitExecutable.toString(),
        "-C",
        repository.toString(),
        "status",
        "--short"
);

processBuilder.directory(repository.toFile());
processBuilder.environment().put("GIT_TERMINAL_PROMPT", "0");
~~~

These decisions affect the child process:

- **Executable:** use a trusted path rather than resolving a program name from an uncontrolled PATH.
- **Working directory:** set an explicit directory rather than relying on whatever current directory the parent process happened to start in.
- **Environment:** do not pass unnecessary secrets or control variables; prevent user input from overriding **PATH**, **HOME**, **JAVA_TOOL_OPTIONS**, or program configuration variables.
- **Locale:** if deterministic output is needed for parsing, configure an appropriate platform locale instead of parsing localized text.

**ProcessBuilder.environment()** starts with the inherited environment of the parent process. Modify only the necessary variables; wiping the entire environment can prevent some Windows programs from launching due to missing system variables. Environment policies must be tested on the target platform.

## 10. Managing timeouts, exit codes, and process lifecycles

Never call **waitFor()** indefinitely for a program that could hang. Set a timeout and handle thread interruption:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class GitStatusRunner {

    public void runStatus(
            Path gitExecutable,
            Path repository) throws IOException {

        ProcessBuilder builder = new ProcessBuilder(
                gitExecutable.toString(),
                "-C",
                repository.toString(),
                "status",
                "--short"
        );
        builder.redirectErrorStream(true);
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        try {
            boolean finished = process.waitFor(15, TimeUnit.SECONDS);
            if (!finished) {
                process.destroy();
                if (!process.waitFor(2, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                    process.waitFor();
                }
                throw new IllegalStateException("Git command exceeded the allowed timeout.");
            }

            if (process.exitValue() != 0) {
                throw new IllegalStateException(
                        "Git command failed with exit code " + process.exitValue()
                );
            }
        }
        catch (InterruptedException ex) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for git command.", ex);
        }
    }
}
~~~

This example discards output because the command only needs to know whether the process succeeded or failed. If output must be displayed, read stdout and stderr in a controlled manner. When using pipes, drain streams while the process is running; waiting for the process to exit before reading can fill OS pipe buffers, blocking the child process and causing a deadlock.

Never read unbounded output into memory. Cap bytes or line counts, filter sensitive information, and avoid printing raw output verbatim if the child program can emit control characters or untrusted data.

**destroyForcibly()** acts on the spawned process. If that program spawns child processes of its own, you need a process-tree management strategy or OS containment mechanism; never assume killing the parent process always terminates all descendants.

## 11. Integrating safely into Spring Shell commands

The command should only accept data, perform preliminary checks, and call a dedicated service. The service validates paths, selects a fixed executable, and constructs the argument list.

Spring Shell 4 command example:

~~~java
import java.nio.file.Path;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class RepositoryCommands {

    private final RepositoryStatusService statusService;

    public RepositoryCommands(RepositoryStatusService statusService) {
        this.statusService = statusService;
    }

    @Command(
            name = {"repo", "status"},
            description = "Display repository status."
    )
    public String status(
            @Option(longName = "path", required = true) Path path) {
        return statusService.status(path);
    }
}
~~~

The service never concatenates **path** into a shell string. It validates the root, invokes a configured executable, and passes the path as a separate element in the argument list. Separating the service this way makes it easy to test path policies and the process runner without booting the entire shell.

Never wrap a command in **@Transactional** just to run an external process. An external process does not participate in Spring's JDBC transactions; a database rollback cannot undo files or side effects created by an executable. When a workflow coordinates database changes and external processes, design explicit states, retries, and compensation steps.

## 12. Controlling external program output

Output from an executable is also untrusted data. It can contain:

- Sensitive details such as internal paths, usernames, or tokens.
- ANSI escape sequences that change colors, move the cursor, or spoof terminal content.
- Huge strings that exhaust memory or render the interface unusable.
- Text varying by locale, program version, or operating system.

If the command only needs the exit code, discard output or redirect it to a controlled destination. If output must be shown, filter sensitive data, bound size, strip disallowed control characters, and keep stdout separate from stderr.

Never use an external program's output to build a subsequent shell command. If a follow-up step is needed, use the exit code and structured parsed data, then map to an allowlisted action.

## 13. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Input containing **;** runs an extra command | Concatenated input into **sh -c** or **cmd /c** | Never build shell command strings; use a ProcessBuilder list |
| Arguments with spaces get split | Used Runtime.exec(String) or custom tokenization | Pass each argument as a separate element |
| Pattern starting with **-** alters behavior | Argument injection into the child program | Use **--** if supported and validate input |
| Path reads files outside root | Did not canonicalize path or resolve symlinks | Resolve real path and verify root directory |
| Wrong executable runs | Relied on an untrusted PATH | Configure a trusted executable path |
| Process hangs indefinitely | Missing timeout | Use waitFor(timeout, unit) and destroy on expiration |
| Process keeps running after parent destroyed | Process spawned child processes | Manage process tree or OS containment |
| Process deadlocks while writing output | Did not drain pipes while process ran | Drain stdout/stderr concurrently or redirect |
| Logs leak sensitive data | Printed entire command, arguments, or output | Redact secrets and log only required metadata |
| Windows behaves differently from Linux | Different shell syntax and argument parsers | Avoid shells; test executables on each target OS |
| Assuming ProcessBuilder prevents all injection | Overlooked target executable's own parser | Combine argument lists with allowlists and validation |

## 14. Security testing for external commands

Tests should verify argument structure and behavioral boundaries:

| Test case | Expected verification |
|---|---|
| Input containing spaces | Still passed as a single argument |
| Input containing **;**, **\|**, **$()**, or quotes | Does not spawn a second command |
| Input starting with **-** | Not interpreted as an unexpected option |
| Path containing **..** | Rejected if it escapes the allowed root |
| Path using a symlink outside root | Rejected |
| Executable not in allowlist | Never launched |
| Unsupported option | Rejected before creating a process |
| Process exceeds timeout | Terminated and command returns a clear error |
| Thread interrupted | Process terminated and interrupt status preserved |
| Non-zero exit code | Command does not report success |
| Very large output | Does not exhaust heap or hang the terminal |
| Output containing ANSI/control characters | Filtered or safely rendered |
| Running on Windows and Linux | Arguments and paths work on target platforms |

You do not need to invoke a real shell in unit tests to prove strings are safe. Inject a process launcher abstraction and assert on the generated executable and argument list. Integration tests should run only a mock executable or a safe read-only command against temporary directories and test fixtures.

## 15. Checklist before invoking OS programs

- [ ] Evaluated Java APIs as an alternative to external programs.
- [ ] Never concatenate user data into **sh -c**, **bash -c**, **cmd /c**, or **powershell -Command** strings.
- [ ] Use **ProcessBuilder** with separate executable and argument elements.
- [ ] Executables are configured from trusted sources and allowlisted.
- [ ] Subcommands and options are controlled by the application.
- [ ] Use **--** when supported to end option parsing.
- [ ] Validate input types, lengths, formats, and values.
- [ ] Normalize paths, verify real paths, and enforce root boundaries.
- [ ] Configure working directory and environment intentionally.
- [ ] Enforce timeouts, handle exit codes, and handle interruption.
- [ ] Manage stdout/stderr to prevent deadlocks and cap output.
- [ ] Never log secrets or sensitive data.
- [ ] Run the application with minimal operating system privileges.
- [ ] Include tests for shell metacharacters, option injection, path traversal, and timeouts.
- [ ] Test on all actually supported operating systems.

Spring Shell helps organize commands for operators, but whenever a command invokes an external program, the security boundary lies in how the application creates the process. Keep data strictly in argument slots, restrict permitted executables and actions, validate paths, and manage timeouts and process resources. Whenever a Java API can do the job, using the Java API eliminates shell parsing altogether.

## References

- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html) — creating processes, passing commands and separate arguments, configuring working directories, environments, and redirecting streams.
- [Java SE — Process](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html) — waitFor with timeout, exitValue, destroy, destroyForcibly, and stream management.
- [Java SE — ProcessHandle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessHandle.html) — process metadata and parent/child process relationships.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) — avoiding OS commands when APIs exist, parameterization, and allowlists.
- [OWASP — OS Command Injection](https://owasp.org/www-community/attacks/OS_Command_Injection) — overview of vulnerabilities when untrusted data alters OS command syntax.
- [CWE-78 — Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html) — classification of command injection flaws.
- [CWE-88 — Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html) — flaws where data alters how programs parse argument delimiters.
- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — registering commands in Spring-managed beans.
- [Spring Shell 4 API — Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) — declaring options and passing input data to commands.
