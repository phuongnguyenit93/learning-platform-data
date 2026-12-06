# 412 Precondition Failed and the Re-Read and Reconcile Flow

## 1. Why Sending PUT/PATCH Alone Is Not Enough for Safe Updates

REST APIs routinely allow multiple applications and users to view and edit the same resource. For example, two employees open the same order `ord-42`. Person A changes the shipping address; person B changes the note. Both start from the old copy of the order. If the application submits the entire representation and the server overwrites it **without checking the version**, the later request can erase the earlier request's changes.

This phenomenon is called a **lost update**: both operations report success, yet the final state preserves only part of the users' intents. Using transactions so each individual UPDATE is atomic **is not enough** to prevent lost updates; each transaction can still overwrite data just committed by another transaction.

HTTP provides **conditional requests**: the client sends a precondition based on a known resource state, and the server executes the request only while that condition still holds. For resource updates, the common pair is:

- `ETag` in a GET response: identifier/validator of the **representation** just returned.
- `If-Match` in a PUT/PATCH/DELETE request: instructs the server to apply the change only if the selected representation still matches the validator sent by the client.

When the condition no longer holds, the server typically returns **412 Precondition Failed**. This is not merely "operation failed": it signals to the client **not to blindly overwrite**, but instead re-read the state and decide how to reconcile.

This lesson belongs to the **Conditionals and Concurrency** chapter of module `INTEGRATION_API_REST`. It connects resource design, URIs, HTTP methods, status codes, and data contracts with optimistic concurrency, pagination/caching, idempotency, OpenAPI, authn/authz, error handling, and testing using Java/Spring or equivalent technologies.

### Learning Objectives

After this lesson, you will be able to:

1. Interpret `412 Precondition Failed` accurately and distinguish it from `409`, `428`, `304`, and validation errors.
2. Use **strong ETag** with `If-Match` to prevent lost updates across multiple HTTP requests.
3. Design the **GET → edit → conditional PUT/PATCH → 412 → re-GET → reconcile → resubmit** workflow.
4. Perform a **three-way merge** using the base, local changes, and latest remote version; recognize when to prompt the user.
5. Ensure condition checking and data writes are **atomic at the database**, rather than checking only in the controller.
6. Model structured errors with Problem Details, publish OpenAPI contracts, and test concurrent updates.
7. Identify pitfalls involving caching, offline state, access permissions, and retry side effects.

## 2. Running Example: Two Clients Editing the Same Order

Suppose `GET /orders/ord-42` returns the initial state:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"
Cache-Control: private, no-cache

{
  "id": "ord-42",
  "status": "DRAFT",
  "shippingCity": "Hà Nội",
  "note": "Giao buổi sáng"
}
```

In this example, `"order-42-v7"` is an **assumed valid strong entity tag**. A real system must ensure its ETag generation satisfies strong-validator semantics for the selected representation; simply concatenating a version string does not make it valid by default.

Clients A and B both read ETag v7. B submits a note change:

```http
PATCH /orders/ord-42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-42-v7"

{"note":"Giao sau 17 giờ"}
```

The server verifies v7 still matches, applies the patch, commits, and returns the new ETag:

```http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
```

At this point A still uses v7 to update the city:

```http
PATCH /orders/ord-42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-42-v7"

{"shippingCity":"Đà Nẵng"}
```

Response:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource/version-mismatch",
  "title": "Resource has changed",
  "status": 412,
  "detail": "The order was updated since your last read. Please reload and review changes.",
  "instance": "/orders/ord-42",
  "code": "resource.version_mismatch"
}
```

**Key observation:** A's request is **not committed** just because it arrived later. Server data keeps city "Hà Nội", note "Giao sau 17 giờ", and version v8. Client A must decide whether its intent to change the city can be applied onto v8.

## 3. Understanding `412 Precondition Failed` Accurately

Per HTTP Semantics (RFC 9110), `412` indicates one or more conditions given in **the request precondition headers** evaluated to false on the server. Common precondition headers:

| Header | Typical Purpose | Comparison / Notes |
| --- | --- | --- |
| `If-Match` | Write only if representation still matches a known ETag | Uses **strong comparison** |
| `If-None-Match` | GET cache validation; or avoid overwrite on creation | Uses **weak comparison**; GET/HEAD match usually returns 304, other methods match usually returns 412 |
| `If-Unmodified-Since` | Execute only if resource unchanged since supplied HTTP-date | Time-based condition; generally less precise than ETag |
| `If-Modified-Since` | Check if GET/HEAD needs to re-download representation | If unchanged, usually returns 304 |
| `If-Range` | Apply byte range only if validator matches | Used with range requests; not the main tool against lost updates |

**412 does not mean every business conflict.** It is tied to the failure of an **HTTP precondition** in the request. If there is no precondition and an order is already `SHIPPED` so it cannot be cancelled, `409 Conflict` describes it better. If the server mandates `If-Match` and the client omits it, `428 Precondition Required` may be returned per policy.

### Do Not Confuse `If-Match` with `If-None-Match`

```http
If-Match: "order-42-v7"
```

means "execute only when the current validator matches v7." Conversely:

```http
If-None-Match: "order-42-v7"
```

means "execute only when the current validator **does not** match v7" per applicable rules. On GET, `If-None-Match` is widely used to receive `304 Not Modified` when content has not changed. **Never substitute `If-None-Match` for `If-Match` to prevent lost updates**, because the condition's meaning is inverted.

### What Does `If-Match: *` Do?

```http
If-Match: *
```

Requires the operation to proceed only when **a current representation exists** for the target resource. It helps avoid updating a nonexistent resource, yet **does not guarantee the version has not changed**, so it is insufficient to stop lost updates. A server may require a specific ETag rather than allowing `*` on operations that must prevent overwrites.

Conversely, `If-None-Match: *` is commonly paired with `PUT` having resource-creation semantics at a known URI to avoid overwriting an existing resource; if it already exists, the condition fails and may return `412`. Never blindly apply this to every `POST` without examining endpoint design.

## 4. Strong ETags, Weak ETags, and Double Quotes

An ETag is an entity tag (validator) issued by the server for the **selected representation**. It is an opaque token to the client: clients should store **the exact value**, without decoding record names or incrementing versions themselves.

```http
ETag: "order-42-v7"
```

is an example of a strong entity tag. A weak ETag has the `W/` prefix:

```http
ETag: W/"order-42-v7"
```

