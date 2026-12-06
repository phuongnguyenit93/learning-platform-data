# Recognizing Lost Updates When Multiple Clients Edit the Same Resource

## 1. A Successful Update Can Silently Erase Someone Else's Change

Two staff members open the edit page for shipment `SHP-9027` at the same time. Staff member A edits the delivery address, while staff member B edits the phone number. Both receive “Saved successfully.” Yet upon reloading, the phone number B entered has reverted to the old value. There was no network error, no malformed JSON request, and no DELETE command.

That is a manifestation of a **lost update**: two or more actors read stale state and overwrite each other so that **an already-accepted change disappears**. This can happen across web apps, mobile apps, sync workers, B2B systems, or two backend instances updating the same resource.

In the **Idempotency, Concurrency, and Consistency** chapter, this lesson focuses on **recognizing signs of lost updates**, understanding their causes, and defining how an API must protect resources during concurrent writes. The goal of the `INTEGRATION_API_FUNDAMENTALS` module is designing APIs as a **communication contract between systems**; therefore clients must know when they may write, when they must re-read, and how the server rejects changes based on stale versions.

> **Principle:** “Both requests returned 2xx” does not prove both modification intents were preserved. Preventing lost updates requires **checking versions or conditions at write time**, not just reading state before updating.

### 1.1. Distinguishing Key Concepts Early

| Concept | Interpretation | Example |
| --- | --- | --- |
| **Concurrent update** | Multiple requests edit the same resource over overlapping intervals | A and B open the same shipment simultaneously |
| **Stale read** | Client holds an outdated representation | B saved, yet A still holds the earlier read |
| **Lost update** | A persisted change is accidentally overwritten by another write | A saves the old phone number, erasing B's edit |
| **Write conflict** | Two writes have incompatible requirements | Both change status to two different values |
| **Optimistic concurrency control** | Allows reading/editing freely, compares versions at write time | `If-Match` with strong `ETag` |
| **Pessimistic locking** | Holds a lock restricting concurrent edits within a scope | DB row lock inside a short transaction |
| **Idempotency** | Resending the **same intent** creates no extra business effect beyond commitment | Retrying POST with the same idempotency key |

**Lost updates differ from duplicate handling:** a system might block creating two shipments on retry yet still lose changes when two users `PUT` the same shipment. Conversely, an API might stop lost updates with `If-Match` yet still create duplicates on `POST` if creation lacks deduplication.

## 2. Running Scenario: Two Clients Editing One Shipment

### 2.1. Initial State

Suppose `GET /v1/shipments/SHP-9027` returns an editable representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"
Cache-Control: private

{
  "id": "SHP-9027",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901111111"
  },
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh"
  },
  "deliveryNote": "Call before delivery"
}
```

`ETag` here is an opaque version tag of the resource's **representation**. Strings, IDs, and endpoints in this lesson are illustrative only; this is not a real shipping API.

Both clients read this representation at version `v7`:

- **Client A:** updates `deliveryAddress.line1` to “18 Nguyễn Trãi”; keeps the phone number unchanged because A never edited it.
- **Client B:** updates `recipient.phone` to `+84902222222`; keeps the address unchanged because B never edited it.

If both send the **full representation** via `PUT` without a version precondition, the server only sees the latest request body without knowing which client worked from a stale snapshot.

### 2.2. Lost Update Timeline

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant S as Shipment API
    participant D as Database
    participant B as Client B
    A->>S: GET /shipments/SHP-9027
    S-->>A: v7, phone=111111, address=12
    B->>S: GET /shipments/SHP-9027
    S-->>B: v7, phone=111111, address=12
    B->>S: Full PUT: phone=222222, address=12
    S->>D: Write state from B, ignoring v7
    D-->>S: Success, v8
    S-->>B: 200 OK
    A->>S: Full PUT: phone=111111, address=18
    S->>D: Write state from A, ignoring v7
    D-->>S: Success, v9
    S-->>A: 200 OK
    Note over A,B: A inadvertently overwrites B's new phone
```

The final state is:

```json
{
  "recipient": {"phone": "+84901111111"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi"}
}
```

A's address is preserved, yet B's updated phone number **vanished**. The server can return success for both because each `PUT` was syntactically valid and wrote to the DB. **There was no mechanism detecting that request A was built from `v7` after state had moved to `v8`.**

### 2.3. What If A Writes Before B?

When the order reverses, B may inadvertently restore the **old address**. Lost updates do not depend on who is “right”; they occur whenever a write based on a **stale snapshot** is accepted as the new state without conflict checking.

A test suite running A sequentially and then having B re-read **cannot reproduce the bug**. You must test **both reading the same version before either writes**.

## 3. Identifying Lost Updates by Symptoms and Causes

### 3.1. Practical Symptoms

