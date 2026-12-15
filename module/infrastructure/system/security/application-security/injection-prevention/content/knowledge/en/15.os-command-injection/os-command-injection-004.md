# Argument List: Passing Process Parameters Safely to Prevent OS Command Injection

## 1. Why Is an Argument List an Important Defense Technique?

**OS command injection** occurs when untrusted data is placed into a context where the operating system, shell, or child program interprets it as **command-control syntax** rather than as a data value. A common mistake is constructing a command string from input and asking a shell to parse that string.

For example, suppose an application wants to print a name to output:

```python
import subprocess

user_name = "An"

# UNSAFE when user_name comes from a request:
subprocess.run("echo " + user_name, shell=True)
```

If `user_name` contains characters meaningful to the shell, the appended part can be treated as **part of the shell program**. The result is no longer confined to passing a name to print.

An **argument list** (*argument vector* or `argv`) is a way to pass the **program path** and **each individual argument separately** through a process-creation API, without constructing a command line for a shell to parse:

```python
subprocess.run(
    ["/usr/bin/printf", "%s\n", user_name],
    shell=False,
    check=True,
)
```

With this approach, `user_name` is passed as **a single separate argument** to `printf`. If the value contains characters such as semicolons, spaces, or dollar signs, those characters **are not automatically executed by a shell** because this call does not ask a shell to parse them. The child program can still interpret argument contents according to its own grammar, so this is **not yet the complete solution**.

This lesson belongs to the **OS command injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines cases where untrusted data is interpreted as commands, queries, or execution syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; defenses include parameterization, output encoding, testing, and context-aware protection. The focus of this lesson is **the boundary between a shell command string and an argument list**, along with the technique's limitations when the target program still processes options, paths, resources, and execution privileges.

### Learning Objectives

After this lesson, readers can:

1. Distinguish executable, shell, command string, `argv`, option, and data argument.
2. Explain why `shell=False` combined with an argument list prevents shell metacharacters from becoming syntax in many cases.
3. Use appropriate APIs in Python, Node.js, Java, Go, and .NET to avoid shell string concatenation.
4. Recognize **argument injection/option injection** even when passing an argument list.
5. Control executables, options, file paths, environment, working directory, privileges, and resource limits.
6. Design tests distinguishing literal data, program options, and shell behavior.

## 2. Execution Model: Shell String vs. Argument Vector

When running a program, multiple parsers may exist in sequence:

```mermaid
flowchart TD
    A["HTTP request / external data"] --> B["Application builds process call"]
    B --> C{"Use shell to parse string?"}
    C -->|"Yes: shell=True / sh -c / cmd /c"| D["Shell parses operators, quotes, redirects, substitution"]
    D --> E["Shell spawns process or runs extra commands"]
    C -->|"No: executable + argument list"| F["OS API creates process"]
    F --> G["Target program receives arguments"]
    E --> G
    G --> H{"How does target program interpret argument?"}
    H -->|"Permitted data"| I["Business processing"]
    H -->|"Option / path / another command language"| J["Still requires validation and dedicated protection"]
```

On many Unix/POSIX systems, calls like `execve` pass the executable name and an array of strings as arguments to the new process. If the application does not invoke a shell, the system **does not interpret** semicolons, pipes, redirects, wildcards, or command substitution using shell rules. However, **the target program** can still process the received strings as flags, filenames, URLs, search expressions, or a secondary language.

On Windows, the typical process-creation mechanism is `CreateProcess`, where the command line is generally passed as a single string; high-level libraries may convert an argument list into a command line using a quoting convention. Not every Windows program uses the same argument parser. Therefore, **do not claim an argument list is an absolute boundary on every platform**, especially when calling `cmd.exe`, PowerShell, `.bat`/`.cmd` files, or programs with custom parsing rules.

### Distinct Concepts

| Concept | Example | Role |
| --- | --- | --- |
| **Executable** | `/usr/bin/grep` | The program the application chooses to run |
| **Argument list** | `["-F", "--", needle, path]` | Individual arguments passed separately by the API |
| **Shell command string** | `"grep -F " + needle + " " + path` | A string that will be parsed by a shell if run through a shell |
| **Option/flag** | `-F`, `--output` | Syntax defined by the target program itself |
| **Option terminator** | `--` | In many POSIX CLIs, marks the end of options, if supported by the program |
| **Data argument** | Search keyword, file path | Value with business meaning; may still need semantic checks |
| **Environment/cwd** | `PATH`, current directory | Context that can influence the executable and accessed files |

**Do not conflate two protection layers:** avoiding the shell reduces **shell command injection** risk; controlling flags and file paths reduces **option injection, path traversal, and unauthorized operations**.

## 3. Illustrative Example: Shell Characters Become Literal Data

Suppose a user supplies a piece of text:

```text
Xin chào; echo EXTRA
```

Pattern unsuitable for request data:

```python
import subprocess

value = "Xin chào; echo EXTRA"
subprocess.run("echo " + value, shell=True)
```

With a shell where a semicolon is a command separator, the string above may be parsed into **two shell commands**, rather than a single command printing data.

Pattern using an argument list:

```python
subprocess.run(
    ["/usr/bin/printf", "%s\n", value],
    shell=False,
    check=True,
)
```

In the second pattern, the string containing a semicolon is passed as **a single data argument**; `printf` receives a fixed format `"%s\n"`. The `echo EXTRA` part is merely printed content, not processed by a shell as a second command.

### Why Must the Format String Also Be Fixed?

Even without a shell, things can still go wrong if untrusted data is allowed to determine a tool's **format/options**. For `printf`, the format string has its own syntax. Hence the example keeps `"%s\n"` constant and places data in **the next argument**.

The lesson is not "any string in an argument list is safe," but **separating application-owned command structure from validated values**.

## 4. Process-Invocation Patterns Prone to Command Injection

### 4.1. Python `shell=True` with Data Concatenated into the Command

```python
# RISK: file_name comes from a request; the shell will parse the entire string.
subprocess.run("cat " + file_name, shell=True)
```

A client-controlled string can contain symbols the shell treats as operators. Trying to strip semicolons or quotes is insufficient: shells have many mechanisms such as command substitution, redirects, environment variables, newlines, and escapes.

### 4.2. Node.js `exec` with Dynamic Strings

```javascript
import { exec } from "node:child_process";

// RISK: exec launches a shell to interpret the command string.
exec("grep " + searchTerm + " " + filePath, (error, stdout) => {
  // ...
});
```

`exec` is designed for command strings requiring a shell; it is not equivalent to `execFile` or `spawn` with default non-shell behavior. Even when an API is named "exec," verify **whether it invokes a shell and how arguments are passed**.

### 4.3. Java Explicitly Invoking a Shell

```java
// RISK: the command part in the argument after -c has shell syntax.
new ProcessBuilder(
    "/bin/sh", "-c", "grep " + userPattern + " /srv/reports/data.txt"
).start();
```

`ProcessBuilder` accepts an argument list, yet **the chosen executable itself is the `/bin/sh` shell**; the `-c` argument tells the shell to interpret the next string. Thus, merely "using ProcessBuilder" does not prove there is no shell injection.

### 4.4. When Should External Processes Be Eliminated Entirely?

If you only need to search strings in a file, read JSON, do simple image processing, extract supported archives, or compute hashes, the application should consider **in-process libraries/APIs** instead of calling commands. Avoiding process creation removes an attack surface and reduces dependence on executables, environment, permissions, and timeouts.

For example, Python computing SHA-256 can use `hashlib`, rather than building a `sha256sum <filename>` string for a shell to run. However, the replacement library must still be safe against file path traversal, huge inputs, parser bugs, and broken authorization.

## 5. Python: Using `subprocess.run` with an Argument List

### 5.1. Basic Pattern

```python
import subprocess

def print_user_text(text: str) -> None:
    if type(text) is not str or len(text) > 200:
        raise ValueError("Invalid text")

    subprocess.run(
        ["/usr/bin/printf", "%s\n", text],
        shell=False,
        check=True,
        timeout=2,
    )
```

Analysis:

- `/usr/bin/printf` is a server-selected executable path, not taken from a request.
- `"%s\n"` is a fixed format; `text` is only an argument.
- `shell=False` keeps the call out of normal shell parsing.
- `check=True` detects non-zero exit codes via exceptions; **not directly related to injection prevention**.
- `timeout=2` reduces wait time for hanging processes; resource and business-impact management are still required.
- `len(text)` merely illustrates a size limit; with Unicode and complex encodings, string length does not always equal byte count.

The example uses a POSIX path and the `printf` utility; adjust the **binary path** for your deployment environment. Never switch back to `shell=True` just because another OS lacks this file.

### 5.2. Passing the Command as an Array Without Manually Quoting Strings

```python
args = ["/usr/bin/printf", "%s\n", user_text]
subprocess.run(args, shell=False)
```

Do not wrap `user_text` in double quotes or call `shlex.quote` before placing it in the array. Added quotes may be passed as literal characters and corrupt the data.

`shlex.quote` is a utility for **certain POSIX shell contexts**, not a general escaping mechanism for Windows, JSON, SQL, or target programs. If no shell is needed, **do not construct a command string to escape it**.

### 5.3. Do Not Pass a Single String Expecting the API to Split It Properly

```python
# Do not treat this as an argument list.
command = "/usr/bin/grep -F -- " + user_pattern
subprocess.run(command, shell=False)
```

On POSIX, a string `command` with `shell=False` is not automatically split like a full shell line the way many expect. Pass a **sequence consisting of the executable and each individual argument**.

### 5.4. Practical Example: Searching a Literal String in a Report

Suppose the server has a permission-checked report file identified from an internal repository. Literal text search can use `grep`:

```python
from pathlib import Path
import subprocess

def find_in_authorized_report(
    report_path: Path,
    needle: str,
) -> list[str]:
    if type(needle) is not str or not (1 <= len(needle) <= 100):
        raise ValueError("Invalid search text")

    # report_path must be determined by the server from an authorized resource.
    # This example assumes a small file whose size was bounded beforehand.
    result = subprocess.run(
        ["/usr/bin/grep", "-F", "-n", "--", needle, str(report_path)],
        shell=False,
        capture_output=True,
        text=True,
        timeout=2,
        check=False,
    )

    if result.returncode == 1:
        return []  # grep found no matches
    if result.returncode != 0:
        raise RuntimeError("Search command failed")

    return result.stdout.splitlines()
```

