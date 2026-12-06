# Distinguishing Version Conflicts from 409 Business Conflicts

Two employees concurrently open the same order to edit it. Lan reads version 7; Minh reads the same version 7. Minh updates the shipping address and saves version 8; a few seconds later Lan submits her edit based on stale data. If the server accepts unconditionally, Minh's change can suffer a **lost update**. In another scenario, Lan is viewing the exact latest version yet tries to cancel an order already handed over to the carrier; this action is forbidden by **business rules**, not a stale version.

Both errors might casually be called "conflicts" in code, but a REST API contract must distinguish:

- **`412 Precondition Failed`:** an HTTP precondition supplied by the client, such as `If-Match` with the ETag of the read version, **no longer holds**. The client should fetch the new state and decide how to merge changes.
- **`409 Conflict`:** the request cannot complete because of **a conflict with the current state of the target resource**; for example, a shipped order cannot be cancelled, a status cannot move backward, or a unique name is already taken. When HTTP preconditions are not used, an API might also use 409 for a clearly defined custom version-check contract, yet the two cases should not be conflated.

This lesson sits in the **Conditionals and Concurrency** chapter of module **INTEGRATION_API_REST**. Learners connect resource/URI semantics, `GET`/`PUT`/`PATCH`/`DELETE`, HTTP status codes, ETags, optimistic locking, caching, idempotency, OpenAPI, authn/authz, and Java/Spring testing to build clear data-concurrency contracts and prevent lost updates.

## 1. Objectives and Foundational Vocabulary

| Term | Meaning | Example |
|---|---|---|
| **Resource** | Business object identified by a URI | `/api/v1/orders/ord-1001` |
| **Representation** | Snapshot of resource state returned in a response | Order JSON after applying permissions and content negotiation |
| **Validator** | Value helping determine whether a representation changed | `ETag: "v7"` |
| **Conditional request** | Request carrying a precondition the server must check before executing | `If-Match: "v7"` |
| **Optimistic concurrency control** | Update only if current version still matches, without locking across the entire user editing session | `UPDATE ... WHERE version = 7` |
| **Lost update** | One change overwrites another person's valid edit due to a stale read | Lan overwrites the address Minh just updated |
| **Business conflict** | Action incompatible with current business state or constraints | Cannot cancel a shipped order |
| **Idempotency** | Repeating the same request has the intended effect of one execution, per method semantics or extra contract | Retrying DELETE creates no extra deletion effects |

**Invariant to achieve:** a conditional request mutates data only when the precondition still holds, the check and write happen **atomically**, and clients receive feedback clear enough to choose: reload, merge, adjust business target, or stop.

## 2. Three Codes to Distinguish: 409, 412, and 428

| HTTP Status | Standard Meaning | Typical Scenario | What Should the Client Do? |
|---|---|---|---|
| **`409 Conflict`** | Request conflicts with the current state of the target resource | Cancelling a shipped order; duplicate resource name within uniqueness scope; invalid state transition | Inspect business rules/new state; adjust request or pick a valid action |
| **`412 Precondition Failed`** | One or more conditions in the request evaluated to false | `If-Match: "v7"` while current representation is `"v8"` | Re-GET; compare diffs; merge or ask user to decide |
| **`428 Precondition Required`** | Server **requires** the request to be conditional, and the request omitted it | Edit endpoint requires `If-Match` but client omitted it | Fetch current ETag and resend request with precondition |

**Note:** `428` is defined in RFC 6585; not every API is required to use it. `412` arises from a **submitted HTTP precondition that failed**, distinct from `409` describing a business state conflict. Endpoints may mandate every update carry an ETag to guard against lost updates.

### 2.1. Quick Decision Table

| Case | Typically Appropriate Code | Why |
|---|---|---|
| Client sends `PATCH` with stale `If-Match` | **412** | HTTP precondition no longer holds |
| Client omits `If-Match`, endpoint requires it | **428** | Missing overwrite-protection precondition |
| Holds latest ETag, yet order is `SHIPPED` so cancellation is barred | **409** | State rule conflict |
| Client sends JSON with wrong type or unparseable syntax | **400** | Not a version/business conflict |
| Parsed request violates value rules independent of current state | **422** if contract uses it | Unprocessable input; do not default to 409 |
| Missing valid credentials | **401** + `WWW-Authenticate` | Do not expose protected state before authenticating |
| Unauthorized to edit target | **403** or **404** to hide | Never leak ETag or state to unauthorized callers |
| Resource nonexistent or hidden | **404** | Not every bad ID is a conflict |
| Database outage, service unavailable | Appropriate **5xx** | Client did not cause failure via stale version |

Design decisions should not rest solely on exception class names. For example, an ORM `OptimisticLockException` can stem from an **invalidated HTTP precondition** or an internal write race; the server must inspect **the request contract and actual cause** before choosing the HTTP status.

## 3. How Do ETag and If-Match Work?

An ETag is an **entity tag**, a validator provided by the server for a representation. It is an **opaque value to the client**: clients should send it back verbatim in conditional requests without inferring that `7` in `"v7"` is a database version.

A simple flow:

```http
GET /api/v1/documents/doc-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"
Cache-Control: private, no-store

{
  "id": "doc-42",
  "title": "Báo cáo tháng",
  "status": "DRAFT",
  "version": 7
}
```

The client edits the title and sends:

```http
PATCH /api/v1/documents/doc-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
If-Match: "v7"
Content-Type: application/merge-patch+json

{"title": "Báo cáo tháng - hoàn chỉnh"}
```

If the resource is still at the version corresponding to ETag `"v7"`, the server can update successfully:

```http
HTTP/1.1 204 No Content
ETag: "v8"
Cache-Control: no-store
```

A `204` response **has no body**. The new ETag, if sent, must represent the resource's new representation per contract. Formats like `"v7"` are illustrative only; real systems may use hashes/versions shielded from unsafe assumptions about representation variants.

