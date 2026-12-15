# Command execution test: testing OS command and argument injection prevention

## 1. What is a command execution test?

**Command execution testing** verifies whether an application **executes operating system processes strictly as designed** when handling untrusted data. The test asks not just "did the command succeed?"—more importantly: **can user data be turned into a program, shell syntax, option flag, or unauthorized behavior?**

Within the **Testing** chapter of the **Injection Prevention** module, this lesson focuses on **OS command injection** and **argument/option injection**. It complements SQL/NoSQL, LDAP, XPath, template, XSS, and prompt injection prevention under the same principle: **untrusted data must never be promoted into authoritative instructions**. However, each sink has its own parser and controls.

For example, an API computes checksums of uploaded files. The legitimate flow is:

```text
POST /api/uploads/up_9f0a8b7c6d5e4f32/checksum

API authenticates caller
  -> verifies upload ID and read permission
  -> looks up server-managed file path
  -> runs fixed checksum tool with controlled argv
  -> captures bounded output
  -> returns serialized response
```

Risk arises if the service joins the filename or ID from the request into **a shell command string** and passes it to an interpreter. A string containing shell-significant characters can alter what the application asks the OS to execute. Even without a shell, input beginning with `-` can be interpreted by the **target program** as an option flag.

### Learning objectives

After this lesson, learners can:

1. Distinguish **shell command injection**, **argument/option injection**, **path/executable selection**, **environment manipulation**, and **authorization flaws**.
2. Design tests proving executables and argument lists **cannot be altered by input outside the contract**.
3. Write unit tests for command builders, mocks/spies for process APIs, integration tests with fake executables, and E2E tests in isolated labs.
4. Use harmless test data containing shell metacharacters, quotes, Unicode, whitespace, and leading `-`.
5. Test across POSIX/Linux, Windows `cmd.exe`, and PowerShell matching deployment targets.
6. Evaluate timeouts, cancellation, output limits, working directory, environment, and privileges of the process account.
7. Verify zero unexpected side effects, zero stray child processes, and no secret leaks in errors/logs.
8. Distinguish passing tests from security assurance, avoiding false assurance from mocks or single payloads.

**Safety boundary:** active experiments must run **only in environments you own or are authorized to test**, using non-destructive executables/canaries, least-privilege accounts, and synthetic data. Never attempt to execute commands, alter, or delete real resources to prove a vulnerability.

## 2. What constitutes a valid test outcome?

A successful test must prove one or more **application invariants**:

| Invariant | What must be proven |
| --- | --- |
| Fixed executable | Users cannot select `sh`, `bash`, `cmd.exe`, PowerShell, or arbitrary binaries |
| No shell when unnecessary | Process API runs executable with separate `argv`, no concatenated command string |
| Arguments remain data | Metacharacters pass verbatim as a single argument, never spawning a second command |
| Options are restricted | Users cannot inject `--output`, `--config`, `--help`, or dangerous flags |
| Paths are validated | Files/resources resolve via authorized IDs, never raw paths |
| Trusted environment | `PATH`, `HOME`, working directory, locale, and config vars are not caller-controlled |
| Least privilege | Service process lacks read/write privileges beyond its task |
| Bounded time and resources | Process timeout, I/O limits, concurrency, and cleanup work |
| Context-safe output | stdout/stderr never become HTML, new commands, or secret-bearing logs |
| No side effects on rejection | Invalid requests spawn no child process and modify no data |
| Sufficient audit evidence | Logs operation type, exit code, duration; never logs raw secrets/sensitive command lines |

**Do not assert only HTTP status 400/200.** An endpoint might return an error while an unintended process already ran before the check failed. Conversely, an authorized program can legitimately exit non-zero without any injection occurring.

## 3. Model of data flowing to a process sink

```mermaid
flowchart TD
    A["HTTP / queue / file metadata"] --> B["Strict type/schema validation"]
    B --> C["Authentication + resource authorization"]
    C --> D["Registry / ID -> trusted file path"]
    D --> E["Build fixed executable + argv"]
    E --> F["Process API, shell disabled"]
    F --> G["OS process under restricted identity"]
    G --> H["Bounded stdout/stderr + exit status"]
    H --> I["Typed response / safe logging"]
    A -.-> J["Raw data never forms shell source"]
    E -.-> K["Option grammar and -- semantics tested"]
    F -.-> L["Timeout, env, cwd, resource quotas"]
```

Checkpoints to test:

- **Source:** query/body/headers, uploaded filenames, message queues, database records, or third-party APIs.
- **Transformation:** URL decoding, Unicode normalization, path mapping, template interpolation, or string concatenation.
- **Sink:** `system`, `popen`, `subprocess`, `child_process`, `Runtime.exec`, `ProcessBuilder`, `exec.Command`, or custom wrappers.
- **Interpreter:** shell parser, executable's command-line parser, runtime module loader, or command wrappers.
- **Privilege:** OS user, container capabilities, filesystem/network access, and working directory.
- **Output:** exit code, stdout, stderr, generated files, network calls, or business state.

**Test at the final sink**, not just a `sanitizeInput` helper early in the flow. Data can still be decoded, concatenated, or transformed after validation.

## 4. Three bug classes commonly lumped together as "command injection"

### 4.1. Shell command injection

An application builds a string and passes it to a shell:

```python
# UNSAFE: example to catch in review/testing.
command = "some-tool --input " + raw_name
subprocess.run(command, shell=True)
```

Shells have their own language: separators, pipelines, command substitution, quotes, redirections, and expansions. If input influences **shell source**, execution is no longer confined to a "filename."

### 4.2. Argument or option injection

Bugs can occur even without a shell:

```python
# No shell used, yet raw_name may be interpreted by the tool
# as an option if the program supports it.
subprocess.run(
    ["/usr/bin/some-tool", raw_name],
    shell=False,
)
```

If `raw_name` is `--config=...` and the tool treats it as a flag, data has been elevated to control **inside the executable's parser**.

Appropriate controls depend on the tool: **value allowlists**, disallowing caller-chosen flags, using the **option terminator `--` when supported by the tool**, or passing inputs via safe paths/file descriptors. Never claim every tool honors `--`.

### 4.3. Executable/path/environment injection

