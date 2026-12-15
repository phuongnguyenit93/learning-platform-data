# Path traversal surface

## Learning objectives

After this lesson, you can:

- Explain path traversal and identify path entry points across applications, APIs, and file-processing workflows.
- Map flows from client-submitted filenames or identifiers to read, write, delete, upload, extraction, and display operations.
- Recognize differences among logical paths, absolute paths, relative paths, and canonicalized paths.
- Assess risks from traversal, symbolic links, archive extraction, and race conditions.
- Design file access based on identifiers and controlled root directories.
- Test path handling safely within approved scope using test data.
- Detect, remediate, and monitor paths capable of escaping their intended storage area.

## 1. What is path traversal?

**Path traversal** is a flaw that occurs when an application processes a path controlled by a user or untrusted system without ensuring the final resolved path remains within the permitted resource area. Attackers can exploit path concatenation, decoding, or normalization to access files and directories outside the intended scope.

This flaw commonly appears when an application accepts a filename, directory, relative path, or path segment from a request and uses it directly in read, write, download, delete, extract, or display operations.

Example of a risky design scenario:

~~~text
GET /download?file=report.pdf
~~~

The backend concatenates the `file` value directly onto the storage directory. If the backend fails to validate the resolved path afterward, input values can redirect the path outside the intended directory.

A secure application must ensure every file operation affects only resources the caller is authorized to access. Ensuring a path stays within a valid directory is still insufficient by itself: verify resource, tenant, and action-level permissions as well.

## 2. How does path traversal belong to the attack surface?

Path entry points can appear across many features:

- Downloading attachments or documents.
- Viewing avatars, product images, or media.
- Exporting reports and downloading output files.
- Importing data or handling file uploads.
- Viewing logs, templates, translations, or configurations.
- Managing documents in a CMS.
- Extracting ZIP or archive files.
- Creating, renaming, moving, and deleting files.
- Accessing resources via APIs or background jobs.
- Handling paths in webhooks, queues, or automation tools.

A path can traverse multiple layers: client, reverse proxy, framework router, decoder, business service, filesystem library, container volume, and operating system. Each layer may interpret separators, encodings, or paths differently.

Therefore, controls must be enforced where filesystem operations execute and at appropriate trust boundaries. Do not rely solely on UI or API gateway checks.

## 3. Path concepts to understand

