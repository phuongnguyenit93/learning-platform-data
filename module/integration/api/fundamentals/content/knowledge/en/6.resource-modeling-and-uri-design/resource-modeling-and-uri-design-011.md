# Distinguishing Hard Delete, Soft Delete, Archiving, and Time-to-Live

In a resource-management API, "delete" does not necessarily mean data vanishes immediately from everywhere. A record may be **hidden from active screens**, **moved to an archive store**, **expired**, or **physically removed** via a separate process. Without clearly documenting these possibilities, consumers might misinterpret a `204 No Content` response as "every copy has been destroyed", or interpret `404 Not Found` as "the object never existed".

This lesson belongs to the **Resource Modeling and URI Design** chapter in the **INTEGRATION_API_FUNDAMENTALS** module. The focus is turning resource lifecycles into a **predictable and testable API contract**, spanning URIs, HTTP methods, and responses through security, consistency, retention windows, recoverability, performance, and cross-system compatibility.

End-to-end example: a sales system creates **order reconciliation records** on a document service:

```text
GET https://api.docs.example/v1/reconciliation-documents/doc_7824
```

Resource `doc_7824` may be in active use, archived for lookup, marked deleted, or purged per policy. URLs and values in this lesson are **illustrative**, not an existing live API; retention milestones are also design examples rather than universal legal mandates.

## 1. Four concepts that cannot be used interchangeably

| Concept | What happens in business terms | Does physical data remain? | Can it be read/restored? | Example |
| --- | --- | --- | --- | --- |
| **Hard delete / physical deletion** | Removes data from storage within a defined deletion scope. | Source data is removed; replicas, backups, caches, and logs require separate policy handling. | Usually unrecoverable via normal APIs; copies may persist under backup policies. | Permanently deleting documents past retention with no preservation obligations. |
| **Soft delete / logical deletion** | Records a "deleted" status or timestamp; prevents using the resource as active. | **Yes**, the record typically still exists. | Restorable **if the contract permits** and not yet purged. | User moves a record to "Trash". |
| **Archive** | Moves resource to a state or tier intended for reference/history, usually restricting edits. | **Yes**, possibly in a different store/tier. | Typically still readable with proper permissions; restoration to active depends on business rules. | Completed reconciliation record kept for lookup. |
| **Time-to-live (TTL / expiration)** | A **time-based rule** determining when a resource loses validity or becomes due for a state transition. | **Cannot be inferred** from TTL alone. | Depends on post-expiry behavior: block reads, archive, soft delete, purge... | Shopping cart expires after 30 minutes of inactivity. |

Two critical points:

1. **TTL is not a deletion type.** It is a temporal condition that can **trigger** soft delete, hard delete, archiving, or simply invalidate the resource.
2. **Archiving does not equal soft delete.** Archived resources typically carry historical value and dedicated lookup permissions; soft-deleted resources are treated as absent from normal workflows.

Implementations may use a `deletedAt` column, `status`, table migration, object storage tiering, or tombstone markers. **Internal storage details do not automatically determine HTTP semantics.** The provider must publish what consumers can observe.

## 2. Distinguishing business status, API accessibility, and storage presence

A resource exists across **multiple perspectives**:

- **Business status:** active, completed, archived, deleted, expired...
- **API accessibility:** can it be read, edited, found in lists, or restored?
- **Physical existence:** does the record remain in the database, object storage, indexes, replicas, or backups?
- **Retention rules:** until when must it be kept, when can it be purged, is there a *legal hold*?

For example, the same soft-deleted record might behave as:

```text
Business status:       deleted
Standard GET:          404 Not Found (per example contract)
Admin API GET:         200 OK + deletedAt (if authorized)
Source database:       record still present
Public search index:   removed from results
Backup:                retained per separate backup cycle
```

Thus, **"not found via API" does not prove data was physically deleted**. Conversely, data still residing in storage does not mean consumers are permitted to use it for active business flows.

## 3. Lifecycle modeling before URI design

Before deciding endpoints, work with business owners to define **states** and **valid transitions**. Example:

```mermaid
stateDiagram-v2
    [*] --> Active: Create record
    Active --> Archived: Complete reconciliation / archive
    Archived --> Active: Reopen (if permitted)
    Active --> SoftDeleted: DELETE (logical delete)
    Archived --> SoftDeleted: DELETE (logical delete)
    SoftDeleted --> Active: Restore original active state
    SoftDeleted --> Archived: Restore original archived state
    SoftDeleted --> Purged: Retention expired and purge permitted
    Purged --> [*]
```

