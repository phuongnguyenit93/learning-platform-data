# Soft Delete, Hard Delete, and API Contract Semantics

A document management application provides a **Delete** button. A user clicks it, receives a success response, and no longer sees the document in the list. Yet what happened on the server: was the record flagged as deleted, placed in a 30-day trash bin, or permanently erased? If the client resends the request due to a network drop, will the operation emit duplicate events or return an error? Could an unauthorized account probe whether someone else's document ever existed?

These questions belong to the **REST API contract**. HTTP defines the meaning of the `DELETE` method and how results are reported; HTTP **does not mandate** immediate physical erasure from the database. Architects must define the resource lifecycle, restoration policy, error handling, access control, and data consistency guarantees.

This lesson belongs to the **Resource Operations** chapter of the **INTEGRATION_API_REST** module. Learners will design resources/URIs, apply proper HTTP methods and status codes, manage idempotency, caching, OpenAPI contracts, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies. The focus is clarifying the observable consequences for clients upon deletion, regardless of internal storage mechanisms.

## 1. Distinguishing soft delete and hard delete

| Criterion | Soft delete | Hard delete |
|---|---|---|
| Common mechanism | Retain the record and set `deleted_at`, `status = DELETED`, or move to an archival state. | Remove the record or object from active operational storage; may require cleaning multiple systems. |
| Typical experience | Absent from lists, unreadable via standard APIs; may support restoration. | No longer accessible via APIs; recovery usually requires backups or out-of-band tools, if possible at all. |
| Primary risks | Queries forgetting deletion filters, prolonged storage of sensitive data, unique-key collisions, storage costs. | Irreversible data loss, unintended cascades, difficult reconciliation or recovery. |
| Security and privacy | "Hidden from the UI" **does not** mean actual data erasure requests have been satisfied. | Deleting the primary record **does not** prove data vanished from logs, caches, replicas, backups, or partners. |
| Operations | Requires TTL/retention, cleanup jobs, restore testing, and auxiliary resource cleanup. | Requires strict permissions, dependency verification, auditing, and step-by-step failure plans. |
| Best suited when | Product has trash bins, undo windows, business history retention, or needs to delay permanent erasure. | Data retention expired, user requests permanent deletion per policy, temporary data, or non-recoverable objects. |

**Example:** a document in a collaboration system may be marked deleted for 30 days so owners can undo. After that window, a worker starts a permanent purge workflow per policy. Conversely, a temporary cache session can be evicted immediately. These are **two data-lifecycle decisions**, not two distinct HTTP methods.

### 1.1. Soft delete vs. hidden, archived, and disabled

Statuses `HIDDEN`, `ARCHIVED`, `DISABLED`, and `DELETED` should carry distinct business meanings:

- **Hidden:** data remains active yet omitted from a UI view; may still be searchable or reachable via link.
- **Archived:** resource is out of day-to-day workflows, yet can be read or unarchived depending on permissions.
- **Disabled:** turns off a capability, such as preventing account login, without necessarily deleting the profile.
- **Soft-deleted (deleted):** resource is treated as deleted in the standard API contract; if restoration exists, it has dedicated flows and permissions.
- **Hard-deleted (purged):** data is removed from active storage and linked targets within the committed scope; it may still exist in backups within retention bounds.

Avoid overloading a single `is_deleted` flag for all of these states if they carry different permissions, visibility rules, and retention durations.

## 2. DELETE semantics in HTTP

Under HTTP Semantics (RFC 9110), `DELETE` requests that the origin server remove **the association between the target URI and its current functionality**. How the server handles underlying physical data is an implementation detail. Thus, an API may perform a soft delete while still using `DELETE /documents/{id}` as long as the resource disappears from the standard contract afterward.

Key properties to remember:

| Property | Meaning for DELETE |
|---|---|
| **Unsafe** | `DELETE` intentionally alters state; unlike semantically safe `GET`/`HEAD`. |
| **Idempotent** | Executing the same request once or multiple times has the same **intended effect on the server**; responses need not be identical. |
| **Non-cacheable** | DELETE responses are not cacheable under HTTP; a successful DELETE must also invalidate applicable cached responses for the target URI on caches handling that request. |
| **No guarantee of immediate physical deletion** | HTTP does not mandate simultaneous removal from records, files, logs, backups, and replicas. |
| **No generally defined request body semantics** | Do not rely on a DELETE body to toggle arbitrary deletion modes; intermediaries may reject or mishandle it. |

**Idempotency concerns intended effect**, not identical audit or metric counts. A server may log two client calls to DELETE without deleting additional resources on the second call. If deletion triggers emails, billing, or spawning new jobs on each call, build deduplication so business effects remain accurate.

### 2.1. Example: synchronous soft delete

Request:

```http
DELETE /api/v1/documents/doc-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
If-Match: "v7"
```

After verifying permissions and version and updating deletion state, the server can return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

`204` carries no response body. The contract can guarantee immediately afterward:

```http
GET /api/v1/documents/doc-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/document-not-found",
  "title": "Document not found",
  "status": 404
}
```

In this example, `204` means the server executed **the contractual deletion effect**, not that bytes vanished from every storage system. Short IDs like `doc-123` in the HTTP examples improve readability; the Java, SQL, and OpenAPI samples below use UUID format.

### 2.2. Example: asynchronous hard delete

If a resource spans large files, search indices, and multiple integrated systems, the server can accept the request and purge asynchronously:

```http
DELETE /api/v1/exports/exp-900 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/deletion-jobs/job-78
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-78",
  "status": "PENDING",
  "statusUrl": "/api/v1/deletion-jobs/job-78"
}
```

