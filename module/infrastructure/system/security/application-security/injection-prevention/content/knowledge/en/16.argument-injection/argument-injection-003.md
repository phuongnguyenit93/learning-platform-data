# Filename as Option: When a Filename Is Interpreted by a Program as a Control Parameter

## 1. Core Problem

**Argument injection** occurs when untrusted data is placed into a program's argument list yet is **interpreted by the target program as an option, execution mode, or directive** rather than ordinary data. A classic case is a **filename starting with a dash (`-`)**: a command-line utility may interpret the filename as an option.

Consider an application needing to search for text inside a file named `-notes.txt`. If it invokes the search program as follows:

```text
grep -F needle -notes.txt
```

on many POSIX utilities, the string `-notes.txt` sits in an operand position yet starts with `-`, so the option parser may process it as **an invalid option bundle** or **an option with a different meaning**. Whether the file actually exists does not resolve that ambiguity.

Notably, this bug **does not require shell injection**. Even when the application calls:

```python
import subprocess

subprocess.run(
    ["/usr/bin/grep", "-F", "needle", filename],
    shell=False,
)
```

`filename` can still be treated by **`grep` itself** as an option if it starts with `-`. `shell=False` ensures the shell does not parse command control characters in the usual way; it **does not guarantee the target program treats every argument as data**.

When the program supports the `--` option terminator convention, you can use:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "needle", "--", filename],
    shell=False,
    check=False,
)
```

Here `--` ends `grep`'s option section; `filename` is placed in the operand section. Additionally, `-e` assigns the **pattern** role to the `needle` argument. However, `--` is not a universal guarantee across all CLIs, and a filename equal to `-` may still mean **standard input** to some tools.

This lesson belongs to the **Argument injection** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module covers vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. In this lesson, the **specific sink** is *the child program's command-line argument parser*; a filename is data only when we ensure the program receives it in the data role.

### Learning Objectives

After this lesson, readers can:

1. Distinguish **shell command injection**, **argument/option injection**, and **path traversal**.
2. Explain why a filename starting with `-` can be interpreted as an option even when calling an argument-list API.
3. Apply `--`, options taking explicit values, unambiguous path representations, and allowlists per the **specific CLI's** documentation.
4. Understand cases where `--` is unsupported or insufficient, including filename `-`, Windows, response files, and secondary interpreters.
5. Validate filenames, file paths, read/write permissions, symlinks, resource limits, and executable integrity.
6. Write unit/integration tests using benign filenames that option parsers easily mistake for options.

## 2. Separating Two Parsing Layers: The Shell and the Target Program

A system may have **two independent parsers**:

- **Shell parser**: if running `sh -c`, `bash -c`, `cmd /c`, or an API with `shell=True`, the shell can interpret `;`, pipes, redirects, substitutions, quotes, and many other control characters.
- **CLI option parser**: after the process is created, the target program may treat arguments starting with `-`, `--`, or—for some Windows utilities—`/` as options.

Illustrative example:

```mermaid
flowchart TD
    A["Client selects file: -notes.txt"] --> B["Application creates process"]
    B --> C{"Invoke shell?"}
    C -->|"Yes"| D["Shell parses command string"]
    C -->|"No"| E["OS/API passes argv"]
    D --> F["Child program receives arguments"]
    E --> F
    F --> G{"What does CLI parser treat filename as?"}
    G -->|"Option"| H["Altered behavior, error, or unintended action"]
    G -->|"Proper operand"| I["Opens file per application policy"]
    J["-- marker / path representation / suitable API"] --> G
```

**An argument list does not remove the CLI parser.** When calling `subprocess.run(["/usr/bin/grep", ..., filename], shell=False)`, the shell normally does not process the string in `filename`. Yet `grep` afterward can still classify an argument like `-n`, `--help`, or a special value.

### 2.1. Examples of Argument Types

| Argument | How some CLIs may interpret it | What to watch out for |
| --- | --- | --- |
| `report.txt` | Operand/filename | Still requires access permissions |
| `-notes.txt` | A bundle of short options | May not be treated as a filename |
| `--help` | Help option | May alter execution flow |
| `-o` | Option requiring a value | May make the program take the next argument as the option value |
| `--output=...` | Long option with value | May change the write destination if supported by the program |
| `-` | Often stdin/stdout in some tools | `--` may not turn it into a literal file |
| `./-notes.txt` | Path starting with `.` | For parsers checking only leading `-` on argv, usually treated as an operand |
| `/srv/reports/-notes.txt` | POSIX absolute path | Starts with `/`, not `-`; must still consider permissions and symlinks |

The table only illustrates common POSIX conventions. **Not every program accepts `--`, or interprets `-` and `/` the same way.** Verify the documentation and behavior of the program in the actual deployed version.

## 3. How Can an Ordinary Filename Become an Option?

Suppose an API lets users select the name of an uploaded report. A file named `--help` can validly exist in a POSIX filesystem. Yet the call:

```python
# Wrong example regarding argument boundary:
subprocess.run(
    ["/usr/bin/grep", "-F", "invoice", "--help"],
    shell=False,
)
```

does not guarantee `grep` will open the file named `--help`. Many tools interpret that argument as a request to print help. In this example, the impact is primarily **altered behavior**; in another tool, an option might affect output, write paths, configuration, or more sensitive operations.

With the convention supported by `grep`:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "invoice", "--", "--help"],
    cwd="/srv/reports",
    shell=False,
    check=False,
)
```

