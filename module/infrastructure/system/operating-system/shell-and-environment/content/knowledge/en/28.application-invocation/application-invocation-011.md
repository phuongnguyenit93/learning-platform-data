# Avoiding Concatenation of Untrusted Data into Command Strings

> **Chapter:** Application Invocation
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation.

An application needs to generate a report from a user-selected file. The developer writes `command = "report-tool --input " + fileName` and passes that string to a shell for execution. With `report.csv`, the program works as expected. Yet if the filename contains spaces, quotes, `&`, `;`, `|`, newlines, or variable-expansion characters, **the data string can be interpreted by the shell as syntax**. The outcome might merely be broken argument splitting; in worse scenarios, unintended actions execute under the application's privileges.

The danger does not lie in a filename having unusual characters. Arbitrary text, including operator characters, is completely valid in text or object names. Risk arises at the **trust boundary**: the application takes data from an HTTP request, form, filename, system message, database, environment variable, or another program's output, puts it into **command code text**, and asks Bash, CMD, or PowerShell to interpret it.

This lesson centers on the design principle of **keeping code and data separate**. When invoking an external program, prefer APIs taking **separate executable and individual arguments**, specifying `cwd`/`env` independently, and checking exit status. When you only need filesystem, HTTP, or text operations, prefer dedicated APIs instead of spawning a shell. If a legacy system truly requires a shell or batch file, identify the exact parser, data sources, and protocol constraints, and verify through testing. No single quote-wrapping function makes dynamic command strings safe across every shell.

**Safety scope:** Examples intentionally use harmless strings/commands such as `printf`, `echo`, `argv` observers, or in-memory text handling. You never need destructive payloads (deleting files, downloading code, altering permissions, editing the Registry, or running as administrator) to understand the mechanics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify untrusted data and trust boundaries when an application calls the operating system.
2. Explain the difference between a **command string** and an **executable + argument vector**.
3. Describe how shells parse quotes, expansions, pipelines, redirection, and command separators.
4. Distinguish **shell command injection** from ordinary argument-splitting bugs.
5. Recognize dangerous data even when it does not come straight from a user form.
6. Understand why concatenating `"tool " + input` with `shell=True` is a risky design.
7. Pass `argv` via Python `subprocess.run([...], shell=False)` when invoking native executables.
8. Understand the `.bat`/`.cmd` exception on Windows and the CMD parser.
9. Use Node.js `spawn`/`execFile` instead of `exec` when a shell is unneeded.
10. Use Go `exec.Command`, Java `ProcessBuilder`, and .NET `ProcessStartInfo.ArgumentList`.
11. Invoke native executables in PowerShell via `& $exe @args` where appropriate.
12. Understand that `argv` arrays still face OS, runtime, and target-program parser limits.
13. Distinguish **command injection** from **argument/option injection**.
14. Use `--`, value-taking options, or data APIs when supported by the program.
15. Know why quoting/escaping is meaningful only when the exact parser and number of parse passes are known.
16. Understand differences among Bash `-c`, PowerShell `-Command`, CMD `/c`, and batch files.
17. Control executable paths, `PATH`, `cwd`, and `env`.
18. Never blindly trust `filename`, environment variables, or another process's output merely because the OS supplied them.
19. Use filesystem APIs, data files, or `stdin` when appropriate.
20. Avoid abusing allowlists/regexes to turn arbitrary data into shell source code.
21. Capture `stdout`/`stderr`, exit codes, and spawn errors without ignoring failure states.
22. Design harmless tests for spaces, quotes, Unicode, and metacharacters.
23. Make explicit choices when legacy `.cmd`/`.bat` wrappers or shells are unavoidable.
24. Write a security checklist covering the execution path from application to target program.

## 2. Definition: Command Text Is Source Code for a Shell

Consider two seemingly similar interfaces:

```text
A. run_shell("report-tool --input " + file_name)

B. run_process(
       executable = "/opt/tools/report-tool",
       arguments  = ["--input", file_name]
   )
```

In **A**, the application builds a **string containing command syntax**. The shell receives the string and interprets whitespace, quotes, operators, variable expansions, and other constructs before creating the target program.

In **B**, the application specifies the executable and two bounded arguments: `--input` and `file_name`. **No shell is asked to parse dynamic command text.** The OS/runtime still passes arguments to the target program, and the target still interprets options per its contract, yet an unnecessary shell parser layer is removed.

General rule: **If you do not need shell features, do not ask a shell to run a command string.**

## 3. Where Does Untrusted Data Come From?

Not only from a web form's `name` field. Input sources outside the calling code's direct control include:

| Source | Example | Why Caution Is Required |
| --- | --- | --- |
| HTTP request | `filename`, `projectId`, query parameters | Clients can send strings outside UI expectations. |
| File/directory names | `Annual report & notes.csv` | Spaces and metacharacters can be valid filename characters. |
| Database records | Project name, ticket key, branch name | Already-stored content is not automatically trusted. |
| Git metadata | Branch name, tag, commit message | Anyone permitted to create branches/messages controls the text. |
| Environment | `PATH`, `HOME`, `APP_INPUT` | Parent processes/runners may configure unexpected values. |
| External APIs | Resource names, download paths | Data from other services still crosses a trust boundary. |
| Other command outputs | File lists, container names, log lines | Forwarded output remains data. |
| CI variables | PR title, branch, artifact name | May be controlled by external contributors. |
| User configuration | Workspace name, profile name, plugin path | User config does not equal trusted code. |
| Secret managers | Tokens and credentials | Never turn secrets into command syntax or logs. |

**Taint does not disappear** just because data passed through a database, JSON parser, or local variable. To use it safely, choose the right **data channel** for the target operation.

## 4. Trust Boundary Diagram

```mermaid
flowchart TD
    U["External input\nHTTP, file, DB, CI"] --> V["Application validates data contract"]
    V --> D{"What does the app actually need?"}
    D -->|"File I/O, HTTP, text"| API["Dedicated API\npathlib, fs, HTTP client"]
    D -->|"Run native executable"| ARGV["Trusted executable\n+ separate argv + cwd/env"]
    D -->|"Must use shell grammar"| SHELL["Static command template\n+ separate data protocol"]
    ARGV --> TARGET["Target process\nstill check options"]
    SHELL --> PARSER["Shell parses command text\nrisk if input concatenated"]
    PARSER --> TARGET
    API --> RESULT["API result"]
    TARGET --> RESULT
```

The preferred paths are **dedicated APIs** or **direct executable + arguments**. Using a shell is an intentional choice, not the default way to invoke every tool.

## 5. A Harmless Example Showing Code vs. Data

In Bash or a POSIX shell, observe:

```sh
printf '%s\n' 'ALPHA; BETA'
```

The `;` sits inside a **quoted argument**, so output is one line:

```text
ALPHA; BETA
```

If the command text is:

```sh
printf '%s\n' ALPHA; printf '%s\n' BETA
```

the shell interprets `;` as a **command separator between two commands**. Output has two lines.

Understanding this requires nothing dangerous: the exact same `;` character acts as **data** or **code** depending on position and parser.

## 6. Common Mistake: Concatenating Data into a Command String

Code pattern to avoid:

```python
# Illustrates a BAD PATTERN; do not run with arbitrary data.
command = "report-tool --input " + file_name
# subprocess.run(command, shell=True)
```

The problem is not merely spaces in paths. A user-controlled string can include characters/contexts the shell interprets as:

- Command separators.
- Pipelines or redirection.
- Command substitution.
- Variable expansion.
- Quotes altering token boundaries.
- Glob patterns or newlines.
- Syntax specific to the active shell.

**Never wrap `"..."` around an input inside a command string and call it safe.** Quotes are part of the shell language itself; if data can affect those quotes, risk remains.

## 7. Which Shell Receives the Command String?

Different runtimes invoke different shells:

| Environment | Example Shell Invocation | Parser |
| --- | --- | --- |
| Linux/Unix | `sh -c '...'` | Invoked POSIX shell. |
| Bash | `bash -c '...'` | Bash. |
| Windows CMD | `cmd.exe /d /c "..."` | CMD with `%`, `^`, `&`, `|`, and quote rules. |
| PowerShell | `pwsh -Command '...'` | PowerShell parser. |
| Python `shell=True` | Depends on OS and API. | Usually CMD on Windows; `/bin/sh` on POSIX. |
| Node.js `exec()` | Runtime/platform default shell. | Depends on Windows/POSIX and `shell` option. |
| CI | Declared or runner-selected shell. | Not necessarily the shell you use locally. |

