# Sanitizing External Input When Constructing Commands

## 1. Objectives and Scope

Java applications sometimes need to invoke an operating system program to convert files, compress data, run image-processing tools, call system utilities, or execute operational tasks. When the program name, parameters, or paths are built from requests, configuration files, or user data, that data can alter the behavior of the launched process.

`java.lang.ProcessBuilder` is the standard API since Java 5 for describing commands and creating subprocesses. This API accepts a command as a list of elements; each element represents the executable or an argument. That representation helps the application maintain a boundary between the command structure controlled by the program and external input data.

However, `ProcessBuilder` does not automatically validate or sanitize data. The application must still control the executable, options, arguments, paths, environment, and permissions of the subprocess.

In the `JAVA_VERSION_JAVA5` module, this lesson applies APIs still useful in modern Java and focuses on safe command construction. After this lesson, you will be able to:

1. Distinguish command injection, argument injection, and option injection.
2. Construct commands using an argument list instead of concatenating shell strings.
3. Only allow executables and options defined by the application.
4. Validate data against the grammar and value domain of the task.
5. Restrict paths to prevent path traversal.
6. Minimize permissions, environment, and data received by the subprocess.
7. Test both valid data and payloads intended to alter commands.
8. Manage output, runtime, and resources of the subprocess.

## 2. Risks When Putting External Data into Commands

Suppose an application receives a filename or search query from a user and invokes an external program. If the application mixes that data into the command structure, input may be interpreted as control syntax.

Three error categories must be distinguished:

| Category | What happens | Example risk |
| --- | --- | --- |
| Command injection | A shell interprets data as operators or new commands | Command separators, pipelines, or command substitution |
| Argument injection | Data alters how the target program understands the argument list | A value is interpreted as an option instead of data |
| Option injection | A value starting with an option prefix turns on flags or changes program mode | Filename starting with `--` or `-` |

Additionally there are path traversal, executable hijacking, unsafe environments, and excessive resource consumption. An application can avoid shell injection yet still suffer argument injection or path traversal if it merely switches to `ProcessBuilder` without validating data.

Do not treat every special character as dangerous in every context. A semicolon inside an ordinary argument does not automatically run a second command; it becomes dangerous when a shell or target program interprets it according to its own grammar. Identify accurately which component will parse the data.

## 3. ProcessBuilder Accepts an Argument List

The preferred usage is passing the executable and each argument as separate elements:

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class ProcessExample {
    public static void main(String[] args) throws IOException {
        List<String> command = new ArrayList<String>();
        command.add("/usr/bin/tool");
        command.add("--version");

        ProcessBuilder builder = new ProcessBuilder(command);
        Process process = builder.start();
    }
}
```

In the example:

- The first element is the executable.
- Subsequent elements are arguments in order.
- Each element is passed as a single argument unit.
- `ProcessBuilder` does not automatically open a shell to interpret `;`, `&&`, `|`, `$()`, or wildcards.

When input data needs to be added, add that data as a separate element after validating it:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/search-tool");
command.add("--fixed-strings");
command.add("--");
command.add(validatedSearchText);
command.add(validatedFilePath);

Process process = new ProcessBuilder(command).start();
```

This example assumes the target program supports the `--` option to end the option list. Check the contract of the specific executable; not every tool supports the same syntax.

### 3.1. An Argument Can Contain Whitespace

There is no need to manually put double quotes around an argument just because it contains spaces. When using a list, put the entire value into a single element:

```java
command.add("--output");
command.add("/srv/app/results/monthly report.txt");
```

Do not add quotes to data manually:

```java
command.add("\"/srv/app/results/monthly report.txt\"");
```

In the latter case, the quotes can become literal characters of the path name or value passed to the target program. Argument grouping is already expressed by the list structure.

## 4. Do Not Concatenate Data into Shell Command Strings

A dangerous pattern is concatenating external data into a string and asking a shell to parse it:

```java
String userFile = request.getParameter("file");

String command = "tool --input " + userFile;
Process process =
        new ProcessBuilder("sh", "-c", command).start();
```

If data contains shell syntax, the shell may interpret it as part of command structure. This creates command injection.

Some common ways shells are invoked:

- `sh -c` or `bash -c` on Unix-like systems.
- `cmd.exe /c` on Windows.
- `powershell -Command` when running PowerShell.

