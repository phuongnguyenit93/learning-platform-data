# Preserving Data Integrity Across Process Creation APIs

An application wants to invoke a converter tool with the filename `Báo cáo quý 4 (bản cuối).csv`. If the application concatenates the string `converter --input Báo cáo quý 4 (bản cuối).csv`, the receiving program may see multiple arguments instead of **one path**. If the filename contains quotes, `&`, `|`, `$`, `!`, or newlines, simply "adding two quotes" can still fail when the command is parsed by Bash, CMD, or PowerShell. Even when arguments arrive intact, `stdout` can be decoded incorrectly, corrupting Vietnamese text or altering binary bytes.

When an application spawns a child process, the challenge is not merely **launching successfully**; it is preserving the meaning and exact contents of data across multiple boundaries: from application variables to the process creation API, from the API to the child program's parser, from `stdin`/`stdout`/`stderr` to decoders, and from exit status to business logic.

This lesson belongs to the **Application Invocation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It connects shells, quoting, environment variables, I/O streams, processes, and exit codes to real-world APIs such as Python `subprocess`, Node.js `child_process`, Java `ProcessBuilder`, Go `os/exec`, and .NET `ProcessStartInfo`. The objective is to **choose APIs that pass structured data**, diagnose parsing layers, verify results byte-for-byte, and limit command injection risks.

> **First rule:** If the goal is to run **a known executable** with a set of arguments, use an API that takes **a separate executable path and argument list**, rather than building a command string for a shell to parse. However, you must also understand Windows-specific limits, `.bat`/`.cmd` scripts, the receiving program's parser rules, and byte streams.

## 1. Which Boundaries Does Data Cross?

A seemingly simple command can traverse several layers:

```mermaid
flowchart TD
    A["Parent app: Unicode strings, bytes, objects"] --> B{"Use shell?"}
    B -->|"No"| C["Process API: executable + args + env + cwd"]
    B -->|"Yes"| D["Build shell command string"]
    D --> E["Bash / CMD / PowerShell parser"]
    E --> C
    C --> F["OS process creation"]
    F --> G["Child program: argv / raw command line"]
    G --> H["Options parser, file paths, stdin"]
    H --> I["stdout / stderr / exit status"]
    I --> J["Parent app: bytes, decode, validate"]
```

Each step has its own contract. Separate at minimum:

| Data | Boundary | What Must Be Preserved? |
| --- | --- | --- |
| **Executable** | Name/path → program file | Select the exact trusted binary, not shadowed by another executable. |
| **Arguments** | String list → child program | **Element count**, positions, empty strings, spaces, quotes, Unicode, and special characters. |
| **Environment** | Key/value map → child process | Names, values, scope, secrets, and loader/module-controlling variables. |
| **Working directory** | Path `cwd` → child runtime context | Meaning of relative paths and access rights. |
| **`stdin`** | Input bytes/data → child | Byte contents, EOF, order, errors on pipe close. |
| **`stdout`/`stderr`** | Child → parent | Raw bytes or properly decoded text; separating data from diagnostics. |
| **Exit status** | Child termination → parent | Outcome defined by the program; never rely solely on visible output. |

**Preserving a path as one argument** and **preserving raw bytes of a file sent over `stdin`** are two distinct requirements needing separate APIs and verification checks.

## 2. How a Command String Differs from an `argv` List

Suppose the program `converter` expects:

```text
argv[0] = converter
argv[1] = --input
argv[2] = Báo cáo quý 4 (bản cuối).csv
argv[3] = --format
argv[4] = json
```

That is **five separate elements** (including the program name by `argv[0]` convention in many runtimes). None of the elements are wrapper quotes or stitched-together command strings.

### 2.1. Structured Passing

Idea:

```text
executable = /trusted/tools/converter
args = ["--input", "Báo cáo quý 4 (bản cuối).csv", "--format", "json"]
```

Each language's process API is responsible for constructing the platform-appropriate call. A filename with spaces remains **one element** in `args`.

### 2.2. Error-Prone Way: Concatenating Data into a Command String

```text
command = "converter --input " + filename + " --format json"
```

If the command is handed to a shell, the shell may:

- Split words on whitespace.
- Interpret quotes, backslashes, or carets.
- Expand `$VAR`, `%VAR%`, `!VAR!`.
- Process `;`, `&`, `&&`, `|`, `>`, `<`, `$()` according to **the respective shell's grammar**.
- Perform wildcard/glob expansion, command substitution, or redirection.

Even with benign data, the command can **lose its intended meaning**. With data from untrusted sources, **command injection** also occurs.

### 2.3. Do Not Equate Using an Array with Guaranteed Safety

An API taking `args` as an array **reduces** the risk of re-parsing by a shell, yet:

1. If `shell=True`/`shell: true` is enabled, passing an array **no longer guarantees** boundaries are preserved the way you expect.
2. If the actual executable is `cmd.exe`, `bash`, or `powershell.exe` with `-c`/`/c`/`-Command`, **the child shell itself** still parses the inner command string.
3. If the target program parses an argument as a query/command/config itself, data can still be interpreted at **that program's parser layer**.
4. A path starting with `-` can be interpreted by the CLI as an **option**, even when passed as a single argument.
5. On Windows, the underlying OS API accepts a command line as a **string**; the library layer must quote/serialize arguments and the child must parse them compatibly.

Therefore, the true criterion is **not being misinterpreted at any meaningful boundary**, rather than simply "used an array".

## 3. Unix/POSIX: `execve` Passes an Argument Vector

Conceptually, many Unix-like systems expose an API like:

```c
execve(path, argv, envp);
```

- `path` identifies the program requested to execute.
- `argv` is a null-pointer-terminated **vector of strings** per C convention.
- `envp` is the **environment string vector**.
- The new process inherits or receives resources such as file descriptors, working directory, and identity per OS mechanics.

Arguments in the vector **do not pass through a Bash parser** unless you explicitly choose to run Bash. If an element contains `a b`, `a&b`, `x;y`, or `$HOME`, the kernel does not split or expand it using shell grammar.

### 3.1. `argv` Is Not Unlimited Arbitrary Bytes

On Unix, many process API paths use NUL-terminated (`\0`) byte strings. Consequently:

- An argument **cannot contain an embedded NUL byte**.
- There is an OS/resource-limit cap on total size of arguments and environment.
- Argument bytes might not be valid UTF-8; the receiving application/language needs an appropriate decoding policy.
- Newlines can usually exist inside a single argument at the OS level, though the target tool may still reject them.

**Arbitrary binary content, especially containing NUL, is unsuitable for `argv`.** Use `stdin`, pipes, files, or structured IPC.

### 3.2. What Is a Shell For?

A shell is useful when you **intentionally** need pipelines, wildcards, redirection, expansion, or flow control:

```bash
find . -type f -name '*.txt' | wc -l
```

But when an application only wants to run **one** executable with specific arguments, there is no need to place a shell parser in between.

Do not mistake `execve` for a Bash command: it is a system-level API, whereas the shell's `exec` builtin replaces the shell process in its own context.

## 4. Windows: `CreateProcessW` Has No OS-Standard `argv` Vector

At the Win32 level, `CreateProcessW` takes key fields such as:

- Application name / executable path depending on how the API is used.
- **UTF-16 command-line string**.
- Environment block.
- Working directory.
- Startup information and handle inheritance flags.

