# File ownership

File ownership is the set of rules defining who owns a file or resource and who is permitted to read, write, execute, share, transfer, and delete it. In operating systems, ownership is typically represented by user IDs, group IDs, owners, and access control lists (ACLs). In applications, ownership is also a business relationship linking a user, tenant, group, or service to a file record or stored object.

These two ownership layers are related yet distinct. A file may belong to an application process's OS user while business-wise belonging to a specific customer. Conversely, a database record may list `owner_id` as User A while the cloud storage object carries public permissions or sits in a bucket readable by multiple workloads. Controlling one layer properly does not automatically secure the other.

In attack surface management, file ownership must be inventoried from creation, upload, processing, storage, sharing, downloading, and transfer through deletion or retention expiry. Weaknesses commonly emerge when applications trust client-sent `owner_id`, use overly broad filesystem permissions, place files in shared directories, construct paths from inputs, or fail to synchronize ownership between databases and object storage.

This lesson explains how to distinguish OS and application ownership, design least privilege, protect uploads/downloads, manage object storage and shared volumes, handle symlinks and race conditions, control sharing and transfers, govern lifecycles, audit, and test within approved scope.

## Learning objectives

After this lesson, you will be able to:

- Distinguish OS-level file owners from business resource owners.
- Explain UID, GID, mode bits, ACLs, and Windows ownership permissions.
- Design ownership for uploaded files, documents, object storage, and multi-tenant resources.
- Enforce server-side permission checks across all read, write, share, and delete operations.
- Prevent IDOR and errors from trusting client-provided `owner_id` or paths.
- Apply least privilege to processes, service accounts, containers, and shared volumes.
- Recognize risks from symlinks, hard links, path traversal, and TOCTOU.
- Design workflows for ownership transfer, collaboration, retention, and deletion.
- Test ownership boundaries, permission drift, and cross-tenant access.
- Maintain inventories with owners, ACLs, storage locations, and review evidence.

## 1. Two layers of ownership to manage

The term "owner" can refer either to an OS-level identity or the business owner of a resource. When designing systems, explicitly specify which layer is meant.

### 1.1. Filesystem ownership

Operating systems bind files and directories to a user or group. On Unix-like systems, metadata typically includes UID, GID, and mode bits; ACLs can add rights for specific users or groups. On Windows, NTFS security descriptors store owner, group, DACL, and optionally SACL for auditing.

Filesystem ownership determines which processes can access a file based on process identity and rights. For example, a web process running under service account `webapp` may read a permitted upload directory, yet must lack write permissions to config directories or secret stores.

### 1.2. Application/resource ownership

Applications need to know which person or organization owns a business file. This relationship is usually stored in a database or metadata service, such as:

- File created by User A.
- Document belonging to Tenant T.
- Legal group granted read rights without edit rights.
- A service account permitted to process the file in a workflow.
- User B granted download access until a specific timestamp.

Application ownership forms the basis for business authorization decisions. It must be verified server-side on every operation. An `owner_id` inside a request, URL, JSON payload, form, or file metadata is never proof that the sender holds ownership.

### 1.3. Comparison table

| Aspect | Filesystem Ownership | Application Ownership |
|---|---|---|
| Identity | UID/GID, Windows SID, service account | User ID, tenant ID, group, service principal |
| Where managed | Filesystem metadata, ACL, security descriptor | Database, authorization service, policy engine |
| Controls | Which processes read/write/execute the file | Which principals view, edit, share, or delete the resource |
| Scope | Host, volume, directory, object store policy | Tenant, project, workspace, business object |
| Risks | Overly broad permissions, file tampering, process compromise | IDOR, cross-tenant access, owner spoofing |
| Evidence | `stat`, ACL inspection, storage policy | Record ownership, membership, authorization decision |

A secure application must enforce both layers: the process holds sufficient OS permissions to execute its task, and the current user holds business permissions on the requested file.

## 2. Ownership model across the file lifecycle

Ownership is not merely a field assigned at file creation. It evolves across workflows and may involve multiple roles: creator, owner, custodian, editor, reader, approver, and administrator.

Reference flow:

~~~mermaid
flowchart TD
    A[User or service requests file creation] --> B[Authentication and authorization]
    B --> C[Allocate internal file ID]
    C --> D[Create temporary object]
    D --> E[Validate content and metadata]
    E --> F[Store in isolation zone]
    F --> G[Commit metadata and ownership]
    G --> H[Apply storage ACL/policy]
    H --> I[File available per permissions]
    I --> J[Share, transfer, or update]
    J --> K[Revalidate owner and permissions]
    I --> L[Retention or deletion]
    L --> M[Revoke access and cleanup]
