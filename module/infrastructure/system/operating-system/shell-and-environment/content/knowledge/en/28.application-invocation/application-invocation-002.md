# When to Use a Shell vs. Direct Process Invocation

## 1. Two Ways to Launch a Program, Two Completely Different Contracts

A web application, CI job, or desktop program needs to call an external tool to compress files, check versions, generate reports, or run Git. There are two fundamental approaches:

1. **Direct process invocation:** the application selects the executable and passes **a list of arguments with clear boundaries**, along with the environment and working directory; the OS/runtime creates the process. No shell steps in to interpret `|`, `>`, or `&&`.
2. **Shell invocation:** the application passes **a text command snippet** to a shell such as `/bin/sh`, Bash, `cmd.exe`, or PowerShell; the shell parses syntax, expands variables, globs, handles quoting, redirection, and pipelines, and then invokes the corresponding programs.

Examples of **intent** (not code for a specific language yet):

```text
Direct:
    executable = /usr/bin/grep
    argv       = ["-F", "--", "hello world", "notes.txt"]

Shell:
    shell      = /bin/sh
    script     = "grep -F -- 'hello world' notes.txt | wc -l"
```

In the direct example, the argument `hello world` is passed as **one element**; the space does not create a new argument. In the shell example, the `|` symbol works only because a **shell** is present. If you pass the entire string `"grep -F ... | wc -l"` as the executable name in a direct invocation, the OS will not automatically turn it into a pipeline.

**Foundational principle of this lesson:** prefer **direct invocation** when the executable and arguments are known; use a shell only when you genuinely need **shell semantics** and have controlled inputs, paths, and syntax.

This topic belongs to the **Application Invocation** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects knowledge of quoting, `PATH`, environment variables, pipelines, standard streams, exit codes, processes, and differences across Bash/PowerShell/CMD for **safe, testable task automation**.

After this lesson, you will be able to:

- Understand that a shell is an **interpreter**, not a mandatory part of every process.
- Know when to use direct APIs such as `subprocess.run([...])`, `spawn(file, args)`, or `ProcessStartInfo.ArgumentList`.
- Decide when `sh -c`, `cmd /c`, a PowerShell script, or a dedicated script file is needed.
- Pass paths containing spaces, Unicode, empty strings, and arguments starting with `-` properly.
- Avoid command injection, option injection, `PATH` hijacking, lost exit codes in pipelines, and I/O deadlocks.
- Establish contracts for `stdin`/`stdout`/`stderr`, timeouts, process cancellation, working directory, encoding, and error reporting.

## 2. Layered Model of Invocation from an Application

```mermaid
flowchart TD
    A["Application: input + policy"] --> D{"Need shell syntax?"}
    D -->|"No"| E["Process API: executable + argv[]"]
    D -->|"Yes"| S["Shell API: shell + script text"]
    S --> P["Shell parser: expansion, quote, pipe, redirect"]
    P --> C["Process APIs create stage(s)"]
    E --> C
    C --> O["OS: process + fd/handles + environment"]
    O --> R["Child runs; stdout/stderr/exit status"]
    R --> A
```

**Key takeaway:** a process creation API **does not mean** a shell. On Unix, a program typically uses variants of `fork/exec`, `posix_spawn`, or `execve`. On Windows, the platform typically goes through `CreateProcessW` and related APIs. A shell appears only if **you request a shell or the API's runtime decides to invoke via a shell**.

### 2.1. Direct Invocation Preserves Argument Boundaries

A direct invocation is typically expressed as:

```text
program: "/usr/bin/tool"
args:    ["--input", "/data/my file.txt", "--format", "json"]
cwd:     "/workspace"
env:     {"APP_MODE": "safe", ...}
stdin:   inherit / pipe / file
stdout:  inherit / pipe / file
stderr:  inherit / pipe / file
timeout: 30s
```

The list has **four** arguments; no shell splits `/data/my file.txt` into two. However, the **target program** still has its own option parser: an argument `-x` may be treated as an option by it, and paths with special characters may be subject to API/filesystem limits.

### 2.2. Shell Invocation Adds an Entire Programming Language

```sh
printf '%s\n' "line one" "line two" |
    grep -F -- "line" > "filtered.txt"
```

The shell handles pipes, quotes, redirection, and stage placement; `printf` may be a builtin. **The application calling the shell** must decide input escaping, the specific shell, working directory, exit status, and side effects such as truncating `filtered.txt`.

A shell script can be reasonable when the workflow **is version-controlled**, reviewed, and tested like source code. Risk is especially high when an application **concatenates a command string from untrusted data** and asks a shell to interpret it.

## 3. Decision Tree: Direct or Shell?

| Need | Preference | Reason |
|---|---|---|
| Call a known executable with specific parameters | **Direct** | Clear argument boundaries, fewer parser layers |
| Call a tool with simple file input/output | **Direct + file/stream API** | No need for shell `>` or `<` |
| Pass `stdin` from a string/byte buffer | **Direct + pipe/stdin** | Keeps data from turning into commands |
| Run two tools connecting `stdout`→`stdin` | **Direct + two children/pipe** when per-stage codes matter; shell if simple workflow and trusted input | Pipelines can also be built via process APIs |
| Need shell builtins (`cd`, `export`, `set`) | **Shell or equivalent API** | Builtins are not standalone executables with the same semantics |
| Need globs, parameter expansion, shell conditionals | **Controlled shell script**, or equivalent in host language | Expansions happen only when a shell runs |
| Run a reviewed shell script file | **Invoke interpreter directly with script file and args**; usually safer than building `sh -c` from text | Script holds logic, data stays in arguments |
| Script depends on interactive shell/profile/job control | **Redesign or use controlled corresponding shell** | Hard to automate, hard to reproduce |
| Input is a user-supplied filename/URL | **Direct with validation** | Avoids injection from metacharacters |
| Command built from template with untrusted data | **Do not choose a shell string**; prefer direct/typed API | Escaping is complex and crosses multiple parsers |
| Need native OS behavior and portable execution | **Host runtime direct API** branching per OS | Shell syntax differs across POSIX, CMD, PowerShell |

### 3.1. Quick Decision Checklist

Before writing `shell=True`, `exec("...")`, `cmd /c`, or `sh -c`, ask yourself:

1. Do I need **shell-processed operators** such as `|`, `&&`, `>`, wildcards, or `$(...)`?
2. Can the same task be done with **host language APIs** (file I/O, globbing, stream piping, status checks)?
3. Does **external data** enter the command? Is it guaranteed **never to become code** when the parser runs?
4. Do I need to observe **each program's exit status**, or only a pipeline summary?
5. Which shell is present in the deployment environment? `/bin/sh` differs from Bash; `cmd.exe` differs from PowerShell.

If you do not need the shell language and have a typed API available, **direct invocation is usually the most accurate choice**.

## 4. Unix: `execve`, `posix_spawn`, and `/bin/sh -c`

On Unix, a process typically launches another program using the `execve()` API family, combined with process creation via `fork()` or `posix_spawn()`. The function `execve(path, argv, envp)` expresses the core idea: **executable path**, an **`argv` array**, and **environment** are passed separately.

```text
execve(
    "/usr/bin/grep",
    ["grep", "-F", "--", "some phrase", "input.txt"],
    ["LANG=C.UTF-8", "PATH=/usr/bin:/bin", ...]
)
```

This is a conceptual description, not a shell command to run directly. On Unix, `argv[0]` is the string the program receives, usually its name; a shell does not participate merely because `"some phrase"` contains a space.

### 4.1. Why Does `execve()` Not Need a Shell to Run a Command?

An executable or a script with a valid shebang can be handled by the kernel/loader according to the OS contract. A shell enters the picture when:

- The application intentionally invokes `/bin/sh` / Bash with `-c` or a script.
- A wrapper/library defaults to passing input through a shell.
- A command/script target requires an appropriate interpreter to execute.

Direct execution **does not** automatically interpret `&&`, `|`, `>`, or `*` like a shell. If you pass `"*.log"` directly to an executable, that program normally receives the literal string containing the asterisk, unless **the program itself** performs globbing.

### 4.2. Role of `PATH` and Absolute Paths

`execve("/usr/bin/tool", ...)` uses the specified path. However, some wrapper APIs or `execvp`, `posix_spawnp` may **search `PATH` by name** if the caller only passes `tool`.

**Risk:** if `PATH` contains a user-writable directory ahead of trusted directories, the name `tool` can resolve to an unexpected executable. For sensitive tasks, specify the executable from a trusted location and check ownership/permissions according to your threat model; do not treat the caller's `PATH` as a security policy.

### 4.3. A Shell Can Be a Script File Instead of `-c` with Concatenated Text

When a workflow is complex enough to need Bash (loops, traps, pipelines, functions), keep the logic in a managed script file and invoke the interpreter with `argv`:

```text
program = "/usr/bin/env"
args = ["bash", "/opt/app/scripts/process-report.sh", "--input", "my file.txt"]
```

However, `/usr/bin/env bash` still relies on **`PATH`** to locate Bash; if a fixed executable is required, specify the verified Bash path instead of `env`. The data `my file.txt` is a separate argument; **inside the script**, you still must use `"$@"`, `"$1"` properly and never `eval` input.

