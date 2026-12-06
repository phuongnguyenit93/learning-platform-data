# PUT with Create-or-Replace Semantics at a Defined URI

## 1. What Is PUT, and Why Does the Target URI Matter?

A partner system needs to sync store profile information to an integration service. The partner already has a stable store code `store-hcm-01` and wants the server to know, on every data submission, **the exact resource** to create or update:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "District 1 Store",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

The **PUT** method in HTTP means: the client requests **creating or replacing the state of the target resource** with the state described in the enclosed representation, within the constraints the server applies to that resource. The key point is that **the target URI is identified in the request**: `/v1/stores/store-hcm-01`.

PUT differs from a typical `POST /v1/stores` request in that with POST, the client sends data to a **collection/processing endpoint** and the server decides how to interpret it, usually assigning the URI for a new resource itself. With PUT, the caller directs the request to **a specific target resource**.

This is useful when two systems already share a **stable business identifier**, need to resend the same data after a network error, or want to ensure that a sync operation does not create extra records merely from being re-executed.

**Remember, however:** a client-specified URI does not mean the server is forced to allow resource creation there. Creation, replacement, access control, data validation, and state transitions must all be specified in the **API contract**.

In the **INTEGRATION_API_FUNDAMENTALS** module, PUT is an important example of designing APIs as a **communication contract between systems**: method, target URI, request body, HTTP codes, errors, security, reliability, and compatibility together define what an integrator can rely on.

## 2. Three Components to Read Together: Method, Target URI, Representation

Consider the request:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "name": "District 1 Store",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

| Component | Role | What Needs Agreement |
| --- | --- | --- |
| **PUT** | Requests target resource state be created/replaced per representation | Allow creation when absent, or replacement only? |
| **`/v1/stores/store-hcm-01`** | Identifies the resource acted upon by the request | Who issues `store-hcm-01`, and in what scope is it unique? |
| **`Content-Type: application/json`** | Indicates the body's media type | Which media types and schemas does the server support? |
| **JSON body** | Proposed representation to establish target state | Which fields are required, server-managed, immutable, and subject to business constraints? |
| **`Authorization`** | Caller's authentication credentials | Does the caller have permission to create/replace that specific store? |

HTTP defines the **general semantics** of PUT; **domain schemas and business rules** determine how state is interpreted. For example, the server can reject a client changing `storeId` or `createdAt` because they are immutable or server-managed fields. Do not deduce that every field can be changed simply because the endpoint uses PUT.

### 2.1. The URI identifies a resource, not a command

The two patterns below describe different intents:

~~~text
PUT  /v1/stores/store-hcm-01
POST /v1/stores
~~~

- PUT targets **the identified store `store-hcm-01`**, intending to create/replace this resource's state.
- POST targets **the store collection**; the server processes the body per the collection resource's published semantics, usually creating a new store and assigning an ID.

A path like `PUT /v1/stores/store-hcm-01/activate` can be implemented, but easily makes semantics ambiguous if it is really "invoking an activate command" rather than replacing a resource's state. For state actions, consider an appropriate resource model, using PATCH or POST when the contract is effectively an action rather than forcing every operation into PUT.

### 2.2. PUT affects the target resource, not automatically every related resource

Store `store-hcm-01` may have shipping addresses, managers, orders, and change history. PUT replaces **the state of the target resource according to the published representation and schema**, which does not mean the server must delete all orders or related data omitted from the body.

Which relationships are part of the replaceable representation, which fields are server-managed, and which require separate operations must be documented. This is the boundary between **HTTP semantics** and **application domain semantics**.

## 3. Creating a New Resource with PUT at a Known URI

When the target URI does not yet have a current representation and the server **permits creation at that URI**, successful PUT processing creates the resource and responds **201 Created**.

Example of a hypothetical integration project allowing partners to identify warehouses by `externalWarehouseId`:

~~~http
PUT /v1/warehouses/wh-partner-a-001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "South Warehouse",
  "region": "SOUTH",
  "enabled": true
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /v1/warehouses/wh-partner-a-001
Content-Type: application/json

