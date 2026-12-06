# Preconditions for PUT, PATCH, DELETE and Server-Side Atomicity

## 1. When Two Clients Edit the Same Resource

An order-management REST API allows staff to update delivery notes, change addresses before dispatch, and delete unconfirmed drafts. These operations work smoothly with a single user, yet cause serious bugs under concurrent access.

Suppose order `ord-123` starts at version 7:

```json
{
  "id": "ord-123",
  "status": "DRAFT",
  "shippingAddress": "Địa chỉ A",
  "deliveryNote": "Giao giờ hành chính"
}
```

Both clients read this copy:

1. **Client A** changes `shippingAddress` to "Địa chỉ B".
2. **Client B** changes `deliveryNote` to "Gọi trước khi giao" on the previously read data.
3. If both send **full-representation-replacing PUTs** and the server simply persists the last write, A's update can be overwritten by B. This is a **lost update**.
4. If one client sends DELETE while the other edits, the system must also prevent **accidentally deleting a newer version** or emitting side effects that are no longer valid.

In the **Conditionals and Concurrency** chapter of module **INTEGRATION_API_REST**, the solution combines two layers:

- **HTTP contract:** the server issues a validator for the representation; clients send **conditional requests** such as `If-Match` or `If-None-Match` specifying the conditions permitting resource mutation.
- **Server-side atomicity:** checking the condition and committing the change must form a race-free action; otherwise, even with syntactically valid headers, the system can still lose updates.

This lesson ties REST API design from resources/URIs, methods, and status codes through data contracts, idempotency, security, OpenAPI, and testing with Java/Spring or equivalent technologies.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain strong ETags, `If-Match`, `If-None-Match`, `If-Unmodified-Since`, and condition evaluation rules.
2. Design **PUT for create/replace**, **PATCH for partial updates**, and **DELETE for removal**, with conditions targeting the **right URI**.
3. Distinguish **412 Precondition Failed**, **428 Precondition Required**, **409 Conflict**, and related status codes.
4. Protect operations using **compare-and-swap**, optimistic locking, unique constraints, and database transactions; understand transaction limits across multiple services.
5. Test race conditions, retries after timeouts, stale validators, authorization errors, and external side effects.

## 2. HTTP Conditional Requests: Client-Declared Preconditions

A conditional request carries headers specifying conditions the server must evaluate before executing the method when those conditions apply.

Example client reading a resource:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer <synthetic-token>
Accept: application/json
```

Origin responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord-123-v7"
Cache-Control: private, no-store

{
  "id": "ord-123",
  "status": "DRAFT",
  "shippingAddress": "Địa chỉ A",
  "deliveryNote": "Giao giờ hành chính"
}
```

`ETag` here is a **server-generated validator** for the **selected representation** of `/api/orders/ord-123`. Clients should not guess versions or synthesize ETags from JSON. After editing in the UI, the client sends back the validator:

```http
PATCH /api/orders/ord-123 HTTP/1.1
Authorization: Bearer <synthetic-token>
Content-Type: application/merge-patch+json
If-Match: "order-ord-123-v7"

{"deliveryNote":"Gọi trước khi giao"}
```

Meaning: "Apply this patch only if the current representation of the **target resource** still matches the known strong ETag." If the version is already 8, the server rejects without mutating:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "The resource has changed. Please reload before updating.",
  "code": "RESOURCE_VERSION_CHANGED"
}
```

### 2.1. Validators and Strong/Weak Comparison

Per HTTP semantics (RFC 9110):

| Concept | Example | Meaning |
| --- | --- | --- |
| **Strong ETag** | `ETag: "order-ord-123-v7"` | Validator supporting **strong comparison**; suitable for guarding updates to a specific representation |
| **Weak ETag** | `ETag: W/"order-ord-123-v7"` | Weak validator, useful for caching when representation differences are insignificant |
| **`If-Match`** | `If-Match: "order-ord-123-v7"` | Requires strong comparison against current representation |
| **`If-None-Match`** | `If-None-Match: *` | True only when **no current representation** exists for the target resource |
| **`If-Unmodified-Since`** | `If-Unmodified-Since: Wed, 18 Nov 2026 08:00:00 GMT` | Process only if resource was not modified after the specified time, within HTTP-date limits |

**`If-Match` uses strong comparison.** A weak ETag with prefix `W/` fails strong comparison against a strong validator; never rely on weak ETags for lost-update protection. Servers should issue strong ETags backed by reliable versioning strategies for resources with guarded writes.

An ETag is an **opaque validator**, not necessarily a version number. Servers can use hashes or revision identifiers as long as representation semantics hold. When a representation changes due to status, address, displayed values, or `Content-Type`/language variants, ensure validators do not cause **false matches** across representations needing protection.

### 2.2. Comparing `If-Match`, `If-None-Match`, and `If-Unmodified-Since`

| Header | Check Performed | Typical Scenario |
| --- | --- | --- |
| `If-Match: "v7"` | Target URI's representation must have a strong ETag matching one list member | **Modify only if unmodified since read** |
| `If-Match: *` | Target URI must have a current representation | Modify only if resource exists; **does not prevent version lost updates** |
| `If-None-Match: *` | Target URI must have no current representation | **Non-overwriting creation** with `PUT` |
| `If-Unmodified-Since: <HTTP-date>` | Not modified after timestamp, if server can evaluate condition | Less precise fallback than ETag when no good validator exists |

`If-Match` can hold a **list of entity tags** or `*`; production software must handle standard HTTP syntax rather than comparing raw header strings against a single ETag when the contract permits multiple values. With a list, the condition passes if at least one strong ETag matches the current selected representation.

### 2.3. When Does the Server Evaluate Preconditions?

The server applies preconditions only after confirming the request is eligible for normal processing. If a request lacks authentication or the path does not exist per policy, `401`/`403`/`404` may be returned before evaluating `If-Match`. Write preconditions **do not replace authentication, authorization, business state checks, or validation**.

For methods that would otherwise return `2xx` or `412`, the server evaluates conditional headers per protocol rules. When conditions fail, the server typically returns **`412 Precondition Failed`** without applying changes. Never return `304 Not Modified` for a PUT/PATCH/DELETE failing a precondition.

## 3. Preconditions for PUT: Full Replacement or Non-Overwriting Creation

`PUT` requests creating or replacing the state of the **target resource** with the submitted representation. It is **idempotent in intended effect** per HTTP; that guarantees neither identical status codes across retries nor freedom from concurrency control needs.

### 3.1. Replacing an Existing Resource with PUT and `If-Match`

Client GETs and receives:

```http
ETag: "order-ord-123-v7"
```

Then sends:

```http
PUT /api/orders/ord-123 HTTP/1.1
Content-Type: application/json
If-Match: "order-ord-123-v7"
Authorization: Bearer <synthetic-token>

