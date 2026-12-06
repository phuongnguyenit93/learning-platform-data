# Returning Conflict Responses and Guiding Callers to Re-read or Merge Changes

## 1. Why Must an API Reply “Conflict” Instead of Silently Overwriting?

An order-management system is used concurrently by an admin portal, a warehouse app, and a delivery partner. Two staff members open order `ord-501` at the same time while the delivery note reads **“Morning delivery”**.

- **Client A** changes the note to **“Deliver after 3 PM”**.
- **Client B** changes the shipping address to a new address, or also edits the note to **“Call before delivery”**.
- If both submit the full order copy they originally read, the later request can **overwrite the earlier request's edit** without anyone noticing.

This phenomenon is called a **lost update**. Returning `200 OK` or `204 No Content` for every write does not prove every caller's intent was preserved.

Dangerous example when an API permits full replacement without checking versions:

~~~http
PUT /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "deliveryNote": "Deliver after 3 PM",
  "deliveryAddress": "Old address"
}
~~~

If B just updated the address while A is unaware and still submits the old address, B's new data disappears. **The bug is not invalid JSON syntax**, but two parties editing based on **different versions of state**.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. Therefore, update contracts must state explicitly: upon detecting a conflict, the server **must not silently overwrite**; the response must tell the client **what conflicted, where to re-read, how to preserve or merge changes, and when a new request may be sent**.

This lesson belongs to the **“Idempotency, Concurrency, and Consistency”** chapter, focusing on conflict responses and controlled recovery.

### After This Lesson, You Will Be Able To

1. Distinguish **version** conflicts, **business state** conflicts, and **validation** errors.
2. Use **ETag, If-Match**, and **optimistic concurrency control** to prevent lost updates.
3. Distinguish **409 Conflict**, **412 Precondition Failed**, and **428 Precondition Required**.
4. Design errors with stable codes guiding clients to **re-GET, compare, merge, or prompt the user**.
5. Understand **three-way merge**, handling **PUT, PATCH, JSON Patch, JSON Merge Patch**, and when auto-merging is forbidden.
6. Verify database atomicity, idempotency, retries, and security/tenant boundaries.
7. Build API contracts, client flows, test suites, and implementation checklists.

## 2. Core Model: Base, Ours, Theirs, and Resource Versions

To resolve conflicts, distinguish **three states**:

| Term | Meaning | In the example |
| --- | --- | --- |
| **Base** | Version the client read before starting edits | `v7`: note “Morning delivery” |
| **Ours** | Changes the client wants to apply atop base | A wants “Deliver after 3 PM” |
| **Theirs / Current** | Latest state accepted by the server | `v8`: B just changed address or note |

If **ours** and **theirs** alter **the same field in incompatible ways**, the system has a true conflict requiring resolution. If each side edits independent fields, a **safe merge** path may exist — yet business rules and cross-field constraints must still be checked.

### 2.1. Two Common Conflict Types

**Technical version conflict:** Client sends an edit based on ETag `v7` while the server is already at `v8`. The update precondition fails. This is the classic case for **HTTP 412** when using the `If-Match` precondition.

**Business conflict:** The order is `CANCELLED` yet the client requests `confirm`. Even if the client read the latest version, the state machine forbids the action. **HTTP 409** usually fits when an action conflicts with current state.

### 2.2. Never Use Client Timestamps as Version Proof

Two clients can have skewed clocks, rounded timestamps, or writes across multiple nodes. A field like `updatedAt` helps display and sync, yet if used to block lost updates, the server must define **precision, comparison rules, and atomic updates**.

A **server-controlled revision/version** or **strong ETag** is usually clearer for update preconditions. Never compare client-generated timestamp strings as authoritative global proof.

## 3. HTTP Codes: Do Not Call Every Update Error “Conflict”

| HTTP status | When appropriate | What the client should do |
| --- | --- | --- |
| **200 OK** | Operation succeeded and returns representation/result | Update local state from response |
| **204 No Content** | Operation succeeded, no body | Record success; use new metadata/version if provided |
| **400 Bad Request** | Request unparseable or invalid query syntax | Fix request |
| **401 Unauthorized** | Missing or invalid credentials | Handle valid credentials within bounds |
| **403 Forbidden** | Caller lacks permission for operation | Stop and handle permissions |
| **404 Not Found** | Resource does not exist or is undisclosed | Verify URI/permission scope |
| **409 Conflict** | Action contradicts current state or business invariants | Read state, revise intent, or request decision |
| **412 Precondition Failed** | Supplied HTTP precondition, such as `If-Match`, failed | Re-read version and merge per policy |
| **422 Unprocessable Content** | Syntactically valid content violating processing rules | Fix data/constraints |
| **428 Precondition Required** | Server requires an update precondition yet client sent none | GET first, include proper `If-Match` |
| **429 Too Many Requests** | Rate limit exceeded | Wait per policy, no blind retries |
| **503 Service Unavailable** | Service temporarily unavailable | Bounded retry if safe for side effects |

**There is no rule that every write race must return 409.** When the direct failure is a **failed HTTP precondition**, 412 describes it accurately. When request content is invalid, 422/400 fits better. When an action violates the state machine, 409 expresses the issue clearly.

### 3.1. Business Error Codes Are Still Essential

All `409`, yet:

- `ORDER_ALREADY_CANCELLED`: order was canceled.
- `ORDER_STATE_CONFLICT`: state forbids the action.
- `EXTERNAL_REFERENCE_ALREADY_USED`: reference ID already belongs to another entity.
- `OPERATION_IN_PROGRESS`: an identical task is already running per system rules.

These lead to **different recovery paths**. Clients must never have a single blanket branch `if status==409 then retry()`.

## 4. ETag: Version Identifier of a Representation

A common way to support optimistic concurrency over HTTP is having the server return **ETag** when clients read resources.

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v7"
Cache-Control: private, no-store

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Morning delivery",
  "deliveryAddress": "Address A"
}
~~~

ETag is an **entity tag issued by the server for the selected representation**. The value `"order-501-v7"` is an **illustrative opaque tag**: clients must not compute `v8`, slice strings, or substitute guessed IDs/versions for server-issued ETags.

