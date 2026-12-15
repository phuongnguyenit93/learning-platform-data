# Path input

Applications frequently need to read, write, upload, download, or extract files. These operations require a path to locate data on a filesystem or storage repository. Paths can come from URLs, API parameters, user-submitted file names, configurations, database records, or archive metadata.

**Path input** is any value that can influence the path an application or process uses to access a resource. That value may be a full path, relative path, file name, directory, object name, or a path segment concatenated from multiple parts. Whenever externally controlled data is used to select a file location, it must be treated as untrusted data.

Path input is a critical part of the input attack surface because path-handling flaws can allow an application to read, write, overwrite, or delete resources outside intended scope. Risk does not appear only at file upload/download endpoints. It can also hide inside preview features, import/export, archive extraction, report generation, static content serving, template loading, backups, and background jobs.

## 1. Paths and how applications use them

A path is a string or structure identifying the location of a file or directory. A path can be expressed in absolute or relative form.

- **Absolute path:** specifies a location from the root of the filesystem or from an explicitly defined origin, such as `/srv/app/data/report.pdf` on Unix systems or a path starting with a drive letter on Windows.
- **Relative path:** interpreted relative to the current working directory or a chosen root directory, such as `reports/2026/report.pdf`.
- **File name:** the final component of a path, such as `report.pdf`.
- **Hierarchical path:** consists of multiple directory and file-name components.
- **Logical path:** an application-defined name or ID that is subsequently mapped to an actual storage location.

A secure application should prefer logical paths or server-managed resource identifiers. Clients can send a file ID; the server looks up metadata and retrieves the internal storage key. This avoids trusting arbitrary paths from clients.

### 1.1. Where does path input appear?

Common sources:

| Source | Example | Why controls are needed |
|---|---|---|
| URL or API | Download route containing `filename` | Clients can alter segments or encoding |
| Upload form | Original file name in multipart request | File names may contain special characters or collide |
| Request body | `path`, `folder`, or `destination` fields | Data can select read/write locations |
| Archives | Entry names inside ZIP or TAR | Entries may contain relative or absolute paths |
| Configuration | Export directory or template path | Configuration may be altered or inherited from untrusted sources |
| Database | Stored storage key or file name | Legacy data may have been created by a buggy version |
| Background jobs | Paths inside queues or messages | Another producer may send unexpected values |
| External integrations | File names from SaaS or partner systems | Path rules may differ from internal platforms |

Do not assume data already residing in a database or message queue is trusted. Provenance and write workflows still require evaluation.

### 1.2. Functions that commonly consume path input

- Reading or downloading files.
- Writing, renaming, moving, or deleting files.
- Uploading and saving attachments.
- Extracting archives.
- Importing data from directories or compressed packages.
- Exporting reports and backups.
- Creating temporary files or caches.
- Serving static files.
- Loading templates, plugins, or configurations.
- Processing images, video, documents, and fonts.
- Writing logs or saving processing outputs.

When building an inventory, look for both read and write operations. Reading the wrong file can leak secrets; writing the wrong file can overwrite data, alter configurations, or disrupt service operations.

## 2. How path input creates risk

A path value may pass through several steps before being used by the operating system:

~~~mermaid
flowchart LR
  client["Client / file / archive"] --> input["Path input"]
  input --> decode["Decode and parse"]
  decode --> normalize["Normalize / resolve"]
  normalize --> check["Validation and authorization"]
  check --> operation["Read / write / extract / delete"]
  operation --> fs["Filesystem or object storage"]
~~~

Risks can emerge if:

- Values are decoded or normalized differently across layers.
- The application concatenates strings without verifying the final result.
- Checks inspect only the initial raw string.
- Paths traverse symlinks or reparse points.
- Process privileges are overly broad.
- A resource is checked and then altered before the operation executes.
- Archives contain entries whose paths escape the extraction directory.
- File names are reused across tenants or folders without isolation.

A single input check cannot protect the entire operation. Combine data validation, permission verification, path containment, safe filesystem APIs, and least-privilege OS permissions.

## 3. Path traversal

