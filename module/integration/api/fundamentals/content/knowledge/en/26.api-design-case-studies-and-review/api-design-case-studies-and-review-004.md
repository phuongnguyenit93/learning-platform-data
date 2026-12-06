# Designing Conditional Updates When Multiple Parties Edit Data Simultaneously

In an integrated system, the same resource can be updated from multiple places: staff members change details in an admin portal, an ERP system syncs selling prices, a partner application edits descriptions, and a background process adjusts status. If two parties read stale data and then write back sequentially, the later update can **silently overwrite** the earlier party's work. This is a *lost update* bug — an API contract correctness issue, not merely a display glitch.

This lesson uses a cross-system scenario to design a *conditional update* API. The focus covers HTTP `ETag` and `If-Match`, status codes on conflict, database handling, choosing between `PUT`/`PATCH`, recovery after network errors, and contract testing across clients. The goal is a design where **every caller knows when the data it read has gone stale**, while the business service retains control over authorization and update rules.

## 1. Scenario: ERP and CMS Edit the Same Product

Suppose a Product service manages a product:

```json
{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": {
    "amount": 380000,
    "currency": "VND"
  },
  "status": "active"
}
```

At 09:00, both the **ERP** system and the content management interface (**CMS**) load version 17 of the resource. ERP plans to change the price to 365,000 VND; CMS plans to change the description to "Giữ nhiệt 8 giờ".

If the API accepts unconditional updates, a sequence of operations can unfold:

| Time | ERP | CMS | Possible server state |
| --- | --- | --- | --- |
| T0 | Reads price 380,000, description 6 hours | Reads the same data | Version 17 |
| T1 | Sends full resource with price 365,000 | Not saved yet | Price 365,000, description 6 hours |
| T2 | — | Sends old data copy with description changed to 8 hours | Price overwritten back to 380,000, description 8 hours |
| T3 | Assumes new price was saved | Assumes description was updated | ERP's price change is lost |

This risk is most obvious with `PUT` replacing the entire resource state, but `PATCH` can also cause errors when editing the same field, when a change depends on the old value, or when the server computes based on a snapshot that is no longer current.

**Business requirement:** No party may silently overwrite a version that changed after the point they read it. The client must be informed that its update was rejected because the data is stale, so it can read the new version and decide whether to resend the change.

## 2. Three Concurrency Strategies and the Choice for This Problem

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| *Last write wins* | Later request overwrites earlier result | Easy to implement, but can lose changes without warning |
| *Pessimistic locking* | Client or server holds a lock while editing | Reduces contention, but risks long-held locks, timeouts, and is hard to operate over a network |
| *Optimistic concurrency control* | Client sends the version it read; server updates only if the version still matches | Fits independent HTTP APIs, at the cost of requiring clients to handle conflicts |

For ERP, CMS, and partners calling APIs over a network, the usually sensible choice is **optimistic concurrency control**. Database locks are not held across the entire time a user has an edit screen open. Instead, each resource carries a version marker and every change request must carry a precondition.

A system can implement conditions via an application version number, but when designing a shared HTTP API, `ETag` combined with `If-Match` is a convenient standard mechanism to express this at the protocol level.

## 3. HTTP Contract: Fetching an ETag and Updating with If-Match

### Step 1 — Both clients read the resource

```http
GET /v1/products/p-42 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p42-v17"
Cache-Control: private, no-cache

{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": { "amount": 380000, "currency": "VND" },
  "status": "active"
}
```

`ETag` is the **validator** of the selected representation version. The value is enclosed in double quotes; here `"product-p42-v17"` is only an illustrative token, and clients must treat it as an **opaque** value and store the exact string. In a real system, the server might generate the token from the resource version combined with the representation format or from an appropriate hash; clients should not split the string to infer the version number themselves.

`Cache-Control: private, no-cache` in the example allows a private cache to store the response but requires revalidation before reuse; actual caching policy depends on the data and security requirements. If the representation contains sensitive data that must not be cached, `no-store` may be needed. Regardless of caching, the client must still obtain the validator corresponding to the data it is editing.

