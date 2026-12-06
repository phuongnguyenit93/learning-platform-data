# Bulk Operations and Partial Results

## 1. Lesson objectives and context

In the **INTEGRATION_API_REST** module, REST API design starts from resources and URIs, using appropriate HTTP methods, status codes, and clear data contracts. This **Resource Operations** chapter addresses scenarios where a client wants to execute **one operation across multiple resources** in a single submission and needs to know **which items succeeded and which failed**.

For example, an admin selects 30 documents to delete; 24 succeed, 3 are locked, 2 changed versions, and 1 is outside the caller's access scope. A generic "success" or "failure" response will not let the UI accurately determine the next step.

After this lesson, you will be able to:

- Distinguish **bulk requests** from single-resource actions, and **partial results** from whole-request errors.
- Choose **all-or-nothing** or **best-effort** models based on domain needs, transactional capabilities, and system constraints.
- Design endpoints, bodies, HTTP statuses, and predictable per-item result schemas.
- Explain why **200 OK**, **202 Accepted**, or **207 Multi-Status** appear across different bulk APIs, and avoid confusing **206 Partial Content** with batch partial success.
- Design **idempotency**, **retries**, and concurrency controls to avoid duplicate creation or accidental deletion.
- Enforce per-resource access permissions, enforce batch limits, observe performance, and control errors.
- Write an **OpenAPI** contract example and illustrative **Java/Spring** implementation.

**Practical deliverable:** a bulk-operation API contract including request schema, response schema, full examples, retry rules, error matrix, and test suite.

## 2. Why not simply call a single endpoint multiple times?

Clients can always fire individual requests:

~~~http
DELETE /api/v1/documents/d-101
DELETE /api/v1/documents/d-102
DELETE /api/v1/documents/d-103
~~~

That approach is straightforward and fits small counts or when clients need independent control over each call. However, it adds network round-trips, complicates load throttling, hinders progress tracking, and makes centralized reporting awkward when users select hundreds of items.

A **bulk operation** accepts a target list or controlled query and processes it under a unified contract. In return, the server must address issues single-resource operations do not face:

- If 1 item fails and 99 succeed, what is the HTTP status?
- If the request has duplicate IDs, does the server process them twice?
- If some items commit and then the client times out, what happens on retry?
- If the user can delete 99 items but not the 100th, is existence leaked?
- When should a shared DB transaction be used versus per-item transactions?
- If a job runs for several minutes, how do clients track progress, errors, and results?
- Must result ordering match request ordering?

A bulk API is **a business contract with multiple outcomes**, not merely a for-loop inside a controller.

## 3. Defining partial success and three outcome layers

A bulk operation can be evaluated at three distinct levels:

| Layer | Question | Example |
| --- | --- | --- |
| **Request** | Was the HTTP request valid and accepted/processed by the API? | Valid JSON schema, valid token, within limits |
| **Operation** | What is the state of the whole batch? | Accepted, running, completed, completed_with_errors, failed |
| **Item** | What outcome did a specific target reach? | Deleted, forbidden, not_found, version_conflict |

**Partial success** means at least one item reached its intended outcome and at least one did not, within an operation that produced evaluable results. Seeing HTTP 200 alone never proves all items succeeded.

Summary example:

| documentId | Item outcome | Reference status | Next action |
| --- | --- | --- | --- |
| d-101 | Deleted successfully | 204 | Update UI |
| d-102 | Document locked | 409 | Request unlock or notify |
| d-103 | ETag changed | 412 | Re-GET then decide |
| d-104 | Not found / hidden | 404 | Do not infer resource exists |
| d-105 | Deleted successfully | 204 | Update UI |

Inside a JSON response, an **item's status** is an application-defined contract value, commonly borrowing familiar HTTP codes for readability. It does not constitute five independent HTTP responses multiplexed inside one HTTP/TCP response.

## 4. Choosing execution semantics: all-or-nothing vs. best-effort

### 4.1. All-or-nothing

**All-or-nothing** requires every item to succeed or none to change. This fits domains where the batch forms a single integrity unit, such as transferring a group of records consistently.

For example: deleting three components of a configuration where removing only one leaves the system invalid.

To guarantee true atomicity, the operation normally must run inside **a single rollback-capable transaction** in one database management system. When spanning multiple databases or external services, you cannot simply put a transactional annotation on a controller and claim all-or-nothing.

~~~mermaid
flowchart TD
    A[Receive batch] --> B[Validate whole batch]
    B --> C{Data, permissions, and states valid?}
    C -- No --> D[Reject, alter zero items]
    C -- Yes --> E[Execute in shared transaction]
    E --> F{Commit succeeds?}
    F -- Yes --> G[Entire batch succeeds]
    F -- No --> H[Roll back, report batch-wide error]
~~~

Pros: clients never deal with half-done states if atomicity is genuinely enforced. Cons: long transactions hold locks, increase contention, and hurt throughput. Cap batch sizes, transaction duration, and test races.