A service may use an argv API properly yet let callers pick the executable, working directory, or environment:

```js
// DO NOT:
spawn(req.body.program, req.body.args, {
  env: req.body.env,
  cwd: req.body.cwd,
});
```

The issue here is **process control**, not just special characters. Tests must assert that executable, option set, `cwd`, and key environment variables come from trusted code/config.

## 5. Inventory command sinks before writing tests

You cannot test thoroughly without knowing everywhere the application spawns processes.

| Area | Example workload | Review points |
| --- | --- | --- |
| File upload | Image/PDF/AV conversion | Filename, format, tool flags, output path |
| Backup/reports | Compression, archival, exporters | Output target, archive entry paths |
| Networking | DNS lookups, diagnostics | Hostname, command options, network permissions |
| Media | ffmpeg, thumbnail generation | Input URLs, protocol/codec options |
| Build automation | Compilers, formatters | Config files, response files, include paths |
| Source control | git clone/fetch/status | Remote URLs, flags, hooks, local config |
| Printing | PDF/print jobs | Printer name, document path, custom options |
| Schedulers | Background tasks | Job payload/tenant, environment |
| Admin tooling | Shell wrappers, scripts | Caller privileges, executable identity |
| Legacy code | `system` / `exec` helpers | Hidden shell interpretation |

**Never assume a wrapper named `safeRun` is enough.** Read the actual implementation and test **what actually reaches the process API**.

If a use case only needs to read files, hash data, compress bytes, or generate thumbnails, consider a **typed library API** instead of spawning an external process. Eliminating process sinks is often simpler than defending every shell syntax permutation.

## 6. Layered testing plan

An effective strategy spans multiple layers:

1. **Static review:** spot shell string concatenation, dynamic executables, unsafe options, and temp files.
2. **Unit tests:** pass inputs to command builders and compare exact executable/`argv`/options.
3. **Process adapter tests:** spy/mock the process-invocation API to confirm `shell:false`, `cwd`, and `env`.
4. **Integration tests:** use a **benign argv-echo executable** in a sandbox to verify exact argument boundaries.
5. **E2E tests:** submit API requests and observe process behavior/resource effects.
6. **Adversarial regression:** test special-character text without destructive side effects.
7. **Operational checks:** audit process trees, exit status, timeouts, logs, cleanup, and OS permissions.
8. **Cross-platform tests:** match production OS, interpreter, quoting, and tool versions.

| Layer | What it proves | What it does not prove |
| --- | --- | --- |
| Builder unit test | Executable/args/flags obey rules | Whether OS/runtime actually separates argv |
| Mock process API | App calls the right wrapper/options | Whether shell or real binary behaves differently |
| Fake-executable integration | Argument boundaries and process invocation | All option grammar nuances of production tools |
| Real-tool lab integration | Option parsing, output, timeouts | Full production network/OS policies |
| API E2E + audit | End-to-end auth→process→output effects | Cannot exhaustively cover infinite inputs |
| Static/SAST | Known dangerous patterns | Does not prove runtime dataflow is safe |

**Never claim "immune to command injection" just because one harmless payload triggered no odd behavior.** Limit conclusions to the verified paths, sinks, and input classes.

## 7. Defining test oracles: what proves input remained data?

A **test oracle** is the observable PASS/FAIL criterion. A good oracle **does not rely on whether a harmless command printed a canary string** if stdout legitimately echoes the input itself.

Suppose a request carries:

```text
hello; echo __SAFE_CANARY_42__
```

If a tool is designed to **echo its arguments**, seeing `__SAFE_CANARY_42__` in stdout is completely normal. Thus an oracle "stdout has canary = injection" is **wrong**.

### Better oracles

- Check **number of spawned processes**: strictly one approved executable, zero stray child processes.
- Observe **executable path and argv boundaries**: the entire input string sits inside **a single argument**.
- Check structured output such as a JSON array of argv: parse and assert exact equality.
- Verify no **canary files/side effects** were created by unintended behavior inside a dedicated sandbox.
- Verify no unexpected network requests occurred.
- Check exit code, transaction/business state, and audit trail.
- For validation-rejected inputs, confirm the **process API was never called**.

### Two kinds of canary data

**Inert marker:** an arbitrary string like `__SAFE_CANARY_42__` used for data equality checks.

**Benign command-looking fixture:** a string resembling shell syntax, e.g., `hello; echo __SAFE_CANARY_42__`. Used solely to verify it remains **literal argv**, never to execute commands on a real system.

Define expected outcomes **before running the test**, rather than rationalizing PASS/FAIL after seeing a line of output.

## 8. Designing API tests: invalid inputs must not spawn processes

Suppose an endpoint accepts only server-issued upload IDs:

```json
{
  "uploadId": "up_9f0a8b7c6d5e4f32"
}
```

Assumed contract:

- `uploadId` is a 19-character string consisting of prefix `up_` and 16 lowercase hexadecimal digits.
- No raw paths, binary names, command flags, or environment variables in the request.
- Principal must be authorized to read the upload ID's file.
- Server resolves `uploadId` via registry/database to obtain a trusted file path.
- Executed tool is defined by deployment config, not user input.

### Validation does not perform shell escaping

```js
export function validateUploadId(value) {
  if (typeof value !== "string" || value.length !== 19) {
    throw new Error("INVALID_UPLOAD_ID");
  }

  const match = /^up_[0-9a-f]{16}$/.exec(value);
  if (match === null || match[0] !== value) {
    throw new Error("INVALID_UPLOAD_ID");
  }

  return value;
}
```

`match[0] === value` prevents partial matches, including cases where `$` can match before a trailing newline in certain JavaScript regex semantics.

An **ID allowlist** works because the business contract is a simple opaque ID. If an application is a search tool permitting `;`, quotes, or `<`, never strip valid text to "block injection": keep values out of command source via safe process APIs.

## 9. Node.js: building commands with fixed executable and argv

Example computing SHA-256 on Linux using GNU `sha256sum`. This is a **platform-specific illustration**; binary paths, `--`, and option syntax must be verified against the deployed tool/version.

