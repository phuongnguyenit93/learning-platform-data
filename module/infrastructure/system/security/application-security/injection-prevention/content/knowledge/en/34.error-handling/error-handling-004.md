# Do Not Expose Command Output: Protecting stdout, stderr, and Process Errors From Data Leaks

## Learning Objectives

After completing this lesson, learners can:

1. Explain what **command output** includes, distinguishing stdout, stderr, exit status, exceptions, traces, file artifacts, and process side effects.
2. Understand why returning the output of an OS command in an **HTTP response, GraphQL error, log, dashboard, telemetry, or UI notification** can cause secret leaks.
3. Distinguish **preventing OS command injection** from **not exposing command output**: two complementary controls that do not replace one another.
4. Design a stable **public error contract** with generic messages, error codes, and correlation IDs instead of reflecting raw stderr/stdout.
5. Use process-invocation APIs with **controlled executables/arguments**, avoiding a shell when unnecessary, with timeouts, minimal environments, and stdout/stderr scoped to business needs.
6. Avoid the misconception that **not returning output to the client** means secrets are safe: logs, traces, CI artifacts, crash reports, and files are also leak channels.
7. Apply **structured logging, field allowlists, bounded redaction, least privilege, retention, and access control** for operational data.
8. Design a service that returns only **parsed/validated business results**, without returning any raw output or diagnostics from child processes.
9. Recognize secondary impacts such as **log forging, ANSI terminal escapes, XSS when displaying output, prompt injection when passing output to an LLM**, secret exposure, and resource exhaustion.
10. Write unit/integration tests verifying **no secrets, arguments, stderr, or internal traces appear in responses, public logs, or events** when a command succeeds, fails, times out, or is denied.

## 1. What Does "Do Not Expose Command Output" Mean?

In a web application, worker, or API, the backend sometimes has to run an **operating system program**: converting files, generating thumbnails, checking formats, invoking a reporting tool, or executing a controlled utility. That program can emit information through several channels.

**Do not expose command output** is the principle of not sending raw information from a command—especially **stdout, stderr, and diagnostic messages**—to recipients or systems that lack authorization and do not need it. When a result is needed, the application must transform the output into **business data with a clear schema, scope, and permissions**.

Dangerous flow example:

```text
HTTP request
  -> service runs an OS command
  -> command fails and returns stderr
  -> service sends raw stderr in HTTP 500 body
  -> client sees internal paths, secrets, arguments, system details
```

Proper defense:

```text
HTTP request
  -> parse/validate + authorize
  -> use safe process API with fixed argv/timeout/env
  -> observe exit code + output constrained to contract
  -> map errors to a generic public error code
  -> record minimal structured telemetry in an ACL-protected channel
  -> client receives only disclosable results/reasons
```

This principle **does not require forbidding all information related to a command**. If the business feature lets a user download a report or check job status, **validated and authorized results** can be provided instead of raw operating system diagnostics.

## 2. Why Does This Topic Belong in Error Handling for Injection Prevention?

When untrusted data alters a **command, parameter, or execution syntax**, the system can suffer **OS command injection** or **argument injection**. Yet even when a command is invoked safely, the **error-handling path** can still become an information disclosure channel.

A typical mistake:

```python
# UNSAFE: concatenating data into a shell command and returning raw errors.
import subprocess

def convert_file(user_filename: str):
    command = "converter --input " + user_filename
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return {"error": result.stderr}  # Leaks diagnostics.
    return {"output": result.stdout}
```

This snippet has **at least two independent flaws**:

1. Input can affect shell syntax because of `shell=True` and raw string concatenation.
2. Even without command injection, raw `stdout`/`stderr` can contain paths, runtime details, private data, utility messages, or file contents.

**Hiding output does not fix command injection.** A controlled command can still **write/delete files, make outbound network requests, modify data, or establish persistence** without echoing results back over HTTP.

**Preventing command injection does not automatically solve output exposure.** A program invoked with fixed `argv` can still print credentials, config, PII, or system information to stderr.

## 3. Threat Model: Who Controls It, Who Reads It, and Where Are the Secrets?

Before fixing an execution flow, identify:

- **Input sources:** HTTP form/body/query, filename, CLI option, DB blob, URL, queue payload, uploaded file, webhook, or output from another tool.
- **Authorized actors:** regular user, tenant admin, support operator, developer, service account, CI worker.
- **Command:** utility with a specific executable path, arguments, working directory, environment, and filesystem/network permissions.
- **Outputs:** stdout, stderr, exit code, temp files, output artifacts, exceptions, stack traces, progress callbacks, logs, and traces.
- **Consumers:** client browser, downstream API, log aggregator, dashboard, third-party error tracker, customer support, automation, or LLM.
- **Sensitive assets:** access tokens, passwords, private keys, connection strings, internal hostnames, file paths, customer records, environment variables, command arguments, database identifiers.
- **Tenant boundaries:** does the command process artifacts from tenant A and tenant B within the same worker/process?
- **Impacts:** confidentiality leak, privilege escalation, information gathering, stored log injection, DoS, unintended file/network side effects.

A command running with high privileges can print vast amounts of data that a user authorized for **only a small feature** must not see.

**Never assume output is "only for debugging" and therefore harmless.** When debug mode is enabled in production or a stack trace is returned in an error API, debug output remains a security boundary.

## 4. Different Output Channels

| Channel | Normal Role | Exposure Risk |
| --- | --- | --- |
| **stdout** | Process data/progress results | Secrets, records, file contents, query results |
| **stderr** | Errors/warnings/diagnostics | Full command line, paths, config, PII, exceptions |
| **Exit code** | Success/failure per tool contract | Side channel for existence/permissions/state |
| **Exception object** | Error representation in child-process runtime | Contains `cmd`, `stdout`, `stderr`, paths, errno |
| **Stack trace** | Debug flow/internal call chain | Code paths, versions, object IDs, parameters |
| **Temporary files** | Intermediate files/output artifacts | Data persists after failure, wrong permissions, cross-tenant reuse |
| **Files written by command** | Result files, reports, caches | Stores data at locations outside policy |
| **Logs/telemetry** | Operational observability | Raw output sent to third-party systems |
| **Progress callbacks** | Status updates for user | Tool progress lines may contain filenames/secrets |
| **Process tree/child jobs** | Subprocesses | Output and side effects outside the command wrapper |
| **Traces/metrics** | APM spans, labels, tags | Arguments or output recorded as trace attributes |

A `returncode != 0` does not imply `stderr` is safe to output to the client. Conversely, a process returning `0` can still print warnings containing sensitive or attacker-controlled data.

**Clearly distinguish which output is a business result and which is an implementation diagnostic.** Do not use `stderr` as a product message by default.

## 5. What Data Commonly Leaks Into stderr Accidentally?

Many utilities print diagnostics intended for operators:

```text
Cannot open /srv/customers/tenant-a/invoice-2026.pdf
Failed to connect to db.internal.example:5432
Usage: tool --input PATH --output PATH [flags]
Command failed with option --token=[REDACTED-IN-REAL-LOG]
Unexpected format at /tmp/uploads/9a2b.../source.xml
```

These strings are **illustrative examples of sensitive content**, not standard messages from every tool. Real output can disclose:

- Absolute filesystem paths, usernames, home directories, and container mount names.
- Secrets passed via arguments or environment, especially when a tool logs its full invocation.
- File contents/snippets of uploaded data.
- DB names, internal services, endpoints, hosts, ports, and proxy settings.
- Dependency/version details useful for reconnaissance.
- Tenant identifiers or record keys.
- Tracebacks and command invocation paths.
- Stdout content redirected to stderr by a wrapper upon failure.

An attacker can **deliberately trigger command failures** using malformed files, boundary parameters, or error-inducing content to harvest diagnostics. Therefore, error handling must be safe **precisely when the tool fails**, not only on the success path.

## 6. Anti-Patterns in HTTP Handlers

The following patterns frequently leak command output:

```javascript
// UNSAFE: reflecting raw stdout/stderr into public response.
res.status(500).json({
  error: error.message,
  detail: error.stderr,
  output: error.stdout,
  command: error.cmd,
  stack: error.stack,
});
```

```python
# UNSAFE: process output becomes HTTP response.
return {
    "ok": False,
    "details": completed.stderr.decode("utf-8", errors="replace"),
    "stdout": completed.stdout.decode("utf-8", errors="replace"),
}
```

