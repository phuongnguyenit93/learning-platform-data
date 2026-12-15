# Avoid Calling a Shell When Unnecessary: Preventing OS Command Injection by Design

## 1. Why Should You Avoid Calling a Shell?

**OS command injection** occurs when untrusted data is interpreted as **operating system command syntax** rather than merely as data. In web applications, data sources can include filenames, search parameters, webhook payloads, imported files, database records, third-party API responses, or outputs from an AI system.

A common mistake is invoking a shell to perform a task that already has a **library API** or can invoke an external program without a shell. For example, an API receives a filename and runs:

~~~python
import subprocess

# UNSAFE: client-supplied filename is concatenated into a shell command.
subprocess.run("sha256sum " + user_filename, shell=True, check=True)
~~~

The shell does not know that `user_filename` is only meant to be a "filename." Upon receiving a command string, it processes it according to its own grammar, including quotes, control characters, stream redirection, environment variables, command substitution, and many other features. Consequently, untrusted input can cause actions outside the application's intent.

The preferred solution for computing SHA-256 is not finding a "perfect shell escaping method," but **not invoking a shell and not spawning a process**:

~~~python
from hashlib import sha256

def sha256_file(server_selected_path):
    digest = sha256()
    with open(server_selected_path, "rb") as source:
        while chunk := source.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()
~~~

The path in this example must be determined by the server after permission checks. The `hashlib` API eliminates shell parser risk for this task, but **does not automatically solve path traversal, symbolic links, file read permissions, and resource exhaustion**.

The lesson **"Avoid Calling a Shell When Unnecessary"**, in the **OS command injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, focuses on reducing the injection surface when executing system tasks. The overall goal of the module is to prevent untrusted data from being interpreted as commands/queries/executable syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; each sink requires tailored measures. Here, choosing a **Safe API without a shell** is the top priority.

After this lesson, you can:

- Distinguish shell commands, direct process invocation, and library APIs.
- Replace shells with appropriate APIs for file, hashing, search, and data processing operations.
- Invoke external programs with a **fixed executable + separate argv**, without building a command string.
- Recognize **argument/option injection** even when `shell=False`.
- Control executable, `PATH`, environment, current working directory, file paths, and process privileges.
- Design tests ensuring external data cannot alter command type, arguments, or affected resources.

## 2. Three Ways to Perform the Same Task

| Implementation Approach | Example | Primary Interpreter | Risks to Address |
| --- | --- | --- | --- |
| **In-app API** | `hashlib`, `pathlib`, `shutil`, file-processing APIs | Library/format parser | Path traversal, permissions, parser bugs, resources |
| **Direct process** | `subprocess.run([binary, arg1, arg2], shell=False)` | Target program's argv parser | Option injection, binary/path, process privileges |
| **Via shell** | `subprocess.run(command_string, shell=True)` | Shell parser before calling target program | Shell syntax injection **and** all target program risks |

~~~mermaid
flowchart TD
    A["Untrusted data<br/>HTTP, file, webhook, AI"] --> B["Parse, validate, and authorize"]
    B --> C{"What operation is actually needed?"}
    C --> D["Libraries/APIs<br/>no process spawned"]
    C --> E["Run program + argv<br/>without shell"]
    C --> F["Shell command string"]
    D --> G["Library parser"]
    E --> H["Target CLI parser"]
    F --> I["Shell parser:<br/>expansion, pipeline, redirect"]
    I --> H
    G --> J["System resources"]
    H --> J
    K["Least privilege / sandbox / timeout"] -.-> J
~~~

**The difference:** when using a direct API, the program can pass a filename as **a single value**. When placing the same content into a shell command string, the shell has the authority to interpret syntax inside that string before the command runs.

## 3. What Shell Semantics Make String Concatenation Dangerous?

Shells such as POSIX `sh`, Bash, `cmd.exe`, and PowerShell allow:

- Running programs and passing arguments.
- Performing variable expansion and language-specific forms of substitution.
- Chaining commands via pipelines, conditionals, and sequences.
- Redirecting stdin, stdout, and stderr.
- Expanding filename patterns.
- Performing quoting/escaping and resolving which program to run.