Unlike `execve`, Windows **does not pass a unified `argv` vector** through the fundamental API. The program receives the command line and/or has its C runtime/library split it into arguments according to **that runtime/parser's rules**.

### 4.1. Why Is an Argument Array Still the Right Choice?

Python, .NET, Java, Go, Node.js, and other libraries usually offer an API taking an argument list. On Windows, they **serialize/quote** that list into a command line following rules used by common programs.

For child programs using a compatible parser, this preserves argument boundaries far better than **manual string concatenation**. Still, you cannot guarantee every Windows executable uses the exact same parser:

- Microsoft C runtime and `CommandLineToArgvW` have related quote/backslash rules, yet not every case is identical.
- An application may read the raw command line and parse it itself.
- `.bat`/`.cmd` files go through the CMD parser, which has its own control characters and expansion phases.
- Shell scripts run via PowerShell or Bash on Windows add their own parsing layer when invoked with `-Command`, `-c`, or `/c`.

### 4.2. Preserving Unicode Does Not Automatically Preserve Exact Bytes

Windows `CreateProcessW` uses UTF-16 strings for the command line. If the originating app has UTF-8 bytes, it must **decode** them into characters before calling the Windows API; the child program may **re-encode** them when writing files.

Thus, for Vietnamese paths, you must preserve **character strings** across command-line and path APIs. If you need to preserve **raw bytes** of a payload, send them via binary streams/files with an explicit contract instead of using `argv` as a container for raw bytes.

### 4.3. NUL Characters and Command-Line Limits

Like Unix APIs, a NUL-terminated Windows command-line string cannot represent embedded NULs as ordinary arguments. Command-line and environment length limits also apply depending on OS/API; never stuff large files or arbitrarily long JSON into arguments.

## 5. A Shell Layer Is Another Parser, Not a "Default API"

| Process Creation Method | Who Parses Content? | Common Risks |
| --- | --- | --- |
| Executable + argument list, no shell | API wrapper + child app's parser. | Windows quoting/parser quirks; app option injection. |
| `bash -c '...'` | Bash parses the `-c` string. | `$`, backticks, quotes, globs, pipes, redirection, `;`. |
| `cmd.exe /d /c "..."` | CMD parses the string after `/c`. | `%...%`, `!...!`, `^`, `&`, `|`, `(`, `)`, redirection. |
| `pwsh -Command '...'` | PowerShell parses command text. | `$`, `&`, quotes, script syntax, and native argument passing. |
| `powershell.exe -Command ...` | Windows PowerShell 5.1 parses command text. | Differs from PowerShell 7+ in native quoting/version. |

### 5.1. "Quotes Mean the Same Thing" Is a False Assumption

In Bash:

```bash
printf '%s\n' "one two"
```

In PowerShell:

```powershell
"one two"
```

In CMD:

```bat
echo "one two"
```

These three lines **do not produce the same kind of result**: Bash `printf` prints an argument containing a space, PowerShell outputs a string object, and CMD `echo` typically prints the literal quotes from the command line as well. Quotes also have different escaping and expansion rules.

**Never build a shared quoting function for Bash, CMD, and PowerShell.** If a shell is unavoidable, know the exact parser, number of parsing passes, and process identity.

### 5.2. An Example of Data Changing Meaning

Suppose a user supplies the filename:

```text
báo cáo & kiểm thử.txt
```

In CMD, `&` **can act as a command separator** if placed in an improperly protected command string:

```text
cmd.exe /c converter --input báo cáo & kiểm thử.txt
```

No malicious intent is required: just having `&` in the filename changes the command's structure. In a properly passed argument list to an executable without a shell, `&` is **a data character**, not a command chaining operator.

## 6. Using Python `subprocess`: Separating Executable and Arguments

Python provides `subprocess.run`, `Popen`, and related APIs. For most one-off tasks, start with `subprocess.run([...], shell=False)` (or omit `shell`, since `False` is default), specifying path, timeout, `cwd`, `env`, and output capture as needed.

### 6.1. Safe Pattern When the Tool Is a Trusted Executable

```python
import subprocess

tool = "/trusted/tools/converter"  # Illustrative; do not assume it exists.
filename = "Báo cáo quý 4 (bản cuối).csv"

# Run only if tool exists, is trusted, and input file is valid.
# result = subprocess.run(
#     [tool, "--input", filename, "--format", "json"],
#     shell=False,
#     stdout=subprocess.PIPE,
#     stderr=subprocess.PIPE,
#     check=False,
#     timeout=30,
# )
```

In this API:

- `tool` is the chosen executable; ideally a trusted, verified path.
- `"--input"` and `filename` are **two distinct arguments**.
- `shell=False` avoids invoking a shell to parse the command (mind the Windows `.bat`/`.cmd` caveat).
- `stdout=PIPE`, `stderr=PIPE` capture **bytes** unless `text=True`/`encoding` is enabled.
- `returncode` and timeout indicate whether the process completed under acceptable conditions.

### 6.2. Avoid `shell=True` When a Shell Is Unnecessary

```python
# DO NOT USE with untrusted input:
# subprocess.run("converter --input " + filename, shell=True)
```

This asks a shell to parse a **string**; data can turn into command syntax. Adding `shlex.quote` helps in **some** POSIX shell cases, but is not a quoting solution for CMD/PowerShell and does not replace using an `argv` list.

### 6.3. `.bat`/`.cmd` on Windows Must Be Evaluated Separately

On Windows, batch files may be processed via CMD by the OS or launcher **even when the application did not intentionally pass `shell=True`**, depending on invocation and library version/behavior. Therefore, **never claim `shell=False` automatically eliminates CMD parsing when the target is `.bat` or `.cmd`**.

If you must run a batch file with untrusted input:

- Prefer replacing it with an executable/API having a clear `argv` contract or a safely designed wrapper.
- Strictly control values and how they are passed to CMD.
- Read the `subprocess` documentation for your platform/Python version regarding batch files and `shell=True` in that scenario.
- Test `&`, `%`, `!`, `^`, quotes, and spaces on real Windows.
- Never assume one escaping strategy is safe across all parser layers.

## 7. Python Test: Verifying Every Argument Survives Intact

This example **requires no external tools**, only an authorized Python 3 runtime. The parent uses its own `sys.executable` interpreter to launch a child via `-c`; both pass arguments as a list.

```python
import json
import subprocess
import sys

samples = [
    "one two",            # whitespace
    "",                   # empty argument
    'quote " inside',     # double quote
    r"path\with\slashes", # backslash
    "alpha&beta|gamma",   # shell-significant characters
    "dữ liệu tiếng Việt",
    "emoji 😀",
    "line1\nline2",       # newline inside ONE argument
]

child_code = (
    "import json,sys;"
    "data=json.dumps(sys.argv[1:],ensure_ascii=False);"
    "sys.stdout.buffer.write(data.encode('utf-8'))"
)

result = subprocess.run(
    [sys.executable, "-c", child_code, *samples],
    shell=False,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

if result.returncode != 0:
    raise RuntimeError(
        "Child failed; inspect stderr only in a controlled environment"
    )

received = json.loads(result.stdout.decode("utf-8", errors="strict"))
assert received == samples, (received, samples)

print("PASS: argument list survived the process boundary")
print("Arguments:", len(received))
```