- Users see “Saved successfully,” yet changes vanish on reload.
- Logs show two write requests starting from the same version both accepted.
- A field untouched by client A reverts to an older value because the request sent the whole object.
- A sync worker pushes stale state to the server after a user edited newer data.
- High counts of `200`/`204` updates, while audits/history show values occasionally “jumping backward.”
- Resources are edited across multiple channels: admin UI, offline mobile, batch imports, webhooks, and partner APIs.

**Note:** a value reverting does not by itself prove a lost update; it could be an intentional business rollback or another valid edit. To conclude, inspect **change sources, read versions, write conditions, and commit timestamps**.

### 3.2. Why Validation and Authentication Cannot Prevent It

Client A can:

- Use a valid token with `shipments:update` permission.
- Send schema-valid JSON with valid phone and address values.
- Call `PUT /v1/shipments/SHP-9027` properly over HTTPS.
- Yet still **send the old phone number** because the form held an earlier representation.

Validation asks “is the data valid?”, authorization asks “is A allowed to edit this object?”, whereas **concurrency control** asks “from which state is A editing, and is it still valid to write?”. All three questions are independent and necessary.

### 3.3. Lost Updates Do Not Require Two SQL Statements Running in the Same Microsecond

Example:

```text
10:00:00 - A GETs v7
10:00:05 - B GETs v7
10:01:00 - B PUTs, DB becomes v8
10:04:00 - A PUTs old body, DB becomes v9
```

The writes are three minutes apart, yet **in business terms** they still compete from the same base version. Therefore, keeping “each DB transaction short and separate” does not eliminate this bug.

## 4. PUT, PATCH, and Read–Modify–Write Carry Different Risks

### 4.1. PUT Replaces Representations: Especially Prone to Unintended Overwrites

With `PUT` replacing a representation per contract, clients usually send the **target state**. If a client resends the whole object from an old read, untouched fields can overwrite newer data. APIs must define which fields are replaceable, which are read-only, and what omitted fields mean.

A body containing both `recipient` and `deliveryAddress` does not tell the server that A only edited the address. **User intent and the full payload sent can differ.**

### 4.2. PATCH Narrows Overwrite Scope, Yet Is No Silver Bullet

If the API accepts **JSON Merge Patch** and A sends only:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access-token>

{
  "deliveryAddress": {
    "line1": "18 Nguyễn Trãi"
  }
}
```

under JSON Merge Patch semantics, properties absent from the patch usually **remain intact** on the target. B sending a patch touching only `recipient.phone` might avoid losing A's edit, **if the server applies each patch atomically atop the latest state and the fields are genuinely independent**.

However:

- Two PATCHes both editing `recipient.phone` still cause **last-write-wins** and lose one edit.
- A JSON Patch with `replace` on the same path can still overwrite without preconditions.
- Patches sending `increment`/special business commands have custom semantics; never assume idempotency.
- Two seemingly independent fields may share invariants, e.g., `deliveryMethod` and `pickupPointId` must align.
- If the backend reads an old row, applies the patch in memory, and writes the **entire record unconditionally**, lost updates still happen even with a single-field patch body.

**Conclusion:** narrow patches reduce the risk of clobbering unrelated fields, yet **do not replace version checks when the contract requires detecting edits based on stale state**.

### 4.3. Increment/Decrement Operations: Two Distinct Risk Types

Suppose `availableUnits = 10`. Two workers both read 10, each computes 10 - 1 = 9, and writes 9. The result is 9 instead of 8: a **lost update in a read–modify–write cycle**.

Error-prone pseudocode:

```text
current = database.readAvailableUnits(productId) // 10
database.writeAvailableUnits(productId, current - 1) // both A and B write 9
```

An atomic UPDATE:

```sql
UPDATE inventory
SET available_units = available_units - 1
WHERE product_id = :product_id
  AND available_units >= 1;
```

can guard deducting one unit under proper DB/transaction assumptions by executing the condition and subtraction in **one write operation**. The server must check affected row counts to verify stock sufficiency. Yet if a client **retries the deduction after a timeout**, a retry can deduct another unit: **atomic updates differ from idempotency**.

## 5. Detecting Stale Edits Over HTTP: ETag and If-Match

A common design is **optimistic concurrency control** via a **strong ETag** and the `If-Match` header.

### 5.1. Step 1: Server Returns Representation with Version Validator

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84901111111"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

The client stores **both the read representation and the ETag**. ETag is an **opaque validator** issued by the server for the selected representation; clients must not parse `v7` to increment it themselves or infer database layout.

### 5.2. Step 2: Send Conditional Change

```http
PUT /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84902222222"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

`If-Match` asks the server to execute the request only if the **supplied entity-tag strongly matches** the validator of the target resource's **current representation**, per HTTP conditional semantics. If `v7` is still current and all other business conditions pass, the server writes and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v8"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84902222222"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

The new ETag validates the new representation. **If an update produced a new representation per contract, compute/return an ETag matching the representation and protocol rules**, never attaching the old tag to modified data.

### 5.3. Step 3: Reject Writes from Stale Versions

Client A also holds `v7` and sends after B updated to `v8`:

```http
PUT /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84901111111"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

Per the example API's policy, the server returns:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "detail": "The resource has changed since you read it.",
  "resource": "/v1/shipments/SHP-9027"
}
```

**Do not apply the old body**, and do not silently overwrite the new phone number. The client must re-read and help the user resolve the conflict. HTTP RFCs cover edge cases where a server may return success if it confirms the requested change was already applied; **this example chooses 412 for unapplied stale edits** to surface conflicts clearly.

### 5.4. Timeline with Conditional Control

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant S as Shipment API
    participant D as Database
    participant B as Client B
    A->>S: GET shipment
    S-->>A: 200 + ETag v7
    B->>S: GET shipment
    S-->>B: 200 + ETag v7
    B->>S: PUT + If-Match v7
    S->>D: UPDATE if version is still v7
    D-->>S: 1 row updated, now v8
    S-->>B: 200 + ETag v8
    A->>S: PUT + If-Match v7
    S->>D: Check version condition at write point
    D-->>S: Mismatch, no write
    S-->>A: 412 Precondition Failed
    A->>S: GET latest version
    S-->>A: 200 + ETag v8
    Note over A,B: A sees conflict and decides resolution
```

Now both requests **no longer pretend both succeeded**. B writes first; A gets the chance to inspect B's edit and proceed safely.

## 6. Easy-to-Confuse Details of ETags and Conditional Requests

### 6.1. `If-Match` Uses **Strong** Comparison, Not Weak ETags

Example:

```http
ETag: "shipment-9027-v7"
```

is **strong entity-tag** syntax, whereas:

```http
ETag: W/"shipment-9027-v7"
```

indicates a **weak entity-tag**. `If-Match` uses strong comparison; a weak ETag **never strongly matches** a strong ETag, even when the opaque portions look identical. To use `If-Match` against lost updates, APIs must supply strong validators suited to the editable representation.

Caching protocols often use `If-None-Match` with weak comparison for reads; **never assume `If-None-Match` and `If-Match` are interchangeable**.

### 6.2. `If-Match: *` Does Not Prevent Version-Based Lost Updates

`If-Match: *` checks for the **existence of any current representation** of the target resource, not “it must be the v7 I read.” It fits cases requiring resource existence, yet **does not protect a specific version**. To avoid overwriting newer versions, send the exact entity-tag read.

Similarly, `If-None-Match: *` asks to **execute only if the resource has no current representation**, useful for create-if-absent policies. It addresses **creation races**, not two clients editing an existing record.

### 6.3. `If-None-Match`/`304` Is Caching, Not a Write Conflict Response

Conditional read:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
If-None-Match: "shipment-9027-v8"
```

If the representation has not changed and conditions permit, the server can return `304 Not Modified` for GET/HEAD per HTTP semantics, letting the client reuse its properly authorized cached copy. However, **`304` is not a lost-update signal on PUT/PATCH**; failing `If-Match` typically uses `412`.

**Authorization is still checked on conditional reads.** An ETag or cache entry from when permissions existed does not prove permission lasts forever.

### 6.4. ETags Belong to a **Selected Representation**, Not Every Internal State

A server may return differing representations based on `Accept`, role, or readable fields. A validator must match the **selected representation** and the changes needing detection; never blindly hash a raw timestamp assuming it guards every field.

If an API lets clients edit through a representation hiding sensitive fields, define how the server updates without accidentally wiping hidden fields. `PUT`, role-based projections, and ETags must align; an ETag never replaces field-level authorization.

### 6.5. Never Let Clients Compute Versions from Local Clocks

Error-prone patterns:

- Client-generated `If-Match` from client timestamps.
- Using `updatedAt` as a version with coarse resolution where two writes share one timestamp.
- Hashing a subset of fields while the operation touches others.
- Comparing versions in the service layer and then **writing unconditionally**.

Use monotonically increasing DB version numbers, strong representation-based ETags, or sufficiently strong validators. Rules must ensure **every relevant change alters the validator**, and check/write are race-protected.

## 7. Requiring Clients to Send Preconditions: 428 Precondition Required

For resources prone to concurrent edits, an API can **require `If-Match` on every `PUT`/`PATCH`/`DELETE`**. When the header is missing, instead of silently accepting blind writes, the server returns `428 Precondition Required`.

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Content-Type: application/merge-patch+json

{"deliveryNote": "Leave at reception"}
```

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "code": "IF_MATCH_REQUIRED",
  "detail": "GET the resource to obtain an ETag and send If-Match when updating."
}
```

| Scenario | HTTP status in example contract | Meaning |
| --- | --- | --- |
| Missing `If-Match` on conditional-required update | `428 Precondition Required` | Client omitted required precondition |
| `If-Match` present yet validator stale | `412 Precondition Failed` | Precondition failed against current resource |
| `If-Match` matches yet state transition forbidden | `409 Conflict` or suitable business error | Not a version error |
| No permission to edit resource | `403` or `404` per policy | Never disclose unauthorized state |
| Invalid credentials | `401` with proper challenge | Authentication error, not a lost update |
| Update body fails schema | `400`/`422` per policy | Input error; do not infer concurrency conflict |