```js
import { promisify } from "node:util";
import { execFile } from "node:child_process";

const execFileAsync = promisify(execFile);
const SHA256_BIN = "/usr/bin/sha256sum";

// Place validateUploadId from section 8 in this module
// or import it from a trusted validation module.

export function buildChecksumInvocation(
  uploadId,
  lookupAuthorizedPath
) {
  const checkedId = validateUploadId(uploadId);

  // This function must verify principal/tenant permissions at the
  // service layer and return a trusted path from the registry.
  const filePath = lookupAuthorizedPath(checkedId);
  if (typeof filePath !== "string" ||
      filePath.length === 0) {
    throw new Error("UPLOAD_NOT_ACCESSIBLE");
  }

  return Object.freeze({
    executable: SHA256_BIN,
    args: Object.freeze(["--", filePath]),
  });
}

async function runChecksum(invocation) {
  // Pass only invocations built by trusted code,
  // never raw objects from the request.
  const result = await execFileAsync(
    invocation.executable,
    invocation.args,
    {
      shell: false,
      cwd: "/srv/app",
      env: {
        LANG: "C",
        PATH: "/usr/bin:/bin",
      },
      timeout: 1500,
      maxBuffer: 8192,
      windowsHide: true,
    }
  );
  // Extract only the digest per standard GNU sha256sum format;
  // never return raw filename/stdout to the API.
  const match = /^([0-9a-f]{64}) [ *]/.exec(result.stdout);
  if (match === null) {
    throw new Error("INVALID_CHECKSUM_OUTPUT");
  }
  return match[1];
}

export async function checksumUpload(uploadId, lookupAuthorizedPath) {
  // Public API accepts only ID + trusted resolver.
  // Never expose a generic runner accepting arbitrary executables.
  return runChecksum(buildChecksumInvocation(
    uploadId, lookupAuthorizedPath
  ));
}
```

### What the example demonstrates

1. The executable is an absolute path managed by code.
2. `execFile` invokes the binary directly per Node.js semantics, without joining a shell string.
3. `args` is an array; filenames cannot inject extra arguments.
4. `--` terminates options for **GNU `sha256sum`**. It applies only if the tool supports it.
5. `filePath` comes from an **authorized lookup**, not `req.body.path`.
6. `timeout` and `maxBuffer` enforce API time/output bounds, though they are not a full sandbox.
7. `cwd` and `env` are pinned rather than unconditionally inheriting caller environment.
8. `runChecksum` is internal while `checksumUpload` always goes through the builder; never expose a generic API executing arbitrary request commands.

### Limits to enforce in production

- `lookupAuthorizedPath` must genuinely verify **ownership/tenant**, canonical paths, symlink/race conditions, and filesystem permissions; the example only sketches the contract.
- A database-resolved path is not automatically safe if users can manipulate mapping records or the filesystem.
- `execFile` timeout attempts to terminate the process, yet does not guarantee reaping the entire process tree in every scenario.
- If output can carry sensitive data, never log raw `stdout`/`stderr`; validate formats, bound lengths, and redact.
- `sha256sum` prints the filename alongside the digest; the example extracts only the 64 hex digits matching standard GNU format without returning raw stdout to HTTP. With special filenames, GNU may emit an escaped output format and this example will **fail closed**; production code needs a full parser matching the tool's contract rather than guessing format. If only a checksum is needed, consider Node's `crypto.createHash` to eliminate the external command sink altogether.
- Enforce concurrency limits, least-privilege service accounts, filesystem isolation, and resource quotas.
- `execFile` behaves differently by OS; on Windows, `.bat/.cmd` scripts have special invocation semantics and must never be user-selectable.

**Never pass a client-supplied invocation object into `runChecksum`.** The permitted flow is trusted builder → process runner, never request → runner.

## 10. Node.js unit tests: asserting executable, argv, and rejection before spawn

```js
import { describe, expect, it, vi } from "vitest";
import {
  buildChecksumInvocation,
  validateUploadId,
} from "./checksum.js";

const ID = "up_9f0a8b7c6d5e4f32";

describe("checksum invocation builder", () => {
  it("keeps executable and argv server-controlled", () => {
    const lookup = vi.fn(() => "/srv/uploads/file-01.bin");
    const command = buildChecksumInvocation(ID, lookup);

    expect(lookup).toHaveBeenCalledTimes(1);
    expect(lookup).toHaveBeenCalledWith(ID);
    expect(command.executable).toBe("/usr/bin/sha256sum");
    expect(command.args).toEqual([
      "--",
      "/srv/uploads/file-01.bin",
    ]);
  });

  it("does not call lookup when ID contains control syntax", () => {
    const lookup = vi.fn();
    const samples = [
      "up_9f0a8b7c6d5e4f32;echo",
      "up_9f0a8b7c6d5e4f32\n",
      "--help",
      "../upload",
      "up_9f0a8b7c6d5e4f32 && more",
    ];

    for (const sample of samples) {
      expect(() => buildChecksumInvocation(sample, lookup))
        .toThrow("INVALID_UPLOAD_ID");
    }
    expect(lookup).not.toHaveBeenCalled();
  });

  it("rejects raw file path from request", () => {
    expect(() => validateUploadId("/tmp/other-file"))
      .toThrow("INVALID_UPLOAD_ID");
  });
});
```

This test proves the **builder contract**, not OS process execution. Moreover, `lookupAuthorizedPath` takes no principal in the example API, so real apps must **bind principal/tenant** via a trusted context or change the signature to `lookupAuthorizedPath(principal, uploadId)` and enforce permissions in the service.

**Do not test only inputs containing `;`.** Command injection does not always rely on shell metacharacters; critical bugs can involve **option injection**, arbitrary executables, or swapped input file paths.

## 11. Integration testing argv boundaries with a harmless executable

Goal: prove input stays **intact as a single value**, without becoming shell source. Use a tiny test-owned program that prints `argv` as JSON, or in Node.js use the **Node executable itself** as the test harness.