{
  "id": "wh-partner-a-001",
  "name": "South Warehouse",
  "region": "SOUTH",
  "enabled": true
}
~~~

**Points to observe:**

1. `wh-partner-a-001` is chosen by the client per the contract; the server does not generate a different target URI and ignore the PUT URI.
2. **201 Created** reflects the creation of the target resource.
3. `Location` in the example announces the new resource URI; if used, it must point accurately and not expose unauthorized data.
4. A resource not existing yet **does not compel every server to allow PUT creation**. An API may only support replacing pre-provisioned resources or reject ID values outside an allocated range.

### 3.1. When is the client allowed to choose the ID?

The contract needs to state clearly:

- Is the ID **client-chosen**, **server-assigned**, or managed by a source/partner system?
- Is the ID globally unique or only within a `partnerId`?
- Is arbitrary creation allowed under that namespace?
- Can the ID be changed after creation?
- If two partners submit the same ID, how does the API distinguish tenants and permissions?

To prevent data leaks, **never trust an ID in the path as proof of ownership**. The server must verify tenant and permission scope based on trusted identity. For URIs with global IDs, the server must guard against callers intentionally picking an ID already owned by someone else.

### 3.2. Create only if absent: If-None-Match

A very useful case is **create-only**: the caller wants to create at a specific URI but **strictly does not want to overwrite** an existing resource. HTTP provides a precondition:

~~~http
PUT /v1/warehouses/wh-partner-a-001 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-None-Match: *

{
  "name": "South Warehouse",
  "region": "SOUTH",
  "enabled": true
}
~~~

With `If-None-Match: *`, the server only executes the method when **there is no current representation** at the target URI per HTTP conditional semantics. If a current representation already exists and the precondition fails, the usual result is:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-already-exists",
  "title": "Precondition failed",
  "status": 412,
  "detail": "Resource at this URI already exists.",
  "code": "RESOURCE_ALREADY_EXISTS"
}
~~~

`code` is an extension **defined by the illustrative API**, not a mandatory standard field. The precondition mechanism must still coordinate with authorization and server-side concurrency handling so two simultaneous creation requests do not overwrite each other.

Do not confuse **412** with **409 Conflict**: 412 indicates an **HTTP precondition** such as `If-None-Match` was not met; 409 usually reflects a **state/business conflict** not necessarily caused by a conditional header.

## 4. Replacing an Existing Resource with PUT

When the target URI already exists and the PUT request succeeds, the server must return **200 OK** or **204 No Content** per HTTP semantics.

- **200 OK:** the response can contain a representation or outcome status information.
- **204 No Content:** the operation succeeded without a body; the client must not attempt to parse JSON from an empty response.

Example where a client wants to replace the editable representation of a store:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "Central Store",
  "contactEmail": "hcm01@example.com",
  "active": false
}
~~~

The server can return:

~~~http
HTTP/1.1 204 No Content
~~~

After the operation, a new GET request can verify the state:

~~~http
GET /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "store-hcm-01",
  "name": "Central Store",
  "contactEmail": "hcm01@example.com",
  "active": false,
  "updatedAt": "2026-11-27T08:00:00Z"
}
~~~

`updatedAt` in the example is server-managed, so **the PUT body omits this field**. That does not turn the example into PATCH: a contract can define the representation **that the client is allowed to replace** separately from the **extended representation returned by the server on read**. What matters is fully describing the state portion the client is responsible for.

## 5. How Does "PUT Is Replace" Affect Missing Fields?

This is the easiest point to get wrong during integration. Suppose the existing resource is:

~~~json
{
  "name": "District 1 Store",
  "contactEmail": "old@example.com",
  "active": true
}
~~~

The client sends:

~~~json
{
  "name": "District 1 Store - New"
}
~~~

