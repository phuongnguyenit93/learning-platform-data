# Authorization for Search, Batch, Jobs, and Attachments

## 1. Context and Goals

In the **INTEGRATION_API_REST** module, an endpoint with valid URIs, HTTP methods, status codes, and authentication can still leak data if authorization is performed only in the controller. APIs for **search, bulk operations, background jobs, and file attachments** must enforce permissions on **every resource and every processing step**, not merely check that a token exists.

Consider a multi-tenant SaaS document management service:

- **GET /api/v1/documents**: search by name, status, and owner.
- **POST /api/v1/documents:archive-batch**: archive multiple documents.
- **POST /api/v1/export-jobs**: create an asynchronous CSV export job.
- **GET /api/v1/export-jobs/{id}**: view progress/results.
- **POST /api/v1/documents/{id}/attachments**: attach a file.
- **GET /api/v1/documents/{id}/attachments/{attachmentId}/content**: download file contents.

Each document has **tenantId, ownerId, ACL, classification, status, revision**. A user may be able to view document A but not B, archive A but lack permission on B; their permissions may also be revoked after a job has been queued.

**Goals:** design authorization by **object, action, field, and tenant**; handle search/count/facets safely; atomic/partial batches; job identity and revocation; uploads/downloads, presigned URLs; HTTP/Java/Spring examples, OpenAPI, security tests, and exercises.

**Rule:** permission to invoke an endpoint **does not** grant permission over every ID in queries, request bodies, queue payloads, or object storage. Even a worker with a powerful service account is not allowed to bypass the permissions of the user who requested the export.

## 2. Threat Model and Permission Matrix

~~~mermaid
flowchart LR
    C[Client + JWT] --> F[Security filter]
    F --> A[Spring Controller]
    A --> P[Permission policy]
    P --> D[(Tenant-scoped database)]
    P --> Q[Job queue]
    Q --> W[Worker + delegated scope]
    W --> P
    P --> O[Private object storage]
    W --> O
~~~

| Surface | Common vulnerability | Rule |
| --- | --- | --- |
| Search | Filtering tenant only after LIMIT or in controller | Scope **inside** DB/index query before pagination |
| Count/facets | Aggregating over unviewable records | Aggregate only over the authorized dataset |
| Batch | Checking one ID then running UPDATE on all IDs | Authorize each target and perform conditional writes |
| Async job | Worker uses global service privileges | Use only delegated scope, re-check at execution time |
| Job status/result | Guessing another user's jobId | Verify tenant, owner, and permission to view results |
| Attachment | Guessing storage key/URL, bypassing parent ACL | Parent + attachment ACL, private storage, malware scan |
| Cache | Tenants A/B receive shared responses | No-store/private or keys including permissions/tenant |

An illustrative permission model:

| Operation | Input scope | Object conditions |
| --- | --- | --- |
| Search documents | **documents:read** | Tenant + owner/ACL/visibility |
| Archive item | **documents:archive** | Archive ACL + revision + state |
| Create export | **exports:create** | Permitted fields/filters/row scope |
| View/cancel job | **exports:read/cancel** | Tenant + owner or specific admin privilege |
| Upload | **attachments:write** | Allowed to modify the target parent document |
| Download | **attachments:read** | Allowed to read parent and attachment is ready |

**Deny-by-default**: if permission is missing, do not allow access merely because the user has an **ADMIN** role in another tenant. Never trust client-supplied tenantId/ownerId, isAdmin, or ACLs.

## 3. Authentication Context and Service Enforcement

Build a verified context from Spring Security:

~~~java
public record Caller(
        UUID userId, UUID tenantId, Set<String> permissions) {
    public boolean can(String scope) {
        return permissions.contains(scope);
    }
}

public interface CallerResolver {
    // Identity + active tenant + membership verified by server.
    Caller require(Authentication principal);
}

public interface DocumentPolicy {
    void requireRead(Caller caller, UUID documentId);
    void requireArchive(Caller caller, UUID documentId);
    void requireWriteAttachment(Caller caller, UUID documentId);
}
~~~

In the controller, **@PreAuthorize** or SecurityFilterChain blocks requests lacking scope:

~~~java
@PreAuthorize("hasAuthority('SCOPE_documents:read')")
@GetMapping("/api/v1/documents")
public DocumentPage search(
        @RequestParam(required = false) String status,
        @RequestParam(name = "q", required = false) String query,
        @RequestParam(defaultValue = "25") int limit,
        Authentication principal) {
    return searchService.search(
        callerResolver.require(principal), status, query, limit);
}
~~~

**Method security must be enabled** and authority mappings must match the real JWT configuration. Scope checks on the controller **do not** verify per-document owner/ACL; services/queries must still do so. Spring method-security/transaction proxies can be bypassed by **self-invocation**; verify architecture and run real tests.

If **X-Tenant-Id** header is used to select the active tenant, the server must verify membership in that tenant. Workers or microservices acting on behalf of a user need a **service identity** and verified **delegated user context**, never trusting arbitrary X-User-Id or tenant headers in requests.

## 4. Search: Permission Predicates Must Live in SQL/Index Queries

~~~http
GET /api/v1/documents?status=DRAFT&q=budget&limit=25 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

A dangerous syntax mistake:

~~~sql
-- WRONG: OR escapes tenant/owner because AND has higher precedence than OR.
WHERE tenant_id = :tenant
  AND owner_id = :viewer
   OR title ILIKE :pattern
~~~

Safe approach: security predicate **ANDed** with client filters:

~~~sql
SELECT d.id, d.title, d.status, d.created_at
FROM documents d
WHERE d.tenant_id = :trustedTenant
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = :viewer
    OR d.visibility = 'TENANT'
    OR EXISTS (
      SELECT 1 FROM document_acl a
      WHERE a.document_id = d.id
        AND a.tenant_id = d.tenant_id
        AND a.user_id = :viewer
        AND a.can_read = TRUE
    )
  )
  AND (:status IS NULL OR d.status = :status)
  AND (:query IS NULL OR d.search_vector @@ :query)
ORDER BY d.created_at DESC, d.id DESC
LIMIT :boundedLimit;
~~~

The **@@** syntax illustrates PostgreSQL full-text search; implementations must parse/bind tsquery appropriately, use parameterized SQL, and index properly. **Never concatenate raw WHERE/ORDER BY clauses from clients.**

**Search security invariants:**

1. Tenant/owner/ACL are enforced by the server, **never removable or OR-bypassable by clients**.
2. Permissions apply before **LIMIT/OFFSET/keyset cursors**, never filtering results after pagination.
3. Permit filtering, sorting, and aggregation only on **authorized fields**; disallow querying passwords/secrets/sensitive fields.
4. Bounded page size (e.g., default 25, max 100), stable sort, and cursors bound to query, tenant, and policy context.
5. Response projections must also respect field permissions: permission to view a title does not automatically grant viewing the body.
6. If using Elasticsearch or a cache index, authorization must be pushed down into the query at that layer; a search index does not inherit safety automatically just because the primary DB has ACLs.

### 4.1. Scoped Spring Service and Repository

~~~java
public record DocumentSummary(UUID id, String title, String status) {}
public record DocumentPage(
        List<DocumentSummary> items, String nextCursor) {}

@Service
public class DocumentSearchService {
    private final DocumentSearchRepository repository;

    public DocumentSearchService(DocumentSearchRepository repository) {
        this.repository = repository;
    }

    public DocumentPage search(
            Caller caller, String status, String query, int limit) {
        if (!caller.can("documents:read")) {
            throw new AccessDeniedException("Read scope required");
        }
        int bounded = Math.max(1, Math.min(limit, 100));
        List<DocumentSummary> items = repository.findVisible(
            caller.tenantId(), caller.userId(),
            status, query, bounded);
        // Cursor is null in the illustration; production must generate
        // nextCursor bound to scope/filter when more pages exist.
        return new DocumentPage(items, null);
    }
}
~~~

**findVisible** must execute the tenant + ACL predicate like the SQL above; it is an application abstraction to implement, not a Spring Data derived method that understands ACLs on its own. When using **Specification**, enforce **securityScope.and(clientFilters)**. Joining ACL tables can create duplicates that skew paging/counts; use EXISTS/distinct and test carefully.

### 4.2. Counts, Facets, and Suggestions Can Also Leak Data

