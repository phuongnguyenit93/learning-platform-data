# Path traversal

## 1. Which resources must security requirements protect?

Path traversal occurs when input data causes a file operation to access resources outside the scope the function is permitted to use. Impact can include reading data, overwriting, deleting, moving, or processing an unauthorized file.

The core issue is not merely the appearance of a two-dot sequence. The issue is who determines the target resource after all decoding, path resolution, and file opening completes.

OWASP describes traversal scenarios via relative paths, absolute paths, and alternative representations; see [OWASP Path Traversal](https://community.owasp.org/attacks/Path_Traversal).

In the security requirements specification module, a requirement like “disallow ../” is insufficient. You must define:

- Which operations access the filesystem.
- Which storage area is permitted for each operation.
- Which objects the caller is authorized for.
- Which source produces the path.
- Whether links and concurrent modifications can cause the actual target to differ from the checked result.
- What evidence proves out-of-scope resources are not read, written, or deleted.

This lesson uses a hypothetical report service. Users download reports by object ID; the server maps that ID to a storage name within the authenticated tenant's area. Paths, filenames, and limits in the lesson are illustrative.

## 2. Distinguishing traversal from related controls

| Issue | Question |
| --- | --- |
| Path traversal | Does the path cause the operation to escape the permitted storage scope? |
| Object authorization | Is the principal permitted to access this report? |
| Link resolution | Can a name inside the permitted area point to another resource? |
| Race condition | Can the resource change between check time and use time? |
| Content validation | Does the opened file have a type and content accepted by the feature? |
| Resource limits | Do size, file count, or processing time exceed budget? |

These controls support one another without replacing one another.

A path residing inside the root directory does not prove the user has permission to read every file in it. Conversely, an authorized report ID does not automatically make a path stored in metadata safe.

An API using object storage also requires authorization and namespace checks. However, do not automatically apply filesystem path semantics to every object key: storage services have their own contracts regarding keys and usage.

## 3. Mapping data sources and file operations

Download endpoints are not the only places at risk. Locations to identify in design include:

| Untrusted source | Usage point | Risk |
| --- | --- | --- |
| Query or path parameter | Open file for download | Reading outside permitted area |
| Upload filename | Choose write destination | Overwriting or writing to wrong directory |
| Archive entry name | Create file during extraction | Escaping staging directory |
| Previously stored metadata | Background processing job | Traversal on later use |
| Template or resource name | Resource loader | Selecting out-of-contract source |
| Report export filename | Create or replace output | Writing wrong target or overwriting other data |
| Name sent by admin tool | Delete or move | Affecting resources beyond privileges |

For each site, explicitly note whether the operation reads, creates, updates, deletes, or renames. A requirement saying “only read within directory” does not cover write or cleanup functions sharing path construction logic.

Diagram for the report service:

```mermaid
flowchart TD
    A[Client sends report ID] --> B[Authenticate and check object authorization]
    B --> C[Server-side catalog selects tenant and storage key]
    C --> D[Storage adapter enforces naming and filesystem policy]
    D --> E[Open exact resource via approved mechanism]
    E --> F[Return data within limits and audit]
```

A file's display name is presentation data, not a storage location. Clients must not replace a report ID with an arbitrary path expecting the server simply to prepend a directory name.

## 4. Preferred design: object IDs instead of paths

A suitable contract for the example service:

```http
GET /reports/report-example-042/content
```

The server executes independent steps:

1. Determine identity and tenant from an authoritative source.
2. Verify permission to download report-example-042.
3. Look up the catalog to obtain the server-managed storage key.
4. Validate the storage key against the internal contract.
5. Open the file through the corresponding storage adapter.
6. Write audit logs by object ID, without exposing absolute paths.

Contrast with a design accepting raw paths:

```text
download?path=<client-chosen string>
```

The second design demands far more proof around path semantics and usage scope. An allowlist of report IDs or server-side mapping reduces the portions of a path controlled by callers.

Unguessable IDs do not replace authorization checks. If a user knows another tenant's report ID, the API must still deny access based on object authorization.

The catalog is also a boundary to protect. If an import flow can write arbitrary storage keys, traversal can surface later in the download job even though download requests carry only IDs.

## 5. Properly understanding normalize, resolve, and containment checks

### 5.1. Paths are filesystem-structured

String operations do not necessarily correspond to path operations.

For example, a permitted region:

```text
/srv/report-store/tenant-a
```

and another region:

```text
/srv/report-store/tenant-a-backup
```

The second string starts with the first string, yet does not lie inside the tenant-a directory tree. Therefore, checking String.startsWith on path names is insufficient to prove containment.

In Java, Path provides component-based and provider-based operations. normalize removes redundant elements without accessing the filesystem; resolve has specific behavior for absolute paths. See [Java SE 17 Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html).

### 5.2. Normalize does not resolve symlinks

A lexical check commonly takes the conceptual form:

```text
candidate = normalize(resolve(root, relativeInput))
candidate must belong to root tree by path components
```

This can catch relative paths escaping root at the representation level. It does not prove the actual target after the filesystem resolves links remains within root.

Example:

```text
root/
  reports/
  alias -> a directory outside root
```

A name traversing alias may appear under root lexically yet resolve elsewhere.

### 5.3. Real path still has point-in-time limitations

For existing files, obtaining the real path helps evaluate the target after link resolution at check time. However, if a principal can swap filesystem components before opening, the checked result and accessed resource can diverge.

This is a time-of-check to time-of-use risk, described at [CWE-367](https://cwe.mitre.org/data/definitions/367.html).

Do not write requirements claiming “toRealPath then open by name is unconditionally safe” if the threat model allows altering directories or links during that window.

For new file creation, the target file does not exist yet so its own real path cannot be obtained the same way. Parent directories, file creation mechanisms, and directory modification rights must be protected.

## 6. Links, parent directories, and race conditions

### 6.1. Symlinks and other link forms

A name can lead to unintended resources through link mechanisms. CWE-59 classifies improper link resolution before file access; see [CWE-59](https://cwe.mitre.org/data/definitions/59.html).

Requirements must decide:

- Whether symlinks are permitted in the storage area.
- Who may create or modify links.
- At which components the open mechanism can prevent following links.
- Which parent directories could be modified.
- What equivalent mechanisms exist in the deployed OS and filesystem.

Do not assume NOFOLLOW_LINKS in an arbitrary call automatically protects all parent components of a multi-level path. Scope of guarantee depends on the API and operation used.

### 6.2. Directory handles instead of re-resolving from the top

One design approach is opening a trusted directory and operating relatively from the opened handle. Java SecureDirectoryStream supports such operations when provided by the OS and filesystem provider; see [Java SE 17 SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html).

If the provider lacks support, do not silently fall back to a check-then-open sequence while still claiming anti-race guarantees. Choose another architecture with evidence, such as a dedicated storage broker or a directory model where untrusted parties cannot alter structure.

### 6.3. Hard links are not symlinks

Blocking symlinks does not eliminate all hard link scenarios. Multiple names can reference the same file; a name inside root does not prove the underlying content has only one name inside root.

On NTFS, hard links, junctions, and symbolic links have distinct characteristics. Microsoft describes these mechanisms at [Hard Links and Junctions](https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions).

Thus, permissions to create entries, mounts, and links form part of the design. A report-reading process should not hold rights to arbitrarily create links to sensitive data or alter repository structure.

## 7. Windows, Linux, and decoding layer differences

### 7.1. Do not use one platform's filter to prove another platform

Path contracts must consider the actual deployment environment. Areas to inspect include:

| Group | Question to specify |
| --- | --- |
| Separators | Which separator forms are recognized by parsers and filesystems? |
| Absolute paths | Can the client replace the entire root or select another volume? |
| Drive-relative and special namespaces | Are there representations violating standard relative assumptions? |
| UNC or network paths | Can network access occur outside the file store? |
| Case sensitivity and aliases | Can two distinct strings refer to the same resource? |
| Device or reserved names | Can the API open something other than a regular data file? |
| Trailing dots or spaces | Does one layer normalize differently from another? |

Windows naming rules, namespaces, and filesystem differences are detailed at [Microsoft Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).

On NTFS, also consider alternate data streams if the contract permits names with colons; see [Microsoft File Streams](https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams). A policy inspecting only file extensions does not control all stream-selection forms.

This does not imply every special form is accepted by Java or every API. Verify against the exact supported APIs, providers, OS, and filesystem.

### 7.2. Decoding must have a contract

A path may pass through URL decoding, framework parsers, archive handling, or application transformations before reaching the filesystem.

Safe examples to analyze:

```text
../outside-example.txt
%2e%2e%2foutside-example.txt
```

If one layer checks before decoding while a downstream layer decodes before opening, the two layers evaluate different values.

Requirements must state:

- Which fields are decoded by which layer.
- Whether post-decode values are forwarded verbatim.
- Whether re-decoding occurs at the storage adapter.
- How malformed encodings or out-of-contract inputs are handled.

Do not use “decode until unchanged” as a generic normalizer. Also do not assume a percent-encoded string automatically carries URL semantics when passed straight into any filesystem API.

## 8. Java example: opening flat storage names from an anchored directory

In the example service, the storage key is not a client-uploaded filename. It is a server-generated name of 32 lowercase hex characters and a bin extension.

The snippet below illustrates a relative read operation from an already-opened and controlled SecureDirectoryStream. It does not set up the root directory or check object authorization itself.

```java
import java.io.IOException;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class StoredReportReader {
    private static final Pattern STORAGE_NAME =
            Pattern.compile("[a-f0-9]{32}\\.bin");

    private StoredReportReader() {
    }

    public static SeekableByteChannel openReadOnly(
            SecureDirectoryStream<Path> trustedTenantDirectory,
            String authorizedStorageName
    ) throws IOException {
        Objects.requireNonNull(
                trustedTenantDirectory, "trustedTenantDirectory"
        );

        if (authorizedStorageName == null
                || authorizedStorageName.length() != 36
                || !STORAGE_NAME.matcher(
                        authorizedStorageName
                ).matches()) {
            throw new IllegalArgumentException(
                    "STORAGE_NAME_INVALID"
            );
        }

        Path leaf = Path.of(authorizedStorageName);

        Set<OpenOption> options = Set.of(
                StandardOpenOption.READ,
                LinkOption.NOFOLLOW_LINKS
        );

        return trustedTenantDirectory.newByteChannel(
                leaf, options
        );
    }
}
```

### Assumptions that must hold

- The prior step authenticated and checked object authorization.
- authorizedStorageName comes from the server-side catalog and is still checked at the adapter.
- trustedTenantDirectory points to the exact tenant area and was opened from authoritative config.
- The example uses the default filesystem; the constructed Path must match the stream's provider.
- Directories and contents are manageable solely by the storage service.
- No untrusted actor can create hard links, special files, or alter store structure.
- The provider supports the required open mechanism; errors do not trigger less-secure fallbacks.
- Callers close the channel after use and bound returned data volume.

Flat names eliminate intermediate directory components from storage keys. NOFOLLOW_LINKS on this open operation rejects a symbolic link at the target name, not a general proof that all link types or all files in root are authorized.

The snippet does not verify file type after opening and does not stop an actor with store-admin rights from replacing a file via hard link or another resource type. Those risks must be eliminated or mitigated via the filesystem mechanisms and operational privileges noted above; never deploy isolated code while ignoring its assumptions.

### Why not use the upload filename?

An upload name for display can contain spaces, Unicode, or path-like strings. It does not need to dictate storage location.

OWASP recommends managing storage names and file locations, combined with filesystem permissions and upload limits; see [File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

A valid display name does not automatically become a valid path. When placing names into Content-Disposition or HTML, apply handling for those respective output contexts.

## 9. Creation, overwrite, rename, and deletion need separate requirements

### 9.1. Creation

If a use case permits only creating new files, use an operation that fails if the name already exists rather than checking existence then writing in a separate operation.

In Java, CREATE_NEW provides atomic check-and-create semantics for the target name per the API contract; see [Java SE 17 Files.newByteChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html).

This mechanism does not protect an uncontrolled parent directory, grant user permissions, or bound disk usage. It is one part of a write-operation contract, not a standalone traversal solution.

### 9.2. Overwrite or replacement

If business logic allows replacing a report, define:

- Which objects and versions may be replaced.
- Whether replacement can follow links.
- Which actor holds rights to create the new name and swap the old name.
- Whether atomic publishing is required or intermediate states are acceptable.
- Which version stays on mid-operation failure.

Do not use TRUNCATE_EXISTING or broad replacement simply because a client re-submitted the same filename.

### 9.3. Deletion and cleanup

Delete commands must also rely on authorized objects or job-created staging areas. Do not let error strings, archive entries, or client names become the root for recursive cleanup.

A safe download control does not protect the system if an error branch subsequently deletes a directory constructed from the same untrusted input.

Evidence for write/delete use cases must verify files outside the area are unchanged, not merely whether the response returned an error.

## 10. Path traversal in archive extraction

Entry names inside ZIP or other archive formats are untrusted data. An entry can request locations outside the extraction directory, collide with another entry's target, or represent links depending on format and library.

The example system's extraction specification chooses:

1. Create fresh staging in an isolated service-managed area.
2. Prohibit external modification of staging and parent directories.
3. Bound entry count, nesting depth, name length, and total post-extraction data.
4. Reject absolute entries, root-escaping entries, and out-of-contract name forms.
5. Reject symlinks, hard links, or special entries if the format can represent them.
6. Do not silently rewrite dangerous entries to other names and continue without an explicit contract.
7. Do not overwrite an already-created entry.
8. Handle collisions per target filesystem semantics, including case differences or supported aliases.
9. Track actual extracted bytes rather than trusting declared sizes.
10. Publish results only when all checks pass; on failure clean up only that job's staging.

If subdirectories are permitted, protect every creation and open step beneath root. Checking once with normalize then opening by path is insufficient when an earlier entry can create a link that a later entry traverses.

An archive free of traversal can still cause heavy load. Conversely, capping total size does not prove files were written inside the right region. Both requirement groups need separate evidence.

Never run extraction with privileges able to overwrite application code, configuration, or another tenant's data area.

## 11. Actionable security requirements set

| ID | Report service requirement | Owner | Expected evidence |
| --- | --- | --- | --- |
| PT-01 | Endpoints accept report ID, not arbitrary filesystem paths | API team | Contract and out-of-grammar request tests |
| PT-02 | Every operation checks permissions on report and tenant prior to access | Authorization team | Cross-tenant reports denied |
| PT-03 | Storage keys are server-managed and validated at the adapter | Storage team | Corrupted metadata does not open arbitrary paths |
| PT-04 | Storage roots come from authoritative configuration | Platform team | No request source alters root |
| PT-05 | Open mechanism enforces the use case's link and race policy | Storage and platform teams | Symlink, rename, and real provider cases |
| PT-06 | New creation does not overwrite; replacement has a separate contract | Storage team | Existing names are not unintentionally overwritten |
| PT-07 | Decoding and normalization paths are uniformly defined | API and integration teams | Encoded forms do not change meaning at later layers |
| PT-08 | Extraction keeps all operations inside controlled staging | Import team | Anomalous entries create no files outside area |
| PT-09 | Processes hold least-privilege filesystem permissions | Platform team | Read, write, and mount permissions per role |
| PT-10 | Errors do not expose absolute roots or out-of-scope file contents | API and observability teams | Filtered responses, logs, and tracing |
| PT-11 | Write, delete, rename, and cleanup operations share the same boundary | Service owner | Error cases do not alter files outside area |
| PT-12 | Budgets exist for size, count, and processing time | Platform and domain teams | Over-limit cases blocked in controlled fashion |

Do not close PT-05 solely with a unit test on `../` strings. That requirement depends on directory permissions, file-opening APIs, and deployed filesystems.

Nor close PT-02 solely because storage keys contain no separators. Two valid files inside the same root can still belong to two different principals.

## 12. Complete example specification for report downloads

```yaml
id: PT-DOWNLOAD-01
title: Open only authorized reports within tenant store
scope: Report content download API
untrustedInput:
  name: reportId
  meaning: Object ID, not a filesystem path
trustedMapping:
  source: Server-side catalog
  fields:
    - tenant
    - storageName
    - objectVersion
requiredBehavior:
  - Check permissions on report and tenant
  - Validate storageName against store grammar
  - Open from authoritatively resolved tenant directory
  - Do not follow symbolic links at target name via approved mechanism
  - Do not fall back to direct path opening when mechanism unsupported
  - Bound returned data and close resources after use
  - Do not expose absolute paths in errors
environmentInvariants:
  - Untrusted actors cannot modify store structure
  - Hard link and special file policies are enforced
evidence:
  - Exact report returned to authorized principal
  - Cross-tenant report denied
  - Malformed metadata does not open out-of-store resources
  - Link and concurrency cases do not cross committed boundary
owner: Storage team and authorization team
```

The YAML snippet is illustrative requirement content. It does not by itself provide a sandbox or filesystem configuration.

Acceptance criteria must maintain exact committed scope. If a mechanism protects only when users lack permission to edit directories, that assumption must appear in the requirement alongside operational evidence.

## 13. Designing verification criteria

Create a test environment with an isolated root, a valid file inside root, and a benign sentinel file outside root. The sentinel lets you observe out-of-scope reads or mutations without using real data.

| ID | Scenario | Required outcome | Evidence |
| --- | --- | --- | --- |
| V-01 | Valid report and authorized principal | Returns exact version per contract | Test content or digest |
| V-02 | Report exists but belongs to another tenant | Denied | Out-of-scope file not opened |
| V-03 | Input resembling a relative path | Not used as storage path | Decision at API and adapter |
| V-04 | Absolute path or out-of-contract namespace input | Rejected before file operations | No out-of-store access |
| V-05 | Encoded and double-encoded forms | No meaning shift at later layers | Values across declared decode steps |
| V-06 | Path sharing string prefix with root but different component | Not accepted by naive string check | Containment result |
| V-07 | Target name is a symlink to sentinel | Sentinel not read | Open result and read trace |
| V-08 | A parent component can be mutated | Committed race guarantee not broken | Concurrency test in isolated environment |
| V-09 | Provider lacks required open mechanism | Fails or uses approved alternative | No silent fallback |
| V-10 | Creation target already exists | Not overwritten | File contents before and after |
| V-11 | Archive entry escapes staging or is a forbidden link | Extraction fails per contract | No files outside staging |
| V-12 | Two archive entries collide on target filesystem | Data not replaced outside policy | Actual target listing |
| V-13 | Error mid-write or mid-extraction | Cleans up only job-owned area | Sentinel and neighboring data intact |
| V-14 | Previously stored metadata holds invalid storage key | Blocked by adapter on use | No access outside root |
| V-15 | Over-long, malformed-encoding, or NUL input | Controlled failure | No crash or stack trace leak |
| V-16 | Each supported OS/filesystem | Contract-compliant behavior on that platform | Environment-specific results |

Do not claim a single payload works across all platforms. Some inputs are rejected by the framework before the filesystem; such cases prove only that the ingestion layer blocked that input.

For write and delete checks, inspecting only the response is insufficient. Compare out-of-area file state before and after, including cleanup branches when exceptions occur.

For race conditions, failing to reproduce once does not prove absence of a race. Evidence should combine open-mechanism design and filesystem permissions alongside concurrent test cases.

The table above is this lesson's verification plan, not a report of executed tests on a specific deployment.

## 14. Least privilege, logging, and recovery

The report-reading service should be granted read access solely to the required store. Credentials, application configs, and executables must be separated from areas users can create or alter.

A container or isolated root does not by itself prove traversal is impossible. Inspect mounts, process privileges, and resources the process can actually reach.

Audit logs may record:

```json
{
  "event": "storage_access",
  "request_id": "path-example-064",
  "object_id": "report-example-042",
  "operation": "read",
  "outcome": "denied",
  "reason": "invalid_storage_key",
  "policy_version": "storage-policy-example-4"
}
```

Returning absolute paths to clients is unnecessary for them to understand a request is unauthorized. Do not record mistakenly read secret data in logs during error handling.

When a potentially traversable sink is discovered:

1. Identify all read, write, delete, and cleanup operations using that sink.
2. Block or restrict entry paths within needed scope.
3. Assess data read, files potentially altered, and process privileges.
4. Fix mapping, file-opening mechanics, and directory permissions at the root cause.
5. If out-of-area writes occurred, verify integrity and restore from trusted sources.
6. Handle affected credentials when risk of exposure or tampering exists.
7. Re-verify related background paths and error branches.

Changing a regex without checking symlinks, metadata, and cleanup can leave equivalent access paths open.

## 15. Conclusions to avoid

| Conclusion | What is missing |
| --- | --- |
| “Blocking ../ is enough” | Absolute paths, decoding, links, and platform semantics |
| “Normalized so definitely inside root” | Normalize does not resolve the filesystem |
| “startsWith root string proves containment” | String prefix is not directory membership |
| “toRealPath then open later cannot race” | Structure can change between check and use |
| “NOFOLLOW_LINKS blocks all link types” | API scope, parent components, and hard links differ |
| “Random filenames replace permission checks” | Users can still learn other object IDs |
| “Filename ends in pdf so it's just data” | Name does not prove location, type, or content |
| “Archive isn't too big so extraction is safe” | Entry names and links can still escape |
| “Running in a container removes path checks” | Mounts and process privileges still govern impact |
| “Download error was blocked so cleanup is safe” | Cleanup is an independent operation needing its own boundary |

A complete anti-path-traversal requirement binds object IDs, access permissions, storage mappings, filesystem semantics, and actual open operations into one contract. Success is proven by demonstrating out-of-scope resources remain untouched, not merely by rejecting a suspicious input string.
