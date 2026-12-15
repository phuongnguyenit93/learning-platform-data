# Process API Separating Executable: Preventing OS Command Injection by Separating Program and Arguments

> **Chapter:** OS command injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Process API separating executable – running external tools with a separate program path and argument array, without concatenating untrusted data into shell commands.

## Learning Objectives

After this lesson, learners can:

1. Explain how command injection arises when input is interpreted as **shell syntax** and why separating the executable/arguments protects the data–command boundary.
2. Distinguish APIs that run a **command string through a shell** from APIs that run an **executable + argv**, including Node.js `execFile`/`spawn`, Python `subprocess`, and Java `ProcessBuilder`.
3. Recognize limitations: **option injection**, nested shells inside scripts, abused file paths, arbitrary executable selection, and PATH/environment hijacking.
4. Build input contracts oriented around **business intent**, choose fixed executables/options, and place only validated values into permitted argument positions.
5. Add authentication/authorization, output caps, timeouts, resource limits, OS privileges, and testing against real programs.
6. Distinguish command injection defenses from other vulnerabilities such as path traversal, SSRF, broken authorization, file upload flaws, and prompt injection.

## 1. Why Do Backends Need to Invoke External Processes?

There are backend tasks that must interact with another executable: converting image/video formats, inspecting metadata, generating thumbnails, processing documents, invoking integrated software, or running utilities installed per system configuration.

Users typically only need to send a **file ID** or a choice such as `small`/`large`. Yet some applications directly accept filenames, tool names, or entire command strings. When those values are placed into a **shell command string**, special characters can alter execution syntax.

Example:

```js
import { exec } from "node:child_process";

// UNSAFE: filename comes from the HTTP request.
exec(
  "metadata-reader --input " + req.body.filename,
  (error, stdout, stderr) => {
    // ...
  }
);
```

`metadata-reader` is a **hypothetical program** used to illustrate integration. Node.js's `exec` API runs the command string through a shell. From the shell's perspective, the string concatenated by the application no longer reliably distinguishes what is syntax and what is data.

Instead of trying to quote the command string, a better design is **not letting a shell process the input** when the job does not genuinely need a shell.

## 2. Two Different Process-Creation Models

### Dangerous Model: Concatenating Strings and Sending to a Shell

```mermaid
flowchart LR
    A["Request: filename / params"] --> B["Concatenate into shell command string"]
    B --> C["Shell parses quotes, pipe, redirect, substitution"]
    C --> D["Executes one or more commands"]
    D --> E["Side effects on the system"]
```

Python example:

```python
import subprocess

# UNSAFE if upload_name is sent by the client.
subprocess.run(
    "metadata-reader --input " + upload_name,
    shell=True,
    check=True,
)
```

Here `upload_name` becomes part of **the text of the shell language**. Depending on the shell, separators, pipes, redirects, expansion, or command substitution can carry control meaning instead of being literal filename characters.

### Preferred Model: Separate Executable and Argument Vector

```mermaid
flowchart LR
    A["Request"] --> V["Runtime validation + permissions"]
    V --> M["Server-managed file path/options"]
    T["Fixed executable"] --> P["Process API without shell"]
    M --> P
    P --> B["Program receives individual argv elements"]
    B --> C["Bounded results, verify side effects"]
```

```js
import { execFile } from "node:child_process";

execFile(
  "/opt/app/bin/metadata-reader",
  ["--input", storedFilePath],
  { shell: false },
  (error, stdout, stderr) => {
    // ...
  }
);
```

Parts to distinguish:

- `/opt/app/bin/metadata-reader`: **executable**, chosen by the application.
- `["--input", storedFilePath]`: **argument array**; the first element is a fixed option, and the second is the path value.
- `shell:false`: requests no intermediate shell.
- `storedFilePath`: path issued by the storage service **after authorization checks**, not raw `req.body.filename`.