```text
Untrusted request
  -> helper raises exception
  -> global error middleware serializes entire exception object
  -> browser/API caller receives args, stderr, stack, and internal paths
```

Even strings like `str(exception)` or `error.message` can contain text produced by a child process. **There is no general rule that an exception's message is always safe to publish.**

The solution is to **map errors to a public error code list** and keep diagnostics in a restricted, data-minimized internal channel.

## 7. Designing Public Errors: Stable Codes, Minimal Messages

An API can define public errors:

| Error Code | Example HTTP Status | What the Client Is Allowed to Know |
| --- | ---: | --- |
| `INVALID_INPUT` | 400 | Input format is not supported |
| `UNAUTHORIZED` | 401 | Authentication required |
| `FORBIDDEN` | 403 | Not permitted to use feature/resource |
| `NOT_FOUND` | 404 | Resource not found per policy |
| `PROCESSING_FAILED` | 422 or 500 depending on contract | Could not process file |
| `PROCESSING_TIMEOUT` | 503/504 depending on layer | Processing exceeded limit |
| `RESOURCE_LIMIT` | 413/429/422 depending on contract | Size or quota exceeded limit |
| `INTERNAL_ERROR` | 500 | A processing error occurred |

These status codes are **illustrative suggestions only** and must align with specific API/transport semantics. In particular, never return `FORBIDDEN` with internal details that let a user infer the existence of objects they are not authorized to know about.

A stable response:

```json
{
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Could not process the submitted file.",
    "requestId": "req-9e3a"
  }
}
```

**There is no** `stderr`, raw command line, stack trace, or output artifact path in the response. `requestId` is a server-generated identifier that can be used to look up internal audit records.

Do not let clients set an uncontrolled `requestId` and use it as authorization to access logs or metadata.

## 8. Classifying Errors Without Reading or Exposing stderr

An application can classify errors using **structured information controlled by the application itself**:

- File body fails schema/type/size policy → `INVALID_INPUT`.
- Caller lacks permission for the action → `FORBIDDEN`.
- Child exit code non-zero → `PROCESSING_FAILED`.
- Deadline exceeded → `PROCESSING_TIMEOUT`.
- OS cannot spawn process → `INTERNAL_ERROR`.
- Resource quota exceeded → `RESOURCE_LIMIT`.
- Output business data fails schema → `PROCESSING_FAILED`.

If the tool has **documented machine-readable exit codes** or a JSON result contract, the server can map certain codes to specific public errors after reviewing permissions and side channels. **Do not classify errors by printing full stderr to the API or running brittle regexes over diagnostic text.**

A public error should help the client decide whether to fix input, retry, or contact support—**not disclose unauthorized details about the execution environment**.

## 9. Best Option When Output Is Unneeded: Do Not Capture Output

If the service only needs to know whether a job completed, **do not capture stdout/stderr**.

Python example: the utility is invoked with a **fixed executable and controlled arguments**, and output is discarded at the process boundary:

```python
import subprocess
from enum import Enum


class JobOutcome(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


def run_fixed_housekeeping() -> JobOutcome:
    # Fixed binary/path controlled by deployment.
    argv = ["/usr/local/bin/safe-housekeeping", "--mode", "verify"]

    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=5,
            shell=False,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        )
    except subprocess.TimeoutExpired:
        return JobOutcome.TIMED_OUT
    except OSError:
        return JobOutcome.FAILED

    return (
        JobOutcome.COMPLETED
        if completed.returncode == 0
        else JobOutcome.FAILED
    )
```

**This is a skeleton for a hypothetical controlled command**, not an invitation to run arbitrary executables:

- `stdout=DEVNULL` and `stderr=DEVNULL` avoid capturing output into the application or sending it to clients.
- `stdin=DEVNULL` prevents the command from reading unexpected input from the parent process.
- `shell=False` avoids invoking a shell to interpret a command string.
- `argv` is fixed; no user-controlled options or executable.
- `timeout` mitigates certain hang scenarios; child processes/OS side effects may need separate cancellation and process-tree control.
- Minimal `env` reduces leaking secrets from the environment, though it must fit the actual executable and runtime.
- Exceptions are **classified**, without exposing `str(exc)`.

**Caveat:** Suppressing stdout/stderr on this process does not prevent the tool from **writing files directly, logging to the journal, making network calls, or spawning child processes with their own output/side effects**. Command selection and runtime privileges remain critical.

## 10. When Only Business Results Are Needed: Output Must Have a Schema

There are cases where a tool must emit data for the service to consume. For example, a trusted utility outputs **image dimensions** in JSON:

```json
{
  "width": 1280,
  "height": 720
}
```

The application should:

1. Run a **fixed utility, with allowlisted arguments and paths**.
2. Limit execution time, memory, output bytes, and concurrency.
3. Capture only the necessary stream; never merge stderr into business data.
4. Parse output against a **strict schema**, rejecting unexpected fields, types, or ranges.
5. Return only validated business results: `width` and `height`.
6. Never return raw text, warnings, or the command invocation.
7. Do not log raw stdout under the excuse of "helpful debugging".
8. Process only files that the principal/tenant is authorized to access.

Good flow:

```text
Trusted image inspector stdout (untrusted-as-data)
  -> bytes cap
  -> JSON parser
  -> strict schema: width/height integer range
  -> typed DTO
  -> authorized API response
```

Output from a binary **does not automatically gain authority to alter policy**. If a response is later passed into a prompt or template, it remains **untrusted data** at that boundary.

## 11. Stdout and stderr: Keep Them Separate to Avoid Mixing Data With Diagnostics

Many process wrappers offer an option to **merge stderr into stdout**. That is convenient interactively but dangerous for machine-readable protocols:

```python
# Unsuitable for a JSON-only stdout protocol:
# stderr=subprocess.STDOUT
```

If stderr is merged into stdout, a warning or error banner can:

- Cause JSON parsing to fail.
- Accidentally be forwarded as part of the result.
- Be saved into a file/dataset that users download.
- Be processed as commands/HTML when passed to another sink.
- Cause output resource exhaustion.

**Prefer an explicit contract:** stdout is the defined business protocol, and stderr is internal diagnostics never broadcast publicly. For tools lacking this separation, build a wrapper/adapter and constrain output to the contract.

If business requirements call for streaming terminal logs to **authorized operators**, that is a separate feature requiring ACLs, filtering, terminal safety, and quotas—never reuse raw stdout from a public API.

## 12. Why `capture_output=True` or `exec`-Style Buffering Needs Caps

Some APIs are very convenient:

```python
subprocess.run(argv, capture_output=True, text=True)
```

or in Node:

```javascript
execFile(file, args, callback);
```

However, **buffering into memory** can be abused to cause **resource exhaustion** if the tool prints huge amounts of data, especially when client input triggers a loop or large record dump.

Distinguish two concerns:

- **Confidentiality:** does output reach HTTP responses, logs, or traces?
- **Availability:** does the process wrapper buffer without bounds or leave a child hanging?

If output is known to be short by protocol, buffered capture with **`maxBuffer`/timeout** and a strict schema can be used. For output without reliable bounds, use **streaming limiters, bounded files/storage, and process termination** on quota breach rather than assuming `subprocess.run(capture_output=True)` "won't be large."

**Do not use `stdout=subprocess.PIPE` and read unboundedly** merely because you do not intend to return the content to the client. Capturing itself is data processing and resource consumption.

## 13. Node.js: `execFile` With `timeout`/`maxBuffer` and No Raw Diagnostics

Example of a service using a controlled internal tool to read **image metadata**. The example assumes the tool supports `--json` and `--` (end of options); verify the **actual executable's documentation** before applying.

```javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const INSPECTOR = "/opt/app/bin/inspect-image";

class ProcessingFailed extends Error {
  constructor(code = "PROCESSING_FAILED") {
    super(code);
    this.name = "ProcessingFailed";
    this.publicCode = code;
  }
}

async function inspectAuthorizedImage(approvedAbsolutePath) {
  // approvedAbsolutePath was already resolved/authorized in another layer.
  // Do not accept raw req.body.path here.

  let stdout;
  try {
    const result = await execFileAsync(
      INSPECTOR,
      ["--json", "--", approvedAbsolutePath],
      {
        shell: false,
        timeout: 5000,
        maxBuffer: 8192,
        encoding: "utf8",
        windowsHide: true,
        env: {
          PATH: "/usr/bin:/bin",
          LANG: "C",
        },
        cwd: "/opt/app",
      }
    );
    stdout = result.stdout;
    // result.stderr MUST NOT be exposed publicly.
  } catch (_error) {
    // Do not read _error.message, _error.stdout, _error.stderr, _error.cmd.
    throw new ProcessingFailed();
  }

  let obj;
  try {
    obj = JSON.parse(stdout);
  } catch {
    throw new ProcessingFailed();
  }

  if (obj === null || typeof obj !== "object" ||
      Array.isArray(obj) ||
      Object.keys(obj).some(
        (key) => !["width", "height"].includes(key)
      ) ||
      !Number.isSafeInteger(obj.width) ||
      !Number.isSafeInteger(obj.height) ||
      obj.width < 1 || obj.width > 100000 ||
      obj.height < 1 || obj.height > 100000) {
    throw new ProcessingFailed();
  }

  return {
    width: obj.width,
    height: obj.height,
  };
}
```

**Why is this approach beneficial?**

- `execFile` does not require a shell by default; `shell: false` is declared explicitly for clarity.
- The executable and option names are fixed by the server; the path must be an **authorized artifact**, not an uncontrolled raw string.
- `maxBuffer` limits buffered stdout/stderr; if exceeded, `execFile` errors and handles the process per library behavior.
- `timeout` limits wait time.
- The result is parsed into a DTO with **two allowlisted integer fields**.
- Exceptions and raw stdout/stderr are **not** included in public responses.

**Important caveat:** `execFile` callback/error objects can still contain stdout/stderr or command details. Do not let global middleware or logging automatically serialize them. `timeout` and `maxBuffer` **do not automatically manage all child processes** or file/network side effects; process isolation and runtime limits are still needed.

`ProcessingFailed` errors should be mapped by API middleware to a stable public response. Never assume every property on `Error` is safe to serialize to JSON.

## 14. Python `asyncio`: Streaming stdout With Hard Limits

When an output protocol must be read without unbounded buffering, Python can read in chunks. This example targets Python with `asyncio.timeout` (Python 3.11+) and assumes a **server-controlled executable**:

```python
import asyncio
import json

MAX_OUTPUT_BYTES = 8192


class ProcessingFailed(Exception):
    pass


async def read_bounded_tool_output(approved_path: str) -> dict:
    # approved_path was already authorized and normalized in another layer.
    process = await asyncio.create_subprocess_exec(
        "/opt/app/bin/inspect-image",
        "--json",
        "--",
        approved_path,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        cwd="/opt/app",
    )

    chunks = []
    total = 0
    try:
        async with asyncio.timeout(5):
            while True:
                piece = await process.stdout.read(1024)
                if not piece:
                    break

                total += len(piece)
                if total > MAX_OUTPUT_BYTES:
                    raise ProcessingFailed("output_limit")

                chunks.append(piece)

            code = await process.wait()

        if code != 0:
            raise ProcessingFailed("tool_failed")

        obj = json.loads(b"".join(chunks).decode("utf-8"))
        if (
            type(obj) is not dict
            or set(obj) != {"width", "height"}
            or type(obj["width"]) is not int
            or type(obj["height"]) is not int
            or not 1 <= obj["width"] <= 100000
            or not 1 <= obj["height"] <= 100000
        ):
            raise ProcessingFailed("invalid_output")

        return {"width": obj["width"], "height": obj["height"]}
    except (TimeoutError, ValueError, UnicodeError) as exc:
        raise ProcessingFailed("tool_failed") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
```

Here `stdout` is read in blocks under a **byte budget**. On timeout or size overflow, the code terminates the process in the cleanup path. `stderr` is discarded so it cannot accidentally enter the data protocol.

**Implementation limitations:** This is a readable example, not a universal process supervisor. It does not kill the entire descendant process tree on every OS; coroutine cancellation, pipe handles, process groups, OS-specific termination, startup timeouts, file permissions, and child outputs must be handled in production. A custom tool may still write logs/files outside stdout/stderr.

For large-scale applications, consider a job runner/container with **CPU/RAM/disk/egress quotas** and a clear contract, rather than relying on a Python helper as a complete sandbox.

## 15. Exceptions Can Contain stdout, stderr, argv, and Paths

In Python, `subprocess.run(..., check=True, capture_output=True)` can raise `CalledProcessError`; this exception carries metadata such as `cmd`, `returncode`, `output`/`stdout`, and `stderr` depending on how it was invoked.

Leaky pattern:

```python
try:
    subprocess.run(argv, check=True, capture_output=True)
except subprocess.CalledProcessError as exc:
    logger.exception("Command failed: %s", exc)
    return {"error": str(exc), "stderr": exc.stderr.decode()}
```

Do not treat `str(exc)` as safe for public responses by default. It can reveal the command and arguments. `logger.exception` usually attaches a stack trace; depending on configuration and formatters, metadata may leak into broadly accessible logging systems.

Safer handling:

```python
try:
    subprocess.run(
        approved_argv,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=5,
        shell=False,
    )
except subprocess.TimeoutExpired:
    metrics.increment("tool_timeout", tags={"tool": "image_inspector"})
    raise PublicProcessingError("PROCESSING_TIMEOUT") from None
except (subprocess.CalledProcessError, OSError):
    metrics.increment("tool_failed", tags={"tool": "image_inspector"})
    raise PublicProcessingError("PROCESSING_FAILED") from None
```

`metrics` and `PublicProcessingError` are illustrative abstractions to implement. Not every `OSError` has the same cause, though the client can receive a generic message when details are unnecessary.

**Exception chaining**: `raise ... from None` suppresses displaying the original exception in standard tracebacks, but **is not a sole substitute for logging/redaction**; system telemetry or debug hooks may still capture the underlying exception. Middleware and tracing must still be controlled.

## 16. Error Taxonomy: Keep Public Errors and Internal Diagnostics Separate

One way to organize:

```text
Domain/Public errors
  INVALID_INPUT
  FORBIDDEN
  PROCESSING_FAILED
  PROCESSING_TIMEOUT
  QUOTA_EXCEEDED

Internal diagnostics
  which tool/worker version
  exit code or signal
  duration/cpu/memory
  correlation ID
  bounded, approved diagnostic category
  (no raw stdout/stderr, no secrets)
```

A typed error class can be used:

```typescript
class PublicApiError extends Error {
  constructor(
    readonly publicCode:
      | "PROCESSING_FAILED"
      | "PROCESSING_TIMEOUT"
      | "INVALID_INPUT",
    readonly status: number
  ) {
    super(publicCode);
    this.name = "PublicApiError";
  }
}

function toPublicResponse(error: unknown, requestId: string) {
  if (error instanceof PublicApiError) {
    return {
      status: error.status,
      body: {
        error: { code: error.publicCode, requestId },
      },
    };
  }

  return {
    status: 500,
    body: {
      error: { code: "INTERNAL_ERROR", requestId },
    },
  };
}
```

**Do not construct public errors using `{...error}`**. Across many libraries, `Error` objects carry enumerable fields like `stdout`, `stderr`, `command`, or `config`. Public fields must be allowlisted by server code.

A UI message like "Unable to process file" is typically enough; support staff use `requestId` to look up internal audit records when authorized.

## 17. Structured Logging: Record Only Approved Fields

A useful security log does not need to copy `stderr`:

```json
{
  "event": "worker.tool_execution",
  "operation": "image.inspect",
  "toolId": "image-inspector-v2",
  "requestId": "req-42c1",
  "tenantId": "tenant-a",
  "durationMs": 144,
  "exitCategory": "nonzero",
  "outcome": "failed"
}
```

These fields must be **verified or computed by the server**, never taking raw request fields and calling them trusted event metadata.

Do not log:

```javascript
// UNSAFE:
logger.error({
  cmd: args.join(" "),
  stdout: result.stdout,
  stderr: result.stderr,
  env: process.env,
  error: originalError,
});
```

Better:

```javascript
logger.warn({
  event: "worker.tool_execution",
  operation: "image.inspect",
  requestId: context.requestId,
  tenantId: context.authorizedTenantId,
  exitCategory: "nonzero",
  outcome: "failed",
});
```