A shell script **is still source code**, not automatically safe just because it lives in a file. Control write permissions, reviews, dependencies, globbing, expansion, shell version, and secret handling.

### 4.4. `sh -c` May Be Needed, but Control Input

```sh
# Internal command fully controlled by the developer:
sh -c 'printf "%s\n" "ready" | wc -l'
```

Here `sh` parses the pipe and quotes. If you only need a `wc` step on data, the application can spawn one `wc -l` child and write to its `stdin`, avoiding a shell just to create a pipe.

**Do not use**:

```text
shell_script = "cat " + user_filename + " | grep ERROR"
```

Because `user_filename` may contain metacharacters, whitespace, quotes, or command substitution. Multi-layer quoting is a source of bugs; pass **the filename as an argument** and move filtering logic to a direct API or a properly designed dedicated script.

## 5. Python `subprocess`: Direct and Shell Examples

`subprocess` provides a practical way to see the difference between **list arguments** and **shell command strings**. The snippets below are educational examples; you do not need to run Python to read this lesson.

### 5.1. Direct: Pattern and Filename Are Two Distinct Data Values

```python
from pathlib import Path
import subprocess

input_file = Path("/home/app/reports/my notes.txt")
pattern = "ERROR: disk full"

# Assumes /usr/bin/grep exists on the target Linux/Unix system.
result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", pattern, str(input_file)],
    check=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=15,
)

if result.returncode == 0:
    print("At least one matching line")
elif result.returncode == 1:
    print("No matching line")
else:
    raise RuntimeError(
        f"grep failed with exit code {result.returncode}"
    )
```

Key points:

1. `subprocess.run([...])` defaults to `shell=False`: each list element represents one argument.
2. `"-F"` enables GNU grep fixed-string matching; `"--"` typically ends options so a pattern/filename starting with `-` is not treated as an option. Not **every executable** supports `--`.
3. `"ERROR: disk full"` and `"my notes.txt"` preserve spaces.
4. `grep` uses return code 0 (match), 1 (no match), and greater than 1 for various errors per contract; do not use `check=True` without distinguishing code 1 if "no match" is a normal outcome.
5. `capture_output=True` collects `stdout`/`stderr` into memory. Do not use it for potentially huge outputs without bounds.

### 5.2. When to Use `check=True`

```python
import subprocess

completed = subprocess.run(
    ["/usr/bin/git", "--version"],
    check=True,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
)
print(completed.stdout.strip())
```

`check=True` tells `subprocess` to raise `CalledProcessError` if the child returns nonzero. It is useful when **every nonzero exit is an application failure**, though you still must catch/categorize exceptions (executable not found, timeout, permission denied, and nonzero exit are distinct categories).

`"/usr/bin/git"` is an assumed path on one Linux distribution and is not guaranteed on every machine. The application must configure/resolve a trusted executable per OS rather than hardcoding an imagined path and claiming "subprocess is broken".

### 5.3. Shell Invocation in Python

```python
import subprocess

# Use only when the script string is fully controlled by the developer.
completed = subprocess.run(
    "printf '%s\\n' ready | wc -l",
    shell=True,
    executable="/bin/sh",
    check=True,
    capture_output=True,
    text=True,
    timeout=10,
)
print(completed.stdout.strip())
```

On POSIX, `shell=True` with a command string normally invokes a shell, defaulting to `/bin/sh` if `executable` is omitted. Bashisms such as arrays or `[[ ... ]]` **are not guaranteed by POSIX `sh`**, so do not pass `shell=True` and assume the shell is Bash.

### 5.4. Anti-Pattern with Command Injection

```python
# DO NOT execute: external data can turn into shell syntax.
user_path = get_path_from_request()
bad_command = "cat " + user_path + " | wc -l"
# subprocess.run(bad_command, shell=True)
```

If the user path contains `;`, `&&`, `$(...)`, or special quotes, it can break out of the "filename" context and become **shell code**. A safer approach is:

```python
from pathlib import Path

# If you only need to count lines, use Python's file API when appropriate.
path = Path(user_path)
with path.open("rb") as stream:
    line_count = sum(1 for _ in stream)
```

This example counts newline-terminated segments and any final segment per binary iterator semantics; it **does not by itself solve** path traversal, access permissions, symlinks, or oversized files. The application must still enforce path policy, resource limits, and authorization. The main point is that **no shell is needed** for a simple file-reading task.

## 6. Node.js: `spawn`, `execFile`, and `exec`

In Node.js, the `node:child_process` module offers three common choices:

| API | Default Shell? | Use When | Things to Watch |
|---|---|---|---|
| `spawn(file, args, options)` | **No** (unless `shell: true`) | Long-running child, large streams, need `stdin`/`stdout`/`stderr` control | `error`, `exit`, `close` events, backpressure |
| `execFile(file, args, options, callback)` | **No** by default | Run executable and capture bounded output | `maxBuffer`, nonzero errors, Windows batch nuances |
| `exec(command, options, callback)` | **Yes**, via shell | Need controlled shell syntax | Command injection, quoting, `maxBuffer`, OS-specific shell |

### 6.1. `spawn`: Passing `argv` Separately

```javascript
import { spawn } from "node:child_process";

const file = "/usr/bin/grep";
const inputPath = "/home/app/reports/my notes.txt";
const pattern = "ERROR: disk full";

const child = spawn(
  file,
  ["-F", "--", pattern, inputPath],
  {
    shell: false,
    cwd: "/home/app",
    stdio: ["ignore", "pipe", "pipe"],
  },
);

let stdout = "";
let stderr = "";
child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");
child.stdout.on("data", (chunk) => { stdout += chunk; });
child.stderr.on("data", (chunk) => { stderr += chunk; });

child.on("error", (error) => {
  console.error("Failed to start child:", error.code);
});

child.on("close", (code, signal) => {
  // For grep: code 0 = match; 1 = no match; other = error.
  console.log({ code, signal, stdoutLength: stdout.length });
});
```

**Limitations:** the code above illustrates events and is not a production wrapper. Unbounded concatenation of `stdout`/`stderr` can exhaust memory when a child outputs large data. In production, enforce **caps**, stream to an appropriate sink, stop/clean up when limits are exceeded, and avoid logging sensitive content. The `error` event can occur if starting fails; `close` occurs after the process ends and stdio streams have closed, used to finalize I/O. A process may have no exit code if terminated by a signal.

### 6.2. `execFile`: Convenient for Small, Bounded Output

```javascript
import { execFile } from "node:child_process";

execFile(
  "/usr/bin/git",
  ["--version"],
  { encoding: "utf8", timeout: 10000, maxBuffer: 64 * 1024 },
  (error, stdout, stderr) => {
    if (error) {
      console.error("Git failed:", error.code ?? error.message);
      return;
    }
    console.log(stdout.trim());
  },
);
```

`execFile` reduces boilerplate for small outputs. However, `error` is not limited to exit codes: it also covers spawn failures, timeouts, buffer limits, and permissions. The example path `/usr/bin/git` is valid only on some Unix systems. If the executable path comes from configuration, verify **config source and ownership**.

### 6.3. `exec`: Shell Command String

```javascript
import { exec } from "node:child_process";

// Fixed script text, never concatenating request input.
exec(
  "printf '%s\\n' ready | wc -l",
  { shell: "/bin/sh", timeout: 10000, maxBuffer: 64 * 1024 },
  (error, stdout) => {
    if (error) throw error;
    console.log(stdout.trim());
  },
);
```

`exec` picks a shell by environment (typically `/bin/sh` on POSIX, `ComSpec/cmd.exe` on Windows), or via the specific `shell` option. Hence this command string is **not portable to Windows** as-is: `printf` may be unavailable, quoting and pipes change, and shell builtins and exit statuses differ.

### 6.4. Avoid `shell: true` Just to Handle Spaces in Paths

Wrong mindset:

```javascript
// DO NOT USE for untrusted input:
// spawn("my-tool " + userFilename, { shell: true });
```

Right approach for a real executable:

```javascript
spawn("/opt/tools/my-tool", [userFilename], { shell: false });
```

Of course, if `userFilename` starts with `-` and the tool treats it as an option, you must also use `--` or a verified API/option of **that specific tool**. `shell: false` reduces command injection but does not automatically solve **option injection**.

## 7. Windows: `CreateProcess`, Command Line, and `.bat`/`.cmd`

On POSIX, the kernel API `execve` takes an **`argv` array**. On Windows, `CreateProcessW` takes **a command-line string** along with application name and environment/process flags. Many runtimes (.NET, Python, Node) provide an **argument list** API and then perform escaping/quoting to build the command line.

This means:

- `args = ["a b", "c"]` is still the **most accurate host-API approach** to distinguish two arguments.
- Yet on Windows, how **the target program splits the command line into `argv`** depends on its runtime/parser (C runtime, `CommandLineToArgvW`, custom parser, or CMD).
- Cases with `"` inside an argument, backslashes immediately before quotes, and empty strings must be tested on the **target executable**.
- Do not test once on `cmd.exe` and conclude every `.exe` receives `argv` identically.