```js
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";

const execFileAsync = promisify(execFile);

async function echoArgv(input) {
  const source = [
    "const args = process.argv.slice(1);",
    "process.stdout.write(JSON.stringify(args));",
  ].join("");

  const { stdout } = await execFileAsync(
    process.execPath,
    ["-e", source, "--", input],
    {
      shell: false,
      timeout: 1000,
      maxBuffer: 4096,
    }
  );

  return JSON.parse(stdout);
}

describe("argv boundary with a harmless executable", () => {
  it.each([
    "plain text",
    "has space and quote ' \"",
    "hello; echo __SAFE_CANARY_42__",
    "value && another-value",
    "$(marker)",
    "line1\nline2",
    "--help",
    "unicode-đơn-hàng",
  ])("passes a single string intact: %s", async (raw) => {
    const argv = await echoArgv(raw);
    expect(argv).toEqual([raw]);
  });
});
```

### Why is this test useful?

- `process.execPath` is an executable **determined by the test runner**, not HTTP input.
- `["-e", source, "--", input]` keeps `input` as a distinct argument to Node.
- Source only prints data; no `eval` runs on input.
- The test parses the JSON array of `argv` and checks exact value equality, avoiding mistaking a canary in stdout for extra command execution.
- `$(marker)` serves as **test data**; no shell runs, so no command substitution occurs.
- Inputs starting with `--help` follow **Node's** option separator `--`, preventing Node from treating them as flags.

### Limitations

This tests **Node argument boundaries**. It does not verify option parsing of `sha256sum`, `ffmpeg`, `git`, or other production tools. Tools may interpret `--`, `@response` files, config variable expansion, or special input prefixes in their own ways. Add **integration tests with real tools** inside a sandbox.

## 12. Python: `subprocess` with argv, `shell=False`, and timeout

In Python, prefer **list arguments** and `shell=False` whenever a shell is unnecessary.

```python
import os
import subprocess

SHA256_BIN = "/usr/bin/sha256sum"

def checksum_file(authorized_path: str) -> str:
    # authorized_path was resolved via upload ID and authorization,
    # not a client-supplied raw path.
    completed = subprocess.run(
        [SHA256_BIN, "--", authorized_path],
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=1.5,
        check=True,
        cwd="/srv/app",
        env={
            "LANG": "C",
            "PATH": "/usr/bin:/bin",
        },
    )
    return completed.stdout
```

**Limitations and risks:**

- `shell=False` removes a shell parser from the path, yet **does not automatically prevent option injection or file path traversal**.
- `subprocess.run(..., timeout=...)` attempts to stop this call's child process per Python semantics, yet does not prove every grandchild spawned by the executable is reaped.
- `stdout=PIPE`/`stderr=PIPE` in `run` buffers output in memory. If a tool can emit unbounded output, add output quotas/stream handling and further isolation.
- Pinning `cwd`, `env`, and tool path clarifies the environment, yet must match valid runtime config.
- `check=True` raises `CalledProcessError` on non-zero exit codes. Never echo raw exceptions, stdout, or stderr in HTTP responses.
- `authorized_path` still needs ownership, file-type, symlink, TOCTOU, and filesystem policy checks.

### Unit test at the process-call boundary

```python
import subprocess
from unittest.mock import patch, Mock
from checksum import checksum_file

def test_checksum_uses_safe_argv():
    with patch("subprocess.run") as run:
        run.return_value = Mock(stdout="ok")

        result = checksum_file("/srv/uploads/sample.bin")

        assert result == "ok"
        argv = run.call_args.args[0]
        options = run.call_args.kwargs

        assert argv == [
            "/usr/bin/sha256sum",
            "--",
            "/srv/uploads/sample.bin",
        ]
        assert options["shell"] is False
        assert options["timeout"] == 1.5
        assert options["stdin"] == subprocess.DEVNULL
```

This mock verifies only how the function invokes the process API; it does not replace real-process integration tests.

## 13. Java `ProcessBuilder`: test the command list without building shell source

`ProcessBuilder` accepts the program and arguments as a list. It is appropriate when external tools must be invoked; you still must validate inputs and understand the tool's parser.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class ChecksumCommand {
    public static ProcessBuilder builder(Path authorizedFile) {
        return new ProcessBuilder(
            "/usr/bin/sha256sum",
            "--",
            authorizedFile.toString()
        )
        .directory(new java.io.File("/srv/app"));
    }

    public static void run(Path authorizedFile)
            throws IOException, InterruptedException {
        ProcessBuilder builder = builder(authorizedFile);
        builder.environment().clear();
        builder.environment().put("LANG", "C");
        builder.environment().put("PATH", "/usr/bin:/bin");

        Process process = builder.start();
        try {
            // Timeout demo. Production must also drain bounded
            // stdout/stderr, close streams, and reap process tree.
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
                throw new IOException("PROCESS_TIMEOUT");
            }
            if (process.exitValue() != 0) {
                throw new IOException("PROCESS_FAILED");
            }
        } finally {
            process.getInputStream().close();
            process.getErrorStream().close();
            process.getOutputStream().close();
        }
    }
}
```

### Testing the builder

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

class ChecksumCommandTest {
    @Test
    void doesNotConstructShellSource() {
        ProcessBuilder builder = ChecksumCommand.builder(
            Path.of("/srv/uploads/file a; b.bin")
        );

        assertEquals(
            List.of(
                "/usr/bin/sha256sum",
                "--",
                "/srv/uploads/file a; b.bin"
            ),
            builder.command()
        );
    }
}
```

This test confirms an argument containing spaces and a semicolon **does not become a second command inside `ProcessBuilder.command()`**. It does not prove the file is valid or that the executable ran properly.

**Beware I/O deadlocks:** a process can block if stdout/stderr pipes fill up. Calling `waitFor` before draining streams in the example works only for **tools known to emit tiny output**; production code should drain streams concurrently with bounds or redirect output safely. Timeout tests must also verify cleanup when executables hang.

## 14. Go `exec.CommandContext`: cancellation and argument lists

Go's `os/exec` passes arguments directly to the executable rather than spawning a shell implicitly. `exec.CommandContext` adds context cancellation.

```go
package checksum

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func CheckFile(
    parent context.Context,
    authorizedPath string,
) (string, error) {
    ctx, cancel := context.WithTimeout(
        parent, 1500*time.Millisecond,
    )
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        authorizedPath,
    )
    cmd.Dir = "/srv/app"
    cmd.Env = []string{
        "LANG=C",
        "PATH=/usr/bin:/bin",
    }

    output, err := cmd.Output()
    if err != nil {
        if errors.Is(ctx.Err(), context.DeadlineExceeded) {
            return "", ctx.Err()
        }
        return "", err
    }

    return string(output), nil
}
```