No single escaping rule works for **Bash, CMD, and PowerShell**. Never guess the parser from file extensions or the parent application's language.

## 8. Significant Characters in POSIX Shells

Inside **command text**, these characters/constructs carry language meaning:

| Syntax | Basic Meaning |
| --- | --- |
| `;`, newline | Separates commands. |
| `&&`, `||` | Conditional execution of next command. |
| `|` | Pipeline. |
| `<`, `>`, `>>`, `2>` | I/O redirection. |
| `$VAR`, `${VAR}` | Variable expansion. |
| `$(command)` | Command substitution. |
| `*`, `?`, `[pattern]` | Filename globbing in applicable contexts. |
| `\`, `'...'`, `"..."` | Escaping and quoting. |
| `&` | Asynchronous/background execution per context. |

Single quotes prevent many expansions in POSIX shells **when you write static shell source**. However, when splicing an arbitrary value into shell source code, you must handle any single quotes inside that value as well.

**Limitation:** Non-POSIX shells add their own features and semantics. Never use Bash behavior to predict how CMD handles the same string.

## 9. CMD Has Different Rules from Bash

In CMD, characters requiring attention include:

```text
&  &&  ||  |  <  >  ^  "  (  )  %NAME%  !NAME!
```

Harmless example in **CMD**:

```cmd
echo ALPHA & echo BETA
```

CMD runs two `echo` commands.

Data containing `%PATH%` can trigger CMD **variable expansion**. When delayed expansion is enabled, `!NAME!` is also evaluated. Carets `^` can be consumed across nested `cmd /c`, `call`, or parenthesized blocks.

### Do Not Assume Quotes Are Enough

A path with spaces may need quotes, yet arbitrary data passing through CMD can still hit `%`, `!`, embedded quotes, and multiple parsing passes. **Wrapping a string in quotes does not turn CMD into a safe arbitrary-`argv` channel.**

## 10. PowerShell Also Has Its Own Parser

PowerShell supports:

- `$variable` and `$(...)`.
- `;`, `|`, and PowerShell operators.
- Single/double quotes with differing interpolation rules.
- Call operator `&`.
- Script blocks and expression syntax.
- Command invocation and native argument passing.

For example:

```powershell
$value = 'ALPHA & BETA'
Write-Output $value
```

keeps `$value` as data inside a PowerShell variable.

Yet:

```powershell
Invoke-Expression $value
```

asks PowerShell to **evaluate text as command code**. This is never the right API for printing a string or calling a native executable whose path sits in a variable.

**Never use `Invoke-Expression` to "fix spaces in paths".** Invoke executables via `& $exe @args` once target and arguments are properly separated.

## 11. Untrusted Data Need Not Have Weird Characters

A purely alphanumeric value can still violate business safety.

Example:

```text
userRequestedExecutable = "format"
```

If code lets a user choose **which program runs** directly, stripping `&`, `|`, or quotes fixes nothing: the wrong command was already selected.

Likewise, a syntactically plain path can point to another user's file or escape the permitted workspace.

### Two Separate Decisions

1. **Which executables are allowed to run?** Decided by application policy/allowlist.
2. **Which data may be passed to that executable?** Decided by business contract and tool API.

Never pass user input directly as `FileName`/`executable` in a privileged service merely because it passed a character regex.

## 12. Prefer Purpose-Built APIs Before CLIs

If your goal is listing files, reading JSON, copying files, or making HTTP calls, dedicated APIs normally exist:

| Need | Preferred API | Avoid Using Just for Convenience |
| --- | --- | --- |
| List directory | Python `pathlib`, Node `fs`, .NET `Directory`. | `shell -c "ls <path>"`. |
| Read file | File I/O API with path validation. | `cat` via dynamic command string. |
| Parse JSON | Language JSON parser. | `echo <json> \| ...` across shells. |
| Call HTTP | HTTP client library. | Uncontrolled `curl <url>` string concatenation. |
| Copy file | File copy API with permissions/overwrite policy. | Concatenating `cp`/`copy` with user paths. |
| Process text | String/regex library. | Calling `grep`/`findstr` via shell strings unnecessarily. |
| Manage app data | Target system's native API. | Assembling privileged CLI commands. |

CLIs remain valid when they are the official interface to call. Yet when dedicated APIs exist, they eliminate shell parsers and reduce `PATH`, encoding, locale, and text-parsing dependencies.

## 13. Executable and `argv` Are Two Separate Inputs

A good process creation API has the structure:

```text
executable = "/usr/bin/tool"
argv       = ["--input", userPath, "--format", "json"]
cwd        = "/srv/jobs/current"
env        = { ... }
```

Here `userPath` is **one argument**. If it is:

```text
C:\Reports\Annual plan & notes.csv
```

the app neither splits it on spaces nor treats `&` as a command separator.

### Yet Not All Risks Vanish

The target program can still:

- Interpret an argument starting with `-` as an option.
- Receive a path pointing outside the workspace.
- Read untrusted files and parse their contents.
- Spawn another shell via command strings internally.
- Fail due to encoding or argument length limits.
- Access overly broad resources if the process holds excess privileges.

**Separated `argv` eliminates one major risk class; it does not replace validation and authorization.**

## 14. Python: Calling Native Executables with an Argument List

An example using **the current Python interpreter** to avoid external tool dependencies:

```python
import subprocess
import sys

user_value = "Annual plan & notes.csv"

code = (
    "import sys; "
    "print('argc=', len(sys.argv)-1); "
    "print('arg1=', repr(sys.argv[1]))"
)

completed = subprocess.run(
    [sys.executable, "-c", code, user_value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)

print(completed.stdout, end="")
```

Expect the child to receive **one** argument `Annual plan & notes.csv` after `-c`, with no extra command executed from `&`.

### Meaning

- `sys.executable` selects the interpreter running the parent.
- `subprocess.run` accepts a **list**, not a command string.
- `shell=False` avoids asking CMD/Bash to parse input as shell source for direct native executables.
- `capture_output=True` captures `stdout`/`stderr`.
- `check=True` raises an exception on nonzero exit.

This example only inspects arguments, writes no files, and runs no user-supplied commands.

## 15. Python: Pattern to Avoid with `shell=True`

Never write:

```python
# Illustrates an anti-pattern; do not execute.
user_path = request["file"]
command = "report-tool --input " + user_path

# subprocess.run(command, shell=True)
```

Problems:

1. Paths with spaces split unless properly quoted.
2. Shell characters can alter command text.
3. Parsers differ between POSIX and Windows.
4. Shells can expand variables or globs unintentionally.
5. Exit codes may reflect the intermediate shell.
6. Input mixes with code and becomes hard to verify.

**Proper fix:** Separate `executable` and `arguments`, pass `cwd`/`env` if needed, and invoke the process directly.

## 16. Python: Good Pattern for External Tools

Assuming a trusted executable has been verified:

```python
import subprocess
from pathlib import Path

tool = Path("/opt/tools/report-tool")
workspace = Path("/srv/jobs/job-42")
input_file = workspace / "input data.json"

if not tool.is_file():
    raise RuntimeError("Trusted tool is missing")

if not workspace.is_dir():
    raise RuntimeError("Workspace is missing")

result = subprocess.run(
    [str(tool), "--input", str(input_file)],
    cwd=workspace,
    shell=False,
    capture_output=True,
    text=True,
    check=False,
    timeout=30,
)

if result.returncode != 0:
    raise RuntimeError(
        f"Report tool failed with exit code {result.returncode}"
    )
```

Paths are **illustrative only** and not guaranteed to exist. This avoids shell command strings yet still requires:

- Authorization over the workspace and input file.
- Overwrite/output policy checks.
- Executable provenance verification.
- Proper encoding for `stdout`/`stderr`.
- Spawn/timeout error handling.
- Avoiding unnecessary logging of sensitive paths or inputs.

## 17. Python: `env=` and `cwd=` Should Be Passed Separately

Never build a shell command just to set environment and directory:

```python
# Anti-pattern:
# command = f"cd {workspace} && APP_MODE=test report-tool {user_data}"
```

Use:

```python
import os
import subprocess

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/opt/tools/report-tool", "--check"],
    cwd=workspace,
    env=child_env,
    shell=False,
    check=False,
)
```

**Note:** `os.environ.copy()` can bring along secrets the child does not need. For less-trusted executables, construct a **minimal environment allowlist** per startup contract.

Setting per-child `cwd`/`env` avoids mutating the parent's `os.chdir()` or `os.environ`, preventing interference across server tasks.

## 18. Python: Spawn Failures Differ from Target Program Failures

Error-handling example:

```python
import subprocess

