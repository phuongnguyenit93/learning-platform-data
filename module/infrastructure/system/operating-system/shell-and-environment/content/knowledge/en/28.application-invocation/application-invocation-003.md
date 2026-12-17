# Specifying the Working Directory and Environment of a Child Process

> **Chapter:** Application Invocation
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable task automation.

An application invokes a converter tool with the relative path `input/report.csv`: it succeeds when launched from an IDE, yet fails with *file not found* in CI. On a developer machine, a script calls `java` from JDK 21; inside a service running the same script, the selected Java turns out to be JDK 17. A developer tries to fix it by running `cd` or `export` inside a child shell, yet the parent application's directory and variables remain unchanged. These bugs share the same root cause: **the working directory and environment of a child process must be specified at the exact time the process is created**.

When an application invokes another program, the operating system creates or launches a **new process** with attributes such as executable, arguments, environment, working directory, permissions, and I/O streams. In most cases, the child process initially inherits certain state from the parent, but **does not share a live mutable environment object that propagates back from child to parent**. On Unix-like systems, `fork`/`execve` and spawn APIs perform this in specific ways; on Windows, `CreateProcess` takes an environment block and current directory along with startup information. APIs in Python, Node.js, .NET, Java, Go, and PowerShell abstract those details to varying degrees.

This lesson focuses on **specifying `cwd` and environment when invoking a child process from an application**, without being tied to one language. The goal is to know what belongs to the parent application, what is transferred to the child, how to use direct APIs instead of concatenating a shell command string, and how to verify results without altering system configuration. Labs only observe or use isolated temporary directories; no `sudo`, Registry edits, persistent `PATH` changes, or untrusted programs are needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **working directory**, executable path, script path, and arguments.
2. Explain how an environment is supplied to a process at launch time.
3. Understand that `cwd` and environment can be **specified per child** without mutating global parent state.
4. Distinguish **inheriting an environment**, **overriding specific variables**, and **replacing the entire environment**.
5. Understand that `PATH` is used to locate executables in some mechanisms, rather than acting as an absolute JDK/application selector.
6. Avoid confusing the caller's current directory with the directory containing the executable.
7. Predict which `cwd` a relative path is resolved against.
8. Use Python `subprocess.run(..., cwd=..., env=..., shell=False)`.
9. Use Node.js `spawn(..., { cwd, env, shell: false })`.
10. Know how `execFile` differs from `exec` in Node.js.
11. Distinguish PowerShell direct invocation `&` from `Start-Process -WorkingDirectory`.
12. Modify process-local environments in PowerShell with restoration, and understand limitations under concurrent tasks.
13. Use .NET `ProcessStartInfo.WorkingDirectory` and `Environment` appropriately.
14. Use `ProcessBuilder.directory()` and `environment()` in Java.
15. Understand the meaning of `Cmd.Dir`/`Cmd.Env` when using Go `os/exec`.
16. State the differences among `cmd.exe /c`, Bash `-c`, and PowerShell `-Command`.
17. Pass arguments separately to avoid quoting/injection errors.
18. Inspect process identity, current directory, `PATH`, and environment **from inside the child process itself**.
19. Capture exit status and `stdout`/`stderr` properly when spawning processes.
20. Understand that child and grandchild processes continue inheriting the environment they received.
21. Avoid leaking tokens/secrets through env dumps, debug logs, or dynamic shell invocations.
22. Design stable workflows for CLIs, services, CI/containers, and task schedulers.

## 2. Five Inputs to Consider When Launching a Process

An application calling an external command needs more than a command string:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Executable** | Which file/program is actually invoked? | `/usr/bin/git`, `C:\Tools\app.exe`. |
| **Arguments** | Which values, and what are each value's boundaries? | `["-C", "/srv/project", "status"]`. |
| **Working directory (`cwd`)** | In which directory does the child process start? | `/srv/project`. |
| **Environment** | Which variables are supplied to the child process? | `PATH`, `HOME`, `LANG`, `JAVA_HOME`, `APP_MODE`. |
| **I/O and lifecycle** | Where do `stdin`/`stdout`/`stderr` go, how long to wait, how to get status? | Capture output, timeout, exit code. |

These components are **conceptually independent**. An executable can be invoked by absolute path while running with a completely different `cwd`. An environment containing `HOME=/home/runner` does not automatically make `cwd` equal `/home/runner`.

## 3. State Transfer Diagram from Parent to Child

```mermaid
flowchart TD
    A["Parent application\ncwd, environment, credentials"] --> B["Process creation API"]
    C["Executable + argv"] --> B
    D["cwd override (optional)"] --> B
    E["env overlay / env replacement (optional)"] --> B
    B --> F["Child process\ninitial cwd and environment"]
    F --> G["Reads relative paths / env"]
    F --> H["May spawn grandchild processes"]
    H --> I["Grandchild inherits state at new spawn"]
    F -. "Modifying vars in child does not alter parent" .-> J["Parent keeps its own environment"]
```

This is a conceptual model. Operating systems and libraries vary in implementation details; the **key trait to remember** is specifying state **at child creation time** and never expecting child environment changes to flow backward to the parent.

## 4. What Is the Working Directory?

The **working directory** or `cwd` (*current working directory*) is the directory a process uses as its base when resolving **relative paths** in many filesystem operations.

For example:

```text
cwd = /srv/jobs/reporting
argument = data/input.csv
```

If the application opens `data/input.csv` as a relative path, the system typically looks up the equivalent of:

```text
/srv/jobs/reporting/data/input.csv
```

If `cwd = /srv`, the exact same string `data/input.csv` points to:

```text
/srv/data/input.csv
```

### `cwd` Is Not Where the Executable Resides

A process can run with:

```text
Executable: /usr/local/bin/report-tool
cwd:        /srv/jobs/reporting
```

The two paths serve **two distinct purposes**. Never assume a tool always looks for data/config "next to its binary".

## 5. A Script's Directory Is Not Identical to `cwd`

Suppose an application runs:

```text
Script path: /opt/apps/jobs/runner.py
cwd:         /srv/batch/2026-12-04
```

In Python, an open call:

```python
open("config.json", encoding="utf-8")
```

normally reads `config.json` relative to the **working directory**, not automatically relative to the directory containing `runner.py`.

If the script wants a file **bundled with the source code**:

```python
from pathlib import Path

script_dir = Path(__file__).resolve().parent
config_path = script_dir / "config.json"
```

If the script wants a file **chosen by the caller**:

```python
from pathlib import Path

config_path = Path("config.json")
```

then preserving `cwd`-based semantics can be the right design.

**Choose intentionally**: app-owned config, workspace-owned data, or data explicitly named by an argument.

## 6. Absolute and Relative Paths in `argv`

When calling a native tool:

```text
executable = /usr/bin/git
cwd        = /srv/repo
argv       = ["status", "--short"]
```

`git` can operate on the repository located at `cwd`, depending on Git's own options.

Conversely:

```text
executable = /usr/bin/git
cwd        = /tmp
argv       = ["-C", "/srv/repo", "status", "--short"]
```

the target program chooses the repository based on the `-C` option. That is **Git's own logic**, distinct from the OS-provided `cwd` of the process.

Some tools provide `--directory` or `-C` and some do not; there is no universal standard option across all native applications.

## 7. What Is a Process Environment?

The **environment** is a set of string name–value pairs provided to a process at runtime. Common variables:

| Variable | Commonly Used Information |
| --- | --- |
| `PATH` | List of locations to search for commands. |
| `HOME` | Home directory convention on Unix-like systems. |
| `USER` / `LOGNAME` | Username by convention; does not change kernel credentials. |
| `LANG`, `LC_*` | Locale/encoding used by many programs. |
| `TZ` | Timezone interpretation for supporting tools. |
| `TMPDIR`, `TEMP`, `TMP` | Temporary file location by convention. |
| `JAVA_HOME` | JDK home by convention for many tools. |
| `PYTHONPATH`, `NODE_OPTIONS` | Language/tool-specific runtime behavior. |
| `APP_MODE`, `APP_CONFIG` | Application-specific configuration. |

**The environment is not a place that safely stores every secret by default.** Variables can surface in process dumps, logs, crash reports, child processes, or diagnostic tools depending on OS and policy.

## 8. Environment Inheritance: A Snapshot, Not Shared Live Variables

Suppose the parent has:

```text
APP_MODE=staging
```

It spawns child C. Afterward, the parent changes:

```text
APP_MODE=production
```

Already-running child C **does not automatically see** the new value just because the parent changed it after spawning. Conversely, child C changing `APP_MODE` does not automatically update the parent.

### Two Cases to Separate

1. **A child created after the parent's change**: can receive the new environment if the caller uses the proper inheritance/overlay mechanism.
2. **A child already running before the change**: normally retains its own environment block.

