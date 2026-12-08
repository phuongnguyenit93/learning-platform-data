# Object Read Permissions After Upload

A successful upload only proves that the server received or stored a file. It does not automatically grant read permission to everyone who knows the file ID, path, or object key. In secure APIs, permissions for uploading, viewing metadata, previewing, downloading, sharing, and deleting must each be defined explicitly by principal, tenant, object, file state, and business purpose.

A common flaw is authenticating the upload endpoint while downstream read paths accept a file ID and return bytes straight from object storage. Users can swap IDs to read another user's files (IDOR/BOLA), access another tenant's files, bypass checks through thumbnail/export endpoints, or share overly broad signed URLs. Object-level authorization must be enforced across the entire file lifecycle and every access path, even when content is served through a CDN, object storage, or background workers.

## 1. Identifying Assets and Read Permission Boundaries

A file typically involves several related components:

- **File record:** database metadata such as file ID, uploader, tenant, state, data classification, and creation timestamp.
- **Object bytes:** actual contents in the filesystem, object storage, or storage service.
- **Derived objects:** thumbnails, previews, PDF conversions, OCR text, transcripts, checksums, or extracted metadata.
- **Access capabilities:** signed URLs, download tokens, or temporary sharing grants.
- **Processing artifacts:** temporary files, quarantined copies, scan copies, exports, and data produced by background jobs.

Read permissions must cover every component capable of disclosing original content or sensitive information. If the download endpoint verifies ownership yet the thumbnail URL is public, users can still read partial content. If the original file is protected yet OCR text in a search index lacks matching ACLs, data is still exposed.

### 1.1. Questions That Must Be Answered

For every file, the system must know:

1. Who uploaded the file?
2. Which tenant, workspace, project, case, or business object does the file belong to?
3. Who is allowed to view metadata and who is allowed to read contents?
4. Are there groups, roles, or users granted shared read access?
5. Has the file passed security checks and entered a readable state?
6. Has the file been deleted, revoked, quarantined, or expired?
7. Which signed URLs or caches have been created?
8. Do previews, thumbnails, OCR, and exports inherit the same policy?
9. When owners, memberships, or ACLs change, how is read access updated?
10. Who read, shared, or downloaded the file, and where is that event audited?

These questions cannot be answered merely by checking whether a file ID exists in storage.

## 2. Separating Upload Permissions from Read Permissions

Uploading and reading are distinct actions. An employee may be allowed to submit supporting documents into a case while only the case handler may view them. A user may upload their own avatar without being allowed to read another user's private files.

A policy can be modeled by principal, action, and resource:

| Component | Examples |
|---|---|
| Principal | User, service account, support operator |
| Action | `upload`, `read_metadata`, `preview`, `download`, `share`, `delete` |
| Resource | File record and object bytes |
| Context | Tenant, workspace, project, owner, file state, classification |
| Decision | `allow` or `deny` accompanied by policy/version |

Never infer read permission merely because:

- The user is authenticated.
- The user is the uploader.
- The user knows the file ID.
- The user belongs to the same organization but not the same tenant/project.
- The file resides in a bucket or prefix the client can guess.
- The frontend displays a download button.

These facts may serve as policy inputs, but they do not independently grant read access.

### 2.1. The Uploader Is Not Always a Reader

A naive "uploader can read the file" rule may fit personal apps, but fails in many business workflows:

- Staff upload invoices into customer records; the accounting team reads them per assignment.
- Users upload documents to support tickets; agents read them per ticket permissions.
- A service account generates an export file; only the requester and authorized operators may read the result.
- A person leaves a workspace; the file remains owned by the workspace and remaining authorized members can continue reading it.
- A file was uploaded by mistake; the uploader might be allowed to request deletion without gaining permission to share it with others.

Permission design must rely on the business owner of the resource and access relationships, not solely on whoever created the record.

### 2.2. Metadata Permissions vs. Content Permissions

Metadata itself can be sensitive: filename, customer name, size, document type, creation time, uploader, processing status, or case association.

Permissions can be separated into:

- **file:read-metadata:** view permitted name, type, size, and status.
- **file:preview:** view previews or renditions.
- **file:download:** retrieve original bytes.
- **file:share:** create or modify sharing grants.
- **file:delete:** delete or request deletion.

A user might be permitted to see that a file exists without downloading its bytes, or view a redacted preview without downloading the original. Never return full metadata simply because the user is denied byte access.

## 3. Building Policies Around Tenant, Owner, and ACLs

A realistic read authorization model combines multiple relationships:

1. **Tenant boundary:** which tenant owns the file; does the principal hold an active membership?
2. **Parent resource:** which project, case, order, message, or record is the file attached to?
3. **Owner/uploader:** does the principal hold an owner or uploader relationship recognized by policy?
4. **Role/assignment:** does the principal hold an appropriate role or assignment on the parent resource?
5. **Explicit ACL/share grant:** has the file been shared with a specific user or group?
6. **Classification:** is the file marked confidential, restricted, or under legal hold?
7. **Lifecycle state:** is the file `AVAILABLE` and neither revoked nor deleted?
8. **Purpose/context:** is the action valid for the current purpose, session, or workflow?

Example policies:

- A user may read a file only within the same tenant, with read permission on the parent project, while the file is `AVAILABLE`.
- Direct share recipients may read only if the grant is active, matches the action, and does not cross tenant boundaries.
- Support operators may read only with appropriate support authorization, an access reason, and mandatory auditing.
- Service accounts may read only files scoped to an authorized job and specific resource.

Never accumulate permissions haphazardly. If an ACL grants read access but tenant membership has been revoked, the policy must explicitly state whether the tenant boundary takes precedence to deny access. For tenant-isolated data, treat tenant isolation as a mandatory prerequisite before any other grant.

### 3.1. Deny-by-Default Rule

When owner, tenant, parent resource, state, or policy is missing or indeterminate, deny read access by default. Never use fallback logic like "if no ACL is found, allow the uploader or any logged-in user."

Decision functions must take verified authenticated principals, actions, file records, and trusted context. Never read roles or tenants directly from request bodies to make authorization decisions.

### 3.2. Avoid Overly Broad Inherited Permissions

If files attach to a project, permissions may inherit from the project. However, clarify:

- Can project members read every file, or only files in permitted folders/labels?
- Can guests with project read access view restricted files?
- When a file moves to another project, does it retain old ACLs?
- When a user is removed from a project, when is access to files and derived objects revoked?
- Does a directly shared file remain accessible after project membership is lost?

Inheritance rules must be documented and tested. Never let one endpoint enforce project permissions while another checks only the uploader.

## 4. Protecting Every File Read Path

Download endpoints are not the only paths needing authorization. Inventory every route capable of returning bytes or metadata:

| Access Path | Permissions to Check |
|---|---|
| `GET` file metadata | `read_metadata`, tenant, and state |
| `GET` file content/download | `download`, tenant, parent/ACL, and `AVAILABLE` |
| `GET` thumbnail/preview | `preview`, rendition state, and `AVAILABLE` |
| PDF render/page images | `preview` or dedicated permission |
| OCR/transcript/text extraction | `read_content` or equivalent data permission |
| Export archive/ZIP | Read permission on each file and export permission |
| Search results/snippets | Read permission on extracted metadata/content |
| Share link creation | `share` |
| Signed URL issuance | `download`/`preview` at issuance time |
| Re-download via CDN | Cache policy must preserve authorization |
| Background jobs reading files | Workload identity and per-resource authorization |
| Admin/support access | Privileged permission, purpose, and audit |

A common mistake is checking permissions in the download controller while storing thumbnails at public URLs or exposing another route that skips the shared authorization service. Centralize policy inside a shared service or authorization layer invoked by every read path.

### 4.1. Never Trust Client-Supplied File IDs or Object Keys

File IDs are resource selectors, not credentials. Random UUIDs reduce guessability but do not replace authorization.