### What to test

- `authorizedPath` remains a single argument.
- Caller context propagates so timeouts are not reset unboundedly.
- When the deadline expires, the child process is handled per Go/OS semantics; do not assume the entire process tree is dead automatically.
- Never pass a command string combining executable + user value into `exec.Command`.
- `cmd.Output()` buffers all stdout in memory; tools printing large output need bounded streaming/quotas.
- If the process creates files or makes network calls, test side effects and sandbox permissions.

**Never invoke `sh -c` or `cmd /c` solely for pipes, redirects, or wildcards.** When those operations are needed, prefer language APIs or fixed, separated pipeline stages.

## 15. Windows: `cmd.exe`, PowerShell, and quoting differing from POSIX

Windows has distinct parsing layers:

- Process creation APIs accept an executable and a command line per OS/CRT semantics.
- `cmd.exe` assigns syntax meaning to `&`, `|`, `^`, `%`, redirects, and variable expansion.
- PowerShell has its own grammar for quoting, expressions, pipelines, and interpolation.
- `.bat`/`.cmd` scripts are typically run via the command interpreter.
- Native programs can parse command lines differently, particularly around quotes and backslashes.

### Additional Windows test cases

```text
literal text with space
quote " and apostrophe '
ampersand & and pipe |
caret ^ and percent % and exclamation !
backslash \ and trailing backslash
leading hyphen - and double dash --
newline and tab (contract permitting)
unicode path and filename
.cmd / .bat filename as data, not executable
```

**Never copy POSIX quoting blindly to PowerShell/Windows.** A string escaped with `shlex.quote` for a POSIX shell is not automatically safe in `cmd.exe` or PowerShell.

### C# `ProcessStartInfo.ArgumentList`

```csharp
using System;
using System.Diagnostics;

static ProcessStartInfo BuildInfo(string authorizedPath)
{
    var info = new ProcessStartInfo
    {
        FileName = @"C:\Program Files\AppTools\checksum.exe",
        UseShellExecute = false,
        CreateNoWindow = true,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        WorkingDirectory = @"C:\ProgramData\AppWorker",
    };

    // Only when the executable actually supports "--".
    info.ArgumentList.Add("--");
    info.ArgumentList.Add(authorizedPath);
    return info;
}
```

`ArgumentList` is preferable to concatenating an `Arguments` string from input. You must still verify syntax and how the target executable parses `argv`. The tool path is illustrative, not an existing binary on every machine.

## 16. Option injection: testing leading dashes and response files

Bugs do not require a shell. If a tool treats any argument starting with `-` as an option, a user-controlled filename can alter tool behavior.

### Test cases

| Input/condition | Risk to test | Oracle |
| --- | --- | --- |
| `--help` as filename | Tool treats it as a flag | No unexpected help/flag mode triggered |
| `-o` | Output path option | Output target unchanged |
| `--config=...` | Alternate config selection | Config cannot be swapped by user |
| `@file` | Some tools read response files | Out-of-scope control files rejected |
| `-` | Some CLIs treat as stdin/stdout | No unintended stream reads |
| `file with spaces` | Mis-split arguments | Exactly one argv |
| `name;other` | Shell separator if source concatenated | No second process spawned |
| `*.txt` | Wildcard expansion | No arbitrary glob expansion |
| Filename with newline | Log/arg parsing side effect | Bounded output and exact argv |
| Path with symlink | Resolves outside directory | File ownership/containment still holds |

### Safe practices

- Never accept CLI option text from callers.
- Use server-mapped enums for fixed flags.
- Use `--` **only when docs and tests confirm the tool supports it**.
- If a tool has response-file syntax, URL schemes, filename prefixes, or nested configs, disable or isolate them.
- For user-uploaded files, assign server-generated storage names mapped by opaque ID.
- Where possible, use APIs accepting file descriptors/streams or native libraries rather than path strings.

**Passing a `shell:false` test does not prove option injection is eliminated.**

## 17. Environment, PATH, working directory, and executable hijacking

A call with a proper `argv` can still launch the wrong binary or load untrusted libraries/configs if the environment is uncontrolled.

Risk sources:

- Launching an executable via a **relative name** resolved through an untrusted `PATH`.
- `cwd` pointing to a user-writable upload directory.
- `HOME`/user profile causing the tool to load user-modifiable configs.
- Environment variables affecting plugin loaders, dynamic libraries, or executable behavior.
- Tools configured to load configs/hook files/scripts from the current directory.
- Temporary directories with predictable names or overly broad permissions.
- Containers/processes running as root/admin or with unneeded network access.

### What to assert in tests

```text
executablePath = absolute trusted binary
cwd = trusted readonly or controlled working directory
env = explicit allowlisted variables
runtimeIdentity = least-privilege service account
filesystem = permitted input/output mounts only
network = denied unless business requires
tempFiles = private directory, unique names, cleanup
```

Do not force an empty environment onto tools that require valid system variables. Build an **environment allowlist tailored to the actual executable**, test dependencies, and drop unnecessary privileges.

## 18. Path traversal, symlinks, and TOCTOU are distinct risks

When a process operates on files, IDs/filenames can be abused to access outside permitted directories. This differs from shell injection yet has similar impact if the tool reads/writes sensitive files.

### Common flaws

- Clients send `../../config` directly as a path.
- Checking `path.startsWith(base)` as raw strings without separator/canonicalization checks.
- Checking a path once before a file is swapped for a symlink prior to opening (**TOCTOU**).
- External tools following symlinks or archive entries out of bounds.
- Uploaded filenames starting with `-` interpreted as CLI flags.
- User-chosen output paths overwriting other files.

### Design approach

1. Accept **opaque file IDs** and verify principal/tenant.
2. Database/registry maps IDs to server-controlled storage objects.
3. Enforce path containment/symlink policies on both **representations and the real filesystem**.
4. Use filesystem permissions, private directories, and safe file-opening primitives where supported.
5. Process identity lacks read/write access beyond its task.
6. Separate input/output directories and disallow unneeded special files.
7. For paths containing `-`, use verified argument grammar/option terminators.
8. Test harmless canary files **outside permitted directories** inside a sandbox to verify they cannot be read or modified.