Some APIs accept a version field in the body instead of ETag; that can also be a sound optimistic concurrency model. What matters is **defining and enforcing version preconditions**, not forcing every system to use `If-Match`.

## 8. The Server Must Check Preconditions and Write Atomically

### 8.1. Anti-Pattern: Checking Version and Writing in Two Separate Steps

Suppose code does:

```text
version = database.readVersion(shipmentId)
if version == request.ifMatchVersion:
    database.saveAllFields(shipmentId, request.body)
```

Two requests both at `v7` can:

```text
A checks v7: matches
B checks v7: matches
B writes new state, becomes v8
A writes stale state, becomes v9
```

Even though the code **checked the version**, lost updates still happen because **check and write were not atomic**.

### 8.2. Compare-and-Swap via Conditional UPDATE

An illustrative approach using a `version` column:

```sql
UPDATE shipments
SET recipient_phone = :new_phone,
    delivery_line1 = :new_line1,
    version = version + 1
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
```

Within a DB/transaction supporting atomic row updates, **checking version and mutating data** happen in one operation. The server inspects affected row counts:

- **1 row:** precondition matched, write succeeded; fetch/compute new representation/validator and return response.
- **0 rows:** no write. Could be mismatched version, non-existent resource, or unauthorized scope; classify responses **without leaking unauthorized data**.

This example intentionally includes `tenant_id`. `authorized_tenant_id` must come from verified identity/policy, **never directly from client body or query params**.

When updates depend on assignments, status, or other tables, protect **all required conditions at the write boundary**, not just version and tenant. Use appropriate DB transactions, locking, or constraints.

### 8.3. Conditional HTTP Handling Pseudocode

```text
function updateShipment(request, principal):
    authenticate(principal)
    authorizeAction(principal, "shipment:update")
    validatePayload(request)

    if If-Match missing:
        return 428 IF_MATCH_REQUIRED

    expectedValidator = parseStrongEntityTag(request.IfMatch)

    begin transaction
        target = findShipmentInAuthorizedScope(principal, request.shipmentId)
        if target not accessible:
            return authorizedNotFoundOrForbidden()

        if not strongMatch(expectedValidator, target.currentValidator):
            return 412 STALE_RESOURCE_VERSION

        validateAllowedFieldsAndStateTransition(principal, target, request)
        newState = applyUpdateToCurrentState(target, request)
        atomicallyWriteIfUnchanged(target.version, newState)
    commit transaction

    return 200 with updated representation and new strong ETag
```

This is **pseudocode**, not runnable code. `strongMatch` and `atomicallyWriteIfUnchanged` must be backed by a mechanism preventing **race gaps between the two steps**. Never verify inside a transaction and then write after releasing locks if another request can slip in.

### 8.4. Non-ETag Implementation Alternatives

An API might use:

```json
{
  "shipmentId": "SHP-9027",
  "expectedVersion": 7,
  "deliveryNote": "Leave at reception"
}
```

and compare `expectedVersion` against the `version` column via compare-and-swap. This works well for command APIs or event streams, provided you define **which resource owns the version, when it increments, mismatch errors, and how clients obtain versions**.

If ETags already exist in the HTTP contract, leverage standard conditional requests rather than inventing redundant competing rules.

## 9. Does Pessimistic Locking Solve Lost Updates?

### 9.1. Locking Rows in a Short Transaction

An approach using row locks:

```sql
BEGIN;
SELECT id, status, version
FROM shipments
WHERE id = :shipment_id
FOR UPDATE;

-- Verify policy, version, and status inside the transaction.
-- Update per business rules, then COMMIT.
COMMIT;
```

Support and syntax for `SELECT ... FOR UPDATE` vary by database. Locks can cause waiting, timeouts, or deadlocks; handle them cleanly and avoid long transactions.

**A DB lock during a single HTTP request does not preserve state from when the user opened a form until clicking Save 10 minutes later.** Submission-time locks serialize writes, yet **cannot tell that client A read stale data** without comparing against A's snapshot version.

### 9.2. Avoid Locking Resources Across Entire Edit Sessions by Default

Holding a pessimistic lock from client GET until the user finishes a form can:

- Block other valid actors for long periods.
- Leave abandoned locks when users close tabs or lose connectivity.
- Increase deadlocks, timeouts, and recovery complexity.

For human edit UIs, **optimistic concurrency** is usually easier to operate: anyone may read, while writes from stale versions are rejected. Pessimistic locking fits **short server-side critical sections**, not user think-time.

### 9.3. Transaction Isolation Does Not Automatically Cover Every Gap