~~~

At every step, determine:

- Who initiates the action?
- Who is the business owner?
- Which process or service account creates the physical object?
- Where is the file stored?
- Which default permissions apply?
- If a step fails midway, can metadata and objects diverge?
- Who can transfer ownership or alter ACLs?
- Which events trigger permission revocation?

Never let intermediate states become publicly accessible files. Uploaded files should pass through quarantine or pending states before being exposed to other users.

## 3. UID, GID, and mode bits on Unix-like systems

On Linux and Unix-like systems, each file has an owner user ID and group ID. Mode bits specify read, write, and execute permissions for owner, group, and others.

Example:

~~~text
-rw-r----- 1 appuser document-readers 2048 Nov 28 10:00 report.pdf
~~~

In this example, `appuser` is owner and `document-readers` is group. Owner holds read/write, group holds read, and others hold none. Directories carry distinct meanings: execute typically allows traversing/searching the directory; read allows listing entry names; write combined with execute allows creating, deleting, or renaming entries subject to filesystem conditions.

### 3.1. Three permission groups

| Group | Read Permission | Write Permission | Execute Permission |
|---|---|---|---|
| Owner | Read file content; for directories, list entries | Modify file; for directories, create/delete/rename entries when execute is set | Run file; for directories, traverse/search |
| Group | Same as owner, scoped to group | Same as owner | Same as owner |
| Others | Applies to all remaining principals | Can modify if granted | Can run/traverse if granted |

Directory and file permissions differ. A file marked read-only can still be deleted if a user holds write and execute permissions on the parent directory. Thus, checking file mode bits alone is insufficient; review the full directory chain, ACLs, mount options, and process privileges.

### 3.2. Umask and default permissions

`umask` masks out specific permissions from the requested mode when a process creates files or directories. Applications must not assume new files automatically get safe permissions; verify the `umask` of services, containers, and runtime environments.

For instance, a service creating an uploaded file with requested mode `0666` can produce different final permissions under different `umask` settings. Explicitly set permissions at creation and verify post-save. Never apply broad modes like `0777` to work around access errors.

### 3.3. Directory permissions and the sticky bit

Shared temporary directories such as staging areas may need the sticky bit to restrict users from deleting or renaming another user's files in a shared-write directory. The sticky bit does not replace ACLs, ownership, or tenant isolation. For sensitive data, prefer dedicated directories per workload or principal rather than relying on a shared directory.

### 3.4. ACLs

POSIX ACLs allow granting supplemental rights to specific users/groups beyond owner/group/others. ACLs help when sharing documents across groups without changing group ownership, though they add policy complexity.

Verify:

- Actual ACLs, not mode bits alone.
- Default ACLs on directories affecting newly created files.
- Masks capping effective rights for named users/groups.
- Whether ACLs survive copy, archive, backup, or restore operations.
- Whether deployment tools unintentionally alter owners or ACLs.

## 4. Ownership and ACLs on Windows

On Windows, NTFS uses security descriptors describing owner, group, Discretionary Access Control List (DACL), and optional System Access Control List (SACL).

- Owner is the SID recorded in the security descriptor.
- DACL dictates which principals are allowed or denied rights.
- SACL specifies which access events generate audits.
- Inheritance propagates permissions from parent directories down to child files.
- ACEs define principal, access rights, and inheritance flags.

Do not infer effective rights solely from the Properties UI. Verify effective access across user/group tokens, inheritance, explicit denies, and rights gained through group memberships.

### 4.1. Items to review

- Do upload directories inherit overly broad parent permissions?
- Do users hold Modify/Delete rights on another tenant's directories?
- Do service accounts hold Full Control over an entire drive or share?
- Do new files retain desired ACLs after copies or moves?
- Can an owner alter the DACL to grant themselves extra rights?
- Does auditing log read, delete, or ACL-change events on critical documents?

Being an owner on Windows does not automatically grant full access to contents under every policy; DACLs and special privileges still require assessment. Never run ordinary application processes under Administrator accounts.

## 5. Application ownership and authorization

Applications typically maintain file records holding internal ID, owner ID, tenant ID, storage key, classification, and state. When a user requests a file, the server must load the record from a trusted data source and verify permissions.

### 5.1. Do not trust client-sent owner_id

A request may send:

~~~json
{
  "file_id": "file-2048",
  "owner_id": "user-1001",
  "action": "download"
}
~~~

