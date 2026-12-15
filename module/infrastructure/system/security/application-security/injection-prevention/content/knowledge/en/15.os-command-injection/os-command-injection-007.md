# Fixed Working Directory — Controlling the Execution Context of OS Commands

> **Chapter:** OS command injection  
> **Lesson:** Fixed working directory  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you can:

1. Explain a process's **current working directory (CWD)**, how it affects relative paths, and why untrusted data sources must not be allowed to pick the CWD.
2. Distinguish three frequently confused items: **working directory**, **executable path**, and **file/argument paths** processed by the child program.
3. Use APIs that set CWD specifically for a **child process** in Python `subprocess`, Java `ProcessBuilder`, Node.js `spawn`, and Go `os/exec`.
4. Combine an application-chosen CWD with **absolute executable paths**, **separate argv**, avoiding shells when unnecessary, allowlisting, minimal execution environment, and filesystem permissions.
5. Analyze remaining risks: **path traversal, symlinks, option injection, executable hijacking, CWD-relative configuration reads**, and launching further child programs.
6. Design tests confirming client CWD changes cannot alter the execution directory, access unauthorized files, or affect the server's global CWD.

## 1. What Is a Working Directory?

A **working directory** or **current working directory (CWD)** is the directory a process uses as the reference point for many relative-path operations.

For example, when a process has CWD:

```text
/srv/app/reports
```

and opens the file:

```text
monthly.csv
```

the program typically resolves the file corresponding to:

```text
/srv/app/reports/monthly.csv
```

If a program is launched from a different CWD, the same string `monthly.csv` can point to **a different file**. Besides reading/writing files, some tools also use the CWD to look up **configuration files, templates, plugins, helper scripts, or relative resources**.

This makes CWD part of the **execution context**. It is not an authorization mechanism, yet it can deeply affect which data the child program reads, modifies, or creates.

### Web Application Scenario

An API lets users download reports, then invokes a conversion program:

```text
HTTP request
    |
    v
Backend spawns conversion process
    |
    +-- Executable: /usr/local/bin/report-tool
    +-- Working directory: /srv/app/reports
    +-- Input argument: monthly.csv
    +-- Output: monthly.pdf
```

If the backend arbitrarily uses a client-supplied `cwd`, the process can run inside a directory containing **a same-named file belonging to an unauthorized report**, or load an unintended configuration file.

**The goal of a "fixed working directory"** is to ensure the CWD path is server-managed, pre-determined, or allocated under a trusted policy; **never take a raw path supplied by a request, queue, file, or AI**.

## 2. Distinguish CWD, Executable Path, and argv

When spawning a child process, three elements serve distinct roles:

| Component | Example | Role | Common Security Mistake |
| --- | --- | --- | --- |
| Executable | `/usr/bin/sha256sum` | Program being executed | Selecting executable from input; invoking program via uncontrolled `PATH` |
| CWD | `/srv/app/reports` | Root for process's relative paths | Letting clients pick directory; relying on server's CWD |
| Argv | `["--", "monthly.csv"]` | Arguments sent to the program | Concatenating into shell command; option injection; path traversal |
| Environment | `PATH`, `HOME`, `LANG` | Affects program and library behavior | Inheriting malicious env vars, loading configs/plugins |
| OS identity | UID/GID or OS token | Determines actual access permissions | Running under a high-privilege account |
| Filesystem | Permissions, mounts, symlinks | Dictates which files can be read/written | Directory replaceable, files outside permitted area |

A program with a **fixed CWD** can still suffer OS command injection if the backend uses `shell=True` and concatenates untrusted data into a command string. Conversely, separate argv can prevent shell injection yet **does not stop** the program from opening `../../private.txt` if file paths come from the client and the process has read permissions.

During review, verify **each field** of the child-process configuration and its corresponding permission policy, not merely a single `cwd` flag.

## 3. Data Sources That Must Not Decide CWD

The following sources must be treated as **untrusted** for selecting the working directory unless they go through an explicit control policy:

- HTTP query/body, uploaded filenames, headers, cookies.
- Webhooks, queue messages, user-saved report configurations.
- Command-line parameters passed in from another service.
- Data from CSV, JSON, XML, or databases populated by users.
- Search tool results, external documents, and AI-model-proposed content.
- Environment variables modifiable by low-trust deployment environments.
- Directory paths created by other jobs whose ownership and lifecycle are uncontrolled.

Common anti-pattern:

```python
# UNSAFE: client chooses where the process runs.
workdir = request.json["workdir"]
subprocess.run(
    ["/usr/local/bin/report-tool", "monthly.csv"],
    cwd=workdir,
    check=True,
)
```

If `workdir` is a different absolute path, or a relative path with `..` segments, the program can access resources outside the intended directory. Outcomes also depend on filesystem permissions, tool behavior, and how Python/OS resolve paths.

**You cannot conclude from a payload alone that an attacker has read a file:** verify whether the resource exists, process permissions, program impact, and all server-side checks. However, **delegating CWD selection to clients is a design flaw** when the API is only meant to select a report.

## 4. Safe Model: Application-Determined CWD

```mermaid
flowchart TD
    A[Request: reportKey = monthly] --> B[Schema validation]
    B --> C[Map reportKey to approved filename]
    C --> D[Application selects fixed CWD]
    D --> E[Spawn absolute executable + argv list]
    E --> F[Child process with least privilege]
    F --> G[Read/write only permitted resources]
    H[Request: cwd = arbitrary path] --> I[Reject: not part of contract]
    J[Other untrusted input] --> K[Validated argv / file ID]
    K --> E
```