### 7.1. Calling `.exe` Directly Is Usually the Simplest Path

On Windows, a host program can launch `C:\Tools\report.exe` and pass `args` via API. If `report.exe` accepts input path `C:\Work Files\report.txt`, one element in the argument list suffices to preserve **one-argument intent**; there is no need to build `"C:\Tools\report.exe \"C:\Work Files\report.txt\""` and hand it to CMD.

**However**, paths with spaces in the `executable path` must be set via the proper API field; do not add quote characters **into the path value itself** when the API already has a separate `FileName`/`ApplicationName` field.

### 7.2. `.bat` and `.cmd` Are CMD Scripts

A `.cmd` or `.bat` file contains **batch syntax**, not machine-code executables like `.exe`. Calling a batch file from an API may route through CMD, even when `shell=False` is set at the host layer in cases handled specially by the OS/runtime.

Therefore:

- Do not treat `shell=False` as proof of **no CMD parsing** if the target is a batch file.
- Do not concatenate input variables into a `cmd /c` string and escape them using POSIX rules.
- Prefer writing a batch wrapper with **simple, bounded, tested parameters**, or move untrusted-input handling into an `.exe`/API with clear `argv`.
- When running `.cmd` is unavoidable, verify the quoting/escaping mechanics of **both the host language and CMD**, including `&`, `|`, `>`, `%`, `!`, and quotes.

Python's `subprocess` documentation includes a specific note on Windows batch-file behavior when passing **untrusted arguments**. Because of version-dependent edge cases, **do not apply one rule mixing `shell=True`/`shell=False` to all targets**; choose direct executables when possible and test batch targets directly.

### 7.3. CMD Differs from PowerShell

CMD has `&`, `&&`, `||`, `|`, `>`, and `%VAR%`. PowerShell has its own parser, command discovery, object pipeline, `$var`, call operator `&`, script blocks, and stream redirection. Moving a string written for Bash verbatim into `cmd /c` or `powershell -Command` will **not automatically make it a valid script**.

If a host program must run PowerShell, distinguish **invoking the PowerShell executable** from **invoking scripts/commands inside PowerShell**. A managed PowerShell script in a separate file is usually easier to control than stuffing code and user input into a `-Command` string.

## 8. PowerShell: Call Operator `&` Is Not `Invoke-Expression`

PowerShell is both a **shell** and a runtime capable of invoking native executables. An invocation:

```powershell
$exe = 'C:\Tools\report.exe'
$arguments = @('--input', 'C:\Work Files\report.txt', '--format', 'json')

# Run only if the executable has been verified as an authorized tool:
# & $exe @arguments
```

`&` is the **call operator**: PowerShell uses the command name/path in `$exe` and applies the `args` array via array splatting `@arguments`. It **does not** interpret a string variable containing the whole `"report.exe --input ... --format json"` as a fresh command typed at a prompt.

### 8.1. Why Is `& $commandLine` Wrong When It Contains Args Too?

```powershell
$commandLine = 'Get-Date -Format yyyy-MM-dd'

# Wrong: PowerShell tries to find a command literally named "Get-Date -Format yyyy-MM-dd".
# & $commandLine

$command = 'Get-Date'
$parameters = @{ Format = 'yyyy-MM-dd' }
& $command @parameters
```

`& $command` invokes the cmdlet properly, and `@parameters` binds named parameters. For native executables, **array splatting** is generally appropriate for ordered `argv`, though native quoting behavior must be tested per PowerShell version and OS.

### 8.2. `Invoke-Expression` Re-Evaluates Command Text

```powershell
# Do not use with untrusted input:
# Invoke-Expression "Get-Content $userPath"
```

`Invoke-Expression` parses and **executes text as PowerShell code**. Using it to fix space issues is a dangerous choice. For file paths, use `-LiteralPath` or an executable and argument list; for multi-step workflows, write proper PowerShell code rather than assembling code strings.

### 8.3. Native Argument Passing Changes Across PowerShell Versions

Windows PowerShell 5.1 uses **legacy native argument passing**; PowerShell 7.3+ introduces a new mechanism and the `$PSNativeCommandArgumentPassing` preference variable on supported versions, with `Standard`, `Windows`, and `Legacy` modes.

```powershell
$argsForNative = @(
    '--text', 'two words',
    '--empty', '',
    '--quote', 'a"b',
    '--unicode', 'Tiếng Việt'
)
```

The array holds all elements, yet **the actual native `argv` received** can differ across Windows PowerShell 5.1, PowerShell 7.3+, `.exe` targets, and `.cmd` targets—especially for empty strings, embedded quotes, and backslashes. Use an executable that inspects real `argv`, printing counts and escaped strings; output from `Write-Host $argsForNative` is not proof.

### 8.4. `Start-Process` Does Not Fully Replace `&`

```powershell
# Windows: assuming a trusted tool actually exists:
# $p = Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList '--version' -Wait -PassThru
# $p.ExitCode
```

`Start-Process` is useful when you need a process object, `-Wait`, `-PassThru`, file redirection, or Windows launch policies. However, `-ArgumentList` (even when taking `string[]`) **does not guarantee `argv` boundaries like `ProcessStartInfo.ArgumentList`**. Verify when arguments contain quotes and empty args.

`Start-Process -Verb RunAs` can request elevation on Windows; it **creates another process** rather than elevating the current one, and is unsuitable for automatically fixing Access Denied errors. For non-interactive automation, provision an appropriate principal rather than expecting a UAC prompt.

## 9. .NET/C#: `ProcessStartInfo.ArgumentList` and `UseShellExecute`

Modern .NET lets you separate executable, argument list, working directory, environment, and streams in `ProcessStartInfo`.

### 9.1. Direct `ArgumentList` on Modern .NET

```csharp
using System;
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/git",
    WorkingDirectory = "/home/app",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
info.ArgumentList.Add("--version");

using var process = new Process { StartInfo = info };
if (!process.Start())
    throw new InvalidOperationException("Cannot start Git");

// Example only, for the very small output of --version.
string stdout = process.StandardOutput.ReadToEnd();
string stderr = process.StandardError.ReadToEnd();
process.WaitForExit();

if (process.ExitCode != 0)
    throw new InvalidOperationException(
        $"Git failed with exit {process.ExitCode}: {stderr}");

Console.WriteLine(stdout.Trim());
```

`ArgumentList` is available in modern .NET (.NET Core 2.1+ and .NET 5+), **not by default in Windows PowerShell 5.1/.NET Framework**. When targeting older runtimes, constructing an `Arguments` string requires proper quoting for the target; do not copy modern .NET code to .NET Framework and assume it works.

The example reads `stdout` then `stderr` **sequentially** only because `git --version` output is tiny. For children producing substantial data on both streams, sequential reads can **deadlock**; see Section 12 to handle them concurrently.

### 9.2. `UseShellExecute` Is Not a "Run in Bash/CMD" Switch

.NET's `UseShellExecute` chooses whether to launch via **OS shell/associations** or the direct process API, depending on platform/runtime. On Windows, ShellExecute can support **file associations**, verbs (such as `runas`), and Windows Shell features. That **does not mean** it always sends text to `cmd.exe /c`.

When you need to manage `RedirectStandardInput`, `RedirectStandardOutput`, or `RedirectStandardError`, set `UseShellExecute = false`. If you genuinely need a **real shell language**, specify the shell executable and args explicitly.

### 9.3. `Arguments` and `ArgumentList` Have Different Contracts

`Arguments` is **a single command-line string**; `ArgumentList` is values for the runtime to escape/join per API contract. In versions supporting `ArgumentList`, pick **one** mechanism and do not set both simultaneously; do not manually add quotes into each argument when using `ArgumentList`.

On Windows, a child with a handwritten `argv` parser may still parse differently than expected. If empty arguments, embedded quotes, backslashes, or Unicode matter, test with an `argv`-printing executable and compare against the original data.

### 9.4. `Verb = "runas"` and Stream Redirection

A process launched via the ShellExecute verb `runas` to request UAC elevation does not share the same semantics as a regular child controlled by the host via redirected pipes. This mechanism can also alter the working directory, environment, or behavior if UAC is declined. **Do not** use it as a workaround for every permission error; separate a privileged helper with well-defined permissions and a stable API.

## 10. Consider Not Calling an External Program: Use Native APIs When Appropriate

Before comparing direct invocation and shell invocation, sometimes the best choice is **not to spawn a child process at all**. Many tasks commonly done in shells can be performed by the host language with strongly typed APIs and clear errors:

| Goal | Common Shell Approach | Native API Alternative |
|---|---|---|
| Read file content | `cat file`, `type file` | File/stream APIs, `Path.read_text`, `Get-Content` |
| List directory | `ls`, `dir` | Filesystem directory enumeration |
| Count file size | `wc -c file` | File metadata length / stream reading |
| Rename file | `mv old new` | Filesystem rename/move API with no-overwrite policy |
| Check SHA-256 | `sha256sum` | Crypto hashing APIs |
| Parse JSON | `jq` | Runtime's JSON parser |
| Read environment variables | `printenv` | Environment APIs |
| List processes | `ps`, `tasklist` | OS/runtime process APIs, with policy |
| Convert text encoding | `iconv` | Encoding libraries with explicit charset |