`202 Accepted` indicates the request was accepted for processing and **may not be complete yet**. The job-tracking URI is an **API design convention**, not something HTTP provides automatically. Clients call `GET /api/v1/deletion-jobs/job-78` per their permissions to inspect progress, outcomes, or errors. A `202` is not a guarantee that the task will ultimately succeed.

## 3. Contract design: what does "delete" mean to the client?

Before picking status codes, document at minimum:

1. **Deletion target:** which resource is affected, who owns it, and what dependent resources exist?
2. **When it disappears from normal APIs:** immediately after `204`, after a job finishes, or via a specific state?
3. **Recoverability:** is there a trash bin, who can view/restore, for how long, and what data is restored?
4. **Permanent erasure timeline:** what data stays for reconciliation/contracts, what must be purged, and what realistic SLA applies?
5. **Concurrency requirements:** are `If-Match`, user confirmation, or approvals required for critical data?
6. **Side effects:** how will files, caches, search indices, events, webhooks, analytics, backups, and replicas be handled?
7. **Errors and retries:** what does the client receive if the resource is already deleted, deleting, absent, unauthorized, or undeletable?

Sample contract for a **Document API**:

| Action | Endpoint | Who can call? | Visibility contract |
|---|---|---|---|
| List active documents | `GET /api/v1/documents` | Workspace members with read permission | Excludes soft-deleted documents by default. |
| Read active document | `GET /api/v1/documents/{id}` | Users authorized on the document | Deleted documents return 404 under this sample policy. |
| Soft delete | `DELETE /api/v1/documents/{id}` | Owner / user with delete permission | Returns 204 once deletion state is durably saved. |
| List trash | `GET /api/v1/trash/documents` | Users permitted to view trash | Shows only deleted documents within permission scope. |
| Restore | `POST /api/v1/trash/documents/{id}/restorations` | Users permitted to restore | Creates restoration request; e.g., returns 200 with active document representation. |
| Controlled permanent purge | `DELETE /api/v1/trash/documents/{id}` | Dedicated purge permission | E.g., returns 202 with tracking URI if cleanup is asynchronous. |
| Track cleanup job | `GET /api/v1/deletion-jobs/{jobId}` | Requester or authorized operations staff | Shows `PENDING/RUNNING/COMPLETED/FAILED` status with scoped details. |

The URIs in this table are **one design option**, not mandatory REST rules. You could use `POST /documents/{id}:restore` or a dedicated operation resource if your system already follows a consistent convention. Avoid having `GET /documents/{id}` implicitly restore records, or using `DELETE` for actions lacking deletion semantics.

## 4. Resource lifecycle and state transitions

A reference model:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create document
    ACTIVE --> DELETED: Authorized DELETE
    DELETED --> ACTIVE: Restore within retention window
    DELETED --> PURGE_PENDING: Window expired or purge command
    PURGE_PENDING --> PURGED: Scoped data deletion completed
    PURGE_PENDING --> PURGE_FAILED: Error requiring handling
    PURGE_FAILED --> PURGE_PENDING: Controlled retry
    PURGED --> [*]