The diagram is **one design choice**, not a mandatory lifecycle for all APIs. Another system might support only `Active → Purged`, or forbid returning archived records to active.

**TTL is not drawn as a fixed sequential state** because it can apply to any eligible state. An "at `expiresAt`" event may transition the resource to `SoftDeleted`, `Archived`, `Expired`, or trigger purge processing. The contract must choose and explicitly document the behavior.

### 3.1. Defining rules for each transition

| Transition | Preconditions | Observable effect | What must not be assumed |
| --- | --- | --- | --- |
| `Active → Archived` | Record completed, caller has permission | Absent from working lists; still readable in archive mode if permitted | Does not mean data was deleted |
| `Active/Archived → SoftDeleted` | Delete permission, not blocked by business rules | Removed from default lists; normal business operations blocked | Does not mean record vanished from database |
| `SoftDeleted → Active/Archived` | Not yet purged, restore permission, no constraint violations | Same ID becomes usable again in its determined state | Does not always restore to `Active` by default |
| `SoftDeleted → Purged` | Past purge eligibility date, no holds | Source data removed within purge scope; recovery restricted | Does not mean all backups/logs vanish instantaneously |

If a resource connects to other resources — e.g., a record holds attachment files or emitted events to ERP — specify **which relationships are affected**. Deleting a parent record **does not automatically force** deleting all child resources unless the contract specifies a cascade policy.

## 4. Hard delete: removing data is a scoped process

### 4.1. What does hard delete actually remove?

**Hard delete** removes data from a specific store, such as deleting table rows or objects. Yet traces of a record may still exist in:

- Replicated data copies.
- Search indexes or caches/CDNs.
- Backups and snapshots.
- Message queues, event logs, data warehouses, or other integrating systems.
- Logs and traces that captured sensitive fields.
- Special records retained under compliance obligations or operational policies.

Therefore, "permanently deleted" must be defined **by system scope, related copies, and completion SLA**. Never return `204` and advertise "wiped everywhere immediately" if backup cleanup or downstream propagation runs periodically.

### 4.2. When to choose hard delete?

Appropriate when data is no longer needed, has passed allowed retention limits, or deletion policies require removal from source stores. In systems with preservation obligations, purging may be **blocked** by *legal hold* status or retention rules; apply applicable organizational and legal policies rather than arbitrary TTLs.

If purging is time-consuming, execute it as a **stateful background job** rather than holding an HTTP connection open for minutes. When security-sensitive, do not expose a public purge API; internal admin systems or controlled lifecycle workers should perform it.

### 4.3. Impact of irreversible deletion

Once source data is removed without a valid restoration copy, it cannot be "restored" merely by setting `deletedAt` back to `null`. This is the fundamental difference between **restoring after soft delete** and **recovering from backup**. Backup recovery can also affect unrelated records, roll back newer data, and requires separate operational controls.

## 5. Soft delete: hiding resources while retaining data

### 5.1. Implementation and user-visible behavior

A common implementation:

```json
{
  "id": "doc_7824",
  "status": "deleted",
  "deletedAt": "2026-11-27T09:00:00Z",
  "deletedBy": "user_291",
  "previousStatus": "archived"
}
```

This is an **illustrative administrative representation**, not a mandatory public API schema. `deletedAt` indicates when deletion was marked; `deletedBy` requires access control; `previousStatus` enables restoring to a meaningful prior state.

From the consumer's perspective, the contract must specify:

- After deletion, what does `GET /v1/reconciliation-documents/doc_7824` return?
- Does the resource appear in `GET /v1/reconciliation-documents`?
- Which callers can view or restore deleted resources?
- How long is the restore window, and to which state does restore return the resource?
- Can a new resource be created with the same business code as a soft-deleted one?
- When concurrent `DELETE`/`restore` requests arrive, who wins and how are conflicts signaled?

If soft delete supports a "trash bin", default lists typically **exclude deleted records**. Admin access can use a separately authorized endpoint or filter like `?lifecycleStatus=deleted`. Never grant all callers read access to deleted details merely to support restoration.

### 5.2. Identifiers must remain stable