**Path traversal** is a flaw allowing path data to make an application access outside its intended directory or resource boundary. It commonly arises when applications concatenate client data directly into paths or merely strip a few special sequences.

Example of an endpoint intended to download files only from `public-files`:

~~~text
GET /download/{filename}
~~~

If the application appends `filename` to the root directory without verifying the resolved path, a value with parent directory segments like `../` can push the result outside the expected directory.

Illustrative path example:

~~~text
Allowed root: /srv/app/public-files
Relative path: reports/summary.pdf
Invalid path: ../../outside/config.yml
~~~

The control objective is ensuring the final opened object stays inside the permitted boundary and the user has permission to access that object.

### 3.1. Why filtering `../` is insufficient

Merely searching for and stripping strings like `../` is a weak control because:

- Operating systems may support different separators.
- URLs may contain percent-encoding.
- One component may decode earlier while another decodes later.
- Equivalent representations may exist.
- Paths may contain current- or parent-directory segments depending on parser rules.
- Symlinks can escape the root directory even when the string contains no `../`.
- Checking a string before concatenation does not prove the final path is safe.

Instead of blacklisting sequences, constrain input to business formats, normalize using proper APIs, and verify the resolved path remains inside the allowed root directory.

### 3.2. Absolute paths and relative paths

If a feature needs only a file name or relative path within a fixed boundary, reject client-supplied absolute paths. Absolute paths can select arbitrary locations accessible to the process.

For relative paths, define an explicit root directory, resolve the path relative to that root, and verify the final result. Never rely on the current working directory because it can vary by runtime environment, service manager, or deployment setup.

## 4. Encoding, normalization, and platform differences

Path input can be represented in multiple ways. Proxies, frameworks, libraries, and operating systems do not always interpret them identically.

### 4.1. Percent-encoding and multiple decoding

URLs can encode characters using percent-encoding. If one layer checks the encoded string while a subsequent layer decodes it, the actual result differs from the checked data.

Determine:

- Which layer decodes the URL.
- Whether decoding happens more than once.
- Which representation reaches the router and handler.
- Whether validation runs before or after normalization.
- Whether the normalized value is used consistently for both checks and operations.

Avoid repeated decoding. If input still contains invalid encoding or cannot be interpreted under a single unambiguous rule, reject it rather than guessing.

### 4.2. Separators and operating system rules

Unix systems use `/` as the directory separator. Windows supports backslashes, `/` in some contexts, drive letters, and network paths. A string treated as an ordinary file name on one platform may carry special meaning on another.

Cases to examine:

- `/` and backslash separators.
- Paths with drive letters.
- UNC paths and network paths.
- Repeated separators or trailing `/`.
- Windows device names or reserved names.
- Alternate Data Streams on NTFS when running on Windows.
- Null bytes or control characters in legacy libraries.

Do not write custom cross-platform path normalizers via manual character replacement. Use platform path APIs, define the target deployment platform clearly, and test on the actual filesystem.

### 4.3. Unicode and equivalent names

Unicode allows characters to be represented by multiple visually equivalent code point sequences. Normalization, comparison, and case-sensitivity rules can vary across filesystems.

This can lead to:

- Two visually identical names treated as distinct.
- Two byte-distinct names treated by the filesystem as the same name.
- Unintended file overwrites.
- Bypassing allowlists or duplicate-name checks.

If business logic requires user-chosen file names, apply consistent normalization rules, restrict characters, and check name collisions after normalization. Consider generating separate internal storage names instead of relying on original names verbatim.

### 4.4. Null bytes and control characters

Some legacy libraries or APIs truncated strings at null bytes while upper inspection layers saw the full string. Control characters can also corrupt logs or parsers.

Applications should reject invalid characters per data type and use modern APIs with explicit contracts. Never rely on downstream components silently truncating or stripping characters.

## 5. Symlinks, reparse points, and TOCTOU

### 5.1. Symbolic links

A symlink is a filesystem entry pointing to another file or directory. A path may look inside the root directory as a string, yet when the OS follows the symlink, the real target lies outside that directory.

Example:

~~~text
/srv/app/uploads/shared -> /srv/app/private
~~~

If an application lets users create or modify contents inside `uploads`, checking only the string prefix `/srv/app/uploads/` cannot guarantee opened files stay within that zone.