**`If-Match` uses strong comparison**; weak entity tags are not considered a strong validator match during evaluation. Thus a client protecting updates should not grab a weak ETag and expect `If-Match` to succeed.

### When Is an ETag Truly "Strong"?

Calling a string a strong ETag is not enough. The server must issue validators matching each selected representation:

- If the bytes of the representation change, a strong validator must not continue to apply as if the representation were identical.
- APIs with multiple media types, languages, compression encodings, or permission variants must account for each representation's ETag and proper `Vary` headers.
- If the ETag is derived from a DB version, ensure every mutation affecting the representation updates the version/validator promptly; never omit computed fields, schemas, related files, or chosen variants.
- If a proxy/CDN alters content coding, it must also handle validators accurately for the representation actually delivered.

Hashing the representation content can yield a strong validator when computed accurately. A DB version can also be used when the mapping is semantically guaranteed. There is no rule forcing an ETag to be a hash, ID, or version number.

### Order of Precondition Evaluation

Servers must apply HTTP conditional request rules and precedence when multiple headers appear. For instance, `If-Match` takes precedence over `If-Unmodified-Since` where applicable. **Do not combine headers with arbitrary boolean logic**, and do not return `412` after a higher-priority routing or authentication failure already prevents processing. Per HTTP, preconditions are generally evaluated only when the request would otherwise yield a successful response.

## 5. Lost Update Through a Sequence Diagram

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as PostgreSQL
    A->>API: GET /orders/ord-42
    API->>DB: Read version 7
    API-->>A: 200 + ETag "v7"
    B->>API: GET /orders/ord-42
    API-->>B: 200 + ETag "v7"
    B->>API: PATCH note, If-Match "v7"
    API->>DB: Check v7 + write note + increment version
    DB-->>API: Commit v8
    API-->>B: 204 + ETag "v8"
    A->>API: PATCH city, If-Match "v7"
    API->>DB: Check current precondition
    DB-->>API: Current version v8
    API-->>A: 412 Precondition Failed; no write
    A->>API: GET /orders/ord-42
    API-->>A: 200 + new state + ETag "v8"
    Note over A,API: A compares base/local/remote, decides merge
    A->>API: PATCH city, If-Match "v8"
    API->>DB: Check v8 + commit v9
    API-->>A: 204 + ETag "v9"
```

The diagram assumes B's note change and A's city change **do not semantically conflict**, so the server allows both. If the order status transitioned to a state forbidding address edits, client A must not auto-"merge" merely because fields differ; the server must re-check business invariants.

### Two Levels of Correctness

1. **Correctness at the HTTP layer:** server returns 412 when the client's ETag is stale; does not apply requests failing preconditions.
2. **Correctness at the storage layer:** version check and commit must be atomic; two server instances cannot both read v7, write, and both succeed.

A controller that merely compares `If-Match` against a pre-read version and then writes with an unconditional UPDATE still suffers from a race window between check and write.

## 6. When to Use 304, 409, 412, 422, and 428

| Scenario | Typically Appropriate Status | Explanation |
| --- | --- | --- |
| `GET` with `If-None-Match` matching selected representation | **304 Not Modified** | No need to retransmit body; client/cache already has matching copy |
| `PATCH` with `If-Match` mismatching current strong ETag | **412 Precondition Failed** | HTTP precondition failed |
| `PUT` with mismatching `If-Match` | **412** | Must not overwrite newer version |
| `PUT` with `If-None-Match: *` when URI already has representation | **412** | Create-only precondition failed |
| API mandates precondition but write/delete request omits header | **428 Precondition Required** if that policy applies | Tells client to supply precondition |
| Request has valid version but violates business state transition | **409 Conflict** | Resource state conflict |
| Valid JSON body, data fails validation | **422 Unprocessable Content** per contract | Content cannot be processed |
| Malformed JSON body | **400 Bad Request** | Request cannot be parsed validly |
| Unsupported request media type | **415 Unsupported Media Type** | Unsupported body format |
| Unauthenticated / unauthorized | **401/403** as applicable | Do not replace with 412 |
| Resource absent or hidden per policy | **404 Not Found** if appropriate | Not a pure version error |
| Database write failure | Appropriate **5xx** | Server error, not a stale ETag |

**HTTP nuance:** when a precondition is false, RFC 9110 allows cases where the server can return a success response if it reliably determines the requested change **was already applied previously**. This is a strictly guarded exception, not license to silently ignore `If-Match`. This lesson follows the standard policy: stale ETag with no proof the request already applied → **412**.

### Do Not Mix `412` with Field Validation Errors

Request:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v8"

{"shippingCity":""}
```

If v8 is current and `shippingCity` cannot be empty, **422** fits per validation policy. If v8 is stale, the server evaluates `If-Match` and returns **412** before applying the change; do not swap 412 for 422 merely because the body also contains an invalid field.

## 7. Standard Flow Upon Receiving 412: Stop Writing, Re-Read, Then Reconcile

The client's goal is not to force the PATCH through at all costs. The client must **preserve the user's intent** while **not destroying valid edits made by others**.

A sound workflow:

1. **Retain base state:** at GET time, keep the `base` snapshot and accompanying ETag.
2. **Track local changes:** as the user edits fields, store `local intent` rather than keeping only the fully edited representation.
3. **Send conditional update:** `If-Match: <base ETag>`.
4. **Receive 412:** do not update UI as if saved; do not guess the new ETag.
5. **Re-GET resource:** fetch the `remote/current` copy and new ETag; if needed to bypass stale caches, demand revalidation via appropriate HTTP mechanisms.
6. **Reconcile:** compare `base`, `local`, and `remote` by field and business rules.
7. **If safely mergeable:** construct a new change on top of the latest version, and resubmit with **the new ETag**.
8. **If conflicting:** present choices to the user or launch a specialized workflow, keeping the local draft; never auto-overwrite.
9. **If another 412 arrives:** follow a bounded loop policy; never retry infinitely.

```mermaid
flowchart TD
    A["GET -> base + ETag v7"] --> B["User edits locally"]
    B --> C["PATCH/PUT with If-Match v7"]
    C --> D{"HTTP outcome?"}
    D -- "2xx" --> DONE["Update ETag and state; succeeded"]
    D -- "412" --> E["Re-GET remote + current ETag"]
    D -- "409/422/403/..." --> OTHER["Handle per respective error"]
    E --> F["Compare base, local intent, remote"]
    F --> G{"Can reconcile safely?"}
    G -- "Yes" --> H["Build new proposal onto remote"]
    H --> I["Resubmit with remote If-Match"]
    I --> D
    G -- "No" --> J["Keep draft, ask user to decide"]
```

