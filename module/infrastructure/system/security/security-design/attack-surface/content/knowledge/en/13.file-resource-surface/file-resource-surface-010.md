# Path-based resource lookup

**Path-based resource lookup** is how an application locates and opens a resource using a path or hierarchically structured key. Resources may be files on a server, documents in a repository, objects in object storage, contents inside a package, or items routed via URLs. The application receives an identifier from a request or internal data, translates it into a storage location, verifies permissions, and reads, writes, downloads, or processes the resource.

Paths often look like simple location strings, yet they can directly control which resource a process accesses. If an application builds paths from untrusted data, normalizes inconsistently, or checks permissions before resolving the real target resource, callers can access outside the intended scope. Common flaws include path traversal, symlink escape, cross-tenant access, path confusion between proxies and backends, race conditions between checking and opening files, and archive extraction traversal.

In attack surface management, inventory both **path intake points**, **path resolution components**, **resource stores**, **authorization decisions**, and **the APIs that actually open resources**. The goal is to guarantee each request accesses only the exact resource the principal is authorized to use, within the intended storage zone, handled consistently across every system layer.

## How does path-based lookup work?

A typical lookup flow consists of:

1. The client sends a resource ID, filename, path segment, or object key.
2. The application authenticates the request and identifies the principal, tenant, and access purpose.
3. The application maps the identifier to a resource or constructs a path.
4. The system normalizes and resolves the path per platform rules.
5. The application checks the actual resource, state, and access permissions.
6. The storage component opens the resource via an appropriate API.
7. The application returns content or performs the allowed operation, recording an appropriate audit log.

~~~mermaid
flowchart LR
    CLIENT[Client / API request] --> IDENTIFIER[Resource ID or path]
    IDENTIFIER --> ROUTE[Controller / service]
    ROUTE --> RESOLVE[Lookup and canonicalization]
    RESOLVE --> RESOURCE[Resolved resource]
    PRINCIPAL[Principal / tenant] --> AUTHZ[Authorization]
    RESOURCE --> AUTHZ
    AUTHZ -->|Allowed| OPEN[Open via storage API]
    AUTHZ -->|Denied| REJECT[Reject]
    OPEN --> DATA[(File system / object store)]
    OPEN --> RESPONSE[Response / operation]
    AUDIT[Audit and monitoring] -. monitors .-> AUTHZ
~~~

Critically, permissions must bind to the resolved target resource, not merely the path string submitted by the client. A path can point somewhere else after processing dots, separators, symlinks, mount points, or filesystem rules. Similarly, an object key in cloud storage may look like a path yet not follow filesystem semantics.

## Types of paths to distinguish

Not every value containing slashes represents the same kind of identifier. Determine exact semantics before validating or normalizing.

| Type | Examples | Rules to Understand |
|---|---|---|
| Filesystem path | Path to a file or directory on a server | Separators, root, drives, symlinks, mounts, and filesystem permissions |
| URL path | Path in an HTTP request | Percent-encoding, routing, decoding, and proxy/framework normalization |
| Object storage key | Hierarchical key inside a bucket | Provider key rules; slashes may simply be characters in the key |
| Archive entry path | Item name inside a ZIP/TAR | Extraction target path, separators, and symbolic/hard links |
| Package/resource path | Resource inside a package or classpath | Namespaces, package boundaries, and loader APIs |
| Database-backed locator | Resource ID mapped to a storage path | Tenant, owner, state, and server-managed mapping |

Never mechanically apply filesystem rules to object storage keys or URL paths. For example, normalizing an object key as if it were a Linux path can alter a valid identifier; conversely, treating a URL path as an ordinary string can overlook percent-encoding or prior proxy decoding.

Design should favor stable, server-issued resource IDs followed by controlled mapping lookups. If business logic mandates accepting paths, define the exact path type, platform, permitted root, and resolution rules.

## Path traversal and its variants

**Path traversal** occurs when input data causes an application to access a location outside the intended directory or resource scope. A common cause is concatenating path strings and assuming client-supplied filenames stay inside the root directory.