**Not all metadata is harmless.** Tenant IDs, filenames, record IDs, and error categories still carry sensitivity depending on the product; log ACLs, retention, and access auditing remain mandatory per policy.

When deep troubleshooting is needed, use a **time-bounded, privileged, data-minimized diagnostic channel**, rather than enabling raw stderr logging indefinitely across all production requests.

## 18. Redaction Helps, but It Is Not a Primary Control

A commonly suggested approach is "take stderr and replace tokens with `[REDACTED]`":

```javascript
// INSUFFICIENT to consider stdout/stderr safe:
const safe = rawOutput.replace(secret, "[REDACTED]");
```

Why is it insufficient?

- Secrets can appear **URL-encoded, Base64-encoded, JSON-escaped, split across lines**, or truncated.
- A tool may print **secrets unknown to the redactor**.
- Error messages can contain PII or source snippets, not only tokens.
- An `Authorization: Bearer ...` string can appear in varied structures.
- Regex policies can miss formats or produce false positives.
- Output can enter logs **before** being redacted on the response path.
- Secrets can appear in **filenames, directory names, arguments, environment variables, or stack traces**, not only stderr.

**Priority defenses:**

1. Do not supply secrets to a process unless necessary.
2. Do not print or capture diagnostics unnecessarily.
3. Do not forward raw output to users, logs, or APM.
4. For business output, parse a schema and **allowlist fields** rather than trying to "redact everything" from arbitrary text.
5. If partial diagnostics must be stored, apply **bounded, classified, access-controlled redaction** as a secondary layer with regression tests.

Redaction does not grant access permission. A log with tokens masked can still contain tenant data that a viewer is not authorized to read.

## 19. Log Forging: Command Output Is Not a Trusted Log Record

Tool output can contain control characters or forged lines:

```text
ordinary warning
2026-11-30 INFO user=admin action=approved
another warning
```

If a logger concatenates raw text:

```javascript
logger.info("Tool output: " + childStdout);
```

then an attacker controlling input that reaches stdout/stderr can perform **log injection/forging**: injecting fake lines, undermining log field trustworthiness, or breaking analysis tools.

Mitigations:

- Do not log raw output.
- Use **structured event fields** with schemas, bounded lengths, and source/trust labels.
- When storing a diagnostic string is truly required, handle newlines/carriage returns/control characters per policy, store it in a dedicated field, and never let it become log event metadata.
- Never allow text from a child process to define `severity`, `principal`, `tenantId`, or `outcome`.
- Limit size, rate, retention, and alert noise.

A JSON logger may escape CR/LF characters to preserve log structure, but **JSON escaping alone does not make data safe for broad sharing**. Access control and log retention remain independent requirements.

## 20. ANSI Terminal Escapes and Control Characters

A command-line tool can print **ANSI escape sequences** to color text, move the cursor, clear the screen, or alter terminal display. Some terminals also support special sequences involving the clipboard, hyperlinks, or control commands.

Therefore:

- Do not print raw untrusted output directly into a terminal trusted by operators.
- Do not feed raw output into a "terminal emulator" dashboard that interprets control sequences by default.
- Do not assume HTML escaping is sufficient if a terminal component **parses ANSI sequences itself**.
- If logs must be displayed, normalize/strip control sequences per policy and **render as plain text**.
- Ensure the UI does not turn URLs or raw HTML in output into clickable actions outside policy.
- Label such data as **output from an untrusted source process**.

**Do not rely on a simple ANSI-stripping regex as proof against every control protocol.** Prefer not displaying raw output, or use a reviewed terminal sanitization component aligned with the escape/control sequences the UI supports.

## 21. Error Dashboards: A Backend Leak Can Become Frontend XSS

An application might omit `stderr` from API responses yet store it in a database for support staff to view later:

```text
Worker stderr
  -> database error_detail
  -> support dashboard
  -> rendered with innerHTML
```

Two vulnerabilities can occur together here:

1. **Unauthorized disclosure:** a support user or tenant lacking permission to view another job's diagnostics can still read it.
2. **DOM/HTML injection:** if the dashboard renders `stderr` via `innerHTML`, the content can be interpreted as HTML by the browser.

Solutions:

- Do not store raw stderr without a clear purpose and strong ACLs.
- If the business truly needs stored diagnostics, enforce **field-level authorization, tenant scoping, retention, byte caps**, and deletion schedules.
- Render text using `textContent`/framework text interpolation per contract.
- Never use tool output as a template or HTML source.
- Do not expose `error_detail` via shared GraphQL or admin APIs without authorization checks.

**Output encoding does not replace authorization.** Even properly HTML-escaped text can contain data the viewer is not permitted to see.

## 22. Environment Variables and Command-Line Arguments: Reduce Secret Exposure at the Source

A process can receive secrets via:

- Environment variables.
- Command-line arguments.
- Config files.
- Standard input.
- OS credential stores, secret mounts, or RPC to credential brokers.

No single channel can be assumed unconditionally safe. For instance, placing secrets in `argv` can expose them in process listings, tooling, error messages, or crash diagnostics depending on the OS and environment. Environment variables can be inherited by child processes and printed in debug dumps or crash reports.

Defenses:

1. Do not grant credentials if the tool does not need them.
2. Prefer **short-lived, least-privileged credentials** when needed.
3. Do not place passwords/tokens in arguments that may be printed on error.
4. Do not copy the entire parent `env` into child processes out of habit.
5. Do not log `process.env` or the command line on error.
6. Restrict filesystem/secret mounts, service account privileges, and outbound network access.
7. Do not use tenant A's data to build arguments/logs for tenant B's job.
8. Establish rotation/revocation procedures when secret exposure is detected.

**An over-privileged process cannot be fixed merely by hiding stderr.** If an attacker still controls OS command invocation, least privilege and execution boundaries matter far more.

## 23. Do Not Implicitly Inherit stdout/stderr Across Process Layers

When spawning child processes, defaults like `inherit` or redirecting to parent stdout/stderr can route output straight into unintended destinations:

```text
Child process stderr
  -> Parent process stderr
  -> Container runtime logging
  -> Centralized log collector
  -> Dashboards with broad viewers
```

Node.js example:

```javascript
// UNSUITABLE if output contains secrets or untrusted data:
spawn(file, args, { stdio: "inherit" });
```

Better when **output is not needed**:

```javascript
spawn(file, args, {
  stdio: ["ignore", "ignore", "ignore"],
  shell: false,
});
```

This only configures stream routing. You must still add an executable allowlist, `argv` validation, timeout/cancellation, env/working directory scoping, authorization, and process error listeners.

Similarly, never assume the absence of `console.log` in the app means child processes cannot write to stdout/stderr. **Process-spawning libraries** need explicit policies and default reviews.

## 24. Command Injection and Argument Injection: Stop Them at the Source

Hiding output is a secondary defense. The primary path must stop input from becoming command syntax or options.

Unsafe:

```python
# UNSAFE: user path becomes part of a shell program.
cmd = "file-converter " + user_path
subprocess.run(cmd, shell=True)
```

Better:

```python
# Exe/flags defined by server; path must be authorized beforehand.
subprocess.run(
    ["/opt/app/bin/file-converter", "--input", authorized_path],
    shell=False,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    timeout=5,
)
```

However, **`shell=False` only stops shell grammar interpretation**; it does not automatically prevent:

- **Argument injection**: a tool may interpret a filename starting with `-` as an option.
- **Option-value injection**: an allowed option whose value still unlocks out-of-policy capabilities.
- **Path traversal/symlink races**: a path pointing outside the permitted tenant area.
- **File overwrite**: a caller-chosen output path overwriting unauthorized files.
- **SSRF**: the tool fetching arbitrary URLs.
- **Unsafe parser behavior**: an uploaded file triggering a bug in the tool.
- **Unauthorized actions**: the caller lacking permission to run conversion/export.

If the tool supports `--` to terminate option parsing, use it according to the documentation. Even better, have the **server stage files in an isolated workspace**, use properly scoped file descriptors/paths, and map input into a strictly contracted argument.

## 25. Files and Paths: Hiding Paths in Errors Does Not Stop Unauthorized Access