### Notes on Re-GET After 412 and Caching

A client can send:

```http
GET /orders/ord-42 HTTP/1.1
Cache-Control: no-cache
Accept: application/json
```

to require caches to revalidate before reusing a response. When needing the full body for reconciliation, ensure the client gets **the current body** rather than accidentally using stale cached state from before. An old `If-None-Match` can also revalidate GET; if the representation changed, the origin returns 200 with the new body, whereas 304 carries no body if the validator still matches. Where multiple variants exist, `Accept`/`Vary` and the selected representation's ETag must remain consistent.

Do not use `Cache-Control: no-store` as a substitute for concurrency control. Even accurate caching cannot stop two transactions from editing the same resource concurrently.

## 8. Three-Way Merge: Base – Local – Remote

A **three-way merge** compares:

- **Base (B):** the content the client read before starting edits.
- **Local (L):** the content or change intent the user wants to apply relative to B.
- **Remote (R):** the latest content returned by the server after 412.

The goal is to automatically apply the client's changes onto R only when **no true conflict exists**. Keeping B or a sufficiently detailed change set is mandatory; knowing only L and R typically cannot tell who edited which value.

### Example with Two Independent Fields

| Field | Base B, v7 | A's Local L | Remote R, v8 edited by B | Decision |
| --- | --- | --- | --- | --- |
| `shippingCity` | Hà Nội | Đà Nẵng | Hà Nội | A changed; R unchanged → take Đà Nẵng |
| `note` | Giao buổi sáng | Giao buổi sáng | Giao sau 17 giờ | A unchanged; R changed → keep new note |
| `status` | DRAFT | DRAFT | DRAFT | Unchanged; verify rules before writing |

Merged proposal:

```json
{
  "shippingCity": "Đà Nẵng",
  "note": "Giao sau 17 giờ",
  "status": "DRAFT"
}
```

You do not necessarily have to PUT the entire object. If the API supports Merge Patch for `shippingCity`, client A only needs to send its own edit onto v8:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v8"

{"shippingCity":"Đà Nẵng"}
```

Thus B's new note remains preserved. The server still validates permissions, order status, and validity at commit time.

### Example with Conflict on the Same Field

| Field | Base B | Local L | Remote R | Observation |
| --- | --- | --- | --- | --- |
| `shippingCity` | Hà Nội | Đà Nẵng | Hải Phòng | Both A and B changed it differently from B |

No automatic merge is always right. The client can display:

> The shipping city was updated to Hải Phòng while you were editing. Would you like to keep the latest city or apply Đà Nẵng?

This is an **illustrative UI pattern**, not an HTTP specification. In critical flows such as payments, quantities, credit limits, shipping status, or legal records, re-confirmation, permission re-checks, or a dedicated business workflow may be required rather than letting users immediately "choose to overwrite."

### Field-Level Comparison Rules

| B vs. L | B vs. R | Suggested Handling |
| --- | --- | --- |
| Unchanged | Unchanged | Keep B |
| Unchanged | R changed | Keep R |
| L changed | Unchanged | Can apply L onto R after validation |
| L changed | R changed to same value | Usually intents converged; still check invariants |
| L changed | R changed to different value | **Conflict requiring resolution** |

These rules cover only the basics. With nested objects, arrays, counters, state transitions, and cross-field invariants, conflicts can arise **even when fields differ**.

## 9. When Must Auto-Merging Be Forbidden?

Not every field-independent edit is business-independent:

1. **Price/discount:** A changes quantity, B changes discount rate. Two separate fields, yet total amount must be recalculated.
2. **Order and payment:** A changes address, B confirms delivery; address may no longer be editable past that milestone.
3. **Accounts and permissions:** A changes role, B changes access scope; mechanical merging can grant unintended privilege escalation.
4. **Arrays:** two people delete/insert items at different indices. An old JSON Patch index may no longer point to the intended element.
5. **Long text:** two edits on the same field may require text-range diff/merge rather than simple "field equal/different" checks.
6. **Inventory:** incrementing/decrementing stock is a domain operation with invariants; never blindly resubmit an "absolute value" onto a new version.
7. **Approval-gated data:** the latest update may already be signed or approved; a stale client must not overwrite it.

**Practical guideline:** classify fields as `mergeable`, `merge-with-confirmation`, and `never-auto-merge`. These rules belong to the domain and must be defined by the server and/or UI, not left solely to a generic diff library.

### Why "Last Write Wins" Is Dangerous

If a client receives 412, immediately GETs the latest copy, and **re-PUTs its entire old local copy with the new ETag**, the request may succeed while erasing the other person's edits. Updating the ETag header without real reconciliation merely **shifts the lost update to the client tier**.

Choose last-write-wins only when the contract intentionally designs for it and its impact is acceptable (e.g., low-stakes preferences), never as the default for orders, financials, or collaborative resources.

## 10. PUT, PATCH, JSON Patch, and User Intent

During reconciliation, it is vital to distinguish **desired representation** from **intended change set**.

| Method | What Does Client Send? | Risk After 412 | Strategy |
| --- | --- | --- | --- |
| `PUT` | Resource representation per replacement contract | Old local copy overwrites other remote fields if reapplied naively | Reconcile B/L/R, assemble complete new representation, send new If-Match |
| JSON Merge Patch | Object describing fields to merge; `null` inside object normally indicates member removal | May accidentally delete fields or use stale values | Build new patch from **local intent**, verify writable fields and null semantics |
| JSON Patch | Array of `test/add/remove/replace/move/copy` ops by path | Old paths/indices/conditions may no longer hold | Rebuild ops against remote, combining `test` and If-Match |
| Domain action (POST command resource) | Business intent, e.g., "request cancellation" | Business preconditions may have changed since read | Issue dedicated request with idempotency and state checks |

**HTTP PATCH is atomic at the level of applying its change set** (RFC 5789): either all patch operations succeed, or none are applied. Yet atomicity of a single PATCH request **does not prevent** multiple clients from overwriting each other. `If-Match`/version controls read-write concurrency across requests.

### JSON Patch Example Using `test`

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-42-v8"

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/shippingCity","value":"Đà Nẵng"}
]
```

`test` expresses an expectation at a document path. `If-Match` expresses a condition on the selected representation. Both mechanisms complement each other without replacing transactions and commit-time version guards. A failed `test` can map to `409` or another code per contract; if `If-Match` itself mismatches, classify as **412**.