{
  "status": "DRAFT",
  "shippingAddress": "Địa chỉ B",
  "deliveryNote": "Giao giờ hành chính"
}
```

The server must verify:

1. Is the caller permitted to replace this resource?
2. Does the contract allow **full PUT** replacement of the representation; which attributes are client-writable?
3. Does target `/api/orders/ord-123` still exist and **strongly match** the validator?
4. Does business state still permit changing the address?
5. Can **version checking and data mutation** commit inside the same atomic boundary?

If concurrent modification happened before commit, return `412` when the precondition fails. If the precondition holds yet replacement violates the state machine (e.g., shipped order), return `409 Conflict` or another documented business code.

**Never use PUT as a fake PATCH:** if the client sends a single property and the server silently preserves remaining fields, that violates PUT's standard full-replacement semantics. If the API only updates partial fields, choose PATCH or design a smaller sub-resource whose representation is replaced whole.

### 3.2. Creating with PUT and `If-None-Match: *`

When clients are authorized to pick the URI for a new resource, `If-None-Match: *` prevents PUT from **overwriting** an existing resource:

```http
PUT /api/user-preferences/u-42 HTTP/1.1
Content-Type: application/json
If-None-Match: *

{"locale":"vi-VN","notificationsEnabled":true}
```

| Target State | `If-None-Match: *` Condition | Result |
| --- | --- | --- |
| No current representation | True | Can create resource, typically `201 Created` on success |
| Current representation exists | False | `412 Precondition Failed`, no overwrite |
| Two concurrent creation requests | Only one commits | Other must not overwrite; handle precondition conflict |

**Major trap:** never do `SELECT ... WHERE id = ?` followed by `INSERT`, because two requests can both see the resource absent. Use database **unique constraints**, transactions, and conditional inserts to guarantee the outcome.

`If-None-Match: *` differs from `If-Match: *`: one requires **absence**, the other requires **presence**. Never swap them.

### 3.3. PUT Statuses and Returned Validators

| Scenario | Typical Status |
| --- | --- |
| PUT creates new resource successfully | `201 Created` |
| PUT updates existing resource | `200 OK` if returning body or `204 No Content` if omitting body |
| `If-Match` mismatches | `412 Precondition Failed` |
| Missing API-required precondition | `428 Precondition Required` |
| Condition passes yet business invariant bars replacement | `409 Conflict` |
| Unsupported request media type | `415 Unsupported Media Type` |

Per HTTP rules, **do not send validators like `ETag` in a successful PUT response** unless the request's representation was **stored untransformed** and the validator reflects the new representation. This is easy to get wrong when the server normalizes or enriches payloads and emits an ETag without meeting those conditions. If transformation occurs, let clients re-GET to fetch the new representation and ETag.

### 3.4. Retrying PUT After Timeout

A client sends PUT with `If-Match: "v7"` and loses connection. The server may have committed version 8 while the client never received the response. When the client retries the same request:

- Precondition `"v7"` may no longer match, yielding **`412`**.
- This **does not prove** the first attempt failed. The client should GET the resource and compare state, or use an operation/idempotency mechanism when side effects exist.
- PUT idempotency protects **the intended effect on repeats**, yet neither allows skipping precondition checks nor interprets `412` as definitive proof the initial call failed.

RFC 9110 notes an exception worth knowing: when a precondition fails yet the origin **verifies the requested state change already succeeded previously**, it may return `2xx` instead of `412`. When returning a validator on such a success response, the origin must verify it is a repeat of an immediately prior change performed by **the same user agent**, per protocol rules. Never return `2xx` merely because data "looks similar" to the payload; without solid proof, keep safe behavior and let clients reconcile state.

## 4. Preconditions for PATCH: Partial Updates Without Losing Changes

`PATCH` is used when the client sends a **change set** to apply to the target resource. PATCH **is not idempotent by default**: a patch saying "increment quantity by 1" can mutate repeatedly on retries. `If-Match` is crucial to avoid applying patches onto stale state.

### 4.1. JSON Merge Patch and JSON Patch Are Distinct Contracts

**JSON Merge Patch** (`application/merge-patch+json`, RFC 7396) example:

```http
PATCH /api/orders/ord-123 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord-123-v7"

{"deliveryNote":"Gọi trước khi giao"}
```

Per JSON Merge Patch, setting a member to `null` carries removal semantics in many cases, so API designs must be careful with attributes **permitted to hold null as a data value**.

**JSON Patch** (`application/json-patch+json`, RFC 6902) example:

```http
PATCH /api/orders/ord-123 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-ord-123-v7"

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/deliveryNote","value":"Gọi trước khi giao"}
]
```

`test` in JSON Patch adds a condition on **document contents**, yet **does not replace** `If-Match` when protecting whole-representation changes. When a test or patch step fails, the server must never leave half the patch committed before reporting an error.

### 4.2. Atomicity of PATCH

A PATCH containing multiple transformations must be applied **atomically** per PATCH semantics (RFC 5789): either all changes in the request take effect, or none are applied. This is especially critical for JSON Patch sequences of `test`, `remove`, `add`, `replace`.

```text
PATCH operations:
  1. test /status == DRAFT
  2. replace /deliveryNote
  3. replace /shippingAddress

One invalid step -> commit zero changes from the patch.
```

Never mutate an entity step by step and flush/commit incrementally. With ORMs, ensure a transaction/rollback spans validation and persistence; with JSON document databases, use atomic document updates or equivalent transactions.

### 4.3. When Two PATCHes Update Different Fields

Suppose A and B both read version 7; A changes address, B changes note:

| Order | Action | Expected Outcome |
| --- | --- | --- |
| 1 | A PATCHes with `If-Match: "v7"` | If valid, commits version 8 |
| 2 | B PATCHes with `If-Match: "v7"` | `412`, does not apply edits based on stale representation |
| 3 | B re-GETs version 8 | Can view updated address |
| 4 | B decides to apply patch onto version 8 | PATCHes with `"v8"` after verifying business logic |

This is the **optimistic concurrency** model. If a system wishes to auto-reconcile independent fields, it needs an **explicitly designed and tested merge policy**, not silently dropping `If-Match` so last-write-wins takes over.

### 4.4. Retrying PATCH and Side Effects

When a PATCH adjusts loyalty points, inventory, or balances:

- An operation like "add 10" can cause **double increments** under uncontrolled retries.
- `If-Match` stops stale-version requests once the resource changes, yet is insufficient for effects already dispatched to external services without an idempotent backend workflow.
- For side-effecting operations, consider **idempotency keys**, durable command IDs, outbox, and consumer deduplication.

`If-Match` protects **preconditions prior to target commit**; it is not an end-to-end "exactly once" system guarantee.

## 5. Preconditions for DELETE: Deleting Only the Version Observed

`DELETE` is **idempotent in intended effect** per HTTP: repeating a delete request does not mean the server creates extra deletions or data effects. Still, guard against **a resource changing** between user view and delete confirmation.

### 5.1. DELETE Using `If-Match`

```http
GET /api/draft-orders/ord-123 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "draft-order-v7"