Object keys acting as storage paths must never be chosen or dictated by clients. Store internal storage keys in the database; expose only opaque file IDs to clients. When handling requests, the server looks up the file record by ID, verifies permissions, and only then retrieves the storage key from the verified record.

Never allow clients to supply bucket names, storage paths, or filesystem paths directly. Avoid building paths from user input; doing so can introduce path traversal, reading wrong files, or accessing out-of-scope prefixes.

## 5. File Lifecycle and Readable States

Newly uploaded files are not necessarily safe to read immediately. A common flow:

~~~mermaid
flowchart TD
    A[Upload initiated] --> B[Temporary or quarantine storage]
    B --> C[Validate size and format]
    C --> D[Malware scan and content inspection]
    D -->|Pass| E[AVAILABLE]
    D -->|Fail| F[REJECTED]
    E --> G[Read, preview or download with authorization]
    G --> H[Revoked, expired or delete requested]
    H --> I[UNAVAILABLE / DELETED]
~~~

Possible states:

| State | Meaning | User Content Read Allowed? |
|---|---|---|
| `PENDING_UPLOAD` | Waiting for client upload | No |
| `QUARANTINED` | Bytes received, isolated | Authorized scanners/processors only |
| `SCANNING` | Undergoing malware/format inspection | Authorized workers only |
| `AVAILABLE` | Passed checks and ready | Yes, after object authorization |
| `REJECTED` | Failed policy | No |
| `REVOKED` | Access or file has been revoked | No |
| `DELETE_PENDING` | Deletion in progress | Usually reject new reads |
| `DELETED` | Deleted or no longer available | No |

Never rely on client-sent extensions or `Content-Type` headers to mark a file safe. Scanners must inspect actual bytes, verify formats, and enforce parser limits. With asynchronous processing, transition to `AVAILABLE` only after all mandatory steps succeed.

### 5.1. Separating Quarantine Storage from Serving Storage

Store uninspected files in a private bucket/prefix dedicated to quarantine. Only scanners/workers may read that zone. Once checks pass, move or promote the file into serving storage for available content.

Never place quarantined files in public buckets or issue user signed URLs while scanning is in progress. If uploaders need progress visibility, return status metadata rather than bytes.

### 5.2. Handling Failures and Retries

If a scanner times out, a parser errors, or a job has not completed, the file must remain unavailable. Retries must be idempotent and avoid duplicating file records or ACLs. If a file is already `REJECTED` or `REVOKED`, retrying an old job must never revert it to `AVAILABLE` without a newly approved decision.

## 6. Designing File Read APIs

An API can expose distinct routes:

~~~http
GET /api/files/{fileId}
GET /api/files/{fileId}/content
GET /api/files/{fileId}/preview
POST /api/files/{fileId}/share
DELETE /api/files/{fileId}
~~~

Each operation requires its own permission checks. Example:

| Operation | Primary Checks |
|---|---|
| `GET /files/{id}` | `read_metadata`, tenant, and state |
| `GET /files/{id}/content` | `download`, tenant, parent/ACL, and `AVAILABLE` |
| `GET /files/{id}/preview` | `preview`, rendition state, and `AVAILABLE` |
| `POST /files/{id}/share` | `share`, recipient policy, expiry, and audit |
| `DELETE /files/{id}` | `delete`, owner/role, legal hold, and workflow |

Do not rely on the frontend hiding routes or buttons. Users can call methods/paths directly once they know the endpoints.

### 6.1. Download Execution Sequence

A server-side flow should:

1. Authenticate the principal from the session/token.
2. Look up the file record by file ID within the appropriate tenant or catalog scope.
3. Verify the file state is `AVAILABLE`.
4. Verify the `file:download` action.
5. Verify parent resource, owner, membership, or ACLs.
6. Retrieve the storage key from the verified record.
7. Read the object using the service's own storage identity.
8. Stream the response with safe headers and audit the outcome.

Never fetch object bytes before checking permissions. Doing so wastes resources, creates side channels, or risks accidentally caching/logging content before an access denial.

### 6.2. Spring Service Example