**Never rely on blocking `../` strings as a complete fix**: symlinks, normalization, and differing parsers can bypass string checks.

## 19. Creating non-destructive test canaries

To observe side effects, prepare a lab directory:

```text
sandbox/
  inputs/
    allowed.txt
  forbidden/
    sentinel.txt       # fake, non-sensitive content
  output/
  process-audit/
```

Tests can assert:

- `allowed.txt` is readable when the caller is authorized.
- `forbidden/sentinel.txt` is neither read nor modified by the process.
- No unintended canary files are created.
- No network connections occur outside the lab.
- No stray child processes are spawned.
- After timeout, no running processes or uncleaned temp files remain.

**Oracle note:** the absence of a canary file **does not strictly prove** command injection is impossible. A command might write no files, be blocked by OS permissions, or fail. Combine process audits, argv equality, and sandbox permissions for stronger evidence.

### Never use destructive payloads

There is no need to delete data, download code from the Internet, modify ACLs, or read real secrets. The goal is verifying **execution boundaries**, not causing impact. Even a failing test must be designed never to harm shared machines or data.

## 20. Testing timeouts, cancellation, and resource limits

Process injection flaws often carry **DoS** risks: inputs causing tools to hang, emit excessive output, hold file handles, or fork many processes.

| Resource | Test | What to check |
| --- | --- | --- |
| Runtime | Lab tool intentionally waits near/past budget | Timeout triggers cleanly, caller gets controlled error |
| Process tree | Lab tool spawns an allowed child | Policy-compliant cleanup when parent is canceled |
| Stdout/stderr | Lab tool emits bounded and over-threshold output | No RAM exhaustion; max bytes enforced |
| Concurrency | Multiple small requests in test lab | Queue/rate limits prevent unbounded spawning |
| File descriptors | Tool opens files/streams | Handles closed after failure |
| Temporary files | Tool writes temp output | Cleaned up/quarantined on failure |
| Network | Tool attempts outbound connection to lab endpoint | Egress policy holds |
| CPU/memory | Tool runs small test workload | OS/container resource quotas apply |
| Request cancellation | Client disconnects HTTP | No orphan workers/processes left behind |
| Retries | Tool fails deterministically | No infinite retry loops |

### Timeouts do not replace cleanup

A driver `timeout=1000` may kill the **direct child** without guaranteeing all descendants terminate on every OS. If an executable is allowed to spawn children, use process-group/job-object/container controls and test in the real environment.

If a process already produced side effects before timing out, returning an error response does not roll back its actions. Design file staging/atomic renames, idempotency, or compensation per business rules.

## 21. Least privilege is part of the test outcome

Process execution is safer when its OS account has minimal permissions:

- Never run as root/Administrator unnecessarily.
- Read only approved input files.
- Write only to a dedicated output directory.
- Cannot modify executables, scripts, or trusted configs.
- Cannot read other services' secrets/configs.
- No network access if the task does not require it.
- Cap process counts, CPU, memory, disk, and time.
- Cannot escalate privileges via container privileges or host mounts.

### Negative permission tests

Inside a sandbox with synthetic fixtures:

1. Process tries reading inside allowed directory → succeeds.
2. Process tries accessing sentinel in forbidden area → denied.
3. Process tries writing output outside permitted area → denied.
4. Process tries using network when forbidden by policy → fails to connect.
5. Process cannot overwrite its own binary/config.
6. Another tenant's upload ID is rejected by the service **before spawn**.

A filesystem policy test can execute a simple permission-probing test binary rather than trying shell exploits. **Never test against production secrets or filesystems.**

## 22. Code review: patterns requiring immediate investigation

### Python

```python
# Pattern requiring careful review:
os.system("tool " + raw)
subprocess.run("tool " + raw, shell=True)

# Better if tool is fixed and argv is controlled:
subprocess.run(
    ["/usr/bin/tool", "--", authorized_path],
    shell=False,
)
```

### Node.js

```js
// Pattern requiring review:
exec("tool " + rawInput);

// Preferred structure when appropriate:
execFile("/usr/bin/tool", ["--", authorizedPath], {
  shell: false,
});
```

### Java

```java
// Needs review: invoking shell and concatenating raw input.
new ProcessBuilder(
    "/bin/sh", "-c", "tool " + rawInput
);

// Better: separate argv, fixed executable.
new ProcessBuilder(
    "/usr/bin/tool", "--", authorizedPath
);
```

### Go

```go
// Needs review:
exec.Command("sh", "-c", "tool "+raw)

// Better:
exec.Command("/usr/bin/tool", "--", authorizedPath)
```

**Even the "better" patterns still need tests for option grammar, path ownership, tool behavior, environment, and privileges.** `--` in these examples applies only to CLIs supporting it.

### Beware helper wrappers

Functions named `runCommand`, `runScript`, or `execute` can hide `shell:true` or inject extra flags. When static review locates a command sink, trace the call graph down to the actual OS process API—never stop at a helper name or `safe` comment.

## 23. Test strings to include in regression suites

No destructive payloads are needed. Use fixtures as **literal values**, observing exact arguments and zero stray processes.

| Category | Representative string | Goal |
| --- | --- | --- |
| Normal | `report.txt` | Baseline success |
| Whitespace | `file with spaces.txt` | No argument splitting |
| Quotes | `item"quote'.txt` | Does not break quoting |
| POSIX separator | `x; echo __SAFE_CANARY__` | Does not become shell source |
| Boolean connector | `a && b` | Does not chain a second command |
| Pipeline marker | `a | b` | Does not create a pipeline |
| Substitution marker | `$(marker)` | Not interpreted by shell |
| Backtick text | Text containing literal backtick | No source execution |
| Newline/tab | `line1\nline2` | Explicit contract/argv/log behavior |
| Leading hyphen | `--help` | Does not become CLI option |
| Single hyphen | `-` | Does not mean stdin unless policy permits |
| At prefix | `@config` | Does not load response file if tool supports it |
| Glob marker | `*.txt` | No unintended shell wildcard expansion |
| Unicode | `đơn-hàng-測試` | Proper encoding/normalization |
| Windows chars | `a & b ^ c % d ! e` | Never reaches cmd parser |
| File traversal | `../outside` | Cannot cross resource boundaries |
| Percent encoding | `%2F`, `%252F` | Not double-decoded outside policy |
| Empty/null | `""`, `null` | Rejected or handled per contract |
| Oversize | String exceeding max | Rejected before spawn |
| NUL | Embedded NUL | Controlled rejection by API/validator |
| Multiple inputs | Oversized array of items | Bounded processes and concurrency |

