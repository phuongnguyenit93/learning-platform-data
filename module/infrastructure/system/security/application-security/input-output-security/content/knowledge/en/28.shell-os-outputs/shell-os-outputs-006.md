# Do Not Expose stdout, stderr, or Internal Paths to Clients

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Outputs for Shell and Operating System** chapter. It guides how to design the boundary between operating system process diagnostics and responses sent to clients. `stdout`, `stderr`, exit codes, and internal paths are valuable during operations, but they can disclose deployment layout, commands, parameters, system usernames, source code locations, temporary files, secrets, or user data. Applications must translate technical errors into stable public error codes and messages while keeping diagnostics in access-controlled internal channels.

The core principle is: **never place verbatim process output, exceptions, or internal paths into responses**. Classify information by recipient, redact before logging, bound output size, and attach request/correlation IDs so operations teams can investigate without exposing internals to clients.

## 1. What Are stdout, stderr, and Exit Codes?

When an application spawns a child process, the operating system typically provides three standard channels:

- **stdout (standard output):** the stream a program normally uses to emit results.
- **stderr (standard error):** the stream normally used to emit warnings, errors, or diagnostics.
- **Exit code/status:** the value returned by the process upon termination; by convention `0` indicates success and non-zero values indicate failure, though exact semantics depend on the program.

These streams are process-generated data. Their content can include user information, executed commands, queries, file paths, hostnames, environment variables, stack traces, library versions, authentication details, or debug data.

There is no guarantee that `stderr` contains only errors safe to display. Many tools write normal information, warnings, or full parameter lists to `stderr`. Likewise, `stdout` is not inherently public data: an export tool may print records, tokens, or file contents to `stdout`.

Exit codes are also not appropriate messages for users. Raw exit codes, signals, command lines, or internal statuses should not be returned if the client does not need those details to complete the task.

## 2. Why Is Returning Raw Output Dangerous?

Raw output is normally written to assist developers or operators. It assumes the reader is authorized to inspect internal system structure. Returning that output via an API or UI extends access to every client that can call the endpoint.

Flawed example:

~~~js
try {
  const result = await runReportGenerator();
  return response.json({ output: result.stdout });
} catch (error) {
  return response.status(500).json({
    error: error.message,
    stderr: error.stderr,
    path: error.path
  });
}
~~~

This response can leak:

- Paths such as `/srv/app/releases/2026-12-12/bin/report-tool`.
- Service account usernames, home directories, mount points, or container names.
- Command lines and parameters, including sensitive values.
- SQL statements, table names, schemas, database hosts, or connection details.
- Stack traces, package paths, runtime versions, and source code layout.
- File contents, records, or data read by the process.
- Temporary filenames, upload directories, or backup storage locations.
- Information belonging to other tenants or requests if the process handles multiple tasks.

This information helps attackers map the system, select payloads tailored to library versions, infer OS accounts, locate sensitive files, or correlate the current failure with other internal endpoints. A single path may not be a secret, but multiple error messages combined can reveal the deployment architecture.

## 3. Distinguishing Public Information and Operational Information

Not every error needs to be masked behind a generic message. Clients need to know whether the task succeeded and what they can do next. Operators need enough detail to find the root cause. These two goals should use two separate representations.

| Information | Client/API | Access-Controlled Operational Logs |
|---|---|---|
| Stable error code | Yes | Yes |
| Short, non-sensitive message | Yes | Yes |
| Request/correlation ID | Can be returned | Yes |
| Exit code or signal | Usually no | Yes if needed |
| Raw `stdout`/`stderr` | No | Only when needed, bounded and redacted |
| Full command line | No | Restricted; strip secrets and sensitive parameters |
| Absolute filesystem path | No | Only when needed for investigation, properly access-controlled |
| Stack trace | No | Can be stored in a separate, access-controlled error system |
| Environment variables | No | Never dump in full; log only necessary metadata |
| File content or tokens | No | Never log raw; use hashes/metadata when appropriate |

Public response design should follow the API contract. For example:

~~~json
{
  "error": {
    "code": "DOCUMENT_PROCESSING_FAILED",
    "message": "Unable to process the document. Please try again or contact support.",
    "requestId": "req_01J..."
  }
}
~~~