In this POSIX example:

1. `-F` instructs `grep` to search for a **literal string**, not treating input as a regular expression.
2. `-n` is a server-chosen option to display line numbers.
3. `--` ends `grep` options, preventing a pattern starting with `-` from being interpreted as a command option.
4. `needle` and `report_path` travel as **two separate arguments**, without a shell.
5. `report_path` **does not come directly from the client**, but is selected after permission checks.
6. Code inspects the exit code because `grep` normally returns `1` on no match; do not enable `check=True` and treat "not found" as a system error.

**Limitation of the example:** `capture_output=True` holds all output in RAM; suitable only if files and results are already bounded. For large files, stream output with **byte/line caps**, close/terminate processes properly, and inspect race condition risks. `grep` is an illustrative POSIX utility; exact CLIs vary by operating system.

### 5.5. Using `Popen`

```python
process = subprocess.Popen(
    ["/usr/bin/grep", "-F", "--", needle, report_path],
    shell=False,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
```

`Popen` can also take an argument list. However, stdout/stderr must be consumed properly and timeouts set; otherwise, full pipes can cause the process to block. Common usage is `communicate(timeout=...)` with timeout/kill handling per API documentation. When results are large, do not try to read everything into memory.

## 6. Node.js: `execFile` and `spawn` Without a Shell

### 6.1. Distinguishing `exec`, `execFile`, and `spawn`

| Node.js API | Common Usage | Security Notes |
| --- | --- | --- |
| `exec(commandString)` | Runs command string via shell | Dangerous when input is concatenated into the string |
| `execFile(file, args)` | Runs executable with argument list; no shell by default | Still check option injection, paths, and output limits |
| `spawn(command, args)` | Creates process and streams data; `shell: false` by default | Suitable when streaming is needed; still control flags and resources |
| `spawn(..., {shell: true})` | Uses shell to parse command | Argument list is no longer an independent safeguard |
| `fork(modulePath)` | Spawns Node process for a module | Module path and options still require control |

### 6.2. `execFile` Example with an Argument List

```javascript
import { execFile } from "node:child_process";

function searchInReport(needle, approvedPath, callback) {
  if (typeof needle !== "string" || needle.length < 1 || needle.length > 100) {
    throw new Error("Invalid search text");
  }

  // approvedPath is looked up from a permission-checked resource.
  execFile(
    "/usr/bin/grep",
    ["-F", "-n", "--", needle, approvedPath],
    {
      timeout: 2000,
      maxBuffer: 64 * 1024,
      windowsHide: true
    },
    (error, stdout, stderr) => {
      // grep exit code 1: no matching lines.
      if (error && error.code === 1) return callback(null, []);
      if (error) return callback(new Error("Search command failed"));
      callback(null, stdout.split(/\r?\n/).filter(Boolean));
    }
  );
}
```

Strengths: no command string, server-chosen executable and options, bounded buffered output. Ensure `approvedPath` is genuinely authorized, the callback does not leak sensitive stderr, and binary configuration fits the OS.

`execFile` on Windows has notable differences for `.bat`/`.cmd` files, which generally require a command interpreter. Never switch to `shell:true` with arbitrary input concatenation to work around batch-file errors; prefer safe executables or redesign the operation.

### 6.3. `spawn` Example with `shell:false`

```javascript
import { spawn } from "node:child_process";

const child = spawn(
  "/usr/bin/grep",
  ["-F", "--", needle, approvedPath],
  {
    shell: false,
    cwd: "/srv/app",
    windowsHide: true,
  }
);

// In a real system: read bounded stdout/stderr,
// handle error, exit, timeout, and kill the process when needed.
```

`spawn` supports streaming output; the application must actively control byte counts, concurrent process count, exit codes, and cancellation. **Never make `shell` a client-selectable value**.

## 7. Java: `ProcessBuilder` Creates an Argument List, but Can Still Invoke a Shell If Told To

```java
import java.util.List;

List<String> command = List.of(
    "/usr/bin/grep",
    "-F",
    "-n",
    "--",
    userNeedle,
    approvedFilePath
);

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

`ProcessBuilder` preserves command-list elements as separate components for process creation via Java and OS mechanisms. However:

- If the executable element is `/bin/sh` and an argument is `-c`, the shell still parses the subsequent command string.
- An input placed in `grep`'s option position can still be interpreted as a flag.
- A file-path input can still point to an unauthorized file if permissions are not checked.
- Without reading or appropriately redirecting stdout/stderr, the process can block when pipes fill up.
- You must set deadlines/process termination and handle return codes per CLI specifics.

An illustrative timeout-management pattern for a task needing no output:

```java
import java.util.List;
import java.util.concurrent.TimeUnit;

ProcessBuilder pb = new ProcessBuilder(
    List.of("/usr/bin/printf", "%s\n", userText)
);
// This demo does not use output; real systems must capture results with bounds.
pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
pb.redirectError(ProcessBuilder.Redirect.DISCARD);

