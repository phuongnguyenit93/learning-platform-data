# DELETE and the Meaning of Removing the Association with the Target Resource

## 1. What Does DELETE Actually Request?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. When designing HTTP methods, the contract needs to express the **exact meaning of the operation**, rather than just naming an endpoint and assuming the server will perform something identical to a database operation.

According to HTTP semantics, **DELETE** requests that the origin server **remove the association between the target resource and its current functionality**. Practically understood: the client requests that the URI identifying a resource **no longer provide that resource under its current state/relationship**. DELETE **does not dictate** that the server must physically destroy data, delete database rows, purge backups, or immediately erase every replica.

Example:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 204 No Content
~~~

If the contract specifies that DELETE removes a document from the active document set, the server can:

- Delete the record and associated files per policy.
- Mark `deleted_at` and exclude the document from normal queries.
- Remove the URI from the public resource space while retaining audit records or backups per retention schedule.
- Record a **tombstone** to remember the URI once held a resource and prevent duplicate ID recreation.

Different implementations can all be compatible with DELETE semantics, **provided the observable outcome and business commitments match the contract**.

**Two meanings of "association/link" must be distinguished:**

1. **Association between the target URI and the current resource/functionality:** this is the foundational semantics of the DELETE method in HTTP.
2. **Business relationship between two resources:** for example, a person being a project member. DELETE can be used to remove that relationship **if the API has modeled the relationship as its own target resource**.

The two meanings are related, yet not identical. DELETE `/users/U-12` does not implicitly mean "remove U-12 from the project"; whereas DELETE `/projects/P-7/members/U-12` can mean "delete U-12's membership in P-7," depending on the URI contract.

## 2. Foundation: Target URI, Representation, and Storage State

Before choosing a deletion approach, distinguish three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Target URI** | Which resource is the request acting upon? | `/v1/documents/DOC-42` |
| **HTTP representation** | What content does GET on that resource provide to the client? | JSON describing the document, name, status, permissions |
| **Server-side data and business logic** | How is the resource stored, referenced, and operated? | DB rows, object storage files, history/audit |

Illustrative diagram:

~~~mermaid
flowchart LR
    C["Client"] -->|"DELETE /documents/DOC-42"| A["Document API"]
    A --> M["URI /documents/DOC-42"]
    M -->|"Current mapping"| R["Document resource"]
    R --> D["Database"]
    R --> F["Object storage"]
    R --> L["Audit / backup"]
~~~

After a successful DELETE, the server must fulfill the outcome promised for the **target resource**; operations on the database, object storage, audit, or backups must follow published policies.

### Do not equate a resource with a database row

An HTTP resource can be:

- Dynamically generated from multiple tables.
- Aggregated from other services.
- Served from a cache or read replica.
- Identified by URI while stored in object storage.
- Representing a business relationship or processing request, not an independent DB entity.

Therefore, specifying DELETE as "run `DELETE FROM table`" is insufficient to describe an API contract. You must state **what the client will observe** and **the business rules**.

## 3. DELETE Is an Unsafe Yet Idempotent Method

HTTP distinguishes **safe** and **idempotent**:

- **Safe:** the client does not request a server state change. GET/HEAD have safe semantics; DELETE is **not safe** because it intentionally alters the resource.
- **Idempotent:** multiple identical requests have the same **intended effect** on the server as a single such request. DELETE is **idempotent per HTTP semantics**.

Example:

~~~text
Initial state: /v1/documents/DOC-42 is active

First DELETE:
  document is no longer present at the public URI

Second DELETE to the same URI:
  document continues not to be present at the public URI

Final intended effect: identical
~~~

### Idempotent does not mean repeated responses are identical

Two DELETE calls can receive **different statuses**:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

And afterward:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "title": "Document not found",
  "status": 404
}
~~~

The second example can still be valid: the repeat call does not create an "extra deletion" of the target resource. An API may also specify **204 even when the resource is already gone**, if that fits its success expression and does not deprive the client of needed information.

The contract should state **the exact behavior for repeated DELETE**, because clients must know whether 404 is an acceptable final state or an error requiring investigation.