| Mechanism | What does it help with? | What must not be assumed |
| --- | --- | --- |
| `READ COMMITTED` | Prevents certain uncommitted reads depending on DB | Detecting a stale form overwriting minutes later |
| `REPEATABLE READ` / snapshot isolation | Provides snapshot consistency and conflict handling per DB engine | Identical lost-update prevention across **all** databases |
| `SERIALIZABLE` | Aims for serial-order equivalence within DB scope | Solving “stale form across HTTP requests” when prior read happened outside the write transaction |
| Row lock / conditional write | Protects a specific write region | Encoding user intent or stopping duplicate retries |
| Optimistic version check | Detects writes from stale versions | Replacing authorization, validation, or multi-resource invariants |

Isolation levels and write-conflict detection **vary by engine, transaction type, and statement**. Test on your real stack; never generalize one claim across all DBMSs.

## 10. What Should Clients Do When Receiving 412?

### 10.1. Do Not Simply Swap the ETag and Resend the Old Body

A dangerous anti-pattern:

```text
1. Receive 412 because v7 is stale.
2. GET current resource to grab ETag v8.
3. Replace If-Match: v7 with v8.
4. Resend the EXACT old PUT body from v7.
```

At step 4, the client **bypassed the version check** and still overwrote B's new phone number. It defeats optimistic concurrency. **Reconcile the content**, don't merely “refresh the header.”

### 10.2. Three-Version Workflow: Base, Local, and Remote

When the form opens:

- **Base:** data read from the server at `v7`.
- **Local:** edits user A entered atop `v7`.
- **Remote:** current data `v8` after B saved.

Example:

| Field | Base `v7` | A's Local | Remote `v8` |
| --- | --- | --- | --- |
| `recipient.phone` | `+84901111111` | `+84901111111` | `+84902222222` |
| `deliveryAddress.line1` | `12 Nguyễn Trãi` | `18 Nguyễn Trãi` | `12 Nguyễn Trãi` |

Here:

- A **did not change** `recipient.phone` relative to base, while remote changed → keep remote's phone.
- A changed `deliveryAddress.line1`, remote did not → A's address may apply.
- If **both A and remote changed the same field differently**, that is a real conflict requiring policy or user resolution.

Expected merged result:

```json
{
  "recipient": {"phone": "+84902222222"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi"}
}
```

The client builds a **new request from the inspected remote state**, using `If-Match: "shipment-9027-v8"`. If someone else edits before submission, it may receive `412` again and repeat within published bounds.

### 10.3. Not Every Field Can Be Auto-Merged

Example:

- A switches `deliveryMethod` from `HOME_DELIVERY` to `PICKUP`.
- B edits `deliveryAddress` assuming the method is still `HOME_DELIVERY`.

Mechanically merging both edits produces a **contradictory** business state. Likewise, edits to balances, inventory, permissions, or discount eligibility must not auto-merge merely because field names differ.

**Auto-merge is appropriate only when field relationships are understood and business invariants remain satisfied.** Otherwise, the UI must display the conflict and ask the user to choose or re-apply atop current data.

### 10.4. 412 Handling Options for Consumers

| Client type | Appropriate handling |
| --- | --- |
| Admin form | Show “Data was updated by someone else,” load latest version, show diff, and assist merge |
| Offline-capable mobile app | Store base version and local deltas, resolve conflicts on sync |
| B2B worker syncing whole resources | Never blindly push stale snapshots; reconcile fields owned by authoritative sources |
| Single-field update command | Use PATCH and version preconditions; recompute from current state if policy allows |
| Financial or inventory transactions | Favor invariants/transactions and versioned business commands; never auto-merge quantities or money arbitrarily |

## 11. Concurrency Control Differs from Idempotency and Retries

### 11.1. Two Users Editing from the Same Version

A and B are **two different intents**. If both send `If-Match: "v7"`, one succeeds and the other receives `412`. That is intended: the server protects the committed edit against a request built from a stale snapshot.

### 11.2. One User Retrying the Same Request After a Lost Response

Suppose A sends a `PATCH` with `If-Match: "v7"`, the server commits and moves the resource to `v8`, yet the response is lost. A retries the **exact same PATCH and ETag v7**:

```text
Attempt 1: If-Match v7 -> write succeeds, becomes v8 -> response lost
Attempt 2: If-Match v7 -> mismatch -> may return 412
```

**A `412` on retry does not prove the first attempt failed.** It only states the precondition no longer holds at evaluation time; another actor might also have edited it.

To distinguish, the client needs **current resource lookup**, an operation ID, or a matching idempotency contract. If non-repeatable side effects exist, **both `If-Match` and `Idempotency-Key`** may be needed depending on the operation.

### 11.3. Two-Problem Matrix

| Risk | Example | Primary mechanism |
| --- | --- | --- |
| Lost update | A and B both edit shipment from `v7` | Version check / `If-Match` / atomic compare-and-swap |
| Duplicate creation on retry | Client misses `POST` response and resends | Idempotency key, business key, result reconciliation |
| Blind re-write on uncertain retry | `PATCH If-Match v7` committed, response lost | State/operation lookup; idempotency if specified |
| Business invariant race | Two commands reserve the last available slot | Transactions / unique constraints / locks or consistency guards |
| Out-of-order events | Worker receives update `v9` then `v8` | Version/sequence checks and event-handling logic |