{"id":"ord-123","status":"DRAFT"}
```

The client asks to delete the exact draft viewed:

```http
DELETE /api/draft-orders/ord-123 HTTP/1.1
If-Match: "draft-order-v7"
Authorization: Bearer <synthetic-token>
```

If nobody edited it and deletion succeeds, the API can return:

```http
HTTP/1.1 204 No Content
```

If someone else updated the draft to version 8 before DELETE commits, the server must ensure the old condition no longer holds, responding **`412 Precondition Failed`** without deleting version 8.

### 5.2. Repeated DELETE and Absent Resources

A first DELETE may return `204`, and a subsequent one `404` or `412` (depending on target presence, precondition evaluation, and contract). This **does not violate idempotency**: idempotency governs the state effect of repeated calls, not identical status codes.

If DELETE starts asynchronous cleanup instead of immediate deletion, `202 Accepted` and an operation status URL may fit. Returning 202 **does not prove** the work completed; clients must poll or track actual state.

### 5.3. Soft Deletes, Tombstones, and Recreation Races

A system may set `deleted_at` or write a tombstone instead of immediate physical deletion. Then:

- Define for clients whether the resource is treated as nonexistent or in a deleted state.
- Conditional DELETE must check version **before** marking deleted.
- If allowing URI recreation, establish clear policies for tombstones, non-repeating versions, and creation rights.
- Prevent the **ABA problem**: version A is deleted and recreated at the same ID, while an old ETag accidentally matches and acts on the new resource generation.

For legal records or issued orders, "business cancellation" may require a **cancellation request resource** rather than DELETE. Conditional DELETE only applies when the API genuinely supports deleting the target resource.

## 6. Status Codes and Condition Evaluation Order

A sound API does not emit `412` for "every concurrency error." It distinguishes **failed HTTP conditions**, **missing mandatory conditions**, **business conflicts**, **missing resources**, and **authorization errors**.

### 6.1. Practical Decision Table

| Scenario | Typical Response | Notes |
| --- | --- | --- |
| Resource is v8 while `If-Match: "v7"` | **412 Precondition Failed** | HTTP condition fails; changes not committed |
| API mandates `If-Match` and client omits it | **428 Precondition Required** | Server enforces conditional operations against lost updates |
| Create-only `PUT` with `If-None-Match: *` when target exists | **412 Precondition Failed** | Must not overwrite |
| `PATCH` meets precondition yet business state forbids edit | **409 Conflict** | E.g., order is `SHIPPED` and address edits are barred |
| Malformed `PATCH` body | **400 Bad Request** | E.g., broken JSON |
| Unsupported body media type | **415 Unsupported Media Type** | Distinguishes PATCH media types from ordinary JSON |
| Method unsupported on resource | **405 Method Not Allowed** | Must include `Allow` header |
| Unauthenticated user | **401 Unauthorized** | Authentication may run prior to preconditions |
| User lacks permission to mutate | **403 Forbidden**, or **404** when hiding resources | Never use 412 as an access-control mechanism |
| Target URI does not exist | **404 Not Found** or result per creation/precondition contract | For create-only PUT use `If-None-Match: *` |
| Target exists, update succeeds | **200/204** | May return representation or omit body |
| PUT creates new resource | **201 Created** | Target URI now holds a resource |
| DELETE or PATCH queued asynchronously | **202 Accepted** | Needs monitor URL for final state |

Note that `428` is recommended by RFC 6585; APIs can mandate preconditions on important resources. When using this code, error docs should guide clients on retrieving validators before editing.

### 6.2. Precedence Between Conditional Headers

RFC 9110 defines precondition evaluation order when multiple headers coexist. A helpful rule of thumb:

1. **`If-Match`** first, if present and applicable.
2. **`If-Unmodified-Since`** evaluated only if no valid/applicable `If-Match` is supplied.
3. **`If-None-Match`** next.
4. **`If-Modified-Since`** only for GET/HEAD, evaluated when `If-None-Match` is absent.
5. **`If-Range`** for range requests when applicable, not a standard PUT/PATCH/DELETE mechanism.

This is the **HTTP preconditions** evaluation order, not the order of authorization, validation, transactions, or business guards. Claiming "`If-Match` always runs first" while ignoring normal request checks is wrong.

Request example:

```http
PATCH /api/orders/ord-123 HTTP/1.1
If-Match: "order-ord-123-v7"
If-Unmodified-Since: Wed, 18 Nov 2026 08:00:00 GMT
```

When `If-Match` is present, it takes precedence; never fall back to the timestamp to override an ETag mismatch. APIs should instruct clients to **pick one primary concurrency strategy**, preferring strong ETags whenever feasible.

### 6.3. `If-None-Match` on GET Differs from PUT

A failing `If-None-Match` condition yields different results by method:

```http
GET /api/orders/ord-123 HTTP/1.1
If-None-Match: "order-ord-123-v7"
```

If unchanged, GET/HEAD can return **304 Not Modified** with no representation body.

```http
PUT /api/user-preferences/u-42 HTTP/1.1
If-None-Match: *
```

If the target exists, **never return 304 for PUT**; a false condition on a non-GET/HEAD method yields **412** per HTTP.

### 6.4. `If-Unmodified-Since` Is Not the Strongest Race Guard

`If-Unmodified-Since` helps when ETags are unavailable, yet relies on HTTP timestamps with limited resolution and clock behavior. Two updates inside the same second are hard to separate by timestamp alone; system clocks across nodes can also drift.

If the server supports strong ETags, **`If-Match` is generally more reliable** for contended updates. When timestamps must be used, generate `Last-Modified` from an authoritative source and evaluate conditions consistently prior to commit.

### 6.5. What Should Clients Do After 412?

Never auto-swap `If-Match` to `*` or drop the header to force writes. Proper flow:

```mermaid
flowchart TD
    A[Client holds v7 and desired edits] --> B[PUT/PATCH/DELETE + If-Match v7]
    B --> C{HTTP result}
    C -->|2xx| D[Done, process new representation]
    C -->|412| E[GET current resource and new ETag]
    E --> F{Edit still valid?}
    F -->|Yes| G[Merge or reconfirm with user]
    G --> H[Resubmit with new ETag]
    F -->|No| I[Show conflict / abort]
    C -->|428| J[GET to obtain ETag, attach precondition]
    C -->|409| K[Adjust per business rules]
```

For DELETE, re-prompt the user if fresh data changed the meaning of deleting. For PATCH on financial data, systems may require reconciliation workflows rather than auto-merging.

## 7. Why Valid Headers Alone Are Insufficient: Server-Side Atomicity

A common mistake is reading version, checking ETag in application code, and updating the database **in another transaction**:

```text
Request A                       Request B
---------                       ---------
Read version = 7                Read version = 7
If-Match v7 -> true             If-Match v7 -> true
                                UPDATE row -> v8
