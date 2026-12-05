# Separating Command and Arguments as a List

## 1. ProcessBuilder Accepts the Executable and Individual Arguments

`ProcessBuilder` launches a new process by taking the executable name along with its arguments. The constructor accepts a list of strings or a sequence of strings; the first element is the program to run, and the remaining elements are each argument passed to that program in order.

Example:

```java
ProcessBuilder builder = new ProcessBuilder(
        "git",
        "log",
        "-1",
        "--oneline");

Process process = builder.start();
```

The command above has the structure:

| Position | Value | Role |
| ---: | --- | --- |
| 0 | `git` | Executable |
| 1 | `log` | First argument |
| 2 | `-1` | Second argument |
| 3 | `--oneline` | Third argument |

ProcessBuilder does not accept a complete command line and split it by spaces automatically. Each element in the list is already a separate argument. Therefore, the following syntax is wrong when trying to run git with two parameters:

```java
// Sai: toàn bộ chuỗi có thể bị xem là tên executable.
new ProcessBuilder("git log -1 --oneline");
```

Pass the executable and each argument separately:

```java
new ProcessBuilder("git", "log", "-1", "--oneline");
```

This rule is the foundation for properly handling paths with spaces and avoiding concatenating input into a shell command.

## 2. Each Element Is One Argument, Even When Containing Spaces

Suppose the file path is:

```text
C:\Data Files\reports\monthly report.csv
```

The path must be passed intact as a single element:

```java
Path input = Path.of("C:\\Data Files\\reports\\monthly report.csv");

ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--input",
        input.toString());
```

There is no need to manually add double quotes around the path. If you write:

```java
new ProcessBuilder(
        "report-tool",
        "--input",
        "\"C:\\Data Files\\reports\\monthly report.csv\"");
```

then the double quotes are characters inside the passed argument; they are not syntax wrapping the argument as when typing a command in a shell. Only add quotes if the target program itself requires quote characters as data.

The two forms below also have different semantics:

```java
new ProcessBuilder("tool", "--name", "Alice Smith");
new ProcessBuilder("tool", "--name=Alice Smith");
```

The first form passes three arguments: `tool`, `--name`, and `Alice Smith`. The second form passes two arguments: `tool` and `--name=Alice Smith`. The target program decides which option syntax is supported.

## 3. Building a Clear Command List

When a command has many arguments or is built conditionally, building a list step by step makes the code easier to inspect:

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

Path input = Path.of("data/input file.txt");
Path output = Path.of("build/result file.txt");

List<String> command = new ArrayList<>();
command.add("converter");
command.add("--input");
command.add(input.toString());
command.add("--output");
command.add(output.toString());
command.add("--format");
command.add("json");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

The list above is equivalent to:

```text
converter
--input
data/input file.txt
--output
build/result file.txt
--format
json
```

This is a structured representation of arguments, not a command line to be copied verbatim into a terminal. When debugging, you can log each element with an index or display it in an escaped form to recognize exact argument boundaries.

For a fixed list, you can use the varargs constructor:

```java
ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--format", "json",
        "--input", input.toString(),
        "--output", output.toString());
```

Varargs still applies the rule of one String per argument.

## 4. Does Not Automatically Parse Spaces, Quotes, or Shell Characters

When running an executable directly, ProcessBuilder does not automatically invoke a shell to interpret syntax such as:

| String/character | Common shell meaning | With ProcessBuilder running directly |
| --- | --- | --- |
| Whitespace | Separates words/commands | Just a character inside an argument if in the same element |
| Single/double quotes | Groups words or expands variables per shell rules | Ordinary character in the argument |
| `*` and `?` | Wildcard/globbing | Does not automatically expand into a file list |
| `$HOME` | Environment variable expansion in some shells | Does not automatically substitute the variable's value |
| `~` | Home directory expansion in some shells | Does not automatically expand |
| `|` | Pipe between processes | Ordinary character in the argument |
| `>` and `>>` | Output redirection | Does not automatically create files or redirect |
| `;`, `&&` | Separates or chains commands | Does not automatically execute a second command |