### Side effects beyond resource state can still occur

Writing access logs, audits, or incrementing operational counters can occur on each call without invalidating the idempotent semantics of the requested effect. However, if each DELETE accidentally **issues another refund** or **deletes another resource**, that signals the contract and side-effect handling need review.

**DELETE's idempotency does not automatically guarantee an entire distributed workflow executes exactly once**; for multi-system operations, proper deduplication, reconciliation, and recovery must be designed.

## 4. Choosing Target URI: Deleting an Object or Deleting a Relationship?

Two URIs may contain the same user ID, yet **the target of DELETE differs**.

| Request | Target Resource per API Model | Reasonable Intent |
| --- | --- | --- |
| `DELETE /v1/users/U-12` | User U-12 | Remove user resource per policy |
| `DELETE /v1/projects/P-7/members/U-12` | U-12's membership in P-7 | Remove member from project without deleting account |
| `DELETE /v1/orders/O-81/items/LI-3` | Line item LI-3 in order O-81 | Remove line item if order state permits |
| `DELETE /v1/sessions/S-19` | Login session S-19 | Revoke that session |
| `DELETE /v1/inventory-reservations/R-27` | Inventory reservation R-27 | Release or remove reservation per contract |

The URI name does not automatically dictate all behavior. For example, if `/projects/P-7/members/U-12` is a **membership resource**, DELETE targets the membership. This **does not** require the server to delete the global user record.

### 4.1. A relationship can be an identified resource

Suppose a project API has:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "projectId": "P-7",
  "userId": "U-12",
  "role": "editor",
  "joinedAt": "2026-11-01T08:00:00Z"
}
~~~

When the client sends:

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 204 No Content
~~~

the deletion can be interpreted as **deleting an association resource**. Afterward:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
~~~

If the contract requires **read-after-delete consistency**, a GET response after a successful DELETE must reflect that the membership no longer exists at the specified read source. The resource `/v1/users/U-12` can still exist normally.

### 4.2. Do not use DELETE on a parent/root resource to implicitly delete a relationship

Ambiguous design:

~~~http
DELETE /v1/users/U-12 HTTP/1.1
X-Project-Id: P-7
~~~

If the desired action is only to **remove a user from a project**, targeting `/users/U-12` easily misleads readers into thinking the user is deleted. For relationships with identity, the association URI is usually clearer and easier to test.

**Do not put the decision of "what to delete" into an implicit header** when it can be identified via the target resource URI and a transparent contract.

## 5. DELETE Differs from Cancelling, Disabling, and State Transitions

Not every business operation labeled "delete" in a user interface should use DELETE.

| Business Need | Usually Suitable Representation | Reason |
| --- | --- | --- |
| Remove a member from a project | `DELETE /projects/{id}/members/{userId}` | Removes the association resource |
| Delete a file the user no longer needs | `DELETE /files/{id}` | Removes the file resource per policy |
| Temporarily **disable** an account | `PATCH /users/{id}` with `enabled: false` | Account still exists, only state changes |
| **Cancel** an order with recorded payments | `POST /orders/{id}/cancellation-requests` or equivalent action | Has business conditions and compensating steps |
| **Revoke** an API key | `DELETE /api-keys/{id}` or an explicit revoke operation | Choose based on lifecycle model and audit needs |
| Soft-delete and allow document recovery | `DELETE /documents/{id}` if contract defines it; provide separate restore mechanism | DELETE can remove the resource from active space while retaining data |
| Move a file's folder | `PATCH /files/{id}` | Changes an attribute; file is not deleted |

**Order example:** if DELETE `/orders/O-81` might lead clients to think the order is discarded, whereas the business really needs to record a **cancellation request**, verify conditions, refund money, and release inventory, model a **cancellation request** with its own status and ID.

Do not use GET to perform deletion because GET has **safe** semantics; browser prefetchers, crawlers, or caches can send GET without expecting data modification.

## 6. DELETE Responses: 200, 202, and 204

A successful DELETE is **not required to return a single status type**. The response should reflect the degree of completion and need to provide information.