### 4.2. Best-effort / per-item outcome

**Best-effort** attempts each item independently, records per-item outcomes, and does not roll back succeeded items just because another failed.

~~~mermaid
flowchart TD
    A[Receive valid batch] --> B[Iterate each item]
    B --> C[Check item permissions and conditions]
    C --> D{Executable?}
    D -- Yes --> E[Execute and commit item]
    D -- No --> F[Record item error]
    E --> G[Update item result]
    F --> G
    G --> H{More items?}
    H -- Yes --> B
    H -- No --> I[Aggregate results and return response]
~~~

Pros: processes unrelated items cleanly and isolates individual item failures. Cons: clients must consume and display granular outcomes and handle retries deliberately.

**Lock the contract before coding:** atomic vs. best-effort must be an explicit decision. Never let a server sometimes roll back everything and sometimes commit partially without a documented rule.

### 4.3. Selection comparison

| Factor | All-or-nothing | Best-effort |
| --- | --- | --- |
| Independent items | Overly restrictive if atomicity is unneeded | Usually well suited |
| Multiple resources in one DB | Can share one transaction | Can use separate transactions |
| Multiple external systems | Hard to make atomic; needs sagas/compensation | Easier to report partial outcomes |
| One locked item | Entire batch blocked | Other items can still succeed |
| Long processing time | Risk of holding locks too long | Can split jobs and control concurrency |
| Client complexity | Handles batch-level state | Must track per-item outcomes |

## 5. Designing resources and URIs for bulk operations

Several defensible designs exist; the API must remain consistent with resource semantics.

### 5.1. Multiple requests to single-resource URIs

~~~http
DELETE /api/v1/documents/d-101
DELETE /api/v1/documents/d-102
~~~

Fits small counts. Each DELETE carries clean HTTP semantics, supports `If-Match`, and yields its own status code; the client aggregates results.

### 5.2. POST to a batch-operation resource

~~~http
POST /api/v1/document-batch-deletions HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: bulk-req-001

{
  "mode": "best_effort",
  "items": [
    {"documentId": "d-101", "ifMatch": "\"v7\""},
    {"documentId": "d-102", "ifMatch": "\"v4\""}
  ]
}
~~~

This models a **multi-document deletion task**. POST works well when the body holds item lists, independent preconditions, and aggregated status. It is not inherently idempotent in HTTP; safe retries require application-layer dedup/idempotency.

### 5.3. PATCH on a collection vs. operation endpoints?

PATCH can fit if the body clearly describes modifying a collection state in a defined, server-supported patch format. However, a mixed list like "delete doc A, approve doc B, change owner of doc C" is clearer when modeled as a **batch command/job resource**.

Avoid vague endpoints like **POST /bulk** that obscure resource types, actions, permissions, and completion semantics. Use clear resource or operation names so API docs and security policies remain self-explanatory.

### 5.4. Deleting a collection via DELETE with body

HTTP defines no general semantics for request content on DELETE. Do not assume proxies, clients, or frameworks will reliably support a batch contract like:

~~~http
DELETE /api/v1/documents HTTP/1.1
Content-Type: application/json

{"ids":["d-101","d-102"]}
~~~

For conditional list deletions, POST creating an operation/job resource is much easier to implement and document.

## 6. HTTP status codes for bulk: 200, 202, 207

### 6.1. 200 OK – request processed with results table

For a **synchronous best-effort bulk operation**, returning **200 OK** with a body detailing every item is common. 200 means the request was processed per endpoint contract; **it does not claim every item succeeded**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-901",
  "state": "completed_with_errors",
  "summary": {
    "total": 3,
    "succeeded": 2,
    "failed": 1
  },
  "results": [
    {"documentId":"d-101","status":204,"outcome":"succeeded"},
    {"documentId":"d-102","status":409,"outcome":"failed",
     "error":{"code":"DOCUMENT_LOCKED","message":"Document is locked"}},
    {"documentId":"d-103","status":204,"outcome":"succeeded"}
  ]
}
~~~

An API can even return 200 when **all items fail business rules**, provided the request was validly processed and the response accurately describes the outcomes. Document this explicitly so clients never determine batch success from the outer HTTP status alone.

### 6.2. 202 Accepted – accepted for asynchronous processing

For large batches or long-running work, an API can enqueue a job and return **202 Accepted**:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-902
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op-902",
  "state": "queued"
}
~~~

202 **does not guarantee the job will succeed**. Clients follow the operation resource until a terminal state. If the endpoint genuinely creates a job resource and favors creation semantics, **201 Created** can also fit depending on the contract; 202 emphasizes incomplete processing.

### 6.3. 207 Multi-Status – WebDAV extension status

**207 Multi-Status** is defined in WebDAV (RFC 4918) to convey statuses for multiple resources in one response. An API can **deliberately adopt** this multi-status concept, provided it thoroughly documents body format, interpretation, client compatibility, and item codes.