Systems may offer IPC or other configuration APIs for two processes to exchange state; that is **not ordinary environment inheritance**.

## 9. Working Directory Inheritance of a Child Process

When the API does not request a specific `cwd`, the child usually receives a current working directory per the caller's launch rules.

However, distinguish carefully:

- A **direct process API** call normally defaults `cwd` from the parent, unless the API/OS specifies otherwise.
- A shell (`cmd`, PowerShell, or Bash) may **change directories** before launching the target.
- `Start-Process`/shell execution has its own working-directory options and platform defaults.
- IDEs, schedulers, service managers, and container runtimes may set `cwd` themselves.
- A background application may call `chdir()` after startup.

**Do not write logic relying on an unverified host's default `cwd`.** When `cwd` is part of the data contract, **specify it explicitly** at spawn time.

## 10. Does a Child's `cwd` Change the Parent's `cwd`?

No. Conceptual example:

```text
Parent cwd = /srv/jobs
    |
    +-- Child cwd = /tmp/job-123
            |
            +-- chdir("/tmp/job-123/output")
```

Directory changes inside the child do not automatically change the parent's `cwd`.

In principle, this holds for:

- Python `subprocess.run(..., cwd=...)`.
- Node.js `spawn(..., {cwd:...})`.
- Java `ProcessBuilder.directory(...)`.
- .NET `ProcessStartInfo.WorkingDirectory`.
- `cmd.exe /c cd ...` running as a child.
- A shell script executed as a separate process.

**Design exception:** if you run code **inside the current shell/process itself** (e.g. `source file.sh`, PowerShell dot-sourcing), directory-changing commands in it can change the current shell's state. That is not an independent child process.

## 11. How to Read the Child Process's `cwd`

In each environment:

| Environment | How to Observe |
| --- | --- |
| POSIX shell | `pwd` or `pwd -P` as needed. |
| Python | `os.getcwd()`. |
| Node.js | `process.cwd()`. |
| Java | `System.getProperty("user.dir")` is a common observation point; behavior when changing directory via native APIs may differ. |
| .NET | `Environment.CurrentDirectory`. |
| PowerShell | `Get-Location` shows the current PowerShell location; when working with non-filesystem providers, distinguish it from OS `cwd`. |
| Windows CMD | `cd` or `%CD%` per CMD semantics. |

The `PWD` environment variable on Unix-like systems is usually managed by the shell and can be a **logical path** or become stale when an application changes `cwd` outside the shell. When you need the actual runtime `cwd` in Python/Node or another API, use the runtime-provided function.

## 12. Valid `cwd` Also Depends on Filesystem and Permissions

Specifying:

```text
cwd = /srv/workspace
```

is not enough if the directory:

- Does not exist.
- Is not a directory.
- Lacks search/traverse permission.
- Is deleted/renamed between check and spawn.
- Belongs to a different mount/namespace than the target.
- Is inaccessible to the new process's user/token.

The process creation API can fail **right at the spawn step**, before the target program begins. Distinguish this error from an executable that ran and returned a nonzero exit code.

**Do not fall back to an arbitrary directory for `cwd`** when the target does not exist if the task requires operating inside a specific repository or workspace.

## 13. Choosing the Executable and Choosing `cwd` Are Two Separate Problems

When an application receives:

```text
executable = "git"
cwd        = "/srv/repo"
```

resolving `"git"` can be influenced by `PATH`, the runtime API, the OS, and any intermediate shell.

The form:

```text
executable = "/usr/bin/git"
cwd        = "/srv/repo"
```

reduces `PATH` dependence when selecting **the exact executable file**, though you must still ensure `/usr/bin/git` is genuinely trusted and exists within the child's filesystem/namespace.

### Runtime Nuances

Python documentation warns of differences between POSIX and Windows when combining `cwd`, `env`, and executable lookup with `shell=False`: on POSIX, `cwd`/`env` overrides can affect how the executable is found in certain cases; on Windows, executable name lookup follows different limits and rules. **Do not apply a single `PATH` rule across every API and OS.**

For strict workflows, use a **trusted absolute executable path** and verify provenance/version instead of relying on side effects of `cwd` to locate commands.

## 14. Why Should You Avoid Global `chdir()` Under Concurrent Requests?

A server handles two jobs concurrently:

```text
Job A needs cwd=/srv/project-A
Job B needs cwd=/srv/project-B
```

If the server calls `os.chdir()` or `process.chdir()` for each job, **the current directory is process-wide state**, not a per-request variable in most runtimes. Two tasks can overwrite the `cwd` the other relies on.

### Safer Approach

- Keep the parent's `cwd` stable.
- Pass a separate `cwd` in each child's spawn call.
- For file operations in the parent, use absolute paths or join explicitly against a known root directory.
- Do not rely on "change directory, run task A, change back" in asynchronous/concurrent code.
- If strong isolation is needed, run each job in a separate process/container with an appropriately permissioned workspace.

**Setting per-child `cwd` is an isolation tool**, not a recommendation to switch the whole service to a user-supplied `cwd`.

## 15. An Intermediate Shell Is Another Layer

Compare two models:

```text
Application → direct executable + args + cwd + env
```

and:

```text
Application → shell -c "command text" → executable
```

In the second model, **the shell** can parse:

- Quotes/escapes.
- Variable expansion.
- Pipelines and redirection.
- Globbing or command substitution.
- Command chaining.
- Variables/`cwd` altered by the shell before running the executable.

Thus, setting `cwd`/`env` for the shell **does not mean** the shell automatically passes every string to the executable as literal args. When untrusted dynamic data is present, prefer **direct invocation** without a shell.

## 16. An Argument Is Not a Command String

Good approach:

```text
file = "/usr/bin/git"
args = ["-C", "/srv/repo", "status", "--short"]
cwd  = "/srv/repo"
```

Error-prone approach:

```text
command = "git -C " + userPath + " status --short"
shell = true
```

When `userPath` contains spaces, quotes, or metacharacters, a shell may interpret it as different tokens or command structures.

**Both `cwd` and environment can also hold sensitive data.** Never turn `cwd` into a `cd <dynamic path> && ...` snippet instead of using the built-in `cwd` option.

## 17. Python: `subprocess.run` Is the Starting Point

In Python:

```python
import subprocess

completed = subprocess.run(
    ["/usr/bin/git", "--version"],
    shell=False,
    check=False,
    capture_output=True,
    text=True,
)

print("exit code:", completed.returncode)
print(completed.stdout)
```

This is a POSIX example assuming `/usr/bin/git` exists. On Windows, use a trusted executable path appropriate for the OS.

### Important Parameters

- `args`: list containing the executable and each argument.
- `cwd`: working directory for the child.
- `env`: environment mapping supplied to the child.
- `shell=False`: does not ask a shell to interpret a command string.
- `capture_output=True`: captures `stdout` and `stderr`.
- `text=True`: decodes output to text using the corresponding encoding.
- `check=True`: raises `CalledProcessError` when the program returns nonzero.
- `timeout`: limits wait duration per `subprocess` mechanics.

If the executable is missing or `cwd` is invalid, a **launch exception** occurs; in that case there is no `returncode` from a running process.

## 18. Python: Use `cwd=` Instead of `os.chdir()`

A per-project invocation:

```python
import subprocess
from pathlib import Path

project = Path("/srv/repo").resolve()

if not project.is_dir():
    raise RuntimeError("Project directory missing")

result = subprocess.run(
    ["/usr/bin/git", "status", "--short"],
    cwd=project,
    check=False,
    text=True,
    capture_output=True,
)

print(result.returncode)
```

The code above **does not alter the Python parent's `cwd`**. This is a valuable difference from:

```python
import os

os.chdir(project)
```

which changes the `cwd` **of the current Python process** and can affect other parts of the code.

### One Limitation

Pre-checking with `Path.resolve()` or `is_dir()` does not guarantee the directory cannot change between check and spawn. When handling untrusted paths in a multi-user service, stronger permission and isolation designs are required.

## 19. Python: `env=None` Differs from Supplying a Dict

Common default:

```python
subprocess.run(["/usr/bin/env"], env=None)
```

tells the child to **inherit the environment** per API/OS rules. The `"/usr/bin/env"` argument is illustrative on POSIX only and may print sensitive information; **do not run env dumps in public logs**.

When passing a dict to `env`:

```python
subprocess.run(
    ["/usr/bin/git", "--version"],
    env={"APP_MODE": "test"},
)
```

that normally **replaces the environment** supplied to the child, rather than "adding `APP_MODE` to the current environment". Crucial variables such as `PATH`, `HOME`, locale, or credentials can be lost.