UPDATE row -> v8/v9             Commit
Commit                          (A overwrote B's edit)
```

**This is TOCTOU (time-of-check to time-of-use)**: a gap between checking and acting lets both requests pass. Even though the controller received valid `If-Match`, the invariant breaks.

### 7.1. Compare-and-Swap via a Single Conditional Statement

In relational databases like PostgreSQL, use a conditional update:

```sql
BEGIN;

UPDATE orders
SET delivery_note = :new_delivery_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'DRAFT'
RETURNING id, version, status, delivery_note;

-- 1 row: operation won contention;
-- 0 rows: must not commit change; classify error.

COMMIT;
```

In real systems:

- **Updated row count must be exactly one** before reporting success.
- `expected_version` comes strictly from a **server-issued ETag**, after validating syntax and target-representation strong-match semantics.
- `status = 'DRAFT'` is a **business guard**, independent of the version guard.
- On 0 rows, never silently return `200`; determine whether resource disappeared, version changed, or state disallowed, then return the contracted status.
- If auditing/outbox applies, insert those within the transaction **only when the main update succeeds**.

Error classification after 0 rows may re-read current state. That read itself can race if the resource keeps changing; what matters most is **guaranteeing no unqualified mutation commits**. For client statuses, maintain consistent precedence and never leak unauthorized resources.

### 7.2. Never Use "SELECT First, UPDATE Later" Without Locks or Version Guards

Unprotected SQL:

```sql
SELECT version, status FROM orders WHERE id = :order_id;
-- Application sees version 7, status DRAFT

UPDATE orders
SET delivery_note = :new_note
WHERE id = :order_id;
-- No guard at write point!
```

Even when SELECT and UPDATE sit inside **the same transaction** under weak isolation, missing locks/guards still leaves a race risk. Common protections:

1. **Optimistic compare-and-swap:** `UPDATE ... WHERE version = expected`, checking row count.
2. **Pessimistic locking:** read `SELECT ... FOR UPDATE` and hold lock across check/write in transaction; evaluate deadlock/throughput impacts.
3. **Serializable transactions:** suits certain complex invariants, though serialization failures/retries must be handled and it does not replace all constraints.
4. **Unique/check constraints:** protect data invariants at the authoritative store, especially on creation.

No DB-only strategy automatically guards side effects outside the database.

### 7.3. Multi-Step PATCH Must All-Commit or Rollback

Suppose JSON Patch:

```json
[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/shippingAddress","value":"Địa chỉ B"},
  {"op":"replace","path":"/deliveryNote","value":"Gọi trước"}
]
```

If validation fails on the last step, the API **must not save the new address while keeping the old note**. Two implementation patterns:

- Apply patch onto an in-memory copy, validate completely, then commit via one CAS.
- Wrap data mutations in a transaction; roll back if any step fails, combined with locks/version guards.

Return `409` for business conflicts or `412` for false HTTP preconditions per contract, never turning partial mutation into "partial success" when PATCH semantics require atomicity.

### 7.4. DELETE and Storage Unique Constraints

`DELETE FROM orders WHERE id = :id AND version = :v` guards deleting the right version. With soft deletes:

```sql
UPDATE draft_orders
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND deleted_at IS NULL
RETURNING id;
```

If the system allows **recreating the same URI**, versioning/tombstones must prevent an old ETag from matching a new resource (ABA). Use a separate generation ID or monotonically non-colliding versions on logical identities depending on the data model.

### 7.5. Transactions Containing Audits and Transactional Outboxes

For operations with effects beyond the database, the transaction should persist **resource state + action audit + event-publishing intent** together:

```sql
BEGIN;

UPDATE draft_orders
SET status = 'READY_TO_SHIP',
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND status = 'APPROVED'
RETURNING id, version;

-- Proceed only when rowcount = 1:
INSERT INTO order_audit(
    order_id, actor_id, action, occurred_at
) VALUES (:id, :actor_id, 'MARK_READY_TO_SHIP', CURRENT_TIMESTAMP);

INSERT INTO outbox_events(
    event_id, aggregate_id, event_type, payload
) VALUES (:event_id, :id, 'OrderReadyToShip', :event_payload);

COMMIT;
```

**This is an illustrative SQL sketch, not a standalone runnable script:** the `rowcount=0` branch must roll back everything and skip both INSERTs. `:event_payload` should hold minimal data, embedding no tokens or secrets.

Outbox relays can deliver events more than once, so consumers need idempotency/inbox deduplication. Database transactions guarantee atomicity only across tables within **the same transaction boundary**; they do not create distributed ACID transactions across brokers, PSPs, or Warehouse Services.

## 8. Processing Architecture from HTTP to Database

```mermaid
sequenceDiagram
    autonumber
    participant C as Client A
    participant API as REST API
    participant Auth as Authorization
    participant DB as Orders DB
    participant Q as Outbox Relay
    C->>API: GET /orders/123
    API->>DB: Read representation version 7
    DB-->>API: v7
    API-->>C: 200 + ETag "v7"
    C->>API: PATCH /orders/123 + If-Match "v7"
    API->>Auth: Authenticate/check permissions & tenant
    Auth-->>API: Permitted
    API->>DB: TX + CAS WHERE version=7 + audit + outbox
    alt Matching version and state
        DB-->>API: Commit, version 8
        API-->>C: 200/204 success
        DB-->>Q: Outbox record ready to relay
    else Version changed or guard unmet
        DB-->>API: No update
        API-->>C: 412 or 409 per cause
    end
```

**Think in terms of two independent questions:**

1. **Is the request permitted to commit the new state?** Answered via permissions, HTTP preconditions, business guards, and atomic database operations.
2. **Are post-commit effects executed logically once?** Answered via idempotency keys, outbox, inbox/dedup, sagas/compensation, reconciliation, and monitoring.

An app returning clean 412s yet firing webhooks twice on retries is still unsafe.

## 9. Java/Spring Boot: Handling Preconditions and Optimistic Locking

Examples use **Java 17+, Spring Boot 3, Spring MVC 6**. The controller expresses only the HTTP contract; the backing service must implement validator checks, business guards, transactions, and optimistic locking.

### 9.1. HTTP Controller for PATCH and DELETE

```java
package example.orders.api;

import com.fasterxml.jackson.databind.JsonNode;
import java.security.Principal;

import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/draft-orders")
public class DraftOrderController {

    private final DraftOrderApplicationService service;

    public DraftOrderController(DraftOrderApplicationService service) {
        this.service = service;
    }

    @PatchMapping(value = "/{id}",
            consumes = "application/merge-patch+json")
    public ResponseEntity<Void> patch(
            @PathVariable("id") String id,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
                String ifMatch,
            @RequestBody JsonNode mergePatch,
            Principal principal) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new PreconditionRequiredException();
        }
        service.patchAtomically(id, ifMatch, mergePatch, principal.getName());
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(
            @PathVariable("id") String id,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
                String ifMatch,
            Principal principal) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new PreconditionRequiredException();
        }
        service.deleteAtomically(id, ifMatch, principal.getName());
        return ResponseEntity.noContent().build();
    }
}

interface DraftOrderApplicationService {
    void patchAtomically(
            String id, String ifMatch, JsonNode patch, String actor);
    void deleteAtomically(
            String id, String ifMatch, String actor);
}