If Minh updated earlier, the current ETag is `"v8"`. The `If-Match: "v7"` condition no longer matches, so Lan's request **is not executed**:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "detail": "Reload the resource and review the changes before retrying.",
  "code": "STALE_RESOURCE_VERSION"
}
```

**Important:** the 412 error here occurs because `If-Match` evaluated to false, **not** because the server detected a duplicate title or missing permissions. The client can use the latest changes to merge, rather than blindly grabbing the new ETag and overwriting with the same payload without checking diffs.

### 3.1. Strong and Weak ETags

| Example | Type | Usable with If-Match? |
|---|---|---|
| `ETag: "a7f2"` | Strong ETag | Yes, per strong comparison rules |
| `ETag: W/"a7f2"` | Weak ETag | **Does not match** under `If-Match` because `If-Match` requires strong comparison |
| `ETag: "v7"` | Syntactically strong ETag | Yes, if server guarantees the validator accurately represents the returned version |

Weak ETags are useful for cache revalidation when two representations are semantically equivalent though bytes differ; they are **insufficient for lost-update control via `If-Match`**. A header like:

```http
If-Match: W/"v7"
```

will not match a current strong ETag under strong comparison. Never manually strip `W/` and treat them as equal.

### 3.2. Multiple ETags and the `*` Character

Per HTTP, `If-Match` can contain a list of entity tags or `*`:

```http
If-Match: "v7", "v8"
```

The condition succeeds when **at least one strong ETag** matches the current representation. `If-Match: *` tests whether a current representation exists for the resource; it **does not prove the client holds the latest version**. If a product requires a specific ETag to prevent lost updates, enforce an input policy on the endpoint; never assume `*` equals a versioned ETag.

### 3.3. When Is an ETag Not Simply a Version Number?

An ETag is a validator of the selected representation, not by default a table row version. An API may return different representations depending on:

- `Accept`/`Accept-Language`, media type, or API version.
- Role/tenant: Admin sees different fields from Viewer.
- Projections: an endpoint allowing field selection.
- Aggregated content from multiple tables/services where only some columns have versions.

If the same `"v7"` is used for two responses with differing content, or data changes without incrementing version, the validator becomes inaccurate. When necessary, build ETags from **the full representation version** or design a consistent write-safe version token documented clearly. In particular, never use one actor's ETag to validate a representation containing another actor's data.

## 4. Two-Client Lost Update Experiment

```mermaid
sequenceDiagram
  participant A as Lan - Client A
  participant S as Document API
  participant B as Minh - Client B
  A->>S: GET /documents/42
  S-->>A: 200, ETag "v7"
  B->>S: GET /documents/42
  S-->>B: 200, ETag "v7"
  B->>S: PATCH title=B, If-Match "v7"
  S->>S: Check permissions + CAS version=7
  S-->>B: 204, ETag "v8"
  A->>S: PATCH title=A, If-Match "v7"
  S->>S: Current version=8
  S-->>A: 412 Precondition Failed
  A->>S: GET /documents/42
  S-->>A: 200, ETag "v8", title=B
  Note over A,S: User reviews and merges before retrying
```

Optimistic concurrency does not block **all** concurrent work: two users can still edit on their clients, while each write succeeds only if its precondition still holds. That is ideal for REST APIs avoiding long locks between GET and PATCH; in exchange, clients must provide conflict-resolution UX.

### 4.1. What Happens Without Sending If-Match?

```text
10:00:00  Lan GETs title="Báo cáo tháng" (version=7)
10:00:01  Minh GETs version=7
10:00:05  Minh PATCHes title="Báo cáo đã duyệt" → version=8
10:00:10  Lan PATCHes title="Báo cáo nháp" unconditionally
10:00:11  Server writes version=9; Minh's edit is lost
```

To lower risk, the API can reject unconditioned updates with `428 Precondition Required`, especially for full-replacing `PUT`s or `PATCH`/`DELETE` operations that risk erasing important changes.

### 4.2. If-Match Does Not Guarantee Two Business Actions Can Both Succeed

Suppose Lan and Minh both try to book the last room by sending **two separate booking creation requests**. Each booking is a new resource with its own potential ETag. Versioning individual bookings does not prevent **overbooking**. You need consistency constraints on the shared resource (room/slot), transactions/isolation, or suitable unique constraints, returning business conflict `409` once capacity is taken.

**Optimistic locking on one object does not replace cross-object business invariants.**

## 5. When to Return 409 Conflict?

Per HTTP Semantics (RFC 9110), `409 Conflict` indicates the request could not be completed due to **a conflict with the current state of the target resource**. The server should include enough information (within permission bounds) for the user to recognize the conflict source and fix the request.

### 5.1. An Order Cannot Be Cancelled After Shipping

```http
POST /api/v1/orders/ord-1001/cancellations HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{"reason": "Customer requested"}
```

Suppose the server authenticated and verified the user is authorized to act on the order, yet the order is already `SHIPPED` and product policy forbids cancellation:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "An order that has been shipped cannot be cancelled.",
  "code": "ORDER_STATE_CONFLICT",
  "currentStatus": "SHIPPED",
  "allowedActions": ["request_return"]
}
```

`currentStatus` and `allowedActions` are application-defined extensions. Include them only if the actor **is authorized to know** that state. For a cross-tenant caller, never return `"SHIPPED"` to explain a 409; reject authorization first.

### 5.2. Name Already in Use