## 11. Client State Machine: Preserving the Draft During Reconciliation

Web/mobile apps should define explicit states:

```text
CLEAN
  Holds base + ETag, no local modifications
DIRTY
  User is editing; stores local changes
SAVING
  Sending conditional PATCH/PUT
SAVED
  2xx success; replaces base with new copy, updates ETag
CONFLICT
  412; retains local draft, re-GETs and compares B/L/R
MERGE_READY
  Proposed changes built; awaiting confirmation if required
ERROR
  401/403/409/422/5xx; handle per error category
```

Never discard the draft simply because the server returned 412. A client might store:

```json
{
  "resourceUri": "/orders/ord-42",
  "baseEtag": "\"order-42-v7\"",
  "base": {
    "shippingCity": "Hà Nội",
    "note": "Giao buổi sáng"
  },
  "localChanges": {
    "shippingCity": "Đà Nẵng"
  }
}
```

This is an illustrative state structure. When retaining offline data or using local storage, protect sensitive fields and draft lifecycles; never store authentication tokens inside draft state. The ETag in `baseEtag` must be stored in its exact syntax, including double quotes. Never treat an ETag as an integer that the client increments from v7 to v8.

### Bounding Automatic Reconciliation Attempts

If many clients continuously write the same resource, client A may keep hitting 412 immediately after merging. Instead of an infinite loop:

- Allow a bounded number of attempts for truly safe merges.
- Surface conflicts and ask confirmation for high-impact data.
- Apply sensible delay/backoff under heavy contention, noting **backoff does not replace version protection**.
- Separate network/5xx errors from 412; never treat all errors as version conflicts.
- Monitor 412 rates to spot UX or synchronization bottlenecks.

## 12. Checking and Writing Must Be Atomic in Persistence

This is the most commonly overlooked aspect. Dangerous logic:

```text
current = SELECT order WHERE id = ...
if current.version != expected:
    return 412

// Between these two lines, another request can write a new version!

UPDATE orders SET ... WHERE id = ...
return 204
```

When multiple API instances run in parallel, an in-memory application lock does not protect all requests either. Use storage concurrency primitives:

1. **Optimistic concurrency** via conditional UPDATE on version/validator.
2. **Transaction + row lock** to check and modify within the same boundary.
3. Or equivalent transaction/compare-and-swap mechanisms provided by the DB.

### 12.1. SQL Compare-and-Swap

Suppose the table has a `version` incremented on every protected change:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    shipping_city VARCHAR(200) NOT NULL,
    note VARCHAR(400),
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL
);
```

For a patch changing only `shipping_city`:

```sql
UPDATE orders
SET shipping_city = :new_city,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'DRAFT'
RETURNING version;
```

If exactly one row is returned, the update won both version and domain predicates at statement execution time. If zero rows are returned, possible reasons include:

- Resource does not exist or does not belong to the authorized tenant.
- Version has changed (related to `412`).
- Status is no longer `DRAFT` (business conflict, potentially `409`).

Therefore **do not blindly map every zero-row result to 412**. Classify per security/transaction policy, inspecting state safely without leaking cross-tenant info. When spanning multiple tables or cross-table invariants, wrap operations in a transaction and check relevant constraints.

### 12.2. Pessimistic Lock

```sql
BEGIN;

SELECT id, status, version, shipping_city, note
FROM orders
WHERE id = :order_id AND tenant_id = :tenant_id
FOR UPDATE;

-- Compare If-Match against current version/ETag.
-- If mismatched: ROLLBACK and return 412.
-- If domain invariant fails: ROLLBACK and return 409/422 as appropriate.

UPDATE orders
SET shipping_city = :new_city, version = version + 1
WHERE id = :order_id AND tenant_id = :tenant_id;

COMMIT;
```

Row locks serialize writes among transactions following the same locking protocol. Mind deadlocks, lock timeouts, isolation levels, unlocked queries, and commit error handling. Never keep a database transaction open while waiting for a user to decide how to merge; reconciliation spans separate HTTP round trips.

### 12.3. Versioning Across Multiple Tables and Data Sources

If the Order representation aggregates `orders`, `order_items`, and `shipping_address`, the ETag must cover every component affecting the representation. Incrementing `orders.version` when editing one row while not incrementing it when `order_items` changes can make a client send an ETag that "still matches" even though content changed.

You can maintain a composite aggregate version updated within the same transaction, or compute a validator from the actual representation if properly designed. If a resource aggregates data across multiple services, no automatic shared atomic transaction exists: define clear consistency boundaries instead of promising `If-Match` protects every remote piece.

## 13. Java/Spring Practice: Conditional PATCH with Transactions

Examples use Java 17+, Spring MVC/Spring Boot 3, and JPA. These are **selective architectural sketches**, not standalone compilable code: helpers, imports, entity mappings, repositories, authorization, and message conversion must be implemented per project.

### 13.1. GET Issuing ETag

```java
record OrderView(
    UUID id,
    String status,
    String shippingCity,
    String note
) {}

record VersionedOrder(OrderView view, String strongEtag) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
        @PathVariable UUID id,
        Authentication principal
    ) {
        VersionedOrder current = orders.getAuthorized(id, principal);
        return ResponseEntity.ok()
            .eTag(current.strongEtag())
            .cacheControl(CacheControl.noCache().cachePrivate())
            .body(current.view());
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<OrderView> patch(
        @PathVariable UUID id,
        @RequestHeader(HttpHeaders.IF_MATCH) String ifMatch,
        @RequestBody JsonNode patch,
        Authentication principal
    ) {
        VersionedOrder updated =
            orders.patchAuthorized(id, principal, ifMatch, patch);
        return ResponseEntity.ok()
            .eTag(updated.strongEtag())
            .body(updated.view());
    }
}
```

`@RequestHeader` here marks `If-Match` required. **Spring may return 400 when a required header is missing**, whereas an API returning `428` needs custom advice/validation or `required = false`. `ResponseEntity.eTag(...)` formats entity-tag quotes; the service method must produce a valid validator without double-quoting.

### 13.2. Service Checking Preconditions Inside a Transaction

```java
@Service
class OrderService {
    private final OrderRepository repository;
    private final OrderPolicy policy;
    private final OrderMapper mapper;
    private final EtagPolicy etags;
    private final MergePatchEngine mergePatches;

    // Constructor injection omitted.