URI `/v1/reconciliation-documents/doc_7824` should stay tied to the same logical identifier across deletion and restoration. Soft-deleting and then reusing `doc_7824` for another record can make old links/bookmarks, logs, and events point to the wrong object. **Never reuse IDs without a published safety policy.**

A business code like `externalOrderId` may follow different rules from internal resource IDs. Whether a soft-deleted record continues occupying a uniqueness constraint must be specified: allowing immediate recreation can cause reconciliation confusion, whereas holding uniqueness forever can block valid workflows.

### 5.3. Soft delete does not satisfy every deletion requirement

If a user's goal is **erasing sensitive data**, merely flipping `status = deleted` while keeping database contents may fall short. Define retention policies, PII scrubbing/anonymization, purge windows, and downstream copy handling. Never equate "hidden in UI" with "no longer stored".

## 6. Archiving: keeping resources for historical reference

Archiving is a **business state or storage tier** typically for resources no longer active in daily workflows yet valuable for lookup.

Example finalized reconciliation record:

```json
{
  "id": "doc_7824",
  "lifecycleStatus": "archived",
  "archivedAt": "2026-11-27T08:30:00Z",
  "readOnly": true,
  "retentionUntil": "2027-11-27T08:30:00Z"
}
```

**`retentionUntil` here is merely an example.** For each data category, retention duration must follow applicable policies and needs.

### 6.1. Archive is not soft delete

| Criterion | Archived | Soft-deleted |
| --- | --- | --- |
| Intent | Retain historical record for lookup | Remove record from active flows, potentially allowing restore |
| Default search | Usually excluded from active lists; may have archive search mode | Usually hidden from all standard lists |
| Readability | Readable with appropriate permissions | Typically blocked publicly; admins may read |
| Editability | Usually read-only, or requires "reopening" | Typically non-editable until restored |
| Retention duration | Often long-term, depending on record type | Usually has a restore window followed by purge |
| Physical storage impact | May move to cheaper/slower tiers | Often just a flag in the same database |

Archived resources **do not necessarily move to another disk**. Some systems simply change status and filter; others migrate to object storage or cold tiers. Hence contracts should not promise active-tier latency if reading archived data requires hydration from slow storage.

### 6.2. Designing archive accessibility

Clearly specify one of these options:

- `GET /v1/reconciliation-documents/{id}` returns `200` for both active and archived, with `lifecycleStatus` in the body; archived records are read-only.
- Standard endpoints read active only; a dedicated archive API or authorized filter mode exists.
- Retrieval from cold storage takes time: return `202 Accepted` with a job resource for consumers to track instead of holding connections open until hydration completes.

No single option fits every system. What matters is that **consumers know the behavior upfront**, along with permissions and timing limits. Every change to a URI's read behavior requires a compatibility review.

## 7. Time-to-live: expiration differs from deletion

### 7.1. TTL and expiration timestamps

**TTL** (*time to live*) is typically a duration from an anchor point; **`expiresAt`** is the absolute timestamp when the resource becomes invalid. Example:

```json
{
  "id": "draft_1042",
  "createdAt": "2026-11-27T09:00:00Z",
  "expiresAt": "2026-11-27T09:30:00Z",
  "lifecycleStatus": "active"
}
```

If the policy is "expires 30 minutes after creation", `expiresAt` is computed from `createdAt`. If the policy is "30 minutes after last use", each renewal may shift `expiresAt`. The contract must state **the anchor point**, whether operations extend expiration, timezone/precision, and exact boundary behavior at expiration.

**Reaching `expiresAt` does not mean the database purges at that exact millisecond.** Two mechanisms often coexist:

1. **Access-time validity check:** the API rejects using the resource immediately once expired by server clock.
2. **Background physical cleanup:** a scheduler/worker purges records later, subject to scan lag and operational retries.

Relying solely on scheduled cleanup without access-time validity checks can leave expired resources usable for an unintended window. If the business requires "unusable right at expiration", enforce it in the request path.

### 7.2. TTL is not synonymous with retention

| Time concept | Answers the question | Example |
| --- | --- | --- |
| `expiresAt` | Until when is the resource **valid for use**? | One-time download link expires after 15 minutes. |
| `deletedAt` | When was the resource **marked deleted**? | User deletes record at 09:00. |
| `archivedAt` | When did the resource move to **historical archive**? | Reconciliation finalized at 08:30. |
| `retentionUntil` | Before which timestamp **must data not be purged** per policy? | Records must be kept until the agreed milestone. |
| `purgeAfter` | From when is data **eligible for cleanup**, barring holds? | 30 days after `deletedAt`. |
| `purgedAt` | When did the purge job confirm **completion within published scope**? | Marked after cleaning source and responsible components. |