### Intended Overlay Pattern

```python
import os

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/usr/bin/git", "--version"],
    env=child_env,
    check=False,
)
```

`child_env` is a separate dict. Modifying it does not directly mutate the parent's `os.environ`.

## 20. Python: Removing a Variable from a Child Without Modifying the Parent

Example scoped to one child:

```python
import os
import subprocess

child_env = os.environ.copy()
child_env.pop("LAB_UNUSED_TOKEN", None)
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/usr/bin/git", "--version"],
    env=child_env,
    check=False,
)

print(result.returncode)
```

**Difference between unset and empty string:** `"APP_MODE": ""` passes an empty value (platform-dependent), whereas `pop("APP_MODE", None)` removes the entry from the mapping. An application may distinguish the two cases.

You should not necessarily pass **all secret environment variables** to a child simply because you used `os.environ.copy()`. When a child runs an untrusted tool, it is better to build a **minimal allowlist** of genuinely needed variables while accounting for OS/runtime requirements.

## 21. Python: Self-Contained Lab Without External Binaries

You can use **the Python interpreter itself** as the child process to measure `cwd`/`env`, avoiding dependence on `git`, `java`, or tools absent from the machine:

```python
import os
import subprocess
import sys
import tempfile

probe = (
    "import os; "
    "print('cwd=' + os.getcwd()); "
    "print('LAB_CHILD=' + repr(os.getenv('LAB_CHILD')))"
)

with tempfile.TemporaryDirectory(prefix="child-cwd-") as lab_dir:
    child_env = os.environ.copy()
    child_env["LAB_CHILD"] = "demo"

    completed = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=lab_dir,
        env=child_env,
        text=True,
        capture_output=True,
        check=True,
    )

    print(completed.stdout, end="")
    print("parent cwd:", os.getcwd())
    print("parent LAB_CHILD:", os.getenv("LAB_CHILD"))
```

### Why Is This a Relatively Safe Lab?

- The working directory is created **in a runtime-managed temporary area**, touching no other system paths.
- The child only prints `cwd` and the test variable's value.
- `sys.executable` selects the interpreter running the script, minimizing `PATH` dependence.
- `TemporaryDirectory` cleans up the lab directory when the context exits normally; cleanup can fail if permissions or open file handles interfere.
- The parent **is not altered via `chdir()`** or overwriting `os.environ`.

**Expected:** the child's `cwd` is the temporary directory; `LAB_CHILD` in the child is `demo`; the parent retains its pre-experiment `cwd` and environment.

## 22. Python: Classifying Launch Errors vs. Program Errors

A clear handling pattern:

```python
import subprocess

try:
    completed = subprocess.run(
        ["/usr/bin/git", "--version"],
        cwd="/srv/repo",
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
except FileNotFoundError as exc:
    print("Executable or cwd path could not be found:", exc)
except PermissionError as exc:
    print("Process could not start due to access restrictions:", exc)
except subprocess.TimeoutExpired:
    print("Timed out while waiting for child process")
else:
    print("Child exit code:", completed.returncode)
```

This is a **diagnostic pattern**; paths are examples only. Distinguish:

- **Spawn failure:** no running application process existed to return an exit code.
- **Nonzero exit:** the executable launched and reported a failure/warning state per its contract.
- **Timeout:** the caller stopped waiting and the library applied its cancel/kill policy; note that grandchild processes may still run.

Do not collapse every error into code `1` without preserving diagnostic context.

## 23. Python: `shell=True` Is Not How to Set `cwd`

To run in another directory, **you do not need**:

```python
# Not recommended: dynamically building command text just to cd.
# command = "cd " + user_dir + " && tool --check"
# subprocess.run(command, shell=True)
```

Use:

```python
subprocess.run(
    ["/path/to/tool", "--check"],
    cwd=user_dir,
    shell=False,
)
```

with a verified executable/path and an authorized `user_dir`.

### Windows Batch Case

In some Windows environments, `.bat`/`.cmd` files may be routed through the command processor by the OS even when Python uses `shell=False`; therefore **do not treat `shell=False` as sufficient to disable all CMD parsing when the target is a batch file**. When possible, invoke an `.exe` executable directly or another API, and test quoting when batch files are unavoidable.

## 24. Python: Absolute Paths for Executable and Input

Safer service example:

```python
from pathlib import Path
import subprocess

tool = Path("/opt/tools/report-tool")
workspace = Path("/srv/work/report-42")
input_file = workspace / "input.json"

if not tool.is_file() or not workspace.is_dir():
    raise RuntimeError("Invalid tool or workspace")

result = subprocess.run(
    [str(tool), "--input", str(input_file)],
    cwd=workspace,
    check=False,
)
```

**Never** use a user-supplied string as an arbitrary executable path in a privileged service. Proper selection also requires:

- Checking write permissions on the directory holding the tool.
- Verifying executable provenance, version, and architecture.
- Constraining the workspace within an authorized scope.
- Not following user-controlled symlinks if doing so breaks a security boundary.
- Keeping secrets out of `argv`/logs when better protocols exist.

A correct `cwd` **is not a sandbox mechanism** on its own.

## 25. Node.js: `spawn(file, args, options)`

In Node.js, `child_process.spawn` supports per-child `cwd` and environment:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "/usr/bin/git",
  ["status", "--short"],
  {
    cwd: "/srv/repo",
    env: { ...process.env, APP_MODE: "test" },
    shell: false
  }
);

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));

child.on("error", err => {
  console.error("Could not start child:", err.message);
});

child.on("close", (code, signal) => {
  console.log("Child closed:", { code, signal });
});
```

This is a POSIX example with an assumed `git`/repository. In production, verify `cwd`, executable path, and trusted inputs.

### Key Points

- `cwd` belongs to the **child**; do not call `process.chdir()` in a server.
- `env` is the object used to create the child's environment.
- `shell: false` avoids an unnecessary shell parsing layer for direct executables.
- `error` represents an error during launch/API execution; `close` relates to process/stream closing.
- `close` may report `code` or `signal` depending on how termination occurred; not all cases yield a numeric exit code.

## 26. Node.js: Overlay the Environment Instead of Dropping `PATH`

Use:

```javascript
const childEnv = {
  ...process.env,
  APP_MODE: "test",
  APP_REGION: "ap-southeast"
};
```

If you write:

```javascript
const childEnv = { APP_MODE: "test" };
```

many inherited variables may be **omitted from the child's environment** per the API, preventing the tool from finding executables/locale/home as expected.

### Intentional Environment Minimization

Sometimes replacing the whole environment is a **security goal**—for example, running a tool that needs a clean environment. In that case, build an allowlist of **mandatory** variables, not just `PATH` on every OS. Runtimes/native programs may need system-specific variables.

Do not declare an empty environment dictionary "safe" or "portable" without checking startup requirements on the target system.

## 27. Node.js `exec`, `execFile`, `spawn` Serve Different Purposes

| API | Primary Input | Practical Choice |
| --- | --- | --- |
| `spawn(file,args,options)` | Separate executable and arguments. | Fits long-running CLIs/streamed output. |
| `execFile(file,args,options)` | Separate executable and arguments. | Fits short commands capturing output; watch buffer limits. |
| `exec(command,options)` | **One command string** run via shell. | Use only when shell grammar is truly needed and command text is controlled. |

All three accept options like `cwd` and `env` per the API, yet **`exec(command)` still requires a shell to parse command text**. Setting `cwd` does not make a command string safe like separate arguments.

### Windows `.cmd`/`.bat`

Batch files have execution constraints different from native `.exe` files; Node.js documentation distinguishes how batch files run, potentially requiring `shell` or invoking `cmd.exe` appropriately on Windows. Do not assume a `.cmd` is a direct executable like an `.exe`, especially with untrusted dynamic data.

## 28. Node.js Lab Using Node Itself as the Child

To test without external tools:

```javascript
const { spawnSync } = require("node:child_process");
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "child-cwd-"));