For example, a workspace allows only one active folder named `Invoices`. Creating a second folder with the same name violates a business uniqueness constraint:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/folder-name-conflict",
  "title": "Folder name is already in use",
  "status": 409,
  "code": "FOLDER_NAME_CONFLICT"
}
```

This is not a missing-ETag request. The client can pick another name. If the product permitted duplicate names, this error would not exist; HTTP codes must reflect **real constraints**, rather than assuming every database unique constraint maps to a public 409.

### 5.3. Other 409 Examples

| Scenario | Reason for 409 | Reasonable Action |
|---|---|---|
| Transitioning `CANCELLED → SHIPPED` disallowed | Current state forbids transition | Change workflow, do not refresh token |
| Booking an already-reserved seat | Resource claimed per business invariant | Pick another seat or refresh availability |
| Deleting a project containing mandatory retained data | State and dependencies block deletion | Resolve dependencies per policy |
| Resending `Idempotency-Key` with **different payload** | Key already bound to another intent per API contract | Use a new key for a new operation; never create wrong record |
| Restoring a document whose name was taken | Uniqueness constraint across active resources | Rename or pick a resolution mechanism |

Some constraints suit `422` better than `409` if the issue lies entirely in **input values** independent of current state. Establish stable semantics rather than letting one service return 409 and another return 422 for the same error class.

## 6. Can Both 409 and 412 "Seem Correct"?

Yes, depending on requirements. Ask: **which HTTP precondition did the client supply?**

| Request or Implementation | Response to Consider | Explanation |
|---|---|---|
| `PATCH /documents/42` with `If-Match: "v7"` while current ETag is `"v8"` | **412** | HTTP precondition no longer holds, even if optimistic locking is also used |
| `PATCH` without HTTP precondition; body contains `"version": 7` and server enforces a custom business version contract | Possibly **409** per custom contract | `"version"` in JSON **does not automatically become HTTP `If-Match`** |
| `PATCH` with matching `If-Match: "v8"`, yet document is `APPROVED` and uneditable | **409** | Version matches, yet business state transition is disallowed |
| `DELETE` with mismatched `If-Match` | **412** when precondition evaluates false | Prevents deleting a newly edited version |
| `POST` creating an already-taken resource name without precondition | Usually **409** | Duplicate object/name per business rules |
| `PUT /resources/id` with `If-None-Match: *` when representation already exists | **412** | Create-only precondition fails |
| API requires `If-Match` but request omits it | **428** | Demands precondition for concurrency protection |

**Critical boundary:** Spring Data's `OptimisticLockingFailureException` or JPA's `OptimisticLockException` **does not dictate the HTTP status by itself**. A request carrying `If-Match` that fails should map to 412 when semantically accurate; an internal unconditioned operation may report 409 or be handled per contract. Never adopt a blanket rule that "every `@Version` exception is 409."

### 6.1. Evaluation Order of Permissions, Business Rules, and Preconditions

There is no universal rule that "in every request, 412 must precede all 409s." HTTP requires servers to evaluate preconditions **after normal request checks** and before performing the action; if an unconditioned request would already fail with a non-2xx/412 error, preconditions might not be evaluated per semantics. Therefore:

- **Authenticate and authorize** before revealing ETags, state, or sensitive business conflicts.
- **Check HTTP preconditions** per RFC 9110 and endpoint contract before mutating the resource.
- **Business checks** and updates must form a concurrency-safe decision; never handle a state conflict by mutating data first and returning 409 afterward.
- If a resource is both stale and in a non-editable state, the response depends on valid classification and check order; the API should document predictable, non-leaking behavior.

For instance, an actor unauthorized to read tenant B's order—even if guessing a valid ETag—must never receive `412` to probe B's version. Enforce authorization first and return `403/404` per policy.

## 7. Related HTTP Preconditions

| Request Header | Common Purpose | If Condition Fails / Matches |
|---|---|---|
| **`If-Match`** | Execute only if current representation matches a strong ETag; ideal for preventing lost updates on writes/deletes | Typically **412** on state changes |
| **`If-Unmodified-Since`** | Execute only if resource was not modified after given timestamp | **412** if condition evaluates false |
| **`If-None-Match`** | GET/HEAD: cache revalidation; creation: `*` to create only if absent | **304** for GET/HEAD when condition is false; **412** for other methods when condition is false |
| **`If-Modified-Since`** | GET/HEAD: return representation only if modified after timestamp | **304** when unchanged per condition |

### 7.1. Preferring Strong ETag Over Last-Modified for Lost Updates

`Last-Modified` typically has one-second resolution in HTTP, so two rapid edits within the same second may go undistinguished. Moreover, timestamps can originate from different clocks. `If-Match` with **consistently issued strong ETags** is generally better at preventing lost updates.

If both `If-Match` and `If-Unmodified-Since` appear on the same request, HTTP defines evaluation precedence: `If-Match` is evaluated per semantics and `If-Unmodified-Since` is ignored when `If-Match` is present. Never write middleware evaluating conditions in random order.

### 7.2. If-None-Match: * for Non-Overwriting Creation

```http
PUT /api/v1/documents/doc-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
If-None-Match: *
Content-Type: application/json

{"title":"Tài liệu mới"}
```

This condition instructs the server to execute only if the URI currently has no representation. If the resource already exists, when `If-None-Match` evaluates false, return `412 Precondition Failed` (do not convert to 409 merely because "resource exists"). For GET using `If-None-Match`, matching typically yields **`304 Not Modified`** instead of 412.

If an API uses `POST /documents` where the server picks the ID, duplicate business names can still return 409; the two patterns do not contradict because **the HTTP conditions differ**.

### 7.3. 304 Not Modified Is Not a Concurrent Write Error

`304` is a cache/revalidation response for GET/HEAD containing no representation body. When distinguishing 409/412, avoid confusing `If-None-Match` on GET returning 304 with `If-Match` on PATCH returning 412. If representations vary by role/tenant, the origin must authenticate and select the right representation **before** evaluating validators; never validate one actor's ETag against another actor's cache.

## 8. Atomicity Principle: Check and Write Must Share One Boundary

Dangerous anti-pattern:

```text
1. SELECT version FROM documents WHERE id = ?   → 7
2. Compare with If-Match "v7"                   → matches
3. Another request UPDATES version to 8
4. UPDATE documents SET title = ... WHERE id = ?
5. Client receives 204 despite overwriting the latest edit
```

The bug is at step 4: the write fails to constrain the checked version. Use **atomic compare-and-swap** (CAS) or appropriate locks/transactions.

### 8.1. PostgreSQL: Conditional Update on Version

Suppose documents have `DRAFT` status, tenant, and version number:

```sql
-- Abbreviated DDL, not a complete production migration.
CREATE TABLE documents (
    id          uuid NOT NULL,
    tenant_id   uuid NOT NULL,
    title       text NOT NULL,
    status      text NOT NULL,
    version     bigint NOT NULL DEFAULT 1,
    updated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id)
);

