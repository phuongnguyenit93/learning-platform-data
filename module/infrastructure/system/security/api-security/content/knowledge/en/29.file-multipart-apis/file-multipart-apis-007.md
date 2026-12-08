# Deleting Temporary Files on Parser or Scan Failure

File uploads typically traverse multiple steps before becoming usable: receiving the multipart request, staging the file, parsing metadata or contents, decompressing if needed, scanning for malware, enforcing policies, and finally promoting to permanent storage. Along the way, the application can create numerous temporary files: initial upload copies, extracted archive entries, thumbnails, converted outputs, scanner scratch copies, and parser intermediate artifacts.

If a parser errors or an antivirus scanner fails and temporary files remain behind, unverified data can consume disk space, become unexpectedly accessible, or be reprocessed in an inconsistent state. Deleting too early can strip files out from under asynchronous workers; deleting from permanent storage by mistake can destroy valid files. Cleanup must therefore be tied directly to the upload lifecycle and clear ownership.

**Deleting temporary files on parser or scan failure** means ensuring every processing-only artifact is cleaned up when the flow ends—including on exceptions, timeouts, cancellations, or process crashes. Unverified files must never be published to users. If evidence must be retained or a scanner retry is pending, move the file into a durable, controlled quarantine/staging zone with its own retention period rather than leaving it indefinitely in a shared temporary directory.

In API Security, cleanup is not merely disk housekeeping. It is part of controlling untrusted data, preventing malicious files from lingering in servable areas, mitigating storage exhaustion, and ensuring audits accurately reflect processing outcomes.

## 1. Where Do Temporary Files Appear?

A multipart request can produce artifacts across multiple layers:

- **Servlet/container multipart staging:** frameworks or servlet containers may spool uploaded files to disk before controllers read `MultipartFile`.
- **Application staging:** the application copies raw bytes to a dedicated file for signature checks, hashing, parsing, or scanning.
- **Parser workspaces:** PDF, Office, image, or archive libraries create auxiliary files, caches, thumbnails, extracted text, and temporary indexes.
- **Archive extraction:** ZIP/TAR or container formats materialize one file per entry.
- **Antivirus workspaces:** scanners may create working copies, unpack archives, or cache signatures/scan artifacts.
- **Conversion pipelines:** thumbnailers, OCR engines, document converters, and media transcoders emit intermediate outputs.
- **Object storage multipart uploads:** incomplete multipart uploads can leave unfinalized parts or staging objects behind.
- **Async workers:** workers may create private temporary files during retries, scans, or reprocessing.

Not all artifacts are created by the controller. Calling `Files.delete(tempFile)` inside the controller alone is insufficient if parsers or containers write files elsewhere. Configure temporary directories, isolated workspaces, and component lifecycles explicitly.

### 1.1. Distinguishing Temporary Files, Quarantine, and Final Storage

Three storage categories require distinct purposes and access controls:

| Category | Purpose | Access Control and Lifecycle |
|---|---|---|
| Temporary workspace | Single-request/job processing: parse, extract, scan, convert | Readable only by the owning service/worker; deleted when the job ends. |
| Durable quarantine/staging | Holds files without a verdict, detected malicious files, or files under investigation | Non-public; restricted access, encrypted, audited, with dedicated TTL/retention. |
| Final storage | Files passing validation and scanning, eligible for business delivery | Published only after policy passes; read permissions verified on every access. |

Never expose quarantine directories publicly even behind unguessable URLs. Never treat temp directories as long-term worker storage. A malware-flagged file may remain in quarantine per incident procedures, while working copies and extracted artifacts must still be cleaned up.

## 2. Scenarios Requiring Cleanup

Cleanup must execute along every exit path of the flow, not only on success.