class PreconditionRequiredException extends RuntimeException {}
class PreconditionFailedException extends RuntimeException {}
```

This snippet **is not a standalone runnable project**: it assumes configured authentication providing `Principal`, service implementation, repository, and authorization policies. Still, it clearly shows:

- `PATCH /api/draft-orders/{id}` uses JSON Merge Patch and requires `If-Match`.
- `DELETE /api/draft-orders/{id}` also requires `If-Match`.
- Missing headers are classified separately; the controller **never reads/modifies the DB directly**.
- HTTP `204 No Content` is returned only after the service confirms **commit succeeded**.

A create-only PUT endpoint can use `@PutMapping("/{id}")` and enforce `If-None-Match: *` inside the service. Never write a generic PUT endpoint treating `If-Match` like `If-None-Match`, as their semantics are opposites.

### 9.2. Safely Returning 428 and 412 with Problem Details

```java
package example.orders.api;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ConditionalErrorHandler {

    @ExceptionHandler(PreconditionRequiredException.class)
    public ResponseEntity<ProblemDetail> missingPrecondition() {
        ProblemDetail p = ProblemDetail.forStatus(428);
        p.setTitle("Precondition Required");
        p.setDetail("Send If-Match with the resource's current ETag.");
        p.setProperty("code", "IF_MATCH_REQUIRED");
        return ResponseEntity.status(428).body(p);
    }

    @ExceptionHandler(PreconditionFailedException.class)
    public ResponseEntity<ProblemDetail> failedPrecondition() {
        ProblemDetail p = ProblemDetail.forStatus(
                HttpStatus.PRECONDITION_FAILED);
        p.setTitle("Precondition Failed");
        p.setDetail("Resource has changed. Please reload and try again.");
        p.setProperty("code", "RESOURCE_VERSION_CHANGED");
        return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED).body(p);
    }
}
```

Real applications also need dedicated handlers for validation, 401/403, 404, 409, database failures, and framework HTTP errors. Never expose raw SQL/exceptions/stack traces or unauthorized resource versions. Test that these handlers never turn 405/415/400 into 500.

### 9.3. JPA `@Version` and Service Implementation Principles

With JPA, `@Version` enables the ORM to detect concurrent updates:

```java
package example.orders.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class DraftOrder {

    @Id
    private String id;

    @Version
    private long version;

    private String status;
    private String deliveryNote;

    protected DraftOrder() {}

    public long getVersion() { return version; }
    public String getStatus() { return status; }

    public void changeDeliveryNote(String value) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("State conflict");
        }
        this.deliveryNote = value;
    }
}
```

When two transactions read JPA entity version 7, and one updates and bumps version first, the second hits an **optimistic locking failure** upon flush/commit instead of silently overwriting. The service layer must map failures appropriately:

- If the request used `If-Match` on the target and the validator became stale due to contention, return `412` after the failed transaction rolls back.
- Without HTTP preconditions, if business rules conflict, use `409` where appropriate; or mandate preconditions upfront via `428`.
- `@Version` **does not automatically read or match `If-Match`**. The server still maps HTTP validators to current representation state and checks before writing.
- JPA versions do not automatically guard data modified by non-ORM SQL unless those statements also check/increment version.

### 9.4. Service Pseudocode Mindful of Transaction Boundaries

```text
patchAtomically(id, ifMatch, patch, actor):
    authenticate_and_authorize(actor, id)
    validate_patch_document_and_allowed_fields(patch)

    begin_transaction()
        order = load_target_for_update_or_optimistic_version(id)
        currentEtag = strong_etag_for_selected_representation(order)

        if !if_match_strongly_matches(ifMatch, currentEtag):
            abort_and_respond_412

        if !business_state_allows_patch(order, patch):
            abort_and_respond_409

        apply_entire_merge_patch_to_canonical_model(order, patch)
        validate_whole_resulting_model(order)
        persist_using_version_guard_or_lock(order)
        persist_audit_record(...)
        persist_outbox_event_if_needed(...)
    commit_transaction()

    return_204
```

**`if_match_strongly_matches` must follow standard syntax** (`*`, ETag lists, weak vs. strong) or rely on a proven protocol library. Never deploy naive `ifMatch.equals("\"v7\"")` to production when clients can send multiple tokens, malformed strings, or repeated headers.

If using JPA `@Version`, optimistic locking failures can occur **at flush/commit**, after `save` was called. Exception catching and response mapping must sit at the boundary so the transaction **genuinely rolls back**; never swallow errors and return 204.

Java code in the controller alone cannot ensure atomicity; correctness rests on **service/database implementation, transaction management, and contract tests**.

### 9.5. Conditional Request Protocol Applies Only to the Exact Target URI

A subtle mistake is writing:

```http
POST /api/orders/ord-123/cancellation-requests
If-Match: "order-ord-123-v7"
```

and assuming RFC 9110 automatically applies `If-Match` to **the parent order**. Wrong: the request target is the **`/cancellation-requests` collection**, not `/api/orders/ord-123`. If `If-Match` should protect the order itself, design updates against **the order URI** with PUT/PATCH when appropriate. If the endpoint is a POST creating a child resource, define an **explicit business version header** like `Expected-Order-Version` or documented body field, then enforce CAS in the Order DB. When the application version mismatches, the contract can return **409 Conflict**; never mistake that for a 412 from HTTP `If-Match` on the target.

## 10. Updating Multiple Services: Atomicity Does Not Automatically Propagate

One database transaction cannot automatically span Warehouse, Payment, brokers, and shipping providers.

Suppose a PATCH sets order status to `READY_TO_SHIP`:

1. Order API updates `orders.status` and `version`.
2. Warehouse Service receives picking instructions.
3. Notification Service sends a notice.

If the server executes **(2) before committing (1)** and the transaction fails, the warehouse receives an invalid request. If it commits (1) and calls (2) directly yet crashes mid-flight, the warehouse instruction can be lost.

### 10.1. Complementary Pair: Transactional Outbox and Idempotent Consumers

```mermaid
flowchart LR
    API[Conditional PATCH / PUT / DELETE] --> TX[(DB TX: CAS + state + audit + outbox)]
    TX --> RELAY[Outbox relay]
    RELAY --> BROKER[(Message broker)]
    BROKER --> WH[Warehouse consumer]
    WH --> DEDUP[(Inbox / dedup store)]
```

Invariants:

- **Before commit:** verify permissions, evaluate preconditions, business guards, versioned write, audit, and outbox record inside the same local transaction.
- **After commit:** the relay may deliver events multiple times; consumers process using stable operation IDs, deduplication, and idempotent logic.
- **When external outcome is unknown:** store `PROCESSING`/`NEEDS_RECONCILIATION` and reconcile; never infer "definitely not processed" from an HTTP timeout.
- **When compensation is needed:** use Sagas/compensation per business rules instead of assuming cross-service ACID rollback.

### 10.2. Never Create Side Effects Before Preconditions Pass

Avoid:

```text
chargePayment()
if checkIfMatch():
    saveOrder()
else:
    return 412