Do not assume 207 automatically comes with a standard JSON schema for REST APIs. In WebDAV, 207 typically uses XML Multi-Status bodies; if an API uses JSON, that is an **API-specific contract**, not a JSON default mandated by RFC 4918.

| Outer response | Appropriate meaning | Caution |
| --- | --- | --- |
| **200** | Synchronous bulk processed and body holds results | Must inspect every item |
| **202** | Work accepted, no final results yet | Must poll/track operation/job |
| **201** | A job resource was created | Creating the job does not mean items finished |
| **207** | Multi-status contract where items have individual statuses | WebDAV-defined; must pin down format and compatibility |

**206 Partial Content does not mean "half the batch succeeded."** 206 serves HTTP byte/range responses for a representation. Never use 206 for bulk partial success.

**204 No Content** is unsuitable when the contract needs to return a result list, since 204 has no response content. With failing items, losing detailed results leaves clients unable to recover cleanly.

## 7. Distinguishing request errors from item errors

This is what makes a bulk API understandable:

| Scenario | Error scope | Suggested outer status |
| --- | --- | --- |
| Unparseable JSON | Request | 400 Bad Request |
| Missing valid token | Request | 401 Unauthorized |
| Caller lacks bulk feature permission | Request | 403 Forbidden |
| Empty list or exceeds published cap | Request | 400 or 422 per API convention |
| Entire service temporarily unavailable | Request | 503 Service Unavailable |
| One document locked, others valid | Item | 200 + item status 409 |
| One document has stale version | Item | 200 + item status 412 |
| One document missing/hidden | Item | 200 + item status 404 |
| Job accepted, not yet processed | Operation incomplete | 202 |

If the server **cannot** execute the batch contract at request level, return a request-level error. Once it accepts per-item processing and hits isolated failures, return per-item details.

Never "catch every Exception and return 200 with all items failed" when the real cause is an infrastructure failure affecting the entire request. Distinguish predictable business errors from cases where the system could not guarantee outcomes or persist states.

## 8. Designing a verifiable request schema

A bulk request should include:

- **Per-item identifier:** documentId or resource URI; enough to correlate the response.
- **Per-item conditions:** version/ETag, expected state, or required business parameters.
- **Execution mode:** if multiple modes exist, declare explicitly; if only one is supported, omit meaningless toggles.
- **Limits:** max item count, max request bytes, and whether duplicate IDs are allowed.
- **Caller scope:** tenant/organization derived from authentication context, never trusting client-supplied values.
- **Retry identifier:** e.g., Idempotency-Key with published scope and TTL.

Example contract requiring **at most 100 items**, rejecting duplicate IDs, deleting in best-effort mode:

~~~json
{
  "mode": "best_effort",
  "items": [
    {
      "documentId": "d-101",
      "ifMatch": "\"v7\""
    },
    {
      "documentId": "d-102",
      "ifMatch": "\"v4\""
    }
  ]
}
~~~

**Duplicate IDs:** if d-101 appears twice, pick a clear policy—either reject the entire request with 400 citing duplicates, or deduplicate by ID and map back to original positions. This lesson's sample **rejects duplicate IDs prior to processing** to keep counts and side effects clean.

**Ordering:** either guarantee `results` preserves request order, or pair with unique **clientItemId** values when processing in parallel. Clients should never guess which item a result belongs to.

## 9. Designing a response schema for partial results

A useful response tells the client **which items were attempted, which were skipped, each outcome, and retryability**.

~~~json
{
  "operationId": "op-901",
  "state": "completed_with_errors",
  "summary": {
    "total": 4,
    "succeeded": 2,
    "failed": 2,
    "skipped": 0
  },
  "results": [
    {
      "clientItemId": "row-1",
      "documentId": "d-101",
      "status": 204,
      "outcome": "succeeded"
    },
    {
      "clientItemId": "row-2",
      "documentId": "d-102",
      "status": 409,
      "outcome": "failed",
      "error": {
        "code": "DOCUMENT_LOCKED",
        "message": "Document is currently locked.",
        "retryable": false
      }
    },
    {
      "clientItemId": "row-3",
      "documentId": "d-103",
      "status": 204,
      "outcome": "succeeded"
    },
    {
      "clientItemId": "row-4",
      "documentId": "d-104",
      "status": 412,
      "outcome": "failed",
      "error": {
        "code": "ETAG_MISMATCH",
        "message": "Document has been modified.",
        "retryable": false
      }
    }
  ]
}
~~~

### 9.1. Fields to define

| Field | Meaning and rules |
| --- | --- |
| operationId | Trace ID for one logical execution, useful for audits/support |
| state | running, completed, completed_with_errors, failed... per published enum |
| summary.total | Total items accepted into the batch after validation |
| succeeded / failed / skipped | Item counts by outcome, not HTTP request counts |
| results[].clientItemId | Correlates item back to UI row or source data |
| results[].status | HTTP-style reference outcome code for the item, defined by app schema |
| results[].outcome | succeeded, failed, skipped, or pending by state |
| results[].error.code | Stable application error code for programmatic handling |
| results[].error.message | Safe user/support message |
| results[].error.retryable | Hint for clients; actual retry conditions must be documented |

