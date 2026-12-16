# Defining Read, Write, and Delete Permissions per Application User

An application that stores data in files may serve multiple users, groups, or tenants. Not everyone who logs in successfully is allowed to read every record, modify every file, or delete another person's data. The application needs to determine **which principal is allowed to perform which action on which resource**, and then check permissions before opening, reading, writing, replacing, or deleting data.

Application user permissions are different from the permissions of the operating system account running the JVM. For example, a Java service may run under a single operating system account while serving thousands of application accounts. To the filesystem, all JVM operations are typically seen by the OS under the same process identity. Therefore, relying solely on directory read/write permissions cannot distinguish that Alice can read Alice's profile while Bob can only read Bob's profile.

This lesson falls within the scope of **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based data persistence in Java using `Path`, `Files`, record formats, and directory organization. When designing storage security, you need to model principals, resources, and actions; define read/write/delete policies; enforce permission checks at service boundaries; protect paths and filesystem operations; and record an audit trail to explain access decisions.

The examples use Java NIO.2; examples with `record` require Java 16 or later and `switch` expressions require Java 14 or later. For Java 11, replace `record` with an immutable class and `switch` expressions with standard `switch` statements.

## 1. Distinguishing Application Permissions from Filesystem Permissions

There are two distinct control layers:

**Application authorization** decides whether an authenticated user is allowed to perform a business action on a record, object, or tenant. For example:

- Alice is allowed to read profiles whose `ownerId` is Alice.
- A team manager is allowed to read profiles of members in their team.
- Support staff are allowed to read metadata but not view sensitive content.
- Only the owner or an administrator is allowed to delete a document.

**Filesystem permissions** are enforced by the operating system for a process identity on a file or directory. For example:

- The service account is allowed to read/write the data directory.
- Other operating system users are not allowed to read data files.
- The backup directory is reserved only for the backup account.
- Secret files can only be read by an authorized service account.

| Question | Application Layer | Filesystem Layer |
|---|---|---|
| Can Alice read record 42? | Yes | Does not know who Alice is if the JVM shares a service account |
| Can the Java process open the file? | Can request to open | The operating system decides based on process identity |
| Can Bob delete Alice's document? | Application policy decides | The filesystem typically only sees the JVM requesting deletion |
| Can another OS user read the data directory? | Insufficient to control | POSIX mode or Windows ACL decides |

Both layers are needed. The application layer protects business-level permissions; the filesystem protects the data store from unauthorized accounts and processes.

## 2. The Principal, Resource, and Action Model

At minimum, an authorization decision requires three components:

- **Principal:** who is requesting the operation. This can be a user, service account, tenant, or workload identity.
- **Resource:** the data or object being accessed. For example, a record, profile, file, directory, snapshot, or partition.
- **Action:** the requested operation. For example, `READ`, `CREATE`, `UPDATE`, `DELETE`, `LIST`, `EXPORT`, or `RESTORE`.

Example:

~~~text
Principal:
  userId = alice
  tenantId = team-blue
  roles = [MEMBER]

Resource:
  type = DOCUMENT
  documentId = doc-104
  ownerId = alice
  tenantId = team-blue
  classification = INTERNAL

Action:
  READ
~~~

The policy evaluates those attributes and returns an `ALLOW` or `DENY` decision. Do not pass a boolean such as `isAdmin` throughout the system and let every place interpret it differently. Create an authorization service or policy component with a uniform interface.

For `CREATE`, the resource does not yet exist, so the policy needs to evaluate the principal, action, and **collection/parent scope** along with the intended attributes of the new resource. For example, a user may create a document in a project they belong to, but must not specify a different `tenantId` in the payload to write into another tenant.

### 2.1. A Resource Is Not Necessarily a Physical File

A record may reside inside a shared segment file alongside many other records. If the application only checks permissions at the file level, access will be overly broad: someone allowed to read one record could read the entire segment.

When a file contains multiple tenants or multiple owners, authorization must occur at the record level after parsing identifying metadata. Permissions must be checked before returning the payload to the caller.