-- Update must match tenant, version, and business condition simultaneously.
UPDATE documents
SET title = :new_title,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND status = 'DRAFT'
RETURNING id, version, updated_at;
```

In PostgreSQL, `UPDATE ... WHERE ... RETURNING` is atomic for the matching row. If two requests start from version 7, only the request reaching version 7 first updates to 8; the other will not overwrite version 7. The application must inspect **0 rows updated** for the true cause rather than blindly assuming 412.

### 8.2. 0 Rows Updated Is Not Enough to Classify the Error

A 0-row result can mean:

1. No document exists in the accessed tenant.
2. Actor lacks permission on the document.
3. Version moved from 7 to 8.
4. Document is now `APPROVED` and no longer editable.
5. Another transaction just modified or deleted the resource.

Therefore, after failure, re-read **within the authorized scope** or use a strong enough transaction/lock/conditional-mutation strategy to classify:

- `404`/`403` when the resource does not exist or is hidden/unauthorized.
- `412` when the submitted HTTP `If-Match` **no longer matches** at evaluation time.
- `409` when version matches yet business state blocks the action.

If an independent transaction changed both status and version simultaneously, 412 may occur after the race; clients will not inevitably see 409 for the same action. What matters is **never executing an invalid write and never leaking unauthorized state**.

### 8.3. Constraints and Transactions Remain Necessary for Business Invariants

Row-level optimistic version locking does not protect cross-row or cross-service invariants. For instance, two requests both observe "seat A1 is free," and each intends to insert a separate booking row. Without a unique constraint or proper reservation mechanism in the database, both can succeed even though each booking has its own version.

Solutions depend on the problem: unique constraints per seat and showtime, transaction isolation/locking, optimistic versions on a shared aggregate, reservation tokens, or compensating workflows. When a unique constraint fails due to another booking, the API can return 409 **if it is a permissible business conflict**, without exposing raw SQL error messages to clients.

## 9. Distinguishing 409/412 Across PUT, PATCH, DELETE, and POST

| Method/Operation | Contention Example | Design Approach |
|---|---|---|
| **PUT** replacing full resource | Client resubmits stale representation and drops newer fields | Require `If-Match`, return 412 on stale ETag; 428 if missing per policy |
| **PATCH** partial update | Two users edit same field; even different fields can conflict on version | Use `If-Match` and CAS; 412 if unmet; auto-merge only when semantics are well understood |
| **DELETE** | User deletes a document just edited by a colleague | Use `If-Match` to avoid deleting based on stale state; return 412 on mismatch |
| **POST** creating cancellation resource | Order is already `SHIPPED` | 409 due to state machine, even without ETag; support idempotency if clients may retry |
| **POST** creating booking | Seat/timeslot already claimed | 409 on current state conflict; DB constraint guards race |
| **PUT** creating resource with client-chosen URI | ID already exists, request carries `If-None-Match: *` | 412 if precondition false, no overwrite |
| **GET** with `If-None-Match` | Representation unchanged | 304 to save bandwidth, neither 409 nor 412 |

### 9.1. PUT, PATCH, and Idempotency

Under HTTP, `PUT` and `DELETE` are idempotent in **intended effect**, yet idempotency **does not stop lost updates** between two users submitting different payloads. `PATCH` is not idempotent by default, though a field-setting PATCH can be designed idempotently. Use `If-Match` independently of whether the method is idempotent.

A `PATCH` retried with an old `If-Match` after the first attempt already succeeded can receive 412 because the ETag changed. That does not mean the server updated twice; the client must look up the outcome or use operation/idempotency semantics when needed. Never blindly refresh the ETag and retry an important operation without checking state after the first attempt.

## 10. Error Contracts with Problem Details

RFC 9457 recommends **Problem Details**, usually with `Content-Type: application/problem+json`. One shared structure can differentiate errors via `type`/`code`.

### 10.1. 412 Response

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-412-a1

{
  "type": "https://api.example.com/problems/stale-resource-version",
  "title": "Resource version changed",
  "status": 412,
  "detail": "The resource has changed since you last read it.",
  "code": "STALE_RESOURCE_VERSION",
  "requestId": "req-412-a1"
}
```

Do not disclose the current ETag to an actor unauthorized to view the resource. For authorized actors, you may include a `self` link to re-GET or expose new version info if reviewed in the contract. **HTTP 412 requires no specific body**; Problem Details is a design choice that does not alter the status meaning.

### 10.2. 409 Response

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-409-b2

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "This order can no longer be cancelled.",
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-409-b2"
}
```

### 10.3. 428 Response

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Read the resource and send its ETag in If-Match.",
  "code": "IF_MATCH_REQUIRED"
}
```

`type`, `title`, `status`, and `detail` are standard Problem Details members; `code` and `requestId` are **API-defined extensions**. Clients should switch on HTTP status + stable codes, never parsing descriptive prose or Java exception messages.

## 11. Client Handling: What to Do for Each Error?

| HTTP Status | Should Client Immediately Retry Identically? | Appropriate Action |
|---|---|---|
| **412** | **No** | GET current copy, diff, merge, or ask user to decide; then use new ETag |
| **409** | Usually **no** | Display business conflict and alternatives; retry only once state is properly resolved |
| **428** | Do not resend without precondition | GET/HEAD to fetch current ETag (if HEAD supported), then include `If-Match` |
| **401** | Follow allowed auth flow | Supply valid token / bounded refresh; never confuse with conflict |
| **403/404** | Do not retry to "probe resources" | Stop / show lacking permissions or undisclosed resource |
| **429/503** | Follow backoff and idempotency policies | Honor `Retry-After` when provided, avoid retry storms |