If a resource was already deleted beforehand, specify whether the item result is 404 or "already at target state," matching single-item DELETE idempotency.

**Verifiable invariant:** in a final detailed response, **total = succeeded + failed + skipped** and every item has exactly one terminal outcome. While items are pending, use consistent state and counters (e.g., an explicit pending field) rather than letting totals mismatch.

### 9.2. What never belongs in item errors

Never expose stack traces, SQL, sensitive document contents, tokens, or hints confirming that another tenant's document exists. Use item-level 404 to hide out-of-scope resources per security policy.

## 10. Idempotency and retries when only some items fail

For bulk operations created via POST, **HTTP does not make POST idempotent**. If a client times out after partial commits, resending the batch as a brand-new operation can duplicate side effects.

Two complementary layers work together:

1. **Request-level idempotency:** client sends a stable Idempotency-Key for one logical intent. Server persists key state and request fingerprint scoped by caller/tenant/endpoint, returning the saved outcome or running job status on retry.
2. **Item-level idempotency:** each business step must remain safe if workers retry. For example, deleting a document/generation must not delete a newly recreated one, and invoice creation needs unique-key protection.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Bulk API
    participant DB as Operation store
    C->>A: POST batch + Idempotency-Key K
    A->>DB: Record K, fingerprint, status
    A->>DB: Process some items
    A--xC: Response lost
    C->>A: Retry same payload + K
    A->>DB: Look up K and verify fingerprint
    DB-->>A: Existing operation
    A-->>C: Return existing operation/result
~~~

Essential rules:

- **Same key, payload, and scope:** return prior result or active operation; never spawn a second batch.
- **Same key, different payload:** reject per contract error, typically **409 Conflict** or a documented equivalent; never silently treat as new.
- **Different key:** represents a new intent; evaluate per-item idempotency.
- **Key TTL:** publish retention duration for dedup; never promise infinite retries after state expires.
- **Concurrency:** two concurrent requests sharing a key need atomic claiming so both do not execute.

**Retrying failed items only:** once final outcomes arrive, a client can submit **a new batch** containing only items with transient failures. By contrast, 409 locked or 412 ETag mismatch require user state resolution or re-reading first. 429/503 can retry with backoff and Retry-After if present. Never treat every `failed` item as blindly retryable.

If a batch hits a system error leaving items in **unknown outcome**, clients should query the operation ID or retry with **the same Idempotency-Key** rather than firing a fresh request immediately.

## 11. Concurrency control, versioning, and ordering

In single-item DELETE, clients pass If-Match in the HTTP header. With **multiple items at different versions**, a single shared If-Match header cannot express per-item preconditions.

In the batch example, **ifMatch** sits inside each item and is interpreted by the server under **per-document version/ETag comparison rules**. That is an **application JSON convention**, not HTTP automatically applying If-Match to array elements.

~~~json
{
  "items": [
    {"documentId":"d-101","ifMatch":"\"v7\""},
    {"documentId":"d-102","ifMatch":"\"v12\""}
  ]
}
~~~

When d-102 advances to v13, its item result can be **412** while d-101 still returns **204** in best-effort mode. Version checks must bind **atomically** to the DB statement to prevent races between SELECT and DELETE.

**Execution ordering:** if items depend on one another—such as deleting a parent and FK-linked child or chained state transitions—they are not independent. Group dependencies, lock ordering, or move to an atomic transaction / dependency-aware workflow. Never promise completion order if the server executes items concurrently without coordination.

## 12. Asynchronous deletion: job resources, states, and result pagination

When batches span thousands of resources, multiple services, or exceed HTTP timeouts, a job model fits best.

~~~mermaid
flowchart LR
    C[Client] -->|POST batch| API[Bulk API]
    API -->|202 Location| C
    API --> R[(Operation store)]
    R --> Q[Queue]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 --> D[(Data services)]
    W2 --> D
    W1 --> R
    W2 --> R
    C -->|GET operation| API
~~~

Job resource usage:

~~~http
GET /api/v1/operations/op-902 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-902",
  "state": "running",
  "summary": {
    "total": 1000,
    "succeeded": 620,
    "failed": 13,
    "pending": 367
  },
  "resultsUrl": "/api/v1/operations/op-902/results"
}
~~~

Sensible states:

| State | Meaning |
| --- | --- |
| queued | Durably recorded, awaiting worker |
| running | Currently processing |
| completed | Finished, all items succeeded |
| completed_with_errors | Finished, some items failed |
| failed | Operation-level system failure |
| cancelled | Cancelled per policy; must document handling of committed items |

At large scale, **never dump thousands of item results into an unpaginated response**. Expose **GET /operations/{id}/results?cursor=...&limit=...**, retain item results long enough for lookup, and use stably ordered cursors.