try {
  const script =
    "console.log(JSON.stringify({" +
    "cwd: process.cwd()," +
    "value: process.env.LAB_CHILD" +
    "}))";

  const result = spawnSync(
    process.execPath,
    ["-e", script],
    {
      cwd: dir,
      env: { ...process.env, LAB_CHILD: "from-parent" },
      encoding: "utf8"
    }
  );

  if (result.error) throw result.error;

  console.log("child:", result.stdout.trim());
  console.log("exit:", result.status);
  console.log("parent cwd:", process.cwd());
  console.log("parent variable:", process.env.LAB_CHILD);
}
finally {
  fs.rmdirSync(dir);
}
```

### Lab Limits

- Creates and cleans up **one fresh temporary directory**; does not use recursive deletion.
- Before running in unfamiliar environments, verify permissions on the temp directory and ensure no other files were placed there by someone else.
- `spawnSync` blocks the event loop until the child finishes; fine for a short lab, while production servers normally use async `spawn`.
- `process.execPath` reduces `PATH` dependence when selecting the Node executable.
- `result.error` and `result.status` must be checked separately.

## 29. Node.js: Avoid `process.chdir()` in Concurrent Servers

An anti-pattern:

```javascript
// Do not use as a per-request solution in a multi-request server:
// process.chdir(request.workspace);
// spawn("tool", ["--check"]);
```

Because `process.chdir()` changes the `cwd` of the **entire Node process**, other requests can be affected.

Better approach:

```javascript
spawn("/path/to/trusted-tool", ["--check"], {
  cwd: request.workspace,
  env: { ...process.env },
  shell: false
});
```

Naturally, `request.workspace` must still be **validated and constrained within an allowed area**. `cwd` only scopes the child's relative paths; it does not restrict its access elsewhere.

## 30. PowerShell: `&` Inherits the Current Process Environment

In PowerShell:

```powershell
$env:LAB_CHILD = 'demo'
& $exe '--check'
$rc = $LASTEXITCODE
```

If `$exe` is a valid executable, it normally receives the current PowerShell process's environment, including `LAB_CHILD`.

However:

- `&` has no universal `-WorkingDirectory` or `-Environment` parameter for arbitrary native commands.
- `$exe` is resolved via command lookup or the path you pass.
- `$env:LAB_CHILD` modifies the **PowerShell process environment**; it does not write persistent User/Machine environment settings.
- The child may spawn further children carrying the inherited environment.
- If PowerShell code runs concurrently, modifying a process-wide variable can affect another invocation.

Do not assign `$env` session-wide if you only want to configure one job running concurrently with others.

## 31. PowerShell: Restoring the Environment with `try/finally`

In a single-threaded PowerShell session with a well-defined scope:

```powershell
$before = [Environment]::GetEnvironmentVariable(
    'LAB_CHILD', 'Process'
)

try {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', 'demo', 'Process'
    )

    # Invoke only verified executables here.
    Write-Output "Temporary child setting: $env:LAB_CHILD"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', $before, 'Process'
    )
}
```

No executable is actually launched in this example.

### Limitations

- `finally` restores the variable when control exits the scope through normal exceptions/control flow.
- It **does not protect** against the process being killed abruptly.
- It does not revoke the environment already inherited by a running child/daemon.
- This is a **temporary process-wide mutation**; it is not as safe as a per-child environment map when multiple invocations run concurrently.
- On Windows, process environment variables are case-insensitive; do not write code relying on two names differing only in case.

## 32. PowerShell: `Push-Location`/`Pop-Location`

When needing to invoke a tool relative to PowerShell's `cwd` in sequential code:

```powershell
$workspace = 'C:\Work\Example'

if (-not (Test-Path -LiteralPath $workspace -PathType Container)) {
    throw 'Workspace not found'
}

Push-Location -LiteralPath $workspace
try {
    Get-Location
    # & $trustedExe '--check'
}
finally {
    Pop-Location
}
```

This structure restores PowerShell's **location state**, yet it is not a per-child `cwd` API. Under concurrent or async execution, changing process/runspace location can affect other commands depending on the environment.

**For applications spawning processes with a dedicated `cwd` API, prefer passing `cwd` directly instead of changing global location.**

## 33. PowerShell: `Start-Process -WorkingDirectory`

PowerShell can use `Start-Process` to specify a working directory for a new process:

```powershell
$workspace = 'C:\Work\Example'
$exe = 'C:\Tools\trusted.exe'

if (-not (Test-Path -LiteralPath $workspace -PathType Container)) {
    throw 'Workspace missing'
}

if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'Executable missing'
}

$process = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -WorkingDirectory $workspace `
    -Wait `
    -PassThru

$rc = $process.ExitCode
Write-Output "Exit code: $rc"
```

Paths are illustrative only; **never run with files of unknown origin**. The goal is to show **working directory chosen specifically at spawn time**.

### Notes

- `-WorkingDirectory` is the child's directory, not the executable's path.
- `-Wait -PassThru` returns the process object and `.ExitCode`.
- `Start-Process -ArgumentList` has string-handling semantics different from some `argv` array APIs; multiple string elements may be joined by spaces.
- Newer environment parameters differ by PowerShell version; do not assume every parameter exists in Windows PowerShell 5.1.
- Do not rely on `$LASTEXITCODE` to read `Start-Process` status as you would for direct native invocation.

## 34. PowerShell: Per-Child Environment Depends on Version

Newer PowerShell versions may provide an `-Environment` parameter on `Start-Process`, yet **do not assume it exists on every version**. Check first:

```powershell
$PSVersionTable.PSVersion
(Get-Command Start-Process).Parameters.ContainsKey('Environment')
```

If the parameter is supported, use it per **that version's** contract (including `PATH` handling and empty/null values). Otherwise, you can use:

- Scoped temporary process changes with restoration for sequential tasks.
- `.NET ProcessStartInfo` to configure a dedicated environment for the child.
- A job/container/service manager with appropriate environment options.

**Never save to User/Machine persistent environments** when you only want to adjust a single run.

## 35. .NET: `ProcessStartInfo` Represents Child Startup

An example for **PowerShell 7+ using modern .NET**, with a verified executable:

```powershell
$exe = (Get-Command git -CommandType Application -ErrorAction Stop).Source
$cwd = (Get-Location).ProviderPath

$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.WorkingDirectory = $cwd
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true

$psi.ArgumentList.Add('--version')
$psi.Environment['LAB_CHILD'] = 'demo'

$p = [Diagnostics.Process]::Start($psi)
try {
    $output = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()

    Write-Output $output
    Write-Output "Exit code=$($p.ExitCode)"
}
finally {
    $p.Dispose()
}
```

**Condition:** `git` must be installed and verified as trusted. This code does not work verbatim on Windows PowerShell 5.1/.NET Framework because APIs like `ArgumentList` or the modern environment dictionary are not supported in the same way.

### Important Note on `UseShellExecute`

In `.NET ProcessStartInfo`, when `UseShellExecute = $false`, `WorkingDirectory` acts as **the child's `cwd`**, not a guaranteed mechanism to look up the executable in `cwd`. When `UseShellExecute = $true`, different lookup/shell-integration behaviors apply. Do not confuse the two modes.

## 36. .NET: `ArgumentList` Differs from `Arguments`

In modern .NET:

```csharp
var start = new System.Diagnostics.ProcessStartInfo();
start.FileName = "/usr/bin/git";
start.UseShellExecute = false;
start.ArgumentList.Add("status");
start.ArgumentList.Add("--short");
```

`ArgumentList` represents **individual arguments**. Meanwhile:

```csharp
start.Arguments = "status --short";
```

is **a command-line arguments string** that must follow the target OS/runtime's parsing rules.

### Do Not Confuse the APIs

- Modern .NET `ProcessStartInfo.ArgumentList` is not PowerShell's `Start-Process -ArgumentList`.
- `Arguments` is a string and does not automatically preserve spaces/quotes when concatenated manually.
- `UseShellExecute=false` enables API-level environment and stream redirection.
- You must specify the right executable and working directory.
- If the target is `.cmd`/`.bat`, CMD parsing may still participate depending on how it is launched.

Prefer the **argument list** API when the runtime supports it, instead of serializing `argv` into a hard-to-verify string.

## 37. .NET: Avoid Deadlocks When Capturing Large `stdout`/`stderr`

A process can write substantial data to **both `stdout` and `stderr`**. If the caller reads only `stdout` to completion while the child's `stderr` pipe fills up, the child can block before exiting; the caller stays stuck waiting for `stdout` EOF.

Section 35's example redirects only `stdout` for a short command, so it is not a template for arbitrary two-stream capture.

### For Real Workloads

- Read both streams **asynchronously** or use framework capture mechanisms properly.
- Do not hold huge outputs in RAM if you can stream to a file/consumer.
- Pick the appropriate encoding.
- Set timeouts/cancellation and ensure running processes are handled.
- Capture the exit code after the process truly exits.

**Setting `cwd`/`env` properly does not replace I/O lifecycle design.**

## 38. Java: `ProcessBuilder.directory()` and `environment()`

In Java, `ProcessBuilder` lets you configure the child process:

```java
import java.io.File;
import java.util.Map;