### Step 2 — ERP updates the price while the version still matches

ERP sends a **JSON Patch** with `If-Match` carrying the ETag it read:

```http
PATCH /v1/products/p-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "product-p42-v17"
Authorization: Bearer <access-token>

[
  { "op": "replace", "path": "/price/amount", "value": 365000 }
]
```

The Product service checks identity, permission to edit price, business validity, and the version precondition. Because the resource is still at version 17, the service saves the new price and issues version 18.

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p42-v18"

{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": { "amount": 365000, "currency": "VND" },
  "status": "active"
}
```

Another option is `204 No Content` with the new ETag when the client does not need the body. Whichever option is chosen, the contract must clearly state which responses carry the new representation, where the client gets the new validator, and what the body structure is.

### Step 3 — CMS sends an update from the stale version

CMS still holds `"product-p42-v17"`, even though it only wants to change the description:

```http
PATCH /v1/products/p-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "product-p42-v17"
Authorization: Bearer <access-token>

[
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

The server sees that the current version is already 18 and **makes no change**:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-representation",
  "title": "Resource has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "detail": "Reload the resource before sending an update.",
  "traceId": "req-84fb2"
}
```

CMS must reload the latest version, compare the part it intends to edit with the current data, and then build a request with `If-Match: "product-p42-v18"`. If the user confirms the description update, the new request can succeed and create version 19. Never silently swap the old ETag for the new ETag while keeping a stale `PUT` payload, because doing so defeats the purpose of lost-update detection.

### Overall flow

```mermaid
sequenceDiagram
    participant E as ERP
    participant C as CMS
    participant P as Product API
    E->>P: GET /products/p-42
    P-->>E: 200 + ETag "v17"
    C->>P: GET /products/p-42
    P-->>C: 200 + ETag "v17"
    E->>P: PATCH price + If-Match "v17"
    Note over P: Compare and write atomically
    P-->>E: 200 + ETag "v18"
    C->>P: PATCH description + If-Match "v17"
    P-->>C: 412 Precondition Failed
    C->>P: GET /products/p-42
    P-->>C: 200 + ETag "v18"
    Note over C: Compare and decide to reapply
    C->>P: PATCH description + If-Match "v18"
    P-->>C: 200 + ETag "v19"
```

## 4. Understanding HTTP Preconditions and Response Codes Correctly

| Scenario | Typical response | Reason |
| --- | --- | --- |
| `PATCH`/`PUT` has current ETag and valid data | `200 OK` or `204 No Content` | Update succeeded; returns new version if appropriate |
| Request is missing `If-Match` when required by API policy | `428 Precondition Required` | Forces client to state a precondition before modifying |
| `If-Match` sends a stale ETag that no longer matches | `412 Precondition Failed` | HTTP precondition failed; no data written |
| ETag is valid, but a business rule conflicts (e.g., order is locked) | `409 Conflict` or another contract code | This is a business state conflict, not necessarily a stale validator |
| Body has an invalid schema | `400 Bad Request` or `422 Unprocessable Content` depending on error type | Distinguishes syntax from semantics |
| Client lacks permission to edit the resource or field | `403 Forbidden`, sometimes `404 Not Found` under a non-disclosure policy | Authorization checked independently of version preconditions |
| Resource does not exist | `404 Not Found` if consistent with access policy | Do not automatically conflate with a stale ETag |
| Request lacks valid authentication credentials | `401 Unauthorized` | Returns authentication error per contract without leaking data |

A policy requiring "all updates must be conditional" can return:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Update precondition is missing",
  "status": 428,
  "code": "IF_MATCH_REQUIRED"
}
```

**Key distinctions to remember:**