If possible, organize data to physically scope files by tenant or partition. However, file partitioning does not replace authorization: a guessable path or another API could still open the wrong partition if permissions are not checked.

## 3. Authenticate First, Authorize Second

Authentication and authorization are two distinct steps:

1. **Authentication:** verify the identity of the principal.
2. **Authorization:** decide whether the principal is allowed to perform the action on the specific resource.

Do not take `userId` from a request parameter and trust that it represents the logged-in user. The principal must come from a server-verified authentication context, such as a security context or a token whose signature, issuer, audience, and expiration have been verified.

Dangerous example:

~~~java
// Do not use an arbitrary caller-supplied userId as an authenticated identity.
String userId = request.getParameter("userId");
Path file = root.resolve(userId + ".dat");
~~~

A caller could change `userId` to attempt reading another user's data. Instead, retrieve the principal from the server-managed authentication context and check permissions against the resolved resource.

## 4. Deny by Default and Least Privilege

A secure policy should follow these principles:

- **Deny by default:** if no matching `ALLOW` rule exists, deny access.
- **Least privilege:** each principal only has the permissions required for its task.
- **Explicit action:** read permission does not automatically include write or delete permission.
- **Scope limitation:** permissions are bounded by owner, tenant, group, or resource.
- **Separation of duties:** approvers, executors, and operational services can be separate roles.
- **Fail closed:** if the policy engine, permission metadata, or membership cannot be read, deny the sensitive operation.

Do not use logic like "if not admin, allow when no rule exists." When policy data is missing, the result must be `DENY`, or an `ERROR` handled as `DENY`.

## 5. RBAC: Role-Based Access Control

Role-Based Access Control (RBAC) assigns roles to principals and permissions to roles.

Example:

| Role | READ | CREATE | UPDATE | DELETE | EXPORT |
|---|---:|---:|---:|---:|---:|
| VIEWER | Yes | No | No | No | No |
| EDITOR | Yes | Yes | Yes | No | No |
| RESOURCE_OWNER | Yes | Yes | Yes | Yes | No |
| AUDITOR | Limited | No | No | No | Limited |
| TENANT_ADMIN | Tenant-scoped | Yes | Yes | Yes | By policy |

RBAC is easy to manage when permissions align with job functions. However, roles alone are often insufficient. Two people with the same `EDITOR` role are not necessarily allowed to modify the same record.

Combine roles with scopes or resource attributes—for example, an editor can only update documents belonging to a project of which they are a member.

### 5.1. Permissions Should Not Be Encoded as Overly Granular Roles

Avoid creating per-resource roles such as `EDITOR_DOCUMENT_42`, `EDITOR_DOCUMENT_43`. The number of roles will grow rapidly and become hard to audit. Use roles for job functions, then use ownership, tenant, and relationships to constrain resources.

## 6. ABAC: Attribute-Based Access Control

Attribute-Based Access Control (ABAC) makes decisions based on attributes of the principal, resource, action, and environment.

Policy example:

~~~text
ALLOW READ if:
  principal.active == true
  AND principal.tenantId == resource.tenantId
  AND (
      principal.userId == resource.ownerId
      OR principal.roles contains "TENANT_ADMIN"
      OR principal.groups intersects resource.readGroups
  )
~~~

For `UPDATE`, additional conditions can be added:

~~~text
ALLOW UPDATE if:
  principal.active == true
  AND principal.tenantId == resource.tenantId
  AND (
      principal.userId == resource.ownerId
      OR principal.roles contains "EDITOR"
  )
  AND resource.state != "ARCHIVED"
~~~

ABAC is flexible when permissions depend on tenant, owner, classification, record state, or time. However, complex policies need to be versioned, tested, and logged with clear decision reasons.

## 7. Combining RBAC and ABAC

A practical design often uses roles to define capabilities and attributes to constrain scope.

For example:

- `VIEWER` has the `READ` capability.
- `EDITOR` has the `READ` and `UPDATE` capabilities.
- `OWNER` has the `READ`, `UPDATE`, and `DELETE` capabilities.
- After determining capability, the policy checks `tenantId`, `ownerId`, project membership, and resource state.