**Never substitute `Idempotency-Key` for version preconditions.** Two requests with **different keys** both built from `v7` still overwrite each other without concurrency checks.

## 12. Lost Updates Across Services and Async Pipelines

### 12.1. Not Just UIs: Webhooks and Sync Jobs Can Write Stale Data

Example:

```text
10:00 - Shipments DB: status=PENDING, version=7
10:01 - Carrier webhook: status=IN_TRANSIT, version=8
10:02 - Batch sync reads stale cache and writes status=PENDING, version=9
```

If a batch sync “writes source status” ignoring version/authority, it can **regress the resource to an old state**. Integration systems must specify:

- Which service is the **authoritative source of truth** per field/state?
- Do events carry reliable sequences/versions and origins?
- When an older event arrives after a newer one, should it be ignored or reconciled?
- Are **backward state transitions** ever valid, or does the state machine only advance forward?

Event timestamps alone are often insufficient for true ordering due to cross-system clock skew. Authoritative sequence/version numbers are usually stronger signals for a resource stream, with clearly defined numbering scope.

### 12.2. Versioned Events Must Be Checked at Write Time

Suppose downstream holds `currentVersion = 9` and receives event `version = 8`. An illustrative policy:

```text
if event.version <= stored.version:
    ignoreAsStaleOrDuplicate(event)
else if event.version == stored.version + 1:
    applyEventAtomically(event)
else:
    detectGapAndReconcile()
```

This pseudocode fits **only when versions are contiguous per authoritative source and the stream does not intentionally skip versions**. Snapshot-only events may permit skipping intermediate versions; multiple independent producers mean a single number may not capture causal order. **Design for your stream's real guarantees**, rather than applying one formula to every broker.

### 12.3. Versioning Across Multiple Resources Is Harder

If reassigning a shipment affects `shipment`, `order`, and `carrierAssignment`, a version on `shipment` alone does not guard every invariant. Checking carrier quotas and recording assignments may require transactions, unique constraints, or cross-service coordination.

A **saga/compensation** helps manage distributed effects without global transactions, yet **does not automatically give transaction-equivalent isolation** or prove lost updates were blocked. Define invariants and failure handling explicitly.

### 12.4. Caches, Replicas, and Freshness Affect Reading Base Versions

A client reading from a lagging replica may receive `v7` even when primary is `v8`. If the server enforces version checks against the authoritative source on write, the client gets `412` rather than causing a lost update. However, if the API uses a cache/replica to **validate the precondition** without rechecking authoritative state at write time, races still occur.

This ties into **read-after-write consistency**: after a successful update, is the next GET on the read endpoint guaranteed to see the newly written version? If not, clients must anticipate stale reads and adjust UI/cursor handling.

## 13. Authorization and Security in Anti-Lost-Update Contracts

### 13.1. Knowing an ETag Does Not Grant Write Permission

Someone may observe `"shipment-9027-v8"` in logs, caches, or earlier responses. `If-Match` only expresses a **representation precondition**, not an authentication credential. The server must still:

- Authenticate the bearer token, API key, or workload identity.
- Verify **update action permission** on the **specific shipment**.
- Enforce field-level authorization; never let callers submit `tenantId`, `ownerId`, or sensitive fields to escalate privileges.
- Validate business state; a delivered shipment may forbid address edits even with a fresh ETag.

### 13.2. Never Leak Resource State Through Conflict Errors

For clients unauthorized on a shipment, never return `412` containing `currentETag`, the last editor's name, new address, or version history if that leaks data. Per policy, use `403` or `404` to hide existence. **Concurrency errors must never become a covert lookup API.**

An API may let authorized clients fetch current state via GET, enforcing GET permissions independently without assuming write permission grants full read permission.

### 13.3. Caches and Conditional GETs Must Respect Current Permissions

A representation's ETag may be seen across requests. Shared caches must never serve tenant A's data to tenant B; `If-None-Match` must never bypass authorization. If representations vary by principal, manage cache keys, `Vary`, and `Cache-Control` carefully, keeping private data out of uncontrolled shared caches.

## 14. Defining Clear Update Contracts for Consumers

An anti-lost-update contract should specify at minimum:

| Item to publish | Question to answer | Illustrative API choice |
| --- | --- | --- |
| Resource | Which URI is the target of updates? | `/v1/shipments/{id}` |
| Methods | PUT full replacement or PATCH partial update? | Both, with distinct schemas/semantics |
| Reading version | Where does the client get validators? | Strong `ETag` in GET responses |
| Sending precondition | Which requests require preconditions? | `If-Match` on shipment write operations |
| Missing precondition | What is returned? | `428 IF_MATCH_REQUIRED` |
| Stale version | What is returned? | `412 STALE_RESOURCE_VERSION` and **no write** |
| Business conflict | What if version matches yet state forbids? | `409 STATE_CONFLICT` |
| Retry handling | If update response is lost, how to verify? | GET/operation lookup; `Idempotency-Key` if operation supports |
| Field updates | Which fields are writable? | Allowlist by role/action and state machine |
| Cache/replicas | Can GET immediately see the just-written update? | Per published consistency contract |
| Validator lifetime | Until when is an ETag usable? | Until representation changes; don't set arbitrary TTLs instead of versions |
| Multi-service concurrency | Which conditions are guarded across related resources? | Business rules and authoritative write points |