```

| State | Shown in default listings? | Normal GET | Restorable? | Notes |
|---|---|---|---|---|
| `ACTIVE` | Yes | 200 if authorized | Not needed | Editable per policy. |
| `DELETED` | No | E.g., 404 | Yes, within restore window | Data retained for recovery; trash has its own contract. |
| `PURGE_PENDING` | No | 404 | Usually no; define purge cancellation policy | Worker cleaning dependencies; tracks job status. |
| `PURGE_FAILED` | No | 404 | Per operational runbook | Needs alerting; never tell users "permanently deleted" before completion. |
| `PURGED` | No | 404 or conditional 410 | No | May retain only minimal audit metadata per policy. |

You do not necessarily keep `PURGED` rows in the operational table; a deletion-job or tombstone metadata store can serve as an independent tracking source. If retaining permanent metadata containing personal info, reassess privacy policies.

### 4.1. Completion timing must be unambiguous

Suppose synchronous `DELETE` writes `deleted_at` and emits an event to purge the search index. If `GET` against the primary database returns 404 while search queries still return the document for a few seconds, the API exhibits **cross-representation synchronization lag**. The contract must state whether the system enforces access checks at search-read time.

A safe design typically:

- Blocks access to source content immediately once the deletion flag commits.
- Applies status and authorization filters at **every read point**, including search, caches, and exports.
- Uses events and jobs to clean indices, thumbnails, caches, and partners, with retries, idempotency, and backlog monitoring.
- Clearly publishes which parts are immediately consistent and which are eventually consistent.

Deleting only from the database while leaving the file downloadable via an old URL does not fulfill an access-protection deletion contract.

## 5. Choosing the right status code for DELETE

| Scenario | Usually appropriate code | Required response details |
|---|---|---|
| Synchronous delete succeeds, no representation needed | **`204 No Content`** | No body. |
| Delete succeeds and returns resource/operation state | **`200 OK`** | Meaningful representation, e.g., new state. |
| Accepted for asynchronous processing | **`202 Accepted`** | Describes tracking status/URI if available; does not guarantee completion. |
| Missing valid token for protected resource | **`401 Unauthorized`** | Appropriate `WWW-Authenticate` challenge. |
| Authenticated, lacks delete permission | **`403 Forbidden`** | Does not delete; leaks no sensitive details. |
| Absent or unwilling to disclose resource to actor | **`404 Not Found`** | Writes/changes nothing; consistent contract. |
| Want to announce resource was permanently removed | **`410 Gone`** | Use only when absence is **known** and intended to be disclosed; not mandatory for soft/hard delete. |
| Delete blocked by dependencies/business rules or legal hold | **`409 Conflict`** | State actionable condition if permitted to disclose. |
| `If-Match` no longer matches current representation | **`412 Precondition Failed`** | Protects against acting on stale versions. |
| API requires preconditions before editing/deleting | **`428 Precondition Required`** | Explains `If-Match` or equivalent precondition requirement. |
| Rate limit exceeded | **`429 Too Many Requests`** | May include `Retry-After` per policy. |
| Cleanup/storage system unavailable | `503` or appropriate 5xx | Never report success if the request was not reliably persisted. |

There is no special "soft delete" code in HTTP. **`204` does not mean hard delete**, just as **`202` does not automatically mean soft delete**. Codes represent request-processing results, while deletion mechanisms and recovery history are defined by the resource contract.

### 5.1. When DELETE is repeated

Suppose a client sends:

```http
DELETE /api/v1/documents/doc-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
```

First call may return `204`. Second call:

- **`204` again:** appropriate if the API means "ensure the resource is no longer active" and the actor still has permission; causes no extra business side effects.
- **`404`:** also appropriate if the server indicates there is no longer an active resource at the URI; intended-effect idempotency still holds.
- **`410`:** appropriate only if intending to publish that the resource is known to be gone under disclosure policy.
- **`202`:** reasonable when a cleanup job is still running, though it should return the same operation or current progress rather than spawning a new job each time.

Key point: **idempotency does not require identical responses**. An API returning 204 then 404 can still be idempotent; an API returning 202 both times while spawning two side-effecting jobs violates business-layer idempotency.

### 5.2. 410 Gone is not "the hard-delete status code"

`410` communicates that access to the target resource is no longer available at the origin server and that this condition **appears permanent**, if known by the server. If permanence is unknown, `404` remains appropriate. `410` can also reveal that a URI once existed; for user/tenant resources, weigh existence-hiding policies before using it.

Do not invent a rule "soft delete returns 404, hard delete returns 410" as if HTTP required it. Products may use 404 for both while trash metadata or admin APIs handle history.

## 6. Idempotency, concurrency, and If-Match preconditions

### 6.1. Why idempotency matters on network drops

A client sends `DELETE`, the server deletes successfully, yet the connection drops before the client receives the response. Unsure whether the command succeeded, the client resends it. The server must handle this so the **final state stays deleted**, without issuing two cancellation fee invoices, two emails, or overlapping cleanup jobs.

You can use the resource identifier plus deletion state as a natural deduplication guard. For asynchronous processing, store a single unique `deletionJobId` per resource/phase request with a unique constraint handled atomically in a transaction. If the domain also requires `Idempotency-Key`, specify key scope, retention window, mismatched-payload behavior, and race handling; the header **does not create idempotency on its own**.

### 6.2. What if the resource was edited between viewing and deleting?

A user opens `doc-123` at version 7. Meanwhile, someone else updates its contents to version 8. Deleting unconditionally could wipe out someone else's recent edit.

Use a **conditional request** with `If-Match`:

```http
DELETE /api/v1/documents/doc-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
If-Match: "v7"
```

If the current version is already `"v8"`, the server can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/stale-document",
  "title": "Document was modified",
  "status": 412,
  "detail": "Reload the document before deleting it."
}
```

If the product **mandates** preconditions on all deletes, return `428 Precondition Required` when `If-Match` is omitted. Under concurrent writes, bind ETag validation to the atomic update or a properly locked transaction; never check version in a read step and delete in an unprotected write step.

Note on combining preconditions and idempotency: if a command already succeeded and the client retries with the old `If-Match`, the server must honor published conditional-request rules. Returning `412` when a condition no longer matches does not break method idempotency. Clients must distinguish "precondition changed" from "delete not executed" by querying status via permitted paths or operation IDs as needed.

### 6.3. Races among deletion, restoration, and purge

State transitions must be guarded at storage level:

- Two concurrent delete requests: only one transitions ACTIVE → DELETED; the other emits no second deletion event.
- Restore racing with purge: use version/row locks or atomic compare-and-set; once past the point of no return, restore must be explicitly rejected.
- Edit racing with delete: UPDATE must check `deleted_at IS NULL` and version; never "resurrect" a deleted document by saving a stale update.
- Repeated purge job runs: execute file, index, queue, and metadata cleanup idempotently with checkpoints to resume after failures.

## 7. Designing soft-delete data structures

A straightforward PostgreSQL table can store:

```sql
CREATE TABLE documents (
    id           uuid PRIMARY KEY,
    tenant_id    uuid NOT NULL,
    folder_id    uuid NOT NULL,
    name         text NOT NULL,
    content_ref  text NOT NULL,
    version      bigint NOT NULL DEFAULT 1,
    deleted_at   timestamptz,
    deleted_by   uuid,
    purge_after  timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (
        (deleted_at IS NULL AND purge_after IS NULL)
        OR (deleted_at IS NOT NULL AND purge_after IS NOT NULL)
    )
);

CREATE INDEX idx_documents_active_tenant
    ON documents (tenant_id, folder_id, id)
    WHERE deleted_at IS NULL;
```

This is an **illustrative schema**, not a full production migration. `deleted_at` is when the system recorded soft deletion; `deleted_by` is the verified actor; `purge_after` marks eligibility for purging, not a guarantee that bytes disappear from every system at that exact timestamp. Data under legal hold, special retention, or regulatory dependencies requires approval workflows before purging.

### 7.1. Queries must filter state and tenant properly

A classic mistake is forgetting the soft-delete filter:

```sql
-- Wrong for listing active documents:
SELECT id, name FROM documents WHERE tenant_id = :tenant_id;

-- Correct for active listing, with tenant from verified context:
SELECT id, name
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND deleted_at IS NULL
ORDER BY id
LIMIT :limit;
```

Search, analytics, batch jobs, caches, exports, and legacy APIs must enforce the same visibility policy. A query filtering tenant properly while forgetting `deleted_at` still leaks documents users thought were deleted.

### 7.2. Handling uniqueness on deletion and restoration

Suppose document names must be unique within a folder. If `Q1 Report` is soft-deleted, a new document with the same name is created, and then the old document is restored, the system hits a **name collision**.

Two common policies:

1. **Reserve the name during the trash window:** the unique constraint includes deleted records, preventing creation of a new same-named document until permanent purge or renaming the old one.
2. **Allow name reuse after deletion:** a partial unique index covers only active records; restore must check for conflicts and potentially require renaming before completion.

PostgreSQL example for the second approach:

```sql
CREATE UNIQUE INDEX uq_active_document_name
ON documents (tenant_id, folder_id, name)
WHERE deleted_at IS NULL;
```

Never auto-resurrect with an already taken name or overwrite the newer document. Return `409 Conflict` with a clear message or offer a rename workflow. Restoring folder relationships, sharing permissions, and links to other documents requires similar rules.

### 7.3. Soft delete does not exempt sensitive-data governance

Soft-deleted data still exists and can be read via privileged queries, logs, backups, or operations staff. Apply encryption, strict access controls, retention windows, export/restore rules, and audit policies. Never claim data is "permanently deleted" simply because `deleted_at` is non-`NULL`.

## 8. Designing atomic and safe deletion operations

Recommended flow for `DELETE /documents/{id}`:

```mermaid
flowchart TD
    A[DELETE document] --> B{Valid token / session?}
    B -- No --> R401[401 + WWW-Authenticate]
    B -- Yes --> C{Tenant and resource permissions?}
    C -- No --> R403[403 / 404 per policy]
    C -- Yes --> D{Valid If-Match / version?}
    D -- No --> R412[412 or 428 if condition missing]
    D -- Yes --> E{Under legal hold / business lock?}
    E -- Yes --> R409[409 Conflict]
    E -- No --> F{Already DELETED?}
    F -- Yes --> R204[204 per idempotent contract]
    F -- No --> G[Save deleted_at and outbox in transaction]
    G --> R204
    G -. Post-commit event .-> H[Idempotent cleanup worker]
```

The diagram shows one sample policy; in production, resource, tenant, version checks, and state writes must preserve atomicity. If preconditions are optional and `If-Match` is omitted, skip that branch. In high-security environments, ensure the "already deleted" branch does not reveal another tenant's resource.

### 8.1. Conditional status-update SQL

Once the user is authenticated, trusted tenant obtained, and permissions verified, the app can run:

```sql
UPDATE documents
SET deleted_at  = now(),
    deleted_by  = :verified_actor_id,
    purge_after = now() + interval '30 days',
    updated_at  = now(),
    version     = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND deleted_at IS NULL
  AND version = :expected_version
RETURNING id, version, deleted_at;
```

If 0 rows return, **you cannot immediately tell** why: missing resource, wrong tenant, already deleted, or version mismatch. To return `204`/`404`/`412` accurately, use a race-safe read/lock and permission check. A `SELECT ... FOR UPDATE` inside a transaction, checking policies, and then updating is a clean starting pattern.

### 8.2. Recording events via transactional outbox

Avoid committing deletion to the database and publishing a message directly without failure recovery. For example, crashing right after committing soft delete and before publishing `document.deleted` leaves the DB hiding the document while the search index and auxiliary objects remain uncleaned.

**Transactional outbox** persists both the state change and the intended event in **the same database transaction**. A worker polls/reads the outbox, dispatches events, retries safely, and records delivery status. Consumers must tolerate redelivery since event transport frequently permits duplicates.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Document API
    participant DB as Database
    participant O as Outbox publisher
    participant W as Cleanup worker
    C->>API: DELETE /documents/doc-123
    API->>API: Authenticate and authorize
    API->>DB: Transaction: mark deleted + insert outbox
    DB-->>API: Commit
    API-->>C: 204 No Content
    O->>DB: Read unpublished outbox
    DB-->>O: document.deleted
    O->>W: Event with eventId, documentId, tenantId
    W->>W: Clean index/cache, check eventId/idempotency
    W-->>O: Complete or retryable