**Do not assume** the server will keep `contactEmail` and `active` because those two fields were omitted. If the API defines PUT as **replacing the entire editable state**, the server may apply defaults, clear old values, or reject the request for missing required fields.

| Field State | Question to Settle in the Contract |
| --- | --- |
| **Omitted from body** | Is it missing required data, reset, or given a special meaning? |
| **Value is `null`** | Allowed to clear the value, invalid, or different from omission? |
| **Empty string** | Valid, equivalent to clearing, or must return a validation error? |
| **Server-managed field** | Client disallowed from sending, allowed but ignored, or must stay unchanged? |
| **Immutable field** | Can repeat the exact old value, but cannot change? |
| **Child collection** | Replace entire list, replace partially, or managed by a separate endpoint? |

Because PUT carries **create-or-replace target resource state** semantics, good design typically requires the client to send **enough fields to describe the target state of the replaced portion**. Do not silently interpret PUT as "only modify the fields present" without an explicit contract; that is usually a problem better suited to PATCH.

### 5.1. Why isn't it always necessary to send every field returned by GET?

The server may have `id`, `createdAt`, `updatedAt`, `version`, and computed states. The client does not need—and even **must not**—alter those values. A clean design separates:

- **PUT request schema:** the state the client is allowed and required to provide.
- **GET response schema:** the resource state published to callers, including metadata.
- **Replace rules:** how fields unmentioned in PUT are handled, and which server-managed fields are preserved.

Do not force clients to send a dummy `createdAt` just to "include the whole JSON"; that makes the contract awkward to use and creates risk of overwriting internal data.

### 5.2. What if you genuinely only need to change one field?

For instance, only wanting to change the contact email while keeping other fields intact, consider PATCH:

~~~http
PATCH /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "contactEmail": "new@example.com"
}
~~~

This is an example of **JSON Merge Patch**: omitted fields are kept per that media type's semantics; when `null` appears, it means removing the member per RFC 7396. Do not apply these semantics to every PATCH media type, and the server must publish support for it.

## 6. Idempotent PUT: What Does a Repeated Request Mean?

**PUT is an idempotent method per HTTP semantics.** That means the **intended effect on the server** of multiple identical PUT requests is the same as one PUT request, for the target state requested by the method.

~~~text
PUT /v1/stores/store-hcm-01
{ "name": "Central Store", "active": true }

Attempt 1 -> target state: name="Central Store", active=true
Attempt 2 -> target state: name="Central Store", active=true
Attempt n -> target state: name="Central Store", active=true
~~~

This is a **semantic property of the PUT operation**, not a promise that every response is identical, no logs are generated, or the server performs no additional processing. For example:
- The first PUT creating the resource may return **201**.
- The second PUT replacing the existing resource may return **200** or **204**.
- Logs, audits, or metrics may record multiple requests.

However, **an API must not attach PUT to an operation where each call increases a balance, increments a quantity, or creates an unintended extra transaction**. For example, `PUT /wallets/123/increment` where each request adds to the balance is a semantically wrong method choice, unless it is actually replacing an identified resource with an invariant repeated effect.

### 6.1. Idempotent does not mean "always safe to resend"

You must still check:

- **Is the request identical?** If payload changes between attempts, it is not repeating the same operation.
- **Could state have changed between attempts?** Another partner may have modified the resource.
- **Is there an `If-Match` precondition?** When version changes, a retry can receive **412**.
- **Are there external side effects?** Such as notification emails, webhooks, payments; the API must bound side effects to the committed semantics.
- **Were permissions lost or did resource state transition?** A new request may be validly rejected.

Idempotency helps reason about retries, yet does not automatically guarantee **exactly-once delivery**, eliminate race conditions, or replace reconciliation mechanisms.

## 7. When Multiple Clients PUT Concurrently: Lost Update and Preconditions

Suppose two partners read the store configuration simultaneously:

~~~text
GET /v1/stores/store-hcm-01
       |
       +-- Client A reads ETag "store-v4"
       |
       +-- Client B reads ETag "store-v4"

