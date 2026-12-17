# Cleaning Up Temporary Files and Outputs on Errors

This lesson falls within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **File and path input** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. These controls prevent injection, XSS, dangerous file handling, and data leaks through logs, APIs, and shells.

Tasks that receive uploads, extract archives, convert images/documents, generate reports, or export data typically create temporary files and intermediate output files. If processing fails partway through, those files can remain on disk, get served as complete results, consume capacity, leak sensitive data, or get overwritten by another request. Cleanup is therefore an integral part of security and data-integrity design, not merely maintenance work.

The core principle is that **each task owns a dedicated temporary area, publishes output only after completion, and always cleans up its temporary area on every controllable exit path**. Cleanup must target only the exact resources created by the task, never relying on user-supplied filenames. When errors occur, preserve the original error, reclaim resources, delete incomplete outputs, and return a safe response to the client.

## 1. What Risks Do Temporary Files and Partial Outputs Create?

Temporary files are typically used to buffer uploads, hold conversion intermediates, store extracted entries, or stage generated data. Intermediate outputs can be `.part` files, unfinished renders, partially written files, or directories holding multiple report components.

If a task fails without proper cleanup, several issues can arise:

- **Data leakage:** Uploaded files, decrypted documents, exports, or sensitive contents remain inside shared directories.
- **Publishing incomplete results:** Users download a file containing partial data while the system marks it successful.
- **Overwriting or mixing data between requests:** Concurrent tasks share temporary filenames or staging directories.
- **Storage exhaustion:** Repeated failed requests leave behind temporary files, filling filesystems or quotas.
- **Path traversal during cleanup:** Client-controlled filenames are concatenated into delete paths, causing the application to delete outside the intended directory.
- **Race conditions or symlink attacks:** Attackers modify files/directories between validation and open/delete steps.
- **Leakage via logs and errors:** Error messages expose absolute paths, internal filenames, sensitive content, or stack traces.

Cleanup cannot replace least privilege, path validation, capacity limits, or access control. It acts as an additional protective layer over the resource lifecycle.

## 2. Lifecycle Model: Create, Process, Publish, Clean Up

A file-processing task should follow an explicit lifecycle:

1. Create a dedicated temporary directory with a server-generated name and minimal permissions.
2. Create intermediate files using exclusive creation rather than reopening names that might already exist.
3. Write and process contents inside the staging area; enforce size, time, and structural limits.
4. Verify the result: parseable, valid format, complete data, and compliant with business rules.
5. Publish the complete output via an atomic operation on the same filesystem where possible.
6. Clean up temporary files and the task's directory inside a `finally` block or equivalent cleanup hook.
7. If the process terminates abruptly, a controlled orphan-cleanup job handles leftovers based on TTL and task state.

Diagram:

~~~mermaid
flowchart TD
  A[Receive request] --> B[Create dedicated staging area]
  B --> C[Write temporary file]
  C --> D[Parse, validate, transform]
  D --> E{Result valid?}
  E -- No --> F[Mark failed]
  F --> G[Delete partial output and temp files]
  E -- Yes --> H[Close and flush file]
  H --> I[Publish complete output]
  I --> J[Clean up staging area]
  G --> K[Return safe error]
  J --> L[Return result]
~~~

Crucially, the final output never becomes visible as a valid result before the task finishes. If retaining a file for failure investigation is required, move it to a quarantine area with restricted permissions and clear retention limits; never leave it in public directories or shared temp folders.

## 3. Create Dedicated, Unpredictable Temporary Areas

Do not create temporary files with fixed names such as `upload.tmp`, `result.tmp`, or concatenated timestamps. Two concurrent requests can collide on the same name; attackers can predict names and pre-create files or symlinks.

Use runtime/OS APIs to create temporary directories or files:

- Generate sufficiently strong random names at the system level.
- Create files in exclusive mode, failing if the name already exists.
- Restrict read/write permissions to only the necessary service account—for example, `0600` for files and restricted modes for directories on Unix-like systems.
- Apply equivalent ACLs on Windows.
- Create a separate directory per job/request rather than placing all files inside a shared folder.
- Never place temporary files inside the web root, static asset directories, or browser-accessible download paths.