public class ChildExample {
    public static void main(String[] args) throws Exception {
        String javaExe = new File(
            new File(System.getProperty("java.home"), "bin"),
            "java"
        ).getPath();

        ProcessBuilder pb = new ProcessBuilder(
            javaExe,
            "-version"
        );

        pb.directory(new File(System.getProperty("user.dir")));

        Map<String, String> env = pb.environment();
        env.put("LAB_CHILD", "demo");

        pb.inheritIO();

        Process child = pb.start();
        int exitCode = child.waitFor();

        System.out.println("Child exit code: " + exitCode);
    }
}
```

On Windows, the Java executable usually ends in `.exe`; the example path using `java` without an extension may not work on every system. In real applications, construct the **OS/JDK-appropriate launcher path** and verify it exists.

### Key Points

- `directory()` sets the child's `cwd`.
- `environment()` returns the map configuring the child's environment.
- If `directory` is unset, `ProcessBuilder`'s default relates to the Java process's `cwd` per API.
- `pb.inheritIO()` lets the child use the parent's I/O per Java mechanics; unsuitable for tasks needing capture.
- `waitFor()` retrieves status after the child finishes.
- `pb.command(...)` accepts a list of command/arguments; no shell is required.

## 39. Java: The Environment Map Belongs to the Builder, Not a Mutable `System.getenv()`

In Java:

```java
ProcessBuilder pb = new ProcessBuilder("mytool", "--check");
Map<String, String> env = pb.environment();

env.put("APP_MODE", "test");
env.remove("LAB_UNUSED_TOKEN");
```

The map from `pb.environment()` is used when starting a **child process** from that builder. It does not turn the **parent JVM's** `System.getenv()` into an arbitrarily mutable map.

### Consequences

- If a `ProcessBuilder` is **reused**, environment changes on the builder affect subsequent spawns from that same builder.
- If multiple threads share a builder, manage mutation/concurrency carefully.
- When isolated environments per request are needed, create a separate builder/config per request.
- As in Python/Node, never print the whole env map if it contains secrets.

## 40. Go: `os/exec.Cmd.Dir` and `Cmd.Env`

In Go:

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    cmd := exec.Command("/usr/bin/git", "--version")
    cmd.Dir = "/srv/repo"
    cmd.Env = append(os.Environ(), "LAB_CHILD=demo")

    out, err := cmd.CombinedOutput()
    fmt.Printf("output=%s\n", out)
    fmt.Printf("error=%v\n", err)
}
```

This is a POSIX example with assumed paths. `cmd.Dir` is the child's `cwd`; `cmd.Env` is the list of environment entries supplied to the child; `CombinedOutput` captures both `stdout`/`stderr`.

### Important Nuance

Looking up a short executable name in `exec.Command("git", ...)` can happen **before** or independently of setting `Cmd.Dir` and `Cmd.Env` per Go library rules. Thus, **do not assume setting `cmd.Dir`/`cmd.Env["PATH"]` afterward changes all `LookPath` resolution that already occurred**. For strict requirements, resolve the executable path explicitly.

## 41. POSIX Shell: Temporary Environment for One Command

In a POSIX shell:

```sh
APP_MODE=test /usr/bin/env
```

illustrates the syntax for setting an environment variable for a **single command invocation**. However, `/usr/bin/env` prints the entire environment, which may contain secrets; **do not run env dumps in public CI logs**.

A less leaky example:

```sh
APP_MODE=test sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Expected output is `APP_MODE=test`; the parent shell's variable does not change because this is the child invocation's environment.

### For `cwd`

Instead of `cd` in the parent, a subshell can be used:

```sh
(
    cd /tmp || exit 2
    pwd
)
```

Parentheses `(...)` create a **subshell context** per shell rules; changing `cwd` inside it does not change the parent shell's `cwd`. Yet when spawning a process from an **application**, the spawn API's `cwd` option remains clearer.

## 42. Bash `export` and `cd` Affect Only That Shell/Process

In Bash:

```bash
export APP_MODE=test
cd /srv/project
./run.sh
```

When run directly in a terminal, the first two commands mutate **the active shell's** state, and `run.sh` can inherit the variable and `cwd` when executed.

Conversely:

```bash
bash -c 'export APP_MODE=test; cd /srv/project'
```

does not cause the parent shell to pick up `APP_MODE=test` or the new `cwd` after the child Bash exits.

### Lesson for Writing Applications

Never spawn a child shell with `export`/`cd` **as a setup step for another independent child process** expecting shared state. Either run `export; cd; tool` inside **the same child shell**, or better, pass `cwd`/`env` directly to **the tool** at spawn time.

## 43. Windows CMD: `cd`, `set`, and `cmd /c`

In CMD:

```cmd
set "LAB_CHILD=demo"
cd
```

modifies/displays state of **the current CMD process**.

However:

```cmd
cmd.exe /d /c "set LAB_CHILD=demo"
```

only modifies the environment of **the child CMD**, without writing the variable into the parent CMD.

### How CMD Differs from Bash/PowerShell

- `%NAME%` is normal CMD variable expansion.
- In batch files, `!NAME!` can be used when delayed expansion is enabled.
- Syntax `&`, `|`, `>`, `<`, `^`, and quotes are subject to the CMD parser.
- Windows maintains per-drive current directories and drive-path behaviors more complex than POSIX.
- With `cmd /c`, the command string is **parsed an additional time**.

Therefore, in applications with `cwd`/`env` APIs, **do not assemble `cmd /c "cd ... & set ... & tool"`** from dynamic input when the tool can be called directly.

## 44. Windows: Process Environment Differs from User/Machine Registry

A Windows application can receive its environment upon creation from:

- Its parent process.
- User/Machine environment variables synthesized by the launcher/service/OS via specific mechanisms.
- Additional variables supplied by Task Scheduler, an IDE, runner, or service manager.

When you change `$env:PATH` in PowerShell, you modify **the process environment** of the current PowerShell session, not User/Machine `PATH` in the Registry.

When persistent User/Machine environment settings change, **already-running processes do not automatically update**. Thus, an older service or terminal keeps its prior values.

**Never use `setx PATH "%PATH%;..."` to configure a child**, due to risks of writing the wrong scope, expanding references, and truncating `PATH`. Child-scoped `env` is the right target.

## 45. Windows: Working Directory and UNC Paths

Some Windows applications accept a working directory that is a UNC path like:

```text
\\server\share\jobs
```

However, **`cmd.exe` has limitations when using UNC as the current directory** in ordinary contexts; it may report that UNC paths are not supported as `cwd` and switch to another directory.

### Consequences

- Setting `cwd` on a native `.exe` via API can behave differently from running `cmd /c` and `cd` to a UNC path.
- CMD's `pushd` has a mechanism to map a temporary drive letter under certain conditions, yet that is a **CMD-specific side effect/feature**, not a default service solution.
- Network shares also require credentials and appropriate SMB/NTFS permissions.
- When CI/services run under a different account, a share may be inaccessible even if an interactive user can open it.

Use network directories only when both the application and runtime have been verified to support them; never map drives arbitrarily on production machines as a workaround.

## 46. Environment Variable Names: Windows vs. Unix Differences

On many Unix-like systems, environment variable names are fundamentally **case-sensitive** per system rules:

```text
PATH
Path
path
```

can be three distinct names at the process environment level, even if not all are meaningful to the shell/app.

On Windows, environment variable lookup is normally **case-insensitive**. A library on Windows may treat `PATH` and `Path` as a single logical entry.

### When Writing Cross-Platform Applications

- Use conventional casing: `PATH`, `HOME`, `JAVA_HOME`.
- Never create keys differing only in case and rely on precedence.
- Check how the environment-creation API handles duplicate keys.
- Do not assume Windows variables such as `SystemRoot` or `ComSpec` exist on Linux.
- Avoid parsing the environment block as raw text when dictionary/map APIs are available.

## 47. `HOME`, `PWD`, and `USER` Do Not Change Process Permissions

Supplying a child with:

```text
HOME=/home/other-user
USER=admin
PWD=/srv/work
```

does not mean:

- The kernel changed the UID to that user.
- The process gained admin/root rights.
- Actual `cwd` equals the `PWD` string.
- The child is allowed to read every file in the specified `HOME`.

### Key Point

**Environment is configuration data, not security identity.** On Unix-like systems, permissions depend on UID/GID/capabilities; on Windows, they depend on access tokens and ACLs. Changing the environment does not alter those credentials.

If you genuinely need to run under another identity, use an authorized API/policy (service account, container user, `sudo -u`, logon token...), not `env["USER"]="root"`.

## 48. Language/Locale/Encoding Can Differ Between Parent and Child

A child can depend on:

```text
LANG
LC_ALL
LC_CTYPE
TZ
PYTHONIOENCODING
PYTHONUTF8
```

or runtime-specific variables.

Setting the right `cwd` does not fix encoding errors, and a valid environment does not guarantee output is decoded properly if the caller uses a different encoding.

Python example:

```python
completed = subprocess.run(
    ["/path/to/tool", "--version"],
    env=child_env,
    cwd=workspace,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
)
```

Appropriate only if the tool genuinely emits text in that encoding; `errors="replace"` avoids decode exceptions yet **can lose information**. When byte-for-byte accuracy is required, capture bytes and handle them per contract.

**Never blindly set `LC_ALL=C` or force UTF-8** if the target tool has specific locale/encoding requirements.

## 49. Environment Variables Can Alter How an Executable Runs

Variables such as:

```text
PATH
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
PYTHONSTARTUP
NODE_OPTIONS
JAVA_TOOL_OPTIONS
CLASSPATH
GIT_CONFIG_*
```

can deeply affect the executable, libraries, plugins, or configuration of a child process, depending on runtime and OS.

### Security Consequences

A privileged child or one handling critical data can be compromised if it inherits an untrusted environment. Specifically:

- `PATH` injected with a fake executable.
- Library/plugin search paths pointing to untrusted code.
- Runtime options causing the program to run with unintended instrumentation or flags.
- Modified `HOME` making the program read another user's config.
- Proxy/certificate variables affecting network connections.

**Do not blindly "wipe all variables" without understanding the OS**, yet use an appropriate allowlist/normalization when creating a restricted environment for a trusted command.

## 50. Secrets in the Environment: Convenient Yet Requires Control

The environment is often used to pass API keys or tokens to a child. While suitable on some platforms, it is not risk-free:

- Children or grandchildren can inherit the secret if not scrubbed.
- Debug `print(os.environ)` can leak secrets.
- Crash dumps/process inspection can expose variables depending on system and permissions.
- Some tools print the environment in trace/verbose logs.
- CI runners may mask some secrets, yet **do not automatically hide every representation**.
- An untrusted child can intentionally read secrets supplied to it.

### Risk Reduction

- Supply only the secrets **that specific child** needs.
- Never pass secrets on `argv` when a safer protocol exists; command lines can be exposed via process listings.
- Use the platform's secret injection/credential store mechanism when available.
- Never log the full environment.
- Never let an untrusted child receive the full inherited `env`.
- Revoke or rotate credentials if exposure is suspected.

## 51. Specifying `PATH` for the Child and Avoiding Executable Hijacking

An application running:

```python
subprocess.run(["tool", "--check"], env=child_env)
```

may rely on OS/runtime command lookup. If the child's `PATH` or lookup environment contains an untrusted directory, it could run a different file with the same name.

### Stricter Design

1. Choose an executable from a trusted source with an **absolute path**.
2. Verify the directory holding the executable is not writable by an attacker per your threat model.
3. Use a `cwd` inside a workspace with clear access controls.
4. Never let users pick arbitrary executable paths in privileged jobs.
5. Supply a minimal `PATH` appropriate for the runtime/tool, avoiding empty entries or the current directory on POSIX.
6. Verify version/hash/signature when policy requires it.
7. Never build `PATH` from unvalidated data.

**Having an absolute executable path does not sandbox what files that executable is allowed to open.** Use separate identities/ACLs/containers or policies when running untrusted code.

## 52. `cwd` Is Not a Sandbox

Suppose the child is given:

```text
cwd = /srv/jobs/job-1
```

That only changes how **relative paths** are resolved. The child can still attempt to open:

```text
/etc/passwd
C:\Windows\System32\...
../job-2/secret.txt
```

if the paths exist and security permissions allow it.

### Do Not Confuse These Concepts

- **`cwd`:** relative path resolution state.
- **Filesystem permissions:** access rights per identity.
- **Sandbox/container:** separate mechanisms restricting access and resources.
- **Path validation:** checking user-supplied paths.
- **Chroot/mount namespaces:** altering or limiting the filesystem view on some systems, with their own security conditions.

Putting `cwd` in an isolated directory helps organize outputs, yet does not guarantee the child cannot access files outside that directory.

## 53. Validating Workspace Paths and Symlinks

When an application receives a workspace from a user:

```text
requested cwd = /srv/jobs/user-input
```

you must check:

- Is the path inside the permitted root?
- Is there a symlink pointing outside?
- Does the directory exist with appropriate owner/permissions?
- Does the process have traverse permission?
- Can another job swap the path between check and use?
- Is the workspace shared with other users?

### A Common Mistake

Checking only by substring:

```text
path starts with "/srv/jobs"
```

can admit `/srv/jobs-evil` or paths with `..`/symlinks depending on parsing. Use path normalization APIs, **verify path containment component-by-component**, and enforce appropriate symlink/TOCTOU policies.

Never pass an untrusted workspace to recursive delete or permission-changing commands without strict containment.

## 54. Process `cwd` and Where Output Files Are Created

A tool receiving:

```text
cwd        = /srv/repo
--output   = results/output.json
```

may write the file at:

```text
/srv/repo/results/output.json
```

if it uses standard relative path resolution. Yet a tool might also resolve relative paths against its config location, input file, or project root depending on its contract.

### Before Calling a Real Tool

- Read the tool's help/docs for `--output`.
- Determine whether parent directories must already exist or if the tool creates them.
- Ensure write permission and that the mount is not read-only.
- Check overwrite behavior.
- For critical outputs, pass absolute paths in arguments if the API accepts them.
- Verify the exit code and the existence/contents of the output after execution.

Do not assume every CLI uses `cwd` for every relative argument; **the target application may define its own rules**.

## 55. Child Processes Can Spawn Grandchildren: Multi-Step Propagation

Suppose:

```text
Parent:
  APP_MODE=test
  cwd=/srv/job-1
       |
       v