Priority rules:

1. **Do not invoke external programs if an equivalent library API exists.**
2. If a child process is required, use an **approved absolute executable**.
3. Use a **list-based argv**, never building a shell command via string concatenation.
4. Provide an **absolute CWD from trusted configuration**, never taking a raw path from requests.
5. Select files/operations using **business keys and allowlists**, never raw paths.
6. Restrict filesystem permissions, environment variables, timeouts, output caps, network, and resources.
7. Test on **the exact target OS and program**, as path/argument resolution can differ.

### Does "Fixed" Necessarily Mean a Single Directory?

No. A system can create a **per-job directory** or choose from a few approved directories. The security condition is that directory selection must be **decided and controlled by the server**, never letting clients supply an arbitrary `cwd`.

Example:

```text
/srv/app/work/jobs/
    8d2f.../
    1e4a.../
```

Directory names are server-generated, properly permissioned, and tied to the respective job/tenant. This remains a controlled working-directory policy, even though the exact CWD value differs per job.

## 5. Anti-Pattern: Changing Global CWD with os.chdir

Python allows changing the working directory of **the current process**:

```python
import os

# DO NOT DO THIS in a multi-request web server.
def run_report(request):
    os.chdir(request["workdir"])
    # Subsequent operations use a client-controlled CWD.
    ...
```

`os.chdir` changes the CWD of **the entire Python process**, not just one task or thread. In a server handling concurrent requests, one request can change the CWD right before another request opens a file or launches a child process.

Consequences:

- An endpoint reads templates/configs from an unexpected directory.
- Two jobs interfere with each other via shared CWD state.
- Output files are written to the wrong place, causing loss or overwrites.
- Standalone unit tests pass, yet concurrent load triggers hard-to-reproduce bugs.
- A library expecting a stable relative path depends on a mutated CWD.

**Better approach:** pass the `cwd` parameter **specifically for the child process**, without altering the web server's CWD. For file operations within the application, use absolute paths or `Path` objects constructed from a trusted root.

### Comparison

```python
# Avoid mutating the request-serving process state:
os.chdir(some_directory)
subprocess.run([...])

# Better:
subprocess.run(
    ["/usr/bin/sha256sum", "--", "monthly.csv"],
    cwd="/srv/app/reports",
    shell=False,
    check=True,
)
```

In the second example, `cwd` is passed when creating the child process; the parent process does not need to change its own CWD.

## 6. Python: Full Example with Fixed cwd and Allowlist

Suppose an API is permitted to compute SHA-256 for two sample reports. The server determines the root, files, and tool.

```python
from pathlib import Path
import subprocess

REPORT_ROOT = Path("/srv/app/reports")
SHA256SUM = Path("/usr/bin/sha256sum")

REPORT_FILES = {
    "monthly": "monthly.csv",
    "weekly": "weekly.csv",
}

def checksum_report(report_key: str, principal) -> str:
    if not isinstance(report_key, str):
        raise ValueError("reportKey must be a string")
    if report_key not in REPORT_FILES:
        raise ValueError("Invalid report type")

    # Authorization must be enforced per user and report type.
    if not principal.may_read_report(report_key):
        raise PermissionError("Not authorized to view report")

    # Trusted configuration: REPORT_ROOT and SHA256SUM never come from clients.
    root = REPORT_ROOT.resolve(strict=True)
    if not root.is_dir():
        raise RuntimeError("Report directory does not exist")

    if not SHA256SUM.is_file():
        raise RuntimeError("Executable unavailable")

    filename = REPORT_FILES[report_key]

    completed = subprocess.run(
        [str(SHA256SUM), "--", filename],
        cwd=str(root),
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=5,
        check=True,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )

    # Just because the tool succeeded does not mean output
    # can be published verbatim: parse per contract.
    digest = completed.stdout.split(maxsplit=1)[0]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise RuntimeError("Invalid checksum result")
    return digest
```

**Protection layers present:**

- `report_key` can only select two defined values.
- `REPORT_ROOT` is a fixed root path in trusted code/config; no `cwd` parameter comes from the client.
- `SHA256SUM` is an absolute, deployment-controlled executable path.
- `["--", filename]` are separate arguments, not a shell string. `--` is supported by `sha256sum` to end options.
- `filename` is chosen by the server from an allowlist; users cannot send `../../private` as a path.
- Report permissions are checked **before invoking the process**.
- Time, stdin, environment, and output are controlled.

**Limitations to state clearly:** This example relies on the `sha256sum` tool of a compatible Linux environment; actual paths must be configured per deployment. The code does not guarantee the root/files cannot be replaced by a process with directory write permissions. You must manage **owner, mode, symlinks, mounts, and file lifecycle**. Generating and returning a report checksum can also leak information about existence/contents if authorization is flawed.

### Usually Better: Spawn No Child Process

When only file hashing is needed, Python already provides `hashlib`:

```python
from hashlib import sha256

def checksum_file_approved(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
```

In a real application, `path` must be resolved from an authorized resource, never taking a raw path from the client. The advantage is **no command interpreter or external executable**; yet filesystem, symlink, and file-read permission controls are still needed.

## 7. A Fixed CWD Does Not Replace Safe argv

If an application sets CWD properly yet still invokes a shell with concatenated input:

```python
# UNSAFE: fixing cwd does not sanitize a command string.
user_pattern = request.args.get("pattern", "")
subprocess.run(
    "grep " + user_pattern + " app.log",
    cwd="/srv/app/logs",
    shell=True,
)
```