```

Include only necessary fields in events; `tenantId` in events must come from verified data. Never treat raw client-supplied values as authoritative permissions.

## 9. Java/Spring Boot example: contractual soft delete

The example uses Spring Boot 3, Spring Web, and transaction management. Abstractions `DocumentRepository`, `DocumentPolicy`, `TenantContextResolver`, and `OutboxRepository` are **application components to implement**; the code focuses on where authorization checks and transaction boundaries belong.

### 9.1. Controller handling DELETE

```java
import java.util.UUID;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {
    private final DocumentLifecycleService lifecycle;

    public DocumentController(DocumentLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteDocument(
            @PathVariable UUID id,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            Authentication authentication) {
        if (ifMatch == null) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED, "If-Match is required");
        }
        lifecycle.softDelete(id, ifMatch, authentication);
        return ResponseEntity.noContent().build();
    }
}
```

### 9.2. Service enforcing tenant checks and transactions

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DocumentLifecycleService {
    private final DocumentRepository repository;
    private final DocumentPolicy policy;
    private final TenantContextResolver tenantResolver;
    private final OutboxRepository outbox;

    public DocumentLifecycleService(
            DocumentRepository repository,
            DocumentPolicy policy,
            TenantContextResolver tenantResolver,
            OutboxRepository outbox) {
        this.repository = repository;
        this.policy = policy;
        this.tenantResolver = tenantResolver;
        this.outbox = outbox;
    }

    @Transactional
    public void softDelete(
            UUID documentId, String ifMatch, Authentication authentication) {
        // Tenant context is resolved from verified session and membership.
        UUID tenantId = tenantResolver.requireActiveTenant(authentication);

        // Query includes deleted records to handle repeated DELETEs.
        // Repository must lock the row in the transaction and scope by tenant.
        Document document = repository
            .findIncludingDeletedForUpdate(tenantId, documentId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        // Resource-level authorization, not merely API Gateway role checks.
        policy.requireDeletePermission(authentication, document);

        // Example accepts only a strong ETag formatted as "v<version>".
        String currentEtag = "\"v" + document.getVersion() + "\"";
        if (!currentEtag.equals(ifMatch)) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED, "Document version changed");
        }

        if (document.isDeleted()) {
            return; // Do not write a second deletion event.
        }
        if (document.isUnderLegalHold()) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Deletion is currently restricted");
        }

        Instant now = Instant.now();
        document.markDeleted(now, now.plus(30, ChronoUnit.DAYS),
            authentication.getName());
        repository.save(document);

        // Saved in the same transaction; a separate publisher processes post-commit.
        outbox.appendDocumentDeleted(
            UUID.randomUUID(), tenantId, documentId, now);
    }
}
```

**Example assumptions:** the endpoint is secured by Spring Security so `Authentication` is already valid; the repository provides proper locking; policy enforces the 403/404 model; `markDeleted` saves needed fields; outbox and document share a transactional resource. This is an **architectural template**, not a standalone compilable app. A production system requires token validators/audience checks, actor identity mapping, migrations, lock strategies, unified time sources, and Problem Details exception mapping.

For brevity, the snippet accepts only **a single strong ETag** formatted `"v<version>"` issued by this server. Full `If-Match` support must parse HTTP entity-tag lists and `*`, without naively concatenating versions from requests; ETags must mirror the representation version served by GET. Checking versions inside a transaction must pair with row locking or optimistic locking to close races. When DELETE already succeeded and a client retries with a stale ETag, returning 412 can be the right conditional outcome even though deletion remains idempotent.

### 9.3. Avoiding "default hide" filters that break restoration

ORMs let you configure global filters excluding records with `deleted_at`. Verify they apply consistently across normal queries, associations, joins, batch operations, and native SQL. Trash/restore paths must have a dedicated way to query deleted records **with explicit permission checks**. When global filters baffle developers trying to see why restore cannot find documents, people tend to bypass controls via privileged DB roles and undermine tenant isolation.

## 10. Restoring deleted resources

Restoration is not an automatic effect of HTTP DELETE. It is a **separate business capability** requiring defined permissions, windows, states, and errors:

```http
POST /api/v1/trash/documents/doc-123/restorations HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Length: 0
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "doc-123",
  "status": "ACTIVE",
  "version": 9
}
```

Because `POST` is not inherently idempotent under HTTP, if clients retry after network drops, define the repeat contract: return the already ACTIVE document state without repeating side effects, or use an operation ID / idempotency key. Restoration must check:

- **Permissions:** caller belongs to the right tenant and holds restore permission, which may differ from delete permission.
- **Timing:** within the restore window; if purging or already purged, reject per contract.
- **Relationships:** parent folder still exists, sharing links remain valid, attachments and metadata are intact.
- **Conflicts:** name or unique key was reused; return 409 and offer a resolution path.
- **Security:** do not automatically re-enable revoked shares or disabled integration keys.
- **Consistency:** search index/cache must refresh, and restore events must be handled idempotently.

If restoration takes significant time, return `202 Accepted` with a dedicated operation resource.

## 11. Hard delete: not just DELETE FROM the main table

A single document may live across multiple storage tiers:

```mermaid
flowchart LR
    A[Document DB] --> I[Search index]
    A --> O[Object storage: files, thumbnails]
    A --> C[Cache / CDN]
    A --> E[Events / analytics / exports]
    A --> B[Replicas / backups]
    P[Purging workflow] -. Clean / retain policy .-> A
    P -. Clean .-> I
    P -. Clean .-> O
    P -. Invalidate .-> C
    P -. Clean per scope .-> E
    P -. Retention / separate process .-> B
```

**Hard-deleting from the primary operational DB does not mean every copy ever created is gone.** Copies may reside in replicas, object storage, logs, snapshots, backups, analytics stores, and third parties. Define clearly:

| Component | Recommended handling | Limitations |
|---|---|---|
| Operational database | Delete row or run controlled cascade; protect referential integrity. | `ON DELETE CASCADE` can wipe more than intended; verify dependencies. |
| Object storage | Delete objects, versions/thumbnails per lifecycle; verify versioning rules. | Deleting the current version does not necessarily remove older object versions. |
| Cache/CDN | Invalidate related keys and paths; block repopulation from stale sources. | Propagation can lag; restrict access immediately. |
| Search/analytics | Clean indices and exported data within scope; track jobs and retries. | Some stores are append-only or governed by separate retention. |
| Events, logs, audits | Minimize personal data; apply retention and erasure/anonymization policies. | Do not arbitrarily destroy audit logs required by compliance retention. |
| Replicas | Deletions normally replicate via storage replication. | Does not replace historical backup management. |
| Backups | Retention windows, restore procedures, preventing reappearance of purged data on restore. | Cannot promise immediate erasure from immutable backups if retention forbids it. |
| Integration partners | Send deletion/revocation requests per contract and record outcomes. | Cannot guarantee third-party execution solely from your API's HTTP 204. |

