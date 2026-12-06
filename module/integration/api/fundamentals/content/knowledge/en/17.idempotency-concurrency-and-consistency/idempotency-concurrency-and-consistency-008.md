# Optimistic Concurrency with Resource Versions, ETag, and If-Match

## 1. Two Clients Editing the Same Resource: Why Can the Final Result Be Wrong?

Suppose the Orders API manages an order with a status and shipping address:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Initial response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"
Cache-Control: private, no-store

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "12 Nguyen Van A",
  "note": "Deliver during business hours"
}
~~~

Two applications both read version **v7**:

- **Client A** wants to change **shippingAddress**.
- **Client B** wants to change **note**.
- Both build a **full-representation PUT** from the data read at v7.

If the server overwrites without checking versions, A commits first and then B writes a full representation from the old state, causing **A's shippingAddress to disappear**. This is a **lost update**: both requests may return 200, yet the final outcome fails to reflect both intents.

An illustrative trace:

| Time | Client A | Client B | Stored value |
| --- | --- | --- | --- |
| T0 | Reads v7 | Reads v7 | address=12, note=business hours |
| T1 | Sends update address=99 | | v7 |
| T2 | Server writes A | | address=99, note=business hours |
| T3 | | Sends full body read from v7, changing note=early morning | v8 |
| T4 | | Server writes B without checking version | **address reverts to 12**, note=early morning |

**Optimistic concurrency control (OCC)** addresses part of this problem by requiring clients to prove: **“I only want to update if the resource is still at the version I read.”** In HTTP, **ETag** can represent the resource's validator and **If-Match** can serve as the precondition on write requests.

The lesson **“Optimistic Concurrency with Resource Versions, ETag, and If-Match”** belongs to the **Idempotency, Concurrency, and Consistency** chapter in **INTEGRATION_API_FUNDAMENTALS**. The module builds APIs as **communication contracts between systems**, spanning request–response, HTTP, and data exchange through errors, versioning, security, reliability, and performance. This topic connects **HTTP preconditions** directly to **protecting actual data at commit time**.

**After this lesson, learners can:**

1. Identify **lost updates**, read–modify–write races, and when to apply OCC.
2. Distinguish **resource versions**, **strong/weak ETags**, **If-Match**, **If-None-Match**, and related HTTP preconditions.
3. Design the **GET + ETag → PUT/PATCH + If-Match → 2xx/412** cycle, handling missing preconditions with **428** when required by the API.
4. Implement **atomic** conditional updates in SQL/transactions or equivalent storage.
5. Distinguish **412 Precondition Failed**, **409 Conflict**, **404/403**, and validation errors.
6. Coordinate optimistic concurrency with **Idempotency-Key**, post-timeout retries, side effects, authorization, and distributed consistency.
7. Author OpenAPI contracts, client handling, and concurrent-contention test matrices.

> **Principle:** **If-Match guards a write decision based on a known version; the database or data store must still enforce that condition atomically.**

## 2. Lost Updates Do Not Happen Only with PUT

### 2.1. Read–Modify–Write Creates a Contention Window

Risk pattern:

~~~text
Client A: READ version 7
Client B: READ version 7
Client A: COMPUTE new value
Client B: COMPUTE new value
Client A: WRITE unconditionally
Client B: WRITE unconditionally
~~~

If both write to the same resource unconditionally, the later request can **overwrite the earlier change**, or side effects generated from two stale states may conflict.

### 2.2. PATCH Also Has Races

PATCH describes a partial update, yet **does not automatically prevent lost updates**. Example:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"shippingAddress":"99 Nguyen Van A"}
~~~

If two PATCHes edit **two independent fields**, the backend might merge them safely under some conditions. Yet if two PATCHes edit the same field, or business rules depend on **another field's value**, races persist.

For instance, one PATCH sets **quantity=8** assuming **unitPrice=100**, while another PATCH just changed **unitPrice=200**. Even without touching the same field, the business invariant on total amount can break without rechecking state/transactions.

### 2.3. Multiple 200 Responses Do Not Mean Consistent Data

An HTTP status describes one request's outcome. It does not guarantee concurrent requests were serializable or that every invariant held. APIs need an explicit concurrency and data-consistency strategy.

### 2.4. OCC vs. Pessimistic Locking

- **Optimistic concurrency:** lets multiple parties read/prepare edits and checks conflicts only at commit. Fits when conflicts are relatively rare.
- **Pessimistic locking:** holds a lock/lease during the operation, preventing concurrent writes upfront. Useful for high contention or short transactions, though it introduces lock contention/deadlocks.

Neither is universally superior. APIs typically favor **ETag/If-Match** across multi-request client editing sessions, since database locks should not be held while a user keeps an edit form open.

## 3. What Is a Resource Version?

A common model stores a version number:

~~~text
orders
  id
  tenant_id
  status
  shipping_address
  note
  version
  updated_at
~~~

Whenever a meaningful change to the resource commits, the server increments **version**:

~~~text
version: 7 -> 8 -> 9 ...
~~~

The client reads version 7 and requests an update conditioned on **version still being 7**. If another request committed version 8, the server rejects writes built on version 7.

### 3.1. Version Is a Conflict-Detection Tool, Not Necessarily a Timestamp

Some systems use a **monotonic integer version**, **revision ID**, **opaque commit token**, or **content hash** under clear rules. Ensure **no version is reused across conflicting states**, especially when deleting and recreating the same ID.

**updatedAt** is often unsafe when timestamps have low precision, clocks skew, two writes land in one tick, or external data imports backdate values. It may be supplementary metadata, not the sole concurrency detector.

### 3.2. Version Must Align with the Protected Consistency Boundary

If an **order** representation includes status, shippingAddress, and note, changing any field within the OCC-protected write boundary should invalidate prior validators. If the ETag only changes when shippingAddress changes while the backend lets clients PUT full bodies updating status, lost updates on status go undetected.

Define explicitly:

- Does the version cover the **order** or only a **shipping subresource**?
- Which changes cause the validator to change?
- Is one version shared across the entire domain aggregate?
- Do any events, snapshots, projections, or data imports mutate state without bumping version?

### 3.3. Monotonic Versions and the ABA Problem

Suppose a value goes **A → B → A**. If the ETag merely hashes current representation bytes, the validator may match the initial one even though the resource underwent changes.

For some contracts, **content comparison suffices**; for contracts requiring detection of **any change since reading**, use monotonic revisions/generations to prevent **ABA**. When resources can be deleted and recreated under the same ID, consider a **resource generation identifier** alongside the version counter.

**A matching ETag does not carry historical guarantees** unless the validator design enforces them.

## 4. ETag Is the Representation Validator in HTTP

**ETag** is an HTTP response header carrying an **entity tag** issued by the server for a **selected representation** of a resource.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"

{"id":"ord_42","status":"DRAFT"}
~~~

In this contract, **"order-42-v7"** is an opaque tag. Clients must not parse v7 and increment it to v8, or build concurrency logic from the string's internal format.

### 4.1. ETag Need Not Be a Raw Version Number

The server may use:

- An encoded revision number chosen by the server.
- A hash of the representation.
- An opaque storage token.
- A composite of resource version, projection variant, and generation.

**HTTP does not require ETags to be integers or cryptographic hashes.** Tags simply fulfill the validator semantics published and used by the server.

### 4.2. Entity Tags Are Quoted

Valid syntax:

~~~http
ETag: "rev-19"
~~~

The **"..."** quotes are part of entity-tag syntax, not decoration to strip before sending If-Match. Conditional header:

~~~http
If-Match: "rev-19"
~~~

Do not send:

~~~http
If-Match: rev-19
~~~

as that is not standard entity-tag syntax.

### 4.3. Opaque Means Clients Do Not Interpret It

Clients only receive the ETag and echo it verbatim in If-Match. Servers may change tag-generation algorithms without breaking API behavior as long as previously issued validators remain properly checked within policy windows.

**Never embed sensitive data directly in tags**, such as tenant secrets, emails, or decodable internals. Headers can appear in logs and caches.

## 5. Strong ETags and Weak ETags Differ

Two common forms:

~~~http
ETag: "rev-19"
~~~

and:

~~~http
ETag: W/"rev-19"
~~~