Node.js example:

~~~js
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";

const jobDir = await fs.mkdtemp(
  path.join(os.tmpdir(), "document-job-")
);
const tempPath = path.join(jobDir, "output.part");

const handle = await fs.open(tempPath, "wx", 0o600);
try {
  await handle.writeFile(outputBuffer);
  await handle.sync();
} finally {
  await handle.close();
}
~~~

This example demonstrates creating a random directory and opening the file with the `wx` flag, meaning exclusive creation that refuses to overwrite an existing file. Here `outputBuffer` is assumed to fit within memory limits; for large payloads, use streams with backpressure and byte limits. Mode `0o600` applies on systems supporting Unix-style modes; on Windows, verify effective ACLs.

Even when temporary directories sit inside a shared `/tmp`, each job must have its own subdirectory with an unpredictable name and restricted permissions. Never use legacy temp-name APIs that generate a name first and open the file afterward; the gap between those two calls creates a race condition.

## 4. Never Use User-Supplied Filenames as Cleanup Paths

Upload filenames or output names sent by clients are metadata only. Never concatenate them directly into temporary file paths or delete commands:

~~~js
// Unsafe: userFileName may contain path traversal or separators.
const tempPath = path.join(tempRoot, userFileName);
// ...
await fs.rm(path.join(tempRoot, userFileName));
~~~

Instead, have the server generate a random job ID and use it to name the temporary directory/file. User-provided original names are stored solely as validated metadata and used only for display or safe download header generation via framework APIs.

Cleanup must receive an internal handle or path generated by the task itself. Never accept `cleanupPath` from requests, query parameters, headers, message queues, or database filenames unless strictly bound to the job owning that resource.

If verifying that a path lies within a permitted base directory is needed, use path APIs to resolve and inspect directory relationships:

~~~js
const root = path.resolve(temporaryRoot);
const candidate = path.resolve(root, generatedJobName);
const relative = path.relative(root, candidate);

if (
  relative === "" ||
  relative.startsWith("..") ||
  path.isAbsolute(relative)
) {
  throw new Error("Staging path lies outside permitted area");
}
~~~

This is solely a lexical containment check on normalized paths. It does not by itself prevent symlinks inside the directory tree or filesystem mutations between validation and execution. Parent areas must be write-protected by the application; in environments where attackers share filesystem permissions, use directory-handle-based APIs and no-follow-symlink options where supported by the platform.

## 5. Clean Up in `finally` and Preserve the Original Error

Cleanup must execute on success, parse errors, write errors, timeouts, and cancellations. `try`/`finally` blocks ensure cleanup runs whenever control leaves the block, including on exceptions:

~~~js
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";

async function processDocument(inputBuffer) {
  const jobDir = await fs.mkdtemp(
    path.join(os.tmpdir(), "convert-job-")
  );
  const tempPath = path.join(jobDir, "converted.part");
  let operationError = null;

  try {
    const handle = await fs.open(tempPath, "wx", 0o600);
    try {
      const converted = await convertDocument(inputBuffer);
      await handle.writeFile(converted);
      await handle.sync();
    } finally {
      await handle.close();
    }

    return await readValidatedOutput(tempPath);
  } catch (error) {
    operationError = error;
    throw error;
  } finally {
    try {
      await fs.rm(jobDir, { recursive: true, force: true });
    } catch (cleanupError) {
      logCleanupFailure({
        jobId: path.basename(jobDir),
        code: cleanupError.code
      });

      if (!operationError) {
        throw cleanupError;
      }
    }
  }
}
~~~

This example illustrates the pattern rather than a complete conversion pipeline. In production, ensure streams are closed, files are verified, and permissions are checked before returning data. The cleanup logic removes only the dedicated directory created by the job; never delete parent directories or use user-supplied names.

If both the main operation and cleanup fail, never let the cleanup failure mask the root cause. Record the cleanup failure via structured logging and preserve the original error as the primary outcome; if the main operation succeeded yet cleanup failed, report the cleanup state separately and handle it per operational policy. Never silently swallow cleanup failures, as they can leave sensitive data behind.