    @Transactional
    public VersionedOrder patchAuthorized(
        UUID id,
        Authentication principal,
        String ifMatch,
        JsonNode patch
    ) {
        // Parse and validate JSON Merge Patch; allowlist writable fields.
        mergePatches.validateWritableFields(
            patch, Set.of("shippingCity", "note")
        );

        OrderEntity entity = repository.findAuthorizedForUpdate(
                id, principal)
            .orElseThrow(OrderNotFoundException::new);

        OrderView oldView = mapper.toView(entity);
        String currentStrongEtag = etags.forRepresentation(oldView);

        // Parse If-Match with proper strong-match semantics, supporting
        // entity-tag lists and policy for "*" if permitted.
        if (!etags.ifMatchSatisfied(ifMatch, currentStrongEtag)) {
            throw new PreconditionFailedException();
        }

        if (!policy.canEdit(principal, entity)) {
            throw new OrderPermissionException();
        }
        if (!"DRAFT".equals(entity.getStatus())) {
            throw new OrderStateConflictException();
        }

        JsonNode candidate = mergePatches.applyToCopy(
            mapper.toWritableJson(entity), patch
        );
        OrderChanges changes = mapper.validateAndConvert(candidate);
        policy.validateFinalState(entity, changes);

        entity.applyAllowedChanges(changes);
        repository.flush(); // ensure DB errors surface before response
        OrderView updated = mapper.toView(entity);

        // For version-based ETags, flush must update version properly.
        // For representation-byte ETags, compute consistently over the final
        // selected/serialized representation.
        return new VersionedOrder(
            updated,
            etags.forRepresentation(updated)
        );
    }
}
```

`findAuthorizedForUpdate` assumes retrieving the entity with a lock or equivalent concurrency guard inside the same transaction. When using JPA `@Version` and optimistic locking, `flush()` ensures version updates are visible, and version exceptions must be mapped to HTTP results per policy. **Never blindly map every `OptimisticLockException` to 412** if the request carried no HTTP precondition; when `If-Match` is present, the service must treat invalidated preconditions or map errors accurately.

`MergePatchEngine` must follow `application/merge-patch+json`: a JSON member with value `null` typically removes the member rather than setting "property to null"; validate allowed fields, types, and invariants. Working on a copy avoids partially mutating an entity when a patch fails; the transaction protects persisted state.

### 13.3. Building 412 Responses per RFC 9457

```java
@RestControllerAdvice
class OrderProblemAdvice {
    @ExceptionHandler(PreconditionFailedException.class)
    ResponseEntity<ProblemDetail> stale() {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_FAILED,
            "The resource has changed. Please reload and reconcile your update."
        );
        body.setType(URI.create(
            "https://api.example.test/problems/resource/version-mismatch"
        ));
        body.setTitle("Version is no longer current");
        body.setProperty("code", "resource.version_mismatch");