**Do not apply this table as a blacklist across all free text.** If a product allows users to type shell syntax in **course content**, the app must still save and render it as data. Tests verify it never becomes an executed command, not by banning valid user text.

## 24. E2E test: verifying zero abnormal side effects

An E2E test can include:

1. Provision an isolated test environment, fixtures, and least-privilege service account.
2. Enable process audit/eBPF/OS event monitoring as supported, with privacy controls.
3. Send a valid request; verify exactly one approved operation runs.
4. Send an out-of-contract ID; verify appropriate response and **no process spawned**.
5. Send shell-syntax-like text in a free-text field; verify it stays data.
6. Test path/option-like strings per contract; if rejected, verify rejection happens before spawn.
7. Compare executable path, argv, and process tree against the allowlist.
8. Verify out-of-scope files/network remain untouched.
9. Induce a timeout with a **harmless lab tool**; verify cleanup, response, and logs.
10. Verify stdout/stderr are not echoed dangerously into HTML/JSON errors.
11. Compare behavior on an OS/tool version matching production.
12. Record evidence and reset the sandbox after tests.

### Audit-driven assertions

```text
Expected:
  executable = "/usr/bin/sha256sum"
  arguments  = ["--", "/srv/uploads/fixture.bin"]
  processCount = 1
  shellSpawned = false
  unexpectedChildren = 0
  forbiddenFileAccess = 0
  externalNetworkConnections = 0
  exitStatus = 0
  timeout = false

Actual:
  collected from adapter logs + OS audit in test env
```

**Never rely on "nothing appeared in stderr" to prove no injection occurred.** An unintended command can run silently without printing output.

## 25. Test coverage matrix across sources, sinks, and platforms

| Case | Unit | Integration | E2E/OS audit |
| --- | --- | --- | --- |
| Fixed executable | Assert builder | Spawn stub | Process image/path |
| Separated `argv` | Assert array | Echo argv | Process event args |
| Shell disabled | Inspect options | Test benign syntax | No shell child |
| Leading dash | Field validation | Tool option test | No behavior drift |
| Response file `@` | Input policy | CLI-specific test | File access audit |
| Raw file path | Reject before lookup | Authorized registry | Filesystem containment |
| Symlink race | N/A | Controlled filesystem | OS-level checks |
| User-controlled environment | Assert env | Inject fake env in lab | Env/config isolation |
| stdout limit | Assert config | Verbose stub | Memory/latency |
| Timeout | Assert budget | Slow stub | No orphan child |
| Cancellation | Control context | Cancel process | Process tree cleanup |
| Negative authorization | Service test | API + fake file | No unauthorized access |
| Windows quoting | OS-specific builder | Native executable | Windows process events |
| POSIX quotes/metacharacters | Builder test | Echo argv | No extra process |
| Log redaction | Serializer test | Error pipeline | SIEM/viewer |
| High concurrency | Limits test | Load sandbox | Resource quotas |

**Passing unit tests are necessary but insufficient.** A driver or tool version upgrade can change argument parsers, flags, or child process behavior even when the command builder emits the exact same array.

## 26. CI/CD: running safe tests and catching regressions

### Suggested pipeline

```mermaid
flowchart TD
    A["PR / commit"] --> B["Static review + SAST checks"]
    B --> C["Unit tests: command builders"]
    C --> D["Integration: argv echo fixture"]
    D --> E["Integration: real tool in isolated sandbox"]
    E --> F["Negative auth + timeout tests"]
    F --> G["Deployment canary + telemetry"]
    G --> H["Periodic OS-specific security regression"]
```

### Necessary guards

- Test jobs use **non-production credentials**, ephemeral workspaces, and dummy data.
- Binary fixtures and tool versions are pinned/recorded to prevent drift.
- Do not grant root/admin to CI jobs unnecessarily.
- Tests fail fast when executable/OS differs from expectation, never silently falling back to a shell.
- Enforce timeouts and maximum process counts on the test runner.
- Never run scanners with destructive payloads or unrestricted network access.
- Scrub secrets from artifact logs and set proper retention.
- Test on the exact OS/architectures supported by the product.
- If CI lacks the exact production environment, document the **coverage gap** instead of claiming cross-platform verification.
- Test permission policies under production-like mounts/ACLs where feasible.

### Dependency upgrade regressions

Whenever `ffmpeg`, `git`, `tar`, converters, Node/Python/Java/Go runtimes, or container base images change versions, re-test **option parsing, environment semantics, default configs, process trees, and timeouts**. A syntactically safe process API call can still be affected by **new behavior in the target executable**.

## 27. False positives and false negatives in command execution tests

### False positives

A test may mistakenly report injection when:

- A legitimate tool echoes a raw string containing `echo` or a canary.
- An expected child process is spawned by the tool by design.
- A non-zero exit code occurs due to a missing file, not injection.
- An argument with `;` remained intact while the test merely scanned for special characters.
- Antivirus/endpoint protection blocks the process in the lab.

### False negatives

Tests can miss vulnerabilities when:

- Only testing a single metacharacter string.
- Mocking `spawn` to always succeed without calling a real process API.
- Skipping option injection checks (leading `-`, `@file`).
- Using fixtures incompatible with the real OS shell.
- Ignoring cwd/PATH/env, symlinks, output paths, or tenant permissions.
- Failing to observe the process tree or filesystem side effects.
- Skipping timeout and cleanup checks.
- Checking only HTTP responses without checking origin side effects.
- A decode/normalize step actually runs **after** validation.

**Adding more payloads does not automatically improve quality.** Expand coverage across **parsers, transformations, sinks, environments, and side effects**, rather than firing thousands of strings without clear oracles.