### 4.1. Strong ETag vs. Weak ETag

Example:

~~~http
ETag: "order-501-v7"
~~~

is a **strong entity tag** syntactically because it lacks the `W/` prefix. Meanwhile:

~~~http
ETag: W/"order-501-v7"
~~~

is a **weak entity tag**.

**If-Match uses strong comparison**, so weak entity tags are unsuitable for guaranteeing exact matches on editable copies. If an API supports conditional updates via `If-Match`, return a **strong ETag** for the updatable representation per contract.

Do not treat ETags arbitrarily as raw DB version numbers: the server must ensure the tag reflects changes needing detection for the selected representation under HTTP semantics.

### 4.2. ETags Depend on Representation

ETags can vary when the server picks a different representation via content negotiation, encoding, or projections. Contracts must state **which URL/representation supplies the ETag for updates**, rather than assuming one ETag works safely across every resource variant.

For APIs with multiple response shapes, clearly define update-version attachment and avoid using ETags from unrelated representations.

### 4.3. ETag Is Not a Secret or Access Permission

Clients still must send credentials, and servers still enforce tenant, object-level, and field-level authorization. Holding a valid ETag **does not grant write access**. Never use ETags as “secret passwords” for objects.

## 5. If-Match: Update Only When State Has Not Changed

After reading `v7`, the client sends a conditional PATCH:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-501-v7"

{
  "deliveryNote": "Deliver after 3 PM"
}
~~~

If state still matches strong ETag `"order-501-v7"`, the server executes the operation and returns a new ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v8"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Deliver after 3 PM",
  "deliveryAddress": "Address A"
}
~~~

If another client updated the resource first, the precondition no longer matches:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Resource has changed",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED",
  "detail": "The version used for updating is no longer the current version.",
  "resource": "/v1/orders/ord-501"
}
~~~

**Meaning:** the server refuses to apply changes atop stale state when the precondition fails per HTTP rules. The narrow HTTP conditional-request exception where a server confirms an equivalent operation already succeeded earlier must be implemented faithfully, never used as an excuse to skip version checks.

### 5.1. Never “Fix” 412 by Swapping ETag While Keeping the Entire Old Body

Unsafe behavior:

~~~text
PATCH/PUT with If-Match: "v7" -> 412
GET -> receives ETag: "v8"
Re-PUT the entire old payload while swapping If-Match: "v8"
~~~

If PUT carries stale copies of other fields, the new request **overwrites edits the server just accepted at v8**. **Compare and merge data**, don't just refresh the header.

### 5.2. What Is `If-Match: *` For?

~~~http
If-Match: *
~~~

Per HTTP, this requires a matching current representation to exist before executing the method; **it does not require matching a specific version**. Thus `If-Match: *` helps when avoiding creating a new resource if none exists, yet **does not replace specific ETags for preventing lost updates**.

### 5.3. When Must `If-None-Match: *` Be Sent?

Another case is **creating at a deterministic URI only when no resource exists yet**:

~~~http
PUT /v1/orders/external-781 HTTP/1.1
Content-Type: application/json
If-None-Match: *

{
  "externalOrderId": "external-781",
  "status": "DRAFT"
}
~~~

If a matching representation already exists at that URI, the condition fails and the server returns **412 Precondition Failed**. This is **create-if-absent**, distinct from **update-if-unchanged** via `If-Match`.

## 6. Two-Client Progression: From v7 to v8 Conflict

Suppose A and B both read version `v7`.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant API as Orders API
    participant B as Client B
    A->>API: GET /orders/501
    API-->>A: 200 ETag "v7"
    B->>API: GET /orders/501
    API-->>B: 200 ETag "v7"
    B->>API: PATCH address + If-Match "v7"
    API-->>B: 200 ETag "v8"
    A->>API: PATCH deliveryNote + If-Match "v7"
    API-->>A: 412 RESOURCE_VERSION_CHANGED
    A->>API: GET /orders/501
    API-->>A: 200 ETag "v8"
    A->>A: Compare base, ours, theirs and decide
    A->>API: Merged PATCH + If-Match "v8"
    API-->>A: 200 ETag "v9"
~~~

**Key point:** A does not need to know who B is to detect that the version changed. A needs the server to guard writes **atomically with the version check**. Then A can resolve conflicts per field policy.

### 6.1. Why Not Use Last-Write-Wins for Everything?

If an API accepts later requests regardless of version, edits silently disappear. For **personal notes**, an organization might choose a relatively permissive policy. Yet for **shipping addresses, quantities, credit limits, payment statuses, or permissions**, last-write-wins causes real business damage.

Last-write-wins is an **intentional conflict policy**, not a safe default.

### 6.2. Version Checks Do Not Replace State Rules

Even after A GETs v8 and obtains the new ETag, if B **canceled the order**, a PATCH updating delivery details may still be rejected because canceled orders forbid edits. Then the server returns 409 per state-machine rules after the precondition passes.

## 7. 428 Precondition Required: Forcing Clients to Read Before Editing

An API protecting updates with version preconditions can **require `If-Match`** on PUT/PATCH/DELETE.

Request missing precondition:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json

{ "deliveryNote": "Deliver after 3 PM" }
~~~

Illustrative response:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-required",
  "title": "Missing update precondition",
  "status": 428,
  "code": "IF_MATCH_REQUIRED",
  "detail": "GET the resource, extract ETag, and resend update with If-Match."
}
~~~

**428 does not mean someone else necessarily edited the resource.** It only states **the request lacked the precondition** required by the server.

### 7.1. Caller Action on 428

1. GET the resource under current permissions.
2. Save the **proper representation's ETag** and base state.
3. Apply desired changes atop base.
4. Send the request with `If-Match`.
5. If 412 comes back, switch to the **re-read/merge flow** rather than disabling preconditions.

SDKs should surface `IF_MATCH_REQUIRED` to integrators unfamiliar with the rule rather than silently “fixing” it with `If-Match: *`.

## 8. 409 Conflict: Version May Be Valid, Yet Action Violates Business Rules

Example: a partner tries to confirm an already-canceled order:

~~~http
POST /v1/orders/ord-501/confirmations HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{ "confirmedBy": "partner-a" }
~~~