| Status | When Suitable | Body |
| --- | --- | --- |
| **204 No Content** | Deletion has taken effect per contract, no extra content needed | **No response body** |
| **200 OK** | Operation has taken effect and server returns a representation describing status/outcome | Has status-describing content per contract |
| **202 Accepted** | Server accepts request but **has not yet completed the operation** | Can return URI/job ID for client tracking |

### 6.1. 204 when finished processing

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

The client must not invoke a JSON parser on a 204 response: **204 has no body**. HTTP headers can still carry appropriate metadata. Do not send `{"success": true}` or `null` in the body of a 204.

### 6.2. 200 when needing to explain the outcome

~~~http
DELETE /v1/sessions/S-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sessionId": "S-19",
  "revoked": true,
  "revokedAt": "2026-11-27T08:00:00Z"
}
~~~

This is a body describing **the state of a completed action**. When choosing 200, documentation must explain the result schema; do not confuse it with the deleted resource still being active.

### 6.3. 202 when deletion is a background task

Suppose deleting a workspace requires processing thousands of files, indexes, and downstream connections:

~~~http
DELETE /v1/workspaces/W-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 202 Accepted
Location: /v1/operations/DEL-19
Content-Type: application/json

{
  "operationId": "DEL-19",
  "state": "queued",
  "statusUrl": "/v1/operations/DEL-19"
}
~~~

The API in the example uses `Location` to indicate the tracking endpoint **by its own convention**, not because every 202 response must have Location. The client can call:

~~~http
GET /v1/operations/DEL-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "DEL-19",
  "state": "succeeded",
  "targetUri": "/v1/workspaces/W-81"
}
~~~

With 202, having **accepted the deletion request** does not guarantee deletion will ultimately succeed. You must publish how to detect `failed`, `cancelled`, retries, and state retention duration.

### Response codes must align with completion boundaries

If a system returns 204 as soon as it pushes work onto a queue, consumers may think deletion is finished. Define clearly **what has already taken effect** upon responding: removing the resource from the URI, revoking access, deleting physical content, downstream cleanup, or merely creating the task?

## 7. DELETE Errors to Distinguish

| Status | Common Meaning | How Client Handles |
| --- | --- | --- |
| **400 Bad Request** | Invalid URI/parameter/request | Fix request |
| **401 Unauthorized** | Missing valid authentication | Obtain appropriate credentials |
| **403 Forbidden** | Caller not permitted to delete | Do not retry infinitely; review permissions |
| **404 Not Found** | Target not found or server chooses not to disclose | Check URI and policy for deleted resources |
| **405 Method Not Allowed** | Target does not support DELETE | Read `Allow` header and operation contract |
| **409 Conflict** | Current business state does not allow deletion | Check constraints and dependent relationships |
| **410 Gone** | Target is no longer provided and server knows this state is likely permanent | Switch to flow for removed resources |
| **412 Precondition Failed** | Precondition such as `If-Match` failed | Re-read new copy before deciding whether to delete |
| **423 Locked** | Resource is locked per an API-supported mechanism, code typically associated with WebDAV | Check lock policy; do not assume every API uses this code |
| **429 Too Many Requests** | Quota/rate limit exceeded | Wait per policy; do not retry in bursts |
| **500/502/503/504** | Server/gateway error | Check state before retrying if outcome is uncertain |

### 404, 410, and repeated DELETE

- **404** does not confirm whether the target ever existed, and does not implicitly indicate a prior deletion occurred.
- **410** informs that the target is no longer available and the server knows that condition is likely permanent.
- Some APIs return **204 for repeated DELETE** so consumers treat "resource no longer exists" as the desired outcome.
- Do not rely on an undocumented response style; choose a convention and test clients strictly against that convention.

### 409 when business constraints exist

For example, disallowing deletion of a project that still has unsettled invoices:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/project-has-open-invoices",
  "title": "Project cannot be deleted",
  "status": 409,
  "detail": "There are unsettled invoices linked to this project."
}
~~~

The contract should state **the condition that must be resolved** rather than returning 500 for a known conflict. However, do not include sensitive project or invoice details in messages for unauthorized callers.