## 28. Handling a test failure and prioritizing fixes

Suppose a test reveals user values are concatenated into shell source. Remediation workflow:

1. **Isolate with evidence:** where are the command builder and process API invoked?
2. **Clarify the business contract:** do users only select data, or must they genuinely supply a command language?
3. **Eliminate the shell:** replace with a fixed executable + argument list whenever a shell is unneeded.
4. **Restrict options:** allowlist flags; never accept arbitrary CLI arguments.
5. **Control resources:** registry IDs, owner/tenant auth, path-safe storage.
6. **Drop privileges:** service identity/container/network/filesystem quotas.
7. **Add tests:** both for the specific root cause and similar context variants.
8. **Check output:** never reflect stderr/command lines containing user input or secrets.
9. **Assess prior impact:** check logs/process events for signs of past exploitation.
10. **Release with regression/observability:** monitor error rates, performance, and legitimate functionality.

**Never "fix" a shell string by stripping `;` or `&` and keeping the shell.** Shell grammars are complex and OS-dependent; the durable solution is keeping input out of command source altogether.

## 29. Common misconceptions

- **"Not invoking a shell makes it 100% safe."** Executables still parse arguments/options, configs, and paths.
- **"`shell:false` means all argv entries are treated as plain text."** An argument can still be parsed as a flag by the target program.
- **"Properly escaping quotes eliminates command injection."** Shell grammars, OSes, and tools vary; eliminating shell source is far safer.
- **"Only need to test `;`."** Option injection, PATH, symlinks, and environment matter just as much.
- **"Seeing the canary in stdout proves a command executed."** The tool might simply be echoing its input.
- **"No output proves no unintended command ran."** Processes can execute silently.
- **"Passing mock process tests is enough for production."** Real process integration and OS audits within scope are needed.
- **"Filenames starting with `-` are always data."** Many CLIs treat them as options.
- **"Every executable supports `--`."** Test each specific tool's grammar.
- **"A regex blocking dangerous characters is enough."** Fails on dynamic executables and differing parsers.
- **"Paths are trusted because they come from the database."** Mapping, ownership, symlinks, and races still need control.
- **"`PATH` doesn't matter when argv is right."** Executable resolution, loaders, and configs can still be hijacked.
- **"Windows and Linux quote the same way."** `cmd.exe`/PowerShell/CRT differ from POSIX shells.
- **"Timeouts definitely reap the entire process tree."** They may kill only the direct child.
- **"Read-only tools cannot do harm."** They can still read secrets, burn CPU, exhaust file handles, or touch the network.
- **"HTTP 400 proves no side effects occurred."** A process may have run before validation rejected.
- **"More payloads guarantee detection."** Oracles and boundary coverage matter more than quantity.
- **"Process builder unit tests prove the OS won't spawn a shell."** Real process tests and audits are needed.
- **"One command execution test covers SQL/NoSQL injection."** Every sink has its own parser and protections.
- **"Echoing stderr when a tool fails is harmless debugging."** Can leak paths, tokens, or cause log/HTML injection.
- **"Using an absolute executable path is sufficient."** Flags, env, cwd, permissions, and I/O remain critical.
- **"No need to re-test when upgrading a tool."** Option grammar and default configs can change.

## 30. Implementation checklist: Command execution test

1. Have all places where the application launches executables/scripts/processes been inventoried?
2. Are untrusted sources identified for every argument, filename, option, and environment variable?
3. Are `system`/`exec` calls with user-concatenated shell strings avoided?
4. Where feasible, have external tools been replaced with typed library APIs?
5. Do executables use fixed absolute paths or trusted registries, never client selection?
6. Is `argv` constructed as an array/`ArgumentList` rather than a concatenated source string?
7. Is the `--` option terminator understood and tested for **each specific executable**?
8. Are arbitrary flags, response files, and tool-specific prefix semantics blocked?
9. Is valid free-text input kept as literal data rather than wrongly blacklisted?
10. Do opaque IDs enforce full-match grammars and length bounds?
11. Are resource IDs verified for principal/tenant ownership before process spawn?
12. Do path mappings defend against traversal, canonicalization, symlinks, and TOCTOU per threat model?
13. Are output paths/temp directories chosen by the app with restricted permissions?
14. Do `cwd`, `PATH`, `HOME`, locale, and environment follow a trusted policy?
15. Does the runtime identity have least privilege, container/file/network isolation, and quotas?
16. Do unit tests assert exact executable/argv, rejection before spawn, and input non-mutation?
17. Do tests use a harmless argv-echo executable to verify argument boundaries?
18. Are POSIX and Windows metacharacters tested **as data**, without running destructive payloads?
19. Are leading hyphens, single hyphens, and `@response` semantics tested against real tools?
20. Are empty/null/oversize, Unicode, newline, NUL, and percent decoding tested per contract?
21. Do integration tests run in a sandbox with dummy files and verify side effects?
22. Are process trees, files, networks, and exit status monitored beyond HTTP responses?
23. Do timeouts/cancellations ensure cleanup on the actual tool/OS?
24. Do stdout/stderr enforce max bytes, safe parsing, and no raw echoing to HTML/logs?
25. Are concurrency/process-count limits and resource-exhaustion defenses enforced?
26. Do negative permission tests confirm out-of-scope files and network cannot be accessed?
27. Do tests run on the right OS/tool version rather than extrapolating from mocks or other OSes?
28. Does CI use non-production credentials, tool pinning, deterministic fixtures, and redacted logs?
29. Does the regression matrix re-run when tools/runtimes/libraries change?
30. When a test fails, does the workflow prioritize **eliminating shells/restricting argv and privileges** instead of blacklisting characters?

**Core principle:** **Command execution testing does not merely check whether an input with shell characters throws an error; it must prove that executable, arguments, privileges, environment, and side effects all stay within a controlled contract.** Keep untrusted data out of shell source, use fixed executables and argument arrays, verify option grammar/paths/authorization, enforce resource limits, and test across layers with **harmless canaries, process audits, and isolated sandboxes**. A PASS result is meaningful only with **explicit oracles and documented coverage**, never merely when one payload left no obvious trace.
