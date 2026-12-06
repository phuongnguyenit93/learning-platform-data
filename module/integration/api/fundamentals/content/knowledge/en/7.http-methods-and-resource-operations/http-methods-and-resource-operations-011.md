# Contracts for Repeated Operations on Existing or Deleted Resources

## 1. Why Must Repeated Operations Be Designed Explicitly?

An ordering app sends a command to delete a shopping cart, yet the network drops before a response arrives. The user taps the delete button again. Meanwhile, another service might also be editing the cart. Should the second call return `204 No Content`, `404 Not Found`, `409 Conflict`, or another outcome?

You cannot answer correctly just by saying "this is a REST API" or "`DELETE` is idempotent." You need to know **the HTTP method, resource state, preconditions, access permissions, and the API's specific commitments**.

In system integration, requests can repeat for many reasons:

- **Technical retries:** clients, gateways, or HTTP libraries resend after timeouts, disconnects, or transient failures.
- **Repeated user actions:** a user clicks a button twice or two devices perform the operation simultaneously.
- **Duplicate business commands:** an event is redelivered, a job reruns, or two systems emit the same intent.
- **Concurrency:** two clients read the same version and both update or delete.
- **Time lag:** a client holds an old ID or URL after the resource was deleted, moved, or replaced.

An API contract must let callers know **whether resending is safe, what the returned result means, which side effects are or are not permitted, and what to do when the prior outcome is unknown**.

> **Key point:** *Idempotent* refers to **the intended effect when repeating an identical request**, not a promise of "every call returns the same HTTP code and body," and certainly not proof that the first request never ran when a client hits a timeout.

## 2. Clearly Define Resource States Before Discussing Error Codes

Consider an API managing an account's shipping addresses, with resource `/v1/addresses/ADDR-17`. From the API's perspective, one can distinguish:

| State to Consider | Meaning | What Clients Should Not Infer on Their Own |
| --- | --- | --- |
| **Never existed** | No resource with that identifier in the allowed identifier space | `404` does not necessarily distinguish this from a permission-hidden resource |
| **Exists** | Resource has a current representation and can be operated on per contract | Does not mean every client may read or edit it |
| **Deleted** | Resource is no longer served via the URI per API deletion semantics | Does not necessarily mean every byte was purged from backups or logs |
| **Has tombstone / deletion trace** | Server keeps a trace knowing the URI once existed, preventing ID reuse or aiding sync | Does not mean the API must expose tombstones to all consumers |
| **Replaced or moved URI** | Content has a new canonical URI or replacement resource | Do not assume redirects suit all write operations |
| **Inaccessible to current caller** | Resource may exist yet read/write permission is denied | Should not treat every `404` as proof the resource never existed |

For a resource supporting *soft delete*, the business state in the database may be `DELETED`, while its **public representation** may no longer be retrievable. Conversely, an archiving API might still permit reading archived records via a specialized endpoint. The contract must distinguish these two models.

### 2.1. Illustrative lifecycle

```mermaid
stateDiagram-v2
    [*] --> ABSENT: Not yet created
    ABSENT --> ACTIVE: Created successfully
    ACTIVE --> ACTIVE: Valid read or update
    ACTIVE --> REMOVED: Deleted successfully
    REMOVED --> [*]: No longer publicly represented
    REMOVED --> ACTIVE: Restored if contract permits
```

The diagram **does not say every API must allow restoration**. If restoration exists, specify whether it continues the same resource or creates a new resource with a new identifier; reusing IDs after deletion can cause stale caches and old links to point to the wrong object.

## 3. HTTP Foundation: Safe and Idempotent Are Not the Same

A **safe method** is defined with read/non-state-modifying semantics as the client's intended purpose. An **idempotent method** is one where repeating identical requests has an **intended effect** equivalent to executing once.

