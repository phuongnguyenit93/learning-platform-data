# Command Injection via Concatenated Strings and Multiple Parsing Layers

## 1. The Core Problem: When Data Is Turned into Command Syntax

An application needs to invoke an external tool to process a filename. The developer builds the command by concatenating strings:

```python
# UNSAFE EXAMPLE — do not use with real data.
# command = "file-tool --input " + filename
# subprocess.run(command, shell=True)
```

If `filename` comes from a user, an untrusted config file, API content, a Git branch name, or a CI variable, characters meaningful to the shell can turn a **data parameter** into **part of the program**. That is the essence of **command injection**.

The problem becomes harder when the same string passes through **multiple parsing layers**: the application concatenates text, the local shell parses it, Docker/SSH receives parameters, a shell inside the remote machine or container parses it again, and the target program parses options and paths on its own. Quoting that is valid at one layer may no longer hold at another.

In the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, we have needed to distinguish shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. In the **Security** chapter, this lesson applies those concepts to explain **why concatenating command strings is risky, how to identify code/data boundaries, and how to design safe, verifiable invocations** across Bash, PowerShell, CMD, application languages, Docker, SSH, and CI.

### 1.1. Learning Objectives

After studying this lesson, you will be able to:

- Explain what command injection is and how it differs from **option injection**, **path traversal**, or a simple syntax error.
- Identify **untrusted sources**, places where strings are concatenated, and parser layers authorized to turn text into commands.
- Distinguish **shell command strings**, **executable + argument lists**, **environment**, and **stdin**.
- Spot mistakes when using `eval`, `sh -c`, `bash -c`, `cmd /c`, `powershell -Command`, or APIs that launch a shell by default.
- Analyze command injection when data crosses **two or three shells** and intermediate formats such as YAML, JSON, Makefiles, and CI configurations.
- Use direct program invocation in Python, Node.js, .NET, and shell/PowerShell scripts whenever possible.
- Understand the limitations of `shlex.quote`, `--`, Bash quoting, PowerShell, and Windows native argument parsing.
- Design validation, least privilege, logging, timeouts, and evidence-backed testing without destructive side effects.

### 1.2. Three Decisive Questions

Before running a command constructed from external data, ask:

1. **Who created the data?** A user, a repository, an environment variable, a file written by another service, or a constant controlled by the application?
2. **Who parses it?** A shell, a programming language, an SSH/Docker client, a YAML/JSON processor, CMD/PowerShell, or the target CLI itself?
3. **Is the data placed into a syntax-building position or purely as an argument?** A path may contain spaces, quotes, or semicolons yet still must be handled as **a value**, not a new statement.

**The most important rule:** when you only need to invoke an executable with parameters, **pass the executable and arguments separately**, avoiding building a shell program through string concatenation. When a shell is truly required, keep the **shell code static and controlled**, passing data through separate parameters or streams.

## 2. The Parsing-Layer Model

A string can pass through several "readers". Each layer applies its own rules for quotes, escapes, expansion, and special characters.

```mermaid
flowchart TD
    A["Input data: path / branch / query"] --> B["Application constructs invocation structure"]
    B --> C{"Does the call build a shell command string?"}
    C -->|"No"| D["OS/runtime: executable + arguments"]
    C -->|"Yes"| E["Shell 1: parse quotes, expansion, operators"]
    E --> F{"Is there SSH/CI/Docker or another shell?"}
    F -->|"Yes"| G["Intermediate layer and shells 2, 3..."]
    F -->|"No"| D
    G --> D
    D --> H["Executable parses flags, paths, input"]
    H --> I["Action + stdout/stderr/exit status"]
```

### 2.1. A Parsing Layer Can Add Interpretation Power

An operating system does not automatically turn a `|` character inside an argument into a pipeline. The **shell** or a program executing it does. For example, with direct invocation:

```text
executable: /usr/bin/printf
argv[1]:    %s\n
argv[2]:    hello; another-command
```

The string `hello; another-command` is purely data if `printf` receives it as an ordinary argument. However, if a developer concatenates it into a `sh -c "..."` string, `;` can become a **command separator**.

### 2.2. Trust Boundaries Must Be Explicit

| Location | Example | Security question |
| --- | --- | --- |
| External input | Uploaded filename, branch name, query | Could it contain syntax-creating characters? |
| Shell command string | `"tool " + value` | Is it turning data into shell code? |
| Argument list | `["tool", value]` | Does it keep a single argument intact? |
| Environment | `APP_INPUT=value` | Does the tool read env as data or feed it to `eval`? |
| Configuration file | YAML/JSON/Makefile | Does it add interpolation or command evaluation? |
| Remote execution | SSH, Docker, CI runner | Does a remote shell parse it again? |
| CLI parser | `--input`, `--`, response files | Can a string starting with `-` change options? |
| Filesystem | path, symlink, mount | Does the path point outside the permitted area? |

Passing arguments properly **reduces shell injection risk**, but does not eliminate other risks: the executable might read out-of-scope files, execute plugins, overwrite paths on extraction, or open scripts based on passed options.

### 2.3. Parsing a String Is Not a Harmless Action

Depending on the shell, operators such as `;`, `&&`, `||`, `|`, `>`, `$()`, backticks, quotes, and line breaks can alter **program structure**. In CMD, `&`, `|`, `<`, `>`, `%VAR%`, and different escaping rules can have equivalent effects at the command-processor level.

For PowerShell, pipelines can pass **objects**, while quoting and variable expansion differ from Bash. You cannot take a "universal dangerous-characters list" and allow everything else without knowing which shell is parsing it.

### 2.4. The Word "Quote" Can Refer to Different Mechanisms

- **Quoting in Python/JavaScript/C# source:** only defines how the language constructs a *string object*.
- **Quoting in JSON/YAML:** helps parse the data format, without guaranteeing all bytes become a single argument at a later layer.
- **Host shell quoting:** protects a command line when a user types it in a terminal.
- **Remote shell quoting:** protects a script that SSH or a runtime sends to a remote interpreter.
- **Target program option/file parser quoting:** may have completely separate syntax.

Therefore, seeing two `"` marks around a variable in source code **does not prove** the application prevented command injection.

## 3. Basic Failure Mechanism: Concatenating Strings and Asking a Shell to Run Them

### 3.1. A Safe Example to Observe the Design Flaw

The snippet below only constructs a command to **print it**, without executing the concatenated string:

```python
user_text = "report one.txt; printf DEMO_MARKER"
command = "printf 'Input: %s\\n' " + user_text

print("Constructed shell program:", repr(command))
```

Seeing `;` appear **after a file value containing a space**, you can analyze that if this string were passed to `sh -c`, the shell could treat what follows as another statement. The exercise's goal is **identifying a broken boundary**, not performing a dangerous action.

Here the business meaning of the data is **a text value**. The program should have passed it as a single argument or sent it via stdin.

### 3.2. Why Is `shell=True` a Security Decision?

In Python:

```python
# DANGEROUS PATTERN if filename is untrusted:
# subprocess.run("file-tool --input " + filename, shell=True)
```

`shell=True` asks **a shell** to parse the command string. With directly concatenated data, the developer cannot guarantee `filename` acts solely as a path.

Direct invocation pattern:

```python
import subprocess

# "file-tool" is an example. Call only if the real executable is verified.
argv = ["/opt/trusted/bin/file-tool", "--input", filename]
# subprocess.run(argv, shell=False, check=True, timeout=10)
```

In this form, `filename` is passed as an individual argument element and does not automatically form shell operators. This syntax does not allow invoking arbitrary programs from arbitrary data: the executable path must still be controlled.

### 3.3. Shell Injection vs. a Valid Command with a Dangerous Option

Suppose there is no shell, yet the user-supplied argument is `--overwrite-all`. If the target CLI treats it as an **option**, behavior can change even without `;` or `$()`.

That is **option/argument injection**, distinct from shell injection. Handling it depends on the CLI contract: restrict allowed options, use `--` to end option parsing **if the tool supports it**, or pass the path through an input field guaranteed by the tool to be data.

### 3.4. Distinguishing Untrusted Content from Trusted Sources

It is not only text from "external customers" that can be risky:

- Git branch/tag names in a public repository.
- User-uploaded filenames or extracted archive files.
- CI environment variables set from a workflow.
- Commit messages/PR titles from contributors.
- Webhook payloads, CSVs, or JSON from third-party systems.
- Values read from config files modifiable by other users.

A program can inadvertently **elevate privileges** for such data when concatenating it into commands run by a service account, CI runner, or Docker daemon with high privileges.

## 4. Bash/POSIX Shell: Understanding Parse Order, Expansion, and Quoting

Quoting in a shell is not merely "wrapping text between two quotes". The shell has phases for reading syntax, parameter expansion, word splitting, globbing, and execution. Distinguishing **a variable expanded inside an already-parsed script** from **a new string fed into the shell to parse from scratch** is fundamental to avoiding false conclusions.

### 4.1. Proper Quoting Keeps a Single Argument Intact

```bash
#!/usr/bin/env bash

filename='My report; extra text.txt'
printf 'Input: <%s>\n' "$filename"
```

This is a safe example: `"$filename"` becomes **one argument**, even with spaces or `;`. In Bash, a `;` produced by **parameter expansion** does not automatically turn into a command-separating operator in the already-parsed statement.

**Common point of confusion:** a variable containing `;` **does not automatically cause command injection just by appearing in `"$variable"`**. Major risk arises when code **creates a new shell command to re-parse**, such as through `eval` or `sh -c` with a concatenated string.

### 4.2. Omitting Quotes Can Cause Word Splitting and Pathname Expansion

```bash
filename='My report.txt'

# AVOID: $filename may be split into multiple words.
# file-tool --input $filename

# BETTER: a single data argument.
# file-tool --input "$filename"
```

In a shell, an unquoted variable can undergo word splitting by `IFS` and pattern globbing. That can make the program receive the **wrong number of arguments**, or cause a value starting with `-` to be parsed by the CLI as an option.

Do not conclude that **word splitting** automatically **executes additional shell commands**; tokens produced by expansion are not automatically re-interpreted as shell operators. However, wrong arguments can still cause errors or unintended behavior in the target program.

### 4.3. `eval` Creates a New Parse Pass

```bash
#!/usr/bin/env bash

message='one; printf SECOND_MARKER'

# DO NOT EXECUTE:
# eval "printf 'Message: %s\n' $message"

# Replace with:
printf 'Message: %s\n' "$message"
```

`eval` takes the concatenated/expanded result and **re-parses it as shell source code**. At that point `;`, command substitution, redirections, or other operators can be processed in the **second parse pass**, even though they began as data.

Do not use `eval` to "fix" paths with spaces. If multiple arguments are needed, use a Bash array or positional parameters.

### 4.4. `bash -c` / `sh -c` Invokes a New Parser

A similar issue occurs when building a command string:

```bash
#!/usr/bin/env bash

user_text='demo; printf SECOND_MARKER'

# DO NOT RUN: the variable is concatenated into a new script for bash to parse.
# bash -c "printf 'Input: %s\n' $user_text"

# SAFE: fixed code, data passed via argv.
bash -c 'printf "Input: <%s>\n" "$1"' _ "$user_text"
```

In the safe version:

- `'printf ... "$1"'` is **fixed shell code** written by the developer.
- `_` is the `$0` value for the `bash -c` script.
- `"$user_text"` is passed by the outer shell as **one argument**.
- `"$1"` inside the inner shell remains data and does not execute the semicolon.

The same principle applies to `sh -c 'SCRIPT' NAME ARG1 ARG2`: the first argument after the script is `$0`, followed by `$1`, `$2`. This avoids dropping the first argument due to positional misunderstanding.

### 4.5. A Command Without a Shell Can Still Receive Special Characters

With:

```bash
printf '%s\n' 'x; y | z && $(command)'
```

single quotes are syntax of the **running shell** to form **one literal argument**. The `printf` program does not turn those characters into pipelines or command substitutions. When passing the same argument to an array-based process API, do not "copy the two quotes" into the string value.

For example, in Python:

```python
value = "x; y | z && $(command)"
argv = ["/usr/bin/printf", "%s\\n", value]
# Do not add shell-style quotes around value.
```

If you add `"'"+value+"'"` as data and invoke directly, the quotes become literal characters in the content received by the executable.

### 4.6. Bash Arrays Preserve Parameter Boundaries

```bash
#!/usr/bin/env bash
input='data with spaces.csv'
output='report;v2.json'

args=(--input "$input" --output "$output")

# Use only after verifying the executable.
# /opt/trusted/bin/converter "${args[@]}"

printf 'arg: <%s>\n' "${args[@]}"
```

Each element of `"${args[@]}"` is preserved as **a separate argument** when properly quoted. Do not use `${args[*]}` or `$args` casually to build "a command string".

If you need to forward the received arguments intact to another program:

```sh
#!/bin/sh
# When the actual program has been verified:
# exec /opt/trusted/bin/my-tool "$@"
```

POSIX `"$@"` preserves the exact count and boundaries of the arguments supplied by the caller.

### 4.7. Redirection/Pipelines Are Shell Code, Not Argument Data

The command:

```bash
printf '%s\n' "$input" > "$output_file"
```

has `>` **in fixed shell source code**, while `"$output_file"` is a path. This can be a valid pattern when the path is controlled, yet you must still verify:

- Is the path inside an allowed directory?
- Is the file a symlink or owned by someone else?
- Could the redirection overwrite an existing file?
- Under which user/privileges is the process running?

Proper quoting prevents **shell splitting**; it does not guarantee redirection cannot delete or overwrite unintended targets.

## 5. PowerShell: Expressions, Arguments, and Re-interpreting Strings

PowerShell has **command mode**, **expression mode**, the call operator `&`, string interpolation, and an object pipeline. These rules differ from Bash and CMD.

### 5.1. A String Variable Does Not Automatically Become a Statement

```powershell
$value = 'hello; Write-Output SECOND_MARKER'
Write-Output $value
```

This only writes the **string contents** to the Success stream. The `;` inside the string does not automatically create an additional PowerShell statement.

A buggy program instead does:

```powershell
$userInput = 'hello; Write-Output SECOND_MARKER'

# DO NOT RUN on untrusted data:
# Invoke-Expression ("Write-Output " + $userInput)
```

`Invoke-Expression` interprets a string as **PowerShell code**. That is the new parsing pass giving data a chance to become syntax.

### 5.2. Call Operator `&` Is Not `Invoke-Expression`

```powershell
$exe = 'whoami.exe'
& $exe
```

On Windows with `whoami.exe`, this runs the specified executable. `&` does not mean "read every character in a string and execute it as an entire PowerShell command line".

If you write:

```powershell
$wholeCommand = 'whoami.exe /user'
# & $wholeCommand
```

PowerShell may look for a command whose **name is the entire string including the space**, rather than parsing `/user` as an argument. Do not switch to `Invoke-Expression $wholeCommand` just to fix that error; keep **executable and arguments separate**.

### 5.3. Passing Arguments with Splatting

```powershell
$exe = 'whoami.exe'
$argv = @('/user')

& $exe @argv
$code = $LASTEXITCODE
Write-Output "Exit code: $code"
```

`@argv` splats array elements as arguments under PowerShell's rules. Remember that **PowerShell invoking a native executable on Windows** passes arguments down to the OS command line with version/setting-dependent rules; a native program with a non-standard parser may interpret quotes differently from the runtime.

Therefore, **splatting is a clear way to structure parameters**, not a certification that every Windows executable will parse arbitrary data identically to the POSIX `argv` model.

### 5.4. Expansion in PowerShell Strings and Quotes

```powershell
$name = 'team; Write-Output MARKER'

Write-Output "Value: $name"
Write-Output 'Value: $name'
```

Double-quoted strings normally expand `$name` into text contents; single-quoted strings keep `$name` literal. However, **a variable's content expanded inside a string does not automatically become new PowerShell source** without another parse/evaluation step.

Risk arises when the concatenated string is fed into:

- `Invoke-Expression`.
- `powershell -Command <string>` / `pwsh -Command <string>` built from data.
- `cmd /c <string>`.
- Another program designed to interpret scripts.

### 5.5. Native Process APIs and `Start-Process -ArgumentList`

`Start-Process` lets you launch an executable, though `-ArgumentList` requires attention to how arguments are joined/executed on Windows. Do not treat every way of passing an array to `Start-Process -ArgumentList` as guaranteeing perfect argument separation for every program receiving paths with quotes/spaces.

When argument boundary control via modern .NET APIs is needed, `System.Diagnostics.ProcessStartInfo.ArgumentList` with `UseShellExecute=false` can be used (and tested on the target program). The C#/.NET model is covered later.

### 5.6. `$LASTEXITCODE` and Failure to Launch

When invoking a native executable with `&`, save `$LASTEXITCODE` **immediately after the command** if you need its status. Do not rely on a stale status variable to report a call that failed **before the process was created**.

What text appears on stdout/stderr **does not determine** whether command injection occurred. You must inspect the **actual executed command**, actual arguments, and status/errors across layers.

### 5.7. When Execution Privileges Exceed the Data Source

A PowerShell script running as Administrator or a service account must not take user data and pass it to `Invoke-Expression`. Command injection there does not merely "print extra text" — it can execute with **the script's privileges**. Least privilege and direct invocation structure are two complementary defense layers.

## 6. CMD/Batch: Separators, Variable Expansion, and Re-parsing

On Windows, CMD uses different rules from Bash and PowerShell. `.bat`/`.cmd` batch files are interpreted by the command processor; some process APIs may route through CMD automatically when launching batch files on Windows.

### 6.1. Metacharacters Cannot Be Treated as Plain Characters

In a CMD command string, characters such as `&`, `|`, `<`, `>`, parentheses, and `^` escaping can carry syntactic meaning. `%VAR%` variables are expanded during CMD's parsing phase; with **delayed expansion**, `!VAR!` syntax introduces additional rules at execution time.

Flawed design example:

```bat
@echo off
rem DO NOT USE with untrusted input:
rem cmd /c "echo %UNTRUSTED_VALUE%"
```

The issue is not solved by "wrapping in double quotes once" without understanding which shell layer is parsing, how many expansions occur, and where the value is inserted.

### 6.2. `CALL` Can Cause a Line to Be Expanded Again

In CMD batch, `CALL` is not just calling a subroutine; it can involve an additional pass of command-line processing/expansion. When untrusted data can enter such constructs, boundaries between data characters and syntax require careful scrutiny.

**Never use `CALL` or `cmd /c` as a general trick to "run a command string containing spaces"**. When invoking `.exe` executables, prefer direct process-creation APIs; when batch execution is mandatory, examine CMD quoting rules separately and use a verified API/wrapper.

### 6.3. `%ERRORLEVEL%` Does Not Replace Execution Evaluation

CMD has status mechanisms like `ERRORLEVEL`, but the exit code of a batch wrapper or CMD process can differ from the status of the **first command** in a compound chain. If untrusted input enters a `cmd /c` string, a "success" status does not prove only the permitted command ran.

### 6.4. Defensive Principles on Windows

1. Never turn a command string concatenated from user input into `cmd /c`.
2. Prefer trusted executable paths and explicit argument APIs; never choose the executable from untrusted values.
3. Treat batch/CMD as **its own scripting language**; do not apply `shlex.quote` or Bash escaping.
4. Verify paths, user/workdir choices, file permissions, and launchers.
5. For data hard to pass on a command line, prefer a file/input protocol designed by the tool instead of nested CMD strings.

## 7. Process Invocation APIs: Prefer Separate Executable and Arguments

An application usually does not need a shell to call another tool. It needs to **launch a chosen executable**, pass arguments as data, set working directory/environment, and read stdout, stderr, and exit status. Many runtimes support that **without requiring you to build a shell program**.

### 7.1. Mental Comparison

| Representation | Purpose | Risk to check |
| --- | --- | --- |
| `"tool --input " + userValue` | Build a shell-like string | If passed through a shell, data can become syntax |
| `["tool", "--input", userValue]` | Call program with separate arguments | No implicit shell; still check CLI parser/paths |
| `["sh", "-c", fixedCode, "sh", userValue]` | Shell needed for **static** code | Data must go via positional parameters, never concatenated into `fixedCode` |
| Send data via stdin | Use tool's input protocol | Requires framing/EOF, security, and byte limits |
| Send data via environment | Configure runtime for tool | Not unconditionally safe; tool might still `eval` env |
| Controlled script file | Multi-step workflow | Script must be trusted, validate args, prevent tampering |

**No input-passing mechanism is unconditionally safe.** You must choose according to the tool's contract and process privileges.

### 7.2. Python: Use `subprocess.run` with an Argument List

A **working Python 3 example** requiring no third-party executable: the parent spawns a Python child to print back the exact arguments received.

```python
import subprocess
import sys

untrusted_text = "report A; printf SECOND_MARKER"
child = (
    "import json, sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

completed = subprocess.run(
    [sys.executable, "-c", child, untrusted_text],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="strict",
    check=True,
    timeout=5,
)

print(completed.stdout.strip())
```

Conceptual output:

```json
["report A; printf SECOND_MARKER"]
```

The child's `sys.argv[1:]` has **only one element**, and no second `printf` process was spawned by the parent. In the example, the Python string in `-c` is **static code written by the developer**, not built from user data.

`sys.executable` selects the exact interpreter running the parent; the example does not depend on a `python` name on `PATH`.

### 7.3. Python: `shell=False` Is the Default, Yet Target Still Matters

```python
import subprocess

def run_checked_tool(executable: str, source_path: str) -> None:
    subprocess.run(
        [executable, "--input", source_path],
        shell=False,
        check=True,
        timeout=30,
    )
```