### 11.1. Right to erasure, retention, and legal hold

Data erasure requests and retention duties depend on data categories, contracts, and applicable regulations. When implementing:

1. Classify data by purpose and approved retention schedules.
2. Distinguish "no longer accessible via API" from "erasure completed across the organization's committed scope."
3. Document exceptions such as regulatory retention, disputes, or audit obligations; store only the minimum necessary and restrict access.
4. Address immutable backups: if backups cannot be mutated, define retention, restrict restore permissions, and re-apply deletion logs after any restore.
5. Keep proof of execution, timestamps, affected systems, and outcomes while avoiding excessive personal data in audit records.

**Never claim "permanently deleted across all systems" after merely deleting a row from the primary database.** Specific legal or privacy commitments must be evaluated alongside data-governance teams.

### 11.2. Why hard delete requires a workflow

Deleting from one table can be a single transaction; deleting across database + object storage + search + analytics + partners lacks a cross-system ACID transaction. Typically you need a workflow with idempotent steps, retries, checkpoints, dead-letter/error states, and a reconciler to catch stragglers. Return `202` to clients and expose job status. Marking a job `COMPLETED` must rest on **explicitly verified completion criteria**, not merely sending a message.

## 12. Caching, search, and pagination after deletion

Read contracts must reflect deletion effects cleanly:

- **Resource GET:** return 404/410 per policy once soft-delete state is durable; caches must never serve stale representations across authorization boundaries.
- **Collection GET:** exclude deleted items by default; provide dedicated trash views and filters for authorized roles.
- **Pagination:** when a client paginates with a cursor, mid-pagination deletions can alter visible counts. Prefer stable cursors on sort keys, accept shifting counts, and do not promise snapshot consistency without an explicit snapshot mechanism.
- **ETag:** resource representations change or disappear on delete; stale cache validators must never let GET serve deleted contents.
- **CDN and search indices:** combine invalidation with serving-time permission checks so stale async cleanup pipelines never leak old data.
- **Search counts/facets:** apply status and permission filters to result counts too, not only document bodies.

Under HTTP, a successful DELETE causes caches along the request path to invalidate stored responses for the target URI, yet that **does not guarantee** every CDN, application cache, search index, and browser along other paths updates immediately. Implement proactive invalidation and monitored TTL/lag bounds.

## 13. Authorization and avoiding resource existence disclosure

Deletion is sensitive because data loss can be irreversible:

1. **Authentication:** verify tokens/sessions and workload identities; if valid credentials are missing, return 401 with an appropriate `WWW-Authenticate`.
2. **Authorization:** verify the actor holds `documents:delete`, tenant membership, ownership, and resource policies. `documents:read` must not imply delete permission.
3. **Bulk delete scope:** verify permissions on **every individual resource** or a tightly tenant-scoped set; never let a body `tenantId` dictate scope.
4. **Unauthorized resources:** 403 or 404 per hiding policy; stay consistent with GET/list/search; never disclose that another tenant's document was deleted.
5. **Restore and purge:** require separate permissions, MFA/approvals for purge, and actor/purpose auditing. Never allow read-only API keys to purge.
6. **Rate limiting and abuse detection:** detect abnormal mass deletions, cap concurrency, and support emergency permission revocation.
7. **Scoped auditing:** log who acted, allowed resource/tenant IDs, timestamp, outcome, and correlation ID; never log tokens, sensitive content, or secrets.

### 13.1. Never use 404 as a substitute for authorization

Suppose `DELETE /documents/doc-of-tenant-B` is called using tenant A's token. A buggy app might try to "hide" existence by returning 404 yet still delete the record if the repository queried by ID before checking tenant. That is a severe bug. Always **verify authorization before mutating data**, or bind mutations to verified tenant/actor predicates and handle results safely.

## 14. Representing errors with Problem Details

Use `application/problem+json` per RFC 9457 for consistent error formatting. Example of a document under legal hold:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/document-locked",
  "title": "Document cannot be deleted",
  "status": 409,
  "detail": "The document is currently protected by a retention rule.",
  "code": "DOCUMENT_LOCKED"
}
```

Principles:

- Use HTTP statuses matching the root cause; if `status` appears in the body, it must match the HTTP status.
- `type` identifies a stable error type; `code` is an optional application extension, not required by RFC.
- Messages sent to clients contain only details the actor is allowed to see; never leak other tenant names, internal policies, or storage locations.
- Never collapse all delete failures into `500`; never return `204` before the deletion-state transaction commits.
- If the API relies on ETags, document `412`, `428`, and how clients reload current representations.

## 15. Describing DELETE, restore, and purge with OpenAPI

The OpenAPI 3.1 example below covers the core contract. In production projects, add full document schemas, request/response examples, pagination parameters, error policies, and authorization details:

```yaml
openapi: 3.1.0
info:
  title: Document Lifecycle API
  version: 1.0.0