| HTTP Method | Safe per HTTP Semantics? | Idempotent per HTTP Semantics? | Points to Watch When Repeated |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Representation can change between reads; `404` may appear after deletion |
| `HEAD` | Yes | Yes | Returns metadata/headers only, no body content; often used to probe state |
| `OPTIONS` | Yes | Yes | Indicates server communication options, not a guarantee of business permission |
| `POST` | Not by default | Not by default | Can create resources or trigger actions multiple times without deduplication |
| `PUT` | No | Yes | Intends to replace/create target resource state; repeated responses can differ |
| `PATCH` | No | Not by default | Idempotency depends on the change operation and contract |
| `DELETE` | No | Yes | Repeating delete must not create additional deletion effects on the resource; `204`, `404`, or `410` can all be designed appropriately |

`TRACE` is also defined by HTTP as safe and idempotent, yet is usually disabled under security policies and rarely relevant to business APIs.

A crucial point: **HTTP methods have standard semantics, yet a poorly implemented server can still produce inappropriate side effects**. A `GET /orders/{id}/charge` endpoint that actually charges money violates `GET`'s safety expectations; never rely on method names to skip behavioral testing.

### 3.1. Idempotency does not guarantee identical responses

Example deleting an existing resource:

```text
Attempt 1: DELETE /v1/addresses/ADDR-17  → 204 No Content
Attempt 2: DELETE /v1/addresses/ADDR-17  → 404 Not Found
Attempt 3: DELETE /v1/addresses/ADDR-17  → 404 Not Found
```

After either one deletion or three deletions, the desired state is **the address is no longer provided as an active resource**. Thus returning `404` later **does not break `DELETE`'s idempotency**. Different HTTP codes indicate the condition observed when each request is processed.

The server can also write logs, increment request counters, or audit each call; those **auxiliary side effects** do not automatically break the idempotent definition of the client-requested effect.

## 4. Repeated GET and HEAD: Reading a Modified or Deleted Resource

When designing resource reads, clients should prepare for states changing over time:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

When the address exists and caller has permission:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "addr-17-rev-3"

{
  "id": "ADDR-17",
  "city": "Ho Chi Minh City",
  "country": "VN",
  "revision": 3
}
```

After deletion, `GET` can return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "ADDRESS_NOT_FOUND",
    "message": "The requested address was not found"
  }
}
```

A point to include in the contract: clients **must not infer `404` means never existed**, because the resource could have been deleted or hidden due to insufficient permissions. When the server **knows** the resource previously existed yet is now intentionally no longer provided, and this condition is likely permanent, `410 Gone` is an appropriate option; it is not mandatory for every API with soft deletes.

### 4.1. Conditional GET/HEAD: `If-None-Match`

When a client has cached a representation with ETag `"addr-17-rev-3"`, it can send:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
If-None-Match: "addr-17-rev-3"
```

If the current representation still satisfies the unchanged condition, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "addr-17-rev-3"
```

`304 Not Modified` carries no response body. This is a mechanism for **conditional validation of cached content**, not proof the caller may bypass authorization. Once the address is deleted, that condition no longer permits the client to keep using a stale cached copy as if the address still existed.

`HEAD` can be used to fetch metadata equivalent to `GET` without a body, per server contract. However, some APIs only document `GET`; do not assume every endpoint supports `HEAD` or supplies full ETags unless verified.

### 4.2. Caches must not turn deleted resources into active ones

Suppose a consumer caches a `200` address response for 10 minutes. After two minutes, the resource is deleted. If the caller keeps reading stale data without checking freshness rules, users may see an invalid address.

The contract needs to consider `Cache-Control`, ETag, TTL, revalidation capability, and which data must not be shared-cached due to sensitivity. Do not treat idempotent `GET` as meaning data is **immutable** or caches can always be used long-term.

## 5. Repeated PUT: Existing, Non-Existent, or Deleted

`PUT` requests that the target resource be created or have state matching the submitted representation, per semantics defined and permitted by the server. Its strengths are **the target URI is known** and **the intended effect can be repeated**.

Suppose the caller is permitted to create or replace a webhook configuration with a client-chosen ID:

```http
PUT /v1/webhook-configurations/HOOK-19 HTTP/1.1
Host: integrations.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "targetUrl": "https://partner.example.test/hooks/orders",
  "enabled": true
}
```

A contract permitting `PUT` creation might return:

| Prior State | Desired Outcome | Common HTTP Response |
| --- | --- | --- |
| Absent and creation permitted | Create new resource at target URI | `201 Created` |
| Exists and replacement permitted | Replace state per contract | `200 OK` or `204 No Content` |
| Exists, identical content resent | Do not create duplicate resource | `200` or `204`; need not match first response |
| Deleted yet API permits recreation at same URI | Recreate per published conditions and permissions | Can be `201`, yet check ID policy |
| Creation/recreation at same URI disallowed | Reject per contract | Can be `404`, `409`, `403`, or other appropriate code |

**`PUT` does not force every server to allow creation at an absent URI.** Creation capability, URI ownership, writable fields, and post-deletion recreation must be published.

### 5.1. Repeated PUT on an existing resource

For a resource where the server permits replacing the entire writable representation, repeating the same `PUT` has the same intended effect as the first. Yet if the resource has read-only fields such as `createdAt`, `id`, counters, or server-managed values, the contract must specify which fields may be sent, which the server preserves, and which are rejected.

**Never assume `PUT` is a merge patch by default.** Unlike some forms of `PATCH`, `PUT` is normally used to create or replace the target resource's state with the submitted representation. If an API designs partial updates via `PUT`, document it clearly and weigh the impact on client expectations.

### 5.2. Avoiding unintended "resurrection" of a deleted resource

Suppose A reads `HOOK-19`. Then B deletes it. A resends `PUT /webhook-configurations/HOOK-19` using stale data. If the endpoint permits unconditional upserts, A could **recreate a configuration that was intentionally deleted**.

That may be valid HTTP yet wrong business behavior. Design countermeasures include:

- Forbidding recreation of a deleted ID by policy; keeping tombstones or tracking previously used IDs.
- Using HTTP preconditions like `If-Match` to update only when the resource still holds the version the caller read.
- Separating creation from updates and requiring a distinct identifier upon restoration.
- If the API supports restoration, providing an explicit operation or lifecycle with dedicated authorization.

**Idempotent does not mean "deleted data cannot be recreated."** Prior state, permissions, and update preconditions still decide the outcome.

## 6. Repeated PATCH: Depends on Update Operation and Preconditions

`PATCH` applies a change document to the target resource. Unlike `PUT`, **HTTP does not define `PATCH` as idempotent by default**: some patches repeat safely, while others modify data again on repeat.

### 6.1. Two edits with very different outcomes

**Setting a deterministic value** with JSON Merge Patch:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Content-Type: application/merge-patch+json

{"shippingNote": "Call before delivery"}
```

When permitted by the server with no competing edits, applying the same content repeatedly usually keeps `shippingNote` at the same value. With JSON Merge Patch, fields **absent from the patch stay unchanged**; fields with value `null` signify a request to remove the field per format semantics.

**Appending to the end of an array** with JSON Patch:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Content-Type: application/json-patch+json

[
  {"op": "add", "path": "/tags/-", "value": "urgent"}
]
```

If the server allows duplicate array values, repeating this request can add `"urgent"` multiple times. **Patch format and business semantics decide idempotency**, not path names or the `PATCH` verb alone.

### 6.2. PATCH on a deleted resource

If the order is no longer at the public URI, `PATCH /orders/ORD-5831` should not create a new order **unless the contract very explicitly specifies** creation via PATCH and applicable preconditions. Common results include `404 Not Found`, `410 Gone` when known permanently removed, or state/permission rejection depending on the model.

A client retrying after a lost response must consider whether `PATCH` already ran the first time. Never unconditionally resend an increment or append operation that could duplicate effects.

## 7. Repeated POST: Resource Creation and Business Commands Must Deduplicate When Needed