Example:

```java
new ProcessBuilder("search-tool", "*.log");
```

The program receives the literal string `*.log`. If you need to select files matching a pattern, list the files in Java and pass each path:

```java
try (var paths = Files.list(Path.of("logs"))) {
    paths.filter(path -> path.getFileName().toString().endsWith(".log"))
         .forEach(path -> command.add(path.toString()));
}
```

This snippet illustrates expanding the file list at the Java layer. In a real application, build and launch the command after the list has been collected, while also handling the case where no matching files exist.

If you need to redirect input/output/error, use ProcessBuilder APIs such as `redirectInput`, `redirectOutput`, `redirectError`, or read/write Process streams. Do not add `>` or `|` characters to the command expecting ProcessBuilder to understand them like a shell.

## 5. ProcessBuilder Does Not Automatically Run a Shell

ProcessBuilder launches the specified executable. It does not automatically execute shell syntax. This is an important difference compared to a user typing a command line in a terminal.

When you actually pass a shell as the executable, the shell interprets arguments according to its own syntax. For example, programs like `sh`, `bash`, `cmd.exe`, or PowerShell have modes accepting a script/command string. In that case, injection risk arises if untrusted data is concatenated into the script string.

Do not build commands like:

```java
String userName = request.getParameter("name");
String script = "lookup-user " + userName;
ProcessBuilder builder = new ProcessBuilder("sh", "-c", script);
```

If userName contains shell syntax, the shell may interpret it as another command or expression. Passing the script as a single argument does not make the script content safe.

Prefer invoking the executable directly and passing each value as an argument:

```java
String userName = request.getParameter("name");

ProcessBuilder builder = new ProcessBuilder(
        "/usr/local/bin/lookup-user",
        "--",
        userName);
```

Here `--` is an option-termination convention supported by many CLIs; use it only when the target program supports it. Even without shell injection, you must still validate userName according to business rules and understand how the target program processes arguments.

If invoking a shell is unavoidable because pipes or shell builtins are needed, use a fixed script, pass data via stdin or a separate data channel, and strictly adhere to the exact escaping/quoting of that specific shell. Do not concatenate user input directly into a command string.

## 6. Separating Arguments Does Not Eliminate All Forms of Injection

Passing arguments as separate elements prevents the shell from interpreting metacharacters. However, the target program still has its own parser and rules.

For example, a filename input starting with a hyphen:

```java
String fileName = request.getParameter("file");

ProcessBuilder builder = new ProcessBuilder(
        "archive-tool",
        "extract",
        fileName);
```

If fileName is `--delete-all`, the target program may interpret it as an option instead of a filename. This is **argument/option injection**, not shell injection.

Appropriate measures:

- Use an allowlist for executables and subcommands.
- Validate data type, length, format, and range of each argument.
- Normalize and verify paths against an allowed root directory; do not just check string prefixes.
- Use the option separator `--` if the target program supports it.
- Do not let untrusted input determine the executable or script path.
- Check resource access permissions in the application before launching the process.

Example checking that a path lies under an allowed directory:

```java
Path root = Path.of("/srv/imports").toRealPath();
Path candidate = root.resolve(fileName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside the import directory");
}
```

For existing files, `toRealPath()` helps resolve symlinks according to the filesystem. If the file does not exist yet, you need to design parent directory checks and an appropriate symlink policy; simple path string checks are insufficient against all race conditions.

## 7. Specifying the Executable and Working Directory

The first element of the command list specifies the executable. You can use a program name for the operating system to find according to the execution environment, or provide an explicit path:

```java
ProcessBuilder byName = new ProcessBuilder(
        "git", "status", "--short");

ProcessBuilder byPath = new ProcessBuilder(
        "/usr/bin/git", "status", "--short");
```

An executable name like `git` typically depends on the parent process's `PATH`. For sensitive tasks or production environments, consider a configured and controlled executable path instead of trusting a PATH that could be modified.

The subprocess's working directory is configured separately:

```java
ProcessBuilder builder = new ProcessBuilder(
        "git", "status", "--short");
builder.directory(Path.of("/srv/project").toFile());
```

`directory()` does not add an argument and does not alter the command list. It only sets the working directory for the subprocess. Relative paths processed by the target program are typically resolved from this working directory.

Do not assume the working directory is the directory containing the Java file or the project directory. Configure it explicitly if the command depends on relative files.

## 8. Process Environment Is a Separate Configuration

Environment variables are not arguments. ProcessBuilder allows configuring the environment via `environment()`:

```java
ProcessBuilder builder = new ProcessBuilder(
        "report-tool", "--format", "json");

builder.environment().put("APP_MODE", "batch");
builder.environment().put("LANG", "en_US.UTF-8");
```

If the target program needs a value like a token or password, consider dedicated credential mechanisms and environment access permissions. Do not put secrets on the command line because the command line can appear in process listings, diagnostic logs, or monitoring tools.

Do not put an entire string like `APP_MODE=batch report-tool --format json` into one argument expecting ProcessBuilder to split it into environment and command. Configure the environment map and command list separately.

## 9. The Command List Is Mutable

`ProcessBuilder.command()` returns the current command list. This list can be modified and changes affect the builder configuration:

The constructor accepting `List<String>` and the `command(List<String>)` method keep a reference to the passed list rather than making an independent copy. Therefore, if the caller modifies the original list after passing it, the ProcessBuilder configuration also changes. If the list is immutable, such as created with `List.of(...)`, modification operations via `builder.command()` may throw `UnsupportedOperationException`.

```java
ProcessBuilder builder = new ProcessBuilder(
        "tool", "--mode", "safe");

List<String> command = builder.command();
command.set(2, "fast");
command.add("--verbose");

Process process = builder.start();
```

After these changes, the builder will run the new command. Therefore:

- Do not share the same mutable ProcessBuilder across multiple concurrent tasks.
- Do not let another component modify the command list while another is preparing to call `start()`.
- If a snapshot is needed for logging or inspection, create a copy with `new ArrayList<>(builder.command())`.
- If you need a ProcessBuilder with a list independent of the caller, pass a mutable copy such as `new ArrayList<>(sourceCommand)` to the constructor.
- Each run with a different set of arguments should create a separate ProcessBuilder to prevent old state from leaking into a new run.

ProcessBuilder is not guaranteed to be thread-safe. Synchronize externally if sharing is genuinely needed, though typically each execution should have its own builder.

## 10. Validating the Command Before start

You can extract the argument-list creation logic into a function for inspection and reuse:

```java
static List<String> buildCommand(Path input, Path output) {
    List<String> command = new ArrayList<>();
    command.add("/opt/tools/converter");
    command.add("--input");
    command.add(input.toAbsolutePath().normalize().toString());
    command.add("--output");
    command.add(output.toAbsolutePath().normalize().toString());
    command.add("--format");
    command.add("json");
    return command;
}

List<String> command = buildCommand(inputPath, outputPath);
if (command.isEmpty() || command.get(0).isBlank()) {
    throw new IllegalArgumentException("Executable is missing");
}

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

In a real application, you must verify that the executable is in an allowed location, input/output paths satisfy policies, and options are supported. `isBlank()` exists since Java 11; if compatibility with older JDKs is needed, use an appropriate empty/whitespace string check.

`start()` may throw `IOException` if the executable is not found, permissions are insufficient, the process cannot be created, or another system error occurs. This is a launch failure, distinct from a non-zero exit code returned after the program finishes running and reports failure.

## 11. Observing Actual Arguments When Debugging

You should not log a command simply by joining its elements with spaces and treating that as a re-runnable command line. That joining loses the boundary between an argument containing spaces and multiple separate arguments.

For example, the following two commands differ:

```java
List<String> first = List.of("tool", "--label", "monthly report");
List<String> second = List.of("tool", "--label", "monthly", "report");
```

The first command has three elements; the second command has four elements. If both are logged as space-separated strings, they may look identical.

Log in a structured way:

```java
List<String> command = builder.command();
for (int i = 0; i < command.size(); i++) {
    logger.debug("process argument[{}]={}", i, command.get(i));
}
```

For sensitive data, redact before logging. Do not write passwords, access tokens, or personal data to logs merely for command debugging.

## 12. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Passing an entire command line in one String | JVM looks for an executable whose name includes the arguments | Separate executable and each argument |
| Manually adding quotes around paths with spaces | Quotes may become literal characters of the argument | Pass the path as a separate element |
| Expecting `*` to automatically expand into files | Program receives literal wildcard | List files in Java and pass each path |
| Expecting `>` or `|` to be handled by shell | No automatic redirection/pipe | Use redirect/stream API or a controlled fixed shell |
| Concatenating input into `sh -c`/`cmd /c` | Can create shell command injection | Invoke executable directly, pass arguments separately |
| Thinking separating arguments blocks all injections | Target program may still interpret input as an option | Validate against target CLI and use `--` if supported |
| Using input to choose the executable | Can run programs outside allowlist | Configure fixed executable or allowlist |
| Using relative paths without setting directory | Process may look for files in unexpected working directory | Set working directory explicitly or use absolute paths |
| Putting environment into the command string | Program receives one malformed argument | Use `environment()` separately |
| Sharing builder and command list across threads | Command can change unexpectedly | Create a separate builder for each run |
| Logging commands as a space-joined string | Cannot see exact argument boundaries | Log each argument with index and redaction |
| Not handling IOException from start | Cannot distinguish launch failures | Catch and handle launch errors separately from exit code |

## 13. Self-Check Exercises

### Exercise 1: Separating Commands

To run `tool --input report.csv`, should you create a ProcessBuilder with one String or three Strings?

**Answer:** Three Strings: `tool`, `--input`, `report.csv`. The first element is the executable, and the next two elements are arguments.

### Exercise 2: Paths with Spaces

How should the path `C:\Reports\Annual Report.csv` be placed in the command list?

**Answer:** Put the entire `Path.toString()` into a single element. Do not manually wrap it in double quotes.

### Exercise 3: Quotes

If an argument is a string containing double quotes around a filename, are the double quotes automatically stripped?

**Answer:** No. When invoking an executable directly, quotes are characters of the argument. Only add them if the target program expects data with quotes.

### Exercise 4: Wildcards

Does `new ProcessBuilder("tool", "*.txt")` automatically pass all TXT files?

**Answer:** No. Wildcards are not automatically expanded by a shell. List files in Java and pass each path.

### Exercise 5: Shell Injection

Does passing user input as a single argument element eliminate shell injection?

**Answer:** When invoking an executable directly, no shell interprets metacharacters. However, you must still check for option injection and how the target program's parser handles arguments.

### Exercise 6: Option Injection

What problem can a filename starting with `--delete` cause?

**Answer:** The target program may treat it as an option. Validate input and use the option terminator `--` if the CLI supports it.

### Exercise 7: Working Directory

Does calling `builder.directory(path.toFile())` add the path to the command list?

**Answer:** No. It configures the subprocess's working directory; the command and arguments remain unchanged.

### Exercise 8: Mutable Command List

Does modifying the list returned from `builder.command()` affect subsequent `start()` calls?

**Answer:** Yes. This is the builder's command list; modifying it alters the configuration that will be used upon launch.

## 14. Reference Documentation

- [Java SE 25 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): constructors, command list, working directory, environment, redirects, and start.
- [Java SE 25 API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): process lifecycle, streams, wait, and exit value.
- [Java SE 25 API — Path](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): representing and normalizing paths.
- [Java SE 25 API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): traversing and manipulating files from Java.

**Key Takeaway:** The first element of the command list is the executable; each subsequent element is an argument. ProcessBuilder does not automatically split command lines, expand wildcards, or interpret pipes/redirections like a shell. Pass paths and data with spaces as a single element, invoke executables directly, validate according to the target program's parser, and only invoke a shell when truly necessary with a fixed, controlled script.
