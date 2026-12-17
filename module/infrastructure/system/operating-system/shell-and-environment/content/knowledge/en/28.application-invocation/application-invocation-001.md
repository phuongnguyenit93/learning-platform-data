# Running Programs with an Argument List

In a terminal, we type a line such as `mytool --input "report 2026.csv" --format json`. However, when **another application needs to launch `mytool`**, the less ambiguous approach is to store the **executable name** and **the list of arguments** as separate values, rather than concatenating a single string and relying on a shell to guess where to split it. This difference determines whether paths with spaces, empty strings, quotes, special characters, and user input are passed intact.

The lesson **"Running Programs with an Argument List"** belongs to the chapter **Application Invocation** of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module helps you master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH`, distinguishing Bash from PowerShell for safe, testable automation. This lesson focuses on how **an application creates child processes and passes structured arguments**, without assuming every operating system uses the same passing mechanism.

**Learning objectives**

- Represent an invocation as **executable + argument list**, knowing which elements reach the child program.
- Distinguish an **argument list** from a **command string**, and understand why invoking through a shell adds another parser layer or injection risk.
- Understand the basics of POSIX `execve`, `argv`, and how Windows `CreateProcessW` differs.
- Use Python `subprocess.run([...], shell=False)`, Node.js `spawn`/`execFile`, Java `ProcessBuilder`, and Go `exec.Command`.
- Use Bash arrays with `"${args[@]}"` and the PowerShell call operator with arrays, noting version differences.
- Preserve arguments containing spaces, quotes, empty strings, and characters such as `&`, `;` when they are data.
- Distinguish arguments, environment, working directory, stdin/stdout/stderr, exit status, and process lifecycle.
- Handle executable-not-found errors, nonzero exit codes, timeouts, Unicode, large outputs, and still-running child processes.
- Test using a program that only prints the argument list it receives, rather than testing with commands that modify system data.
- Apply validation, executable trust, least privilege, and secret-safe logging.

## 1. A Displayed Command Line Is Not an Argument List

Consider an invocation in a terminal:

~~~bash
mytool --input "report 2026.csv" --format json
~~~

Bash parses syntax/quoting and then typically produces the following arguments:

~~~text
executable: mytool
arguments:
  [0] --input
  [1] report 2026.csv
  [2] --format
  [3] json
~~~

Double quotes are used to **group values in the shell**; they are usually not part of the content of the `report 2026.csv` argument. If an application sends this raw string to another API/launcher, the result can vary depending on the parser.

### 1.1. Why Should You Not Concatenate Strings Manually?

~~~python
# Error-prone design if file_name comes from input:
command = "mytool --input " + file_name + " --format json"
~~~

A string does not indicate how an argument containing spaces should be split, or whether `&`, `;`, or newline characters will be interpreted as shell syntax when invoked via a shell.

Replace it with structured data:

~~~python
program = "mytool"
args = ["--input", file_name, "--format", "json"]
~~~

Use a **non-shell** API with an argument list to preserve each element as data.

### 1.2. An Argument List Does Not Make Business Logic Safe by Itself

If the target application supports `--delete`, `--output`, or sensitive paths, argument data can still cause the tool to perform an unintended action according to **the tool's own logic**. An argument list removes a shell parser layer; it does not replace authorization, validation, or capability restrictions.

## 2. Data Model: Executable and Arguments

An invocation should be described explicitly:

~~~text
launch(
    executable = "/opt/tools/mytool",
    arguments  = ["--input", "report 2026.csv", "--format", "json"],
    cwd        = "/workspace/reports",
    env        = {...},
    stdin      = ...,
    stdout     = ...,
    stderr     = ...
) -> {pid, exit_code, outputs}
~~~

`cwd`, `env`, stdin, and output streams are properties **separate from arguments**, not strings to be stuffed into a command string.

### 2.1. One Element Is One Argument

~~~text
["--name", "Nguyễn An"]  -> two arguments
["--name Nguyễn An"]    -> one argument
~~~

A CLI parser typically interprets these two cases differently. The space in the second element is **literal data**, not split automatically when the API preserves boundaries.

### 2.2. A Flag-and-Value Pair May Differ from an Equals-Sign Flag

~~~text
["--timeout", "30"]  -> two arguments
["--timeout=30"]     -> one argument
~~~

The two forms **are equivalent only if the target program supports both**. The argument-passing API does not decide option semantics on its own.

### 2.3. Do Quotes Actually Belong in the Argument?

~~~text
["--name", "Alice Smith"]       -> no literal quotes
["--name", "\"Alice Smith\""]   -> value has literal quotes
~~~

When calling a list API, **do not add quotes manually just because a string contains spaces**. On POSIX, the element is passed as data. On Windows, the API/runtime may encode it into a command-line string; use a standard library that already handles this.

## 3. POSIX: `execve` Receives `argv`, Environment, and Executable Path

On many Unix-like systems, the kernel interface `execve` has the form:

~~~c
int execve(const char *pathname, char *const argv[], char *const envp[]);
~~~

- `pathname`: path to the program.
- `argv`: list of pointers to NUL-terminated strings; the entire list ends with a null pointer.
- `envp`: environment data passed to the new process image.

~~~text
argv[0] -> "/usr/bin/mytool"
argv[1] -> "--input"
argv[2] -> "report 2026.csv"
argv[3] -> "--format"
argv[4] -> "json"
argv[5] -> NULL
~~~

`argv[0]` is conventionally the program name/path, and subsequent entries are arguments. **The kernel does not use Bash to expand `*`, `$(...)`, or `;`** when `execve` is called directly.

### 3.1. `execve` Does Not Search `PATH` Automatically

`execve("/usr/bin/mytool", ...)` takes the specified pathname; other interfaces such as `execvp`, `posix_spawnp`, or library wrappers may perform `PATH` lookup. When a program is specified by the name `mytool`, you must understand the policy of the API being used.

### 3.2. `argv[0]` Is Not Proof of the Real Executable

The caller can supply an `argv[0]` different from `pathname`; some tools intentionally alter the displayed name. Do not rely on `argv[0]` to prove that the real executable file was loaded or is trusted.

### 3.3. Quotes Are Shell Syntax, Not `argv` Syntax

`a b` and `"a b"` can both be passed as a single argument. The second string **actually contains quotes**. It is the shell that normally strips syntactic quotes from the command line after parsing.

## 4. Windows: `CreateProcess` Has a Command-Line String

Windows `CreateProcessW` takes an application name (when specified separately) and a **command-line string**. There is no unified kernel-level argument vector ABI like POSIX. The runtime inside the target process may parse the string into `argv` according to its own rules.

~~~text
Launcher
   |
   +-- executable path
   +-- Windows command-line string
              |
              v
       CreateProcessW
              |
              v
       Target application's runtime/parser
              |
              v
       Argument list used by the application
~~~

Applications using the Microsoft C/C++ runtime typically have rules for parsing quotes/backslashes; applications using `CommandLineToArgvW` or a custom parser may behave differently. A launcher's `ArgumentList` API on Windows usually has to **encode the list into a command-line string** following the appropriate rules.

### 4.1. Separate the Executable from the Command Line

Whenever possible, set the **absolute executable path** separately instead of building both the executable and options into a single string. This reduces ambiguity around paths with spaces and search order, though you must still verify binary trust, permissions, and version.

### 4.2. Backslashes Before Quotes Are Tricky

A naive function like:

~~~text
quote(arg) = '"' + arg + '"'
~~~

is not a general Windows quoting algorithm, especially when an argument contains `\` before `"` or a trailing backslash. Use a standard library that already handles the target runtime's mechanism and test real edge cases.

### 4.3. CMD Adds Another Parser Layer

If a launcher invokes `cmd.exe /c`, the string after `/c` also goes through CMD syntax such as `%VAR%`, `!VAR!`, `&`, `|`, `^`, and redirection. Quoting for the Windows C runtime does not automatically protect against the **CMD parser** layer. Do not choose a shell just to run a normal executable.

### 4.4. Do Not Assume Every Windows Program Goes Through CMD

`CreateProcessW` and corresponding libraries can launch an executable directly **without opening CMD**. A shell only appears when the launcher chooses to use it or when the program/script type requires an interpreter.

## 5. Special Values in an Argument List

Consider these values:

~~~text
A = "one two"        (whitespace)
B = ""               (empty string)
C = "a&b;c|d"        (shell special characters)
D = "line1\nline2"   (newline)
~~~

A non-shell list interface can preserve these boundaries within OS/runtime limits; `C` does not automatically become a pipeline or command separator.

### 5.1. An Empty Argument Is Not the Same as No Argument

~~~text
["--label", ""]  -> has option and empty string
["--label"]      -> has option but missing value
[]               -> option not passed
~~~

Preserving empty arguments can differ across PowerShell versions and Windows parsers. Test with the target runtime rather than just looking at how a command is displayed.

### 5.2. NUL Is Not a Valid Argument String

POSIX uses NUL to terminate argument strings; Python `subprocess` also rejects embedded NULs. If you need to transfer binary data, use **stdin, a file, a pipe, or IPC**—do not force arbitrary binary data into an argument.

### 5.3. Unicode and Newlines Require End-to-End Testing

POSIX passes byte strings; how an application decodes them depends on runtime/locale. Windows `CreateProcessW` uses a UTF-16 command line, but the target may parse/convert differently. For Vietnamese names, emojis, newlines, or special paths, test that the target receives **the exact characters and the exact argument count**.

### 5.4. Length Limits Exist

Windows `CreateProcess` has a commonly cited command-line limit of around **32,767 UTF-16 characters** including the terminator, while `cmd.exe` has its own limit. On POSIX, total arguments + environment are typically bounded by `ARG_MAX` and runtime/kernel limits. Large data should be sent over stdin/file/IPC, not stuffed into endlessly long arguments or environment variables.

## 6. Why Does an Argument List Reduce Shell Injection Risk?

**Command injection** typically happens when user data is concatenated into a command string and handed to a shell to parse as **code**.

~~~python
import subprocess

user_path = "report 2026.csv"

# Anti-pattern if user_path is untrusted:
command = f"mytool --input {user_path} --format json"
# subprocess.run(command, shell=True)  # Do not execute dangerous example.
~~~

If the value contains spaces, `;`, `&`, `|`, `$(...)`, or characters significant to the invoked shell, string concatenation does not guarantee preserving a single argument.