Wrapper child:
  receives APP_MODE=test, cwd=/srv/job-1
       |
       v
Compiler grandchild:
  receives environment/cwd decided by wrapper
```

The wrapper can:

- Change `APP_MODE` before spawning the grandchild.
- Change `cwd`.
- Use its own toolchain configuration.
- Invoke an intermediate shell.
- Strip or add secret env vars.
- Spawn a daemon that outlives the wrapper.

Therefore, setting `cwd`/`env` on the **wrapper** does not prove the final executable receives the same state. If a failure happens in a Java compiler launched by Gradle/Maven, inspect **inside the final process or toolchain logs** when possible.

## 56. Already-Running Daemons and Services Do Not Automatically Pick Up New Config

A service manager starts a process at 08:00. You change `JAVA_HOME` in a terminal at 09:00. The service can continue using the environment it received when created.

Similarly, Gradle daemons, language servers, IDE processes, worker pools, and background services have long lifecycles.

### Appropriate Workflow

1. Identify which process actually executes the task.
2. Inspect the launch environment/`cwd` configuration of that process.
3. Determine whether child daemons/workers exist.
4. Before changing production, prepare a policy-compliant restart/rollout plan.
5. After changes, verify the **new process** and its actual versions/paths.
6. Never restart a production service merely to test an unverified hypothesis.

**An `echo $JAVA_HOME` in a new terminal does not prove a daemon is using that value.**

## 57. CI, Schedulers, and Containers Have Their Own `cwd`/`env`

Different invocation environments:

| Environment | What Easily Differs from a Terminal |
| --- | --- |
| CI runner | Workspace path, non-interactive shell, step-local environment, tool caches. |
| Windows Task Scheduler | Default working directory, account/token, `PATH`, and profile. |
| `systemd` | `WorkingDirectory`, `Environment`, `EnvironmentFile` per unit/configuration. |
| Docker/container | Image `WORKDIR`, `ENV`, runtime overrides, mounts, and user. |
| IDE | Project root, run configuration, SDK, shell launch environment. |
| Cron | Minimal environment, `PATH`/`HOME` different from a login shell. |
| SSH remote command | Shell startup rules, remote `cwd`, and permitted forwarded variables. |

### Principles

- Declare `cwd` **where the job is created**, instead of expecting the script to guess.
- Declare required variables **at the job/child scope**.
- Do not rely on personal profiles being sourced automatically.
- Choose executable paths and versions by contract.
- Check permissions/identity of the account actually running the job.
- Never alter global configuration to fix a single isolated workflow.

## 58. `systemd` and Docker: Conceptual Configuration Examples

A `systemd` service unit might use:

```ini
[Service]
User=reportuser
WorkingDirectory=/srv/reports
Environment=APP_MODE=production
ExecStart=/usr/local/bin/report-tool --check
```

This is a **configuration example**, not content to install on your machine. Values must match the service user, path permissions, and `systemd` policies. `Environment=` is not an appropriate place to store plaintext secrets carelessly.

A Dockerfile might use:

```dockerfile
WORKDIR /app
ENV APP_MODE=production
CMD ["./report-tool", "--check"]
```

### Distinguishing the Layers

- `WORKDIR` defines the default `cwd` for build/runtime steps per container image rules, and can be overridden at runtime.
- `ENV` sets variables for processes in the image/runtime per Docker rules, also overridable.
- `CMD` in **exec form** passes executable/arguments without automatically invoking a shell like shell form does.
- `USER`, mounts, filesystem permissions, and `ENTRYPOINT` still determine whether the process can run.

Do not run builds/deploys merely to study illustrative snippets.

## 59. Checking Exit Status and Process Startup Are Two Separate Tasks

An invocation can fail before the child even runs:

```text
Failed to start:
  cwd not found
  executable not found
  permission denied
  invalid environment entry