When managing multiple resources, close each handle explicitly or use abstractions supporting automatic closure. Always close streams/file descriptors before deleting files—especially on Windows, where open files typically cannot be deleted or renamed as expected.

## 6. Stage Output Before Publishing

Never write directly to the final output path while a task can still fail. If the process terminates midway, clients or other workers might observe a partial file and mistake it for a finished result.

Safer pattern:

1. Create a staging file inside a dedicated directory on the same filesystem as the final output destination.
2. Write the full contents and check for stream errors.
3. Flush/close the file; when high durability is required, sync contents and metadata using appropriate filesystem APIs.
4. Verify size, checksum, format, and access permissions.
5. Rename or publish the staging file to the final output via an atomic operation on the same filesystem.
6. Persist `COMPLETED` status metadata or return the download URL only after publishing succeeds.

Example:

~~~js
const stagingPath = path.join(privateStagingDir, "report.part");
const finalPath = path.join(outputRoot, generatedOutputId + ".json");

await writeCompleteFile(stagingPath, reportBytes);
await validateReportFile(stagingPath);
await fs.rename(stagingPath, finalPath);
~~~

`generatedOutputId` must be server-generated, never taken directly from requests. `privateStagingDir` and `outputRoot` must reside on the same filesystem if relying on atomic `rename`; cross-filesystem renames may fail or fall back to copying, losing atomicity. Define behavior when the destination already exists: some `rename` operations overwrite existing files. If overwrites are forbidden, use platform-appropriate non-overwriting publish primitives or locking/unique identifiers within a private output area.

Atomic `rename` ensures readers see either the old file or the complete new file rather than a half-written state under supported filesystem conditions. It does not by itself guarantee power-loss durability, prevent users with write access from replacing files, or substitute for content verification. Choose flush, locking, and durability levels based on system requirements.

For multi-file outputs, never assume multiple `rename` calls form a transaction. Write into a dedicated version/job directory, verify all components, and publish a manifest or version pointer as the final step. Consumers read only jobs marked complete with valid manifests.

## 7. What If Errors Occur After the HTTP Response Has Started?

When a server streams output directly to a client, some bytes may already be transmitted before an error occurs. Once headers or body bytes have been sent, the server generally cannot replace the response with a clean HTTP error page or recall bytes already received by the client.

For reports, archives, or exports requiring completeness:

- Create and verify the file in staging before starting the download response.
- Send success headers and stream the file only after the output is complete.
- If the stream fails after the response begins, abort the stream/close the connection per framework support and record failure; never pretend the file is complete.
- Never place partial files at public download paths.
- If the protocol supports resume/chunks, use a protocol with explicit checksums, offsets, and completion states.

For small JSON or HTML responses, build the body before sending headers whenever possible. For huge streams that cannot be buffered completely, design the protocol so clients detect completion and verify integrity, or stage the output in object storage and issue a download URL only after upload completes.

Never send stack traces, temporary paths, or partial file contents in error responses. Return an error code and correlation ID; write technical details solely to controlled logs.

## 8. Cleaning Up When Upload, Extraction, or Conversion Fails

An upload pipeline typically spans multiple stages and intermediate files:

~~~mermaid
flowchart LR
  A[Upload] --> B[Quarantine staging]
  B --> C[Size and type checks]
  C --> D[Decode / scan / transform]
  D --> E{All checks pass?}
  E -- No --> F[Delete staging and partial output]
  E -- Yes --> G[Publish validated object]
  G --> H[Persist metadata]
~~~

At each stage, track which resources were created and who is responsible for cleanup:

- Interrupted upload: close the stream and delete the partially received file.
- Invalid format: delete staging; never move the file into serving directories.
- Antivirus/parser error or timeout: keep in quarantine or delete per policy; never mark the file clean.
- Extraction failure: delete the job's extraction directory; never leave a partial directory tree in public output.
- Conversion failure: delete the `.part` output while retaining input according to retention policy and job status.
- Metadata write failure after publish: roll back output or mark orphan for reconciliation; never leave metadata reporting success when the file is missing.

