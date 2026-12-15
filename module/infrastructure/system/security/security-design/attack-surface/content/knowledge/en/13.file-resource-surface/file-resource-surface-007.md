# Temporary file

## Lesson objectives

After this lesson, you will be able to identify temporary files and temporary storage areas across applications, operating systems, containers, and cloud services; assess risks from predictable filenames, weak access permissions, symlinks, and race conditions; and design safe creation, usage, sharing, and cleanup of temporary files. You will also learn how to protect sensitive data across upload, extraction, conversion, and background processing flows, manage file lifecycles per deployment environment, and test within approved scope.

## 1. What is a temporary file?

A **temporary file** is a file created to support an intermediate operation and typically needs to exist only for a limited period. Applications may create temporary files when receiving uploads, extracting archives, converting documents, generating reports, processing images, merging data, creating previews, writing intermediate logs, or exchanging data between processes.

Temporary files can reside in many places:

- Operating system temp directories, such as `/tmp` or `/var/tmp` on Unix-like systems and the directory specified by `%TEMP%`/`%TMP%` on Windows.
- Dedicated temporary directories for an application or individual worker.
- Staging storage areas for uploads, downloads, or file processing.
- Cache, spool, scratch space, or library working directories.
- Temporary volumes in containers, Kubernetes `emptyDir`, or ephemeral VM disks.
- Temporary storage in function/serverless runtimes.
- Intermediate storage areas created by conversion services, antivirus scanners, or media processing systems.

A temporary file is still an asset requiring protection. It can contain personal data, internal reports, uploaded contents, tokens, decrypted data, or processing results. The word "temporary" describes only its purpose and expected lifetime; it does not guarantee the file will vanish on its own, be inaccessible, or leave no copies behind.

## 2. Why do temporary files belong to the attack surface?

Temporary files are often created automatically and sit outside primary data management flows. An application may protect databases and object storage well while still leaving copies exposed in temp directories, cache directories, worker working directories, or container disks.

Common risks:

- **Predictable filenames:** other processes can predict names and access or tamper with the file.
- **Overly broad permissions:** temporary files or directories allow other users/processes to read, write, or replace contents.
- **Symlinks and TOCTOU:** attackers swap paths between validation and open/write operations.
- **Long-lived sensitive data:** files remain undeleted after job failures or process terminations.
- **Leakage through shared storage:** multiple tenants or workers share temp space without isolation.
- **Path traversal:** client-provided filenames or paths escape the intended directory.
- **Archive extraction:** archives contain anomalous paths or links that write outside the target directory.
- **Exposure via logs and crash dumps:** contents, filenames, tokens, or paths hold sensitive information.
- **Resource exhaustion:** large files, excessive file counts, or runaway processes fill disk/inodes.
- **Unintended copies:** antivirus, previews, converters, backups, or snapshots retain intermediate content.

Evaluating temporary files requires examining who can create, read, modify, rename, delete, and observe the file; how long it persists; which tenant owns the data; and which processes have permission to handle it.

## 3. Temporary file lifecycle

A typical lifecycle includes creating the file, writing data, processing, moving results to official storage, and cleaning up. Each stage needs an owner and explicit failure conditions.

```mermaid
flowchart TD
    A[Receive request / upload] --> B[Verify scope and size]
    B --> C[Create temporary file safely]
    C --> D[Write data with restricted permissions]
    D --> E[Scan / parse / convert]
    E --> F{Result valid?}
    F -->|Yes| G[Move result to primary storage]
    F -->|No| H[Mark failed and quarantine if needed]
    G --> I[Close file descriptor]
    H --> I
    I --> J[Clean up temp files and metadata]
    J --> K[Audit and confirm completion]
```

At each step, determine:

- Which process or service account creates the file?
- Who owns the parent directory, and can other processes write to it?
- How is the filename generated?
- Are read/write permissions restricted strictly to the owner?
- Is data encrypted at rest when required?
- Can another worker open the file concurrently?
- On exception, timeout, process crash, or node restart, who cleans up?
- What copies are created by scanners, converters, backups, or caches?