The server must not accept `owner_id` merely because the request includes that field. Instead:

1. Authenticate the principal from session or access token.
2. Load the file record by `file_id`.
3. Read owner and tenant from the server-side record.
4. Check membership, ACL, and file state.
5. Verify download permissions on that specific file.
6. Construct the response or appropriately scoped signed URL.
7. Record an audit event.

If a client sends `owner_id` to filter or select resources, the server must compare it against the record and reject mismatches. Better yet, do not accept `owner_id` as an authoritative input parameter.

### 5.2. IDOR and insecure direct object reference

IDOR occurs when a user changes an ID in a URL or request to access someone else's object because the server omits permission checks. Unguessable IDs or UUIDs are not authorization. Attackers can obtain IDs from share links, logs, browser history, API responses, or other leaks.

Every operation must check object-level permissions:

- Read/download.
- Preview.
- Update/replace.
- Rename/move.
- Share/unshare.
- Change owner.
- Delete/restore.
- Export or duplicate.
- View metadata, versions, and audit history.

Enforce permission checks at both the API layer and the resource-handling service; never rely on hiding UI buttons.

### 5.3. Owners and collaborators

A file can have a primary owner plus multiple collaborators. Clearly distinguish roles:

| Role | Reference Permissions |
|---|---|
| Owner | Manage file, share, transfer, and delete per policy |
| Editor | Modify permitted content or metadata |
| Commenter | Add comments without editing content |
| Viewer | View or download per policy |
| Custodian | Manage retention, archiving, or legal hold |
| Administrator | System administration per duties and audit |

Do not assume collaborators can transfer ownership or re-share privileges onward. Delegation permissions must be modeled explicitly.

## 6. Tenant ownership and data boundaries

In multi-tenant systems, owners may be users or tenants. Define this relationship clearly so Tenant A's files can never be accessed by users in Tenant B.

Principles:

- Bind file records to the tenant derived from server-side identity and context.
- Verify the user remains an active tenant member at access time.
- Check permissions on both the file and parent objects such as project/workspace.
- Never treat client-supplied tenant IDs as authoritative.
- Partition object keys or storage namespaces by tenant where appropriate.
- Ensure caches, search indexes, and export jobs never bypass tenant filters.
- Verify background workers use service identities scoped to the proper tenant.
- Audit all cross-tenant file transfers.

If a file is shared across tenants, require an explicit share relationship with expiration, grantor, granted permissions, and revocation mechanism. Never change the owning tenant merely to grant temporary access.

## 7. File upload and ownership at creation

Upload is where ownership is initialized. The application must establish the uploader, business owner, tenant, file type, storage location, and moderation state.

### 7.1. Never let clients assign owners

Clients may submit filenames, folder IDs, tenant IDs, or owner IDs. The server must:

- Identify the principal from the authenticated session.
- Verify permission to create files in the target workspace/folder.
- Determine tenant from server-side context.
- Assign creator and owner per business rules.
- Generate separate internal file IDs and storage keys.
- Persist metadata in the database via consistent transactions or workflows.
- Never use original filenames directly as storage paths.

If business logic permits uploading on behalf of someone else, require an explicit delegation permission and audit who acted on behalf of whom.

### 7.2. Staging and quarantine

New files should reside in an isolated zone with restricted access. Only after checking size, format, malware, content, and policy should files move to the ready zone.

Reference flow:

1. Authenticate uploader and check file creation rights.
2. Issue upload ID and random storage key.
3. Write bytes into dedicated staging.
4. Check file signature, MIME, size, archives, and malware per policy.
5. Normalize metadata and compute content hashes if needed.
6. Commit the file record with owner, tenant, and classification.
7. Move the object to primary storage with appropriate ACLs.
8. Mark status `available` only after all steps finish.

If processing fails, keep the file quarantined or clean it up per policy. Never allow objects lacking ownership records to become public resources.

### 7.3. Filenames and storage keys

Original filenames are display metadata, not storage keys or filesystem paths. Filenames can hold separators, control characters, confusing Unicode, duplicate names, or strings breaking downstream systems.

Use internal IDs or random keys for physical storage. Store the original filename separately, normalize it for display, and encode appropriately for HTML, download headers, or logs.

## 8. Filesystem permissions for applications

Processes need read/write access solely to the storage zones supporting their functions. A common mistake is running apps as `root` or granting broad permissions across the entire project directory, host, or volume.

### 8.1. Least privilege for processes