## 8. Conditional DELETE to Avoid Deleting Based on a Stale Version

Consider two actors editing the same resource:

1. Client A reads `GET /v1/documents/DOC-42` and receives ETag `"doc-v7"`.
2. Client B updates the document to version `"doc-v8"`.
3. Client A still wants to delete, yet its decision was based on the old version's content.

If deleted unconditionally, A could wipe out the version B just edited. **Conditional requests** help mitigate this risk:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
If-Match: "doc-v7"
~~~

When the current representation has a different ETag:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title": "Precondition failed",
  "status": 412,
  "detail": "The document has changed since it was last read."
}
~~~

The client re-reads the resource, verifies the current content, and **re-decides** before sending DELETE with the new ETag.

### Points that must be implemented properly

- Use `If-Match` with a **strong ETag** when protection against version-stale writes/deletes is required. `If-Match` evaluation uses **strong comparison** semantics.
- Check the precondition and execute deletion within an appropriate concurrency boundary; separating "check ETag" and "delete" into two unprotected steps still permits a **race condition**.
- With `If-Match: *`, the request requires the target to exist at the time the precondition is evaluated, per standard semantics.
- Do not confuse `If-Match` (preventing lost updates) with `If-None-Match` or cache validation.
- ETag and version checking are part of the **endpoint contract**. Do not fabricate fake ETags that the server cannot actually validate.

Conditional DELETE is especially important when resources change frequently, deletion is hard to reverse, or multiple systems operate concurrently.

## 9. Request Body with DELETE: Do Not Assume All Parties Support It

Unlike POST or PATCH, **content in a DELETE request has no generally defined semantics in HTTP**. Body content must not be assumed to alter the meaning or target of a DELETE request. Some implementations may choose to support a body via direct agreement, yet many clients, proxies, gateways, or servers may **not support, reject, or handle it differently**.

One risk of using DELETE with a body through inconsistent intermediaries is **message framing mismatch**, including issues that can lead to request smuggling. Therefore, under modern HTTP semantics, **clients should not generate content in a DELETE request unless the origin server has explicitly specified support and its own semantics; servers should not rely on assuming all intermediaries interpret it identically**.

Example to avoid in multi-party integration:

~~~http
DELETE /v1/orders/O-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reason":"customer_changed_mind","refund":true}
~~~

If the deletion business logic requires **reason, approver, refund policy, and complex side effects**, it is usually better to model a **cancellation/deletion request resource** or an action endpoint using POST:

~~~http
POST /v1/orders/O-81/cancellation-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: cancel-O81-20261127

{"reason":"CUSTOMER_REQUEST"}
~~~

That choice gives the body clear semantics, preserves request history, and avoids relying on DELETE body support across uncontrolled proxies.

## 10. Soft Delete, Hard Delete, Tombstone, and Restore

DELETE addresses the **effect on the target resource**, while actual storage is governed by policies and business requirements.

### 10.1. Soft delete

The server marks data as deleted:

~~~text
document_id = DOC-42
deleted_at = 2026-11-27T08:00:00Z
status = "deleted"
~~~

After the operation, a normal GET at the public URI can return 404 or 410 per contract; the data still exists for recovery, tracing, investigation, or retention compliance.

**Just because a database row still exists does not mean DELETE failed.** Yet if an API promises permanent erasure within a specific timeframe, retaining data contrary to policy is a contractual and operational issue to address.

### 10.2. Hard delete

The server deletes the record/file from primary storage. However, the concept of "hard delete" also needs scope:

- Only delete data in the primary database?
- Also delete object storage, search index, read replicas?
- On what schedule are copies in backups handled?
- Is there a deletion event so downstreams invalidate data?
- Are there obligations to retain certain audit data?

You cannot infer from **HTTP 204** that every system and backup has been erased if the contract does not state so explicitly.

### 10.3. Tombstone

A **tombstone** records a trace that a resource or relationship once existed and was deleted. In sync systems, tombstones help receivers avoid **accidentally reviving** deleted records from stale events or outdated replicas.

Example internal event:

~~~json
{
  "eventId": "EV-110",
  "eventType": "DocumentDeleted",
  "resourceId": "DOC-42",
  "version": 8,
  "deletedAt": "2026-11-27T08:00:00Z"
}
~~~

This is an illustrative business schema. To handle late-arriving data properly, you must design **version/sequence, deduplication, tombstone retention, and lost-event handling**. DELETE itself does not prescribe that synchronization mechanism.

### 10.4. Restore is not an "automatic reverse of DELETE"

If the system permits restoration, publish a separate operation, such as:

~~~http
POST /v1/document-restoration-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"documentId":"DOC-42","reason":"USER_REQUEST"}
~~~

Restoration can encounter name collisions, permission issues, versions, relationships, and data state conflicts; do not assume a PUT of the old content always restores all references and side effects completely.

## 11. DELETE Across Multiple Systems and Consistency

A resource may exist across multiple components:

~~~mermaid
flowchart LR
    C["Client"] -->|"DELETE document"| A["Document API"]
    A --> D["Primary database"]
    A --> O["Outbox"]
    O --> E["Event broker"]
    E --> S["Search index"]
    E --> K["Cache / downstream"]
    D --> R["Read replica"]
~~~

The server may commit in the primary database first, while replicas and auxiliary systems receive the deletion event afterward.

### 11.1. What is committed when returning 204?

A contract might define:

> Upon returning 204 for `DELETE /documents/{id}`, the resource is marked deleted in the primary source; queries via the primary read API no longer return that resource. Updates to search indexes and cross-region caches may complete asynchronously within the published freshness bound.

If the client requires **immediately never seeing the resource anywhere**, you must design read-after-delete consistency and measurable bounds, rather than merely saying "DELETE API succeeded."

### 11.2. Lost or duplicate events

If the database deleted the record yet the system crashed before emitting the event, the search index may keep showing stale data. A common solution is a **transactional outbox**: write the deleted state and event-publication intent in the same transaction, then have a worker dispatch the event.

Even so, the worker can deliver duplicates after a crash. Consumers need **idempotent event consumption**, versions, and reconciliation. "HTTP DELETE is idempotent" cannot be treated as guaranteeing all auxiliary systems process exactly once.

### 11.3. Cascade delete and dependencies

DELETing a project may involve members, files, access roles, and invoices:

- **Restrict:** disallow deletion while dependent resources remain, typically returning 409 with a clear reason.
- **Cascade:** delete dependent relationships/resources per published policy.
- **Detach:** keep dependent resources while removing their association with the project.
- **Archive:** take the project out of active use while preserving retained objects.

Which approach to choose depends on business needs. **Do not infer cascade behavior from URI shape.** For example, DELETE `/projects/P-7` does not automatically mean permanently deleting all associated documents and user accounts.

## 12. Caching, CDN, and Stale Data After DELETE

A GET may be served from cache while DELETE is processed at the primary origin. When successful, the API must clarify when copies stop returning stale content.

### HTTP caching semantics

- A DELETE response is **not a cacheable response under normal semantics**.
- When a cache receives a **non-error** response to DELETE, it must perform **invalidation** behaviors per caching rules for the target URI it manages.
- Yet a cache only invalidates data it knows about. One DELETE **does not mean** every CDN, browser cache, search index, or independent client cache updated instantaneously.

Suppose a client reads:

~~~http
GET /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
~~~

after DELETE. If it still sees the old copy, determine:

1. Does the read API go through a cache?
2. Is there a read replica or eventual consistency?
3. Does the cache key vary by authorization, language, or query?
4. Does the DELETE path traverse the same cache layer serving GET?
5. Does the system publish invalidation events to other consumers?

Solutions include configuring `Cache-Control` suited to sensitive data, controlled invalidation, ETag/versioning, tombstones, or disabling caching for special resource types. Do not set arbitrary long TTLs for data that the contract requires to disappear immediately after DELETE.

## 13. Security and Authorization for Executing DELETE

DELETE is a state-changing operation, potentially irreversible. Security must be designed around **resource, action, and tenant scope**.