~~~http
GET /api/v1/documents?ownerId=victim&includeTotal=true
GET /api/v1/documents/facets?groupBy=classification
GET /api/v1/documents/suggest?q=confidential
~~~

If counts, facets, or autocomplete run across the entire table before checking ACLs, callers can infer that confidential documents exist even without receiving JSON items. Compute statistics only over the authorized dataset; consider **omitting exact totals** and using hasNext/nextCursor instead of leaking counts. Caching queries solely by `q` is also dangerous: use **private, no-store** for sensitive data or key caches by tenant, caller/permission version, filters, and projection.

PostgreSQL **RLS** provides defense-in-depth, not a replacement for app policies. With connection pools, set/reset tenant context per transaction so context from a previous request never leaks to the next. Ensure DB roles do not bypass RLS unintentionally.

## 5. Batch: Per-Item Authorization and Clear Atomicity Choice

~~~http
POST /api/v1/documents:archive-batch HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: archive-2026-001

{
  "items": [
    {"id":"11111111-1111-4111-8111-111111111111","revision":7},
    {"id":"22222222-2222-4222-8222-222222222222","revision":3}
  ]
}
~~~

**Do not** check permissions on only the first element and archive all items. For each item, verify **tenant, archive permission, document ACL, state, and revision**. Never accept tenantId or a force flag from the body unless the API defines a dedicated operation with strict policy.

| Mode | Semantics | HTTP response |
| --- | --- | --- |
| **Atomic** | All succeed or all roll back, appropriate transaction | 2xx when all commit; error for whole request on failure |
| **Partial** | Each item is an independent transaction/operation | **200** with per-item results or **207** if contract adopts WebDAV semantics |
| **Async batch** | Enqueue work for background processing | **202 Accepted** + job status Location |

**207 Multi-Status** originates from WebDAV; it is not mandatory for every REST batch and should be avoided if SDKs do not handle it. A **200** response with explicit per-item results is often easier to integrate.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "results": [
    {"id":"11111111-1111-4111-8111-111111111111","status":200,"code":"ARCHIVED"},
    {"id":"22222222-2222-4222-8222-222222222222","status":404,"code":"NOT_FOUND"}
  ]
}
~~~

Use **404** for items hidden/not visible in the tenant per privacy policy; 403 may be used when the item is known to exist but lacks archive permission. Never return titles, owners, tenants, or sensitive data in errors for unauthorized items.

Enforce **maxItems** (e.g., 50), body byte limits, rate/quotas; handle duplicate IDs consistently (reject/dedup), preventing 100k-ID batches from exhausting DB resources. A single header **If-Match** tag cannot express per-document revisions; use per-item revisions or explicit precondition contracts.

## 6. Java/Spring: Safe Conditional Per-Row Updates

~~~java
public record ArchiveItem(UUID id, long revision) {}

public record ArchiveBatchRequest(
        @NotEmpty @Size(max = 50)
        List<@Valid ArchiveItem> items) {}

public record ItemResult(UUID id, int status, String code) {}
~~~

Controller verifies scope and passes Caller derived from authentication:

~~~java
@PreAuthorize("hasAuthority('SCOPE_documents:archive')")
@PostMapping("/api/v1/documents:archive-batch")
public ResponseEntity<List<ItemResult>> archive(
        @Valid @RequestBody ArchiveBatchRequest body,
        Authentication authentication) {
    Caller caller = callerResolver.require(authentication);
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(batchService.archiveEach(caller, body.items()));
}
~~~

For partial success, the per-item service should be a **separate bean** with its own transaction; do not wrap the whole batch in one outer transaction and expect a single item failure not to roll back everything.

~~~java
@Service
public class ArchiveOneService {
    private final NamedParameterJdbcTemplate jdbc;

    public ArchiveOneService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public boolean archive(Caller caller, ArchiveItem item) {
        String sql = """
            UPDATE documents d
               SET status = 'ARCHIVED', revision = revision + 1
             WHERE d.id = :id
               AND d.tenant_id = :tenant
               AND d.revision = :revision
               AND d.status = 'DRAFT'
               AND d.deleted_at IS NULL
               AND EXISTS (
                 SELECT 1 FROM document_acl a
                  WHERE a.document_id = d.id
                    AND a.tenant_id = d.tenant_id
                    AND a.user_id = :user
                    AND a.can_archive = TRUE
               )
            """;
        var args = new MapSqlParameterSource()
            .addValue("id", item.id())
            .addValue("tenant", caller.tenantId())
            .addValue("user", caller.userId())
            .addValue("revision", item.revision());
        return jdbc.update(sql, args) == 1;
    }
}
~~~