**Benefits:** fewer shell/tool version dependencies, easy unit testing, fewer quoting/command-injection bugs, and structured exceptions/return values. **Limitations:** host APIs are still subject to path traversal, symlink/TOCTOU, data validation, memory usage, and permissions; a direct API is not an absolute security guarantee.

### 10.1. When Should You Still Use an External Tool?

Calling an external executable makes sense when:

- The tool provides **specialized capabilities** unavailable in the host language (compiler, Git, FFmpeg, administrative tools with a contract).
- Tool correctness/maintenance scope outweighs reimplementing the algorithm yourself.
- You need **process isolation**, crash/memory separation, or a different runtime.
- You can control the version, executable path, arguments, input, output, and exit status.

Do not write a complex tar/zip/git parser yourself just to "avoid spawning a process"; instead, pick a trusted tool and invoke it **directly** when possible.

### 10.2. When Does a Shell Truly Add Value?

A shell fits when the logic is inherently a **script orchestrating multiple tools and shell builtins**, for example:

- A reviewed build/deployment script using `trap`, pipelines, conditionals, and expansion.
- An interactive operator script using job control and a terminal.
- A legacy workflow dependent on `cmd.exe` batch syntax or a specific Bash feature.

For server applications accepting external requests, a shell should normally be treated as a **special controlled component**, not a shortcut to avoid learning process APIs.

## 11. Code vs. Data Boundary: Command Injection, Option Injection, Argument Injection

Every invocation from an application should clearly separate two kinds of input:

- **Allowed code/operation:** which executable runs, what the program is allowed to do, which options are fixed or allowlisted.
- **Data:** paths, search patterns, URLs, report names, field values, `stdin` content.

### 11.1. Command Injection When Using a Shell String

Suppose an application needs to inspect a user-named file:

```text
Normal name:
  monthly-report.txt

Name containing shell characters:
  budget & echo UNEXPECTED
```

If the application concatenates:

```text
cmd = "type " + filename
invoke_shell(cmd)
```

on CMD, `&` may be parsed as a command chaining operator. On POSIX shells, `;`, `&&`, `|`, `$(...)` can likewise alter command code. **Proper fix:** never pass the filename as part **of shell code**; use direct process args or file-reading APIs.

### 11.2. Direct Invocation Does Not Prevent Option Injection

Even when you call:

```text
program = "some-tool"
args = [user_input]
shell = false
```

`user_input` can still begin with `--config=`, `-o`, or an option that alters the executable's behavior. In that case, **the target program itself** is the option interpreter, not the shell.

Defenses per the tool's contract:

1. Use `--` to stop option parsing when supported by the tool.
2. Use a fixed named option with a **separately bound value** when allowed by the tool.
3. Use a file descriptor/`stdin` instead of turning a filename into an option if the protocol supports it.
4. Allowlist flags and operations; never let users pass arbitrary argument lists with dangerous capabilities.
5. Use an absolute path or `./` prefix when option-vs-filename interpretation depends on tool formatting (without assuming all platforms behave identically).

Do not treat the claim "using an argument array stops all injection" as true. It **removes one shell-parsing layer**, while the target program's permissions and option syntax still need management.

### 11.3. Argument Injection When a Wrapper Forwards Blindly

A wrapper may invoke an executable directly, yet accept an "additional arguments" string from the user and split it by spaces. For example:

```text
--extra="--output ../shared/report.txt --force"
```

Splitting a string on whitespace cannot reliably reconstruct quotes/empty args; moreover, flags like `--force` can widen the operation's scope. Replace it with a **typed input schema** (output name, format, threshold...) and have host code convert each validated field into **application-controlled** arguments.

### 11.4. Never Choose the Executable Path from Unchecked Input

```python
# Anti-pattern:
# executable = request.query["command"]
# subprocess.run([executable, "--version"], ...)
```

`shell=False` does nothing if the user can **choose the executable itself**. Define a **business operation → allowed executable** mapping on the server instead of turning an API into a "remote code execution service" simply because `argv` is passed properly.

## 12. Standard Streams and Deadlocks When Managing Child Processes

Every child process typically has three channels:

| Channel | Direction Relative to Child | Data |
|---|---|---|
| `stdin` (fd 0 / input handle) | Parent → child | Text, byte stream, requests |
| `stdout` (fd 1 / output handle) | Child → parent | Normal output |
| `stderr` (fd 2 / error handle) | Child → parent | Diagnostics, errors |

With direct process APIs, the application can choose **inherit**, **pipe**, **file**, or **ignore/null** independently per channel. No shell redirection `>`/`2>&1` is needed to write `stdout`/`stderr` to files.

### 12.1. Pipe Buffers Have Finite Capacity

A common deadlock:

1. Parent spawns child, redirecting both `stdout` **and `stderr`** to two pipes.
2. Parent calls only `ReadToEnd(stdout)` and waits for EOF.
3. Child writes enough data to `stderr` that the `stderr` pipe fills up and blocks.
4. Child cannot exit/close `stdout`; parent keeps waiting for `stdout` EOF.

Diagram:

```mermaid
flowchart LR
    P["Parent waiting for stdout EOF"] --> R["stdout pipe: not EOF yet"]
    C["Child waiting to write stderr"] --> S["stderr pipe: full"]
    R -. "waiting for child exit" .-> C
    S -. "parent not reading" .-> P
```

**Mitigation:** read `stdout` and `stderr` **concurrently**, redirect one or both streams to managed files, or use appropriate `communicate()`/`subprocess.run()` APIs. Calling `WaitForExit()` before draining can itself deadlock if the child blocks on a full pipe.

### 12.2. Python `communicate()` and `subprocess.run()`

```python
import subprocess

# subprocess.run manages sending stdin and collecting output channels.
result = subprocess.run(
    ["/usr/bin/git", "--version"],
    input=None,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

print(result.returncode)
print(len(result.stdout), len(result.stderr))
```

Advantage: `subprocess.run` uses an output collection mechanism that avoids flawed handwritten **sequential two-pipe reads**. However, `PIPE` still accumulates output in memory; if a child may emit unbounded logs, use bounded logging/streaming or a process runner with quotas.

### 12.3. .NET: Drain `stdout` and `stderr` Concurrently

```csharp
using System;
using System.Diagnostics;
using System.Threading.Tasks;

var start = new ProcessStartInfo
{
    FileName = "/usr/bin/git",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
start.ArgumentList.Add("--version");

using var child = new Process { StartInfo = start };
child.Start();

Task<string> stdoutTask = child.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = child.StandardError.ReadToEndAsync();

await child.WaitForExitAsync();
string stdout = await stdoutTask;
string stderr = await stderrTask;

if (child.ExitCode != 0)
    throw new InvalidOperationException(stderr);

Console.WriteLine(stdout.Trim());
```

This illustrates modern .NET; `WaitForExitAsync` is absent in older .NET Framework. It addresses **draining two pipes concurrently**, yet **lacks a timeout, size limit, or cancellation policy**. Do not use it as-is with untrusted processes that might print unbounded output.

### 12.4. Sending Content to `stdin` Requires Closing the Write End on Time

If a child reads until EOF, a parent that writes data and **does not close `stdin`** leaves the child waiting even though all data was sent. Python example:

```python
import subprocess

result = subprocess.run(
    ["/usr/bin/wc", "-l"],
    input=b"one\ntwo\n",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=True,
    timeout=5,
)
print(result.stdout)
```

Here `subprocess.run` handles sending input and closing the channel appropriately. The string `b"one\n..."` is a **Python byte literal with escaped newlines**, causing `wc -l` to receive two lines. For text data, `text=True`/`encoding` must match the child's encoding.

### 12.5. Do You Truly Need to Merge `stderr` into `stdout`?

If output is machine-readable JSON/CSV, **do not merge `stderr` into `stdout`** just for convenient display: a single error log line will break the protocol. Keep `stdout` for data and `stderr` for diagnostics; collect the exit code and classify separately. Merge only when the process contract **allows** mixed streams and you accept losing the error/data boundary.

## 13. No Shell Needed for Pipelines: Connecting Processes via API

A shell pipeline is handy because `producer | consumer` is concise. However, an application can spawn **two child processes**, connect the first child's `stdout` to the second child's `stdin`, and collect exit codes **from both**.

### 13.1. Direct Pipeline in Python