~~~java
public DownloadResult download(
        AuthenticatedPrincipal principal,
        UUID fileId) {

    FileRecord file = fileRepository.findById(fileId)
            .orElseThrow(NotFoundException::new);

    if (file.getStatus() != FileStatus.AVAILABLE) {
        throw new NotFoundException();
    }

    fileAuthorization.requireAllowed(
            principal, FileAction.DOWNLOAD, file);

    StorageObject object = storageClient.open(file.getStorageKey());

    auditService.recordFileRead(
            principal.id(), file.getId(), FileAction.DOWNLOAD);

    return new DownloadResult(
            object.stream(),
            file.getSafeDownloadName(),
            file.getVerifiedContentType(),
            object.length());
}
~~~

This is a structural example. In multi-tenant systems, repositories should scope queries by the verified tenant context or the authorization service must check tenant before accessing bytes. Returning `404` for both nonexistent and out-of-scope files can help reduce enumeration; pick status codes per API contract and keep behavior consistent.

### 6.3. Do Not Rely Solely on Controller Annotations

Annotations such as `@PreAuthorize` can enforce function-level permissions, but are rarely sufficient to check specific relationships between a principal and a file. Object policies need the file record and its context.

Both layers can be combined:

~~~java
@PreAuthorize("hasAuthority('file:download')")
@GetMapping("/api/files/{fileId}/content")
public ResponseEntity<StreamingResponseBody> download(
        @PathVariable UUID fileId,
        Authentication authentication) {
    // Service still verifies object, tenant, state, and ACLs.
}
~~~

Annotations are only the first layer; services/repositories must enforce object-level authorization. Background jobs or internal callers may invoke services without going through controllers, so policies must not live solely in the web layer.

## 7. Protecting Object Storage and Storage Keys

Object storage should be configured as private-by-default:

- Buckets/containers must not be public; enable account/bucket-level public access blocks where supported.
- Services use least-privilege workload identities/roles scoped to exact buckets and prefixes.
- Clients never receive storage credentials capable of listing or reading whole buckets.
- Storage keys are server-generated; never use raw client filenames as keys.
- Separate prefixes or buckets by environment and purpose; never treat prefixes as sole authorization.
- Prevent clients from overwriting another user's objects via predictable keys.
- Apply versioning, retention, and deletion policies aligned with business needs.
- Log storage accesses sufficiently for investigation without recording credentials.

A private bucket can still leak data if APIs issue overly broad signed URLs or service IAM roles have read access across all data. Constrain both API policies and storage permissions.

### 7.1. Server-Side Mapping

The model should be:

- Client sends the file ID.
- Database maps the file ID to tenant, parent, state, ACLs, and storage key.
- Authorization service renders a decision.
- Storage client uses its service identity to read the internal object key.

Never let clients send bucket/key pairs and have the backend validate only the bucket name. Never treat secret storage keys as an authorization mechanism.

## 8. Signed URLs and Download Tokens

Signed URLs are typically bearer capabilities: anyone holding a valid URL can exercise it within the signed method/object/expiry bounds. Recipients do not necessarily need to re-authenticate with the API.

Accordingly, issue signed URLs only after authenticating the principal and thoroughly checking file read permissions. URLs must bind strictly to the right object, method, lifetime, and required conditions.

### 8.1. Rules for Issuing Signed URLs

- Verify `file:download` or `file:preview` before signing.
- Sign strictly for the verified object key/version.
- Restrict HTTP method (e.g., `GET`), short lifetime, and response disposition/content type if supported by storage.
- Never sign permissions to list buckets, write objects, or read broad prefixes.
- Never let clients supply bucket/key values in signing requests.
- Never log full URLs since query strings usually contain signatures/tokens.
- Exclude URLs from analytics, referrers, or notifications that could be unintentionally shared.
- Audit who requested the URL, which file, which action, and its expiration.

In many object storage platforms, signed URLs can be reused until expiry. Do not describe them as single-use unless the platform enforces that guarantee. If one-time downloads are needed, use a stateful gateway/token service or equivalent mechanism.

### 8.2. Revoking Access After Issuing URLs