For archives, validate each entry's path after normalization and bound total decompressed size, entry count, depth, and compression ratio. Never let entries create symlinks or write outside the staging directory. Cleanup removes only the job-owned staging directory—never use archive entry paths to determine which directory to delete.

## 9. Symlinks, Race Conditions, and Filesystem Permissions

Validating a path before opening or deleting it can introduce a TOCTOU (time-of-check to time-of-use) gap. If another process can alter directories, files, or symlinks within that window, the actual operation can hit a different target than the one checked.

Reduce this risk by:

- Placing staging directories under a service-owned parent directory that untrusted users or processes cannot write to.
- Creating job directories/names randomly using atomic OS APIs.
- Opening files with exclusive creation and no-follow-symlink options where supported by the runtime/platform.
- Refusing to follow symlinks created by input data or archives.
- Using directory handles and relative operations in environments requiring strong race protection rather than relying solely on `realpath` beforehand.
- Running workers under dedicated accounts with minimal read/write permissions and no rights to delete directories outside their work area.
- Avoiding cleanup based on broad wildcards or paths concatenated from external data.

Never execute shell commands like `rm -rf <user path>` or `del /s <user path>` to clean up files. Use filesystem APIs with constrained internal paths; if external tools must be invoked, pass argument arrays to a fixed executable and validate path arguments independently.

## 10. Orphan Cleanup After Crashes or Power Loss

`finally` blocks do not execute if a process is killed abruptly, power fails, or a container is terminated immediately. Therefore, systems need an independent mechanism to detect and clean up orphan files.

A safe janitor job should:

1. Scan only the configured staging directory, never all of `/tmp` or shared data folders.
2. Read server-generated job metadata: job ID, owner, start time, heartbeat, status, and lease.
3. Select only jobs past their TTL with no active lease/worker.
4. Verify the candidate still resides inside the staging area and belongs to the application.
5. Delete that exact job directory, record an audit event, and update cleanup state.
6. Bound the count/bytes processed per pass so the janitor itself does not cause overload.

Do not rely on file age alone: legitimate jobs can run for extended periods. Use heartbeats or time-bounded leases to distinguish active jobs from orphans. If metadata is inconsistent, quarantine/investigate rather than recursively deleting an unverified path.

Monitor temporary file counts, total capacity, oldest file age, cleanup failures, and orphan job counts. Set per-user/job quotas and alerting thresholds so repeated failures do not fill the filesystem.

## 11. Safe Error Handling and Logging

Error handling must help operators investigate incidents without leaking data or filesystem layouts.

Use structured logging for:

- Server-generated job ID/correlation ID.
- Task type and failing step.
- Categorized system error codes such as `ENOSPC`, `EACCES`, timeout, or invalid format.
- Cleanup status and counts of deleted bytes/files.
- Processing duration and final outcome.

Never log:

- Session cookies, access tokens, or secrets inside file contents.
- Entire upload payloads or document contents unless required.
- Absolute paths, internal directory names, or sensitive mount details in client responses.
- Raw stack traces or unhandled exception messages to end users.

Clients should receive stable errors—for example, `UPLOAD_PROCESSING_FAILED` alongside a correlation ID. Access-restricted internal logs may retain necessary stack traces, subject to retention and redaction policies. Never insert untrusted filenames into logs without sanitizing CR/LF and control characters, as they can forge log lines.

If cleanup fails, record it separately and alert according to data sensitivity. Never suppress the original error simply because cleanup also failed.

## 12. Common Mistakes