This is an **illustrative function**, not an active tool call. It is only safe within scope:

- `executable` comes from an **allowlist or trusted path**; never let users pick arbitrary executables.
- The real tool supports `--input` with verified semantics.
- `source_path` is validated against filesystem and business boundaries.
- The caller handles `OSError` on spawn failure, `CalledProcessError` on nonzero child exit, and `TimeoutExpired` on timeout.

Never switch `shell=False` to `shell=True` to "fix" a path-with-spaces error.

### 7.4. When a Shell Is Needed, Python Can Still Pass Data as Arguments

```python
import subprocess
import sys

user_value = "hello; this stays data"
script = 'printf "Input: <%s>\\n" "$1"'

result = subprocess.run(
    ["/bin/sh", "-c", script, "sh", user_value],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    check=True,
    timeout=5,
)
print(result.stdout.strip())
```

This example targets POSIX systems **with `/bin/sh` and a standard `printf` shell builtin**. `script` contains no untrusted data; `user_value` is passed as `$1`.

This is **explicit shell invocation**, not a reason to use a shell just to print a value. List-based `subprocess` calling an executable directly remains preferred whenever shell syntax is not needed.

### 7.5. Be Careful with `shell=False` When Calling Batch on Windows

Windows `.bat`/`.cmd` files are **CMD scripts**, not native executables behaving like `.exe` binaries. Depending on Windows/runtime/process-creation mechanics, batch files can be executed through a shell/command processor even when the API appears not to enable a shell.

Therefore, **do not assume every `.bat` path avoids the CMD layer merely via `shell=False`**. For untrusted data:

1. Prefer invoking a true `.exe`/program with explicit argument APIs.
2. If calling batch is mandatory, use runtime/Windows-documented quoting and validation for **CMD**, testing special characters in the real environment.
3. Never concatenate arbitrary payloads into `cmd /c`.

Libraries may have to deal with Windows command-line string rules even when you pass an argument array. There is no single quote function suitable for every native parser.

## 8. Node.js, .NET, Go, Java: Identifying Which APIs Spawn a Shell

Languages differ mainly in API names, while the design principle stays identical: **never build a script string from user input just to invoke a binary**.

### 8.1. Node.js: `exec` vs. `spawn` and `execFile`

```javascript
const { spawn } = require('node:child_process');

const input = 'hello; printf SECOND_MARKER';
const childCode =
  "process.stdout.write(JSON.stringify(process.argv.slice(1)) + '\\n')";

const child = spawn(process.execPath, ['-e', childCode, input], {
  shell: false,
  stdio: ['ignore', 'pipe', 'pipe']
});

child.stdout.on('data', chunk => process.stdout.write(chunk));
child.stderr.on('data', chunk => process.stderr.write(chunk));
child.on('error', err => console.error('Spawn error:', err.message));
child.on('close', code => console.log('Exit:', code));
```

In modern Node, `process.execPath` is the parent's interpreter; `input` is passed as **one argument**, while `childCode` is static code. Ensure both stdout and stderr are drained so large outputs do not deadlock.

**Avoid:**

```javascript
// Never concatenate untrusted input into a shell command.
// exec('my-tool --input ' + input, callback);
```

`child_process.exec()` runs a **shell command string**; `spawn()` and `execFile()` are usually better fits when passing executable + arguments, though you must still mind the `shell` option, output buffers, errors, and Windows batch caveats.

### 8.2. Node.js: `shell: true` Changes the Boundary

In `spawn(command, args, {shell:true})`, the runtime asks a shell to handle the invocation. How arguments are quoted/joined through the shell depends on OS and version; never use this option with untrusted inputs without a genuine need and verified contract.

Do not confuse **a Node process receiving an argument containing `;`** with the shell executing an extra command; test both cases explicitly.

### 8.3. .NET/C#: `ProcessStartInfo.ArgumentList`

```csharp
using System;
using System.Diagnostics;

public static class Example
{
    public static int Run(string trustedExecutable, string userPath)
    {
        var info = new ProcessStartInfo
        {
            FileName = trustedExecutable,
            UseShellExecute = false,
            RedirectStandardInput = false
        };
        info.ArgumentList.Add("--input");
        info.ArgumentList.Add(userPath);

        using var child = Process.Start(info)
            ?? throw new InvalidOperationException("Process did not start.");
        child.WaitForExit();
        return child.ExitCode;
    }
}
```

This is an **illustrative function for modern .NET** featuring `ArgumentList`, without calling a specific executable. It keeps the argument list on the .NET API side rather than manually concatenating a command string.

**Windows boundary:** Windows Process Creation APIs pass a command line per OS rules; the runtime must serialize arguments and native executables may parse them using different rules. Thus you must **test with the actual target binary**, especially for arguments with quotes or backslashes.

**Do not use `ProcessStartInfo.Arguments = "--input " + userPath`** if you are manually building an error-prone string. `ArgumentList` makes intent much clearer.

### 8.4. Go: `exec.Command` Does Not Automatically Invoke a Shell

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    userValue := "report A; printf SECOND_MARKER"
    cmd := exec.Command("printf", "%s\n", userValue)
    cmd.Stdin = nil
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr
    if err := cmd.Run(); err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
}
```

Orientation example for environments with a `printf` executable and the Go toolchain. `exec.Command(name, args...)` does not execute shell operators like `|` or `;` inside `userValue`.

**Note:** the executable name `printf` is resolved via PATH/runtime rules; in high-trust environments, pick an absolute/allowlisted executable. On Windows, target programs still have their own command-line parsing; CMD/batch considerations still apply.

### 8.5. Java: `ProcessBuilder` Takes a List

```java
import java.util.List;

class Example {
    static ProcessBuilder buildCommand(String userPath) {
        return new ProcessBuilder(
            List.of("/opt/trusted/bin/tool", "--input", userPath)
        );
    }
}
```

`ProcessBuilder` expresses the executable and arguments as a list; it does not turn `;` in `userPath` into a shell command. This only illustrates configuration, without starting the process. Real systems must handle concurrent stdout/stderr draining, exit status, timeouts, and resource cleanup.

### 8.6. A Method for Choosing an API

Ask: "Do I truly need any shell operator?" If **no**, pick a direct process API. If **yes**, consider:

- Can the same task be performed using the language's filesystem, stream, or network APIs?
- Can you write a **static script** and pass arguments/input separately?
- If calling shell `-c`, is any data concatenated into the shell code?
- Will any downstream process parse the data again?

Never choose `shell=True` or `Invoke-Expression` simply because quoting arguments as a string feels tricky.

## 9. Multiple Parsing Layers: How Many Parsers Does a Value Cross?

A command typed in a terminal differs from one stored in JSON, injected into YAML, sent via SSH to another machine, and then executed in a container. When **each layer can re-interpret characters**, the risk is not just forgetting a quote in one place.

### 9.1. Diagram of a Three-Layer Chain

```mermaid
flowchart TD
    A["Data from request / CI / repository"] --> B["App builds value"]
    B --> C["Caller shell: quote/expansion"]
    C --> D["CLI client: SSH/Docker/CI"]
    D --> E["Command string sent to remote environment"]
    E --> F["Remote shell: parsed again"]
    F --> G["Executable: parse options/paths"]
    G --> H["Filesystem/network/execution privileges"]
```

**Common boundary mistake:** a string quoted properly for the local shell is passed through an API that builds a **remote shell command string**, causing the remote layer to re-parse it.

### 9.2. Count Parsing Layers Before Designing Quoting

| Path | Layers that may parse as code |
| --- | --- |
| Python `subprocess.run([exe,arg])` | Usually no implicit shell, but target CLI parses arguments |
| Bash `tool "$arg"` | Host Bash parses static source; quoted arg is not re-parsed |
| Bash `sh -c "...$arg..."` | Host Bash + child shell parsing a new script string |
| Python `shell=True` | Shell invoked by runtime and possibly other CLI/parsers |
| SSH from terminal | Local shell + SSH interface + remote command shell |
| `docker exec ... sh -c ...` | Host shell (if any) + Docker client + container shell |
| YAML CI `run: ...` | Interpolation/template + runner shell + invoked CLI |
| Compose `command` | Compose interpolation + runtime argv + shell only when requested |
| PowerShell calling `cmd /c` | PowerShell parser + CMD parser |
| Batch using `CALL` | CMD parser plus possible extra expansion passes |

A data parser like YAML **is not a shell**, yet if it performs **template interpolation** before a script is written out, input can alter the **source code** at the subsequent shell layer.

### 9.3. Quoting at an Earlier Layer Can Be Stripped Before the Next Layer

For example, host Bash reads:

```bash
printf '%s\n' "one two"
```

The `"` marks belong to host Bash syntax and normally **are not present in the argument bytes** received by the executable. If that executable is a client that builds a **script string** and sends it to a remote shell, you cannot assume the original quotes automatically appear at the remote shell.

Therefore, **"I used quotes in my terminal" is never sufficient proof** of safety at downstream layers.

### 9.4. Do Not "Escape Everything" with One Generic Function

A quote function valid for POSIX shells may not suit PowerShell/CMD. Escaping valid for JSON does not solve shell injection. URL encoding for URLs does not make shell commands safe; HTML escaping for HTML does not either.

Instead of triple-quoting a string, **reduce the number of parse passes**:

- Pass arguments as lists in APIs that support them.
- Send data over stdin/pipes with a clear protocol.
- Keep static scripts at the destination, passing input only via data channels.
- Avoid building scripts from YAML expressions containing external content.

### 9.5. Data from One Parser Can Alter the Meaning of Another Parser

For example, a JSON file contains a string:

```json
{"filename":"Report A; B.csv"}
```

The JSON parser only turns the JSON into the string value `Report A; B.csv`. If the application then concatenates that string into `sh -c`, **JSON validity does not protect** the shell layer. Structural validation and the code/data boundary are two distinct requirements.

## 10. SSH: Caller Shell and Remote Shell

SSH is a classic example where users believe they quoted properly on their own machine while **the remote side can still parse the command string**.

### 10.1. Remote Commands Can Pass Through a Remote Shell

OpenSSH invocations like:

```bash
ssh known-host 'printf "Remote command\n"'
```

are sent by the client as a **remote command**, and the server may ask the user's login shell/command interpreter to execute it. Exact behavior depends on the SSH client/server, account configuration, forced commands, and OS.

**Do not treat `ssh host command arg1 arg2` as a safe-by-default argv-to-remote-process API.** Common SSH CLIs can assemble remote command arguments into a single string for the remote shell, meaning original boundaries may not be preserved.

### 10.2. Concatenating a User Path into a Remote Command Is Dangerous

```bash
remote_path='report A; printf SECOND_MARKER'

# DO NOT RUN: remote_path can become syntax when the remote shell parses it.
# ssh known-host "cat $remote_path"
```

Even if you quote it to get past the **local** shell, the **remote** shell may not receive the intended boundaries. The bug lies in concatenating data into **remote shell code**.