```python
import subprocess

# Linux/Unix, assuming grep and wc exist at these paths.
# grep's stdout is connected to wc's stdin.
producer = subprocess.Popen(
    ["/usr/bin/grep", "-F", "--", "READY", "/data/input.txt"],
    stdout=subprocess.PIPE,
    stderr=None,  # Inherit parent's stderr so we do not create an undrained pipe.
)

try:
    consumer = subprocess.Popen(
        ["/usr/bin/wc", "-l"],
        stdin=producer.stdout,
        stdout=subprocess.PIPE,
        stderr=None,
    )
except Exception:
    producer.kill()
    producer.wait()
    raise

# Parent must close its copy of the read end so producer receives
# broken pipe if consumer closes early.
assert producer.stdout is not None
producer.stdout.close()

try:
    consumer_output, _ = consumer.communicate(timeout=15)
    producer_code = producer.wait(timeout=15)
except subprocess.TimeoutExpired:
    consumer.kill()
    producer.kill()
    consumer.communicate()
    producer.wait()
    raise

if producer_code not in (0, 1):
    raise RuntimeError(f"grep failed with {producer_code}")
if consumer.returncode != 0:
    raise RuntimeError(f"wc failed with {consumer.returncode}")

print(consumer_output.decode("ascii").strip())
```

**Explanation:**

- There is no `shell=True` or shell script text; the host program wires the pipes.
- `producer.stdout.close()` closes the parent's copy of the pipe so the producer detects a closed reader if the consumer exits early.
- `producer_code` and `consumer.returncode` are **two independent statuses**, rather than just the final stage's status.
- The example uses `stderr=None` to inherit the application's `stderr` instead of buffering it in a memory pipe. In server environments, `stderr` should be routed to logs **with appropriate permissions and limits**, avoiding secret output.
- `communicate(timeout=15)` bounds the consumer; `wait(timeout=15)` bounds the producer. Cleanup on timeout is necessary.

This example **demonstrates the mechanism** and does not handle process groups, combined deadlines, output caps, rate limits, child descendants, or exceptions in every branch. For untrusted producers, use a runner that manages **process trees and resource limits** rather than copying this snippet as a sandbox.

### 13.2. Pipeline Contract Matters More Than the `|` Symbol

When deciding between a shell and direct APIs for a pipeline, define:

1. **Must the producer succeed?** For example, `grep` returns `1` on no match; is that a business state or an error?
2. **Does the consumer need all input or may it stop early?** Stopping early can give the producer a broken pipe.
3. **Do you need each exit code?** If so, direct APIs help; Bash has `PIPESTATUS`/`pipefail`, whereas CMD has no easy equivalent.
4. **What is the data format?** Newline-delimited text, JSON, binary bytes, or frames?
5. **Where should error lines go?** Never merge `stderr` into JSON `stdout` by default.
6. **How do cancellation/timeout work?** When the consumer dies, does the producer keep running?

A shell pipeline is great for **quick CLI expression**, but inside servers needing **structured error handling**, a direct process graph is usually easier to control.

### 13.3. When You Need to Write a Stream Pipeline Manually

In Node.js, you can `spawn()` two children, call `producer.stdout.pipe(consumer.stdin)`, await `close` on both, handle `error` and broken pipes, and enforce timeouts/cancellation. Node's stream `pipeline()` forwards errors/backpressure, yet **does not replace** collecting exit codes and killing children on failure.

In .NET, you can use `StandardOutput.BaseStream.CopyToAsync(child.StandardInput.BaseStream)` and await tasks + process exits. You must avoid deadlocks, flush, close `stdin` at EOF, bound data volume, and preserve failures from each process.

### 13.4. When a Shell Is Still Simpler

A **reviewed internal script**:

```bash
#!/usr/bin/env bash
set -o pipefail
grep -F -- "READY" "input.txt" | wc -l
```

can fit cron/jobs with trusted inputs and controlled logs. Yet `pipefail` has Bash-specific semantics: if `grep` **finds no match** and returns `1`, the whole pipeline can be marked failed even though `wc -l` outputs `0`. Define a policy rather than enabling an option and treating all nonzero statuses as system errors.

## 14. Process Lifecycle: Start, Wait, Timeout, Cancel, and Descendants

An API calling external programs must account for these process outcomes:

- **Fails to start:** missing executable/path, permission denied, invalid working directory.
- **Runs and returns nonzero:** target application reports a business/system error.
- **Signaled/killed:** not exit code 0 or a normal application error code.
- **Runs forever:** waiting on `stdin`, locks, network, console prompts, or deadlock.
- **Spawns grandchildren:** shells, compilers, build tools, or batch scripts may launch additional processes that outlive them.

### 14.1. Timeouts Must Be Paired with Cleanup

In Python:

```python
import subprocess

try:
    result = subprocess.run(
        ["/usr/bin/git", "--version"],
        timeout=10,
        capture_output=True,
        check=False,
    )
except subprocess.TimeoutExpired:
    # subprocess.run() handles timeout/kill/wait for the direct child.
    # It does not guarantee all descendants were also stopped.
    raise RuntimeError("The child timed out")
```

`subprocess.run()` handles timeout for the direct process per the API. But if the child spawns grandchildren (especially through a shell), those processes may survive after timeout, even holding pipe handles open so the parent waits for EOF. To cancel **the entire group**, use Unix process groups/sessions or Windows Job Objects with appropriate controls and privileges.

### 14.2. Killing One PID Does Not Always Stop the Entire Workflow

```text
parent-server
  └─ shell (process A)
       ├─ compiler (process B)
       └─ postprocessor (process C)
```

If you only kill process A, B/C may continue running. Some shells forward signals to jobs/children in certain situations, but you cannot assume every platform and API guarantees this.

A robust design should specify:

1. Which process group/job object owns the entire workflow?
2. **Graceful termination** signal first, then force kill after a deadline if needed?
3. Should we wait for child close and drain pipes?
4. Should we delete the temporary workspace belonging to **that specific workflow** after all processes stop?
5. How are partial side effects recorded/rolled back?

### 14.3. Interactive Children and Terminals

Many programs behave differently with a TTY: confirmation prompts, ANSI colors, progress bars, line buffering, or terminal resizing. A process spawned from a server with `stdin` as a pipe/EOF **has no interactive terminal**, even if the command works normally when a developer types it manually.

For automation, use **non-interactive flags provided by the tool**, configure `stdin` explicitly, set timeouts, and never open UAC/sudo password prompts without an operator. Allocate a PTY only when the task **genuinely requires** terminal emulation and you can manage interaction/resizing/cancellation.

### 14.4. Process Start Is Not Process Success

An API returning "process created" does not mean **the task succeeded**. `spawn()`/`Start()` may succeed while the process still returns `1` or gets signaled. Distinguish three states:

```text
START_FAILED (no child ran)
STARTED -> EXITED(code 0 / nonzero code)
STARTED -> SIGNALLED / CANCELED / TIMED_OUT
```

Logs and return structures should carry this classification along with bounded `stdout`/`stderr`, rather than a vague boolean `success`.

## 15. Working Directory, `PATH`, and Child Environment

A child process inherits or is assigned its runtime environment: working directory, environment variables, user identity, inherited file descriptors/handles, and platform settings. This is a major source of bugs where code works on a dev machine yet fails in CI/services.

### 15.1. `cwd` Should Be Controlled Configuration

```python
import subprocess

result = subprocess.run(
    ["/usr/bin/git", "status", "--porcelain"],
    cwd="/home/app/repository",
    capture_output=True,
    text=True,
    check=False,
    timeout=15,
)
```

If `cwd` is unset, the child usually inherits **the parent's current working directory**. Yet when launched from an IDE, systemd, Task Scheduler, Docker, or a web server, `cwd` may differ from the source directory. Never use relative paths expecting "always in the project directory".

Note: `cwd` is only a path at process creation; if `cwd` or entries inside it can be swapped by someone else, control ownership/ACLs and address TOCTOU per your threat model.

### 15.2. Do Not Copy the Entire Environment Unnecessarily

```python
import os
import subprocess

# POSIX example requiring minimal locale and PATH configuration.
# Explicitly list variables genuinely required by the target executable.
child_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C.UTF-8",
}

result = subprocess.run(
    ["/usr/bin/grep", "--version"],
    env=child_env,
    capture_output=True,
    timeout=10,
)
```

A minimal environment **can break** tools needing `HOME`, certificate paths, temp dirs, or OS-specific variables. Thus "minimal" means a **sufficient contract-based allowlist**, not mechanically wiping everything. On Windows, certain system variables may be needed for the target to operate; Unicode environments require proper APIs.

Do not let a privileged child inherit untrusted variables such as module search paths, plugin configs, proxies, or tokens it does not need.

### 15.3. `PATH` Resolution and Aliases/Functions Belong Only to Shells

In Bash, `type -a name` and `command -v name` can resolve builtins/functions/commands. In PowerShell, `Get-Command -All` can return Alias, Function, Cmdlet, Script, and Application. In direct APIs, **shell aliases/functions do not exist** unless you explicitly invoke the corresponding shell.

For example:

```text
Shell:
  alias ll='ls -l'
  ll

Direct:
  executable = "ll"      # Not an executable if it is only a shell alias.
```

Similarly, `cd` and `export` are shell builtins/syntax; applications should set `cwd`/`env` via the process API rather than spawning `sh -c 'cd ...; export ...; tool'` just to configure two properties the API already supports.

### 15.4. `HOME`, `USERPROFILE`, and Implicit Configuration

Even when the executable path is fixed, tools like Git, compilers, or package managers can read **user configuration** from `HOME`/`USERPROFILE`, working directory, or system config. If you want reproducible builds, define configs and isolation explicitly, and control plugins/hooks per tool policy.