Server sees current state is `CANCELLED`. Response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Cannot confirm order",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Order is not in a state allowing confirmation.",
  "currentState": "CANCELLED",
  "allowedActions": []
}
~~~

`currentState` and `allowedActions` are **illustrative API-defined extensions**, returned only if the caller is permitted to view them. Waiting one second and re-POSTing will not make this succeed.

### 8.1. Common Types of 409

| Application code | Cause | Correct action |
| --- | --- | --- |
| `ORDER_STATE_CONFLICT` | Invalid transition | GET latest state, pick another action |
| `RESOURCE_ALREADY_EXISTS` | Business resource/key already taken | Reconcile existing entity, do not duplicate |
| `DUPLICATE_EXTERNAL_ID` | Source reference already belongs to another record | Check business ID and data |
| `INVENTORY_HOLD_CONFLICT` | Cannot reserve stock under current conditions | Read inventory/holds, revise intent |
| `OPERATION_IN_PROGRESS` | Same task is still executing per system rules | Poll operation/status URL, wait per contract |
| `TEMPORARY_RESOURCE_LOCK` | Temporary application-policy lock | Bounded wait if explicitly documented in contract |

**409 does not imply `retryable=true`.** For permanent state conflicts, blind retries waste traffic; for temporary locks, servers can document wait rules. Clients must branch on **error codes** and reliable state information.

## 9. Distinguishing 409, 412, and 422 with Three Questions

An update request can fail for several reasons. Ask conceptually in order:

1. **Was an HTTP precondition supplied and satisfied?** If not, **412** for precondition failure.
2. **Does the body pass schema/data constraints?** If not, **400/422** per contract.
3. **Is the action allowed under current business state?** If not, **409** when state conflict is the cause.

Actual middleware order still depends on **authentication, authorization, and HTTP precondition evaluation rules**; the list above is an **error classification guide**, not a rigid pipeline for every middleware stack.

| Request | Server state | Typical error |
| --- | --- | --- |
| `PATCH If-Match: "v7"` | Current ETag `"v8"` | **412** |
| `PATCH` missing `If-Match` when required | Any | **428** |
| `PATCH quantity=-2` | Value violates schema | **422** or 400 |
| `POST confirm` | Order `CANCELLED` | **409** |
| `GET /orders/unknown` | Missing/undisclosed | **404** |
| `PATCH` without tenant permissions | Outside permission scope | **403/404** per policy |

For concurrency errors, **status + stable error code + recovery action** helps far more than returning bare “Conflict”.

## 10. What Should Conflict Error Responses Provide So Clients Can Recover?

RFC 9457 **Problem Details for HTTP APIs** offers a standard error structure. Contracts can add recovery guidance metadata:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
Link: </v1/orders/ord-501>; rel="alternate"

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Version has changed",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED",
  "detail": "Data changed since your last read.",
  "resource": "/v1/orders/ord-501",
  "resolution": "REFETCH_AND_MERGE",
  "requestId": "req-901"
}
~~~

**Note:** `code`, `resource`, `resolution`, `requestId` are **API extension members**, not required fields of RFC 9457. The `Link` header is illustrative; if machines rely on link relations for recovery, document them explicitly. Sometimes `resource` or the requested URI suffices.

### 10.1. What to Provide

- Appropriate HTTP status.
- Stable `type` and `code` for programmatic branching.
- Human-readable `title`/`detail`, not strings clients must parse.
- URI reference to **re-GET** if the caller is authorized.
- Action hint: `REFETCH_AND_MERGE`, `RESOLVE_BUSINESS_STATE`, or `FIX_REQUEST`.
- `requestId` for incident tracing.
- Safe metadata about version or conflicting fields, only if genuinely needed.

### 10.2. What Not to Provide

- The full latest record if the caller's read permissions weren't checked.
- Secrets, internal notes, access tokens, other tenants' data, or stack traces.
- Internal keys/signatures or unnecessary idempotency-store internals.
- Guidance saying “swap ETag to this value and resend everything” without checking merges.
- Ambiguous `retryable=true` flags enticing clients to blindly retry side-effecting writes.

### 10.3. Should the Current ETag Be Returned Directly in Errors?

Some APIs return a revision or URI to assist re-reading. However, **ETags used for GET and representations must have consistent semantics**; the simplest, least ambiguous path is instructing clients to **re-GET**, receiving the representation and ETag together from the fresh response, and merging before updating.

If returning current version inside errors, explicitly state **whether it may be used in If-Match or is informational metadata only**, preventing clients from skipping reading fresh state.

## 11. What Should Clients Do Right After 412? Re-Read–Compare–Merge

A pragmatic flow:

~~~mermaid
flowchart TD
    A["Send edit with If-Match from base"] --> B{"HTTP response?"}
    B -->|"200/204"| S["Success, save new state/version"]
    B -->|"412"| C["GET current resource per permissions"]
    B -->|"428"| D["Fetch ETag and initialize update precondition"]
    D --> C
    B -->|"409"| E["Read error code and business state"]
    B -->|"400/422"| F["Fix input, do not retry raw request"]
    C --> G{"Compare base / ours / theirs"}
    G -->|"Independent and allowed by policy"| H["Build merged change"]
    G -->|"Same field or coupled invariants"| I["Prompt user decision/collaboration"]
    H --> J["Send new request with current If-Match"]
    J --> B
    E --> K["Cancel action, switch workflow, or reconcile"]
~~~

Simplified diagram. Real implementations need **bounded conflict-resolution loops**, deadlines, permission checks, and abort paths. Never let clients spin GET/PATCH infinitely on rapidly changing resources.

### 11.1. Detailed Steps

1. **Persist base and intent** when editing starts; don't keep only the new JSON.
2. Send request with `If-Match` or published precondition.
3. On success, update local state from response/metadata.
4. On **412**, do not treat as a transient network error. **GET** the latest copy for the URI/caller.
5. If GET returns **403/404**, stop: permissions or resource existence may have changed.
6. Diff **base → ours** to pinpoint fields the user intentionally modified.
7. Diff **base → theirs** to pinpoint fields modified on the server.
8. If non-conflicting and business invariants hold, construct a **merged** payload.
9. On real conflicts, let an authorized user choose **keep existing, apply new intent, edit manually, or cancel**.
10. Send the new request with the **new ETag** and inspect the response again.
11. If 412 occurs again, handle within bounded attempts; prompt reload or manual coordination.
12. Audit decisions safely without logging sensitive payloads.