A PUTs email change -> version advances to "store-v5"
B PUTs from v4      -> risks overwriting the email A just changed
~~~

If the API allows PUT to replace multiple fields, client B can send a stale representation and **overwrite A's newer changes**. This is a **lost update**. HTTP has **conditional requests** to prevent it.

### 7.1. GET to obtain ETag

~~~http
GET /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "store-v4"

{
  "id": "store-hcm-01",
  "name": "District 1 Store",
  "contactEmail": "old@example.com",
  "active": true
}
~~~

ETag helps the client identify the version of the **selected representation**. In update-control scenarios, an appropriate **strong ETag** and server-published rules should be used.

### 7.2. PUT with If-Match

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "store-v4"

{
  "name": "District 1 Store",
  "contactEmail": "new@example.com",
  "active": true
}
~~~

If the version still matches and business conditions are satisfied, PUT can succeed (200 or 204 for an existing resource). If the data has changed, the usual response is:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Precondition failed",
  "status": 412,
  "detail": "Resource has changed. Fetch the latest copy before writing.",
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

The client must **GET the new copy, compare, and resolve the conflict**, not automatically strip `If-Match` to force the PUT through. This mechanism is commonly called **optimistic concurrency control**.

### 7.3. When the server requires clients to send a precondition

An API can declare that replacement operations must include `If-Match` to prevent overwrites. When a client omits a required precondition, **428 Precondition Required** is an appropriate HTTP status (RFC 6585).

| Case | Illustrative Status |
| --- | --- |
| `If-Match` provided, but does not match | **412 Precondition Failed** |
| Contract requires precondition, but client omits it | **428 Precondition Required** |
| Business conflict not arising from an HTTP precondition | Usually **409 Conflict** |

**Advanced note:** when a server transforms the representation from PUT before storing it (e.g., normalizing fields or generating metadata), HTTP restricts returning validators such as `ETag` or `Last-Modified` in the **direct success response of PUT**. Per RFC 9110, a server **must not send a validator** in a successful PUT response unless the representation is stored untransformed and the validator reflects the new representation. The lesson examples proactively use **GET after PUT** to retrieve the new ETag, avoiding assuming PUT always returns an ETag.

## 8. PUT, POST, and PATCH: Choosing by Semantics Rather Than Habit

| Criterion | PUT | POST | PATCH |
| --- | --- | --- | --- |
| **Primary intent** | Create or replace the state of the **target resource** | Submit data for the target resource to process per its own semantics, often creating/executing an action | Apply a set of partial changes to a resource |
| **Target URI** | Client knows URI of resource to create/replace | May be a collection or processing endpoint; server usually assigns new resource ID | URI of resource to modify |
| **Idempotent per HTTP?** | **Yes** | **Not by default** | **Not by default** |
| **Common request body** | Representation of target state per schema | Creation payload, business command, or data sent for processing | Patch document per published media type |
| **Common success response** | 201 if created, 200/204 if replaced | 200/201/202/204 depending on business logic | 200/204 common, per contract |
| **Common risk** | Overwriting omitted fields or newer versions | Resending after timeout creates duplicate transactions | Incorrect merge, editing unauthorized fields, or conflicts |

### 8.1. Three scenarios in the same "store" domain

**Creating a store with a server-assigned ID:**

~~~http
POST /v1/stores HTTP/1.1
Content-Type: application/json

{ "name": "District 1 Store" }
~~~

Server can create `/v1/stores/store-901`, returning 201 and `Location`.

**Syncing full state at a partner-provided ID:**

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/json