**This is an illustrative policy requiring the can_archive ACL**; if owners/admins also have permission, encode that exact rule in the predicate and check archive scope in the service. Putting the ACL in **UPDATE** reduces races when permissions/state change, though isolation and revocation timing still require consistent design.

**affectedRows=0** does not prove 404 vs. 412: it could be missing permission, deleted document, changed revision, or LOCKED status. Only classify after a safe scoped lookup; 404 hides others' resources, 409 signals state, 412 signals stale revision if the caller is allowed to know the resource exists. Never query across the DB just to return another tenant's metadata.

**@Transactional(REQUIRES_NEW)** takes effect when invoked through a Spring proxy from another bean. The coordinator service catches known domain exceptions to return ItemResult; DB outage/timeout errors must not be swallowed into 404. Atomic batches use a single transaction and roll back completely; partial batches must audit every outcome.

## 7. Idempotency and Auditing for Batches

When a POST times out after commit, the client does not know the outcome. **Idempotency-Key** must be stored server-side keyed by **tenant, actor/permission scope, operation, request fingerprint, and TTL**; reusing an old key with a new payload must be treated as a conflict rather than silently executed. Replaying stored results must re-check viewing permissions so unauthorized items are not revealed after access revocation.

Audits should record **actor, tenant, target ID, action, outcome, and request/job ID**; never log tokens, raw payloads containing secrets, or responses for forbidden resources. Duplicate items, partial commits, and retries need explicit rules so audit events stay consistent.

## 8. Async Jobs: Submission-Time Permissions Do Not Last Forever

For large exports, create a job instead of returning CSV immediately:

~~~http
POST /api/v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-2026-001

{"type":"DOCUMENTS_CSV","filters":{"status":"DRAFT"},
 "fields":["id","title","createdAt"]}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/export-jobs/33333333-3333-4333-8333-333333333333
Cache-Control: no-store
Content-Type: application/json

{"id":"33333333-3333-4333-8333-333333333333","state":"QUEUED"}
~~~

**202 only acknowledges acceptance for processing**, not final completion or that every document remains exportable. Submission must check **exports:create**, allowed fields/filters, row/byte quotas, and concurrency. The server attaches **tenantId, submittedBy, normalizedFilters, field allowlist, policyVersion, idempotency fingerprint, and expiry** to the job record.

**Do not store bearer tokens in queues** for workers to reuse hours later. Permissions can be revoked while a job waits: for sensitive data, **re-evaluate authorization when the worker reads objects and when the user downloads the result**; if the product freezes permissions at submission time, establish a scoped, time-bounded delegation model that is audited and risk-accepted.

## 9. Workers: A Service Account Is Not the Caller's Business Permission

A worker's technical privilege to read the DB or object storage **does not mean** it is authorized to export every document. Never use:

~~~java
// UNSAFE: reads entire tenant, ignoring the job creator's ACL.
var rows = documents.findByTenantId(job.tenantId());
~~~

A safe job follows this sequence:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant J as Job store
    participant W as Worker
    participant D as DB + policy
    participant O as Private storage
    U->>A: POST /export-jobs
    A->>D: Check exports:create + requested fields
    A->>J: Create job with trusted scope
    A-->>U: 202 + Location
    W->>J: Claim job + lease
    W->>D: Recheck membership, ACL, policy
    W->>D: Stream only visible data
    W->>O: Write private result
    W->>J: Mark COMPLETE
    U->>A: GET job result
    A->>D: Authorize tenant, owner, current rights
    A->>O: Stream result or sign short-lived URL
~~~

**Worker checklist:**