### 11.2. Never Automatically Re-Apply Stale Intents

Suppose a user chose **cancel order**, yet after re-GETting the order is **SHIPPED**. You cannot simply rebase a cancel command onto the new ETag and resend; check the state machine and return/handoff policies.

**Refreshing state** is necessary to understand conflicts, not a license to replay every intent.

## 12. Three-Way Merge: Distinguishing Independent vs. Conflicting Fields

**Three-way merge** compares `base`, `ours`, and `theirs` to determine the desired outcome.

### 12.1. Example Where Two Sides Edit Independent Fields

Base `v7`:

~~~json
{
  "deliveryNote": "Morning delivery",
  "deliveryAddress": "Address A",
  "receiverPhone": "000-000-000"
}
~~~

Client A wants:

~~~json
{
  "deliveryNote": "Deliver after 3 PM",
  "deliveryAddress": "Address A",
  "receiverPhone": "000-000-000"
}
~~~

Server `v8` after B's edit:

~~~json
{
  "deliveryNote": "Morning delivery",
  "deliveryAddress": "Address B",
  "receiverPhone": "000-000-000"
}
~~~

Only when business rules permit combining independent edits may A prepare:

~~~json
{
  "deliveryNote": "Deliver after 3 PM",
  "deliveryAddress": "Address B",
  "receiverPhone": "000-000-000"
}
~~~

and submit with **`If-Match` for v8**, not v7. With PATCH, A can send only `deliveryNote` after verifying current state; with full-replacement PUT, A must send the **entire merged object**.

### 12.2. Field-Level Decision Table

| Base | Ours | Theirs | Suggested handling |
| --- | --- | --- | --- |
| `A` | `A` | `B` | A didn't change field; keep `B` |
| `A` | `B` | `A` | Only ours changed; `B` may apply |
| `A` | `B` | `B` | Both set `B`; usually no conflict |
| `A` | `B` | `C` | Two distinct intents; must resolve |
| `A` | *deleted field* | `B` | Delete vs. update, usually needs resolution |
| `A` | `B` | *deleted field* | Update vs. delete, usually needs resolution |

These are **data-merge heuristics**. Correctness still depends on whether fields represent money, statuses, permissions, lists, timestamps, or descriptions. Even “disjoint field names” can conflict if coupled by business rules.

### 12.3. Same-Field Conflicts

If base note is `"Morning"`, A changes to `"Evening"`, and B changes to `"Call 30 mins ahead"`, there is no single automatic winner. Options:

- Keep B's current value.
- User confirms overwriting with A's value **after seeing B's edit**.
- User edits a combined note manually.
- Cancel and coordinate between both parties.

**Do not use request arrival time as the sole priority rule** for decisions affecting recipients and operations.

## 13. Not All Data Types Merge the Same Way

### 13.1. Freeform Strings

Notes or descriptions can be **merged manually** or via specialized algorithms if scoped appropriately; blindly concatenating two strings can corrupt meaning.

### 13.2. Lists and Ordering

Suppose two clients edit an order's `items`. A deletes SKU X while B raises SKU X's quantity. “Index-based array merging” easily breaks if items were added, removed, or reordered.

Identify elements by **SKU/lineItemId**, analyze edit intent, and re-verify totals, stock, taxes, and order constraints.

### 13.3. Quantities and Additive Edits

Two requests sending `quantity = 8` from base `quantity = 5` do not mean the true total is 16 or 11. Distinguish:

- **Set:** assign absolute value 8.
- **Increment:** add 3 relative to base time.
- **Reserve:** decrement availability atomically if sufficient stock exists.

For counters not needing human review, servers may offer atomic **increment** operations; clients must never turn PUT into an implied increment by guessing.

### 13.4. Statuses and Money

Fields like `status=PAID`, `refundAmount`, `availableStock`, and `creditLimit` carry **business invariants**. Even when two users edit different fields, the combined state may be invalid.

**Auto-merge only fields explicitly permitted by contract**, after re-validating the resulting resource.

## 14. PUT and PATCH: Both Need Conflict Control, Yet Differ in Semantics

| Operation | Contractual meaning | Risk with stale data |
| --- | --- | --- |
| **PUT** | Create/replace state at URI per API semantics | Stale full representation overwrites multiple new fields |
| **PATCH** | Apply delta per patch media type | May overwrite a field edited by someone else or break invariants |
| **POST action** | Execute business command, e.g., confirm/cancel | May repeat side effects or make invalid state transitions |
| **DELETE** | Delete resource | May delete changed resource / contract requires precondition |

**PATCH does not automatically solve concurrency.** Sending one field shrinks overwrite scope, yet two clients can still edit the **same field** or introduce conflicting cross-field changes.

### 14.1. JSON Merge Patch per RFC 7386

Request using `application/merge-patch+json`:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v8"

{
  "deliveryNote": "Deliver after 3 PM"
}
~~~

In JSON Merge Patch, absent fields typically mean **leave unchanged**. A `null` value inside a patch object means **delete the member** per the Merge Patch algorithm, not simply storing business data as JSON null.

Example:

~~~json
{
  "deliveryNote": null
}
~~~

can mean **removing the `deliveryNote` field**, depending on schema/API handling. If domains distinguish “remove field” from “real null value,” Merge Patch has trade-offs to weigh.

**Arrays in Merge Patch do not merge element-wise**: an array in the patch replaces the entire target array. Exercise extra care when updating items or tags.

### 14.2. JSON Patch per RFC 6902

JSON Patch specifies an explicit list of operations:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-501-v8"

[
  {
    "op": "test",
    "path": "/deliveryNote",
    "value": "Morning delivery"
  },
  {
    "op": "replace",
    "path": "/deliveryNote",
    "value": "Deliver after 3 PM"
  }
]
~~~