**These are the sample API's choices; not every API must use the same codes or policies.** What matters is predictable, testable behavior for clients.

### 14.1. Machine-Readable Error Codes and Consistent Responses

Example on conflict:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "requestId": "req-7731",
  "detail": "Cannot apply changes from a stale version."
}
```

`application/problem+json` and `type`, `title`, `status`, `detail` follow Problem Details; `code`/`requestId` are **extensions of the example API**. Clients should branch on **status and code**, never parsing localized `detail` text.

### 14.2. When Can Last-Write-Wins Be Used Intentionally?

Not every resource needs identical protection. A system may **deliberately accept last-write-wins**, such as a low-stakes preference flag continually reset by a single owner. Document this explicitly as a **contract decision**, never calling it “lost-update prevention.”

For orders, payments, shipping addresses, permission changes, or multi-partner data, silent overwrites carry high consequences. Assess risks and choose explicit versioning, merging, or command designs.

## 15. Testing Matrix: Proving Both Detection and Zero Data Loss

Tests must verify **final values and postconditions**, not just HTTP statuses. Key scenarios:

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| C01 | One client GETs v7 then PUTs `If-Match v7` | Update succeeds, new ETag issued |
| C02 | A and B both GET v7; B saves first | B succeeds; A sending v7 gets `412`, does not overwrite B |
| C03 | A and B concurrently PUT with `If-Match v7` | Only one write succeeds conditionally; the other conflicts |
| C04 | A sends `PUT` without `If-Match` | `428`, no mutations |
| C05 | A sends weak `If-Match: W/"..."` | Fails strong comparison; not treated as valid version |
| C06 | `If-Match: *` on existing resource | Proves existence, not specific version; behaves per API policy |
| C07 | GET with current `If-None-Match` | May return `304` after authz; not an update conflict |
| C08 | A gets `412`, GETs v8, merges properly | Preserves B's change, applies A's intended change |
| C09 | A swaps header to v8 yet keeps v7 PUT body | Broken client; contract/client tests prevent overwrite |
| C10 | Two PATCHes edit **same field** from v7 | Conflict detected if contract requires versioning |
| C11 | Two PATCHes edit independent fields | Outcome matches published semantics, invariants preserved |
| C12 | Two workers read stock 10, each deducts 1 | After two valid operations stock is 8, no lost update to 9 |
| C13 | Deduct stock via atomic UPDATE, client retries on timeout | Business deduplication stops double deduction; atomicity alone is insufficient |
| C14 | Valid token without permission for shipment | Forbidden from writing or viewing sensitive version details |
| C15 | Knows another tenant's ETag and tries PUT | Rejected by authorization; ETag grants no access |
| C16 | Version matches yet shipment is DELIVERED | Rejected by state-transition policy, no write |
| C17 | Assignment changes between check and write | Write-point condition enforces current permissions |
| C18 | Client reads v7 from replica while primary is v8 | Conditional write with v7 rejected |
| C19 | A commits update, response lost, retries old If-Match | May get `412`; client reconciles, does not assume first failed |
| C20 | Two events v8 and v9 arrive out of order | Does not apply v8 to regress v9 against policy |
| C21 | When update fails with `412` | No false “updated” business events/notifications emitted |
| C22 | Same HTTP status yet wrong body `status` | Contract tests catch response bugs |
| C23 | Two requests update related fields | Validation on **final state** preserves invariants |
| C24 | ETag generation algorithm upgraded | Clients still use opaque validators without parsing/incrementing |

### 15.1. Gherkin Scenarios: Two Clients Holding the Same Stale Version

```gherkin
Feature: Protect shipments against lost updates

  Scenario: B updates phone before A saves address
    Given shipment SHP-9027 has ETag "shipment-9027-v7"
    And clients A and B both GET version v7
    When B PUTs new phone with If-Match v7
    Then B receives 200 and ETag v8
    When A PUTs v7 copy with new address and If-Match v7
    Then A receives 412 STALE_RESOURCE_VERSION
    And shipment retains the phone B just updated
    And A has not overwritten version v8

  Scenario: Unconditional update rejected
    Given API requires If-Match for PUT shipment
    When client sends PUT without If-Match
    Then API returns 428 IF_MATCH_REQUIRED
    And shipment remains unchanged

  Scenario: Two requests contend at the write boundary
    Given A and B both hold ETag v7
    When A and B simultaneously PUT with If-Match v7
    Then at most one write based on v7 succeeds
    And the final record never randomly mixes two stale bodies
    And the remaining request receives a conflict response per contract