### 10.3. Sending Data via stdin Through a Fixed Remote Command

When the remote tool accepts data from stdin, you can use:

```bash
value='report A; printf SECOND_MARKER'

# Run only when permitted to connect to the verified host.
# printf '%s\n' "$value" | ssh known-host 'cat'
```

In this example:

- `printf` on the caller machine creates a **data stream** from `value`.
- The remote command `cat` is **constant**, containing no untrusted values.
- The remote shell (if used) only has to parse **fixed command code**.
- Data does not turn into a script just because it contains a semicolon.

This is a conceptual illustration, not encouragement to send sensitive data to unverified hosts. Always verify **SSH host identity, least-privilege accounts, timeouts, stdin framing, and transport errors**.

### 10.4. Script from stdin and Data from stdin Can Conflict

A pattern such as:

```bash
ssh known-host 'sh -s' < trusted-script.sh
```

tells the remote shell to **read the script from stdin**. If you also want to send data over stdin, you need a separate protocol, a designed argument channel, or a second file/stream. Do not assume stdin can carry both shell code and arbitrary binary data without framing.

When user data is involved, place the **controlled script on the target machine**, then stream data over stdin to a fixed command or remote API with a clear contract. Critical data may require length prefixes/checksums.

### 10.5. SSH from Windows/PowerShell Differs from SSH from Bash

If you type `ssh` from PowerShell, **PowerShell** is the first parser, not Bash. Single quotes, double quotes, and native argument passing follow PowerShell rules. On the remote Linux side, it may be `sh`/Bash. On a remote Windows side, it may be yet another shell.

Never copy an "SSH escape snippet" verbatim from Bash to PowerShell and assume it still works. Minimize parse passes and test each **local shell / remote shell** pair individually.

### 10.6. SSH Errors Are Not Always the Remote Tool's Exit Code

The SSH client can fail due to authentication failure, wrong host key, network drop, or inability to launch the remote command. An `ssh` exit code caused by a **transport error** does not prove the remote executable ran and returned that code.

If the task has side effects, do not blindly auto-retry after a dropped connection. Verify remote state via job IDs, checkpoints, or idempotent mechanisms.

## 11. Docker/Containers: Shells Can Sit on the Host, Inside the Container, or Both

Docker CLI typically receives a command and arguments, yet **the host terminal shell** can still process syntax before the client runs. If you use `sh -c` inside the container, an extra container shell parse pass is added.

### 11.1. Invoking an Executable Directly in a Container

```bash
# Example on a Bash host, using a running trusted container.
docker exec demo-container printf '%s\n' 'A; printf SECOND_MARKER'
```

Host Bash builds arguments per its quoting; Docker asks to run `printf` with the argument containing `;`. If `printf` is present in the container, it prints the text; **no container shell executes what follows**.

Do not run this on unauthorized production containers; `demo-container` is an illustrative name.

### 11.2. Adding `sh -c` Creates Another Parser

```bash
# Unsafe if user text is concatenated directly:
# docker exec demo-container sh -c "printf '%s\n' $user_text"

# Safer: fixed script, input into $1.
docker exec demo-container sh -c \
  'printf "Input: <%s>\n" "$1"' sh "$user_text"
```

The safer form keeps `user_text` as an **argument** to the shell invoked inside the container. This is still a shell running a **fixed script**, never building shell code from input.

### 11.3. A Pipe on the Host Is Not a Pipe Inside the Container

```bash
docker exec demo-container cat /app/log.txt | grep WARNING
```

On a Bash host, `grep` runs **on the host** reading `docker exec`'s stdout. If you run:

```bash
docker exec demo-container sh -c 'cat /app/log.txt | grep WARNING'
```

then both `cat` and `grep` are invoked by the shell **inside the container** (if available). The difference affects execution location, privileges, environment variables, locale, exit codes, and injection surfaces.

### 11.4. Dockerfile Shell Form vs. Exec Form

```dockerfile
# Shell form, shell parsing occurs:
RUN echo "build" && mkdir -p /opt/demo

# Exec form, no shell added by default:
CMD ["/usr/local/bin/server", "--port", "8080"]
```

`RUN` is a build step, while `CMD` is the runtime default. Do not assume shell form and exec form differ only in JSON notation: they affect expansion, arguments, PID 1, and signal handling.

### 11.5. Compose Interpolation and Kubernetes Substitution Are Separate Layers

Compose can interpolate `$VAR` / `${VAR}` in configuration before creating containers; to keep `$` for the container shell to expand, Compose typically supports `$$` escaping. Kubernetes has its own `$(VAR_NAME)` mechanism in command/args per the Pod spec.

Those syntaxes **are not identical**, and neither implies every string command automatically has a shell. If an untrusted value is interpolated into a **script string** rather than an **argument/env value**, the injection boundary reappears at the next layer.

### 11.6. Images Without a Shell

Distroless/scratch images do not contain `/bin/sh`. `sh -c` will simply fail; the runtime does not "create a shell" for you. If a task only needs the main executable, exec form both reduces parsing layers and fits minimal images.

**Never install a shell into a production image just to make a concatenated command string work.** Choose direct invocation, proper logs, and diagnostics instead.

## 12. CI/CD and YAML: Template Interpolation Before the Shell Runs

CI workflows commonly have a **template/interpolation engine** layer, after which the runner writes out a **shell script** and executes it. When untrusted data is interpolated **directly into script source**, it can create command injection even if the author never wrote `eval` in the script.

### 12.1. A Pipeline Has Many Untrusted Sources

Common sources in CI include:

- Branch names, tag names, commit messages.
- Pull request titles or bodies.
- Workflow inputs passed by callers.
- Values in files modified by contributors.
- Webhook variables or build metadata.

Runners may hold **credentials, artifact write access, deploy permissions, or registry access**. If a workflow takes text from those sources and embeds it into high-privilege code, the risk goes far beyond printing an extra log line.

### 12.2. Direct Interpolation into `run:` Can Alter Source Code

Consider a GitHub Actions-style configuration for **risk analysis**, not as a recommended workflow:

```yaml
# DO NOT USE: a PR value is injected straight into shell source.
steps:
  - name: Unsafe illustration
    run: |
      printf '%s\n' "${{ github.event.pull_request.title }}"
```

In systems with such expression syntax, `title` can be interpolated **before the runner shell parses the script**. If the value contains quotes, newlines, or meaningful syntax, the shell source changes. Seeing double quotes in YAML is no proof that the input is properly quoted at **shell runtime**.

Never place untrusted input directly in positions that form **shell source**, command names, option flags, interpreter selectors, or privileged file paths without an explicit control design.

### 12.3. Pass Data via Environment Instead of Script Source

A safer direction for the **shell code boundary**:

```yaml
steps:
  - name: Safer handling of PR title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      printf 'PR title: <%s>\n' "$PR_TITLE"
```

Idea:

1. The expression engine populates an **environment variable** of the process per runner mechanics.
2. The shell script is **reviewed static source**.
3. `"$PR_TITLE"` is used as **one argument**, never re-parsed into shell operators.

**Limitation:** environment does not automatically protect secrets; data can still contain control characters causing log injection, or become dangerous again if fed into `eval`/`bash -c`. Validation and safe display handling are still needed.

### 12.4. This Is Not the Syntax of Every CI System

`${{ ... }}` expressions illustrate one specific workflow engine. GitLab CI, Azure Pipelines, Jenkins, CircleCI, GitHub Actions, and others have **different interpolation/escaping phases**. Read your runner's exact contract and distinguish:

- Variables substituted by the engine **before generating the script**.
- Environment variables expanded by the shell **when the script runs**.
- Variables read by the target tool **after receiving argv/env**.

Do not assume "the config uses YAML" means those systems share the same protection model.

### 12.5. Makefiles and Indirect Commands

Makefiles have **make variables**, recipe lines typically executed by a shell, and distinct expansion passes under Make syntax/implementations.

Risky example:

```makefile
# Do not use with untrusted INPUT.
# report:
# 	tool --input $(INPUT)
```

When `$(INPUT)` is inserted into **recipe text before shell parsing**, a value containing shell syntax can alter the recipe. Use an argument list inside a safe script or pass data via environment/stdin to fixed code; if quoting is unavoidable, understand both the Make and shell layers, not JSON-style quoting.

### 12.6. Template Engines Are Not Authentication Mechanisms

Once a value has been rendered into a script, it is very hard to tell **which parts were developer-authored code** and **which parts came from user data** merely by looking at command-line text.

Defensive practices:

- Only allow templates to substitute **data positions**, never shell code.
- Keep scripts separate, code-reviewed, and accepting passed arguments/env.
- Restrict permissions on workflows triggered by untrusted PRs.
- Never supply secrets to jobs where contributors can freely modify executed code.
- Separate untrusted build/test steps from high-privilege deploy/release stages.

### 12.7. Pipeline Exit Code Does Not Prove the Script Did Only One Thing

A shell script can run several commands and exit 0 at the end. Therefore, a workflow exiting 0 does not prove user input was treated purely as data. During review, inspect **data provenance, command construction, and parser layers**, not just a "success" log.

## 13. Option Injection Can Still Happen Without Shell Injection

Moving to exec/argv is a major improvement, yet **the target executable still has its own parser**.

### 13.1. When Data Starts with a Hyphen

Suppose an application runs a command with a filename:

```text
executable: /usr/bin/my-tool
arguments:
  - --input
  - -dangerous-flag
```

Depending on the CLI parser, `-dangerous-flag` may be treated as an option or as the value of `--input`. There is no universal rule; read each tool's documentation.

**Mitigations:**

- Let users pick a **field value**, not arbitrary options.
- Validate input syntax and ranges.
- Use option syntax binding the value to the option name if supported by the tool.
- Use the `--` marker to end option parsing if supported by the tool.
- For file operations, consider supplying a **full path resolved within an allowed directory**.

### 13.2. `--` Is Not a Universal Shield

Many POSIX tools honor `--` to terminate options, yet some programs:

- Do not support `--`.
- Have subcommands requiring the marker in a specific position.
- Parse options with a custom parser.
- Interpret arguments as **patterns or languages** (regex, sed programs, scripts).

Thus `--` helps reduce option injection **for the right tool and position**, but does not automatically make every value safe.

### 13.3. Pattern Injection and CLI Sub-Languages

An argument can be a **regular expression**, SQL fragment, template, `find -exec` expression, shell expression, or data-processor code. When user input is passed as an argument to a tool, a **second language inside the tool** may exist.

Example:

```python
# Conceptual model only — check the tool's parser documentation.
argv = ["/opt/trusted/bin/search-tool", "--pattern", user_pattern]
```

This avoids implicit shell injection, yet if the tool interprets `--pattern` as regex, `user_pattern` can alter pattern semantics or consume excessive resources via complex regexes. Cap length/complexity and use literal-search mode when business logic only needs substring matching.