`test` lets the client assert **the value at a JSON Pointer equals an expected value** before replacing. However:

- `test` verifies only the stated path/value, not replacing resource-wide version control if required by domain rules.
- `If-Match` remains valuable for whole-resource consistency.
- If `test` fails, the exact status must follow API semantics (e.g., 409 or 422 depending on context); **do not assume 412 when no HTTP precondition failed**.
- HTTP PATCH must apply changes **atomically as one unit**, never exposing partially applied updates.

### 14.3. JSON Pointers and Arrays

A path `/items/0/quantity` ties to an **array index**, which shifts if someone inserts or deletes items. For complex domains, an item-ID endpoint or explicit operation can be safer:

~~~http
PATCH /v1/orders/ord_501/items/item-7 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "item-7-v3"

{ "quantity": 2 }
~~~

This is an **illustrative endpoint**, suitable only when items have independent lifecycles and versions by design. Never invent sub-endpoints if resources lack independent semantics.

## 15. Auto-Merge: Prerequisites Before Allowing It

An SDK attempting to auto-merge disjoint fields might work like this:

~~~text
base    = localSnapshotAtEditStart
ours    = applyUserIntention(base)
theirs  = GET(currentResource)
changesOurs   = diff(base, ours)
changesTheirs = diff(base, theirs)

if overlaps(changesOurs, changesTheirs):
    requireConflictResolution()
else if violatesBusinessInvariant(theirs + changesOurs):
    requireConflictResolution()
else if fieldMergePolicyAllows(changesOurs):
    merged = applyChanges(theirs, changesOurs)
    PATCH/PUT merged with If-Match = currentETag
else:
    requireConflictResolution()
~~~

This is **pseudocode**, not a universal algorithm for arbitrary JSON. Changing `discountCode` may force `totalAmount` recalculation despite touching different fields; changing `address` may invalidate `shippingMethod`.

### 15.1. When Can Auto-Merge Be Considered?

Consider auto-merge only if:

- Both sides share a known base.
- Modified fields are **semantically independent**, not just differently named.
- No sensitive permissions, payments, quantities, or state transitions are involved.
- The merge algorithm is **published and tested**.
- The server still verifies versions and all invariants at commit time.
- Retry loops are bounded if subsequent conflicts arise.

### 15.2. When Should You Stop and Ask the User?

- Both parties changed the same field differently.
- One deleted while the other modified the same data.
- Ordered lists or computed values are affected.
- Resource/tenant/permission ownership changed.
- State transitioned past an irreversible business step.
- Financial, shipping, or legal impacts require approval.

A helpful message states **which fields changed** and presents clear choices; never show raw “Conflict 409” to end users.

## 16. The Server Must Check Versions and Write Atomically

If a server does:

~~~text
1. Read current version.
2. Observe version matches.
3. Another request updates.
4. First request overwrites newer state.
~~~

then despite checking the version, the system suffers a **time-of-check to time-of-use race (TOCTOU)**.

### 16.1. Conditional Database Updates

SQL example:

~~~sql
UPDATE orders
SET delivery_note = :newNote,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
~~~

The server must inspect the **affected row count**. If exactly one row updated, the operation won the write-time check. If 0 rows, possible reasons include:

- ID does not exist.
- Caller lacks permissions in that tenant.
- Version no longer matches.
- Record violates another business predicate.

Classify per policy **without leaking unauthorized resources**. Never assume every 0-row update is 412 before checking preconditions and context.

### 16.2. Multi-Table Updates

Changing an address, recalculating shipping fees, and writing an audit entry may span multiple tables or services. Design transactions/coordination to avoid partial writes returning 200 when only half persisted.

Within one database, transactions and constraints protect multiple invariants. Across services, sagas, outboxes, idempotent retries, and reconciliation may be required. **ETag itself never provides cross-system atomicity.**

### 16.3. Disconnecting After Commit

The server may commit `v8` while the response drops. The client hits a timeout without knowing whether the operation succeeded. This **is not a 412/409** because no HTTP response arrived; instead:

1. Query resource or operation status.
2. Compare current state against the sent **intent**.
3. Use idempotency or version policies to avoid unintended duplicate side effects.
4. If inconclusive, mark **needs reconciliation** rather than assuming failure.

## 17. Idempotency Differs from Concurrency Control

**Idempotency** asks: does resending **the same intent** create additional side effects?

**Optimistic concurrency** asks: did anyone change state between my read and my write?

The two concepts complement yet **do not replace each other**.

| Mechanism | Primary protection | What it does not solve |
| --- | --- | --- |
| `If-Match` + ETag | Blocks updates on changed representations | Does not stop side-effecting POSTs from repeating |
| `Idempotency-Key` | Stops repeating one business intent on contractual retry | Does not automatically detect two clients editing different fields |
| Database unique constraint | Prevents duplicate identifier values per rule | Does not explain how to merge edits |
| Transaction/CAS | Executes conditions and updates atomically | Does not pick business policy on conflicts |
| Business state machine | Permits only valid state transitions | Does not prevent races unless executed atomically |

### 17.1. Same Key, Same Intent

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: create-order-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-1", "quantity": 2 }]
}
~~~

If the response is lost and the client resends **same key, same payload per policy**, the server returns the processed intent's outcome without creating a second order.

### 17.2. Same Key, Different Payload

If the client reuses `Idempotency-Key: create-order-781` while changing `quantity` from 2 to 5, many APIs return **409 Conflict** or another contractual error. That is an **intent vs. idempotency-key conflict**, not an ETag version mismatch.

Illustrative error:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/idempotency-key-conflict",
  "title": "Idempotency key already used for a different request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
~~~

Contracts must define **key scope, retention duration, payload comparison, concurrent handling, and result replay**. Never use keys merely to “erase” state conflicts.

## 18. Retries: Conflicts Are Not Temporary Overload

Clients may retry transient errors like `503` or `429` after appropriate waits. However:

- **412:** must re-read state/merge; retrying with the same stale `If-Match` keeps failing.
- **409 state conflict:** fix workflow, do not blindly resend.
- **428:** supply the required update precondition.
- **422:** fix input data.
- **Timeout with no response:** outcome unknown; inspect side effects.
- **503/429:** wait/backoff and retry **only if safe for the operation**.