`POST` is used to ask the target resource to process the submitted representation per endpoint semantics. Example:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Idempotency-Key: create-SHOP-5831
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "clientOrderId": "SHOP-5831",
  "items": [
    {"sku": "SKU-1024", "quantity": 2}
  ]
}
```

If the client loses the response after order `ORD-5831` was created, sending a new `POST` **can create an additional order** if the server lacks deduplication. To support safe retries, the API can publish an idempotency key contract:

1. Client creates a unique key for **one order-creation intent**; on retry for the same intent, keep both key and payload identical.
2. Server recognizes the key within the published scope, such as consumer identity and order-creation operation.
3. Within key retention time, duplicate requests link to **the first processing outcome**, without creating extra orders.
4. Reusing the same key with a different payload is rejected with a structured error such as `409 IDEMPOTENCY_KEY_CONFLICT`, if that is the published convention.
5. Once the key expires, the client must reconcile by `clientOrderId` or a supported lookup endpoint before creating again.

For example, an **illustrative** contract keeps keys for 24 hours. Exact hours and how status/body are replayed are not prescribed by HTTP itself; the provider must publish them clearly. Replays may return the original `201` result or an equivalent response per contract, rather than leaving consumers to guess.

### 7.1. Operations on an existing resource

Sometimes `POST` does not create a new resource yet represents a **business command**:

```http
POST /v1/orders/ORD-5831:cancel HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Idempotency-Key: cancel-ORD-5831-once
Content-Type: application/json

{"reason": "CUSTOMER_REQUEST"}
```

The contract must answer:

- If the order is `CONFIRMED` and eligible for cancellation, does the server transition to `CANCELLED` and return what result?
- If the order was **already `CANCELLED`** beforehand, is calling again treated as success, or does it return `409 ORDER_ALREADY_CANCELLED`?
- If the order is deleted/hidden from the API, does calling cancel return `404`/`410` or a specialized business error?
- If the same request is sent twice, are two refund events, two stock releases, or two emails emitted?
- If the customer intentionally creates **a new cancellation request**, how does that differ from retrying the same intent?

An action can be designed **business-idempotent** even when using `POST`; commit explicitly to all major side effects, not just the final `status` field. For instance, never refund twice for a single cancellation intent.

### 7.2. Resource deleted while a job is still running

An asynchronous command may return `202 Accepted` and a job ID, such as `/v1/operations/OP-77`. The target resource might be deleted while the job is still running, or the job itself may be deleting the resource. Clearly specify progress checking, final states, conflict cases, job cancellation, and result retention time.

**`202` does not mean business effects have finished.** Clients must not immediately re-POST as a new intent merely because the response indicates pending processing.

## 8. Repeated DELETE: What Should Be Returned When a Resource Is Already Deleted?

Per HTTP semantics, `DELETE` asks the origin server to remove the association between the target URI and its corresponding resource's current functionality. It **does not require physically deleting all related data immediately**; soft deletion, historical archiving, backups, and retention depend on contracts and data obligations.

Example:

```http
DELETE /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
```

Common design options:

| Call | Option A: "Desired outcome achieved" | Option B: "Distinguish existence" | Option C: Public tombstone |
| --- | --- | --- | --- |
| Delete while existing | `204 No Content` | `204 No Content` | `204 No Content` |
| Delete same URI again when resource is gone | `204 No Content` | `404 Not Found` | `410 Gone` if `410` conditions met |
| Delete an ID that never existed | Possibly `204` if API intentionally hides distinction | `404 Not Found` | Usually `404` |

**Both Option A and Option B can preserve `DELETE`'s idempotency.** Option C can be useful if the server intentionally tracks that a resource once existed and believes unavailability is likely permanent. `410` is not a mandatory code for soft deletes and not an eternal commitment in all circumstances.

An API can also return `200 OK` with a deletion-status representation when needing to report results, or `202 Accepted` when deletion work is accepted yet incomplete. The contract must distinguish **completed deletion** from **accepted deletion request**.

### 8.1. Repeated deletion must not duplicate business effects

If account deletion triggers notification emails, permission revocation, audit logs, or events to other systems, the provider should clarify **which effects occur only once and which can record per request**.

For example, the same order-deletion request must not create two refund transactions just because two `DELETE`s arrived. Method idempotency addresses intended effects, yet underlying distributed workflows still need event deduplication, outbox/inbox, or equivalent safeguards.

### 8.2. Protecting deletion against concurrent edits

Suppose:

1. Client A reads address revision 3.
2. Client B updates the address to revision 4.
3. Client A sends `DELETE` believing it is still deleting revision 3.

If deleted unconditionally, B's just-edited data could be lost. The contract can require `If-Match` containing the ETag A observed, so the server only deletes if the version still matches. This is **concurrency control**, not method idempotency.

### 8.3. When can a deleted URI be reused?

Reusing a URI/ID for a different object can cause old links, caches, logs, and third-party integrations to point accidentally to the new object. Therefore, explicitly specify **whether IDs may be reused**, restoration conditions, and tombstone retention duration.

If a URI once represented user A's order, never let it silently represent user B's order after deletion. Returning `404` or `410` alone is not enough to guarantee against ID reuse: this is a separate rule about resource identity and lifecycle.

## 9. Conditional Requests: Avoiding Overwriting or Deleting Based on Stale Data

A resource may exist when read by the client yet vanish or change version before the client writes. HTTP provides useful conditions to bind operations to **the state the client knew**.

### 9.1. `ETag` and `If-Match`

Client reads:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
```