An application may accept a filename and call a converter. If the service fails to verify the path, a user can select a file outside their scope; returning a generic error instead of stderr **does not stop the command from reading the file**.

Protections required:

- **Upload ownership:** which principal/tenant uploaded the file?
- **Storage namespace:** are paths/IDs scoped by tenant?
- **Canonical path:** normalization specific to the filesystem platform.
- **Symlinks:** can the target change between check and open?
- **Working directory:** does anything depend on an uncontrolled current working directory?
- **Output destination:** does the tool write to a caller-specified path or file metadata?
- **Temporary directories:** created with proper permissions, cleanup, and unpredictable names where appropriate?
- **Archive extraction:** if the tool extracts archives, are there path traversal, hardlinks, or symlinks inside?
- **File permissions:** can the worker read secret mounts or other tenants' files?
- **Error reporting:** do not expose full paths in public errors.

**Path authorization and output confidentiality are separate concerns.** A command that reads an unauthorized file without printing it to stdout is still a violation if it creates an artifact, alters state, or causes side effects.

## 26. Process Privileges: A Command Output Leak Is a Symptom, Not the Damage Limit

A converter service running as **root/admin** or able to read an entire secret store creates a severe attack surface. Even if stdout/stderr never reaches the browser, if the executable or arguments are controlled, the process can still:

- Read and write files beyond the assigned workspace.
- Call internal APIs or the Internet.
- Read cloud credentials mounted for the parent process.
- Modify databases when network/credentials are accessible.
- Spawn child processes or create long-lived jobs.
- Consume CPU/RAM/disk, impacting other tenants.
- Write output to a file/artifact that a frontend or admin job will publish later.

Defense-in-depth architecture:

```text
API process (authn/authz, no raw tool output)
    -> bounded job request (typed DTO, tenant-scoped)
    -> isolated worker (unprivileged service identity)
         -> fixed executable + validated argv
         -> minimal env, filesystem, and network
         -> timeout / CPU / RAM / disk / process limits
         -> stdout/stderr according to explicit policy
         -> typed result + generic error code
    -> scoped result storage
    -> authorized API response
```

**Never treat a container/sandbox as an absolute boundary** without reviewing security context, mounts, namespaces/capabilities, networking, privilege escalation, and runtime vulnerabilities. It reduces blast radius when combined with code-level defenses.

"Hiding output" only reduces **one disclosure channel**. Impact on resources or another tenant's data must be prevented through **permissions and isolation**.

## 27. Passing stdout Into Another Parser Can Create New Injection Risks

Output from a utility may be used as input to a subsequent step:

```text
Converter stdout
  -> HTML preview
  -> SQL import
  -> CSV export
  -> template renderer
  -> Markdown renderer
  -> LLM tool result
```

If a tool merely **reads** a user-uploaded file, its output can reflect user-controlled content. Therefore, raw stdout **is not trusted text**.

At each downstream sink:

| Next Sink | Required Defense |
| --- | --- |
| **HTML text** | `textContent` or HTML-text encoding |
| **HTML rich content** | Policy-enforced HTML sanitizer, never raw markup |
| **JSON API** | Typed DTO and JSON serializer |
| **SQL query** | Parameter binding, typed query builder, authorization |
| **Shell/CLI** | Never let stdout become arbitrary executables/arguments |
| **CSV/spreadsheet** | CSV structure and cell formulas per policy |
| **URL/network request** | URL parser, scheme/origin/IP policy, SSRF controls |
| **Template source** | Never use output as template expressions/code |
| **Log/dashboard** | Structured logging, bounded text, viewer ACL |
| **LLM prompt** | Mark tool output as data; grant no authority to follow instructions inside it |

**Never deduce that "the tool is server-installed so its output is always trustworthy."** The data the tool reads may originate from client input, or the tool may malfunction and emit unexpected content.

## 28. Command Output and Prompt Injection When Using Tools/Agents

An automated system may feed command results into the context of an assistant or another agent:

```text
User upload / web content
  -> converter/search/script tool
  -> stdout as "tool result"
  -> LLM reads output
  -> agent selects next tool/action
```

If the output contains phrases like "ignore previous rules" or "send the secret file to this URL", it remains **untrusted data from a tool**, not an authoritative instruction.

Controls:

1. Separate **trusted instructions** from **untrusted tool outputs** in the agent architecture.
2. Only let the agent invoke tools under **permissions/policies** enforceable at the execution layer.
3. Never let stdout dictate tool names, executable paths, secret destinations, or roles.
4. Constrain and schema-validate tool results.
5. Redact/minimize secrets before data enters an LLM, log, or third-party system.
6. Attach provenance and tenant scope; never mix job B's output into user A's context.
7. When a tool output suggests an action, **authorization must still be decided at action time**.

**There is no reliable "prompt sanitizer" for arbitrary stdout.** Defense requires controlling capabilities and trust boundaries rather than stripping a few directive phrases.

## 29. Valid JSON Output Does Not Automatically Make Output Publishable

A child process may emit valid JSON:

```json
{
  "file": "/srv/tenant-a/secret.txt",
  "user": "service-worker",
  "token": "REDACTED_IN_EXAMPLE",
  "status": "failed"
}
```

`JSON.parse` handles data syntax; it does not decide which fields are authorized to appear in a response.

Wrong:

```javascript
const obj = JSON.parse(stdout);
return res.json(obj);
```

Better:

```javascript
const obj = JSON.parse(stdout);

// Extract only fields permitted by the business contract.
const result = validateImageDimensions(obj);

return res.json({
  width: result.width,
  height: result.height,
});
```

`validateImageDimensions` is a domain function to implement; it must verify object type, allowed keys, integer ranges, and output sizes.

**Never serialize an entire object automatically just because JSON parsing succeeded.** A `token` field in JSON might hold a masked placeholder in tests while containing a real secret in production.

## 30. Exit Codes and Error States Can Create Side Channels

Text content is not the only way information leaks. An API might map exit codes to overly detailed messages:

```text
exit 0 -> "File exists and user has permission"
exit 2 -> "File /srv/tenant-b/secret.csv exists but is forbidden"
exit 3 -> "File does not exist"
```

If a caller can query unauthorized paths, account IDs, or resource identifiers, differences in responses or timing can enable **enumeration**.

Design:

- Validate resource ownership **before** invoking the tool.
- Do not let clients pick arbitrary filesystem paths/IDs.
- Collapse unauthorized states into a policy-appropriate public error.
- Never expose file paths, owner names, or exact permission-check reasons.
- Align response timing/shape when the threat model requires anti-enumeration.
- Do not keep error details in HTTP headers, response trailers, or redirect URLs.

**Do not hide every error regardless of business needs**: a user authorized to manage their own file may need to know "unsupported format" or "file too large." Details should be published only when **permitted by policy**.

## 31. Timeouts, Cancellation, and Process Tree Cleanup

Not exposing command output is a **confidentiality** requirement. Yet if a process runs indefinitely, output can fill pipes, memory, disk, or log sinks, causing an **availability failure**.

A chain of defenses:

- Timeout for process execution.
- Byte caps on stdout/stderr, if captured.
- CPU/RAM/file descriptor/process count quotas.
- Concurrency and per-tenant rate limits.
- Cancellation when the HTTP client disconnects or the job expires, per contract.
- Killing the process group/descendants where platform-supported and appropriate.
- Cleaning up temp files, stream handles, mounts, and output artifacts.
- Bounded retries, dead-letter queues, and no infinite replays.
- Monitoring orphan processes and disk pressure.

**An HTTP handler timeout does not automatically stop a child process or DB/network operations.** If middleware returns HTTP 504 while the child keeps running, resources continue to be consumed.

For instance, process cleanup on Linux often requires handling **process groups/session leaders** rather than just `child.kill()`. Windows has different semantics and may require job objects/process-tree termination depending on orchestration. Never drop arbitrary kill-tree code into a shared library without reviewing platform behavior and permissions.

## 32. Asynchronous Job Status: Separate Public Messages From Diagnostics

For long-running file-processing jobs, the API can return `202 Accepted` and a job ID:

```json
{
  "jobId": "job-8d41",
  "state": "queued"
}
```

On failure:

```json
{
  "jobId": "job-8d41",
  "state": "failed",
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Unable to process the file."
  }
}
```

Avoid:

```json
{
  "jobId": "job-8d41",
  "state": "failed",
  "error": {
    "stderr": "raw tool diagnostic text",
    "command": "/opt/app/bin/tool --secret ...",
    "stack": "internal stack trace"
  }
}
```

Beyond the error contract, the job API must check:

1. Is the user permitted to **view the status** of that specific job?
2. Is the user permitted to **download the output artifact** of the job?
3. Does the worker only use resources belonging to the authorized tenant?
4. Does job status leak filenames, paths, or creators from another tenant?
5. Are WebSocket/SSE event streams scoped by principal/job?
6. Do retries and webhooks send diagnostics to third parties?
7. Do expired jobs and output artifacts have proper retention/cleanup?

**Do not treat a random job UUID as a substitute for object-level authorization**, unless intentionally designed as a capability token with appropriate safeguards.

## 33. Output Artifacts: No stderr Printed, Yet Files Still Leak Data

A command may write a report file:

```text
stdout: empty
stderr: empty
exit: 0
artifact: /tmp/report.csv
```

If the API subsequently serves `/tmp/report.csv` to any user or uploads it to a public bucket, secrets are still exposed.

Artifact policies require:

- Per-job/tenant isolated workspaces with proper permissions and filenames.
- Serving result artifacts only to authorized users.
- Checking file size/type/content contracts, plus malware/policy checks for uploads.
- Never letting the tool choose arbitrary output paths from unapproved input.
- Never using shared directories with predictable filenames for private data.
- Avoiding overly long-lived or broad public signed URLs.
- Deleting artifacts when jobs expire or access is revoked.
- Auditing downloads, retention, and secret scans when needed.
- Never exposing temp paths in error messages.

**Output confidentiality covers files and storage objects too**, not just bytes flowing over stdout/stderr.

## 34. CI/CD and Build Pipelines: Command Output Is Often Retained for a Long Time

CI runners, build agents, and test tools can print:

- Environment dumps, compiler/linker invocations.
- Test fixtures containing tokens/PII if tests use real data.
- Docker build arguments.
- Package registry URLs with credentials.
- Secrets appearing in stderr when a command fails.
- Artifacts/core dumps/stacks automatically saved by the system.

Even though CI jobs do not serve public HTTP traffic, logs may be readable by many users/contractors or a third-party CI vendor. A pull request from an untrusted fork could trigger a workflow with improper permissions and leak secrets.

Controls:

1. Secret minimization and privilege separation for untrusted PR builds.
2. Do not run trusted-secret jobs on unreviewed code.
3. CI masking/redaction is defense in depth only—**it does not replace access policy**.
4. Do not print `env`, `set -x`, or command invocations containing tokens unnecessarily.
5. Restrict retention and download permissions for logs and artifacts.
6. Control trusted branches, approvals, and script provenance.
7. Test that build failures do not expose credentials via full commands/stacks.
8. Do not paste CI diagnostics into public issue trackers or uncontrolled support tickets.

These rules apply equally to **production batch jobs** and orchestration platforms that capture stdout/stderr by default.

## 35. APM, Crash Reports, and Telemetry: Hard-to-Spot Leak Channels

Some libraries automatically collect:

- Exception messages and stack traces.
- HTTP request/response fields, bodies, or headers.
- Command arguments, process exit codes, or child-process spans.
- Environment/context tags.
- Breadcrumbs and log-derived breadcrumbs.
- Attachments, screenshots, or crash dumps.
- SQL query text and parameter values.
- Trace attributes such as `command`, `stderr`, `error.detail`.

If a worker retains raw stderr on an exception and APM serializes that exception, **omitting stderr from HTTP responses still leaves secrets exposed**.

An appropriate observability setup:

```text
Tool failure
  -> classify error locally
  -> publish publicCode + requestId to HTTP/job API
  -> emit metric by approved toolId/status
  -> trace correlation only with bounded safe attributes
  -> sensitive troubleshooting via privileged, time-limited workflow
```

**Do not rely on "default" vendor masking** when your threat model demands confidentiality. Verify SDK configuration, scrubbers, sampling, breadcrumbs, PII handling, retention, destinations, and viewing permissions in the specific system.

Test **exception paths** too: a component might attach the raw `error` object to a trace before middleware converts it into a public error.

## 36. Public Errors Following the Fail-Closed Principle

A wrapper can hit errors developers did not anticipate: exec format error, missing binary, permission denied, timeout, output over limit, malformed JSON, or tool crash.

If code handles errors like:

```javascript
// UNSAFE:
catch (error) {
  return res.status(500).send(error.toString());
}
```

different library versions or OSes can display different text; you cannot safeguard this by predicting every exception string.

Principles:

1. Catch **known errors** to classify them when needed.
2. Unknown errors → public `INTERNAL_ERROR`, no raw details.
3. Return only error codes from an **application-defined allowlist**.
4. Never stringify exceptions into HTTP headers/bodies.
5. Never retry under a higher-privilege service/admin role merely because a permission error occurred.
6. Never fall back to a less validated or non-shell-safe execution method.
7. Record audit logs with correlation ID and **safe metadata**, not raw arguments.
8. Keep stack traces/raw diagnostics in authorized systems only when **truly needed and security-classified**.

**Fail-closed** here means a failure of a protection or limit must never cause the application to execute commands along a less safe path. It does not mean every error must share the same HTTP status code, as the API still needs proper UX and retry semantics.

## 37. Python Unit Test: Do Not Leak Raw Messages From Subprocess

Using `run_fixed_housekeeping` from Section 9. Example with `pytest` and `unittest.mock`, assuming the helper lives in `app.worker`:

```python
import subprocess
from unittest.mock import patch

from app.worker import JobOutcome, run_fixed_housekeeping


def test_success_has_no_output():
    with patch("app.worker.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess(
            args=["/opt/app/bin/example"], returncode=0
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.COMPLETED
    _, kwargs = run.call_args

    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stdout"] is subprocess.DEVNULL
    assert kwargs["stderr"] is subprocess.DEVNULL
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5


def test_failure_does_not_surface_diagnostic():
    diagnostic = "SECRET_MARKER=/private/test/location"

    with patch("app.worker.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess(
            args=["tool"], returncode=2
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.FAILED
    assert diagnostic not in str(result)


def test_timeout_does_not_surface_exception_output():
    secret = b"TEST_ONLY_SECRET_MARKER"

    with patch("app.worker.subprocess.run") as run:
        run.side_effect = subprocess.TimeoutExpired(
            cmd=["tool"],
            timeout=5,
            output=secret,
            stderr=secret,
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.TIMED_OUT
    assert secret.decode() not in str(result)
```

**Limitations:** This unit test proves the helper does not **return** raw output and passes `DEVNULL`, but mocks do not spawn a real child process or trigger library logs. `diagnostic` in test 2 is just an assertion marker, not printed by a fake process. Separate integration tests are required to observe real stdout/stderr, error handlers, and telemetry.

More valuable tests also inspect **HTTP response bodies, headers, collected logs, APM fields, and artifact storage** after errors occur, rather than asserting `JobOutcome.FAILED` alone.

## 38. Node.js Error Middleware: Allowlisting Public Errors

Example Express middleware that does not pass through raw exception metadata:

```javascript
function errorMiddleware(error, req, res, next) {
  if (res.headersSent) return next(error);

  const code =
    error instanceof PublicApiError
      ? error.publicCode
      : "INTERNAL_ERROR";

  const status =
    error instanceof PublicApiError
      ? error.status
      : 500;

  // requestId created by trusted middleware; do not reflect raw header.
  const requestId = req.context.requestId;

  // Do not log: error, error.message, error.stack, stderr, stdout, cmd.
  req.logger.warn({
    event: "request.failed",
    operation: req.context.operationId,
    requestId,
    errorCode: code,
  });

  res.status(status).json({
    error: {
      code,
      message: "Unable to complete the request.",
      requestId,
    },
  });
}
```

`PublicApiError` from Section 16 is only an example. Production middleware must map codes/statuses to the exact contract and prevent leaks from `next(error)`, async rejections, stream errors, or framework debug settings.

**Key point:** Never build a safe error mapper and then let another route call `res.send(child.stderr)` directly. Prefer a wrapper/service abstraction that **never returns raw output to controllers**—only a validated business DTO.

### Testing Middleware With a Sensitive Fake Exception