Use a structured form:

~~~python
import subprocess

user_path = "report 2026.csv"
subprocess.run(
    ["mytool", "--input", user_path, "--format", "json"],
    shell=False,
    check=True,
)
~~~

`user_path` reaches the program as **one argument**, without being split by a shell based on its contents when the launcher genuinely invokes the executable directly.

### 6.1. An Argument List Does Not Replace Target Tool Validation

If `user_path` starts with `-` and is interpreted by the tool as an option in that position, or if the tool has an option that executes arbitrary code, **`shell=False` does not solve that by itself**. You need to:

- Separate options and values cleanly per the CLI contract.
- Use `--` to terminate options if **the target tool supports it** and paths are passed positionally.
- Validate paths/URLs/operations appropriately; restrict where reads/writes are allowed.
- Never allow arbitrary input to choose the executable.
- Run the child with least privilege.

### 6.2. Do Not Turn Input into a "Trusted Command String" After Validation

A command passes through multiple parser layers: shell, wrapper script, CMD, runtime, and application parser. Initial validation may no longer hold after another layer decodes quotes/escapes. The preferred choice is to **pass data as typed arguments to an appropriate API**, rather than inventing a custom escaping scheme unnecessarily.

### 6.3. Do Not Overuse `shell=True` or `exec`

`shell=True` in Python or `exec(commandString)` in Node.js has valid uses when an application intentionally needs shell syntax, but then **the entire command string is source code for the shell**. Use it only with fixed/fully controlled strings or a design with dedicated parsing/validation; never concatenate user input into a command string.

## 7. Python: `subprocess.run` with an Argument List

Python `subprocess.run` is a convenient API when you need to **run a child process, wait for it to finish, and obtain the result**:

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print('Hello from child')"],
    check=True,
)

print("Exit status:", completed.returncode)
~~~

Here:

- `sys.executable` points to the Python interpreter currently running the script (when available).
- `"-c"` is a separate argument to Python.
- `"print(...)"` is another argument, interpreted by the **target Python interpreter** as code because we intentionally used the `-c` option.
- `check=True` tells Python to raise `CalledProcessError` when the exit status is nonzero.
- `subprocess.run` waits for the child to finish by default.

### 7.1. The List Starts with the Executable

~~~python
command = [
    sys.executable,
    "-c",
    "import sys; print(repr(sys.argv[1:]))",
    "first value",
    "",
    "a&b;c|d",
]
subprocess.run(command, check=True)
~~~

Expect `sys.argv[1:]` in the child to contain three separate values: `"first value"`, the empty string, and `"a&b;c|d"`. Characters like `&` or `;` are **data** inside the argument rather than shell operators.

### 7.2. Why Use `sys.executable` Instead of the String `"python"`?

The name `python` might resolve to a different executable or not exist in `PATH`; `sys.executable` points to the actual interpreter of the current Python process. This is a self-contained testing example; if a project needs a different Python environment, it must specify the interpreter managed by policy.

### 7.3. Do Not Manually Add Quotes Inside Each Element

~~~python
filename = "quarter one.csv"

# Correct: one argument containing a space.
args = ["mytool", "--input", filename]

# Wrong for a list API: quotes become literal data.
wrong = ["mytool", "--input", '"' + filename + '"']
~~~

In the wrong case, the tool may look for a file literally named `"quarter one.csv"` (with quotes), or handle it according to its own parser, rather than the file `quarter one.csv`.

### 7.4. Avoid `os.system` for Passing Input

`os.system(command)` takes a command string and typically runs through a shell. When the goal is simply to launch an executable with arguments, `subprocess.run(list, shell=False)` is clearer regarding argument boundaries, status, and stream handling.

## 8. Python: Capturing `stdout` and `stderr` Without Confusing Status

A process has three important streams:

~~~text
Parent
  |
  +-- stdin ---------------> Child
  |
  +<---------------- stdout (data/normal output)
  |
  +<---------------- stderr (diagnostics/errors)
  |
  +<---------------- exit status (after child exits)
~~~

`stdout` and `stderr` are **byte or text streams**, whereas exit status is a **separate** value.

### 8.1. Capturing Output When Results Are Moderate

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print('DATA'); print('WARN', file=sys.stderr)",
    ],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=False,
)

print("stdout:", repr(result.stdout))
print("stderr:", repr(result.stderr))
print("code:", result.returncode)
~~~

Given a real interpreter and matching encoding, `stdout` contains `DATA`, `stderr` contains `WARN`, and the return code can be `0`. Content on `stderr` does not automatically make the status nonzero.

### 8.2. `text=True` Requires Decoding Bytes

With `text=True`, Python decodes output using `encoding` or the environment/runtime default. For binary data (images, zip archives, protocol bytes), **do not use text mode if you do not want decoding**:

~~~python
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ABC')"],
    stdout=subprocess.PIPE,
    check=True,
)
payload = result.stdout  # bytes: b'ABC'
~~~

### 8.3. Large Captures Can Exhaust Memory

`capture_output=True` collects `stdout` and `stderr` into memory. If the child prints gigabytes of data, memory usage can become excessive. Use streaming, controlled files/pipes, size limits, or another data protocol.

### 8.4. `stderr` Does Not Mean Business Failure

Many tools write progress/warnings to `stderr` while still returning `0`. Conversely, a tool can report failure via status alone while `stdout` contains partial data. Do not invent a policy that "non-empty stderr = always failed" unless the program contract says so.

## 9. Python: Exit Codes and Exceptions Mean Different Things

`subprocess.run` can produce different kinds of outcomes:

| Situation | Typical Symptom |
| --- | --- |
| Child exits with code 0 | `returncode == 0` |
| Child exits with nonzero code | `returncode != 0`; with `check=True` raises `CalledProcessError` |
| Executable not found | `FileNotFoundError` before any child result |
| No execute permission | May raise `PermissionError` |
| Timeout | `TimeoutExpired` |
| Other launch/OS error | `OSError` or an appropriate subclass |

### 9.1. Propagating Error Meaning to the Caller

~~~python
import subprocess
import sys

cmd = [sys.executable, "-c", "import sys; sys.exit(7)"]

try:
    subprocess.run(cmd, check=True)
except subprocess.CalledProcessError as exc:
    print("Child returned:", exc.returncode)
~~~

An application wrapper may **forward the child's exit code verbatim** or **map** it to its own error code. If the caller expects the original code, do not accidentally catch the exception and call `sys.exit(0)`.

### 9.2. Negative Codes on POSIX Have Specific Meaning in Python

When a child is terminated by a signal on POSIX, `Popen.returncode` is typically negative; for example, `-15` can represent signal 15. Do not assume this negative convention applies to every process termination on Windows. A CI tool may also present it differently.

### 9.3. `check=True` Does Not Prove Output Is Valid

A child returning `0` does not guarantee the output file exists, the schema is valid, or data was committed. The caller must still verify business postconditions after the child exits.

## 10. Python: `cwd` and `env` Are Parameters Separate from Arguments

~~~python
import os
import subprocess
import sys
from pathlib import Path

workspace = Path("/example/workspace")  # Illustrative path only.
custom_env = os.environ.copy()
custom_env["TOOL_MODE"] = "summary"

# Run only after verifying workspace exists and is permitted.
result = subprocess.run(
    [sys.executable, "-c", "import os; print(os.getcwd()); print(os.getenv('TOOL_MODE'))"],
    cwd=workspace,
    env=custom_env,
    check=True,
    text=True,
)
~~~

- `cwd`: working directory of the child, affecting relative paths the child opens.
- `env`: environment mapping supplied when creating the child.
- Arguments: strings the child receives via its CLI interface.
- OS permissions: still depend on the process identity and resource permissions.

### 10.1. Do Not Mutate Global `os.environ` Unnecessarily

`os.environ["TOOL_MODE"]="..."` modifies the Python parent's environment and can affect other children spawned later. If only a single invocation needs it, passing `env=...` to `subprocess.run` avoids side effects on the parent.

### 10.2. `os.environ.copy()` Can Still Carry Secrets

Copying the entire environment preserves secrets or sensitive paths provided by the launcher. If **isolation** is needed, build an allowlist of variables the child genuinely needs while accounting for system variables required for the runtime to function properly. On Windows, an overly minimal environment can prevent some processes from starting properly; test per OS.

### 10.3. Relative Executable Paths and `cwd` Can Interact Differently

Executable lookup and `cwd`/relative path resolution depend on OS, runtime, and API. Python notes that executable lookup behavior with `cwd`/`env` differs between POSIX and Windows. To avoid ambiguity, use a **trusted absolute executable path** and an **absolute `cwd`** in critical deployments.

### 10.4. Do Not Treat Environment Variables as Security Identity

`USER`, `USERNAME`, or `HOME` in the environment are text; they do not automatically change UID, Windows access tokens, or child permissions. The app must still handle `Access denied` on actual operations.

## 11. Timeout Does Not Mean All Work Has Stopped

A child can hang, wait on I/O, or stop responding. Python supports timeouts:

~~~python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        timeout=1.0,
        check=True,
    )
except subprocess.TimeoutExpired:
    print("Child exceeded the timeout")
~~~

With `subprocess.run`, Python will attempt to **kill the direct child process and wait to reap it** before raising `TimeoutExpired`. This **does not guarantee** that any grandchild processes of the child are also stopped.

### 11.1. Timeout Is Not a Hard System-Wide Deadline

Process creation time, OS scheduling, and cleanup overhead can make total duration exceed the configured seconds. Do not treat `timeout=1.0` as a guarantee that the entire call always returns in exactly one second.

### 11.2. Process Trees Need Separate Management

~~~text
Parent
   |
   +-- Child A (timeout -> kill)
           |
           +-- Grandchild B (may continue)
~~~

POSIX process groups/sessions and Windows Job Objects are mechanisms for managing groups of processes; they require dedicated design and do not happen automatically just by using `timeout`.

### 11.3. Cleanup Inside the Child Is Not Guaranteed When Killed

If a child is forcibly terminated, its handlers/`finally` blocks may not run. The parent/supervisor should be able to detect incomplete output, clean up temporary files, and recover when the application has side effects.

## 12. `Popen`, `stdin`, and Pipe Deadlocks

