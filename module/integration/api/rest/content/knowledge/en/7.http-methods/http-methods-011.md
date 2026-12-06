# DELETE and the semantics of removing the target resource's association

## 1. Lesson objectives

In the **INTEGRATION_API_REST** module, learners design REST APIs around clear resources, URIs, HTTP methods, status codes, and data contracts. This lesson in the **HTTP Methods** chapter focuses on **DELETE**, the method requesting that the server **remove the association between the target resource and its current functionality**.

After this lesson, you can:

- Explain DELETE semantics under HTTP, distinguishing removing a URI association from physically erasing data.
- Choose suitable URIs and methods for deleting resources, removing relationships, or cancelling a business process.
- Explain why DELETE is **idempotent** yet **not safe**, even when repeated calls return different status codes.
- Choose responses **200, 202, 204** and errors **404, 409, 412, 428** per the API contract.
- Use **ETag** and **If-Match** to protect data from deletions based on stale versions.
- Handle caching, soft deletes, asynchronous deletion, dependent relationships, security, and retries.
- Write OpenAPI contracts and test DELETE with HTTP or Java/Spring.

**Running scenario:** an enterprise document management API. Users may request deleting a document while someone else is editing it, the source file lives in object storage, and the search index copy updates asynchronously.

## 2. DELETE semantics under HTTP

Under **RFC 9110, Section 9.3.5**, DELETE requests that the origin server **remove the association between the target resource and its current functionality**. You can think of it like removing a URI mapping currently served by the server.

Example:

~~~http
DELETE /api/v1/documents/8fa7 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The target of DELETE is the resource identified by the URI **/api/v1/documents/8fa7**. After deletion per contract, GET requests to that URI typically no longer receive an active representation of the document.

**Key point:** DELETE does not force the server to immediately erase every byte of data. The server may:

- Delete the record from the database.
- Set **deleted_at** and hide the document from normal queries (soft delete).
- Sever a link, such as removing a user from a group.
- Disable URI access immediately and schedule object storage/search index cleanup for later.
- Retain backups or history per retention policies, legal hold, and compliance obligations.

Conversely, DELETE does not mean **that URI can never be reused permanently**. ID or URI reuse policies are decided by the API. Business flows needing to prevent reappearance can use tombstones or non-reusable identifiers/generations.

### 2.1. Deleting a resource vs. removing a relationship

The following two endpoints have different semantics:

~~~http
DELETE /api/v1/users/u-42 HTTP/1.1
DELETE /api/v1/projects/p-3/members/u-42 HTTP/1.1
~~~

The first request targets the **user u-42** resource. The second targets the **membership relationship between project p-3 and user u-42**, so it only removes membership without requesting deletion of the user account. The URI must represent the exact entity or relationship the client intends to act upon.

Similarly, **DELETE /carts/c-1/items/i-7** removes the line item from the cart; it does not mean deleting the product from the catalog.

### 2.2. Deletion is not inherently business cancellation

A paid order may not be permitted to delete its transaction history, yet it can be **cancelled** through a refund workflow. In that case, modeling a cancellation resource usually expresses it better:

~~~http
POST /api/v1/orders/o-17/cancellations HTTP/1.1
Content-Type: application/json

{"reason":"Customer requested cancellation"}
~~~

Using POST for a cancellation resource supports workflows with state and history. This choice depends on business requirements; you cannot pick an HTTP method solely from a UI button labeled "Delete."

## 3. How does DELETE differ from GET, PUT, POST, and PATCH?

| Method | Core meaning | Safe? | Idempotent? |
| --- | --- | --- | --- |
| **GET** | Requests a representation of the resource | Yes | Yes |
| **HEAD** | Retrieves metadata similar to GET without response content | Yes | Yes |
| **POST** | Requests target resource to process representation per resource semantics | No | Not by default |
| **PUT** | Creates or replaces state of target resource | No | Yes |
| **PATCH** | Applies partial changes per patch format | No | Not by default |
| **DELETE** | Removes current association of target resource | **No** | **Yes** |
| **OPTIONS** | Queries supported communication options | Yes | Yes |