Do not place a delete call only at the end of the happy path. Cleanup must run on errors, timeouts, job cancellations, and abnormal process exits.

## 4. Creating temporary files safely

### 4.1. Use platform temporary file creation APIs

Prefer standard libraries or APIs that handle unique name generation and safe file opening. For example, in Python, the `tempfile` module provides `TemporaryFile`, `NamedTemporaryFile`, `TemporaryDirectory`, and `SpooledTemporaryFile`.

Example using a dedicated temporary directory with automatic cleanup:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="report-job-") as temp_dir:
    work_dir = Path(temp_dir)
    input_path = work_dir / "input.bin"
    output_path = work_dir / "output.pdf"

    input_path.write_bytes(upload_bytes)
    convert_document(input_path, output_path)
    validate_output(output_path)
    publish_result(output_path)
```

`TemporaryDirectory` confines intermediate files inside a directory with an explicit lifecycle and cleans up when exiting the context. In production applications, still account for killed processes, host crashes, parent directory permissions, and data lingering in snapshots or backups.

If a named temporary file is needed so another process can reopen it, use APIs like `NamedTemporaryFile` or platform equivalents. Reopening and deletion behaviors vary across operating systems; verify library documentation for Windows and Unix-like platforms rather than inventing a name and opening it separately.

### 4.2. Atomic file creation and opening

Never use a two-step pattern of "check that name does not exist, then create file." Another process can create or replace the path between the two operations.

Prefer exclusive atomic creation APIs (`exclusive create`) or dedicated temp file APIs that perform both name generation and file opening in one safe operation. On supported platforms, holding an open file descriptor and parent directory handle reduces reliance on path re-lookups.

Never concatenate timestamps, usernames, sequential numbers, or weak randomness into a name and assume it is unguessable. Uniqueness and unpredictability are distinct properties; standard APIs handle exclusive creation and prevent collisions.

### 4.3. File and directory permissions

Temporary files require least privilege. On Unix-like systems, sensitive files generally need owner-only read/write permissions, such as mode `0600`, and dedicated directories need owner-only access, such as `0700`, depending on user/group models and sharing needs. Account for `umask` and library defaults.

On Windows, apply appropriate ACLs so only the service account and necessary principals hold access. Never assume POSIX modes apply identically across all Windows filesystems or runtimes.

Principles:

- Create dedicated working directories per application, job, or tenant where appropriate.
- Avoid placing sensitive files in world-writable directories unnecessarily.
- Check permissions inherited from parent directories.
- Never run workers with administrative privileges merely to handle temporary files.
- Separate read, write, execute, and delete permissions where architecture allows.
- Avoid setting executable bits on temporary files or executing uploaded content as programs.

## 5. Filenames and paths

Client-supplied filenames must not be used directly as filesystem filenames. Names may contain path separators, control characters, misleading Unicode characters, spoofed extensions, or OS-special names.

Principles:

- Generate random internal names or use server-issued identifiers.
- Store the user's original filename as separate metadata if display is required.
- Never concatenate inputs directly into filesystem paths.
- Normalize and verify paths against the permitted root directory.
- Check symlinks/reparse points and real paths using platform APIs.
- Never rely on file extensions as sole proof of content type.
- Never let clients control parent directories or internal filenames.

For instance, an uploaded file named `../../config/app.yml` can cause path traversal if the server appends it to the upload directory. Using server-generated internal names and keeping original names in metadata mitigates path traversal and collisions.

### 5.1. Path traversal

Path traversal occurs when path inputs cause an application to access outside its permitted directory. Stripping `../` is insufficient due to alternative path separators, encodings, Unicode, symlinks, or cross-platform normalization differences.

Use OS path APIs, define a root directory, normalize paths, and confirm the result remains within the allowed root. For sensitive operations, prefer APIs operating relative to an already-open directory handle without following unintended symlinks. Never use simple string checks in place of filesystem controls.

### 5.2. Extensions and content types

Extensions such as `.pdf`, `.png`, or `.csv` do not prove the content truly has that format. Files may hold other data, polyglots, or payloads breaking parsers. Verify formats using appropriate parsers or content inspection, cap sizes, and process inside low-privilege environments.

Never use client-sent filenames to choose which executable, interpreter, or conversion tool to run. Select processors from an allowlist based on verified content type.

## 6. Symlinks, hard links, and TOCTOU

### 6.1. Symlink attacks

A symlink is a path referencing another file or directory. If an application creates temporary files with predictable names inside a directory writable by another user, an attacker can pre-create a symlink so the application unwittingly writes to another file accessible to the service account.

Mitigations:

- Never generate predictable temporary filenames.
- Use safe, exclusive platform temp creation APIs.
- Create files in dedicated directories with restricted access.
- Avoid following symlinks when operations must stay inside the intended directory.
- Use file descriptors or directory handles to retain references to already-open objects.
- On supported OSes, consider anti-symlink-follow flags/APIs such as `O_NOFOLLOW` or equivalents; never emulate them by checking first and opening afterward.

### 6.2. TOCTOU race conditions

TOCTOU (time-of-check to time-of-use) occurs when an application checks a condition at time T1, yet the target changes before use at T2. For example, an application verifies a file does not exist and then opens the path; in between, another process creates a symlink with that name.

The solution is combining check and use in one atomic operation or operating via an already-open handle. Avoid relying on `exists()` followed by `open()` for sensitive files. When checking attributes, check on the open file descriptor/handle rather than re-resolving the pathname.

### 6.3. Hard links and directory permissions

Hard links can point multiple pathnames to the same inode on supporting filesystems. Deleting one name does not necessarily delete the data if another hard link remains. Directory write permissions, sticky bits, ownership, and filesystem policies determine whether other users can create or replace entries.

The sticky bit on shared directories like `/tmp` restricts users from deleting or renaming another user's files under certain conditions; it does not replace private directories, strict file permissions, or safe file-creation APIs. Do not rely on the sticky bit to protect sensitive file contents.

## 7. Temporary files in uploads and downloads

Upload flows often write content to temporary files before scanning, verifying, converting, or moving to object storage. During this stage, data is untrusted and may contain malicious payloads.

Required controls:

- Cap file size, file count, total volume, and upload duration.
- Generate internal filenames; never use client-provided paths or original names as paths.
- Place files in a dedicated staging directory not served directly by the web server.
- Verify content types using appropriate parsers or signatures; never trust client-sent MIME types alone.
- Run malware scanning or sandboxing per business requirements.
- Convert files using low-privilege workers with timeouts and CPU/memory/disk caps.
- Disallow uploaded files from executing as programs or plugins.
- Publish to primary storage only after checks succeed.
- Clean up staging files on completion or failure.

For downloads, temporary files are created when backends build reports, exports, or packages. Verify the requester has permissions on the data, cap sizes, avoid placing export files at guessable public paths, and apply appropriate access expirations. If using signed URLs, restrict resource, lifetime, and revocation capability as designed.

## 8. Archive extraction and intermediate files

Extracting ZIP, TAR, or other archive formats can produce many temporary files. Archives may contain absolute paths, `../`, special filenames, symlinks, hard links, or huge entry counts.

Risks include:

- **Zip Slip/path traversal:** entries writing outside the extraction directory.
- **Symlink/hard-link abuse:** entries creating links to files or locations outside expectations.
- **Zip bomb:** decompressed size vastly exceeding archive size.
- **File count exhaustion:** large entry counts exhausting inodes or processing time.
- **Nested archives:** multi-layered archives multiplying recursion costs.
- **Overwrite:** entries overwriting existing or configuration files.

Measures:

- Use maintained archive libraries and validate entry paths before writing.
- Extract only into freshly created, dedicated directories with restricted permissions.
- Reject absolute paths, traversal, invalid entries, and out-of-scope links unless clearly needed.
- Limit total decompressed size, entry count, archive depth, and processing duration.
- Disallow overwriting existing files without explicit policy.
- Run parsers/workers in sandboxes or containers with restricted permissions and resources.
- Move only valid contents to primary storage after verification.

## 9. Sensitive data in temporary files

Temporary files can hold decrypted data or data in a more readable form than primary storage. For example, an application decrypts an archive, generates a PDF from customer records, or writes a CSV export prior to download. Temporary copies can be as sensitive as, or more sensitive than, source data.

Classify content before writing files. For sensitive data, consider:

- File and directory permissions restricted solely to required processes.
- Storage- or filesystem-layer encryption where appropriate.
- Encrypting file contents with lifecycle-managed keys if the threat model requires it.
- Retaining sensitive data no longer than needed for processing.
- Never logging file contents into logs, traces, crash reports, or telemetry.
- Avoiding unintended copies in cache or backup directories.
- Restricting access to snapshots, volumes, and backups.
- Cleaning up upon job completion, cancellation, or expiration.

Disk encryption does not protect against processes holding read rights once a volume is mounted. If an attacker gains the service account or host privileges, they can read active data. Combine access control, process isolation, retention limits, and key management.

## 10. Cleanup, retention, and limits of secure deletion

### 10.1. Normal cleanup

Prefer context managers, `finally`, RAII, or equivalent lifecycle constructs to close file handles and remove temp directories even on exceptions. File descriptors must be closed properly; closing a handle does not delete the file unless specified by the API.

For asynchronous jobs or killable processes, add an independent cleanup mechanism:

- TTL or expiration metadata per file/job.
- Periodic sweepers deleting only files within managed owners and namespaces.
- Job leases or states preventing deletion of files actively used by workers.
- Space limits and quotas to prevent disk exhaustion.
- Alerts on overdue files or abnormal directory growth.
- Cleanup hooks when deployments, pods, or workers terminate.

Sweepers must not delete files based solely on name or age if they might collide with other files. Verify root directory, owner, job metadata, and processing state before deleting.

### 10.2. Deleting a file does not mean data vanishes completely

On many filesystems, deletion removes only the directory entry or reference; data can remain in unoverwritten blocks. SSDs, copy-on-write filesystems, journaling, snapshots, backups, caches, and replication can retain copies outside the original location. Therefore, multi-pass file overwriting is not a universal guarantee of secure erasure.

If data has strict deletion requirements, design from the start:

- Minimize data written to temporary files.
- Use storage and retention policies aligned with classification.
- Encrypt data with per-job or per-object keys when needed.
- Manage key lifecycles and key destruction per approved procedures.
- Control snapshots, backups, replicas, and related logs.
- Use storage-platform-supported and verified sanitization/crypto-erasure mechanisms.

Never claim data is permanently erased solely because an application called `unlink`, `remove`, or overwrote the file. Actual assurance depends on filesystem, hardware, snapshots, and storage policies.

## 11. Shared temporary directories and tenant isolation

In multi-user or multi-tenant environments, multiple processes may share temporary directories. Without isolation, one tenant may observe filenames, read data, overwrite files, or exhaust resources affecting other tenants.

Principles:

- Use separate directories per application, worker, or tenant where appropriate.
- Apply explicit owner/group/ACL permissions and disallow reads by other users.
- Avoid filenames embedding tenant IDs or user IDs if that leaks unnecessary info.
- Never trust tenant metadata from filenames; derive tenant from job records and authenticated identity.
- Cap quotas per tenant and per task type.
- Clean up strictly within service-owned namespaces.
- Prevent Tenant A workers from processing Tenant B files via manipulated paths or queue references.
- Check permissions when retrieving output files, even if the file reference is known.

If files must be shared between workers, use authenticated handoff mechanisms and explicit job metadata. Sharing via a world-readable directory or guessing filenames is not a safe coordination mechanism.

## 12. Containers, Kubernetes, and serverless

### 12.1. Containers

Containers may have a writable filesystem layer, `/tmp`, or mounted volumes. Temporary files can persist in the writable layer until the container is removed, or persist in volumes. Identify which mounts are ephemeral versus persistent, access rights, and reclamation on container exit.

Run applications as unprivileged users, limit writable paths, use read-only root filesystems where feasible, and mount a dedicated temporary area with quotas. Do not assume deleting a container handles all copies if data was written to volumes, logs, or external storage.

### 12.2. Kubernetes

`emptyDir` typically ties its lifecycle to the Pod and can use node storage or memory-backed volumes depending on configuration. Review quotas, `sizeLimit`, `securityContext`, volume permissions, node-level access, and behavior when Pods are replaced. Memory-backed volumes still require resource evaluation and limits, and do not automatically prevent privileged node components from observing data.

Avoid mounting the same writable temp area into multiple containers unnecessarily. If a sidecar scanner needs read access, define explicit permissions and handoff protocols; never share more broadly than needed.

### 12.3. Serverless and function runtimes

Some serverless runtimes provide `/tmp` or scratch storage that persists across invocations within the same warm execution environment. Never assume this space is fresh for each request or cleared immediately when a handler returns.

Applications must clean up per-job files themselves, avoid colliding names across invocations, prevent prior request data from being returned to subsequent requests, and enforce quotas. With concurrent invocations or multiple instances, determine the actual filesystem sharing scope.

## 13. Temporary files and dependent processes

Temporary files often pass through multiple components: antivirus, OCR, image converters, office document renderers, archive extractors, report generators, or worker queues. Each component may create additional intermediate files or copies.

Map:

- Component creating the file and creation location.
- Subsequent reading/writing components and required permissions.
- Data types flowing through each step.
- Which files remain upon error or retry.
- Which libraries create internal caches/temp files elsewhere.
- Which processes hold execution or open rights.
- Which components generate logs, thumbnails, previews, or crash dumps.
- Deletion conditions and retention periods for each copy.

Never assume a library writes only to the directory passed by the application. Check library documentation and configs; many tools fall back to OS default temp directories. When control is needed, configure dedicated temp directories per process or library and verify via observation in test environments.

## 14. Resource limits and DoS prevention

Temporary files can be abused to fill disks, inodes, memory, or worker pools. Tasks like compression/decompression, PDF conversion, image processing, and data exports often have unpredictable consumption.

Required controls:

- Cap input and output sizes.
- Cap file counts, archive entry counts, and nesting depth.
- Cap CPU, memory, disk, inodes, duration, and concurrency.
- Use streaming or spooled files to avoid holding massive content in memory.
- Enforce quotas per user, tenant, job, and service.
- Monitor remaining capacity and alert thresholds.
- Abort jobs and clean up files when limits are exceeded.
- Apply backpressure and bounded queues.
- Separate heavy file processing workloads from main request-serving services.

Do not check upload size alone. A small file can decompress or convert into vastly larger data; limit post-processing size and resource cost as well.

## 15. Inventorying the temporary file surface

Every temporary file creation flow should be recorded as an asset in the file/resource attack surface inventory.

Recommended fields:

| Field | Purpose |
|---|---|
| Temp flow ID | Stable identifier of the processing flow |
| Application/service | Component creating or using the file |
| Trigger | Upload, export, conversion, archive, cache, or job |
| Location | Temp directory, volume, bucket, or runtime scratch area |
| Owner/process identity | User, service account, or worker creating the file |
| Naming strategy | Platform temp API, random opaque name, or internal ID |
| Permissions/ACL | Read, write, execute, and delete permissions |
| Data classification | Data type and sensitivity level |
| Tenant isolation | Partitioning and permission checking approach |
| Dependencies | Scanner, converter, archive tool, queue, or sidecar |
| Retention/cleanup | TTL, deletion conditions, and cleanup owner |
| Resource limits | Size, count, CPU, memory, disk, and concurrency |
| Encryption/key reference | Data protection mechanism and key if applicable |
| Monitoring | Quotas, orphan files, access, and cleanup failures |
| Owner/last verified | Accountable team and verification date |

Illustrative record example:

```yaml
temp_flow_id: DOC-CONVERT-STAGING-01
service: document-worker
trigger: user_document_conversion
location: isolated_job_temp_directory
owner_process: document-worker
naming: platform_temp_api
permissions: owner_only
data_classification: confidential
tenant_isolation: per_job_namespace
dependencies:
  - malware-scanner
  - document-converter