`subprocess.Popen` lets you control a running child. When redirecting stdout/stderr to pipes, you must not **wait for the child** while leaving pipes that could fill up unread.

### 12.1. Anti-Pattern: Waiting on a Process Without Reading Output

~~~python
import subprocess

# DO NOT use with processes that print large output:
# proc = subprocess.Popen(
#     ["mytool"],
#     stdout=subprocess.PIPE,
#     stderr=subprocess.PIPE,
# )
# proc.wait()  # Can deadlock because the child blocks when a pipe fills.
~~~

If the child blocks writing to a full stdout/stderr pipe while the parent only waits for exit, both can get stuck.

### 12.2. Use `communicate` for Moderate Output

~~~python
import subprocess
import sys

proc = subprocess.Popen(
    [
        sys.executable,
        "-c",
        "import sys; print('OUT'); print('ERR', file=sys.stderr)",
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

stdout, stderr = proc.communicate(input="")
print("stdout =", repr(stdout))
print("stderr =", repr(stderr))
print("returncode =", proc.returncode)
~~~

`communicate` handles the pipes to avoid the basic deadlock pattern, though it may hold **all output in memory**. For large data, use streaming/file redirection and resource limits.

### 12.3. Do Not Read All of `stdout` Before `stderr` When Either Can Fill

The two pipes have independent buffers. A blocking read loop solely on `stdout` can stall if the child is writing heavily to `stderr`. Use `communicate`, read concurrently, or redirect in a controlled manner.

### 12.4. Passing Long Data via `stdin`

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(sys.stdin.read().upper())",
    ],
    input="dữ liệu\n",
    text=True,
    encoding="utf-8",
    capture_output=True,
    check=True,
)
print(result.stdout)
~~~

`input` is `stdin` content, **not an argument**. This works well for data with newlines or binary/large payloads when the tool supports a `stdin` protocol. You still need to control encoding, size, and child permissions.

## 13. Finding Executables: `PATH`, Absolute Paths, and Shell Builtins

With the name `mytool`, a launcher may search `PATH` according to runtime/OS rules. With an absolute path, the caller specifies the file explicitly. **Not using a shell does not mean skipping executable lookup.**

### 13.1. Builtins Are Not Standalone Executables

~~~text
cd
export
alias
set
dir
~~~

Many of the names above are **shell builtins** or shell-dependent commands. Calling `subprocess.run(["cd", "..."])` does not change the parent process's working directory as beginners often assume.

- To give the child a specific working directory: use `cwd`/`WorkingDirectory`.
- To give the child environment variables: use `env` or an environment map.
- To perform filesystem operations: use filesystem APIs instead of invoking a shell when possible.
- If shell syntax is genuinely needed: invoke the shell explicitly and examine the trust boundary.

### 13.2. Windows Batch Files Are a Notable Exception

`.bat` and `.cmd` files are parsed by CMD, not native PE executables like `.exe`. On Windows, Python warns that batch files may be routed through the shell by the OS **even when the caller uses `shell=False`** in certain situations.

If arguments come from an untrusted source, prefer calling an executable/API directly. If invoking a batch file is unavoidable, you must account for the CMD parser, trusted paths, quoting/escaping, and test against the real OS/runtime. Do not mechanically conclude "an argument list always eliminates every shell layer" in the batch case.

### 13.3. Windows Lookup Differs Across Shells

CMD, PowerShell, `CreateProcess`, and ShellExecute have different executable lookup rules; `PATHEXT` may matter in some mechanisms and does not automatically apply to all APIs. A command working in CMD does not prove `subprocess` will resolve the same binary.

### 13.4. Preventing Executable Shadowing

~~~text
PATH=/home/user/bin:/usr/bin:/bin
requested command=mytool
~~~

If the first directory is writable by an untrusted party and the parent is privileged, `mytool` could resolve to unintended code. For sensitive automation, choose a trusted absolute executable path, verify provenance/version, and reduce child privileges.

### 13.5. Distinguish Error Types

`FileNotFoundError`, `PermissionError`, loader or missing-library errors, and nonzero exit codes are different things. Do not try to fix every error by adding to `PATH` or opening an Administrator shell.

## 14. Node.js: `spawn` Takes Program Name and Args Array

Node.js `child_process.spawn` takes the executable and an array of arguments:

~~~javascript
const { spawn } = require('node:child_process');

const child = spawn(
  process.execPath,
  [
    '-e',
    'console.log(JSON.stringify(process.argv.slice(1)))',
    'value with spaces',
    'a&b;c|d',
  ],
  {
    shell: false,
    stdio: ['ignore', 'pipe', 'pipe'],
  }
);

child.stdout.setEncoding('utf8');
child.stderr.setEncoding('utf8');

child.stdout.on('data', chunk => process.stdout.write(chunk));
child.stderr.on('data', chunk => process.stderr.write(chunk));

child.on('error', error => {
  console.error('Could not start child:', error.message);
});

child.on('close', (code, signal) => {
  console.log('Child closed. code=', code, 'signal=', signal);
});
~~~

`spawn` is asynchronous and returns a `ChildProcess` object. `process.execPath` points to the currently running Node executable.

### 14.1. `error`, `exit`, and `close` Events

- `error`: may fire if the child cannot be spawned or a process operation fails.
- `exit`: the process ended, though stdio streams may not all be closed yet.
- `close`: occurs after the process ends and associated streams have closed.

`code=null` **does not mean success**; if the child was killed by a signal or failed to start, examine `signal`/`error` and overall state.

### 14.2. Do Not Add Extra Quotes per Argument

~~~javascript
spawn('mytool', ['--input', 'report 2026.csv'], { shell: false });
~~~

`report 2026.csv` is **one** argument. Do not replace it with a literal string containing two quotes unless the tool genuinely expects quotes as data.

### 14.3. Windows `.bat`/`.cmd` in Node.js

Batch files are typically not handled like native `.exe` files by `execFile`/`spawn` with `shell:false` on Windows. Node.js provides ways to invoke CMD for this need, but setting `shell:true` sends a string through the CMD parser: **do not do this with untrusted input without an explicit protective design**. Prefer a real executable or an appropriate API.

## 15. Node.js: How `execFile` Differs from `exec` and `spawn`

Node.js provides several APIs:

| API | Input | Output/Lifecycle | Characteristics |
| --- | --- | --- | --- |
| `spawn(file, args)` | Executable + args array | Streams, asynchronous | Good for long output when handling backpressure |
| `execFile(file, args)` | Executable + args array | Callback/buffer | Does not use a shell by default |
| `exec(commandString)` | One command string | Callback/buffer | **Uses shell**, command injection risk |
| `spawnSync` / `execFileSync` | Executable + args array | Synchronous | Blocks event loop |

### 15.1. `execFile` with an Argument List

~~~javascript
const { execFile } = require('node:child_process');

execFile(
  process.execPath,
  [
    '-e',
    'console.log(JSON.stringify(process.argv.slice(1)))',
    'a b',
    'x&y',
  ],
  { encoding: 'utf8', timeout: 5000 },
  (error, stdout, stderr) => {
    if (error) {
      console.error('Child error:', error.message);
      console.error('Exit code:', error.code);
      return;
    }
    console.log('stdout:', stdout);
    if (stderr) console.error('stderr:', stderr);
  }
);
~~~

Callback `error` can be caused by nonzero child exit, timeout, spawn failure, or exceeding limits. Inspect the error type and code rather than assuming "executable missing".

### 15.2. `exec` Requires a Shell to Interpret a Command String

~~~javascript
const { exec } = require('node:child_process');

// A literal command fully controlled by the developer:
exec('echo fixed-text', (error, stdout, stderr) => {
  // ...
});

// Anti-pattern with external data:
// exec('mytool --input ' + userInput);
~~~

`exec` is not like `execFile`: `&`, `;`, pipes/redirects can be interpreted as syntax by the shell. Do not switch to `exec` just because a path contains spaces.

### 15.3. `maxBuffer` and Large Output

`execFile`/`exec` enforce an output buffer limit (`maxBuffer`). When exceeded, the child may be terminated and the callback reports an error. For large output, use `spawn` with streaming/backpressure, a file, or an incremental parser rather than raising the buffer limit indiscriminately.

### 15.4. Inheriting `stdio` Differs from Capturing

~~~javascript
spawn(process.execPath, ['-e', 'console.log("child")'], {
  shell: false,
  stdio: 'inherit',
});
~~~

With `stdio: 'inherit'`, the child uses the parent's standard streams and the app does not separately capture `stdout`/`stderr` via a callback like `execFile`.

## 16. Java: `ProcessBuilder` Passes Each Argument in a Command List

Java `ProcessBuilder` takes the executable and arguments as a list:

~~~java
import java.io.IOException;

public class LaunchExample {
    public static void main(String[] args)
        throws IOException, InterruptedException {

        ProcessBuilder pb = new ProcessBuilder("java", "-version");
        pb.inheritIO();

        Process process = pb.start();
        int code = process.waitFor();
        System.out.println("Exit code: " + code);
    }
}
~~~

The name `java` is looked up by runtime/OS rules; if a tool must use a specific JDK, specify a trusted executable rather than relying on `PATH`.

### 16.1. Each String Is a Separate Argument

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/path/to/mytool",
    "--input",
    "report 2026.csv",
    "--format",
    "json"
);
~~~

`"report 2026.csv"` is a single element; no literal quotes need to be added. `ProcessBuilder` does not automatically execute Bash/CMD syntax just because an argument contains `|` or `>`.

### 16.2. CWD and Environment Map

~~~java
import java.io.File;
import java.util.Map;

ProcessBuilder pb = new ProcessBuilder("mytool", "--mode", "summary");
pb.directory(new File("/example/workspace")); // Illustrative path.

Map<String, String> env = pb.environment();
env.put("TOOL_MODE", "summary");

// Check executable, directory, and policy before pb.start().
~~~

`pb.environment()` is the environment mapping for the new process; it does not modify the environment of every application on the machine. On Windows, case sensitivity and certain system entries have specific rules; avoid creating multiple keys differing only in letter case.

### 16.3. Avoid Splitting a Command String with `split(" ")`

`Runtime.exec(String)` in Java does not behave like Bash/CMD; the `String` overload has its own tokenization. When spaces/quotes are involved, prefer `ProcessBuilder` or `Runtime.exec(String[])`. Calling `"mytool --input 'a b'".split(" ")` breaks argument boundaries.