```

If `If-Match` is false, payment may already be charged even though the API returned 412. The right path is validating permissions/preconditions and **committing execution intent** in a transaction first, then handling side effects via reliable workflows.

Even when the precondition passes at commit time, **external state may have changed**. For instance, the warehouse dispatches goods right as the Order DB transitions state. Systems need hold/stop protocols, coordination, fencing, or reconciliation; `If-Match` guards only the target representation, not every external service.

### 10.3. Idempotency and Conditional Requests Solve Different Problems

| Mechanism | Primary Protection | What It Does Not Guarantee |
| --- | --- | --- |
| `If-Match` strong ETag | Prevents overwriting target if representation changed | Does not guarantee downstream exactly-once |
| `If-None-Match: *` | Prevents creating over an existing target | Does not identify all duplicate business operations |
| `@Version`/CAS | Prevents two transactions from both writing from old version | Does not guard external side effects |
| Application `Idempotency-Key` | Detects duplicate retries of one logical operation | Does not resolve conflicts between two distinct edits |
| Transactional outbox | Prevents losing event-publishing intent after local commit | Broker/consumer still lack end-to-end exactly-once |
| Consumer dedup/inbox | Prevents re-processing a known event/command | Does not auto-recover business state if external outcome is unknown |

For side-effecting POSTs, idempotency keys are especially crucial; for PATCH/DELETE with external side effects, separate operation IDs may also be needed. Retrying after 504 must consult job state and contracts rather than looking solely at the HTTP method.

## 11. Security, Caching, and Representation Validators

### 11.1. `If-Match` Is Not Access Control

Knowing a resource's ETag does not prove the caller may modify or delete it. Before disclosing resource state and allowing mutations, the server must:

- Authenticate identity and check tenant/ownership/role.
- Prevent BOLA/IDOR: never mutate resources merely because the caller guessed an ID.
- Allow editing only permitted attributes; reject arbitrary `PATCH /status` bypassing state machines.
- Evaluate `If-Match` after normal request checks, never turning 412 into an oracle probing other resources' existence or versions.

In some APIs, `404` hides unauthorized resources consistently per policy. Error responses should follow Problem Details without returning raw SQL, stack traces, internal validators, or sensitive payloads.

### 11.2. ETags per Representation Variant

An order can have different representations by `Accept`, `Accept-Language`, user permissions, or projection. ETags must bind to the **selected representation**; never grab a raw `version` and assume it represents every variant if their content and semantics differ.

Example:

```http
GET /api/orders/ord-123 HTTP/1.1
Accept: application/json
```

The server may return a different ETag from an `application/xml` response or a permission-scoped representation. When using `Vary`, caches must key variants properly; for personal data, apply suitable cache policies like `Cache-Control: private, no-store`.

**Never treat ETags as secrets or authorization tokens.** Even though opaque, validators can leak resource modification signals if endpoints skip permission checks; protecting responses and GETs remains the server's responsibility.

### 11.3. `If-None-Match` on GET Differs from Write Preconditions

A client sending `If-None-Match` to optimize GET reads may receive `304`. Never treat a 304 result as proof a subsequent PUT/PATCH/DELETE will succeed: state can change, and permissions and business guards must still be checked on the write request.

In cached APIs, successful writes can invalidate caches per HTTP/cache rules, yet **never rely on perfect invalidation** to ensure concurrent write safety. Only CAS/locks at the database or authoritative store protect invariants at commit.

## 12. OpenAPI: Explicitly Specifying Conditional Request Requirements

Clients must know **where to obtain ETags, which headers are mandatory, and which statuses to handle**. Never declare `PATCH` without stating concurrency conditions.

Abbreviated OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Draft Orders API
  version: 1.0.0
paths:
  /api/draft-orders/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: { type: string }
    get:
      operationId: getDraftOrder
      responses:
        '200':
          description: Current representation and validator
          headers:
            ETag:
              description: Strong validator for this representation
              schema: { type: string }
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: { type: string }
                  status: { type: string }
                  deliveryNote: { type: string }
    patch:
      operationId: patchDraftOrder
      description: |
        Apply a JSON Merge Patch atomically. The caller MUST supply
        the current strong ETag of the target in If-Match.
      parameters:
        - name: If-Match
          in: header
          required: true
          description: Current strong ETag; use the value received from GET.
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                deliveryNote:
                  type: [string, 'null']
      responses:
        '204': { description: Patch committed successfully }
        '400': { description: Invalid patch syntax }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Resource not found or hidden }
        '409': { description: Business state conflict }
        '412': { description: If-Match condition failed }
        '415': { description: Unsupported patch media type }
        '428': { description: If-Match precondition required }
    delete:
      operationId: deleteDraftOrder
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
      responses:
        '204': { description: Draft deleted }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Resource not found or hidden }
        '409': { description: Business state prevents deletion }
        '412': { description: If-Match condition failed }
        '428': { description: If-Match precondition required }
```

This is a contract skeleton, omitting `securitySchemes`, Problem Details schemas, variant ETag rules, versioning, and pagination of a full system. `null` in JSON Merge Patch has special deletion impact; if the contract forbids deleting `deliveryNote`, **exclude `null` in schema/validation**.

For PUT endpoints:

- When **replacing an existing resource**, document `If-Match` alongside 200/204/412/428.
- When **creating a new resource without overwriting**, document `If-None-Match: *` alongside 201/412.
- If supporting both modes on the same URI, clarify how the server distinguishes them and how unconditioned requests are handled.

OpenAPI is a **contract specification**, not an automatic implementation of DB CAS or valid ETags. Contract tests must connect the documentation to actual runtime behavior.

## 13. Automated Testing: From Controller to Concurrent Transactions

### 13.1. MockMvc Test for Headers and Statuses

The Spring MVC Test example below uses the controller and exception handler from Section 9 with a fake service solely to verify **HTTP protocol behavior**:

```java
package example.orders.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class DraftOrderConditionalHttpTest {

    private int committedPatches = 0;

    private final DraftOrderApplicationService fake =
            new DraftOrderApplicationService() {

        @Override
        public void patchAtomically(
                String id, String ifMatch, JsonNode patch, String actor) {
            // Fake checks one scenario; production must parse If-Match per standard
            // and use database transactions + version guards.
            if (!"\"draft-v7\"".equals(ifMatch)) {
                throw new PreconditionFailedException();
            }
            committedPatches++;
        }

        @Override
        public void deleteAtomically(
                String id, String ifMatch, String actor) {
            if (!"\"draft-v7\"".equals(ifMatch)) {
                throw new PreconditionFailedException();
            }
        }
    };

    private final MockMvc mvc = MockMvcBuilders
            .standaloneSetup(new DraftOrderController(fake))
            .setControllerAdvice(new ConditionalErrorHandler())
            .build();

    @Test
    void missingIfMatchReturns428() throws Exception {
        mvc.perform(patch("/api/draft-orders/ord-123")
                    .principal(() -> "alice")
                    .contentType("application/merge-patch+json")
                    .content("{\"deliveryNote\":\"Gọi trước\"}"))
            .andExpect(status().is(428));
        assertEquals(0, committedPatches);
    }

    @Test
    void staleIfMatchReturns412WithoutCommit() throws Exception {
        mvc.perform(patch("/api/draft-orders/ord-123")
                    .principal(() -> "alice")
                    .header(HttpHeaders.IF_MATCH, "\"draft-v6\"")
                    .contentType("application/merge-patch+json")
                    .content("{\"deliveryNote\":\"Gọi trước\"}"))
            .andExpect(status().isPreconditionFailed());
        assertEquals(0, committedPatches);
    }

    @Test
    void matchingIfMatchAllowsPatch() throws Exception {
        mvc.perform(patch("/api/draft-orders/ord-123")
                    .principal(() -> "alice")
                    .header(HttpHeaders.IF_MATCH, "\"draft-v7\"")
                    .contentType("application/merge-patch+json")
                    .content("{\"deliveryNote\":\"Gọi trước\"}"))
            .andExpect(status().isNoContent());
        assertEquals(1, committedPatches);
    }

    @Test
    void staleDeleteIsRejected() throws Exception {
        mvc.perform(delete("/api/draft-orders/ord-123")
                    .principal(() -> "alice")
                    .header(HttpHeaders.IF_MATCH, "\"draft-v6\""))
            .andExpect(status().isPreconditionFailed());
    }
}
```