| Scenario | Example | Action on Temporary Workspace |
|---|---|---|
| Parser succeeds, scan clean | PDF parses cleanly and scanner returns `CLEAN` | Clean up raw copies, extracted files, and parser artifacts after required files are promoted. |
| Parser error | Corrupt file, unsupported format, parser throws exception | Delete workspace and all artifacts; retain only metadata/fingerprints needed for audit. |
| Parser timeout or crash | File hangs parser or process is killed | Stop worker, clean up workspace after process exits; mark job failed. |
| Scanner detects malware | `INFECTED`/`MALICIOUS` verdict | Do not publish; move retained copy to quarantine per policy, then clean working workspace. |
| Scanner timeout/unavailable | No reliable verdict received | Fail closed; do not publish. Clean working copies, or move source to durable quarantine with TTL if retries apply. |
| Schema/policy validation failure | Invalid MIME type, decompressed size exceeded | Delete workspace; audit reason code. |
| Client cancels request | Client disconnects during upload or parse | Abort processing where possible and clean workspace. |
| Database/storage error | Unable to persist state or promote file | Clean temp by ownership; handle orphaned objects/staging via compensation and sweepers. |
| Process restart | JVM/container crashes unexpectedly | Sweeper locates orphaned workspaces past TTL and cleans by lease/state. |

Crucially, distinguish **malware detected** from **scan failed**. Malware detected is a verdict from the scanner; scan failed means no verdict was obtained. Neither permits promoting the file to final storage, though quarantine and retry policies may differ.

## 3. Designing Lifecycle and Upload States

Cleanup decisions should not rely merely on filenames or catching an exception. Every upload/job needs explicit state, ownership, and timestamps to distinguish in-use files from expired artifacts.

A reference state machine:

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> STAGED: upload complete
    RECEIVING --> CLEANUP_PENDING: request failed/cancelled
    STAGED --> PARSING
    PARSING --> SCANNING: valid parse
    PARSING --> REJECTED: parser/schema error
    SCANNING --> CLEAN: clean scanner verdict
    SCANNING --> QUARANTINED: malware detected
    SCANNING --> SCAN_FAILED: technical scanner error
    CLEAN --> PROMOTING
    PROMOTING --> AVAILABLE: final storage + metadata commit
    PROMOTING --> CLEANUP_PENDING: promote/commit error
    REJECTED --> CLEANUP_PENDING
    SCAN_FAILED --> QUARANTINED: retry/investigation needed
    SCAN_FAILED --> CLEANUP_PENDING: do not retain source file
    QUARANTINED --> CLEANUP_PENDING: retention expired or handled
    AVAILABLE --> [*]
    CLEANUP_PENDING --> DELETED: cleanup succeeded
    CLEANUP_PENDING --> CLEANUP_RETRY: transient delete error
    CLEANUP_RETRY --> DELETED: retry succeeded
    CLEANUP_RETRY --> CLEANUP_RETRY: still failing, backoff
```

Define states unambiguously per system semantics. For example, `AVAILABLE` is set only after the file is promoted and required metadata commits. `QUARANTINED` never permits user downloads. `CLEANUP_PENDING` indicates artifacts marked for deletion whose removal is not yet confirmed.

### 3.1. Give Every Upload Its Own Workspace

Create a dedicated random directory per request or job outside the web root, accessible only to the service account. All raw upload copies, parser outputs, extracted files, and intermediate thumbnails should reside inside this workspace whenever libraries support specifying a path.

Never name temporary files using client-supplied filenames. Names like `../../public/avatar.jpg`, anomalous Unicode, or duplicate upload names must never govern storage paths. Use UUID/random names for workspaces and artifacts; store original filenames strictly as encoded/sanitized display metadata.

Example layout:

```text
private-temp/
  upload-6f9b.../
    source.bin
    parser/
      extracted-001.tmp
      thumbnail.tmp
    scanner/
      scan-copy.tmp