`--` clarifies that `--help` afterward is a **file operand**. The example assumes the working directory is server-controlled, the file exists, and permissions were checked; `cwd` itself does not replace authorization.

### 3.1. Why Does This Defense Differ from Shell Quoting?

Suppose we invoke:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "invoice", "'--help'"],
    shell=False,
)
```

Manually added single quotes in the argument can become **literal characters in the filename**, carrying no shell-quoting meaning when bypassing a shell. The tool will look for a different name or fail, rather than proving quotes make the option parser safe.

Do not use `shlex.quote` to "escape" arguments and pass the result into an argument list. `shlex.quote` is meant to support certain POSIX shell contexts when building a shell string is unavoidable; it **does not replace** `--` or CLI semantics checks.

### 3.2. Distinguishing Option Types

Many parsers classify:

- **Short option:** `-n`, `-v`; some support bundling into groups.
- **Long option:** `--help`, `--verbose`.
- **Option with value:** e.g., `-o output.txt` or `--output=output.txt` if supported by the tool.
- **Operand:** file, pattern, URL, or resource name the application wants processed.
- **Option terminator:** `--`, which in many utilities signals not parsing further options in subsequent arguments.

A filename misplaced in the option region can cause **operational errors**, alter the task, or yield severe consequences if the tool can write, read, or load configs. Therefore, you cannot classify all argument injections merely as "the program reports an invalid option".

## 4. In Real Contexts, Where Do Filenames Come From?

Untrusted filenames can travel through multiple layers before reaching a CLI:

1. **Upload:** original filename in a multipart form or upload metadata.
2. **Object store:** key or display name stored alongside the file.
3. **Database:** report name, attachment name, user settings.
4. **Archive extraction:** member names inside a ZIP/TAR supplied by an external source.
5. **Webhooks or partner APIs:** filename or path sent via JSON.
6. **Shared directories:** another account or process capable of creating files.
7. **Background jobs:** a job retrieving names from a queue/DB after the initial request ended.

A common mistake is when an application **stores the name safely with SQL parameterization**, then hours later passes that name into a child program without rules separating operands from options. The vulnerability on later use is called **second-order argument injection**. Data already sitting in the database does not automatically become trustworthy for a CLI.

In particular, a file-upload system can store files under a **random internal name** while keeping the original name strictly for display. This separation reduces the chance a user-chosen name reaches the filesystem/CLI directly, though the name must still be protected when rendering HTML, logs, or exporting files.

## 5. Measure 1: Use `--` in the Right Position When the CLI Supports It

Many Unix/POSIX and GNU utilities support `--` to end the options section.

### 5.1. Placing a Boundary Between Fixed Options and File Operands

```python
from subprocess import run