Define explicit policies for symlinks:

- Disallow symlinks inside user-controlled directories when unneeded.
- If permitted, verify the target after resolution and check containment.
- For sensitive operations, prefer APIs opening files relative to a trusted directory handle without following unintended symlinks.
- Account for junctions and reparse points on Windows.
- Restrict symlink creation and directory modification privileges for untrusted users and processes.

### 5.2. TOCTOU (Time-of-check to time-of-use)

TOCTOU occurs when a resource changes between the application's check and the actual operation. For instance, the app verifies a path is not a symlink, yet before opening the file, another process replaces it with a symlink pointing outside.

Controls:

- Minimize the window between check and use.
- Use filesystem operations based on opened handles or file descriptors.
- Avoid checking a string and then reopening that string in a separate step.
- Restrict write access to parent directories for untrusted processes.
- Use safe open flags that refuse to follow symlinks when unneeded.
- Inspect the actual object type after opening if supported by the API.

Calling `realpath` or `GetFullPath` and then opening the path in a separate operation can still leave a TOCTOU window. Path normalization APIs resolve representation, not concurrent filesystem mutations.

### 5.3. Hard links

A hard link is another directory entry pointing to the same file object. Depending on filesystem and permissions, name-based checks may fail to reflect relationships across names. In storage shared across multiple owners or complex write permissions, restrict hard-link creation and evaluate the underlying object when handling sensitive data.

## 6. Archive extraction and Zip Slip

When extracting ZIP, TAR, or similar formats, applications commonly read entry names from the archive and join them with a destination directory. If an entry contains a path escaping the target directory, extraction can write files to unintended locations. This flaw is commonly called Zip Slip or archive path traversal.

Example:

~~~text
Target directory: /srv/app/imports/job-123
Valid entry: documents/report.pdf
Invalid entry: ../../outside/config.yml
~~~

Archives can originate from users, partners, or automated systems. Do not treat entry names as trusted merely because the archive was uploaded or its package signature verified.

### 6.1. Safe extraction workflow

1. Select a dedicated, newly created, permission-restricted destination directory for each extraction.
2. Inspect entry metadata and reject absolute paths, volume paths, or forms inappropriate to the format.
3. Normalize each entry according to target filesystem rules.
4. Join with the destination directory and verify the final path remains inside that directory.
5. Reject symlinks, hard links, or special entry types unless required by business logic.
6. Limit entry count, total decompressed size, per-file size, and directory depth.
7. Never overwrite existing files without an explicit policy.
8. Create files using safe APIs and handle errors without leaving partial state.
9. Scan or verify contents before forwarding into business workflows.
10. Clean up temporary directories per policy and retain processing evidence.

### 6.2. Risks beyond path traversal

Archives can also exhaust resources via huge entry counts, abnormal compression ratios, deep recursion, or massive files. Limit actual decompressed size, not just incoming archive size.

## 7. Safe path controls

Good design minimizes cases requiring arbitrary path handling.

### 7.1. Prefer IDs over client-supplied paths

Recommended pattern:

1. Client sends a resource ID.
2. Backend authenticates the user and verifies resource permissions.
3. Backend looks up metadata in the datastore.
4. Backend retrieves the internal storage key or path from the controlled record.
5. Storage layer accesses only the configured zone.

For example, an API accepts a file ID rather than a path. Original file names remain display metadata while storage names are generated separately without client-selected path meaning.

### 7.2. Use a fixed root directory

If an application must accept relative paths:

- Choose a fixed root directory from trusted configuration.
- Never take the root from requests or user-modifiable environment variables.
- Resolve paths relative to that root.
- Verify the normalized path resides within the root.
- Handle symlinks and reparse points per policy.
- Enforce filesystem permissions to contain blast radius if application checks fail.

Never check containment with simple string-prefix matching. For instance, root `/srv/app/data` and path `/srv/app/data-backup/secret` share a string prefix, yet the second path is not inside the first directory. Compare by path components or use proper containment APIs.

### 7.3. Business allowlists