- Run under dedicated service accounts.
- Never run as `root` unless strictly needed.
- Grant write access solely to required upload/staging/work directories.
- Grant read access solely to configs and data needed by the workload.
- Deny write access to executables, libraries, secrets, or deployment artifacts.
- Separate permissions of file-processing jobs from web request handlers where feasible.
- Never give one service account write/delete rights over all tenant data if a task needs one namespace.
- Verify effective permissions after deployments and restores.

### 8.2. Separating storage zones

Separate:

- Public assets: vetted public content, read-only from runtime.
- Private documents: files requiring per-request authorization.
- Upload staging: uninspected files, accessible only by processing workers.
- Processing workspaces: temporary directories with quotas and cleanup.
- Archive/retention: frozen data with restricted write access.
- Secrets/configuration: dedicated zones isolated from uploads.

Never place uploaded files inside web roots where they could be executed or fetched directly bypassing authorization. When public delivery is needed, use dedicated storage/CDN paths with explicit policies and zero private documents.

### 8.3. Mount options and containers

For Linux volumes, consider mount options such as `nodev`, `nosuid`, and `noexec` on upload or staging areas when compatible with functionality. These options block certain file abuses yet do not replace content validation or access controls.

Containers should run non-root, use read-only root filesystems where possible, mount only required volumes, and map UIDs/GIDs explicitly. User namespaces or rootless containers can alter how container UIDs map to the host; verify permissions on both containers and host volumes.

## 9. Object storage ownership

Object storage generally organizes data by account/project, bucket/container, and object key. Each provider defines its own ACL, IAM policy, bucket policy, and ownership control semantics. Never assume object owners or ACLs behave identically across providers.

### 9.1. Permission layers

- Cloud account/project owner.
- Bucket/container policy.
- Object-level ACLs if supported by the platform.
- Workload IAM role.
- Access point or endpoint policy.
- KMS key policy if objects use customer-managed encryption keys.
- Signed URLs or delegated access tokens.

Application ownership must still reside in authoritative metadata or databases. Object keys should never dictate permissions. An object inside a private bucket can still be read if an IAM role is overly broad; a file record with a valid owner is still exposed if the object is public.

### 9.2. Safe design

- Block public access by default at account/bucket level where supported.
- Prefer explicit IAM and bucket policies.
- Separate buckets or prefixes by environment and data classification.
- Scope workload permissions to specific prefixes or resources.
- Never grant bucket-wide `list` rights if consumers only need to `get` specific objects.
- Protect KMS keys and separate encrypt/decrypt permissions when appropriate.
- Enable data access auditing for sensitive resources.
- Audit legacy ACLs and unintended public grants.
- Issue short-lived signed URLs scoped to specific methods and objects.

### 9.3. Signed URLs

A signed URL is a temporary capability permitting an action on an object. Anyone possessing the URL can exercise it within its signed lifetime and rights. Therefore:

- Limit validity duration.
- Restrict method, bucket, object, and content constraints.
- Never log full URLs in logs, analytics, or tickets.
- Avoid placing URLs on pages with third-party resources that might receive referrers unchecked.
- Support revocation via policy/key changes or object deletion depending on platform.
- Never treat signed URLs as long-term proof of ownership.
- Before issuing a URL, the server must verify the principal's permissions on the file record.

## 10. Symlinks, hard links, and path traversal

Filesystems offer multiple ways to reference the same data. If an application checks a path string and opens the file afterward, another process may swap a link in between.

### 10.1. Symbolic links

Symlinks point to another path. If an application assumes a path lies inside the upload directory without verifying link resolution, attackers may redirect reads/writes to files outside the permitted zone.

Measures:

- Use fixed root directories and safe filesystem APIs.
- Restrict symlink creation inside processing zones.
- Verify resolved paths remain inside permitted roots.
- For sensitive operations, use file descriptors and anti-symlink-follow open flags where supported.
- Do not rely solely on string prefix comparisons, as canonicalization and separators can vary.
- Ensure parent directories cannot be modified by untrusted users.

### 10.2. Hard links

Hard links add another name pointing to the same inode on supporting filesystems. If a sensitive file can be hard-linked into an area the application processes or deletes, unintended effects can follow. Control link creation permissions, mount boundaries, and file-handling workflows; never assume each pathname represents an independent copy.

### 10.3. Path traversal

Path traversal occurs when inputs force paths outside the intended root—via `../`, alternative separators, or differing encodings. Use internal object IDs rather than accepting arbitrary paths. If business needs require relative paths, normalize under a single consistent rule, resolve on the filesystem, and confirm the result stays inside the permitted root.

### 10.4. TOCTOU