When a value resides in **a single argv element** and is not re-processed by a shell interpreter, characters like `;`, `|`, `&`, `$`, quotes, or spaces do not automatically split into new shell commands.

**However:** the target program can **parse options itself** or invoke a shell internally. Therefore, **no intermediate shell ≠ safe against all forms of injection**.

## 3. What Does Separating the Executable Mean at the OS Level?

A process is created with multiple elements:

| Component | Meaning | What the Application Must Control |
|---|---|---|
| **Executable** | The actual program to run | Fixed or selected from an allowlist with a trusted path. |
| **argv** | List of arguments passed to the program | Option structure, positions, and values have an explicit contract. |
| **Environment** | Environment variables received by the process | Do not let clients supply `PATH`, loader variables, or secrets. |
| **Working directory** | Working directory `cwd` | Set per policy; do not let requests choose arbitrary paths. |
| **stdin** | Input data stream | Bound size/format; avoid feeding data into script interpreters. |
| **stdout/stderr** | Output/diagnostics | Enforced quotas and error handling; never return sensitive info. |
| **Process identity** | Filesystem/network/OS permissions | Run with least privilege, sandboxed if needed. |
| **Time/resources** | CPU, RAM, time, file descriptors | Timeouts, concurrency caps, process group/resource limits. |

On POSIX/Unix, system calls such as `execve` pass the **executable and argv** without interpreting a shell language. On Windows, `CreateProcess` and the target program's command-line parsing conventions differ from the POSIX model; runtimes provide an abstraction for argument lists, **but you should not assume every executable handles quotes/backslashes identically**. Test with the exact deployed OS and tool.

### Invariant to Achieve

> When the client changes data values, **the executable path, the number/meaning of options, and the permitted privilege scope must remain unchanged**, except for business choices explicitly published and validated by the server.

A good API does not require the caller to know how to write command lines. The client simply states **"create a small thumbnail for asset X"**, while the server determines the exact program, argv, input/output files, and execution privileges.

## 4. Node.js: `exec`, `execFile`, and `spawn`

| API | Typical Behavior | Assessment |
|---|---|---|
| `exec(command)` | Runs a **string through a shell** | Avoid when command contains untrusted input. |
| `execFile(file, args)` | Runs executable with args array; no shell by default | Suitable for short jobs with bounded output. |
| `spawn(command, args)` | Runs executable with args array; `shell:false` by default | Suitable for stream/lifecycle handling. |
| `spawn(..., {shell:true})` | Uses a shell | Not a way to "fix quoting" for client input. |
| `fork(modulePath, args)` | Runs a child Node module with IPC | Does not replace permission/validation models for arbitrary tasks. |

### 4.1. TypeScript Example Using `execFile`

Suppose an endpoint accepts a UUID `assetId` and an enum `mode`. The storage service returns the file path **only after authenticating the user/tenant and verifying permissions on the asset**.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);

const requestSchema = z.object({
  assetId: z.string().uuid(),
  mode: z.enum(["summary", "technical"]).default("summary"),
}).strict();

type Auth = { tenantId: string; userId: string };

// This service must independently verify permissions for the asset.
declare function resolveAuthorizedAsset(
  assetId: string,
  auth: Auth
): Promise<{ storedPath: string; bytes: number }>;