        return ResponseEntity
            .status(HttpStatus.PRECONDITION_FAILED)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

Real implementations need handlers for `428`, `409`, `400`, `415`, `422`, and 5xx errors; enforce security before reading resources and avoid leaking version details of unauthorized resources. `code` is an API-specific extension, whereas `type`, `title`, `status`, and `detail` belong to RFC 9457 Problem Details.

### 13.4. Points to Verify When Using Spring

| Point | Risk If Overlooked | How to Verify |
| --- | --- | --- |
| `If-Match` with multiple ETags or `*` | Naive string comparison breaks HTTP semantics | Use parser/tests for standard strong matching |
| ETag returned by GET | Version misses representation changes | Test every operation altering resource/variant |
| Transaction rollback | Catching checked exceptions leads to partial commits | Test mid-patch failures, configure rollback properly |
| Race between check and update | Two requests pass stale precondition together | Pessimistic lock or optimistic compare-and-swap |
| `@Version` and flush | Post-response ETag reflects stale version | Re-read entity inside transaction or compute validator accurately |
| Authorization | Probing versions of others' resources | Verify permissions before disclosing data |
| Merge patch body | `null` deletes fields rather than ordinary null assignment | Contract tests for nulls, nested objects, arrays |
| Caching | Client re-GETs after 412 and gets stale copy from misconfigured cache | Test conditional GET, Cache-Control, ETag, Vary |

## 14. Client Pseudocode Implementing Read–Reconcile–Retry

Clients should never just write `while (response.status === 412) retry()`. A clear workflow retains the base state, intended patch, and merge policy.

```typescript
type Order = {
  id: string;
  status: string;
  shippingCity: string;
  note: string;
};

type Versioned<T> = {body: T; etag: string};
type LocalIntent = Partial<Pick<Order, "shippingCity" | "note">>;

async function fetchCurrentOrder(id: string): Promise<Versioned<Order>> {
  const response = await fetch("/orders/" + encodeURIComponent(id), {
    headers: {"Cache-Control": "no-cache"},
    cache: "no-cache"
  });
  if (!response.ok) throw new Error("Failed to read resource");
  const etag = response.headers.get("ETag");
  if (!etag) throw new Error("API omitted contract-required ETag");
  return {body: await response.json() as Order, etag};
}

async function conditionalPatch(
  id: string,
  etag: string,
  intent: LocalIntent
): Promise<Response> {
  return fetch("/orders/" + encodeURIComponent(id), {
    method: "PATCH",
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": etag
    },
    body: JSON.stringify(intent)
  });
}

function reconcile(
  base: Order,
  local: LocalIntent,
  remote: Order
): {merged?: LocalIntent; conflicts: string[]} {
  const merged: LocalIntent = {};
  const conflicts: string[] = [];
  const fields: Array<keyof LocalIntent> = [
    "shippingCity", "note"
  ];

  for (const field of fields) {
    if (!Object.prototype.hasOwnProperty.call(local, field)) continue;
    const wanted = local[field];
    const remoteChanged = remote[field] !== base[field];
    if (remoteChanged && remote[field] !== wanted) {
      conflicts.push(field);
    } else if (remote[field] !== wanted) {
      // Include only fields belonging to user intent in the new patch.
      // In this example fields are always strings; do not use this
      // algorithm for monetary amounts, statuses, arrays, or nested objects.
      merged[field] = wanted;
    }
  }
  return {merged, conflicts};
}

async function saveWithReconciliation(
  original: Versioned<Order>,
  intent: LocalIntent
): Promise<void> {
  const first = await conditionalPatch(original.body.id,
                                       original.etag, intent);
  if (first.ok) return;
  if (first.status !== 412) throw new Error("Handle other error by status");

  const remote = await fetchCurrentOrder(original.body.id);
  const result = reconcile(original.body, intent, remote.body);
  if (result.conflicts.length) {
    showConflictUi(original.body, intent, remote.body, result.conflicts);
    return;
  }

  if (!result.merged || Object.keys(result.merged).length === 0) {
    // Intent is already satisfied in remote; no redundant PATCH needed.
    return;
  }
  const second = await conditionalPatch(original.body.id,
                                        remote.etag, result.merged);
  if (second.status === 412) {
    showRetryConflictUi(); // Never loop infinitely.
  } else if (!second.ok) {
    throw new Error("Handle other error by status");
  }
}
```

This is **illustrative TypeScript code**; `showConflictUi` and `showRetryConflictUi` are supplied by the application. Do not apply this algorithm to fields requiring complex business merges or removable via `null`: `undefined` in JSON serialization, the difference between "absent" and "deleted," arrays, and nested objects need dedicated rules. With JSON Merge Patch, send only fields genuinely modified to minimize overwrite risk.

**Important limitation:** if remote changes **after the client re-GETs and before the second `conditionalPatch`**, the server returns 412 again. That is proper protective behavior. The client must re-evaluate or prompt the user instead of dropping `If-Match` to "force success."

## 15. Offline Data and Uncertain Retries

Mobile apps may save an order offline for editing without connectivity. When reconnecting:

- The base copy and ETag may be hours or days old.
- Other users may have modified multiple fields or transitioned status.
- Access permissions, policies, and schemas may have changed.
- An earlier PATCH may have committed on the server while the client timed out before receiving the response.

Synchronization must therefore **store base + local intent + ETag**, re-read remote state, and resolve conflicts per domain rules. Never assume a version number alone can reconstruct user intent.

### A Post-Send Timeout Differs from Receiving 412

When a client receives **412**, it knows the precondition failed per that response and the request as sent was not applied. When a client hits a **timeout**, there is no reliable signal confirming whether the server committed.

For requests with side effects:

1. Re-GET the resource or query operation status to determine the outcome.
2. Use an idempotency key if the contract requires one for unsafe operations or secondary resource creation.
3. Never blindly resend payment or order-creation POSTs merely because no 2xx arrived.
4. Distinguish network retries, 412s, 429/503s, and validation errors.

A retry after 412 using a new ETag **is not itself idempotency**. It is a fresh update attempt against a different version; the system must still manage side effects and prevent duplicates when needed.

## 16. Structured Error Flows and UX

A well-designed API returns HTTP status codes for protocol handling and Problem Details to identify error types:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource/version-mismatch",
  "title": "Resource was updated",
  "status": 412,
  "detail": "Data on the server is newer than the copy you opened.",
  "instance": "/orders/ord-42",
  "code": "resource.version_mismatch",
  "traceId": "req-47ac"
}
```

`code` and `traceId` are custom extensions, **not mandatory RFC 9457 fields**. Clients should branch on status and `type`/stable codes, **never comparing `title` or `detail`** because text can be localized. Never embed the full new representation inside a 412 error for an unauthorized caller; forcing a re-GET cleanly enforces authentication/authorization and content negotiation at one endpoint.

### Recommended Conflict UI Behaviors

| Reconciliation Outcome | Appropriate UX Behavior |
| --- | --- |
| Remote changed only unrelated fields and domain permits merge | Notify user of fresh data; can submit new patch with new ETag |
| Remote edited same field to different value | Show local and server values side by side; ask user to choose or edit |
| Remote moved to non-editable status | Explain saving is forbidden because action is no longer valid; retain draft if useful |
| Resource deleted | Notify user and return to list; never auto-recreate resource |
| User lost permissions | Halt action; hide data user is no longer authorized to see |
| Repeated consecutive 412 rounds | Stop auto-retrying; guide user to refresh and resolve manually |

Never add an "Overwrite All" button for critical data without explicit authorization policies and auditing; an "overwrite remote" action may require explicit user confirmation against the new state or a dedicated command endpoint.

## 17. OpenAPI: Explicitly Publishing Preconditions and 412

OpenAPI 3.0.3 example for GET and PATCH:

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      summary: Fetch current version of an order
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order and strong ETag
          headers:
            ETag:
              schema: { type: string }
              description: Entity tag to preserve verbatim for If-Match
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '304':
          description: Unchanged per conditional GET
        '404':
          description: Resource does not exist or is not disclosed
    patch:
      summary: Conditionally partially update order by version
      description: >
        Client sends strong ETag from GET in If-Match.
        If version has changed, server does not write and returns 412.
        Client must re-GET, reconcile changes, then send a new request.
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
          description: Strong entity tag of the representation client read
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                shippingCity: { type: string, minLength: 1 }
                note: { type: string, maxLength: 400 }
      responses:
        '200':
          description: Updated, returns new representation
          headers:
            ETag:
              schema: { type: string }
              description: New strong ETag
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400': { description: Malformed request body }
        '401': { description: Missing valid authentication }
        '403': { description: Insufficient permission to update }
        '404': { description: Resource does not exist }
        '409': { description: Business state conflict }
        '412':
          description: If-Match mismatched; must re-read and reconcile
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415': { description: Unsupported Content-Type }
        '422': { description: Content failed validation }
        '428':
          description: Server requires precondition but client omitted it
components:
  schemas:
    Order:
      type: object
      required: [id, status, shippingCity]
      properties:
        id: { type: string }
        status: { type: string }
        shippingCity: { type: string }
        note: { type: string }
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string, format: uri-reference }
        code: { type: string }
        traceId: { type: string }
```

This is an **illustrative OpenAPI spec**. With JSON Merge Patch, `null` removes an object member per RFC 7396; if the API disallows deleting `shippingCity` or `note`, reject it per validation rules. The schema above illustrates common shape only, omitting null semantics, conditional request precedence, security schemes, and full responses. Documentation should clarify `If-Match: *` behavior, weak ETag limits, error codes, and retry bounds.

## 18. Essential Test Suite for Optimistic Concurrency

Testing only "GET returns ETag" and "PATCH returns 204" does not prove lost updates are prevented. Tests must span **multiple requests/transactions** and verify resulting data.