Time-of-check to time-of-use occurs when files or permissions change between validation and use. For instance, an application confirms a path is safe, and another process swaps a symlink prior to `open`.

Mitigate via atomic filesystem operations, open file descriptors, trusted directory handles, exclusive creation, and restricted directory permissions. Avoid `exists()`-then-`open()` patterns where untrusted processes can modify the environment.

## 11. Sharing rights and ownership transfers

Sharing a file alters the authorization graph. Transferring ownership alters accountability and often affects retention, auditing, billing, legal hold, or data governance.

### 11.1. Sharing

A share record should define:

- File ID.
- Target principal or group.
- Granted permissions.
- Grantor.
- Start and expiration timestamps.
- Whether re-sharing is allowed.
- Revocation status.
- Tenant/workspace scope.
- Step-up or approval conditions for sensitive files.

Never rely solely on unguessable links to protect files. If links act as capabilities, cap permissions, lifetime, revocation, and auditing.

### 11.2. Ownership transfer

An ownership transfer workflow may include:

1. Authenticate requester.
2. Verify requester holds transfer permissions.
3. Verify new owner is a valid principal eligible to receive the file.
4. Check tenant boundaries, retention, legal hold, and file state.
5. Require extra confirmation or approval for sensitive data.
6. Update owner and ACLs in a consistent workflow.
7. Revoke stale rights no longer valid.
8. Audit before/after owners, actor, and reason.
9. Notify relevant parties per policy.

If the database updates yet storage ACLs remain stale, the file enters an inconsistent permission state. Use transactions, pending-state workflows, or reconciliation to avoid incorrect access windows.

### 11.3. Prevent owners from infinitely escalating rights

Owners may share or invite collaborators, yet policy must dictate whether they can grant privileges exceeding their own. Delegation must never exceed base permissions or bypass tenant policies and data classification.

## 12. Versioning, backups, and copies

A file can exist across versions, previews, thumbnails, exports, backups, or copies sent to external systems. Ownership and ACLs must apply consistently across all copies.

Determine:

- Do versions inherit owner and ACLs or follow separate policies?
- Who is allowed to restore older versions?
- Do thumbnails/previews contain sensitive data?
- Who owns new files created by export jobs?
- Do backups retain owner metadata, ACLs, and retention?
- Could restores revive previously revoked permissions?
- Do copies into other buckets or tenants require approval?
- When a file is deleted, how are derivatives and indexes handled?

Backups typically require tightly restricted access and separate auditing. Never allow user applications direct access to backup stores. On restore, reconcile ownership and ACLs against current policy; never blindly assume historical permissions remain valid.

## 13. File metadata and embedded data

File metadata can reveal creators, organizations, paths, devices, software, timestamps, or personal data. Client-supplied metadata must never serve as an authoritative ownership source.

Examples:

- EXIF in images.
- Author/Company in office documents.
- Owner/Creator fields in PDFs.
- Extended attributes on filesystems.
- Object metadata and custom tags in cloud storage.
- Filenames, paths, and archive entry names.

Applications must separate client-supplied metadata from server-established metadata. Store uploader, owner, tenant, storage key, hash, and classification in an authoritative database. When metadata is retained for business use, validate and encode it upon display or querying.

Before sharing files externally, consider stripping unneeded metadata such as author names, local paths, or GPS coordinates per data policy.

## 14. File deletion and delete permissions

Deleting a file is a sensitive action. Distinguish UI removal, soft delete, primary object deletion, version deletion, and physical purge per storage lifecycle.

Principles:

- Only principals holding delete rights may execute it.
- Verify ownership/ACLs on the file and parent container.
- Check retention, legal hold, and archival obligations.
- Revoke share links and signed URLs where possible.
- Delete or mark derivatives, thumbnails, caches, and search indexes per policy.
- Record audit events and deletion reasons.
- Make retries idempotent so unrelated objects are never mistakenly deleted.
- Provide restore workflows if using soft deletes/versioning.
- Define physical purge timelines and backup responsibilities.

Never delete objects based on client-sent filenames or paths. Use internal file IDs, load authoritative server records, verify permissions, and fetch storage keys from trusted metadata.

## 15. Temporary file handling and workers

Temporary files frequently appear during uploads, antivirus scanning, OCR, thumbnailing, exports, and format conversions. They are easily overlooked or created with broad permissions because creation is automated.

Ensure:

- Create dedicated temporary directories per job or worker.
- Use random names and exclusive creation.
- Apply least-privilege permissions immediately upon creation.
- Avoid sharing predictable file paths across jobs.
- Prevent Tenant A's data from entering Tenant B's workspace.
- Clean up files on job completion or failure.
- Enforce quotas, lifetimes, and size limits.
- Never execute uploaded or converted files.
- Treat converter outputs as untrusted data.
- Log job IDs and file references rather than sensitive paths or contents.

Workers should use dedicated service identities and access only assigned files. If a worker can read an entire bucket or volume, a bug in one job can expose multiple tenants' data.

## 16. Ownership drift and metadata synchronization

Ownership drift occurs when application metadata, filesystem owners, storage ACLs, and cloud policies diverge. Causes include deployments, copies, restores, migrations, transfers, or group membership changes.

Examples:

- Database lists owner as User A, yet object ACL permits public read.
- Files migrated to a new volume with altered UID/GID mappings.
- User removed from a tenant while share ACLs remain intact.
- Ownership transfer updates the database without updating storage policies.
- Backup restore reintroduces legacy ACLs.
- Object copied to another bucket carrying inappropriate metadata or ACLs.

Maintain periodic reconciliation workflows:

1. Fetch file records and owner/tenant from authoritative metadata.
2. Read actual storage locations, owners, ACLs, or bucket policies.
3. Compare against desired policy.
4. Flag public exposure, excess rights, orphaned objects, and owner mismatches.
5. Verify legitimate changes via audit/change records.
6. Remediate drift via approved workflows and log outcomes.
7. Re-verify after migrations, restores, and transfers.

Do not blindly auto-revert every discrepancy without understanding impact. An ACL might be temporarily granted for a valid workflow; verify policy, job state, and owner before revoking.

## 17. Logging and auditing ownership

Audits must show who did what to a file, when, under what permissions, and the outcome. Never log file contents or secrets merely to increase investigative detail.

Events to log:

- File created/uploaded.
- Owner or tenant assigned.
- File viewed/downloaded.
- File updated/replaced/renamed/moved.
- Share created/modified/revoked.
- Ownership transferred.
- ACL or storage policy changed.
- File deleted/restored/purged.
- Access denied.
- Signed URL issued or revoked where observable.
- Ownership reconciliation mismatches.

Reference audit fields:

| Field | Purpose |
|---|---|
| Event ID | Event identifier |
| Actor principal | Performing user or service |
| Effective identity | Delegated identity if acting on behalf of another |
| File ID | Internal resource identifier |
| Tenant/workspace | Business scope |
| Action | Operation performed |
| Authorization result | Allow/deny and policy reference |
| Previous/new owner | Controlled transfer details |
| Storage reference | Safe bucket/object or volume reference |
| Timestamp | Time of event |
| Correlation/job ID | Links related processing steps |
| Reason/change ticket | Justification or approval |

Never log full signed URLs, session tokens, cloud credentials, document contents, or excess personal data. Protect audit logs from alteration/deletion by the same principals managing files.

## 18. Testing file ownership within approved scope

Test using test accounts, tenants, files, and storage namespaces. Never alter permissions or delete real files outside approved scope.

### 18.1. Application authorization

- User A creates and successfully downloads a file.
- User B swaps file IDs in requests and is denied unless explicitly shared.
- User B modifies `owner_id` or `tenant_id` in payloads and gains zero extra rights.
- Users removed from a tenant lose access to private files per policy.
- Viewers cannot edit, share, or transfer ownership.
- Collaborators cannot grant rights exceeding delegated permissions.
- Preview, thumbnail, export, and version history APIs all check permissions.

### 18.2. Filesystem permissions

- Confirm service accounts write only to required staging/work zones.
- Confirm uploaded files lack unnecessary execute bits.
- Inspect parent directories, ACLs, and `umask`.
- Confirm processes do not run as `root`/Administrator unnecessarily.
- Verify container volume UID/GID mappings and mount options.
- Confirm workers cannot read out-of-scope namespaces.

### 18.3. Paths, symlinks, and race conditions

- Test relative paths and varying separators in test payloads.
- Confirm resolved paths stay within permitted roots.
- Verify symlinks do not reach files outside scope.
- Verify file open operations avoid exploitable TOCTOU gaps.
- Verify archive extraction creates no files outside destination directories.
- Verify temporary files are isolated and cannot overwrite other jobs' files.

### 18.4. Object storage and signed URLs

- Confirm buckets/objects are not public against policy.
- Confirm workloads access only required prefixes.
- Expired signed URLs or wrong methods/objects must be rejected.
- Unauthorized users cannot request signed URLs from the server.
- Confirm object ACLs do not conflict with file records.
- Confirm logs contain no signed URLs or credentials.