paths:
  /api/v1/documents/{id}:
    delete:
      summary: Soft-delete a document
      description: >
        Makes the document unavailable from normal read/list endpoints.
        An authorized user may restore it during the retention period.
        This operation does not promise immediate physical data removal.
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
          description: ETag of the document representation
      responses:
        "204":
          description: Document soft-deleted; no response content
        "401":
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Caller lacks permission to delete
        "404":
          description: Document absent or hidden by access policy
        "409":
          description: Document cannot be deleted in current business state
        "412":
          description: If-Match precondition failed
        "428":
          description: If-Match header is required
  /api/v1/trash/documents/{id}/restorations:
    post:
      summary: Restore a soft-deleted document
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Document restored
        "403":
          description: Caller lacks permission to restore
        "404":
          description: No restorable document found
        "409":
          description: Restore conflicts with another active document or purge
  /api/v1/trash/documents/{id}:
    delete:
      summary: Request permanent deletion
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "202":
          description: Purge job accepted; processing may not be complete
          headers:
            Location:
              schema:
                type: string
              description: URI of the deletion job
        "403":
          description: Caller lacks permission to purge
        "404":
          description: Document absent or hidden by access policy
        "409":
          description: Purge currently blocked by retention/legal hold
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

**Consistency note:** the OpenAPI example **requires `If-Match`** just like the Spring controller; missing header returns 428, mismatched version returns 412. The sample code handles only simple ETag syntax; if implementing full HTTP ETag syntax or switching to a policy that does not require `If-Match`, update code, tests, and specification together. Never publish a contract contradicting actual runtime behavior.

If purge is asynchronous, also document `GET /deletion-jobs/{id}`, job statuses, tracking permissions, and `COMPLETED` criteria. Status `202` does not guarantee data was permanently erased by response time.

## 16. Testing the API: statuses and data consequences

### 16.1. Core test matrix

| Code | Scenario | Expected outcome |
|---|---|---|
| DEL-01 | Owner deletes ACTIVE document with current ETag | 204; record marked DELETED; GET/list no longer return data. |
| DEL-02 | Repeated DELETE without precondition under supported contract | Consistent 204 or 404; creates no duplicate events or side-effecting tasks. |
| DEL-03 | DELETE with stale ETag after document was edited | 412; record is not deleted. |
| DEL-04 | Missing `If-Match` when required by contract | 428; document remains ACTIVE. |
| DEL-05 | Actor without valid token | 401 + `WWW-Authenticate`; no data modified. |
| DEL-06 | Actor with valid token but missing permission | 403; no data modified. |
| DEL-07 | Tenant A actor sends DELETE for B's document | 403/404 per policy; B's data untouched, existence unrevealed. |
| DEL-08 | Document under retention/legal hold | 409; not flagged deleted, no purge job scheduled. |
| DEL-09 | Two competing DELETEs | One ACTIVE → DELETED transition; never two business side-effect events. |
| DEL-10 | Concurrent UPDATE and DELETE | Only valid transitions allowed; deleted record never resurrected. |
| RES-01 | Restore within window, authorized, no conflict | Document ACTIVE, accessible per policy, properly audited. |
| RES-02 | Restore hits name collision with newer document | 409; newer document not overwritten. |
| RES-03 | Restore after purge reached irreversible stage | Rejected per contract; no invalid state transition. |
| PUR-01 | Purge accepted while worker has not run yet | 202; job queryable and status reflects reality. |
| PUR-02 | Worker crashes mid-way then retries | Completes remaining steps without duplicate side effects. |
| PUR-03 | One auxiliary file/object fails to delete | Job not marked COMPLETED; retried/alerted. |
| DATA-01 | Search, cache, export after soft delete | Never leaks deleted document contents or cross-tenant data. |
| DATA-02 | Backup restored after purge | Workflow re-applies deletion list per policy; purged data never returns to API. |

Tests must assert **response status, headers, database state, events/outbox, caches/search, and authorization**. A test asserting only 204 without inspecting persisted state misses bugs where the server reported success without writing.

### 16.2. HTTP smoke test with curl

```bash
# Replace UUID and token with permitted test data.
curl -i -X DELETE \
  -H "Authorization: Bearer <access_token>" \
  -H 'If-Match: "v7"' \
  https://api.example.com/api/v1/documents/00000000-0000-4000-8000-000000000123

# Verify the resource disappeared from standard read APIs.
curl -i \
  -H "Authorization: Bearer <access_token>" \
  https://api.example.com/api/v1/documents/00000000-0000-4000-8000-000000000123
```

These URLs/tokens are illustrative. In real runs, avoid leaking tokens into shell history, shared logs, or CI output. On `204`, verify empty body and ensure content-type does not trick clients into parsing non-existent JSON.

### 16.3. Contract-oriented MockMvc example