cleanup:
  on_success: immediate_after_publish
  on_failure: finally_and_ttl_sweeper
resource_limits:
  max_input_size: policy_defined
  max_output_size: policy_defined
  timeout: policy_defined
owner_team: document-platform-team
last_verified: 2026-11-20
```

This is a structural example, not a mandatory production configuration. Do not store real filenames holding personal data, uploaded contents, or credentials in the inventory unnecessarily.

## 16. Controlled temporary file testing

Testing must clearly define the application, environment, workers, temp directories, test accounts, data types, and storage limits. Never create symlinks or race conditions in system directories or shared production environments without explicit approval.

Reference procedure:

1. **Confirm scope:** identify services, jobs, temp directories/volumes, owners, and granted permissions.
2. **Observe creation:** use test fixtures to record where files are created, names, permissions, and process owners.
3. **Verify uniqueness:** verify the application uses safe temp APIs rather than predictable names or check-then-open.
4. **Verify permissions:** confirm unrelated users/processes cannot read, write, or delete files.
5. **Verify path handling:** use test filenames with special characters and dummy paths to verify server-generated names and root containment.
6. **Verify symlinks/races:** review code and use isolated test harnesses to verify atomic opens or safe handles.
7. **Verify cleanup:** confirm files are cleaned on success, failure, timeout, cancellation, and retry; verify TTL sweepers do not delete active files.
8. **Verify data hygiene:** confirm temp files do not hold unneeded secrets and are not logged/dumped on crashes.
9. **Verify quotas:** use dummy files of increasing size and count within approved limits.
10. **Verify multi-tenancy:** confirm other workers/tenants cannot read or modify files outside their namespace.
11. **Retest:** verify permissions, cleanup, quotas, and monitoring after remediation.

Prefer code review, permission inspection, test fixtures, and staging environments. You do not need to overwrite system files or read other users' files to prove missing controls; verify via configuration, directory permissions, and safe test harnesses.

## 17. Monitoring and incident response

Events to monitor:

- Sudden spikes or quota breaches in temp directory usage.
- Abnormal growth in temp file count or inode usage.
- Files exceeding TTL or orphaned files lacking job owners.
- Cleanup errors, permission denied errors, or files held open excessively long.
- Non-service processes accessing sensitive temp directories.
- Files created with overly broad permissions or outside baseline locations.
- Uploads/archives with abnormally large decompressed sizes.
- Repeated parse/conversion failures on the same file type.
- Files holding secrets or sensitive data appearing in logs/crash dumps.
- Volumes, snapshots, or backups retaining data past expected lifetimes.

Upon detection:

1. Identify affected service, host/container, job, owner, and storage zone.
2. Throttle or pause file-creating flows if disk exhaustion or unauthorized access is a risk.
3. Quarantine suspected files per procedure; never open them with unsafe tools on primary processing hosts.
4. Preserve required metadata and logs without copying unnecessary credentials or sensitive contents.
5. Revoke permissions or credentials if unauthorized access is indicated.
6. Identify copies in caches, volumes, snapshots, backups, and converter workspaces.
7. Clean up or apply retention per data and incident response procedures.
8. Fix root causes: permissions, naming, symlinks, parsers, quotas, or cleanup.
9. Re-check affected workers, nodes, and regions.

Logs should record job ID, internal file reference, size, processing type, outcome, timestamp, and owner. Do not log raw file contents or plaintext secrets. For sensitive files, store only hashes or sufficient metadata for policy correlation.

## 18. Example: processing document uploads

Suppose a SaaS application receives PDFs from customers, scans for malware, generates image previews, and saves valid documents to object storage.

A secure flow may include:

1. API authenticates user and checks upload rights within the tenant.
2. Server enforces size, count, and allowed file type limits.
3. Server generates a random internal name and creates a file in a per-job staging directory with restricted permissions.
4. Upload stream is written to the temp file; original name is stored only in normalized metadata.
5. Low-privilege worker scans and parses the file in an environment with capped CPU, memory, disk, and timeout.
6. Preview is generated inside the job directory; converter is disallowed from writing outside the workspace.
7. Results are verified and moved to object storage under tenant namespace and access policy.
8. Staging files and temp previews are cleaned immediately upon job completion; a TTL sweeper handles worker crashes.
9. Logs record job reference, size, scan outcome, and duration; never contents or tokens.

During review, the team uses dummy PDFs and accounts across two test tenants. They verify owner-only permissions, client filenames do not control paths, archive/path traversal cannot escape staging, workers cannot read other tenants' files, and cleanup works when converters fail. They then verify quotas, orphan-file alerts, and volume state after job completion.

## 19. Common misconceptions

- **"Temporary files disappear by themselves."** Files can linger after errors, restarts, or inside volumes/caches/snapshots.
- **"Random naming is enough."** Exclusive creation APIs, directory permissions, and anti-race operations are needed; unguessable names do not replace ACLs.
- **"`/tmp` is always safe."** Shared temp directories hold files from many users; file permissions and safe APIs are still required.
- **"The sticky bit protects file contents."** It only restricts certain directory entry operations; it does not replace file read/write permissions.
- **"Deleting a file erases the data."** Filesystems, SSDs, snapshots, and backups can retain copies.
- **"Uploaded files with checked extensions are safe."** Client extensions and MIME do not prove content.
- **"Checking the path before opening is enough."** Symlinks or races can change the target between the two operations.
- **"Deleting a container removes all data."** Volumes, logs, snapshots, and external storage can outlive containers.
- **"Serverless `/tmp` is per-request isolated."** Runtimes can reuse warm execution environments across invocations.
- **"Only uploaded files need protection."** Exports, reports, converters, caches, and libraries also create temporary files.

## 20. Temporary file review checklist

- [ ] Temporary files from uploads, downloads, exports, archives, conversions, caches, and libraries listed?
- [ ] Does every flow have an owner, location, process identity, data classification, and retention?
- [ ] Are files created with safe, unique, atomic APIs?
- [ ] Are client filenames separated from internal names/paths?
- [ ] Are file and directory permissions restricted by owner/service/tenant?
- [ ] Are symlinks, hard links, TOCTOU, and path traversal controlled?
- [ ] Are temporary files kept outside web roots and non-executable as programs?
- [ ] Do uploads/archives cap sizes, entry counts, depth, and processing times?
- [ ] Do workers/converters have sandboxing, least privilege, and resource limits?
- [ ] Is sensitive data minimized, protected, and excluded from logs/crash dumps?
- [ ] Does cleanup run on success, error, timeout, cancellation, and process crash?
- [ ] Do TTL sweepers verify owner/job and avoid deleting active files?
- [ ] Do shared temp areas enforce tenant isolation and quotas?
- [ ] Do container/Kubernetes/serverless volumes have explicit lifecycles and permissions?
- [ ] Are snapshots, backups, caches, and library-created copies inventoried?
- [ ] Are alerts configured for disk/inodes, orphan files, cleanup failures, and anomalous access?
- [ ] Do tests use dummy files, test accounts, and approved environments?
- [ ] Were permissions, cleanup, quotas, and storage state retested after remediation?

## Conclusion

Temporary files support many processing flows yet can still hold sensitive data and create filesystem access paths. By creating files via safe APIs, restricting permissions and paths, defending against symlinks/TOCTOU, isolating uploads and workers, enforcing quotas, cleaning up across lifecycles, and tracking copies in volumes/caches/snapshots, teams reduce risks of data leakage, file overwrites, privilege escalation, and resource exhaustion from the temporary file surface.