A `git status` command can be affected by repository configs, hooks, and safe-directory checks depending on command/version. Never treat a "direct child" as a complete sandbox.

## 16. Encoding and Data: Byte Pipes vs. Object Pipelines

Direct process APIs normally communicate over **byte streams**. Encoding comes into play when the application **decodes `stdout`**, **encodes `stdin`**, or **passes arguments to the OS/runtime**. When a shell is involved, another layer handles locale, quoting, expansion, and sometimes encoding.

### 16.1. Not All `stdout` Is UTF-8

A native executable may output:

- UTF-8 text without BOM.
- Text in the current locale/code page.
- UTF-16 or another encoding.
- Binary bytes (images, zips, protocol frames).
- ANSI escape/control sequences for terminal display.

If you use `text=True, encoding="utf-8"` in Python, you **are asserting** `stdout` is UTF-8. If the tool emits bytes in another code page, decoding can fail or corrupt data. For binary output, **leave bytes untouched** and do not blindly call `.decode()`.

### 16.2. PowerShell Pipelines Differ from Native Byte Pipelines

PowerShell cmdlets normally pass **.NET objects** through the pipeline. When connecting a native program to a cmdlet or another native program, PowerShell applies text/byte conversion rules depending on version and command position. Thus:

```powershell
Get-ChildItem -LiteralPath 'C:\Data' |
    Select-Object Name, Length
```

is fundamentally different from CMD:

```bat
dir "C:\Data" | findstr /C:".txt"
```

PowerShell pipes between cmdlets transfer objects; CMD pipes send `stdout` text to the consumer's `stdin`. **Never** assume a `FileInfo` object turns into the exact filename line a native tool expects.

### 16.3. Avoid Passing Binary Data Through Shell Text Filters

If an application needs to pass image, archive, or protocol bytes to a tool, use direct `stdin`/`stdout` pipes or file APIs **in binary mode**. Never use `echo`, `for /f`, `findstr`, or default text `Get-Content` to reconstruct arbitrary byte streams.

In hashing/backup workflows, a single altered byte changes the checksum. Test binary round-trips and check whether the program alters newlines or BOMs.

### 16.4. Unicode in `argv` and Windows Paths

On Windows, process APIs have Unicode variants (such as `CreateProcessW`) and UTF-16 command-line text; some older programs use ANSI APIs or code-page conversions and can still misread Unicode filenames.

On Unix, arguments/paths are typically byte sequences excluding NUL. Host applications encode Unicode strings to bytes per their runtime/locale mechanism. Therefore, **paths containing Vietnamese characters** must be tested on the specific executable and OS, not merely checked for shell quoting.

## 17. Execution Privileges and Security Boundaries

Direct invocation avoids shell parsing, yet **does not drop process privileges**. A child usually runs with the parent's identity/capabilities/ACLs or the identity specified by the runner via OS APIs. If a web app has permission to overwrite database backups, an executable it invokes directly can still use that permission.

### 17.1. Choose a Separate Identity for Risky Tools

If an external program can:

- Extract untrusted archives.
- Parse complex media/documents.
- Build user-supplied source code.
- Connect to the network or write to storage.

consider running it inside a **sandbox/container/service identity** with appropriate filesystem/network/CPU/memory/time limits. `shell=False` does not mean the tool is sandboxed.

### 17.2. Never Invoke a Shell to Elevate Privileges

Anti-pattern:

```text
sudo sh -c "<constructed command from user input>"
powershell -Command "<constructed command>" with elevated token
cmd /c "<constructed command>" under a high-privilege scheduled task
```

This combines **high privilege** with a **command-language parser**. One quoting or `PATH` mistake can turn data into an out-of-scope operation. If administrative privilege is required for one step, provision a **helper with controlled executable/path/arguments** that validates at the privileged boundary.

### 17.3. Process Creation Is Not Authorization

A process API only creates a process and connects streams. It does not verify that a user is allowed to request `delete`, `publish`, or `restart service`. The backend must still:

1. Authenticate the caller's identity.
2. Check authorization for the operation/resource.
3. Validate and constrain arguments/paths.
4. Run the tool under least privilege.
5. Audit outcomes and handle partial failures.

A server endpoint `/run?cmd=...` does not become safe merely by switching from `exec()` to `spawn()` if the caller can still pick any executable.

## 18. Common Pitfalls When Changing Environments

### 18.1. `PATH` Dependence and Missing Executables

A dev may have Git at `/usr/bin/git`, while Windows uses a different path and a minimal container image lacks Git altogether. The fix is to **configure the executable path from trusted deployment settings**, verify the file/version at startup, and never let requests choose commands arbitrarily.

### 18.2. Missing or Wrong Shell Version

A minimal container might not have Bash. On Unix, `/bin/sh` is not guaranteed to be Bash; on Windows, CMD differs from PowerShell. Direct invocation reduces shell dependence, though you still must verify the executable and runtime libraries are present.

### 18.3. Shell Builtins Are Not Executables

`cd`, `export`, and `alias` are usually builtins or shell syntax. `spawn("cd", ...)` is not how to change a child's directory, and `sh -c 'cd /tmp'` does not change the parent's `cwd`. Use the process API's `cwd` and `env` properties.

### 18.4. Confusing Shell Quotes with Argument Lists

In direct APIs, `"/data/my file.txt"` should be a string containing the path **with no extra inner quotes**. Manually inserting `"` into a value that already occupies an argument slot causes the target to receive quotes as data. In shell scripts, quotes carry syntactic meaning and must match the parser.

### 18.5. Using `shlex.split()` as an Injection Defense

Python's `shlex.split()` tokenizes a string with shell-like rules; it does not validate which commands are allowed. If a user chooses both the executable and options, splitting the string into a list still lets them dictate behavior. Use an **operation → fixed executable → validated arguments** schema instead of parsing a user-supplied "command line".

### 18.6. Bounded Output Buffers

Node's `exec()`/`execFile()` have `maxBuffer`; Python `capture_output=True` consumes memory proportional to output size; reading two streams in the wrong order in .NET can deadlock. Use quotas/max bytes, streaming, or rotating log files—not just timeouts.

### 18.7. Programs Trying to Be Interactive Inside a Server

A CLI may prompt for confirmation, a password, open a pager, or wait for a TTY. In CI/headless runs, use non-interactive flags **supported by the tool**, configure `stdin`, and set timeouts. Never build a solution by automatically feeding an admin password through a shell.

### 18.8. Status Masked by Pipelines and Trailing Log Commands

```bash
important-tool | tee "build.log"
echo "done"
```

This is an anti-pattern if you need `important-tool`'s status. The shell can take the last pipeline stage's status (`tee`), and the trailing `echo` makes the script return `0`. Use `pipefail` in Bash when appropriate, or direct APIs to capture each process's code.

### 18.9. Successful Process Creation Does Not Mean Task Completion

`Start-Process`, Node `spawn()`, or .NET `Process.Start()` can create a child successfully while **the child still fails**. Wait for exit, read the exit code, handle signals and timeouts, and verify outputs/postconditions. For PowerShell `Start-Process` when exit codes are needed, see `-Wait -PassThru`.

### 18.10. Too Many Parser Layers on Windows

Python app → `cmd.exe` → PowerShell → native `.exe` involves multiple passes parsing `"`, `^`, `%VAR%`, `$var`, and backslashes. Each layer has its own semantics; the more layers, the harder it is to keep input as data. Reduce to a **direct executable** or **invoke a reviewed script file with args** when needed.

## 19. Practical Design: A Service Counting Matching Lines in Uploaded Files

A backend receives a structured request:

```json
{
  "operation": "count_matching_lines",
  "input_id": "upload-4b2f",
  "pattern": "READY"
}
```

The server has read access to uploaded files belonging to the caller, yet **never lets the caller supply arbitrary server paths**. Valid choices may be (1) no process spawn, (2) direct spawn of a known tool, or (3) a reviewed script workflow if a shell is genuinely required.

### 19.1. Anti-Pattern: Building a Shell Command from the Request

```python
# DO NOT USE with HTTP request input:
# command = f"cat {request['path']} | grep {request['pattern']} | wc -l"
# subprocess.run(command, shell=True, ...)
```

Wrong on multiple levels: data becomes command text, unvalidated path traversal and quoting, three processes just to count lines, producer status can be masked, and timeout/process-tree policies are hard to enforce.

### 19.2. Skip External Programs When the Host Language Can Do It

```python
from pathlib import Path

# get_authorized_upload_path is a trusted API:
# authenticates caller, maps ID to an authorized storage path.
path: Path = get_authorized_upload_path(request["input_id"])
pattern: bytes = request["pattern"].encode("utf-8")

count = 0
with path.open("rb") as stream:
    for line in stream:
        if pattern in line:
            count += 1
            if count > 1_000_000:
                raise ValueError("Too many matching lines")
```

**Benefits:** no shell parser, no child process, easy to test, controlled file handle and line-counting semantics. Still, this illustrative code does not yet handle file size/time limits, path races, input validation, Unicode/case matching, or storage authorization. Capping match count does not cap total bytes read.