`retentionUntil` and `purgeAfter` are **design-defined business/operational metadata**, not standard HTTP headers. Combining short TTL with long retention means a resource can be **no longer usable yet still retained on record**. Under a *legal hold*, data may remain unpurgeable even past `purgeAfter`.

**Do not confuse resource TTL with cache TTL.** `Cache-Control: max-age=60` governs HTTP cache freshness of representations, not deleting the resource after 60 seconds. DNS TTLs, access token TTLs, and record lifecycles are separate mechanisms and cannot be inferred from one another.

### 7.3. Time policies need enforcement boundaries

An operationally sound contract might state:

> "Drafts expire at `expiresAt` and cannot be converted to orders after that timestamp. Cleanup jobs run periodically; physical removal completes within the agreed operational window, excluding records held by policy."

This statement **separates business validity from cleanup execution timing**. If making an SLA commitment on purge timing, back it with metrics, backlog monitoring, alerts, and handling when cleanup workers fail.

## 8. Designing URIs and HTTP for lifecycle behaviors

### 8.1. Deleting a resource with `DELETE`

Design example: the `DELETE` endpoint performs **soft delete only**, not purge.

```http
DELETE /v1/reconciliation-documents/doc_7824 HTTP/1.1
Host: api.docs.example
Authorization: Bearer <access-token>
If-Match: "doc-7824-v7"
```

If soft delete succeeds immediately without a body:

```http
HTTP/1.1 204 No Content
ETag: "doc-7824-v8"
```

`204 No Content` has no response body; it states only that the request succeeded under the corresponding response semantics. **Whether soft delete or hard delete occurred must be published in the contract**; it cannot be deduced from the `DELETE` method or `204` status.

Another design might return `200 OK` with a result representation. If deletion is asynchronous, `202 Accepted` is appropriate **when the request is accepted yet work has not finished**.

### 8.2. Archive and restore: state updates or operation actions?

Two reasonable API styles—pick consistently:

| Design style | Example | Considerations |
| --- | --- | --- |
| **Resource status update** | `PATCH /v1/reconciliation-documents/doc_7824` with `{"lifecycleStatus":"archived"}` | Must specify allowed target states, validation, permissions, and concurrency. |
| **Action/command endpoint** | `POST /v1/reconciliation-documents/doc_7824/archive` or `POST .../restore` | Suits transitions with rules, side effects, or approvals; requires retry/idempotency rules. |

No REST rule mandates archive must be `POST` or `PATCH`. What matters is **consistent resource and state-transition semantics**, without pushing DB column details into URIs like `/setDeletedFlagTrue`.

Example using JSON Merge Patch (when explicitly supported by the API):

```http
PATCH /v1/reconciliation-documents/doc_7824 HTTP/1.1
Host: api.docs.example
Content-Type: application/merge-patch+json
If-Match: "doc-7824-v7"

{"lifecycleStatus":"archived"}
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-7824-v8"

{
  "id": "doc_7824",
  "lifecycleStatus": "archived",
  "archivedAt": "2026-11-27T09:00:00Z",
  "readOnly": true
}
```

For restoring a soft-deleted resource, an example choice:

```http
POST /v1/reconciliation-documents/doc_7824/restore HTTP/1.1
Host: api.docs.example
Authorization: Bearer <access-token>
```

If supported, the response can return `200 OK` with the post-restore state; **explicitly specify whether restore returns to `active`, `archived`, or the saved pre-deletion state**. Once purged, logical restore APIs are no longer viable.

### 8.3. Resource URIs should remain stable

Transitioning from `active` to `archived` need not turn `/v1/reconciliation-documents/doc_7824` into a different URI. Keeping the URI stable while returning status in the representation lets clients, bookmarks, and reconciliation systems keep referencing the same object.

If designing a separate "archive store" with a different URI, publish **the relationship between old and new URIs**, redirects/links, and permission rules. Two different URLs **do not prove** they share identity. Never force clients to store IP addresses or physical cold-storage paths as record identifiers.

### 8.4. Read behavior for deleted resources