1. Claim jobs with a lease/attempt ID to prevent two workers from running simultaneously and writing duplicate outputs; implement state-aware retry/dedup.
2. Use a **service identity** for infrastructure while preserving the job's **submittedBy, trustedTenant, normalizedFilters, and field allowlist**.
3. Re-verify tenant membership, **exports:create**, field permissions, and **per-document ACLs** per execution policy. Never reuse old full bearer tokens stored in the queue.
4. Cap rows/bytes/duration, prevent CSV formula injection if opened in spreadsheets; stream in pages rather than loading everything into RAM.
5. Write outputs to private storage; mark COMPLETE **only after output exists and is verified**.
6. On cancel/fail/revoke, clean up temporary files and never publish partial output. Audit both the original actor and worker identity.

Java skeleton:

~~~java
public record ExportScope(
    UUID tenantId, UUID requesterId,
    Set<String> allowedFields, SearchInput filters) {}

public interface ExportAuthorization {
    ExportScope requireCurrentScope(ExportJob job);
}

public interface ExportDocumentRepository {
    // Query must enforce tenant + requester's ACL.
    Stream<DocumentExportRow> streamVisible(ExportScope scope);
}

@Service
public class ExportWorkerService {
    private final ExportAuthorization authorization;
    private final ExportDocumentRepository repository;
    private final ExportStorage storage;

    public void execute(ExportJob job) {
        ExportScope scope =
            authorization.requireCurrentScope(job);

        try (Stream<DocumentExportRow> rows =
                 repository.streamVisible(scope)) {
            storage.writePrivateCsv(
                job.id(), rows, scope.allowedFields());
        }
        // Verify output, then commit job COMPLETE.
    }
}
~~~

These are **abstractions** requiring leasing, quotas, transaction boundaries, and error handling. **Never hold a DB transaction open across an hour-long file upload**: read in pages/chunks, check permissions/revocation periodically, and commit progress. Access can be revoked between chunks; when fail-closed is required, abort the job and delete temporary output. Choose snapshot delegation only with **explicit scope and TTL** and accepted risk.

## 10. Job Status, Cancellation, and Results Must All Enforce Permissions

~~~http
GET /api/v1/export-jobs/33333333-3333-4333-8333-333333333333 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id":"33333333-3333-4333-8333-333333333333",
  "state":"COMPLETE",
  "resultUrl":"/api/v1/export-jobs/33333333-3333-4333-8333-333333333333/result"
}
~~~

A job is a **resource with its own owner, tenant, and permissions**. Users in other tenants must not read its state, filters, output rows, or errors; return **404** to hide existence per privacy policy. **GET /result** must verify **owner/tenant and current permissions over the exported data**, never treating COMPLETE results as public. Outputs need TTL/retention and orphan cleanup.

If supporting **POST /api/v1/export-jobs/{id}:cancel**, allow only the owner or **exports:cancel** permission; workers need cooperative cancellation. A COMPLETE job may return **409** if no longer cancellable. Use 202 for asynchronous cancellation requests, distinct from DELETE removing job metadata. Polling needs quotas/Retry-After, and FAILED errors must never leak stack traces, internal bucket keys, or other tenants.

## 11. Attachments: Parent ACL, Metadata, and Content Safety

~~~http
POST /api/v1/documents/11111111-1111-4111-8111-111111111111/attachments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=...

--...
Content-Disposition: form-data; name="file"; filename="contract.pdf"
Content-Type: application/pdf

(binary data)
--...--
~~~

**Upload** must verify permission to modify the exact **parent document** and the attachments:write permission. Do not assume that being able to GET a document permits attaching or replacing files. Before publishing a file:

- Cap size, total request bytes, file count, quotas/rates; check **magic bytes**/actual content type, never trusting client-supplied filename/extension/MIME.
- Generate **attachmentId and private object key** server-side; never use filenames as storage paths.
- Store trusted metadata **tenantId, documentId, uploader, size, digest, scanState, createdAt**; never trust ownerId from the body.
- Upload to **private quarantine**, scan for malware, check file type and decompression bombs, and only then transition to **AVAILABLE**.
- Restrict object storage permissions, encrypt at rest, enforce TTL/retention, and clean up when uploads fail or documents are deleted.
- If scanning is asynchronous, return **202 Accepted** or **201 Created** with PENDING_SCAN state per contract; disallow downloads before AVAILABLE.

**Download** must simultaneously verify that **the attachment belongs to the parent ID**, the parent belongs to the trusted tenant, the caller has permission to read both parent **and attachment**, scan state is AVAILABLE, and the file has not been revoked/deleted.