**Safe**: the client does not request a state change. The server may still write access logs when handling GET, but logs are incidental effects rather than the client's primary request.

**Idempotent**: the intended effect on resource state of multiple identical requests is equivalent to that of a single request. DELETE is idempotent because once removal succeeds, repeating the request to remove the same association need not make the resource "more deleted."

## 4. Idempotent DELETE: what happens on retry?

Suppose the server deletes the document successfully, but the response is lost due to a network error:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant D as Data store
    C->>A: DELETE /documents/8fa7
    A->>D: Remove document association
    D-->>A: Commit succeeded
    A--xC: 204 response lost
    Note over C: Client does not know whether request completed
    C->>A: Retry DELETE /documents/8fa7
    A->>D: Check if document still active?
    D-->>A: No
    A-->>C: 404 per example contract
~~~

The first call may return **204 No Content** and the next **404 Not Found**, yet the final state remains **document no longer available**. Thus DELETE remains idempotent.

Two response policies can both be reasonable:

| Scenario | Actual-state response policy | Ensure-absent policy |
| --- | --- | --- |
| Document exists, DELETE succeeds | 204 | 204 |
| Repeated DELETE after document already deleted | 404 or 410 | 204 |
| Meaning | Tells client the URI is no longer present | Tells client the "not present" goal is satisfied |

**Both policies can preserve idempotency.** An idempotent method does not require every response to have the same status code or body.

Repeated DELETEs may generate extra access logs. However, if each retry triggers a refund, sends a business email, or charges a different fee, the design needs request identification and protection against unintended repeated effects. Never treat the method name DELETE as a guarantee that the entire underlying workflow is already idempotent.

On timeout, the client may retry with backoff and attempt limits. To confirm the final outcome, the client can issue GET/HEAD on the target URI or read the operation status resource if the API deletes asynchronously.

## 5. Designing URIs for DELETE

The URI typically points directly to the resource to remove:

~~~http
DELETE /api/v1/documents/8fa7
DELETE /api/v1/carts/c-10/items/i-7
DELETE /api/v1/projects/p-3/members/u-42
DELETE /api/v1/users/u-42/sessions/s-11
~~~

| URI | Expected effect |
| --- | --- |
| /documents/8fa7 | Removes document resource 8fa7 |
| /carts/c-10/items/i-7 | Removes line item i-7 from cart c-10 |
| /projects/p-3/members/u-42 | Removes user u-42 from project p-3 |
| /users/u-42/sessions/s-11 | Revokes login session s-11 |

Never design **GET /documents/8fa7/delete** to perform deletion: GET has safe semantics, and crawlers, prefetchers, or link previewers can invoke GET without user intent.

URIs like **DELETE /deleteDocument?id=8fa7** fail to leverage clear resource semantics when a stable document URI already exists.

### 5.1. Should you allow DELETE on a collection?

HTTP does not forbid DELETE on a collection URI, yet **DELETE /documents** is easily understood as deleting the entire collection. If business needs require deleting multiple documents, you can:

1. Send DELETE for each resource to receive per-resource outcomes and errors.
2. Create a bulk-deletion job resource via POST, then track job status.
3. Support collection DELETE only if the contract explicitly defines scope, authorization, and safety guardrails.

Never assume a **?filter=...** query on a read endpoint automatically applies to bulk deletion.

## 6. Three success status codes for DELETE

| Code | HTTP meaning | Typical usage |
| --- | --- | --- |
| **204 No Content** | Request succeeded, no response content provided | Synchronous deletion completed |
| **200 OK** | Request succeeded, response includes status representation | Wanting to return a receipt or deletion result |
| **202 Accepted** | Accepted for processing, task **not yet complete** | Asynchronous deletion or multi-system cleanup |