This is an **HTTP-layer contract test**; the fake service's simple string comparison merely simulates responses, **not a standard ETag implementation** or race protection. Real concurrency tests must exercise real repositories and transactions.

### 13.2. End-to-End Test Matrix

| Request | Server State | Expectation |
| --- | --- | --- |
| GET resource | Resource exists | 200 and accurate strong ETag |
| Replacement PUT + matching `If-Match` | Version unchanged, authorized actor | 200/204, one commit, new version |
| Replacement PUT + stale ETag | Version changed | 412, no overwrite |
| Create-only PUT + `If-None-Match: *` | URI absent | 201, resource created once |
| Create-only PUT + `If-None-Match: *` | URI exists | 412, no overwrite |
| Concurrent create-only PUTs | Two requests on vacant URI | Only one creates; other does not overwrite |
| Merge Patch + matching `If-Match` | Valid state | 204/200, only allowed fields change |
| Multi-step JSON Patch, one step fails | Last step invalid | Zero partial changes |
| PATCH and PUT on same version | Two clients edit concurrently | At most one commits based on old version |
| DELETE + current `If-Match` | Unchanged, deletable | 204 or defined deletion contract |
| DELETE + stale `If-Match` | Someone else edited | 412, resource not deleted |
| PUT/PATCH/DELETE missing `If-Match` under mandatory policy | Header omitted | 428, zero side effects |
| Unsupported method on resource | Route exists without mapping | 405 + Allow |
| Weak validator in `If-Match` | Client sends `W/"v7"` | Never counts as strong match |
| `If-Match` list and wildcard | Sends multiple ETags / `*` | Handled per HTTP semantics, parsed cleanly |
| Bad auth, wrong tenant | Resource may exist | 401/403/404 per policy, no data leaked |
| Business guard fails | Matching ETag yet state disallows | 409 or business error code |
| Retry after timeout | Earlier commit may have happened | No duplicate side effects; client can reconcile |

### 13.3. Database Concurrency Test Using Two Transactions

A single-threaded `MockMvc` test cannot prove atomicity. Use a test with a real database (or equivalent integration environment), two independent transactions, and synchronized startup:

```text
Given:
  order ord-123 exists at version 7, status DRAFT
  both A and B read version 7

When:
  A PATCHes with If-Match "v7" -> new deliveryNote
  B PATCHes with If-Match "v7" -> new shippingAddress
  both try to commit concurrently

Then:
  exactly one mutation based on v7 commits
  the other fails with a concurrency/precondition response
  final order version advances once (to v8)
  audit/outbox contains exactly one successful state-change event
  no partial PATCH state exists
```

Use a **latch/barrier** in tests to drive both requests into contention intentionally; never rely on `Thread.sleep()` assuming a race happens. Repeat tests multiple times against the production database engine/isolation level, since in-memory databases or mock repositories do not mirror real locking semantics.

### 13.4. Testing Lost Updates and ABA

A test suite should verify **before** and **after** adding version guards:

1. Two clients read v7; A changes address, B changes note using full-body PUTs.
2. Without guard: one change can be lost.
3. With `If-Match` + CAS: one request succeeds, the stale one fails; client reloads for deliberate merge.
4. Delete then recreate same ID: old-generation ETag must never match new-generation ETag when semantics distinguish them.

For `increment`-style PATCHes, test timeout retries and idempotency/outbox. A 412 on the second call **does not rule out** that the first call committed.

## 14. Verifying the Contract with curl

Suppose the sample API runs at `http://localhost:8080` in a learning environment and the resource exists, with auth disabled or using a valid test token. Adjust commands to match a real application's contract.

### 14.1. Receiving ETag from GET

```bash
curl -i http://localhost:8080/api/draft-orders/ord-123
```

Sample response:

```http
HTTP/1.1 200 OK
ETag: "draft-v7"
Content-Type: application/json

{"id":"ord-123","status":"DRAFT","deliveryNote":"Giao giờ hành chính"}
```

### 14.2. PATCH with the Read Validator

```bash
curl -i -X PATCH http://localhost:8080/api/draft-orders/ord-123 \
  -H 'If-Match: "draft-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"deliveryNote":"Gọi trước khi giao"}'
```

Expected when version is still v7: success per contract, e.g., `204`. If version changed: `412` and no update.

### 14.3. Stale DELETE Must Not Delete

```bash
curl -i -X DELETE http://localhost:8080/api/draft-orders/ord-123 \
  -H 'If-Match: "draft-v6"'
```

When the resource holds validator `"draft-v7"`, the server must refuse deletion due to the false condition; response is normally `412` once authentication, permissions, and normal checks pass.

### 14.4. Non-Overwriting Create-Only PUT

```bash
curl -i -X PUT http://localhost:8080/api/user-preferences/u-42 \
  -H 'If-None-Match: *' \
  -H 'Content-Type: application/json' \
  --data '{"locale":"vi-VN","notificationsEnabled":true}'
```

If the URI does not exist and creation is allowed: `201`. Resending when the URI exists: `412`; **must not overwrite** existing content. Note this is a **separate endpoint example**, not part of `DraftOrderController` in Section 9 (which exposes only PATCH/DELETE).

### 14.5. Testing 428

```bash
curl -i -X PATCH http://localhost:8080/api/draft-orders/ord-123 \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"deliveryNote":"Gọi trước"}'
```

If the contract mandates `If-Match`, the response should be `428 Precondition Required` without mutations. When Spring Security is enabled, ensure the request clears authentication/CSRF layers to genuinely reach precondition evaluation.

## 15. Anti-Patterns When Designing Conditionals and Concurrency

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Checking `if (etag.equals(current))` before an unguarded UPDATE | TOCTOU race, lost update | CAS/locks/JPA `@Version` at commit point |
| Using `If-Match: *` instead of a specific ETag against lost updates | Checks existence only, ignores versions | Send the strong ETag that was read |
| Using `If-None-Match: *` when updating an existing resource | Inverted semantics; always false when target exists | Use `If-Match` for conditional replacement |
| Sending weak ETag `W/"..."` in `If-Match` and matching raw strings | Violates HTTP strong comparison | Use strong validators per representation |
| Using second-resolution timestamps as infallible revisions | Two edits in one second can go undetected | Authoritative strong ETag/version at data source |
| Dropping `If-Match` to retry after `412` | Overwrites others' edits | Re-GET, merge deliberately, send new validator |
| Multi-step PATCH committing incrementally | Half-updated state | Apply patch atomically in transaction/document |
| Treating `@Version` as the entire HTTP handling layer | Missing `If-Match`, 428/412, and representation binding | Separate HTTP contract from DB concurrency guard |
| Returning `409` for every ETag mismatch | Clients cannot classify HTTP preconditions | Return `412` when HTTP condition fails |
| Returning `412` for permission or business state errors | Can leak resources and trigger bad retries | 401/403/404 or 409 per cause |
| Putting parent order ETag on subresource-creation POST as `If-Match` | Validates wrong HTTP target | Use PATCH/PUT on order or documented custom `expected-version` |
| Firing events or charging payments before CAS commits | Side effects occur even when update is rejected | Outbox after transaction, idempotent consumers |
| Catching optimistic lock and returning 204 | Client thinks write succeeded despite no commit | Rollback, classify error, return accurate status |
| Thinking idempotent DELETE means always returning 204 | Masks missing or modified resource states | Separate idempotent effect from HTTP status |
| Running only single-threaded MockMvc tests | Misses races between real transactions | Concurrency tests with production-like DB/isolation |
| Reusing ETags after deleting and recreating same ID | Stale conditional writes hit wrong generation | Generation IDs/tombstones/non-repeating versions |
| Treating `If-Match` as authorization | BOLA/IDOR, unauthorized edits | Verify tenant and permissions before revealing/editing |