The shell will interpret **the combined command** using its own grammar. CWD only affects certain relative paths in the command; it does not turn input into safe data.

If `grep` must be used, pass argv:

```python
import subprocess

def search_fixed_log(needle: str) -> list[str]:
    if not isinstance(needle, str) or not (1 <= len(needle) <= 100):
        raise ValueError("Invalid search string")

    result = subprocess.run(
        ["/usr/bin/grep", "-F", "--", needle, "app.log"],
        cwd="/srv/app/logs",
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )

    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise RuntimeError("Unable to search log")

    return result.stdout.splitlines()
```

In the example:

- `-F` requests literal string search, not regex pattern matching.
- `--` prevents subsequent arguments from being interpreted as options if supported by the tool.
- `needle` is an argv element and cannot become a shell pipeline on its own.
- `cwd` remains server-decided.

**Do not treat `--` as a universal mechanism.** Each program has its own rules: some do not support `--`, some accept another language inside an argument, and some still process input characters as directives or paths. Read the tool's documentation and constrain features accordingly.

## 8. Option Injection: Risks Still Exist Without a Shell

**OS command injection** is often discussed at the shell parser level, yet another type is **argument/option injection**: user-supplied input causes the **child program** to interpret an argv element as an option or its own control language.

Example:

```python
# Even with shell=False, the program may treat a filename starting with "-"
# as an option instead of a filename.
subprocess.run(
    ["/usr/bin/some-tool", user_filename],
    cwd="/srv/app/uploads",
    shell=False,
)
```

Even if `user_filename` does not break out into a shell command, program behavior can still be altered. Defense rules:

1. Prefer **file IDs/business keys** mapped to server-generated names.
2. If supported by the tool, use **`--`** before data arguments prone to option interpretation.
3. Consider passing **absolute paths** to approved files to reduce ambiguity, yet never rely on `/` or `\` as a universal "option escape."
4. Validate operation types and allowed flags; never accept arbitrary option lists.
5. Specifically test names starting with `-`, spaces, and control characters per contract.

**A fixed CWD does not protect the option parser.** The next boundary to control is **the argument language of the target tool itself**.

## 9. Executable Path: Avoid Depending on PATH and Current Directory

A command like:

```python
subprocess.run(["report-tool", "monthly.csv"], cwd=REPORT_ROOT)
```

depends on how the runtime/OS **locates the executable**. Across different environments, the program can be resolved via `PATH`, Windows-specific rules, or a shell. If the child accidentally executes a different same-named binary/script, setting the right CWD is **not enough** to protect.

Prefer:

```python
subprocess.run(
    ["/usr/local/bin/report-tool", "monthly.csv"],
    cwd="/srv/app/reports",
    shell=False,
    env={"PATH": "/usr/bin:/bin", "LANG": "C"},
)
```

The executable path must be deployed and managed by a trusted component. Simply checking `Path.is_file()` does not prove the executable is immutable if its parent directory allows lower-privilege users to replace files.

### Differences Between POSIX and Windows

With Python's `subprocess`, executable lookup differs by platform. On POSIX, `cwd` and `env["PATH"]` can affect executable lookup when using relative names. On Windows with `shell=False`, executable lookup under `CreateProcess` follows its own rules; **do not assume `cwd` replaces the current directory used to search for binaries**, and altering `PATH` in `env` does not necessarily take effect as expected during executable lookup.

**General recommendation:** use **absolute executable paths** on all platforms, control executables and dependent libraries, and never rely on CWD as a safe binary-selection mechanism.

### CWD Can Affect Config Files and Plugins

Some programs actively read:

```text
./config.yaml
./settings.json
./templates/
./plugins/
```

When CWD changes, those files can change. Therefore, inspect not only **the executable path**, but also the program's **config/plugin loading rules**. If the CWD directory lets users write `config.yaml` or create plugins, the process can act unexpectedly even while running the right executable.

**A server-selected CWD should be in a directory with explicit access management**; if untrusted uploads must be processed, consider separating the data directory from directories holding executables/configs/plugins.

## 10. Path Traversal: Fixed cwd Is Not a Filesystem Sandbox

Suppose CWD is `/srv/app/reports`. A file argument such as:

```text
../private/secret.txt
```

is interpreted relative to CWD and can escape this directory if the program has permission. An absolute path such as:

```text
/etc/example.conf
```

typically does not need CWD to determine its location.

Therefore:

- **CWD does not isolate the filesystem** and does not block `..`.
- **Chroot/containers/namespaces** must also not be equated with business authorization checks.
- If a file is identified via client input, prefer mapping **resource ID → server-managed file**.
- Never let clients submit absolute paths, traversals, or arbitrary paths when the feature only needs a report name.
- The account running the process should only have read/write permissions for the required files.

### Illustrating Mapping to Constants

```python
from pathlib import Path

REPORT_ROOT = Path("/srv/app/reports")
FILE_BY_KEY = {
    "daily": "daily.csv",
    "monthly": "monthly.csv",
}

def approved_report_path(report_key: str) -> Path:
    if not isinstance(report_key, str):
        raise ValueError("Invalid reportKey")
    filename = FILE_BY_KEY.get(report_key)
    if filename is None:
        raise ValueError("reportKey not permitted")

    # Never take raw paths from requests.
    return REPORT_ROOT / filename