### 6.1. 204 response

~~~http
HTTP/1.1 204 No Content
Date: Wed, 18 Nov 2026 09:00:00 GMT
~~~

**Do not send response content with status 204**, including JSON with a success field. If descriptive content is needed, use 200.

### 6.2. 200 response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "documentId": "8fa7",
  "state": "removed",
  "removedAt": "2026-11-18T09:00:00Z"
}
~~~

Usable when clients need a deletion receipt or status info, provided the action has already been executed.

### 6.3. 202 response

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-712
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op-712",
  "state": "queued"
}
~~~

**202 does not guarantee the task will ultimately succeed.** `Location` in the example points to a job-tracking resource; this is a helpful design choice, not a mandatory header for every 202. `Retry-After` is a hint for polling intervals, not a substitute for job status.

## 7. Key error codes and how to choose

| Code | When used with DELETE |
| --- | --- |
| **400 Bad Request** | Malformed request syntax or ID format |
| **401 Unauthorized** | Not validly authenticated |
| **403 Forbidden** | Authenticated but lacks permission to delete |
| **404 Not Found** | No accessible resource at URI, including after deletion |
| **405 Method Not Allowed** | URI exists but does not support DELETE; must include **Allow** header |
| **409 Conflict** | Conflict with business state: document locked, required dependency exists |
| **410 Gone** | Server intentionally confirms the resource previously existed and is now gone |
| **412 Precondition Failed** | If-Match version precondition failed |
| **428 Precondition Required** | API requires sending If-Match and client omitted it |
| **429 Too Many Requests** | Caller exceeded rate limit |
| **503 Service Unavailable** | Service temporarily unable to process; may include Retry-After |

**409 vs. 412:** if a document is locked by an approval workflow, that is a business conflict, typically 409. If the client sent a stale ETag, that is an HTTP precondition error, using 412.

**404 vs. 410:** 410 indicates the resource is known to be gone and the condition appears permanent, whereas 404 makes no such assertion. For security reasons, an API may return 404 when it does not wish to reveal whether a resource exists.

Error responses can use **application/problem+json** per RFC 9457:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/document-locked",
  "title": "Document cannot be deleted",
  "status": 409,
  "detail": "Document is currently locked by an approval workflow.",
  "instance": "/api/v1/documents/8fa7"
}
~~~

Never put SQL, stack traces, tokens, or another tenant's sensitive data in error payloads. Problem details may be extended with application error codes and correlation IDs.

## 8. Should DELETE have a request body?

Under HTTP, request content in DELETE **has no generally defined semantics**. Therefore, standard REST API design should identify the resource via URI and preconditions via headers.

A problematic example:

~~~http
DELETE /api/v1/documents HTTP/1.1
Content-Type: application/json

{"ids": ["8fa7", "9ba8"]}
~~~

Proxies, frameworks, and intermediaries may not handle DELETE with a body consistently. Content in DELETE can also raise message-parsing error risks, including request smuggling when components interpret framing differently.

If batch deletion is needed, model a job resource:

~~~http
POST /api/v1/document-deletion-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: batch-2026-11-18-01

{
  "documentIds": ["8fa7", "9ba8"]
}
~~~

`Idempotency-Key` is an **application convention** if the server supports and stores keys per contract; adding the header alone does not automatically guarantee POST is idempotent. Define key scope, TTL, differing-payload handling for the same key, and prior result lookup.

## 9. Synchronous and asynchronous deletion

### 9.1. Synchronous

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant D as Database
    C->>A: DELETE /documents/8fa7
    A->>A: Authenticate, authorize, check preconditions
    A->>D: Delete or mark deleted
    D-->>A: Commit succeeded
    A-->>C: 204 No Content
~~~

If the contract promises only that **the document is no longer accessible via the API** immediately after commit, the server can return 204 after revoking access while cleaning physical files later. If the contract promises **purging all data before responding**, return success only once that actually finishes.