Receives:

```http
HTTP/1.1 200 OK
ETag: "addr-17-rev-3"
Content-Type: application/json

{"id": "ADDR-17", "city": "Ho Chi Minh City"}
```

When updating or deleting, client sends:

```http
DELETE /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
If-Match: "addr-17-rev-3"
```

The server executes the action only if the condition matches the current representation per HTTP rules. When the condition fails, the response is usually:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "error": {
    "code": "RESOURCE_VERSION_MISMATCH",
    "message": "Resource has changed since it was last read"
  }
}
```

With `If-Match`, HTTP uses **strong ETag comparison**; a weak ETag like `W/"rev-3"` does not match strong ETag semantics for update protection this way. APIs wanting to prevent lost updates should publish appropriate ETags and evaluate preconditions **atomically** with writes.

### 9.2. `If-None-Match: *` when wanting create-only

When the client is allowed to create at a chosen URI via `PUT` yet **does not want to overwrite an existing resource**:

```http
PUT /v1/webhook-configurations/HOOK-19 HTTP/1.1
Host: integrations.example.test
Authorization: Bearer <access-token>
If-None-Match: *
Content-Type: application/json

{
  "targetUrl": "https://partner.example.test/hooks/orders",
  "enabled": true
}
```

If a current representation already exists for that URI, the condition fails and the server usually returns `412 Precondition Failed`. If absent and creation is permitted, the request can succeed and return `201 Created`.

**Note on post-delete state:** when a URI was deleted yet the system disallows ID reuse, the API can still reject recreation per business policy. `If-None-Match: *` only checks the current-representation condition per HTTP semantics; it **does not dictate** tombstone or ID reuse policy.

### 9.3. Why can retrying a conditional request return 412?

Suppose a client sends `PUT` with `If-Match: "rev-3"`:

```mermaid
sequenceDiagram
    participant C as Client A
    participant S as API
    C->>S: GET resource
    S-->>C: 200 ETag "rev-3"
    C->>S: PUT update, If-Match "rev-3"
    S->>S: Update to rev-4
    S--xC: Success response lost
    C->>S: Retry original request, If-Match "rev-3"
    S-->>C: 412 because current is rev-4
    Note over C,S: 412 on retry does not prove first attempt failed