```

There is no need to try "sanitizing" every form of `../`, slash/backslash, URL-encoding, or Unicode in user-entered paths: the contract expects **a selection key**, so accept only known keys.

## 11. Symlinks and Path Checks: Do Not Resolve Once and Trust Forever

Even with an allowlist, examine directory write permissions and how the filesystem handles **symbolic links (symlinks)**.

Suppose a fixed file `monthly.csv` inside the root is a symlink pointing elsewhere. The child tool may read the target file, depending on OS and permissions.

Example containment check when **accepting a relative filename is genuinely necessary**:

```python
from pathlib import Path

def resolve_within_root(root: Path, relative_name: str) -> Path:
    if not isinstance(relative_name, str) or not relative_name:
        raise ValueError("Invalid filename")

    root_real = root.resolve(strict=True)
    candidate_real = (root_real / relative_name).resolve(strict=True)

    try:
        candidate_real.relative_to(root_real)
    except ValueError:
        raise ValueError("File lies outside permitted directory") from None

    if not candidate_real.is_file():
        raise ValueError("Invalid file")
    return candidate_real
```

This function illustrates **checking the resolved target location**; it is not absolute protection if an actor can **swap a symlink or rename a file between check time and when the process opens the file** (TOCTOU — time-of-check/time-of-use).

To reduce risk:

1. Prevent low-privilege users from modifying directories containing executables/configs and sensitive files.
2. Create job directories with separated access permissions; do not share write permissions across tenants.
3. Prefer **server-generated filenames and allowlists** over free-form paths.
4. For strong symlink-traversal resistance, consider opening files via **directory handles / descriptor-relative APIs** or equivalent platform mechanisms with flags restricting symlink following; support varies by OS and library.
5. Consider **passing a file descriptor/stream** to the tool when the API genuinely supports it, instead of passing only a replaceable path.
6. Test race conditions and filesystem permissions in a production-like environment.

**A single `Path.resolve()` call does not guarantee a file cannot change later.** Ultimate security rests on access-control design, file APIs, and runtime boundaries, not a string comparison.

## 12. CWD and Windows Path Structures

On Windows, paths and shells have specific rules:

- Drive paths such as `C:\app\reports`.
- UNC paths and network shares, depending on privileges/tokens.
- Relative paths, drive-prefixed paths, and **drive-relative** cases must be handled cautiously.
- `cmd.exe` and PowerShell have quoting/expansion grammars distinct from POSIX shells.
- Many Windows programs receive the entire command line and parse it into argv themselves; handling is not strictly uniform across all executables.

Python example on Windows:

```python
import subprocess

result = subprocess.run(
    [
        r"C:\Program Files\TrustedTool\tool.exe",
        "--input",
        "monthly.csv",
    ],
    cwd=r"C:\AppData\Reports",
    shell=False,
    timeout=5,
    capture_output=True,
    check=True,
)
```

In this example, `C:\AppData\Reports` and the tool path are **application-configured** values, not free client input. The option `--input` is illustrative and must match the syntax of the real program.

Do not use POSIX's `shlex.quote` as a general measure to escape strings passed to `cmd.exe` or PowerShell. **The preferred approach remains avoiding shells**, using absolute executables and platform process-creation APIs, then testing specifically how the target program parses arguments.

### CWD on a Network Share

A CWD located on a network share can depend on credentials, connectivity, access permissions, and mount policies. Do not use a user-supplied network path as CWD. If working on a share is mandatory, control the server/share, identity, timeouts, write permissions, and potential tampering by third parties.

## 13. Java: ProcessBuilder.directory Instead of Global Directory Mutation

Java `ProcessBuilder` allows setting CWD for a child process via `directory(File)`.

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ReportProcess {
    private static final File WORKDIR = new File("/srv/app/reports");

    public static void verifyReport(String reportKey) throws Exception {
        Map<String, String> files = Map.of(
            "daily", "daily.csv",
            "monthly", "monthly.csv"
        );
        String filename = files.get(reportKey);
        if (filename == null) {
            throw new IllegalArgumentException("Report not permitted");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of("/usr/bin/sha256sum", "--", filename)
        );

        // Affects only the child process.
        builder.directory(WORKDIR);

        // Configure environment per policy.
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("PATH", "/usr/bin:/bin");
        env.put("LANG", "C");

        // Example when output is not needed in the application.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = builder.start();
        boolean finished = child.waitFor(5, TimeUnit.SECONDS);

        if (!finished) {
            child.destroyForcibly();
            child.waitFor();
            throw new IOException("Process timed out");
        }
        if (child.exitValue() != 0) {
            throw new IOException("Unable to process report");
        }
    }
}
```

This is illustrative code for Java runtimes supporting `ProcessBuilder.Redirect.DISCARD` and environments having `sha256sum`. A real application must verify permissions before calling `verifyReport`, produce safe error logs, and handle request cancellation/concurrency.

**Points to note:**

- `directory(WORKDIR)` sets the working directory for the **child**; do not call `System.setProperty("user.dir", ...)` to alter global context. The `user.dir` property is not a security API for changing the actual working directory of processes.
- `ProcessBuilder` takes an argv list; do not build a shell command and call `sh -c` with input.
- The program may fail to start if CWD does not exist or the process identity lacks directory traversal/access rights.
- Discarding output with `Redirect.DISCARD` is only appropriate when results aren't needed; if output is needed, read streams with limits and avoid deadlocks.

## 14. Node.js: spawn with cwd and shell: false

In Node.js, use `child_process.spawn` when an external program is genuinely needed:

```javascript
import { spawn } from "node:child_process";

const REPORT_FILES = Object.freeze({
  daily: "daily.csv",
  monthly: "monthly.csv",
});

function runReportTool(reportKey) {
  if (
    typeof reportKey !== "string" ||
    !Object.prototype.hasOwnProperty.call(REPORT_FILES, reportKey)
  ) {
    throw new Error("Report not permitted");
  }

  const filename = REPORT_FILES[reportKey];

  const child = spawn(
    "/usr/bin/sha256sum",
    ["--", filename],
    {
      cwd: "/srv/app/reports",
      shell: false,
      env: { PATH: "/usr/bin:/bin", LANG: "C" },
      stdio: ["ignore", "pipe", "pipe"],
      timeout: 5000,
    }
  );

  return child;
}
```

In a real application, handle `error`, `close`, timeout/kill, read stdout/stderr with **size limits**, and verify exit code before using results. Never return raw tool output or stderr to clients if they could contain file paths, data, or sensitive content.

Node.js lets `spawn` accept `cwd`; if omitted, the child process normally inherits the Node process's working directory. Do not rely on the server **accidentally** starting from the right directory. Explicit configuration keeps behavior consistent across terminals, service managers, and containers.

### Never Accept Raw Options from Requests

```javascript
// DO NOT DO THIS: letting clients control all spawn options.
const child = spawn("/usr/bin/some-tool", args, req.body.options);
```

If the request determines `cwd`, `env`, `shell`, or `stdio`, the client can bypass the safety contract. Build options on the server from fixed values or a controlled set of choices.

## 15. Go: exec.Cmd.Dir and Context Timeout

In Go, `os/exec` allows setting the process working directory via `Cmd.Dir`.

```go
package reports

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func ChecksumReport(key string) ([]byte, error) {
    names := map[string]string{
        "daily":   "daily.csv",
        "monthly": "monthly.csv",
    }
    filename, ok := names[key]
    if !ok {
        return nil, errors.New("invalid report key")
    }

    ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        filename,
    )
    cmd.Dir = "/srv/app/reports"
    cmd.Env = []string{"PATH=/usr/bin:/bin", "LANG=C"}

    output, err := cmd.Output()
    if err != nil {
        return nil, errors.New("unable to process report")
    }
    return output, nil
}
```

`exec.CommandContext` does not use a shell to parse command strings like `sh -c`. Parameters are passed separately via argv. Yet the target program can still parse options or paths with its own semantics, so allowlisting and `--` (if supported) remain necessary.

**Output warning:** `cmd.Output()` buffers stdout in memory, suitable for tools emitting small output like this example; for tools with potentially large output, stream with **byte limits**. Context cancellation handles the main process, yet some tools can spawn child processes; inspect process trees, timeouts, cleanup, and platform isolation.

## 16. Execution Environment and CWD: Context-Dependent Configuration Files

A process can read resources from multiple sources:

```text
CWD                           /srv/app/reports
Executable                    /usr/local/bin/tool
Environment HOME              /home/service
Environment PATH              /usr/bin:/bin
Tool-specific config          /etc/app/tool.conf
Input file                    /srv/app/reports/monthly.csv
Temporary directory           /srv/app/work/tmp
```

**Do not assume fixing CWD fixes every path.** A tool can look for configs in `HOME`, helper executables in `PATH`, load libraries via runtime mechanisms, or use temporary directories from the environment.

Variables to audit per platform and tool include:

- `PATH`: locates helper executables.
- `HOME`, `USERPROFILE`: identifies user configuration.
- `TMPDIR`, `TEMP`, `TMP`: chooses where temporary files are created.
- `PYTHONPATH`, `NODE_PATH`, and runtime config vars: affect module search paths.
- OS-specific library/dynamic-loader variables, if used by the program.
- Tool-specific variables, such as config paths, plugin paths, or credential providers.

Do not blindly delete every environment variable: some programs need `SYSTEMROOT` or platform variables to run. Design a **minimal yet valid environment**, determined from trusted deployment, and test on the target OS. **Never let request bodies determine environment** unless the API has an explicit administrative purpose.

### CWD and Helper Executable Lookup

Even when the backend invokes an absolute executable, that tool may invoke another tool using a **relative name**. If the tool uses `PATH` or loads plugins from CWD, anyone able to write to those locations can influence behavior.

Evaluate **the entire child-process chain**, not just the first command. Whenever possible, use tools that do not load dynamic plugins/configs from uploaded data or run inside an isolated environment.

## 17. Filesystem Permissions and Isolated Per-Job Workspaces

An upload/conversion application often needs a temporary directory. A safer design is:

- Use a **trusted root** such as `/srv/app/work/jobs` managed by the service.
- Create subdirectories using **server-generated IDs** instead of deriving paths from user filenames.
- Set proper file and directory permissions; job A's directory must not be modifiable by job B or tenant B.
- Never place config/plugin/executable files inside user-writable upload directories.
- Enforce quotas on disk space, file count, process count, and time.
- Clean up according to job lifecycle, avoiding accidental reuse of directories containing stale data.
- When processing untrusted content, use sandboxes/containers/OS identities matching risk level.

### Server-Created Per-Job CWD

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

TRUSTED_JOB_ROOT = Path("/srv/app/work/jobs")