### 9.2. Asynchronous

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    participant Q as Job Queue
    participant W as Worker
    C->>A: DELETE /documents/8fa7
    A->>A: Authenticate, authorize, preconditions
    A->>Q: Persist deletion job durably
    A-->>C: 202 + Location: /operations/op-712
    C->>A: GET /operations/op-712
    A-->>C: 200 state=running
    Q->>W: Process job
    W->>W: Delete / revoke per policy
    C->>A: GET /operations/op-712
    A-->>C: 200 state=succeeded
~~~

A response from the operation resource:

~~~json
{
  "operationId": "op-712",
  "target": "/api/v1/documents/8fa7",
  "state": "succeeded",
  "startedAt": "2026-11-18T09:00:00Z",
  "completedAt": "2026-11-18T09:00:12Z"
}
~~~

Specify states **queued, running, succeeded, failed** (and **cancelled** if supported), along with retry rules, monitoring, and job-read authorization.

To prevent a delayed worker from mistakenly deleting a resource recreated under the same ID, jobs should carry **resource generation/version** or a tombstone confirming the exact target. If a cleanup step fails, the job must expose observable state and re-run safely.


## 10. Conditional deletion with ETag and If-Match

One risk of DELETE is **deleting a document modified after the user read it**. Lan reads document v7, Minh edits it to v8, and then Lan sends a delete request from her stale screen. If the server deletes unconditionally, Minh's changes can be lost without Lan knowing.

~~~mermaid
sequenceDiagram
    participant L as Lan
    participant S as REST API
    participant M as Minh
    L->>S: GET /documents/8fa7
    S-->>L: 200 ETag v7
    M->>S: PATCH /documents/8fa7
    S-->>M: 200 ETag v8
    L->>S: DELETE /documents/8fa7, If-Match v7
    S-->>L: 412 Precondition Failed
~~~

HTTP provides **conditional requests**. The client obtains the ETag from GET:

~~~http
HTTP/1.1 200 OK
ETag: "v7"
Content-Type: application/json

{"id":"8fa7","title":"Onboarding Process","version":7}
~~~

Then sends:

~~~http
DELETE /api/v1/documents/8fa7 HTTP/1.1
If-Match: "v7"
Authorization: Bearer <access-token>
~~~

If the current strong ETag is still **"v7"**, the server may delete it. If it has moved to **"v8"**, the condition fails and the server returns **412 Precondition Failed**; the document must remain intact.

- **If-Match** uses strong ETag comparison. Weak ETags like **W/"v7"** do not satisfy this comparison.
- **If-Match: \*** requires the resource to have a current representation; it does not guard against deleting a document modified since the last read.
- **428 Precondition Required** fits if the API requires If-Match and the client omitted it.
- Once the resource is gone, the server may return 404 per contract. Retrying after a successful deletion can return 404 or 412 depending on circumstances, as the client cannot tell for sure from a lost response.

**Important:** checking the ETag in application code and then deleting unconditionally in a separate step **is not race-safe**. Version comparison and data modification must be protected atomically via optimistic locking or a conditional DB statement.

## 11. Soft delete, hard delete, and dependent relationships

| Deletion strategy | Idea | Benefits | Limitations |
| --- | --- | --- | --- |
| **Hard delete** | Remove actual record/file | Clean data footprint | Hard to recover, depends on backups and FKs |
| **Soft delete** | Set deleted_at/status=deleted | Easier recovery and auditing | Every read path must filter properly |
| **Tombstone** | Retain marker of deleted ID/generation | Prevents resurrection by late retries/events | Needs retention and pruning policies |
| **Asynchronous purge** | Worker cleans copies after revoking access | Lowers DELETE latency | Needs retries, reconciliation, monitoring |
| **Retention/legal hold** | Keep data for mandatory period | Supports compliance | Cannot promise immediate physical erasure |

Example of a conditional state update:

~~~sql
UPDATE documents
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND deleted_at IS NULL
  AND version = :expected_version;
~~~

Parameters starting with a colon are driver-bound placeholders. The tenant ID must come from the authenticated and authorized context.

If **one row** is updated, the server transitioned the state. If **zero rows** are updated, determine the reason: nonexistent, already deleted, wrong tenant, or wrong version. Do not blindly infer 404 without checking the contract and security policy.

A document may have associated comments, share permissions, search indices, object storage files, and audit logs. **ON DELETE CASCADE** only executes constraints declared inside the DB; it does not automatically remove files in object storage or entries in search engines. When distributed cleanup is needed, a **transactional outbox** or equivalent durable mechanism records cleanup events alongside the state-changing transaction.

For personal data deletion requests, a successful HTTP response **does not by itself prove** that backups, logs, or third-party copies have been destroyed. Dedicated retention management, policy-based erasure, and verification processes are required.

## 12. Caching after DELETE

DELETE responses are not cacheable under HTTP. A successful DELETE traversing a compliant HTTP cache triggers invalidation of the target URI per caching rules. Real systems also contain CDNs, application caches, client caches, and search indices that may not observe the DELETE request.

Example:

~~~text
GET    /documents/8fa7 -> 200 from cache
DELETE /documents/8fa7 -> 204 from origin
GET    /documents/8fa7 -> must reflect the new state per contract
~~~

If a CDN or separate cache receives no notification, it may continue serving the stale document. The design must:

- Invalidate the target document and related content such as lists, search results, and statistics.
- Publish consistency guarantees: immediate post-commit or eventual consistency with bounded lag.
- Revoke access at the origin and file-serving paths so sensitive documents do not continue leaking.
- Monitor failures and lag of index/cache update jobs.
- Protect data from being re-cached by an in-flight late operation.

Do not confuse cache invalidation with data in backups having been purged.

## 13. Security: checking permission to delete the exact resource

DELETE modifies state and requires multi-layered controls:

1. **Authentication:** token or session must be valid per policy.
2. **Authorization:** caller is permitted to delete **this exact resource ID**, in the right tenant.
3. **Business policy:** if the document is locked or under legal hold, reject with a clear error.
4. **Tenant isolation:** DB queries use the verified tenant; never trust user-supplied IDs/tenants.
5. **Audit:** record actor, resource, timestamp, outcome, correlation ID, and relevant context without exposing sensitive contents.
6. **Rate limiting:** curb abuse and abnormal mass deletion.
7. **CSRF:** when using cookie authentication in browsers, protect state-changing requests against CSRF; CORS does not replace CSRF.
8. **Background workers:** allow jobs only with proper authorization, tenant, and resource generation.

For cross-origin JavaScript requests, DELETE usually triggers a **CORS preflight OPTIONS**, because DELETE is not a CORS-safelisted method. Allowing DELETE in CORS does not mean the user is authorized.

When hiding the existence of another tenant's resources, an API may choose 404 over 403. That rule must be applied consistently and tested across all endpoints.


## 14. Java/Spring Boot: conditional DELETE

The example below illustrates a **synchronous** document deletion API requiring **If-Match**, with tenant context and version conditions at the DB operation. Code focuses on the HTTP contract and race conditions; imports, entities, security config, and exception handlers must be completed in a real project.

### 14.1. Controller

~~~java
@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {
    private final DocumentService service;
    private final TenantContext tenantContext;

    public DocumentController(DocumentService service,
                              TenantContext tenantContext) {
        this.service = service;
        this.tenantContext = tenantContext;
    }

    @DeleteMapping("/{documentId}")
    public ResponseEntity<Void> delete(
            @PathVariable UUID documentId,
            @RequestHeader(value = "If-Match", required = false) String ifMatch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.PRECONDITION_REQUIRED,
                    "If-Match header is required");
        }

        UUID tenantId = tenantContext.requireAuthorizedTenant();
        service.deleteIfVersionMatches(tenantId, documentId, ifMatch);
        return ResponseEntity.noContent().build();
    }
}
~~~