```

Workspaces must have tight permissions, bounded capacity and quotas, and must never be mounted read-write into public web servers. In containerized environments, use dedicated ephemeral volumes with disk and inode limits.

### 3.2. Bind Ownership

Each workspace should bind `uploadId`, `jobId`, `ownerService`, state, and creation time. Only the worker holding an active lease or the cleanup service may delete that workspace. Never allow another request to delete files by passing arbitrary paths or workspace names.

In asynchronous flows, never pass a local temp path from the request thread to another worker and immediately close the workspace. Instead, hand off ownership explicitly via job records and durable staging/quarantine objects, or hold the workspace via a lease for co-located volume workers. Workers clean up only upon reaching a terminal state with no remaining consumers.

## 4. Cleanup in Java with `try-with-resources`

`try/finally` or `try-with-resources` ensures cleanup runs whether code exits normally or via exception. Implementing `AutoCloseable` on a workspace abstraction makes temporary file lifecycles explicit and hard to forget.

Example creating an isolated filesystem workspace:

```java
public final class TempWorkspace implements AutoCloseable {
    private final Path directory;
    private boolean closed;

    private TempWorkspace(Path directory) {
        this.directory = directory;
    }

    public static TempWorkspace create(Path trustedTempRoot) throws IOException {
        Path root = trustedTempRoot.toRealPath();
        Path directory;

        try {
            FileAttribute<Set<PosixFilePermission>> permissions =
                PosixFilePermissions.asFileAttribute(
                    PosixFilePermissions.fromString("rwx------"));
            directory = Files.createTempDirectory(root, "upload-", permissions);
        } catch (UnsupportedOperationException ex) {
            // On OSes without POSIX attributes,
            // enforce equivalent ACLs at deployment level.
            directory = Files.createTempDirectory(root, "upload-");
        }

        if (!directory.toAbsolutePath().normalize().getParent().equals(root)) {
            throw new IOException("Temporary workspace escaped configured root");
        }
        return new TempWorkspace(directory);
    }

    public Path directory() {
        if (closed) {
            throw new IllegalStateException("Workspace is closed");
        }
        return directory;
    }

    public Path createFile(String suffix) throws IOException {
        if (closed) {
            throw new IllegalStateException("Workspace is closed");
        }
        return Files.createTempFile(directory, "artifact-", suffix);
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        if (Files.isSymbolicLink(directory)) {
            throw new IOException("Workspace path unexpectedly became a symbolic link");
        }
        if (!Files.exists(directory, LinkOption.NOFOLLOW_LINKS)) {
            closed = true;
            return;
        }

        Files.walkFileTree(directory, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(Path dir, IOException error)
                    throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(dir);
                return FileVisitResult.CONTINUE;
            }
        });
        closed = true;
    }
}
```

Adapt this example to your OS and filesystem. POSIX permission `rwx------` restricts access to the owner on Linux/Unix; Windows requires equivalent ACLs. `trustedTempRoot` must be provisioned and protected by deployment outside the web root, preventing untrusted users from creating symlinks or modifying parent directories. `walkFileTree` does not follow symlinks by default; the visitor deletes the symlink entry itself rather than traversing its target. Never add `FOLLOW_LINKS` when cleaning workspaces holding untrusted files.

In Java, key imports for this example include `java.io.IOException`, `java.nio.file.*`, `java.nio.file.attribute.*`, `java.nio.file.FileVisitResult`, `java.nio.file.SimpleFileVisitor`, and `java.nio.file.attribute.BasicFileAttributes`.

### 4.1. Why Use `try-with-resources`?

```java
UploadResult processUpload(MultipartFile upload) throws IOException {
    try (TempWorkspace workspace = TempWorkspace.create(privateTempRoot)) {
        Path source = workspace.createFile(".bin");
        try (InputStream input = upload.getInputStream()) {
            Files.copy(input, source, StandardCopyOption.REPLACE_EXISTING);
        }

        ParsedDocument parsed = parser.parse(source, workspace.directory());
        ScanResult scan = scanner.scan(source);

        if (!scan.isClean()) {
            throw new UploadRejectedException("File did not pass security scan");
        }

        return fileService.storeValidatedContent(source, parsed);
    }
}
```

When the parser throws an exception, the scanner times out, or business validation rejects the file, `close()` still executes. If both processing and cleanup throw exceptions, Java preserves the primary exception and records the cleanup failure as a suppressed exception. Log suppressed exceptions appropriately and schedule a cleanup retry if files remain.

`storeValidatedContent` must copy/stream validated content to final storage safely before the workspace closes; never return a `Path` pointing inside the workspace for use after the method exits. If file storage and metadata live in separate systems, handle orphaned objects/metadata via compensation or an outbox.

### 4.2. Never Swallow Cleanup Exceptions

Avoid writing:

```java
try {
    Files.deleteIfExists(tempFile);
} catch (IOException ignored) {
    // ignored
}
```

Swallowing deletion failures leaves the system unaware that the file remains and deprives the sweeper of retry state. Log `CLEANUP_FAILED` with workspace ID, error type, and retry count; avoid including raw file paths or user data in logs.

## 5. Safe Recursive Directory Deletion

Parsers or archive extractors can create nested subdirectories. Deleting only the source file is insufficient; delete all artifacts created for the job inside the workspace.

When deleting recursively:

- Delete only under service-created workspaces; never accept root paths from requests.
- Normalize paths and verify the workspace resides under the trusted temp root.
- Never follow symbolic links during traversal.
- Never traverse into mount points or out-of-scope storage if nested mounts are possible in the environment.
- Never use client-supplied filenames in deletion paths.
- Handle per-entry errors and schedule cleanup retries.
- Avoid naive `Files.walk(...).sorted(reverseOrder())` when symlink control, traversal error handling, and race safety matter; `walkFileTree` visitors provide clearer control.

Archive entries can contain `../`, absolute paths, or symbolic links. During extraction, verify `target.normalize().startsWith(workspaceRoot)` and reject entries escaping the workspace; also reject symlinks/hardlinks unless the library handles them safely. Cleanup only limits damage when extraction fails—it does not replace Zip Slip checks.

Example extraction target check:

```java
Path root = workspace.directory().toRealPath();
Path target = root.resolve(entryName).normalize();