**Never assume** cancelling a job rolls back already-committed items. Document whether cancellation only prevents unstarted items, pauses workers, or triggers compensation. For partially completed jobs, per-item results must remain auditable.

**Operation retention:** publish TTLs for jobs/results and how clients access outcomes afterward. Restrict job visibility by user/tenant to avoid leaking someone else's ID lists.

## 13. Security and resource governance

Bulk APIs enlarge attack surface since one call affects many resources. Defense layers include:

- **Request authentication:** validate tokens/sessions and restrict bulk feature access by role.
- **Per-item authorization:** caller permission to use the bulk endpoint does not imply rights to edit/delete every ID in the list.
- **Tenant isolation:** DB queries, jobs, and results must bind to the authenticated tenant; never trust client-supplied tenantIds.
- **Hide existence:** return item-level 404 for out-of-scope resources per policy rather than "forbidden" with data names.
- **Quotas:** cap item counts, body bytes, request rates, active jobs, concurrency, and total work per tenant.
- **Auditing:** record operation ID, caller, scope, timestamp, success/failure counts, and permitted item IDs without logging secret payloads.
- **Input validation:** validate counts, ID formats, duplicates, preconditions, and payloads; never let one malformed entry bypass validators silently.
- **Anti-abuse:** bulk must not bypass single-item rate limits; meter quotas by both requests and item/resource units.
- **CSRF/CORS:** protect cookie-authenticated calls against CSRF; CORS never replaces authorization.

Even if one item lacks permission, the entire batch does not have to fail in best-effort mode. Still, hiding strategies and result-redaction rules must be explicit: never leak metadata of out-of-scope items.

## 14. Performance, batch limits, and observability

**Larger batches** cut round-trips yet increase connection hold times, DB lock durations, memory usage, timeouts, queue depth, and error blast radius.

Measure and pick limits empirically rather than guessing 100 or 1,000 is optimal:

| Limit | Question |
| --- | --- |
| Max items | How many IDs/request keep latency or runtime acceptable? |
| Max request bytes | Will payloads exceed gateway/proxy body caps? |
| Max concurrency | How many simultaneous jobs may one tenant spawn? |
| Per-item timeout | Can a stalled item block other items? |
| DB transaction scope | Transaction per item or transaction per batch? |
| Queue lag | Under load spikes, does wait time breach SLOs? |
| Result retention | How long are results kept, and are they paginated? |

An initial cap like **100 items/request** is merely a baseline to benchmark; tune against real hardware and concurrent load.

**Avoid uncontrolled N+1:** looping SELECT+UPDATE for 1,000 items multiplies DB round-trips. You can batch permission/state lookups and run conditional updates while still preserving accurate per-item outcomes and transaction semantics. Never collapse everything into one blind UPDATE without per-item error attribution when the contract needs item details.

**No infinite retries:** workers need exponential backoff, jitter, retry caps, and dead-letter queues. One persistently failing item should not starve healthy items.

Metrics to emit:

- Request count, batch size, p50/p95 batch duration, outer HTTP status.
- Item succeeded/failed/skipped rates broken down by application error code.
- Queue lag, job age, pending/running/failed job counts, completion times.
- Retry counts, deduplicated duplicate requests, idempotency key conflicts.
- Item authorization denials, quota rejections, per-item processing cost.
- Tracing by operation ID, correlation ID, and controlled tenant ID.

A dashboard tracking only HTTP 200 rates can trick operations into thinking everything is healthy while item failure rates spike.

## 15. Java/Spring Boot illustration: best-effort with per-item outcomes

This example splits responsibilities across controller, coordinator, and per-item service. It assumes **Java 17+**, Spring Web, Spring Validation, Spring Data/JPA, and an authenticated TenantContext. Persistence classes, security, and exception mapping belong to project implementation.

### 15.1. Request/response records

~~~java
public record DeleteItem(
        @NotNull UUID documentId,
        @NotBlank String ifMatch) {}

public record BatchDeleteRequest(
        @NotEmpty @Size(max = 100)
        List<@Valid DeleteItem> items) {}

public record ItemResult(
        UUID documentId,
        int status,
        String outcome,
        String errorCode) {}

public record BatchDeleteResponse(
        String operationId,
        int total,
        int succeeded,
        int failed,
        List<ItemResult> results) {}
~~~

For realism, the snippet uses full 36-char UUIDs rather than short IDs like d-101 from prose examples. **ifMatch** represents a single strong ETag per custom contract; if accepting HTTP ETag header lists, use a compliant parser.

### 15.2. Controller

~~~java
@RestController
@RequestMapping("/api/v1/document-batch-deletions")
public class BatchDeleteController {
    private final BatchDeleteCoordinator coordinator;
    private final TenantContext tenantContext;

    public BatchDeleteController(BatchDeleteCoordinator coordinator,
                                 TenantContext tenantContext) {
        this.coordinator = coordinator;
        this.tenantContext = tenantContext;
    }