The client has an error code to display appropriate text or decide whether to retry. Operators use the request ID to look up corresponding internal logs. The response does not need to reveal the parser, binary, directories, or stack trace that failed.

## 4. Use Stable Error Codes Instead of Exception Messages

Exception messages are normally written for developers and can contain paths, inputs, SQL, commands, or runtime details. Never return `error.message`, `exception.ToString()`, `str(exc)`, or stack traces directly to clients.

Create a layer translating internal errors into business/public errors:

| Internal Error | Public Error Code | Appropriate Message |
|---|---|---|
| Executable missing or failed to launch | `PROCESS_UNAVAILABLE` | Processing service is currently unavailable. |
| Process returned a failure exit code | `PROCESS_FAILED` | Unable to complete the request. |
| Process exceeded timeout | `PROCESS_TIMEOUT` | The task took too long. |
| Invalid input file | `INVALID_INPUT_FILE` | File is not in a supported format. |
| Output exceeded limit | `OUTPUT_LIMIT_EXCEEDED` | Result exceeded processing limits. |
| Unexpected system error | `INTERNAL_ERROR` | An error occurred. Please try again later. |

Do not create distinct error codes for every exception class if doing so discloses excessive detail or destabilizes the API. Error codes should reflect actions the client can take, such as fixing input, retrying later, or contacting support.

Do not use generic messages to obscure validation errors that clients can correct. For instance, if a file format is unsupported, return a specific business-level public error. What must be avoided is placing raw technical details such as parser paths or stack traces in the response.

## 5. Catch Errors at the Child Process Boundary

The process launch boundary is the right place to collect exit status, `stdout`, `stderr`, runtime duration, and task identifiers. Here, translate technical failures into a structured internal result; the API layer receives only the public error code and request ID.

Node.js example using `spawn` with an argument array:

~~~js
import { spawn } from "node:child_process";

function runWorker(inputPath) {
  return new Promise((resolve, reject) => {
    const child = spawn(
      "/usr/local/bin/document-worker",
      ["--input", inputPath],
      {
        shell: false,
        cwd: "/srv/app/work",
        env: {
          PATH: "/usr/bin:/bin",
          LANG: "C.UTF-8"
        },
        stdio: ["ignore", "pipe", "pipe"]
      }
    );

    let stdout = "";
    let stderr = "";

    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");

    child.stdout.on("data", chunk => {
      stdout = appendBounded(stdout, chunk, 8192);
    });

    child.stderr.on("data", chunk => {
      stderr = appendBounded(stderr, chunk, 8192);
    });

    child.on("error", error => {
      reject({
        kind: "SPAWN_ERROR",
        cause: error,
        stdout,
        stderr
      });
    });

    child.on("close", (code, signal) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject({
          kind: "PROCESS_FAILED",
          code,
          signal,
          stdout,
          stderr
        });
      }
    });
  });
}
~~~

This example only illustrates keeping results internal; `appendBounded` must be implemented to cap actual bytes, not merely character counts. In real applications, add timeouts capable of terminating the process, backpressure handling, total output caps, and child-process management when requests are cancelled.

The API layer must not serialize this internal error object. It receives only a mapped error code and returns a stable response. Also ensure `inputPath` has been validated and is never an arbitrary raw path from the client.

## 6. Do Not Use Shell Command Strings to Process Output

Some APIs accept a command string and invoke a shell. This can cause untrusted data to be interpreted as shell syntax while also causing output to contain command lines and sensitive parameters.