| Resource state | `GET /v1/reconciliation-documents/{id}` may return | What must be documented |
| --- | --- | --- |
| Active | `200 OK` with representation | Fields, ETag, permissions, caching |
| Archived | `200 OK` with `lifecycleStatus=archived` or accessed via dedicated archive endpoint | Readability, edit restrictions, retrieval latency |
| Soft-deleted | `404 Not Found` **or** `410 Gone` per policy | Whether existence is disclosed; how authorized callers restore |
| Purged | Usually `404`; sometimes `410` if tombstones remain and disclosure is desired | Whether tombstones exist; when removed; whether IDs are ever reused |
| Never existed | Usually `404 Not Found` | Do not force clients to distinguish from deleted if policy forbids disclosure |

`410 Gone` fits when the server **knows the resource is no longer available and that condition is considered permanent**; not every soft delete should return `410`, especially while restorable. `404` does not prove the resource never existed, and servers may intentionally avoid revealing existence of unauthorized resources.

### 8.5. Idempotency and state conflicts

Per HTTP semantics, `DELETE` is **idempotent in intended effect on server state**. A first delete may return `204` and a subsequent one `404` or `410` while still remaining idempotent: responses need not be identical. This differs from requiring "every successful retry must always return 204".

For `POST .../restore` or `POST .../archive`, explicitly specify whether repeated calls produce extra side effects, which error applies if already in the target state, and whether `Idempotency-Key` is supported. Never assume `POST` is safe to repeat blindly.

To prevent overwriting recently changed state, the API can use `ETag` and `If-Match`; an unmet precondition can return `412 Precondition Failed`. When a transition violates business rules — e.g., archiving a document locked for audit — `409 Conflict` with a clear error code can be used. If the API requires preconditions and the client omits them, `428 Precondition Required` may fit.

## 9. Asynchronous deletion and outcome reporting

Purging can be a multi-step process: updating sources, clearing indexes, cleaning replicas, emitting events, and awaiting downstream acknowledgments. Never hold requests open excessively or claim deletion finished when only a job was queued.

```mermaid
sequenceDiagram
    participant C as API Consumer / Admin
    participant A as Admin API
    participant Q as Purge Queue
    participant W as Worker
    participant S as Managed Data Stores
    C->>A: POST /v1/document-purge-jobs (doc_7824)
    A->>A: Authenticate, authorize, check retention/hold
    A->>Q: Persist purge request
    A-->>C: 202 Accepted + job Location
    W->>Q: Pick up job
    W->>S: Purge within defined scope
    S-->>W: Result
    W->>A: Update status completed / failed
    C->>A: GET /v1/document-purge-jobs/job_63
    A-->>C: 200 OK + job status
```

An illustrative admin API:

```http
POST /v1/document-purge-jobs HTTP/1.1
Host: api.docs.example
Authorization: Bearer <admin-token>
Content-Type: application/json
Idempotency-Key: purge-doc_7824-2026

{"documentId":"doc_7824","reason":"retention-complete"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/document-purge-jobs/job_63
Content-Type: application/json

{
  "jobId": "job_63",
  "status": "queued",
  "documentId": "doc_7824"
}
```

`202` means the request was **accepted for processing**, not that purging succeeded. The tracking endpoint must document states `queued`, `running`, `completed`, `failed`, partial failure handling, retryability, and what counts as finished.

Do not expose this capability to arbitrary users. Purge privileges must be separated from ordinary soft-delete permissions; retention and legal hold checks must run **before execution**.

## 10. Consistency, integrated systems, and replicated data

### 10.1. A lifecycle change may need to propagate elsewhere

```mermaid
flowchart TD
    A["Document API<br/>active / archived / deleted"]
    DB["Source database"]
    IDX["Search index"]
    E["Event / Outbox"]
    ERP["ERP / consumer system"]
    CACHE["Cache / CDN"]
    BACKUP["Backup / snapshot"]
    A --> DB
    A --> E
    E --> IDX
    E --> ERP
    A --> CACHE
    DB -. "Separate backup cycle" .-> BACKUP
```

When a document is soft-deleted, database queries may hide it while search indexes still return stale results for seconds. When archived, ERP may need to update status via events. When purged, backup copies may persist until backup retention expires. That is **cross-system consistency**, not just a successful `DELETE` statement.

An integration contract should answer:

- Which system is the **source of truth** for lifecycle status?
- Do consumers receive changes via request–response, polling, or events like `document.archived`, `document.deleted`, `document.purged`?
- Do events carry ID, timestamp, version, and fields needed for processing?
- If events arrive late, duplicated, or out of order, how do consumers tell which state is newer?
- When sync breaks, is there a lookup/reconciliation mechanism to recover?

Example event:

```json
{
  "eventId": "evt_4501",
  "type": "document.deleted",
  "occurredAt": "2026-11-27T09:05:00Z",
  "documentId": "doc_7824",
  "lifecycleVersion": 8,
  "deletionMode": "logical"
}
```

This event is illustrative; **`document.deleted` must specify logical vs. physical deletion**. If consumers infer "purged" from a generic `deleted` name, a downstream system might destroy data still needed for restoration workflows.

For asynchronous systems, transactional outbox or equivalent patterns help prevent updating the database without emitting events. Consumers should still deduplicate and check versions; **do not assume exactly-once delivery** simply because a broker is used.

### 10.2. Caching and search

Do not merely delete the database row: decide **how long search results and caches may continue holding hidden resources**. `Cache-Control` governs HTTP caching, not business purge deadlines; event-driven invalidation/eviction and permission checks on return may be necessary.

When a resource is soft-deleted yet still appears in search indexes, block access at the primary endpoint to avoid data leaks. Relying solely on "omitted from list queries" to protect deleted resources is insufficient.

### 10.3. Parent-child relationships and controlled retention

If record `doc_7824` contains attachment files, the API needs rules:

| Relationship | Questions to answer |
| --- | --- |
| Parent record soft-deleted | Are attachments still accessible via direct URI or must they be hidden? |
| Parent record archived | Do files move to read-only/cold storage simultaneously? |
| Parent record restored | Must files and access permissions be restored together? |
| Parent record purged | Are files, indexes, old versions, and replicas purged within the defined scope? |
| Record referenced by ERP | Which ID, tombstone, or status does ERP keep post-deletion? |

"Cascade delete" should never be an implicit assumption. If related records must be retained per policy, deleting children may be disallowed even when the parent is soft-deleted.

## 11. Security, retention, and access governance

### 11.1. Authorization by operation and state

Permission `document:delete` does not automatically imply `document:purge` or `document:restore`. An illustrative matrix:

| Role | Read active | Read archived | Soft delete | Restore | Purge |
| --- | --- | --- | --- | --- | --- |
| Business staff | Within scope | If granted | Per permissions and workflow | Per permissions | No |
| Auditor | Per authorization | Often needs read permission | Not by default | Not by default | No |
| Data admin | Within scope | Within scope | Per policy | Per policy | Only when eligible and approved |

The table is illustrative. The server must check **identity, tenant, resource scope, and state** on every request; never trust a client-supplied `X-Role: admin` header. For soft-deleted resources, return `403` or `404` per anti-disclosure policy; there is no universal rule requiring disclosing tombstones.

### 11.2. Retention and deletion requests can conflict

A record may have a user deletion request yet require temporary preservation due to legal holds, disputes, or safety policies. Conversely, an operationally expired record may still contain personal data requiring handling under data protection obligations. Consult actual policies and responsible stakeholders; **never assume soft delete or archiving alone satisfies deletion obligations**.

Track deletion processes sufficiently for verification, yet keep logs/audits free of unnecessary sensitive copies. If audit records must be retained, decouple them from payloads that may need deletion.

### 11.3. Protecting restoration rights

Restore is not simply "undo". Verify:

- Is the resource still within the allowed restore window?
- Does the caller have permissions for the tenant and current state?
- Is linked data still intact or partially purged?
- Has a new object claimed the old business code and caused a conflict?
- Does restoring emit events, refresh search indexes, and restore related access rights?

If conditions fail, return a clear business error code instead of silently restoring an incomplete resource.

## 12. Error and API response matrix