### 18.1. Retry-After Is Not a Universal 409 Tool

`Retry-After` normally accompanies server wait requests like 503 or 429. A specific API might publish wait times for a **temporary lock**, yet **never assume every 409 implies `Retry-After`** or “waiting N seconds fixes it.”

### 18.2. Bounded Retries and Deadlines

Even valid auto-merges can hit repeated 412s when multiple parties edit concurrently. Enforce limits:

~~~text
maxAutomaticConflictResolutions = 2
overallDeadline = 10 seconds

on 412:
    if automaticAttempts >= maxAutomaticConflictResolutions:
        stopAndAskForDecision()
    else:
        refetchAndEvaluateMerge()
~~~

Numbers are illustrative. **Avoid infinite GET/PATCH loops** on hot resources; application locks or alternative editing workflows may be needed.

## 19. Conflict Responses for Asynchronous Operations and In-Progress States

Not every action finishes in a single request. For instance, `POST /v1/orders/ord-501/confirmations` starts a long confirmation operation.

If accepted for processing:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "RUNNING"
}
~~~

Client queries:

~~~http
GET /v1/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Another confirm request arriving for the same order while the first runs can be handled via idempotency, returning the running operation status or **409 `OPERATION_IN_PROGRESS`**, per contract.

**Never tell clients to re-POST confirm just because 202 is not SUCCESS.** 202 means accepted for processing, not failure. Separate **status polling** from **operation-creation retries**.

## 20. Conflict Details: What to Return That Helps Without Leaking Data?

Multi-tenant APIs must offer recovery guidance **without exposing unauthorized records**.

### 20.1. Minimum Rules

- Only include `currentState` or `conflictingFields` when the caller **has permission to read them**.
- Never let ETags or revisions become existence probes for unauthorized resources.
- Re-GETting the latest copy must still verify tokens, tenant, object-level, and field-level authorization.
- Keep error codes stable; `detail` must not echo full old/new payloads.
- Avoid disclosing who edited earlier unless business requires it.
- Use `Cache-Control` appropriate for personal data; never let shared caches mix tenants.
- Audits record **actor, action, resource reference, version, outcome** at permitted levels, never logging raw secrets or sensitive payloads.

### 20.2. “Low-Disclosure” Responses Can Still Aid Recovery

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Action cannot be performed in current state",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "resolution": "REFETCH_RESOURCE",
  "requestId": "req-902"
}
~~~

Authorized users can re-GET for details. Unauthorized callers need not receive copies of other tenants' data in error responses.

## 21. OpenAPI 3.1: Documenting Preconditions and Conflict Errors

Abbreviated example for PATCHing delivery notes:

~~~yaml
openapi: 3.1.0
info:
  title: Order Update API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      summary: Read order with ETag
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Current state of the order
          headers:
            ETag:
              description: Strong ETag for conditional updates
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        "404":
          description: Resource not found or undisclosed
    patch:
      summary: Conditional update to prevent lost updates
      description: >
        Client GETs first, saves base/ETag, sends If-Match with strong ETag.
        On 412, must re-GET and merge changes per policy rather than
        swapping ETag and resending the stale payload.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: If-Match
          in: header
          required: true
          description: Strong ETag obtained from current resource GET
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                deliveryNote:
                  type: string
                  maxLength: 500
                deliveryAddress:
                  type: string
      responses:
        "200":
          description: Update succeeded
          headers:
            ETag:
              description: Strong ETag after update
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        "409":
          description: Business state conflict
        "412":
          description: If-Match no longer matches
        "428":
          description: Missing required precondition
        "422":
          description: Invalid update content
components:
  schemas:
    Order:
      type: object
      required: [id, status, deliveryNote, deliveryAddress]
      properties:
        id:
          type: string
        status:
          type: string
        deliveryNote:
          type: string
        deliveryAddress:
          type: string
~~~

This is **pedagogical OpenAPI**, omitting security schemes, Problem Details schemas, and full update rules. Specifically, supporting **field deletion via null** in Merge Patch requires explicit schema and domain definition; this example only describes string updates, not deletion.

### 21.1. Documentation Must Go Beyond Headers

- How to GET the ETag of the right representation.
- Supported PATCH media types.
- Whether `If-Match` is required for DELETE/PUT/PATCH.
- How 409 vs. 412/428/422 are distinguished.
- Which fields auto-merge and which require confirmation.
- Whether `conflictingFields`, `currentVersion`, or read links appear.
- Whether an operation-status endpoint exists for in-progress tasks.
- Whether versions/ETags are affected by hidden-field edits or background updates.
- Security/tenant rules and rate/concurrency limits on concurrent writes.

## 22. Running Scenario: A Edits Note, B Edits Address, C Cancels Order

Suppose three systems act concurrently on `ord-501`.

### 22.1. Initial State

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v7"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Morning delivery",
  "deliveryAddress": "Address A"
}
~~~

A wants to edit note; B wants to edit address; C is authorized to cancel when conditions hold.

### 22.2. B Updates First

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v7"

{ "deliveryAddress": "Address B" }
~~~

Server writes `v8`. A still holds base v7 and gets 412 when sending note with `If-Match: "order-501-v7"`.

### 22.3. A Re-GETs and Merges

A GETs `status=READY`, `deliveryAddress="Address B"`, `deliveryNote` still `"Morning delivery"`, ETag `v8`. The client sees **A only edited note** while B only edited address; both fields are mergeable per policy.

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v8"

{ "deliveryNote": "Deliver after 3 PM" }
~~~

If accepted, version becomes `v9`, preserving both the new note and address.

### 22.4. C Cancels the Order Afterward

Client C invokes the authorized cancel operation; the server writes `status=CANCELLED`, version `v10`. A still has a screen from v9 and tries editing the note again.

- If A sends `If-Match: "v9"`, the server returns **412** because the version changed.
- A re-reads and sees the order is `CANCELLED`.
- Since policy forbids editing notes after cancellation, A **does not auto-merge**, even though it's one field.
- If A attempts the edit against v10, the server rejects with **409** per state-machine rules.
- The UI explains “Order canceled, delivery note cannot be edited” instead of “Try again later.”