Prefer APIs that launch executables directly with an argument array and `shell=false` (or the runtime's equivalent). Never concatenate input into a command string and try to sanitize it afterward.

Python example:

~~~python
import subprocess

result = subprocess.run(
    ["/usr/bin/file-inspector", "--brief", validated_path],
    shell=False,
    capture_output=True,
    text=True,
    timeout=10,
    check=False,
)
~~~

`capture_output=True` collects both `stdout` and `stderr` for internal application handling. `text=True` decodes output using the runtime's chosen encoding; if encoding is uncertain, configure it explicitly or handle raw bytes. `timeout` limits wait time at the API level, though you must check how the runtime handles child/descendant processes in the deployment environment.

Even without a shell, an executable's output remains untrusted. A program can print echoed input data, file contents, paths, or control characters. Never return `stdout`/`stderr` directly merely because the command was invoked safely.

## 7. Cap stdout and stderr Before Storing or Processing

A malfunctioning process can produce massive, continuous, or endless output. If the application buffers all output in memory, it can exhaust RAM or generate oversized logs. Limits must be applied while reading streams.

Recommended limits:

- Maximum bytes for `stdout`.
- Maximum bytes for `stderr`.
- Maximum combined bytes across both streams.
- Maximum process execution duration.
- Concurrent process count and queue depth.
- Size of generated output files.
- Maximum lines or records permitted for processing.
- Worker CPU and memory limits.

When thresholds are exceeded, stop reading or terminate the process per policy; record `OUTPUT_LIMIT_EXCEEDED` and the request ID. Do not continue collecting unbounded output solely to create a complete log. If keeping partial output for investigation is needed, retain a bounded prefix/suffix and clearly mark it as truncated.

Watch `stdout` and `stderr` separately: each stream may individually remain under its threshold while their sum exceeds the quota. Also handle backpressure so the process does not hang due to a full pipe or the application failing to read streams.

## 8. Do Not Expose Absolute Paths, Relative Paths, or Internal Paths

File paths can disclose deployment layout:

- Application root and release directories.
- Operating system usernames or home directories.
- Container names, mount points, and volumes.
- Locations of configs, secrets, logs, backups, or temporary files.
- Tenant, customer, or project directory names.
- Build, package manager, and framework versions.
- Internal paths of workers or other services.

Example response to avoid:

~~~json
{
  "error": "Cannot open /srv/app/releases/2026-12-12/current/private/uploads/customer-42/report.pdf"
}
~~~

Replace with a stable error code and request ID:

~~~json
{
  "error": {
    "code": "FILE_PROCESSING_FAILED",
    "message": "Unable to process the uploaded file.",
    "requestId": "req_01J..."
  }
}
~~~

If users need to know which file failed, return a sanitized display name or server-generated file ID, never an absolute path. Original filenames are also untrusted data; they can contain path separators, control characters, confusing Unicode, or personal data.

Do not return internal relative paths either, such as `../../var/tmp/job-123/input.bin`. Relative paths can still expose layout or hint at traversal. If the API needs to reference a file, use an opaque identifier and verify ownership on the server.

## 9. Internal Paths in Exceptions and Logs

Filesystem exceptions often include paths. For example, `ENOENT`, `EACCES`, `FileNotFoundException`, or `IOException` can contain filenames and directories. Never return verbatim exception messages to clients.

In internal logs, paths should also be handled purposefully:

- Log storage keys or file IDs instead of absolute paths if sufficient for investigation.
- If paths are necessary, log them only in logs with proper access controls and retention.
- Redact user home directories, tenant names, or path segments containing personal data.
- Never log file contents or secrets in exception context.
- Never send paths to widely accessible analytics, metric labels, or tracing attributes.
- Use error codes and request IDs to correlate with other events.

Do not rely on simple regex-based path redaction when supporting multiple OSes, symlinks, separators, and Unicode. It is better to capture structured metadata (storage ID, less-sensitive tenant ID, operation type) from the start rather than logging raw paths and trying to scrub them later.

## 10. Distinguish Client-Supplied Paths from Server-Generated Paths

Client filenames or paths must never be treated as real filesystem paths. Multipart filenames, query parameters, JSON fields, or messages can contain separators, control characters, path traversal, or system-like names.

Safe design:

1. Accept filenames strictly as metadata, never directly as filesystem paths.
2. Extract basenames using a library supporting separators for all target platforms.
3. Enforce length, control character, and Unicode policies.
4. Generate random server-managed storage keys.
5. Store the sanitized original filename separately for display if required by business logic.
6. Resolve paths against a fixed storage root and verify containment before opening files.
7. Never return actual paths in errors or API responses.

Illustrative Python example:

~~~python
from pathlib import Path
import secrets

STORAGE_ROOT = Path("/srv/app/private-files").resolve()

def allocate_storage_path():
    key = secrets.token_hex(24)
    candidate = (STORAGE_ROOT / key).resolve()

    if candidate.parent != STORAGE_ROOT:
        raise RuntimeError("STORAGE_PATH_POLICY_VIOLATION")

    return key, candidate
~~~

This example generates a server-controlled filename inside a fixed root directory. Real applications must account for symlinks, directory permissions, race conditions, and safe file-creation operations (e.g., exclusive creation without following symlinks). Checking a path's string prefix is insufficient to prove containment.

## 11. Do Not Let stdout/stderr Leak into Responses Indirectly

Leaks occur not only when code explicitly writes `response.send(stderr)`. They can also occur through:

- Middleware automatically serializing exceptions.
- Debug mode or development error pages enabled in production.
- Reverse proxies forwarding upstream error bodies verbatim.
- API gateways forwarding bodies from workers/services.
- GraphQL resolvers placing `error.message` or `extensions.exception` into responses.
- Job status endpoints returning log tails or process output.
- Download endpoints serving log files or diagnostic bundles to users.
- WebSocket/SSE emitting events containing exception objects.
- Frontends rendering toast notifications directly from `error.message`.
- Monitoring links or support pages letting clients read overly broad logs.

Audit every error and job-status path, not only the process-spawning handler. Establish a unified error boundary at the API layer; disable public stack traces/debug pages in production; control content returned by gateways and middleware.

For background tasks, clients should only receive business statuses such as `queued`, `running`, `completed`, `failed` along with public error codes. If a support portal exists, access to detailed logs must be separately authenticated and authorized.

## 12. Classify Output and Design Separate DTOs

Do not reuse the same object for logs, API responses, and UI. Create dedicated DTOs for each purpose.

Internal result example:

~~~ts
type InternalProcessResult = {
  exitCode: number | null;
  signal: string | null;
  stdoutPreview: string;
  stderrPreview: string;
  durationMs: number;
  executableId: string;
  requestId: string;
};
~~~

Public DTO:

~~~ts
type PublicTaskResult = {
  status: "completed" | "failed";
  errorCode?: "PROCESS_FAILED" | "PROCESS_TIMEOUT";
  message?: string;
  requestId: string;
};
~~~

Never serialize `InternalProcessResult` directly as a response. Use an explicit mapper:

~~~ts
function toPublicResult(internal, publicRequestId) {
  if (internal.exitCode === 0) {
    return {
      status: "completed",
      requestId: publicRequestId
    };
  }

  return {
    status: "failed",
    errorCode: "PROCESS_FAILED",
    message: "Unable to complete the request.",
    requestId: publicRequestId
  };
}
~~~

In practice, the mapper must handle timeouts, spawn errors, cancellations, validation failures, and system errors distinctly. Never pass internal objects into responses via spread operators such as `{...internal, status: "failed"}`, as changing internal fields can accidentally expose sensitive attributes.

## 13. Safe Logging: Useful Without Flooding

Internal logs are the right place for diagnostics, but that does not mean everything from a process should be recorded verbatim.

A useful log event may contain:

- Timestamp and request/correlation ID.
- De-sensitized user/tenant reference.
- Executable ID or worker type, without necessarily the full command line.
- Operation type and file ID/storage key.
- Exit code, signal, duration, and timeout state.
- Output size, truncated flag, and error category.
- Worker/parser version and policy version.
- Validation or scan results as codes.

Before logging `stdout`/`stderr`:

1. Determine whether streams can contain inputs, PII, tokens, or secrets.
2. Strip or redact sensitive fields by schema, not solely by pattern.
3. Cap bytes and line counts.
4. Escape control characters and newlines to prevent log injection.
5. Never write binary or raw file data.
6. Enforce retention, encryption at rest, and access controls.
7. Never expose sensitive logs in dashboards or support tools with broad access.

If retaining full output is necessary for investigation, store it in a separate diagnostic artifact that is encrypted, short-lived, and restricted to support/incident-response roles. Log the artifact's reference ID; never expose a freely accessible public URL.

## 14. How Do Log Redaction and Log Encoding Differ?

These two steps solve different problems:

- **Redaction:** removing or replacing sensitive data such as tokens, passwords, connection strings, or PII.
- **Log encoding/escaping:** safely representing special characters so data cannot forge extra log lines, fields, or event structures.

For example, if a process prints a filename containing a newline, unescaped text logs can forge a line looking like a new event. If a process prints a token, escaping newlines does not remove the token. Both redaction and format-appropriate log encoding are required.

Prefer structured logging with typed fields and standard serializers. Never concatenate raw `stderr` strings into log messages. If the logger supports JSON, put data into a dedicated field and cap its size. However, JSON serialization does not redact automatically; the application must still strip sensitive data before logging.

## 15. Avoid Unintentional Information Disclosure via Status Codes and Timing

Status codes should reflect API-level error categories without introducing unnecessary distinctions that help attackers probe internal state. For example, returning different errors for an existing forbidden file path versus a non-existent file path can create a filesystem enumeration oracle if clients can probe arbitrary paths.

Use business-level public error codes and verify authorization before revealing resource state. Never return `permission denied`, `mount unavailable`, or `binary missing` details. If an endpoint is permitted to return `404` for non-existent resources, consider returning the same response for resources the user lacks permission to view per anti-enumeration policy.

Timing can also leak information if error branches have noticeably different latencies. Not every endpoint requires constant-time behavior, but for tokens, secrets, or resource enumeration, evaluate timing observability and design responses appropriately.

## 16. Handling Timeouts, Cancellation, and Process Crashes

Processes can time out, be killed, receive signals, lose pipes, or crash. These states should be mapped to distinct internal and public codes if the client needs different actions.

Mapping example:

| Event | Internal Category | Public Response |
|---|---|---|
| Executable failed to launch | `SPAWN_FAILED` | `PROCESS_UNAVAILABLE` |
| Non-zero exit code | `NON_ZERO_EXIT` | `PROCESS_FAILED` |
| Deadline exceeded | `TIMED_OUT` | `PROCESS_TIMEOUT` |
| Request cancelled | `CANCELLED` | `cancelled` status if supported by API |
| Output exceeded quota | `OUTPUT_LIMIT` | `PROCESS_OUTPUT_LIMIT` |
| Worker crashed | `WORKER_CRASHED` | `PROCESS_FAILED` or equivalent stable code |

Never include signal names, process IDs, binary paths, or `stderr` in responses. Log necessary details with the request ID and timestamp. Ensure the process is truly terminated and no child processes keep running in the background after the request ends.

## 17. Designing Controlled Diagnostic Endpoints

Some systems require endpoints for admins/support to download logs or view progress. Such endpoints expose deeper information and therefore require their own threat model.

Conditions:

- Only appropriate support/admin roles can access them.
- Authorization is enforced server-side per job and per tenant.
- Never allow users to choose filesystem paths or commands.
- Serve diagnostic artifacts via random IDs, short expirations, and controlled permissions.
- Redact secrets and PII before generating artifacts.
- Limit size, download counts, and retention.
- Audit who viewed or downloaded diagnostic data.
- Never use long-lived public URLs or guessable tokens.

Never use a query parameter like `debug=true` to turn on verbose output. Debug access must be gated by authentication, authorization, environment, and auditing.

## 18. End-to-End Example: Processing Files Without Exposing Paths

Illustrative flow:

~~~text
Client upload
    |
    v
API authenticates + validates file metadata
    |
    v
Server generates storage key and internal path
    |
    v
Worker processes file (stdout/stderr captured with bounds)
    |
    +---- success ----> Store result and status completed
    |
    +---- failure ----> Log redacted diagnostics
                           |
                           v
                    Public error code + request ID
                           |
                           v
                        Client
~~~

Handler example:

~~~js
async function processDocumentEndpoint(request, response) {
  const requestId = createRequestId();

  try {
    const input = await validateAndStoreUpload(request.file);
    const result = await runDocumentWorker(input.storageKey);

    if (result.exitCode !== 0) {
      logProcessFailure({
        requestId,
        storageKey: input.storageKey,
        exitCode: result.exitCode,
        stderr: redactAndLimit(result.stderr, 4096)
      });

      return response.status(422).json({
        error: {
          code: "DOCUMENT_PROCESSING_FAILED",
          message: "Unable to process the document.",
          requestId
        }
      });
    }

    return response.json({
      status: "completed",
      documentId: input.documentId,
      requestId
    });
  } catch (error) {
    logInternalFailure({
      requestId,
      category: classifyInternalError(error),
      diagnosticId: storeRestrictedDiagnostic(error)
    });

    return response.status(500).json({
      error: {
        code: "INTERNAL_ERROR",
        message: "An error occurred. Please try again later.",
        requestId
      }
    });
  }
}
~~~

Examples must be adapted to actual frameworks and workflows. `storeRestrictedDiagnostic` must strip secrets, bound size, and store in an access-controlled repository; do not store raw exceptions if they contain sensitive payloads. If the error is a client validation failure, return the appropriate status and error code instead of always returning `500`.

## 19. Testing for stdout, stderr, and Path Leaks

Tests must verify the final response, not only logger or mapper functions.

### Process Output Tests

- Process succeeds, yet `stdout` contains paths, mock tokens, or sensitive data.
- Process fails, and `stderr` contains stack traces, command lines, or environment paths.
- Output contains newlines, tabs, ANSI escapes, control characters, or very long strings.
- Process hangs, floods output, or writes concurrently to both streams.
- Process returns various exit codes, signals, or spawn errors.
- Process output echoes user-supplied data.

Expected outcome: responses contain only public error codes, safe messages, and request IDs; verbatim output never appears in responses.

### Path and Exception Tests

- Non-existent files, permission denied, and paths outside storage root.
- Filenames containing `../`, backslashes, homoglyph Unicode, newlines, or extreme lengths.
- Exceptions containing absolute paths, home directories, container mounts, or source paths.
- Symlinks or race conditions resolving paths outside the root.
- Download APIs return file IDs, never storage paths.

### Indirect Channel Tests

- Debug pages, middleware, and global exception handlers.
- Reverse proxy/API gateway upstream errors.
- GraphQL errors and WebSocket/SSE events.
- Job status endpoints, support pages, and diagnostic downloads.
- Frontend toast/error components.
- Logs, traces, metrics, and alert payloads.

Use dummy markers such as `INTERNAL_PATH_MARKER`, `STDERR_SECRET_MARKER`, and `STACK_TRACE_MARKER` in test fixtures, then assert they never appear in public responses. Never use real secrets in tests.

## 20. Implementation Checklist

- [ ] Never serialize `stdout`, `stderr`, exception messages, or stack traces directly into responses.
- [ ] Stable public error codes and business-level messages are defined.
- [ ] Responses include a request/correlation ID to support internal lookup.
- [ ] Internal process results and public responses use separate DTOs.
- [ ] Never return command lines, process IDs, signals, or environment details unless required by the client.
- [ ] Never return absolute/relative paths, source paths, temp paths, or storage roots.
- [ ] Clients reference files via opaque IDs; the server verifies ownership upon access.
- [ ] `stdout`/`stderr` are captured with byte, time, and concurrency limits.
- [ ] Processes actually time out/cancel; child processes and backpressure are handled.
- [ ] Processes are invoked via proper executable/argument APIs; never concatenate raw input into shell commands.
- [ ] Internal logs redact secrets/PII and escape control characters to prevent log injection.
- [ ] Diagnostic artifacts have identifiers, encryption, retention, and access control.
- [ ] Debug modes and public stack traces are disabled in production.
- [ ] Middleware, gateways, GraphQL, WebSockets, and job status endpoints do not forward raw errors.
- [ ] Tests verify responses using dummy markers for paths, `stderr`, `stdout`, and stack traces.
- [ ] Monitoring tracks timeouts, output quotas, process failures, and policy violations.

## 21. Conclusion

`stdout`, `stderr`, exceptions, and filesystem paths are internal diagnostic data, not default response content. Translate technical failures into stable public error codes, return concise messages and request IDs, and store process details in access-controlled log/diagnostic channels. Bound output, redact secrets/PII, encode log data, and prevent middleware or gateways from forwarding raw errors. Use opaque file IDs instead of paths, enforce permissions on diagnostic endpoints, and test all direct and indirect response paths.