Expected: `PASS` and `Arguments: 8` in a typical Unicode-capable Python 3 CLI environment. If they do not match, **that is a signal to investigate**—never silently strip differing characters to make the test pass.

### 7.1. What Does This Test Prove?

- The child receives the exact count and order of `sys.argv[1:]` elements.
- An empty string remains a distinct element.
- Spaces, quotes, `&`, `|`, backslashes, and typical Unicode are not parsed by a shell because we did not ask for one.
- JSON text is explicitly **UTF-8 encoded** and decoded with strict UTF-8.
- Exit status is checked before trusting `stdout`.

### 7.2. What Does This Test **Not** Prove?

- It does not prove every Windows executable parses identically to a Python child.
- It does not prove binary arguments containing NUL are allowed.
- It does not prove the `converter` program has a safe option parser.
- It does not prove a file with that name exists or is readable.
- It does not prove `stdout` from **every** native tool is UTF-8.
- It does not prove arbitrary invalid byte sequences in Unix locales are preserved automatically.

This is a **regression test for a specific `argv` path**; for production guarantees, run tests against the real target executable and OS.

## 8. Option Injection: `argv` Preserved Yet Misinterpreted by the Program

Even when a pathname is passed as one exact argument, the CLI can still interpret it as an option if it starts with `-`.

Suppose the filename is:

```text
--output=other.txt
```

If invoked as:

```text
converter <filename>
```

the program may treat it as a **control parameter**, not a filename.

### 8.1. The `--` Separator When Supported by the CLI

Many Unix-convention CLIs support `--` to terminate options:

```python
# Illustrative only if the CLI supports --.
args = ["--", filename]
```

Yet **not every program supports `--`**. Some Windows tools use `/flag`, and some tools treat `-` specially as `stdin`. Read the target program's documentation.

### 8.2. Does Using an Explicit Path Prefix Work?

Some programs accept paths prefixed with `./` or absolute paths to distinguish them from options; however, not all CLIs/OSes treat them uniformly. Windows uses `\`, and `/` can even act as an option prefix in certain tools.

**Defend at the CLI's parser**, not just at the shell. Separate validation of option names, operands, and real paths.

## 9. `stdin` for Large Payloads or Arbitrary Bytes

If you need to transfer large JSON, binary files, random keys, or data containing NULs, **do not stuff them into `argv`**.

An alternative:

```text
parent bytes --stdin pipe--> child --stdout/stderr pipe--> parent
```

`stdin` can carry `00` bytes, newlines, and payloads exceeding command-line length limits, provided the child program reads `stdin` and uses a record/length framing protocol.

### 9.1. Python: Testing Raw Bytes Across Processes

Self-contained example without writing files:

```python
import subprocess
import sys

payload = b"\x00\x01\r\n" + "Việt 😀".encode("utf-8") + b"\xff"