def run_isolated_job(approved_input: bytes) -> None:
    if not isinstance(approved_input, bytes) or len(approved_input) > 1_000_000:
        raise ValueError("Input too large or wrong type")

    # Parent directory must be created and properly permissioned by deployment.
    with TemporaryDirectory(prefix="job-", dir=TRUSTED_JOB_ROOT) as job_dir:
        path = Path(job_dir) / "input.txt"
        path.write_bytes(approved_input)

        subprocess.run(
            ["/usr/bin/sha256sum", "--", "input.txt"],
            cwd=job_dir,
            shell=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            check=True,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        )
```

`TemporaryDirectory` generates directory names using the library's mechanism, not concatenated client strings. However, the parent directory must have **trusted permissions**; the child process must finish before the directory is cleaned up, and files created inside must follow security/retention policies.

**A per-job directory is not an OS sandbox.** The child process can still read files outside that directory if its OS identity and environment allow it. For dangerous data or tools parsing complex formats, add process isolation, filesystem mount restrictions, and least privilege.

## 18. Working Directory in Containers, systemd, cron, and CI

Deployment environments usually have a default working directory:

| Deployment Environment | How CWD Is Typically Set | Risk If App Implicitly Trusts CWD |
| --- | --- | --- |
| Container | `WORKDIR` in image or runtime config | Different images/runtimes may use different directories |
| systemd | `WorkingDirectory=` in unit | Service behaves differently than in developer tests |
| cron | CWD may differ from expectations depending on system/invocation | Relative paths resolve to wrong files |
| Kubernetes job | Configured image entrypoint/workingDir | Job has different volumes/mounts than service |
| IDE/terminal | Shell's working directory or launch config | Local tests pass while production fails |
| CI runner | Configured checkout directory/workspace | Working-dir-dependent tests create false confidence |

Even when deployment sets a reasonable CWD, **child processes with security requirements should set `cwd` explicitly** or use absolute paths, avoiding implicit reliance on the environment.

### CWD Does Not Replace a Security Boundary

Container `WORKDIR` or `ProcessBuilder.directory` **is not chroot**, nor does it restrict reading files in other directories. Distinguish:

- **CWD:** reference point for relative paths.
- **Filesystem isolation/mounts:** which locations are visible.
- **UID/GID, ACL, SELinux/AppArmor, or OS permissions:** which actions are permitted.
- **Application:** which user/tenant may operate on which resources.

Fixing CWD makes the context **predictable**, while true access protection must be enforced via other controls.

## 19. CWD Can Affect Output, Logs, and Temp Files

Not only input paths are affected. A program may write:

```text
./output.pdf
./result.json
./debug.log
./.cache/
```

If CWD is unstable, files can be created in a user-controlled directory, overwritten by other processes, or leak info through logs/artifacts.

Design should separate:

1. **Input directory:** holds approved input data.
2. **Output directory:** where results are written, with controlled permissions and filenames.
3. **Executable/config directory:** modifiable only by trusted deployment/admins.
4. **Temporary directory:** isolated per job or tenant, with explicit quotas and cleanup.
5. **Log/telemetry:** stores no secrets, raw commands, or out-of-policy sensitive paths.

If a tool only supports relative output paths, use a **server-selected CWD** and ensure that directory is an appropriately permissioned output area. If a tool supports explicit output paths, usually supply paths built from trusted configuration rather than relying implicitly on CWD.

### Never Trust Raw stdout/stderr

A syntactically safe command can still emit sensitive data in stderr or log files. Avoid returning raw error messages, stack traces, or sensitive internal absolute paths to clients. Record **event codes + request IDs** and safe metadata; keep detailed content in access-restricted operational channels only if truly needed.

## 20. Testing a Fixed Working Directory

Testing focuses on **observable invariants**, not merely checking whether code passes a `cwd` parameter.

### Invariants to Maintain

- The child process runs in the **server-selected directory**, regardless of the web server's CWD or values clients attempt to send.
- The **parent process's CWD is not modified** by a child invocation.
- The executed command remains the **approved executable**, unaltered by `PATH` or files inside the directory.
- Inputs pass via **separate argv**, not through a shell parser.
- Out-of-allowlist file IDs are rejected **before invoking the process**.
- Path traversal or symlinks cannot expose unauthorized resources.
- Tenant A's jobs cannot read/write tenant B's files.
- Process timeouts, large output, and error exit codes are handled per contract.

### Test Matrix

| Input/Scenario | Check | Expected Outcome |
| --- | --- | --- |
| `reportKey=monthly` | Valid file selection | Fixed CWD; processes only `monthly.csv` |
| `cwd=/tmp/other` in request | Out-of-contract field | Rejected or ignored by strict schema; CWD unchanged |
| `reportKey=../../private` | Not in allowlist | Rejected; process not invoked |
| `reportKey=monthly;...` | Invalid key string | Rejected; no shell interpretation |
| Filename starting with `-` | Option parser | Passed as data if business logic supports it |
| Non-existent `cwd` | Deployment error | Never falls back to an arbitrary CWD |
| Unprivileged `cwd` | OS error | Fail closed; response leaks no internal path |
| Directory with colliding filename | Same name in another directory | Child still selects only server-approved source |
| Symlink inside root | File pointing outside | Cannot read unauthorized files; explicit symlink policy |
| Client supplies absolute path | Out-of-contract filename | Not used as file argument |
| Parent CWD changed in test | Verify child `cwd` | Child still runs in explicit CWD |
| Concurrent job invocations | Race across requests | Global CWD unchanged; outputs do not mix |
| Modified `PATH` | Executable lookup | Executes only the approved binary path |
| Modified `HOME`/config | Config discovery | Does not load configs/plugins from untrusted sources |
| Tool emits stderr | Error boundary | Never returns sensitive paths/configs |
| Long-running process | Timeout/cleanup | Bounded; does not hang requests indefinitely |
| Massive-output process | Output capture | Enforces byte cap or appropriate streaming |
| Interrupted per-job directory | Cleanup | Leaves no uncontrolled data/permissions |

## 21. pytest Example: Verifying cwd Applies Only to the Child

The following test uses the **absolute Python interpreter** as a fixed helper to observe CWD. The `-c` code string is a **constant in the test**, not user-supplied data.

```python
import os
from pathlib import Path
import subprocess
import sys