Assuming a Spring Security application with configured endpoints and policies:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentDeletionApiTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousDeleteRequiresAuthentication() throws Exception {
        mvc.perform(delete("/api/v1/documents/{id}",
                "00000000-0000-4000-8000-000000000123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingDeleteAuthorityIsForbidden() throws Exception {
        mvc.perform(delete("/api/v1/documents/{id}",
                "00000000-0000-4000-8000-000000000123")
                    .with(jwt().authorities(
                        new org.springframework.security.core.authority
                            .SimpleGrantedAuthority("SCOPE_documents:read"))))
            .andExpect(status().isForbidden());
    }
}
```

This snippet **assumes** the security filter enforces `SCOPE_documents:delete` on the matching route. If filter/annotation protection is unconfigured, the second test will fail: that is a gap to fix, not a pre-guaranteed result. `jwt()` mocks an authentication context without validating real token signatures, issuers, or audiences. Separate integration tests are needed for real tokens as well as verifying DB/outbox changes when DELETE is accepted or denied.

## 17. Design exercise: Trash bin for a multi-tenant SaaS

### Prompt

A project management SaaS platform exposes `/workspaces/{workspaceId}/tasks/{taskId}`. Each task has comments, attachments, a search index entry, and audit activity. Product requirements:

- Members with `tasks:delete` can delete tasks, with a **14-day** restore window.
- Non-members of a workspace must never infer whether a task exists.
- After 14 days, the system starts purging data per policy; deleting files and search entries can take several minutes.
- Some tasks carry legal holds and must not be purged until the retention hold ends.
- Users operate on mobile networks and may resend DELETE after timeouts.
- Task names may duplicate, yet numeric task identifiers must never be reused within the same workspace.

**Practice tasks:**

1. Define states, retention windows, delete/restore/purge permissions, and `GET`/`DELETE` contracts.
2. Choose status codes for synchronous delete, async purge, missing token, insufficient permissions, cross-workspace task, legal hold, and wrong `If-Match`.
3. Design a schema storing `deleted_at`, `purge_after`, version, and tenant/workspace; write the active-task query filter.
4. Diagram the delete and event-emission flow ensuring duplicate file-deletion commands are never sent on client retries.
5. Design the restore API and cleanup workflows for files, search index, cache, and backups.
6. Write a minimal OpenAPI snippet and test matrix covering repeated deletes, concurrent updates, tenant isolation, and worker failures.

### Reference solution outline

A sound approach: `DELETE /workspaces/{workspaceId}/tasks/{taskId}` checks permissions and state, writes `DELETED`, and returns 204; normal `GET` returns 404; trash uses a separate URI with dedicated permissions; restore uses POST within 14 days; purge runs via scheduled job after expiration, holding records under legal hold in a compliant pending state. Delete/restore events go through a transactional outbox with idempotent, retryable consumers.

If a client sends the same DELETE twice, the net effect is one deleted task and at most one cleanup workflow for that deletion. Cross-workspace actors are rejected **before data mutation** with 404 per hiding policy. Never report purge complete until all committed targets are verified; backups apply retention and post-restore re-deletion workflows.

A strong design explicitly states **trade-offs**: soft delete enables undo at the cost of data-exposure surface and storage; hard delete reduces residual data while making recovery hard; async processing cuts HTTP latency while requiring job tracking, reconciliation, and operational overhead.

## 18. Anti-patterns to avoid

1. **Calling DELETE yet only hiding a button in the UI:** other APIs still read the document, with no defined lifecycle state.
2. **Using `GET /documents/{id}/delete`:** GET must be semantically safe; crawlers, prefetchers, or caches can trigger unintended deletions.
3. **Returning 204 before persisting deletion state:** clients assume success even if the database transaction later fails.
4. **Hard-deleting physically on every DELETE:** eliminates undo capability and may violate business retention rules.
5. **Treating soft delete as fulfilling all data-erasure obligations:** rows, files, logs, and backups still exist.
6. **Forgetting `deleted_at` filters in secondary queries:** search, exports, or caches leak deleted documents.
7. **Spawning infinite new jobs on retries:** client timeouts trigger duplicate deletions, extra cost, and duplicate events.
8. **Tying status codes to storage mechanics:** there is no HTTP rule saying "204 = hard delete, 202 = soft delete."
9. **Restoring without checking uniqueness, permissions, and dependencies:** accidentally overwrites newer data or revives revoked access.
10. **Marking purge complete right after publishing a message:** fails to detect remaining files, replicas, or search entries.
11. **Using one admin role for all deletions:** violates least privilege, fails to separate delete/restore/purge, and weakens tenant isolation.
12. **Skipping concurrent DELETE vs. UPDATE tests:** stale writes can resurrect deleted records or corrupt audit trails.

## 19. Pre-release checklist

- [ ] API documentation clearly defines soft delete, hard delete, hidden/archived states, completion timing, and recoverability.
- [ ] `DELETE` behaves consistently, preserving intended-effect idempotency with zero duplicate business side effects on retries.
- [ ] API selects 200/202/204, 401/403/404/410, 409/412/428 appropriately; `204` has no body.
- [ ] Every delete/restore/purge checks authentication, authorization, and tenant boundaries before altering data.
- [ ] If using `If-Match`, ETag/version is verified atomically with writes and OpenAPI matches implementation.
- [ ] Schemas, indices, uniqueness constraints, and all GET/list/search/cache/export queries respect deletion state and permissions.
- [ ] Restore has its own API, permission checks, window, conflict handling, and tests.
- [ ] Purge covers retention, legal hold, verifiable completion, retries/idempotency, and failed-job alerting.
- [ ] All auxiliary data stores (files, search indices, caches, analytics, backups, partners) have scoped handling policies.
- [ ] Retries after timeout, concurrent requests, restore races, and worker failures are tested.
- [ ] Problem Details and OpenAPI clearly express errors, preconditions, security, and async states.
- [ ] Minimal audit logging, traceability, privacy controls, and accidental-deletion recovery plans exist.

## 20. Standards references

- **RFC 9110 — HTTP Semantics:** DELETE, idempotency, codes 202/204/404/410/409/412, and conditional requests. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9111 — HTTP Caching:** caching rules and effects of state-changing requests. https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 6585 — Additional HTTP Status Codes:** 428 Precondition Required and 429 Too Many Requests. https://www.rfc-editor.org/rfc/rfc6585.html
- **RFC 9457 — Problem Details for HTTP APIs:** structured error responses with `application/problem+json`. https://www.rfc-editor.org/rfc/rfc9457.html
- **OpenAPI Specification 3.1:** documenting resource operations, security schemes, parameters, and responses. https://spec.openapis.org/oas/v3.1.0

**Key takeaway:** `DELETE` expresses **the intent to remove a resource at a URI under the HTTP contract**; it does not directly dictate physical erasure mechanics. A well-designed API states clearly when a resource disappears, whether it can be restored, when purges finish, how permissions/tenants are protected, and how retries, errors, and secondary copies are handled. Testing deletion effects across both the API and all linked data stores proves the contract holds.