Pseudo-code:

~~~java
import java.util.Set;

enum Action {
    READ, CREATE, UPDATE, DELETE, EXPORT
}

record Principal(
    String userId,
    String tenantId,
    Set<String> roles,
    boolean active
) {}

record ResourceDescriptor(
    String resourceId,
    String tenantId,
    String ownerId,
    String state
) {}

record Decision(
    boolean allowed,
    String reasonCode
) {}
~~~

In Java 16 and later, you can use `record`. For Java 11, replace it with an immutable class with a constructor and accessors.

A simple policy:

~~~java
static Decision authorize(
        Principal principal,
        ResourceDescriptor resource,
        Action action) {

    if (principal == null || !principal.active()) {
        return new Decision(false, "PRINCIPAL_INACTIVE");
    }

    if (!principal.tenantId().equals(resource.tenantId())) {
        return new Decision(false, "TENANT_MISMATCH");
    }

    boolean owner = principal.userId().equals(resource.ownerId());
    Set<String> roles = principal.roles();

    boolean allowed = switch (action) {
        case READ -> owner
            || roles.contains("VIEWER")
            || roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case CREATE -> roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case UPDATE -> owner
            || roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case DELETE -> owner
            || roles.contains("TENANT_ADMIN");
        case EXPORT -> roles.contains("TENANT_ADMIN")
            || roles.contains("AUDITOR");
    };

    return new Decision(
        allowed,
        allowed ? "POLICY_ALLOW" : "NO_MATCHING_ALLOW_RULE"
    );
}
~~~

This is an illustrative example. A production policy must check resource state, membership, special permissions, and deny-override rules. You also need to avoid `NullPointerException` by validating required attributes when constructing `Principal` and `ResourceDescriptor`.

Do not scatter policy `switch` statements across controllers, repositories, and filesystem helpers. Centralize decisions in a single independently testable component called at every entry point.

## 8. Distinguishing READ, LIST, EXPORT, and DELETE

Actions carry different risk levels:

- **READ:** read a known resource.
- **LIST:** list resources within a scope. This can expose IDs, filenames, or the existence of data.
- **EXPORT:** read multiple resources and create an external copy; typically requires a separate permission.
- **UPDATE:** modify content or metadata.
- **DELETE:** delete or mark for deletion.
- **RESTORE:** bring deleted data back.
- **ADMINISTER:** change policy, owner, or membership.

Do not assume `READ` permission includes `LIST` or `EXPORT`. For example, a user might be able to read a shared document when they know its ID, without being allowed to list all documents in the project.

`DELETE` must also distinguish soft delete from physical delete. Soft delete changes record state; physical delete removes bytes or files. The two actions have different impact and recoverability, so they may require two separate capabilities.

## 9. Checking Permissions at Every Data Entry Point

Authorization must be checked at the service/repository boundary, where the application knows the principal, resource, and action.

Entry points to consider:

- HTTP or RPC APIs.
- Background jobs.
- Scheduled tasks.
- CLIs or administrative tools.
- Import/export.
- Recovery and restore.
- Migrations.
- Plugins or integrations.
- Internal service calls.

Do not check permissions only in the UI or controller. Another endpoint, background job, or helper might call the repository directly and bypass the check.

A pattern:

~~~java
import java.nio.file.AccessDeniedException;

Document readDocument(
        Principal principal, String documentId) throws IOException {

    ResourceDescriptor descriptor =
        metadataRepository.findDescriptor(documentId);

    Decision decision = policy.authorize(
        principal, descriptor, Action.READ
    );

    audit.record(principal, descriptor, Action.READ, decision);

    if (!decision.allowed()) {
        throw new AccessDeniedException("Not authorized to read document");
    }

    return fileRepository.read(descriptor);
}
~~~

This example assumes the metadata lookup does not disclose sensitive content. If resource IDs can be guessed, responses may return the same error for `NOT_FOUND` and `DENIED` to limit existence probing, depending on product requirements.