```

Or the child runs and returns:

```text
exit code = 2
stderr = "invalid configuration"
```

### Proper Recording

- **Python**: exception from `subprocess.run` or `CompletedProcess.returncode`.
- **Node.js**: `error` event on start failure and `close` code/signal when the process ends.
- **PowerShell direct native**: `$LASTEXITCODE` immediately after invocation; some start errors are reported via PowerShell's error mechanism.
- **`Start-Process`**: process object `.ExitCode` with `-Wait -PassThru`.
- **.NET**: exception on `Process.Start`, `.ExitCode` after `WaitForExit`.
- **Java**: exception from `ProcessBuilder.start()` or `waitFor()` exit status.
- **Go**: error from `Run`/`Output`/`CombinedOutput`, `ExitError` if the process ran and exited nonzero.

**Do not collapse every error into one exit code**; classify start failures, timeouts, signals, nonzero statuses, and output parse errors separately.

## 60. Comprehensive Lab: Observing Parent and Child in Python

Run as a standalone Python script without external tools:

```python
import os
import subprocess
import sys
import tempfile

probe = """
import os
print("CHILD_CWD=" + os.getcwd())
print("CHILD_MODE=" + str(os.getenv("LAB_MODE")))
"""

before_cwd = os.getcwd()
before_mode = os.getenv("LAB_MODE")

with tempfile.TemporaryDirectory(prefix="cwd-env-") as workdir:
    env = os.environ.copy()
    env["LAB_MODE"] = "child-only"

    completed = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=workdir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )

    print(completed.stdout, end="")

print("PARENT_CWD_UNCHANGED=", os.getcwd() == before_cwd)
print("PARENT_MODE_UNCHANGED=", os.getenv("LAB_MODE") == before_mode)
```

### Expected Results

- Child prints `cwd` as the temporary directory.
- Child prints `LAB_MODE=child-only`.
- Parent retains the exact `cwd` and `LAB_MODE` from before.
- The temporary directory is cleaned up when the block exits under normal runtime operation.
- No persistent environment or system files are altered.

If the system restricts temp file creation or spawning Python processes, the lab may fail with a permission message; that is an environmental condition, not a reason to use `sudo`.

## 61. POSIX Shell Lab: Child Changes `cwd` Without Changing Parent

Reads only a system directory that typically exists:

```sh
printf 'Parent before: '
pwd

(
    cd /tmp || exit 2
    printf 'Child/subshell: '
    pwd
)

printf 'Parent after: '
pwd
```

Parentheses create a **subshell context**, leaving the parent shell's `cwd` unchanged.

### When a Genuine New Process Is Needed

```sh
sh -c '
    cd /tmp || exit 2
    pwd
'
```

launches a child shell. Likewise, a child can receive a temporary environment:

```sh
LAB_MODE=test sh -c 'printf "Child mode=%s\n" "$LAB_MODE"'
```

These commands only print info; if `/tmp` does not exist or is inaccessible in a restricted container, pick another permitted directory.

## 62. PowerShell Lab: Observing Process Scope Without Persistent Writes

In PowerShell:

```powershell
$before = [Environment]::GetEnvironmentVariable(
    'LAB_CHILD', 'Process'
)