**TenantContext** is an illustrative component obtaining the authorized tenant from the authenticated security context. Never read tenant ID straight from an unverified header. Beyond tenant access, the service must also enforce per-resource deletion permissions when business rules require it.

### 14.2. Service

~~~java
@Service
public class DocumentService {
    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void deleteIfVersionMatches(UUID tenantId, UUID id, String ifMatch) {
        Document document = repository.findByTenantIdAndId(tenantId, id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Document not found"));

        // Illustrates only a strong ETag of the form "vN".
        String currentEtag = "\"v" + document.getVersion() + "\"";
        if (!currentEtag.equals(ifMatch)) {
            throw new ResponseStatusException(
                    HttpStatus.PRECONDITION_FAILED,
                    "Document has changed");
        }

        // Constrain version directly inside the DELETE operation.
        int deleted = repository.deleteByTenantAndIdAndVersion(
                tenantId, id, document.getVersion());

        if (deleted != 1) {
            throw new ResponseStatusException(
                    HttpStatus.PRECONDITION_FAILED,
                    "Document changed during delete");
        }
    }
}
~~~

### 14.3. Repository

~~~java
public interface DocumentRepository extends JpaRepository<Document, UUID> {
    Optional<Document> findByTenantIdAndId(UUID tenantId, UUID id);