{
  "name": "District 1 Store",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

Server creates or replaces at the specific URI, **if permitted by the contract**.

**Changing exactly one field:**

~~~http
PATCH /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/merge-patch+json

{ "active": false }
~~~

Server applies the change per the supported media type. In practice, PUT can be used for updates in simple systems, but if the contract silently preserves omitted fields like PATCH, it will cause integration surprises.

### 8.2. When should PUT not be used?

- When the client **does not yet know the new resource's URI** and the server will assign the ID.
- When the operation is a **command with side effects on each execution**, such as "pay 100,000 VND," rather than replacing the state of an identified resource.
- When sending only a subset of attributes and wanting to keep other fields via patch mechanics.
- When an operation must be processed asynchronously via a dedicated command flow, and the target resource is not yet clearly modeled.

There is no absolute rule "PUT for update, POST for create": **PUT can create** when the target does not exist and the server allows it; **POST can also create or perform other business actions**.

## 9. Errors and Statuses to Design for a PUT Endpoint

HTTP status must reflect the actual outcome, not merely set `success: false` inside a 200 response. A clear error contract helps clients know when to fix data, reload state, or alert operations.

| Scenario | Usually Appropriate HTTP Status | Client Behavior |
| --- | --- | --- |
| Successfully created new resource at target URI | **201 Created** | Store URI and resource state |
| Successfully replaced existing resource | **200 OK** or **204 No Content** | Read body if present; do not parse body on 204 |
| Malformed JSON syntax | **400 Bad Request** | Fix request syntax |
| Body violates schema/semantics | **400** or **422 Unprocessable Content** per contract | Fix input |
| Unsupported media type | **415 Unsupported Media Type** | Change `Content-Type`/format |
| Missing authentication credentials | **401 Unauthorized** | Authenticate via valid flow |
| Insufficient permission to create/replace target | **403 Forbidden**; 404 in some cases to hide resource | Check permission scope |
| PUT not supported at that URI | **405 Method Not Allowed** with appropriate `Allow` | Use supported method/endpoint |
| Business state conflict | **409 Conflict** | Read state, resolve conflict |
| `If-Match` or `If-None-Match` mismatch | **412 Precondition Failed** | Handle condition, do not bypass guard |
| Missing required precondition | **428 Precondition Required** | Add precondition per contract |
| Rate limit exceeded | **429 Too Many Requests** | Throttle; follow `Retry-After` if present |
| Server temporarily unavailable | **503 Service Unavailable** | Consider safe and bounded retry |

Not every API needs to return all of these statuses; **choose and publish the realistic cases**. When returning an error with a body, **RFC 9457 Problem Details** can be used with `type`, `title`, `status`, `detail`, and extension fields `code`, `requestId`. Programs should branch on **status and stable error codes**, not on messages that may be translated.

### 9.1. Why doesn't 404 automatically mean "PUT will create"?

If a resource does not exist, PUT **can** create it if the server permits. However, if the target is outside allowed scope, the ID is invalid, or the API only supports replacing pre-existing records, the request may be rejected with the corresponding status/contract error. Clients must not treat a prior 404 as a promise that the next PUT will succeed in creating.

### 9.2. Safety when reporting errors

Do not return stack traces, SQL queries, credentials, or another tenant's data. If a client sends PUT to another organization's ID, the error must also avoid disclosing unauthorized private information. Use `requestId` so both teams can correlate incidents, yet request ID is **not an authentication token**.

## 10. Security and Resource Lifecycle When Allowing PUT

PUT is a **non-safe** operation: it can modify resource state. Therefore the server needs:

1. **Authentication:** verify caller identity.
2. **Authorization:** check permission to **create or replace that exact target**, including tenant and editable attributes.
3. **Validation:** apply schema, domain constraints, and immutable data checks.
4. **Concurrency:** prevent overwrites when multiple clients edit simultaneously, if business requires it.
5. **Audit:** record change history safely per policy without leaking secrets.
6. **Rate limits and payload size:** protect system resources.
7. **Lifecycle transition handling:** define behavior when a resource is locked, closed, soft-deleted, or changes ownership.

For example, partner A sends `PUT /v1/stores/store-of-partner-b` without permission, even with valid JSON. The server cannot treat "the client knows the URL" as proof of permission. Sensitive fields like `ownerTenantId`, `createdAt`, or `balance` must not be modifiable simply by including them in the body, even if a field appears in GET responses.

### 10.1. Handling deletion and recreation

If a resource was soft-deleted, does a `PUT` to the same URI **restore** the resource, **create a new one**, or **get rejected**? This is an important business decision because many systems have history-retention requirements. The contract must clarify ID reuse, uniqueness scope, and post-deletion constraints, rather than inferring from the method alone.

## 11. Reliability: PUT Helps with Retries, But Does Not Replace System Design

Suppose a client sends `PUT /v1/stores/store-hcm-01` and the connection drops before receiving a response. The server might not have received it, might be processing it, or might already have written it. Because PUT is idempotent, **resending the exact same request** can be a more suitable recovery strategy than a creation POST; nevertheless, concurrent data changes and version preconditions must be considered.

~~~text
Client                        API                       Database
  |                            |                           |
  |---- PUT target + body ----->|                           |
  |                            |---- replace ------------->|
  |                            |<--- commit ---------------|
  X<--- response lost ---------|                           |
  |                            |                           |
  |---- identical PUT -------->|   Can reapply target state
  |                            |   but must consider precondition
~~~

**When using `If-Match`:** the first request may have succeeded and changed the ETag. A retry with the old header may receive 412. That **does not prove** the first request failed; the client should GET the resource, verify the target state, and decide the next step.

**When using `If-None-Match: *`:** the initial creation PUT succeeds, and a create-only retry gets 412 because the resource now exists. The client must distinguish "my result already exists" from "another object occupied the ID"; use business identifiers and appropriate evidence rather than assuming 412 means success.

**When there are external side effects beyond the resource:** if every PUT sends an email or creates a new invoice, the server must control that behavior; PUT's idempotency does not permit arbitrary growth of business side effects.

### 11.1. Appropriate retry policy

- Only retry **transient errors** when the contract and safety semantics allow.
- Use **exponential backoff**, **jitter**, and cap total duration/attempt count.
- Respect `Retry-After` if present, without retrying infinitely.
- For validation errors, 401, 403, 409, or 412, typically fix data/permissions/preconditions before calling again.
- Use GET or a lookup mechanism to verify state after a timeout.
- When syncing data by version, do not use blind retries to overwrite another source's changes.

## 12. API Contract and Version Compatibility of PUT

How PUT handles **missing fields, `null`, read-only fields, new enums, defaults, and validation** is part of the contract. Seemingly small changes can break clients:

| Change | Risk |
| --- | --- |
| Adding a required PUT field | Old clients omit field -> requests fail |
| Changing meaning of "omitted field" from reset to preserve | Clients get different outcomes and lose data/break logic |
| Allowing clients to change previously immutable fields | Introduces security and consistency risks |
| Changing 201 to 200 when actually still creating | Clients mishandle resource lifecycle |
| Changing IDs or canonical URIs | Old clients keep PUTting to stored URIs |
| Requiring `If-Match` without prior notice | Old clients receive 428 and cannot update |
| Changing enum values or data units | Data can be misinterpreted even though JSON parses cleanly |
| Changing a 200 response with body to empty 204 | Clients trying to read body may crash |

In practical design, declare the operation in **OpenAPI** so clients know the request schema, statuses, headers, and responses:

~~~yaml
openapi: 3.1.0
info:
  title: Store Integration API
  version: 1.0.0
paths:
  /v1/stores/{storeId}:
    put:
      summary: Create or replace store information at an allowed ID
      parameters:
        - name: storeId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name, contactEmail, active]
              properties:
                name:
                  type: string
                contactEmail:
                  type: string
                active:
                  type: boolean
      responses:
        "201":
          description: Created new resource
        "200":
          description: Replaced successfully, with response body
        "204":
          description: Replaced successfully, without response body
        "412":
          description: Update precondition not met
        "422":
          description: Data invalid per API constraints