## 10. Do Not Let Repositories Trust That Callers Are Already Authorized

A repository can expose an API that only accepts an authorization context or a capability object created by the policy component after granting access.

Conceptual example:

~~~java
final class AuthorizedResource {
    private final String resourceId;
    private final Action action;
    private final String principalId;

    // Constructor callable only by the policy/service package.
}
~~~

After authorizing, the service creates an object representing the confirmed access permission and passes it down to the repository. This reduces the risk of a helper being invoked without a principal.

However, a capability object inside the same JVM is not a security boundary against malicious code already running inside the process. It is a design mechanism to prevent accidentally omitting authorization checks in the codebase.

## 11. Safely Resolving Paths from Resource IDs

Do not allow callers to pass arbitrary filesystem paths. APIs should accept a resource ID, which the repository maps to a path under the configured root.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveResource(Path root, String resourceId)
        throws IOException {
    if (resourceId == null
            || !resourceId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Invalid resource ID");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    if (Files.isSymbolicLink(normalizedRoot)
            || !Files.isDirectory(normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Store root is not a valid directory");
    }
    Path target = normalizedRoot.resolve(resourceId + ".dat").normalize();

    if (!target.startsWith(normalizedRoot)) {
        throw new IOException("Path escapes data directory");
    }

    Path current = normalizedRoot;
    for (Path component : normalizedRoot.relativize(target)) {
        current = current.resolve(component);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in path");
        }
    }

    return target;
}
~~~

This example uses an ID with a restricted alphabet to reduce path traversal risk. If valid IDs contain Unicode or other characters, use a safe filename encoding scheme instead of direct string concatenation.

Checking `startsWith` on a normalized `Path` lexically blocks `..` components from escaping the root. It does not by itself address junctions, mount points, or concurrent directory modifications. Do not treat this snippet as protection against all race conditions.

## 12. Symbolic Links, Junctions, and Path Traversal

An attacker may try to create a path pointing elsewhere:

~~~text
store/
  documents/
    doc-100.dat
    private -> D:/secrets
~~~

If the application follows symbolic links, the path appears to be inside the store while actually pointing outside. You need to:

- Avoid following symbolic links when traversing the store unless there is a clear reason.
- Check each path component according to policy.
- Disallow manifests or requests from supplying absolute paths.
- Disallow `..` from escaping the root.
- Control write permissions on parent directories.
- Use `SecureDirectoryStream` if the provider supports it and safe relative opening is needed.
- On Windows, account for junctions/reparse points and ACLs; `Files.isSymbolicLink` does not represent every type of reparse point.

Checking a path once and opening the file afterward can still suffer from TOCTOU if an attacker can modify directories between the two steps. The primary defenses are protecting directory write permissions, locking by protocol, and using safe directory-relative APIs when available.

## 13. TOCTOU: Check Permission Before Operating

TOCTOU (time-of-check to time-of-use) occurs when a checked condition changes before use.

Example:
1. The application checks that the resource is inside the root.
2. Another process replaces the directory with a symbolic link.
3. The application opens the path.
4. The operation may touch a file outside the root.

Similarly, ownership or membership may be revoked after the policy check but before the write. You need to define the point at which authorization takes effect.

Ways to reduce risk:
- Keep the store directory writable only by the service account.
- Hold appropriate locks during resolution and operation.
- Open a handle safely and operate through the handle when APIs/providers support it.
- Re-check version/owner before committing.
- Use immutable artifacts and manifests to reduce modifying files while they are being read.
- For long-running operations, define a policy snapshot or re-check before the commit point.

For sensitive operations, the final decision should be tied to a transaction/version. If the resource changed owner or state after the check, reject the commit and require the caller to retry.

## 14. Filesystem Permissions for Data Directories

The JVM typically runs under a dedicated service account. Data directories should be created with least-privilege permissions:

- The service account has the necessary read/write permissions.
- Unrelated OS users have no access.
- Directories containing secrets and keys have narrower permissions.
- The backup account only has the permissions required for backups.
- Audit logs cannot be modified or deleted by regular application users.
- Staging directories do not allow other users to create symlinks or replace files.