### 11.1. UI Flow Upon Receiving 412

```mermaid
flowchart TD
  Edit[User edits document based on ETag v7] --> Send[PATCH + If-Match v7]
  Send --> Resp{Response?}
  Resp -- 2xx --> Success[Save succeeded; update ETag/state]
  Resp -- 412 --> Reload[GET new representation + ETag]
  Reload --> Diff[Compare old copy, local edits, and new copy]
  Diff --> Choice{Choose resolution}
  Choice -- Use new copy --> Abandon[Discard old edits]
  Choice -- Mergeable --> Merge[User confirms merged copy]
  Merge --> Retry[PATCH with new ETag]
  Retry --> Resp
  Choice -- Unresolvable --> Halt[Save local draft or request support]
  Resp -- 409 --> Business[Show business conflict and valid actions]
```

Never implement "GET latest and automatically re-PATCH the entire old payload" because that **bypasses lost-update protection** and silently overwrites someone else's edit. For real-time collaborative editing, different strategies (field-level merge, CRDT/OT, or collaborative editing services) may be needed, rather than expecting ETags alone to resolve merges.

## 12. Security, Permissions, and Information Disclosure Limits

Some endpoints use predictable IDs. If someone in tenant A calls PATCH on B's document:

- Never return B's current ETag inside a 412 body.
- Never return `409: document is already APPROVED` if the actor lacks permission to see that state.
- Return `403` or `404` per hiding policy consistently across GET, PATCH, DELETE, and search.
- Derive tenant context from verified membership/session/token, never from a client-sent `tenantId` in JSON.
- Atomic update queries must bind tenant and permissions, not just version.
- Never treat `If-Match` as an auth token; guessing or knowing an ETag **does not** grant write permission.

### 12.1. ETag Is Not a Secret

An ETag is a validator, not a credential. While avoiding unnecessary metadata leaks is wise, security should never rely on ETags being unguessable. If a workflow needs nonces or capability tokens, design and manage them separately with matching security guarantees.

### 12.2. HTTP Caching and 304

GET can return `ETag` for HTTP cache revalidation. For private or tenant-scoped responses, set an appropriate `Cache-Control`, such as `no-store` or `private, no-cache` per policy. When returning `304`, the origin must authenticate/authorize and select the right representation for the actor **before** concluding "not modified." Tenant A's ETag can never validate tenant B's cache.

After a successful update, invalidate caches, search indices, and read models consistently; a `204` from PATCH does not automatically sync application/Redis/CDN caches. Do not let stale caches hand clients old ETags and push them into unnecessary 412 loops.

## 13. Spring Boot Implementation: If-Match and Conflict Handling

Examples use **Spring Boot 3, Spring MVC, and Spring Security** in a stateless REST style. `DocumentRepository`, `DocumentPolicy`, `TenantResolver`, and `DocumentDto` are **application components to implement**, not a complete project. Example contract: GET returns strong ETag `"vN"`; PATCH requires **a single specific strong ETag**; 428 when missing, 412 when wrong, 409 if business state bars edits. A full parser for tag lists/`*` must be added when supporting complete RFC `If-Match` syntax.

### 13.1. GET Returning ETag

```java
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {
    private final DocumentService documents;

    public DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/{id}")
    public ResponseEntity<DocumentDto> get(
            @PathVariable UUID id, Authentication authentication) {
        DocumentDto dto = documents.readAuthorized(id, authentication);
        return ResponseEntity.ok()
            .eTag("v" + dto.version())
            .cacheControl(CacheControl.noStore())
            .body(dto);
    }
}
```

Spring's `ResponseEntity.BodyBuilder.eTag(...)` normalizes quotes around the entity tag when needed; the response is expected to include `ETag: "v7"`. When representations vary by role/locale/projection, issue distinct per-representation ETags; use row version only when version reliably advances for every meaningful representation change.

### 13.2. PATCH Requiring If-Match

The snippet below places PATCH in a separate controller so the Java example is self-contained. Spring MVC can map GET and PATCH on the same URI because their HTTP methods differ; in a project, you may combine both methods into one controller:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/documents")
public class DocumentPatchController {
    private final DocumentService documents;

    public DocumentPatchController(DocumentService documents) {
        this.documents = documents;
    }

    @PatchMapping(path = "/{id}", consumes = "application/json")
    public ResponseEntity<Void> rename(
            @PathVariable UUID id,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @Valid @RequestBody RenameDocumentRequest request,
            Authentication authentication) {
        if (ifMatch == null) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED, "If-Match is required");
        }
        documents.renameIfUnchanged(
            id, ifMatch, request.title(), authentication);
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}

record RenameDocumentRequest(@NotBlank String title) {}
```

**Example note:** `DocumentPatchController` shares the path with GET across different HTTP methods, avoiding mapping collisions; if merged into `DocumentController`, keep one class and place annotations appropriately. The request uses `application/json` with a `title` DTO, **not claiming** RFC 7396 JSON Merge Patch support; if using `application/merge-patch+json`, implement standard merge patch semantics.

### 13.3. Service Combining Authorization, Business Rules, and CAS

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DocumentService {
    private final DocumentRepository repository;
    private final DocumentPolicy policy;
    private final TenantResolver tenants;

    public DocumentService(
            DocumentRepository repository,
            DocumentPolicy policy,
            TenantResolver tenants) {
        this.repository = repository;
        this.policy = policy;
        this.tenants = tenants;
    }

    @Transactional
    public void renameIfUnchanged(
            UUID documentId,
            String ifMatch,
            String newTitle,
            Authentication authentication) {
        UUID tenantId = tenants.requireVerifiedTenant(authentication);
        var doc = repository.findVisible(tenantId, documentId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        policy.requireEdit(authentication, doc);

        // Assumes API supports only a single strong ETag "vN" in this example.
        String currentTag = String.format("%cv%d%c", '"', doc.version(), '"');
        if (!currentTag.equals(ifMatch)) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED,
                "Resource version changed");
        }

        if (!"DRAFT".equals(doc.status())) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Document is not editable");
        }

        // WHERE tenant_id, id, version, status guards races after reading.
        int changed = repository.renameDraftIfVersion(
            tenantId, documentId, doc.version(), newTitle);
        if (changed != 1) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED,
                "Resource changed concurrently");
        }
    }
}
```