| Situation | An HTTP option | Semantics to publish |
| --- | --- | --- |
| Soft delete finishes immediately, no body | `204 No Content` | **Logical** deletion succeeded within committed transaction scope. |
| Purge request accepted for background run | `202 Accepted` | Job accepted, **does not confirm** physical removal finished. |
| Reading permitted active or archived resource | `200 OK` | Representation includes clear lifecycle status. |
| Resource hidden by permission / absent | `404 Not Found` | Does not necessarily mean it never existed. |
| Resource confirmed permanently unavailable | `410 Gone` | Use only when meaning fits and disclosure is permitted. |
| Caller lacks operation permission | `403 Forbidden` | No mutation performed; hiding policy may apply. |
| Transition violates business rules | `409 Conflict` | E.g., under legal hold or restore constraints unmet. |
| `If-Match` no longer matches ETag | `412 Precondition Failed` | Client acted on stale state. |
| API requires preconditions yet client omitted them | `428 Precondition Required` | Resend with valid precondition. |
| Invalid request data | `400` or `422` per contract | Schema/semantic error; no unintended state mutation. |

**Problem Details (RFC 9457)** can standardize error payloads:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.docs.example/problems/document-retention-hold",
  "title": "Cannot physically delete document",
  "status": 409,
  "detail": "Document is currently retained under retention policy.",
  "code": "RETENTION_HOLD"
}
```

`code` is an extension field defined by the **example API**. Avoid leaking internal security details or sensitive info in `detail`; consumers should rely on **stable error codes**, not parse localized message strings to decide retries or recovery actions.

## 13. Lifecycle contract design checklist

Before publishing `DELETE`, archive, restore, or TTL, check these questions:

1. **Business meaning:** is "delete" soft delete, hard delete, or revoking usage rights? Is "archive" still readable and searchable?
2. **States and transitions:** are there state diagrams, preconditions, side effects, restores, and terminal cases?
3. **Identity and URIs:** are IDs stable, protected against unsafe reuse, and referenceable after state transitions?
4. **HTTP:** are methods, statuses, `Location`, schemas, `404`/`410`, repeated `DELETE` behavior, and background responses defined?
5. **Concurrency:** are ETag/`If-Match` or other update controls used to prevent conflicts?
6. **Time:** do `expiresAt`, `deletedAt`, `retentionUntil`, `purgeAfter` have clear anchors, timezones, rules, and processing lags?
7. **Authorization:** who can read archived, view deleted, restore, or purge? Are tenants protected and existence hidden appropriately?
8. **Related data:** are policies defined for attachments, search indexes, caches, replication, backups, logs, and downstream systems?
9. **Reliability:** do background operations have IDs, statuses, retries, alerts, reconciliation, and completion verification?
10. **Compatibility:** do legacy consumers depend on `GET` returning `200` for archived, `404` formatting, or restore windows?

### 13.1. Scenario exercises

**Scenario 1:** Product requires "remove orders from screen immediately, yet allow recovery for 14 days".  
**Analysis:** fits soft delete, hidden from default queries, with an authorized restore endpoint and `purgeAfter` milestone (if policy allows). No immediate hard delete needed.

**Scenario 2:** Audit needs lookup access to finalized records for a specified period, while users must not edit them.  
**Analysis:** archive/read-only is a strong option; `retentionUntil` is set by policy, `GET` requires authorization, and archive latency is published. Archive does not mean purge.

**Scenario 3:** A document download link must expire after 15 minutes, while the underlying document remains intact.  
**Analysis:** TTL of **an access link/token** differs from the underlying document's lifecycle. Expiring the link should not hard-delete the document.

**Scenario 4:** An API returns `202` when deleting a record, yet the app immediately shows "Permanently deleted".  
**Analysis:** this is a false commitment. `202` means accepted only; track the job and report completion only within the system-confirmed scope.

**Scenario 5:** Client sends `DELETE` twice; first returns `204`, second returns `404`. Does that violate idempotency?  
**Analysis:** not necessarily. Idempotency means the **intended effect** of repeated operations equals one execution, not requiring identical statuses or bodies.

**Scenario 6:** A soft-deleted document is still accessible when calling its attachment file URI.  
**Analysis:** access-boundary flaw. Check parent permissions and state in the file API, and define cache/index handling; merely hiding the document from lists is insufficient.

## Summary

**Hard delete** removes data from stores within a deletion scope. **Soft delete** preserves records while marking them out of normal use. **Archiving** retains resources for historical or reference needs, typically with distinct read permissions and edit rules. **TTL/expiration** is a time-based validity rule that may trigger a lifecycle action without automatically equaling deletion or purge.

When designing HTTP APIs, define **states, stable URIs, transitions, methods, status codes, timing conditions, permissions, and completion proof** before implementation. That clarity turns resource lifecycles into a **compatible, secure, and reliable contract** between providers and integrating systems.