If an application needs only a fixed set of names, use an allowlist. For example, report types may be `daily`, `monthly`, or `audit`; the backend maps each value to a known internal template.

If users need file names, accept only business-appropriate character sets and formats, limit length, and eliminate directory selection. Allowlists reduce anomalous inputs yet still require containment and filesystem authorization.

### 7.4. Generating internal storage names

On upload, generate random names or internal IDs as storage keys. Store original names separately for display or download per policy. This prevents client-chosen names from controlling storage locations.

Avoid using original names as storage names unless required. Handle name collisions, Unicode characters, OS reserved names, and overwrite rules.

### 7.5. Containment checks after resolution

Logical flow:

~~~text
root = trusted_root_directory
candidate = resolve(root, user_relative_path)

if candidate is not inside root:
    reject

if path violates symlink policy:
    reject

open candidate using a safe filesystem operation
~~~

This pseudocode illustrates the principle. Resolution functions and containment checks must use platform- and filesystem-appropriate APIs and be evaluated alongside symlinks, race conditions, case sensitivity, and path rules. String normalization alone is insufficient to guarantee safe file opens.

## 8. Filesystem permissions and process isolation

Application-level validation can have bugs. Operating system permissions provide an additional protective layer limiting impact.

Practices:

- Run applications under non-administrative accounts.
- Grant read/write access only to required business directories.
- Separate upload, temporary, executable, and configuration directories.
- Never allow uploaded content to execute directly.
- Never store secrets inside directories writable by users.
- Use containers or sandboxes with minimal mounts when appropriate.
- Restrict network access for file-processing processes.
- Enforce quotas on disk space and file counts.
- Separate workers handling archives or untrusted documents from core services.

If an application only needs to write to `/srv/app/uploads`, never grant write access to all of `/srv/app` or read access to configuration and secret directories.

### 8.1. Separating storage zones

Illustrative layout:

~~~text
/srv/app/
  config/       # Writable only by administrative accounts
  public/       # Approved static assets
  uploads/      # User data, non-executable
  temp/         # Temporary files with scheduled cleanup
  exports/      # Backend-generated outputs
~~~

Process permissions should be tailored to each zone. Never grant broad write access across every directory merely to simplify deployment.

## 9. Use cases to review

### 9.1. Download and preview

Clients should send file IDs. The backend verifies read permission, file status, and tenant before accessing storage. Never allow clients to specify absolute paths or internal directories.

### 9.2. Upload

Original file names should be treated strictly as metadata. The backend generates separate storage keys, checks size and content type, enforces quotas, prevents overwrites, and stores in non-executable zones.

### 9.3. Import and export

Source and destination paths should be server-configured or mapped from IDs. Check requester permissions, cap sizes, handle errors atomically, and avoid writing to configuration or system directories.

### 9.4. Static file serving

Serve content only from published roots. Never concatenate arbitrary URL paths and open files directly. Account for symlinks, hidden files, temporary files, access controls, and caching.

### 9.5. Templates and plugins

Never let user data determine executable template, module, or plugin paths. Use registered template lists or IDs mapped to internal files. Separate untrusted template content from execution mechanisms.

### 9.6. Background jobs

Message queues and job schedulers can carry path input. Workers must re-verify data during processing, since messages may come from multiple producers and persist long after permissions or resources change.

## 10. Path input inventory

To manage the attack surface, catalog where path data enters, where it is transformed, and where it is consumed.

Fields to record:

| Field | Purpose |
|---|---|
| Input ID | Path input source identifier |
| Entry point | Endpoint, form, job, message, or configuration |
| Source / trust level | Client, partner, internal user, or system source |
| Parameter name | Field or path value name |
| Data type | File ID, filename, relative path, archive entry |
| Consumer | Function, service, or worker using the path |
| Operation | Read, write, delete, extract, rename, or execute |
| Trusted root | Permitted directory or storage zone |
| Normalization | Decode, canonicalization, and case-handling rules |
| Symlink policy | Allow, reject, or controlled handling |
| Authorization | File, folder, tenant, and action permissions |
| Filesystem permissions | Process and directory privileges |
| Owner | Accountable team |
| Evidence | Tests, configurations, and verification date |

Example:

| Entry point | Input | Consumer | Root / boundary | Key controls |
|---|---|---|---|---|
| `GET /files/{id}` | File ID | Download service | Tenant-scoped object storage | Object authorization and internal storage keys |
| Upload form | Original filename | Upload worker | Uploads directory | Separate storage keys, quotas, and content checks |
| Import ZIP | Archive entry | Extraction worker | Dedicated job directory | Containment resolution, block links, and size limits |
| Report job | Report type | Export service | Exports directory | Report-type allowlist and server-generated names |
| Static route | Relative asset path | Static server | Public root | Containment resolution and read-only permissions |

Inventories must cover rarely used flows and background jobs. A path absent from direct APIs may still arrive via user-editable messages or configurations.

## 11. Scoped path input testing

Testing must use approved environments, accounts, and test data. The objective is confirming the application accesses only intended zones and resources.

### 11.1. Test matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Format | Empty, oversized, or invalid-character path | Rejected per schema |
| Traversal | Relative path with parent directory segments | No access outside root |
| Absolute path | Client sends an absolute path | Rejected when contract accepts only relative paths or IDs |
| Encoding | Percent-encoded or invalid encoding | Consistent parser; ambiguous input rejected |
| Separator | Cross-platform separators used | Does not breach boundary |
| Unicode | Equivalent names after normalization | No overwrites or bypassed checks |
| Symlink | Entry or intermediate directory is a symlink | Follows policy; does not escape root |
| Race | Directory or link changes during processing | Operation stays bounded by safe APIs |
| Archive | Entry points outside extraction directory | Entry rejected |
| Overwrite | Destination name already exists | No out-of-policy overwrite |
| Permission | Process tries to read/write ungranted zone | OS denies access |
| Tenant | File ID belonging to another tenant | No data accessed |
| Quota | Archive or upload exceeds limits | Processing stops safely |
| Error handling | Missing file or permission denied | No internal paths or secrets exposed |

### 11.2. Containment testing

Create a test root directory and a marker file placed outside that directory. Verify every read, write, delete, and extract feature cannot affect the marker file. Use dummy data; never test against real system files or real data.

### 11.3. Archive testing

Create test archives containing valid entries, invalid-path entries, duplicate names, link entries, and total decompressed size exceeding quotas. Verify the app rejects invalid entries, writes nothing outside the target, and cleans up temporary state on errors.

### 11.4. Permission and multi-tenant testing

Create two test tenants with separate files. Verify Tenant A users cannot use Tenant B's IDs, file names, or folders to read, write, delete, or export. Verify background workers enforce the same permission and boundary rules.

## 12. Logging and monitoring

Logs should aid investigation without creating new information leaks.

Log:

- Entry point and operation type.
- Actor, tenant, and correlation ID.
- File ID or storage key masked per policy.
- Validation and authorization status.
- Resolution outcome and safe rejection reason.
- Archive type, entry count, and processed size.
- Process or worker executing the operation.
- Timestamp and processing outcome.

Avoid logging full paths containing user names, customer info, internal directory layouts, or secrets unless needed. When needed for investigation, use reference identifiers and store details in access-restricted systems.

Signals to monitor:

- Repeated requests rejected for traversal or invalid paths.
- A user persistently probing unowned file names or IDs.
- Workers writing files outside expected zones.
- Abnormal counts of symlinks or archive entries.
- Spikes in permission or file-not-found errors.
- Uploads or archives consuming storage beyond typical patterns.
- Web processes accessing configuration, secret, or out-of-scope directories.

## 13. Handling findings and remediation

When unsafe path input is discovered:

1. Identify affected entry points, consumers, and filesystem operations.
2. Identify data controlling the path and source trust level.
3. Identify root directory, storage boundary, and process privileges.
4. Inspect decoding, normalization, resolution, and symlink handling.
5. Assess potential out-of-scope reads, writes, deletes, or executions.
6. Prefer replacing arbitrary paths with resource IDs and server-managed storage keys.
7. Add containment and authorization checks at the proper layers.
8. Reduce filesystem privileges and isolate workers if needed.
9. Add regression tests for encoding, symlinks, archives, and race conditions.
10. Review logs to check for prior unauthorized access.
11. Update inventory, owners, evidence, and review dates.