`findVisible` must query **scoped by tenant and permission policy**; `policy.requireEdit` guards the action. `renameDraftIfVersion` is an **atomic conditional update**, not an auto-derived Spring Data method. Assuming every state/representation change increments version, 0 rows changed after a race justifies returning 412. In production, you can perform a controlled re-read to distinguish a deleted/revoked resource from a business state transition and apply contract error precedence.

### 13.4. Repository with Optimistic Compare-and-Swap

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DocumentRepository extends JpaRepository<DocumentEntity, UUID> {
    @Query("""
        select d from DocumentEntity d
        where d.tenantId = :tenantId and d.id = :id
        """)
    Optional<DocumentEntity> findVisible(
        @Param("tenantId") UUID tenantId,
        @Param("id") UUID id);

    @Modifying(clearAutomatically = true, flushAutomatically = true)
    @Query("""
        update DocumentEntity d
        set d.title = :title,
            d.version = d.version + 1
        where d.tenantId = :tenantId
          and d.id = :id
          and d.version = :expectedVersion
          and d.status = 'DRAFT'
        """)
    int renameDraftIfVersion(
        @Param("tenantId") UUID tenantId,
        @Param("id") UUID id,
        @Param("expectedVersion") long expectedVersion,
        @Param("title") String title);
}
```

This requires a matching `DocumentEntity` with fields/mappings and appropriate DB constraints/roles. With JPQL bulk updates, persistence context and entity-version management behave **differently** from `entityManager.persist/merge` or standard JPA `@Version`: increment version inside the query, clear/synchronize the persistence context, and test ORM behavior thoroughly. If using `@Version` on the entity instead of bulk updates, leverage JPA optimistic locking and catch the resulting exception to map to 412/409 per request.

### 13.5. Standardized Business Conflict Errors

Never return raw `Exception.getMessage()` from services to clients. Use `@RestControllerAdvice` to map defined business exceptions to Problem Details:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DocumentErrorHandler {
    @ExceptionHandler(DocumentStateConflictException.class)
    ResponseEntity<ProblemDetail> businessConflict(
            DocumentStateConflictException ignored) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create(
            "https://api.example.com/problems/document-state-conflict"));
        problem.setTitle("Document state conflict");
        problem.setDetail("The document cannot be edited in its current state.");
        problem.setProperty("code", "DOCUMENT_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

`DocumentStateConflictException` is an application-defined exception type. In Section 13.3's service example, the code threw `ResponseStatusException(CONFLICT)` directly for brevity; for this advice to handle it, **change the service to throw `DocumentStateConflictException`**. Never declare an advice handler and mistakenly assume it catches unrelated exception types. 412/428 and security 401/403 also need dedicated mappings or tested defaults.

## 14. OpenAPI 3.1: Documenting 409 and 412 Separately

Example title-editing endpoint mandating `If-Match`:

```yaml
openapi: 3.1.0
info:
  title: Document Concurrency API
  version: 1.0.0
paths:
  /api/v1/documents/{id}:
    get:
      summary: Read a document and its version validator
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/DocumentId"
      responses:
        "200":
          description: Document representation
          headers:
            ETag:
              description: Strong entity tag for the selected representation
              schema:
                type: string
              example: '"v7"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Document"
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: No permission to read
        "404":
          description: Document absent or hidden by access policy
    patch:
      summary: Rename a document if its version has not changed
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/DocumentId"
        - name: If-Match
          in: header
          required: true
          description: Strong ETag obtained from GET of this resource
          schema:
            type: string
          example: '"v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [title]
              properties:
                title:
                  type: string
                  minLength: 1
      responses:
        "204":
          description: Title updated successfully; no response body
        "400":
          description: Invalid JSON, header syntax or input
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "401":
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Caller lacks update permission
        "404":
          description: Document absent or hidden by access policy
        "409":
          description: Document state does not allow the operation
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "412":
          description: If-Match precondition failed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "428":
          description: If-Match is required but missing
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  parameters:
    DocumentId:
      name: id
      in: path
      required: true
      schema:
        type: string
        format: uuid
  schemas:
    Document:
      type: object
      required: [id, title, status, version]
      properties:
        id:
          type: string
          format: uuid
        title:
          type: string
        status:
          type: string
          enum: [DRAFT, APPROVED, ARCHIVED]
        version:
          type: integer
    ApiProblem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

**Consistency note:** HTTP request example `doc-42` is a short readable ID, whereas OpenAPI and Spring samples use UUIDs; real projects must standardize on one identifier schema. `If-Match` in this OpenAPI snippet is required; the Spring method returns 428 when absent. If the API supports **multiple entity tags or `*`** per full RFC 9110, add an appropriate parser/validator and tests. The service example supports only **a single strong ETag**; never publish a spec promising full syntax while code performs simple string equality.

## 15. Testing Concurrency and HTTP Statuses

### 15.1. Test Matrix