try {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', 'temporary', 'Process'
    )

    [pscustomobject]@{
        CurrentLocation = (Get-Location).Path
        LabValue        = $env:LAB_CHILD
        ProcessPathSet  = [bool]$env:Path
    }
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', $before, 'Process'
    )
}
```

This is a **process-local** lab that does not alter User/Machine Registry settings. The goal is understanding scope, not supplying secrets to any process.

If you want to test a child in Windows PowerShell, you can use `cmd.exe /d /c` with a **static, harmless** command and inspect the output, but never use `cmd /c` concatenating dynamic user data as a way to pass `cwd`/`env`.

## 63. Quick Diagnostic Table

| Symptom | Common Hypothesis | How to Verify |
| --- | --- | --- |
| Works in terminal, CI says file not found. | CI's `cwd` is different. | Print `cwd` **inside the child**, use absolute paths or `cwd` option. |
| `env` only has `APP_MODE`, missing `PATH`. | Passed a dict replacing the environment. | Compare `env=None` with `copy()+overlay`. |
| Child changes variable yet parent doesn't see it. | Environment does not propagate backward. | Measure parent before/after; use IPC if needed. |
| Child uses wrong JDK. | Different `PATH`/`JAVA_HOME`/toolchain/daemon. | Measure executable and Java version in the real process. |
| Node server intermittently opens wrong file. | `process.chdir()` races across requests. | Use per-child `cwd` and absolute paths. |
| Python raises `FileNotFoundError`. | Missing `cwd` or executable. | Check each path and exception details. |
| Child runs and returns code 2. | Application error, not spawn failure. | Read `stderr` and CLI exit-code contract. |
| Path with spaces gets split. | Concatenated command string/shell parse. | Use argument list; avoid `shell=True`. |
| `.exe` works, `.cmd` fails. | Batch/CMD parses an extra time. | Test separately or call binary directly. |
| Using `sudo`/changing `USER` still fails. | Identity and environment are separate. | Check UID/token, path permissions, policy. |
| Service doesn't see new `env`. | Process started before the change. | Check launch config and lifecycle/daemon. |
| UNC path fails in CMD. | CMD limitation with UNC `cwd`. | Use native API or supported path. |
| Added to `PATH`, yet runs untrusted file. | `PATH` hijacking. | Use trusted absolute executable path. |
| Logs accidentally leak token. | Dumped entire `env` or `argv`. | Redact and log only needed metadata. |
| Tool writes output to wrong folder. | Relative output path resolves via another `cwd`/config. | Check contract and child `cwd`. |
| `cwd` set yet child still reads outside workspace. | `cwd` does not sandbox the filesystem. | Use permissions/sandboxing and path validation. |

## 64. Self-Check Exercises

### Exercise 1 — `cwd` and Executable

**Question:** Must an executable at `/usr/bin/git` run with `cwd` `/usr/bin`?

**Answer:** No. Executable path and `cwd` are two separate values.

### Exercise 2 — Relative Input

**Question:** A child has `cwd` `/srv/job` and receives `data/a.csv`. How is the path usually resolved?

**Answer:** Usually equivalent to `/srv/job/data/a.csv`, if the tool resolves relative filesystem paths against `cwd`.

### Exercise 3 — Inheritance

**Question:** The parent updates `APP_MODE` after spawning a child. Does the already-running child automatically see the new value?

**Answer:** Not via ordinary environment inheritance.

### Exercise 4 — Reverse Update

**Question:** A child runs `set`/`export` on a variable; does the parent automatically receive it?

**Answer:** No; you need IPC/output/config or direct modification in the parent to transfer results.

### Exercise 5 — Python `cwd`

**Question:** Use `os.chdir()` or `subprocess.run(cwd=...)` when a server handles concurrent requests?

**Answer:** Prefer `cwd=` per child to avoid changing the process-wide `cwd`.

### Exercise 6 — Python Environment

**Question:** Does `env={"APP_MODE":"test"}` automatically keep the current `PATH`/`HOME`?

**Answer:** Do not assume so. `env` replaces the mapping given to the child; to overlay, copy `os.environ` and modify it.

### Exercise 7 — Unset vs. Empty

**Question:** In an environment mapping, how does deleting a key differ from setting an empty value?

**Answer:** Deleting the key **omits the variable**; setting `""` provides an empty value (per OS/API semantics), which an application may distinguish.

### Exercise 8 — Node.js

**Question:** Which API allows setting `cwd` and `env` for a child without calling `process.chdir()`?

**Answer:** For example, `spawn(file, args, {cwd, env, shell:false})`.

### Exercise 9 — Node `exec`

**Question:** Why is `exec(command)` riskier than `spawn(file, args)` with dynamic data?

**Answer:** `exec` runs a command string through a shell, adding a parsing layer and injection risk.

### Exercise 10 — PowerShell

**Question:** Does `& $exe` have a universal `-WorkingDirectory` parameter for native commands?

**Answer:** No. You can use `Start-Process -WorkingDirectory` or the corresponding process API.

### Exercise 11 — PowerShell Status

**Question:** After a direct native process invocation, what should you capture?

**Answer:** `$LASTEXITCODE` immediately after the command.

### Exercise 12 — `Start-Process`

**Question:** How do you get the exit code from `Start-Process`?

**Answer:** Usually pass `-Wait -PassThru`, then read `.ExitCode`.

### Exercise 13 — .NET

**Question:** Does `ProcessStartInfo.WorkingDirectory` mean the same thing as the executable file?

**Answer:** No. With `UseShellExecute=false`, it serves as the child's `cwd`, not a guarantee that the executable is searched there.

### Exercise 14 — Argument List

**Question:** How does .NET `ProcessStartInfo.ArgumentList` differ from the `Arguments` string?

**Answer:** `ArgumentList` represents separate arguments in modern .NET; `Arguments` is a single string that must satisfy the corresponding parser.

### Exercise 15 — Java

**Question:** Which Java APIs set a child's `cwd` and `env`?

**Answer:** `ProcessBuilder.directory()` and `ProcessBuilder.environment()`.

### Exercise 16 — Go

**Question:** After setting `Cmd.Dir`, is a short executable name guaranteed to be resolved in that directory?

**Answer:** No. Review `os/exec`'s `LookPath` behavior and prefer an explicit executable path when it matters.

### Exercise 17 — `shell=False`

**Question:** On Windows, does `shell=False` guarantee `.bat` files skip the CMD parser?

**Answer:** No. Batch files can be processed through a shell by Windows/Python in some cases; test explicitly or invoke a binary directly.

### Exercise 18 — Working Directory Security

**Question:** Does setting `cwd` to `/srv/job` prevent the child from reading files outside it?

**Answer:** No. `cwd` is not a sandbox; permissions and policies govern access.

### Exercise 19 — UID

**Question:** Does setting environment `USER=root` give the process root privileges?

**Answer:** No. Environment variables do not alter kernel credentials or access tokens.

### Exercise 20 — CI

**Question:** Why does a script work in a terminal yet fail with wrong paths in CI?

**Answer:** The runner has a different `cwd`/env/shell/account. Set `cwd`/`env` explicitly at the job or process spawn.

### Exercise 21 — Child and Grandchild

**Question:** A child modifies `APP_MODE` before spawning a grandchild; can the grandchild receive the new value?

**Answer:** Yes, if the child uses proper inheritance/override when spawning the grandchild; the original parent remains unchanged.

### Exercise 22 — Secrets

**Question:** Should you log a child's entire environment for debugging?

**Answer:** No. It may contain secrets or internal info; log sanitized metadata that is actually needed.

### Exercise 23 — Spawn Failure

**Question:** If `cwd` does not exist and the API raises an exception before creating the child, is there a target-application `exit code`?

**Answer:** No. Distinguish spawn failures from a process that launched and returned nonzero.

### Exercise 24 — Process-Wide Mutation

**Question:** Why is using `os.chdir()` or mutating global `PATH` risky in a concurrent service?

**Answer:** Parent `cwd`/environment are process-wide state; concurrent requests can interfere with one another. Use per-child options instead.

## 65. Checklist When Invoking a Program from an Application

- [ ] Identified the actual executable path, not just an ambiguous short name?
- [ ] Checked whether the executable is a native binary, batch file, or shell script wrapper?
- [ ] Have an absolute path / trusted source for the executable?
- [ ] Passed arguments as **separate values**?
- [ ] Avoided concatenating user data into `shell -c`/`cmd /c`?
- [ ] Explicitly defined the **child's required `cwd`**?
- [ ] Verified `cwd` is a valid directory accessible under the child's identity?
- [ ] Avoided confusing `cwd` with the directory containing the binary/script?
- [ ] Verified relative input/output paths resolve per the tool's contract?
- [ ] Avoided process-wide `chdir()` in concurrent servers?
- [ ] Decided whether the child **inherits env**, overlays it, or replaces it?
- [ ] Kept required system variables when replacing env?
- [ ] Stripped secrets the child does not need?
- [ ] Checked `PATH`, plugin/runtime options, and injection-sensitive variables?
- [ ] Accounted for case-insensitive environment names on Windows?
- [ ] Avoided modifying persistent User/Machine environments for a single child run?
- [ ] Distinguished environment values from UID/token/security permissions?
- [ ] Checked version and supported `Start-Process` options when using PowerShell?
- [ ] Set `UseShellExecute` properly for environment/redirection in .NET?
- [ ] Distinguished `shell=False`, `cwd`, `env`, and batch caveats in Python?
- [ ] Distinguished `spawn`/`execFile` from `exec` in Node.js?
- [ ] Configured separate builders/commands per job in Java/Go?
- [ ] Distinguished **spawn** failures from program exit codes?
- [ ] Bounded timeouts and defined cancellation?
- [ ] Handled `stdout`/`stderr` without deadlocks or memory exhaustion?
- [ ] Checked the child's encoding and locale?
- [ ] Identified any grandchildren, daemons, or worker pools?
- [ ] Avoided assuming post-spawn environment edits propagate to running processes?
- [ ] Measured `cwd`/`env` **inside the executing process** in CI/containers/services?
- [ ] Constrained workspace paths, symlinks, and permissions appropriately?
- [ ] Avoided using `cwd` as a sandbox solution?
- [ ] Avoided printing secrets or sensitive paths to logs unnecessarily?
- [ ] Built a lab/test proving actual `cwd`/`env` and exit status?

## 66. References

Detailed API and behavior specifics can vary by runtime/OS version. When implementing, consult documentation for the **exact version** running:

1. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): `cwd`, `env`, `shell`, `check`, `timeout`, and launch exceptions.
2. [Python documentation — `os`](https://docs.python.org/3/library/os.html): `environ`, `getcwd`, environment, and process state.
3. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `exec`, `cwd`, `env`, `error`/`close`.
4. [Node.js documentation — `process`](https://nodejs.org/api/process.html): `cwd`, `chdir`, `env`, and process-wide state.
5. [.NET — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): `WorkingDirectory`, `Environment`, `UseShellExecute`, arguments, and I/O.
6. [Microsoft Learn — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): working directory, argument list, and process status.
7. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): Process/User/Machine scopes.
8. [Java SE — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): command, directory, environment, I/O.
9. [Go package documentation — `os/exec`](https://pkg.go.dev/os/exec): `Cmd.Dir`, `Cmd.Env`, `LookPath`, process execution.
10. [POSIX — `exec`](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html): `exec` and environment concepts.
11. [Linux man-pages — `execve(2)`](https://man7.org/linux/man-pages/man2/execve.2.html): `argv`, `envp`, and `exec`.
12. [Microsoft Learn — `CreateProcess`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): process creation, current directory, environment block.
13. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/d`, and CMD parser mechanics.
14. [Docker documentation — `WORKDIR`](https://docs.docker.com/reference/dockerfile/#workdir): working directory in images.
15. [systemd documentation — `systemd.exec`](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `WorkingDirectory`, `Environment`, and identity.

**Limitations:** Certain example details are simplified to focus on `cwd`/`env`; executable lookup, command-line parsing, environment serialization, process privileges, and batch wrapper behaviors vary across Windows, Linux, macOS, Python/.NET/Java/Node/Go versions, and shell configurations. Do not test on a single system and conclude all platforms behave identically.

## 67. Summary

**A child process's `cwd` and environment must be treated as two explicit inputs to the launch operation**, alongside executable, arguments, I/O, and lifecycle. `cwd` governs how many relative paths are resolved; the environment supplies variables such as `PATH`, `HOME`, `LANG`, `JAVA_HOME`, and app-specific configuration. Both kinds of state are normally inherited or overridden **at process creation time**; a child modifying its own `cwd`/`env` does not alter its parent.

When invoking from an application, prefer **spawn APIs with per-child `cwd`/`env`**: Python `subprocess.run`, Node.js `spawn`, .NET `ProcessStartInfo`, Java `ProcessBuilder`, or Go `os/exec`. In PowerShell, `Start-Process -WorkingDirectory` helps when controlling `cwd`; modifying `$env` in-session should only be done in controlled scope with restoration, especially when no per-child API is available. In concurrent applications, avoid mutating process-wide `cwd` or `PATH` just to run one job.

Finally, **never turn data into a shell command string** to replace existing `cwd`/`env` parameters. Distinguish real executables from shell wrappers, check paths and access permissions, supply only necessary variables/secrets, measure `cwd` and `env` inside **the actual executing process**, and handle spawn failures, nonzero exits, timeouts, and I/O separately. Organizing invocations this way keeps tools reliable from terminals to IDEs, CI, services, and containers without editing system-wide environments.