```

The second attempt can return `412` because **the first attempt succeeded**, or because another client modified the resource. Re-`GET` to reconcile current state and decide business action, rather than treating `412` as "neither attempt updated."

**`409 Conflict`** is typically used for conflicts with business state/conditions (e.g., confirmed order cannot be edited), whereas **`412 Precondition Failed`** reports an unmet HTTP precondition like `If-Match`. **`428 Precondition Required`** can be used when the API mandates preconditions to prevent blind writes. They are not arbitrarily interchangeable.

## 10. Response Decision Matrix When Requests Are Repeated

The table below is an **illustrative design option**, not a mandatory HTTP mapping for every API.

| Method and Request | Existing Resource | Deleted / Non-Existent | What Must Go Into the Contract |
| --- | --- | --- | --- |
| `GET /resources/{id}` | `200` and representation | `404`, or `410` if suitable | Hide info for permissions? Cache/ETag? |
| `HEAD /resources/{id}` | Status/headers matching `GET`, no body | `404` or `410` | Is HEAD supported? Which metadata returned? |
| `PUT` at upsert-permitted URI | `200`/`204` on replace | `201` if creatable, else proper error | Allow create/recreate after delete? Which fields replaced? |
| `PUT` with `If-Match` | Succeeds if ETag matches | Usually `412` when condition fails | Strong ETag, atomic check, retry then reconcile |
| `PUT` with `If-None-Match: *` | Usually `412` | `201` if creation allowed | ID/tombstone policy still applies |
| `PATCH` | Applies valid patch or rejects | Usually `404`/`410` | Patch format; is the edit idempotent? |
| `POST` create into collection | Creates a new member or processes request | Unrelated to a specific target ID if server assigns ID | Idempotency key, duplicate detection, outcome lookup |
| `POST /resources/{id}:cancel` | Succeeds or business error per state | `404`/`410` or published error | Return success if already cancelled? Duplicate side effects? |
| `DELETE` | `200`/`202`/`204` per handling | `204`, `404`, or `410` per policy | Completed or merely accepted? Can it be restored? |
| `DELETE` with `If-Match` | Deletes only when version still matches | `412` when condition fails, barring HTTP exceptions | Allow unconditional delete? How are races managed? |

Before finalizing statuses, also consider **who generates the response**: an API gateway may return `401`, `403`, `429`, `502`, `503`, or `504` before the request ever reaches the business service. `5xx` errors and timeouts do not guarantee the write did not occur; clients still need outcome verification or safe retry mechanisms.

## 11. Retrying After a Lost Response: Separating "Sent" from "Completed"

Two easily confused cases:

**Case A — DELETE:** client sends `DELETE /addresses/ADDR-17`, server deletes successfully yet response is lost. Client retries and gets `404`. If the contract states `404` means the resource no longer exists at the URI, the desired state may already be reached. However, the client does not know **who** deleted it or **what other side effects occurred**, so workflows requiring auditing must look up further.

**Case B — Payment POST:** client sends `POST /payments`, server processes successfully yet response is lost. Client retries with a new key; the system may create two transactions. Because `POST` is not idempotent by default, reuse **the same key for the same intent** or look up the result by business transaction ID.

### 11.1. Safe retry workflow

```mermaid
flowchart TD
    A["No complete response received"] --> B{"Are method and effects idempotent per contract?"}
    B -->|Yes| C["Bounded retry, backoff, and deadline"]
    B -->|No / unclear| D{"Idempotency key or reconciliation mechanism exists?"}
    D -->|Yes| E["Keep identical intent, reconcile or retry per policy"]
    D -->|No| F["Do not retry blindly: verify state or handle manually"]
    C --> G["Read response; check current state if needed"]
    E --> G
    G --> H{"Desired outcome confirmed?"}
    H -->|Yes| I["Finish business flow"]
    H -->|Not yet| J["Classify error/condition to decide next step"]