| ID | Scenario | Result to Verify |
|---|---|---|
| PRE-01 | GET document at version 7 | 200, strong `ETag: "v7"`, body matches version and permissions |
| PRE-02 | PATCH with `If-Match: "v7"` while version is 7 | 204 or contract success response; version increments, data accurate |
| PRE-03 | PATCH with `If-Match: "v7"` when version is 8 | **412**; document not overwritten |
| PRE-04 | PATCH missing `If-Match` when endpoint mandates it | **428**; document unchanged |
| PRE-05 | PATCH `If-Match: W/"v7"` while server has strong `"v7"` | Fails strong match; handled per published semantics/policy |
| PRE-06 | `If-Match` header contains tag list and `*` | Handled per RFC 9110 if supported, or syntax/policy error per contract |
| PRE-07 | `PUT If-None-Match: *` to URI with existing representation | **412**; no overwrite |
| PRE-08 | `GET If-None-Match` matches current ETag, authorized actor | **304**; no body and no cross-actor leak |
| BUS-01 | Valid version, yet document is `APPROVED` and uneditable | **409** with business code; no edit |
| BUS-02 | Cancel `SHIPPED` order with valid token and permissions | **409**; state unchanged |
| BUS-03 | Create duplicate folder name in workspace | **409** on unique business rule; no cross-tenant leak |
| AUTH-01 | PATCH without valid token | **401** + `WWW-Authenticate`; no unauthorized ETag revealed |
| AUTH-02 | Valid token lacking edit permission | **403/404** per policy; no data changed |
| TEN-01 | Tenant A user sends guessed If-Match for tenant B document | **403/404**; never discloses B's version/status |
| CON-01 | Two parallel PATCHes on version 7 | At most one valid update; the other gets 412 or equivalent per contract; zero lost updates |
| CON-02 | `DRAFT → APPROVED` transition racing with title PATCH | No title edit after `APPROVED`; every state transition bumps version |
| CON-03 | DELETE racing with PATCH using stale ETag | No delete/edit on wrong state, no resource resurrection |
| IDEM-01 | PATCH committed yet response lost; client retries old `If-Match` | Does not write twice; may get 412 and client verifies state |
| CACHE-01 | GET after successful PATCH through cache/index | Never serves stale ETag/representation violating consistency contract |
| DOC-01 | OpenAPI documents 409, 412, 428, and mandatory `If-Match` | SDKs/clients distinguish business conflicts from stale versions |

Every critical test must verify **HTTP status, headers, database rows, version, audit/outbox, and side effects**. Asserting 412 alone without checking the database can miss writes occurring prior to conflict detection.

### 15.2. Concurrency Test: Describing Expected Outcomes

An integration test can:

1. Seed a `DRAFT` document at version 7 in tenant A.
2. Send two PATCHes with `If-Match: "v7"` and different titles, synchronized by a barrier to contend concurrently.
3. After both complete, inspect the final record: **version = 8**, title equals one of the two submitted values.
4. Exactly one request wrote successfully; the other was rejected per contract, typically 412.
5. Repeat across multiple runs with real database isolation; mock repository tests cannot prove atomicity.

If the test repository lacks real transactions/concurrent connections, sequential execution can yield a false "PASS." With Postgres, inspect affected row count and execute CAS in a real DB.