    @PostMapping
    public ResponseEntity<BatchDeleteResponse> execute(
            @Valid @RequestBody BatchDeleteRequest request,
            @RequestHeader("Idempotency-Key") String idempotencyKey) {

        UUID tenantId = tenantContext.requireAuthorizedTenant();
        // A real IdempotencyService must deduplicate keys before executing.
        BatchDeleteResponse response =
                coordinator.execute(tenantId, request);
        return ResponseEntity.ok(response);
    }
}
~~~

**Important:** this controller only illustrates request/response flow. It **does not implement Idempotency-Key deduplication**, despite declaring the header; do not ship as retry-safe in production as-is. The idempotency layer must store keys, fingerprints, operations/results, scope, and TTL while handling concurrent duplicate arrivals before invoking the coordinator.

### 15.3. Coordinator processing each item

~~~java
@Service
public class BatchDeleteCoordinator {
    private final DocumentDeleteItemService itemService;

    public BatchDeleteCoordinator(DocumentDeleteItemService itemService) {
        this.itemService = itemService;
    }

    public BatchDeleteResponse execute(UUID tenantId,
                                       BatchDeleteRequest request) {
        // Before reaching here, validate duplicate IDs and all limits.
        List<ItemResult> results = new ArrayList<>();

        for (DeleteItem item : request.items()) {
            try {
                itemService.deleteOne(
                        tenantId, item.documentId(), item.ifMatch());
                results.add(new ItemResult(
                        item.documentId(), 204, "succeeded", null));
            } catch (DocumentNotFoundException ex) {
                results.add(new ItemResult(
                        item.documentId(), 404, "failed", "NOT_FOUND"));
            } catch (DocumentLockedException ex) {
                results.add(new ItemResult(
                        item.documentId(), 409, "failed", "DOCUMENT_LOCKED"));
            } catch (VersionConflictException ex) {
                results.add(new ItemResult(
                        item.documentId(), 412, "failed", "ETAG_MISMATCH"));
            }
        }

        int succeeded = (int) results.stream()
                .filter(r -> "succeeded".equals(r.outcome()))
                .count();

        return new BatchDeleteResponse(
                UUID.randomUUID().toString(),
                results.size(),
                succeeded,
                results.size() - succeeded,
                results);
    }
}
~~~

### 15.4. Per-item transaction

~~~java
@Service
public class DocumentDeleteItemService {
    private final DocumentRepository repository;