~~~sql
SELECT a.id, a.object_key, a.content_type, a.length_bytes
FROM attachments a
JOIN documents d ON d.id = a.document_id
WHERE d.id = :documentId
  AND d.tenant_id = :trustedTenant
  AND a.id = :attachmentId
  AND a.document_id = d.id
  AND a.scan_state = 'AVAILABLE'
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = :viewer
    OR EXISTS (
      SELECT 1 FROM document_acl acl
      WHERE acl.document_id = d.id
        AND acl.tenant_id = d.tenant_id
        AND acl.user_id = :viewer
        AND acl.can_read = TRUE
    )
  );
~~~

If an attachment has its own classification/ACL, **add the corresponding predicate**; the SQL above illustrates only the parent read policy. Never look up `object_key` globally by `attachmentId` and serve the file. Internal keys must never be serialized into responses.

## 12. Presigned URLs: Temporary Capabilities Issued Only After ACL Checks

For large files, after verifying permissions in the REST API, the server may return a **presigned URL** signed by private storage. **Anyone holding a valid, unexpired URL can use it** within the signed method/object scope, making the URL effectively a bearer capability.

- Sign the exact **object key, HTTP method GET/PUT, and short TTL**, plus checksum/size/content-type when supported by the provider.
- Never return raw bucket keys or embed URLs in analytics, logs, unprotected emails, or Referer headers.
- Storage must remain **private**, with public-read/list disabled; bucket CORS does not replace ACLs.
- When access is revoked, already-signed URLs **may remain valid until TTL expires**. If immediate revocation is needed, proxy downloads through an endpoint checking permissions on every GET, or use a storage-compatible key/revocation mechanism.
- Signed upload URLs do not make files published: require a **finalize** step that verifies the object, scans it, and validates metadata/tenant before marking AVAILABLE.
- CDNs/caches must follow privacy policies; never cache private files by object key bypassing authorization.

Issue URLs via **GET /documents/{id}/attachments/{attachmentId}/download-link** only after verifying parent + attachment ACLs. For highly sensitive files, skip signed URLs and stream through the application to enforce stricter audit/revocation controls.

## 13. Spring MVC Upload/Download: Safe Boundary Example

~~~java
@PostMapping(
    path = "/api/v1/documents/{id}/attachments",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public ResponseEntity<AttachmentInfo> upload(
        @PathVariable UUID id,
        @RequestPart("file") MultipartFile file,
        Authentication authentication) {

    Caller caller = callerResolver.require(authentication);
    attachmentPolicy.requireWrite(caller, id);
    AttachmentInfo pending =
        attachmentService.stageAndScan(caller, id, file);

    return ResponseEntity.accepted()
        .cacheControl(CacheControl.noStore())
        .body(pending);
}
~~~

**stageAndScan** needs size caps, quarantine, an AV pipeline, and timeouts; multipart parsing/temp files can run before the controller, so also configure **multipart size limits and quotas at the proxy/framework**.

~~~java
@GetMapping("/api/v1/documents/{id}/attachments/{fileId}/content")
public ResponseEntity<StreamingResponseBody> download(
        @PathVariable UUID id,
        @PathVariable UUID fileId,
        Authentication authentication) {

    Caller caller = callerResolver.require(authentication);
    AuthorizedAttachment file =
        attachmentService.requireReadable(caller, id, fileId);

    StreamingResponseBody stream = output ->
        storage.copyTo(file.privateObjectKey(), output);

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header(HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"download.bin\"")
        .header("X-Content-Type-Options", "nosniff")
        .cacheControl(CacheControl.noStore())
        .body(stream);
}
~~~

These classes are **application interfaces/DTOs** that must be injected and implemented. A fixed filename prevents header injection; production can emit a sanitized, properly encoded filename. **StreamingResponseBody runs after the controller returns**: configure an async executor, timeouts, cancellation/close handling, and mid-stream revocation policy. Once the response is committed, object storage errors cannot be turned into JSON 403/500 responses; abort the stream and log safely.

## 14. Cache, Audit, Quotas, and Races

| Layer | Policy |
| --- | --- |
| **HTTP/CDN cache** | private/no-store for private search/jobs/files; never cache responses solely by query or signed key |
| **Audit** | Actor, trusted tenant, resourceId, operation, outcome, requestId/jobId; never log tokens/signed URLs |
| **Quotas** | Search page size, batch size, exports/tenant, rows/bytes, upload size/count, polling |
| **DB writes** | Tenant + ACL + revision predicates, transaction boundaries |
| **Cleanup** | Expired jobs, cancelled exports, failed scans, orphan files |
| **Privacy** | Do not leak via arbitrary 404/403 differences, counts, facets, or error details |

Authorization can change from **T1 to T2**. For short mutations, combine permission checks and UPDATE inside a transaction; for long jobs/streams, define checkpoints/revocation and explicit publication rules. Never rely on a service account or a single check at the start of a request to treat an entire workflow as permanently authorized.

## 15. HTTP Status Codes and Problem Details

| Scenario | HTTP status |
| --- | --- |
| Search succeeded, no visible items | **200** with empty items array |
| Partial batch completed | **200** with per-item results; 207 only under WebDAV contract |
| New job or file scan accepted | **202** + Location, not yet processed |
| Synchronous file metadata created | **201** when contract fits |
| Valid download | **200**, or 206 if Range supported |
| Missing/invalid token | **401** + challenge |
| Missing permission, or resource undisclosed | **403/404** per consistent privacy policy |
| Invalid payload | **400**, sometimes 422 per contract |
| Document locked or cancelling COMPLETE job | **409** |
| Stale If-Match/revision | **412** |
| File too large, wrong media type, quota exceeded | **413/415/429** |
| DB or object storage error | Appropriate **5xx** |

**RFC 9457** example:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/denied",
 "title":"Action not permitted","status":403,
 "code":"ARCHIVE_DENIED"}