```

### 15.2. You Must Force Concurrent Execution Schedules

A test running B after A finishes, and then having B GET v8, **never reproduces contention from the same base**. Tests must:

1. Seed the resource at version v7.
2. Have both clients read/store **v7 first**.
3. Dispatch both requests nearly simultaneously or use barriers to expose server races.
4. Assert only one write satisfying v7 is accepted.
5. Inspect DB, responses, audits/events, and final version.
6. Repeat with reversed write order and across multiple backend instances.

With real databases/ORMs, verify transaction isolation, unique/locking behavior, and how UPDATE reports affected row counts. Pure logic unit tests cannot prove **atomic check-and-write**.

## 16. Case Study Exercise: Two Channels Editing Partner Limits

A quota-management API receives:

```http
GET /v1/partners/PARTNER-17/limits HTTP/1.1
Host: integration.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
ETag: "limits-17-v12"
Content-Type: application/json

{
  "partnerId": "PARTNER-17",
  "dailyRequestLimit": 10000,
  "burstLimit": 100,
  "enabled": true
}
```

Operations team A wants to raise `dailyRequestLimit` to 12,000. Monitoring system B wants to lower `burstLimit` to 80 due to overload. Both read `v12` beforehand.

**Questions:**

1. Sketch the timeline when B sends a full-representation PUT first and A sends a full PUT later without preconditions. Which change can be lost?
2. If both A and B send `If-Match: "limits-17-v12"`, at which step must the server enforce the condition?
3. B saves successfully and gets ETag `v13`. A receives `412`. Should A change its header to v13 and resend its old body? Why?
4. Build a **base/local/remote** table to merge A's daily-limit increase with B's burst reduction without losing data.
5. If policy requires `burstLimit <= dailyRequestLimit`, what else must the merge verify?
6. If A's write succeeded yet the response was lost, does `412` on a retry prove A failed?
7. If another user knows ETag `v13` yet lacks quota-admin permissions, may they update?
8. If updates pass through a gateway and multiple backend instances, what prevents both instances from reading v12 as valid and both writing?
9. An event carrying version v12 arrives after v13 in a sync worker: should it be applied? When might the answer differ?
10. For an operation “increase limit by 500” instead of “set limit to 12,000,” what extra retry risk must be considered?

**Hints:** Full PUTs from stale snapshots lose the other party's edits; `If-Match`/compare-and-swap detects stale versions if executed atomically; merges require base/local/remote plus invariant checks; ETags are not credentials; “increase by 500” can run **twice** on retry, thus also needing idempotency.

## 17. Handoff Checklist for APIs with Concurrent Updates

1. **List all writers:** web forms, mobile, workers, batches, webhooks, partner APIs, admin tools, and internal services.
2. **Choose update semantics:** PUT replacement, PATCH partial update, or business commands; clarify what omitted fields mean.
3. **Identify conflicts to prevent:** same field, related fields, read–modify–write, stale events, ownership changes.
4. **Provide versions:** strong ETag or contractual version field; clarify which resource owns the version.
5. **Require preconditions when needed:** `If-Match` with `428` for missing preconditions and `412` for stale validators.
6. **Never rely on client-incremented versions:** the server is the authority for validators and state.
7. **Compare versions at the write point:** atomic UPDATE/transaction/locking, never “check then write freely.”
8. **Protect permissions and fields:** valid tokens, tenant, action, state transition, and field-level authz; ETags never substitute.
9. **Design conflict UX/API:** re-GET, base/local/remote, controlled merge, or user resolution.
10. **Distinguish retries:** a lost-response write differs from two competing intents; use lookup/idempotency where needed.
11. **Protect distributed flows:** event versions/sequences, replica lag, cross-service state, and multi-object invariants.
12. **Keep HTTP errors consistent:** 401/403/404, 409, 412, 428, and schema errors with machine-readable codes.
13. **Test real races:** two clients GET same version, send in parallel, check final data and side effects.
14. **Observability and audits:** log actor, resource, expectedVersion, actualVersion/decision safely with request ID; keep secrets/unneeded PII out of logs.
15. **Manage compatibility:** requiring `If-Match` from legacy clients is a contract change; plan SDK upgrades and communication.

## 18. Summary

**Lost updates** happen when a write based on stale data **silently overwrites another actor's changes** undetected. A common pattern is two clients both GETting a resource, each editing one part, and both PUTting the entire representation; the second write inadvertently restores old fields.

To prevent this, have clients carry the **read version**, verify **right at the write point**, and reject stale updates with a contractual response such as `412 Precondition Failed` when `If-Match` mismatches. Clients must then **re-read, compare base/local/remote, and resolve conflicts per business rules**, rather than swapping ETags to resend stale bodies. For retries after timeouts, separate **outcome reconciliation and idempotency mechanisms** are also required.

When an API clearly specifies **PUT/PATCH semantics, versioning, permissions, errors, and consistency levels**, two systems can update the same resource without silently erasing each other's work. That is a vital part of a reliable integration contract, safeguarding data integrity and API evolvability over time.