| Case | Steps | Expected Status | Evidence |
| --- | --- | --- | --- |
| Update matching version | GET v7; PATCH If-Match v7 | 200/204 | Data changed, ETag becomes v8 |
| Stale ETag | GET v7; other client updates v8; PATCH v7 | **412** | Stale payload not committed |
| Two clients competing on same ETag | Two concurrent PATCHes on v7 | One succeeds, other typically **412** per contract | No lost update; version increments appropriately |
| Missing required If-Match | PATCH without header | 428 if policy requires | Not committed |
| Weak ETag | PATCH `If-Match: W/"v7"` | 412 or valid header error per contract when strong match fails | Never accepted as strong match |
| Concurrent edits on two independent fields | A edits city, B edits note | Second gets 412 then can merge | Both intents preserved after safe retry |
| Concurrent edits on same field | A and B supply different values | One receives 412 | UI resolves conflict, no auto-overwrite |
| Status change forbids operation | A reads DRAFT; B submits; A edits | 412 with old ETag; after refresh may see 409 | Business rule not bypassed |
| Malformed JSON body | Syntactically invalid PATCH | 400 | Not committed |
| Valid JSON failing validation | PATCH with current ETag, invalid field | 422 per contract | Not committed |
| Domain conflict with current ETag | Order SHIPPED and client uses fresh ETag | 409 | Not committed |
| Absent/cross-tenant resource | GET/PATCH with unauthorized ID | 403/404 per policy | Never leaks ETag or data |
| Timeout after commit | Client receives no response | Never infer status from timeout | Re-GET to verify before retry |
| Update outside main table | Item edit alters representation | ETag must change | Validator genuinely protects resource |
| GET with If-None-Match | Request matches selected representation | 304 | No body, accurate metadata |

### 18.1. Integration Test for Two Competing Requests

```java
@Test
void twoConcurrentPatchesWithSameEtagCannotBothCommit() {
    UUID id = seedDraftOrder("Hà Nội", "Giao buổi sáng");
    String oldEtag = getOrder(id).etag();

    // startGate ensures both requests begin nearly simultaneously.
    // runParallel uses two independent transactions/HTTP requests.
    List<HttpResult> results = runParallel(
        () -> patch(id, oldEtag, "{\"shippingCity\":\"Đà Nẵng\"}"),
        () -> patch(id, oldEtag, "{\"note\":\"Giao sau 17 giờ\"}")
    );

    assertEquals(1, countStatus(results, 200));
    assertEquals(1, countStatus(results, 412));

    OrderSnapshot current = getOrder(id);
    assertEquals(8, current.version()); // v7 -> single commit
    assertExactlyOneChangeFromBase(current);
}
```

This is **JUnit pseudocode**, since `seedDraftOrder`, `runParallel`, `countStatus`, and helpers are project-specific utilities. The example assumes successful PATCH returns `200` and increments version exactly once. Under lock timeouts, a request might receive an infrastructure error instead of 412; distinguish DB concurrency errors from committed HTTP behavior. Tests should use barriers/latches, never `Thread.sleep` or network ordering assumptions.

### 18.2. Realistic Reconciliation Test

```text
1. Seed v7: city=Hà Nội, note=Giao buổi sáng.
2. Client A GETs v7; keeps base.
3. Client B PATCHes note=Giao sau 17 giờ with v7 -> 2xx, v8.
4. Client A PATCHes city=Đà Nẵng with v7 -> 412.
5. Client A GETs -> city=Hà Nội, note=Giao sau 17 giờ, ETag v8.
6. Client A reconciles: only city modified by A, note kept from remote.
7. Client A PATCHes city with v8 -> 2xx, v9.
8. Final GET -> city=Đà Nẵng, note=Giao sau 17 giờ.
9. Verify audit log/outbox reflect only real commits.
```

Also test **both editing city** so the UI does not auto-apply, and remote switching `status` to SHIPPED so the client does not bypass rules. When integrating events/outbox, emit events only inside committed transactions. A 412 response must never emit an order-updated event.

### 18.3. Testing at Cache and Proxy Layers

- GET through cache returns the accurate ETag for the current representation and permissions.
- Use `If-None-Match` to verify 304 on GET, distinct from 412 on PATCH.
- When a resource changes, re-GETting after 412 must not serve a stale cached copy against policy.
- Clients send `If-Match` with exact quotes, possibly listing multiple entity tags per RFC; never depend on internal numeric version formats.
- Reverse proxies and gateways must not strip `If-Match` or corrupt validators.

## 19. Security, Access Control, and Observability

**Preconditions prevent overwrites; they do not grant permissions.** Knowing a resource's ETag never entitles a caller to modify it.

### Security

1. Authenticate callers and enforce permissions by **resource, tenant, and action** before disclosing content/ETag.
2. Do not allow 412/404/403 responses to leak existence or version of sensitive resources.
3. Enforce field allowlists against mass assignment; only editable attributes may enter patches.
4. If the client stores base/local/remote in browser or offline storage, safeguard personal data and draft lifecycles.
5. Never put payloads, tokens, SQL, stack traces, or other resources' ETags in Problem Details/public logs.
6. For "force overwrite" workflows, enforce permissions, explicit confirmation, auditing, and impact checks on approved data.

### Observability

| Metric/Log | Purpose |
| --- | --- |
| `http_requests_total{method="PATCH",status="412"}` | Track precondition conflict frequency |
| `precondition_failed_reason` | Classify mismatch/missing validator/invalid header when safe |
| `resource_update_conflict_rate` | Detect resources edited concurrently too often |
| `db_optimistic_lock_failures` | Spot contention at storage layer |
| `merge_confirmation_rate` | Assess UX needing manual reconciliation |
| `merge_retry_attempts` | Detect costly retry loops |
| `traceId / requestId` in logs | Correlate API request, DB, and outbox for investigation |

Never use order IDs, user IDs, per-resource ETags, or free-form `detail` strings as metric labels: cardinality explodes and sensitive data may leak. Detailed diagnostics belong in access-controlled logs redacted per policy. Never treat every 412 as a server error: many 412s show concurrency protection **working as designed**; unusually high rates signal UX or edit-session-length issues to investigate.

## 20. Capstone Exercise: Reconciling Two Staff Members Editing the Same Profile

A customer management application exposes:

- `GET /customers/{id}` returns JSON and strong ETag.
- `PATCH /customers/{id}` accepts only `application/merge-patch+json`, **requiring `If-Match`**.
- Clients may edit `displayName`, `shippingCity`, and `contactNote`; they may not edit `id`, `creditLimit`, or `verified`.
- Every commit changes the returned validator.
- The server rejects final states violating business rules.