Process p = pb.start();
if (!p.waitFor(2, TimeUnit.SECONDS)) {
    p.destroyForcibly();
    p.waitFor();
    throw new IllegalStateException("Child process timed out");
}
if (p.exitValue() != 0) {
    throw new IllegalStateException("Child process failed");
}
```

This snippet demonstrates **avoiding the shell** and handling timeouts; it is not a complete process/descendant manager for all scenarios.

## 8. Go: `exec.CommandContext` and Separate Arguments

In Go, `os/exec` provides `exec.Command` and `exec.CommandContext`. They normally create a process without launching a shell to parse a command string. Example:

```go
package report

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func FindLiteral(ctx context.Context, needle, approvedFile string) ([]byte, error) {
    ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F",
        "--",
        needle,
        approvedFile,
    )
    output, err := cmd.CombinedOutput()

    // grep returns exit code 1 if not found.
    var exitErr *exec.ExitError
    if errors.As(err, &exitErr) && exitErr.ExitCode() == 1 {
        return []byte{}, nil
    }
    if err != nil {
        return nil, err
    }
    return output, nil
}
```

`needle` is **a separate argument**, not concatenated into a shell command string. Before calling, the handler must still validate `needle` and obtain `approvedFile` after authorization checks.

**Limitation:** `CombinedOutput` can accumulate a lot of data in RAM if the target program produces large output. `CommandContext` cancels the context-managed process, yet real applications must still account for child processes, remaining resources, concurrency limits, and OS behavior. Prefer processing files directly with Go libraries if the feature does not genuinely need a CLI.

## 9. .NET: `ProcessStartInfo.ArgumentList` and `UseShellExecute`

In modern .NET, `ProcessStartInfo` provides `ArgumentList` to populate individual arguments instead of concatenating `Arguments` into a string needing quoting.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/grep",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    CreateNoWindow = true
};

info.ArgumentList.Add("-F");
info.ArgumentList.Add("--");
info.ArgumentList.Add(needle);
info.ArgumentList.Add(approvedFile);

using var process = Process.Start(info)
    ?? throw new InvalidOperationException("Could not start process");

// In a real program: read stdout/stderr without deadlocking,
// wait/cancel with a deadline, and bound received data volume.
```

`ArgumentList` reduces per-parameter quoting bugs. Do not arbitrarily mix modifying `Arguments` and adding to `ArgumentList`; pick one consistent API mechanism. On Windows, inspect how the target program parses command lines and avoid directly invoking `cmd.exe`/PowerShell/batch scripts with untrusted input.

## 10. Argument Lists Do Not Automatically Block Option Injection

### 10.1. An Argument Can Still Be an Option

This is a critical design trap:

```python
# No shell, yet input can be treated by grep as an option.
subprocess.run(
    ["/usr/bin/grep", user_pattern, report_path],
    shell=False,
)
```

If `user_pattern` starts with `-`, the CLI may treat it as an option instead of **the search string**, depending on `grep`'s parsing rules.

Appropriate handling when supported by the CLI:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "--", user_pattern, report_path],
    shell=False,
)
```

`--` is the **end-of-options marker** for many Unix/POSIX utilities; subsequent arguments starting with `-` are interpreted as operands. However, `--` **is not guaranteed to exist in every program**, does not control secondary parsers, and does not prevent a program from interpreting an operand as a URL, script, other expression, or unauthorized path.

### 10.2. What If `--` Is Not Supported?

Apply protection tailored to **the exact CLI being invoked**:

1. Accept only data conforming to a defined **business grammar**, such as an ID or filename.
2. Use explicit option-value syntax like `--pattern=...` if the tool supports and has been verified with it.
3. Control argument positions per the program's documentation.
4. Map feature choices to **constant options**; never let clients pass arbitrary flags.
5. When a CLI is overly complex or lacks a clear way to pass data, replace it with an in-process library/API.

Designing a generic argument-escaping mechanism for arbitrary CLIs is discouraged. **The mechanism must understand the target receiver and operand semantics**.

### 10.3. Never Let Clients Choose Executables or Options via Free-Form Strings

Wrong:

```python
tool = request_json["tool"]
flags = request_json["flags"]
subprocess.run([tool, *flags], shell=False)
```

Even without a shell, the client is granted control over **which program and options run**. This is a dangerous design because it exposes a general-purpose command execution interface.

Instead, let clients choose business operation codes:

```python
OPERATIONS = {
    "summary": ["/usr/local/bin/report-tool", "--summary"],
    "details": ["/usr/local/bin/report-tool", "--details"],
}

def run_report_operation(operation: str, report_id: str):
    if operation not in OPERATIONS:
        raise ValueError("Unsupported operation")
    if not report_id.isascii() or not report_id.isdigit():
        raise ValueError("Invalid report ID")

    # report_id must also undergo authorization checks at the data layer.
    args = [*OPERATIONS[operation], "--", report_id]
    return subprocess.run(
        args,
        shell=False,
        timeout=3,
        check=True,
    )