Do not pass command strings containing untrusted data into these modes. Use `ProcessBuilder` with a fixed executable and a separate argument list:

```java
String userFile = validateFileId(request.getParameter("file"));

List<String> command = new ArrayList<String>();
command.add("/usr/local/libexec/tool");
command.add("--input");
command.add(resolveTrustedInput(userFile).getAbsolutePath());

Process process = new ProcessBuilder(command).start();
```

`Runtime.exec(String)` is also not a safe shell mechanism. It is not a general shell invocation and splitting a single string into tokens follows its own rules; using `ProcessBuilder(List<String>)` makes argument boundaries explicit and easier to inspect.

### 4.1. There Is No Universal Shell Escaping Rule

Quoting and escaping depend on the shell, platform, and where data sits in the grammar. Bash rules cannot be applied verbatim to PowerShell or the Windows command processor. Even within the same shell, how an argument is escaped can differ when data sits inside strings, command substitution, or redirects.

Therefore, do not try to build a single `escapeCommand()` function for all operating systems. Avoiding a shell is the most controllable choice. If a special requirement forces using a shell, the script must be fixed and managed by the application; data must be passed through a separate argument or input mechanism that the shell and script handle safely.

## 5. Distinguishing Shell Injection and Argument Injection

Using an argument list eliminates automatic shell interpretation of metacharacters when no shell is launched. Yet the target program still has its own command-line grammar.

For example, the application wants to pass filename `report.txt` to a tool. An external value like `--delete-all` can be interpreted by the tool as an option if the argument position permits it.

Therefore two layers of defense are needed:

1. **Process boundary:** do not let a shell interpret data as command syntax.
2. **Target program boundary:** only pass arguments in the exact positions and grammar the tool expects.

Practical measures:

- Program, subcommand, and options must be decided by code or trusted deployment configuration.
- User-supplied values must only go into defined data positions.
- Place the `--` delimiter before positional arguments if the tool supports it.
- If an option accepts a value, verify how the tool's parser handles values starting with `-`.
- Reject options supplied directly by users.
- Do not let an arbitrary data field determine the executable or subcommand.

## 6. Only Allow Known Executables and Operations

The executable is part of the command structure and should not be taken directly from requests:

```java
// Không an toàn: người dùng quyết định chương trình được chạy.
String executable = request.getParameter("program");
Process process =
        new ProcessBuilder(executable, "--version").start();
```

Map the business choice to a fixed set of executables:

```java
private static String executableFor(String operation) {
    if ("thumbnail".equals(operation)) {
        return "/usr/local/libexec/thumbnail-tool";
    }
    if ("archive".equals(operation)) {
        return "/usr/local/libexec/archive-tool";
    }

    throw new IllegalArgumentException("Unsupported operation");
}
```

Other choices should also be mapped using an allowlist:

```java
private static String formatOption(String format) {
    if ("png".equals(format)) {
        return "png";
    }
    if ("jpeg".equals(format)) {
        return "jpeg";
    }

    throw new IllegalArgumentException("Unsupported format");
}
```

Do not concatenate external values directly into executable paths or option names. If the executable is configured via deployment, that configuration must be controlled by trusted administrators, not by user requests.

### 6.1. Using Trusted Executable Paths

If only a program name like `tool` is passed, the operating system may search for the executable using the process environment's lookup rules. An untrusted directory appearing early in `PATH` can cause a different program to be run.

When high security is required:

- Use an absolute path to an executable that has been deployed and controlled.
- Restrict write permissions on directories containing executables.
- Do not set the application's working directory to a location containing user-created executables.
- Do not let untrusted environment variables determine the `PATH` used to locate programs.
- Verify executable permissions and provenance in the deployment process.

Absolute paths reduce reliance on `PATH`, yet the executable file and parent directories must still be protected from substitution.

## 7. Validating Data by Allowlist and Value Domain

Do not use a blacklist of a few characters like `;`, `&`, or `|` as the sole defense. Forbidden-character lists frequently miss target program grammars and are easily bypassed through encodings or alternative interpretations.

Define valid data according to the function:

| Data type | Appropriate validation rule |
| --- | --- |
| Job ID | Character set and bounded length |
| File format | Allowlist such as `png`, `jpeg` |
| Count or port | Parse as number and check valid range |
| Processing mode | Enum or mapping from a fixed set of choices |
| Filename | Use internal ID or specific filename grammar |
| Free text | Length limit, control characters, and receiving program's rules |
| Path | Resolve inside allowed directory and check containment |

Job ID validation example:

```java
import java.util.regex.Pattern;

private static final Pattern JOB_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,40}");

private static String validateJobId(String value) {
    if (value == null || !JOB_ID.matcher(value).matches()) {
        throw new IllegalArgumentException("Invalid job id");
    }
    return value;
}
```

Allowlists ensure data only represents a value within the domain. For free text, restricting to ASCII is not always possible; in that case set length limits, reject unnecessary control characters, and clearly define how the target program handles Unicode.

### 7.1. Parse Into Typed Data Before Building the Command

Do not pass numeric strings directly into commands when the application can parse and validate them first:

```java
private static int validatePageCount(String raw) {
    final int count;
    try {
        count = Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("Invalid page count", ex);
    }

    if (count < 1 || count > 500) {
        throw new IllegalArgumentException("Page count is out of range");
    }
    return count;
}
```

Then convert back to string from the validated numeric value. This ensures the data represents an integer within the business domain, not an arbitrary command fragment.

## 8. Preventing Option Injection by Fixing Argument Structure

A filename or text value starting with `-` can be interpreted as an option by the target program. If the tool supports it, place `--` before positional arguments to signal that subsequent elements are data:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/file-tool");
command.add("--inspect");
command.add("--");
command.add(validatedFilePath);
```

`--` is a common convention yet not supported by every program. Confirm the specific executable's documentation before relying on it.

For options taking values, check how the parser handles the forms:

```text
--label VALUE
--label=VALUE
```

If the parser supports the attached form, `--label=` can help keep the value attached to the option. Yet this is not a universal rule. Always follow the tool's contract rather than guessing how it parses.

Do not allow requests to send an entire option list. If the UI needs to allow selecting certain modes, map each valid choice to fixed arguments constructed by the application.

## 9. Controlling Paths and Preventing Path Traversal

Paths are special data because they decide which files the subprocess can read or write. A string like `../../private/secret` can escape the intended directory if the application joins paths without checking.

Best practice is receiving a validated business ID and mapping it to a file inside an application-managed directory:

```java
private static File resolveInput(String jobId) throws IOException {
    String safeId = validateJobId(jobId);

    File inputDirectory =
            new File("/srv/app/incoming").getCanonicalFile();
    File inputFile =
            new File(inputDirectory, safeId + ".data").getCanonicalFile();

    String root = inputDirectory.getPath();
    String prefix = root + File.separator;

    if (!inputFile.getPath().startsWith(prefix)) {
        throw new SecurityException("Input path is outside allowed directory");
    }

    if (!inputFile.isFile()) {
        throw new IllegalArgumentException("Input file is unavailable");
    }

    return inputFile;
}
```

The example snippet assumes the staging directory has controlled access permissions and path comparison rules match the deployment OS. In cross-platform applications, use containment operations appropriate for the filesystem provider and normalize platform case handling.

`getCanonicalFile()` normalizes paths and resolves symlinks at check time. However, if untrusted actors can modify directories or symlinks between the check and when the subprocess opens the file, a TOCTOU (*time of check to time of use*) race condition still exists.

To reduce risk:

- Use a staging directory owned by the application account where users lack permission to create arbitrary symlinks.
- Construct filenames from internal IDs rather than accepting absolute paths from requests.
- Do not let the subprocess run with read access to the entire filesystem if it only needs one directory.
- Ensure the file cannot be swapped during the window between validation and processing.
- If stronger guarantees are needed, use file-handle mechanisms or sandboxes matching the operating system and deployment architecture.

Do not rely solely on stripping `../`; path traversal can take many representations and also depends on the filesystem.

## 10. Limiting Argument Length and Count

Unbounded input data can cause process creation errors, memory consumption, or exceed operating system command-line limits. Limits must match business needs and the executable:

- Cap the number of arguments.
- Cap the length of each value.
- Cap total data size passed on the command line.
- Reject empty strings if the parameter is required.
- Do not pass large file contents as an argument.
- Limit how many concurrent processes a single user or tenant can spawn.

If large amounts of data must be passed, use an input file in a staging directory with controlled permissions or send data via `Process.getOutputStream()` (the subprocess's stdin). Do not turn large data into a command-line string.

## 11. Passing Sensitive Data and stdin

Arguments can appear in process monitoring tools, diagnostic dumps, logs, or error reports depending on the platform. Therefore, avoid passing passwords, access tokens, or long-lived secrets directly on the command line.

If the executable supports reading data from stdin, you can use the process's stream:

```java
ProcessBuilder builder =
        new ProcessBuilder("/usr/local/libexec/credential-tool", "--read-stdin");