~~~

This is an **abbreviated illustrative snippet**, omitting security schemes, response schemas, headers, and all errors. An implementation contract must complete those parts, align required fields with server behavior, and state explicitly **whether PUT creation is accepted**.

## 13. Practical Scenario: Syncing Store Configuration Between Two Systems

System A is the source of store configuration data; B uses that data to dispatch orders. Each store has a unique `externalStoreId` within a partner, and A wants to sync state periodically.

### 13.1. Design decisions

| Issue | Illustrative Decision |
| --- | --- |
| **Target URI** | `PUT /v1/partners/{partnerId}/stores/{externalStoreId}` |
| **Identifier** | Pair `partnerId + externalStoreId` is unique and stable |
| **Creation** | Allow creation at URI when absent and permissions are valid |
| **Replacement** | Body contains all fields managed by A: name, email, active |
| **Fields managed by B** | Internal ID, createdAt, updatedAt, and computed state cannot be overwritten by A |
| **Concurrency** | For interactive updates, use `If-Match` and ETag per contract |
| **Errors** | 401/403/422/409/412/429/503 per actual scenario |
| **Recovery** | GET to verify after timeout; retry with backoff and overwrite protection |
| **Versioning** | Schema and field-rule changes must be evaluated for compatibility |

All numbers, URIs, and rules are **learning examples**, not existing requirements of a real system.