This shows **version conflicts and business conflicts occurring sequentially yet remaining distinct**.

### 22.5. If A Misses the Success Response

If writing note v9 committed yet the connection dropped, A must **GET and reconcile** before deciding to resend; never blindly spawn a new operation causing duplicate side effects like sending delivery alerts twice.

## 23. Integration and Concurrency Testing

| Test case | Expected result |
| --- | --- |
| GET existing authorized resource | 200 + matching strong ETag |
| PATCH with current ETag | 200/204 and accurate state |
| Two clients both use ETag v7; one writes first | Second gets 412 |
| PATCH missing If-Match in required API | 428 with stable error code |
| PATCH with weak ETag failing strong comparison | Rejected under mismatched condition |
| PATCH with `If-Match: *` | Existence semantics, never pretends to block lost updates |
| PUT create-if-absent with `If-None-Match: *` when URI exists | 412, no overwrite |
| PUT full old body after only refreshing ETag | Tests detect lost-update hazard |
| GET after 412 | Obtains new version if caller still has permission |
| A/B edit two independent fields | Merges when policy allows and invariants hold |
| A/B edit same field differently | Does not auto-merge without explicit rule |
| A deletes, B edits same field | Prompts conflict resolution |
| JSON Merge Patch sets null | Verifies member deletion semantics per contract |
| JSON Merge Patch with arrays | Does not mistake for element-wise merge |
| JSON Patch `test` fails | Does not half-apply patch; errors per contract |
| Update item by index after reorder | Does not edit wrong item |
| Transition from CANCELLED to CONFIRMED against rules | 409 |
| Negative quantity or invalid field | 400/422 per policy, never treated as 409 |
| Wrong tenant or no read permission on current | 403/404; error leaks no unauthorized state |
| Two concurrent requests check version | Only one write wins CAS per DB transaction |
| Multi-table update fails partway | Never leaves half-state / false 200 |
| Timeout after commit | GET/reconcile, never assume failed |
| Retry same idempotency key + payload | Never duplicates business effect |
| Same key, different payload | Conflict error per policy |
| Client receives 409 operation in progress | Polls operation status, never arbitrarily creates new operation |
| Repeated 412s on hot resource | Caps auto-merge loop and prompts decision |
| Version in errors when unauthorized | Never leaks unauthorized content |
| Error response includes requestId | Traceable without leaking payload |
| Cache returns stale or cross-tenant copy | Never used to authorize improper writes |
| Multiple SDKs/languages executing | All respect If-Match, 409/412/428, and schemas |

**Testing two concurrent requests matters more than sequential calls.** Use synthetic test environments/data and inspect final state and affected row counts, not status codes alone.

## 24. Observability: Distinguishing Normal Contention from System Outages

A multi-editor system normally produces **some 412s**, not necessarily indicating infrastructure failure. However, high or sustained 412 spikes point to poor update design, UIs holding stale snapshots too long, or missing coordination.

### 24.1. Useful Metrics

| Metric | Meaning |
| --- | --- |
| 409 by error code/operation | State conflicts vs. duplicate business identifiers? |
| 412 by resource type/endpoint | Rate of stale updates / contention |
| 428 | Clients not complying with precondition contract |
| Auto-merge rounds and success rate | Is the merge strategy effective? |
| Time from GET base to PATCH | Are UIs/SDKs holding snapshots too long? |
| Requests failing with affected rows = 0 | Check concurrency/tenant logic |
| Lost updates caught in tests | Protection against regressions |
| Post-write timeouts and reconciliation jobs | Track `UNKNOWN OUTCOME` |
| Idempotency key conflicts | Improper key reuse or abnormal retries |

### 24.2. Safe Logging

Record safely:

~~~json
{
  "event": "order.update.conflict",
  "requestId": "req-901",
  "routeTemplate": "/v1/orders/{orderId}",
  "httpStatus": 412,
  "errorCode": "RESOURCE_VERSION_CHANGED",
  "operation": "PATCH",
  "conflictCategory": "stale-version"
}
~~~

Never log raw tokens, addresses, note texts, or full records merely to investigate conflicts. For change audits, use an access-controlled, retention-bounded, properly correlated audit store.

### 24.3. Do Not Alert Blindly on Every 412

Distinguish **legitimate user edit collisions** from **bugs**, such as every request sending an outdated ETag after a bad deployment. Trigger alerts on ratios, endpoints, sudden spikes, and user impact.

## 25. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| “409 means retry in one second.” | Many 409s need workflow fixes or state reads, never resolving automatically |
| “412 and 409 are the same.” | 412 signals failed HTTP preconditions; 409 usually signals state conflicts |
| “428 means the server crashed.” | 428 asks the client to supply a required precondition |
| “Having a valid ETag proves user permission.” | ETags never replace authentication/authorization |
| “ETag is always a version integer the client can increment.” | ETags are opaque server-issued validators for representations |
| “A weak ETag suffices for If-Match against lost updates.” | If-Match uses strong comparison |
| “If-Match: * stops overwrites.” | It checks existence only, not specific versions |
| “Swapping If-Match to the new version resolves conflicts.” | You must still re-read and merge payloads properly |
| “PATCH never causes lost updates.” | Two clients can still edit the same field or violate invariants |
| “PUT is idempotent so retries are always safe.” | Without preconditions, retries can overwrite newer edits |
| “Merging two different fields is always valid.” | Cross-field business constraints may exist |
| “Last-write-wins is always easiest and right.” | It silently loses intents, money, stock, or permissions |
| “JSON Merge Patch null always sets a field to JSON null.” | In Merge Patch, null deletes the member |
| “JSON Patch test replaces all version checks.” | `test` checks only explicitly listed paths/values |
| “Timeout always means uncommitted.” | Server may have committed while the response was lost |
| “Idempotency keys solve all concurrent edit conflicts.” | They prevent duplicate intents, not merging two different intents |
| “409 responses should return the entire latest record.” | Must guard permissions/tenants and sensitive data |
| “Every conflict can be auto-resolved in an SDK.” | Many require user decisions or business rules |
| “SELECT version then UPDATE is atomic.” | Races occur unless version is bound into update/transaction |
| “Two clients getting 200 proves zero lost updates.” | Verify final state and preconditions |