```

This example assumes `report-tool` **supports `--`** and handles `report_id` as data per contract. Checking `isdigit` does not bound length, so real implementations must enforce maximum length, type/canonicalization, access permissions, and how the program parses `report_id`. The `summary` and `details` operations must also have separate authorization if their privileges differ.

## 11. Executable, `PATH`, Environment, and Working Directory

Even when an argument list has properly typed elements, **the actual command executed** and **execution context** still affect safety.

### 11.1. Fix the Executable

Never pull the program name from requests, uploaded files, untrusted records, or controllable environment variables. Configure specific executables on the server and manage binary integrity.

Using absolute paths like `/usr/bin/grep` reduces the risk of resolving the wrong program via `PATH` on POSIX environments. However, ensure the path/binary itself has appropriate ownership and write permissions; never use paths inside user-modifiable directories.

### 11.2. Do Not Trust Every Environment Variable

Some programs alter behavior based on environment variables: `PATH`, locale, home directory, config, dynamic library search paths, proxies, runtime options, and application-specific variables. If a child process is created with a user-influenced environment, unwanted options/scripts/plugins may be loaded or the program may resolve the wrong resources.

Python example with a deployment-controlled environment:

```python
import os
import subprocess

child_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C",
}

result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", needle, approved_file],
    shell=False,
    env=child_env,
    cwd="/srv/app",
    timeout=2,
    capture_output=True,
    text=True,
)
```

This is an **illustrative pattern**, not an env list sufficient for every binary. Some programs require other valid configuration variables. Do not pass secrets or excess environment variables to a child if unnecessary; avoid putting dangerous request-derived variables into `env`.

### 11.3. Working Directory and Relative Paths

If a program takes relative paths, `cwd` determines which file is opened. A seemingly safe filename can point to an unintended file if the working directory changes or the environment contains symlinks.

Choose a fixed working directory, verify files against the subject's permissions, and prefer **file ID → server metadata → actual path**. Filtering characters in a filename cannot determine whether a user is authorized to read that file.

## 12. File Paths, Symlinks, and Path Traversal Remain Separate Problems

Suppose an endpoint receives:

```text
GET /reports/download?id=R-42
```

The application should use `R-42` to look up the report record in the database and check tenant/owner/ACL before obtaining the file path. Do not pass a raw query parameter `?path=...` directly as a CLI operand, even with `shell=False`.

Example illustrating file-path validation only:

```python
from pathlib import Path

REPORT_ROOT = Path("/srv/reports").resolve(strict=True)

def resolve_report_file(raw_name: str) -> Path:
    if type(raw_name) is not str:
        raise ValueError("Filename must be text")
    if raw_name.startswith(".") or "/" in raw_name or "\\" in raw_name:
        raise ValueError("Unsupported filename")
    if len(raw_name) > 80:
        raise ValueError("Filename too long")

    candidate = (REPORT_ROOT / raw_name).resolve(strict=True)
    if not candidate.is_relative_to(REPORT_ROOT):
        raise ValueError("File escapes report directory")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate
```

**Note:** `Path.is_relative_to` requires a supporting Python version; this runs on an illustrative POSIX environment. This function only checks containment/path and file type at **call time**; it **does not guarantee access permissions** and does not eliminate **TOCTOU/race conditions** if an attacker can swap symlinks or entries between validation and when the program opens the file.

For workspaces writable by untrusted users, consider opening files by descriptor, directory handles, `openat`/`openat2`, and symlink policies, or copying authorized resources into an isolated space. Never deduce that "calling `resolve()` means the file is always safe."

### Filenames Starting with `-`

A filename `-report.txt` can be misinterpreted by a CLI as an option if placed in an ambiguous position. Where supported by the tool, put `--` before operands; alternatively, use a controlled absolute path. **However, an absolute path or `--` does not replace file read permissions or limits on what the program does with the file.**

## 13. Where Argument Lists Are Insufficient Protection

An argument list preserves the **process parameter boundary**, but does not guarantee the target program will not interpret **parameter contents** as another language.

| Situation | Why Argument Lists Are Insufficient | Additional Steps Needed |
|---|---|---|
| `/bin/sh -c` or `cmd /c` | Next argument is shell source | Avoid calling a shell; if unavoidable, design a fixed command and separate data-passing mechanism |
| PowerShell `-Command` | String after option is a PowerShell program | Avoid concatenating input into script; use APIs/functions directly or schema-bound parameters |
| CLI taking search regex/expressions | Operand has expression semantics | Validate grammar or use literal mode |
| CLI taking file paths | Operand determines which file is accessed | Authorization, root isolation, symlink policy |
| CLI taking URLs | Can access unintended network resources | Scheme/host allowlist, DNS/IP policy, SSRF protection |
| CLI supporting plugin/config loading options | Data can alter execution behavior | Option allowlist, server-owned config/binaries |
| Program invokes a shell internally | Can re-parse data from argv | Choose safe tools; review tool behavior |
| `ssh` or remote command tools | Remote side can interpret command strings differently | Structured API/fixed remote command, least remote privilege |
| Tool processing untrusted files | File can exploit parser/decoder | Sandboxing, limits, updated libraries, least OS privilege |
| Running as root/admin | Every flaw has larger blast radius | Least-privilege process account, isolation |

For example, if code calls `["/bin/sh", "-c", untrusted_text]`, it is **still feeding an untrusted string into a shell**. Whether the API input shape is a list or tuple does not change the nature of this sink.

Similarly, a utility may internally use a shell to run hooks, plugins, or command files. **You must understand the semantics of the target program**, not only evaluate the process-launch call.

## 14. Windows: Command-Line Parsing Differs from POSIX

On POSIX, `execve` passes an actual array of arguments to the new process. On Windows, `CreateProcess` takes an executable and a command line; high-level libraries typically **quote/escape arguments** into a single command-line string following a convention. The target program may use the standard C runtime parser, yet some programs parse themselves with different rules.

Therefore:

1. Prefer the **argument list** API of your current language/framework.
2. Never construct `cmd.exe /c <user input>` or `powershell.exe -Command <user input>`.
3. Avoid invoking `.bat`/`.cmd` batch scripts directly from input; they can trigger command-interpreter processing depending on the API/OS.
4. Inspect how the target executable splits quotes, backslashes, and options.
5. If an organization-owned script must be called, design it to accept separate data parameters, validate them inside the script, and restrict execution privileges.
6. Test actual behavior on Windows; do not treat passing Linux tests as sufficient for the same call path on Windows.

**There is no "universal cross-platform shell escape function."** Quoting according to POSIX rules and passing to a Windows shell can produce unintended results. The best approach remains avoiding putting input into command strings interpreted by a shell.

## 15. Security Boundaries: An Argument List Is Not Authorization

A user can submit a filename containing no shell control characters yet **lack permission to view that file**. Example:

```text
GET /export?reportId=483
ID 483: valid integer
Tool invocation: fixed executable, proper argument list
Report 483: belongs to another tenant
Correct result: DENY, do not run job to read data
```

For every tool-execution task, check:

- **Subject:** server-authenticated identity and roles.
- **Action:** does the user have permission to run `export`/`convert`/`delete`/`inspect`?
- **Resource:** which owner, tenant, or ACL does the specific file, report, or record belong to?
- **Context:** current state, approval requirements, quantities, and sensitivity?
- **OS principal:** which UID/GID/service account runs the child process, and does it have least privilege?

The check order must align with operation atomicity. For asynchronous tasks, permissions may need re-checking at run time and result-download time; authorizing an older request does not automatically permit operations forever after.

**Neither sanitized paths nor separated argument lists prove access authorization.** Conversely, being authorized for a file still never permits concatenating its path into an arbitrary shell string.

## 16. Availability: Processes Can Hang, Emit Huge Output, or Spawn Children

Switching from shell strings to argument lists reduces one injection class, yet an allowed process can still:

- Run too long or never terminate.
- Emit excessive stdout/stderr, filling memory or pipes.
- Consume CPU, disk, RAM, or file descriptors.
- Spawn child processes that are not stopped with the parent.
- Hold locks or temporary files after request timeout.
- Be invoked repeatedly at high rates, exhausting workers/connections.
- Process oversized or maliciously crafted files.

Must combine:

1. **Timeout and cancellation** with OS-appropriate termination of the process or process group.
2. **Output limits:** read/stream with caps on bytes, lines, and data size; avoid unbounded `capture_output`.
3. **Concurrency limits:** worker pools/queues, per-user/tenant quotas.
4. **Resource limits/isolation:** CPU, memory, filesystem, and network per environment capabilities such as containers/cgroups or OS job objects.
5. **Input/file limits:** argument count, length, file size, and decompression depth.
6. **Monitoring exit codes, latency, and errors** without logging sensitive data.
7. **Cleanup:** remove temp files, file descriptors, and resources after timeout/failure.

Setting `timeout=2` alone is insufficient to claim all resources are reclaimed. Verify API, OS, and target program behavior, especially if it spawns child processes.

## 17. Testing Argument Lists and Argument Semantics

### 17.1. Scenario Matrix

| Input/Scenario | Boundary to Test | Expected Result |
| --- | --- | --- |
| Text `An` | Normal data | Exactly one data argument |
| Text with spaces | argv separation | Remains a single argument |
| Text with semicolons | No shell parsing | Displayed/processed literally |
| Text with `$` or quotes | No command substitution | Runs no additional command |
| Data containing newlines | Spawns no shell commands | Treated as one value; logs/output handle properly |
| Search pattern starting with `-` | Option injection | Uses `--` or appropriate literal API |
| Regex-like search string | Program semantics | Runs literal mode if business requires literal |
| `mode=summary` | Option allowlist | Produces only fixed flags for summary |
| `mode=arbitrary` | Out-of-list structure choice | Rejected before spawning |
| Client sends executable name | Program execution rights | Client cannot choose |
| User A sends B's report ID | Authorization | Denied, tool does not run |
| Path containing `../` | Path traversal | Does not access outside permitted root |
| Mutable symlink path | TOCTOU | Does not open unauthorized resources |
| Tool returns non-zero exit code | Error handling | Not treated as success |
| Tool emits massive output | Availability | Bounded by byte/memory limits |
| Tool exceeds timeout | Availability | Terminated and cleaned up per policy |
| Windows batch/PowerShell target | Secondary shell boundary | Does not interpolate input into script source |
| DB data used as argument | Second-order injection | Still uses safe APIs and validation |
| Tool takes external URL | SSRF/network authorization | Accesses only permitted destinations |
| CLI runs with admin privileges | Least privilege | Does not use unnecessary elevated privileges |

### 17.2. Mocked Unit Tests in Python

Suppose we separate constructing the argument list:

```python
def build_search_argv(pattern: str, approved_path: str) -> list[str]:
    if type(pattern) is not str or not (1 <= len(pattern) <= 100):
        raise ValueError("Invalid search pattern")
    if type(approved_path) is not str or not approved_path.startswith("/srv/"):
        raise ValueError("Unapproved path")
    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "--",
        pattern,
        approved_path,
    ]