argv = [
    "/usr/bin/grep",
    "-F",
    "-n",
    "-e",
    "invoice",
    "--",
    "-notes.txt",
]
run(argv, cwd="/srv/reports", shell=False, check=False)
```

In the example:

- `/usr/bin/grep` is the fixed executable.
- `-F` requests literal string matching.
- `-n` requests line numbers.
- `-e` explicitly states the next argument is the **search pattern**, even if it looks like an option.
- `--` marks subsequent arguments as **file operands**.
- `-notes.txt` is passed as an argument string, not a command string fragment.

Verify that the tool genuinely supports `--`; do not copy this assumption to every program. When a tool has multiple parameter groups or subcommands, check **which parser** receives `--` and whether it takes effect at the placed position.

### 5.2. `--` Does Not Turn the `-` File into a Literal File in Every CLI

In many Unix tools, the `-` operand has special meaning: **read from stdin** or **write to stdout**. For example, a tool may treat `-` as stdin even when it appears after `--`. A literal file named `-` must be represented via a path like `./-` or an allowed absolute path, if the tool's semantics support it.

```text
Filename on disk: -
Argument that can mean stdin: -
Represented as a path in the current directory: ./-
```

The key point is that **operand languages** can also have special symbols, not only the option region.

### 5.3. `--` Cannot Fix a Script Interpreter at the Next Layer

Example:

```python
# STILL RISKY if raw_script is untrusted.
subprocess.run(
    ["/bin/sh", "-c", raw_script, "--"],
    shell=False,
)
```

Even though the outer API does not invoke a shell to parse a command string, **the executable `/bin/sh` itself** is selected and `-c` tells it to interpret `raw_script` as command code. A trailing `--` does not turn script source into safe data.

To defend properly, know **whether the target program itself invokes another interpreter**, and by which grammar each of its arguments is parsed.

## 6. Measure 2: Represent Files with Paths Not Starting with `-`

If a program lacks `--` yet its option parser rules check the leading character, a relative file can be represented as:

```text
Name in current directory: -notes.txt
Relative path:             ./-notes.txt
```

Many POSIX CLIs see `./-notes.txt` starts with `.`, not `-`, and treat it as an operand. Similarly, a server-determined POSIX absolute path like `/srv/reports/-notes.txt` does not start with a dash.

**Conditions and limitations:**

- The tool must truly accept a **file path**, not process the argument in another language.
- `cwd` must be a known, controlled directory; you cannot just prepend `./` to any arbitrary path and assume it is safe.
- An absolute path only avoids ambiguity **starting with `-`** on POSIX; it does not verify permissions or stop symlinks/TOCTOU.
- On Windows, some utilities treat `/` as an option prefix; never port POSIX tricks straight to Windows without testing.
- For a filename literally named `-`, `./-` can also avoid the stdin convention if the CLI actually opens that path.
- If the tool parses special characters **inside** operands, changing path representation may be insufficient.

There is no rule that "every filename can be fixed by prepending `./`". The safe approach depends on the **interface supported by the program**.

## 7. Measure 3: Separate Display Filenames from Internal Storage Names

An upload system should treat original names as **untrusted metadata**. Instead of saving files under user-declared names and passing those names directly to a CLI, do:

```text
User-submitted original name:
  --help

Server-generated ID:
  f_8d3a7f0c...

Stored path:
  /srv/app/uploads/f_8d3a7f0c.bin

Display name:
  --help
```

That way, the file paths tools use are **server-decided**. The data model can store `originalFilename`, `storageKey`, `ownerId`, and separate access-control attributes.

To avoid turning the display name into commands or XSS elsewhere:
- Use HTML output encoding/DOM text APIs when displaying `originalFilename`.
- Do not log raw unbounded filenames if they may contain newlines/control characters.
- Do not use the display name as a file path without mapping and authorization checks.
- Do not let users pick internal storage paths or alter an issued `storageKey`.
- Do not let external systems rely on the storage name format if it is an implementation detail.

This strongly reduces the risk surface, yet **does not eliminate all argument injection** if another call path uses the original name or the tool accepts arbitrary options.

## 8. Measure 4: Use Library APIs Instead of Command-Line Programs

If functionality only needs to read files, compute hashes, perform simple data conversions, or search strings, consider **in-process APIs**. Without a CLI parser, there is no chance a filename is mistaken for an option on that path.

Python example computing SHA-256 with the standard library:

```python
from hashlib import sha256
from pathlib import Path

def hash_authorized_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as source:
        while chunk := source.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()
```

**Assumptions:** `path` was mapped by the server from an authorized resource and checked for filesystem security. The function does not verify ownership, cap size/file time, or automatically resolve symlink races. Yet it does not feed the filename into an external argument parser.

If a child program is needed for performance or specialized features, use **fixed executable + argument list + verified operand semantics** instead of falling back to shell string concatenation.

## 9. Python: Building Calls That Control Filenames

Suppose a feature searches for a literal keyword in text reports belonging to a user. The server receives a **report ID**, not an arbitrary path. The application looks up metadata from a repository and retrieves an authorization-checked `Path`.

### 9.1. Define a Builder Accepting Only Approved Paths

```python
from dataclasses import dataclass
from pathlib import Path
import subprocess

@dataclass(frozen=True)
class AuthorizedReport:
    report_id: str
    path: Path


def build_grep_args(report: AuthorizedReport, needle: str) -> list[str]:
    if type(needle) is not str or not (1 <= len(needle) <= 100):
        raise ValueError("Invalid search term")

    # Assumes report.path was issued by the repository after permission checks.
    # Never accept an AuthorizedReport constructed directly from HTTP JSON.
    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "-e",
        needle,
        "--",
        str(report.path),
    ]