### 13.2. Illustrating two ways to prevent overwrites

**Branch A – first-time creation at target URI**

~~~http
PUT /v1/partners/partner-a/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-None-Match: *

{
  "name": "District 1 Store",
  "contactEmail": "hcm01@example.com",
  "active": true
}
~~~

The server verifies permission under `partner-a` and, when absent, can return 201. When the ID already exists, it returns 412 for the unsatisfied create-only precondition.

**Branch B – version-checked replacement**

1. GET the store, obtain the strong ETag.
2. Build the full body matching the desired state.
3. PUT with `If-Match` set to the just-read ETag.
4. If 204/200, confirm success; if 412, re-GET and compare to resolve the conflict.
5. If timeout, GET to check whether the target state was applied.

~~~text
GET store -> ETag "v7"
       |
PUT store + If-Match "v7"
       |
       +-- 200/204 -> Confirm success
       |
       +-- 412 -> Re-read version, resolve conflict
       |
       +-- Timeout -> GET to check state before deciding retry
~~~

### 13.3. Acceptance criteria

- A client-chosen URI can only be created/replaced when the ID and permissions are valid.
- A creating PUT returns **201**; a replacing PUT on an existing resource returns **200 or 204**.
- When the body omits a required field, respond per error contract, not silently keeping old state if the contract specifies replace.
- Do not allow changing immutable fields or fields belonging to another tenant.
- `If-None-Match: *` prevents overwriting when the client only wants to create.
- Mismatched `If-Match` returns **412**, preventing overwriting another user's update.
- Retrying an identical request does not create multiple different resources or unintended duplicate business side effects.
- GET after PUT reflects the new state per the API's consistency commitment.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "PUT is only for updating, never creating." | PUT can create at the target URI if the server allows it; successful creation returns 201 |
| "PUT always creates if the URL doesn't exist." | The server retains the right to enforce creation policies and constraints |
| "Both PUT and PATCH only modify the sent fields." | PUT carries create/replace semantics; PATCH applies changes per media type |
| "PUT and POST only differ in method name." | PUT acts on a specific target resource; POST lets the target resource process the body per its own semantics |
| "Idempotent means every response is identical." | Refers to intended effect, does not require identical status/body |
| "Idempotent means no concurrency handling needed." | Race conditions/lost updates still occur; use preconditions when appropriate |
| "If-Match is an idempotency key." | If-Match is a condition against a validator/version; an idempotency key identifies request intent via a separate mechanism |
| "Missing fields in PUT definitely stay unchanged." | Requires replacement contract; missing fields may be reset/rejected |
| "A known URI is a writable URI." | Server must authenticate and check permission on that exact object |
| "204 returns an empty JSON `{}`." | 204 has no response body |
| "If a PUT retry with If-Match returns 412, the first request failed." | The first request may have succeeded and changed the ETag; check state |
| "Changing 200 to 204 does not affect clients." | Clients may depend on the body; compatibility must be evaluated |