if (!target.startsWith(root)) {
    throw new IOException("Archive entry escapes extraction workspace");
}

Files.createDirectories(target.getParent());
// Write entry only after validating entry type and disallowing symlinks.
```

Checking `startsWith` is necessary, yet insufficient if an attacker can mutate the filesystem between check and write. Workspaces must be private so no other user can write to them; under high threat models, use TOCTOU-resistant filesystem APIs and run parsers/extractors in sandboxes.

## 6. Parser Failures: Delete Artifacts and Preserve Clear State

Parsers process untrusted data. Files may be corrupt, format-spoofed, deeply nested, oversized in memory, or crafted to exploit parser library flaws.

When a parser fails:

1. Halt all subsequent processing; do not invoke scanners or converters on invalid outputs unless required by policy.
2. Cancel parser tasks/processes on timeout; wait for process termination confirmation before deleting open files.
3. Close streams, file handles, archive handles, and parser resources.
4. Delete the entire job-owned workspace, including raw copies, extracted files, thumbnails, and parser caches.
5. Emit a `PARSER_FAILED` audit event with a structured reason code such as `UNSUPPORTED_FORMAT`, `CORRUPT_FILE`, `PARSER_TIMEOUT`, or `RESOURCE_LIMIT_EXCEEDED`.
6. Return a safe error to the client without stack traces, temp paths, or internal library names.

Failed files do not automatically belong in quarantine. If needed for investigation, create a separate evidence copy through an approved, encrypted, access-controlled flow with short retention. Never retain every parser-failing file indefinitely, as attackers can exploit that to fill disk.

### 6.1. Bound Parsers So Cleanup Does Not Arrive Too Late

Post-exception cleanup cannot undo CPU, RAM, or disk exhaustion prior to failure. Limit:

- Upload size and total request body size.
- Archive entry counts and total decompressed size.
- Compression ratios and nested archive depth.
- Parse duration, CPU, memory, threads, and created file counts.
- Supported MIME types/formats and patched parser versions.
- Filesystem privileges and network access of parser processes.

For high-risk parsers, run in isolated processes/containers with read-only code filesystems, dedicated writable workspaces, zero network egress, and CPU/RAM/disk quotas. On timeout, terminate the sandboxed process before cleaning the workspace.

## 7. Scanner Failures: Distinguishing Malware from Scanner Unavailability

Not every scan error means a file is infected. Receivers must classify verdicts clearly:

| Scan Verdict | Meaning | Action on File |
|---|---|---|
| `CLEAN` | Scanner completed and detected no policy threats | Eligible to continue validation/promotion. Clean working scan artifacts afterward. |
| `INFECTED` / `MALICIOUS` | Scanner identified malicious content | Do not publish. Move source copy to quarantine for investigation if policy requires; delete workspace and extracted copies. |
| `TIMEOUT` | No verdict within allowed time | Fail closed. Do not publish; clean working copies, keeping source in durable quarantine only when valid retry/investigation applies. |
| `UNAVAILABLE` | Scanner service/process down | Never skip scanning. Queue job for retry/quarantine per policy; clean workspace after safely persisting source or deciding to discard. |
| `ERROR` / `UNKNOWN` | Indeterminate verdict or protocol error | Treat as unverified; never publish and never treat as `CLEAN`. |

If a parser extracts an archive or emits derived files used by the application, ensure the scanner inspects the content actually being promoted. Use scanners with recursive archive inspection or scan every extracted file in the workspace. Scanning only the outer ZIP is insufficient if the pipeline extracts an entry the scanner did not inspect.

### 7.1. Malware Detected

When a scanner returns a malicious verdict, never promote the file to public storage or areas freely read by the application. Actions:

- Emit audit logs recording scanner engine/version, signature database version, verdict code, and fingerprint.
- Move the raw source into isolated quarantine storage if needed for analysis or incident workflows.
- Delete extracted files, thumbnails, converted files, and working copies.
- Block user downloads or previously created share links; revoke temporary URLs where possible.
- Restrict quarantine reads to security/incident response personnel with mandatory auditing.
- Purge quarantine once retention expires or investigation concludes per policy.

Never return malware names or detection specifics in public responses if that exposes internal detection rules. Return a generic error such as `FILE_REJECTED` with a correlation ID.

### 7.2. Scanner Unavailable or Timed Out

When no verdict is returned, the file remains unverified data. Never treat timeouts as `CLEAN`, never bypass scanning to meet SLAs, and never allow client access.

If retries are desired once the scanner recovers, move the source file into encrypted, access-controlled durable quarantine/staging with retention and `SCAN_PENDING` state. Delete the temporary workspace only after confirming durable persistence. Workers retry scans from staging with backoff and retry caps. If no retry is needed, delete the source and audit per retention policy.

### 7.3. Ensure the Promoted File Is the Exact Scanned File

A `CLEAN` verdict applies strictly to the exact bytes the scanner inspected. Prevent parsers, other workers, or clients from modifying the file between scan and promotion. Use immutable staging objects or workspaces writable only by the owning worker; compute fingerprints before and after scanning and verify they match. If contents change, rescan. On promotion, copy the exact scanned object/version and bind the scan verdict to fingerprint, scanner version, and policy version in metadata.

## 8. Preventing Cleanup from Racing with Workers

In asynchronous processing, the request thread may return before parser/scanner workers finish. If the request's `finally` block deletes the workspace immediately, workers lose the file mid-read. Conversely, if both the request and worker assume ownership, either may delete or move files while the other uses them.

Use explicit ownership and leases:

- The upload handler creates `uploadId` and the workspace; after staging completes, it persists job state.
- Workers claim jobs using time-bounded leases and transition state to `PARSING`/`SCANNING`.
- The request handler hands off ownership or durable references; it does not clean workspaces claimed by workers.
- Workers close all handles before transitioning to terminal states and cleaning up.
- Sweepers delete only workspaces with expired leases, inactive states, and ages past a safety window.
- Cleanup is idempotent: repeated runs never delete permanent files or corrupt terminal states.

Do not rely solely on local file locks or in-memory `boolean processing` flags across multi-instance deployments. Persist state/leases in a datastore or use queues with visibility timeouts. Use fencing tokens/versions so stale workers cannot promote files after losing a lease.

## 9. Multipart Uploads and Object Storage

With object storage, temporary artifacts can exist outside local filesystems. Unfinished multipart uploads retain uploaded parts and incur storage costs until aborted or expired by lifecycle rules.

Principles:

- On upload failure, call the abort multipart upload API using the server-managed upload ID.
- On scan/parser failure, delete staging objects or move to quarantine per policy.
- Copy/promote to the final object key only after clean scan and policy validation.
- Never use client-chosen object keys for access control; servers generate random keys and persist database mappings.
- Configure lifecycle rules to abort incomplete multipart uploads and expire staging/quarantine objects past TTL.
- Audit `abort`, `delete`, `copy/promote`, and cleanup failures; retry idempotent operations.
- Account for bucket versioning, object locks, and retention to know whether `delete` removes bytes or merely writes a delete marker.

If a final object is written yet the database commit fails, an orphaned object can appear. Use a `PROMOTING` state, transactional outbox, or reconciliation job to locate objects lacking valid metadata and delete them after a safety window. Never delete objects merely because a DB row is momentarily absent; transactions or replication may still be in flight.

## 10. Cleaning Framework and Library Temporary Files

Know which libraries manage temporary files independently:

- **Servlet multipart:** configure `location`, `file-size-threshold`, `max-file-size`, `max-request-size`, and container cleanup behavior. Inspect Tomcat/Jetty/Undertow temp directories and permissions.
- **Apache Tika/PDF/image parsers:** verify how libraries create temp files, resource bounds, parser timeouts, and version-specific temp directory options.
- **Archive libraries:** configure dedicated extraction directories and guarantee cleanup on mid-stream errors.
- **Antivirus daemons/clients:** determine whether the scanner copies files to its own directory, which component owns deletion, and when processes exit.
- **Image/video converters/OCR:** run inside dedicated workspaces, cap outputs, and remove all auxiliary artifacts.
- **Object storage SDKs:** abort multipart sessions and delete staging objects when uploads or scans fail.

Never mutate global `java.io.tmpdir` per request to isolate parsers; JVM system properties affect the whole process and race across concurrent requests. Prefer APIs accepting explicit workspace paths, or isolate parsers in separate processes/containers with startup-configured temp roots.

## 11. Cleanup Failures and Orphan Sweepers

`finally` blocks cannot guarantee deletion always succeeds. Files can remain locked by another process, sit on read-only or failing disks, hit permission changes, or survive container kills prior to cleanup. Pair synchronous cleanup with a background sweeper.

A cleanup record may track:

| Field | Meaning |
|---|---|
| `workspace_id` | Internal ID, never a client-supplied path. |
| `upload_id` / `job_id` | Links to upload/job. |
| `storage_kind` | Local temp, staging object, quarantine, or multipart session. |
| `state` | `PENDING`, `IN_PROGRESS`, `DELETED`, `RETRY`, or `MANUAL_REVIEW`. |
| `created_at` / `last_attempt_at` | Creation timestamp and last cleanup attempt. |
| `attempt_count` / `next_attempt_at` | Attempt count and next scheduled retry. |
| `reason_code` | Parser failure, scan failure, request cancelled, expired lease, etc. |
| `owner` / `lease_until` | Responsible service/worker and lease expiration. |

The sweeper should:

1. Select workspaces in terminal states or with expired leases older than a safety window.
2. Claim cleanup records via transaction/lease so only one worker deletes at a time.
3. Verify the workspace lies under the configured temp root and is not an active final/quarantine object.
4. Delete idempotently; for object storage, abort multipart uploads or delete exact staging keys.
5. Record `DELETED` after verifying no artifacts remain; on error, increment attempts and back off.
6. Transition to `MANUAL_REVIEW` after exceeding retry caps or encountering unexpected permission/path errors.
7. Emit metrics/alerts for temp disk usage, workspaces past TTL, and cleanup failures.

Never let the sweeper delete arbitrary filesystem paths read straight from a database without root verification. Records can become corrupted or tampered with; resolve by ID from safe server-side mappings.

### 11.1. TTLs and Capacity Limits

Define TTLs per artifact type:

- Synchronous request workspaces: processing time plus a short safety margin.
- Async workspaces: aligned with job timeouts, leases, and retry windows.
- Scan-pending quarantine: aligned with scanner recovery SLA and approved retention.
- Malware evidence: per dedicated incident/legal retention policy.
- Incomplete multipart uploads: abort after inactivity timeout.

TTLs do not replace immediate cleanup on failure; they act as a safety net for orphans. Cap total capacity, file counts, inodes, and per-tenant quotas so one client cannot fill the temp volume. Alert before filesystems approach saturation.

## 12. Auditing and Logging Cleanup

Cleanup is a security and operational event requiring traceability. Example event types:

- `TEMP_WORKSPACE_CREATED`
- `PARSER_STARTED`, `PARSER_SUCCEEDED`, `PARSER_FAILED`
- `SCAN_STARTED`, `SCAN_CLEAN`, `SCAN_INFECTED`, `SCAN_UNAVAILABLE`, `SCAN_TIMEOUT`
- `FILE_QUARANTINED`, `FILE_PROMOTED`
- `TEMP_CLEANUP_STARTED`, `TEMP_CLEANUP_SUCCEEDED`, `TEMP_CLEANUP_FAILED`
- `ORPHAN_FOUND`, `ORPHAN_DELETED`, `CLEANUP_RETRY_SCHEDULED`
- `MULTIPART_ABORTED`, `STAGING_OBJECT_DELETED`

Audits should capture `upload_id`, `job_id`, workspace ID, stage, outcome, reason code, scanner/parser version, timestamp, and correlation ID. Never log raw payloads, access tokens, full signed URLs, or file paths containing sensitive usernames/tenants. If paths are needed for investigation, restrict them to protected audit logs or internal access-controlled references.

Useful metrics:

- Active workspaces and workspaces past TTL.
- Temp/quarantine/staging storage usage by service and tenant tier.
- Parser/scan successes, failures, timeouts, and latencies.
- Cleanup successes/failures and retry counts.
- Unaborted multipart uploads.
- Orphaned object counts and ages.
- Quarantined file counts and time awaiting verdicts.

Avoid high-cardinality metric labels like `upload_id`, filename, or user ID. Label by route, stage, outcome, and size buckets; keep granular identifiers in access-controlled audit stores.

## 13. Testing Cleanup on Parser or Scan Failure

Tests must verify artifacts are actually gone from disk/storage, not merely check exceptions or HTTP status codes. Use a dedicated test temp root so every remaining file can be enumerated after each scenario.

| Scenario | Expected Result |
|---|---|
| Parser succeeds, scan `CLEAN` | File promoted properly; workspace and parser artifacts deleted. |
| Parser throws exception | Workspace, raw copy, and auxiliary artifacts deleted. |
| Parser timeout | Process terminated; workspace cleaned or queued for retry if handles remained open. |
| Scanner returns `INFECTED` | File not published; working artifacts deleted; quarantine copy kept only per policy. |
| Scanner timeout/unavailable | Not published; working copy cleaned after persisting source to durable quarantine or discarding. |
| Scanner returns `UNKNOWN`/`ERROR` | Treated as unverified; never treated as `CLEAN`. |
| Client disconnect | Upload aborted and temp files cleaned up. |
| Disk full during cleanup | Cleanup failure audited; sweeper retries; capacity alert fires. |
| Permission denied | Not marked `DELETED`; creates retry/manual review. |
| Symlink inside workspace | Cleanup removes symlink entry without following or deleting external target. |
| Archive Zip Slip | Escaping entry rejected; nothing written outside root; workspace cleaned. |
| Async worker still using file | Request handler does not delete workspace before worker releases lease. |
| Worker crash/lease expired | Sweeper claims job and cleans orphaned workspace after safety window. |
| Two-worker cleanup race | Only one claims; repeated cleanup is safe and never touches final objects. |
| Final storage succeeds, DB fails | Orphaned object recorded and resolved by reconciliation after safety window. |
| Abandoned multipart upload | SDK aborts or lifecycle rule purges expired parts. |

### 13.1. JUnit Example Testing Cleanup on Parser Error

```java
@Test
void parserFailureRemovesTemporaryWorkspace() throws Exception {
    Path tempRoot = Files.createTempDirectory("upload-test-root-");
    AtomicReference<Path> workspacePath = new AtomicReference<>();

    TempWorkspaceFactory factory = root -> {
        TempWorkspace workspace = TempWorkspace.create(root);
        workspacePath.set(workspace.directory());
        return workspace;
    };

    UploadProcessor processor = new UploadProcessor(
        tempRoot,
        factory,
        file -> { throw new IOException("invalid document"); },
        file -> ScanResult.clean(),
        fileService
    );

    assertThrows(IOException.class, () -> processor.process(testUpload));

    assertThat(workspacePath.get()).isNotNull();
    assertThat(Files.exists(workspacePath.get(), LinkOption.NOFOLLOW_LINKS)).isFalse();
}
```

This is an illustrative test; types like `TempWorkspaceFactory`, `UploadProcessor`, and fixtures must match your implementation. Add tests where `close()` throws to verify cleanup errors are not swallowed, plus integration tests for crashes and the sweeper.

### 13.2. Testing Non-Deletion Outside the Workspace

Create a sentinel file outside the temp root, place a symlink inside the workspace pointing to the sentinel, and trigger workspace cleanup. Verify the symlink is deleted while the sentinel remains intact. This test catches recursive deletion code that follows symlinks or lacks root bounds.

## 14. Implementation Checklist

- [ ] Every upload/job gets a dedicated workspace with a random ID and clear owner.
- [ ] Temp roots reside outside the web root with tight permissions and quotas.
- [ ] Client-supplied original filenames and paths are never used to create or delete files.
- [ ] Parsers, extractors, and scanners write artifacts strictly inside controlled workspaces.
- [ ] Raw uploads, extracted files, thumbnails, and conversion outputs have explicit lifecycles.
- [ ] Parser/scan failures, timeouts, cancellations, and exceptions all trigger cleanup.
- [ ] Malware detected is distinguished from scanner unavailable; neither is published.
- [ ] Quarantine uses separate, encrypted, access-controlled, audited storage with TTLs.
- [ ] `try-with-resources`/`finally` are used everywhere; cleanup exceptions are never swallowed.
- [ ] Recursive cleanup never follows symlinks and deletes strictly beneath trusted temp roots.
- [ ] Async workers use leases/ownership; request threads never delete files workers still use.
- [ ] Sweepers handle orphans, cleanup retries, and multipart aborts.
- [ ] Final objects publish only after parsing, scanning, and policy checks pass.
- [ ] Compensation/reconciliation handles orphaned objects or failed metadata commits.
- [ ] Audits track cleanup outcomes and metrics track usage/temp age without logging payloads/secrets.
- [ ] Tests cover parser errors, scan errors, timeouts, symlinks, races, crashes, disk full, and no side effects.

Reliable cleanup pairs synchronous lifecycle cleanup in request/job handlers with a background sweeper for post-crash orphans. When parsers fail, workspaces and auxiliary artifacts must be deleted; when scanners detect malware, files must not publish and quarantine copies are kept only for documented reasons; when scanners are unavailable, systems fail closed and retain sources only in durable, TTL-bound staging when retries are needed. With clear file ownership, job state, auditing, and cleanup retries, unverified files cannot leak and temporary storage cannot become a resource-exhaustion vector.