Revoking an ACL in the database does not necessarily invalidate already-issued signed URLs. URLs may remain valid until expiry depending on the platform and signing scheme.

If immediate revocation is required:

- Proxy downloads through the application/gateway to enforce permissions on every request.
- Use short-lived tokens that can be revoked/introspected at the gateway.
- Rotate object versions/keys or apply storage revocation policies if supported and evaluated for impact.
- Reduce TTLs to narrow the exposure window.

Document trade-offs between performance, cost, and revocation clearly. Never promise that deleting an ACL immediately invalidates all distributed URLs.

## 9. CDNs, Caching, and Previews

CDNs may cache bytes or previews after the first read. If cache keys fail to distinguish access permissions, one authorized user can warm the cache so another user reads the same object from cache without passing authorization.

For private files:

- Use private cache policies or disable shared caching if authorization cannot be guaranteed.
- When using CDN signed URLs/cookies, scope resources, methods, and expirations tightly.
- Ensure cache keys include all capability-authenticating components; never mistakenly strip query signatures from cache keys.
- Never cache per-user responses without proper partitioning.
- Use `Cache-Control: private, no-store` for highly sensitive content where needed.
- Have procedures to purge/invalidate caches and signed capabilities when ACLs or file states change.
- Avoid CORS headers or cache metadata that allow one origin/user's cached response to be reused by another.

### 9.1. Previews and Thumbnails Are Also Data

Thumbnails can still expose faces, document numbers, first-page content, or personal data. OCR text can contain virtually the entire document. Derived objects must carry ACLs and lifecycles matching the original file.

If a preview was generated before the original file was revoked or deleted, block access to any leftover renditions. Either share the same file ID and authorization service, or store parent-child links and verify the parent's state and ACL on every read.

## 10. File Sharing and Delegated Access

If business requirements include file sharing, model share grants explicitly rather than making files public.

A grant can include:

| Field | Meaning |
|---|---|
| `file_id` | Shared resource |
| `grantee_type`/`id` | User, group, or integration receiving access |
| `actions` | `read`, `preview`, or `download` |
| `expires_at` | Expiration timestamp |
| `created_by` | Granting principal |
| `revoked_at` | Revocation timestamp |
| `constraints` | Password, domain, purpose, or download limit if applicable |

### 10.1. Controlling Who May Grant Access

Share creators must hold `file:share` or equivalent permission. Not everyone with `file:read` should be permitted to re-share. Prevent recipients from re-delegating permissions unless policy permits resharing.

### 10.2. Public Share Links

If unauthenticated share links are strictly required by business rules:

- Treat links as secret bearer capabilities.
- Generate cryptographically strong random tokens; never use the file ID as the token.
- Store hashed/token references server-side to support revocation.
- Limit actions, file scope, expiry, and optionally download counts.
- Disallow listing or browsing other files.
- Require passwords or recipient verification commensurate with sensitivity.
- Support link revocation and audit creation/access events.
- Prevent tokens from leaking into logs, referrers, or analytics.

Share links should never be permanent by default. For sensitive data, prefer authenticated recipients and identity-bound grants.

## 11. Tenant Isolation and Access Through Parent Resources

Files are often attached to parent resources such as projects, cases, orders, messages, or workspaces. Check permissions via stored relationships rather than client-supplied tenant IDs.

Example query:

~~~sql
SELECT f.*
FROM files f
JOIN projects p ON p.id = f.project_id
JOIN project_members pm ON pm.project_id = p.id
WHERE f.id = :fileId
  AND p.tenant_id = :verifiedTenantId
  AND pm.user_id = :principalId
  AND pm.can_read_files = TRUE
  AND f.status = 'AVAILABLE';
~~~

Adapt this illustrative query to your actual schema and roles. The key is binding file, parent, tenant, and principal within a single authorization decision. Fetching a record by global ID and checking tenant in a separate code branch makes omissions easy.

Enforce tenant checks across all read paths: metadata, content, preview, download, export, search, signed URLs, and background jobs. Never assume every project member can read every file in a project if the project holds restricted documents.