```

The diagram does not assume every retry on an idempotent method is free. Services may be overloaded; cap attempt counts, use jittered backoff, timeouts, and total deadlines. For `429` or `503`, consider `Retry-After` if present. For schema errors, `401`, `403`, or non-self-healing business conflicts, unconditional resending rarely helps.

### 11.2. "Exactly once" does not come from HTTP alone

HTTP only transfers messages and defines method semantics. It does not guarantee **a business intent executes exactly once** across multiple services, queues, and retries. Servers may need durable idempotency storage, database unique constraints, duplicate-event handling, or reconciliation.

For example, deleting a cart may trigger releasing stock reservations. Providers must ensure a `DELETE` retry does not **release twice** the stock held for one reservation, even if internal events redeliver. That is the responsibility of implementing the behavioral commitment.

## 12. Authorization, Security, and Sensitive Data When a Resource Vanishes

That a resource does not exist for a caller is not automatically disclosable information. An endpoint may deliberately return `404 Not Found` when the caller lacks permission to know the object exists, instead of `403 Forbidden`; policy must be consistent and leak no data via body, response timing, or related lists.

Key questions:

- **Reading a deleted resource:** does the caller have the right to know that ID ever existed? Should `410` or only `404` be returned?
- **Restoration or recreation:** is this a separate privilege, e.g., admin-only?
- **Deleting related resources:** does deleting an order delete shipments, documents, tokens, or merely change links? Document postconditions.
- **Stored data:** public deletion does not automatically determine physical deletion timeframes, backups, audits, or personal data obligations.
- **Old links:** can clients holding `/resources/{id}` or signed URLs after deletion still access them? Are there revocation mechanisms when needed?
- **Log entries:** repeated requests should have request/correlation IDs for reconciliation, without logging raw bearer tokens, sensitive data, or secrets in URLs.

**Permission to read a resource does not grant permission to delete it, and permission to delete does not grant permission to restore or reuse IDs.** Enforce object- and action-level permissions on every request, including retries.

## 13. Turning Contracts into Concrete Tests

An API should not test just a single successful `DELETE`. Test **interaction sequences**:

| Scenario | Expectation |
| --- | --- |
| Read an existing address twice consecutively | Both requests honor contract; data may differ if a valid update intervened |
| Read address after successful deletion | `404` or `410` per policy; no stale data leaked |
| Delete first time then delete again | Outcome matches contract; business side effects forbidden from duplicating do not rerun |
| Delete an ID that never existed | `204`/`404` per policy; never leaks unauthorized resources |
| Send identical `PUT` twice | Does not create two resources; resulting state matches same representation |
| Send `PUT` after resource was deleted | Recreates or rejects strictly per ID and permission policy |
| `PUT` with `If-None-Match: *` when URI exists | `412` or appropriate precondition response; does not overwrite |
| Two clients read rev-3, one updates to rev-4, the other writes with rev-3 | Second client receives `412`; rev-4 not overwritten |
| Retry an array-append `PATCH` after lost response | Does not auto-resend if patch is non-idempotent; uses proper protection |
| `POST` order creation with same idempotency key and payload | Within published window creates at most one order |
| Reuse idempotency key with different payload | Rejected per contract; never mixes two intents |
| `DELETE` with stale ETag | Does not mistakenly delete newer version; proper precondition response |
| Call cancel on an already cancelled order | Does not double-refund or trigger bad side effects; response follows business rules |
| Delete then restore resource (if supported) | Identity, revision, cache, and access permissions obey published lifecycle |

### 13.1. Scenario-style test example

```gherkin
Feature: Delete shipping address per contract

  Scenario: Delete an address twice
    Given address ADDR-17 exists and caller has delete permission
    When caller sends DELETE /v1/addresses/ADDR-17
    Then server returns 204 and the address can no longer be read at that URI
    When caller sends DELETE /v1/addresses/ADDR-17 again
    Then server returns 404 per this API's policy
    And no second business deletion effect occurs

  Scenario: Reject deletion when version has changed
    Given address ADDR-17 has ETag "rev-4"
    When caller sends DELETE with If-Match "rev-3"
    Then server returns 412
    And address ADDR-17 still exists