### 13.4. Path Traversal Is Another Boundary

If a user can supply `../../secret.txt` and the app invokes `cat` directly, shell injection may **not occur** while **data is still read outside the permitted area**.

To handle paths:

1. Define the allowed root directory.
2. Resolve/canonicalize the path via appropriate filesystem APIs.
3. Verify the resolved path stays inside the root under **OS path rules**.
4. Account for symlinks/junctions, permissions, races, and subsequent file operations.
5. Use file-descriptor-based APIs or safe primitives when the threat model includes concurrent path tampering.

Never use a naive `startswith("/safe/root")` to decide boundaries if `/safe/root-other` shares the same prefix. Compare **path components** or use proper containment APIs.

### 13.5. Filenames Containing Newlines or Control Characters

A Unix filename can contain newlines, tabs, or non-printable characters (anything except NUL and `/` within a path component). If a script runs:

```bash
for x in $(ls); do
    printf 'file: %s\n' "$x"
done
```

this pattern is **fragile** against whitespace/newlines. Avoid parsing `ls` output to obtain a file list; use quoted globs, `find -print0` with a NUL-aware reader, or the application language's directory traversal API.

This issue may not inject extra shell commands, yet it breaks **data boundaries** and can act on the wrong files.

### 13.6. Command Injection Differs from Leaking Secrets in Logs

Even when input is passed purely as an argument, logging `argv` verbatim can leak tokens, sensitive filenames, or user data. A program can also print input containing newlines/ANSI escapes to cause **log injection**.

Bound and structure logs with redaction, and never trust data merely because it came from a process launched in exec form.

## 14. When a Shell Is Unavoidable: Risk-Reduction Process

Some tasks genuinely require a shell: multi-process pipelines, complex redirections, built-ins, loops, conditionals, or scripts supported by existing tooling. The goal then is to **keep shell code static, isolate data, and minimize privileges**.

### 14.1. Write a Static Script, Do Not Build Source Code as a String

POSIX shell example:

```sh
#!/bin/sh
set -eu

input_path=$1
output_path=$2

# Shell code is static. Paths are passed as arguments.
printf 'Input: <%s>\n' "$input_path"
printf 'Output: <%s>\n' "$output_path"
```

What is right here:

- Script source does not contain user data **concatenated before parsing**.
- `$1` and `$2` are positional parameters.
- Variables are quoted when passed as arguments.

What is **not** automatically guaranteed:

- That `input_path` lies inside a permitted directory.
- That no symlink leads outside.
- That the user did not select a dangerous option of an invoked tool.
- That the target directory has proper permissions and is not overwritten improperly.

### 14.2. Invoke the Script Using an Argument List

In Python, if the script file has been deployed and verified:

```python
import subprocess

subprocess.run(
    ["/bin/sh", "/opt/trusted/scripts/run-job.sh", user_input, output_path],
    stdin=subprocess.DEVNULL,
    check=True,
    timeout=30,
)
```

Only run if the script/path/arguments actually exist and are permitted. This call tells `/bin/sh` to execute a **static script file**, while the two data values are passed as `$1` and `$2`.

If the script file can be modified by untrusted users, avoiding command-string concatenation is **not enough**: the script itself is untrusted. Verify ownership, permissions, and release workflow.

### 14.3. Use `sh -c` with Positional Parameters

When there is no script file:

```python
import subprocess

fixed_script = 'printf "Value: <%s>\\n" "$1"'
subprocess.run(
    ["/bin/sh", "-c", fixed_script, "sh", untrusted_value],
    check=True,
    timeout=5,
)
```

Here **do not** write:

```python
# UNSAFE if untrusted_value is external data:
# fixed_script = "printf 'Value: %s\\n' " + untrusted_value
```

Separation between **data in argv** and **source code in the script string** is the primary control, not "escaping every suspicious character".

### 14.4. Set Timeouts and Output Limits

Even a static command can:

- Hang waiting for stdin/TTY.
- Emit unbounded output.
- Write huge files or spawn child processes.
- Block when the parent fails to read stderr.

The caller must **drain stdout/stderr concurrently** when piping, bound memory/disk, set timeouts/cancellation, and clean up process groups/trees per platform. Preventing command injection does not automatically prevent **denial-of-service from resource consumption**.

### 14.5. Do Not Rely on `set -e` and `pipefail` to Solve Injection

`set -e`, `set -u`, and `pipefail` in Bash help catch certain shell errors, yet they **do not change the code/data boundary** when using `eval` or concatenated `sh -c`.

Conversely, a shell returning exit 0 does not prove no unintended command ran. In security reviews, prioritize inspecting **how the command is built**, not just status codes.

### 14.6. Least Privilege Is an Additional Layer of Defense

A script vulnerable to injection running as root/Administrator or a deploy-capable service account has far greater blast radius than the same script in a constrained sandbox.

Recommendations:

- Run the process under an account with **only the required permissions**.
- Mount/grant access only to truly needed data.
- Disable arbitrary command execution if the business API does not require it.
- Enforce an appropriate network egress policy.
- Never grant Docker socket or cluster credentials to code handling untrusted input.

Least privilege **reduces damage**, never excuses leaving command injection unfixed.

## 15. Quoting Libraries: Use Within Scope, Do Not Invent Universal Escaping

Some libraries offer shell-quoting helpers. They help in specific situations, yet you must distinguish **quoting one argument for a known shell** from **securing a multi-layer pipeline**.

### 15.1. Python `shlex.quote` Is for POSIX Shells

```python
import shlex

value = "report A; B.csv"
print(shlex.quote(value))
```

The output is a string quoted to serve as **one token in POSIX shell syntax**. However:

- Never use `shlex.quote` for CMD/PowerShell because their syntax differs.
- Never use it as JSON/YAML/SQL/HTML escaping.
- Never assume one pass of quoting stays safe across **two shells**.
- If an executable can receive `argv` directly, **you do not need quoting to build shell source**.

### 15.2. One POSIX Quote Pass Does Not Guarantee Safety Over SSH

An example not to follow:

```python
# Illustrates an anti-pattern only, do not execute.
# command = "ssh " + hostname + " 'cat " + shlex.quote(remote_path) + "'"
```

This raises at least five questions:

1. Is `hostname` a trusted host and treated properly as an argument rather than an option?
2. Does the string pass through a **local shell** too?
3. How does POSIX quoting interact with an enclosing pair of local quotes?
4. How do the SSH client/server assemble the remote command into a script?
5. Does the remote account use a POSIX shell or something else?

**A single `shlex.quote(remote_path)` does not answer all five questions.** Reduce layers using a stdin protocol, a fixed script on the remote host, or a remote API with an explicit contract.

### 15.3. Double Quotes Do Not Prevent Command Substitution Written in Source

Shell source example:

```sh
printf '%s\n' "$(printf 'inner value')"
```

Command substitution `$(...)` is in the **shell's source code**, even inside double quotes. The shell executes the substitution before running the outer `printf`.

By contrast:

```sh
value='$(printf inner)'
printf '%s\n' "$value"
```

Here `$(printf inner)` **comes from a variable**, not shell syntax on the second source line, so it prints literally.

This clearly illustrates why **parse/expansion order** matters more than counting quote characters.

### 15.4. Generating Scripts from Templates Is a Risky Decision

A program constructing:

```text
script = "echo 'User: " + userValue + "'"
```

looks like it quoted the data, yet `userValue` can contain quote characters or newlines affecting script structure. Instead of trying to write an escaper for every edge case, use:

```sh
printf 'User: <%s>\n' "$1"
```

and pass the value as a separate argument. If data is very large or binary, stdin or a properly permissioned file is even clearer.

### 15.5. Do Not Double-Quote Data Before Passing It to an argv API

Another common mistake:

```python
filename = "My file.txt"
bad_argument = '"' + filename + '"'
argv = ["/opt/trusted/bin/tool", "--input", bad_argument]
```

With an array-based process API, if you manually add `"` characters around the string, the executable may receive **actual quote characters** inside the argument content. Do not mix **representation in a shell script** with **string values in an API**.

### 15.6. Proper Escaping Does Not Equal Proper Access Rights

A perfectly quoted filename can still be `../../private/key` or an out-of-root symlink. A URL with no shell operators can still point to an internal system the application should not reach. Do not reduce a security flaw to "just add quotes".

## 16. From Validation to Least-Privilege Execution

Good validation starts from **business requirements**, not a metacharacter blacklist. If users may only choose `format = json | csv`, never accept an **arbitrary command string** and try to quote it.

### 16.1. Allowlist Meaningful Values

Suppose an application allows only two report formats:

```python
from enum import Enum

class ExportFormat(str, Enum):
    JSON = "json"
    CSV = "csv"

def format_flag(value: str) -> str:
    allowed = {item.value for item in ExportFormat}
    if value not in allowed:
        raise ValueError("Unsupported export format")
    return value

# After validation:
# argv = [TRUSTED_EXE, "--format", format_flag(user_format)]
```

For a two-state business field, there is no reason to accept an "arbitrary command string" describing the format.

### 16.2. Filenames Can Be Valid Even with Special Characters

Not every filename containing spaces, `&`, or `;` should be forbidden. In a file-management app, `Team A & B.csv` may be completely legitimate.

The preferred solution is **keeping data as arguments**, restricting root paths/permissions, and handling how the executable parses options. Rejecting all special characters hurts UX without fixing the architectural flaw of **putting data into shell code**.

### 16.3. Canonicalization Must Match the Operating System