### 19.3. If a Native Tool Is Needed, Call It Directly

```python
import subprocess

path = get_authorized_upload_path(request["input_id"])
pattern = validate_literal_pattern(request["pattern"])

result = subprocess.run(
    ["/usr/bin/grep", "-F", "-c", "--", pattern, str(path)],
    capture_output=True,
    check=False,
    text=True,
    encoding="utf-8",
    timeout=20,
)

if result.returncode == 0:
    count = int(result.stdout.strip())
elif result.returncode == 1:
    count = 0
else:
    raise RuntimeError(f"grep exited {result.returncode}")
```

Explanation: the server selects the executable; the input path comes from an **authorized upload ID**; the pattern is validated; `-F` selects literal matching, `-c` counts lines, and `--` stops option parsing per GNU grep. The child cannot interpret `|`/`&&` from the pattern as shell commands. You still must verify the **executable path**, runtime privileges, size limits, and sandbox policy.

### 19.4. Multi-Step Workflows Belong in Reviewed Code/Scripts

If business logic needs extract → validate → compile → publish, you can use a **version-controlled, write-protected** Bash/PowerShell script, then invoke the script via **file path and argument list** instead of assembling a `-c` string from requests. Inside the script, still validate inputs, restrict permissions, capture per-step exit codes, and handle partial failures.

**Choose a shell because you need an orchestration language**, not because a one-line pipeline looks shorter than writing process API calls.

## 20. Test Matrix Before Putting Process Invocation into CI/CD

A child invocation should be tested across **`argv` syntax**, **I/O data**, **lifecycle**, and **permission boundaries**:

| Scenario | Data or Environment | What to Verify |
|---|---|---|
| Single regular argument | `alpha` | Child receives exactly one argument |
| Path with spaces | `my report.txt` | Not split into two |
| Empty argument | `""` | Passed and preserved accurately |
| Embedded quote | `a"b` | Native `argv` matches target runtime |
| Unicode string | `Tiếng Việt` | No encoding/transcoding corruption |
| Shell operators | `a&b`, `x;y` | Direct call does not turn into other commands |
| Leading `-` in data | `-report.txt` | Program does not treat it as an unintended option |
| Globs | `*.log` | Direct call does not expand unless tool handles it |
| Missing executable | Wrong path | Spawn/ENOENT error distinguished from nonzero exit |
| Permission denied | No execute permission | Spawn failure classified properly |
| Child returns 0 | Tool succeeds | Accurate success and valid data |
| Child returns 1 / business code | Tool like `grep` finds no match | Distinguish "no data" from error |
| Child signaled | Process terminated | Not confused with exit code 0 |
| No `stdin` | CLI expects input | Does not hang forever; finite timeout |
| Huge `stdout` | Many MB/GB | Stream/cap without exhausting memory |
| Huge `stderr` | Child prints diagnostics | No deadlock from undrained pipe |
| Consumer closes early | Pipe closed | Handle broken pipe and child cleanup |
| Timeout | Child sleeps too long | Terminate/wait, no zombie/stray descendants |
| Different CWD | Task Scheduler/systemd | Paths and configs do not rely on dev `cwd` |
| Altered `PATH` | Same-named executable | Only trusted tools run per deployment policy |
| Missing environment | `HOME`/`PATH`/`TMPDIR`/... | Fail clearly or supply sufficient allowlist |
| Windows CMD batch | `.cmd` target | Test CMD parsing layer specifically |
| Different shell versions | `/bin/sh` vs. Bash | No bashisms in the wrong interpreter |
| Binary output | Non-UTF-8 bytes | Avoid text decoding |
| User selects operation | Input outside allowlist | Rejected before creating a process |

### 20.1. `argv` Verification Fixture

To prove argument boundaries, **do not merely print the array in the parent**. You need an **actual target executable** printing the arguments after the target runtime has parsed them. Example output format:

```text
argc=5
arg[0]=""
arg[1]="two words"
arg[2]="a\"b"
arg[3]="Tiếng Việt"
arg[4]="-leading-dash"
```

This is an **illustrative result format**, not tested output. The fixture should output escaped JSON or hex/byte lengths to distinguish spaces, tabs, quotes, and empty strings. Compare Windows PowerShell 5.1, PowerShell 7.3+, native `.exe`, and batch targets if the app supports multiple environments.

### 20.2. Unit Tests Do Not Replace Integration Tests

**Unit tests** verify config, operation allowlists, argument schemas, timeouts, selected executable, error mapping, and logging policy, and may mock the process runner. **Integration tests** use real executables to verify argument parsing, encoding, `stdout`/`stderr`, nonzero codes, signals, and cancellation on the target OS.

You do not need destructive commands to test error branches: a fixture exiting `7` or printing `1 MB` of data suffices to verify status/stream policies. Permission tests should run in a sandbox with pre-provisioned identities and ACLs, without altering real machine permissions.

### 20.3. Expectations May Depend on Platform

Test example:

```text
IF target is a native executable with a compatible argv parser:
    expect the intended argument boundaries.
ELSE IF target is a batch script:
    expect additional CMD parsing; verify escaping separately.

IN ALL CASES:
    arbitrary user input must not select a new executable/operation;
    stdout/stderr and exit status must be recorded independently.
```

In particular, "an invocation works on Linux" does not prove it works on Windows, because Windows APIs take a command-line string and target runtimes split args using their own rules.

### 20.4. Creating a Unified Contract for the Process Runner

In larger systems, consolidate external invocations behind a **process-runner layer** with structured data:

```text
ProcessRequest:
  executable_id: "grep-v1"     # allowlist key, not raw arbitrary path
  args: ["-F", "--", "READY", "input.txt"]
  cwd: "/managed/workdir"
  env_profile: "minimal-utf8"
  stdin_policy: "closed"
  stdout_policy: "bounded-memory" or "stream"
  stderr_policy: "bounded-log"
  timeout_ms: 20000
  identity_profile: "unprivileged-worker"

ProcessResult:
  start_status: STARTED / START_FAILED
  termination: EXITED / SIGNALLED / TIMED_OUT / CANCELED
  exit_code: nullable integer
  stdout: bounded bytes or artifact handle
  stderr: bounded bytes or log handle
  truncated: boolean
```

This is an **illustrative architectural schema**, not configuration for an off-the-shelf library. The benefit is that every task enforces the same security, logging, resource quotas, and lifecycle policies, instead of each developer concatenating custom command strings.

## 21. Practice Exercises with Answers

### Exercise A — Choosing Direct vs. Shell for a Tool

**Scenario:** A backend needs to invoke `ffmpeg` with an input path containing spaces, a fixed output path, and predefined options. Is a shell needed?

**Answer:** Usually **no**. Choose a verified FFmpeg executable and pass an argument list through the process API; specify `cwd`, environment, timeout, and stdio separately. A shell adds no value if pipes, globs, or builtins are not needed. Sandboxing is required because FFmpeg parses untrusted media; direct invocation does not replace sandboxing.

### Exercise B — Does `subprocess.run(["echo", "hello"])` Always Use a Shell?

**Answer:** No. `subprocess.run([...])` defaults to `shell=False`. On some Unix systems, `echo` also exists as an external executable; however, on Windows `echo` is a **CMD builtin**, so direct `echo` may fail to find an executable. To print text from an app, use the host's `print()`.

### Exercise C — Shell Operator in a Direct Argument

```python
subprocess.run(["/usr/bin/printf", "%s", "a | b"], check=True)
```

**Question:** Does `|` create a pipeline?

**Answer:** No. `"a | b"` is **one argument** to `printf`, not shell syntax. If a target executable interprets the string specially, that is the target's logic, not a shell pipeline.

### Exercise D — Why Is `shell=True` Unnecessary for Paths with Spaces?

**Answer:** List args already preserve boundaries. `["--input", "my report.txt"]` creates two arguments and keeps the space in the second element. Routing through a shell only adds parsing/escaping and injection risk.

### Exercise E — When Does a Shell Truly Make Sense?

**Scenario:** An internal script uses Bash loops, `trap` for cleanup, globs, and several reviewed conditionals. How should the backend invoke it?

**Answer:** Keep it as a **protected script file**, invoke a controlled interpreter with the **script path and separate arguments**, and do not concatenate input into `bash -c "..."`. Inside the script, continue quoting properly and checking exit codes.

### Exercise F — `execFile()` vs. `exec()` in Node?

**Scenario:** You just need to run `git --version` and read small output.

**Answer:** `execFile(file, ["--version"], ...)` fits when the target is a native executable and output is bounded. `exec("git --version", ...)` invokes a shell unnecessarily. For very large or streaming output, `spawn` is better.

### Exercise G — Does an Argument Array Block All Injections?

**Answer:** No. It reduces **shell command injection**, yet option injection when user input starts with `-`, arbitrary executable selection, path traversal, and authorization flaws remain. The host must allowlist operations/tools/options and validate paths/arguments.

### Exercise H — Calling `cd` via Process API to Change `cwd`

**Question:** Why is direct `spawn("cd", ["/work"])` inappropriate?