**W/** marks a **weak entity tag**.

### 5.1. Strong Validator

Strong entity tags are used with **strong comparison**, serving cases requiring confirmation that the selected representation has not changed under strong-validator semantics.

For **If-Match**, HTTP uses **strong comparison**. Therefore, a weak ETag **cannot satisfy an If-Match comparison** against a strong ETag, even if the opaque portions look identical.

### 5.2. Weak Validator

Weak ETags fit caching checks where representations are considered equivalent for reading despite byte differences. For **If-None-Match** on GET/HEAD, HTTP uses **weak comparison**.

Never return only **W/"v7"** on an endpoint requiring **If-Match**, because clients cannot rely on a weak tag for strong-comparison updates.

### 5.3. Comparison Examples

| Current ETag | Condition | Comparison | Match? |
| --- | --- | --- | --- |
| **"v7"** | **If-Match: "v7"** | Strong | Yes |
| **"v7"** | **If-Match: W/"v7"** | Strong | **No** |
| **W/"v7"** | **If-Match: "v7"** | Strong | **No** |
| **"v8"** | **If-Match: "v7"** | Strong | No |
| **W/"v7"** | **If-None-Match: "v7"** on GET | Weak | May match under weak comparison |

**Crucial:** Never strip the **W/** prefix and compare strings. That violates HTTP semantics and equates representations not qualified for safe updates.

## 6. Lifecycle: GET → If-Match → Commit

### 6.1. Client Reads Resource and Saves ETag

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

~~~

Server returns:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Deliver during business hours"
}
~~~

### 6.2. Client Sends Conditional Write

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Deliver early morning"}
~~~

### 6.3. Server Verifies Condition at Commit Time

If the current selected representation still carries tag **"order-42-v7"**, and authorization, validation, and business invariants hold, the server updates **atomically**, bumps version, and issues a new ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v8"

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Deliver early morning"
}
~~~

If the endpoint returns no body, **204 No Content** with the new ETag may be used when aligned with the contract and HTTP semantics.

### 6.4. Precondition Failure Is Not a Successful Write

If the current ETag is already **"order-42-v8"** while the client sends **If-Match: "order-42-v7"**, the condition fails. The server normally returns **412 Precondition Failed**, without overwriting the newer version.

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "action": "REFETCH_AND_RECONCILE"
}
~~~

**code/action** are contractual extensions on top of RFC 9457 Problem Details, not mandatory HTTP/RFC 9457 members.

## 7. Sequence Diagram: Two Clients Competing on the Same ETag

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as Database
    A->>API: GET /orders/42
    API-->>A: 200 + ETag "v7"
    B->>API: GET /orders/42
    API-->>B: 200 + ETag "v7"
    A->>API: PATCH + If-Match "v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: affected=1, version=8
    API-->>A: 200 + ETag "v8"
    B->>API: PATCH + If-Match "v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: affected=0
    API-->>B: 412 STALE_RESOURCE_VERSION
    B->>API: GET /orders/42
    API-->>B: 200 + current ETag "v8"
    Note over B: Reconcile or prompt user to decide
~~~

**A does not always have to win.** If B commits first, A must receive 412 accordingly. What must hold is that **both cannot succeed writing atop the same stale version** when competing on an OCC boundary.

## 8. If-Match Is an HTTP Precondition, Not an Arbitrary Header

Under **RFC 9110 HTTP Semantics**, **If-Match** makes request execution conditional **only when** the current value matches a specified entity tag by **strong comparison**.

~~~http
If-Match: "v7"
~~~

Meaning: “Execute the request only if the current selected representation has a strong ETag matching **"v7"**.”

### 8.1. If-Match Can List Multiple Entity Tags

~~~http
If-Match: "v5", "v6", "v7"
~~~

The server applies strong comparison, matching if any tag in the list matches the current selected representation. For a client editing one read copy, send **one current tag** to avoid accidentally permitting versions the client never saw.

### 8.2. If-Match: * Checks Existence, Not a Specific Version

~~~http
If-Match: *
~~~

**\*** matches if any current representation exists for the target resource per HTTP semantics; it does not substitute for “the version I read.” Useful for operations requiring the resource to exist, yet **does not stop lost updates between two existing versions**.

When exact-version OCC is needed, an API may **disallow `If-Match: *` for sensitive writes** per contract.

### 8.3. If-Match Does Not Accept a Bare Version Integer

Never send:

~~~http
If-Match: 7
~~~

as if it were entity-tag syntax. If you want conditional updates via a custom version field, design a separate contract; for HTTP ETags, send **valid entity-tag strings** like **If-Match: "v7"**.

### 8.4. Never Confuse If-Match with If-None-Match

**If-None-Match** has opposite semantics: it succeeds when entity tags **do not match** per method rules. GET/HEAD typically use **If-None-Match** with **304 Not Modified** for cache revalidation. Create-only writes can use **If-None-Match: \*** to create only when no representation exists yet.

### 8.5. HTTP Does Not Provide Transactions Automatically

Even if a server parses **If-Match** properly, reading the current tag and then writing unconditionally lets two concurrent requests **both pass the check**. Checking current state must tie into an atomic commit or storage concurrency primitive.

## 9. When Clients Omit If-Match: 428 Precondition Required

An API wanting preconditions on all sensitive writes can require:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":"Deliver early morning"}
~~~

If If-Match is absent, the server returns:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Updates require If-Match",
  "status": 428,
  "code": "PRECONDITION_REQUIRED",
  "action": "GET_RESOURCE_THEN_RETRY"
}
~~~

**428 Precondition Required** is defined in **RFC 6585**, used when an origin server requires conditional requests to prevent uncontrolled overwrites. The RFC also specifies **428** responses **must not be cached**.

### 9.1. HTTP Does Not Force If-Match on Every PUT/PATCH

If-Match is a **standard HTTP mechanism**, while **requiring** it on an endpoint is an **API policy**. A public API may allow unconditional writes if justified, though it should publish risks and decisions clearly.

### 9.2. Header Present with Wrong Version Is 412, Not 428

| Situation | Example status | Reason |
| --- | --- | --- |
| Missing If-Match when endpoint requires it | **428** | Missing precondition mandated by API |
| Valid If-Match yet doesn't match current | **412** | Precondition failed |
| Strong If-Match matches yet business state forbids | **409** or **422** per contract | Business conflict/rule, not stale version |
| Unauthorized on resource | **403** or **404** | Authorization/visibility |
| Malformed If-Match syntax | **400** | Invalid HTTP header/request |
| Required resource missing | **404** or **412** depending on target/precondition handling | Existence/target condition unsatisfied |

### 9.3. Check Authorization Before Exposing Versions

Never return the current ETag, owner, or newer fields of a resource the caller lacks access to just to explain “why it is stale.” Systems may hide existence with 404 per policy.

## 10. 412 Precondition Failed vs. 409 Conflict

### 10.1. 412: Request Based on Stale State

Client reads **v7** and requests:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Deliver early morning"}
~~~

Yet the resource is now **v8**; **If-Match** fails. That is **412 Precondition Failed**. Clients typically need to **re-GET**, diff changes, and merge or prompt the user.

### 10.2. 409: Resource at Current Version, Yet Business Logic Forbids Action

The client holds the exact ETag **v8**, yet tries moving a delivered order from **DELIVERED** back to **DRAFT**, forbidden by the business state machine.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order-state-transition",
  "title": "Cannot transition order state",
  "status": 409,
  "code": "INVALID_STATE_TRANSITION"
}
~~~

**409** here describes a resource/business state conflict, not a mismatched HTTP ETag. In another system, input/domain validation rules might use **422** if aligned with the contract. Never pick status codes solely from DB exception names.

### 10.3. Both Conditions May Fail Together

If a request carries stale **If-Match v7** and is also invalid under state v8, the server may return **412** first when evaluating HTTP preconditions per RFC and policy. The client re-reads v8 and then sees the state constraints. Avoid leaking v8 details to unauthorized callers.

### 10.4. 200/204 When Precondition Fails?

RFC 9110 notes a subtle exception: in some cases a server may return **2xx instead of 412** if it verifies the requested state change **already succeeded earlier** (e.g., duplicate request after a lost response). Never abuse this exception to turn stale requests into successes arbitrarily: the server must have trustworthy proof that the request **already applied**, not merely observe current data happening to look like the payload.

Using **Idempotency-Key** and durable operation records verifies duplicates much more safely than guessing from current representations.

## 11. Atomic Compare-and-Swap in Data Storage

### 11.1. Wrong: Separate Check and Update

~~~sql
-- Dangerous SQL pseudocode without transaction/lock/CAS.
SELECT version FROM orders WHERE id = :id;
-- If = 7...
UPDATE orders
SET note = :new_note
WHERE id = :id;
~~~

Two concurrent requests can both see version 7 and both write sequentially. Checking If-Match in the application layer without an atomic update **never prevents lost updates**.

### 11.2. Better: Conditional UPDATE

~~~sql
UPDATE orders
SET
  note = :new_note,
  version = version + 1
WHERE id = :id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version
RETURNING id, version, status, note;
~~~

In databases supporting atomic conditional UPDATEs like PostgreSQL, checking **version=expected** and updating execute atomically at the row boundary. If two requests both expect version=7, at commit time only the first updates the row from version 7; the second fails to match the new state.

This is a conceptual example; real systems need transactions, version/tag mapping, authorization, and isolation suited to their DB. **Never use this exact SQL verbatim** if your DB lacks **RETURNING** or uses different locking.

### 11.3. Interpreting affected rows = 0

Getting zero rows from a conditional update can have multiple causes:

- ID does not exist.
- Resource belongs to another tenant.
- Resource was deleted or hidden by permissions.
- Version mismatched.
- Additional business predicates blocked the update.

**Never automatically return 412 for every zero-row count if doing so leaks unauthorized resources.** Classify per security policy and contract, and never retry unconditionally “just to see if it works.”

### 11.4. Enforcing Constraints in the Same Transaction

Matching version alone does not guard every domain invariant. When increasing quantity, ensure **quantity >= 0**, total reservations do not exceed stock, and status permits the edit. Multi-row or downstream invariants may need locks, conditional updates, isolation levels, unique constraints, outboxes, or sagas.

**ETag solves lost updates for its chosen boundary, not every consistency concern.**

## 12. Converting Public ETags to Internal Versions

Suppose the server issues:

~~~text
ETag: "ord-42-g3-v7"
~~~

An internal parser can validate the issued format to extract **resource generation g3** and **version 7**, then run a conditional update.

Because ETags are opaque to clients, **never allow callers to pass `version=7` outside the header and skip ETag verification**.

### 12.1. Tags Need Proper Scope

An internal tag may bind to:

- Resource identifier/tenant.
- Resource generation.
- Revision/version.
- Selected representation variant (media type, projection, content encoding).
- Server-side validator format version.

Still, **HTTP If-Match compares entity-tags of the selected representation**, not arbitrary custom versions. If an API issues distinct ETags per representation (e.g., full JSON vs. sparse projection), define write preconditions relative to the matching selected representation.

### 12.2. Never Trust a Client-Picked Version as Authoritative

Even if an ETag encodes predictable version numbers, that isn't automatically wrong: **If-Match is not a credential**, and versions may be public. Still, the server must:

1. Resolve target resource from authenticated/authorized request.
2. Determine current selected representation/validator per policy.
3. Compare **strong entity-tags**.
4. Use **current authoritative row version** as the atomic update predicate.

**Never trust a client-asserted version without verifying against current authoritative state.**

### 12.3. Tags Can Be Opaque Random or Commit Tokens

ETags need not expose version numbers in public syntax. If using random tokens or hashes, map them to revisions or compare directly against stored validators, ensuring tags are never reused across conflicting states.

## 13. Representation Variants: ETags Can Differ for One Resource

HTTP ETags bind to a **selected representation**, not necessarily “one ETag across every response format.”

### 13.1. Accept/Content-Type and Projections

One resource may be served as:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
~~~

or:

~~~http
GET /v1/orders/ord_42?fields=id,status HTTP/1.1
Accept: application/json
~~~

If bodies differ, strong validators can and sometimes must differ per representation. An ETag that bumps when **note** changes while sparse **id,status** stays unchanged might work for the sparse view, yet **is unsafe to guard a full PUT** depending on `note`.

**Write precondition specs must give clients a validator matching the write boundary.** Use a canonical representation for editing, standard resource endpoints, or tightly mapped domain version tokens satisfying HTTP semantics and preventing lost updates.

### 13.2. Content-Encoding Matters Too

The same JSON can be sent as **identity** or **gzip**. When strong validators govern selected representations differing in encoding, strong ETags may need to distinguish coding variants per HTTP semantics. Never reuse the exact same strong tag across differently content-coded representations if doing so violates strong-comparison or caching rules.

### 13.3. Language and Vary

An API supporting **Accept-Language** may localize descriptions. Variant representations need matching cache/ETag policies; **Vary** tells caches which axes select representations, yet **does not protect OCC** unless localized validators track the editable data version.

### 13.4. Computed Data and Per-GET Timestamps

If responses inject **generatedAt=now** into bodies, the same resource version yields different bytes each time. Issuing a fixed strong ETag then needs careful validator review. Good designs strip volatile metadata from canonical mutable representations or compute ETags over the protected mutable content.

### 13.5. Authorization Variants and Data Safety

Two users may see different projections due to permissions. Never let an ETag from a fuller representation allow a restricted user to overwrite hidden fields. ETags **are not authorization proof**. Always verify action and field-level update permissions.

## 14. PUT, PATCH, DELETE, and State Actions: Where to Put If-Match?

### 14.1. PUT Replacing a Representation per Contract

~~~http
PUT /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "99 Nguyen Van A",
  "note": "Deliver during business hours"
}
~~~

If current ETag is v7 and domain checks pass, the server applies PUT per resource semantics and emits a new ETag if applicable. If current ETag is v8, **412** blocks stale updates.

**PUT is idempotent in intended effect per HTTP semantics, yet idempotence does not remove the need for If-Match.** A conditional PUT can fail after a successful first attempt because the ETag changed.

### 14.2. PATCH with JSON Merge Patch

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Deliver early morning"}
~~~

In JSON Merge Patch (RFC 7396), **null** means deleting a member, unlike an **omitted member**. Document update semantics and field permissions clearly.

### 14.3. PATCH with JSON Patch

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/json-patch+json

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/note","value":"Deliver early morning"}
]
~~~

RFC 6902's **test operation** asserts data values at a path, adding logical safety to patches. Yet **test does not replace If-Match** when **any change on the resource** since read must be detected, including untouched fields.

### 14.4. Conditional DELETE

~~~http
DELETE /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
~~~

If the resource moved to v8 before DELETE, the server returns 412 instead of deleting state the client never saw. Once deleted, returning 404/412 or handling duplicates follows HTTP preconditions, visibility, and idempotency policies.

### 14.5. Domain Action Endpoints

An API using:

~~~http
POST /v1/orders/ord_42:confirm HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Idempotency-Key: confirm-ord-42-attempt-1
Content-Type: application/json

{"confirmedBy":"user_42"}
~~~

If confirming meaningfully depends on order version and state, the server may require **If-Match** to block acting on stale state. Clarify **which representation provides the ETag** and which resource the precondition targets, since an action URI's selected representation differs from the order URI. Alternatively, pass **expectedVersion** in the body/domain command under its own contract instead of assuming If-Match on an action URI checks `/orders/ord_42`'s ETag.

**When using HTTP If-Match, the target resource is the request URI; never silently shift preconditions to another resource without explicit design.**

## 15. Related Headers: If-None-Match, If-Unmodified-Since, and Last-Modified

### 15.1. If-None-Match for Caching or Create-Only

~~~http
GET /v1/orders/ord_42 HTTP/1.1
If-None-Match: "order-42-v7"
~~~

If the current representation matches by weak comparison, the server returns **304 Not Modified** for GET/HEAD per HTTP semantics to revalidate caches.

For create-only:

~~~http
PUT /v1/orders/ord_42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"id":"ord_42","status":"DRAFT"}
~~~

**If-None-Match: \*** requires no current representation exists; if one does, the server rejects with **412**, preventing overwrites/duplicates at an existing target. This is distinct from **If-Match**.

### 15.2. If-Unmodified-Since Is Weaker Than Strong ETags

~~~http
If-Unmodified-Since: Fri, 27 Nov 2026 10:00:00 GMT
~~~

This header requires the resource was not modified after the given timestamp per Last-Modified semantics; yet HTTP timestamps have one-second resolution and cannot distinguish rapid sub-second updates. When both **If-Match** and **If-Unmodified-Since** appear, HTTP defines evaluation precedence, giving **If-Match priority** per RFC 9110.

In high-contention APIs, **strong ETag/If-Match** is usually preferred over timestamp-based preconditions.

### 15.3. Last-Modified and ETag Both Serve Caching

A GET response may return:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Last-Modified: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: private, no-store
~~~

Last-Modified supports time-based validators; ETag supplies tag-based validation. Never treat **ETag** as a timestamp or swap **If-Match** for **If-Modified-Since** during updates.

### 15.4. Evaluation Order of HTTP Preconditions Matters

RFC 9110 specifies evaluation order when multiple conditional headers appear: **If-Match** is checked before **If-Unmodified-Since**, followed by **If-None-Match** and conditions specific to GET/HEAD. Never implement headers with ad-hoc `if` orders that violate HTTP semantics.

## 16. Client Gets 412: Refetch, Reconcile, Never Blindly Overwrite

Upon receiving 412, the client knows its base version **is no longer current**.

### 16.1. Controlled Merge Workflow

~~~text
1. Re-GET current resource and new ETag.
2. Compare old snapshot, desired change, and current snapshot.
3. Identify changed fields and check for business conflicts.
4. If compatible, construct a new request atop the fresh version.
5. Send If-Match with the new ETag.
6. If 412 occurs again, cap retries or prompt the user.
~~~

**Never resend with `If-Match: *`** just to bypass 412: that destroys version protection.

### 16.2. Client-Side Three-Way Merge

Suppose:

| Property | Read base (`base`) | User's edit (`ours`) | Server current (`theirs`) |
| --- | --- | --- | --- |
| shippingAddress | 12 | **99** | 12 |
| note | Business hours | Business hours | **Early morning** |

If the client only changed address and the server only changed note, you can **merge to address=99, note=early morning** when no cross-field invariant forbids it, then write using the **new ETag**.

If both changed **shippingAddress**, or note validation depends on address, apply priority/confirmation rules rather than merging blindly.

### 16.3. Do Not Retry Infinitely

If 100 clients edit one hot resource simultaneously, everyone looping GET/merge/PATCH causes continuous 412 thrashing. Cap retries, add backoff/jitter where helpful, and consider workflow locks or server-side commands for high-contention flows.

### 16.4. UIs Should Explain Conflicts Without Losing Form Input

When a user spends minutes editing an order and hits 412, keep unsaved edits, display “Data was updated by another process,” and guide comparison/resolution rather than wiping the form.

## 17. If-Match Does Not Replace Idempotency-Key on Retries

### 17.1. Scenario: Committed Yet Response Lost

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Orders API
    participant DB as Database
    C->>API: PATCH note, If-Match "v7"
    API->>DB: Conditional UPDATE version 7
    DB-->>API: Commit version 8
    API--xC: HTTP 200 + ETag "v8" lost
    Note over C: Client sees timeout
    C->>API: Retry PATCH, If-Match "v7"
    API->>DB: Conditional UPDATE version 7
    DB-->>API: 0 rows, current version 8
    API-->>C: 412 if no duplicate information exists
~~~

Here **412 on retry does not prove the first write failed**. It only means If-Match v7 no longer holds when processing the retry. Possibilities include:

- The original request itself succeeded.
- Another client updated first.
- The original request succeeded and another client updated afterward.
- A background job modified the resource.

If the client simply re-applies the same edit atop v8 without checking, it might repeat side effects or overwrite newer changes.

### 17.2. OCC and Idempotency Answer Different Questions

| Mechanism | Question answered | What it does not guarantee |
| --- | --- | --- |
| **If-Match** | Is current state still at the revision I read? | That a retry is the same already-committed business intent |
| **Idempotency-Key** | Is this a repeat attempt of an already-accepted intent? | That the intent remains valid against any revision |
| **Business key** | Do these share the same business order/payment ID? | That requests share payloads or caller permissions |
| **Operation status** | Is the intent pending, succeeded, or failed? | That caller permissions may be skipped on lookup |

**Idempotency-Key does not replace OCC**, because two distinct intents editing one resource still conflict despite different keys. **OCC does not replace idempotency**, because a retried intent may get 412 right after succeeding itself.

### 17.3. Coordinating Both Mechanisms

A contract can support:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Idempotency-Key: modify-note-ord-42-req-9
Content-Type: application/merge-patch+json

{"note":"Deliver early morning"}
~~~

The server tracks an operation record scoped by **tenant + endpoint/operation + idempotency key**, along with request/intent fingerprint, state, and result:

~~~json
{
  "operationId": "op_9",
  "idempotencyKeyFingerprint": "opaque-fingerprint",
  "state": "SUCCEEDED",
  "resourceId": "ord_42",
  "resultingVersion": 8
}
~~~

This is **illustrative internal state**, not a required response or caller-facing format. Persist state and mutation within matching consistency bounds. A retry with the same key and payload can receive the stored outcome or operation status, whereas a new request with a different key and stale If-Match must be rejected as stale.

### 17.4. Never Auto-Return 200 for Every Stale Precondition

Per RFC 9110, 2xx on a mismatched precondition is only appropriate when the server can **verify the requested state change already succeeded earlier**. Never use logic like:

~~~text
stale If-Match + current note equals desired note => 200
~~~

as sufficient proof for **one side effect**; two independent intents can produce the same value without being the same operation. Use operation history/idempotency or rigorous proof per system requirements.

### 17.5. Keep Payload, Key, and Intent Stable During Retries

After a POST/PATCH timeout:

- Never generate a **new Idempotency-Key** for the same intent if the endpoint supports it.
- Never alter the payload under the same key when the server requires matching fingerprints.
- Never drop a stale If-Match just “to force success.”
- Prefer querying operation or resource status with authorization to reconcile.
- Enforce timeouts, retry budgets, and backoff to prevent overload.

## 18. Atomic Updates Do Not End at a Single SQL Statement

### 18.1. All Columns of One Aggregate Can Update Together

Suppose version, note, status, and business invariants sit in one row. One conditional update handles it:

~~~sql
UPDATE orders
SET
  note = :new_note,
  version = version + 1,
  updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version
  AND status = 'DRAFT'
RETURNING id, version, note, status;
~~~

Here **version=expected** enforces OCC; **status='DRAFT'** enforces that notes may only be edited in draft. Classify `affected=0` across **visibility, preconditions, and domain rules** without leaking unauthorized info.

### 18.2. When Mutations Span Multiple Tables

For instance, confirming an order must:

1. Transition status from DRAFT to CONFIRMED.
2. Write the operation record.
3. Increment reserved quantity in local inventory.
4. Record the event to emit.

Within one database, use transactions/unique constraints/conditional updates to **commit consistently**. If a later step fails after an earlier step committed separately, If-Match on the order cannot undo those consequences.

### 18.3. Transactions and Outboxes

In event-driven architectures, use a **transactional outbox**:

~~~text
BEGIN TRANSACTION

UPDATE orders
SET status='CONFIRMED', version=version+1
WHERE id=:id AND version=:expected AND tenant_id=:tenant;

if updated rows != 1:
    ROLLBACK
    return appropriate 412/404/409 according to policy

INSERT INTO outbox(event_id, aggregate_id, aggregate_version, payload)
VALUES (:event_id, :id, :new_version, :event_payload);

COMMIT
~~~

A worker exports events from the outbox after commit. Event publishing may repeat; consumers need **idempotent processing or deduplication** by event ID/version, never assuming HTTP OCC protects downstreams.

### 18.4. Never Call Downstreams Before Knowing You Can Commit

A dangerous sequence:

~~~text
1. Call Payment API to charge.
2. UPDATE orders WHERE version=7.
3. UPDATE affects 0 rows because current version=8.
4. Return 412.
~~~

The client gets 412 while Payment already charged — breaking the expectation that preconditions prevent mutations. Atomically verify/claim state before side effects, using outboxes/sagas/operation tracking and compensation. **Never hold a DB transaction open across a slow network call just to avoid workflow design**, as this triggers lock contention and hard-to-recover failures.

### 18.5. Commit and Response Are Two Distinct Milestones

After commit, the HTTP response may drop or the client may cancel. Committed side effects do not vanish just because the client missed 2xx. That is why **OCC + idempotency + operation tracking** belong together.

## 19. Single-Row OCC Does Not Stop All Multi-Row Races

### 19.1. Write Skew Example

A system enforces: **at least one on-call engineer must remain active**. Rows for user A and user B are both on-call. Two concurrent transactions:

~~~text
Transaction A reads: A=on, B=on
Transaction B reads: A=on, B=on

A updates row A -> off, A version increments
B updates row B -> off, B version increments
~~~

Each transaction applied OCC **correctly to its own row** without conflict, yet the final state leaves **nobody on call**.

When invariants span **multiple rows**, per-row versions alone fall short. Pick a strategy:

- Sufficiently strong transaction isolation for the invariant (such as **Serializable** with safe retries).
- A shared aggregate root/version or explicit guard row.
- Constraints/locks protecting the related row set.
- Conditional mutations gated through a single authority.
- Domain workflow redesign adjusting aggregate boundaries.

### 19.2. Aggregate Version Boundaries Are Architectural Decisions

If editing **order line items** changes the order total, a shared version on the order aggregate catches competing line-item edits, at the cost of higher conflict rates across independent fields.

Splitting versions across subresources reduces conflicts, yet you must state how cross-subresource invariants remain protected.

### 19.3. Distributed Transactions Do Not Come for Free from ETags

Order API, Inventory, and Payment are three separate systems. An ETag on Order cannot make updates atomic across all services.

Use sagas/compensation, reservations, outboxes, idempotency, and operation states. A **412** before accepting side effects has different semantics from an already-accepted operation failing downstream later.

### 19.4. “Serializable” Still Requires Conflict Handling

Under strong isolation, the database may abort a transaction to protect invariants. APIs must handle serialization failures with bounded internal concurrency retries instead of returning 500 stack traces. When clients must read fresher versions, stale preconditions still return 412 per contract.

## 20. Read Replicas, Caches, and Version Consistency

### 20.1. GET from a Lagging Replica Followed by PATCH to Primary

Suppose primary is at **v8** while a replica is still at **v7**. Client GETs from the replica, gets ETag v7, PATCHes primary with If-Match v7, and receives 412.

This **is not necessarily an OCC bug**: primary rightly rejected the stale precondition. Yet UX suffers if clients repeatedly hit lagging replicas and never see v8.

Mitigations:

- Read from the authoritative source for mutation workflows.
- Use read-your-writes routing / session consistency.
- Bound replica lag / use consistency watermarks.
- After 412, provide a read path guaranteed fresh enough if the contract needs it.
- Never drop `If-Match` to mask replication lag.

### 20.2. Caches Serving Stale ETags

If a CDN/shared cache returns v7 while origin holds v8, client PATCHes to origin fail with 412. Worse risks arise if caching violates tenant or authorization scope.

Design **Cache-Control**, **Vary**, **Authorization**, ETag, and cache invalidation carefully. Sensitive responses can use:

~~~http
Cache-Control: private, no-store
~~~

This is a conservative option for personalized data, not a rule that all ETag GETs require `no-store`. **ETags remain valuable for conditional GET/caching even without OCC.**

### 20.3. 304 and 412 Serve Different Purposes

- **304 Not Modified:** typically answers GET/HEAD **If-None-Match** when representations are unchanged.
- **412 Precondition Failed:** a write-request precondition (e.g., **If-Match**) failed; intended mutation did not execute.

Never return 304 to a PATCH with stale If-Match. Never treat 412 as “not modified, so success.”

### 20.4. A Collection ETag Is Not an Item ETag

~~~http
GET /v1/orders HTTP/1.1
ETag: "orders-collection-page-v10"
~~~

An ETag on a list/page validates the **selected representation of that collection page**, not **`/v1/orders/ord_42`**. To PATCH an item with If-Match, fetch the **target item's ETag**, never a collection page's ETag unless the API explicitly defines preconditions on that resource.

### 20.5. HEAD Can Retrieve Validators When Policy Permits

HTTP **HEAD** returns headers matching a GET's selected representation under appropriate conditions without a body. If an API supports HEAD and ETag, clients can check validators cheaply. However, HEAD does not replace reading changed fields to merge; obtaining a new ETag without knowing the current body rarely suffices to resolve 412.

## 21. Security: ETags Are Neither Credentials Nor Permissions

### 21.1. A Predictable ETag Does Not Expose Permissions

~~~http
If-Match: "order-42-v8"
~~~

Even if this token is easy to guess, the server must still:

1. Authenticate the caller.
2. Check tenant/ownership/field-level permissions.
3. Check business state.
4. Compare strong ETag / expected version.
5. Commit atomically.

**ETag is a concurrency validator, not a secret replacing authorization.** Never build “whoever knows the version may update.”

### 21.2. Never Use 412 Errors to Probe Other Users' Resources

An attacker may probe order IDs and If-Match values observing differences among 404/412/403.

When hiding resource existence, avoid returning to unauthorized callers payloads like:

~~~json
{
  "code": "STALE_RESOURCE_VERSION",
  "currentVersion": 18,
  "ownerTenant": "tenant-b"
}
~~~

Return generic 404/403 visibility errors without leaking ETags or current states if the caller lacks read access.

### 21.3. ETags Can Leak Metadata if Poorly Designed

Tags embedding internal timestamps, global sequences, or tenant identifiers can reveal activity rates or infrastructure details. Consider opaque tokens, HMACs, or safer formats when sensitive. Still, **HMACs/opaque tags never replace per-resource authorization**.

### 21.4. Logging and Telemetry

Never log sensitive raw bodies just to trace update conflicts. Instead log:

~~~json
{
  "event": "conditional_write_rejected",
  "route": "PATCH /v1/orders/{id}",
  "status": 412,
  "reason": "stale_etag",
  "requestId": "req_7f42",
  "operationClass": "order-edit"
}
~~~

Keep raw Authorization headers, customer PII, other tenant owners, and unique request IDs out of high-cardinality metric labels.

### 21.5. Cache Keys and User-Specific Representations

If user A and user B see different fields, sharing caches/ETags without accounting for **Vary** and permissions leaks data. Ensure selected representations respect authorization before emitting bodies/ETags, never treating identical strong ETags as proof two users share permissions.

## 22. Responses After PUT/PATCH: Issuing New ETags Correctly

### 22.1. Successful PATCH and New Validator

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v8"

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Deliver early morning"
}
~~~

For PATCH, the server can issue a new validator when it knows the committed selected representation. With 204, an **ETag in the response** lets clients continue editing when validator policies align.

### 22.2. Special Constraint for PUT in RFC 9110

**RFC 9110 places a strict condition on validators in successful PUT responses**: an origin server **must not send an ETag/Last-Modified validator** on a successful PUT response **unless** the request's representation data was stored **without content transformation** and the validator reflects that exact new representation.

For example, if PUT receives:

~~~json
{
  "id": "ord_42",
  "note": "  Deliver early morning  "
}
~~~

and the server trims `note` or normalizes/transforms the representation before saving, **it must not return an ETag validator in the PUT success response** under that rule. Clients may need to **GET** again to obtain the canonical representation and fresh ETag.

### 22.3. Never Change Only the Header Version if the Body Is Wrong

If a server returns ETag v8 alongside a body from replica v7, the client records corrupt base state. Keep response bodies and validators aligned with one selected representation and commit state. Under eventual consistency, publish suitable read-after-write paths.

### 22.4. Metadata Changes That Bump Revision Without Changing Body

Internal metadata updates may bump domain versions while the selected JSON representation stays identical. When basing strong ETags on monotonic revisions, define consistent validator rules. **Strong validators must change whenever representation data changes**, while choosing exactly which changes affect them depends on representation and consistency contracts. Avoid issuing gratuitous new ETags on every GET if clients rely on caching/conditional requests.

## 23. Coordinating with Background Workers and Event Sourcing

### 23.1. Workers Are Also Concurrent Writers

While a user edits `note`, a background worker updates `status` upon payment completion. If the worker updates `status` **without bumping the resource-wide version**, a client PUT from an older snapshot can overwrite the new `status`.

Every writer inside the OCC boundary — HTTP handlers, job workers, schedulers, admin tools, data imports — must obey the same **version bump/conditional mutation** or equivalent guard.

### 23.2. Event-Sourced Aggregates and Expected Revisions

With an event store, command handlers append events with an **expected aggregate revision**:

~~~text
appendEvent(
    streamId = "order-42",
    expectedRevision = 7,
    event = OrderNoteChanged(...)
)
~~~

If the stream is already at revision 8, the conditional append fails. APIs may map that error to **412** when triggered by stale HTTP If-Match, while handling domain conflicts and authorization separately.

### 23.3. Read Models/Projections Can Lag

An event store may hold authoritative revision 8 while the read projection sits at 7. If GET reads projection v7, PATCHing authoritative revision 8 triggers 412. When UX cannot tolerate loops, use session consistency/watermarks or read the authoritative source for edit workflows.

### 23.4. Async Commands Need expectedVersion Inside the Operation

If a POST enqueues a job updating an order minutes later, the resource can change while queued. Contracts must decide:

- Are **preconditions verified at admission** or at worker commit?
- Does If-Match apply to the job URI or the order URI?
- Is expected version durably persisted inside the command?
- If stale at execution time, does the job become **FAILED_CONFLICT** and how do clients check it?
- Can workers retry without duplicating side effects?

**202 Accepted** does not promise the command will succeed. GETting the job can return **200 with state=failed and reason=STALE_VERSION** as a valid status query.

## 24. Writing Clear Error Contracts for Version Conflicts

### 24.1. Catalog of Closely Related Errors

| Scenario | Example HTTP status | Public code | Resolution |
| --- | --- | --- | --- |
| Missing If-Match on required endpoint | **428** | PRECONDITION_REQUIRED | GET to obtain ETag, then resend |
| Stale ETag | **412** | STALE_RESOURCE_VERSION | GET, reconcile, bounded retry |
| Malformed ETag | **400** | INVALID_IF_MATCH | Fix header syntax |
| Weak ETag sent in If-Match | **412** when failing strong comparison | STALE_RESOURCE_VERSION | Fetch valid strong ETag |
| Unauthorized | **403/404** | ACCESS_DENIED/RESOURCE_NOT_FOUND | Do not probe unauthorized data |
| Valid version, forbidden transition | **409** | INVALID_STATE_TRANSITION | Resolve business state |
| JSON Patch test failure | Per RFC 5789/RFC 6902 & policy, often **409/422** or other | PATCH_TEST_FAILED | Re-read/fix patch |
| Invalid request body | **400/422** | VALIDATION_FAILED | Fix input |
| Downstream overloaded | **503** | SERVICE_UNAVAILABLE | Backoff / query operation |
| Rate-limit exceeded | **429** | RATE_LIMIT_EXCEEDED | Honor Retry-After and retry budget |
| Unclassified DB error | **500/503** | INTERNAL_ERROR/SERVICE_UNAVAILABLE | Never leak stack/SQL |

**Each status here is a conventional or contractual choice**; no law forces every domain conflict to be 409. HTTP precondition failures from If-Match should return **412** when the request would otherwise satisfy normal processing; respect HTTP precondition evaluation order.

### 24.2. Problem Details for 412

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_412_a1

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource changed after last read",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "requestId": "req_412_a1",
  "action": "REFETCH_AND_RECONCILE"
}
~~~

**code/requestId/action** are RFC 9457 contract extensions, optional in Problem Details. Avoid echoing unauthorized current data or SQL/internal exceptions.

### 24.3. Should 412 Return the Current ETag?

This is a **policy decision**:

- If the caller is authorized to read the current representation, the server may supply hints to aid refetch/merge, without confusing the **error representation's** ETag with the **target resource's** ETag.
- The least ambiguous option is instructing the client to **re-GET the resource URI** to receive the selected representation and current ETag.
- If the caller lacks read permission, never disclose current version/ETag.

Never turn 412 error bodies into a data leak for users with restricted write access lacking full read rights.

### 24.4. 428 Alone Does Not Solve Races

Returning 428 on missing If-Match while accepting any arbitrary header value afterward is purely cosmetic validation. Verify strong tags and enforce atomic compare-and-swap.

## 25. OpenAPI 3.1 Describing ETag and Precondition Contracts

Abbreviated schema example for an order-editing endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Concurrency API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, note]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [DRAFT, CONFIRMED, SHIPPED]
        note:
          type: string
    MergePatchOrder:
      type: object
      additionalProperties: false
      properties:
        note:
          type: string
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        action:
          type: string
paths:
  /v1/orders/{orderId}:
    parameters:
      - in: path
        name: orderId
        required: true
        schema:
          type: string
    get:
      summary: Read order and current strong ETag
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Current representation of the order permitted to view.
          headers:
            ETag:
              description: Strong ETag for use with If-Match.
              schema:
                type: string
              example: '"order-42-v7"'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '304':
          description: When a matching conditional GET applies.
        '401':
          description: Authentication required.
        '403':
          description: Insufficient view permissions.
        '404':
          description: No resource available to disclose.
    patch:
      summary: Update note if resource is unchanged
      description: >
        Server requires If-Match carrying a matching strong ETag
        of the /v1/orders/{orderId} representation. Returns 412
        if the resource changed; 428 if the header is missing.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: If-Match
          required: true
          description: >
            Quoted valid entity-tag, e.g., "order-42-v7".
            Do not infer or increment version client-side.
          schema:
            type: string
          example: '"order-42-v7"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              $ref: '#/components/schemas/MergePatchOrder'
      responses:
        '200':
          description: Write succeeded, returns new representation and validator.
          headers:
            ETag:
              description: ETag of the new representation if applicable.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '204':
          description: Write succeeded, no body returned.
          headers:
            ETag:
              description: New validator if supplied.
              schema:
                type: string
        '400':
          description: Malformed header/body syntax.
        '401':
          description: Missing or invalid credentials.
        '403':
          description: Insufficient update permissions.
        '404':
          description: Resource cannot be disclosed.
        '409':
          description: Business rule conflict.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '412':
          description: If-Match does not match current ETag.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '428':
          description: If-Match required yet missing.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 25.1. What OpenAPI Can Describe

- GET returns **ETag**.
- PATCH requires **If-Match** header and body media type.
- Statuses 200/204/400/401/403/404/409/412/428.
- Problem Details with error codes/actions.
- ETags must be strong tags of the target representation and not parsed client-side.

### 25.2. What OpenAPI Does Not Enforce Automatically

- Resource version bumps across all writers.
- Truly atomic conditional UPDATEs.
- Absence of write skew across multiple tables.
- Accurate strong/weak ETag comparisons.
- Consistency between ETag and representation from the same snapshot.
- Blocking worker/downstream side effects when preconditions fail.
- Reconciling duplicate retries after lost responses.
- Preventing caches/replica lag from repeatedly serving stale ETags.

**These require integration tests, concurrency tests, code reviews, and suitable storage primitives.**

## 26. Practicing with curl: Reading, Updating, and Handling Stale ETags

**api.example.test** is an illustrative host. Test only in authorized environments with dummy data; never include real tokens in docs or logs.

### 26.1. GET to Obtain ETag

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders/ord_42'
~~~

Illustrative expected response:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Content-Type: application/json

{"id":"ord_42","status":"DRAFT","note":"Deliver during business hours"}
~~~

### 26.2. PATCH with Obtained If-Match

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: "order-42-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Deliver early morning"}'
~~~

Expectation: while version remains v7 and other checks pass, PATCH succeeds and returns a new ETag.

### 26.3. Resending Stale If-Match

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: "order-42-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Deliver early morning"}'
~~~

If the resource is already v8 and no duplicate-verification mechanism applies, the server returns **412**.

### 26.4. Omitting If-Match

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Deliver early morning"}'
~~~

If the endpoint requires conditional writes, expect **428** per contract.

### 26.5. Testing an Inappropriate Weak ETag

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: W/"order-42-v8"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Change from another client"}'
~~~

Against current strong ETag **"order-42-v8"**, a weak tag in If-Match **fails strong comparison**. A compliant API must not strip W/ and allow the update.

### 26.6. Watch Out for Traces and Authorization

**curl -v** prints request headers. Never share outputs containing bearer tokens, cookies, customer data, or full bodies. Curl may exit with code 0 even on 412; tests must assert **HTTP status and response headers**, not just process exit code.

## 27. Client Libraries: Keep the ETag Paired with the Data It Validates

A common client bug: a form holds snapshot **v7**, yet a background task updates the ETag cache to **v8**. The client sends **data computed from v7** with **If-Match v8** and slips past the check because the new validator isn't bound to the state the user read.

### 27.1. Storing Snapshot and Validator of the Same Version

~~~typescript
type OrderEditSnapshot = {
  resource: {
    id: string;
    status: string;
    note: string;
  };
  etag: string; // raw ETag header, including quotes
};

type EditResult =
  | { kind: "saved"; snapshot: OrderEditSnapshot }
  | { kind: "conflict"; action: "REFETCH_AND_RECONCILE" }
  | { kind: "denied" }
  | { kind: "invalid"; code: string };

async function saveNote(snapshot: OrderEditSnapshot, newNote: string)
  : Promise<EditResult> {
  const response = await fetch("/v1/orders/" + snapshot.resource.id, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": snapshot.etag
    },
    body: JSON.stringify({ note: newNote })
  });

  if (response.status === 412) {
    return { kind: "conflict", action: "REFETCH_AND_RECONCILE" };
  }

  if (response.status === 401 || response.status === 403 ||
      response.status === 404) {
    return { kind: "denied" };
  }

  if (!response.ok) {
    return { kind: "invalid", code: "API_ERROR" };
  }

  const resource = await response.json();
  const etag = response.headers.get("ETag");
  if (!etag) {
    // Do not invent a new ETag; re-GET before further edits.
    return { kind: "saved", snapshot: {
      resource, etag: ""
    }};
  }
  return { kind: "saved", snapshot: { resource, etag } };
}
~~~

**TypeScript-style pseudocode:** assumes the endpoint returns **200 JSON** on success. Production clients must handle 204 without body, 428, network timeouts, idempotency, authorization, and missing/weak ETags per contract. Never treat an empty `etag` string as a valid precondition; re-GET before editing further.

### 27.2. Never Overwrite a Form's ETag with an ETag Fetched Elsewhere

Keep ETags coupled to the **base representation used to construct edits**. If a background poll detects v8, the client may display “changes available” and invite a refetch, never swapping v8 onto a form built from v7.

### 27.3. Handling Multiple Tabs or Shared SDK Caches

One app with two open tabs can edit `ord_42`. Tab A saves v8 while Tab B still holds v7. Tab B should receive 412, diff the data, and write only after user confirmation or safe merge. Never optimize with “always overwrite” on conflicts unless the API explicitly exposes a role-restricted override endpoint.

## 28. Matrix of 65 Optimistic Concurrency Test Scenarios

A test suite must verify **HTTP contracts, storage atomicity, domain invariants, authorization, client recovery, and downstream side effects**. Running a sequential PATCH expecting 200/412 does not prove lost updates are blocked under contention.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Valid GET on item | 200, consistent strong ETag and body |
| 2 | Unauthorized GET on item | 403/404 per policy, no ETag leaked |
| 3 | PATCH with current strong If-Match | Write succeeds, new version/validator |
| 4 | PATCH with stale ETag | 412, current state untouched |
| 5 | PATCH missing required If-Match | 428, no mutation |
| 6 | Malformed If-Match syntax | 400 or appropriate parse error, no crash |
| 7 | Weak ETag sent in If-Match | Fails strong comparison |
| 8 | If-Match list containing matching strong ETag | List evaluated per HTTP |
| 9 | If-Match list of all stale tags | 412 when preconditions evaluated |
| 10 | If-Match: * on existing resource | Existence semantics; verify exact-revision policy |
| 11 | If-Match: * on non-existent resource | Not treated as exact-version update |
| 12 | If-None-Match: * creating absent target | Create-only per contract |
| 13 | If-None-Match: * on existing target | 412, no overwrite |
| 14 | GET with matching If-None-Match | 304 per HTTP semantics |
| 15 | Weak ETag in GET If-None-Match | Weak comparison works |
| 16 | Both If-Match and If-Unmodified-Since present | Proper precondition precedence |
| 17 | Last-Modified with two sub-second updates | Timestamp limitation recognized |
| 18 | Two PATCHes at v7 editing same field | Never two distinct commits from v7 |
| 19 | Two PUTs at v7 | One mutation wins, one stale |
| 20 | Two PATCHes at v7 editing different fields | Resource-wide OCC or transparent merge policy |
| 21 | 100 PATCHes at same version across replicas | Zero lost updates or broken version counters |
| 22 | Separate check-then-write code | Regression test catches race |
| 23 | Conditional UPDATE version=expected | Atomic compare-and-swap succeeds |
| 24 | Affected=0 due to missing ID | Safe error, no metadata leaked |
| 25 | Affected=0 due to wrong tenant | Never leaks other tenant's version |
| 26 | Affected=0 due to stale | 412 with stable public code if authorized |
| 27 | Valid If-Match yet forbidden domain transition | 409/422 per contract, no write |
| 28 | Invalid input and stale concurrently | Classified per HTTP/precondition policy |
| 29 | Authorization revoked between GET and PATCH | Permissions verified at write time |
| 30 | Field-level permission forbids editing status | Valid ETag still cannot bypass permissions |
| 31 | Background worker changes status | Version bump makes stale client fail |
| 32 | Worker skips bumping version | Test catches potential lost update |
| 33 | Delete then recreate with same ID | Generation prevents mistaking old revision |
| 34 | State A → B → A | ABA behavior meets revision requirements |
| 35 | Two writes within same timestamp | Weak timestamp not relied on as concurrency token |
| 36 | PUT with server-side transformation | Post-PUT validator obeys RFC 9110 |
| 37 | PATCH returns v8 body with v7 ETag | Test catches mismatch |
| 38 | PATCH 204 without body | Client does not try parsing empty JSON |
| 39 | Sparse GET tag used on full PUT | Write boundary still protected |
| 40 | gzip/identity variants | Strong ETag semantics per representation |
| 41 | Localization/projection variants | Vary/validator/cache behave properly |
| 42 | Collection ETag used to PATCH item | Rejects wrong target validator |
| 43 | GET lagging replica then PATCH primary | 412 and path to refetch fresh version |
| 44 | Cached v7 while origin is v8 | Never silently overwrites |
| 45 | Form v7 while poller updates tag to v8 | Never pairs v8 tag with stale form |
| 46 | PATCH commits v8, response lost | Client does not conclude uncommitted |
| 47 | Retry If-Match v7 after commit | 412 or verified duplicate outcome |
| 48 | Retry same Idempotency-Key and payload | Never commits duplicate side effects |
| 49 | Same Idempotency-Key, different payload | Conflict, never reuses wrong result |
| 50 | Calls Payment before CAS stale check | Test catches disallowed side effect |
| 51 | Mutation + outbox in transaction | Event exists only if commit succeeded |
| 52 | Outbox publishes duplicate | Consumer handles idempotently |
| 53 | Two transactions edit different rows | Cross-row invariant safe from write skew |
| 54 | Event store stale expected revision | Append fails; API maps cleanly |
| 55 | Async job stale at commit time | Job fails conflict with operation status |
| 56 | Proxy caches/alters 412 | Never confuses error ETag with target ETag |
| 57 | Client switches If-Match to * after 412 | Policy blocks bypassing exact revision |
| 58 | Tag exposes sensitive timestamp/sequence | Complies with privacy policy |
| 59 | Backend upgrade changes ETag format | Compatibility / fail-safe |
| 60 | Repeated 412 on hot resource | Retry budget/backoff prevents storms |
| 61 | DB serialization failure/deadlock | Safe recovery/response, no SQL stack |
| 62 | HEAD supplies ETag then PATCH | Validator matches target representation |
| 63 | Another resource's ETag sharing same version number | Never updates wrong item |
| 64 | Two tenants share resource ID/version | No cross-tenant authorization |
| 65 | If-Match header with varying casing | Parses header names case-insensitively |

### 28.1. Barrier-Synchronized Concurrent CAS Test

~~~text
seed order version=7, note="old"
ensure client A and client B both GET version 7

launch PATCH A with If-Match "v7"
launch PATCH B with If-Match "v7"
wait for both responses

assert exactly one distinct mutation committed version 8
assert persisted version == 8
assert persisted note equals winner's change
assert loser did not overwrite state
assert loser did not cause downstream side effect
~~~

Never insert an arbitrary sleep and call it a concurrency test. Use barriers, test hooks, or controllable storage delays, repeat across iterations, and inspect real storage.

### 28.2. Property-Based Tests

For a resource at initial version **n**, if N writers contend with **expectedVersion=n**, and each successful mutation increments the revision on the same row via atomic CAS, **at most one distinct mutation** can commit from revision n.

~~~text
distinctCommittedMutationsFromVersion(n) <= 1
staleWritersMustNotOverwriteCommittedState
~~~

If the server can return 2xx for a **verified duplicate** after a lost response, **2xx response counts** may exceed distinct committed mutations. Tests must check **persisted state, operation records, and side effects**, not just status counts.

### 28.3. Fault Injection and Privacy

Beyond statuses, verify:

- Client timeouts **before** commit, **after** commit, and during response.
- Worker crashes between writing resource and emitting events.
- Stale caches/replicas, many requests hitting one hot resource.
- Unauthorized callers, cross-tenant callers, and field-level permissions.
- 412 leaks no owner tenant, SQL, stack traces, or unauthorized newer version data.
- Proper Problem Details Content-Type and no target ETag accidentally attached to error representations.
- Headers/tokens redacted in telemetry.

## 29. Case Study Exercise: Two Clerks Editing Address and Confirming Order

**Context:** Clerk A edits shipping address while Clerk B confirms the order for warehouse dispatch. Both read **version 18**:

~~~http
HTTP/1.1 200 OK
ETag: "order-ord42-g2-v18"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "12 Nguyen Van A",
  "note": "Deliver during business hours"
}
~~~

A sends:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-ord42-g2-v18"
Content-Type: application/merge-patch+json

{"shippingAddress":"99 Nguyen Van A"}
~~~

B sends nearly simultaneously:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-ord42-g2-v18"
Content-Type: application/merge-patch+json

{"status":"CONFIRMED"}
~~~

Suppose A commits first, moving the resource to **v19**, address=99, status still DRAFT. B's request carrying If-Match v18 **must not overwrite v19**. B normally receives **412**, re-reads v19, sees the updated address, re-checks domain rules for confirming, and resends with the current ETag if permitted.

### 29.1. Why Must B Not “Quickly” Switch If-Match to *?

**If-Match: \*** only checks whether the target has any current representation, not that B read the current revision. If the new state makes confirmation invalid, bypassing exact-version checks introduces races or business conflicts.

### 29.2. If Two PATCHes Touch Different Fields, Is 412 Still Needed?

With **resource-wide revisions**, returning 412 is still warranted: an address change can affect order-confirmation eligibility. Field-level auto-merge contracts are valid only when changes are known independent and domain invariants stay protected.

### 29.3. What If B Calls Inventory Before Checking If-Match?

Inventory might be reserved even though B gets 412. Reorder admission/commit, use transactions/outboxes or sagas and compensation per workflow; never rely on version headers to roll back effects in external services.

### 29.4. What If B Re-GETs from a Replica and Still Sees v18?

GETting from a lagging replica traps B in repeated 412s. Provide an authoritative read path or consistency watermark rather than disabling version checks.

### 29.5. What If B's Confirm Succeeded Yet the Response Was Lost?

Retrying with If-Match v18 may return 412, which does not prove B failed. Query operation/idempotency records or current state to reconcile.

### 29.6. Implementation Guide

1. GET returns strong ETag, selected representation, and proper read permissions.
2. Client preserves snapshot and ETag of the same revision.
3. PATCH/PUT require exact-revision If-Match per policy.
4. Server authenticates/authorizes, parses preconditions, and validates inputs.
5. Conditional updates execute atomically while enforcing business invariants.
6. Mutations and events/operation records commit consistently.
7. Emit new ETag/body when permitted per RFC.
8. Stale requests return 412 with machine-readable codes; clients refetch/reconcile.
9. Invalid domain transitions despite matching versions return 409 or 422 per contract.
10. Timeouts/lost responses are reconciled rather than creating new intents.

### 29.7. Self-Assessment Questions

1. What does an ETag validate according to HTTP?
2. How does a weak ETag differ from a strong ETag under `If-Match`?
3. How does 428 differ from 412?
4. Why may at most one writer win atomic CAS for a given revision?
5. Does `affected rows = 0` always prove a stale version?
6. Which problem does `Idempotency-Key` solve differently from `If-Match`?
7. When is 409 needed despite a valid ETag?
8. Why does row-level OCC not protect all cross-row invariants?
9. Why can idempotent PUTs still cause lost updates without version guards?
10. If a client GETs v7 from a replica while primary is v8, what should happen?
11. When may a server return 2xx for a verified duplicate after precondition failure?
12. What special RFC 9110 constraint governs ETags on successful PUT responses?
13. If a user lacks permission to read `ord_42`, should 412 return the current ETag?
14. What do event consumers need when an outbox redelivers an event?
15. Should a form at v7 adopt a v8 tag fetched by a background poller?

**Hints:** (1) Selected representation. (2) If-Match uses strong comparison. (3) Missing precondition vs. unsatisfied precondition. (4) One version is consumed once under CAS. (5) No, also missing/forbidden/domain predicates. (6) Deduplicating attempts of one intent. (7) Business state conflicts. (8) Write skew exists. (9) Idempotence differs from concurrent lost-update protection. (10) Reject stale and offer sufficiently fresh reads. (11) When proof shows the requested change already executed earlier. (12) Never emit validator if the PUT representation was transformed. (13) No. (14) Idempotency/dedup. (15) No.

## 30. Pre-Release Design and Review Checklist

1. **Boundaries:** Does OCC cover items, subresources, or domain aggregates?
2. **Version source:** What properties do monotonic revisions, generations, timestamps, or hashes have?
3. **All writers:** Do API handlers, schedulers, workers, admin tools, and migrations all bump versions properly?
4. **Strong ETag:** Do GETs supply validators usable with If-Match?
5. **Syntax:** Are quotes, weak tags, tag lists, and wildcards handled per RFC?
6. **HTTP semantics:** Are 412/428/409/400/403/404 classified cleanly?
7. **Precondition required:** Is If-Match mandatory; is `If-Match:*` allowed per policy?
8. **Atomicity:** Do version checks and updates sit inside CAS/transactions on authoritative storage?
9. **Affected=0:** Are stale, missing, and forbidden distinguished without leaking data?
10. **Business invariants:** Are appropriate constraints, transactions, and isolation in place, especially cross-row?
11. **Write skew:** Are cross-row invariants guarded even when editing different rows?
12. **PUT:** Do response validators honor RFC 9110's server-transformation restriction?
13. **PATCH:** Are Merge Patch nulls, JSON Patch `test`, and field permissions clear?
14. **Target URI:** Does If-Match evaluate against the selected representation of the request's URI?
15. **Representation variants:** Are projections, content encodings, localization, and `Vary` accounted for?
16. **ETag+body:** Do both originate consistently from the same commit?
17. **Cache/replicas:** Is there a fresh-enough GET path after clients receive 412?
18. **Auth:** Are tenant, owner, scope, and field-level permissions re-checked?
19. **Privacy:** Does 412 hide current versions, owners, and unauthorized data?
20. **Idempotency:** Do post-loss retries track operations without doubling side effects?
21. **Outbox:** Are post-commit side effects accurate, with deduplicating consumers?
22. **Async:** Are expected versions checked at job commit time?
23. **Client snapshot:** Are form data and ETag stored at the same revision without uncoupled tag upgrades?
24. **UX:** Are unsaved edits preserved with merge/conflict resolution UI?
25. **Retry:** Are budgets/backoff enforced, never switching If-Match to `*` to bypass 412?
26. **OpenAPI:** Are GET ETags and PATCH If-Match headers, bodies, statuses, and errors documented?
27. **Observability:** Are 412/428/409 measured per route without PII in metric labels?
28. **Performance:** Have row contention, transaction retries, conflict rates, and hot keys been measured?
29. **Testing:** Are real races, post-commit timeouts, stale replicas, security, and side effects tested?
30. **Rollout:** Does migrating from unconditional updates to If-Match have SDK/client compatibility plans?
31. **Documentation:** Do clients clearly understand how to fetch ETags, send them back, and recover from stale errors?

## 31. Takeaway

- **Optimistic concurrency control** detects updates built on stale state without holding locks across entire client editing sessions.
- **ETag is an HTTP validator for a selected representation**, which the server may derive from resource revisions yet clients must treat as opaque.
- **If-Match uses strong comparison**; weak ETags with **W/** do not match. **If-Match:\*** only checks existence, never replacing exact versions.
- The core cycle is **GET + strong ETag → PUT/PATCH + If-Match → atomic update + new ETag or 412**.
- **428** applies when an API-required precondition is omitted; **412** when a precondition fails; **409** for domain conflicts despite matching versions per contract.
- **Atomic compare-and-swap** is central: reading version and then writing unconditionally still produces lost updates.
- Single-row OCC **neither protects all multi-row invariants nor creates distributed transactions across services**. Add constraints, isolation, outboxes, sagas, and idempotency as needed.
- **If-Match differs from Idempotency-Key**: losing a response after commit can return 412 on retry even though the earlier request succeeded.
- **Strong ETags and bodies must stay consistent**, especially across content encodings, projections, caching/replicas, and RFC 9110's transformed-PUT rule.
- **Clients must keep base state paired with its ETag**, refetching/reconciling on 412 without incrementing versions or falling back to wildcards.
- **ETags are not credentials.** Authorization, tenant isolation, auditing, and error-response privacy remain mandatory.
- A rigorous contract covers **semantics, write boundaries, recovery actions, versioning, and concurrency tests**.

**Authoritative References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585), [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), and [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

A reliable integration API does not merely ask **“is this request authorized and validly formatted to edit?”**, it also ensures **“is the state the client relied on still valid right at commit time?”**. **Resource versions, ETags, If-Match, and atomic updates** form a clear foundation for answering that question.