Process process = builder.start();

java.io.OutputStream input = process.getOutputStream();
try {
    input.write(secretBytes);
    input.flush();
} finally {
    input.close();
}
```

This example is only suitable when the tool has a contract to receive data from stdin and the application manages the lifecycle of sensitive data. Writing to a stream does not automatically guarantee secrets are erased from all copies in memory.

For secrets, additional measures are needed:

- Do not include secrets in logs or exception messages.
- Do not put secrets in filenames or arguments.
- Restrict staging file permissions if a file must be used.
- Use a secret manager or platform credential mechanism when appropriate.
- Minimize secret lifetime and avoid creating unnecessary string copies.

Do not pass sensitive data into shell scripts via interpolation.

## 12. Controlling Subprocess Working Directory and Environment

Subprocesses typically inherit the environment from the Java process and run in the default working directory determined by how they were launched. Both factors can affect the target program.

Set the working directory explicitly:

```java
ProcessBuilder builder =
        new ProcessBuilder(command);

builder.directory(new File("/srv/app/work"));
Process process = builder.start();
```

If the tool needs certain environment variables, provide only those that are necessary and controlled:

```java
Map<String, String> environment = builder.environment();

environment.put("APP_MODE", "batch");
environment.remove("UNUSED_DEBUG_SETTING");
```

The map from `ProcessBuilder.environment()` configures the subprocess's environment. This operation does not modify `System.getenv()` of the current JVM.

Do not arbitrarily clear the entire environment because the executable or operating system may need certain platform variables. If using an allowlist, determine the minimum variables per platform and test in the real deployment environment.

Avoid inheriting unnecessary secrets, untrusted `PATH` entries, or configuration variables that could alter executable behavior.

## 13. Comprehensive Example: Safer File Processing Tool Launch

The example below assumes the file processing tool supports the `--format` option and `--` delimiter. Executable path, input directory, and working directory are fixed deployment configuration protected by operating system permissions.

```java
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class ThumbnailLauncher {
    private static final String TOOL =
            "/usr/local/libexec/thumbnail-tool";

    private static final File INPUT_DIRECTORY =
            new File("/srv/app/incoming");

    private static final File WORK_DIRECTORY =
            new File("/srv/app/work");

    private static final Pattern JOB_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    public Process start(String jobId, String format)
            throws IOException {

        String safeJobId = validateJobId(jobId);
        String safeFormat = validateFormat(format);

        File input = resolveInput(safeJobId);

        List<String> command = new ArrayList<String>();
        command.add(TOOL);
        command.add("--format");
        command.add(safeFormat);
        command.add("--");
        command.add(input.getAbsolutePath());

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(WORK_DIRECTORY);
        builder.redirectErrorStream(true);

        return builder.start();
    }

    private static String validateJobId(String value) {
        if (value == null || !JOB_ID.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid job id");
        }
        return value;
    }

    private static String validateFormat(String value) {
        if ("png".equals(value)) {
            return "png";
        }
        if ("jpeg".equals(value)) {
            return "jpeg";
        }
        throw new IllegalArgumentException("Unsupported format");
    }

    private static File resolveInput(String jobId)
            throws IOException {
        File root = INPUT_DIRECTORY.getCanonicalFile();
        File input = new File(root, jobId + ".data").getCanonicalFile();

        String prefix = root.getPath() + File.separator;
        if (!input.getPath().startsWith(prefix)) {
            throw new SecurityException("Input path is outside the job directory");
        }

        if (!input.isFile()) {
            throw new IllegalArgumentException("Input file does not exist");
        }

        return input;
    }
}
```

Key points in the example:

1. The user only supplies the job ID and a format from the allowlist.
2. The executable is fixed in deployment configuration.
3. The filename is built from a validated ID inside the staging directory.
4. The command is represented by an argument list.
5. `--` ends options according to the assumed tool contract.
6. The working directory is set explicitly.
7. No request data is placed into a shell command.

The example still needs adjustment for the actual executable. You must verify that the tool supports the options used, staging directory permissions, symlink policy, and how output is read. `ProcessBuilder` does not automatically sandbox the subprocess; the process typically runs with the permissions of the OS account running the JVM.

## 14. Managing Output, Exit Codes, and Runtime

Controlling input is insufficient if the subprocess can write unbounded output or run forever. An untrusted request can spawn many processes or trigger resource-heavy tasks.

Points to control:

- Read stdout and stderr to avoid full pipes blocking the subprocess.
- If merging errors into output with `redirectErrorStream(true)`, still read the merged stream.
- Limit bytes of output kept in memory or written to logs.
- Check the exit code after the process finishes.
- Set timeouts and limit concurrent processes.
- On timeout, cancel the process and handle child/descendant processes if the tool spawns additional processes.
- Do not return raw error output to users if it contains internal paths or sensitive data.

`Process.waitFor()` has existed since Java 5 and waits for the process to exit. On modern JDKs, the `waitFor(long, TimeUnit)` overload from Java 8 supports timeouts; `destroyForcibly()` also exists since Java 8 to request stronger process termination. Cancelling the parent process does not necessarily automatically clean up every child process created by the executable, so design process groups/job objects or platform supervisors if the task can create a process tree.

Do not wait for the process to finish while neglecting finite-capacity stdout/stderr when the tool writes substantial data. Consume streams concurrently or configure redirects to suitably bounded destinations.

## 15. Subprocesses Are Not Sandboxes

`ProcessBuilder` creates a new process, yet by itself it does not isolate filesystem, network, CPU, memory, or user permissions. If the JVM runs under a privileged account, the subprocess typically inherits those privileges.

For tools processing untrusted data:

- Run under an OS account with least privilege.
- Restrict readable and writable directories.
- Restrict network access if the tool needs no connectivity.
- Use containers, sandboxes, or OS isolation mechanisms when the threat model demands it.
- Apply quotas for CPU, memory, process count, and time.
- Update executables and dependent libraries via maintenance processes.
- Do not treat hiding the executable name or job UUID as an authorization mechanism.

Controlling arguments prevents data from altering command structure; it does not replace sandboxing and authorization.

## 16. Testing Inputs and Generated Commands

Separate command construction from launching the process to make testing easier. You can create a function returning the validated argument list; production passes that list to `ProcessBuilder`, while tests inspect each element.

Tests should cover:

| Group | Test data | Expectation |
| --- | --- | --- |
| Valid | ID matching grammar, supported format | Command has expected executable and arguments |
| Missing value | null or empty string | Rejected if field is required |
| Invalid grammar | Path separators or characters outside allowlist | Rejected before start |
| Shell metacharacters | `;`, `&&`, `|`, `$()` | Never concatenated into shell command; verify value is rejected or passed as a literal argument per contract |
| Option injection | Values starting with `-` or `--` | Rejected or protected with `--` if tool supports it |
| Path traversal | `../`, absolute paths, external symlinks | Cannot access outside allowed directory |
| Too long | Arguments or total payload exceeding limits | Rejected before process creation |
| Secrets | Mock tokens or passwords | Absent from logs and command lines |

Do not check only the command string printed in logs; inspect the actual argument list passed to the builder. In integration tests, you can use a small test executable deployed with the test suite to record each argument in a structured way.

Do not run dangerous payloads on real machines to prove defenses. Use mock executables or isolated test harnesses to verify the program receives the exact expected arguments.

## 17. Common Mistakes

| Mistake | Why dangerous or wrong | Fix |
| --- | --- | --- |
| Concatenating input into `sh -c` or `cmd /c` | Shell can interpret input as syntax | Use fixed executable and argument list |
| Thinking ProcessBuilder validates input automatically | API only launches the process | Validate per application and tool contract |
| Taking executable from request | User can pick arbitrary programs | Allowlist operations and executables |
| Only blocking `;` | Misses argument/option/path injection | Validate grammar and value domains |
| Putting everything in one String | Hard to distinguish command and arguments | Use `List<String>` |
| Manually adding quotes to arguments | Quotes can become literal data | One list element per argument |
| Letting users pass options | Can enable dangerous tool modes | Construct options yourself from allowlist |
| Believing `--` is always supported | Syntax depends on executable | Check target program documentation |
| Accepting arbitrary absolute paths | Can read/write files out of scope | Use internal IDs and staging directory |
| Only checking `../` | Does not fully handle symlinks and path variants | Normalize, containment, directory permissions, and anti-race |
| Using uncontrolled PATH-based executable | Can run wrong binary | Use absolute paths and protect directories |
| Passing secrets via arguments | Can leak in process inspection or logs | Use stdin or appropriate secret mechanism |
| Not capping output or runtime | Can cause resource exhaustion | Timeouts, output caps, quotas, and concurrency limits |
| Thinking a new process is a sandbox | Process still has JVM account privileges | Least privilege and OS sandboxing |

## 18. Self-Assessment Exercises

### Exercise 1. Argument List

Why use `new ProcessBuilder(List<String>)` instead of concatenating data into a command string?

**Answer:** The list explicitly represents the executable and each separate argument. When no shell is invoked, characters like `;` or `&&` inside an argument do not become shell syntax.

### Exercise 2. Limits of Protection

Does using an argument list eliminate every form of injection?

**Answer:** No. The target program can still interpret data as options, subcommands, or paths. You must control the executable's grammar and validate values.

### Exercise 3. Option Injection

What problem can a filename starting with `--delete` cause?

**Answer:** The tool can treat that name as an option. If the tool supports it, use `--` to end options; otherwise, apply filename rules and data-passing methods per the specific contract.

### Exercise 4. Executable

Should a program path be taken from a request so users can pick a tool?

**Answer:** No. Use an allowlist mapping business choices to deployed and controlled executables.

### Exercise 5. Path Traversal

Why is merely stripping `../` insufficient to protect paths?

**Answer:** There are path variants, symlinks, and race conditions between checking and when the program opens the file. Use internal IDs, protected staging directories, and proper containment checks.

### Exercise 6. Shell Quoting

Can a single shared escape function be used for Bash, PowerShell, and the Windows command processor?

**Answer:** No. Quoting syntax depends on the shell and context. Prefer not invoking a shell and passing separate arguments.

### Exercise 7. Secrets

Why should passwords not be passed via command-line arguments?

**Answer:** Arguments can appear in process inspection, diagnostic dumps, or logs depending on the OS. Use stdin or a secret mechanism supported by the tool.

### Exercise 8. Sandbox

Does ProcessBuilder automatically restrict the subprocess's filesystem and network permissions?

**Answer:** No. The process usually runs under the JVM account's privileges. Apply least privilege and OS sandbox/container mechanisms when appropriate.

## 19. Pre-Start Checklist for Launching Processes

1. Is the executable fixed or selected from a trusted allowlist?
2. Are the executable path and its containing directory protected?
3. Is the command represented as a separate argument list?
4. Are shells avoided and is input concatenation into command strings avoided?
5. Are options and subcommands controlled by the application?
6. Are all inputs parsed, length-limited, and domain-validated?
7. Are values starting with `-` handled according to the tool's contract?
8. Is `--` verified to be supported by the executable before using it?
9. Are paths resolved within allowed directories and protected against symlinks/races?
10. Are working directory and environment configured intentionally?
11. Are secrets excluded from command lines, logs, and unnecessary environment variables?
12. Are process count, runtime, and output capped?
13. Does the process run with minimum OS privileges?
14. Do tests check the command list, option injection, path traversal, and overly long inputs?
15. Do error messages avoid exposing commands, secrets, and internal paths?

## 20. References

- [Java SE 26 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): command list, working directory, environment, redirects, and starting processes.
- [Java SE 26 API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): streams, wait, exit value, and process lifecycle.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): preventing command injection, allowlists, and how to invoke OS programs.
- [MITRE CWE-78 — Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html): description of command injection weakness and impact.

**Key Takeaway:** Use `ProcessBuilder(List<String>)` to keep the executable and each argument separate, yet still validate against the target program's grammar. Executable, options, directories, and permissions must be controlled by the application; external data may only go into defined, bounded, and validated positions. Avoid shells, restrict paths and resources, and run subprocesses with least privilege.