| Risk | Mitigation Design |
| --- | --- |
| User guesses ID and deletes another user's resource | Authenticate and **check permission on the specific object** at the server |
| Read permission mistakenly reused to permit deletion | Separate read and delete scopes/roles; enforce action policy |
| Removing a user from a project interpreted as deleting the account | Clear membership URI model; test side-effect boundaries |
| DELETE URI invoked via GET/prefetch | Never build deletion side effects on GET paths |
| Sensitive IDs appear in logs | Avoid secrets/PII in URIs; control log scrubbing and retention |
| Network-error retry triggers deleting something else | Ensure business-level idempotency; track request IDs |
| Client queries deletion status of another tenant | Enforce authorization on operation/status resources |

**404 may be used instead of 403 in some policies so resource existence is not disclosed**, yet this must be consistent and not leak information via response bodies or processing time.

For particularly sensitive resources, **two-step approval, confirmation waiting periods, or audit logs** may be required. Those rules belong to the business contract; they are not default behaviors created by DELETE.

## 14. Reliability: Timeout After DELETE and Uncertain Outcome

Consider:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Resource API
    participant D as Database
    C->>S: DELETE /documents/DOC-42
    S->>D: Commit deleted state
    D-->>S: Success
    S--xC: 204 response lost
    Note over C: Client only sees timeout
    C->>S: DELETE /documents/DOC-42 again
    S-->>C: 204 or 404 per contract
~~~

Idempotent DELETE ensures repeated calls do not multiply the intended deletion effect, **yet the client cannot treat a timeout as proof the operation did not run**.

When deletion has external side effects beyond the target resource, design:

- **Idempotency by operation ID** if deletion triggers costly workflows.
- **Status lookup** for asynchronous deletion commands.
- **Bounded retries** after transient errors, with backoff and jitter; respect deadlines and quotas.
- **Observable final state**: whether the resource still exists, is deleted, or is processing.
- **Verification of events and side effects**: do not emit duplicate unwanted operations on repeated requests.

### DELETE and consistency on retry

If the first call returned 202 and the job is still running, subsequent DELETE calls need a clear policy:

- Return the existing operation ID.
- Return an "in-progress" status.
- Or reject the new request per published conflict rules.

Do not spawn multiple independent deletion jobs doing the same work if they could trigger duplicate side effects or race against each other.

## 15. Choosing DELETE or Creating an Operation Resource?

A decision approach:

~~~mermaid
flowchart TD
    A["Business need to 'delete'"] --> B{"Does target have a clear resource URI?"}
    B -- "No" --> C["Revisit resource model and intent"]
    B -- "Yes" --> D{"Is the goal to remove current resource/relationship?"}
    D -- "No" --> E["PATCH or POST action / workflow resource"]
    D -- "Yes" --> F{"Can completion be confirmed immediately?"}
    F -- "Yes" --> G["DELETE and 204/200 on success"]
    F -- "Not yet" --> H["DELETE and 202 + tracking URI,<br/>or POST to create deletion request"]
    C --> I["Finalize permissions, states, retries, data"]
    E --> I
    G --> I
    H --> I
~~~

Examples:

| Need | Suggested Option | Notes |
| --- | --- | --- |
| Remove a member from a group | DELETE target membership | Keeps user and group intact |
| Delete a personal document | DELETE target document | Publish soft/hard delete, impact on versions and links |
| Lock an account for 24 hours | PATCH state or POST action | Object still exists, not "delete" |
| Cancel a paid order | POST cancellation request | Track refunds and compensating steps |
| Delete a very large workspace | DELETE → 202 or POST deletion job | Need task tracking and completion boundary |
| Request personal data erasure across multiple systems | Create an erasure request with ID and verification workflow | Must distinguish request intake from deletion completion across committed scope |

**There is no single mandatory representation for every domain.** Choose consistently with the resource model, consumer expectations, and ability to prove outcomes.

## 16. Complete API Contract Example: Removing a Project Member

### 16.1. Business context

Project P-7 has member U-12. An administrator wants to **remove membership**, without deleting U-12's account. Membership carries role, join date, and project association; in the API, membership is identified by the URI:

~~~text
/v1/projects/{projectId}/members/{userId}
~~~

### 16.2. Defining the operation

| Item | Proposed Contract |
| --- | --- |
| **Method** | DELETE |
| **Target URI** | `/v1/projects/P-7/members/U-12` |
| **Meaning** | U-12 is no longer a member of P-7 |
| **Excludes** | Does not delete user U-12, does not delete project P-7 |
| **Permission** | Caller has permission to manage members of P-7 |
| **Constraint** | Cannot remove the last member with admin rights if rule requires |
| **Synchronous success** | 204 No Content |
| **Repeated delete** | 404 if membership no longer exists, per contract |
| **Invalid state** | 409 Conflict if governance constraint is violated |
| **Concurrency** | Can support If-Match based on membership ETag |
| **Audit** | Record caller, removed member, project, and timestamp |

### 16.3. Request and response

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
If-Match: "membership-v4"

HTTP/1.1 204 No Content
~~~

Suppose user U-12 is the sole administrator of P-7:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/last-project-admin",
  "title": "Cannot remove the last project administrator",
  "status": 409,
  "detail": "Assign another administrator before removing this member."
}
~~~

### 16.4. Verifying the outcome

After receiving 204, the client can verify:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
~~~

At the same time:

~~~http
GET /v1/users/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"U-12","status":"active"}
~~~

This scenario accurately illustrates **deleting a business association**: the membership disappears while the global user still exists. If the API uses eventual consistency for read sources, timing and verification rules must be adjusted to match the agreed data freshness level.

## 17. Testing DELETE Properly Against the Contract

A useful test suite should check **resource state after the request**, not just the response code:

| Scenario | Result to Verify |
| --- | --- |
| DELETE existing target, authorized | Returns 204/200 matching schema; resource is no longer active at URI per commitment |
| Repeated DELETE | Causes no duplicate business effect; status follows convention |
| DELETE non-existent target | 404/410/204 per contract; alters no other resource |
| DELETE lacking authentication/permission | 401/403 or hiding 404; does not delete |
| DELETE with stale ETag | 412 and preserves newer version |
| DELETE violating business constraint | 409, states safe reason without corrupting data |
| DELETE while GET is reading | Consistent per policy, never returns corrupted data or half-applied state |
| Response lost after commit | Safe retry, verifiable final outcome |
| Soft delete | GET/list/restore obey policy; audit retained within scope |
| Async delete | 202 has operation ID; tracks succeeded/failed; avoids duplicate tasks |
| Delete resource with dependencies | Restrict/cascade/detach matches specification, no out-of-scope deletion |
| Slow cache or read replica | Post-delete freshness meets published target |
| Delete membership | Relationship removed; user and project remain |

Also test **two concurrent DELETE requests**, DELETE racing with PATCH/PUT, rolling deploys causing timeouts, brokers delivering duplicate events, and clients calling through proxies with different HTTP versions. When operations span multiple systems, inspecting **logs/traces, audits, and downstream data** is essential.

## 18. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Thinking DELETE forces permanent deletion of all data | Confuses HTTP semantics with storage policy | Document hard/soft delete, backups, retention, and observable outcomes |
| DELETE `/users/U-12` to remove U-12 from a project | Target URI suggests deleting the user | Model a separate membership resource |
| Using GET `/delete/{id}` | GET is safe, can be prefetched/crawled | Use DELETE or POST per semantics |
| DELETE body carries an entire workflow expected to work through all proxies | DELETE content has no universal semantics, compatibility risks | Use an operation resource or POST action if a complex body is needed |
| Returning 204 when only queueing the delete job | Clients may believe deletion finished | Use 202 with status monitor, or clearly state boundaries |
| Returning 204 with `{"success":true}` | 204 has no body | Return empty 204 or 200 with body |
| Retrying after timeout triggers cascading deletion multiple times | Uncontrolled side effects | Deduplication, operation IDs, transactions, and reconciliation |
| Only deleting from DB, ignoring cache/search data | Clients still see deleted resource | Sync/invalidation and freshness contract |
| Not checking per-resource permissions | Can delete another tenant's objects | Object-level authorization |
| No rules for deleting resources currently in use | Broken references or business corruption | Intentional restrict/cascade/detach |
| Assuming second DELETE must return the exact same status as the first | Confuses idempotency with identical responses | Document 204/404/410 and check final state |