    @Modifying
    @Query("""
           DELETE FROM Document d
           WHERE d.tenantId = :tenantId
             AND d.id = :id
             AND d.version = :version
           """)
    int deleteByTenantAndIdAndVersion(
            @Param("tenantId") UUID tenantId,
            @Param("id") UUID id,
            @Param("version") long version);
}
~~~

**Limitations to note before production use:**

- The service supports only a single strong ETag formatted as **"vN"**. HTTP supports entity-tag lists and **If-Match: \***; production requires a full parser or explicitly defining the supported syntax subset.
- The example uses hard delete for one simple record. JPQL bulk deletes can bypass ORM callbacks/cascades; check DB constraints, soft delete, and cleanup workflows in real applications.
- A version-conditioned DB statement prevents races after reading; never check version via SELECT and then delete unconditionally.
- Mapping 404/409/412/428 errors can be centralized via an exception handler returning **application/problem+json**.
- Never assume finding a document by tenant automatically proves permission to delete it. Apply permission policies by document, role, and status.
- If documents involve files, search indices, or satellite systems, use an outbox/job to handle downstream cleanup consistently.

### 14.4. When should Spring return 202?

If cleanup must run long and the contract requires awaiting completion, the controller can persist a durable job and return **ResponseEntity.accepted()** with Location pointing to the operation resource. Do not return 204 just for enqueuing a job when deletion under the contract **has not yet been executed**.

## 15. OpenAPI contract for DELETE

Here is an **OpenAPI 3.1** example with conditional deletion and a 204 response with no body:

~~~yaml
openapi: 3.1.0
info:
  title: Document API
  version: 1.0.0
paths:
  /api/v1/documents/{documentId}:
    delete:
      operationId: deleteDocument
      summary: Remove a document from the API
      description: >
        Requires deletion by strong ETag. URIs no longer present return 404.
        Version mismatches return 412.
      parameters:
        - in: path
          name: documentId
          required: true
          schema:
            type: string
            format: uuid
        - in: header
          name: If-Match
          required: true
          description: Strong ETag from a prior GET, e.g., "v7".
          schema:
            type: string
      responses:
        '204':
          description: Document removed; no response content
        '400':
          description: Malformed request or ID
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden to delete
        '404':
          description: Document not found within permitted scope
        '409':
          description: Business state disallows deletion
        '412':
          description: If-Match no longer matches
        '428':
          description: Required If-Match missing
      security:
        - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

Production specs should define a shared **Problem Details** schema for error responses along with clear examples. If the API deletes asynchronously, add 202 and the job status tracking resource.

OpenAPI describes the contract; it does not enforce authentication, authorization, or idempotency on its own.

## 16. Testing DELETE with HTTP and Java

You can use curl, Postman, Rest Assured, Spring MockMvc, or integration tests. Example commands for a **test environment**—substitute test tokens, ETags, IDs, and URIs accordingly:

~~~bash
# Fetch representation and ETag
curl -i \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  https://api.example.test/api/v1/documents/8fa7

# Delete with received ETag
curl -i -X DELETE \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H 'If-Match: "v7"' \
  https://api.example.test/api/v1/documents/8fa7

# Re-read to confirm URI state
curl -i \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  https://api.example.test/api/v1/documents/8fa7
~~~

Never run DELETE against production data without verifying scope and authorization. Using the sample ID **8fa7** is purely illustrative and is not a valid UUID for the sample Spring endpoint; when running the Java UUID example, replace it with a properly formatted UUID.

### 16.1. Test matrix

| Case | Setup / action | Expected outcome |
| --- | --- | --- |
| Successful deletion | Document exists, ETag and permissions valid | 204 with no body; GET no longer returns active representation |
| Retry after success | Resend same DELETE | 404 per sample contract; data remains deleted |
| Missing token | Send no authentication credentials | 401 or matching auth challenge |
| Unauthorized | Caller lacks permission on document | 403 or 404 per hiding policy |
| Cross-tenant | User A tries deleting tenant B's ID | Cannot delete, leaks no info about B |
| Missing If-Match | Send DELETE without header | 428; document unchanged |
| Stale ETag | GET v7, update v8, DELETE v7 | 412; v8 document remains intact |
| Update/delete race | Two concurrent operations | Never accidentally deletes newer version |
| Locked state | Delete locked document | 409; unchanged |
| Not found | URI has no document | 404 per contract |
| Cache | GET cached before deletion | Does not serve stale data beyond committed consistency |
| Cascade | Document has comments, files, search records | Handled per designed retention and constraints |
| Timeout after commit | Commit finishes, response lost, then retry | Correct final state, no repeated business effects |
| Async job | Returns 202 and job Location | Can inspect status, permissions, and errors |
| Worker retry | Same cleanup event runs twice | Does not delete wrong version/generation |
| DELETE disallowed | URI supports only GET | 405 and appropriate Allow header |
| Rate limit | Send burst of requests | 429 per policy, no overload |

### 16.2. A test more valuable than calling DELETE twice

Simulate **commit succeeded while client disconnects before receiving the response**:

1. Send a valid DELETE.
2. After DB commit, simulate a connection failure.
3. Client resends the exact same request.
4. Re-read the resource or operation status.
5. Reconcile counts of related events, files, jobs, audit logs, and business actions.

Results must prove idempotency of the intended effect, not merely that two API calls did not crash.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming DELETE must erase all physical bytes instantly | False promises to users | Separate URI removal, soft delete, and purge |
| Using GET for deletion | Crawlers/prefetchers can trigger it accidentally | Use DELETE or an appropriate business resource |
| Cancelling complex business flows with ambiguous DELETE | Loses audit, workflow, and related data | Model cancellation or state transition explicitly |
| Assuming idempotent means always returning 204 | Clients handle retries incorrectly | Document 204/404/410 after initial call |
| Checking ETag then deleting unconditionally | Races and lost updates | Constrain version inside the DB statement |
| Returning 204 with a JSON body | Violates HTTP contract | 204 has no body, or use 200 with content |
| Returning 202 without job status | Clients cannot tell if work succeeded | Operation resource + error monitoring |
| Forgetting caches, files, and search | Deleted data stays visible | Invalidation, outbox, and cleanup |
| Broad permission check without resource/tenant | Deletes someone else's documents | Authorize by ID and tenant |
| Using DELETE body for undocumented batch deletes | Poor proxy compatibility | POST creating a bulk-deletion job |
| Not testing timeouts/retries | Side effects repeat | Test network failures and worker idempotency |
| Logging sensitive content in audits | Leaks data through logs | Log minimal metadata and restrict log access |

## 18. Practice exercise: designing DELETE for a document store

**Context:** a SaaS platform has tenants A and B. Each document stores id, tenant_id, version, status, file_key. A document can be **draft**, **published**, **locked**, or **deleted**. Files live in object storage; search indices are synced by workers. The system requires:

- Each tenant may delete only its own documents.
- Locked documents cannot be deleted.
- Clients are warned if a document was modified since their last read.
- The URI no longer returns active content once deletion is confirmed successful.
- Files are cleaned per policy, though cleanup may finish later.
- Timeout retries must not delete the wrong version or generate unreasonable effects.

**Tasks:**

1. Choose the URI, method, and meaning of the deleted resource.
2. Design status codes for deleting draft v7, locked, client sending ETag v7 when current is v8, and missing document.
3. Diagram API → authorization → DB/outbox → worker → object storage/search.
4. Choose soft vs. hard delete; explain share permissions, caching, comments, and retention.
5. Write at least six tests: stale ETag, cross-tenant delete, retry after timeout, worker duplicate processing, cache after DELETE, and update/delete race.
6. Name three metrics to monitor: failed jobs, cleanup latency, and invalidation lag.

### 18.1. Reference solution

One approach is **DELETE /api/v1/documents/{id}** with **mandatory If-Match**, authorization by (tenant_id, document_id), locked check, and a **version-conditioned UPDATE** setting deleted_at. In the same transaction, write an **outbox event** containing operation ID, tenant, document ID, and generation.

| Scenario | Example response code | Final state |
| --- | --- | --- |
| Draft v7, valid permissions and ETag | 204 | Deleted |
| Locked document | 409 | Unchanged |
| Client v7 while current is v8 | 412 | Unchanged |
| Resend DELETE when already deleted | 404 | Still deleted |
| User A deletes B's document | 404 per hiding policy | B's data unchanged |

Workers process outbox events idempotently by event ID/generation. The API must block normal GETs from returning the document once deleted_at is committed, while invalidating caches and search indices per the committed SLA.

Under the sample contract, **204 confirms only that the document was removed from the API at commit**, not that the file was purged. If business requirements demand physical erasure completing before confirmation, the flow and response code must change.

## 19. Completion checklist

- [ ] I distinguish removing a URI association from physically erasing data.
- [ ] I choose the right resource to DELETE, including membership relationships.
- [ ] I know DELETE is idempotent yet not safe.
- [ ] I can explain why retries may receive 404 after 204.
- [ ] I choose 200/202/204 based on completion state and response content.
- [ ] I do not send a JSON body with 204.
- [ ] I distinguish 409, 412, and 428.
- [ ] I know how to use ETag/If-Match and atomic updates to avoid races.
- [ ] I do not rely on a DELETE request body for default bulk deletion.
- [ ] I enforce authentication, resource/tenant authorization, and auditing.
- [ ] I handle caching, files, search, retention, and async jobs.
- [ ] I have an OpenAPI contract and tests for network errors, retries, and duplicate workers.

**Remember:** DELETE requests that the origin server remove **the target resource's association with its current functionality at that URI**. Soft deletion, physical purging, backup retention, and downstream cleanup are decisions of the API contract and execution architecture. Designers must prove behavior with HTTP codes, preconditions, access controls, and tests.

### Standards for reference

- **RFC 9110 – HTTP Semantics:** DELETE (9.3.5), method properties, status codes, ETag, If-Match.
- **RFC 9111 – HTTP Caching:** cache invalidation on state-changing requests.
- **RFC 9457 – Problem Details for HTTP APIs:** application/problem+json structure.
- **OpenAPI Specification 3.1:** describing endpoints, headers, responses, and security.