    public DocumentDeleteItemService(DocumentRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void deleteOne(UUID tenantId, UUID documentId, String ifMatch) {
        Document d = repository.findByTenantIdAndId(tenantId, documentId)
                .orElseThrow(DocumentNotFoundException::new);

        // Must authorize operation on this specific document.
        if (d.isLocked()) {
            throw new DocumentLockedException();
        }

        String currentEtag = "\"v" + d.getVersion() + "\"";
        if (!currentEtag.equals(ifMatch)) {
            throw new VersionConflictException();
        }

        int affected = repository.markDeletedIfVersionMatches(
                tenantId, documentId, d.getVersion());

        if (affected != 1) {
            throw new VersionConflictException();
        }

        // If async cleanup is needed, write outbox in the same transaction.
    }
}
~~~

The repository needs a **conditional UPDATE by (tenantId, documentId, version)** affecting only non-deleted documents. That closes post-read races instead of running SELECT then unconditional UPDATE.

**REQUIRES_NEW** behaves as expected when invoked through another Spring bean, as in coordinator → itemService. Self-invocation within the same object bypasses Spring's proxy and ignores transaction boundaries.

**Gaps to complete:** whole-request duplicate checks; stable operation ID generation and result persistence; Idempotency-Key deduplication; exception classes; per-resource authorization; system-error mapping; transaction commit failure handling; outbox; tenant scoping; metrics; concurrency tests. In the sample code, uncaught exceptions escape and can trigger a request-level error even after some items committed—precisely why production requires durable operation and outcome persistence, especially when supporting retries after timeouts.

## 16. OpenAPI 3.1: defining the bulk contract

The OpenAPI snippet below describes **a synchronous contract** returning **200 + per-item outcomes**. Use it as a skeleton to add security and request-level error schemas:

~~~yaml
openapi: 3.1.0
info:
  title: Document Bulk API
  version: 1.0.0
paths:
  /api/v1/document-batch-deletions:
    post:
      operationId: deleteDocumentsBatch
      summary: Best-effort deletion of multiple documents
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [documentId, ifMatch]
                    properties:
                      documentId:
                        type: string
                        format: uuid
                      ifMatch:
                        type: string
      responses:
        '200':
          description: Batch processed; inspect each item's outcome
          content:
            application/json:
              schema:
                type: object
                required: [operationId, total, succeeded, failed, results]
                properties:
                  operationId:
                    type: string
                  total:
                    type: integer
                    minimum: 0
                  succeeded:
                    type: integer
                    minimum: 0
                  failed:
                    type: integer
                    minimum: 0
                  results:
                    type: array
                    items:
                      type: object
                      required: [documentId, status, outcome]
                      properties:
                        documentId:
                          type: string
                          format: uuid
                        status:
                          type: integer
                        outcome:
                          type: string
                          enum: [succeeded, failed]
                        errorCode:
                          type: string
        '400':
          description: Malformed request or duplicate IDs
        '401':
          description: Unauthenticated
        '403':
          description: Lacks permission for bulk operation
        '409':
          description: Idempotency-Key reused with different payload
        '429':
          description: Request limit or quota exceeded
        '503':
          description: Service temporarily unavailable
      security:
        - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

Production contracts should also enforce unknown-field rejection if required; detail error schemas using **application/problem+json**; document key TTLs, result ordering, item-error identification, and client recovery on unknown outcomes after lost responses. For async jobs, add 202/201 POST responses and paginated operation/result GET endpoints.

## 17. Testing contracts and real-world failures

### 17.1. Recommended test matrix

| Case | Action | Verification criteria |
| --- | --- | --- |
| All succeed | 3 items with valid permissions and versions | HTTP 200, succeeded=3, failed=0, expected order |
| Partial success | 2 valid items, 1 locked item | HTTP 200, item statuses 204/204/409, accurate totals |
| All items fail business rules | All 3 items locked | HTTP 200 + 3 item errors, no fake success |
| Malformed JSON | Missing brace or wrong field type | 400; zero items altered |
| Empty list | items=[] | 400/422 per contract; zero changes |
| Exceeds max 100 | 101 items | Entire request rejected; does not process first 100 |
| Duplicate ID | Same ID appears twice | Rejected per policy prior to commit |
| Lacks bulk permission | Token lacks bulk capability | Request-level 403 |
| Foreign-tenant item | One ID belongs to another tenant | Item 404/403 per policy, zero data leaked |
| Version mismatch | ifMatch v7 while current is v8 | Item 412; document still intact |
| Race | Concurrent update and batch delete | Newer version never deleted accidentally |
| Timeout after partial commit | Lost response then retry with same key | No duplicate operation or side effects |
| Same key, different payload | Modify item list while keeping key | 409 or contract error; no new processing |
| Concurrent same key | Two parallel POSTs sharing key/payload | One logical operation, consistent result/state |
| System crash mid-batch | Worker/DB transient failure after a few items | Durable outcomes recorded; unknown items distinguished |
| Long-running job | POST returns 202 and polling | Queued→running→terminal; queryable results |
| Cancel running job | Cancel after some items committed | Never claims rollback unless compensation exists |
| High load | Multiple tenants submit 100-item batches | Quotas, concurrency, SLOs, and bounded retries hold |
| Operation URL security | User B GETs A's job | Cannot read A's IDs or results |

### 17.2. Why retry testing is uniquely critical

Calling POST twice sequentially misses subtle failures. Simulate:

1. Client sends batch with **Idempotency-Key K**.
2. Server commits items 1 and 2; before sending the response, the connection drops.
3. Client resends **the exact request and key K**.
4. API locates the logical operation without repeating harmful writes.
5. Client reads final outcomes and sees whether item 3 needs handling.
6. Verify DB, events/outbox, queues, audits, billing, and side effects.

This captures real-world networks where clients cannot distinguish "request never reached server" from "server processed it but response was lost."

## 18. Real-world scenario: deleting 12 documents

An operations team selects **12 documents** to delete in a multi-tenant system. The request is valid and the caller is authorized for the bulk endpoint. After best-effort execution, the system records:

- **8** documents removed successfully.
- **2** documents locked by an approval workflow.
- **1** document had a version mismatch.
- **1** document lay outside the caller's visibility scope.

The aggregated response should report:

~~~json
{
  "operationId": "op-930",
  "state": "completed_with_errors",
  "summary": {
    "total": 12,
    "succeeded": 8,
    "failed": 4,
    "skipped": 0
  },
  "resultsUrl": "/api/v1/operations/op-930/results"
}
~~~

**HTTP 200** makes sense if synchronous and the response or results endpoint provides per-item details; never use 206. If the server only accepted a job, return **202** with an operation URL. If deliberately supporting JSON multi-status on 207, specify that format in the contract.

The client should display **"Deleted 8/12 documents; 4 items require attention."** Do not give users an uncontrolled "Retry all 12" button; keep the operation ID and:

- Let users unlock or resolve the 2 locked documents before retrying.
- Reload the current version of the mismatched document and prompt a fresh decision.
- Never display metadata for the out-of-scope document.
- Submit a new batch only for eligible retry items, using a fresh key for the new intent.

## 19. Hands-on API design exercise

**Context:** an order management system lets staff transition multiple orders to **ready_for_shipping**. Out of 50 orders:

- 36 orders are eligible for transition.
- 7 orders were cancelled and cannot transition.
- 4 orders were just updated by another staff member.
- 3 orders belong to branches outside the caller's authority.

Requirements: preserve change history, prevent stale-version updates, report per-item results, and ensure retries after timeouts never emit duplicate business events.

### Task A – Resource contract

Design the URI and method to create a **batch status transition operation**, explaining why a resource beats an unmodeled action endpoint. Define the request schema with order ID, expected version, and idempotency key.

### Task B – Partial responses

Design the per-item status table for **36 succeeded, 7 state conflicts, 4 version mismatches, and 3 out-of-scope**. Choose the outer HTTP status and explain why 206 must not be used. Define how results are served if jobs exceed 30 seconds.

### Task C – Consistency and retries

Choose atomic vs. best-effort and justify from domain requirements. Describe transaction boundaries, per-item/operation event deduplication, idempotency keys, atomic version checks, and worker crash recovery.

### Task D – Security, performance, and testing

Set batch limits, order/branch permissions, auditing, and rate limits. Write at least 8 tests including concurrent same key, cross-branch authorization, timeout after partial commit, and queue retries.

### 19.1. Reference solution outline

One viable option is **POST /api/v1/order-status-transition-jobs** creating an operation resource; workers run best-effort per order with a conditional transition statement **(order_id, branch_id, expected_version, current_status)**. In the same DB transaction, write an outbox event with a unique logical transition ID to prevent duplicate notifications or business effects.

| Group | Count | Sample item status | Handling |
| --- | ---: | --- | --- |
| Transition succeeded | 36 | 200 or 204 per item contract | Mark succeeded |
| Cancelled, cannot transition | 7 | 409 | Needs business decision |
| Version changed | 4 | 412 | Reload before retrying |
| Outside view/transition permission | 3 | 404 per hiding policy | Do not reveal details |

**36 + 7 + 4 + 3 = 50**, giving summary succeeded=36 and failed=14. If the job was just accepted, the outer HTTP status is **202** with Location. Once operation state reaches completed_with_errors, the client reads results and handles the 14 items by cause.

For order updates, **never unconditionally auto-retry all 14 items**: 409/412 usually require reloading state/version; 404 may reflect missing permissions and must not leak more data. Only transient-error items qualify for automated policy retries.

## 20. Design mistakes to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning only status 200 without per-item outcomes | Clients falsely assume everything succeeded | Include per-item outcome breakdown |
| Using 206 for partial batch success | Violates HTTP Range semantics | Use 200+body, 202/job, or specified 207 |
| Using 207 assuming JSON is pre-standardized | Clients fail to interoperate | Publish explicit schema and semantics |
| Returning 202 without a job resource | Clients cannot tell which items failed | Provide operation ID, polling, result retention |
| Wrapping the loop in one transaction while promising partial commits | One error rolls back all prior successes | Align transaction scope with execution mode |
| Catching system errors and returning 200 with all items failed | Masks indeterminate states | Separate request/operation failures from item failures |
| Retrying POST with a new key after timeout | Risks duplicating effects | Reuse idempotency key and saved state |
| Protecting keys only at request edge, not per-item side effects | Worker retries emit duplicate events | Per-item idempotency and outbox |
| Trusting client-passed tenantId for authorization | Cross-tenant access | Use authenticated tenant context |
| No limits on items/jobs/concurrency | Overload and noisy-neighbor issues | Enforce quotas per request, item, and tenant |
| Results lack correlation IDs | UI attaches errors to wrong rows | Include clientItemId or strict order preservation |
| Putting sensitive details in item errors | Data/internals leaked | Stable error codes, safe messages |
| Running dependent items in parallel | Violates ordering and state invariants | Group dependencies or use atomic/sequential workflows |

## 21. Pre-release API checklist

- [ ] Decided single vs. batch operations, resources, and business goals.
- [ ] Chose **all-or-nothing** or **best-effort** and documented transaction boundaries.
- [ ] Request specifies schema, max items, item identifiers, and duplicate-ID rules.
- [ ] Responses clearly separate request-level, operation-level, and item-level outcomes.
- [ ] HTTP 200/202/207 chosen appropriately per semantics and contract.
- [ ] Never used 206 to indicate partial item success.
- [ ] Used 204 only when no response content is needed.
- [ ] Results provide item codes, error codes, correlation IDs, and consistent summaries.
- [ ] Idempotency-Key specifies scope, fingerprinting, TTL, and concurrent duplicate handling.
- [ ] Per-item side effects retry safely without duplicating data or events.
- [ ] Version/concurrency checks guard items subject to concurrent edits.
- [ ] Per-item authorization, tenant isolation, auditing, and non-leaking errors are enforced.
- [ ] Rate limits, quotas, job caps, and retry/backoff policies exist.
- [ ] Async flows expose operation resources, terminal states, and paginated results.
- [ ] OpenAPI, HTTP error tests, and timeout-after-partial-commit tests are in place.

**Remember:** a bulk request can be **successfully processed at the HTTP layer** while **some items fail to reach their goal**. Strong REST API design explicitly publishes what each outcome layer means, how items commit, and how clients recover after errors or timeouts.