## 26. Self-Check Questions

**Q1.** A client GETs an order with ETag `"v7"`, PATCHes with `If-Match: "v7"`, and gets 412. Should it replace `"v7"` with `"v8"` and resend the old full PUT body?

**Answer:** No. GET the latest copy, compare base/ours/theirs, build a merged payload, and resend with the new ETag only if business rules allow.

**Q2.** PATCH arrives without `If-Match` on an API requiring conditional updates. Which status fits?

**Answer:** **428 Precondition Required**, instructing the client to read the resource and resend with the proper precondition.

**Q3.** An order is `CANCELLED`, and the client sends `confirm`. Should this necessarily be 412?

**Answer:** No. When the state machine forbids the transition, **409 Conflict** fits better; 412 is for failed HTTP preconditions.

**Q4.** A edits `note`, B edits `address`. Can they auto-merge?

**Answer:** Possibly, if the changes are **semantically independent**, preserve invariants, and the server writes with the new version/precondition. Never auto-merge solely because field names differ.

**Q5.** How does `If-Match: *` differ from `If-Match: "v7"`?

**Answer:** `*` checks whether any matching representation exists; a specific ETag binds to a specific selected-representation version, suited to detecting concurrent updates.

**Q6.** Does JSON Merge Patch `{"deliveryNote": null}` always mean setting `deliveryNote` to JSON null?

**Answer:** No. In Merge Patch, null in a patch object indicates **deleting the member**; choose an appropriate patch format/contract if real null values are needed.

**Q7.** If the server receives two same-version requests, is checking version with SELECT before UPDATE enough?

**Answer:** No. Atomic CAS/conditional update or suitable transactions/locks are required to prevent TOCTOU races.

**Q8.** The same idempotency key is sent with a different body, and the server returns 409. Is that an ETag error?

**Answer:** No. That is an **idempotency intent conflict** per contract, distinct from a version precondition mismatch.

**Q9.** A client hits a timeout after PATCH. Can it conclude the update failed?

**Answer:** No. The server may have committed and lost the response; re-read/reconcile before deciding to resend.

**Q10.** A user can edit orders yet lacks permission to read internal notes. Can 409 return the entire current record for merging?

**Answer:** No. Errors and GETs must both enforce object/field authorization; disclose only permitted data, escalating to authorized users if needed.

## 27. Conflict and Recovery API Design Checklist

- [ ] Distinguished **version conflicts**, **business state conflicts**, **validation errors**, and **unknown outcomes**.
- [ ] Editable resource GETs return **strong ETags** or explicit version mechanisms.
- [ ] API specifies which **PUT/PATCH/DELETE** operations require `If-Match`.
- [ ] Missing preconditions return **428** when mandated by policy.
- [ ] Mismatched preconditions return **412**, never silently overwriting.
- [ ] Roles of `If-Match: *` and `If-None-Match: *` are clearly understood.
- [ ] Error responses use **Problem Details**, stable error codes, and recovery hints.
- [ ] 409 state conflicts carry clear business codes and are not treated as retryable by default.
- [ ] 422/400 for invalid input are kept separate from 409.
- [ ] Clients persist **base snapshot, edit intent, and ETag** to support three-way merges.
- [ ] After 412, clients **re-GET**, verify permissions and fresh state before rebasing.
- [ ] Auto-merge applies only to fields/operations **explicitly permitted by policy**.
- [ ] Money, stock, statuses, permissions, and cross-field constraints are never blindly auto-merged.
- [ ] Conflict presentation/resolution UX exists when two intents clash.
- [ ] JSON Merge Patch / JSON Patch are processed strictly per media type and semantics.
- [ ] Full-replacement PUTs never drop newer server fields.
- [ ] Conditional updates execute **atomically** in DB/transactions.
- [ ] Cross-service side effects have appropriate coordination, idempotency, and reconciliation.
- [ ] Retries enforce deadlines, attempt limits, and **never overwrite with stale payloads**.
- [ ] Idempotency keys are defined separately from versions/ETags.
- [ ] Timeouts after commit are modeled as **unknown outcomes**, never assumed FAILED.
- [ ] Resource/field/tenant authorization applies on both re-GETs and error responses.
- [ ] Never logs raw tokens, sensitive payloads, or full records inside error telemetry.
- [ ] OpenAPI and SDKs align on `409`, `412`, `428`, ETag, If-Match, and patch formats.
- [ ] Tests cover **two concurrent requests**, same-field conflicts, independent fields, and state transitions.
- [ ] Monitors conflict rates, auto-merges, `requestId`s, and user impact.
- [ ] Version/merge/error-code policy changes are treated as **contract changes**.

## 28. Takeaway

**Conflicts are not errors to “retry until they succeed.”** They signal that **the state a client relied on is no longer current** or **the action contradicts business state**. With HTTP preconditions, `If-Match` and strong ETags help servers detect lost updates; **412** means a precondition failed, **428** means a required precondition was omitted, and **409** typically reflects business state or identifier conflicts.

A well-behaved client knows to **re-read state**, compare **base–ours–theirs**, determine whether **auto-merging is safe or user input is needed**, and submit a **new request with the fresh version** only while preconditions and rules hold. PATCH does not eliminate all conflicts; PUT must not clobber newer data merely after refreshing an ETag; idempotency does not replace concurrency control.

In integration API contracts, specify **statuses, error codes, preconditions, ETags, patch semantics, business invariants, recovery flows, data permissions, and concurrency tests**. That turns conflicts from unpredictable failures into clear, safe, and reliable workflows.

**Guiding References:** RFC 9110 (*HTTP Semantics*, conditional requests, ETag, If-Match, and statuses 409/412); RFC 6585 (*Additional HTTP Status Codes*, 428); RFC 5789 (*PATCH Method for HTTP*); RFC 6902 (*JSON Patch*); RFC 7386 (*JSON Merge Patch*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. URIs, extension fields, versions, merge policies, and business operations here are pedagogical examples; confirm against real contracts and systems before implementation.