Forms to evaluate:

- **Parent-directory traversal:** path components navigating to parent directories instead of remaining inside the permitted root.
- **Absolute path injection:** input interpreted as an absolute path, ignoring the intended root directory.
- **Separator confusion:** slashes, backslashes, or platform-specific separators interpreted differently across layers.
- **Encoded traversal:** separators or path segments URL-encoded and decoded in one or more layers.
- **Double decoding:** proxies, frameworks, and applications decoding repeatedly so values change after validation.
- **Prefix confusion:** prefix string checks mistaking a sibling directory with a similar name as a child of root.
- **Alternate path syntax:** drive prefixes, UNC paths, device paths, or OS-specific syntax.
- **Archive traversal:** entry names inside archives escaping the destination directory upon extraction.

Do not rely on character denylists or searching only for `..`. Such checks can miss encodings, alternative separators, Unicode, absolute paths, or filesystem interpretation. Controls must rely on platform-accurate path resolution and verifying the final location lies inside the permitted zone.

## Canonicalization: normalizing and resolving paths

Canonicalization converts varying path representations into a consistent form understood by the platform. The goal is identifying the actual target resource the system will access. Typical operations include:

- URL-decoding exactly once at a defined boundary.
- Normalizing separators per platform or application-defined path format.
- Eliminating redundant path segments per standard filesystem rules.
- Resolving relative paths against a fixed root or working directory.
- Resolving symlinks and determining the actual target path.
- Verifying the resolved path remains inside the permitted root.
- Opening resources in a way that reduces the risk of path changes between check and use.

### Comparing paths properly

Do not test containment using naive string prefix matching. For instance, if root is `/srv/app/data`, checking whether a string starts with `/srv/app/data` can mistakenly accept a sibling directory named `/srv/app/data-old`. Use path-aware APIs to compare path component relationships after normalization or resolution.

### Processing order

Processing must stay consistent across proxies, routers, middleware, and filesystems:

1. Define which layer is responsible for decoding request paths.
2. Decode only once per contract; avoid re-decoding in downstream layers.
3. Convert to library or platform path types rather than manual string manipulation.
4. Resolve against a fixed server-configured root.
5. Check containment on the resolved path.
6. Check resource type and access permissions.
7. Open the resource using appropriate APIs minimizing changes between check and use.

Canonicalization does not replace authorization. A path completely inside root can still point to another tenant's document or a resource the caller lacks rights to access.

## Symlinks, hard links, and mount points

A path appearing inside a permitted directory can still point elsewhere through filesystem links.

- **Symbolic link (symlink):** an entry pointing to another path. A symlink inside an upload directory can point outside root if the application follows links unchecked.
- **Hard link:** multiple directory entries can reference the same inode on filesystems supporting hard links. Checking only the path name may not reflect the full data relationship.
- **Mount point:** a subdirectory can mount another filesystem or volume. If containment must stay within one volume, path string checks alone are insufficient.
- **Windows reparse points:** certain filesystem mechanisms redirect access similarly to links or mounts; use platform-appropriate APIs.

When resources or directories can be modified concurrently by others, resolving and then opening by path risks a race: someone swaps a symlink or directory entry between check and open. This is a **time-of-check to time-of-use (TOCTOU)** race.

Measures:

- Prevent untrusted users from creating symlinks or modifying directories holding sensitive resources.
- Use dedicated storage directories with strict ownership and permissions.
- Where OS support exists, use APIs opening relative to a trusted directory handle without following symlinks, or equivalents.
- On Linux, consider APIs like `openat2` with flags confining resolution under the root directory when supported by platform and runtime.
- On other platforms, use secure directory handle APIs or equivalents; verify support rather than assuming identical behavior.
- Keep root and parent components unmodifiable by untrusted callers.

Calling `resolve` or `realpath` and then reopening by pathname does not always eliminate TOCTOU if another process can modify the filesystem in between.

## Cross-OS path differences

Applications running across operating systems must understand each platform's path rules. A string treated as a valid filename in one environment can be interpreted as an absolute path, network path, or special syntax in another.