def search_in_report(report: AuthorizedReport, needle: str) -> list[str]:
    args = build_grep_args(report, needle)
    completed = subprocess.run(
        args,
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if completed.returncode == 1:
        return []  # Per grep exit code rules: no matching lines.
    if completed.returncode != 0:
        raise RuntimeError("Search process failed")
    return completed.stdout.splitlines()
```

This approach has clear layers:

1. **No command string concatenation:** components are passed as separate arguments.
2. **Fixed binary:** `/usr/bin/grep` does not come from the client.
3. **Fixed options:** `-F`, `-n`, `-e` are chosen by the server.
4. **Pattern is data:** `-e` explicitly marks the next argument as the **search pattern**, and `-F` enforces literal matching.
5. **Filename is an operand:** `--` is supported by `grep` to end the options section.
6. **Controlled filename source:** `report.path` comes from an authorized resource lookup.
7. **Timeout and exit codes:** the application handles not-found differently from process errors.

**Limits to add in production:** `capture_output` accumulates data in memory; file/output size limits, resources, duration, concurrency, and streaming are needed when appropriate. `AuthorizedReport` is an illustrative type, not an unforgeable capability token; callers must obtain it from an authenticated service/repository and never let handlers instantiate it directly from user-submitted paths.

### 9.2. Do Not Call `str(filename)` Without Checking How the CLI Accepts Operands

A `Path` object can point to a name `--help`, contain newline characters, or point to another tenant's file. `str(path)` only converts a Python object to a string; it **creates no safety regarding CLI syntax or permissions**.

```python
# WRONG: converting path to string without controlling the option parser.
subprocess.run(
    ["/usr/bin/grep", "-F", needle, str(request_path)],
    shell=False,
)
```

Check **placement of `--`, how the tool reads filenames, and the source of `request_path`**. Do not add shell quotes around the path since an argument list needs no shell quoting.

### 9.3. What If the File Resides Directly in the Working Directory?

An example purely illustrating the option terminator with a relative filename:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "needle", "--", "--help"],
    cwd="/srv/reports",
    shell=False,
    check=False,
)
```

Here `--help` is a filename that may exist in `/srv/reports`. **Securing the `cwd` directory and file permissions remains a separate responsibility**; never open arbitrary client-chosen directories just to run this pattern.

## 10. Node.js: `execFile`/`spawn` Still Require Option Awareness

### 10.1. Using `execFile` with Separate Arguments

```javascript
import { execFile } from "node:child_process";

function searchReport(needle, approvedPath, callback) {
  if (typeof needle !== "string" || needle.length < 1 ||
      needle.length > 100) {
    throw new Error("Invalid search term");
  }

  execFile(
    "/usr/bin/grep",
    ["-F", "-n", "-e", needle, "--", approvedPath],
    { timeout: 3000, maxBuffer: 64 * 1024 },
    (error, stdout) => {
      if (error && error.code === 1) return callback(null, []);
      if (error) return callback(new Error("Search failed"));
      callback(null, stdout.split(/\r?\n/).filter(Boolean));
    }
  );
}
```

`execFile` avoids executing command strings through a shell by default, while `--`/`-e` handles **`grep`'s argument semantics**. Never merely swap `exec` for `execFile` while leaving an arbitrary input in an option position.

### 10.2. Using `spawn` When Streaming Is Needed

```javascript
import { spawn } from "node:child_process";

const child = spawn(
  "/usr/bin/grep",
  ["-F", "-e", needle, "--", approvedPath],
  {
    shell: false,
    cwd: "/srv/app",
    windowsHide: true
  }
);

// Production must handle error/close, stdout/stderr,
// timeouts, output limits, and child process termination.
```

Switching to `shell: true` or letting clients send the entire options array alters the security model significantly. Check **file permissions**, **executable integrity**, and **resource budgets** as well.

## 11. Java, Go, and .NET: Same Principles, Different APIs

### 11.1. Java `ProcessBuilder`

```java
import java.util.List;

List<String> argv = List.of(
    "/usr/bin/grep",
    "-F",
    "-e",
    searchTerm,
    "--",
    authorizedFilePath
);

Process process = new ProcessBuilder(argv).start();
```

`ProcessBuilder` takes an argument list, yet if an element is a dash-prefixed filename in an option position, the program can still misinterpret it. For instance, passing `"--help"` as a filename **without `"--"`** is not automatically fixed by Java.

If the application runs `new ProcessBuilder("/bin/sh", "-c", commandString)`, even though the API accepts a list, it still invokes a shell to parse `commandString`. That case must be reviewed as **shell injection**, not merely option injection.

### 11.2. Go `exec.CommandContext`

```go
package reports

import (
    "context"
    "os/exec"
    "time"
)

func Search(ctx context.Context, needle, path string) ([]byte, error) {
    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F",
        "-e",
        needle,
        "--",
        path,
    )
    return cmd.CombinedOutput()
}
```

The example emphasizes `argv` structure and deadlines. In real environments, `CombinedOutput` holds all output in RAM; cap size and distinguish grep's exit code `1` (not found) from errors to report. `path` must be resolved by the system from authorized resources, never taken directly from a client-supplied string.

### 11.3. .NET `ProcessStartInfo.ArgumentList`

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo
{
    FileName = "/usr/bin/grep",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

start.ArgumentList.Add("-F");
start.ArgumentList.Add("-e");
start.ArgumentList.Add(needle);
start.ArgumentList.Add("--");
start.ArgumentList.Add(approvedPath);

using var process = Process.Start(start)
    ?? throw new InvalidOperationException("Cannot start process");
```

`ArgumentList` avoids manually quoting each argument, yet does not bypass the executable's option parser. The snippet does not yet handle stdout/stderr, timeouts, cancellation, and output limits; a real implementation must manage those parts.

## 12. When `--` Is Unsupported or Multiple Parser Layers Exist

Do not assume simply adding `--` works for every CLI. Some tools:

- Do not support an option terminator.
- Have sub-parsers per subcommand, each with its own rules.
- Use `/` as an option prefix on Windows.
- Treat `-` as stdin/stdout even after options end.
- Accept an argument representing a **script, expression, URI, response file**, or second configuration format.
- Have options that alter how subsequent arguments are interpreted.
- Let child programs use another language to interpret data (such as regexes, shells, or remote commands).

In such cases, priority order:

1. **Avoid the CLI** if a safer API/library exists for the same business task.
2. Find an **explicit operand declaration** option/form per the documentation of the exact program/version.
3. If possible, pass files via **unambiguous server-generated paths**; do not blindly prepend `./` when the path is unverified.
4. Use **option allowlists and business codes** instead of accepting arbitrary flags.
5. If the CLI has multiple parsing layers, check secondary layers too; never treat the outer argument list as the entire security boundary.
6. If safe semantics cannot be constrained, **do not expose the feature to arbitrary input**.

### 12.1. Expressions and Response Files Differ from Filenames

A program may treat an operand starting with `@` as "read argument list from file", or treat an operand as an expression/script. In that case, blocking filenames starting with `-` is **insufficient**, and `--` may only affect the option parser section.

This is not a universal rule across all CLIs. Determine **the target tool's exact grammar**, then decide whether to transform names, use a separate API, or restrict input.

## 13. Windows and `/`: Do Not Apply POSIX Tricks Mechanically

In many Windows tools, arguments starting with `/` can also be interpreted as options. On Windows, `CreateProcess` passes a command-line string and high-level libraries normally build it from an argument list using quoting rules; some programs parse by their own conventions.

Points to remember:

- **Do not treat `--` as a universal protocol across all Windows executables**.
- Do not port `./-file` tricks straight to Windows without knowing how the program accepts paths.
- Do not invoke `cmd.exe /c` or PowerShell `-Command` with strings built from user data.
- Be cautious with `.bat`/`.cmd` files, as execution can pass through a command interpreter depending on the API/environment.
- Test `-file` filenames, paths with spaces, quotes, backslashes, Unicode, and Windows reserved names per filesystem/application rules.
- If the service deploys cross-platform, **test on every platform**; a test passing on Linux does not prove Windows uses the same option parser.

**"Absolute paths always prevent option injection" is overly broad.** Depending on the CLI, a path starting with `/` can carry option meaning, or the tool may parse operands differently. Guess less, verify more.

## 14. Input Validation: Do Not Make Character Filtering the Only Policy

Some teams try to stop argument injection by stripping leading dashes from filenames:

```python
# Not a general solution:
sanitized = raw_filename.lstrip("-")
```

This approach can:

- Alter the filename, leading to picking the wrong file or name collisions.
- Fail to address other options per the target program's conventions.
- Miss previously stored files or names from other sources.
- Fail to check whether the user has read/write permissions for the resource.
- Fail to control symlinks, path traversal, stdin sentinels, or parse order.

**Validation should define the business contract.** For example, if the API only lets users select reports by an ID like `R-123`, validate the ID against a schema, look up data in the repository, and retrieve the internal path. There is no need to let clients send an original filename for the executable to locate files directly.

If external names must be accepted, explicitly specify:
- Length/byte encoding, control characters, and path separators.
- Existence and uniqueness; duplicate-name policy.
- Rejection of names leading to resources outside permitted scope.
- Never using user-submitted names to choose executables or options.
- Storing arbitrary names under a **server-generated storage key** instead of mutating original names arbitrarily.

### 14.1. Do Not Trust a Name After It Was "Sanitized" for Another Sink

A filename that has been HTML-escaped may be safe when displayed as HTML text, yet provides zero proof of safety as a CLI operand. Similarly, SQL binding when saving a filename into a database does not make subsequent use of that name in a CLI safe.

**Context-aware defense** is a recurring theme of the module: every new parser needs its own rules to keep data from becoming syntax.

## 15. File Access Permissions: Option Safety Is Not Authorization

A file named `report.txt` looks nothing like an option yet may still lie outside the caller's permissions.

Example API:

```text
GET /reports/R-42/search?q=invoice
```

To protect properly, the server must perform:

1. **Authentication:** verify the principal from a valid session/token.
2. **Authorization:** check the principal is allowed to read report `R-42`, within the right tenant/ACL.
3. **Resource lookup:** resolve the internal file path from controlled metadata.
4. **File access:** open/pass the path to the tool per path and filesystem policies.
5. **Safe argv:** fixed executable and options; operands cannot become options.
6. **Output safety:** results are bounded, returning no out-of-scope fields/lines; escape when rendering HTML.

A filename starting with `-` protected by `--` solves only **one CLI parsing issue**, not permissions. Conversely, read permission on a report does not justify putting the report's path into an arbitrary shell string.

### 15.1. Write or Delete Operations Need Even Stricter Controls

Many CLIs can write files, rename, create archives, or delete resources. If a filename is mistaken for an option, consequences can go far beyond a wrong search result. When performing write operations:

- Only allow users to perform **actions** they are authorized for.
- Choose server-managed output directories and storage names.
- Never let clients decide flags affecting writes/deletes.
- Verify scope of source and destination files, overwrite policy, and current state.
- Use transactions/locks/temporary staging suitable for atomicity.
- Run the tool under a minimal OS account and restricted environment.

**A root/admin CLI is not an ordinary tool for web input.** Overly broad privileges magnify the impact of an option or path mistake.

## 16. Symlinks and TOCTOU: A Path Valid Today May Not Stay Valid When Opened

A common path check:

```python
from pathlib import Path

ROOT = Path("/srv/reports").resolve(strict=True)

def resolve_candidate(name: str) -> Path:
    if not isinstance(name, str):
        raise ValueError("Invalid filename")
    if "/" in name or "\\" in name or name in {"", ".", ".."}:
        raise ValueError("Unsupported filename")

    candidate = (ROOT / name).resolve(strict=True)
    if not candidate.is_relative_to(ROOT):
        raise ValueError("File outside report root")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate
```

This example reduces some path traversal/symlink risks at **check time**, with Python supporting `Path.is_relative_to`. Yet this is **not a complete solution** for resources others can modify concurrently:

- An attacker with directory write permission can swap a symlink/file entry **after the check and before the CLI opens it**.
- `resolve()` returning a path under `ROOT` does not automatically grant tenant/ACL read permission for the document.
- If the path is re-opened by another process, **TOCTOU (time-of-check/time-of-use)** can occur.

In adversarial environments, consider opening resources through APIs that avoid re-running path resolution, using directory/file descriptors, symlink policies, isolated directories non-writable by other users, or copying authorized contents into a controlled workspace. If the CLI must accept a path, assess safety between path selection and file opening.

Do not merely solve leading `-` and ignore more critical boundaries.

## 17. Batch Processing: One Unsafe Filename Can Break the Whole Job

Many applications do not invoke a tool on one file, but process a **list of files**. A single name starting with `-` among hundreds of files can be interpreted as an option, halting the job or altering behavior.

Example:

```python
# RISKY: filenames from a data store are placed in the option region.
argv = ["/usr/bin/some-tool", *file_names]
```

Safer design must start from the **program's contract**:

- Place fixed options before operands.
- Add `--` where supported by the tool.
- Turn filenames into paths resolved from permission lookups, not raw metadata.
- Cap file count and total size.
- Never let clients pick `some-tool` or an arbitrary flags list.
- Check output/exit codes/rollback for partial job failures.
- For write/delete operations, separate each resource and check permissions independently.

### 17.1. `xargs -0` Fixes Delimiter Splitting, Not the Option Parser

In POSIX, `find -print0` and `xargs -0` are often used to handle filenames with spaces or newlines consistently. However, **splitting filenames accurately** does not mean the downstream program after `xargs` won't treat a dash-prefixed filename as an option.

When using tools in batches, still verify the option terminator or file-operand API of the **invoked program**. These are two independent layers:

- **Tokenization:** a filename with spaces/newlines remains one argument.
- **Semantic parsing:** is that argument interpreted as a file or an option?

### 17.2. Do Not Build Shell Globs from Input

Some scripts use patterns like `*.txt` or user-supplied path parameters in shell expansion. If business logic only allows finding files by type, use filesystem APIs to list under a controlled directory, filter against a schema, and pass **each validated path** to a library API or a CLI with operand boundaries. Never concatenate user-chosen patterns into shell scripts.

## 18. Testing: Create Real Files Named Like Options

A test checking only `shell=False` is insufficient to prove filename-as-option is prevented. Check the **final argv**, actual option parser, and resource scope.

### 18.1. Test Case Matrix

| Scenario | What to verify | Expectation |
| --- | --- | --- |
| `report.txt` | Normal operand | Processed if authorized |
| `-notes.txt` | Filename starting with `-` | Not parsed as a bundle of options |
| `--help` | Matches common long option | Treated as filename, does not print help |
| `-n` | Matches short option | Treated as filename if authorized |
| `-` | Stdin/stdout convention | Distinguishes literal filename from sentinel |
| `./-notes.txt` | POSIX path prefix | Correct behavior with target tool |
| Filename with spaces | argv separation | Remains a single operand |
| Filename with quotes or semicolons | Shell injection boundary | No shell invoked to interpret |
| Filename with newline | Tokenization and logging | Does not split operand or forge logs |
| Search pattern `-n` | Pattern as option | `-e` or explicit pattern declaration |
| CLI does not support `--` | Compatibility | Alternative approach or feature rejected |
| Client picks option `--output` | Option allowlist | Arbitrary flags not passed to CLI |
| File belongs to another tenant | Authorization | Operation does not run on that file |
| Symlink leading outside root | Path isolation | Rejected or handled via safe mechanism |
| File swapped after preflight | TOCTOU | Does not open outside permitted scope |
| Tool runs too long | Availability | Timeout and cleanup |
| Tool returns excessive output | Resource limits | Output volume capped |
| Filename from old database | Second-order injection | Does not bypass validation/argv builder |
| Running on Windows | Parser differs from POSIX | Tested specifically for target executable |

### 18.2. Unit Tests: Argument List Invariants

Suppose we have a simple builder receiving a repository-returned path:

```python
def build_search_argv(pattern: str, approved_file: str) -> list[str]:
    if type(pattern) is not str or not (1 <= len(pattern) <= 100):
        raise ValueError("Invalid pattern")
    if type(approved_file) is not str or approved_file == "":
        raise ValueError("Invalid approved file")

    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "-e",
        pattern,
        "--",
        approved_file,
    ]
```

This function only builds argv and **does not prove** `approved_file` is authorized. In a real system, it must be called after a resource lookup/authorization step, never taking paths straight from HTTP.

Tests with pytest:

```python
import pytest

@pytest.mark.parametrize(
    "filename",
    ["report.txt", "-notes.txt", "--help", "-n", "-"],
)
def test_filename_is_after_option_terminator(filename):
    args = build_search_argv("needle", filename)
    assert args == [
        "/usr/bin/grep", "-F", "-n", "-e",
        "needle", "--", filename
    ]


def test_dash_prefixed_search_pattern_is_explicit_value():
    args = build_search_argv("--help", "report.txt")
    assert args[3] == "-e"
    assert args[4] == "--help"


@pytest.mark.parametrize("bad_pattern", ["", "x" * 101, None, 7])
def test_bad_pattern_rejected(bad_pattern):
    with pytest.raises(ValueError):
        build_search_argv(bad_pattern, "report.txt")
```

These tests verify a **defined argv structure**. For filename `-`, the test only proves position in argv; integration tests are needed to see whether the tool reads stdin or treats the literal file by its own semantics.

### 18.3. Integration Test with a Benign `--help` Filename

The example below targets POSIX systems with `/usr/bin/grep` and pytest, running in an **isolated test directory created by the test suite**:

```python
import subprocess

def test_grep_reads_file_named_like_option(tmp_path):
    target = tmp_path / "--help"
    target.write_text("needle\n", encoding="utf-8")

    result = subprocess.run(
        ["/usr/bin/grep", "-F", "-e", "needle", "--", "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=2,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout == "needle\n"
```

Here, a real file `--help` exists in `tmp_path`. Without `--`, the tool could choose to process the help option instead of opening the file. The test needs no dangerous commands or production data.

**Adapt tests per platform:** do not assume `/usr/bin/grep` exists on Windows, do not assume every CLI has `--`, and verify line endings per environment when using other tools.

### 18.4. Permission and Side-Effect Tests

Beyond testing the option boundary, verify:

1. User A cannot read a file belonging to user/tenant B, even with a valid filename not starting with `-`.
2. Client-submitted input cannot alter executable, flags, or output directory.
3. A filename retrieved from the database never flows through a `shell=True` call path.
4. Symlinks, external paths, and concurrently modified files are handled per policy.
5. The tool does not run when authorization fails; no unauthorized auxiliary/temp files are created.
6. Timeouts, output limits, cleanup, and quotas work on large files or failing commands.
7. Stderr/stdout do not disclose paths, tokens, secrets, or unauthorized content.
8. If HTML rendering or file download follows, output data is encoded and checked for permissions separately.

One passing test with `--help` does not prove all other call paths have `--`. Locate and test **every CLI invocation receiving filenames or operands from external data**.

## 19. Comprehensive Scenario: Uploaded File Compression System

A service lets users upload files and create archive bundles. Users can name files anything, including `--help` or `-notes.txt`. After upload, a background worker iterates over the list of original names and calls a compression utility from the command line.

**Risky design:**

```python
# Do not use: user filename is concatenated into a command string.
command = "archive-tool --create " + raw_filename
subprocess.run(command, shell=True)
```

Even when changed to:

```python
# Reduces shell injection, yet does not address filename-as-option.
subprocess.run(
    ["/opt/app/bin/archive-tool", "--create", raw_filename],
    shell=False,
)
```

you still must know whether `archive-tool` supports an option terminator, recognizes special operands, and which file regions it can read/write.

**Better design:**

1. Upon upload, **store files with server-generated storage keys**; original names are metadata only.
2. Authenticate the principal and verify permission to create an archive from **the exact allowed file set**.
3. Select files via ID/repository rather than taking raw paths from requests.
4. If still using a CLI, verify the tool's exact syntax; place fixed options and `--` if genuinely supported.
5. Pass each path as a single argument, never concatenating a command string.
6. Never let input decide the output archive path or tool flags.
7. Run workers in an isolated directory with least privilege, avoiding untrusted symlinks.
8. Limit file count, total size, duration, output, and concurrent jobs.
9. Monitor exit codes, cleanup, and access permissions on the archive file when users download it.
10. Test real files named `--help`, `-notes.txt`, and files belonging to another tenant.

If the tool **does not support safely passing the filenames the product must accept**, consider using an in-process archive library or copying files into a working directory under **controlled internal names**, then letting the tool operate on those names.

### Reasoning Exercise

An endpoint invokes:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", user_query, upload_filename],
    shell=False,
)
```

Answer:

1. Why is `shell=False` still insufficient if `upload_filename` is `--help`?
2. If `user_query` is `-n`, why can it also be interpreted as an option?
3. In `grep`, how do `-e` and `--` play different roles?
4. When the filename is literally `-`, what else must be checked regarding the stdin sentinel?
5. If the user lacks permission for that upload, does adding `--` solve it?
6. If the program is a Windows tool taking `/` as an option prefix, how must testing change?
7. When an allowed file sits in an attacker-writable directory, is `resolve()` enough to protect against TOCTOU?
8. If searching keywords in text files, which library API can eliminate the CLI to reduce attack surface?

**Suggested solution direction:** use IDs instead of raw filenames; authenticate/authorize first; choose a fixed executable; pass search term as an explicit argument; end the option section when supported by the tool; fetch file paths from a trusted internal store; check parser/OS, resources, and results.

## 20. Code Review Checklist

When a filename or path enters an external command, check:

1. **Data source:** request, upload, archive, DB, webhook, or queue?
2. **Executable:** is it fixed, server-owned, and protected from replacement?
3. **Shell:** does anything run `shell=True`, `sh -c`, `cmd /c`, or PowerShell scripts?
4. **Argument list:** is input passed as individual arguments rather than joined into a command string?
5. **Option parser:** does the CLI support `--`? Is it in the right position and parser level?
6. **Filename `-`:** could it be treated as a stdin/stdout sentinel?
7. **Paths:** is `./` or an internal absolute path needed, and does that hold on the target OS?
8. **Operand semantics:** does the program also have response files, regexes, scripts, URLs, configs, or secondary syntax?
9. **Input schema:** do clients send raw filenames/paths/flags, or only IDs and business enums?
10. **Authorization:** does the user have permission for each file and read/write/export operation?
11. **Filesystem:** are containment, symlinks, other-writable directories, and TOCTOU handled appropriately?
12. **OS privilege:** does the child process run with least privilege and a restricted environment?
13. **Availability:** are limits on file size, file count, output, timeout, concurrency, and cleanup in place?
14. **Testing:** are `-notes.txt`, `--help`, `-`, filenames with spaces/newlines, unauthorized paths, and Windows (when needed) tested?
15. **Second-order flow:** do filenames retrieved from DB or queues still go through the same safe builder?

**No single indicator like `shell=False`, `--`, or "filename sanitized" suffices to prove a system safe.** You must understand the program's parser, the resources processed, and the task's permissions.

## 21. Summary

**Filename as option** is a form of **argument injection**: an untrusted filename passed to a CLI is interpreted by the **target program** as a flag or directive rather than an operand. This vulnerability can occur **even without a shell** and when passing an argument list.

Key measures are: **keep executable and options under server control; pass input via argument lists; use `--` when supported by the program; represent paths unambiguously; or avoid CLIs via libraries**. In particular, distinguish `--` from the literal filename `-`, and verify secondary argument languages as well as OS differences.

Finally, **syntactic safety is not authorization**. Even when the CLI properly receives a file operand, the application must verify the user is allowed to read/write that file, restrict paths/symlinks/races, execute with least privilege, and control time, memory, and output.

During review, ask: **"Is the argument the application calls a filename guaranteed to be interpreted by the target program as a file, or can its parser still interpret that value as an option or another command?"**