async function getMetadata(rawBody: unknown, auth: Auth) {
  const input = requestSchema.parse(rawBody);
  const asset = await resolveAuthorizedAsset(input.assetId, auth);

  if (asset.bytes > 20 * 1024 * 1024) {
    throw new Error("File too large");
  }

  // metadata-reader and its flags represent an illustrative CLI interface.
  const { stdout } = await execFileAsync(
    "/opt/app/bin/metadata-reader",
    ["--mode", input.mode, "--input", asset.storedPath],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" },
      timeout: 5000,
      maxBuffer: 256 * 1024,
      windowsHide: true,
    }
  );

  // Output from another program is still untrusted data.
  return stdout;
}
```

**Why is this pattern better than string concatenation?**

1. The schema has no `command`, `args`, `binary`, or `filename` field. The client cannot directly dictate process syntax.
2. `assetId` is only used to look up an asset owned/accessible by the caller. If `resolveAuthorizedAsset` returned a raw path from the body, the example would lose its path/ownership protection.
3. The executable is pre-selected; the argument array is built in code.
4. `mode` is restricted to two valid choices; if the CLI has sensitive options, they must likewise be selected through an allowlist.
5. `timeout` and `maxBuffer` control part of resource usage. Process trees, concurrency, and OS privileges still need controls.
6. `env` is explicitly constructed, preventing the child process from inheriting unnecessary secrets.

**Note:** this is illustrative code using a hypothetical executable, not documentation for a real tool. Before production use, verify the tool supports `--mode` and `--input`, does not invoke a shell internally, and handles files according to policy.

### 4.2. `spawn` for Streaming Output

```js
import { spawn } from "node:child_process";