| Concept | Meaning | Illustrative example |
|---|---|---|
| File name | Name of a file, not necessarily containing directories | `report.pdf` |
| Relative path | Path relative to a root or current directory | `reports/2026/report.pdf` |
| Absolute path | Path starting from the filesystem or volume root | `/srv/app/files/report.pdf` |
| Path separator | Character separating path components | `/` or `\` |
| Canonical path | Path normalized according to system rules | Resolved absolute path |
| Symbolic link | Path referencing another file or directory | Symlink pointing to another directory |
| Hard link | Additional filename pointing to the same inode data on supporting filesystems | Two names referencing one inode |
| Mount point | Point attaching a filesystem or volume into the directory tree | `/mnt/data` |
| File descriptor/handle | Reference to an open file maintained by the OS | Handle to a verified file |

The same input string may be interpreted differently depending on the OS, filesystem, framework, or library. Never assume only one separator or one path representation exists.

## 4. Sources of path input

### 4.1. Query and path parameters

APIs may accept filenames or directories via query strings or URL paths. For example, a document download endpoint might receive `documentId` or `filename`.

When an API accepts an identifier, the server should look up that identifier in an inventory or database to obtain a server-managed path. Avoid turning client-sent identifiers into arbitrary filesystem paths.

### 4.2. Request bodies and metadata

JSON or form data can contain fields like `path`, `directory`, `filename`, `template`, or `attachmentName`. Identify which fields are genuinely needed and who controls them.

Fields such as tenant ID, owner ID, storage key, and internal status should be determined or verified server-side.

### 4.3. HTTP headers and cookies

Some systems use headers or cookies to select locale, template, file, or directory. If a value selects a path, it remains untrusted input unless verified through a trusted mechanism.

### 4.4. File uploads

Client-supplied filenames can contain separators, fake extensions, control characters, or special constructs. Never use the raw original filename directly as the storage path.

Servers can generate a random storage key or dedicated identifier and store the original filename separately as sanitized metadata.

### 4.5. Archives and file imports

ZIP, TAR, and other archives can contain relative paths, absolute paths, or link entries. During extraction, check every entry before writing to the filesystem.

### 4.6. Internal data and automated systems

Queue messages, webhook events, batch jobs, and sync tasks can also carry paths. Service-sent data is not inherently trusted; authenticate producers and verify schemas, permissions, and storage areas.

## 5. Common root causes

### 5.1. Direct string concatenation

The application joins a root directory with a request filename without normalizing and validating the resulting path.

### 5.2. Checking only the raw input string

A filter may search for and reject certain character sequences while missing encodings, alternate separators, or equivalent representations. Inspecting strings before decoding and normalization may not reflect the path the filesystem actually uses.

### 5.3. Incorrect normalization order

If the system validates first and another layer decodes or re-normalizes afterward, the path can change after validation.

### 5.4. Relying on an unfixed current working directory

Relative paths depend on the current working directory. If the runtime environment or startup location shifts, the application may read or write in unintended locations.

### 5.5. Trusting client filenames or Content-Type

Filename and `Content-Type` are client-sent metadata. They do not prove file type or safe storage location.

### 5.6. Incomplete symbolic link handling

A path that looks inside the root directory on paper can still point outside if a component is a symbolic link. String-only path checks without resolving links can miss real boundaries.

### 5.7. Race conditions

If an application validates a path and then opens the file in a separate operation, a path component can change between the two steps. This is a form of time-of-check to time-of-use (TOCTOU).

### 5.8. Unsafe archive extraction

An archive entry can write outside the target directory if the library or application fails to check the joined and normalized path.

## 6. Common path traversal patterns

### 6.1. Relative path traversal

Input contains parent-directory traversal components or equivalents. When joined with the root directory, the final path can escape the intended area.

### 6.2. Absolute paths

If an application accepts client-supplied absolute paths, callers can directly select filesystem locations accessible to the process.

### 6.3. Differing path separators

Windows commonly uses backslashes, whereas Unix-like environments use forward slashes. Some libraries accept both. Controls must reflect how the target platform actually interprets paths.

### 6.4. Encoding and double decoding

Paths may be URL-encoded or encoded in another format. If proxies, frameworks, and applications decode at different stages, a string checked at an earlier layer can become a different path at a later layer.

Clearly designate which component performs decoding and ensure data is not decoded inconsistently across multiple passes.

### 6.5. Null bytes and special characters

Some legacy systems or native libraries handle null-terminated strings differently from application layers. Control characters, colons, trailing dots, or reserved device names can also carry special meaning on certain platforms.

Do not rely on a single generic filtering rule across all operating systems. Use safe filesystem APIs and test against the deployment platform.

### 6.6. Unicode and normalization

Certain characters have equivalent Unicode representations or introduce separator confusion. If layers normalize differently, checks and file operations can diverge.

Accept only needed names or identifiers; normalize per chosen rules while preserving original input evidence for investigations.

## 7. Impact of path traversal

### 7.1. Out-of-scope file reads

If the process holds read rights, traversal can expose configurations, logs, temporary files, user data, or credentials stored in files.

### 7.2. Unintended file overwrites or creation

Upload, export, or extraction features can write to unwanted locations if output paths are controllable. Impacts include data corruption, altering served content, or affecting configurations.

### 7.3. Data deletion or movement

If an endpoint supports deleting or moving files, a path control flaw can affect resources beyond the user's authorization.

### 7.4. Credential exposure

Config files, dumped environment variables, logs, or deployment files can contain tokens, passwords, or keys. Reading a single file can escalate an incident into APIs, cloud accounts, or other systems.

### 7.5. Application and OS impact

In some architectures, writing files into directories executed or trusted by the application can have severe consequences. Feasibility depends on process privileges, server configuration, and write location.

### 7.6. Crossing tenant boundaries

If paths are built from client-controlled tenant or user IDs, users can affect files belonging to other tenants if the server lacks resource-level authorization.

Severity depends on filesystem permissions, data sensitivity, write/delete capabilities, and tenant scope. Never infer risk level solely because an endpoint accepts a `filename` field.

## 8. Distinguishing path traversal from related issues

| Issue | Key distinction |
|---|---|
| Path traversal | Path escapes the permitted resource area |
| Local file inclusion (LFI) | Application loads or evaluates a local file from input; may involve traversal |
| Arbitrary file read | Caller can read arbitrary files within process permissions |
| Arbitrary file write | Caller can write or overwrite files outside intended areas |
| Zip Slip | Traversal via entry names during archive extraction |
| Symlink attack | Exploiting symbolic links to redirect file operations |
| TOCTOU | Path state changes between validation time and use time |
| Insecure direct object reference | Accessing objects by ID without authorization checks; may affect files without traversal |

A single flaw can combine multiple issues. For example, a file download endpoint may lack authorization checks on the document ID while also using unsafe storage path construction.

## 9. Designing secure file access

### 9.1. Prefer identifiers over paths

Instead of accepting arbitrary paths, APIs should accept a resource identifier. The server looks up the identifier, verifies tenant and permissions, and retrieves a server-managed storage key or location.

Design example:

~~~http
GET /v1/documents/doc-8472/download
Authorization: Bearer [redacted]
~~~

`doc-8472` is a logical identifier. The backend must verify the user has permission to download that document before opening the file.

### 9.2. Fixed root directories

Every feature should have an explicitly configured root directory. Never use the current working directory or a client-supplied path as the root.

Separate upload areas, temporary processing, official storage, and public files. Mount only necessary areas into each service.

### 9.3. Canonicalization before containment checks

If business requirements force accepting relative paths, you must:

1. Define a trusted base directory.
2. Decode strictly once according to protocol rules at a designated boundary.
3. Normalize and resolve the path according to OS semantics.
4. Compute the relative path from base to candidate.
5. Reject if the result escapes base or resolves to an absolute path.
6. Handle symbolic links and race conditions with appropriate filesystem mechanisms.
7. Check resource permissions prior to the operation.

Never check solely whether the resulting string starts with the base directory name. String prefix comparisons fail when two directories share similar prefixes or when symlinks exist.

### 9.4. Example containment check

The Node.js example below illustrates checking that a resolved path remains inside a root directory:

~~~javascript
import path from "node:path";

function resolveInside(baseDir, suppliedPath) {
  const base = path.resolve(baseDir);
  const candidate = path.resolve(base, suppliedPath);
  const relative = path.relative(base, candidate);

  const escapesBase =
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesBase) {
    throw new Error("Path is outside the permitted directory");
  }

  return candidate;
}
~~~

This illustrates containment logic rather than a complete solution for every filesystem. When symlinks, race conditions, or file creation are involved, verify the real resolved path and use controlled file-opening APIs. For files that do not yet exist, verify the resolved parent directory prior to creation.

### 9.5. Avoiding TOCTOU

Do not validate a path string and then re-open it in a separate step if the environment allows symlinks or directories to change between steps.

Depending on the platform, use directory handles, file-descriptor-relative operations, no-follow-symlink flags, or equivalent APIs to open files within a verified boundary. Restrict write permissions on parent directories for untrusted processes.

## 10. Protecting file uploads

Uploads are a common source of untrusted filenames.

Principles:

- Server generates storage names or storage keys.
- Store the original filename separately as sanitized metadata.
- Validate file type by content and policy, not extension alone.
- Limit upload size, count, and rate.
- Store files outside the web root or in private object storage.
- Separate quarantine zones from downloadable zones.
- Scan for malware or inspect content according to file type.
- Enforce permissions on uploading, viewing, downloading, and deleting.
- Never use client-supplied filenames as destination paths.

If the original name must be kept for display, encode it for HTML output and format download headers per standards. Never concatenate the original name into filesystem paths.

## 11. Protecting file downloads and previews

### 11.1. Look up resources via database

The client sends a document ID or attachment ID. The server looks up metadata, verifies owner/tenant and permissions, and opens the file using the server-managed storage key.

### 11.2. Enforce authorization on every access

Never treat knowledge of a URL or ID as proof of authorization. Check permissions on downloads, previews, exports, shares, and API file access.

### 11.3. Content disposition and MIME types

Use MIME types determined from content or trusted metadata. For file types that do not need direct rendering, prefer downloading over inline preview. Encode filenames in headers per standards to prevent header injection.

### 11.4. Signed URLs

Signed URLs can grant temporary access to an object. Restrict lifetime, HTTP method, target object, permissions, and reuse as needed. Never expose signed URLs in public logs or tickets.

## 12. Archive extraction and Zip Slip

When extracting archives, entry names can contain relative paths, absolute paths, or link structures. If a program joins entry names onto the destination directory without checking, files can be written outside the extraction zone.

Safe workflow:

1. Limit archive size and entry count.
2. Inspect entry names without writing to the filesystem.
3. Normalize and resolve each path against the target directory.
4. Reject entries resolving outside the target directory.
5. Reject or specially handle symlinks, hard links, and special entries.
6. Limit total extracted size and directory depth.
7. Extract files into an isolated temporary area.
8. Inspect results and content before moving into active use.
9. Clean up temporary areas per procedure if extraction fails.

### 12.1. Limiting archive bombs

A small archive can decompress into huge data or contain massive entry counts. Bound total extracted bytes, compression ratios, file counts, nesting depth, and processing time.

### 12.2. Do not trust link structures

If the library supports symlinks or hard links inside archives, explicitly decide whether they are allowed. By default, reject entry types unnecessary for business functionality.

## 13. OS and filesystem differences

### 13.1. Windows

Watch for:

- `\` and `/` separators.
- Drive letters and UNC paths.
- Windows reserved device names and namespaces.
- Trailing dot or trailing space normalization rules.
- Case sensitivity differences across filesystems.
- Reparse points and junctions redirecting paths.

### 13.2. Linux and Unix-like

Watch for:

- `/` separator.
- Symbolic links and hard links.
- Mount points and bind mounts.
- Owner/group/mode permissions.
- File descriptors and process access rights.
- Filenames containing unexpected characters.

### 13.3. Containers and cloud storage

Containers do not automatically prevent path traversal. If a process has read access to mounts containing secrets or other data, traversal can reach those areas.

Object storage typically uses object keys instead of filesystem paths. However, applications may convert keys into paths or use prefixes for partitioning. Clarify key semantics, bucket/container permissions, and tenant isolation rules.

### 13.4. Case sensitivity and normalization

Two paths differing only in case may reference the same resource on one filesystem and two distinct resources on another. Do not rely on simple string comparisons when environments have differing semantics.

## 14. Defense in depth

No single input filter replaces secure file-access design.

| Layer | Measure |
|---|---|
| API contract | Accept resource IDs, explicit schemas, reject unsupported fields |
| Authorization | Verify user, tenant, object, and action |
| Path handling | Fixed base directory, canonicalization, and containment |
| Filesystem | Restrict symlinks, least privilege, and safe file operations |
| Storage | Separate public/private, quarantine, and temporary zones |
| Runtime | Run service with minimal filesystem privileges |
| Container/cloud | Mount only required areas, isolate workloads, and restrict storage permissions |
| Monitoring | Log metadata, detect access errors and anomalous behaviors |
| Testing | Unit, integration, and regression tests for path handling |

### 14.1. Least privilege

File-handling services should hold read or write permissions only on necessary directories. Never run processes with OS administrative privileges unless functionally mandatory.

### 14.2. Separate storage areas

Separate uploads, temporary files, vetted files, and public files. Never allow unvetted files to execute or be served directly from sensitive storage zones.

### 14.3. Minimize error disclosure

Never return absolute paths, directory trees, mount names, or stack traces to users. Log details internally with proper access control and return generic errors sufficient for client handling.

### 14.4. Configuration control

Review volume mounts, shared folders, directory permissions, symbolic links, and temporary directories. Avoid mounting entire filesystems or secret directories into services processing only a narrow file set.

## 15. Detecting and monitoring path traversal

### 15.1. Necessary log metadata

Record:

- Request ID and endpoint.
- User/client/service identity.
- Resource ID and storage area.
- Operation type: read, write, delete, extract.
- Validation and authorization outcomes.
- Filesystem error category.
- Timestamp, environment, and version.
- Count or size of involved files.

Do not log full file contents or secrets solely to detect traversal.

### 15.2. Signals worth watching

- Requests containing absolute paths when the API expects only resource IDs.
- Repeated requests rejected by containment checks.
- Filenames with unusual encodings or separators.
- Archives rejected due to entries targeting outside the destination directory.
- Processes accessing directories absent from the inventory.
- Services reading config files or secrets outside their defined function.
- Spikes in filesystem errors following a deployment.
- Accounts accessing batches of files outside normal usage baselines.

A rejected request does not automatically mean a successful compromise. Analyze frequency, caller, endpoint, outcome, and evidence of actual access.

### 15.3. Combining with endpoint detection

For critical services, monitor filesystem access by process, container, or workload identity. Baseline the directories and file types each service legitimately accesses and investigate deviations.

## 16. Controlled testing procedure

The objective is to verify that final paths, permissions, and filesystem operations respect defined boundaries.

### Step 1: Confirm scope

Specify applications, endpoints, environments, accounts, test directories, operation types, and stop conditions. Never expand onto other filesystems or hosts.

### Step 2: Identify base directory and process privileges

Collect storage configs, volume mounts, read/write permissions, and how the application constructs paths. Identify permitted mock data areas.

### Step 3: Build safe fixtures

Create a test directory with sample files and a marker file outside the permitted directory—still inside a lab area controlled by the testing team. Never use system files, secrets, or real user data.

### Step 4: Test valid inputs

Confirm valid filenames, valid resource IDs, and permitted read/write operations work properly.

### Step 5: Test edge cases

Use harmless test strings to verify:

- Parent directory traversal components.
- Absolute paths.
- Platform-specific separators.
- URL encoding and double decoding.
- Unicode normalization.
- Empty or overly long filenames.
- Control characters and unsupported extensions.
- Symbolic links inside the lab directory.
- Archive entries pointing outside the target directory.

Expected behavior is that requests cannot access or alter files outside permitted areas; errors are handled safely and logged appropriately.

### Step 6: Test resource permissions

Use two accounts and two mock datasets to verify users cannot download, modify, or delete another tenant's files simply by changing IDs.

### Step 7: Test TOCTOU and archives

If the system handles symlinks or archives, test with fixtures in an isolated environment. Never induce races or archive overload in production.

### Step 8: Record evidence and remediate

Log request ID, version, test case category, outcome, and owner. Do not include sensitive file contents or unnecessary host paths in reports.

## 17. Practical example: document download feature

An application allows users to download saved documents. The API accepts a `filename` field and the backend appends it to the upload directory.

Assessment workflow:

1. **Map:** identify endpoint, storage directory, database metadata, and service permissions.
2. **Identify inputs:** record `filename`, `documentId`, tenant, and client-sent fields.
3. **Inspect design:** verify whether `filename` is used directly as a filesystem path.
4. **Verify permissions:** confirm caller has rights to download documents in their tenant.
5. **Test containment:** use fixtures to check whether the normalized path stays inside the permitted zone.
6. **Check symlinks:** verify whether the storage directory allows links redirecting outside.
7. **Remediate:** replace `filename` with `documentId`; server looks up a server-managed storage key and opens the file within a controlled zone.
8. **Restrict privileges:** service holds read permission only for required document zones.
9. **Regression test:** confirm valid downloads succeed, out-of-scope files are rejected, and logs do not leak internal paths.

This example shows that path controls and resource authorization must be implemented together.

## 18. Finding remediation workflow

Upon confirming a path can escape the permitted area:

1. Record affected endpoint, version, input source, and filesystem operation.
2. Identify resources readable, writable, deletable, or extractable.
3. Assess process privileges and reachable data.
4. Temporarily restrict the feature or storage zone per owner decision and incident workflow.
5. Replace free-form path inputs with resource IDs or server-managed storage keys.
6. Apply canonicalization, containment, and proper symlink handling.
7. Isolate storage zones and reduce filesystem privileges.
8. Inspect logs to determine actual access and impact scope.
9. Remove or quarantine invalid files per approved procedures.
10. Add regression tests and verify post-deployment.

If there is evidence sensitive files were accessed or data altered, escalate to incident response and preserve evidence prior to cleanup.

## 19. Inventory template for path inputs

| Field | Content |
|---|---|
| Input ID | Path input identifier |
| Application/endpoint | Application and API/route |
| Input source | Query, path, body, header, filename, or archive entry |
| Operation | Read, write, delete, move, extract, or preview |
| Base directory | Trusted root directory |
| Storage type | Local filesystem, volume, or object storage |
| Path handling | Decode, normalize, canonicalize, and containment |
| Symlink policy | Allow, reject, or special handling |
| Authorization | User, tenant, resource, and action |
| Process permissions | Service read/write privileges |
| Size/rate limits | File, archive, and frequency limits |
| Logging | Metadata, errors, and masking |
| Owner | Responsible team |
| Evidence/review | Verification outcomes and review date |

Illustrative metadata example:

~~~yaml
input_id: FILE-DOWNLOAD-004
application: document-service
endpoint: GET /v1/documents/{documentId}/download
input:
  type: resource_id
  client_supplied_path: false
operation: read
storage:
  type: private_object_storage
  key_source: server_side_document_record
authorization:
  check: tenant_and_document_access
path_controls:
  canonicalization: storage_adapter
  containment: enforced
  symlink_policy: not_applicable
process_permissions:
  scope: document_read_only
logging:
  raw_file_content: false
  request_id: true
owner: document-platform
review_date: "2027-05-01"
~~~

Values are illustrative. Real inventories must reflect confirmed architecture, configuration, and owners.

## 20. Common mistakes

**Filtering only a fixed substring:** different encodings and path representations can bypass filters. Validate resolved paths using platform semantics.

**Relying solely on prefix checks:** string prefix comparisons do not guarantee containment and fail on similarly named directories or symlinks.

**Trusting client filenames:** filenames are not trusted storage keys. Servers should generate independent storage names.

**Validating only at frontend or gateway:** filesystem operations may be invoked via other APIs or workers. Enforce protections inside the executing service.

**Ignoring symbolic links:** a path may look inside the root string-wise yet resolve outside on disk.

**Validating then opening separately:** creates a TOCTOU window if paths change between steps.

**Extracting archives directly:** entries can write outside target directories or exhaust resources.

**Granting overly broad filesystem rights to services:** small bugs escalate to larger data exposure. Restrict read/write permissions by role.

**Assuming containers protect automatically:** mounts and process privileges still govern reachable files.

**Returning stack traces to users:** error messages can leak paths, directory trees, and environment details.

**Testing only read cases:** upload, delete, move, preview, and archive extraction carry distinct risk paths.

## 21. Path traversal surface review checklist

- [ ] Listed endpoints and features using filesystems or object storage.
- [ ] Identified path sources from queries, paths, bodies, headers, filenames, and archive entries.
- [ ] APIs prefer resource IDs over arbitrary paths.
- [ ] Base directories are fixed in config and independent of working directory.
- [ ] Decoding and normalization occur consistently.
- [ ] Final paths are canonicalized and checked for containment.
- [ ] Containment does not rely solely on string prefix matching.
- [ ] Symbolic links, hard links, junctions, and mount points are accounted for.
- [ ] Mitigations reduce TOCTOU where environments can alter paths.
- [ ] File uploads use server-generated storage keys.
- [ ] File downloads enforce resource and tenant authorization.
- [ ] Archive entries are validated before writing to the filesystem.
- [ ] Limits bound entry count, decompressed size, and processing time.
- [ ] Temporary and unvetted files are isolated.
- [ ] Services run with minimal filesystem privileges.
- [ ] Containers mount only required paths.
- [ ] Errors do not disclose absolute paths or stack traces.
- [ ] Logs include request IDs, operation types, and validation outcomes.
- [ ] Fixture tests cover paths, encodings, symlinks, and archives.
- [ ] Regression tests cover read, write, delete, move, and extract.
- [ ] Owners, evidence, and review schedules are documented.

## 22. Conclusion

The path traversal surface includes every point where untrusted data can affect paths or filesystem operations. Risks arise in downloads, uploads, previews, imports, exports, archive extraction, and background tasks. Encodings, OS differences, symbolic links, and race conditions render simple string checks unreliable.

Safe design favors server-managed resource IDs and storage keys, fixed base directories, resource-level authorization, and canonicalization plus containment at the file-handling layer. Combining minimal filesystem permissions, isolated storage zones, archive controls, structured logging, and fixture testing contains blast radius and catches anomalous paths early.

## Key terms to remember

- **Path traversal:** flaw allowing paths to escape the permitted resource area.
- **Canonicalization:** normalizing and resolving paths according to filesystem rules.
- **Containment:** ensuring the destination path stays within the allowed root area.
- **Symbolic link:** filesystem link pointing to another path.
- **Hard link:** additional filename referencing the same file data on supporting filesystems.
- **TOCTOU:** race condition between checking time and resource usage time.
- **Zip Slip:** path traversal occurring during archive extraction.
- **LFI:** situation where an application loads a local file from unsafe input.
- **Storage key:** system-managed storage identifier for an object.
- **Least privilege:** granting only minimal permissions needed by a service or user.
- **Quarantine:** zone isolating unverified or unprocessed data.
- **Resource ID:** logical identifier looked up and authorized server-side before accessing resources.