## 19. Self-Check Questions

**Question 1.** A user sends `DELETE /v1/files/F-9` and receives 204. What can be concluded for certain about whether that file still exists in backups?

**Question 2.** A system uses `DELETE /v1/projects/P-7/members/U-12`. Which resource is the target? Does user U-12 need to be deleted?

**Question 3.** Two DELETEs to the same URI receive 204 and 404 respectively. Does this break idempotency?

**Question 4.** DELETing a workspace takes 10 minutes. Can 204 be returned immediately after enqueuing the job? What design is needed so clients understand the state?

**Question 5.** Client A reads document version v7; client B edits it to v8; client A wants to delete only if the document has not changed. Which HTTP precondition should be used?

**Question 6.** The API supports soft delete, yet the search index still returns the old document 5 minutes later. Which DELETE semantics and agreements does this relate to?

**Question 7.** Why does putting refund reasons and complex operation lists in a DELETE body pose risks for systems traversing multiple proxies?

### Suggested Answers

1. **Cannot conclude** backup data was deleted. 204 confirms the operation completed per the **DELETE contract**, whereas physical/backup deletion policies must be published separately.
2. The target is **U-12's membership in P-7** if the API models it that way; do not delete user account U-12.
3. **No**; idempotency refers to the intended effect on state, not requiring identical responses.
4. If the work is truly incomplete, **202 Accepted** with operation status is appropriate; an API can also create a separate deletion job resource.
5. **If-Match** with the read strong ETag; the server returns **412 Precondition Failed** if the resource changed.
6. Relates to **caches/read replicas, deletion events, and data freshness**. The contract must clarify when read sources reflect the deletion.
7. DELETE request content has no universal semantics in HTTP; intermediaries may handle it differently, causing compatibility or security bugs. A **POST creating an operation resource** is usually clearer.

## 20. Checklist When Designing DELETE for an Integration API

- [ ] Target URI identifies **the exact resource**: primary resource, member, relationship, or lifecycle object.
- [ ] Semantics are described as **removing the association with the target resource**, not defaulting to physical deletion across all systems.
- [ ] Clearly distinguished how DELETE differs from business **cancel**, **disable**, **revoke**, **archive**, or **restore**.
- [ ] **200/202/204** responses match completion boundaries; 204 has no body, 202 has a way to track status.
- [ ] Repeated DELETE behavior for an already-absent resource is specified; clients understand idempotency properly.
- [ ] Policies exist for **404, 410, 409, 412, 401/403, 429**, and 5xx errors.
- [ ] **If-Match** can be used when avoiding deletion based on stale versions; checks prevent race conditions.
- [ ] Does not depend on a DELETE body without direct support agreements and infrastructure compatibility.
- [ ] **Soft/hard delete, tombstone, backup, retention, and restore** policies are published where relevant.
- [ ] Dependency constraints and **restrict/cascade/detach** behaviors are specified; no out-of-scope cascading deletes.
- [ ] Mechanisms exist for **cache invalidation**, downstream sync, and post-DELETE freshness thresholds.
- [ ] Delete permissions are verified by caller, resource, tenant, and state; sensitive data is protected.
- [ ] Timeouts and retries after commit do not cause unintended duplicate changes/event emissions.
- [ ] Tests verify **resource state and side effects** before/after network errors, not just HTTP status.

---

**Key takeaway:** DELETE is a request to remove the association between **the target URI and its current resource/functionality**; when the target URI represents a relationship, DELETE can be used to **remove that relationship** without deleting the related entities. DELETE is **unsafe yet idempotent**, can return **200, 202, or 204** depending on completion level, and **does not mean physically erasing all data**. A solid integration contract must clarify **target, permissions, post-deletion state, repeat handling, version preconditions, and data synchronization**, so clients operate safely even when the network fails.