const child = spawn(
  "/opt/app/bin/metadata-reader",
  ["--input", serverManagedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

let seenBytes = 0;
const OUTPUT_LIMIT = 256 * 1024;

child.stdout.on("data", (chunk) => {
  seenBytes += chunk.length;
  if (seenBytes > OUTPUT_LIMIT) {
    child.kill();
    return;
  }
  // Forward chunk to a stream with backpressure control.
});

child.stderr.on("data", (chunk) => {
  // stderr must be similarly bounded.
});

child.on("error", (error) => {
  // Process creation or OS interaction error.
});

child.on("close", (code, signal) => {
  // Check exit code/signal and clean up.
});
```

This is an example of stream/output-limiting mechanics, **not a complete production function**. It requires timeouts, backpressure management, kill race handling, unbounded-stderr protection, double-callback prevention, and child-process cleanup. If output is short, `execFile` with `maxBuffer` is easier to control.

## 5. Python: Using `subprocess.run` with an Argument Array

### Unsafe Pattern

```python
import subprocess

# UNSAFE: filename content becomes shell source.
subprocess.run(
    "metadata-reader --input " + request_filename,
    shell=True,
    check=True,
)
```

### Preferred Pattern

```python
import os
import subprocess
from pathlib import Path

BIN = "/opt/app/bin/metadata-reader"
WORKDIR = Path("/srv/app/work")

def inspect_file(stored_path: Path, mode: str) -> str:
    if mode not in {"summary", "technical"}:
        raise ValueError("Unsupported mode")

    # stored_path must be provided by an authorization-checked storage service.
    if not isinstance(stored_path, Path):
        raise TypeError("Expected server-managed Path")

    result = subprocess.run(
        [BIN, "--mode", mode, "--input", os.fspath(stored_path)],
        shell=False,
        cwd=WORKDIR,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
        timeout=5,
    )
    return result.stdout
```

With `shell=False` and list args, a shell does not re-interpret special characters inside each argument. `check=True` raises when the program returns a non-zero exit code; `timeout` interrupts overly long jobs.

**Limitation:** using `stdout=PIPE`/`stderr=PIPE` buffers output in memory. A process producing huge output can still put pressure on RAM before timeout; untrusted workloads need streaming output limits, RAM quotas, or quota-enforced file output.

### No Need for `shlex.quote` When Not Running a Shell

```python
from shlex import quote

# UNNECESSARY: shell=False does not require adding shell quotes.
subprocess.run(
    [BIN, "--input", quote(stored_filename)],
    shell=False,
)
```

`quote` produces a string intended for Unix shells. Without a shell, the quotes added by the function can become **part of the argument data** and corrupt the filename. Do not use `shlex.quote` as a universal solution for Windows/PowerShell or other interpreters.

## 6. Java: `ProcessBuilder` with Individual Arguments

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class MetadataJob {
    public static int run(String storedFilePath, String mode)
        throws IOException, InterruptedException {

        if (!List.of("summary", "technical").contains(mode)) {
            throw new IllegalArgumentException("Invalid mode");
        }

        // storedFilePath must come from an authorization-checked storage service.
        ProcessBuilder pb = new ProcessBuilder(List.of(
            "/opt/app/bin/metadata-reader",
            "--mode", mode,
            "--input", storedFilePath
        ));

        pb.directory(new File("/srv/app/work"));

        Map<String, String> env = pb.environment();
        env.clear();
        env.put("PATH", "/usr/bin:/bin");
        env.put("LANG", "C.UTF-8");

        // Demo discards output when not needed.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = pb.start();
        if (!process.waitFor(5, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Process timed out");
        }
        return process.exitValue();
    }
}
```

`ProcessBuilder` accepts a list containing the executable and separate arguments. **However**, the following snippet is still dangerous:

```java
// UNSAFE: launches the shell interpreter itself.
new ProcessBuilder(
    "sh", "-c", "metadata-reader --input " + userInput
).start();
```

Even though `ProcessBuilder` is used, the selected executable is `sh` and option `-c` instructs the shell to parse a string containing input. On Windows, calling `cmd.exe` or PowerShell with client command source has the same problem.

In production code, you must consider `ProcessBuilder`, Java version, process lifecycle, output buffering, thread safety of related structures, and child-process termination policies.

## 7. What Process APIs Do Not Automatically Prevent

Separating arguments **directly reduces shell injection risk**, but it does not render every untrusted value harmless. An executable still has its own **CLI option/argument** language.

### 7.1. Option Injection

```python
# shell=False is right, but user_file could be interpreted by the tool
# as an option if it starts with '-'.
subprocess.run(
    ["/opt/app/bin/file-inspector", user_file],
    shell=False,
)
```

If `user_file` starts with `-` or `--`, the target program **may** treat it as a flag, depending on option-parsing rules. This is **option/argument injection**, distinct from a shell running extra commands.

Defenses:

- Do not accept raw filenames/paths; use an asset ID and resolve to a **server-generated path** after authorization checks.
- Use option-with-argument syntax verified for the tool, such as `--input <path>`.
- If the tool supports the **end-of-options marker** `--`, place this marker before positional arguments that might start with a hyphen.
- Do not apply `--` blindly; **not every CLI supports it**.
- Never allow clients to pass `extraArgs` or an arbitrary option array.

### 7.2. Shell Invoked Inside a Wrapper

```sh
#!/bin/sh
# UNSAFE: wrapper itself interprets argument as source.
eval "metadata-reader --input $1"
```

The backend may invoke this script properly via `execFile`, yet the wrapper uses `eval`, turning the argument back into shell source. You must audit the entire call chain: shell scripts, helpers, plugin-loading libraries, code-execution options, or configuration.

### 7.3. Target Program Has Code-Execution Options

Some tools have options accepting commands, scripts, expressions, plugin paths, or hooks. Even when passed separately as an argument, **the semantics of the option** can turn content into commands. Only use reviewed fixed options; never build a CLI proxy allowing users to supply any flag.

### 7.4. Never Let the Client Choose the Executable

```js
// UNSAFE: client controls which program runs.
spawn(req.body.executable, req.body.args, {
  shell: false
});
```

Having no intermediate shell does not help if the caller can choose **any executable**. That is out-of-policy execution authority.

## 8. Pattern for Selecting Executables via an Allowlist

```ts
const EXECUTABLES = {
  metadata: "/opt/app/bin/metadata-reader",
  thumbnail: "/opt/app/bin/thumbnail-builder",
} as const;

type JobType = keyof typeof EXECUTABLES;

function selectExecutable(job: unknown): string {
  if (job !== "metadata" && job !== "thumbnail") {
    throw new Error("Unsupported job");
  }
  return EXECUTABLES[job];
}
```

This allows only two application-defined executables. However, **an absolute path is not enough if the binary file or installation directory can be overwritten by an adversary**. The deployment pipeline must control file permissions, artifact sources, dependencies, and PATH.

**Principle:** execution structure belongs to the server; the client can only request business operations that the account is permitted to perform.


## 9. File Paths, Environment Variables, and PATH Remain Attack Surfaces

If a client sends `inputPath = "../../private/finance.csv"` or `outputPath = "/srv/app/config/settings.json"`, a tool invoked without a shell **can still read/write unauthorized files**. This is path traversal or broken filesystem authorization, which `shell:false` does not solve automatically.

Safer design:

1. Client sends an **asset ID** instead of a raw path.
2. Backend verifies permission on the asset.
3. Storage service returns a **server-managed path** in an appropriately permissioned directory.
4. Backend assigns a server-generated output path.
5. Process runs under an identity permitted only to read/write the required storage area.
6. Results are verified before publication.

### Path Normalization, Symlinks, and TOCTOU

Checking for `../` strings to block them is insufficient. Paths can traverse symlinks, mounts, or be swapped between check time and open time (**time-of-check/time-of-use**, TOCTOU). If a tool only accepts paths rather than file descriptors, a single `realpath` call before execution does not prove absolute safety.

Avoid letting users directly write/modify files in directories subsequently read by privileged processes; use server-managed storage, isolated directories, OS permissions, sandboxes, and safe file-opening mechanisms where possible.

### PATH Hijacking

```python
# May depend on the active PATH.
subprocess.run(["metadata-reader", "--input", stored_path])
```

If a user-writable directory appears earlier in `PATH`, the process may resolve the wrong executable. Prefer **absolute paths** to trusted binaries, never put upload directories in `PATH`, and ensure binary files are not writable by other users.

### Never Let the Client Choose the Environment

```js
// UNSAFE: client supplies the process environment.
spawn(TRUSTED_BINARY, safeArgs, {
  shell: false,
  env: req.body.env
});
```

Environment variables can affect library/plugin loading, executable lookup, config reading, or leak secrets to child processes. Build a minimal env and check whether the binary requires variables such as `HOME`, `TMPDIR`, `LANG`, or `PATH`.

```js
spawn(TRUSTED_BINARY, safeArgs, {
  shell: false,
  env: { LANG: "C.UTF-8", PATH: "/usr/bin:/bin" },
  cwd: "/srv/app/work"
});
```

`cwd` should be a server-controlled directory. Some binaries automatically look for configs/modules via relative paths, so running inside an attacker-writable upload directory can lead to unintended behavior.

## 10. Windows, POSIX, and Nested Interpreters

On Windows, `.bat`/`.cmd` files typically require a command processor. Node.js `execFile` cannot treat batch files as equivalent to directly executed native executables. Do not try to work around this by doing:

```js
// UNSAFE: falling back to a shell command string.
exec("cmd /c " + req.body.command);
```

PowerShell with `-Command`, `cmd /c`, or POSIX `sh -c` can all **interpret command source**. Even if a process-invocation API takes an argv array, if the actual executable is a shell interpreter and an argument contains raw input, the risk remains:

```python
# shell=False in Python, but the executable is sh.
subprocess.run(
    ["/bin/sh", "-c", "metadata-reader --input " + raw_name],
    shell=False,
)
```

Invoke a native executable directly or use an API/library that needs no shell. If a script must be used, its source must be fixed, with a separate contract for data input, and without using `eval` or concatenating input into command source.

On Windows, constructing argv from a command-line representation can depend on how each program parses quotes, backslashes, percent signs, and Unicode. Therefore, **you must test on the deployed OS and exact executable version**; do not extrapolate from Linux test results.

## 11. Defense in Depth When Running External Processes

The Process API is an important technical boundary, but not the final barrier. Layers of defense to combine:

| Control | Purpose |
|---|---|
| Fixed/allowlisted executable | Prevent clients from choosing which program runs. |
| Structured arguments | Prevent raw input from becoming shell syntax or out-of-policy options. |
| Runtime validation | Constrain types, lengths, enums, file IDs, and sizes. |
| Authorization | Process only files/resources the caller has permission to access. |
| Least OS privilege | Reduce impact if the external tool is exploited. |
| Network/filesystem sandbox | Restrict unnecessary file or network access. |
| Timeout | Prevent jobs from hanging indefinitely. |
| stdout/stderr cap | Prevent massive output from exhausting memory. |
| Concurrency/CPU/RAM quota | Defend against bursts of requests spawning too many processes. |
| Process tree cleanup | Prevent child processes from continuing after task cancellation. |
| Output validation | Never assume exit code 0 means files/results are valid. |

### stdout/stderr Risks

With `subprocess.run(..., stdout=PIPE, stderr=PIPE)`, output can be held in RAM. With Node.js `execFile`, `maxBuffer` limits buffered output. When using `spawn` to stream, you must actively manage **backpressure** and cap both streams.

Timeouts alone are insufficient against DoS: a process can consume excessive CPU/RAM before being killed or spawn grandchildren that do not terminate automatically. Use queues, quotas, and OS/container resource limits for risky workloads.

### Least Privilege and Secrets

Do not run tools as root/Administrator unless required. Grant only necessary directory read/write permissions and network access. Never pass tokens, database passwords, or signing keys from the parent process into the tool's env when not needed.

A container is not an absolute sandbox when it has host mounts, secrets, network, or broad system privileges. Review the actual runtime configuration.

### Output Is Also External Data

If stdout is placed into HTML, treat it as text and encode it for the context. If metadata goes into SQL, use parameterized queries. If tool results are fed into an AI prompt, preserve the data/instruction boundary; output content must never grant permissions to downstream tools.

**A program exiting successfully does not mean all side effects or outputs have been verified.**


## 12. Scenario: Thumbnail Generation Service

Initial code concatenates data into a shell string:

```js
exec(
  "thumb-tool --input " + req.body.input +
  " --output " + req.body.output +
  " --size " + req.body.size
);
```

`thumb-tool` is a hypothetical tool. Client data controls the paths, options, and command content. A safer contract only accepts:

```json
{
  "assetId": "e1b6172c-6cab-4d38-9a76-0dd16f45aa10",
  "preset": "small"
}
```

The backend must verify asset permissions, generate a server-managed output path, and map `preset` to a fixed choice:

```ts
const SIZE = { small: "128", medium: "512" } as const;

if (req.body.preset !== "small" && req.body.preset !== "medium") {
  throw new Error("Unsupported preset");
}

// These two storage functions must verify permissions and file paths.
const input = await storage.resolveAuthorizedAsset(
  req.body.assetId, auth
);
const output = await storage.allocateOutputPath(auth.tenantId);

const args = [
  "--input", input.path,
  "--output", output.path,
  "--size", SIZE[req.body.preset],
];

const result = await execFileAsync(
  "/opt/app/bin/thumb-tool",
  args,
  { shell: false, timeout: 10000, maxBuffer: 128 * 1024 }
);
```

The hypothetical tool's options are illustrative only; verify that the real CLI supports them and does not invoke a shell itself. Once the process completes, verify the output is the expected type, at the expected path, free of overwrites/symlinks, bound to the tenant, and clean up temporary files on error.

**Assessment:** `shell:false` and separate argv reduce shell injection risk; storage, permissions, option semantics, output, and resource limits still require dedicated controls.


## 13. Test Matrix for Process APIs and OS Command Injection

| Test Case | Input or Condition | Expected Outcome |
|---|---|---|
| Valid task | Authorized file and preset | Runs expected executable, argv, and yields valid output. |
| Shell metacharacters | Filename containing `;`, `|`, `&`, quotes | If allowed as a name, remains **one argument**, creates no extra command. |
| Unicode/whitespace | Filename with spaces, Vietnamese diacritics | No mis-split arguments; encoding matches OS/binary. |
| Option-like input | Filename starting with `-`/`--` | Does not become an unauthorized option. |
| Client picks executable | `program` or `command` outside schema | Rejected; binary unchanged. |
| Client supplies args | Out-of-contract `extraArgs` field | Never passed into argv. |
| Path traversal | Path with `../` or out-of-scope absolute path | Does not read/write out-of-scope files. |
| Symlink/TOCTOU | File changes target after validation | OS/storage permissions block out-of-scope access. |
| PATH hijacking | PATH contains writable directory | Runs only the controlled executable. |
| Environment pollution | Client-supplied loader variable or `cwd` | Does not affect process environment. |
| Wrapper invokes shell | Script contains `eval`, `sh -c` | Does not interpret data as shell source. |
| Huge output | Binary emits large stdout/stderr | Output cap and cleanup are triggered. |
| Hanging process | Tool does not exit | Times out and cleans up process tree per policy. |
| Concurrency | Many simultaneous requests | Queue/quota keeps process count within limits. |
| Cross-tenant | User A knows B's file | Does not run job on B's file. |
| Non-zero exit code | Tool returns non-zero code | Does not report success or leak raw stderr. |
| Windows/POSIX | Quotes, backslashes, percent, Unicode | Tested against real binary on deployed OS. |
| Downstream output | stdout contains markup or tokens | Encoded/bound and avoids leaking secrets at new sink. |

### Testing argv Structure

A useful approach is separating command-specification construction from execution. Unit tests verify that the executable path, option list, and argument count do not change with input. Example:

```ts
type Job = { inputPath: string; outputPath: string };

function buildCommand(job: Job) {
  return {
    executable: "/opt/app/bin/thumb-tool",
    args: ["--input", job.inputPath, "--output", job.outputPath],
  };
}

const spec = buildCommand({
  inputPath: "/srv/uploads/generated-id.bin",
  outputPath: "/srv/results/generated-id.png",
});

if (spec.executable !== "/opt/app/bin/thumb-tool") {
  throw new Error("Unexpected executable");
}
if (spec.args.length !== 4 || spec.args[0] !== "--input") {
  throw new Error("Unexpected argument structure");
}
```

This unit test does not prove the real binary handles options safely. Integration tests should use a controlled executable to log each argv element, then run against the real binary in an isolated environment.

Verify **filesystem side effects, privileges, network, timing, output, and surviving processes**, not just HTTP status codes. Tests should use dummy data and dummy credentials; never run command injection tests against production systems.


## 14. Common Misconceptions

### "Using `shell:false` means the client can send any argv"

```js
// Still overly broad: client decides the binary's options.
spawn("/opt/app/bin/tool", req.body.args, { shell: false });
```

There is no intermediate shell, yet the target program still interprets options. A flag can be used to read config, write files, load plugins, or run scripts. Accept **business intent** and construct server-controlled argv.

### "Just escape/quote the input"

Quoting for a particular shell is difficult and error-prone when multiple interpretation layers exist. `shlex.quote` serves Unix-like shells, not as a universal escaper for PowerShell, cmd.exe, or arbitrary tools. Whenever possible, **do not concatenate command strings**.

### "Using ProcessBuilder automatically eliminates injection"

If the selected executable is `sh` with `-c`, or a wrapper calls `eval` internally, data can still be interpreted as command code. You must evaluate the actual path to the interpreter.

### "An absolute path is always trustworthy"

A fixed path does not help if the binary or installation directory is writable by an adversary. File permissions, artifact management, and trusted dependencies are required.

### "Using a container or timeout is completely safe"

Containers may still have network access, host mounts, or secrets; timeouts do not bound all resources and child processes. Sandboxing, quotas, concurrency, and process cleanup must be genuinely configured.

### "Results from a database are trusted commands"

A previously stored job configuration can still be user-controlled. If a worker reads `storedJob.command` and executes it, there is a risk of **second-order command injection**. Re-validate and map to fixed job types/argv at runtime.

### "Exit code 0 means the output is safe"

A tool can still create a file at the wrong path, return invalid metadata, or leak secrets in stdout/stderr. Side effects must be validated and output protected at downstream sinks.

## 15. Analysis Exercises

**Scenario A – Java uses ProcessBuilder but invokes a shell:**

```java
new ProcessBuilder(
    "sh", "-c",
    "metadata-reader --input " + rawName
).start();
```

Question: Which boundary is still broken? **Answer:** `sh -c` interprets the string containing `rawName` as shell language. Invoke the real executable with a separate args array, restricting options and paths.

**Scenario B – Node.js uses `spawn` but accepts arbitrary args:**

```js
spawn("/opt/app/bin/tool", req.body.args, { shell: false });
```

Question: Why should this API not be exposed to clients? **Answer:** the caller controls the binary's CLI language and can pick dangerous options. Convert the request into a business schema with enums and file IDs, with the server choosing fixed argv.

**Scenario C – Python separates argv but accepts a raw path:**

```python
subprocess.run(
    ["/opt/app/bin/tool", "--input", req.body.path],
    shell=False,
)
```

Question: What risks remain? **Answer:** unauthorized file reads, path traversal, symlinks/TOCTOU; requires asset IDs, permission-checked storage, and least OS privilege.

**Scenario D – Shell wrapper uses `eval`:** even though `execFile` separated arguments, the target script uses `eval`, putting data back into execution syntax. **Answer:** remove `eval`/reparsing and audit the entire execution chain, not just the backend process-creation line.


## 16. Code Review Checklist

- [ ] Identified all process-invocation sites and actual executables launched.
- [ ] Preferred in-app libraries/APIs when external binaries are unnecessary.
- [ ] No raw input concatenated into `exec(command)`, `shell=True`, `sh -c`, `cmd /c`, or PowerShell command source.
- [ ] Process APIs receive **separate executable and argv**, keeping `shell:false` where appropriate.
- [ ] Executables are absolute paths or chosen from an allowlist, protected by file permissions.
- [ ] Clients cannot choose arbitrary `program`, `args`, `cwd`, `env`, or script source.
- [ ] Options/flags are managed by code; inputs starting with `-`/`--` cannot become unauthorized options.
- [ ] Reviewed executables and wrappers for `eval`, nested shells, or plugin/script/config loading.
- [ ] Input files come from storage with explicit permissions, not raw paths from requests.
- [ ] Output paths are server-generated, restricting directory, write permissions, symlinks, and overwrites.
- [ ] PATH, environment variables, and cwd are controlled; unnecessary secrets are not passed to processes.
- [ ] Runs under a least-privilege identity; restricts network/filesystem as needed.
- [ ] Has timeouts, input/output caps, concurrency/quotas, and process-tree handling.
- [ ] Handles exit codes, stderr, cleanup, and validation of output files/side effects.
- [ ] Tested quotes, backslashes, spaces, Unicode, and option parsing against the real binary/OS.
- [ ] Tested cross-tenant data, out-of-scope paths, hanging processes, and massive output.
- [ ] Output passed into HTML, SQL, LDAP, templates, or AI is protected **for the target context**.

## Key Takeaways

**A Process API that separates the executable is a foundational measure to reduce OS command injection when data risks being interpreted by a shell.** Invoke server-controlled executables using **separate argument arrays**, without concatenating a command string from input. However, `shell:false` **does not eliminate** option injection, path traversal, PATH/environment hijacking, shell-calling wrappers, broken authorization, and DoS. Design APIs so clients only send **validated business intent**, while the server decides the program, flags, files, identity, and resource limits. Verify both results and side effects before using them in another context.