### 15.3. Illustrative MockMvc

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentConcurrencyApiTest {
    @Autowired MockMvc mvc;

    @Test
    void missingIfMatchReturns428() throws Exception {
        mvc.perform(patch("/api/v1/documents/{id}",
                "00000000-0000-4000-8000-000000000042")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New name\"}"))
            .andExpect(status().isPreconditionRequired());
    }

    @Test
    void staleIfMatchReturns412() throws Exception {
        mvc.perform(patch("/api/v1/documents/{id}",
                "00000000-0000-4000-8000-000000000042")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:write")))
                .header(HttpHeaders.IF_MATCH, "\"v6\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New name\"}"))
            .andExpect(status().isPreconditionFailed());
    }
}
```

These tests **assume** a version-7 document fixture, valid tenant/actor, and a security filter checking scope `documents:write`. Without the fixture or permission, the API may return 404/403 before checking preconditions; configure complete test data. `jwt()` from Spring Security Test creates a mock authentication context without verifying real production JWT signatures/issuers/audiences. Add dedicated integration tests for security and real-DB CAS.

## 16. Design Exercise: Concurrent Order Editing and Stock Reservation

### Problem Statement

An order-management SaaS provides:

- `GET /api/v1/orders/{id}` returns JSON and a strong ETag.
- `PATCH /api/v1/orders/{id}` allows editing address while the order is `DRAFT`.
- `POST /api/v1/orders/{id}/confirmations` transitions `DRAFT → CONFIRMED` if stock is available.
- `POST /api/v1/reservations` reserves inventory of limited-quantity items.
- Every user belongs to a tenant; reading/editing another tenant's resources is forbidden.
- Two clients may update concurrently; requests may be retried over unstable networks.

Timeline:

```text
09:00  Alice GETs order-1 → DRAFT, ETag "v5"
09:01  Bob   GETs order-1 → DRAFT, ETag "v5"
09:02  Bob   PATCHes address, If-Match "v5" → 204, ETag "v6"
09:03  Alice PATCHes address, If-Match "v5" → ?
09:04  Alice GETs order-1 → DRAFT, ETag "v6"
09:05  System transitions order-1 → CONFIRMED, ETag "v7"
09:06  Alice PATCHes address, If-Match "v7" → ?
09:07  Two users reserve a product with only 1 unit remaining → ?
```

**Requirements:**

1. Classify each outcome (`409`, `412`, `428`, or other status) per contract; explain using preconditions and state machine.
2. Draw a sequence diagram showing lost-update prevention when two PATCHes share an ETag.
3. Design a versioned schema + SQL CAS binding tenant, version, and `DRAFT` state.
4. Identify the extra constraint/transaction needed to prevent overselling inventory; explain why order's ETag is insufficient.
5. Define distinct Problem Details responses for `STALE_RESOURCE_VERSION` and `ORDER_STATE_CONFLICT`.
6. Design client workflows on 412 and 409 without overwriting the latest copy.
7. Write OpenAPI specs for `If-Match`/ETag and responses; design at least 10 test cases verifying a real DB.
8. Evaluate the case where a tenant A user sends a valid `If-Match` belonging to tenant B's order: how do you prevent state leakage?

### Suggested Solution

| Time | Reasonable Conclusion |
|---|---|
| 09:02 | Bob updates successfully; version becomes 6 if permissions/conditions hold |
| 09:03 | Alice sent stale `If-Match` v5 → **412**, no overwrite |
| 09:04 | Alice gets v6; must inspect differences rather than simply grabbing the new ETag to resubmit old payload |
| 09:06 | `If-Match` v7 matches, yet status is `CONFIRMED` forbidding address edits → **409** |
| 09:07 | Only one reservation succeeds; the other may get **409** due to insufficient stock. Constraints/transactions must guard stock, not just order version |

If the 09:06 request had used ETag v6 instead of v7, the precondition fails and 412 can be returned upon precondition evaluation; business state also changed and must be handled in valid order. The exercise intentionally uses v7 to cleanly separate **business conflict** from **version conflict**.

## 17. Common Anti-Patterns and Fixes

1. **Returning 409 for every version mismatch:** when a client sends a mismatched `If-Match`, use `412` semantics; clients need different handling than for business errors.
2. **Returning 412 for every business error:** valid ETag on an uncancellable order is a state conflict, normally `409`.
3. **Comparing version then updating without `WHERE version`:** creates a race between check and write, failing to stop lost updates.
4. **Using weak ETag `W/"v7"` with `If-Match`:** fails HTTP strong comparison.
5. **Relying on second-resolution `Last-Modified` for fast concurrent writes:** may fail to distinguish competing updates.
6. **Skipping `If-Match` because PATCH "edits only one field":** can still overwrite that field or violate workflows.
7. **Auto-fetching new ETag and retrying old payload after 412:** bypasses protection and overwrites someone else's edits.
8. **Treating ETag as a security token:** knowing an ETag grants zero permissions; authentication, tenant, and resource authorization remain mandatory.
9. **Forgetting to increment version on all relevant changes:** ETag ceases to match representation or protected state.
10. **Mapping `OptimisticLockException` to 409 across all controllers:** obscures HTTP preconditions and can mask real bugs.
11. **409 leaking unauthorized resources:** returning `"SHIPPED"` state of another tenant before checking permissions.
12. **Assuming `If-Match` stops all business races:** two bookings inserting separate rows can still overbook without unique constraints/transactions.
13. **Missing 428 while claiming `If-Match` is mandatory:** server still lets unconditioned requests overwrite; OpenAPI mismatches code.
14. **Calling 304 a version conflict:** 304 belongs to GET/HEAD revalidation, not PATCH errors.
15. **Returning 204 before commit:** client thinks the update succeeded even though the transaction might roll back.
16. **Omitting real retry and concurrency tests:** sequential unit tests miss database races.

## 18. Release Checklist for Concurrency-Controlled APIs

- [ ] Every operation classifies conflicts clearly as **HTTP precondition**, **business state**, or **validation/permission**.
- [ ] GET returns strong ETag validators consistent with representation and permissions; never stale/wrong-variant ETags.
- [ ] Important PUT/PATCH/DELETE endpoints enforce `If-Match` policies; missing header returns 428 if mandatory.
- [ ] Mismatched `If-Match` maps to 412; business state conflict usually maps to 409; distinct application error codes.
- [ ] Handling of `If-Match: *`, tag lists, weak tags, and syntax errors is documented and tested.
- [ ] CAS/optimistic locking executes atomically in DB, binding tenant, ID, version, and status predicates.
- [ ] Every meaningful state transition increments version properly; no batch/job/admin "backdoor" bypasses it.
- [ ] Classifying 0 rows updated neither leaks unauthorized resources nor misattributes causes.
- [ ] Cross-row/cross-service business invariants have dedicated constraints/transactions or workflows, not ETag alone.
- [ ] GET 304, cache/ETag, invalidation, and post-update responses are verified within one contract.
- [ ] On 412, clients reload, diff, and merge safely without auto-overwriting; on 409, display business rules.
- [ ] OpenAPI documents `ETag`, `If-Match`, and 409/412/428/401/403/404 consistently with code.
- [ ] Tests cover two clients PATCHing the same version, edits racing with status changes/DELETE, retries, authz, and tenant isolation.
- [ ] Logs/traces carry request IDs without raw tokens, sensitive data, or unauthorized state.

## 19. Reference Standards

- **RFC 9110 — HTTP Semantics:** `409 Conflict`, `412 Precondition Failed`, entity tags, `If-Match`, `If-None-Match`, precondition precedence, and conditional requests. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 6585 — Additional HTTP Status Codes:** `428 Precondition Required` to require conditional requests. https://www.rfc-editor.org/rfc/rfc6585.html
- **RFC 9111 — HTTP Caching:** cache validators, freshness, revalidation, and stale representation risks. https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9457 — Problem Details for HTTP APIs:** structured error bodies and extension codes. https://www.rfc-editor.org/rfc/rfc9457.html
- **RFC 5789 — PATCH Method for HTTP:** PATCH semantics and conditional-update considerations. https://www.rfc-editor.org/rfc/rfc5789.html
- **OpenAPI Specification 3.1:** header parameters, response statuses, and error schemas. https://spec.openapis.org/oas/v3.1.0
- **Spring Framework / Spring Data JPA:** `ResponseEntity.eTag(...)`, transactions, `@Version`, and optimistic locking for your project version.

**Key takeaway:** **`412` answers "the HTTP precondition the client sent no longer holds,"** whereas **`409` answers "the action conflicts with the current business state."** `428` enforces precondition usage to prevent lost updates. Choosing the right status is trustworthy only when the backend **checks and updates atomically**, authorizes by resource/tenant, guards cross-row invariants with constraints, and tests concurrency against real data. Upon receiving 412, clients must review new changes before writing again; upon receiving 409, clients must resolve the business conflict rather than refreshing tokens or retrying infinitely.