## 16. Practice Exercise: Managing Shipment Drafts

### 16.1. Problem Statement

A shipment management system exposes:

```text
GET    /api/shipments/{id}
PUT    /api/shipments/{id}
PATCH  /api/shipments/{id}
DELETE /api/shipments/{id}
```

Rules:

- `DRAFT`: address and delivery note may be edited; deletable.
- `READY`: only delivery note may be edited within limits.
- `DISPATCHED`: neither deletable nor address-editable via these endpoints.
- Staff A and B may work simultaneously; system uses strong `ETag`s.
- Creating a new shipment URI via PUT is allowed only if the ID does not yet exist.
- Every state change writes an audit record; issuing dispatch instructions writes to an outbox.

Suppose:

```http
GET /api/shipments/s-42
```

returns:

```http
HTTP/1.1 200 OK
ETag: "shipment-s42-v5"
Content-Type: application/json

{"id":"s-42","status":"DRAFT","address":"A","deliveryNote":"Ban đầu"}
```

Both employees read `v5`. A sends PATCH changing the address; B sends PUT changing the note with the full representation from `v5`.

**Practice requirements:**

1. Write A's PATCH request with `If-Match` and the right media type.
2. Write B's PUT request with `If-Match`, and explain what the server must do if A commits first.
3. Write the **create-new** PUT request for `/api/shipments/s-99` with `If-None-Match: *`; describe the race when two clients create simultaneously.
4. Write a DELETE request with a stale ETag and explain the difference between 412 and 409.
5. Design SQL or pseudocode with **version + status guards** and rowcount/rollback handling.
6. Choose status codes for missing `If-Match`, missing permission, missing resource, disallowed state, and version mismatch.
7. Write a concurrent PATCH/PUT test proving **only one operation based on v5 commits**.
8. Explain how to avoid emitting two dispatch events or calling Warehouse twice if the API times out after committing.

### 16.2. Suggested Solution

**A's PATCH:**

```http
PATCH /api/shipments/s-42 HTTP/1.1
If-Match: "shipment-s42-v5"
Content-Type: application/merge-patch+json

{"address":"Địa chỉ mới"}
```

**B's PUT** (carrying full representation per contract):

```http
PUT /api/shipments/s-42 HTTP/1.1
If-Match: "shipment-s42-v5"
Content-Type: application/json

{
  "id":"s-42",
  "status":"DRAFT",
  "address":"A",
  "deliveryNote":"Gọi trước khi giao"
}
```

If A commits first, current version becomes v6. The server **must not** let B overwrite the new address: `"shipment-s42-v5"` evaluates false → `412`, B reloads and decides how to merge. If actual state already transitioned to `DISPATCHED`, rejecting an address change may also involve a **business guard**, yielding `409` per contract once preconditions pass.

**Create without overwrite:**

```http
PUT /api/shipments/s-99 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"id":"s-99","status":"DRAFT","address":"B","deliveryNote":""}
```

Unique constraints and transactions ensure only one request creates successfully, typically `201`; the other must not overwrite and can receive `412` on unmet creation precondition. Correctness cannot rest solely on a SELECT prior to INSERT.

**DELETE with stale validator:**

```http
DELETE /api/shipments/s-42 HTTP/1.1
If-Match: "shipment-s42-v4"
```

When current ETag is v6, precondition fails → **412**, no deletion. If current ETag matches while `DISPATCHED` forbids deletion, that is a business conflict → **409**.

**Illustrative SQL guard:**

```sql
BEGIN;

UPDATE shipments
SET delivery_note = :note,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND status IN ('DRAFT', 'READY')
RETURNING id, version;

-- Exactly one row -> insert audit and outbox, then COMMIT.
-- Zero rows -> ROLLBACK, classify 404 / 409 / 412.
COMMIT;
```

Missing mandatory precondition header returns **428**. Missing credentials/permissions yield **401/403**; never substitute validators for authorization. The system must guard state/version inside transactions or CAS at the authoritative store.

**Outbox/Idempotency:** Audit and outbox records are written inside the winning transaction; workers may receive events repeatedly, requiring deduplication by operation ID. On HTTP timeout, clients must not blindly issue new dispatch commands merely because no 2xx arrived; inspect state and retry per contract.

### 16.3. Self-Evaluation Checklist

- [ ] `If-Match` uses the strong ETag of the **target URI** for PUT/PATCH/DELETE.
- [ ] `If-None-Match: *` is used for create-only PUT with unique constraints against races.
- [ ] Missing mandatory precondition → 428; false precondition → 412; business conflict → 409.
- [ ] Authorization and per-resource permissions execute independently of validators.
- [ ] PUT replaces whole state per contract; PATCH accepts only published patch media types.
- [ ] Multi-operation PATCHes or coupled data apply **atomically**.
- [ ] Version/state checks bind directly to **write/commit time**, not just the controller.
- [ ] Competing transactions yield "one wins, one rejected" when sharing a stale version.
- [ ] Retries after timeout produce zero duplicate external side effects.
- [ ] OpenAPI, Problem Details, and HTTP/DB tests express the exact same contract.

## 17. Conclusion

HTTP preconditions for **PUT, PATCH, and DELETE** are the protocol tools clients use to state **"perform this operation only if the target resource remains in the state I observed."** `If-Match` with a **strong ETag** is the standard way to protect conditional writes; `If-None-Match: *` enables **non-overwriting** creation PUTs; `If-Unmodified-Since` offers a time-based option when strong validators are absent. On false conditions, the server returns **412**; when mandatory preconditions are omitted, **428**; and business state conflicts use **409** per contract.

Most importantly, **never equate valid headers with atomicity**. The server must enforce version and business invariants directly at commit time using transactions, CAS, optimistic/pessimistic locking, or constraints. For cross-service effects, add outbox, idempotency, deduplication, and reconciliation. Thus REST APIs preserve HTTP semantics while preventing lost updates, duplicate executions, and unintended overwrites.

### Reference Specifications

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, entity tags, PUT, and DELETE.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): ETags and read revalidation.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics and atomicity.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `test`, `add`, `remove`, `replace` operations.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): partial updates via merge patch representations.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standardized error response format.