POSIX uses `/` as the path separator; Windows has drive letters, UNC paths, `\`, junctions/reparse points, and different case-sensitivity rules. If path-handling code written for Linux runs in a Windows container or over a remote mount, faulty normalization can allow root bypass.

Never enforce containment via naive string concatenation. Use platform-appropriate path/filesystem libraries and account for races between check and open.

### 16.4. ID Parameters Are Better Than Arbitrary Path Parameters

If an API only needs to "export report for project 42", use:

```text
request: { "project_id": 42, "format": "csv" }
```

The server maps `project_id` to a directory/file per policy, instead of letting the user send:

```text
request: { "command": "report-tool --dir ... " }
```

Designing APIs around **business intent** mitigates shell injection, path traversal, and out-of-scope execution at once.

### 16.5. Choosing the Executable Is a Privileged Decision

The call:

```python
subprocess.run([user_executable, "--input", user_value])
```

has no shell injection if `user_value` is a single argument, yet if `user_executable` is user-chosen, the user can request running **any executable** permitted by the service account.

Therefore **never expose a "run any command" API** to untrusted input; executables and sensitive flags must come from an approved set.

### 16.6. PATH Lookup Can Be Controlled

If a script calls `tool` by short name and `PATH` contains a directory writable by untrusted parties, the system can launch a different file of the same name. This is **executable hijacking / path search risk**, requiring no shell injection characters.

Reduce risk with:

- Absolute paths to trusted executables.
- Minimal `PATH`, never prioritizing directories writable by other users.
- File/directory permissions and version/signature/checksum checks per policy.
- Avoiding untrusted working directories when launchers perform CWD-related executable lookups.

### 16.7. Inherited Environment Can Alter Tool Behavior

An executable inherits the environment provided by its parent. Some tools read variables affecting search paths, plugin loading, config files, interpreter startup, or network proxies. Thus even a proper `argv` call can behave unexpectedly if the environment is controlled.

In high-privilege jobs, define the required environment explicitly, strip unwanted variables, and avoid inheriting unrelated secrets. At the same time, **do not mistake clearing the environment for disabling all config loading**: tools can still read system or user config files.

### 16.8. Validation Does Not Replace OS Access Controls

Even with valid input, a file can change between check and use (*TOCTOU*). When a security boundary depends on files/paths, use file handles/descriptors, no-follow flags or appropriate APIs, and filesystem permissions. A string check saying "inside directory A" does not lock the underlying object there.

## 17. How to Audit a Flow for Command Injection Risk

Security reviews should follow **data flow**, not merely search source code for `;`. Some serious bugs reside only in YAML/Makefile configs or in helper functions called from multiple sites.

### 17.1. Trace Source → Transformation → Sink

Three components:

- **Source:** where external data enters (HTTP request, file upload, branch name, env var, CI expression, DB field).
- **Transformation:** trimming, encoding, decoding, concatenation, templating, URL/JSON parsing, shell-quoting, replacement, or path normalization.
- **Sink:** where syntax can be executed or tool behavior altered, such as `eval`, `sh -c`, `cmd /c`, `Invoke-Expression`, `subprocess(..., shell=True)`, or critical executable options.

Example graph:

```mermaid
flowchart TD
    A["Untrusted source: filename"] --> B["Sanitize/concat"]
    B --> C{"Where does data go?"}
    C -->|"argv / stdin / env"| D["Data value"]
    C -->|"script string"| E["Shell parser"]
    E --> F["Risk of turning data into code"]
    D --> G["Executable's parser and filesystem permissions"]
    G --> H["Check options/paths/quotas"]
    F --> I["Redesign to static code + separate data"]
```

Note: **switching to argv** solves data being interpreted by an **implicit shell**, yet the path through the executable's own parser still needs review.

### 17.2. Notable Sinks

| Context | API/syntax to inspect | Review question |
| --- | --- | --- |
| POSIX/Bash | `eval`, `sh -c`, `bash -c` | Is shell script concatenated from input? |
| Python | `shell=True`, `os.system` | Is a command string passed through a shell? |
| Node.js | `exec`, `spawn(...,{shell:true})` | Can data become shell source? |
| PowerShell | `Invoke-Expression`, `-Command` | Is a data string parsed as PowerShell code? |
| CMD/batch | `cmd /c`, `CALL`, batch variables | Are extra parse/expansion passes added? |
| Java/.NET | Shell wrapper added to `ProcessBuilder`/`ProcessStartInfo` | Does the final API run a shell or an executable? |
| SSH | Remote command string | Does the remote shell re-parse input? |
| Docker | `sh -c` in `docker exec` or Dockerfile shell form | Are command and data in one string? |
| CI/YAML | Expressions interpolated into `run` scripts | Does the template insert data into source code? |
| Makefile | Make variables interpolated into recipes | Does the shell receive Make data as syntax? |

Not **every** use of these APIs constitutes injection. For example, `sh -c 'printf "%s\n" "$1"' sh "$value"` has **static** shell code and a separate value; review should check **whether data enters the code string**, rather than banning `sh -c` everywhere.

### 17.3. Common Code Smells

- A helper function named `escapeShell(value)` shared across Bash, CMD, PowerShell, SSH, and Docker.
- A string `"tool " + fileName` passed to `shell=True`.
- `eval`/`Invoke-Expression` added after hitting an argument-quoting error.
- Filenames or PR titles inserted directly into CI `run:` blocks.
- `ssh host "command " + value` or `docker exec container sh -c "command " + value`.
- An argument array turned into one string with `join(" ")`.
- Manual quotes added around a user path before passing it to an argument-list API.
- Selecting the executable name from request data.
- Scripts calling `chmod 777` or running as root to "avoid permission errors" instead of diagnosing root cause.
- Tests running only with `hello.txt`, never testing spaces, quotes, newlines, or leading hyphens.

### 17.4. How to Write Fix Recommendations

Instead of writing "block semicolons", specify:

1. Which field is the **untrusted input**?
2. Which parser does the **sink** use, and at which layer?
3. How was the **data boundary broken** (concatenation, templating, or API choice)?
4. Can the **command string be replaced with executable + argv**?
5. If a shell is required, can **source remain static with data passed via positional arguments/stdin**?
6. What remaining risks exist around **option injection, paths, binary identity, privileges, output, and retries**?
7. Which test proves the input stays **one data argument**?

Reviews add real value when they resolve the **architectural root cause** instead of proposing a short blacklist.

### 17.5. Testing Must Control Side Effects

To test for command injection, **you do not need commands that delete files, fetch code, or touch the network**. You can use:

- Harmless marker text such as `SECOND_MARKER`.
- A demo executable that only **prints JSON of the received argument list**.
- A fixed script that only prints `$0`, `$1`, `$2`.
- Comparing stdout/stderr/exit status of a demo parser.
- Testing under least-privilege accounts and dedicated temp directories.

When verifying "no second command executed", rely on **how the API is called and inspecting arguments**, not solely the absence of marker text: an injected command might produce no output.

## 18. Safe Lab: Observing Arguments Without Running Harmful Payloads

The following exercises use **harmless marker** examples, do not touch production containers/SSH, and do not create files. Python commands require Python 3; Bash/PowerShell examples require their respective shells. If a tool is unavailable, trace the results on paper rather than installing extra software.

### 18.1. Exercise A — Python Preserves a Single Argument Accurately

```python
import json
import subprocess
import sys

cases = [
    "simple",
    "one two three",
    "a; b",
    "quote ' \" pair",
    "$HOME $(printf TEST)",
    "one\ntwo",
    "-starts-with-dash",
]