```

**Note:** `startswith("/srv/")` is only an illustrative check for an argv unit test, **not complete permission/path verification**. In real production code, `approved_path` must come from an ACL-checked resource store, and symlinks/TOCTOU must be handled according to the trust model.

```python
import pytest

def test_literal_shell_like_text_is_one_argument():
    pattern = "hello; echo EXTRA"
    args = build_search_argv(pattern, "/srv/reports/one.txt")
    assert args == [
        "/usr/bin/grep",
        "-F",
        "-n",
        "--",
        "hello; echo EXTRA",
        "/srv/reports/one.txt",
    ]

def test_dash_prefixed_search_is_not_option():
    args = build_search_argv("--help", "/srv/reports/one.txt")
    assert args[3] == "--"
    assert args[4] == "--help"

@pytest.mark.parametrize("value", ["", "x" * 101, None, 1])
def test_invalid_search_value_rejected(value):
    with pytest.raises(ValueError):
        build_search_argv(value, "/srv/reports/one.txt")
```

These tests verify **argv structure**, without actually running the tool. Nor do they prove `approved_path` passed authorization, or that `grep` on the target platform has the expected semantics. Add integration tests in a controlled test environment.

### 17.3. Safe Integration Tests

Against a real executable/tool in a test environment:

1. Verify inputs with spaces, quotes, and semicolons are passed as **a single value**, spawning no extra commands.
2. For tools supporting `--`, verify strings starting with `-` are not treated as options.
3. Run tests against test-owned files/objects, never testing on other users' data.
4. Verify the option list and binary are never influenced by `req.body` outside defined enums.
5. Use a low-privilege principal to confirm no out-of-scope files can be read/modified.
6. Test timeouts, output limits, exit codes, stdout/stderr, and cleanup.
7. Test Windows paths if the product runs on Windows; never extrapolate solely from Unix results.
8. If the tool has features to invoke shells/remote commands, verify the target tool's specific rules.
9. Verify logs do not leak secrets or get forged by newline characters in input.
10. Observe process counts, resources, and execution privileges after errors.

Destructive payloads are unnecessary to prove the principle: **harmless strings shaped like shell metacharacters** suffice to test literal passing, while privilege boundaries must be tested using dedicated test resources.

## 18. Comparison with Other Structure-vs.-Data Separation Techniques

The principle **"server owns structure, input only supplies values"** appears across many layers:

| Interpreter | Structure Not Accepted Arbitrarily | Appropriate Data-Passing Method |
| --- | --- | --- |
| **OS command** | Executable, shell syntax, flags | Argument list, option allowlist, path/permission validation |
| **SQL** | Query statement, identifiers, keywords | Prepared statements for values; structure allowlist |
| **NoSQL** | Operators, fields, pipelines | Typed query builder, runtime schema validation |
| **LDAP** | Filter expressions | Context-specific LDAP escaping/binding |
| **XPath/XQuery** | Selectors, query expressions | XPath variables, selector allowlist |
| **Template engine** | Template source | Template variable binding and target escaping |
| **HTML/JavaScript** | Markup/script syntax | Output encoding, serializers, or DOM text APIs |
| **LLM/agent** | Authoritative instructions and tool permissions | Trust hierarchy, tool authorization, and enforced schemas |

**An argument list is not "universal parameterization."** For shells, it prevents the system from parsing metacharacters as commands when genuinely bypassing the shell. Yet that data can still be interpreted by **the target program** as an option, URL, regex, file path, or another language. Apply defenses tailored to the actual sink.

### Second-Order Command Injection

Data retrieved back from a database, report, or external document can still be untrusted:

```python
# Filename stored in the database may originate from a user.
saved_name = record.file_name