On POSIX, you can use owner/group/mode and ACLs. On Windows, use NTFS ACLs by SID and inheritance. Enforcement mechanisms vary by filesystem/provider; do not assume one portable permission set behaves identically across all operating systems.

Do not run the service under an administrator/root account unless necessary. If a process has overly broad privileges, a path traversal bug can have much larger consequences.

## 15. Java NIO: Checking and Setting POSIX Permissions

POSIX permissions can be set at file creation time if the filesystem supports them:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.FileAttribute;

static Path createPrivateFile(Path path) throws IOException {
    FileAttribute<?> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createFile(path, permissions);
}
~~~

This snippet can throw `UnsupportedOperationException` on filesystems that do not support POSIX attributes. Do not catch the exception and silently create a public file. Define an explicit policy per platform and verify permissions after creation.

If you need to create a private directory:

~~~java
static Path createPrivateDirectory(Path path) throws IOException {
    FileAttribute<?> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------")
        );

    return Files.createDirectory(path, permissions);
}
~~~

Permissions of newly created files are often affected by `umask` or default ACLs if not explicitly specified. Check the actual configuration and inherited permissions on the parent directory.

## 16. Windows ACLs and Portability Limits

Windows uses ACLs based on security identifiers (SIDs), inheritance, and access control entries. Java NIO provides views such as `AclFileAttributeView` when supported by the provider.

Do not assume a POSIX mode like `rw-------` translates verbatim to NTFS. You need to check:
- The service account SID.
- The root directory ACL.
- Inherited permissions from the parent directory.
- Delete permission on files and delete-child permission on directories.
- Permission to modify ACLs.
- Special backup/restore privileges.

You can check for `AclFileAttributeView`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;

static boolean supportsAcl(Path path) throws IOException {
    return Files.getFileAttributeView(
        path, AclFileAttributeView.class
    ) != null;
}
~~~

The existence of the view does not prove the current ACL is correct. Read the ACL, compare it against deployment policy, and test with the actual runtime account. If the provider does not support the view, use OS provisioning procedures or controlled deployment tooling.

## 17. Temporary File Permissions and Atomic Replace

Safe writes often use a temporary file and then move it to replace the target file. Temporary files also hold sensitive data, so they must have the right permissions from the moment of creation.

A common mistake:
1. Create a temp file with broad default permissions.
2. Write sensitive data.
3. `chmod` it to private afterward.
4. Another process may have already read it in the meantime.

Create temporary files inside a private directory with restricted permissions and set permissions at creation time if supported by the provider. Never place temp files in a shared directory writable by untrusted users.

When an atomic move replaces an old file, the new file's metadata/ACL may replace the old file's metadata depending on the filesystem. Do not assume old permissions are automatically preserved. Set the ACL/permissions on the temp file before publishing and verify after the move.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