### 16.4. Avoid Deadlocks When Reading `stdout`/`stderr`

When child output goes through pipes, calling `waitFor` without reading can hang if a pipe fills up. `pb.inheritIO()` uses the parent's streams and suits demos; when capturing is needed, read streams concurrently or redirect in a controlled manner.

### 16.5. `InterruptedException` Does Not Automatically Stop the Child

If a Java thread is interrupted during `waitFor`, the application must decide whether to cancel/terminate the process or let it keep running. If interrupt status needs to be restored, follow your threading policy; for a process tree, a dedicated management mechanism is required.

## 17. Go: `exec.Command` and `exec.CommandContext`

Go `os/exec` also separates the executable from the argument list:

~~~go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    cmd := exec.Command("go", "version")
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr

    if err := cmd.Run(); err != nil {
        fmt.Fprintln(os.Stderr, "run failed:", err)
        os.Exit(1)
    }
}
~~~

`go version` assumes Go is installed and the executable resolves properly. `exec.Command` does not invoke Bash to expand `*` or `;`.

### 17.1. Deadline via Context

~~~go
// Place inside a function with imports context, time, fmt, os/exec.
ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
defer cancel()

cmd := exec.CommandContext(ctx, "mytool", "--mode", "summary")
err := cmd.Run()

if ctx.Err() == context.DeadlineExceeded {
    fmt.Println("deadline exceeded")
} else if err != nil {
    fmt.Println("command failed:", err)
}
~~~

`CommandContext` uses API-level cancellation to kill the direct child by default when the context ends, **without guaranteeing that every grandchild stops**. If process-tree management is needed, design for it separately.

### 17.2. Start Errors Differ from Exit Codes

`cmd.Run()` returns an `error` when the child fails to start or exits nonzero. With `*exec.ExitError`, you can read `ExitCode()`. Do not attempt to cast every error to an exit code; executable-not-found or permission errors can occur before the process is created.

### 17.3. `Stdin`, `Stdout`, `Stderr`

`cmd.Stdin`, `cmd.Stdout`, and `cmd.Stderr` control streams. `cmd.Output()` and `cmd.CombinedOutput()` help capture moderate-sized results; `CombinedOutput` mixes the two streams and is unsuitable when the caller needs `stdout` data separate from `stderr` errors. For large output, use streaming/files and resource limits.

### 17.4. CWD and Environment of the Child

`cmd.Dir` selects the working directory, and `cmd.Env` can specify the environment; `Env=nil` generally uses the parent environment per Go's rules. When customizing, avoid both accidentally dropping runtime-required variables and inheriting too many secrets into an untrusted child. On Windows, test cases where environment names and system variables have specific semantics.

## 18. Bash: Arrays Preserve Argument Boundaries

Bash has an array type, avoiding command-string concatenation:

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool'
input_file='report 2026.csv'
label='a&b;c|d'

args=(--input "$input_file" --label "$label" --format json)

"$tool" "${args[@]}"
~~~

`"${args[@]}"` expands so **each element becomes a separate argument**; in Bash, it also preserves empty elements.

### 18.1. Why Can a String Not Replace an Array?

~~~bash
args='--input "report 2026.csv" --format json'

# Anti-pattern:
# mytool $args
~~~

Quotes stored inside a variable's text do not turn into **shell quoting syntax** when `$args` expands. Unquoted expansion also triggers word splitting and pathname expansion.

### 18.2. Positional Arguments with `"$@"`

~~~bash
#!/usr/bin/env bash

# Wrapper forwarding each argument intact when the executable is trusted.
tool_path='/usr/local/bin/mytool'
"$tool_path" "$@"
~~~

`"$@"` preserves every positional argument, including empty strings. `$*` or `"$*"` has different semantics; do not substitute them casually.

### 18.3. Bash `exec` Can Replace the Shell Process

~~~bash
# In an entrypoint script, when intentionally replacing the shell process:
# exec /usr/local/bin/mytool --mode summary
~~~

The `exec` builtin typically **replaces the shell's process image** with the target command rather than spawning a child and continuing subsequent code. It can be useful in container/supervisor entrypoints, but is unsuitable if the script still needs to log or clean up after the command.

### 18.4. Globbing Is a Shell Mechanism, Not Kernel `argv`

~~~bash
pattern='*.log'

# One literal argument "*.log".
mytool --pattern "$pattern"

# Unquoted: Bash may expand into multiple pathnames.
# mytool --pattern $pattern
~~~

When an application calls a list-based process API without a shell, the string `*.log` arrives at the child as literal data; the target tool decides whether it supports wildcards.

### 18.5. Command Substitution Is a Separate Shell Step

~~~bash
# Use only when you want a command's text output as an argument:
name="$(printf 'sample')"
mytool --name "$name"
~~~

`$(...)` runs a command in the shell; it is not syntax for preserving arguments. Never pass unvalidated text into `eval` or construct dynamic command substitutions.

## 19. PowerShell: Call Operator and Array Splatting

In PowerShell, `&` is the **call operator**, used to invoke an executable or command identified by an expression:

~~~powershell
# Run pwsh when the executable is available and trusted.
$exe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source
$arguments = @('--version')

& $exe @arguments
$code = $LASTEXITCODE

"Native child exit code: $code"
~~~

`@arguments` here is **array splatting**; when calling a native command, PowerShell passes elements as native arguments according to the version's mechanism.

### 19.1. Path Strings with Spaces

~~~powershell
$exe = 'C:\Program Files\MyTool\mytool.exe'
$arguments = @('--input', 'report 2026.csv', '--format', 'json')

# Run only when the executable has been verified and exists.
# & $exe @arguments
~~~

PowerShell `& $exe` separates the **executable path** from the arguments. Do not concatenate everything into `"$exe --input ..."` and pass it to `Invoke-Expression`.

### 19.2. `$LASTEXITCODE` Differs from `$?`

~~~powershell
& $exe @arguments
$rc = $LASTEXITCODE
~~~

`$LASTEXITCODE` stores the exit code of the applicable native command, but can retain an **old code** if a subsequent command does not update it. `$?` is a boolean status of the most recent PowerShell command/pipeline, not an integer exit code. Capture `$LASTEXITCODE` immediately after the invocation.

### 19.3. Windows PowerShell 5.1 and PowerShell 7+ Differ

Native argument passing in Windows PowerShell 5.1 handles **empty arguments** or **embedded quotes** differently from modern PowerShell in certain cases. In PowerShell 7.3+, `$PSNativeCommandArgumentPassing` can select modes such as `Standard`, `Windows`, or `Legacy` where supported by the runtime.

- `Standard`: uses the new native argument model as appropriate for the system.
- `Windows`: on Windows, may use legacy behavior for certain targets like batch files or runtime-listed script types.
- `Legacy`: more compatible with older rules, but has argument-boundary limitations.

Do not assume a command behaves identically across PowerShell 5.1, 7.2, and 7.4. For arguments containing quotes, empty strings, and whitespace, **test on the deployed version**.

### 19.4. Do Not Rely on `Start-Process -ArgumentList` to Guarantee List Boundaries

~~~powershell
# Common example, but check carefully how the argument string is constructed:
# Start-Process -FilePath $exe -ArgumentList @('--input','report 2026.csv')
~~~

`Start-Process -ArgumentList` **accepts an array syntactically**, but in many versions it joins the values into a command-line string for the process. Therefore, do not assume every entry is strictly preserved, especially with quotes/empty arguments. When more reliable native argument handling is needed on modern .NET, use `ProcessStartInfo.ArgumentList`.

## 20. .NET `ProcessStartInfo.ArgumentList`: Separating Executable and Each Argument

In modern .NET (such as PowerShell 7+ running on a supporting .NET version), `ProcessStartInfo.ArgumentList` allows adding each argument individually, after which the runtime performs the encoding needed to launch the process.

~~~powershell
# PowerShell 7+ provides the ArgumentList API.
$exe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--version')