~~~

Never include document titles, other tenants, signed URLs, object keys, tokens, or stack traces in responses. Errors from gateways/Spring Security filters can occur before controllers, so unify error policies across layers.

## 16. OpenAPI 3.1 Contract

OpenAPI helps clients understand requests/statuses but **does not enforce ACLs**:

~~~yaml
openapi: 3.1.0
info:
  title: Secure Documents API
  version: 1.0.0
paths:
  /api/v1/documents:
    get:
      operationId: searchDocuments
      security: [{ bearerAuth: [] }]
      parameters:
        - in: query
          name: limit
          schema: { type: integer, minimum: 1, maximum: 100, default: 25 }
      responses:
        '200':
          description: Only documents the caller is allowed to view
          content:
            application/json:
              schema:
                type: object
                properties:
                  items: { type: array, items: { type: object } }
                  nextCursor: { type: [string, 'null'] }
        '403': { description: Missing search permission }
  /api/v1/documents:archive-batch:
    post:
      operationId: archiveBatch
      security: [{ bearerAuth: [] }]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              additionalProperties: false
              properties:
                items:
                  type: array
                  minItems: 1
                  maxItems: 50
                  items:
                    type: object
                    required: [id, revision]
                    properties:
                      id: { type: string, format: uuid }
                      revision: { type: integer, minimum: 0 }
      responses:
        '200':
          description: Safe per-item results
        '403': { description: Missing batch archive permission }
  /api/v1/export-jobs:
    post:
      operationId: submitExportJob
      security: [{ bearerAuth: [] }]
      responses:
        '202':
          description: Job accepted and Location returned
          headers:
            Location:
              schema: { type: string }
        '403': { description: Missing export permission }
        '429': { description: Quota exceeded }
  /api/v1/export-jobs/{jobId}:
    get:
      operationId: getExportJob
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: jobId
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200': { description: Job status scoped by owner and tenant }
        '404': { description: No visible job found }
  /api/v1/documents/{id}/attachments/{attachmentId}/content:
    get:
      operationId: downloadAttachment
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
        - in: path
          name: attachmentId
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200':
          description: Binary returned only after parent + attachment ACL
          content:
            application/octet-stream:
              schema: { type: string, format: binary }
        '403': { description: Missing download permission }
        '404': { description: File not disclosed }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
~~~

This is a **condensed version**; production adds export requestBody, upload endpoint, error schemas, status examples, scopes, and content negotiation. **`additionalProperties: false` does not make Jackson reject unknown fields** when `ObjectMapper` is configured to ignore them; test runtime behavior.