| Aspect | Linux / Unix | Windows |
|---|---|---|
| Common separator | Slash (`/`) | Backslash (`\`); many APIs also accept slash |
| Root | `/` | Drive root or UNC share |
| Case sensitivity | Usually sensitive, depending on filesystem | Usually insensitive, depending on filesystem and config |
| Links | Symlinks, hard links, mounts | Reparse points, junctions, symbolic links, hard links |
| Special names | Filenames and bytes per filesystem rules | Reserved device names, trailing dots/spaces, alternate data streams, and device paths |
| Permissions | UID/GID, mode bits, ACLs, mount options | ACLs, tokens, integrity levels, and share permissions |

Do not blindly convert slashes/backslashes or lowercase entire paths to "normalize" without understanding semantics. Changing case can collapse two distinct resources on case-sensitive filesystems; conversely, case-sensitive comparisons on Windows may disagree with how the OS opens files.

On Windows, account for drive-relative paths, UNC paths, device namespaces, reserved names, colons in alternate data streams, and API normalization behavior. On Unix-like systems, watch symlinks, mounts, execute bits, and writable directories. Use runtime path libraries and test on the actual target OS.

## URL decoding and cross-layer discrepancies

For routes like `/files/{path}`, requests can traverse CDNs, WAFs, reverse proxies, web servers, and framework routers before reaching the application. Each layer may handle percent-encoding, slashes, backslashes, dots, or repeated separators differently.

If a WAF inspects one representation while the backend resolves another, a request can bypass upstream policy and resolve to a different path downstream. Therefore:

- Explicitly assign which layer decodes URL paths.
- Never double-decode a value already decoded by the framework.
- Never partially decode and pass the result to a library that decodes again.
- Audit how WAF, proxy, and backend handle encoded slashes, backslashes, dot segments, and duplicate separators.
- Maintain a single canonical representation end-to-end and reject ambiguous paths.
- Avoid logging raw paths in dashboards in ways that lose encoding details needed for investigation; record both safely sanitized canonical values and required metadata separately.

For URLs, distinguish request paths from filesystem paths. Never append URL paths directly onto storage directories without dedicated mapping and validation.

## Authorizing resolved resources

A path lookup flaw can be a locator flaw or an authorization flaw. Both must be addressed separately:

- **Path containment:** does the resource lie inside the storage zone permitted for the function?
- **Authorization:** does the current principal hold permission to perform the action on that specific resource?

For example, a document download API uses `/documents/{documentId}`. The server might resolve a valid file inside the documents directory, yet without checking tenant and owner, a user can change `documentId` to read someone else's document. This is object-level authorization failure (IDOR/BOLA), even without path traversal.

Correct workflow:

1. Authenticate the principal and derive tenant/role from trusted context.
2. Query the resource ID within a repository scoped to the appropriate tenant or boundary.
3. Check permissions on the resource record and specific action.
4. Retrieve the server-managed storage locator; never trust arbitrary client-sent paths.
5. Resolve the locator under the configured root or bucket.
6. Verify containment, file state, and resource type.
7. Open the resource and execute the operation.
8. Record an audit event with resource ID, principal, action, and outcome.

Never treat filenames, paths, or guessable IDs as proof of permission. Do not check permissions only on the parent directory if individual resources carry separate owners, tenants, or data classifications.

## Safe implementation pattern: prefer resource IDs

Designs are generally safer and easier to govern when clients send a server-issued ID instead of a filesystem path.

~~~python
from pathlib import Path

STORAGE_ROOT = Path("/srv/app/private-documents").resolve(strict=True)

def download_document(principal, document_id):
    # Repository scoped by tenant; client does not supply filesystem paths.
    record = repository.get_document(
        document_id=document_id,
        tenant_id=principal.tenant_id
    )
    if record is None:
        raise NotFound()

    authorization.require(principal, "document.read", record)

    # storage_name is server-generated and stored in the record.
    candidate = (STORAGE_ROOT / record.storage_name).resolve(strict=True)
    try:
        candidate.relative_to(STORAGE_ROOT)
    except ValueError:
        raise SecurityError("Stored resource is outside the storage root")

    if not candidate.is_file():
        raise NotFound()

    return open(candidate, "rb")
~~~

This example illustrates ID mapping and containment checks; real applications must also address TOCTOU if directories can be modified concurrently by other processes. Ideally, storage directories disallow direct modification by callers and opens use platform-safe relative handle primitives. Never store user-supplied original filenames as `storage_name`; use random names or server-generated IDs.

## Handling path inputs when unavoidable

Some products provide features to select relative files inside a workspace, such as document managers or build systems. When accepting paths is unavoidable, restrict them to relative paths under a configured root and reject all ambiguous cases.

Python example of basic containment:

~~~python
from pathlib import Path

ROOT = Path("/srv/app/workspaces/team-a").resolve(strict=True)

def resolve_workspace_file(relative_name: str) -> Path:
    if not relative_name or "\x00" in relative_name:
        raise ValueError("Invalid path")

    requested = Path(relative_name)
    if requested.is_absolute():
        raise ValueError("Absolute paths are not allowed")

    resolved = (ROOT / requested).resolve(strict=True)
    try:
        resolved.relative_to(ROOT)
    except ValueError:
        raise ValueError("Path is outside the workspace")

    return resolved
~~~

This snippet illustrates post-resolution path checking; it does not automatically solve all platform differences or TOCTOU. Protect directories against concurrent modifications, symlinks, mounts, and permissions. If subdirectories are unnecessary, an allowlist of resource names or IDs is far simpler than arbitrary paths.

In Java, use the `Path` API to normalize and compare by path components:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

Path root = Paths.get("/srv/app/workspaces/team-a").toRealPath();
Path requested = Paths.get(relativeName);
if (requested.isAbsolute()) {
    throw new SecurityException("Absolute path is not allowed");
}

Path candidate = root.resolve(requested).normalize();
if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside the workspace");
}

Path realCandidate = candidate.toRealPath();
if (!realCandidate.startsWith(root)) {
    throw new SecurityException("Resolved path is outside the workspace");
}
~~~

This is likewise a basic containment example. If the filesystem can change concurrently, a race can still occur between check and open. Consider `SecureDirectoryStream` or platform-equivalent secure opens, and protect root and parent directories from unauthorized writes.

## Object storage and resource keys

Object storage typically uses buckets/containers with object keys. Keys may include slashes to mimic hierarchy, yet many services treat keys as identifier strings rather than filesystem paths. Therefore, never automatically apply OS path normalization to object keys.

Required controls:

- Use fixed buckets/containers per application or tenant with appropriate policies.
- Generate keys server-side from resource IDs or controlled namespaces.
- Never allow clients to select arbitrary buckets or prefixes.
- Check permissions on the object record and tenant before granting read/write access.
- Issue short-lived presigned URLs scoped to exact method and object; never sign URLs for caller-provided keys without checking permissions.
- Do not treat prefixes as security boundaries unless provider policies enforce permissions on those prefixes.
- Account for encoding, Unicode, and the distinction between keys and object access URLs.
- Audit URL issuance, reads, writes, deletes, and policy changes.

If object keys are converted into filesystem paths during syncing or exports, apply dedicated mapping and checks. A valid object storage key is not inherently a safe server filesystem path.

## Archive extraction and path-based resource lookup

When extracting ZIP, TAR, or other archives, applications derive destination paths from internal entry names. Entry names can come from external sources and must be treated as untrusted data.

Risks include:

- Entries with relative paths escaping the extraction directory.
- Entries using absolute paths or OS-specific syntax.
- Entries creating symlinks followed by subsequent entries writing through those links.
- Archives with duplicate entries or distinct names colliding after normalization.
- Unicode or case-folding causing two archive-distinct names to collide on the target filesystem.
- Archive bombs or high entry counts exhausting resources.

Measures:

1. Select a fresh extraction directory per job, unwritable by other users.
2. Parse entries using maintained archive libraries; avoid custom format parsing unnecessarily.
3. Reject absolute paths, path escapes, unsupported entries, and unneeded special entry types.
4. Resolve destinations under the extraction directory and verify containment before creating files.
5. Never follow archive-created symlinks; reject symlinks/hard links if the feature does not need them.
6. Handle name collisions, Unicode, and case sensitivity according to the target filesystem.
7. Cap total decompressed size, per-entry size, entry count, depth, and processing time.
8. Never extract directly into application, configuration, or executable directories.

Pre-write containment checks must be paired with safe file creation. If the destination directory can be altered between check and write, TOCTOU risks remain.

## Common flaws in path-based lookup

| Flaw | Cause | Control |
|---|---|---|
| Path traversal | Concatenating paths from untrusted data | Resource IDs, root-based resolution, and containment checks |
| Absolute path injection | Accepting absolute paths from clients | Accept IDs or bounded relative paths only |
| Broken prefix checks | Using string `startsWith` to check root | Compare resolved `Path` objects by components |
| Symlink escape | Following links leading outside root | Directory protection, symlink controls, and secure opens |
| TOCTOU | Filesystem modified after check before open | Directory handles, no-follow/secure opens, unmodifiable dirs |
| Double decoding | Multiple layers decoding request paths | Single authoritative decode point and unified representation |
| Separator confusion | Proxy/backend treating slashes and backslashes differently | Normalize at boundaries and test end-to-end |
| Cross-tenant lookup | Resource ID or path not scoped to tenant | Authorization on resource record and tenant |
| Argument/path confusion | Filenames interpreted as flags by target tools | Dedicated API arguments, allowlists, and `--` delimiters where supported |
| Archive traversal | Entries escaping extraction directory | Per-entry resolution, containment, and no link following |
| Object key confusion | Applying filesystem semantics to object keys | Use provider key APIs/semantics |
| Case/Unicode collision | Differently encoded names colliding on filesystem | Normalize per target policy and reject collisions |
| Resource exhaustion | Deep paths, excessive entries, or huge files | Limit length, depth, count, and size |

## Designing a path lookup inventory record

Every path intake and resolution point should have a record tracing source, root, storage, and authorization decisions.

| Field | Content to Record |
|---|---|
| Lookup ID | Stable identifier of the lookup point |
| Application / service | Application or service performing the lookup |
| Entry point | Route, API, job, upload, admin tool, or integration |
| Input type | Resource ID, URL path, filesystem path, archive entry, or object key |
| Input source | User, partner, database, queue, config, or pipeline |
| Storage backend | Filesystem, volume, object storage, package, or database |
| Root / namespace | Configured root directory, bucket/prefix, or namespace |
| Resolution logic | Decoding, normalization, resolution, symlinks, and path comparison |
| Authorization | Principal, tenant, owner, action, and policy |
| Open mechanism | File API, directory handle, object API, or presigned URL |
| Link handling | Symlinks, hard links, mounts, and reparse points |
| Platform | OS, filesystem, runtime, and config differences |
| Limits | Path length, depth, size, entry count, and timeout |
| Logging / audit | Resource ID, principal, action, outcome, and redaction |
| Owner / evidence | Accountable team, tests, configs, and verification date |

Do not store file contents, secrets, or paths revealing sensitive details in the inventory unnecessarily. Record logical roots or references to protected configs, and restrict who can read detailed storage layouts.

## Discovery and assessment process for path-based lookup

### 1. Define scope

List applications, APIs, workers, admin tools, repositories, storage backends, environments, and owners. Identify which routes accept paths, resource IDs, object keys, or archives. Record tenants, test data, and approved permissions.

### 2. Locate intake points and resource-opening sinks

Review route parameters, query parameters, request bodies, headers, uploads, queues, and configs. Locate APIs opening files, resolving paths, reading archives, issuing presigned URLs, or accessing objects. Identify storage wrappers and libraries in use.

### 3. Trace mappings and dataflows

Document how client data travels through routers, controllers, services, databases, queues, and workers. Pinpoint where paths or object keys are built, decoded, normalized, and opened. Do not overlook data persisted from earlier requests.

### 4. Identify roots and semantics

Record root directories, volumes, buckets, prefixes, or namespaces. Identify OS, filesystem, case sensitivity, separators, URL decoding, symlinks, and mount behavior. Check whether proxies and backends interpret paths identically.

### 5. Evaluate containment and link handling

Verify final paths stay inside permitted roots. Inspect symlinks, hard links, mounts, reparse points, archive entries, and race conditions. Assess write permissions on directories and parent components.

### 6. Evaluate authorization

Verify permissions on the post-lookup resource record, including principal, tenant, owner, and action. Test for cross-tenant access, IDOR/BOLA, and boundaries across read, write, delete, list, or share actions.

### 7. Test safely

Use dummy files and test accounts. Test relative paths, absolute paths, separators, encodings, colliding names, symlinks in isolated environments, denied permissions, nonexistent resources, and archive entries. Never read out-of-scope system files or real data; never modify production directories to induce races.

### 8. Document and track remediation

Record lookup ID, source, sink, root, mapping, authorization, platform, owner, evidence, and priority. After fixes, retest the same flows and verify live configurations across all environments. Update the inventory when adding storage, changing path semantics, or swapping libraries.

## Example: multi-tenant document download API

A SaaS platform stores multi-tenant documents on a filesystem. An API takes a document ID and returns file contents. Each database record includes `tenant_id`, `owner`, a server-generated `storage_key`, and status.

Correct flow:

1. API authenticates the caller.
2. Repository queries `document_id` scoped to the permitted tenant.
3. Policy verifies the principal holds read rights on the document record.
4. Server retrieves the internally generated and managed `storage_key`.
5. Storage layer resolves the key under the configured tenant root or namespace.
6. System checks containment, file state, and safe open mechanics.
7. API streams content, logs an audit event, and avoids exposing filesystem paths.

| Scenario | Expected Outcome |
|---|---|
| ID belongs to current tenant and caller holds read permission | Returns the correct document |
| ID exists but belongs to another tenant | Does not disclose document; denies per policy |
| ID does not exist | Returns appropriate not-found error without leaking storage path |
| `storage_key` tampered to path outside root | Rejected and security event logged |
| File swapped with symlink in writable directory | Secure open or directory permissions block out-of-scope access |
| Document revoked or deleted | Access denied even if physical file still exists |
| Client sends filesystem path instead of document ID | Rejected for violating API contract |

This example separates three decisions: locating the right record, verifying permissions on that record, and opening the right physical file. Performing only one of the three is insufficient to protect documents.

## Prioritizing path lookup risks

When facing multiple lookup points, prioritize by:

- Paths or keys controlled by Internet users or partners.
- Resources holding sensitive data, secrets, configs, or executables.
- Processes with broad read/write rights or running under privileged accounts.
- Root directories with subdirectories allowing callers to write or create links.
- Lookups behind multiple proxy layers with differing decoding behaviors.
- Resources shared across multiple tenants or groups.
- Systems extracting archives or processing external packages.
- Lack of auditing, containment checks, or clear ownership.

| Priority | Indicators | Action |
|---|---|---|
| Critical | External callers can access outside root or across tenants; high-privilege process | Restrict endpoint/credentials per incident workflow and fix containment/authorization immediately |
| High | Dynamic paths, symlinks, or inconsistent decoding; sensitive resources exposed | Prioritize migrating to resource IDs, secure resolution, and resource permission checks |
| Medium | Containment checks exist but miss platform, link, collision, or audit checks | Schedule hardening and testing within target SLA |
| Low | Server-managed ID mapping, fixed root, full authorization, and isolated storage | Maintain monitoring and periodic review |

This is a reference framework; adjust based on data, process privileges, exposure, and concrete evidence.

## Testing and post-remediation verification

Tests should prove that lookups open only authorized resources:

- Valid resource IDs return the exact resource within the principal's scope.
- IDs belonging to other tenants cannot be accessed by altering IDs.
- Absolute paths, relative paths escaping root, and malformed paths are rejected.
- Percent-encoding and separators are handled consistently across proxies, frameworks, and backends.
- Symlinks, reparse points, or mounts cannot lead lookups outside permitted zones.
- Write permissions on root and parent directories prevent callers from altering mappings or creating unauthorized links.
- Deleted, revoked, or permission-changed files are not returned merely because the path still exists.
- Archive entries cannot write outside target directories and enforce size/count limits.
- Object keys follow object storage semantics rather than filesystem paths.
- Permission checks and resource opens do not introduce exploitable TOCTOU windows within the threat model.
- Logs record resource ID, principal, and outcome without leaking sensitive content or paths.

Use fixtures, temporary directories, test buckets, and test accounts. Never attempt to read system files, production secrets, or other users' resources. For TOCTOU, assess permission structures and safe open APIs; never create destructive races in live user-serving environments.

## Maintaining inventory across changes

The path-based surface evolves when applications add routes, switch storage, change filesystems, add workers, or integrate archives. Update the inventory when:

- Adding endpoints receiving paths, filenames, object keys, or archives.
- Changing root directories, volumes, buckets, prefixes, or namespaces.
- Changing OS, filesystem, container mounts, or service account permissions.
- Changing proxies, WAFs, routers, URL decoders, or path libraries.
- Changing how filenames, resource IDs, or storage mappings are stored.
- Adding upload, download, preview, export, import, or extraction features.
- Changing symlinks, shared folders, mounts, or secure open mechanisms.
- Discovering path traversal, cross-tenant lookup, collisions, or TOCTOU.

Integrate path lookup checks into code reviews, test suites, and storage change workflows. Track the number of inventoried lookup points, percentage using resource IDs, count of endpoints accepting free-form paths, roots with broad write permissions, cross-tenant findings, and time to resolve unowned lookups.

## Common misconceptions

- **Simply blocking `../` is enough.** This misses absolute paths, alternative separators, encodings, symlinks, and OS semantics.
- **Paths starting with root are inside root.** String prefix checks can mistake sibling directories; compare `Path` components after resolution.
- **Once resolved, it is safe to open.** Filesystems can change between check and use; use secure opens and proper directory permissions.
- **A valid path means the caller has permission.** Containment and authorization are two separate checks.
- **Server-stored filenames are trustworthy.** Original data may originate from users; only server-generated, controlled names or keys belong in storage locators.
- **Object keys are filesystem paths.** Object storage has distinct semantics; do not apply OS normalization mechanically.
- **A dedicated upload directory eliminates traversal.** Symlinks, write permissions, archive entries, and races still need control.
- **No path parameter in the API means no path lookup.** Data from databases, queues, configs, or archives can still reach sinks.
- **Hiding paths in responses is enough.** Concealing paths reduces info exposure, but never replaces containment and authorization.
- **Checking parent directory permissions is enough.** Permissions on individual resources, tenants, and actions still require verification.

## Self-check

1. How does path-based resource lookup differ from accepting a resource ID?
2. How do path traversal and argument injection differ?
3. Why is canonicalization needed before checking containment?
4. How can symlinks and TOCTOU invalidate path check results?
5. Why is string prefix matching insufficient to confirm a path sits inside root?
6. Distinguish path containment from resource authorization.
7. Why do object storage keys and archive entries require separate handling rules?
8. What changes should trigger updating the path lookup inventory?

## Conclusion

Path-based resource lookup bridges request- or system-provided identifiers to the physical resources an application opens. Safe management requires classifying path types, tracing dataflows, normalizing and resolving consistently, verifying containment, handling symlinks/TOCTOU, and enforcing authorization on resolved resources. Favoring server-managed resource IDs, fixed storage roots, safe open APIs, and least privilege reduces path traversal and cross-tenant access risks. When lookup points, storage mappings, and controls are inventoried, tested, and updated alongside infrastructure changes, organizations clearly bound access paths to files and resources.