- `412 Precondition Failed` means **the precondition attached to the HTTP request no longer holds**. It differs from `409 Conflict` caused by a business constraint, even though both situations may require user intervention.
- `If-Match` uses **strong comparison**. A weak ETag such as `W/"product-p42-v17"` cannot be used for strong matching in `If-Match`; the server must not treat it as equivalent to a strong ETag with the same content.
- `If-Match: *` only checks whether a current representation of the resource exists; it **does not bind to a specific version**. It does not prevent lost updates in the way this lesson requires; if the API requires a specific version token, the contract must specify how wildcards are rejected.
- `If-None-Match` is typically used for cache validation or conditional resource creation; it does not replace `If-Match` for preventing overwrites of a previously read version. A `GET` with `If-None-Match` can receive `304 Not Modified` when the data has not changed.
- `If-Unmodified-Since` can be used when no suitable ETag exists, but HTTP timestamps typically have low precision and struggle with rapid consecutive updates; strong ETags are preferred when strict contention detection is needed.

Do not include the ETag or contents of a resource the caller is not authorized to read in error messages. The API should authenticate and authorize consistently before disclosing information about the current version.

## 5. Designing PUT or PATCH to Reduce Overwrite Risk

`PUT` expresses replacing the state of the target resource with the submitted representation (within contract boundaries); `PATCH` sends a document describing a set of changes. Both require a stale-version detection mechanism when multiple actors edit the same data.

| Aspect | `PUT` | `PATCH` |
| --- | --- | --- |
| Meaning | Updates/replaces the target representation per contract | Applies a set of changes to the resource |
| Body | Usually the writable resource representation | JSON Patch, JSON Merge Patch, or an API-defined patch format |
| Risk of accidentally overwriting unedited fields | High if resending a stale full copy | Lower with field-level patches, though contention and business preconditions still apply |
| Idempotency by method semantics | `PUT` is an idempotent method | `PATCH` is not guaranteed idempotent for all transformation types |
| Concurrency control | Paired with `If-Match` | Paired with `If-Match`, optionally combined with in-patch conditions where appropriate |

In the example, using `application/json-patch+json` expresses the field-replacement operation precisely:

```json
[
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

JSON Patch also provides the `test` operation to check a path's value before applying changes:

```json
[
  { "op": "test", "path": "/status", "value": "active" },
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

`test` checks a specific value at patch application time and must execute atomically with the patch; it is **not** a general replacement for `If-Match` in a full-resource versioned update policy. If `test` fails, the mapping to an HTTP error must be defined by the API. With JSON Merge Patch (`application/merge-patch+json`), a field with value `null` means removing that member, and arrays are generally replaced as a whole; this is an important detail when doing partial updates.

If ERP and CMS frequently update two completely independent parts, checking an ETag over the **entire product** can cause conflicts even when their edits do not overlap. Consider splitting resources along business boundaries, such as `/products/p-42/pricing` and `/products/p-42/content`, with separate validators and clear ownership. Ensure any composite view has a consistent contract; do not split resources merely to avoid resolving real business conflicts.

## 6. HTTP Preconditions Only Help If Check-and-Write Is Atomic

A common implementation bug:

```text
1. SELECT version FROM products WHERE id = 'p-42'  -> 17
2. Compare with If-Match -> match
3. Another request also reads version 17 and compares -> match
4. Both execute UPDATE without a version condition
5. One change is overwritten
```

The server "checked the ETag" yet still has a *race condition*. The check and the write must be linked by an **atomic compare-and-set** mechanism, such as locking the row within a transaction or executing `UPDATE ... WHERE version = :expected_version`.

Illustrative SQL example:

```sql
-- Run only after authentication, checking price-edit permissions,
-- parsing If-Match, and validating input data.
UPDATE products
SET price_amount = :new_amount,
    version = version + 1
WHERE product_id = :product_id
  AND version = :expected_version;
```

If the number of affected rows is **1**, the version matched at write time. If it is **0**, contention occurred or the resource no longer exists; the server must inspect the actual state and access policy to return the appropriate error. Never treat 0 affected rows as success.

An implementation flow inside the Product service:

1. **Authenticate and authorize the request:** verify credentials, resource access permission, and **field-level** edit permission. ERP may edit prices; CMS may only edit content.
2. **Validate the contract:** verify method, media type, `If-Match` syntax, patch schema, and allowed paths. Return `428` if the precondition is missing.
3. **Fetch the authoritative snapshot:** determine the current representation and map the validator to the authoritative storage version. Do not use a stale cache copy to make update decisions.
4. **Evaluate the precondition before side effects:** if mismatched, return `412`. The condition check and write must be safe against concurrent modifications.
5. **Validate business invariants:** price validity, product status, tenant scope, field-change rules; perform checks against transactionally consistent state.
6. **Write atomically:** apply the change and increment version in the same transaction/CAS mechanism. If CAS fails because another request won, return `412` per contract.
7. **Issue the new representation and ETag:** return `200` + body or `204`; emit logs/traces and publish events using a consistent mechanism such as transactional outbox if needed.

```mermaid
flowchart TD
    A["Receive PUT/PATCH"] --> B{"Specific version precondition present?"}
    B -- "No" --> R428["428 Precondition Required / appropriate contract error"]
    B -- "Yes" --> C["Authenticate, authorize, validate schema"]
    C --> D{"Current version matches?"}
    D -- "No" --> R412["412 Precondition Failed"]
    D -- "Yes" --> E["Validate business rules"]
    E --> F{"Valid?"}
    F -- "No" --> R409["Appropriate business error"]
    F -- "Yes" --> G["Write atomically with version = expected"]
    G --> H{"Write succeeded?"}
    H -- "No, lost race" --> R412
    H -- "Yes" --> OK["200/204 + new ETag"]
```

The diagram simplifies the order to emphasize the update precondition. A real implementation must handle authentication/authorization before disclosing existence or version status, and validate data within the appropriate transaction boundary.

**Warning about ETag and representations:** An HTTP ETag validates **the selected representation**, not by default a single database version column shared across every response. If the API supports multiple representations, formats/`Content-Encoding`, or field sets, byte-different variants must not arbitrarily share the same strong ETag just because they come from the same row. Token generation must align with representation serialization, `Vary` behavior under content negotiation, and strong comparison for `If-Match`. The DB version number is an internal CAS tool; the HTTP validator must obey external representation semantics.

## 7. How Should Clients Handle 412 Without Losing Changes?

Not every conflict needs a dialog box. However, clients must distinguish **safely auto-resolvable changes** from **changes requiring user decision**.

Recommended flow for CMS:

1. Store the **original snapshot**, ETag, and the user's **edit intent**, e.g., "change description from 6 hours to 8 hours".
2. Send `PATCH` or `PUT` with the corresponding `If-Match`.
3. On `2xx`: adopt the returned new body/ETag or re-read the resource per contract.
4. On `412`: `GET` the new version and compare **original snapshot – current version – user's changes**.
5. If the current version only changed independent fields, offer to reapply the patch onto the new version; automate this only when merge rules have been verified safe.
6. If the same field changed — for example CMS A edited description to "8 hours" while CMS B edited it to "10 hours" — choose to keep the new version, edit further, or prompt the user to decide.
7. Send the next request with the **new ETag**, which may still encounter another conflict if a third party edits in the meantime.

```text
Original snapshot (v17) Current (v18)          CMS intent
price = 380000          price = 365000         price unchanged
description = 6 hours   description = 6 hours  description = 8 hours

=> Can offer to keep price=365000 and apply description=8 hours.

Original snapshot (v17) Current (v18)          CMS intent
description = 6 hours   description = 10 hours description = 8 hours

=> Conflicting field edit: requires resolution rule or user decision.
```

For automated sync systems, do not infinitely retry `412` by fetching the new ETag and resending the entire old payload. Define a deterministic conflict policy: source-of-truth priority, field-level merge, approval queue, or transition to a "needs reconciliation" state. Every retry loop must have time and attempt limits; persistent conflicts should raise an operational alert.

## 8. Distinguishing Three Problems: Stale Version, Duplicate Request, and Business Change

Over a network integration, callers can encounter three independent issues:

| Issue | Symptom | Primary tool |
| --- | --- | --- |
| **Stale version** | Client edits based on an outdated version | `If-Match`, ETag, CAS, `412` |
| **Duplicate request** | Client never receives response and resends the request | Semantic idempotency and/or an idempotency key with result storage |
| **Business rule conflict** | New state violates a rule even with the current ETag | Business validation, consistent error code, possibly `409` |

For example, ERP updates the price successfully, but the response is lost in transit. ERP must not conclude that the server failed to write; resending `PATCH` with the old ETag may return `412` because **the previous request itself incremented the version**. The client must query the current state, verify whether the price is already 365,000, and then decide the next step.

If an API supports `Idempotency-Key`, the server must document the key scope, retention window, how matching payloads are identified, and how stored results are replayed on retry. Simply adding the header without storing and checking keys server-side does not provide idempotency. `If-Match` and idempotency can complement each other, but they serve two distinct goals.

Another scenario: CMS holds the latest ETag, but the product is locked due to a promotional campaign. The request cannot modify the price even though the version matches. That is a business-policy decision by the Product service and cannot be bypassed by a valid ETag.

## 9. Tricky Boundaries: Gateway, BFF, Cache, and Multiple Services

### Gateway and BFF must preserve precondition semantics

An API gateway may authenticate, rate-limit, route, and trace, but must not silently strip `If-Match`. If a BFF transforms responses for a mobile app, define which ETag belongs to the **BFF representation** and which belongs to the **Product service representation**. Never blindly copy a strong ETag from an internal JSON payload onto a transformed JSON payload and treat them as equivalent.

A valid design has the BFF issue version tokens belonging to its own contract, map them accurately to the authoritative revision when submitting changes, and resolve races via atomic preconditions at the Product service. If the BFF forwards representations and ETags verbatim, it must ensure HTTP validator conditions remain intact. Never let the BFF automatically `GET` the latest ETag and attach it to a stale request just to bypass `412`.

### Caches and read replicas can expose stale versions to clients

A client may receive a valid cached response while another party subsequently updates the resource. `If-Match` still protects updates as long as the server compares against the authoritative copy at write time. Conversely, if the server evaluates the precondition against a lagging read replica and then writes to the primary without CAS, the condition can be evaluated incorrectly.

To guarantee correctness, the write path needs an atomic version check against the primary source of truth; do not rely on cached data or asynchronous replicas for the final decision. You may require sufficiently fresh `GET` reads for the supported workflow, but even with fresh reads, updates still require concurrency checks.

### One ETag does not solve cross-service transactions

Suppose an "order confirmation" operation updates the Order service, asks Inventory to reserve stock, and calls Payment to capture funds. The Order resource's ETag protects only the **Order** version condition; it does not make all three systems commit atomically.

Define the business workflow explicitly: which service owns which state, which steps are synchronous, intermediate states such as `PENDING`/`CONFIRMED`/`FAILED`, idempotency across steps, event publication via outbox, and compensation/reconciliation when a dependency fails. In particular, a Payment timeout does not prove the transaction failed; check status using a correlation ID rather than blindly issuing a new charge.

## 10. Contract Test Suite for Conditional Updates

Testing only successful requests is not enough. Intentionally provoke conflicts to prove the API does not lose data:

| Test scenario | Expected result | What to verify |
| --- | --- | --- |
| `GET` returns current resource | `200` with strong `ETag` matching representation | Body and validator are in sync |
| Update with matching `If-Match` | `200`/`204`, new version | Stored value is correct, new ETag issued, version incremented |
| Missing `If-Match` when policy requires it | `428`, no write | No side effects or business events emitted |
| Update with stale ETag | `412`, no write | Winning party's data remains intact |
| Two clients `PATCH` concurrently with the same ETag | At most one update succeeds on that version | Atomic CAS, no lost update |
| Weak ETag in `If-Match` | Must not match as a strong validator | Consistent error-reporting policy |
| `If-Match: *` | Must not count as specific-version protection | Contract rejects or handles per explicit policy |
| Client lacks permission to edit price | `403`/`404` per policy | No data leaked and price unchanged |
| Valid ETag but negative price or locked state | Appropriate validation/business error | Business invariants preserved |
| Response lost after update | Client re-reads and safely resolves ambiguous request | No duplicate update with unintended side effects |
| BFF forwards request | Precondition is preserved, `412` reaches client | Per-hop contract is consistent |
| Client sends multi-op `PATCH`, one op fails | Patch fails per format semantics, no partial save | Atomicity of patch application |
| Multiple response variants exist | Strong ETag does not violate representation semantics | Appropriate `Vary`/serialization/format handling |

A valuable concurrency test has two requests read the same version, then uses a barrier or concurrency harness so both begin writing nearly simultaneously. After completion, inspect the persisted state and affected row count rather than checking HTTP status codes alone. If one request returns `200` and the other returns `412`, while the final state is right and no extra side effects occurred, the behavior matches the "one winning update per version" policy.

## 11. Design Review Exercise

Examine the following proposal from a development team:

> "Let CMS send `PUT /products/p-42` with the full JSON. If it gets `409`, the BFF will automatically call GET for the latest ETag and resend the exact same old JSON. The gateway will attach `If-Match` for requests missing it so mobile does not have to manage versions."

The proposal has three flaws:

1. **Gateway auto-attaching the latest version:** the client no longer proves which version it edited against. The precondition becomes ceremonial and fails to prevent lost updates.
2. **BFF auto-retrying the full old JSON:** unrelated fields just updated by ERP will still be overwritten once the BFF swaps in the new ETag. The client must decide how to merge or resolve the conflict.
3. **Conflating errors:** `409` may represent a business conflict; a stale ETag should be handled as `412`. Collapsing all errors causes clients to take the wrong recovery path.

The fix is to keep ETags bound to the representation the client actually read, require `If-Match` on updates, enforce authorization/precondition/atomic writes in the Product service, and design an explicit `412` handling path in CMS. For data with distinct domain owners, consider splitting update APIs and write permissions along those boundaries.

## 12. Checklist for the Final Design

Before approving an update contract for a shared resource, the team should answer:

- **Source of truth:** which service owns the resource and edit rights for each field? Is another system syncing values in the reverse direction and causing constant version churn?
- **Validator:** does `GET` return a strong ETag matching the representation? Do all update paths enforce a specific version precondition? Are ETags handled properly when formats or API versions change?
- **Method and body:** is `PUT` or `PATCH` chosen for clear semantic reasons? Which patch paths are allowed? How are arrays, `null`, and missing fields interpreted?
- **Atomicity:** does the server use CAS/transactions so there is no gap between compare and write? If CAS fails, are all side effects avoided?
- **Error codes:** are missing precondition (`428`), precondition mismatch (`412`), business conflict (`409`), and authn/authz errors clearly separated?
- **Client post-conflict:** does the client retain the original snapshot, edit intent, and current state for controlled merging? Are there retry limits and alerts for persistent sync failures?
- **Reliability:** are lost responses after commit, retries, and idempotency handled? Is data protected when BFFs, gateways, caches, or read replicas are involved?
- **Testing:** have two concurrent requests with the same ETag been executed and verified against final state, side effects, events, and responses?

**Key takeaway:** When multiple systems edit the same resource, a "valid request" is not enough to allow a write. The client must present **the version it read**, the server must **compare and update atomically**, and the API contract must help callers **detect and resolve conflicts**. `ETag` + `If-Match` paired with conditional persistence protect data from lost updates without holding network locks while users edit.