static void writePrivateReplacement(
        Path directory, Path target, byte[] content) throws IOException {

    Path safeDirectory = directory.toAbsolutePath().normalize();
    Path safeTarget = target.toAbsolutePath().normalize();
    if (!safeDirectory.equals(safeTarget.getParent())) {
        throw new IOException("Target must be directly inside the provided directory");
    }

    FileAttribute<?> privateMode =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );
    Path temp = Files.createTempFile(
        safeDirectory, ".pending-", ".tmp", privateMode
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count <= 0) {
                    throw new IOException("Temp write made no progress");
                }
            }
            channel.force(true);
        }

        // Verify ACL/permissions on temp before the publish step.
        Files.move(
            temp,
            safeTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

This is a POSIX-specific example because it uses `PosixFilePermissions` to set the mode at temp creation time. On Windows, use appropriate NTFS ACLs; the parent directory must be protected so untrusted processes cannot read or replace the temp file before the ACL is verified. Production code must also verify that `target` belongs to the right `directory`. `ATOMIC_MOVE` may not be supported; furthermore, when `target` already exists, replacement behavior during an atomic move is provider-dependent per Java's contract. Test on the target deployment filesystem and do not assume `REPLACE_EXISTING` always has identical semantics across all providers. If power-loss durability is required, force the file and handle directory metadata according to platform capabilities.

## 18. DELETE Permission Differs from WRITE Permission

On the filesystem, deleting a file often depends on permissions of the containing directory and ACLs, not simply write permission on the file itself. On Windows, ACLs can distinguish `DELETE` on a file from `DELETE_CHILD` on a directory. On POSIX, write and execute permissions on the directory govern entry deletion.

At the application layer, `DELETE` should also be a distinct action. A user might be allowed to `UPDATE` content without being allowed to delete the document. A user might delete a document they own, while not being allowed to delete audit or manifest files.

Do not let callers pick a path and invoke `Files.delete` directly. Resolve the resource ID, read metadata, authorize `DELETE`, acquire required locks/transactions, and only then perform soft delete or physical delete.

## 19. Performing Deletion Safely

A workflow for deleting a resource can be:

1. Authenticate the principal.
2. Resolve resource metadata from the ID.
3. Check tenant, owner, and state.
4. Authorize the `DELETE` action.
5. Record an audit event before or within the transaction according to policy.
6. Acquire the appropriate lock.
7. Verify the resource version has not changed.
8. Write a tombstone or commit record if using a journal.
9. Force according to the durability contract.
10. Perform physical deletion only when retention and reference policies permit.
11. Record the audit outcome after the operation.

For files referenced by a manifest, do not delete directly just because a user requested deletion. You may need to create a new generation dropping the reference, commit the new generation, and then clean up old artifacts after the retention period.

## 20. Read Permissions and Preventing Metadata Leakage

Even without returning payloads, the following operations can leak information:

- Listing filenames.
- Returning record counts.
- Returning file sizes.
- Revealing whether a resource exists.
- Returning distinct errors for `DENIED` versus `NOT_FOUND`.
- Exposing checksums or timestamps that can be used to infer changes.
- Returning absolute paths in exceptions.

Policies need to define `LIST`, `STAT`, `EXPORT`, and `READ_METADATA` permissions if metadata is sensitive. Do not log tokens, secrets, file contents, or paths containing personal data beyond what is necessary.

Even with unguessable resource IDs, you must still authorize; random IDs do not replace access control.

## 21. Audit Trail for Access Decisions

Audit logs should record both allow and deny decisions, especially for sensitive actions:

- Timestamp.
- Principal ID or service identity.
- Tenant/scope.
- Resource ID or redacted identifier.
- Action.
- Decision (`ALLOW`/`DENY`).
- Reason code.
- Policy version.
- Request/correlation ID.
- Actual operation outcome.

Do not log payloads, passwords, tokens, or secrets. Protect audit logs from modification or deletion by regular application users. If audit logs reside in the same process, an attacker who compromises the process could tamper with them; sensitive systems may need to ship logs to an independent store.

Distinguish:
- Authorization decision: whether the policy allowed or denied the request.
- Operation result: whether the filesystem operation succeeded or failed.

An `ALLOW` decision does not mean the write succeeded. An I/O error after `ALLOW` must be recorded separately.

## 22. Permission Caching and Revocation

Caching authorization decisions reduces metadata queries, but can allow stale permissions to persist after revocation.

You need to define:
- Maximum TTL.
- Policy version or membership version.
- How to invalidate when owner/group/role changes.
- Whether to re-check before commit for writes/deletes.
- How to handle cache or policy service unavailability.

For non-sensitive `READ` operations, a short TTL may be acceptable depending on requirements. For `DELETE` or `EXPORT`, permissions should be checked closer to the time of operation and tied to resource version/transaction.

Do not cache admin permissions or memberships indefinitely. When permissions cannot be verified for sensitive actions, fail closed.

## 23. Service Accounts and Background Processes

Background jobs do not have an interactive user session, yet they still need a principal. Use dedicated service identities such as `BACKUP_SERVICE`, `COMPACTION_SERVICE`, or `RECOVERY_SERVICE`.

Do not assume every internal job is an admin. For example:

- `BACKUP_SERVICE` has permission to read committed snapshots and write to the backup destination.
- `COMPACTION_SERVICE` reads old segments and writes new segments, and cannot read secrets.
- `RECOVERY_SERVICE` has permission to modify recovery metadata within its granted scope.
- `AUDIT_EXPORT_SERVICE` only reads audit records and cannot delete them.

Record the service principal in audit logs. If a job is triggered on behalf of a user, record both the initiating user and the service identity for traceability.

## 24. Testing Authorization

Tests must cover both allowed and denied permissions.

| Scenario | Expected Outcome |
|---|---|
| Owner reads their own resource | `ALLOW` |
| Cross-tenant user reads resource | `DENY` |
| `VIEWER` updates record | `DENY` |
| `EDITOR` updates record within scope | `ALLOW` |
| `EDITOR` deletes unowned resource | `DENY` per policy |
| `OWNER` deletes their own resource | `ALLOW` if state permits |
| `READ` without `LIST` | Reading known ID allowed, listing denied |
| `READ` without `EXPORT` | Single read allowed, export denied |
| Inactive principal | `DENY` |
| Membership fails to load | `DENY`/`ERROR` fail closed |
| Owner changes between check and commit | Re-check/version conflict |
| Path contains `../` | Rejected before opening |
| Symlink points outside root | Rejected and security event audited |
| Incorrect temp file permissions | Not published |
| Atomic replace alters ACL | Checked after move and rejected if non-compliant |
| User attempts to delete audit log | `DENY` |
| Background service lacks sufficient scope | `DENY` |
| Stale permission cache after revocation | Invalidated or denied per TTL/policy version |

Include unit tests for the policy matrix and integration tests running under real operating system accounts. Testing solely under a single admin user does not prove deployment ACLs are correct.

## 25. Workflow for Handling a Read/Write/Delete Operation

A service method can follow this flow:

~~~text
Request
  |
  v
Authentication context
  |
  v
Resolve resource metadata
  |
  v
Load policy attributes
  |
  v
Authorize principal + action + resource
  |
  +---- DENY ----> Audit + reject
  |
  v
Acquire lock / verify resource version
  |
  v
Perform filesystem operation
  |
  v
Force / commit if required
  |
  v
Audit operation result
  |
  v
Return response
~~~

For `READ` operations, the file can be opened after authorization and its file identity/path verified per policy. For `UPDATE`/`DELETE`, the decision should be tied to a version or lock to prevent the resource from changing between check and commit.

## 26. Principles to Uphold in Source Code

- Principals must come from a trusted authentication context, not arbitrary `userId` parameters in requests.
- Distinguish application authorization from filesystem permissions.
- Explicitly model principal, resource, and action.
- Deny by default and fail closed when policy data is missing.
- Separate `READ`, `LIST`, `EXPORT`, `UPDATE`, `DELETE`, and `RESTORE`.
- Combine RBAC with owner, tenant, group, and resource state.
- Enforce permission checks at the service/repository boundary for all entry points.
- Never accept absolute paths from callers; map resource IDs under a configured root.
- Block path traversal and control symlinks/junctions/reparse points.
- Protect store directories from untrusted processes to reduce TOCTOU.
- Create temp files with proper permissions before writing sensitive data.
- Verify ACLs/permissions after atomic replace because new file metadata may differ from the old file.
- Use dedicated service identities for backup, recovery, and compaction.
- Audit `ALLOW`, `DENY`, and I/O outcomes; do not log secrets or payloads.
- Control TTLs and invalidate authorization caches when permissions are revoked.
- Test the policy matrix and filesystem ACLs on every deployment platform.

Defining read, write, and delete permissions per application user is the responsibility of the application's authorization layer. The filesystem protects directories and files by process identity; application policies constrain each principal by resource and action. By combining deny-by-default, least privilege, checks at every entry point, safe path handling, proper temp file permissions, and an audit trail, a data store can protect both its contents and any operations that modify or delete data.