Initial state:

```http
HTTP/1.1 200 OK
ETag: "customer-17-v12"
Content-Type: application/json

{
  "id": "cus-17",
  "displayName": "An",
  "shippingCity": "Hà Nội",
  "contactNote": "Gọi buổi sáng",
  "verified": true
}
```

Staff A changes `shippingCity` to "Đà Nẵng". Staff B changes `contactNote` to "Gọi sau 16 giờ" and commits first with ETag v12, producing v13. A sends PATCH with v12 and gets 412.

### Task A — Predict the HTTP Traffic

1. Write B's PATCH with `If-Match: "customer-17-v12"` and the 204 + ETag v13 response.
2. Write A's PATCH with ETag v12 and the 412 Problem Details response.
3. Write A's re-GET and the v13 representation.
4. Write A's new PATCH with ETag v13; ensure B's note is not overwritten.
5. Contrast with the case where A and B both edit `shippingCity` differently: when must the user be prompted?

### Task B — Three-Way Merge

Create the table:

| Field | Base | A's Local | B's Remote | Decision |
| --- | --- | --- | --- | --- |
| `displayName` | An | An | An | Unchanged |
| `shippingCity` | Hà Nội | Đà Nẵng | Hà Nội | Apply Local onto v13 |
| `contactNote` | Gọi buổi sáng | Gọi buổi sáng | Gọi sau 16 giờ | Keep Remote |

Explain why PUTting A's entire local v12 copy with ETag v13 without reconciliation would lose B's note.

### Task C — Server Design

Design Java/Spring or equivalent logic:

1. GET returns strong ETag for the current representation.
2. PATCH accepts and parses `If-Match`, enforcing strong comparison.
3. Checks condition and writes in **a single transaction/compare-and-swap**.
4. On mismatch, returns 412 and writes neither DB nor outbox.
5. On syntax/media type/validation error, returns appropriate 400/415/422.
6. On missing required precondition, returns 428 per contract.
7. Forbids modifying sensitive fields even when the client supplies a valid ETag.

### Task D — Client Workflow

Design a UI with states `CLEAN`, `DIRTY`, `SAVING`, `CONFLICT`, `SAVED`. On 412, keep the draft, re-GET, perform three-way comparison, auto-merge only permitted fields, and send **the remote ETag** on resubmission. When two users edit the same field differently, include a conflict-resolution workflow.

### Task E — Testing

Write at least eight tests: current ETag, stale ETag, missing `If-Match`, weak ETag, two concurrent PATCHes, two independent fields, same-field conflict, changed domain status, uneditable field, and post-commit timeout. Verify zero lost updates and that audit/outbox reflect only committed transactions.

### Grading Rubric (100 Points)

| Category | Points |
| --- | ---: |
| Accurate grasp of 412, If-Match, strong ETag, and related statuses | 20 |
| Presenting GET–edit–412–re-read–reconcile–retry flow | 20 |
| Three-way reconciliation and detecting business conflicts | 20 |
| Atomicity of version check and DB write | 20 |
| OpenAPI contract, Problem Details, and concurrency tests | 15 |
| Security, UX fallbacks, and observability | 5 |

## 21. Common Mistakes

1. **Overwriting via PUT/PATCH without sending preconditions:** invites lost updates on concurrently edited resources.
2. **Assuming an UPDATE transaction alone prevents lost updates:** each transaction may be atomic yet still operate on stale reads.
3. **Using weak ETag with If-Match:** strong comparison never treats a weak validator as matching.
4. **Incrementing ETags on the client:** ETags are server-issued opaque validators, not client-modifiable counters.
5. **Checking If-Match in controller then executing unconditional UPDATE:** creates a race between check and write.
6. **Returning 409 for every If-Match mismatch:** ignores 412's dedicated HTTP meaning.
7. **Returning 412 for every domain error:** shipped orders or out-of-stock states can be 409/422 even when the precondition holds.
8. **Receiving 412, swapping to the new ETag, and resending the entire old local copy:** loses remote changes; not reconciliation.
9. **Storing only local state without base:** cannot tell which fields the user actually edited.
10. **Auto-merging sensitive fields or complex arrays via naive comparison:** can violate invariants or permissions.
11. **Deleting the draft on 412:** discards the user's editing work.
12. **Retrying infinitely when multiple clients update concurrently:** spikes load without resolving conflicts.
13. **Accepting a stale cached GET after 412:** fails to fetch the fresh version needed for reconciliation.
14. **Thinking ETag grants access rights:** knowing a validator does not authorize writes.
15. **Skipping concurrent two-request HTTP tests:** races may surface only in production.
16. **Using coarse Last-Modified without checking granularity:** same-second edits may go undetected; prefer strong ETags where needed.

## 22. Self-Check Questions

1. What is a lost update? Are two individually atomic PATCHes enough to prevent lost updates?
2. What does `If-Match` instruct the server to check before PUT/PATCH?
3. Why does `If-Match: *` fail to protect stale versions?
4. How does a strong ETag differ from a weak ETag when used with `If-Match`?
5. When `If-None-Match` matches on GET, why is 304 returned instead of 412?
6. When should 428 be returned instead of 412?
7. An order is `SHIPPED` and the client holds the latest ETag yet asks to change the address: is 409 or 412 more appropriate?
8. After 412, why should you not resubmit a full local PUT with the latest ETag?
9. What are base, local, and remote in a three-way merge?
10. When A edits only city and B edits only note, how can they be reconciled?
11. If A and B edit city to different values, how should the client respond?
12. Is a record's status changing while a user edits another field a potential business conflict?
13. Why must the server check version at UPDATE time or use a locked transaction?
14. Can `If-Match` serve as proof the caller has permission to edit?
15. After a timeout on PATCH, can the client conclude the server did not commit?
16. What should the client do if it hits another 412 after re-GETting and auto-merging?
17. Can an ETag derived from one table's version protect a representation composed from multiple tables?
18. Which integration tests would you write to prove DB and outbox remained untouched when a precondition failed?

**Key takeaway:** **412 Precondition Failed** is the protocol mechanism telling a client that the version it read no longer meets the operation's condition. Use **strong ETag + If-Match** and ensure version checks and data writes are atomic. Upon receiving 412, clients must **keep local intent, re-GET current state, compare base/local/remote, and reconcile** rather than overwriting fresh data. A reliable REST contract unites accurate HTTP statuses, business rules, transactions, concurrency tests, and clear conflict UX.