## 12. Background Jobs, Exports, and Service Identities

Files are frequently read by scanners, OCR workers, thumbnail services, archive exporters, or integrations. These services need dedicated, least-privilege identities.

- Workers may read only the buckets/prefixes and file states needed for their jobs.
- Message/job payloads should carry only file IDs and correlation IDs; never trust storage keys or tenants declared by message producers without verification.
- Workers must verify file existence, tenant, state, and job validity before reading.
- Requester permissions may need re-evaluation when jobs execute, especially for export jobs queued for a long time.
- If a workflow snapshots permissions at request time, persist policy decision/version, timestamp, requester, and reason; define clearly when that decision becomes invalid.
- Export outputs must carry their own owner, tenant, expiry, and ACL; never make them public simply because a service account created them.
- If the requester's permissions are revoked before downloading an export, the download service must enforce the defined policy and audit the event.

A service account needing read access for processing does not mean all users may read the output. Separate worker permissions from requester permissions.

## 13. ACL Synchronization, Revocation, and Race Conditions

Bugs arise when permissions change between verification and byte delivery:

- A user is removed from a project yet an existing signed URL keeps working.
- A file is revoked after the authorization check but before storage reads finish.
- An ACL updates in the database while the CDN continues serving a cached copy.
- A thumbnail was generated before file deletion and the rendition endpoint skips parent state checks.
- An export job starts while the user had permission but finishes after permission was revoked.

Define consistency requirements per data classification. For sensitive content, verify permissions right before streaming or issuing capabilities and minimize the gap between decision and read. Use transaction/version checks, short-lived grants, storage key versioning, or proxied downloads for tighter control.

Not all systems can revoke already-downloaded bytes. Once an authorized user downloads a file, the system cannot guarantee deletion of copies on their device. Distinguish revoking future access from recalling previously downloaded copies.

### 13.1. Deleted Files

Deleting a file should cover:

- File records and access states.
- Original objects in storage per retention policy.
- Thumbnails/previews/OCR/derived objects.
- Caches/CDNs and signed capabilities as supported by platforms.
- Exports/archives containing the file.
- Search indexes, backups, or replicas per retention/legal hold.

If an original must be retained under legal hold, mark its business state unavailable to users while holding it in restricted storage. Never flip a simple `deleted` flag while leaving derived data exposed.

## 14. Auditing and Monitoring Read Permissions

Record access events to investigate potential file leaks:

- Principal/client/service identity.
- Tenant and parent resource.
- File ID and action (`metadata`, `preview`, `download`, `share`, `delete`).
- `allow`/`deny` outcome and policy reason code.
- Request ID, timestamp, and relevant source context.
- Signed URLs issued: expiry, scope, and identifier, without full URLs/signatures.
- Downloaded bytes/ranges or access counts where needed by business rules.
- Admin/support accesses and purpose codes.
- ACL changes, share creations/revocations, and file state transitions.

Never log file contents, raw signed URLs, access tokens, cookies, or storage secrets. Filenames and metadata can also be sensitive; redact or classify per policy.

Monitor anomalies such as a user downloading atypical volumes of files, a tenant probing sequential file IDs, spikes in `403`/`404` responses, signed URLs accessed from disparate sources, or file accesses after membership revocation.

## 15. Security Testing for Post-Upload Read Permissions

Test with two users, two tenants, multiple roles, and varied file fixtures. Test all read routes, not just download.