def test_child_uses_explicit_cwd_without_changing_parent(tmp_path):
    parent_cwd_before = Path.cwd()
    approved_cwd = tmp_path / "approved"
    approved_cwd.mkdir()

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os; print(os.getcwd())",
        ],
        cwd=str(approved_cwd),
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )

    assert Path(result.stdout.strip()).resolve() == approved_cwd.resolve()
    assert Path.cwd() == parent_cwd_before
```

The test avoids `os.chdir`, preventing global context mutation. To further verify behavior across different CWDs, run tests from runners launched in varying working directories and confirm the child always uses the explicit `cwd`.

### Testing Input as a Single argv Element

```python
import subprocess
import sys

def test_user_value_is_not_parsed_as_shell_code(tmp_path):
    # Illustrative value used to test literal argv.
    candidate = "name; echo other-command"

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; print(sys.argv[1])",
            candidate,
        ],
        cwd=str(tmp_path),
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )

    assert result.stdout.strip() == candidate
```

This test proves data in **a single argv element** does not become a shell command in the illustrative setup. It **does not prove every target program is safe**, as a tool can still interpret arguments as options, scripts, regexes, or internal commands.

### Testing Missing CWD

```python
import pytest
import subprocess
import sys

def test_missing_cwd_fails_instead_of_using_parent(tmp_path):
    missing = tmp_path / "does-not-exist"

    with pytest.raises(OSError):
        subprocess.run(
            [sys.executable, "-c", "print('ok')"],
            cwd=str(missing),
            shell=False,
            check=True,
            timeout=5,
        )
```

In production, the handler should map OS errors to a generic message and correlation ID rather than falling back to the current directory when policy mandates a fixed CWD.

## 22. Integration-Level Filesystem and Access Testing

Unit tests on `tmp_path` are useful but do not represent the full deployed system. A realistic integration test should include:

```text
/srv/test-app/
    reports/
        allowed.csv
    private/
        denied.csv
    other-tenant/
        denied.csv
```

Use a **production-like OS account** and dummy data to verify:

1. Jobs can only select `allowed.csv` via approved keys.
2. Attempts to select `../private/denied.csv` or absolute paths are rejected at the API.
3. Symlinks pointing to unauthorized resources are not opened outside policy.
4. Concurrent jobs do not mutate global CWD or mix output files.
5. The service account cannot read `private/denied.csv` even if the child program is misdirected.
6. Output files are created in server-managed directories, unmodifiable by guests/other tenants.
7. The program does not look up configs/scripts/plugins from upload directories.
8. Error responses and telemetry do not leak file contents, sensitive absolute paths, or environment secrets.

**Authorized** tests must use sandboxed or staging fixtures, never accessing real user files or out-of-scope environments.

### Testing Symlinks and Race Conditions

When the threat model includes users with write access in the workdir, test swapping symlinks/files during job launch and execution, observing whether out-of-scope files can be read. If a race condition exists, fixing it takes more than calling `resolve()` once; fix **ownership, directory permissions, file APIs, and how handles are passed** to the program.

OS-sensitive scenarios (symlinks, mounts, Windows junctions/reparse points) must be tested on the actual deployment platform.

## 23. Boundaries with Other Injection Classes

A fixed working directory sits within **OS command injection** prevention, yet an application has many points consuming untrusted data:

| Sink | Risk | Appropriate Defense |
| --- | --- | --- |
| Shell or process | Command/argument injection, CWD tampering | No shell when unneeded, argv, fixed cwd, absolute binary |
| SQL | Concatenating data into queries | Parameterized queries, identifier allowlists |
| NoSQL | Raw objects becoming operators/filters | Typed schemas, server-owned queries |
| LDAP | Raw filters or DNs | Context-appropriate filter binding / DN builders |
| XPath/XQuery | Raw text becoming expressions | Variable binding, fixed query source |
| Template | External text becoming template source | Fixed templates, passing variables |
| HTML | Text becoming markup/scripts | Context-appropriate output encoding, `textContent` |
| Prompt injection | External content controlling tools | Source layering, tool-level authorization checks |

If an AI tool is permitted to "run report export tasks," the tool must not accept:

```json
{
  "command": "any-command",
  "cwd": "any-directory"
}
```

A better contract:

```json
{
  "reportKey": "monthly",
  "format": "pdf"
}
```

The server validates `reportKey` and `format` against an allowlist, verifies the principal, and independently selects the executable, CWD, and argv. **Prompt instructions or reference documents must never self-elevate permissions** by supplying different directory strings or commands.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Fixing CWD eliminates command injection." | Shell injection and option injection still happen if input is interpreted as commands/options. |
| "`cwd` is a sandbox so `../` cannot be read." | CWD is only a relative-path base; OS permissions and isolation govern access. |
| "`shell=False` means any filename is safe." | Target programs still have option parsers, raw paths, and custom languages. |
| "Calling `os.chdir` before running a job is fine." | In multi-request servers, it mutates process-wide state, causing races. |
| "Just make sure the executable path has no spaces." | What matters is a **trusted** absolute-path binary that cannot be replaced. |
| "`PATH` doesn't matter since CWD is set." | PATH and CWD serve different roles; helper processes can also use PATH. |
| "One `Path.resolve()` blocks all symlink attacks." | Races exist between check and use; filesystem permissions and open APIs still decide. |
| "Per-job directories mean tenants are isolated." | Per-job CWD organizes data; it does not restrict OS permissions automatically. |
| "Setting a timeout guarantees no DoS." | Output, CPU, memory, process trees, and concurrency still need controls. |
| "User only picks a directory, not a command, so it's harmless." | Tools may read configs/plugins from CWD and change behavior. |
| "Relative paths from clients stay within the root." | `..`, absolute paths, symlinks, and mounts can change file locations. |
| "Python/Java/Node/Go share one executable-lookup rule." | Platforms and runtimes differ; use absolute binary paths and test realistically. |
| "Data from the database is trustworthy enough for CWD." | Previously stored values can still be user-controlled (second-order). |
| "No visible error means not exploitable." | Processes can read/write wrong files even when responses succeed or show generic errors. |

## 25. Synthesis Scenario: Multi-Tenant File Conversion Service

A SaaS application provides a feature converting customer files into export formats:

1. **API:** client sends `documentId` and `outputFormat`, never raw commands/CWD/paths.
2. **Authorization:** backend validates ID format, format choice, and principal's permission on the document.
3. **Work directory:** server creates a job directory using a new ID under a permission-managed root, never using user filenames as directories.
4. **Input:** source file is retrieved from storage via metadata/authorization and copied or streamed into a server-selected filename.
5. **Executable:** chosen from approved converters using an absolute executable path.
6. **Argv:** constructs fixed argument and option list; text fields are data, bypassing shells; option injection checked per tool docs.
7. **Runtime:** restricts OS identity, mounts, network, environment, timeouts, memory, and output size; if the converter parses untrusted complex formats, increase isolation.
8. **Output:** retrieves result files only from the controlled job directory, verifying file type and limits before release.
9. **Cleanup:** deletes job directory per lifecycle, handles timeouts/cancellations; never leaves tenant A's files inside workspace serving tenant B.
10. **Observability:** logs request/job ID, event code, duration, and safe outcome; never exposes raw stderr, sensitive absolute paths, or document contents to clients.

```mermaid
flowchart LR
    A[Client: documentId + format] --> B[AuthN/AuthZ + schema]
    B --> C[Lookup metadata, pick authorized input]
    C --> D[Server creates job workdir]
    D --> E[Fixed executable + argv]
    E --> F[Child cwd = jobdir]
    F --> G[OS isolation + quotas]
    G --> H[Validate output]
    H --> I[Return result / cleanup]