child_code = (
    "import sys;"
    "data=sys.stdin.buffer.read();"
    "sys.stdout.buffer.write(data)"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    input=payload,  # bytes, do not use text=True
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

if result.returncode != 0:
    raise RuntimeError("Child did not complete successfully")

assert result.stdout == payload
print("PASS: binary stdin/stdout preserved", len(payload), "bytes")
```

The `\xff` byte is intentionally **invalid standalone UTF-8**. That causes no issue when handled as **bytes**, whereas calling `.decode("utf-8")` with a strict decoder on the whole payload raises an error. This is the crux: **do not automatically convert every stream to text**.

### 9.2. When to Use a File Instead of `stdin`?

A separate file can be appropriate when:

- The child needs random access or seeking.
- Data is too large for memory and needs streaming.
- The child API accepts only a file path.
- An artifact must be saved per business contract.

However, account for temp-file permissions, unique naming, cleanup, symlink races, disk quotas, and security impact. Never use a fixed temp path like `/tmp/input.txt` for sensitive multi-process data.

## 10. Bytes and Text Are Two Different I/O Modes

Python `subprocess.run` normally returns **bytes** when:

```python
stdout=subprocess.PIPE
```

and neither `text=True`, `encoding`, nor `universal_newlines` is set. When you set:

```python
text=True
```

Python **decodes** bytes to `str` and may **normalize line endings** per text mode.

### 10.1. When Exact Bytes Are Needed, Stay in Binary Mode

```python
result = subprocess.run(
    [sys.executable, "-c", "import sys;sys.stdout.buffer.write(b'\\r\\n')"],
    stdout=subprocess.PIPE,
    check=True,
)

assert result.stdout == b"\r\n"
```

Mind the two layers of escaping:

- The `child_code` string holds Python escapes so **the child produces bytes** `\r\n`.
- The parent receives raw bytes and compares directly.

To avoid confusion, store `child_code` in a separate variable as in Sections 7 and 9 rather than nesting multiple escape levels.

### 10.2. When Text Is Needed, Choose a Decoder Deliberately

```python
text = result.stdout.decode("utf-8", errors="strict")
```

Do this **only when the `stdout` contract is UTF-8**. Never assume from terminal font rendering or current code page that every native process outputs UTF-8.

Modes like `errors="replace"`/`errors="ignore"` can **lose information**. For critical business data, fail and report invalid bytes instead of making text merely "look clean".

### 10.3. UTF-16, BOM, and Newlines

A Windows native tool may output UTF-16LE, an OEM code page, or UTF-8 depending on API/configuration. If the true data is UTF-16LE, strict UTF-8 decoding will fail; if the tool already replaced characters with `?`, you **cannot recover the original Unicode** by changing the decoder.

Check the **source bytes**, producer encoder, and consumer contract. A BOM at the start of a stream may be metadata; never blindly strip `EF BB BF` if the protocol treats it as literal data.

## 11. `stdout`, `stderr`, and Exit Status Are Three Distinct Channels

In standard CLI applications:

- **`stdout`** is the primary channel for result data.
- **`stderr`** is the diagnostic channel, usable for errors/warnings.
- **Exit status** is how the process reports completion outcome to the parent per its own contract.

A program can write valid `stdout` and then exit nonzero on a final step; or exit `0` while printing warnings to `stderr`. **Never equate "non-empty `stderr`" with failure** or "non-empty `stdout`" with success.

### 11.1. Capturing Status Alongside the Call

In Python:

```python
result = subprocess.run(
    [sys.executable, "-c", "raise SystemExit(7)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
)
print(result.returncode)  # 7
```

This is a finite child creating no files. With `check=True`, `subprocess.run` raises `CalledProcessError` on nonzero return codes; handle the exception and clarify the target tool's semantics.

### 11.2. Exit Codes Do Not Share the Same Meaning Across Tools

Many CLIs use `0` for success and nonzero for error. Yet some use code `1` for "no results found", or a **bitmask** for status flags.

Treating every nonzero code as "system broken" can misreport outcomes; ignoring every nonzero code hides real failures. Read **the specific executable's documentation** and design clear classification.

### 11.3. Signals on POSIX

A process terminated by a signal can be reported differently from a normal exit code. In Python `subprocess`, a **negative** `returncode` on POSIX can indicate termination by signal `-N`. Do not apply the `-N` convention directly on Windows.

Never assume a single status format across all OSes and APIs.

## 12. Avoiding Deadlocks When Reading `stdout`/`stderr`

A child can write huge numbers of bytes to `stdout` and `stderr`. Pipes have **finite buffers**; if the parent simply waits for the process to exit without draining pipes, the child can block once a pipe fills.

### 12.1. Deadlock-Prone Pattern

```python
# DO NOT use for children with large output:
# p = subprocess.Popen([tool], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
# p.wait()               # child can block on a full pipe
# data = p.stdout.read()
```

### 12.2. Pattern Suitable for Moderate Output

```python
result = subprocess.run(
    [sys.executable, "-c", "print('ok')"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=10,
    check=False,
)
```

`run` uses an appropriate collection mechanism (based on `communicate`) to service both pipes while waiting. However, `capture_output`/`PIPE` still **buffers all output in RAM**: do not use it as a default for multi-gigabyte data.

### 12.3. Streaming and Resource Limits

For large output:

- Stream chunks to a file or bounded processor rather than buffering all in RAM.
- If using `Popen` directly, read/coordinate `stdout` and `stderr` concurrently to avoid blocking.
- Use a bounded, redacted logger with backpressure.
- Merging `stderr` into `stdout` loses channel separation and semantic ordering.
- Close handles/pipes after use, handle timeouts/cancellation, and wait for the child per API.

**A process hanging because of a full pipe cannot be fixed by increasing the timeout indefinitely.**

## 13. `cwd`: Relative Paths Belong to the Child Process Context

Process creation APIs usually let you set a separate **working directory**. Python example:

```python
# Illustrative; do not run if the directory does not exist.
# subprocess.run([tool, "--config", "settings.json"], cwd="/trusted/project")
```

The child resolves `settings.json` relative to **the child's working directory** (unless the tool has custom path semantics). This differs from the executable's directory and the source script's directory.

### 13.1. Why Do Paths Fail on CI?

An IDE, interactive shell, cron, `systemd` unit, Windows Service, and CI runner can launch apps from different directories. Relative paths therefore point to different files or fail to exist.

For consistency:

- Set an explicit, accessible `cwd`.
- Use full configuration paths where appropriate.
- Never assume `.` is the script's directory.
- Verify the workspace root, symlinks, and permissions along the full path.

### 13.2. `cwd` Is Not a Sandbox

Setting `cwd` to a directory does not prevent the child from reading/writing other directories if OS permissions permit. If the child can run arbitrary operations, it can still access absolute paths.

Use a **dedicated** sandbox, container isolation, or least privilege—never use working directory as a security boundary.

## 14. Environment: Passing Values Deliberately to the Child

Process APIs typically allow constructing an **environment map** for the child. Key variables include:

- `PATH`, `PATHEXT`: shell/OS executable lookup.
- `HOME`, `USERPROFILE`, `TMPDIR`, `TEMP`: user/temp directories.
- `PYTHONPATH`, `PSModulePath`, `CLASSPATH`: module/class lookup.
- `LD_LIBRARY_PATH`, `DYLD_*`, or loader settings: native libraries.
- `LANG`, `LC_ALL`, code page/locale: how certain tools handle text.
- Tokens, URLs, endpoints, or credentials: potentially highly sensitive.

### 14.1. Python: Copy and Adjust Only Necessary Variables

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["DEMO_MODE"] = "test"

result = subprocess.run(
    [sys.executable, "-c", "import os;print(os.environ['DEMO_MODE'])"],
    env=child_env,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=True,
)

assert result.stdout.strip() == b"test"
```

This does not modify the parent's environment. However, **copying the entire `env`** means the child also receives existing secrets. If the child is untrusted, build an **allowlist** instead of blindly copying; also include the minimum variables the runtime needs to function.

### 14.2. Environment Variables Also Cannot Contain Arbitrary NULs

OS APIs impose structure on environments: names/values cannot arbitrarily contain NUL bytes; on many systems names cannot contain `=`. Windows also applies case-insensitive rules to environment names in typical APIs.

For binary data, use pipes/files/IPC rather than encoding arbitrary bytes into environment values.

### 14.3. Changing the Child's `PATH` Can Change Which Executable Is Selected

If `executable` is resolved by name and the child environment has a different `PATH`, libraries may use the **parent's** or **child's** `PATH` depending on API/platform when locating the program. Python's `subprocess` documents differences between POSIX and Windows regarding `env` and `cwd` during executable lookup.

For strict workflows, resolve a **trusted absolute executable path** before creating the process and verify its version rather than relying on implicit `PATH` inheritance.

## 15. Process Account, Permissions, and Inherited Handles

Preserving data does not mean the child gets higher privileges or automatically inherits the file handles you expect.

### 15.1. Access Permissions

- On Linux/Unix, the child is subject to UID/GID, groups, capabilities, mounts/ACLs, and sandboxes.
- On Windows, the child usually receives an access token per the launcher; UAC, DACLs, privileges, and share permissions may restrict it.
- An existing `cwd` without traverse permission can cause the launch to fail.
- An existing input file without read permission still cannot be opened.
- An executable lacking execute permission will not run merely because arguments are quoted properly.

**Never use root/Administrator to mask quoting or path errors.**

### 15.2. File Descriptors/Handles

On POSIX, file descriptors may be inherited or closed on `exec` depending on `FD_CLOEXEC` and API configuration. Windows has its own handle-inheritance rules.

Risks if misconfigured:

- Child holds a pipe handle open, preventing the parent from **ever seeing EOF**.
- Child accidentally receives unauthorized sockets, files, or credential handles.
- An unclosed pipe causes processes to hang waiting for exit.
- Missing cleanup leaks file descriptors/handles.

Prefer the safe defaults of modern libraries, pass only required handles, and close them on a clear lifecycle.

## 16. Runtime Duration, Timeouts, and Resource Cleanup

A process can fail to finish due to waiting for input, full pipes, internal deadlocks, or long-running work. A solid API should support:

- Reasonable timeouts for the task.
- Cancellation tied to the request/job lifecycle.
- Closing `stdin` once all input is sent so the child sees EOF.
- Collecting or streaming `stdout`/`stderr` per policy.
- Capturing exit status and handling process-creation errors.
- Cleaning up processes and temporary resources without deleting unintended files.
- Managing **descendant processes** if the child spawns a process tree.

### 16.1. Timeouts Do Not Always Kill the Entire Process Tree

For instance, `subprocess.run(..., timeout=...)` handles timeout for **the managed direct child**, without a universal promise to stop every grandchild spawned by that child. Likewise, `Process.Kill()` or `child.kill()` semantics vary across OSes and API/runtime versions.

When an application calls tools that may spawn subprocesses, design **OS-appropriate process groups/sessions/job objects** and cleanup. Do not issue a generic `kill` expecting identical results on Windows and Linux.

### 16.2. Distinguish Launch Errors from Errors While Running

Two error categories:

1. **Failed to create process:** missing executable, insufficient permissions, invalid working directory, invalid arguments, resource exhaustion.
2. **Child ran and exited nonzero:** business error, missing input file, invalid options, runtime dependency failure, signal.

In Python, `FileNotFoundError` from `subprocess.run` is normally a **launch error**, whereas `CompletedProcess.returncode != 0` is an error **after the child ran**. Log/monitor both categories separately.

## 17. Node.js: `spawn`/`execFile` vs. `exec`

Node.js provides several ways to create processes:

| API | Typical Use | Notes |
| --- | --- | --- |
| `spawn(file, args, options)` | Launch file with **argument array**, stream I/O. | No shell by default, unless `shell` is enabled. |
| `execFile(file, args, options, callback)` | Run executable and capture output via callback/buffer. | No shell by default; output usually capped by `maxBuffer`. |
| `exec(command, options, callback)` | Run **command string** via shell. | Shell parsing, injection risk with untrusted input. |
| `fork(modulePath, args, options)` | Launch a Node.js child specialized for modules/IPC. | Not raw POSIX `fork()`. |

### 17.1. `spawn` with an Argument Array

Illustrative example only; `worker.js` must exist and be trusted:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  process.execPath,
  ["worker.js", "Báo cáo có dấu cách & ký tự |"],
  {
    shell: false,
    stdio: ["ignore", "pipe", "pipe"],
  }
);

const stdoutChunks = [];
const stderrChunks = [];

child.stdout.on("data", chunk => stdoutChunks.push(chunk));
child.stderr.on("data", chunk => stderrChunks.push(chunk));

child.on("error", error => {
  console.error("Failed to start:", error.message);
});

child.on("close", (code, signal) => {
  const stdout = Buffer.concat(stdoutChunks);
  const stderr = Buffer.concat(stderrChunks);
  // Decode only if encoding is verified; if binary, keep Buffer.
  console.log({ code, signal, stdoutBytes: stdout.length, stderrBytes: stderr.length });
});
```

This snippet does not bound total memory, so it fits small outputs only. In real applications, use streaming/bounded buffering, cancellation, check `code`/`signal`, and distinguish `error` from `close`.

### 17.2. Why Does `exec` Require Caution?

```javascript
// DO NOT use with untrusted filenames/arguments:
const command = "converter --input " + userFilename;
// exec(command);
```

`exec` asks a shell to process a command string. When running an executable with arguments, prefer `spawn` or `execFile` rather than choosing `exec` for convenience.

### 17.3. Batch Files on Windows

On Windows, `.bat`/`.cmd` files do not behave like ordinary native executables across default `execFile`/`spawn` calls. Node.js documents using `exec`, `spawn` with `shell: true`, or launching CMD as appropriate.

That **reintroduces a CMD parser boundary**. Pass only controlled inputs and avoid arbitrary command strings; when possible, use an executable/wrapper communicating over `argv` or `stdin`.

## 18. Java: `ProcessBuilder` Instead of Command Concatenation

Java `ProcessBuilder` accepts command parts separately and supports configuring working directory, environment, and redirection.

```java
import java.io.IOException;
import java.util.List;

public class Demo {
    public static void main(String[] args) throws IOException, InterruptedException {
        // Structural example only; tool may not exist.
        ProcessBuilder pb = new ProcessBuilder(
            "/trusted/tools/converter",
            "--input",
            "Báo cáo quý 4.csv",
            "--format",
            "json"
        );

        // pb.directory(new java.io.File("/trusted/project"));
        // pb.environment().put("DEMO_MODE", "test");
        // Process process = pb.start();
        // ... read stdin/stdout/stderr appropriately ...
        // int code = process.waitFor();
    }
}
```

`ProcessBuilder` does not automatically invoke a shell to parse `"--input"` and the filename as a command string. Yet on Windows, the JVM still must serialize arguments into a command line, and child parsers may have quirks.

### 18.1. Do Not Use `Runtime.exec(String)` as a Cross-Platform Shell

A Java call like `Runtime.exec("converter --input filename")` **is not** a "run Bash command" API. It tokenizes strings differently from shells and does not preserve quoting the way authors often expect. For arguments, prefer `ProcessBuilder(String...)` or list overloads.

### 18.2. Streams in Java Must Be Handled

Never call `waitFor()` alone if the child writes heavily to unread `stdout`/`stderr` pipes; deadlocks can occur. Use designed redirects or concurrent stream consumption with capacity and lifecycle controls.

`ProcessBuilder.redirectErrorStream(true)` merges `stderr` into `stdout`, which **loses separation** between the two streams; do not enable it if business protocols require separating them.

## 19. Go: `os/exec.Command` and Output Bytes

Go provides `os/exec` to invoke executables with arguments; `exec.Command` **does not invoke a shell automatically**.

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    tool := "/trusted/tools/converter" // Example; do not assume it exists.
    filename := "Báo cáo quý 4.csv"

    cmd := exec.Command(tool, "--input", filename, "--format", "json")
    // cmd.Dir = "/trusted/project"
    // cmd.Env = append(os.Environ(), "DEMO_MODE=test")

    _ = cmd
    fmt.Println("Example has", len(filename), "bytes in its Go string")
}
```

Use `cmd.Output()` when contextual `stdout` bytes are needed and `cmd.CombinedOutput()` when you also want `stderr` (though merging loses channel separation). Those APIs **accumulate output in memory**.

### 19.1. Note on `len` of a Go String

In Go, `len(string)` counts **bytes** of the UTF-8 contents stored in the string, not Unicode code points. Hence `len(filename)` in the example **does not** measure human-visible characters.

If you need code-point handling, use `utf8.RuneCountInString` or range iteration. To verify argument preservation, compare strings directly in the child rather than slicing by arbitrary byte offsets.

### 19.2. Timeout/Cancel in Go

For potentially long jobs, `exec.CommandContext(ctx, ...)` supports context-based cancellation. As with other APIs, stopping one process does not guarantee stopping all descendants; design process lifecycles per OS.

## 20. .NET: `ProcessStartInfo.ArgumentList` and Windows Boundaries

In modern .NET, `ProcessStartInfo` exposes `ArgumentList` to add each argument individually, avoiding manual string concatenation.

```csharp
using System;
using System.Diagnostics;

var psi = new ProcessStartInfo
{
    FileName = "/trusted/tools/converter", // Example; not guaranteed to exist.
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
};

psi.ArgumentList.Add("--input");
psi.ArgumentList.Add("Báo cáo quý 4.csv");
psi.ArgumentList.Add("--format");
psi.ArgumentList.Add("json");

// using var process = Process.Start(psi);
// ... read streams, wait for exit, and inspect ExitCode ...
```

**Important conditions:**

- `ArgumentList` belongs to **modern .NET implementations**; it is not present by default in the `.NET Framework` used by Windows PowerShell 5.1.
- `UseShellExecute = false` selects direct process creation and enables stream redirection where supported; it should not be confused with "never runs a shell app" in every scenario.
- On Windows, there is still a **serialization step from argument list to command line** plus the child's parser.
- On Linux, process creation uses corresponding POSIX mechanisms.

### 20.1. `Arguments` Is a Single String

`ProcessStartInfo.Arguments` is **one string**. If you concatenate:

```csharp
// DO NOT use with untrusted userFilename:
psi.Arguments = "--input " + userFilename;
```

you bear responsibility for how the application parses it. In modern .NET, prefer `ArgumentList` whenever possible. Never mix `ArgumentList` and `Arguments` expecting them to merge automatically.

### 20.2. PowerShell `Start-Process -ArgumentList` May Not Preserve Arrays

The `-ArgumentList` parameter name on `Start-Process` can mislead learners into thinking it behaves identically to `ProcessStartInfo.ArgumentList`, yet in several PowerShell versions the cmdlet **joins elements into a single string** before creating the process. Thus strings with quotes, spaces, or empty arguments require extra verification.

Do not treat `Start-Process -ArgumentList @(...)` as proof that the child receives exact `argv` across all versions. For strict data-preservation requirements, use an API with an explicit contract, run regression tests on the child, and choose an appropriate runtime.

## 21. PowerShell: Call Operator, Native Argument Passing, and Versions

In PowerShell, the call operator `&` invokes a command by path or command expression:

```powershell
$exe = 'C:\Trusted\Tools\converter.exe'  # Illustrative path only.
$argsForTool = @('--input', 'Báo cáo quý 4.csv', '--format', 'json')

# Only when exe exists and has been verified:
# & $exe @argsForTool
# $code = $LASTEXITCODE
```

**Never** concatenate a string and hand it to `Invoke-Expression`:

```powershell
# UNSAFE with untrusted input:
# Invoke-Expression ("& " + $exe + " --input " + $filename)
```

`Invoke-Expression` can **parse data as PowerShell code**. `& $exe @argsForTool` preserves the intent of separate arguments much better when calling native executables, subject to version and parser caveats.

### 21.1. Differences Between Windows PowerShell 5.1 and PowerShell 7.3+

Windows PowerShell 5.1 uses legacy native argument passing, which can drop empty arguments or alter quoting in certain cases. PowerShell 7.3+ introduces improvements and `$PSNativeCommandArgumentPassing`, with modes having distinct effects on Windows.

**Never assume** `& $exe @args` builds identical `argv` across every PowerShell version, especially when:

- Empty arguments `''` are present.
- Literal quotes appear inside values.
- Backslashes precede quotes.
- The target is `.bat`/`.cmd` or a legacy Windows program.
- The native tool uses a custom command-line parser.

In these cases, test against the target executable or a small program that prints received args.

### 21.2. Stop-Parsing Token `--%`

PowerShell on Windows has the stop-parsing token `--%` for certain native command contexts. It has variable-expansion and scope limitations; it is neither a portable quoting mechanism for PowerShell on Linux/macOS nor a substitute for `ArgumentList`.

Specifically, never use `--%` to try to "rescue" a command built by concatenating untrusted data.

## 22. CMD, `cmd /c`, and Multiple Parser Layers

CMD has metacharacters such as `&`, `|`, `<`, `>`, `^`, `%`, `!`, `(`, `)`. `cmd /d /c ...` instructs CMD to parse a **command string**. Some tokens may also expand at different stages inside parenthesized blocks or under `DelayedExpansion`.

### 22.1. Why Is "Wrapping in Double Quotes" Insufficient?

If a user-controlled value contains a double quote, concatenating:

```bat
rem UNSAFE if INPUT is untrusted:
rem cmd /d /c converter --input "%INPUT%"
```

lets the quote break out of boundaries, causing trailing characters to be parsed as command syntax. `call` can also trigger **re-expansion**. Never write a manual sanitizer that merely replaces `&` with `^&` and treat it as safe across all parsing passes.

### 22.2. `start` Has a Special "Title" Argument

In CMD:

```bat
start "" /wait "C:\Trusted\Tools\converter.exe" "--help"
```

The leading empty string after `start` is normally the **window title** in CMD syntax, not an empty argument sent to the target program. `/wait` tells `start` to wait per its rules.

This illustrates that **shell grammar can assign special meaning to parameters**, which you cannot deduce simply by seeing two quotes on a command line.

### 22.3. Batch-to-Batch Calls Need `call` to Return

Inside a batch file:

```bat
call ".\trusted-child.cmd"
set "CHILD_STATUS=%ERRORLEVEL%"
```

`call` is a control-flow mechanism to invoke another batch file and return to the caller; **it does not make argument escaping safe**. When a child batch receives arbitrary data, `%1`, `%~1`, and `%*` expansion can introduce additional risks.

## 23. Untrusted Data: Four Injection Classes to Separate

| Class | Example | Risk |
| --- | --- | --- |
| **Shell command injection** | Concatenating user text into `bash -c`, `cmd /c`, `Invoke-Expression`. | Data becomes command syntax. |
| **Option/argument injection** | Filename `--output=...` sent to CLI. | CLI interprets data as a control option. |
| **Module/executable path hijacking** | `PATH`, `PYTHONPATH`, `PSModulePath`, DLL loader paths pointing to writable folders. | Runs an untrusted executable/code. |
| **Payload parser injection** | CLI treats an argument as SQL, regex, config, template, or control URL. | `argv` preserved, yet interpreted by business parser. |

**No single escaping function fixes all four classes.**

### 23.1. Design Principles

1. **Choose a trusted executable** via absolute path when needed.
2. Pass **separate-element arguments**, avoiding shells when unnecessary.
3. Verify **CLI semantics** and use `--` where supported.
4. Pass large/binary payloads via `stdin` or files with clear contracts.
5. Never place untrusted data into `-c`, `/c`, `-Command`, or a shell string.
6. Never include untrusted directories in search paths.
7. Run with least process privilege and bounded resources.
8. Read `stdout`/`stderr` per protocol and check return codes.
9. Test edge cases and malicious-looking strings **as data**, without executing payloads.
10. Review every spot where the child parses an argument into configuration or code.

### 23.2. Caution with Secrets

Arguments can appear in process listings, diagnostics, telemetry, or crash dumps depending on OS/tool. Environment variables also carry exposure risks via logs and process inspection.

For credentials:

- Prefer managed secret managers/credential helpers.
- Use `stdin`, protected pipes/IPC, or dedicated authentication APIs when supported by the tool.
- Avoid putting tokens in `argv`, shell history, and logs.
- Restrict user permissions, file descriptors, and secret lifetimes.
- Do not assume `stdin` is unconditionally secret: still account for process trust, logging, permissions, and memory.

## 24. Encoding, Locale, and Unicode Across Process APIs

An argument element in Python/Java/.NET is normally a **Unicode string** at the language level. However:

- Unix APIs may use byte strings and locale/filesystem encodings.
- Windows APIs typically use UTF-16 (`CreateProcessW`), yet target programs may use ANSI APIs/legacy code pages.
- `stdout`/`stderr` are streams; native programs choose their own encodings.
- Terminal font/rendering is no proof that raw bytes were preserved.

### 24.1. Character `é` vs. Underlying Bytes

`é` is U+00E9. When encoded:

```text
UTF-8:     C3 A9
UTF-16LE:  E9 00
```

Both represent **the same character**. Testing Unicode argument equality differs from comparing raw `stdout` bytes. Section 7's test verifies **argument strings**, while Section 9's test verifies **byte pipes**.

### 24.2. Lost Data Cannot Be "Converted Back" by Switching Code Pages

If an encoder replaced an unrepresentable character with `?`, the original data is gone from the stream. If a decoder replaced bad bytes with `�`, you need **the original raw bytes** to decode properly.

Never run repeated encode/decode passes just to make text look plausible. Determine encoding from the child's contract, use strict decoders, and retain raw bytes when debugging.

### 24.3. Newlines and Length

With text mode enabled, libraries may convert `\r\n` ↔ `\n`. If a protocol is sensitive to line endings, checksums, or binary content, use byte mode.

If the protocol consists strictly of text records, explicitly define newline policy, BOM handling, decode errors, and record framing. Never use `splitlines()` to split payloads where newlines can appear inside a field.

## 25. Observing Child Processes Without Altering Data

To debug accurately, **do not merely print a reconstructed command string** and guess what the child received. Record appropriate diagnostics:

- Verified executable path/version.
- Argument count and **length/classification** per argument, omitting secrets.
- Which important environment variable **names** were set.
- Child working directory.
- `stdin`/`stdout` mode: bytes vs. text, explicit encoding.
- Exit status, timeouts, and error categories.
- Start/end timestamps and resource consumption.
- Round-trip test results with **non-sensitive dummy data**.

### 25.1. Why "I Escaped It Properly" Is Not Enough

If you only log:

```text
converter --input "a b.txt"
```

you cannot tell whether that was:

1. A string intended for a shell.
2. An `ArgumentList` object formatted as a string for debugging.
3. A raw Windows command line.
4. Output reformatted by the CLI after parsing.

**Quotes in a log do not prove whether quotes were literal data or display formatting.**

### 25.2. JSON Protocols Help Test Arguments

A test child can emit a JSON array containing every argument it received, using `ensure_ascii`/UTF-8 or an appropriate JSON encoder. The parent parses it and compares **elements**, not a displayed command string.

If the child is an unmodifiable native tool, use a **controlled test wrapper** or integration tests via official APIs/behavior. Never run malicious-input experiments in production.

## 26. Common Errors and Classification

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| Path with spaces split into parts | Concatenated command string / shell split. | Use argument list; test child `argv`. |
| `&` runs two commands | CMD/Bash metacharacter parsed. | Eliminate shell string for data. |
| `''` disappears | Legacy native argument passing/quoting. | Test zero-length argument on target OS/runtime. |
| `"`/`\` lost or doubled | Windows quoting/parser mismatch. | Verify serializer and executable's parser. |
| `--name` treated as option | CLI option parser. | `--` if supported, or path validation/prefix strategy. |
| Garbled Unicode despite valid bytes | Wrong decode/encode/legacy API. | Capture raw bytes, verify contract. |
| `stdout` has `00` bytes, decode fails | Binary data or UTF-16. | Keep bytes/inspect BOM, decode properly. |
| Child "hangs" | Full pipe, unclosed `stdin`, awaiting interaction. | `communicate`/streaming and EOF. |
| Timeout yet sub-processes keep running | Stopped only the direct child. | Manage process groups/trees/job objects. |
| Tool picks right build locally, wrong in CI | Different `PATH`/`cwd`/env/launcher. | Log trusted executable path and version. |
| `FileNotFoundError` from API | Failed to spawn/bad path/`cwd`/loader. | Distinguish spawn failure from child nonzero. |
| Output present despite nonzero status | Child errored mid/post output. | Capture `returncode` and validate output contract. |
| `stderr` non-empty yet status 0 | Warnings/progress written to `stderr`. | Follow tool docs; do not fail blindly. |
| `.cmd` with `shell=False` still parses CMD | Batch files need CMD interpreter on Windows. | Test separately on Windows; never assume strict array safety. |
| `Start-Process -ArgumentList` corrupts args | Cmdlet may join elements into a string. | Use appropriate API and `argv` round-trip test. |
| Tool reads wrong relative file | Child `cwd` differs from expectation. | Set `cwd`/path explicitly and check permissions. |
| Secrets leaked in logs | Printed command/env/raw `stderr` with tokens. | Redact and use proper secret protocols. |
| Environment variable never reaches child | Filtered/replaced by launcher. | Inspect child environment with proper permissions. |
| Child reports missing DLL/shared lib | Loader/dependency error, not `argv`. | Check loader search paths, ABI, permissions. |

## 27. Designing CLI Interfaces So Data Is Not Mistaken for Code

If you **author the child program itself**, design an interface that is easy to invoke safely:

1. Parse arguments deterministically, supporting `--` to end options where appropriate.
2. Provide `--input-file`, `--output-file`, or `--input -` (`stdin`) with clear semantics.
3. Never silently execute shell commands concatenated from filenames.
4. Support JSON/NDJSON or binary stream modes for complex payloads.
5. Separate `stdout` data from `stderr` diagnostics whenever possible.
6. Document `stdout` encoding and newline policy.
7. Publish an explicit table of exit code meanings.
8. Provide non-interactive flags so CI never blocks on a terminal prompt.
9. Validate paths using filesystem APIs and real permissions, not just string prefixes.
10. Preserve Unicode characters in logs and error messages.
11. Enforce size/timeout bounds to prevent resource exhaustion.
12. Provide a side-effect-free command to inspect version/capabilities.

A clear interface enables callers to write **shell-free** code and integrate smoothly across Windows, Linux, and macOS.

## 28. End-to-End CI Verification Workflow

A reliable CI job should test layers independently:

### Step 1 — Pin Runtime and Tools

Pin versions of Python/Node/Java/.NET/Go and child executables; avoid arbitrary `PATH` reliance.

### Step 2 — `argv` Round-Trip Tests

Test samples such as:

```text
plain
one two
<empty string>
a"b
path\with\backslashes
a&b|c
--looks-like-option
Việt 😀
line1<newline>line2
```

During testing, **these are data**, not commands for a shell to process.

### Step 3 — `stdin`/`stdout` Byte Tests

Test byte sequences:

```text
00 01 0A 0D C3 A9 FF
```

Use byte mode whenever **exact bytes** are required; compare hashes/equality, not just terminal display.

### Step 4 — Error and Resource Limit Tests

- Missing executable.
- Invalid working directory.
- Input rejected by the CLI.
- Child returning nonzero.
- Child writing to `stderr`.
- Child waiting on `stdin` or exceeding timeout.
- Output exceeding buffer limits.
- Process canceled mid-write.

### Step 5 — Cross-Platform Comparison

Run on **every platform supported by the product**:

| Platform | Key Focus Areas |
| --- | --- |
| Linux + Python/Node/Go | `execve` arguments, POSIX paths, locale, signals, loader. |
| macOS | POSIX arguments, `dyld`, filesystem, sandbox, encoding. |
| Windows + Python/.NET | `CreateProcessW`, quoting/backslashes, empty arguments, command-line parser. |
| Windows + CMD/PowerShell | Batch parser, version-dependent native argument passing, code pages. |

### Step 6 — Observe Without Leaking Information

Log error types, lengths, statuses, and non-sensitive metadata; **never dump tokens from `argv`/env**, customer data, or temp files.

### Step 7 — Define Rollback

If migrating a process API from command strings to argument lists alters legacy tool behavior, keep regression tests and a rollback plan to the prior wrapper version or a safe replacement tool—**never revert to untrusted command strings as a quick fix**.

## 29. Checklist Before Promoting Process Invocations to Production

- [ ] Trusted executable source, explicit path, and pinned version?
- [ ] API accepts an argument **list** rather than a shell command string?
- [ ] If a shell is used, is it strictly necessary and are inputs constrained?
- [ ] Can arguments contain spaces, quotes, backslashes, Unicode, or empty strings?
- [ ] Do `.bat`/`.cmd` targets or shell `-c` add extra parser boundaries?
- [ ] Does the CLI accept `--` or special rules for operands starting with `-`?
- [ ] Are NUL bytes or large payloads routed through `stdin`/files instead?
- [ ] Do you need Unicode string comparison or raw byte comparison?
- [ ] Are `stdout`/`stderr` encodings defined and strictly decoded where appropriate?
- [ ] Is deadlock prevention implemented when reading two pipes?
- [ ] Are output memory and execution time bounded?
- [ ] Are exit statuses, spawn errors, and timeouts handled separately?
- [ ] Are CWD and relative paths controlled?
- [ ] Is the environment allowlisted or minimized?
- [ ] Does the child have appropriate file/working-directory permissions without excess privileges?
- [ ] Are executable/module/DLL search paths trusted?
- [ ] Are file descriptors/handles closed and prevented from leaking to the child?
- [ ] Does cleanup handle descendant processes when needed?
- [ ] Are credentials kept out of `argv` and logs?
- [ ] Tested on real Windows/POSIX targets instead of a single dev-machine shell?

## 30. Practice Exercises

### Exercise A — One Filename: Multiple Elements or One Element?

Given the filename:

```text
Báo cáo quý 4 (bản cuối).csv
```

Design `executable` and `args` so the filename reaches the child as **a single argument**. Explain why concatenating the filename into an unquoted command string breaks semantics.

### Exercise B — Identify the Shell Boundary

Classify each invocation below: uses a shell or does not use a shell?

```python
subprocess.run([tool, "--input", filename], shell=False)
subprocess.run("tool --input " + filename, shell=True)
```

```javascript
spawn(tool, ["--input", filename], {shell: false});
exec("tool --input " + filename);
```

State the risks of each approach with inputs containing quotes and `&`.

### Exercise C — POSIX `argv` and the NUL Limit

Why can a POSIX argument contain newlines yet not contain a `00` byte? If a payload is binary containing NUL bytes, should you choose `stdin`, a file, or an argument? How must framing be defined?

### Exercise D — Windows Has No Standard `argv` API Like `execve`

Compare `execve(path, argv, envp)` with `CreateProcessW`. Why do Python/.NET still offer argument lists on Windows? Why might an executable that parses its own raw command line receive different data from one using the Microsoft C runtime?

### Exercise E — Python `argv` Round-Trip

Run Section 7's example in a Python 3 test environment. Add `"--looks-like-option"` and `'"quoted"'`. Verify the JSON array returned by the child has **the exact element count and values**. Which conclusions may you **not** generalize from this test to all executables?

### Exercise F — Empty Strings and Quotes

Given the data:

```text
["", "a b", "x\"y", "a\\b"]
```

Explain the difference between **string data inside a programming language** and **representation/quoting for a shell parser**. Why does logging a displayed command string not prove the child received an empty argument properly?

### Exercise G — Option Injection

A valid file is named `--verbose`. Even when the filename is passed as one argument, why can the CLI misinterpret it? When does `--` help? What should you do if the CLI does not support `--`?

### Exercise H — Binary `stdin`/`stdout`

Run Section 9.1's example and check equality of `result.stdout` against a payload containing NUL, CRLF, UTF-8, and `FF`. Why does `.decode("utf-8", errors="strict")` fail on the full payload? When should binary mode be used?

### Exercise I — `stdout`/`stderr` and Status

One tool prints valid JSON to `stdout` and returns exit code `3`. Another tool prints a warning to `stderr` and returns `0`. Design how the parent classifies both. Why are neither "non-empty `stdout`" nor "non-empty `stderr`" sufficient to determine success?

### Exercise J — Pipe Deadlock

Why can `Popen(stdout=PIPE, stderr=PIPE)` followed by `wait()` before reading hang? How do `communicate` or `subprocess.run` help? If output is huge, why must you still use streaming/bounded buffers?

### Exercise K — Unicode and Code Pages

Given `é` encoded as `C3 A9` in UTF-8 and `E9 00` in UTF-16LE. If a legacy Windows program uses a different code page, at which step can corruption occur? Why does changing the terminal font not fix mis-encoded data?

### Exercise L — Node `child_process`

Distinguish `spawn`, `execFile`, `exec`, and `fork`. Choose an API for three scenarios: a tool outputting a large file via `stdout`; a tool printing short text; a Node module task needing IPC. State the risks of `shell: true` with arbitrary filenames.

### Exercise M — Java `ProcessBuilder`

A Java app needs to run a native CLI with a filename containing spaces. Write a `ProcessBuilder` call passing each argument separately and setting `directory` when needed. Why is `Runtime.exec(String)` not a cross-platform shell parser?

### Exercise N — Go `exec.Command`

Write a Go `exec.Command(tool, "--input", filename)` description and explain why `len(filename)` is not the Unicode code-point count. For jobs with timeouts, why pick `CommandContext` and why must you still care about descendant processes?

### Exercise O — .NET `ArgumentList`

In modern .NET, distinguish `ProcessStartInfo.ArgumentList` from `Arguments`. Why is `UseShellExecute=false` useful for redirection, and why does Windows still have the child's parser? Can Windows PowerShell 5.1 always use the exact same newer API?

### Exercise P — PowerShell `&` and `Start-Process`

Compare `& $exe @argsForTool`, `Start-Process -ArgumentList`, and `Invoke-Expression`. Why can `Start-Process` accepting an array still construct an unexpected argument string? Why must PowerShell 7.3+ be tested separately from Windows PowerShell 5.1?

### Exercise Q — CMD and Batch

A filename containing `&`, `%`, and `!` is passed via `cmd.exe /c` to a batch script. List the parser phases that can alter the data, especially delayed expansion and `call`. Why can you not reuse a Bash escaping function for CMD?

### Exercise R — Environment and CWD

A child works in a terminal yet fails in CI. Build a checklist covering: executable absolute path, current working directory, `PATH`, module paths, locale, child `env`, process identity, and permissions. Why is passing the entire environment not automatically safe?

### Exercise S — Secrets and Process Listings

An app passes a token via `--token ...`. List potential leak paths such as process listings/logs/telemetry. If the tool supports `stdin` or a credential helper, explain how risk is reduced and which risks remain.

### Exercise T — Comprehensive Case Study

A Windows service calls a CLI via CMD, accepts filenames from an API, and captures `stdout` as text in an unknown code page; the service occasionally hangs when the CLI writes heavy `stderr`. Design a remediation plan:

1. Identify the executable and CLI version.
2. Bypass the CMD parser if the tool supports native `argv`.
3. Test filenames with spaces, quotes, `&`, `!`, Unicode, and empty strings.
4. Address option injection per the CLI contract.
5. If only a batch wrapper exists, design dedicated boundaries and validation.
6. Capture `stdout`/`stderr` **concurrently** with limits and timeouts.
7. Determine output encoding from raw bytes and tool documentation.
8. Check exit status, launch errors, and deadlines.
9. Run regression tests across Windows PowerShell 5.1/PowerShell 7+/CMD where relevant.
10. Constrain permissions, CWD, environment, secrets, and service lifecycle cleanup.

Explain why **adding quotes to the command string** can fix only a small case without addressing the full root causes.

**Target outcomes:** learners understand that an **`argv` list differs from a shell command string**, POSIX `execve` differs from Windows `CreateProcessW`, know how to use process APIs in Python/Node/Java/Go/.NET, recognize CMD/Bash/PowerShell parser boundaries, preserve empty/Unicode/special-character arguments via round-trip tests, transfer binary data via byte-mode `stdin`/`stdout`, verify encodings/statuses, prevent deadlocks/timeout leaks, and apply path, environment, and least-privilege controls for safe, verifiable process invocation.