```

These scenarios intentionally **choose the 204-then-404 option** for a specific API; not every API has to return the same. For endpoints supporting asynchronous deletion, add tests for `202` and job status lookup. For soft-delete-only endpoints, verify read permissions on deleted data and retention/erasure obligations.

## 14. Confusions That Easily Cause Integration Bugs

| Confusion | Better Understanding |
| --- | --- |
| "Idempotent means responses must be identical." | Idempotency speaks to intended effect; status/body may differ across calls. |
| "Second `DELETE` returning `404` violates REST." | `404` can be valid and `DELETE` remains idempotent in desired effect. |
| "`410` is always better than `404` for deleted resources." | `410` fits when known permanently gone; optional and may leak past existence. |
| "`PUT` always creates a resource if absent." | Servers may restrict creation by permission and contract; check upsert policy. |
| "`PUT` is idempotent so no concurrency control is needed." | Repeating the same request and overwriting another client's edits are two different issues; consider ETag/`If-Match`. |
| "`PATCH` always updates a few fields so retrying is safe." | Append, increment, decrement, or array operations can be non-idempotent. |
| "`POST` with an idempotency key is automatically understood by servers." | Requires server implementation, key scope rules, retention, and payload-mismatch policy. |
| "`412` after retry means the first request definitely failed." | The first request may have succeeded and changed the ETag; reconcile state. |
| "`204` proves data vanished everywhere." | `DELETE` does not guarantee physical erasure of backups/logs; data obligations need separate contracts. |
| "`404` proves the resource never existed." | May have been deleted, moved, permission-hidden, or absent right now. |
| "An old URI can be reused for a new object harmlessly." | Can make old clients, links, and caches point to the wrong resource; needs identity policy. |

## 15. Scenario Exercise: Order Cancellation and Address Deletion Contract

An e-commerce app has two hypothetical endpoints:

```text
DELETE /v1/customers/CUS-91/addresses/ADDR-17
POST   /v1/orders/ORD-5831:cancel
```

A customer taps "Delete address" twice. At the same time, another app sends an order cancellation request yet receives a timeout. Decide:

1. **For address deletion:** if the first call returns `204`, should the second return `204` or `404`? Choose one policy, explain resource state after both calls, and state whether `410` fits.
2. **For concurrent data:** if the address changed from revision 3 to 4 before deletion, should `If-Match` be required? If yes, what does `412` prevent?
3. **For nested URIs:** when deleting `ADDR-17`, must the server verify the address actually belongs to `CUS-91` and the caller has delete permission? Does knowing the ID grant permission?
4. **For order cancellation:** if the first command cancelled successfully yet the response was lost, how do you ensure retries do not create two refunds?
5. **For post-delete state:** if a deleted address is restored, should the old URI and ETag be reused? How does that affect caches and old links?
6. **For consumers:** is a `404` response after retry enough to display "address deleted successfully," or is further lookup/audit needed depending on domain?

A reasonable explanation: the address API can return `204` for the first delete and `404` for subsequent calls while staying idempotent; reject deletions on ETag mismatch to avoid deleting newer data; always check object ownership and authorization; the cancellation API uses an **idempotency key for the cancellation intent** and checks current state to never refund twice. Both must enforce resource permissions, handle vanished resources, and document repeat behavior in the contract rather than letting clients guess.

## 16. Summary

Designing a **contract for repeated operations on existing or deleted resources** starts with three questions: **what effect does the HTTP method promise, what state is the resource in, and what does the caller know for sure about the prior execution?** `GET`/`HEAD` are safe read operations; `PUT`/`DELETE` are idempotent in intended effect; `POST`/`PATCH` require evaluating specific behavior and adding deduplication when needed.

A reliable API must clearly explain **when `204`, `404`, `410`, `409`, `412`, and `428` are used**, whether recreation after deletion is allowed, whether IDs are reused, and how safe retries are after lost responses. Together with authorization, ETag/conditional requests, concurrency control, timeouts, and interaction-sequence testing, these rules help consumers predict outcomes accurately without relying on internal storage or implementation details.