| Mistake | Why It Is Unsafe | Remediation |
|---|---|---|
| Using fixed filenames for all requests | Concurrent requests can overwrite or cross-read data | Random job/directory IDs with exclusive creation |
| Deleting files in `catch` using request-supplied names | Path traversal can delete outside temporary storage | Clean up via internal handles/paths owned by the job |
| Cleaning up only on success | Exceptions, timeouts, or cancellations leave partial files | Use `finally` blocks and a janitor job |
| Ignoring cleanup failures | Sensitive files may remain undetected | Emit logs/metrics and handle per policy |
| Writing directly to final output from the start | Consumers may read incomplete files | Stage first, then publish atomically |
| Using `rename` across different filesystems | May fail or fall back to non-atomic copy | Stage on the same filesystem as the destination |
| Checking paths with string prefixes | Can misidentify directory boundaries or miss symlinks | Resolve/relative containment and trusted parent directories |
| Deleting shared temp folders with wildcards | Can delete files belonging to other jobs or users | Dedicated directory per job; janitor driven by lease/TTL |
| Streaming responses then trying to render an error page | Already-sent headers/body cannot be recalled | Complete staging first or use integrity-aware protocols |
| Returning raw exceptions to clients | Leaks paths, stack traces, and internal data | Stable error codes and correlation IDs |

## 13. Testing Cleanup and Output Integrity

Do not test only the happy path. Deliberately inject failures at every step to verify temporary files are closed and removed, final outputs are never partially published, and original errors are preserved.

Test matrix:

| Scenario | Expected Outcome |
|---|---|
| Task succeeds | Output verified and published; staging cleaned up |
| Upload interrupted midway | Stream closed; partially received file deleted |
| Parser/decoder rejects input | Output not published; staging cleaned up |
| Out of disk space during write | Not marked successful; `.part` file handled and error categorized |
| Timeout/cancellation | Resources closed; cleanup runs; job does not remain completed |
| Process crash | Janitor detects orphan by lease/TTL and removes the right job |
| Two concurrent requests | No shared temporary files or cross-request data mixing |
| Filename with traversal/separators | Does not affect cleanup paths |
| Symlink appears in staging area | Not followed outside; operation rejected or isolated |
| Output destination already exists | No unauthorized overwrites |
| Rename/publish fails | Output not exposed as complete; staging cleaned up or quarantined |
| Cleanup also raises an error | Original error preserved; cleanup failure logged/alerted |
| Proxy/HTTP stream fails after starting | File not reported complete; client can detect transfer failure |
| Logs and error responses | No session, file content, absolute path, or stack trace exposure |

Tests should inspect the filesystem after each scenario: verify whether temp files remain, whether final outputs exist, whether sizes/checksums match, and whether job metadata aligns with actual state. Use dedicated sandbox directories in tests; never run cleanup tests against real data directories.

## 14. Review Checklist

- [ ] Each job uses a dedicated staging directory with a server-generated name and restricted permissions.
- [ ] Temporary files are created using safe APIs with exclusive create; no predictable names.
- [ ] Temp/output files never reside in the web root or public directories prior to verification.
- [ ] Client-supplied filenames are metadata only; never used directly as cleanup paths.
- [ ] Paths are confined within a trusted root; symlinks and TOCTOU are addressed.
- [ ] File handles and streams are always closed before deletion or publishing.
- [ ] Cleanup executes on success, exceptions, timeouts, and cancellations.
- [ ] Cleanup failures never mask original errors and are recorded under control.
- [ ] Outputs are staged, verified, and atomically published on the same filesystem where applicable.
- [ ] Policies for existing destinations and multi-file outputs use transaction/manifest designs.
- [ ] HTTP responses never expose partial files; stream failures carry explicit status.
- [ ] Janitor jobs rely on TTL/leases, delete only application-owned orphans, and enforce quotas.
- [ ] Logs/error responses never leak secrets, file contents, or absolute paths.
- [ ] Tests cover write failures, parse failures, timeouts, crashes, concurrency, symlinks, and cleanup failures.

## Conclusion

Cleaning up temporary files and outputs on errors is an essential part of a secure file-data lifecycle. Create dedicated staging areas with unpredictable names and least privilege, keep cleanup paths under server control, close resources, and execute cleanup inside `finally` blocks. Publish outputs only after writes and verification finish; use atomic publishing on the same filesystem where appropriate. Because `finally` cannot survive crashes, add a TTL/lease-driven janitor to safely remove orphans. On errors, delete partial outputs, preserve the original error, emit structured logs, and avoid exposing paths or sensitive content to clients.