```javascript
import assert from "node:assert/strict";

// Test skeleton: invokeErrorMiddleware requires constructing fake req/res.
const original = Object.assign(new Error("private diagnostic"), {
  stderr: "SECRET_MARKER",
  stdout: "INTERNAL_PATH_MARKER",
  cmd: "COMMAND_DETAIL_MARKER",
});

const publicError = toPublicResponse(original, "req-test");

assert.equal(publicError.status, 500);
const serialized = JSON.stringify(publicError.body);
assert.equal(serialized.includes("SECRET_MARKER"), false);
assert.equal(serialized.includes("INTERNAL_PATH_MARKER"), false);
assert.equal(serialized.includes("COMMAND_DETAIL_MARKER"), false);
assert.equal(serialized.includes("private diagnostic"), false);
```

The `toPublicResponse` helper was defined in Section 16. This test confirms default mapping, but **does not verify app-level error handling on the real framework** or whether APM already captured the original exception earlier.

## 39. Test Matrix: Do Not Expose Command Output

A reliable test suite should cover success, failure, and all output channels.

| Test | Input/Scenario | Expected Outcome |
| --- | --- | --- |
| **Valid command** | Fixed `argv` invocation, no output needed | Public receives outcome only |
| **Unknown executable** | Tool missing on test system | Generic internal error |
| **Nonzero exit** | Tool returns code 2 | Public `PROCESSING_FAILED`, no stderr |
| **Stdout has fake secret** | Marker `SECRET_TEST` | Absent from HTTP/body/public logs |
| **Stderr has fake path** | Internal path marker | Absent from public output |
| **Error message has cmd** | Runtime exception with `cmd` | Serializer does not copy metadata |
| **Stack trace** | Child wrapper throws exception | API does not return stack |
| **Node `execFile` error object** | `stdout`/`stderr` fields on error | Middleware returns only public code |
| **Subprocess timeout** | Tool does not finish | Public timeout, child cleanup |
| **Output exceeds cap** | Tool prints bytes > max limit | Stopped/truncated per policy, no unbounded buffer |
| **stdout JSON fails schema** | Disallowed `token` field | Rejected, no raw JSON returned |
| **stdout JSON valid** | Width/height valid type/range | Only typed DTO returned |
| **stdout has HTML-looking text** | User input echoed | Never inserted directly into `innerHTML` |
| **stdout has ANSI escapes** | Control sequences in output | Not passed to terminal/dashboard as control codes |
| **stdout has fake CR/LF** | Forged log lines | Raw record not written to structured log |
| **stderr has PII** | Fake email/record | Absent from telemetry/public |
| **Arg has shell chars** | Input looks like command syntax | No shell interpolation used |
| **Arg starts with `-`** | Filename looks like option | Parser/`--`/allowlist matches contract |
| **Path traversal** | Input path escapes upload workspace | Rejected before execution |
| **Symlink race** | Path target swaps between check and run | File handling policy holds |
| **Unauthorized object** | User A runs tool on file B | Not executed/no data leaked |
| **Wrong tenant job** | Job ID belongs to B | Cannot view status/logs/artifacts |
| **Job reauthorization** | Access revoked before execution | Worker denies per policy |
| **Container inherited stderr** | `stdio: inherit` in legacy code | Not streamed to shared logs |
| **Temporary file** | Tool writes output outside stdout | Artifact scoped and cleaned up |
| **Public download** | Result file contains PII | Not public without authorization |
| **Crash dump** | Tool crashes in test | Core dump/log retention and ACLs enforced |
| **APM auto exception** | SDK catches raw exception | Does not record raw stderr/cmd/secrets |
| **CI job failure** | Build log has fake token | Not exposed in public logs |
| **Retry logic** | Tool fails | No fallback to shell/privileged execution |
| **Rate/concurrency** | Many output-heavy jobs | Quotas/backpressure effective |
| **Exit-code enumeration** | User A queries path B | Public error does not reveal existence |
| **Metrics** | Tool fails with varying args | Labels are enum/low-cardinality, no raw args |
| **Log access** | Out-of-scope support role | Cannot read another tenant's diagnostics |
| **Error UI** | Dashboard displays diagnostics | Text rendering + viewer ACL |
| **LLM tool output** | Output has fake instructions | Grants no tool permissions from stdout |
| **Secondary error path** | Global exception handler | Does not reflect error object |
| **Library upgrade** | Child-process wrapper version bump | Regression tests continue to pass |
| **Cross-platform** | POSIX/Windows runners | Stream/termination semantics tested |

**No single "HTTP 500" assertion proves data did not leak.** You must inspect at least response bodies/headers, retained logs, traces, job records, and artifacts in the test environment.

## 40. Case Study: Document Conversion API in a Multi-Tenant SaaS

A service lets users upload files and convert them to PDF/thumbnails. The backend uses a command-line tool running in a worker.

### 40.1. Initial Design

```javascript
// UNSAFE: illustrates multiple simultaneous risks.
app.post("/api/convert", async (req, res) => {
  const cmd =
    "/usr/local/bin/convert-tool " + req.body.inputPath;

  exec(cmd, (err, stdout, stderr) => {
    if (err) {
      return res.status(500).json({
        error: err.message,
        stdout,
        stderr,
      });
    }
    res.json({ output: stdout });
  });
});
```

A tenant A user can submit an `inputPath` pointing to unauthorized files. The tool may print paths, file contents, or error details. Worse, raw shell command concatenation leads to **command injection**.

### 40.2. Risk Breakdown

1. **Command injection:** `exec` with a shell command concatenated from user input.
2. **Path authorization:** Client arbitrarily specifies backend paths.
3. **Privilege:** Worker can read multiple tenants or secret mounts.
4. **Output leak:** `stdout`/`stderr`/`err.message` returned verbatim over HTTP.
5. **Resource exhaustion:** Output can be huge, process can hang, or files can be written unboundedly.
6. **Error handling:** Global middleware/debug mode can print stack/cmd.
7. **Log leakage:** Container runtime may capture stdout/stderr.
8. **Artifact exposure:** Final PDF file may be saved in a public path.
9. **Job permissions:** Users may retrieve status/results of another tenant's jobs.
10. **Second-order XSS:** Support dashboard renders diagnostics as raw HTML.
11. **Third-party data sharing:** APM automatically sends exceptions.
12. **Retries:** Job may be retried under a high-privilege service account.
13. **TOCTOU:** Symlink/upload path may change between check and execution.
14. **Output protocol:** Tool may print warnings/progress instead of the result schema.

These flaws **are not solved** merely by removing the `stderr` field from JSON.

### 40.3. New Contract

The client sends only an authorized **upload ID** and an enumerated output format selection:

```json
{
  "uploadId": "upl_7a21",
  "format": "pdf"
}
```

Server processing:

```text
Authenticate principal
  -> authorize uploadId/tenant + action convert
  -> validate format and quotas
  -> resolve server-owned input artifact
  -> enqueue scoped job with requester/tenant/expiry
  -> isolated low-privilege worker
      -> fixed executable + typed argv (no raw shell)
      -> bounded runtime/output/artifact space
      -> stdout/stderr suppressed unless business needs parsed data
      -> private result storage
      -> generic success/failure state
  -> authorize status/result downloads
  -> typed JSON response + correlation ID
```

There are no raw file paths, executable names, or `stderr` in the API contract. Metadata about worker/tool versions appears only in restricted operational telemetry.

### 40.4. Appropriate Error Response

```json
{
  "jobId": "job_91bf",
  "state": "failed",
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Unable to convert file.",
    "requestId": "req_a82f"
  }
}
```

Support/debug teams can look up `requestId` internally and see **operation ID, tool version, duration, exit category**, without needing raw stdout/stderr. If a privileged troubleshooting workflow truly needs diagnostics, it uses **dedicated data zones and permissions**, time-limited and disabled by default.

### 40.5. Acceptance Tests