```

**Core point:** clients may request **a business outcome**, never specify an **arbitrary execution context**. Everything capable of influencing which files and programs a process opens must be server-managed or mapped from permitted choices.

## 26. Checklist for Reviewing Child-Process Creation Code

- [ ] Can the external process be replaced with a safe internal library?
- [ ] Is the child's CWD set **explicitly**, as an absolute path, from config or a server-managed job directory?
- [ ] Does any path take `cwd` from requests, queues, saved jobs, or AI-generated content without controls?
- [ ] Is `os.chdir`/global CWD mutation used anywhere in a multi-request server?
- [ ] Does the executable have an **absolute path**, trusted owner/permissions, and immunity from upload-directory tampering?
- [ ] Are shells avoided when unnecessary and argv passed as individual elements?
- [ ] Are `--`/option parsers, regex/script inputs, and target-tool semantics controlled?
- [ ] Are resources/file IDs allowlisted; never trusting raw paths, `..`, absolute paths, or symlinks?
- [ ] Do workdir/config/output directories have proper permissions; could other users/tenants modify contents before or during the job?
- [ ] Are `PATH`, `HOME`, temp directories, and tool-specific config/plugin paths controlled?
- [ ] Does the child run under a least-privilege OS identity with appropriate mounts/network/quotas?
- [ ] Are timeouts, stdout/stderr limits, exit-code handling, and cancellation cleanup implemented?
- [ ] For per-job CWD, are directories server-generated, permissioned, and deleted per lifecycle?
- [ ] Are there tests for changing parent CWD, concurrent jobs, missing directories, symlinks, and traversals?
- [ ] Are there tests on production-compatible OS/runtimes, especially for Windows or network shares?
- [ ] Do errors/logs/APM avoid leaking paths, secrets, command details, and out-of-policy file contents?
- [ ] Is data used downstream in SQL, LDAP, XPath, HTML, or AI tools protected per target sink?

## 27. Takeaways

**Fixed working directory** is the principle of never letting untrusted data arbitrarily determine **a child process's working directory**. Choose CWD from trusted configuration or generate per-job directories per server policy; pass CWD through the process-creation API instead of mutating the web server's global working directory.

However, **CWD is not a sandbox**. To prevent OS command injection effectively, combine **library APIs over processes when possible**, **absolute executables**, **shell-free argv**, **file/option allowlists**, **minimal environment and OS privileges**, **resource limits**, **symlink/path traversal management**, and **realistic behavioral testing**.

Invariant to preserve: **clients only select permitted business operations; the server decides the program, execution location, resources, and process privileges**. When the same data moves to another interpreter, defenses must continue to apply according to that interpreter's context.