child_code = (
    "import json,sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

for value in cases:
    result = subprocess.run(
        [sys.executable, "-c", child_code, value],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
    observed = json.loads(result.stdout)
    assert observed == [value], (value, observed)
    print("PASS:", repr(value))
```

Goals:

- Every value, even containing `;`, quotes, `$()`, or newlines, reaches the child intact as **one argument**.
- No shell is added by default by the runtime.
- A value starting with `-` is safe from **shell parsing**, yet if passed to a real CLI in an option slot, option injection must still be checked.

### 18.2. Exercise B — Bash Does Not Re-parse Quoted Variable Contents

```bash
#!/usr/bin/env bash
value='start; printf SECOND_MARKER'

printf 'Value: <%s>\n' "$value"
```

**Expected result:** one line containing the exact text `start; printf SECOND_MARKER`, with no separate execution of `printf SECOND_MARKER`. This demonstrates the difference between **parameter expansion** and **parsing new shell source**.

### 18.3. Exercise C — `sh -c` Receiving Data in `$1`

```sh
#!/bin/sh
value='a; printf SECOND_MARKER'

sh -c 'printf "arg=<%s>\n" "$1"' demo "$value"
```

**Expected result:** the child shell prints one intact argument. The word `demo` becomes `$0`, while `value` becomes `$1`. There is no need to concatenate `value` into the `script string`.

### 18.4. Exercise D — Bash Array Does Not Split Paths with Spaces

```bash
#!/usr/bin/env bash
source_name='Quarter 1; final.csv'
target_name='result with space.json'

args=(--input "$source_name" --output "$target_name")

i=0
for item in "${args[@]}"; do
    printf 'argv[%d]=<%s>\n' "$i" "$item"
    i=$((i + 1))
done
```

Observe four arguments:

```text
argv[0]=<--input>
argv[1]=<Quarter 1; final.csv>
argv[2]=<--output>
argv[3]=<result with space.json>
```

Key takeaway: **string length does not determine argument count**. Argument boundaries are determined by invocation style and quoting.

### 18.5. Exercise E — PowerShell Prints Data Without eval

```powershell
$text = 'hello; Write-Output SECOND_MARKER'

Write-Output $text
Write-Output "Quoted string: $text"

# Do not use Invoke-Expression to run $text.
```

The output contains `SECOND_MARKER` as text, yet no second PowerShell command `Write-Output SECOND_MARKER` executes. Never mistake a marker appearing inside a normal log line for proof that injection occurred.

### 18.6. Exercise F — Distinguishing CLI Commands from Input Data

Given a direct invocation:

```text
program: search-tool
argv: ["--pattern", "a|b", "--input", "notes.txt"]
```

Answer:

1. Is there a shell pipeline due to `|` in `a|b`? **No**, if no implicit shell is used and the tool only receives argv.
2. Can `a|b` still carry special meaning? **Yes**, if `search-tool` treats `--pattern` as regex.
3. Is validation needed? **Yes**, against the regex/parser contract, performance bounds, and files the tool is allowed to read.

### 18.7. Exercise G — Simulating Two Parse Layers on Paper

Suppose:

```text
Host Bash variable: name='A; B'
Developer builds:   remote_script='echo ' + name
SSH remote shell:    parses remote_script
```

Identify where the boundary broke: **constructing `remote_script`** placed data into source that the remote shell will parse. The fact that `name` originally came from a Bash variable did not make it dangerous; the **new parsing layer** introduced the risk.

Fix: avoid concatenation; use a fixed remote script with a separate data channel, or a remote command API with reliable argv semantics.

### 18.8. Exercise H — A Threat That Is Not Shell Injection

A user submits filename `../../private/config`. The application runs:

```python
# Analysis only, do not execute:
# subprocess.run([TRUSTED_TOOL, "--read", user_path], shell=False)
```

**Conclusion:** shell injection is mitigated because the input is one argument, yet **path traversal/authorization** can still happen if the tool has privileges to read files outside the allowed area. Do not mark the endpoint "completely safe".

### 18.9. Exercise I — CI Template vs. Environment

Compare two ideas:

```text
A. Interpolate PR title directly into a script line before Bash parses it.
B. Put PR title into an environment variable; script uses "$PR_TITLE".
```

**Answer:** B preserves the code/data boundary better at the **shell parse** layer, provided the value is not later fed into `eval`/`sh -c`. Log escaping, data bounds, CI privilege separation, and secret protection are still needed.

### 18.10. Exercise J — Spotting Quoting at the Wrong Layer

A developer writes:

```python
path = "My file.txt"
argv = ["/usr/bin/printf", "%s\\n", '"' + path + '"']
```

**Answer:** the leading/trailing `"` characters become **actual characters inside the argument** because an array call does not need shell-syntax quoting. To print the real path, pass `path` directly as the array element.

### 18.11. Exercise K — Testing Empty Input

An empty filename or an argument containing the empty string is still **one argv element** if the API supports it. When building shell commands by concatenation, empty inputs can vanish, shift option positions, or cause syntax errors.

Use the child demo in Section 18.1 to check:

```python
value = ""
# Pass value as the last element in the argument list.
```

**Expected:** child `sys.argv[1:]` contains one element `""`, not an empty array. Both argument count and contents must be preserved.

### 18.12. Exercise L — When to Reject Input?

Suppose an API only allows `format` to be `json` or `csv`. Input `"yaml"` should be:

1. Quoted into a shell string and executed anyway?
2. Rejected per business rules?

**Answer:** choose 2, not because `yaml` contains dangerous shell characters, but because **the value lies outside the valid domain**. Good security combines code/data boundaries with proper domain validation.

## 19. Symptoms, Misconceptions, and Fixes

| Symptom or claim | What to understand | How to fix |
| --- | --- | --- |
| "I wrapped input in `"` quotes" | Quotes in JSON/source are not necessarily quotes for the downstream shell | Identify which parser actually receives the string |
| Filename has `;` and only prints out | Inside a quoted argument, a semicolon does not run commands | Keep data as argv; do not ban characters arbitrarily |
| Extra actions appear after `eval` | Data may be parsed as source in the second pass | Remove `eval`; keep code static |
| Shell command string with spaces splits wrongly | A single string cannot represent full argument boundaries | Use an argument list or `"$@"` |
| `& $wholeCommand` in PowerShell fails to run | Call operator does not parse a full command line | Separate executable/argv; avoid `Invoke-Expression` |
| `Start-Process -ArgumentList` drops quotes | Windows/native parsing differs from POSIX argv | Use appropriate API; test with target binary |
| `cmd /c` text with `&` changes behavior | CMD has distinct metacharacters/expansion | Do not concatenate untrusted text into CMD strings |
| `shell=False` yet batch still interprets content | `.bat`/`.cmd` has its own command processor | Avoid batch for untrusted data or follow verified CMD quoting |
| `shlex.quote` fails to protect PowerShell | Quote helper targets POSIX shells | Pick the right parser or eliminate the shell |
| SSH command changes behavior despite valid local quoting | Remote shell adds another parse pass | Fixed remote command and separate data channel |
| `docker exec container "echo hi"` fails to find executable | Whole sentence was passed as one executable name | Pass executable and args separately |
| `docker exec ... sh -c` runs extra commands | The `-c` string contains concatenated input data | Pass data via `$1`/stdin |
| CI command has quotes yet still gets injected | Template substitutes data into shell source before runtime | Move data to env/args with a static script |
| Filename `-help` makes tool print help | CLI parser treats it as an option | Use `--` properly or validate/prefix per tool |
| `../../secret` reads out-of-root file | Path traversal/authorization, no shell injection needed | Enforce root containment and filesystem policy |
| Runs wrong binary despite argv | PATH/executable selection is controlled | Trusted absolute path, permissions, allowlist |
| Tool exits 0 yet output was altered | Status only reflects process/tool contract | Validate stdout/schema and side effects |
| Printing input to logs breaks onto extra lines | Log injection/control characters | Structured logging, escaping, truncation, redaction |
| Auto-retried after SSH/Docker drop | Remote task may have partially executed | Verify state; use idempotency |
| Ran container as root to "fix" error | High privileges magnify injection impact | Fix root cause; least privilege |

### 19.1. A Layered Investigation Process

1. **Capture the real input** safely without printing raw secrets.
2. **Identify the source**: to what degree can untrusted parties control the input?
3. **List every parser** in order: source language, templates, host shell, transport, remote shell, CLI parser.
4. **Identify the bytes/string at each boundary**: is it script source, argv, environment, or stdin?
5. **Find where code concatenation happens**: `+`, interpolation into `-c`, `eval`, `-Command`, or CI `run`.
6. **Switch to data channels**: argv/positional parameters/stdin/env per contract.
7. **Check remaining risks**: option injection, paths, binary identity, privileges, output/timeouts.
8. **Test with harmless markers and assert argument boundaries**.
9. **Test on the target OS/shell/runtime**, without projecting Bash results onto CMD or other PowerShell versions.
10. **Document findings and add regression tests** so nobody reintroduces shell string concatenation.

### 19.2. When Shell Form Cannot Be Eliminated

Sometimes a workflow is already defined in shell and replacing it with another API is too costly. In that case:

- Keep **all shell syntax** inside a code-reviewed file/script.
- Never insert untrusted data into script source.
- Pass properly quoted arguments and mind `$0`/`$1` when using `-c`.
- Restrict process user, directories, mounts, environment, and secrets.
- Never expose an API letting users choose arbitrary commands/executables.
- Enforce timeouts, output quotas, and cleanup.
- Test failure paths, large output, and process termination.

This is a **conditional risk-reduction strategy**, not an excuse to ignore command injection.

### 19.3. Audit Logs Must Not Become Data Leaks

A reasonable log entry can record:

```json
{
  "operation": "convert-report",
  "executable_id": "trusted-converter-v2",
  "invocation_mode": "direct-argv",
  "argument_count": 4,
  "input_path_policy": "workspace-only",
  "exit_kind": "exited",
  "exit_code": 0,
  "data_redacted": true
}
```

This is an **illustrative schema**, not OS output. You do not need to log full user inputs or tokens to prove an executable was called. For real incidents, log fingerprints, lengths, or record IDs per policy rather than raw secrets.

### 19.4. Do Not Use Output Escaping in Place of Command Escaping

If a web UI displays `filename`, handle it for the **HTML/UI rendering context**. If `filename` enters a shell, preserve the **shell data boundary**. If `filename` is stored in SQL, use parameterized SQL. A context-less `sanitize(value)` function cannot replace all of them.

A general principle: **data is always encoded/transmitted per the receiver's protocol**, and preferably passed via APIs accepting **structured data types** instead of concatenating source code strings.

### 19.5. Mistake of Analyzing Solely by Exit Status

A shell snippet can run several commands and return the status of the last one; `false; true` typically exits 0 in standard POSIX shells. Therefore a call returning 0 does not prove input failed to run unintended commands.

To test properly, combine the **invocation contract**, process/argv observation, and safe side-effect checks rather than checking exit code 0 alone.

## 20. Self-Check Exercises with Answers

### Exercise A — What Is Command Injection?

**Question:** An app reads `filename` from an HTTP request, builds `"tool --input " + filename`, and runs it through a shell. Where is the insecurity?

**Answer:** the app placed untrusted data into **the source code of a shell command**. The shell can interpret syntax inside that data as additional commands or operators. The primary fix is a trusted executable + argument list, or a fixed script with data passed via positional parameters/stdin.

### Exercise B — A Bash Variable Containing a Semicolon

```bash
value='one; printf SECOND'
printf 'value=<%s>\n' "$value"
```

**Question:** Does the shell execute `printf SECOND` separately?

**Answer:** no. `"$value"` expands as **one argument** of an already-parsed shell statement. The `;` inside `value` is not automatically re-parsed as a command separator.

### Exercise C — Why Does `eval` Increase Risk?

**Answer:** `eval` asks the shell to parse the concatenated string's contents as **new source code**. If untrusted input sits inside that string, characters meant as data can become syntax. Never use `eval` to handle paths with spaces; use argument lists/arrays or positional parameters instead.

### Exercise D — Is `sh -c` Safer with `$1`?

```sh
sh -c 'printf "arg: <%s>\n" "$1"' label "$user_value"
```

**Answer:** the script portion is constant, while `user_value` is passed into `$1` as **data**. `label` is `$0`. The child shell does not automatically parse `;` inside `"$1"` as another command. You must still control the invoked program and other side effects if replacing `printf` with a real tool.

### Exercise E — Does Omitting Quotes in Bash Run `;` from a Variable?

```bash
value='a; b'
printf 'arg=<%s>\n' $value
```

**Answer:** it does not automatically turn `;` from parameter expansion into a shell operator in the parsed source. However, **word splitting** can split it into two arguments `a;` and `b`, corrupting the data. The fix is quoting `"$value"`, not merely banning semicolons.

### Exercise F — PowerShell Strings Are Not Programs by Default

```powershell
$text = 'hello; Write-Output SECOND'
Write-Output $text
```

**Answer:** this only prints a string. Using `Invoke-Expression $text` or concatenating into `-Command` introduces a shell/parser that interprets the text as code. Use `&` with separate executable and arguments when calling tools.

### Exercise G — Is `& $wholeCommand` Equivalent to Parsing the Whole String?

```powershell
$wholeCommand = 'whoami.exe /user'
& $wholeCommand
```

**Answer:** no. The call operator does not split a string into executable `whoami.exe` and argument `/user`; it can try to invoke a command name containing the space. Do not "fix" it with `Invoke-Expression`; separate them:

```powershell
& 'whoami.exe' '/user'
```

Run only on Windows with the appropriate executable.

### Exercise H — Why Is `shlex.quote` Insufficient for CMD?

**Answer:** `shlex.quote` targets quoting an argument for **POSIX shells**. CMD uses different metacharacters, expansion, escaping, and processing. A value quoted for POSIX is not guaranteed safe when passed through `cmd /c`, batch, or other Windows shells.

### Exercise I — Does `shell=False` Protect Every Batch File?

**Answer:** do not make that claim. `.bat`/`.cmd` files are CMD scripts and can route through the command processor depending on OS/runtime behavior. For untrusted data, prefer native executables with explicit APIs, or design a Windows-tested batch wrapper/quoting contract.

### Exercise J — Does a Valid JSON File Eliminate Injection?

```json
{"filename":"a; b.csv"}
```

**Answer:** no. The JSON parser only validates formatting and returns a string; if the app concatenates that string into `sh -c`, the shell can interpret it as code. You must preserve the **data boundary** at the process-invocation layer.

### Exercise K — Can SSH Involve Two Shells?

**Question:** `ssh host "tool $value"` is typed in host Bash. Why doesn't local quoting guarantee safety?

**Answer:** host Bash can expand variables before SSH receives the string; the SSH client/server can build a **remote command string** parsed next by the remote shell. Use a fixed remote command/script, a separate data channel, or an API with an explicit contract instead of single-layer quoting.

### Exercise L — Does Direct Docker `exec` Have a Shell Parser?

```bash
docker exec demo echo 'a; b'
```

**Answer:** the host shell parses single quotes to form an argument; Docker requests running `echo` directly inside the container. **No container shell is added by default** to parse `;` as a command separator. Adding `sh -c` and concatenating data into the script string creates risk at the next layer.

### Exercise M — CI Expressions Substituted into `run:`

**Question:** why can interpolating a PR title directly into a CI shell script line be dangerous even when YAML has double quotes?

**Answer:** the template engine can substitute the input **before the shell parser reads the script**, making the value **part of the source code**. Moving the value into an environment variable/argument with a fixed script protects this boundary; validation, least privilege, and secret redaction are still needed.

### Exercise N — Does Exec Form Eliminate All Injection?

A CLI is invoked directly with argument `-unsafe-flag`. Can risk still arise?

**Answer:** yes. There is no implicit shell injection, yet the CLI may treat the input as an **option**. Read the CLI contract, use `--` in the right position when supported, and restrict allowed values/options.

### Exercise O — Does `--` Apply to Every Tool?

**Answer:** no. Many Unix CLIs support `--` to end options, yet custom parsers, subcommands, or Windows applications may use different syntax. Never treat `--` as a substitute for validation and testing on the target executable.

### Exercise P — No Shell Injection Yet Still Reading the Wrong File

An app calls `cat` via direct argv, and the filename is `../../private/key`.

**Answer:** the bug can be **path traversal/authorization**, requiring no command injection. Enforce root containment, symlink/TOCTOU checks, filesystem permissions, and restrict which files the app may read.

### Exercise Q — `$()` Inside a Bash Variable

```bash
value='$(printf SECOND_MARKER)'
printf '%s\n' "$value"
```

**Answer:** the string `$(printf SECOND_MARKER)` in `value` is printed **literally**. There is no extra parse pass, so command substitution inside the variable's content does not run. If source code directly contains `"$(printf SECOND_MARKER)"`, the shell **does** perform substitution; using `eval` can also introduce a new parse pass.

### Exercise R — If `PATH` Is Altered, Is an Argument List Enough?

**Answer:** no. If a caller selects an executable solely by short name and `PATH` is controlled, the **wrong binary** can run even when arguments are perfectly quoted. Use trusted executable paths, permissions, and version/identity checks per policy.

### Exercise S — Why Doesn't Exit Code 0 Prove No Injection Occurred?

**Answer:** a shell command string can run multiple steps and return the last step's code. An unintended command can also succeed. Inspect command construction, processes/arguments, and side effects; do not rely solely on exit code or empty stderr.

### Exercise T — Propose a Safe Design for a Report Export API

**Requirement:** a user selects a project ID and format, and the system invokes a report-generation tool. Name at least six controls.

**Sample answer:**

1. The API accepts only `project_id` and `format`, never a raw `command`.
2. `format` is checked against an allowlist; `project_id` is authorized.
3. The server maps the ID to a path inside an allowed workspace.
4. The executable is pinned from a trusted path/allowlist.
5. Invocation uses an **argv list**, never `shell=True`/`sh -c` built from user input.
6. If a shell is needed for coordination, the script is **static code** and data passes via positional parameters/stdin.
7. The user/service account has least privilege and receives no unnecessary secrets.
8. Timeouts, output quotas, independent stdout/stderr reading, and exit-status handling are enforced.
9. Artifacts are validated before publishing; retries run only if idempotent.
10. Logs are redacted, recording spawn/exit/timeout statuses separately.

This is not a rigid 10-field checklist for every program, but the **boundaries that must be addressed according to the real contract**.

### 20.1. Self-Check Three Statements

After the exercises, verify you understand:

- **A string with special characters is not inherently malicious; risk appears when it is granted power to alter syntax or options.**
- **Quoting valid for parser A does not prove safety when parser B re-processes the value.**
- **Moving from shell strings to argv is a vital step, yet path, option, privilege, and input validation remain essential.**

If you grasp all three statements, you can systematically analyze most "the command works on my machine but is dangerous in CI/containers/SSH" defects.

## 21. Checklist for Designing and Reviewing Safe Shell Calls

### 21.1. Identify Data Sources

- **Source:** does text come from users, HTTP, webhooks, files, Git, CI, environment, or static source?
- **Trust:** who can modify the value before the job runs?
- **Bounds:** are size, encoding, and valid formats bounded?
- **Business model:** can input be represented as a project ID, enum, filename ID, or option allowlist instead of a command string?
- **Secrets:** can the value contain tokens/passwords/PII, and is redaction in place?
- **Privilege:** does the process using the data hold higher privileges than the data's creator?

### 21.2. Identify Every Parser

- **First parser:** Python/JavaScript/C# string syntax, host Bash, host PowerShell, or CMD?
- **Templates:** do YAML/JSON/CI/Makefiles interpolate before generating the command?
- **Shell:** is `eval`, `Invoke-Expression`, `sh -c`, `bash -c`, `cmd /c`, or `powershell -Command` used?
- **Remote layers:** can SSH, Docker, Kubernetes, or an agent turn a string into a script for re-parsing?
- **Tool parser:** is the value an option, regex, script, pattern, response file, or path?
- **OS layer:** does the executable have the right format, platform, interpreter, and permissions?
- **Parse count:** are quotes stripped before the value reaches the next shell?

### 21.3. Prefer Direct Invocation Structures

- **Executable:** verified/allowlisted path instead of user-chosen names?
- **Arguments:** passed as a list/array, not space-joined into one string?
- **No default shell:** `shell=False`/`UseShellExecute=false` or equivalent API properly configured?
- **Windows caveats:** avoided misunderstanding `.bat/.cmd` and native argument parsers?
- **Quotes:** avoided manually adding shell-style quotes to an API argument string?
- **Empty data:** does an empty argument still get passed accurately instead of shifting positions?
- **Whitespace:** are spaces, Unicode, quotes, and newlines preserved as data?
- **No reverse conversion to source:** does any helper call `eval` or `-c` after you already used argv?

### 21.4. If a Shell Is Needed

- **Static code:** is shell source inside a code-reviewed script/template with no untrusted input inserted?
- **Separate data:** using `"$1"`/`"$@"`, environment, or stdin per contract?
- **Right shell:** POSIX sh, Bash, PowerShell, or CMD clearly specified on the target OS?
- **Positional parameters:** with `sh -c`, is the first argument after the script used as `$0`?
- **Arrays:** in Bash, using `"${args[@]}"`/`"$@"` properly when forwarding?
- **No eval:** avoiding `eval`, `Invoke-Expression`, or rebuilding shell source from untrusted text?
- **Remote:** for SSH/Docker, distinguishing host shell from remote/container shell?
- **CI:** are untrusted expressions placed in variables/data rather than directly into script lines?
- **Fallback:** if no shell exists in the container, is there a direct API/process alternative?

### 21.5. Controls Beyond Shell Injection

- **Option injection:** does the CLI support `--`/literal mode and is it placed properly?
- **Path boundary:** are paths canonicalized and checked for root containment, symlinks, and races?
- **Working directory:** can `cwd` cause the tool to read unintended configs/plugins/files?
- **Environment:** are unneeded variables stripped and secrets not blindly inherited?
- **PATH lookup:** is there risk of running an untrusted binary by short name?
- **Privileges:** least-privilege user/container, valid volumes, and valid network rules?
- **Output:** stdout/stderr separated so schema is preserved; logs escaped/redacted?
- **Resources:** timeouts, output caps, stdin EOF, and child process cleanup?
- **Side effects:** nonzero exit/timeout may have created files or sent requests; is retry idempotent?
- **Artifacts:** outputs validated before publish, preventing accidental out-of-scope overwrites?

### 21.6. Testing and Observation

- **Boundary tests:** inputs with spaces, quotes, `;`, `$()`, Unicode, newlines, leading `-`, empty strings?
- **Target-platform tests:** Bash vs. sh, PowerShell 5.1 vs. 7, Linux vs. Windows CMD/batch?
- **Multi-layer tests:** local shell, SSH remote, Docker/Compose/Kubernetes, CI interpolation?
- **Argument recorder tests:** asserting every received `argv` item matches expectations?
- **Failure tests:** spawn error, nonzero exit, timeout, large output, permission denied?
- **Harmlessness:** experiments use harmless markers, test processes, and test-owned temp files?
- **Audit:** logs sufficient to classify failures without leaking secrets or untrusted raw commands?
- **Regression:** after fixing, tests prevent anyone from reintroducing shell string concatenation?

### 21.7. Platform Summary Table

| Platform/tool | Preferred form | Common mistakes |
| --- | --- | --- |
| POSIX/Bash | Quoted `"$@"`, `"${array[@]}"`, static scripts | `eval`, `sh -c` with concatenated strings |
| PowerShell | `&` with separate executable and arguments, splatting | `Invoke-Expression`, string `-Command` |
| CMD/batch | Avoid command strings from input; wrappers with clear contracts | `cmd /c`, `CALL`, `%VAR%` expansion |
| Python | `subprocess.run([exe, arg], shell=False)` | `shell=True` and string concatenation |
| Node.js | `spawn`/`execFile`, `shell:false` when appropriate | `exec` or `shell:true` |
| .NET | `ProcessStartInfo.ArgumentList`, trusted executable | Concatenating `Arguments`, Windows native parser quirks |
| Go | `exec.Command(exe, args...)` | Wrapping `sh -c` or accepting arbitrary executables |
| Java | `ProcessBuilder` with list arguments | Building shell command strings in wrappers |
| SSH | Fixed command/script + explicit data channel | Local quotes stripped, remote shell re-parses |
| Docker | `docker exec container exe arg...` | `sh -c` receiving concatenated data, mixed contexts |
| Compose | `command`/`entrypoint` list, distinguish interpolation | `$VAR` expanded by Compose instead of inside container |
| Kubernetes | `command`/`args` list, explicit shell when needed | Treating every string as an automatic shell script |
| CI/CD | Inputs into environment/args; static `run` script | Interpolating PR titles/branches directly into `run:` |

A long checklist does not mean every system must apply every technique. Its purpose is **asking the right question at the right boundary** and recording decisions matching your threat model.

## 22. Conclusion: Protecting the Code/Data Boundary Across Every Layer

**Command injection occurs when content meant to be data is placed in a position where it can become command syntax.** String concatenation is not always bad: concatenating text for display can be valid. It becomes risky when the result is handed to `eval`, `sh -c`, `cmd /c`, `Invoke-Expression`, a CI script generator, or a remote shell to **parse as code**.

The key point is not "forbid all special characters". In Bash, a quoted variable can contain semicolons without executing a second command; command substitution written **in source** differs from a `$()` string passed as data. In PowerShell, strings do not automatically become scripts unless passed to an evaluation API. On Windows, CMD/batch and native argument parsing must be checked separately without mechanically applying POSIX quoting rules.

When multiple layers exist such as SSH, Docker, Compose, Kubernetes, and CI, **a value can be interpolated and then re-parsed at another layer**. The best risk-reduction approach is to **reduce parse layers**, use **structured executables and argument lists**, keep shell code static when truly needed, and pass data through arguments, stdin, or environment under clear contracts. Then continue protecting **option/path parsing, executable identity, execution privileges, secrets, timeouts, outputs, and retries**.

**Practical rule:** *Do not turn untrusted input into shell source code; do not assume quoting for one layer protects the next; verify the exact executable, argv, and privileges of the target process*. Applying these principles consistently makes Bash, PowerShell, CMD workflows, and CLI-invoking applications **safer, more transparent, and easier to test**.