$process = [System.Diagnostics.Process]::Start($psi)
try {
    $process.WaitForExit()
    "Exit code: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
~~~

`FileName` is the designated executable, and `ArgumentList` holds each argument. Because `UseShellExecute=false`, it uses the runtime's direct process start mechanism; **no intermediate CMD/PowerShell parser is needed** for the argument list itself.

### 20.1. Do Not Use `Arguments` and `ArgumentList` Simultaneously

`ProcessStartInfo.Arguments` is a command-line string formatted per runtime syntax; `ArgumentList` is an element-by-element collection. Do not mix the two mechanisms when the API/runtime treats them as mutually exclusive. Choose one approach and test it.

### 20.2. Windows PowerShell 5.1 Needs a Different Strategy

Windows PowerShell 5.1 is based on .NET Framework and does not have the same `ProcessStartInfo.ArgumentList` API as modern .NET. If you need to run a native program with complex data, consider using modern PowerShell or a launcher with a tested encoding library rather than writing a naive quoting implementation.

### 20.3. `UseShellExecute` and "Shell" Do Not Have Identical Meaning Across Frameworks

`ProcessStartInfo.UseShellExecute` chooses how to launch per framework/OS. `true` may rely on OS shell file associations to open files/URLs or apply other behaviors; `false` is better suited when you need to start an executable with specific arguments/streams. Do not equate `UseShellExecute=true` with opening Bash or CMD identically across all platforms.

### 20.4. Streams and `WaitForExit`

If `RedirectStandardOutput` and `RedirectStandardError` are enabled, both streams must be read without deadlocking before/concurrently with `WaitForExit`. The example above does not redirect streams so it stays simple; production code needs explicit capture/logging/timeout and cleanup design.

## 21. Windows: Quoting at the Right Layer and When CMD Must Be Invoked

Windows can involve different processing layers:

~~~text
Launcher application
      |
      +-- Direct CreateProcess -> command line -> executable's parser
      |
      +-- cmd.exe /c -> CMD grammar -> executable/batch -> next parser
      |
      +-- powershell.exe/pwsh -Command -> PowerShell grammar -> target command
~~~

They **do not share the same escaping system**.

### 21.1. A Data Argument Containing `&`

~~~text
argument = "a&b"
~~~

When passed directly to an executable through a list API, `&` is data. In `cmd /c mytool a&b`, `&` can act as a command separator, changing behavior. Simply wrapping in quotes may not protect all cases when complex variable expansion/reparsing occurs.

### 21.2. Should You Invoke `cmd.exe` Yourself?

If you need a **CMD builtin**, a trusted batch script, or CMD-style pipelines/redirection, an explicit interpreter may be required. If you only want to run native `mytool.exe`, choose a direct process launch API.

~~~python
# Native executable:
subprocess.run([r"C:\Tools\mytool.exe", "--name", "a&b"], check=True)

# Illustrating the CMD interpreter only; never concatenate external input into the string:
# subprocess.run(["cmd.exe", "/d", "/c", "echo fixed-text"], check=True)
~~~

### 21.3. Windows Paths Should Not Be Escaped Like Bash

`C:\Program Files\MyTool\mytool.exe` is a Windows pathname; `\` is ordinarily not a CMD escape character like in Bash. In Python source code, use raw strings or escape `\` according to **Python source syntax**; that is a different layer from CMD or Microsoft CRT quoting.

### 21.4. Invoking PowerShell from an App Also Has Its Own Parser

`pwsh -Command` asks PowerShell to parse the command text in its language. `pwsh -File script.ps1 args...` passes a script path and parameters via the PowerShell file entry point; which to use depends on your goal. With untrusted data, avoid embedding input into a command code string in `-Command`; use a script file with parameter binding or a clear native executable/API.

### 21.5. Batch Files Invoked from an App Do Not Behave Like Native Binaries

A `.bat` file can go through CMD via OS/runtime mechanisms, and exit status, argument expansion, quoting, and `%...%` variables are subject to the CMD parser. Do not use POSIX `argv` rules to reason about all Windows batch cases, especially when arguments contain `%`, `!`, `^`, and `&`.

## 22. Arguments, Environment, `cwd`, and Identity Are Independent Channels

When an application creates a child, it can control multiple aspects:

| Property | Example | Meaning |
| --- | --- | --- |
| Executable | `/usr/bin/mytool` | Which binary/script is run |
| Arguments | `["--mode", "summary"]` | Data/flags sent to the CLI parser |
| Environment | `TOOL_MODE=summary` | Variables the new process can read |
| Working directory | `/workspace` | Base for many relative paths |
| Standard input | Data from pipe/file | Stream going into the child |
| `stdout`/`stderr` | Pipe/file/terminal | Child data/diagnostics |
| Identity/privileges | UID/GID or Windows token | Effective OS permissions of the process |
| Lifecycle | PID, timeout, signal/termination | When it finishes and how it is reaped |

### 22.1. Passing `env` Is Not Passing an Argument

~~~python
import os
import subprocess

env = os.environ.copy()
env["TOOL_MODE"] = "summary"

# Does not pass --mode, though the child can read TOOL_MODE if it supports it.
# subprocess.run(["mytool"], env=env, check=True)
~~~

The tool only uses the variable if **designed to read that exact name**. Not every app automatically uses a variable named `TOOL_MODE`.

### 22.2. CWD Does Not Automatically Rewrite Path Arguments

Invoking with `cwd="/work"` and `--input "./a.txt"` lets the target program resolve the relative path against `/work`, but **the argument value itself remains `./a.txt`**—it does not turn into an absolute path automatically. Only the tool/parser/OS file operations resolve the actual path in context.

### 22.3. Do Not Assume the Child Always Receives the Full Environment

A launcher may supply a custom env map, strip secrets, or alter `PATH`. Thus, the same argument list in a terminal and in CI can produce different results because the **execution environment** differs.

### 22.4. Process Identity Does Not Change Because of `USER`/`USERNAME`

Passing `env={"USER":"root"}` does not make the child root. Linux UID/GID/groups and Windows tokens are established by process creation mechanisms, account/service managers, and OS policy. A process may receive the exact arguments and still get `Permission denied` when opening a file.

### 22.5. Configuring Output Directories Must Account for Real Permissions

An argument `--output /protected/data.json` merely passes the path to the program; it does not grant write permission. Real operations must validate paths, ownership/ACLs, symlinks/reparse points, sandboxing, and handle races/I/O errors.

## 23. Data Streams, Exit Codes, and Child Outcomes

A child process may **print valid content yet return an error code**, or **print nothing yet return 0**. The caller must understand the tool's protocol.

~~~text
application parent
   |
   +--> spawn executable with args
   |
   +--> write to child stdin (optional)
   |
   +<-- read stdout (data stream)
   +<-- read stderr (diagnostic stream)
   |
   +<-- process exit status / termination reason
   |
   +--> validate result and apply business policy
~~~

### 23.1. `stdout` and `stderr` Do Not Contain the Exit Code by Default

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print('READY'); sys.exit(9)"],
    capture_output=True,
    text=True,
    check=False,
)

print("Output:", result.stdout.strip())
print("Exit:", result.returncode)
~~~

`READY` is text; `9` is the status. If the application only checks for the substring `READY` and ignores `returncode`, it can falsely mark success.

### 23.2. Check the Code of Every Stage

If the app launches child A to fetch data and child B to parse it, these commands have **two separate exit codes**. When running via a shell pipeline `A | B`, the shell may have its own policy for the final status. Do not assume a pipeline string automatically reports all errors from A and B.

### 23.3. Capturing `stdout` Does Not Replace Data Validation

The child returns `0` but prints JSON with an invalid schema: the application must still report a parse/validation error. The child returns nonzero and `stdout` has partial data: the application must decide whether to discard data, retry, or save diagnostics per contract.

### 23.4. Exit Codes Vary by OS/Runtime

A POSIX process killed by a signal may be represented by a Python wrapper as a negative code; on Windows, exit codes can be 32-bit values displayed differently as signed/unsigned by tools. **Do not infer meaning from an isolated number** outside the tool and OS contract.

### 23.5. Timeouts Must Also Consider Orphan Processes and Incomplete Output

A timeout handler should track whether the process truly stopped, whether grandchildren remain, and whether temporary files need cleanup. For critical workflows, a supervisor/recovery mechanism is needed rather than just adding `timeout=5`.

## 24. Security When Launching Programs with Arguments

An argument list is a sound baseline for direct executables, yet several trust boundaries remain.

### 24.1. Never Let Users Choose an Arbitrary Executable

~~~python
# Anti-pattern if user_input_program comes from an HTTP request:
# subprocess.run([user_input_program, "--check"], check=True)
~~~

Even with `shell=False`, an attacker allowed to choose the executable can run dangerous programs if the process has privileges. **Allowlist executables** or map approved operations to fixed executable paths and arguments.

### 24.2. Option Injection Without a Shell

A tool accepting a positional argument with the value `--delete` may interpret it as a flag. Never use a user-supplied filename directly to dictate CLI flags. Check whether the tool supports `--` and validate modes/operations:

~~~python
# Valid only if mytool supports "--" to terminate options.
args = ["mytool", "--mode", "summary", "--", user_filename]
~~~

If the tool does not support `--`, use a different filename-passing contract or validate the input accordingly.

### 24.3. Arguments Can Leak in Process Listings and Logs

A process argument like `--password secret` may be recorded in shell history, process diagnostics, telemetry, crash reports, or CI logs depending on policy. **An argument list does not make a secret confidential.**

Prefer tool-approved secret channels: credential stores, appropriate file descriptors/stdin, scoped token injection, or workload identity. Environment variables also carry child-inheritance and debug risks; do not treat them as an unconditionally safe secret vault.

### 24.4. Do Not Use a Shell Just to "Easily Append an Option"

~~~python
# Anti-pattern: concatenating user options into a command string:
# subprocess.run("mytool " + user_options, shell=True)
~~~

It is better to parse options into **schema-validated data**, permit only an approved set of keys/values, and construct the list per contract.

### 24.5. `PATH` and Executable Trust

If `PATH` contains a directory writable by someone else, an executable could be replaced before the app launches it. For privileged programs, use a trusted absolute path, check provenance/permissions, control the working directory, and avoid untrusted plugin auto-discovery.

### 24.6. Resource Exhaustion and Hung Children

A child can print unbounded output, spawn many grandchildren, consume excessive CPU/RAM, or never exit. Set appropriate time/memory/output limits, manage process groups/jobs, and drop privileges. **An argument-list API is not a sandbox.**

### 24.7. Logging with Redaction

In diagnostic logs, you can record:

~~~text
program: approved-tool
argument_count: 4
option_names: [--input, --format]
cwd: project-workspace
duration: ...
exit_status: 0
secret_values: [REDACTED]
~~~

This is a template, not real output. Do not log raw `argv` if it contains tokens, customer paths, PII, or confidential data. If correlation is needed, use a run ID/audit ID with retention and access controls.

## 25. Lab: Observing the Exact Argument List in the Child

Running a program that **only prints the arguments it receives** is a good way to verify whether the caller preserves argument boundaries. The lab does not alter permissions, delete files, or use the network.

Save `inspect_argv.py` in a dedicated lab directory:

~~~python
#!/usr/bin/env python3
import json
import sys

received = sys.argv[1:]
print(json.dumps({
    "argument_count": len(received),
    "arguments": received,
}, ensure_ascii=True))
~~~

Use JSON instead of plain text echo to distinguish strings with spaces, newlines, quotes, and empty strings:

~~~json
{
  "argument_count": 3,
  "arguments": ["alpha beta", "", "a&b"]
}
~~~

### 25.1. Testing from Python with the Same Interpreter

Save `try_args.py` in the same directory:

~~~python
import subprocess
import sys
from pathlib import Path

inspector = Path(__file__).with_name("inspect_argv.py")
values = [
    "alpha beta",
    "",
    'literal "quotes"',
    "a&b;c|d",
    "-starts-with-dash",
    "dòng 1\ndòng 2",
    "tiếng Việt",
]

result = subprocess.run(
    [sys.executable, str(inspector), *values],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
)

print(result.stdout)
~~~

**Expected:** the child receives 7 arguments; the empty string does not vanish; `&`, `;`, and `|` do not execute extra commands; the newline stays **inside one argument**.

### 25.2. Testing from Bash with an Array

~~~bash
# Run only in the lab directory if python3 is available.
args=('alpha beta' '' 'a&b;c|d' '-starts-with-dash')
python3 ./inspect_argv.py "${args[@]}"
~~~

Expect exactly 4 arguments. Do not replace a Bash array with a string containing multiple quotes and expand it unquoted.

### 25.3. Testing from PowerShell with an Array

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$arguments = @(
    '.\inspect_argv.py',
    'alpha beta',
    '',
    'a&b;c|d'
)

& $python @arguments
$rc = $LASTEXITCODE
"Exit code: $rc"
~~~

On Windows PowerShell 5.1, empty arguments may be handled differently from modern PowerShell. **Observe the output on the runtime actually in use** instead of assuming every version produces identical results.

### 25.4. .NET `ProcessStartInfo.ArgumentList`

When using PowerShell 7+ and a .NET version supporting `ArgumentList`:

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $python
$psi.UseShellExecute = $false

$psi.ArgumentList.Add('.\inspect_argv.py')
$psi.ArgumentList.Add('alpha beta')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('a&b;c|d')

$child = [Diagnostics.Process]::Start($psi)
try {
    $child.WaitForExit()
    "Exit code: $($child.ExitCode)"
}
finally {
    $child.Dispose()
}
~~~

When you need to capture child output, redirect streams and read them properly; this example only checks arguments and exit code.

### 25.5. Testing Literals with Shell-Like Characters

~~~python
import subprocess
import sys

value = "literal; echo SHOULD_NOT_RUN"
subprocess.run(
    [sys.executable, "inspect_argv.py", value],
    check=True,
)
~~~

Expect the inspector to print **one argument**; `echo SHOULD_NOT_RUN` is text and is not executed by a shell.

### 25.6. Verification Matrix

| What to Check | Evidence |
| --- | --- |
| Number of arguments | `argument_count` |
| Boundaries and order | Compare each array element |
| Empty string preserved | Element `""` is present |
| Spaces not split | `"alpha beta"` stays a single element |
| Special characters as data | `&`, `;`, `|` remain inside the string |
| Unicode/newlines intact | Decode JSON, compare logical characters |
| Exit code accurate | Capture status separately |
| No secret leakage | Use only dummy lab data |

### 25.7. Limitations of the Test

The inspector proves **the Python runtime on a specific OS** receives the expected argument list. It does not guarantee another application has the same parser, another binary is trustworthy, or the input has been validated against business rules.

## 26. Complete Python Wrapper: Verifying the Child's Result

Here is a Python application that **only launches the lab's `inspect_argv.py` program**, without calling a shell, modifying files, or sending network requests. It combines executable path, argument list, `cwd`, output capture, timeout, status, and validation.

Save `verify_launch.py` next to `inspect_argv.py`:

~~~python
#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path


def verify_arguments(expected: list[str]) -> dict:
    # Python 3.9+ for list[str] type annotation.
    if not isinstance(expected, list):
        raise TypeError("expected must be a list")
    if not all(isinstance(x, str) for x in expected):
        raise TypeError("arguments must be strings")

    inspector = Path(__file__).with_name("inspect_argv.py").resolve(
        strict=True
    )
    python_exe = Path(sys.executable).resolve(strict=True)
    cmd = [str(python_exe), str(inspector), *expected]

    try:
        result = subprocess.run(
            cmd,
            cwd=str(inspector.parent),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="strict",
            check=False,
            timeout=5,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("inspector timeout") from exc
    except OSError as exc:
        raise RuntimeError("inspector launch failed") from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"inspector returned {result.returncode}"
        )

    try:
        received = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("invalid JSON from inspector") from exc

    if not isinstance(received, dict):
        raise RuntimeError("expected JSON object")

    values = received.get("arguments")
    count = received.get("argument_count")

    if not isinstance(values, list) or values != expected:
        raise RuntimeError("argument content/boundary mismatch")
    if type(count) is not int or count != len(expected):
        raise RuntimeError("argument count mismatch")

    return received


def main() -> int:
    demo_args = [
        "a b",
        "",
        "a&b;c|d",
        'literal "quote"',
        "dòng 1\ndòng 2",
    ]
    record = verify_arguments(demo_args)
    print(json.dumps(record, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 26.1. Why Are the Executable Path and Inspector Path Absolute?

`Path(...).resolve(strict=True)` produces an explicit path and confirms the file exists at lookup time, reducing working-directory and `PATH` errors. **It does not prove the file is trustworthy**: if the lab file belongs to an attacker or can be swapped between lookup and start, apply trust checks, ownership/ACLs, and OS race protections.

### 26.2. No Shell Parser in Between

`cmd` is a list, and `subprocess.run` defaults to `shell=False`. A string containing `;` does not become a shell command. If the child receives different content, the wrapper catches it by comparing the JSON against `expected`.

### 26.3. `stdout` Is a Protocol, Not Decorative Text

The wrapper parses JSON and verifies the object, count, array, and every string. It does not treat words like `READY` or `OK` as proof. `stderr` is strictly for diagnostics; production code should filter sensitive information and bound output size.

### 26.4. Limitations in Production Deployment

- `sys.executable` is the current app's interpreter; real applications may need a version-pinned binary from a trusted source.
- Capturing both `stdout` and `stderr` can consume excessive RAM if the child prints large output.
- `timeout` handles the direct child and does not automatically stop all descendants.
- There are no sandboxes, quotas, process-tree supervisors, or dedicated secret policies in this lab.
- The inspector only verifies Python `argv`, not another tool's parser.
- Files can change between `resolve` and launch if the directory is untrusted.

### 26.5. Interpreting Success or Failure

If the script succeeds, the Python child received exact boundaries for values with spaces, empty strings, quotes, special characters, and newlines. If it fails, separate **launch failure**, **timeout**, **nonzero exit**, **invalid JSON**, and **argument mismatch** to fix the root cause.

## 27. Real-World Scenarios: Same Data, Different Invocations

### 27.1. Scenario A — Paths with Spaces

An application tries to invoke a tool like this:

~~~python
# Incorrect if tool_path contains spaces and another shell/parser is involved:
command = tool_path + " --input " + input_path
~~~

If `tool_path = "C:\\Program Files\\MyTool\\mytool.exe"` and `input_path = "Q1 Report.csv"`, the command may be split incorrectly or resolve a different executable.

**Design:** verify the executable path and pass `[tool_path, "--input", input_path]` to the process launch API. Test with paths containing spaces and the argument inspector. Do not insert quotes into list values manually.

### 27.2. Scenario B — User Names a File Starting with a Hyphen

A tool accepts a positional input path `-draft.txt`. The argument list preserves `-draft.txt`, yet the tool's parser may interpret it as an option.

**Design:** verify whether the tool supports the `--` terminator before positional inputs or use another explicit file-path interface, then validate the resource. This is **option injection**, not necessarily shell injection.

### 27.3. Scenario C — Replacing Node.js `exec` with `execFile`

An application uses `exec('mytool --name ' + userInput)` to run a tool, and an input containing `&` is treated as a command separator in the shell.

**Design:** use `execFile('mytool', ['--name', userInput], ...)` if it is a native executable and the parser supports it, or `spawn` to stream large outputs. Do not merely add manual quotes around a command string.

### 27.4. Scenario D — Windows PowerShell 5.1 Drops Empty Arguments

A script calls a native tool with an element `''`, but the tool receives one fewer argument on older Windows PowerShell. The same script on PowerShell 7.4 can behave differently.

**Design:** use `inspect_argv.py` to test the real runtime/version instead of guessing. When exact boundaries are required in modern .NET, `ProcessStartInfo.ArgumentList` is an option; on older .NET Framework, verify a compatible quoting solution.

### 27.5. Scenario E — CI Runs Differently from a Local Machine

An app invokes `"mytool"` via `PATH`. In a developer's terminal, `PATH` points to version 2, while the CI runner points to version 1; CLI flags changed between the two versions.

**Design:** pin the version, specify a trusted executable path/installation, log non-sensitive **version and command identity**, and do not expect a user's shell profile `PATH` to be loaded in CI. Resolve nonzero codes and parser mismatches against the real tool version.

### 27.6. Scenario F — Child Does Not Stop After Timeout

A parent app sets a 5-second timeout on a tool. The tool spawns a grandchild writing data; the parent kills the tool, yet the grandchild keeps running and holding a file lock.

**Design:** treat **process tree/group** lifecycle as a distinct requirement. Use OS-appropriate supervisors/process groups/Job Objects, clean up, and verify no unintended work remains. Do not assume `timeout=5` automatically guarantees transactional rollback.

### 27.7. Scenario G — Tool Prints Data Yet Reports Failure

A program outputs partial JSON to `stdout` and returns code `4` because a final step failed. The caller parses JSON without checking `returncode`, resulting in corrupt reports.

**Design:** capture `stdout`/`stderr`/status separately; only parse or use data per the tool's contract. You may need to discard output on error, verify checksums, and raise clear exceptions/codes to the caller.

### 27.8. Scenario H — Bash Script Receives Multiple Wrong Arguments

A wrapper stores `args='--input "a b"'` and runs `mytool $args`. Bash performs word splitting, while quotes **inside the variable** do not act as syntactic quotes.

**Design:** use an array:

~~~bash
args=(--input "a b")
mytool "${args[@]}"
~~~

Each element reaches the tool intact without needing `eval`.

## 28. Diagnostic Workflow When a Child Program Runs Incorrectly

When a launcher "passes the right input yet the tool does not receive it", follow this order:

1. **Identify the target binary/script:** which file is the OS actually executing, and which version?
2. **Identify the process API:** Python `subprocess`, Node `spawn`/`execFile`, Java `ProcessBuilder`, Go `exec.Command`, or a shell string?
3. **Check whether a shell is involved:** `shell=True`, `exec`, `cmd /c`, `pwsh -Command`, batch, or shell file association?
4. **Record expected argument boundaries:** separate executable, index, and text of each element.
5. **Test with an inspector** and non-sensitive lab data; compare count/order/empty/Unicode/quotes.
6. **Check the tool's CLI parser:** `--key value` vs `--key=value`, `--` support, duplicate flags, option injection?
7. **Check executable lookup:** `PATH`, absolute path, runtime, execute permission, and binary trust.
8. **Check working directory:** where do relative input/config/output paths resolve?
9. **Check the child's environment:** not just the parent shell's variables; which variables are inherited/filtered?
10. **Check identity/permissions:** does the child have sufficient UID/GID/token to read/write resources?
11. **Check `stdin`:** does the tool actually read `stdin` or require a filename/flag?
12. **Check `stdout`/`stderr` separately**, seeing if a pipeline or redirect altered the data?
13. **Check exit status:** `0`, nonzero, signal, launch error, or timeout?
14. **Check stream deadlock/size:** did the child block on a full pipe or exceed `maxBuffer`?
15. **Check the process tree:** did child/grandchildren stop after timeout/cancel?
16. **Check encoding:** UTF-8 locale, Windows Unicode, newlines, and raw bytes/binary data.
17. **Check system limits:** `ARG_MAX`, Windows command-line length, permissions/resource quotas.
18. **Document root cause and reproduction**, without storing raw secret `argv`/environment.
19. **Choose the minimal necessary fix:** fix API/list, schema, executable path, or runtime; do not switch to a shell just to "make it work".
20. **Re-test both success and error cases**, including inputs with spaces, empty strings, quotes, special characters, and timeouts.

### 28.1. Useful Diagnostic Fields

~~~text
launcher_language: Python
launcher_runtime: version in approved environment
target_program: trusted path or identifier
target_version: checked and recorded
args_count: 4
args_shapes: [option, path, option, enum]
shell_used: false
working_directory: approved workspace
stdout_bytes: 128
stderr_bytes: 0
exit_code: 0
duration_ms: observed value
sensitive_values: omitted
~~~

This is a **log template**, not real output. Runtime figures must be gathered from actual runs; never fabricate values during an investigation.

### 28.2. Common Symptoms and Root Causes Table

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| Tool receives more args than expected | Command string was split | Use a list and an inspector |
| Path with spaces fails to open | Passed as multiple elements or wrong literal quotes | Inspect `argv` and real path |
| Empty string vanishes | Native argument passing/runtime version difference | Test PowerShell/.NET/Windows |
| `&` triggers another command | A shell/CMD parser is involved | Pass executable and list directly |
| `--input` reports missing value | Flag/value packed into wrong elements | Check parser contract and argument count |
| Filename starting with `-` treated as flag | Option injection in target tool | Use `--` if tool supports it |
| `FileNotFoundError` | Wrong executable/path/working directory | Use absolute trusted path |
| `PermissionError` | OS denies execution/resource access | Verify identity, ACL, and operation |
| Child returns 7 even though stdout has READY | Status is distinct from text | Check `returncode` and output separately |
| Stderr has text yet code is 0 | Tool uses stderr for warnings/progress | Read contract |
| Hangs while reading stdout | `stderr` pipe may be full | `communicate`/async streams |
| Process killed yet file stays locked | Grandchild still running | Manage process tree |
| Vietnamese output garbled | Encoding/locale/runtime mismatch | Test raw bytes and decoding |
| CI runs different tool than local | Different `PATH`/version/launcher | Pin executable and log version |
| CMD batch behaves differently from `.exe` | Batch goes through CMD grammar | Control parser/quoting |
| Node `exec` suffers injection | Command string runs through shell | `execFile`/`spawn` with args |
| Java `waitFor` hangs | Child pipe full | Inherit/redirect/read streams |
| Go `Run` returns error without `ExitCode` | Child failed to start | Distinguish `ExitError` from OS error |
| Tool does not see new env | Modified wrong process/launcher | Check child env at creation |
| Exit code 0 yet output missing | Missing business validation | Validate file/schema/checksum |

### 28.3. When Not to Spawn an Executable

If the task is a simple operation like creating a directory, reading JSON, renaming a file, or in-process calculation, **direct library APIs** are often easier to test and safer than spawning a shell tool. Do not launch a new process merely because it is something you could type in a terminal. Weigh performance, portability, error handling, and data transfer.

## 29. Scenario Exercises and Answers

The questions below focus on **argument boundaries** and do not require executing dangerous code or modifying the system. Assume the tool is an authorized native executable unless stated otherwise.

### Exercise A — One Argument or Two Arguments?

~~~python
a = ["mytool", "--name", "Nguyễn An"]
b = ["mytool", "--name Nguyễn An"]
~~~

**Question:** How many arguments after the executable does the tool receive in each case?

**Answer:** `a`: 2; `b`: 1. A string containing spaces remains a single element when the launcher preserves list boundaries.

### Exercise B — Quotes Inside a List

~~~python
a = ["mytool", "--input", "Q1 Report.csv"]
b = ["mytool", "--input", '"Q1 Report.csv"']
~~~

**Question:** Are the two values the same?

**Answer:** No. `b` contains two literal double quotes; if the tool treats the path verbatim, it may look for the wrong filename.

### Exercise C — Empty vs. Omitted

~~~text
["--label", ""]
["--label"]
[]
~~~

**Answer:** Respectively: option with an empty string; option missing a value (if the parser requires a value); and option not provided. These are three distinct contracts.

### Exercise D — Shell Injection via Semicolon

An input is `"alpha; echo EXTRA"` and is sent as a string element to Python `subprocess.run(["mytool", "--name", value], shell=False)`.

**Answer:** When invoking a native executable directly, `;` is data sent to the tool and does not automatically create an `echo` command. However, the tool could still have its own dangerous parser/operation.

### Exercise E — POSIX `argv` vs. Windows `CreateProcess`

**Question:** Can Windows `CreateProcessW` be assumed to receive an `argv[]` at the kernel boundary just like POSIX `execve`?

**Answer:** No. Windows takes a command-line string; the target application's runtime may parse it into `argv` using its own rules.

### Exercise F — NUL in an Argument

**Question:** Can arbitrary bytes containing `\0` be passed inside a POSIX argument?

**Answer:** No. NUL terminates the argument string; use stdin/file/IPC for binary data.

### Exercise G — Filename Starting with a Dash

A user submits `-report.txt` as a positional filename, and the tool reports an unknown option.

**Answer:** Follow the CLI contract: use `--` if supported, or pass the filename via an option/alternative path API. This is **option injection**, which an argument list alone does not solve.

### Exercise H — Python `check=True`

~~~python
subprocess.run(["mytool", "--check"], check=True)
~~~

**Question:** When the tool returns code `5`, does Python return a `CompletedProcess` normally?

**Answer:** With `check=True`, Python raises `CalledProcessError`; the exception carries `returncode=5`. If the tool failed to start, it may raise another `OSError`.

### Exercise I — `stdout` and Exit Code

A tool prints `SUCCESS` to `stdout` yet returns code `9`.

**Answer:** The caller should not infer success from `stdout` alone. Check the exit code contract and validate the output.

### Exercise J — Python Interpreter Path

**Question:** Why should labs use `sys.executable` instead of `"python"`?

**Answer:** `sys.executable` points to the current process's interpreter; the name `python` may resolve differently via `PATH`/venv/launcher. It still needs trust/version verification in production.

### Exercise K — `PATH` vs. Executable Path

A program invokes `"mytool"` via `PATH`. On CI, it picks a different tool version than locally.

**Answer:** This is not an argument-count bug. Control executable resolution, pin the version, choose a trusted path, and inspect the launcher environment.

### Exercise L — Working Directory

~~~python
subprocess.run(["mytool", "--input", "./data.csv"], cwd="/tmp/work")
~~~

**Question:** Does `./data.csv` automatically become the absolute argument `/tmp/work/data.csv`?

**Answer:** No. The argument remains the string `./data.csv`; the tool/OS typically resolves the pathname when opening the file relative to working directory `/tmp/work`. For URLs or other parsers, semantics may differ.

### Exercise M — Environment Is Not `argv`

~~~python
subprocess.run(["mytool"], env={"TOOL_MODE": "summary"})
~~~

**Answer:** The child receives an environment containing `TOOL_MODE` via process creation; `--mode summary` is not automatically added to `argv`. The tool uses the variable only if its contract supports it. An overly minimal environment map can also cause runtime errors on some OSes.

### Exercise N — Timeout and Grandchildren

The parent kills the child after 5 seconds; the child had previously spawned a grandchild.

**Answer:** You cannot claim the grandchild definitely died. You need a properly designed process group/Job Object or supervisor, along with output/cleanup handling.

### Exercise O — Node.js `exec` vs. `execFile`

**Question:** Which API takes a command string parsed by a shell by default?

**Answer:** `exec(commandString)`. `execFile(file, args)` takes an executable + args array and does not invoke a shell by default for native executables.

### Exercise P — Java `ProcessBuilder`

~~~java
new ProcessBuilder("mytool", "--name", "Alice Smith");
~~~

**Question:** Does `Alice Smith` become one or two arguments?

**Answer:** One argument; it is a single entry in `ProcessBuilder`'s list.

### Exercise Q — Go `CombinedOutput`

**Question:** Does `cmd.CombinedOutput()` keep `stdout` and `stderr` as two separate strings?

**Answer:** No. It merges both output sources, making it unsuitable when a parser must read only `stdout` while `stderr` holds diagnostics.

### Exercise R — PowerShell Native Arguments

**Question:** Why check `$PSNativeCommandArgumentPassing`/version when passing `''` and quotes?

**Answer:** Native argument passing differs between Windows PowerShell 5.1 and modern PowerShell. Test argument boundaries on the target runtime rather than guessing from source syntax.

### Exercise S — Bash Arrays and `$@`

~~~bash
args=(--name 'a b' --label '')
mytool "${args[@]}"
~~~

**Answer:** The tool receives four arguments: `--name`, `a b`, `--label`, and an empty string. Quoted array expansion preserves each element's boundaries.

### Exercise T — Is `shell=False` Enough for Security?

**Question:** An API uses an argument list with `shell=False`, but the user can choose an arbitrary executable and the caller runs with high privileges. Is the system safe?

**Answer:** No. Arbitrary executable selection can still run unintended code; you need allowlists/binary trust, least privilege, resource policies, output controls, and validation of permitted operations.

### Exercise U — Files with Spaces and Literal Quotes

An app passes the value `"a \"quoted\" file.txt"` as one argument to a Python child.

**Answer:** If the value genuinely contains quotes, the child receives them as data; manually adding quotes in a list API can produce a different filename. Distinguish quotes **in Python source syntax** from actual quotes **inside the string**.

### Exercise V — Streaming Instead of Buffering

A child emits gigabytes of logs; the app uses `capture_output=True` or Node `execFile` with the default buffer.

**Answer:** There is a risk of exhausting memory or exceeding buffer limits; design streaming, file redirection, or an incremental parser with backpressure and limits.

### Exercise W — Shell Builtins

**Question:** Why does calling `subprocess.run(["cd", "/tmp"])` not change the Python parent's current working directory?

**Answer:** `cd` is usually a shell builtin rather than a child executable of that sort; even if a child changes its `cwd`, it does not change the parent's `cwd`. Use the parent's filesystem/path API or the `cwd` parameter for the child.

### Exercise X — Process Identity

**Question:** Does `env={"USER":"root"}` automatically make the child root?

**Answer:** No. UID/GID or Windows access tokens are set via OS security/process creation mechanisms; environment strings do not grant privileges.

### Exercise Y — Native Output and Exit Status

A child prints schema-valid JSON yet returns code `4`.

**Answer:** It cannot be considered a success if the tool contract requires exit `0`. Decide whether to discard the data, retry, or report a combined error; status and output are separate channels.

### 29.1. True/False Self-Check Table

| Statement | True/False | Why |
| --- | --- | --- |
| "An argument list and a command string are the same data type" | False | A list preserves individual values; a string requires a parser |
| "Quotes in a terminal are always passed literally into `argv`" | False | Shells usually strip syntactic quotes |
| "An entry containing spaces can still be one argument" | True | When using a list API |
| "An empty string and omitting an argument are the same" | False | Different boundaries |
| "POSIX `execve` passes arguments through Bash" | False | `execve` does not need a shell |
| "Windows `CreateProcessW` has the exact same `argv` ABI as POSIX" | False | It takes a command-line string |
| "Manually adding quotes to every string in a list is always right" | False | Quotes can become literal data |
| "`shell=False` eliminates all security risks" | False | Tool parsers/options/executables still carry risks |
| "A NUL character can appear inside a POSIX argument" | False | NUL terminates the string |
| "The CLI parser decides whether `--flag=value` is valid" | True | Depends on the tool's interface |
| "An argument containing `&` is a command separator even without a shell" | False | It is data when invoked directly |
| "Python `check=True` raises when the child exits nonzero" | True | `CalledProcessError` |
| "Text on `stderr` means exit code is always nonzero" | False | Tools can print warnings |
| "Child timeout automatically kills all grandchildren" | False | Process-tree management is needed |
| "Large `PIPE` output can deadlock when the parent only calls `wait`" | True | Pipe buffers have finite capacity |
| "Node `execFile` invokes a shell by default" | False | Not for native executables |
| "Java `ProcessBuilder` runs a Bash pipeline on `\|`" | False | `\|` in an argument is text |
| "Go `exec.Command` expands globs via a shell automatically" | False | Not by default |
| "Bash quoted array expansion preserves each element" | True | `"${args[@]}"` |
| "Windows batch always uses the same parser as a PE executable" | False | Separate CMD semantics |
| "PowerShell 5.1 and 7+ preserve empty arguments identically in all cases" | False | Native argument passing differs |
| "An argument list automatically grants permission to read the output file" | False | OS access checks are separate |
| "If a child returns 0, business output is guaranteed correct" | False | Validation is still required |
| "You can log all raw `argv` because lists cannot contain secrets" | False | Arguments can still leak secrets |
| "Testing with an inspector reveals real argument boundaries" | True | Using demo input and target runtime |

## 30. Checklist Before Calling a Program from an Application

- [ ] Have I identified the executable to run and the appropriate version?
- [ ] Do I distinguish the executable path from the argument list?
- [ ] Am I avoiding stuffing the entire command into one string when the API supports an argument list?
- [ ] Do I understand that a list element containing spaces is still a single argument?
- [ ] Am I avoiding adding literal quotes just because a path has spaces?
- [ ] Do I distinguish `--key value` and `--key=value` per the CLI contract?
- [ ] Do I know whether the tool supports `--` to end option parsing?
- [ ] Have I checked that values starting with `-` do not become unintended options?
- [ ] Am I avoiding concatenating external data into `shell=True` or Node `exec(commandString)`?
- [ ] Do I understand an argument list does not prevent option injection or dangerous tool features?
- [ ] Do I prevent arbitrary input from selecting the executable?
- [ ] Do I control `PATH` and executable trust when the process runs with high privileges?
- [ ] Do I know POSIX `execve` takes `argv`/`envp` while Windows `CreateProcess` uses a command-line string?
- [ ] Am I avoiding applying POSIX quoting to CMD or Microsoft CRT?
- [ ] Do I distinguish `.exe` programs from `.bat`/`.cmd` batch scripts on Windows?
- [ ] Do I know shell builtins are not always spawnable executables?
- [ ] In Python, do I use `subprocess.run(list, shell=False)` for native tools?
- [ ] Have I handled `check=True`/`returncode` and launch errors separately?
- [ ] Do I handle `FileNotFoundError`, `PermissionError`, timeouts, and nonzero exits?
- [ ] Have I set `cwd` explicitly when relying on relative paths?
- [ ] Do I know `env` supplied to the child is independent of the argument list?
- [ ] Am I avoiding using `USER`/`USERNAME` environment variables to prove process identity?
- [ ] Am I avoiding accidentally passing all parent secrets to an untrusted child?
- [ ] Do I distinguish `stdout` as data, `stderr` as diagnostics, and exit status as a separate signal?
- [ ] Do I avoid concluding success merely because `stdout` contains `"READY"`?
- [ ] Do I validate data/schema and output files after the child returns 0?
- [ ] Do I handle large outputs via streaming/files instead of unbounded capture?
- [ ] Do I avoid waiting on a child with full pipes without reading concurrently?
- [ ] Do I use stdin/files/IPC for long or binary data rather than forcing them into `argv`?
- [ ] Have I tested NUL, newlines, Unicode, quotes, and empty arguments on the target runtime?
- [ ] Do I understand timeout does not guarantee killing the entire process tree?
- [ ] Do I have a cleanup/rollback plan if the child or OS terminates it?
- [ ] In Node, do I distinguish `spawn`, `execFile`, and `exec`?
- [ ] In Java, do I use `ProcessBuilder` instead of manually splitting command strings?
- [ ] In Go, do I use `exec.Command`/`CommandContext` with proper lifecycle handling?
- [ ] In Bash, do I use `"${args[@]}"` or `"$@"` to preserve argument boundaries?
- [ ] In PowerShell, do I use `& $exe @arguments` and capture `$LASTEXITCODE`?
- [ ] Have I tested on the exact PowerShell version, including empty strings and embedded quotes?
- [ ] Do I avoid treating `Start-Process -ArgumentList` as guaranteeing intact `argv` across all versions?
- [ ] If using `ProcessStartInfo.ArgumentList`, do I know the target .NET/runtime supports it?
- [ ] Have I avoided combining `Arguments` string and `ArgumentList` when the API forbids it?
- [ ] Have I checked `CreateProcess`/CMD quoting at the right parser layer?
- [ ] Have I avoided mixing `-Command` code with untrusted arguments in PowerShell?
- [ ] Do I know Windows batch files can run through CMD even when the caller did not explicitly write a shell command?
- [ ] Do I have safe logging: executable identity, count, option names, and status, without leaking tokens?
- [ ] Do I avoid putting API keys/passwords in raw `argv` if the tool provides a safer channel?
- [ ] Do I have output/CPU/time/process quotas suited to the child's trust level?
- [ ] Have I considered that the child might spawn grandchildren and how to stop them?
- [ ] Have I tested empty arguments, whitespace, `&`, `;`, `|`, newlines, and Unicode?
- [ ] Do I have an inspector program to compare the actual received count and values?
- [ ] Do I verify the process runs in the right `cwd`, `env`, and identity, not just on a personal terminal?
- [ ] Do I know exit codes, launch errors, pipe read errors, and output parse errors are distinct?
- [ ] Have I tested cases where the executable does not exist or lacks execute permission?
- [ ] Have I tested cases where the child returns nonzero yet `stdout` has content?
- [ ] Have I tested timeouts and cleanup state when workflows have side effects?
- [ ] Do I avoid modifying `PATH`/User environment or elevating privileges just to "fix" argument bugs?
- [ ] Do I have path and permission checks at the actual operation to avoid TOCTOU?
- [ ] Have I documented the tool's CLI contract: options, positionals, exit codes, and output?
- [ ] Have I verified the code on the deployed OS/runtime/version, not only on the dev machine?

### 30.1. Quick Summary: Recommended Invocation Approaches

| Environment | Suitable Starting Point | Notes |
| --- | --- | --- |
| Python | `subprocess.run([exe, arg1, ...], shell=False)` | Capture/check/timeout/exceptions |
| Node.js | `spawn(exe, [args], {shell:false})` or `execFile` | Streams vs. buffered output |
| Java | `new ProcessBuilder(exe, arg1, ...)` | Read stdio, wait properly, and clean up |
| Go | `exec.Command(exe, args...)` | `Run`/`ExitError`, streams/context |
| Bash | `"$exe" "${args[@]}"` | Quote expansion, avoid `eval` |
| PowerShell | `& $exe @args` | Native argument passing depends on version |
| PowerShell 7+/.NET | `ProcessStartInfo.ArgumentList` | Do not mix with `Arguments` string |
| Windows CMD/batch | Use interpreter only when truly needed | Separate CMD quoting/expansion |

### 30.2. When to Choose Direct APIs Instead of Spawning

If an application only needs to read files, create directories, parse JSON, send HTTP requests, or compute in-process, **direct library APIs** are often easier to test, have less overhead, and avoid translating between parsers. Spawn only when you need to invoke an external program by contract, isolate a task, or integrate with a system that exposes a CLI.

**Conclusion:** **running a program with an argument list** means choosing a trusted executable and passing **each argument as a separate value**, instead of concatenating a string for a shell to parse. On POSIX, `execve` uses `argv`; on Windows, `CreateProcess` takes a command-line string, so the launcher/runtime must encode it and the target program must parse it under compatible rules. Python `subprocess.run(list)`, Node `spawn`/`execFile`, Java `ProcessBuilder`, Go `exec.Command`, Bash arrays, and PowerShell native invocation all clarify invocations when used properly for the target version. Yet argument boundaries do not replace **validation, binary trust, least privilege, `stdout`/`stderr`/exit handling, timeout/process-tree management, and business result verification**. Use an inspector program, test empty/whitespace/special-character data, and verify on the target OS/runtime so your application invokes programs safely, diagnostically, and reproducibly.