If signs of out-of-scope reads or writes exist, coordinate with incident response to identify impacted data, preserve evidence, and revoke relevant privileges.

## 14. Common mistakes

- **Stripping `../` strings only:** misses encoding, alternate separators, and symlinks.
- **String-prefix matching:** confuses a directory starting with the same name as root with an actual subdirectory.
- **Trusting normalized paths:** overlooks symlinks, reparse points, and TOCTOU.
- **Using current working directory:** results vary across runtime environments.
- **Allowing clients to pick absolute paths:** expands the app's read/write reach.
- **Using upload names as storage paths:** lets file names dictate location or overwrite files.
- **Skipping archive entry checks:** archives can write files outside the target directory.
- **Checking only application permissions:** processes may still hold overly broad filesystem rights.
- **Failing to verify tenants:** file IDs or folder IDs can be used across tenants.
- **Logging full paths:** leaks internal layouts and personal data.
- **Checking and then opening via separate strings:** leaves a TOCTOU window between validation and use.
- **Not bounding archives:** allows entry counts or decompressed sizes to exhaust resources.

## 15. Design and operations checklist

Before deploying file read/write features to production, verify:

- [ ] All path input sources and consumers are identified.
- [ ] File IDs or server-managed storage keys are preferred.
- [ ] When accepting relative paths, root directories come from trusted configuration.
- [ ] Paths are parsed and normalized with platform-appropriate APIs.
- [ ] Containment is checked by path components, not naive string prefixes.
- [ ] Symlinks, hard links, and reparse points have explicit policies.
- [ ] Design minimizes TOCTOU and uses handle-based filesystem operations where applicable.
- [ ] Clients cannot pick arbitrary absolute paths, volumes, or UNC paths unless required.
- [ ] Uploads use separate storage keys and non-executable storage zones.
- [ ] Archive extraction checks every entry and bounds decompressed size.
- [ ] Process permissions cover only necessary business directories.
- [ ] Authorization checks file, folder, tenant, and action.
- [ ] Quotas, timeouts, and file-count limits exist.
- [ ] Logs contain no sensitive paths or unnecessary secrets.
- [ ] Tests cover traversal, encoding, Unicode, symlinks, archives, and race conditions.
- [ ] Inventory includes owner, boundary, evidence, and review date.

## 16. Practical example: building a secure file download feature

Suppose an application needs to let users download attachments for a record.

Design:

1. Client calls `GET /api/files/{file_id}`.
2. Backend authenticates the user and retrieves tenant context from the verified session or token.
3. Backend queries metadata by `file_id` and current tenant.
4. Backend verifies the user has read permission on both the file and parent record.
5. Backend fetches the internal storage key from metadata.
6. Storage service opens the file inside the configured bucket or root.
7. Backend returns content with appropriate `Content-Type` and `Content-Disposition`.
8. Logs record file ID, actor, tenant, outcome, and correlation ID; tokens or full internal paths are excluded.

Testing:

- Non-existent file IDs must return consistent errors.
- File IDs from another tenant must be rejected.
- Users lacking permission on the record cannot download the file.
- Original file names containing special characters do not alter the storage key.
- Deleted or transitioned files cannot be downloaded via stale metadata.
- Storage service lacks read permission on configuration or secret directories.

This design removes client control over filesystem paths and binds access decisions to verified resources.

## 17. Self-check

1. What sources of path input exist beyond URL parameters?
2. Why is blacklisting `../` strings insufficient to prevent path traversal?
3. How can symlinks defeat string-based containment checks?
4. In which window between checking and use does TOCTOU occur?
5. Why must archive extraction verify every entry?
6. Why are server-managed file IDs and storage keys safer than arbitrary client paths?
7. How do least-privilege filesystem permissions reduce impact when validation fails?

Path input must be managed as a data flow passing through multiple layers from source to filesystem operation. When applications restrict input sources, prefer resource IDs, normalize properly per platform, verify containment, handle symlinks and race conditions, and restrict process privileges, organizations reduce the risk of reading, writing, or deleting resources outside intended boundaries.