## 17. Security Testing Matrix

Use at least **two tenants**, distinct owners/ACLs, Spring Security, and real DB tests. For jobs/files, include worker fixtures and private object storage tests.

| Group | Test case | Expected |
| --- | --- | --- |
| Search | Missing token/scope | 401/403 |
| Search | Tenant A searches keyword from B | No item, count, or facet leak |
| Search | OR query, cursor, and non-allowlisted sort | Cannot bypass scope |
| Search | Allowed to read title but not body | Proper projection |
| Batch | First ID allowed, next ID belongs to tenant B | Item B is not archived |
| Batch | Duplicates, >50 items, unknown fields | Rejected/deduped per contract |
| Batch | ACL revoked or revision changed between check/write | No unauthorized write |
| Batch | Atomic fails on one item | No partial commit |
| Batch | Partial fails on one item | Other items still commit properly |
| Batch | Retry with same Idempotency-Key | No duplicate mutation/audit |
| Job | Export requests forbidden field | Field is not exported |
| Job | Caller loses tenant membership while job runs | Job fails/cancels per policy |
| Job | Swap jobId / read result / cancel another user's job | 403/404, no leak |
| File | Upload to another tenant's document | File not published |
| File | Spoofed MIME, oversized, malware | Quarantined/rejected |
| File | AttachmentId of another parent | Bytes cannot be downloaded |
| File | Presigned URL expired or caller revoked | Matches TTL/revocation policy |
| General | CDN/cache across users A and B | Responses never mixed |
| General | Storage/DB error | Never leaks signed URL, token, or stack trace |

Example MockMvc search test:

~~~java
@Test
void searchNeverReturnsOtherTenantDocument() throws Exception {
    mvc.perform(get("/api/v1/documents")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + tokenTenantA))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.items[*].id",
            not(hasItem(documentTenantB.toString()))));
}
~~~

Requires Hamcrest imports, fixtures, and real DB/authorization; **a mocked service returning a safe list does not prove SQL correctness**. Batch tests must assert DB state, job tests must run workers and verify output, and race tests should use barriers/transactions instead of sleeps.

## 18. Practice Lab: Workspace Documents

**Context:** a multi-tenant SaaS manages documents with per-action ACLs, revisions, attachments, and CSV exports. Users may only export documents they currently have read permission for.

**Assignment (100 points):** **Search (25)**: tenant/ACL before pagination and count, limit 100. **Batch (25)**: max 50 IDs, clear atomic or partial semantics, per-ID SQL tenant+ACL+revision, idempotency. **Job (25)**: 202/Location, requester scope, worker permission re-check, owner ACL on status/result/cancel. **Attachment & tests (25)**: private quarantine upload + scan/quotas, download with parent+attachment ACL, 12 tests covering BOLA, revocation, races, signed URLs, and caching.

**Solution guide:** scope in both controller **and SQL**, batch mutations include authorization predicates, workers never use service accounts to export beyond requester permissions, private files become AVAILABLE only after scanning. Test two tenants, permissions revoked while a job runs, and verify DB/object storage **in addition to HTTP status**.

## 19. Checklist and Reference Standards

- [ ] Tenant/principal from token and membership are verified.
- [ ] Search/count/facets scope properly before LIMIT/aggregates.
- [ ] Batch per-ID enforces action/object permissions, CAS, atomicity/idempotency.
- [ ] Jobs enforce owner/tenant, worker reauthorization, and TTL.
- [ ] Attachment uploads are private/scanned; downloads check parent and file.
- [ ] Signed URLs have scope/TTL and transparent revocation policies.
- [ ] Cache, audit, quotas, and errors never leak other tenants.
- [ ] Tests cover multi-tenant, races, workers, files, and signed URLs.

**Remember:** authorization must be enforced **at the moment data is selected, modified, exported, and downloaded**, evaluating **tenant + object + action + field + time**; controller annotations are only one layer.

**Sources:** OWASP API Security Top 10 (BOLA, BOPLA, resource consumption); OWASP Authorization/File Upload Cheat Sheets; RFC 9110, RFC 9457; OpenAPI 3.1; Spring Security MVC/Data/Transactions; provider private storage/presigned URL documentation.