These features serve system administration, but should not be handed over to **data used as filenames, search strings, or report labels**.

Unsafe example:

~~~python
# Untrusted search text enters a command string.
cmd = "grep -F " + search_text + " " + server_file_path
subprocess.run(cmd, shell=True)
~~~

Even if quotes are added around `search_text`, the application still relies on escaping tailored to **the exact shell, exact OS, and exact syntactic position**. A more durable approach is avoiding the shell.

For finding literal text in a file, a library approach can be used:

~~~python
def search_lines(server_file_path, term: str):
    if type(term) is not str or not 1 <= len(term) <= 100:
        raise ValueError("Invalid search term")

    matches = []
    with open(server_file_path, "r", encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if term in line:
                matches.append((line_no, line.rstrip("\n")))
                if len(matches) == 100:
                    break
    return matches
~~~

The application must still check file read permissions, limit file size, limit search frequency, and handle encoding. **No shell** removes only one class of risk; it does not replace all other checks.

## 4. Prefer Libraries or Business-Descriptive APIs

When the user's request is "compute checksum," "extract file," "convert image," "download document," or "generate report," the API should accept **business objects and choices**, not system commands.

| Task | Shell-Avoidance Direction | Remaining Independent Risks |
| --- | --- | --- |
| Read/write/move files | `pathlib`, `os`, `shutil`, or filesystem APIs | Path traversal, symlink/TOCTOU, permissions, overwrite |
| Compute checksum | `hashlib`, cryptography API | Selecting the right file, size limits |
| Literal string search | Stream reader/regex library as needed | ReDoS if regex is used, encoding, size |
| Compress/extract | `zipfile`/`tarfile` or vetted library | Zip Slip, symlinks, file bombs |
| HTTP download | HTTP client/library | SSRF, redirects, DNS, timeouts, TLS |
| Generate PDF | PDF library | Template input, resource usage, and output files |
| Read media | Media library or sandboxed worker | Parser vulnerabilities, format bombs |
| List files | Filesystem API | View permissions, depth, symlinks |
| Run workflow | Explicit job/service steps | Authorization, retries, idempotency |

**Do not trade shell injection for another bug.** For example, using Python `zipfile` instead of `unzip` does not automatically prevent Zip Slip; using an HTTP library instead of `curl` does not automatically prevent SSRF. Every sink and operation type must be protected according to its own semantics.

### 4.1. APIs Should Accept Asset IDs Instead of Raw Commands

Do not accept:

~~~json
{
  "command": "image-processor",
  "arguments": ["--input", "arbitrary-path", "--output", "arbitrary-output"]
}
~~~

Instead, design the contract as:

~~~json
{
  "asset_id": "asset_123",
  "operation": "thumbnail",
  "preset": "small"
}
~~~

The server authenticates the actor, verifies that `asset_id` is within permitted access, maps `operation` and `preset` to **approved functions**, and then uses a library or dedicated worker. Never hand the entire process-invocation grammar to the client.

## 5. Python: subprocess Without a Shell

### 5.1. Choosing a Fixed Executable and an argv Array

If an external utility must be run, invoke the program and its arguments separately. The following example **applies only to Linux with GNU sha256sum**:

~~~python
from pathlib import Path
import subprocess

SHA256SUM = "/usr/bin/sha256sum"

def hash_file_with_cli(server_selected_path: Path) -> str:
    completed = subprocess.run(
        [SHA256SUM, "--", str(server_selected_path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return completed.stdout
~~~

- `SHA256SUM` is fixed and managed by deployment; it is never taken from a request.
- The array `[program, arg1, arg2]` clearly separates **each argument**.
- `shell=False` instructs Python not to pass a command string through a shell.
- `--` is the end-of-options marker supported by GNU sha256sum; **do not assume every utility supports it**.
- `check=True` raises an error when the program exits with a non-zero exit code.
- `timeout=10` limits wait time; cleanup strategies and quotas are still needed.
- `capture_output=True` collects output in memory; real output limits and trustworthiness must be considered.

In production, `server_selected_path` must be resolved from an authorized asset. Because this is only a hashing operation, **`hashlib` is still preferable** since no process needs to be spawned.

### 5.2. `shell=False` with a Command String Is Easily Misunderstood

~~~python
# Do not use for commands with multiple args:
subprocess.run("tool --input file", shell=False)
~~~

On POSIX, a string like this is generally treated as the executable name to look up, **not** split like a shell command line. On Windows, command-line representation rules differ further. Use list/tuple args whenever possible.

Crucially, the following snippet **still invokes a shell**, even though `shell=False`:

~~~python
# Anti-pattern: the chosen executable itself is a shell.
subprocess.run(
    ["/bin/sh", "-c", user_controlled_command],
    shell=False,
)
~~~

The risk lies in passing `user_controlled_command` to `sh -c` for processing, not in the `subprocess.run` API itself.

### 5.3. Do Not Pass Secrets Arbitrarily in argv

Command-line arguments can appear in process monitoring tools, crash reports, or logs. For sensitive data, use an API that accepts secrets via a dedicated mechanism (stdin, file descriptor, credential store, or SDK), depending on the tool's contract. However, if stdin is interpreted by the target program as **script/code**, switching to stdin does not make the data safe either.

Example of a **hypothetical** internal utility supporting text input via stdin:

~~~python
completed = subprocess.run(
    ["/opt/app/bin/text-formatter", "--stdin"],
    input=user_text,
    text=True,
    capture_output=True,
    shell=False,
    check=True,
    timeout=5,
)
~~~

This example is only meaningful if the utility actually exists, has a `--stdin` contract, and has been vetted. Passing data via stdin cannot be treated as a defense against all types of injection.

## 6. Node.js: exec Differs from execFile and spawn

In `node:child_process`:

| API | How It Works | Usage Guidance |
| --- | --- | --- |
| `exec(command, callback)` | Executes a **command string via a shell** | Avoid when the command contains external data |
| `execFile(file, args, options, callback)` | Typically runs the executable directly, without a shell unless enabled | Use fixed program, args array |
| `spawn(command, args, options)` | Creates a process and streams; `shell` normally defaults to `false` | Suitable for streaming/long-running jobs |
| `fork(modulePath, ...)` | Launches a Node.js module | Use only with trusted modules and process controls |

Anti-pattern:

~~~javascript
const { exec } = require("node:child_process");

// Unsafe when fileName comes from a request.
exec("sha256sum " + fileName, callback);
~~~

Direct execution example on Linux/GNU:

~~~javascript
const { execFile } = require("node:child_process");

execFile(
  "/usr/bin/sha256sum",
  ["--", serverManagedPath],
  {
    shell: false,
    timeout: 10000,
    maxBuffer: 128 * 1024,
  },
  (error, stdout, stderr) => {
    if (error) {
      return handleProcessingError(error);
    }
    return processValidatedOutput(stdout);
  }
);
~~~

The callback handlers in the example are application-defined functions. Do not send raw `stderr` to the client, as it may contain sensitive data or data influenced by untrusted files.

`execFile` buffers output; when output is large, use `spawn` and stream with appropriate limits.

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "/usr/bin/sha256sum",
  ["--", serverManagedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Real application code must bound bytes read, handle error,
// close/exit, timeouts, and kill the process when the request/job is cancelled.
child.stdout.on("data", (chunk) => consumeBoundedOutput(chunk));
child.stderr.on("data", (chunk) => recordSafeErrorMetadata(chunk));
child.on("error", (err) => handleLaunchError(err));
child.on("close", (exitCode) => handleExitCode(exitCode));
~~~

**On Windows:** `.bat`/`.cmd` batch files and the command processor execute differently from POSIX. Certain scenarios launching batch files may involve the command processor even if the application did not explicitly enable a shell. Do not infer that `shell:false` protects every Windows script the same way as a standalone binary. Prefer appropriate APIs/native executables and test on the deployment OS.

## 7. Java: ProcessBuilder with an Argument List

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public class HashJob {
    public static int run(String serverSelectedPath)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/sha256sum",
            "--",
            serverSelectedPath
        );

        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();

        if (!process.waitFor(10, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Hash command timeout");
        }

        return process.exitValue();
    }
}
~~~

This example only runs in an environment with the appropriate utility and **discards the hash output** to focus on illustrating process creation. For real hashing, Java has `MessageDigest`, so an external process is usually unnecessary.

Key points to note:

- `ProcessBuilder(executable, arg1, arg2)` passes arguments via Java's interface.
- `Runtime.exec(String)` **does not by default mean running a shell**, but tokenizing a single string is error-prone with filenames containing spaces; an argument array/`ProcessBuilder` is easier to review.
- `ProcessBuilder("/bin/sh", "-c", command)` still invokes a shell explicitly chosen by the developer.
- Input/output streams must be handled to avoid blocking when the program writes large amounts of data, along with timeouts and cleanup.
- `directory()` and `environment()` can change the target program's behavior; never let external data control these settings.

## 8. Go: os/exec Does Not Automatically Run a Shell

In Go, `exec.CommandContext` allows setting a timeout/cancellation and separating the program from its arguments.

~~~go
package example

import (
    "context"
    "fmt"
    "os/exec"
    "time"
)

func HashFileWithTool(serverSelectedPath string) (string, error) {
    ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        serverSelectedPath,
    )
    output, err := cmd.Output()
    if err != nil {
        return "", fmt.Errorf("hash failed: %w", err)
    }
    return string(output), nil
}
~~~

The example illustrates passing argv on Linux/GNU; if output is unpredictable, avoid unbounded `Output()` by applying byte limits/streaming. For real hashing, Go has `crypto/sha256`.

~~~go
// Still a shell injection risk if this value is untrusted:
// shell=False is not a Go-specific concept.
cmd := exec.CommandContext(ctx, "/bin/sh", "-c", untrustedCommand)
~~~

What must be reviewed is **the actual program chosen**. A direct-process API can still be used to launch a shell itself.

## 9. Argument/Option Injection Still Happens Without a Shell

**Shell injection** is data parsed by a shell as syntax. **Argument/option injection** is data passed as an argument that the target program interprets as a flag, mode, config, response-file reference, or special instruction.

Conceptual example:

~~~text
Application's intent:
    tool --input FILE

If the value of FILE is entirely client-controlled, check:
    - Does the program treat names starting with "-" as options?
    - Does "--input" always consume a data argument?
    - Does the tool support response files or config directives?
    - Does the tool process URLs, templates, or scripts inside FILE?
~~~

Calling with an argv array bypasses the **shell parser**, but cannot disable the **target program's parser**.

### 9.1. Protective Steps

1. **Fix the executable.** Never accept a binary name/path from the client.
2. **Fix the flags.** Select features using enums and server-side code mappings.
3. **Resolve files via an authorized asset ID.** Never turn a client's arbitrary path directly into an argument.
4. **Use `--` only when accurate according to the CLI's documentation.** Many GNU utilities support ending option parsing, but not all.
5. **Restrict argument size and structure.** Never accept raw argv arrays, config scripts, or command lines from external sources.
6. **Inspect secondary parsers.** Some tools have modes to load plugins, invoke other programs, read response files, or evaluate expressions.
7. **Least privilege and sandbox.** Reduce impact if a parser or utility behaves unexpectedly.

The `--` token **is not a universal measure**. Some programs do not support it; some utilities use `-` to mean stdin/stdout even in a file operand position. Test each tool and version individually.

### 9.2. Designing APIs That Do Not Accept Raw argv

Instead of:

~~~json
{
  "executable": "report-tool",
  "args": ["--output", "arbitrary-path", "--mode", "arbitrary-mode"]
}
~~~

Accept a finite operation:

~~~json
{
  "report_id": "report_123",
  "format": "pdf",
  "quality": "standard"
}
~~~

The server verifies that `report_id` belongs to the actor's scope, validates the `format`/`quality` enums, selects internal paths, and builds argv from the permitted choices.

## 10. Executable Resolution: PATH, cwd, Environment

### 10.1. Binary Path

~~~python
# The program name must be looked up via the OS/runtime PATH mechanism.
subprocess.run(["asset-inspector", "--input", server_file], shell=False)
~~~

If `PATH` or the executable search location is influenced by an untrusted directory, the launched process may differ from the intended binary. For sensitive functions:

- Use an absolute executable path trusted by deployment or an equivalent binary-pinning mechanism.
- Ensure the binary directory cannot be modified by users/tenants.
- Never let requests determine the executable name.
- Check how the runtime/OS actually resolves executables (differences exist between POSIX and Windows).

### 10.2. Environment

A process can be influenced by environment variables regarding library loading, proxies, configuration, locale, temporary directories, and secrets. Do not assume inheriting the web server's **entire environment** is safe.

Linux/GNU example with a minimal environment:

~~~python
import subprocess

safe_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C",
}

subprocess.run(
    ["/usr/bin/sha256sum", "--", server_file_path],
    env=safe_env,
    shell=False,
    check=True,
    timeout=10,
)
~~~

**Do not copy this env configuration blindly for every application**: many programs require HOME, locale, certificate paths, or approved operational variables. The goal is to avoid arbitrarily inheriting `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, proxy/config settings, and unrelated secrets when they could alter behavior.

### 10.3. Working Directory

A program may open config files, plugins, or relative paths based on **cwd**. Use a server-selected working directory with appropriate permissions, or pass absolute paths. Never let the file submitter decide cwd or create config files in a directory automatically trusted by the program.

## 11. File Paths and TOCTOU: Risks Independent of the Shell

The following call does not go through a shell but can still violate permissions:

~~~python
# No shell is invoked, but user_path could point outside the tenant.
subprocess.run(
    ["/usr/bin/sha256sum", "--", user_path],
    shell=False,
)
~~~

If the process runs with broad read permissions, a client can abuse the checksum feature to read/probe metadata of an unauthorized file. A better workflow:

~~~text
Request: asset_id

Backend:
  1. Authenticate actor.
  2. Resolve asset_id via repository bound to tenant/owner.
  3. Authorize read permission on object.
  4. Obtain server-managed handle or storage path.
  5. Check file type, size, owner, resource limits.
  6. Use a library or direct process with server-generated argv.
~~~

Pay special attention to:

- `../`, absolute paths, and similar path-prefix strings.
- Symbolic links/hardlinks and files swapped between check time and open time (**TOCTOU**).
- Filenames URL-decoded or normalized differently across layers.
- "Input" files causing the utility to open auxiliary files, configs, caches, or output paths.
- Child processes running with OS privileges, not automatically carrying the HTTP request's actor/tenant permissions.

A single `Path.resolve()` call does not eliminate all race conditions. For sensitive services, consider file handles/descriptors, filesystem sandboxing, or directory-handle-relative file APIs to reduce path-replacement risk.

## 12. Avoiding the Shell When Pipelines, Redirects, and Globs Are Needed

### 12.1. Pipelines

Instead of building a string `cat FILE | grep TERM` from input, read the file and filter directly with stream APIs. If multiple processes are genuinely required, connect **process A's stdout stream** to **B's stdin** via process APIs rather than passing the entire command through `sh -c`. Output, lifecycle, and permissions must be bounded on both processes.

### 12.2. Redirection

Instead of building a command with `>`, open the output file via the filesystem API and pass the file handle to the process:

~~~python
import subprocess

# server_input_path and server_output_path have been selected and authorized by the server.
with open(server_output_path, "wb") as output_file:
    subprocess.run(
        ["/usr/bin/sha256sum", "--", server_input_path],
        stdout=output_file,
        stderr=subprocess.PIPE,
        check=True,
        shell=False,
        timeout=10,
    )
~~~

Bound `stderr` if the program can write large amounts; control file overwrites, symlinks, and output permissions. The goal of the example is **redirecting via API, not via shell**.

### 12.3. Wildcards and Multi-File Processing

Instead of passing `*.csv` to a shell for expansion, list files using a filesystem API inside a fixed directory, validate each entry, cap the count, and avoid following out-of-policy symlinks.

### 12.4. Multi-Step Processing

Instead of building `cmd1 && cmd2 && cmd3`, write explicit **job steps**: validate input → allocate resources → process → emit output. Each step has its own status, permissions, timeout, retry, and cleanup. This reduces injection surface while enabling accurate auditing and error handling.

## 13. When a Shell Is Mandatory

Some internal administration scripts may require a shell. That does not mean a public backend should accept a command string from a user and execute it.

Priorities:

1. **Look for another API first.** Can the operation be replaced by a library or direct process?
2. **Keep script source fixed and trusted.** Never make request or AI output part of the script text.
3. **Pass data through a dedicated interface.** If the script accepts args/stdin/config, identify the parser and apply validation/escaping for that context.
4. **Control permissions of scripts, binaries, and dependencies.** Do not allow low-trust accounts to modify code/scripts.
5. **Restrict execution privileges and environment.** Low-privilege account, filesystem/network sandbox, timeouts, and resource quotas.
6. **Approve sensitive actions.** Invoking the script must go through independent authentication and authorization.

For products that genuinely provide a command-execution service to users, treat it as an **intentional remote code execution system**, requiring a dedicated isolated environment. No homemade `escapeShell()` function makes an arbitrary user-controlled command string safe for a multi-tenant backend.

## 14. Least Privilege and Resource Limits

Even when the entire argv is constructed properly, an external process can still:

- Read/write files using the permissions of the worker account.
- Make network connections or download unintended content.
- Parse malformed or maliciously crafted files.
- Consume CPU, RAM, file descriptors, and disk space.
- Run too long or spawn child processes.
- Write sensitive data to stdout/stderr/logs.

| Layer | Measure |
| --- | --- |
| **Identity** | Low-privilege service account; avoid running as root/admin unless necessary |
| **Filesystem** | Allow operations only on job-scoped input/output areas |
| **Network** | Block unnecessary outbound traffic; restrict allowed destinations |
| **Sandbox** | Container/job isolation/OS sandbox matching the threat model |
| **Timeout** | Deadlines; kill process and descendants when needed |
| **Resource** | CPU/memory/disk quotas, input size, concurrency caps |
| **Output** | Bounded stdout/stderr; never return raw stderr to clients |
| **Integrity** | Pin executables/dependencies; protect directories and plugin paths |
| **Observability** | Command ID, trace ID, duration, exit status; avoid leaking secrets |

A container is not a complete barrier if run privileged, with sensitive host paths mounted, or with broad network permissions. You must verify the job's **effective privileges**, not just the name of the sandbox technology.

## 15. Bugs That Still Persist Without Calling a Shell

**Option injection.** The target program interprets an argument as a flag. Use mappings/allowlists and read the CLI's docs.

**Path traversal or confused deputy.** The backend reads/writes files outside the caller's permissions because the process has broad privileges. Use asset IDs, authorization, and storage handles.

**Config/template/script injection inside the CLI.** The utility may treat an argument/file/stdin as a configuration language or command. Require parser-safe APIs, capability whitelists, or sandboxing.

**Unsafe output reuse.** Stdout, stderr, filenames, and metadata from a tool can contain untrusted data. When passed into SQL, HTML, LDAP, XPath, templates, or LLMs/agents, **defend at the new sink**.

**Permissions and business logic.** A completely valid argv can still request converting the wrong asset or exporting data the user is not allowed to view.

These examples show that **"not using a shell" is a necessary defense in many tasks, but not the entire security model**.

## 16. Case Study: Checksum API for Uploaded Files

### 16.1. Initial Design

~~~python
# Anti-pattern: client supplies raw filename.
file_name = request_json["filename"]

result = subprocess.run(
    "sha256sum " + file_name,
    shell=True,
    capture_output=True,
    text=True,
)
return {"checksum": result.stdout}
~~~

Issues include shell injection, arbitrary path access, missing tenant/owner authorization, missing timeouts, and unsafe output handling.

### 16.2. Design Using a Library and Object Authorization

~~~python
from hashlib import sha256

def checksum_asset(actor, asset_id, asset_repository):
    if type(asset_id) is not str or not 1 <= len(asset_id) <= 128:
        raise ValueError("Invalid asset ID")

    # Hypothetical function must verify actor/tenant permissions in storage.
    asset = asset_repository.get_authorized_asset(actor, asset_id)

    digest = sha256()
    size = 0

    with asset.open_binary_read() as stream:
        while chunk := stream.read(64 * 1024):
            size += len(chunk)
            if size > 100 * 1024 * 1024:
                raise ValueError("Asset too large")
            digest.update(chunk)

    return {"asset_id": asset_id, "sha256": digest.hexdigest()}
~~~

`get_authorized_asset` and `open_binary_read` are illustrative interfaces that must be implemented for the actual storage layer. They must address permission checks, handles/paths, races, and file versions. The code merely demonstrates **eliminating the shell and process** for checksum computation.

### 16.3. When an External Utility Is Still Needed

If a specialized tool has no suitable library, use a worker:

- Fixed executable, pinned version.
- Arguments built from enums and server-selected paths.
- Configuration disabling plugin/script/network loading if the job does not need it.
- Worker running with low privileges, sandbox, timeout, and quotas.
- Log metadata, not raw data containing secrets.
- Test with dummy data on the actual target OS/utility.

## 17. Unit Test Verifying No Shell Is Used

A test does not need to execute the real tool to verify **the invocation**:

~~~python
import subprocess

def inspect_file(server_path):
    return subprocess.run(
        ["/opt/app/bin/inspector", "--input", server_path],
        shell=False,
        check=True,
        timeout=10,
    )
~~~

~~~python
from unittest.mock import patch

def test_argv_is_separated_and_shell_disabled():
    path = "/srv/assets/report; draft.txt"  # Punctuation is data.

    with patch("subprocess.run") as run:
        inspect_file(path)

    args, kwargs = run.call_args
    assert args[0] == ["/opt/app/bin/inspector", "--input", path]
    assert kwargs["shell"] is False
    assert kwargs["check"] is True
    assert kwargs["timeout"] == 10
~~~

`/opt/app/bin/inspector` is a **hypothetical** executable. The test proves the Python function passes arguments as intended; it **does not yet prove** the binary handles `--input` safely or checks path permissions. Integration tests against the real binary and sandbox are needed during deployment.

### 17.1. Test Matrix

| Case | Input/Condition | Invariant |
| --- | --- | --- |
| Filename with spaces, `;`, `&` | Valid special filename | One argument; spawns no extra command |
| Quotes, Unicode | Name/label with special characters | No shell quoting required |
| Name starting with `-` | Flag-like input | CLI does not change options unintentionally |
| Raw program name | Client requests a different binary | Rejected; server selects executable |
| Raw argv | Client sends arbitrary flags | Rejected or routed through allowlist |
| Modified PATH | Test environment has a binary of the same name | Does not run spoofed executable |
| Untrusted CWD | Config file of same name present | Tool does not auto-load out-of-policy config |
| Cross-tenant path | Another tenant's asset ID | Does not read/write unauthorized data |
| Symlink/swapped file | Race in storage | Does not bypass permissions via handle/sandbox |
| Huge CLI output | Test tool emits massive stdout/stderr | Does not exhaust memory/disk |
| Hanging utility | Test simulates slow process | Times out, kills, and cleans up |
| Windows batch file | `.bat/.cmd` script | Check actual OS semantics; do not assume POSIX |
| Tool result shown on web | Output contains HTML-like data | Rendered as data, preventing stored XSS |
| AI tool invocation | Model proposes command/argv | Tool server validates and allowlists operations |

Unit tests should check **argument lists and options**, while integration tests observe **the actual running program, affected resources, and privileges**. Do not run destructive commands on production environments to test defenses. Dummy data, filesystem sandboxes, and simulated outputs are sufficient for most regression tests.

## 18. Common Misconceptions

**"Just putting quotes around input is safe."** No. Quoting depends on the shell, OS, and position; avoiding the shell is better than writing a generic quoting function.

**"`shell=False` prevents all command injection."** No. Running `/bin/sh -c` under `shell=False` still invokes a shell; if the binary parses flags or scripts from data, option/parser injection remains.

**"`execFile` or `ProcessBuilder` controls file permissions."** No. They are merely process-creation APIs; resource permissions must be checked separately.

**"`--` always prevents option injection."** No. It depends on the utility and does not block all forms of argument semantics.

**"A command safe on Linux is also safe on Windows."** No. Command-line quoting, executable types, and batch scripts behave differently.

**"Using a library never has injection."** No. Some libraries accept expressions, templates, URLs, or config scripts; safe structuring and sink-appropriate authorization are still required.

**"A container means the process is harmless."** No. Container privileges, mounts, network, and quotas determine blast radius.

**"Data returned from a utility is trusted."** No. Output can be influenced by input and may cause XSS or prompt injection if misused at a downstream sink.

## 19. Code Review Checklist

1. Can **both the shell and subprocess be avoided** using a library API?
2. Does any code concatenate a command string and call `shell=True`, `exec(...)`, `sh -c`, `cmd /c`, or `powershell -Command`?
3. Is the executable fixed, deployment-managed by path, binary-pinned, and unmodifiable by users?
4. Is an argument array passed instead of manually concatenating/quoting a command line?
5. Are flags, subcommands, option prefixes, response files, and the CLI's parser allowlisted/vetted?
6. Is there a distinction between client-supplied names/paths and permission-verified asset/file handles?
7. Have symlinks, path traversal, working directory, and TOCTOU been checked according to the threat model?
8. Are `PATH`, environment, secrets, proxy/config, and file permissions restricted?
9. On Windows, are `.bat/.cmd` scripts/command processors involved, and has actual runtime behavior been verified?
10. Does the process have least privilege, sandboxing, timeouts, output caps, and concurrency limits?
11. Could stdout/stderr/logs leak secrets or be fed into HTML/LLM/SQL without controls?
12. Are there unit tests for argv/shell options and integration tests on the real OS, binary, tenant boundaries, and edge-case inputs?

## 20. Practice Exercises

**Exercise 1 — Eliminate the shell.** An endpoint uses `subprocess.run("sha256sum " + filename, shell=True)` to compute a hash. Redesign the API to accept `asset_id` and use `hashlib`; explain how to bind permissions/tenant before opening the file.

**Exercise 2 — Still a shell despite `shell=False`.** Why is `subprocess.run(["/bin/sh", "-c", command], shell=False)` still dangerous when `command` comes from a request?

**Exercise 3 — Option injection.** A direct process call takes a user-supplied filename as an argument. The filename starts with `-`. What must you check in the utility's docs, and which API structure reduces the risk?

**Exercise 4 — Binary path.** A service calls `subprocess.run(["converter", path], shell=False)`, but a directory in `PATH` is writable by users. Identify the risk and propose changes to executable location, directory permissions, and environment.

**Exercise 5 — AI tool.** A model returns JSON containing `executable` and `args` to process an image. Convert this to a contract with `asset_id`, `operation`, and `preset` with allowlisting, authorization, sandboxing, and task limits; explain why valid JSON does not make the command trusted.

## 21. Summary

**Avoiding calling a shell when unnecessary** is a direct principle against OS command injection: it removes the shell parser layer from the path of untrusted data. When a task has a library API, prefer the library. If an external program must be invoked, use a **trusted executable + separate argv** via a direct process API instead of building a shell command string.

However, `shell=False` does not prevent every class of bug. The target program can still interpret arguments as flags or scripts; paths can point outside permitted scope; and the process can inherit overly broad environment variables, secrets, and privileges. Therefore, you must combine **server-controlled options, validation, authorization, path/PATH/cwd/env controls, least privilege, sandboxing, timeouts, and testing on the actual target OS**.

This is an application of the overarching principle across the injection prevention module: **whenever data reaches a new interpreter or sink, keep it in the role of data using context-appropriate APIs and controls** — whether for OS commands, SQL/NoSQL, LDAP/XPath, HTML/templates, or AI agent tools.