### 18.5. Transfers, deletion, and lifecycle

- Transfer ownership using an authorized principal and inspect updated ACLs.
- Verify former owner loses access when policy dictates.
- Verify transfers fail when tenant boundaries or legal holds forbid them.
- Delete a file and verify shares, previews, caches, and indexes are handled.
- Restore a file and verify permissions reconcile to current policy.
- Verify orphaned objects and metadata mismatches are detected.

### 18.6. Stop conditions

Halt testing immediately upon encountering real files of another tenant, out-of-scope ACL edits, production signed URLs, unauthorized data, or unexpected file deletion/loss. Record test file ID, principal, timestamp, storage namespace, and outcome; never include file contents or credentials in reports. Notify the point of contact per Rules of Engagement.

## 19. Example: multi-tenant document portal

A document portal serves multiple enterprises. Employees upload contracts into their tenant workspace; the Legal team holds read rights, selected users hold edit rights, and tenant admins can transfer ownership when staff depart.

Reference design:

| Component | Ownership/Authority | Controls |
|---|---|---|
| File record | Tenant and owner user in database | Server-assigned from verified identity/context |
| Physical object | Workload identity or service account | Never use client owner ID to construct ACLs |
| Bucket/prefix | Cloud account and storage policy | Private by default, workload least privilege |
| Upload staging | Upload service identity | Isolated prefix, quarantine, and scan |
| Workspace ACL | Owner, editor, viewer, custodian | Per-file and per-tenant policies |
| Signed URL | Temporary capability | Issued post-authorization, short TTL, single object |
| Versions | Same file ID or version records | Inherit/evaluate ACL per policy |
| Audit | Security logging service | Append-only or tamper-protected |
| Backup | Backup service identity | Dedicated rights, retention, and restore review |

When an employee leaves the tenant:

1. Identity provider disables the account or revokes membership.
2. Authorization service updates effective permissions.
3. Offboarding workflow identifies employee-owned files and classifies per policy.
4. Files needing continued use transfer to an authorized custodian or manager.
5. Old shares and signed URLs are revoked or expire per policy.
6. Database ownership and storage policies update consistently.
7. Audit logs record actor, former owner, new owner, reason, and approval reference.
8. Reconciliation confirms no legacy access or unintended public objects remain.

Never transfer ownership automatically to an arbitrary person simply because they are a manager. Require explicit rules identifying recipients, approvals, and handling exceptions like legal holds.

## 20. File ownership control profile template

The YAML below illustrates a file record and related policy. Field names should be adapted to actual schemas.

~~~yaml
file_resource:
  id: contract-document-v1
  application:
    owner: document_platform_team
    environment: production
  business_ownership:
    owner_type: user
    owner_id_source: server_identity_context
    tenant_id_source: verified_membership
    client_supplied_owner_authoritative: false
    collaborators:
      - role: editor
      - role: viewer
    transfer:
      allowed: true
      approval_required: policy_defined
      audit_required: true
  storage:
    type: object_storage
    bucket: private-documents
    key_source: server_generated_id
    public_access: forbidden
    encryption: required
    workload_identity: document-service
  filesystem:
    staging_root: isolated-upload-area
    process_user: document-worker
    run_as_root: false
    upload_execute_permission: false
    path_from_client: forbidden
    symlink_following: restricted
  authorization:
    check_on_every_operation: true
    tenant_boundary: enforced
    actions:
      - read
      - download
      - update
      - share
      - transfer
      - delete
  lifecycle:
    quarantine_before_available: true
    retention: policy_defined
    revoke_share_on_transfer: policy_defined
    reconcile_storage_acl: required
  audit:
    log_actor: true
    log_file_id: true
    log_owner_changes: true
    log_signed_url: false
    log_file_content: false
  review:
    last_verified: "2026-11-28"
    test_suite: file-ownership-security
~~~

`policy_defined` values must be specified according to document classification, retention rules, legal hold, and collaboration models. This example does not replace inspecting actual ACLs, IAM policies, and storage provider semantics.

## 21. Monitoring metrics

Track the following metrics to detect ownership drift and anomalous access:

| Metric | What to Observe |
|---|---|
| File ownership coverage | Percentage of file records with valid owner and tenant |
| Owner/storage mismatch | File records mismatching storage ACLs or owner metadata |
| Cross-tenant access denials | Requests rejected due to tenant boundary enforcement |
| Public object findings | Public objects or bucket policies outside baseline |
| Excessive filesystem permissions | Files/directories holding rights broader than policy |
| Orphan object count | Objects lacking valid file records or owners |
| Ownership transfer events | Transfer counts and percentage carrying approval/auditing |
| Share link exposure | Signed URLs or share capabilities spotted in logs |
| Stale collaborator access | Shares remaining valid after membership revocation |
| Upload quarantine failures | Files published before scan/validation completion |
| Delete/restore reconciliation | Discrepancies following deletions, restores, or backup recovery |
| Service account privilege drift | Filesystem/IAM privileges expanding beyond needs |

Build baselines per tenant, application, file type, and workload. Migrations can cause temporary mismatches; verify change records and reconciliation status before escalating to incident severity.

## 22. Common mistakes

**Equating filesystem owner with business owner.** A process owning the physical file does not mean a user owns the document. Manage both layers separately and enforce both.

**Trusting client-sent `owner_id`.** Users can spoof owners or tenants. Derive ownership from server-side databases and identity contexts.

**Assuming UUIDs prevent IDOR.** Unguessable IDs do not replace authorization. Verify permissions on every object and action.

**Checking only file permissions while ignoring parent directories.** Users with directory write rights can delete or swap entries despite restrictive file modes. Audit the full directory chain and ACLs.

**Running apps as `root` or Administrator.** An application flaw can compromise the entire host. Use service accounts and least privilege.

**Storing uploaded files in web roots.** Files may be fetched directly or executed outside policy. Use private storage and authorized download handlers.

**Using filenames as storage paths.** Filenames can hold separators, collisions, or special characters. Use server-generated internal IDs/storage keys.

**Validating paths with string prefixes.** Symlinks, separators, and canonicalization can bypass prefix checks. Resolve paths and use safe filesystem APIs.

**Neglecting symlinks or TOCTOU.** Paths can swap after validation. Restrict directory permissions and use atomic/file-descriptor operations.

**Issuing overly long-lived signed URLs.** URLs are shareable capabilities. Cap lifetime, method, and object, and never log URLs.

**Updating owners only in the database.** Storage ACLs may retain legacy grants. Use consistent workflows and reconciliation.

**Forgetting copies, previews, and backups.** Files persist in caches or older versions. Govern all derivatives and lifecycles.

**Failing to revoke collaborators upon tenant departure.** Memberships change while share records linger. Reconcile permissions with identity lifecycles.

**Redriving files or jobs without re-checking owners.** Historical data might run under new tenants or principals. Re-verify provenance and authorization.

## 23. File ownership review workflow

A review can proceed in the following order:

1. List file services, upload endpoints, download/preview APIs, volumes, buckets, shares, and backups.
2. Identify business owner, tenant, creator, custodian, process identity, and storage owner per file type.
3. Diagram creation, staging, validation, storage, sharing, processing, transfer, backup, and deletion flows.
4. Verify database ownership is authoritative and clients cannot overwrite owner/tenant.
5. Audit authorization across all object operations, including previews, versions, exports, and signed URLs.
6. Inspect UID/GID, NTFS ACLs, `umask`, directory permissions, container mappings, and service accounts.
7. Audit object storage IAM, bucket policies, public access, KMS keys, and prefix scopes.
8. Inspect filenames, storage keys, path traversal, symlinks, hard links, archive extraction, and TOCTOU.
9. Verify ownership transfer, share revocation, retention, legal hold, deletion, and restore workflows.
10. Compare application metadata against storage ACLs to detect ownership drift and orphaned objects.
11. Test using fixture files, test principals, and test tenants within approved scope.
12. Record findings, evidence, owner, priority, and remediation deadlines; update the attack surface inventory.

Every file/resource surface requires an internal ID, owner, tenant, storage location, filesystem/service identity, ACL, classification, lifecycle, share policy, retention, and test evidence. When these fields are maintained and reconciled periodically, organizations retain control over who truly owns files, who can access them, and every place copies reside.

## Conclusion

File ownership has two layers requiring simultaneous control: ownership and ACLs at the OS or object storage layer, paired with owner/tenant relationships and authorization inside the application. A file is secure only when processes hold least privilege, resources bind to authoritative owners, every operation verifies object-level permissions, and storage policies grant no unintended access. Manage upload staging, safe paths and links, short-lived signed URLs, audited transfers, lifecycle-governed copies and backups, and detect ownership drift between databases and storage. When inventories cover the full file lifecycle, organizations reduce IDOR, cross-tenant access, data leakage, and unauthorized resource modification.