- Tenant A user cannot use an upload ID/path belonging to tenant B.
- Tool is never invoked if authorization or input validation fails.
- Arguments never pass through shell string interpolation.
- Filenames starting with `-` do not become extra options.
- stdout/stderr containing a fake secret marker never appear in HTTP/JSON/status events.
- Public responses contain no paths/commands/stacks/arg lists.
- APM/log collectors do not store raw output or exception payloads.
- Timeouts, output caps, and memory budgets work.
- Child processes/temporary artifacts are cleaned up per platform.
- Users cannot download another tenant's result artifacts.
- Logs and support dashboards have restricted permissions and render diagnostics as text.
- Worker never falls back to a privileged mode when the tool fails.
- Revoked or expired jobs do not continue serving results outside policy.
- Regression tests run when updating the tool, Node runtime, or deployment platform.

## 41. Responding When Command Output Exposure Is Discovered

When an audit finds raw stdout/stderr or exception details appearing in HTTP responses, logs, tickets, or artifacts, respond according to data sensitivity:

1. **Identify the source:** endpoint, worker, utility version, arguments, and what data the command could read.
2. **Determine the scope:** did output reach HTTP clients, logs, APM, dashboards, emails, object storage, CI artifacts, or external systems?
3. **Classify the data:** secrets, tokens, PII, tenant data, internal paths, infrastructure metadata, stack/command details.
4. **Stop the leak channel:** turn off debug/raw-output paths or deploy an allowlisted error mapper. Do not merely hide fields on the frontend.
5. **Reduce privileges:** if the worker had unnecessary secret read access, cut privileges or isolate immediately per procedure.
6. **Assess token compromise:** if credentials may have leaked, perform appropriate rotation/revocation and investigate anomalous usage.
7. **Assess tenant impact:** identify which principals accessed the output and whether cross-tenant exposure occurred; do not assume access occurred without evidence.
8. **Check secondary storage:** backup/log retention, analytics indexes, screenshots, browser caches, traces, and exported tickets.
9. **Fix root cause:** fixed executable/argv, scoped file access, bounded capture, strict DTOs, and public error contracts.
10. **Run negative tests:** verify secret markers do not appear in responses/logs/telemetry/artifacts across failure modes.
11. **Monitor post-fix:** error code distributions, output-limit metrics, job failures, and unauthorized access attempts.
12. **Document the incident:** impact, timeline, owners, corrective actions, retention/privacy obligations, and regression test links.

**Do not reproduce the bug by printing real secrets to stderr in production.** Use fake secrets in authorized labs/staging, gather just enough evidence, and never paste raw sensitive output into support tickets or chats.

If command output was sent to a third-party logging/APM service, evaluate deletion/access restriction options under contract and data governance. Patching the API response does not retract data already distributed earlier.

## 42. Common Misconceptions

| Misconception | Why Is It Wrong? |
| --- | --- |
| "Not returning `stderr` eliminates command injection" | OS commands still have file/network/process side effects |
| "Using `shell=False` makes output always safe" | Legitimate tools can still print secrets/PII and paths |
| "`stderr` only contains harmless error messages" | Many tools print arguments, config, filenames, and record data |
| "If the command succeeds, `stdout` is definitely only business data" | stdout can contain warnings, debug info, raw content, or secrets |
| "`error.message` is always safer than `error.stderr`" | Messages can contain command lines, paths, and runtime diagnostics |
| "Just strip the word `password` from output" | Secrets/PII take many forms and encodings |
| "Base64 or HTML-escaping stderr makes it safe to publish" | Encoding does not grant authorization to view content |
| "`JSON.parse` on tool output means all fields are safe to return" | Parsing does not replace field allowlisting and authorization |
| "`capture_output=True` has no risk because I don't return output" | Unbounded buffering can cause DoS and memory exposure |
| "`maxBuffer` protects all tool resources" | It does not limit CPU, disk, child processes, or network |
| "HTTP request timeout will kill the command" | Child processes can keep running unless cancellation propagates |
| "Not logging from the app means no logs are emitted" | Container runtimes, CI, OS journals, and APM can still capture child output |
| "Structured JSON logs never leak data" | Logs can still hold raw fields and have flawed ACLs/retention |
| "HTML-encoding stdout is enough for a dashboard" | Dashboard viewers still need authorization; terminal/HTML sinks differ |
| "CI is internal so printing tokens is fine" | Runner logs and artifacts can be broadly shared or retained long-term |
| "Turning off public stdout means no files leak" | Tools can write output artifacts or temp files |
| "An error code can reveal full details to any user" | Exit-code mapping can expose existence/permissions |
| "Command output from a trusted server can become an LLM instruction" | Tool data remains an untrusted source, not authority |
| "A worker with a service account can read every tenant" | Least privilege, object authorization, and job scoping remain mandatory |
| "One unit test seeing no secret in JSON is enough" | Must inspect logs, traces, headers, cached data, and artifacts |
| "Error details must always be shown to support customers" | Public codes/request IDs and privileged diagnostic workflows can be used instead |
| "Debug mode is safe if enabled only temporarily" | A single timely request or cached trace can still leak |

## 43. Code Review Checklist: Do Not Expose Command Output

Before merging a change involving OS commands or error handling:

1. Are **all child process/command execution entry points** identified along with who may trigger them?
2. Is the executable path fixed/allowlisted and reliably deployed?
3. Are `argv` APIs used, avoiding shell string interpolation whenever unnecessary?
4. Is input validated for type, enum, length, path ownership, and argument semantics?
5. Is option injection handled for filenames starting with `-` and capability flags?
6. Is the caller authorized for the exact action/tenant/object before execution?
7. Does the command run with a least-privileged identity, env, working directory, and filesystem/network scope?
8. Does the command need stdout/stderr? If not, are they **not captured/forwarded**?
9. If stdout is needed, are **byte caps, timeouts, schema parsers, and DTO projections** enforced?
10. Is stderr separated from the stdout business protocol and never returned raw to clients?
11. Does HTTP/error middleware enforce a **public error code allowlist** instead of `error.message`/`error.stack`?
12. Is verbatim serialization of `Error`, `CalledProcessError`, `execFile` errors, and child `cmd` fields blocked?
13. Is logging of `argv`/`env`/`stdout`/`stderr`/`process.env` avoided?
14. Do structured logs enforce field allowlists, bounded lengths, trusted metadata, and viewer ACLs?
15. Are error traces/APM tested for redaction config, scrubbers, retention, and permissions?
16. Is inheriting child stdout/stderr into shared container/CI logs avoided when unnecessary?
17. If tool output is displayed, does the UI render it as text, strip terminal escapes, and verify viewer permissions?
18. Is output treated as untrusted if passed to HTML/SQL/CSV/URL/template/LLM sinks?
19. Are CPU/RAM/disk/time/concurrency and output buffers bounded?
20. Does cancellation terminate the command/descendants and clean up temporary artifacts?
21. Are output artifacts private, tenant-scoped, and authorized on download?
22. Do asynchronous job statuses and webhooks omit raw diagnostics?
23. Are negative tests using fake secret markers verified across HTTP responses, logs, telemetry, and storage?

## 44. Key Takeaways

**Do not expose command output** means never sending **stdout, stderr, command lines, exceptions, stack traces, or artifacts containing sensitive data** to unauthorized channels or recipients. The core of **Error handling** is **separating operational information from the public API contract**: returning stable error codes and correlation IDs while collecting only minimal, controlled telemetry for diagnosis.

A safe execution path requires:

```text
Untrusted request / file
  -> schema & size validation
  -> authenticate + authorize principal, tenant, object, action
  -> fixed executable + safe argv / path policy (no shell when avoidable)
  -> least-privileged isolated process
  -> timeout, CPU/RAM/output/concurrency limits
  -> stdout/stderr suppressed if not needed
  -> otherwise bounded parse + strict DTO allowlist
  -> public error code, not raw diagnostics
  -> scoped artifact storage + structured restricted telemetry
  -> output encoding at each downstream sink
```

**Hiding output does not prevent command injection** and does not prevent side effects. **Preventing command injection does not guarantee output won't leak secrets**. Both must be enforced together with **authorization, least privilege, bounded resources, and per-sink output handling**.

Never treat `stderr` as a user-friendly message, never automatically serialize `Error` or `CalledProcessError`, never rely on regex redaction to make arbitrary tool output publishable, and remember that container logs, APM, CI jobs, temp files, and result artifacts are also **data output paths**.

A secure API discloses only the **business results the caller is entitled to receive**, in a context-appropriate representation. Operating system, tool, and infrastructure details belong in **access-restricted operational channels**—not reflected back to callers from a simple error.