try:
    completed = subprocess.run(
        ["/opt/tools/report-tool", "--check"],
        cwd="/srv/jobs/job-42",
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
except FileNotFoundError:
    print("Executable or working directory was not found")
except PermissionError:
    print("Process launch was denied")
except subprocess.TimeoutExpired:
    print("Process exceeded its time limit")
else:
    print("Process exit code:", completed.returncode)
```

If the executable does not exist, there is no target-app exit code. If it launched and returned `2`, that is an **application status**, requiring inspection of the tool's contract.

Never write `except Exception: pass` or proceed down the pipeline as if the step succeeded. Separating **spawn errors**, **nonzero exits**, and **timeouts** is essential to safe automation.

## 19. Windows: `.bat`/`.cmd` Are Not Native `.exe` Binaries

On Windows, `.cmd` or `.bat` files are **interpreted by CMD**. When an app invokes a batch file, **a CMD parser layer can still participate**, even in cases where Python uses `shell=False`. Python's docs highlight this batch caveat and advise extreme care with argument escaping/quoting when invoking batch files with untrusted inputs.

### Consequences

```text
Python list of arguments
     ↓
Batch wrapper .cmd
     ↓
CMD argument expansion/parsing
     ↓
Underlying program .exe
```

Never infer from the success of:

```text
tool.exe + argv
```

that:

```text
tool.cmd + argv
```

preserves every character identically. The wrapper may use `%1`, `%*`, `call`, delayed expansion, or re-concatenate command text internally.

**If the tool has a real `.exe` binary and the wrapper is unnecessary, prefer invoking the `.exe` directly.** If a batch file is mandatory, define allowed input rules strictly and test end-to-end on target Windows hosts.

## 20. Why Setting `shell=True` Does Not Safely Fix Batch Issues

Developers sometimes hit a batch error on Windows and switch to:

```python
# Not a safe general fix for untrusted data:
# subprocess.run(dynamic_command, shell=True)
```

That may make certain invocations run, yet actively asks **a shell to parse the string**. You now bear full responsibility for how CMD handles `&`, `|`, `%VAR%`, `!VAR!`, quotes, and extra parsing passes.

### When Invoking a Batch File Is Unavoidable

1. Choose a trusted `.cmd` file; never accept batch paths from users.
2. Audit everywhere the batch uses `%1`, `%*`, `call`, `for /f`, and delayed expansion.
3. Constrain and validate inputs per the batch file's contract.
4. Route data via files/`stdin` if the batch/tool supports it.
5. Never splice input into command names or dynamic CMD syntax.
6. Test with harmless edge-case inputs to inspect received arguments.
7. Capture exit code and sanitized logs.

Where code/data boundaries cannot be held, **do not pass that input through the wrapper**; change the interface or architecture.

## 21. Node.js: `spawn` Keeps Executable and Arguments Separate

Example using **the current Node interpreter** as the child:

```javascript
const { spawnSync } = require("node:child_process");

const value = "Annual plan & notes.csv";

const script =
  "console.log(process.argv.length, JSON.stringify(process.argv[1]))";

const result = spawnSync(
  process.execPath,
  ["-e", script, value],
  {
    shell: false,
    encoding: "utf8"
  }
);

if (result.error) throw result.error;
if (result.status !== 0) {
  throw new Error(`Child failed: ${result.status}`);
}

console.log(result.stdout);
```

`process.execPath` points to the Node executable running the parent; `value` is passed as one argument rather than CMD/Bash syntax.

### In Real Applications

- Async `spawn` usually suits servers better than `spawnSync` since it does not block the event loop.
- Supply `cwd`/`env` in options when needed.
- Handle `error`, `close`, `code`, and `signal`.
- Never buffer unbounded output in memory.
- Use absolute executable paths and never let users choose arbitrary commands.

## 22. Node.js: `exec` Invokes a Shell Parser

In Node.js:

```javascript
const { exec } = require("node:child_process");

// Anti-pattern; do not execute:
// exec("report-tool --input " + userPath, callback);
```

`exec(command)` takes **one command string** and normally invokes a shell. If `userPath` is untrusted, data passes through that shell's parser.

Instead:

```javascript
const { execFile } = require("node:child_process");

execFile(
  "/opt/tools/report-tool",
  ["--input", userPath],
  { cwd: "/srv/jobs/job-42" },
  (error, stdout, stderr) => {
    if (error) {
      // Inspect error.code, signal, and appropriate details.
      return;
    }

    // Parse stdout per the tool's data contract.
  }
);
```

`execFile` suits direct executables with short outputs; for large/streaming outputs, `spawn` is better. This example requires a real executable and workspace; do not run without verifying them.

## 23. Node.js: `shell: true` Changes the Trust Boundary

With `spawn`:

```javascript
spawn(exe, args, { shell: false });
```

is the direct-executable model when `exe` is appropriate.

Whereas:

```javascript
spawn(exe, args, { shell: true });
```

brings in a shell. Depending on Node version/platform, joining `args` into a shell command follows specific rules and introduces risks with dynamic data.

**Never treat having `args` as a JavaScript array as proof a shell won't re-parse it.** Verify the exact path to the real executable on your runtime, especially when invoking `.cmd`/`.bat` on Windows.

## 24. Go: `exec.Command` Does Not Automatically Run Through a Shell

In Go:

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    input := "Annual plan & notes.csv"

    cmd := exec.Command(
        os.Args[0],
        "show-argument",
        input,
    )

    // Illustrates argument structure only, not a complete program
    // handling the show-argument subcommand.
    fmt.Println("argv entries:", cmd.Args)
}
```

`exec.Command` stores executable and arguments as separate elements rather than parsing a command string via a shell.

### Calling a Real Executable

```go
cmd := exec.Command("/usr/bin/git", "--version")
cmd.Dir = "/srv/repo"
cmd.Env = os.Environ()

out, err := cmd.CombinedOutput()
fmt.Printf("output=%s\nerr=%v\n", out, err)
```

This is a **POSIX example with assumed paths**. `CombinedOutput` merges `stdout`/`stderr`; production apps must handle large output, status codes, cancellation, and encodings properly.

**Never switch to `exec.Command("sh", "-c", dynamicCommand)` just to handle spaces.**

## 25. Java: `ProcessBuilder` Accepts Individual Elements

Java:

```java
import java.util.List;

List<String> command = List.of(
    "/usr/bin/git",
    "status",
    "--short"
);

ProcessBuilder pb = new ProcessBuilder(command);
pb.directory(new java.io.File("/srv/repo"));

Process process = pb.start();
int status = process.waitFor();
```

Paths are illustrative and valid only when the executable exists.

To pass `userPath` to a tool supporting `--input`:

```java
ProcessBuilder pb = new ProcessBuilder(
    "/opt/tools/report-tool",
    "--input",
    userPath
);
```

**Do not do:**

```java
// Anti-pattern: turns data into shell source.
// new ProcessBuilder("sh", "-c",
//     "report-tool --input " + userPath);
```

Alongside selecting the executable path, `ProcessBuilder.environment()` and `.directory()` configure the child directly without inserting `export` or `cd` into command text.

## 26. Java: `Runtime.exec(String)` Is Not an Arbitrary Shell

Java's legacy `String` overloads tokenize **a single string** using Java rules, unlike running a real POSIX shell. Therefore never assume:

```java
Runtime.getRuntime().exec("echo A && echo B")
```

carries Bash semantics.

### Issues with the String API

- Can split paths with spaces incorrectly.
- Does not preserve argument boundaries clearly.
- Easily mistaken for supporting shell operators.
- Developers may add `"sh", "-c"` to get shell behavior and reopen injection risk.

**Prefer `ProcessBuilder(List<String>)` or string-array overloads**, using a shell only when controlled shell grammar is genuinely needed.

## 27. .NET: `ArgumentList` Is Safer Than Concatenating `Arguments`

In modern .NET:

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo
{
    FileName = "/opt/tools/report-tool",
    WorkingDirectory = "/srv/jobs/job-42",
    UseShellExecute = false
};

start.ArgumentList.Add("--input");
start.ArgumentList.Add(userPath);

using var process = Process.Start(start)
    ?? throw new InvalidOperationException("Process did not start");

process.WaitForExit();
int exitCode = process.ExitCode;
```

`ArgumentList` represents **distinct arguments**; `Arguments` is a **single string** subject to target/runtime parsing rules.

### Limitations

- Modern .NET `ArgumentList` is not identical to PowerShell's `Start-Process -ArgumentList`.
- Windows uses a command-line string at the OS process-creation API; the runtime builds an appropriate string and the target may use its own parser.
- An executable may still interpret an argument as code, a query, or a dangerous file path.
- Never let users control `FileName` or `WorkingDirectory` when policy forbids it.

Separating `argv` is the right foundation, **not a substitute for business validation**.

## 28. PowerShell: Direct Invocation via `&` and Splatting

When invoking a trusted native executable:

```powershell
$exe = 'C:\TrustedTools\report-tool.exe'
$userPath = 'C:\Reports\Annual plan & notes.csv'

$arguments = @(
    '--input'
    $userPath
    '--mode'
    'check'
)

& $exe @arguments
$rc = $LASTEXITCODE

Write-Output "Process exit code: $rc"
```

The tool path is illustrative only.

### Why Is This Better?

- `&` is PowerShell's call operator.
- `$exe` is **an executable path**, not an entire command line.
- `@arguments` splats the argument list.
- `$userPath` passes as one element, never handed to `Invoke-Expression`.
- Native exit status is captured immediately via `$LASTEXITCODE`.

**Note:** PowerShell 5.1 and 7.3+ differ in native argument passing; for `.cmd`/`.bat`, CMD can still participate. Test empty arguments and embedded quotes on the target version and executable.

## 29. PowerShell: Avoid `Invoke-Expression`

A bad pattern frequently appears when storing an entire command in a string:

```powershell
# Anti-pattern; do not execute.
$line = "report-tool.exe --input $userPath"

# Invoke-Expression $line
```

`Invoke-Expression` asks PowerShell to **re-parse the string as code**. Data inside `$userPath` is no longer guaranteed to remain an argument.

Do not swap it for:

```powershell
# Also wrong:
# & $line
```

The `&` operator does not split a string holding both executable and arguments like a shell; it treats the whole string as **the command name**.

**Fix the data structure:** keep `$exe` separate from `@args`.

## 30. `Start-Process -ArgumentList`: Know the Real Contract

PowerShell:

```powershell
Start-Process -FilePath $exe -ArgumentList $args -Wait
```

must not be assumed to work like an **`argv` array preserving every element**. PowerShell documentation notes that `-ArgumentList` takes a string array yet elements may be **joined into a single space-delimited string** in the underlying implementation.

When data contains spaces, empty arguments, or embedded quotes, check quoting behavior for your **PowerShell version, OS, and executable**.

When special process-lifecycle flags aren't needed, `& $exe @args` is usually clearer. When per-child environments and working directories are needed, consider modern `.NET ProcessStartInfo.ArgumentList` with `UseShellExecute=false`.

## 31. PowerShell 7.3+ and Native Argument Passing

Starting in PowerShell 7.3, the preference variable:

```powershell
$PSNativeCommandArgumentPassing
```

supports modes including:

- `Legacy`.
- `Standard`.
- `Windows`.

On Windows, `Windows` mode includes compatibility fallbacks for certain targets/extensions like `.cmd`/`.bat`; `Standard` and `Legacy` differ on empty arguments and embedded quotes.

### What to Understand

Picking the right mode helps PowerShell pass arguments cleanly to **native executables**, yet **does not turn off the CMD parser** if the target is a batch file or you explicitly invoke `cmd.exe /c` with a dynamic command string.

Never tweak global preferences blindly as an "anti-injection fix"; prefer architectures that never re-parse data.

## 32. Stop-Parsing `--%` Is Not a Security Layer

PowerShell on Windows has the stop-parsing token:

```text
--%
```

It alters parts of PowerShell's parsing when calling native commands in supported contexts.

**Never treat it as a general protection mechanism**:

- CMD still parses command text if you call `cmd /c`.
- `%ENVVAR%` tokens follow specific expansion rules.
- PowerShell variable interpolation stops working as expected after the token.
- Behavior varies by platform/context.
- Target programs still run their own argument parsers.

For dynamic input, pass **real values** to the executable via boundary-preserving APIs instead of trying to make a parser stop parsing command text.

## 33. Quoting Does Not Replace the Code/Data Model

Suppose a developer tries to "fix" a command string by wrapping quotes around input. That handles **one simple whitespace case**, yet fails on:

- Quotes **inside the input**.
- Command substitutions in that shell.
- Percent/delayed expansion in CMD.
- Extra parse passes through `cmd /c`, `call`, or `sh -c`.
- Executables with custom argument parsers.
- Newlines or empty strings.
- Outer and inner shells having conflicting quote rules.

### Conclusion

Quoting/escaping belongs in static shell scripts or protocols that strictly require command text. For application process APIs, **remove the unnecessary shell parser** instead of wrapping data in multi-layer quote schemes.

## 34. Is Using a Shell with Untrusted Data Ever Acceptable?

Sometimes shell syntax is needed yet you can **keep the command template static and pass data as positional parameters** via an appropriate shell API.

POSIX `sh` example with an **invariant** command text:

```sh
sh -c 'printf "%s\n" "$1"' safe-shell 'Annual plan & notes.csv'
```

Meaning:

- `'printf "%s\n" "$1"'` is **static shell code** controlled by the app.
- `safe-shell` becomes `$0` inside the child shell.
- `'Annual plan & notes.csv'` becomes `$1`.
- `"$1"` is quoted by the shell so it stays one argument to `printf`.

### Crucial Limitations

- Works only when the API genuinely passes separate arguments to the shell as shown.
- Never replace **the code after `-c`** with a user string.
- If the static script runs `eval "$1"` or another `sh -c "$1"`, protection breaks.
- If the inner command parses the value as a script, query, or option, risk remains at that layer.
- CMD `/c` **has no fully equivalent positional `argv` interface** across nested CMD calls.

**Direct executables or host APIs remain the priority** when shell operators are unnecessary.

## 35. When `sh -c` Is Mandatory, Never Build Code from Data

Controlled case:

```python
import subprocess

user_value = "Annual plan & notes.csv"

result = subprocess.run(
    ["sh", "-c", 'printf "%s\\n" "$1"', "safe-shell", user_value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)
```

This targets POSIX systems with `sh`. **Shell code is constant**, and the user value becomes a positional argument.

Still, if the goal is merely printing text, Python `print(user_value)` is simpler. This snippet demonstrates boundaries, not a recommendation to spawn a shell when direct APIs exist.

### What Never to Do

```text
sh -c <user_value>
```

or:

```text
sh -c "printf ... " + <user_value>
```

when values are untrusted. Variables placed in **shell source code** position are the root cause of injection.

## 36. `--` and Option Injection: A Separate Risk

Suppose an app invokes directly:

```text
tool + [userValue]
```

No shell is involved, so `&` is not parsed by a shell. Yet if `userValue` starts with `-` and the tool treats it as an option, the tool's behavior can change.

This is **argument/option injection**, not shell command injection.

### Example Mitigation When Supported by the Tool

With utilities like GNU `grep`, typically:

```sh
grep -F -- 'pattern-starting-with-a-dash' file.txt
```

`--` ends options for the tool's parser when supported. For patterns starting with `-`, an even clearer form uses an explicit value-taking option:

```sh
grep -F -e '-n' -- file.txt
```

### Limitations

- **Not every CLI supports `--`.**
- Some tools use `/option` syntax instead of `-option`.
- Some tools interpret an argument's content as their own sub-commands.
- A path named `-` can be treated by tools as a `stdin`/`stdout` sentinel.
- `--` is not path authorization.

Read **the target executable's contract** instead of applying one POSIX trick to every Windows tool.

## 37. Arguments Can Contain Another Language

Even when `argv` passes intact, an argument's value can be:

- An SQL query.
- A regular expression.
- A resource name with path-traversal syntax.
- A template expression.
- A script or code snippet.
- A Git refspec/pathspec.
- A build-tool option accepting expressions.
- Config content instructing the tool to spawn subprocesses.

For instance, a tool taking `--script` evaluates that value as code. Here, data inside an isolated argument **is still code to the target tool**.

### Downstream Layer Rule

Separating `argv` prevents **unintended shell parsing**, yet you must still ask: "Does the target parse this argument's contents as another language?"

If yes, use **the target language's** parameterization/API or disable that feature when unneeded, rather than merely quoting at the shell layer.

## 38. Regex Injection and Pattern Data

User input passed to:

```text
grep <pattern>
```

even via an `argv` array, can use characters like `.` or `*` as **regular expression syntax** instead of literal text.

When the goal is exact substring matching, tools offering fixed-string mode fit better:

```sh
grep -F -e 'a.b' -- file.txt
```

or use the programming language's substring search API.

### Distinguish Three Issues

1. **Shell injection:** input interpreted by a shell as command syntax.
2. **Option injection:** input interpreted by a CLI parser as options.
3. **Pattern injection:** input interpreted by an expression/regex engine as pattern syntax.

Fixing the first does not automatically fix the other two.

## 39. Untrusted Paths and Directory Traversal

Suppose an API allows reading files only inside `/srv/reports`, yet the user sends:

```text
../private/secret.txt
```

If the app invokes the executable with an `argv` list, shell command injection is avoided—yet the path can still escape the workspace.

### Dedicated Safeguards

- Anchor the permitted root directory from trusted config.
- Normalize paths using filesystem APIs.
- Verify containment **component by component**, never by substring checks.
- Define explicit policies for symlinks and absolute paths.
- Enforce permissions and least-privilege child identity.
- Constrain how the tool itself handles `..`, links, or globs per its contract.
- In multi-user systems, handle races between validation and use.

**`cwd` is not a sandbox.** Setting `cwd=/srv/reports` does not stop a child from opening files outside it if process permissions allow.

## 40. Choose Executables by Allowlist, Never Let Users Name Commands

A service exposes three valid actions:

```text
validate
summarize
export
```

Instead of accepting an executable name directly:

```text
requestedCommand = HTTP query parameter
```

map an **action ID** to code-approved invocations:

```python
ACTIONS = {
    "validate": ["/opt/tools/report-tool", "--validate"],
    "summarize": ["/opt/tools/report-tool", "--summary"],
    "export": ["/opt/tools/report-tool", "--export"],
}

action = request_action
base_argv = ACTIONS.get(action)

if base_argv is None:
    raise ValueError("Unsupported action")

argv = [*base_argv, "--input", approved_input_path]
```

`approved_input_path` itself still requires validation/authorization; the tool may also need `--` or a dedicated option to disambiguate arguments.

### Why Is an Enum Better Than a Command Regex?

You avoid letting users pick arbitrary syntactically valid executables and hoping they are harmless; **allowed actions are a small fixed set defined by the app**.

## 41. `PATH` and Executable Hijacking

An invocation like:

```python
subprocess.run(["report-tool", "--check"])
```

may rely on the runtime/OS searching for `report-tool` via `PATH` and platform rules.

If `PATH` includes a directory writable by an untrusted actor, a same-named file there can run instead of your intended executable.

### Mitigations

1. Use an **absolute** executable path from trusted config.
2. Check that the file is executable and parent directories have safe permissions.
3. Pin version/hash/signature when policy requires it.
4. Never put `.` or empty entries unintentionally at the start of `PATH`.
5. Never accept `PATH` from requests to expand command lookup.
6. Never rely solely on `where.exe`/`which` as proof of **trustworthiness**.
7. When short names must be used, understand exact OS/runtime command resolution.

An absolute path identifies which file runs, yet **does not sandbox** that process's capabilities.

## 42. Child Environment Is Also Untrusted Input to Control

Environment variables strongly influence tools:

```text
PATH
HOME
TMPDIR
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
NODE_OPTIONS
JAVA_TOOL_OPTIONS
GIT_CONFIG_*
```

Depending on tool and platform, these can alter which executables/libraries load, which configs are read, or runtime behavior.

### Right Mental Model

- `env=None`: normally inherits the parent's environment.
- `env=customMap`: in many APIs, **replaces** the child's environment rather than overlaying automatically.
- `env=copy+overlay`: convenient, yet can leak secrets or unwanted configs.
- `env=allowlist`: restricts what reaches the child, while ensuring mandatory OS/runtime variables remain present.

Never use dynamic shell commands like:

```text
export VAR=<input>; tool ...
```

as a substitute for the spawn API's `env` parameter.

## 43. `cwd` and Symlinks Can Shift Trust Boundaries

In apps receiving user workspaces, setting:

```text
cwd = /srv/jobs/user-42
```

does not ensure every file path accessed stays inside the workspace:

- Absolute paths can still point elsewhere.
- `../` can climb to parent folders.
- Symlinks can point outside.
- Tools can access `HOME`, caches, or configs.
- Workers may hold broader read rights than expected.
- Pre-spawn path checks can race.

### Required Policies

- Use workspace directories created and owned per contract.
- Run children with least-privilege identity/rights.
- Use sandboxes/containers when running untrusted code.
- Define explicit symlink policies.
- Use descriptor-based APIs where TOCTOU protection is needed.
- Never rely solely on `startswith("/srv/jobs")` as a security check.

`cwd` is **relative path resolution context**, not authorization.

## 44. Filenames and Unicode: Do Not Force Data into an Overly Narrow Allowlist

Valid inputs can look like:

```text
Báo cáo tháng 12.csv
A&B-summary.txt
notes (final).md
résumé.txt
```

One "solution" restricts names to ASCII alphanumerics, breaking legitimate user features without fixing executable selection, option injection, or path traversal.

### Layered Solution

- Use an **`argv` array** to preserve argument values instead of manual shell escaping.
- Use path APIs to parse paths and enforce workspace containment.
- Use Unicode encodings compatible with runtime and OS.
- Apply purposeful business rules (e.g., extension, file size, workspace).
- Verify whether target executables/parsers support Unicode filenames.
- Avoid normalizing/transforming filenames in ways that collide two distinct names silently.

**Proper validation enforces business contracts, rather than stripping valid characters to appease a command string.**

## 45. Newlines Are Data Too

Some Unix-like systems allow newlines in filenames. Multi-line JSON or text inputs are completely normal. Yet in shell source, newlines can act as **command boundaries**.

Concatenating multi-line content into command text makes quoting, line continuation, and command separation brittle and dangerous.

### Better Ways to Pass It

- A separate argument if length and executable support it.
- `stdin` with a clear protocol.
- A data file with explicit format/encoding.
- Direct APIs if only text processing is needed.

Never use `echo` to shuttle arbitrary bytes across shells: `echo` varies in escape/newline handling across implementations and shells.

## 46. `stdin` Is a Data Channel When Supported by the Target

An executable with a `stdin` interface can receive text without stuffing the whole payload onto the command line.

Python:

```python
import subprocess

payload = "Annual plan & notes.csv\nSecond line"

completed = subprocess.run(
    ["/opt/tools/report-tool", "--stdin"],
    input=payload,
    text=True,
    capture_output=True,
    check=False,
)
```

This is a **hypothetical pattern**, valid only if the tool supports `--stdin` and your input format.

### What to Verify

- Input protocol: JSON, text, binary, newline framing?
- `stdin`/`stdout` encoding.
- Size limits and memory consumption.
- How the tool reports parse errors.
- Whether the child opens a terminal to prompt users.
- Avoid logging payloads containing secrets.

**`stdin` is a data channel** when the tool treats it as data. If the tool reads `stdin` and `eval`s it as shell code, injection returns inside the tool.

## 47. Data Files Can Fit Long Inputs

When content is huge or structured, an API-created input file helps:

- Avoids command-line length limits.
- Preserves Unicode/bytes in the chosen encoding.
- Separates data from shell source.
- Lets the process stream-read.
- Provides clear logging/inspection.

### Manage Files Safely

- Create them inside an app-controlled directory.
- Set restrictive permissions, especially for secrets.
- Use unpredictable names or secure temp-file APIs.
- Address symlink races, overwrites, and cleanup.
- Pass **the file path** via a separate `argv` entry.
- Never turn data files into `.sh` or `.cmd` and execute them.
- Never use an uncontrolled world-writable directory for privileged outputs.

Temporary files keep data separate from code **only if the target tool reads them as data**.

## 48. Never Take Raw Commands from Untrusted Configs

Some applications expose settings like:

```text
postProcessCommand = "..."
```

and execute that text after processing a file. If users can edit that setting, you are granting them **arbitrary command execution**.

### If an Extension Point Is Genuinely Needed

- Permit only pre-installed, approved plugins/actions.
- Configure via IDs/enums rather than arbitrary shell source.
- Constrain identity, filesystem, network, and resource limits.
- Audit who has permission to edit configuration.
- Limit secrets exposed to plugins.
- Separate admin-installed functionality from user-submitted data.

Sometimes running arbitrary commands is an intentional feature of a developer tool. Treat it explicitly as **code execution capability** with proper isolation, never advertising it as "safe after regex".

## 49. CI/CD: Branch and PR Names Can Be Untrusted Input

In CI, many values originate from Git or source control:

```text
branch name
pull request title
commit message
artifact name
repository path
```

A workflow might use them to name artifacts or pick build steps.

### Pitfall

```text
runner shell command = "deploy --branch " + branchName
```

if `branchName` is interpolated directly into shell source.

### Better Practice

1. Pass values through **environment variables or data inputs** using the runner's job-variable mechanisms.
2. Within steps, use argument lists/APIs when available.
3. Avoid dynamic shell commands for build/deploy logic.
4. In static shell scripts, quote **data variables** properly at the right layer.
5. Restrict special tokens/permissions on builds from untrusted sources.
6. Never run workflows holding release permissions directly on unapproved external PR content.
7. Keep logs and artifact names within contracts without letting data steer executables.

CI token privileges often matter **more than any single shell character**: command injection inside a job holding deploy secrets has far greater blast radius than a tightly sandboxed job.

## 50. When a Shell Script Is the Primary Deliverable

Not every shell script must be rewritten in Python or Go. Bash/CMD/PowerShell remain fine for automation. The key is **writing command structure in static source code** and passing data strictly as data.

In Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

input_path=$1

# report-tool must be a trusted executable supporting --input.
"/opt/tools/report-tool" --input "$input_path"
```

Here `"$input_path"` stays one argument at the Bash layer. The script avoids:

```bash
# Anti-pattern:
# eval "/opt/tools/report-tool --input $input_path"
```

### Limitations

- `"$input_path"` does not stop option injection if placed where the tool expects options.
- File paths still require authorization.
- Bash `set -e` is not a complete error-handling framework; understand its exceptions/contexts.
- `report-tool` might process input and launch another program itself.
- Shell scripts still must quote variables in operations like `cp`, `find`, `rm`, and loops.

Thus, **static shell code + properly quoted arguments** beats **dynamic shell source**, yet does not waive business validation.

## 51. Avoid `eval`, `source`, and Dynamic Command Substitution

In shells:

```bash
eval "$userInput"
```

lets input become **shell code**.

Likewise, saving data to a file and running:

```bash
source "$userControlledFile"
```

executes **the file's contents as code**, not merely reading data.

Command substitution:

```bash
value=$(some-command)
```

runs a command chosen by the script author; never assemble `some-command` by concatenating untrusted data and feeding it to `eval`.

### Alternatives

- Parse JSON with a JSON parser.
- Parse key-value data with controlled parsers.
- Pass data via `env`/`argv`/`stdin` or data files.
- Choose functions/commands from an allowlist.
- Never generate temporary shell source from user data.

**Changing storage from a string to a file adds zero safety if the next step executes that file as shell code.**

## 52. CMD Batch: `%1`, `%*`, and `call` Need Careful Inspection

A batch script can take arguments:

```bat
@echo off
echo First argument: %1
```

Yet in batch files, `%1`, `%~1`, `%*`, percent expansion, delayed `!VAR!`, `call`, and `(...)` blocks have far trickier semantics than ordinary `argv` APIs.

### Prominent Risks

- `call` can trigger an extra expansion pass.
- `cmd /c` can re-parse command text.
- `%` triggers variable expansion.
- `!` gets processed when delayed expansion is active.
- `&`, `|`, and `>` can become syntax in unprotected contexts.
- Quote escaping depends on context.
- Batch scripts may invoke further executables or batch files.

**Never feed arbitrary input to a batch file thinking `"%1"` preserves everything cleanly.** For legacy wrappers, define permitted inputs strictly and test end-to-end, or migrate data to files/`stdin`.

## 53. Too Many Nested Shells Signal a Need to Redesign

A convoluted call chain:

```text
Web app
  → Python subprocess shell=True
    → cmd.exe /c
      → launcher.cmd
        → call helper.cmd
          → tool.exe
```

Each layer can:

- Parse or expand text.
- Change `cwd` and `env`.
- Search `PATH` for executables.
- Forward data across broken boundaries.
- Mask exit codes from lower layers.
- Log raw arguments/secrets.
- Widen blast radius if running under a strong service account.

### Diagnostic Questions

1. Which layer actually **needs** a shell?
2. Is there a real `.exe` binary we can call directly?
3. What variables/logic in the wrapper cannot be dropped?
4. How many expansion passes does user data undergo?
5. Where can files/`stdin` replace command text?
6. Are exit codes and `stderr` reaching the caller accurately?
7. Can we verify with a harmless `argv` observer?

Designs with fewer parser layers are generally **safer, clearer, and easier to maintain**.

## 54. Never Write a Universal "Shell Escape" Across OSes

The same quote character means different things:

| Situation | Common Pitfall |
| --- | --- |
| Bash/POSIX single quotes | Prevents expansion per POSIX rules, yet literal `'` inside data needs special handling. |
| PowerShell single quotes | Literal string in PowerShell, not CMD syntax. |
| CMD double quotes | Own rules, interacting with `%`, `!`, `^`, and blocks. |
| Windows native `argv` | OS passes a command-line string; target runtime splits it by its own rules. |
| `cmd /c` from PowerShell | PowerShell parses first, then CMD parses second. |
| `.cmd` via Python/Node | Batch parser can run even when the caller passed an argument array. |

Never write a single `escapeShell(s)` for every shell/OS/version. If command-text serialization is unavoidable, **target the exact parser and test that exact call path**, preferring well-tested libraries for that context.

## 55. Catch Bugs by Testing Actual Received `argv`

A great check is **using an executable that observes arguments**, rather than running real tools with inputs that might cause side effects.

Python observer:

```python
import json
import sys

print(json.dumps(sys.argv[1:], ensure_ascii=False))
```

With a trusted Python runtime, the caller can pass test values via its `argv` API and compare the received array against the original array.

### Cases to Test

- Empty string.
- String with spaces.
- Double and single quotes.
- `&`, `|`, `;`, `<`, `>`.
- `%` and `!`.
- Windows paths with trailing `\`.
- Vietnamese Unicode.
- Strings starting with `-`.
- Long values near the tool's limits.

**Never extrapolate `.exe` observer results to `.cmd` wrappers.** Batch targets need dedicated tests along the real execution path.

## 56. Lab 1 — Identifying Data vs. Code with Text Printing

In a POSIX shell:

```sh
printf '%s\n' 'A;B'
printf '%s\n' A; printf '%s\n' B
```

### Questions

1. Which command prints a single `A;B` argument?
2. Which runs two commands?
3. Is `;` dangerous by itself?

**Answers:** The first prints one literal argument. The second runs two commands because the shell treats `;` as syntax. The `;` character is harmless on its own; risk arises when it sits inside **parsed command source**.

## 57. Lab 2 — Python Preserving Arbitrary Arguments

This lab uses the current Python interpreter without external commands:

```python
import subprocess
import sys

values = [
    "",
    "two words",
    "A&B",
    "x|y",
    "%PATH%",
    "quote\"inside",
    "Tệp tiếng Việt",
]

probe = "import json,sys; print(json.dumps(sys.argv[1:],ensure_ascii=False))"

result = subprocess.run(
    [sys.executable, "-c", probe, *values],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)

print(result.stdout)
```

### Observations

- Elements stay separated.
- `&` and `|` do not trigger extra commands when invoking a native executable directly.
- `%PATH%` is not expanded by CMD when no CMD sits in between.
- Empty strings and embedded quotes can be verified cleanly.
- Behavior still relies on how the runtime handles native arguments per OS; modern Python encodes appropriately for the target Python binary.

This lab only prints JSON to `stdout` and alters no system files.

## 58. Lab 3 — Node.js Observing Child `argv`

In Node.js:

```javascript
const { spawnSync } = require("node:child_process");

const values = ["", "two words", "A&B", "%PATH%", "Tệp tiếng Việt"];

const code = "console.log(JSON.stringify(process.argv.slice(1)))";

const child = spawnSync(
  process.execPath,
  ["-e", code, ...values],
  { shell: false, encoding: "utf8" }
);

if (child.error) throw child.error;
if (child.status !== 0) throw new Error(child.stderr);

console.log(child.stdout);
```

**Question:** Do you need to wrap quotes around `"two words"` manually when using `spawnSync(file, args)`?

**Answer:** Usually no; the runtime takes each array element and constructs the native invocation properly. Adding quote characters as data can pass **extra literal quotes** to the target program.

Note how Node `-e` and `process.argv` behave here; verify index positions on different runtime versions rather than guessing from a single output.

## 59. Lab 4 — Distinguishing Option Injection via Table

Given an executable `tool` with contract:

```text
tool --input FILE
tool --mode MODE
```

Users control the filename.

| Input | Shell Injection Avoided If `argv` Intact? | Remaining Concern |
| --- | --- | --- |
| `report.csv` | Yes | Does the file belong to an authorized workspace? |
| `monthly report.csv` | Yes | Kept as one argument? |
| `-help` | Yes | Does the tool treat it as an option/switch? |
| `../secrets.txt` | Yes | Path traversal / authorization. |
| `A&B.csv` | Yes | Does a batch/shell wrapper re-parse it? |
| `input.json` | Yes | Does the tool parse JSON as executable code? |

**Conclusion:** Avoiding shell injection is necessary yet **not sufficient**. The tool's contract and authorization still decide safety.

## 60. Lab 5 — Simulating an Action Allowlist in Python

No real executable needs to be called:

```python
ACTIONS = {
    "validate": ("report-tool", "--validate"),
    "preview": ("report-tool", "--preview"),
}

def plan_action(action: str, file_path: str) -> list[str]:
    prefix = ACTIONS.get(action)
    if prefix is None:
        raise ValueError("Unsupported action")

    return [*prefix, "--input", file_path]

print(plan_action("preview", "Annual plan & notes.csv"))
```

### Lessons Learned

- Users pick an **allowed action ID**, not an arbitrary command.
- The filename data stays one element.
- This code only constructs an `argv` plan and **executes no program**.
- File paths and executable paths still require validation in real apps.
- Every option is constructed by trusted code.

This is a clean business-API design that lowers both command-selection risk and string-concatenation bugs.

## 61. Lab 6 — Observing CMD Parse Static Command Text

In **CMD**:

```cmd
echo ALPHA & echo BETA
```

Observe two lines printed. In PowerShell on Windows:

```powershell
$text = 'echo ALPHA & echo BETA'
& $env:ComSpec '/d' '/c' $text
```

PowerShell holds one **string literal**. The child CMD parses the contents and executes two `echo` commands.

### Takeaway

Quoting in **PowerShell** does not prevent the CMD parser from running, because `/c` instructs CMD to treat it as **command source**. This harmless example shows why untrusted data must never enter command text.

Do not treat this snippet as an application pattern; apps printing text should use logging/output APIs directly.

## 62. Lab 7 — Choosing Data Channels for Five Problems

### Scenario A: Printing text in a UI

**Solution:** Use the language's string/output APIs, never spawn shell `echo`.

### Scenario B: Running a compiler with a source file path

**Solution:** Pick a trusted compiler executable; pass the source path as **one argument**; validate paths and options per compiler contract.

### Scenario C: Passing multi-line JSON to a tool

**Solution:** Use `stdin` or a securely created JSON file **if supported by the tool**; never splice JSON into `sh -c`, `cmd /c`, or `-Command`.

### Scenario D: User picks "validate" or "preview"

**Solution:** Use an enum/allowlist mapping to a fixed executable and fixed arguments; never use user input as a shell command name.

### Scenario E: Calling a legacy `.cmd` on Windows is mandatory

**Solution:** Review the wrapper, constrain input contracts, pass data via files/`stdin` if possible, and test on the exact CMD/Windows version; never rely on manual quoting as magic.

## 63. Quick Diagnostic Matrix

| Symptom | Hypothesis | Remediation |
| --- | --- | --- |
| Path with spaces gets split. | Concatenated command string or faulty `argv` serialization. | Pass executable + argument list. |
| Input `A&B` runs two commands. | CMD parsed input as command source. | Never use `cmd /c` with dynamic data. |
| Input `A;B` changes command flow. | POSIX shell treats `;` as separator. | Use list APIs/`argv`; avoid dynamic `sh -c`. |
| `%NAME%` replaced when passing through batch. | CMD percent expansion. | Remove CMD layer or switch data channel. |
| `!` altered in batch script. | Delayed expansion. | Review `setlocal`/`/v`; test wrapper. |
| `--%` failed to fix batch bug. | PowerShell stop-parsing does not disable CMD. | Avoid reparsing; call native executable directly. |
| `shell=False` yet `.cmd` still fails. | Batch handled by CMD on Windows. | Test batch separately or invoke real binary. |
| `Start-Process -ArgumentList` drops empty arg. | Cmdlet joining/quoting semantics. | Use `&` or modern .NET `ArgumentList`. |
| Value starting with `-` alters tool behavior. | Option injection in target executable. | Check `--`, `-e` options, and tool contract. |
| `../file` reads outside workspace. | Path traversal / authorization gap. | Validate path root, symlinks, and identity. |
| App launches wrong executable of same name. | `PATH` hijacking. | Pin executable path and provenance. |
| CI fails only on fork PRs. | PR data spliced into shell commands holding secrets. | Pin commands, restrict CI rights, use data channels. |
| Tool runs yet writes output to wrong place. | Different `cwd` or relative path base. | Specify `cwd`/output path via API. |
| Tool exits 2 yet job reports success. | Wrapper masked exit status. | Propagate status across every process. |
| Logs leak tokens. | Dumped `env`/`argv` or logged dynamic commands. | Log redacted metadata; restrict secrets. |
| Unicode input garbled. | Encoding/launcher mismatch. | Use matching Unicode/byte APIs and protocols. |
| Valid filename rejected by regex. | Validation copied shell-escaping fears. | Separate `argv`; validate against business rules. |
| Command string exceeds length limit. | Stuffed big data into `argv`/shell. | Move payload to `stdin` or data file. |
| `which` finds command yet wrong program runs. | Alias/shim/`PATH` mismatch or replaced binary. | Verify real source and permissions. |
| Spawn exception logged as exit=1. | Confused process-creation failure with app error. | Separate exceptions, exits, and timeouts cleanly. |

## 64. Self-Check Exercises

### Exercise 1 — Untrusted Data

**Question:** Does reading data from a database automatically make it safe to concatenate into a command string?

**Answer:** No. Original data provenance and who can modify it determine the trust boundary.

### Exercise 2 — Command String

**Question:** What is the main difference between `run("tool " + input, shell=True)` and `run([tool, input], shell=False)`?

**Answer:** The first puts data inside shell source; the second passes executable and one separate argument when targeting a direct native executable.

### Exercise 3 — The `&` Character

**Question:** Is `&` inside a filename always dangerous?

**Answer:** No. It is valid as data; risk arises only if a shell parser treats it as syntax or the target tool assigns special meaning.

### Exercise 4 — PowerShell `Invoke-Expression`

**Question:** Should you use `Invoke-Expression` to run an executable path containing spaces?

**Answer:** No. Use `& $exe @args` where appropriate.

### Exercise 5 — Python

**Question:** Which API should you use to call a native `.exe` with separate arguments?

**Answer:** `subprocess.run([exe, arg1, arg2], shell=False, ...)` or equivalent subprocess API.

### Exercise 6 — Windows Batch

**Question:** Does `shell=False` guarantee a `.cmd` file won't be parsed by CMD?

**Answer:** No. Batch files can still be interpreted by CMD on Windows per platform/runtime behavior.

### Exercise 7 — Node.js

**Question:** How does `exec(command)` differ from `spawn(file, args, {shell:false})`?

**Answer:** `exec` runs a command string via a shell; `spawn` invokes a direct native executable with separated `file` and `args`.

### Exercise 8 — .NET

**Question:** Why should you use `ProcessStartInfo.ArgumentList` in modern .NET?

**Answer:** It represents individual arguments without manually serializing an `Arguments` string concatenated from data.

### Exercise 9 — Java

**Question:** Use `new ProcessBuilder(exe, arg)` or `new ProcessBuilder("sh", "-c", exe + " " + arg)`?

**Answer:** Prefer the first for direct executables; the second introduces a shell layer parsing data.

### Exercise 10 — Go

**Question:** Does `exec.Command` automatically use a shell to interpret `|` and `&&`?

**Answer:** No. It creates processes/`argv` directly via API without parsing shell grammar.

### Exercise 11 — Quoting

**Question:** Is a shared `escapeShell` function for Bash, CMD, and PowerShell completely reliable?

**Answer:** No. Parsers, quoting, expansions, and number of parse passes differ.

### Exercise 12 — CMD `%`

**Question:** Why can `%NAME%` inside input change when passing through CMD?

**Answer:** CMD performs percent-variable expansion against the environment.

### Exercise 13 — PowerShell `--%`

**Question:** Does stop-parsing `--%` disable downstream CMD parsing?

**Answer:** No. It only alters part of PowerShell's own parsing in supported contexts.

### Exercise 14 — Option Injection

**Question:** Does using an `argv` array prevent a tool from treating `-help` as an option?

**Answer:** No. You need the CLI's contract, such as `--` if supported, value-taking options, or another API.

### Exercise 15 — Path Traversal

**Question:** Does setting `cwd` to the workspace prevent accessing `../private`?

**Answer:** No. `cwd` is not a sandbox; validate paths and enforce permissions.

### Exercise 16 — Static Shell Code

**Question:** In `sh -c 'printf "%s\n" "$1"' shell-name "$data"`, does shell source come from user data?

**Answer:** No, if the script string is kept static in code; `$data` is passed as a positional parameter and referenced quoted.

### Exercise 17 — `eval`

**Question:** Why is `eval "$userInput"` dangerous?

**Answer:** It turns a data string into shell code for the parser to execute.

### Exercise 18 — Data Files

**Question:** If you save JSON to a file and run `source file.json`, does JSON stay data?

**Answer:** No. `source` executes file contents as shell source; parse it with a JSON parser.

### Exercise 19 — `stdin`

**Question:** Is `stdin` always safe with every tool?

**Answer:** No. It stays safe across the shell boundary only when the executable treats `stdin` as data per protocol; a tool could still evaluate `stdin` as code.

### Exercise 20 — Allowlist

**Question:** Is a regex permitting alphanumeric executable names enough to prevent unauthorized commands?

**Answer:** No. Restrict **allowed capabilities** via an allowlist/enum and verify the executable.

### Exercise 21 — `PATH`

**Question:** Why is passing a short name `report-tool` still risky even when `argv` isn't shell-parsed?

**Answer:** The runtime/OS could resolve an unintended executable on `PATH`; control provenance and lookup.

### Exercise 22 — Secrets

**Question:** Should you print full `argv`/`env` when debugging a job holding tokens?

**Answer:** No. Logs can leak credentials; record only sanitized metadata.

### Exercise 23 — CI

**Question:** Can a branch name from a PR be concatenated into a shell deploy command?

**Answer:** No. Use data variables/`argv`, fixed actions, and strict CI privilege policies.

### Exercise 24 — Multi-Parser Chains

**Question:** When seeing `app → cmd /c → wrapper.cmd → call helper.cmd → tool.exe`, what should you do first?

**Answer:** Map every parsing layer, locate where data can turn into source, try calling the binary directly or via a separate data protocol, and verify `argv`/status end-to-end.

## 65. Safe Implementation Checklist

- [ ] Identified all untrusted input sources?
- [ ] Still treating DB, API, filename, and CI variable values as data?
- [ ] Identified the shell/command processor if any is involved?
- [ ] Checked whether **avoiding a shell altogether** is possible?
- [ ] Preferred dedicated APIs for file/text/network operations?
- [ ] Passed separate executable path and argument array?
- [ ] Avoided `shell=True` merely because a filename contains spaces?
- [ ] Avoided `Invoke-Expression`, `eval`, or dynamic `sh -c`?
- [ ] When a shell is required, kept the command template static and passed data separately?
- [ ] On Windows, distinguished `.exe` from `.bat`/`.cmd`?
- [ ] Avoided CMD percent/delayed expansion on arbitrary data?
- [ ] Avoided unnecessary nesting of `cmd /c` and `call`?
- [ ] Verified PowerShell version and native argument passing mode if relevant?
- [ ] Avoided treating `--%` as an "anti-injection switch"?
- [ ] Checked whether the target executable interprets arguments as code/queries?
- [ ] Checked option injection for arguments starting with `-` or `/`?
- [ ] Used `--` or contract-defined options where supported by the tool?
- [ ] Distinguished path traversal from shell injection?
- [ ] Verified workspace root, symlinks, and permissions?
- [ ] Prevented users from choosing arbitrary executable paths?
- [ ] Used an enum/allowlist for permitted operations?
- [ ] Controlled child `PATH`, `cwd`, and environment?
- [ ] Stripped untrusted environment variables such as preload/plugin flags?
- [ ] Minimized privileges and secrets granted to the child process?
- [ ] Kept secrets out of `argv`, logs, and `stdout` unless strictly required?
- [ ] Used `stdin`/data file protocols for large or multi-line inputs?
- [ ] Created temporary files only inside app-controlled directories?
- [ ] Handled spawn failures, exit codes, and timeouts distinctly?
- [ ] Defined `stdout`/`stderr` capture and output-size limits?
- [ ] Tested empty strings, whitespace, quotes, and harmless metacharacters?
- [ ] Tested Unicode and Windows backslashes/paths with spaces?
- [ ] Tested batch wrappers separately from native executables?
- [ ] Recorded actual final executable and received `argv`?
- [ ] Restricted CI permissions for data coming from external PRs?
- [ ] Prepared an architectural replacement if code/data separation cannot be guaranteed?

## 66. References

When implementing, verify against documentation for your **exact runtime, shell, and OS versions**:

1. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): argument lists, `shell`, Windows batch caveats, `cwd`/`env`, and status.
2. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `exec`, shell options, `.bat`/`.cmd` on Windows.
3. [Go documentation — `os/exec`](https://pkg.go.dev/os/exec): `exec.Command`, executable lookup, and environment.
4. [Java documentation — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): command list, directory, environment, and I/O.
5. [.NET documentation — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): `ArgumentList`, `Arguments`, `UseShellExecute`, process creation.
6. [PowerShell — `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): parsing, native command argument passing, and stop-parsing token.
7. [PowerShell — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): arguments, process startup, and exit codes.
8. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/d`, quote rules, and metacharacters.
9. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): tokenization, expansions, quoting, and command execution.
10. [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): principles for preventing command injection and controlling arguments.
11. [CWE-78 — Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html): command injection risk classification.
12. [CWE-88 — Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html): argument/option injection.

APIs and shells vary across Windows, Linux, macOS, runtime versions, native launchers, wrapper scripts, and target programs. Thus, **no single escaping trick or single test example proves safety for every system**. Design to explicit contracts, test at real boundaries, and enforce least privilege.

## 67. Summary

**Never concatenate untrusted data into command strings and hand them to a shell to execute.** A command string is **shell source code**, where spaces, quotes, `&`, `|`, `;`, `%`, `!`, redirection, and expansion turn data into syntax. This risk does not vanish merely because data came from a database, filename, CI variable, or was wrapped inside an outer shell's quotes.

When running external programs, separate **executable, individual arguments, `cwd`, `env`, and I/O**. Use Python `subprocess.run([...], shell=False)`, Node.js `spawn`/`execFile`, Go `exec.Command`, Java `ProcessBuilder`, .NET `ProcessStartInfo.ArgumentList`, or PowerShell `& $exe @args` as appropriate for your runtime. On Windows, remember `.bat`/`.cmd` files can still pass through the **CMD parser**, and wrappers may re-parse data via `%1`, `%*`, `call`, or delayed expansion.

Once the shell layer is removed, continue defending against **option injection, path traversal, authorization flaws, executable provenance, `PATH`/`env`/`cwd` tampering, secret leaks, and internal tool parsers**. For large or multi-line content, prefer APIs, data files, or `stdin` with clear protocols. When a shell is unavoidable, keep **code static and trusted**, pass data through an isolated channel, test boundary characters with harmless labs, and collect error statuses accurately. Separating **code and data** is the foundation of safe, testable, maintainable automation.