## 15. Self-Check Questions

**Question 1:** A client has permission to create a record with ID `wh-01` and sends PUT to `/warehouses/wh-01` when it does not exist. What status should success return?

**Answer:** **201 Created**, because the server created the target resource. Creation permission and schema must be checked beforehand.

**Question 2:** The same PUT request is sent twice; the first returns 201, the second returns 204. Does this violate idempotency?

**Answer:** No. The intended effect on resource state remains the same, even though the response differs because the resource already existed on the second attempt.

**Question 3:** A client only wants to edit `contactEmail`, without touching `name` and `active`. Should PUT or PATCH be considered?

**Answer:** **PATCH** with an appropriate media type and schema is usually clearer. If using PUT, the full representation of the replaceable state portion must be sent and omitted-field rules understood.

**Question 4:** Client A reads ETag v4; client B edits it to v5; A PUTs with `If-Match: "v4"`. How should this be handled?

**Answer:** The server usually returns **412 Precondition Failed**, and A reads the new copy to resolve the conflict rather than automatically dropping the header to overwrite.

**Question 5:** A client uses `If-None-Match: *` to create and times out. The retry returns 412. Can it conclude the first request failed?

**Answer:** No. The first request may have created the resource. Must GET/look up and verify appropriate ID, permissions, and state.

**Question 6:** The server wants to require every replacing PUT to include `If-Match`. If a client omits the header, what status can be used?

**Answer:** **428 Precondition Required** is suitable if policy requires a precondition before the operation. The server must publish that rule to clients.

## 16. Checklist Before Publishing a PUT Endpoint

- [ ] **Target URI** clearly identifies the resource; who issues the ID, and in what scope is it unique?
- [ ] Does the API **allow creation at a non-existent URI** or replacement only?
- [ ] Request body fully describes **replaceable state**, with rules for missing fields/`null`/defaults.
- [ ] Server-managed or immutable fields have explicit rules.
- [ ] Returns **201** on successful creation; **200/204** on successful replacement.
- [ ] Sends no body for **204 No Content**.
- [ ] Clients cannot PUT into resources/tenants outside their permissions.
- [ ] Consistent validation and error codes for syntax, schema, conflict, permission, and media type.
- [ ] When lost-update protection is needed, supports `ETag` and `If-Match`.
- [ ] When create-only is needed, considers `If-None-Match: *`.
- [ ] Has appropriate retry/timeout policy, incident observability, and rate limits.
- [ ] Does not use PUT for incremental operations or creating new transactions on every retry.
- [ ] API documents behavior when a resource is soft-deleted, locked, transferred, or an ID is reused.
- [ ] OpenAPI, HTTP examples, and contract tests accurately reflect the implementation.
- [ ] Changes to PUT semantics, fields, or responses are evaluated as version-compatibility changes.

## 17. Conclusion

**PUT requests creating or replacing state at a defined target URI.** When the resource does not yet exist and the API allows creation, the success response is **201 Created**; when replacing an existing resource succeeds, the response is **200 OK** or **204 No Content**. PUT is **idempotent** per HTTP semantics, but that does not mean every retry is safe against concurrency, permission changes, or unintended side effects.

Good PUT design does not stop at attaching the method to a URL. It must clarify **ID selection rights, replacement schema, immutable fields, update preconditions, response codes, errors, timeout recovery, and compatibility policies**. When those commitments are explicit, two systems can sync resources predictably even when operated and deployed independently.

**References:** RFC 9110 (*HTTP Semantics*, especially PUT semantics and conditional requests); RFC 9111 (*HTTP Caching*); RFC 6585 (*Additional HTTP Status Codes*, including 428); RFC 7396 (*JSON Merge Patch*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. Endpoints, IDs, and policies in this lesson are learning examples, not mandatory rules for every API.