**Answer:** `cd` is usually a shell builtin rather than a standalone executable; even if a child changed its `cwd`, it would not change the parent's `cwd`. Use the `cwd="/work"` option on the invocation itself.

### Exercise I — `grep` Found Nothing

**Scenario:** `grep` returns exit code `1`. Should you automatically retry with a shell or as root?

**Answer:** No. Per `grep`'s contract, `1` normally means **no matching lines**, distinct from process-start failure or file-read errors. The application must classify codes per tool. Elevating privileges will not turn a business result into success and can cause unintended side effects.

### Exercise J — Why Should the Parent Not Wait for the Child Before Reading Pipes?

**Answer:** If the child outputs enough bytes to `stdout`/`stderr` to fill a pipe, the child may block waiting for the parent to read while the parent waits for the child to exit. Use `communicate()` or drain streams concurrently, with output limits and timeouts.

### Exercise K — Child Started Then Returned `13`

**Question:** May a process runner report success merely because `Start()` returned true?

**Answer:** No. Start success only confirms the process **was created**, not that the work succeeded. Wait for exit and classify exit code `13` as failure per contract, inspecting `stderr`/output as needed.

### Exercise L — Can `PIPESTATUS` Be Used in CMD?

**Answer:** No. `PIPESTATUS` is Bash-specific; standard CMD provides no equivalent builtin for each stage and has no `set -o pipefail`. If you need producer/consumer statuses on Windows, use process APIs or split steps and check them individually.

### Exercise M — Empty Arguments on Windows

**Scenario:** Parent has `["--tag", "", "--name", "x"]`. Does the list length prove a native executable receives the empty arg?

**Answer:** Not by itself. Windows uses a command-line string at the OS API and the target runtime has its own parser; PowerShell versions/batch files add further behavior. Use an **`argv`-printing fixture** in the real environment and compare the count and every argument after target parsing.

### Exercise N — Is `Start-Process -ArgumentList` the Same as .NET `ArgumentList`?

**Answer:** They cannot be treated as equivalent in all cases. `Start-Process -ArgumentList` joins command lines in its own way; `ProcessStartInfo.ArgumentList` in modern .NET provides a list API for runtime escaping. Embedded quotes/empty strings must be tested per specific API and target.

### Exercise O — Why Does `UseShellExecute=true` Not Mean `cmd /c`?

**Answer:** In .NET, ShellExecute involves **Windows Shell/associations/verbs**, not necessarily launching a command interpreter. If you truly need CMD syntax, specify CMD explicitly by design; if you need stream redirection, normally use `UseShellExecute=false`.

### Exercise P — Is Native `stdout` Bytes or a JSON Object?

**Question:** Why is `stdout` from an `.exe` called via direct API not a PowerShell/.NET object by default?

**Answer:** Standard pipes carry **bytes**; the host may decode text or parse JSON, but must perform that step explicitly. PowerShell cmdlets pass objects inside PowerShell's pipeline; not every native executable emits schema-typed objects.

### Exercise Q — Does Timeout Stop the Whole Process Tree?

**Answer:** Not guaranteed. The API may kill the direct process, yet shells/compilers/build tools leave descendants running. You need process groups/sessions, Windows Job Objects, or an appropriate runner, with cleanup and child waiting according to OS and privileges.

### Exercise R — Should You Use `shlex.split(user_command)` to Avoid `shell=True`?

**Answer:** Not if the user can choose **arbitrary commands/flags**. Splitting into a list does not stop a user from controlling the executable or dangerous options. Design the input API around allowlisted operations/fields and build args from validated data.

### Exercise S — Input File with Unicode Name and Spaces

**Scenario:** An application invokes a tool with `C:\Tài liệu\Báo cáo năm.txt`. Should you send a command string through CMD for easier quoting?

**Answer:** Usually no. Choose a direct API supporting Unicode, pass the path as **one argument**, and test that the target executable receives the right name/encoding. CMD adds parser/code-page layers that can complicate errors.

### Exercise T — Designing a Safe Process Runner

**Requirement:** List at least six conditions when a backend is permitted to invoke an external executable.

**Answer:** (1) Operation is authorized; (2) executable is chosen from a trusted allowlist/deployment; (3) arguments are typed/validated and never turned into a command string; (4) working directory and environment are controlled; (5) `stdin`/`stdout`/`stderr` have bounds and explicit encoding; (6) timeout/cancellation/process-tree cleanup; (7) least-privilege identity; (8) exit status/postconditions checked and logs selectively redacted. A shell is added only when the workflow truly needs reviewed shell syntax.

## 22. Checklist When Reviewing Code That Calls External Programs

Before merging a PR containing `subprocess`, `child_process`, `Process.Start`, `Start-Process`, or `cmd /c`, check:

- [ ] **Is spawning a child necessary?** If host APIs can read files, parse JSON, or hash data, prefer them when suitable.
- [ ] **Is shell syntax genuinely needed?** If pipes/globs/conditionals/builtins are unnecessary, use direct invocation.
- [ ] **Is the executable known in advance and trusted?** Never let users supply arbitrary command names/paths.
- [ ] **Are arguments separately structured?** Do not build a string and split on spaces.
- [ ] **Is option injection handled?** Data starting with `-` cannot be treated as arbitrary flags by the target.
- [ ] **Are paths valid and authorized?** Not just quoted—check scope, symlinks, path traversal, and permissions.
- [ ] **Is the specific shell explicit when needed?** `/bin/sh`, Bash, CMD, and PowerShell do not have fully equivalent syntax.
- [ ] **Are Windows `.cmd`/`.bat` files tested separately?** Do not assume `shell=False` eliminates CMD parsing.
- [ ] **Is CWD defined?** Do not rely on the IDE/CI process's current directory.
- [ ] **Does the environment follow policy?** Do not blindly inherit all caller tokens, `PATH`, and dynamic-loader/module settings.
- [ ] **Is `stdin` managed?** The child will not wait indefinitely on prompts or EOF.
- [ ] **Are `stdout`/`stderr` separated?** Machine-readable data is not mixed with logs.
- [ ] **Are streams drained/bounded?** No deadlocks or out-of-memory errors on large output.
- [ ] **Is encoding explicit?** Never call `.decode("utf-8")` on binary output or non-UTF-8 text.
- [ ] **Is there a deadline/timeout?** Children cannot hang forever.
- [ ] **Is there a descendant cancellation policy?** Do not kill only the shell while leaving compilers/children running.
- [ ] **Are exit codes classified per tool?** `grep` no-match differs from spawn failure.
- [ ] **Is the workflow free of unnecessary privilege elevation?** Children run under least-privilege identities.
- [ ] **Are secrets and sensitive commands kept out of logs?** Sanitized/truncated/audited with proper access controls.
- [ ] **Tested on the target OS/runtime?** Linux/macOS/Windows, required Python/Node/.NET/PowerShell versions.

### 22.1. Four Rules to Remember

1. **Data is not code.** Put filenames/patterns/URLs into arguments or `stdin`, never assemble them into shell script text.
2. **A shell is an orchestration language, not a mandatory API for running executables.** Use it when shell features are required and the corresponding script can be reviewed/tested.
3. **A direct API gives clearer boundaries, not a sandbox.** You must still manage the executable, options, paths, permissions, environment, and tool behavior.
4. **Processes must be managed across their full lifecycle.** Start, I/O, timeout, cleanup, exit status, and partial output all belong in the contract.

**Conclusion:** When an application already knows it needs to run **a specific program with specific parameters**, prefer invoking it directly via the host's process API. When the task needs a **shell language**, place the logic in a controlled shell script or use shell invocation with strict code/data boundaries. Choosing the right approach reduces command injection, stabilizes cross-platform behavior, and improves error diagnosability, aligning with mastering **shells and command-line environments** in `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`.

### Technical References

- [Python — subprocess: Subprocess management](https://docs.python.org/3/library/subprocess.html) — `run`, `Popen`, `shell=True`, `communicate`, timeouts, and batch-file notes.
- [Python — shlex](https://docs.python.org/3/library/shlex.html) — shell-like string parsing and portability/injection limitations.
- [Node.js — child_process](https://nodejs.org/api/child_process.html) — `spawn`, `execFile`, `exec`, stdio, and events.
- [.NET — ProcessStartInfo](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo) — executable, args, working directory, environment, and stream redirection.
- [.NET — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist) — list arguments in modern .NET APIs.
- [.NET — ProcessStartInfo.UseShellExecute](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.useshellexecute) — distinguishing Windows ShellExecute from direct process start.
- [Microsoft — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw) — process creation on Windows.
- [Microsoft — CommandLineToArgvW](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-commandlinetoargvw) — one of the ways to split a Windows command line.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — how PowerShell parses native arguments.
- [Microsoft Learn — about_Splatting](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_splatting) — passing argument arrays and hashtables.
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators) — call operator `&` and other operators.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — creating processes from PowerShell.
- [GNU Bash Manual — Shell Commands and Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html) — Bash pipes and exit status.
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — POSIX shell syntax, expansion, and redirection.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD parsing and `/c`.