| Group | Scenario | Expected Result |
|---|---|---|
| Anonymous | Uncredentialed request for metadata/content | Denied unless file is explicitly public |
| Uploader | Uploader reads own file | Permitted only if policy allows and file is `AVAILABLE` |
| Other user | User B uses User A's file ID | Access denied |
| Cross-tenant | Tenant B user uses Tenant A's file ID | Denied without leaking bytes/metadata beyond policy |
| Same project | Project member reads restricted file | Permitted only if role/ACL allows |
| ACL grant | User granted file `read` share | Readable within grant scope and expiry |
| ACL revoked | Revoke grant then retry | New requests denied |
| Metadata vs. content | Has `read_metadata` but lacks `download` | Scoped metadata returned; bytes denied |
| Preview bypass | Call thumbnail/preview directly | Same object/tenant policy enforced |
| OCR/search | Query extracted text or snippets | No content leaked beyond file ACL |
| Quarantine | Read before scan completes | No user-facing read path available |
| Rejected file | File failed scan | Cannot be previewed or downloaded |
| Storage key tampering | Client sends alternative bucket/key/path | Ignored or rejected by server; no access to other objects |
| Signed URL | Unauthorized user requests URL | Capability not issued |
| Signed URL expiry | Use URL after expiration | Rejected by storage/proxy |
| Signed URL revocation | Revoke ACL after URL issuance | Behavior matches documented revocation and TTL guarantees |
| CDN cache | User A warms cache; User B tries same URL | No bytes served without capability/permission |
| Delete | File deleted/revoked while thumbnail remains | Rendition inaccessible |
| Background job | Worker attempts cross-tenant read | Denied by workload policy |
| Export | Export includes files beyond requester's permissions | Unauthorized output neither built nor downloadable |
| Race condition | ACL revoked while generating link/job | Consistent rules; no unauthorized grants issued |
| Audit | Permitted and denied reads | Appropriate events recorded without secrets or bytes |

### 15.1. Testing IDOR/BOLA Across Every Route

Substitute User A's file ID with User B's file ID on every endpoint:

~~~text
GET /api/files/{fileId}
GET /api/files/{fileId}/content
GET /api/files/{fileId}/preview
GET /api/files/{fileId}/download-url
~~~

If one route returns bytes or metadata while another rejects, policies are inconsistently applied. Check IDs in paths, query parameters, bodies, nested resources, and batch requests.

### 15.2. Testing Signed URLs and Caching

- Verify URLs permit only the intended method/object and expire on schedule.
- Attempt using the URL against another object ID/key; signatures must not apply elsewhere.
- Check that signed URLs do not leak into logs or referrers.
- After revocation, verify documented behavior; if URLs stay live until expiry, ensure TTLs stay within acceptable bounds.
- Fetch the same resource via CDN under two different principals and verify caches never leak bytes.
- Verify previews, range requests, and content dispositions follow policy.

## 16. Pre-Release Checklist

- [ ] Upload permissions and read/download permissions are modeled separately.
- [ ] Every file has a stable file ID, tenant, parent, owner, and classification.
- [ ] File IDs and object keys are never treated as credentials.
- [ ] Storage buckets/containers are private-by-default; clients lack direct list/read access outside policy.
- [ ] Unscanned or unvalidated files remain in quarantine with no user-facing read paths.
- [ ] All paths for metadata, content, preview, thumbnail, OCR, search, export, and signed URLs enforce authorization.
- [ ] Policies verify tenant, parent membership, owner/ACL, action, and lifecycle state.
- [ ] Derived objects inherit or re-verify the original file's permissions.
- [ ] Signed URLs are issued only post-authorization, scoped to object/method/expiry, and treated as bearer capabilities.
- [ ] Clear revocation designs exist for signed URLs, CDN caches, and share grants.
- [ ] CDNs/shared caches never serve private bytes to unauthorized principals.
- [ ] Background workers use least-privilege workload identities; requesters are verified per policy.
- [ ] Deletes/revocations handle previews, thumbnails, OCR, exports, and caches per retention policy.
- [ ] Audits log principal, tenant, file, action, and outcome without bytes/tokens/signed URLs.
- [ ] Tests cover IDOR/BOLA, cross-tenant access, ACL revocation, preview bypasses, signed URLs, caching, and race conditions.

File read permissions must be decided server-side based on principal, tenant, parent resource, ACLs, action, and file state. Every path capable of disclosing bytes or metadata—from downloads, previews, and OCR to exports and signed URLs—must enforce the same policy. Private storage, short-lived signed URLs, partitioned caching, and least-privilege background workers reduce risk, but never replace object-level authorization.