# Unsafe if reconstructing a shell command string.
subprocess.run("process-file " + saved_name, shell=True)
```

The fact that a string was stored using SQL binding does not turn it into a safe shell command. Pass an argument list and control permissions/paths/options just as for direct input.

## 19. Applied Scenario: Report Export API

A platform exposes an API:

```text
POST /reports/export
{
  "reportId": "R-42",
  "format": "pdf",
  "mode": "summary"
}
```

The API invokes an out-of-process PDF generator. Error-prone design:

```python
command = (
    "report-export --report " + request_json["reportId"]
    + " --format " + request_json["format"]
    + " --mode " + request_json["mode"]
)
subprocess.run(command, shell=True)
```

Beyond shell injection, the code fails to verify report permissions, permitted options, output paths, timeouts, or process privileges.

**A more suitable design:**

1. Parse JSON and strictly validate `reportId`, `format`, and `mode`; reject out-of-contract values.
2. From the authenticated session, verify the user has **export** permission for that exact report and tenant/ACL.
3. Obtain source files and output paths from server-controlled metadata; never accept raw paths from clients.
4. Map `format=pdf`/`csv` and `mode=summary`/`detail` to **fixed application-declared options**.
5. Invoke a fixed-path executable, passing individual arguments via an **argument list**, without `shell=True`.
6. If supported by the program, place `--` before operands that might start with `-`; otherwise use the program's dedicated data-passing mechanism.
7. Run under a low-privilege service account in an environment restricting filesystem/network and resources.
8. Set timeouts, output limits, and concurrent job limits; do not leave temporary files indefinitely after errors.
9. Log minimally, handle exit codes, and verify output is created in the right storage area.
10. When the user downloads the completed report, re-verify download permission and do not expose system paths or credentials.

Example option mapping:

```python
FORMAT_ARGS = {
    "pdf": ["--format", "pdf"],
    "csv": ["--format", "csv"],
}
MODE_ARGS = {
    "summary": ["--mode", "summary"],
    "detail": ["--mode", "detail"],
}

def build_export_argv(report_id: str, fmt: str, mode: str) -> list[str]:
    if fmt not in FORMAT_ARGS or mode not in MODE_ARGS:
        raise ValueError("Unsupported export option")
    if not report_id.startswith("R-") or len(report_id) > 40:
        raise ValueError("Invalid report ID")

    return [
        "/opt/app/bin/report-export",
        *FORMAT_ARGS[fmt],
        *MODE_ARGS[mode],
        "--report",
        report_id,
    ]
```

This code only illustrates **argv architecture**, not a complete secure export workflow. It assumes the system's `report-export` tool has the listed options and `--report` accepts the ID as a data value; actual semantics must be verified. `startswith("R-")` is not a strict enough ID format definition, and **is not an authorization check**. In particular, `detail` mode may require higher privileges than `summary`.

### Self-Assessment Questions

1. Why does `["/bin/sh", "-c", userText]` **still carry shell injection risk** even though it is a three-argument list?
2. Does `shell=False` guarantee an argument `--help` will not be interpreted as an option by the program?
3. In the `grep` example, how do the roles of `-F` and `--` differ?
4. Why should you not call `shlex.quote` before passing input in `subprocess.run([..., value], shell=False)`?
5. When a file path is validly formatted and resolved inside a directory, what authorization/TOCTOU issues remain?
6. On Windows, why must you be cautious when calling `cmd.exe`, PowerShell, or `.bat` via a library with an argument list?
7. If a report export is queued and runs hours later, what permissions must be re-checked at job run time/result download time?
8. When a child process times out, how do you verify all child processes, temporary files, and resources have been handled per policy?

## 20. Code Review Checklist

Before merging a feature that invokes an external process, answer:

1. **Is spawning a process truly necessary**, or can an in-process library be used?
2. **Who chooses the executable?** Is it fixed or strictly within a reviewed allowlist?
3. **Does the API use an argument list** with shell disabled?
4. Is there any path using `shell=True`, `-c`, `/c`, PowerShell script source, or batch files?
5. **What does each argument mean to the target program?** Could it be a flag, URL, regex, or path?
6. Are options **mapped from business enums**; is `--` supported by the tool?
7. Have files/resources been checked for tenant, owner/ACL, status, and action permissions?
8. Are path traversal, symlinks, TOCTOU, and working directory handled appropriately for the model?
9. Are environment/`PATH`/binaries and config files under server control?
10. Does the child process run with **least privilege** and appropriate isolation?
11. Are inputs, argument counts, outputs, CPU/memory, time, and concurrency bounded?
12. Are exit codes, stdout/stderr, errors, and cleanup handled properly?
13. Are there tests for metacharacters as literal data, option injection, unauthorized paths, and Windows where applicable?
14. Are downstream sinks checked if output is used in HTML, SQL, templates, or LLMs?

**A call with `shell=False` is a positive signal but insufficient to conclude a feature is safe**, if the target program still accepts dangerous flags or has out-of-scope file access permissions.

## 21. Takeaways

**An argument list is a vital technique for separating the executable and argument values from shell syntax.** Prefer calls like `subprocess.run([binary, arg1, arg2], shell=False)`, `execFile`/`spawn` with `shell:false`, `ProcessBuilder`, `exec.CommandContext`, or `ProcessStartInfo.ArgumentList` over concatenating command strings from requests and running them through a shell.

However, **an argument list does not automatically prevent option injection, path traversal, unauthorized access, child programs parsing scripts/regexes/URLs, or excessive resource consumption**. Keep executables/flags server-owned, validate data against target-program semantics, apply an option terminator when genuinely supported, enforce authorization, and run with least privilege.

During review, ask: **"Is external input being passed as a data argument with restricted meaning, or can some shell or child program still interpret it as a command, option, or unintended operation?"**
