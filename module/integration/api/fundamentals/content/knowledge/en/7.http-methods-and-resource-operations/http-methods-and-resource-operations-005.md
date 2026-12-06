# PATCH and the Partial Update Contract

## 1. Why Do We Need a Partial Update Contract?

A CRM system provides a customer resource containing name, email, address, verification status, and tier information. A mobile app only needs to update the phone number, yet if it resends the entire representation with a careless update, it could overwrite an address just changed by a support agent or accidentally modify a field the client has no permission to manage.

HTTP defines the **PATCH** method so a client sends a **document describing the changes to apply** to the target resource, rather than necessarily sending a full representation of the new state as commonly done with PUT. However, PATCH does not define a single universal JSON syntax. The meaning of the body depends on the **media type of the patch document** and the endpoint's contract.

This lesson belongs to the **HTTP Method Semantics and Resource Operations** chapter of `INTEGRATION_API_FUNDAMENTALS`. The goal is to design an API as a communication contract between systems: HTTP method, exchanged data, errors, modification permissions, concurrent updates, retries, performance, and compatibility must all be agreed upon between client and server.

After this lesson, you will be able to:

- Distinguish PATCH from PUT, POST, and business-changing operations.
- Explain **JSON Merge Patch** and **JSON Patch**, including differences regarding `null`, omitted properties, and arrays.
- Design conditional updates with `ETag`, `If-Match`, and conflict-reflecting status codes.
- Clearly specify atomicity, idempotency, retry mechanisms, and business invariants.
- Define **field-level** edit permissions, validation, audit logs, and contract tests.

## 2. What Does PATCH Mean in HTTP?

According to RFC 5789, PATCH requests that the server **apply a set of changes described in the request body** to the resource identified by the request URI. PATCH does not mean by default "merge this JSON object with the old object"; merging is only accurate when the client uses a format with defined rules such as `application/merge-patch+json`.

An example request:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{"phoneNumber":"+84901234567"}
```

If the server supports JSON Merge Patch, the `phoneNumber` field is set to the new value; other fields absent from the patch document remain unchanged per the format's rules. The server must still check permissions, validity, version, and business constraints.

### 2.1. PATCH is not a safe method

PATCH is used to **request a state change**, so it is not a *safe* method. Do not let a crawler or automated monitor call PATCH the way GET/HEAD checks are run.

PATCH is also **not guaranteed idempotent by HTTP**. A specific PATCH can be designed to have an idempotent effect, whereas operations like appending to the end of a list or incrementing a quantity can produce a new effect on every submission.

### 2.2. PATCH does not mean editing strictly one field

A patch document can alter one or multiple attributes in **a single logical update operation**. For example, changing `street` and `city` simultaneously to ensure an address never appears in a half-new, half-old state. The server must apply the entire patch document atomically as required for PATCH in HTTP: if any step fails, **the resource must not appear in a state where only part of the changes took effect**.

### 2.3. The target URI identifies the resource being updated

`PATCH /v1/customers/c_17` targets customer resource `c_17`. An endpoint `PATCH /v1/customers/c_17/addresses/a_8`, if supported, has address `a_8` as its target resource. The decision to model an address as an attribute or a child resource must derive from lifecycle, ownership, and business operations, not simply from the fact that the address is a JSON object.

## 3. PATCH, PUT, and POST: Where Do They Differ?

| Method | HTTP Meaning | What Does the Body Usually Represent? | Default Idempotency |
|---|---|---|---|
| **GET** | Retrieve representation | Not a write request | Safe, idempotent |
| **PUT** | Create or replace target resource state with the state specified in the representation | Desired state representation at target URI | Idempotent |
| **PATCH** | Apply changes stated in the patch document to target resource | Change document per a published media type | Not guaranteed |
| **POST** | Ask target resource to process content per that resource's semantics | Creation data, command, or workflow input | Not guaranteed |
| **DELETE** | Request removal of target resource mapping per DELETE semantics | Usually no body per common contract | Idempotent |

PUT means replacing **target resource state according to the supplied representation**. However, the server may maintain system-managed fields like `createdAt` or ID and must clarify which representation is valid for PUT. One must not claim "PUT always overwrites every database column" or "PUT updates field by field" as an HTTP truth.

Example with `/v1/preferences/me`:

```http
PUT /v1/preferences/me HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access_token>

{
  "locale":"vi-VN",
  "theme":"dark",
  "notificationsEnabled":true
}
```

The client specifies the desired preference state for this resource. Conversely, wanting only to change the theme can use:

```http
PATCH /v1/preferences/me HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{"theme":"dark"}
```

**POST is more suitable** when the operation is a workflow-driven business decision, not simply editing an arbitrary field. For example, cancelling an order must check payment, inventory, shipping, and cancellation rights. Instead of allowing `PATCH /orders/o_204` with `{"status":"CANCELLED"}`, an API can publish `POST /v1/orders/o_204/cancellation-requests` to create a cancellation request that can be processed asynchronously and tracked separately.

## 4. Two Commonly Used JSON Patch Formats

**PATCH is the method; JSON Merge Patch and JSON Patch are two different body formats.** They have distinct media types, syntaxes, and rules. Do not send the same JSON and expect the server to understand both.

| Property | JSON Merge Patch — RFC 7396 | JSON Patch — RFC 6902 |
|---|---|---|
| Media type | `application/merge-patch+json` | `application/json-patch+json` |
| Typical shape | Object containing fields to change | Array of operations |
| Change a value | `{"name":"An"}` | `{"op":"replace","path":"/name","value":"An"}` |
| Remove a property | `{"nickname":null}` | `{"op":"remove","path":"/nickname"}` |
| Omitted field | Unchanged | Only paths stated in operations are processed |
| Arrays | Usually replaces **the entire array** when an array value is sent | Has `add`, `remove`, `replace` with index or `-` |
| Content-based precondition | No dedicated `test` operation | Has `test` operation |
| Well suited for | Changing a few simple object fields | Precise structural operations, including arrays |

Both approaches can be used with `If-Match` to prevent overwrites from concurrent updates. In practice, many APIs choose to support only **one** media type to reduce complexity; clients must follow the endpoint's documentation.

## 5. JSON Merge Patch: Meaning of Missing Fields and Null

Suppose the customer's current state is:

```json
{
  "id": "c_17",
  "displayName": "An",
  "phoneNumber": "+84901111111",
  "profile": {
    "city": "Hanoi",
    "country": "VN",
    "postalCode": "100000"
  },
  "tags": ["retail", "loyal"]
}
```

### 5.1. Only sent fields are updated

Request:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{
  "phoneNumber": "+84902222222",
  "profile": {
    "city": "Da Nang"
  }
}
```

Per JSON Merge Patch, `phoneNumber` becomes the new number; `profile.city` becomes "Da Nang"; `profile.country` and `profile.postalCode` remain unchanged. Fields like `displayName` and `tags` do not appear in the patch so they do not change.

If the API has a rule "do not modify `phoneNumber` without OTP verification," the server must enforce that rule **before committing**, even though the merge patch format itself allows that field to appear.

### 5.2. Null is a delete directive, not "do not update"

Request:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{
  "profile": {
    "postalCode": null
  }
}
```

In JSON Merge Patch, `null` signifies **removing the `postalCode` member** from the object. It is **not** the same as omitting the field from the patch.

| Input with Merge Patch | Effect on `profile.postalCode` |
|---|---|
| Omit `profile` or omit `postalCode` inside `profile` | Unchanged |
| `"postalCode":"550000"` | Set new value |
| `"postalCode":null` | Remove field from object |
| `"profile":null` | Remove entire `profile` property |

If the data model needs to distinguish "field present with JSON `null` value" from "field deleted," **JSON Merge Patch is not a convenient choice** for setting that null value. JSON Patch with `replace` and `value: null`, or a specialized action, can be used depending on requirements.

### 5.3. Arrays are replaced as a single value

Merge Patch request:

```json
{
  "tags": ["retail", "vip"]
}
```

The existing `tags` array is **replaced with** the new array. This is not an operation to "append tag vip" to the existing list; if the client is unaware of a tag just added by someone else, the request can lose that update. When safe per-element updates are needed, consider JSON Patch, a separate subresource, or a command API with version preconditions.

### 5.4. A little-noticed detail: a patch document is not necessarily an object

RFC 7396 allows a patch document to hold a non-object value (such as an array or scalar). Per the MergePatch algorithm, when the patch is not an object, it **replaces the entire target** with the patch value. A business API can restrict input to accept only object-shaped patches and return an appropriate error for other types, yet that is an **application contract constraint**, not an implicit RFC rule.

Therefore, do not simply accept any body and push it straight into persistence without checking schema, types, size limits, and writable fields.

## 6. JSON Patch: Describing Operations by Path

JSON Patch uses an array of operations. Each operation has `op`, `path`, and other fields as needed. `path` values use **JSON Pointer** syntax (RFC 6901), not URI paths or JSONPath.

For example, wanting to edit display name, remove nickname, and add a tag:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json-patch+json
If-Match: "customer-c_17-v8"

[
  {"op":"replace","path":"/displayName","value":"An Nguyen"},
  {"op":"remove","path":"/nickname"},
  {"op":"add","path":"/tags/-","value":"vip"}
]
```

This patch succeeds only when path and operation preconditions are met—for instance `/nickname` must exist for `remove`. If any operation fails, **the entire patch must not be partially applied**.

### 6.1. Six standard operations

| Operation | Meaning | Example |
|---|---|---|
| `add` | Adds value to object/array per JSON Patch rules; on objects, can replace an existing member's value | `{"op":"add","path":"/tags/-","value":"vip"}` |
| `remove` | Removes value at an existing path | `{"op":"remove","path":"/nickname"}` |
| `replace` | Replaces value at an existing path | `{"op":"replace","path":"/displayName","value":"An"}` |
| `move` | Moves value from `from` to `path` | `{"op":"move","from":"/a","path":"/b"}` |
| `copy` | Copies value from `from` to `path` | `{"op":"copy","from":"/a","path":"/b"}` |
| `test` | Checks value at path equals expected value; if it fails, the patch fails | `{"op":"test","path":"/status","value":"DRAFT"}` |

Operations are applied **in array order** against the intermediate result of the previous operation, while atomicity requires that state is published only when **the entire patch succeeds**. For example, after removing index 0, subsequent array indices shift; overlooking order is a common bug.

### 6.2. JSON Pointer is not object dot notation

- `/profile/city` points to the `city` member inside `profile`.
- `/tags/0` points to the first element of the `tags` array.
- `/tags/-` is used by the `add` operation to append to the end of an array; it is not supported for all operations by default.
- Within a JSON Pointer token, `~1` decodes to `/` and `~0` decodes to `~`. For example, if the actual JSON key is `a/b`, the corresponding path is `/a~1b`.

Do not use `/profile.city` to denote key `city` inside `profile`; that refers to a different key literally named `profile.city` at the root level, if it exists.

### 6.3. The test operation does not replace all HTTP preconditions

Suppose you only want to change priority while the order is still in `DRAFT` status:

```http
PATCH /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json-patch+json
If-Match: "order-o_204-v3"

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/priority","value":"HIGH"}
]
```

`test` checks a value within the representation the patch is operating on. `If-Match` checks the resource's HTTP validator, which is typically useful to protect against **lost updates** across the whole representation. They complement each other rather than being synonymous; the server must ensure checking and writing occur within the proper transaction boundary.

### 6.4. JSON Patch can intentionally set null

If you want a JSON `null` value to actually exist on the `nickname` property:

```json
[
  {"op":"replace","path":"/nickname","value":null}
]
```

Depending on the API schema, this may be valid or rejected. Unlike Merge Patch, `value:null` in JSON Patch does not automatically turn into a delete command.

## 7. What Must a PATCH Contract State?

An endpoint is incomplete if it merely says "supports PATCH" and provides a sample JSON body. Two independent implementation teams must share the same understanding of:

| Aspect | Clauses to Publish |
|---|---|
| Target resource | URI, identifier, existence conditions, read/write permissions, whether creation via PATCH is allowed |
| Media type | `application/merge-patch+json`, `application/json-patch+json`, or custom format |
| Valid fields/paths | Writable allowlist; read-only and system-managed fields |
| Missing/null/array semantics | How elements are removed, replaced, appended, and how null values are represented |
| Types and validation | Email/number formats, value ranges, enums, cross-field relationships, max sizes |
| Concurrent updates | `ETag`, `If-Match`, precondition requirement, errors when validator is stale |
| Atomicity | No partial updates; how effects on related resources are handled |
| Status and errors | Success `200`/`204`, conflict `409`, precondition `412`, unsupported patch type `415`, etc. |
| Retryability | Whether idempotent, whether idempotency key or outcome lookup is supported |
| Versioning | When adding/removing fields or changing update rules, how compatibility is maintained |
| Security/operations | Field-level authn/authz, auditing, rate limits, caching, safe logging, and tracing |

In HTTP, the `Content-Type` header states **what format the request body is**, while `Accept` states **what representation type the client expects** in the response. Do not confuse the two: an API can accept `application/json-patch+json` while returning `application/json`.

## 8. Discovering PATCH Capabilities: OPTIONS and Accept-Patch

According to RFC 5789, a server can advertise supported patch formats via the **`Accept-Patch`** header, often in an `OPTIONS` response. For example:

```http
OPTIONS /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Accept-Patch` can appear in other responses, and its presence indicates PATCH support for the resource per RFC rules. **Not every API publishes `Accept-Patch`**, and omitting the header does not by itself prove PATCH is unsupported. `Allow` lists the methods permitted by the endpoint; if an unsupported PATCH is sent, `405 Method Not Allowed` with an appropriate `Allow` may be returned.

If the endpoint supports PATCH but does not accept the media type sent by the client, `415 Unsupported Media Type` is the appropriate response. `406 Not Acceptable` refers to being unable to provide a **response** representation matching `Accept`, and should not be confused with `415`.

With browsers, *cross-origin* PATCH requests may require a CORS preflight via OPTIONS. **CORS does not replace authentication, authorization, and HTTP method contracts**; the server must properly handle both origin policy and resource permissions.

## 9. Avoiding Overwriting Data When Multiple Clients Update

### 9.1. The lost update problem

Suppose two applications simultaneously GET customer representation version `v8`:

- A wants to change the phone number.
- B wants to change the address.
- A sends PATCH based on `v8`; the server updates to `v9`.
- B still sends PATCH based on `v8`. If the server applies it without version control, B may accidentally overwrite newer information or violate business rules depending on the patch format and implementation.

Patching a single field sometimes reduces accidental overwrites compared to a full PUT, yet **does not automatically eliminate all race conditions**. Two patches editing the same field, a patch replacing an entire array, or two fields sharing an invariant can still conflict.

### 9.2. Using ETag and If-Match

The server sends a validator for the representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-c_17-v8"
Cache-Control: private, no-store

{
  "id":"c_17",
  "displayName":"An",
  "phoneNumber":"+84901111111"
}
```

The client sends an update against the observed version:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{"phoneNumber":"+84902222222"}
```

If `v8` is still the valid validator for the resource, the server can apply the patch and return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-c_17-v9"
Cache-Control: private, no-store

{
  "id":"c_17",
  "displayName":"An",
  "phoneNumber":"+84902222222"
}
```

If the resource already changed to `v9` before B sent `If-Match: "customer-c_17-v8"`, the server rejects it per HTTP preconditions:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/stale-version",
  "title":"Resource version has changed",
  "status":412,
  "detail":"Fetch the current representation and review the change."
}
```

**`If-Match` uses *strong comparison*** per HTTP; a weak validator like `W/"..."` is unsuitable for satisfying `If-Match`'s strong matching requirement. In an API requiring optimistic concurrency, `428 Precondition Required` can be returned when the client omits a mandatory precondition.

When receiving `412`, the client **should not automatically resend the patch on the new version without checking for business conflicts**. GET the current data, review the user's intent, and then decide to construct a new patch when appropriate. For high-impact actions, the client may need to reconfirm.

### 9.3. Distinguishing 409 from 412

- **`412 Precondition Failed`:** an HTTP precondition, such as `If-Match`, was not satisfied.
- **`409 Conflict`:** the current state of the resource conflicts with the proposed operation, in cases not expressed by a specific HTTP precondition or when the contract chooses this status for business conflicts.

For example, updating a delivery date after the order has been handed to the carrier may get `409`, even if the ETag used by the client is the latest. **Having the latest version does not automatically mean the action is allowed**.

## 10. Atomicity and Business Invariants

PATCH requires **atomic application**: if one operation in the document cannot be applied successfully, the server must not publish a resource state as if only some operations had been applied. This is especially obvious with JSON Patch:

```json
[
  {"op":"replace","path":"/contact/phone","value":"+84902222222"},
  {"op":"remove","path":"/address/missingField"}
]
```

If `/address/missingField` does not exist, `remove` fails. The proper outcome is **not keeping the phone number change** from the first operation; the server returns an error instead of leaving the resource in a half-updated state.

### 10.1. Validation must evaluate post-patch state

A record has two fields `startDate` and `endDate`, with rule `startDate <= endDate`. If a client sends a patch changing both simultaneously, the server must evaluate the result after logically applying the patch, rather than mechanically validating each field in isolation.

A shopping cart has a rule that total quantity must not exceed 10. When PATCHing a cart line item, the server must still check the overall total, even though the target endpoint is only `/carts/cart_44/items/li_02`. Splitting resources for easier updates **must not break aggregate-level invariants**.

### 10.2. PATCH can affect other resources

Per RFC 5789, PATCH can produce side effects on other resources per contract. For example, editing a billing address may update an order summary. However, the server must precisely define the scope of those effects and guarantee atomicity/consistency per published semantics. If changes span multiple distributed services, do not assume a single PATCH request creates a system-wide ACID transaction.

When a business flow requires approval, partner calls, or long asynchronous processing, consider publishing a **request resource** with POST and `202 Accepted`, instead of promising that a synchronous PATCH finished every step. For instance, `POST /v1/orders/o_204/address-change-requests` can track `PENDING`, `APPROVED`, or `REJECTED`. That is a business modeling decision, not mandatory HTTP syntax.

## 11. Idempotency, Timeouts, and PATCH Retries

PATCH is not guaranteed idempotent by HTTP. That matters when **the server committed the change but the response was lost**: the client only sees a timeout, unaware whether the first attempt applied.

### 11.1. A PATCH can repeat without adding further effect

Example of a fixed Merge Patch:

```json
{"theme":"dark"}
```

In a simple system, setting `theme` to `dark` twice usually yields the same desired state. However, side effects, versioning, audits, or business rules may make two executions not fully equivalent. You must examine the **specific contract**, not deduce that every Merge Patch is safe to retry.

### 11.2. A PATCH can be non-idempotent

JSON Patch example:

```json
[
  {"op":"add","path":"/tags/-","value":"vip"}
]
```

Each successful application appends a new element to the end of the array, potentially causing duplicate `vip` tags. If the first response is lost and the client resends without preconditions or deduplication, state may change a second time.

A business-style PATCH like "increment `quantity` by 1" is also not idempotent if the media type/contract allows such an increment; note that standard JSON Merge Patch does not itself define an increment operation like this.

### 11.3. How to recover when a response is lost

One option is **conditional update with `If-Match`**: if the first attempt wrote and changed the ETag, retrying with the old ETag will normally not apply a second time. However, receiving `412` **does not prove** the first request succeeded; another client might have changed the resource. You must re-GET and inspect state to determine the outcome.

For patches with business effects that cannot be deduced from the current representation, the API can support an **idempotency key** for the update intent. This is an **application contract that must be implemented by the server**, not a default feature of every PATCH endpoint. The key must be bound to tenant, resource, operation type, and meaningful payload; concurrent handling must prevent producing two outcomes.

Practical flow:

```mermaid
flowchart TD
    A[Client records intent, version, and key if any] --> B[Send PATCH]
    B --> C{Response received?}
    C -- 200 or 204 --> D[Outcome confirmed per contract]
    C -- 412 --> E[GET current version and resolve conflict]
    C -- 409 / validation --> F[Handle business error, do not retry blindly]
    C -- No / timeout --> G[Outcome unknown]
    G --> H{Safe key/lookup path exists?}
    H -- Yes --> I[Look up or retry with same key per policy]
    H -- No --> J[GET and reconcile, or escalate to reconciliation]
    I --> K{Final outcome known?}
    K -- Yes --> D
    K -- Not yet --> L[Cap wait, backoff, operational support]
```

Do not retry infinitely. Enforce timeouts, deadlines, backoff/jitter, and respect `Retry-After` if present. In particular, check automatic retries at the **API gateway/service mesh**; a client not retrying does not mean the server only processed once.

## 12. Field-Level Edit Permissions and Avoiding Mass Assignment

A client holding a valid token to edit a profile **does not equate to permission to write every field** in the representation. For example:

```json
{
  "id": "c_17",
  "displayName": "An",
  "phoneNumber": "+84901111111",
  "isAdmin": false,
  "creditLimit": 10000000,
  "verifiedAt": "2026-11-26T08:00:00Z"
}
```

If the backend accepts every field from PATCH and automatically maps it onto the entity/database, a client could send:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{"isAdmin":true,"creditLimit":999999999}
```

This is a **mass assignment/over-posting** vulnerability: the framework writes fields the caller is not authorized to edit.

A secure contract requires:

1. **Writable field/path allowlist:** `displayName` and `phoneNumber` may be updated within this scope; `isAdmin`, `creditLimit`, `verifiedAt` are managed solely by the system or specialized roles.
2. **Resource-level and field-level authorization:** permission to edit a profile does not grant permission to edit someone else's payment details.
3. **Inspecting JSON Pointers/operations:** JSON Patch can contain `move`, `copy`, `remove`, and tricky paths; every `from` and `path` must be checked against policy, not just scanned for field name strings.
4. **Validation after logical application:** validate data formats, array sizes, cross-field invariants, and lifecycle conditions.
5. **Preventing data leaks:** errors must not return the entire representation or sensitive values merely to explain why PATCH was rejected.

**Hiding fields in the UI** is not protection. Other clients or handcrafted requests can still send those fields. The server must reject or handle them per explicit rules; for security-critical data, **reject disallowed fields** rather than silently ignoring them and reporting update success.

### 12.1. Do not put secrets in URLs or logs

URIs can appear in logs, analytics, proxies, or history. Use opaque identifiers in paths; do not place tokens, passwords, or sensitive data in query strings. When auditing PATCH, log **who modified which field, when, why, and the outcome**, while avoiding logging raw tokens, card numbers, or unnecessary private data.

## 13. Status Codes and Error Response Design

An API must state exact conditions for returning each status; the table below is a **classification pattern**, not a single status-selection rule for every product.

| Status | Typical PATCH Scenario | Client Behavior |
|---|---|---|
| `200 OK` | Patch succeeded, server returns updated representation | Read body and new validator if present. |
| `204 No Content` | Patch succeeded, no body sent | Update from known data or re-GET if needed. |
| `202 Accepted` | Server accepted operation for asynchronous processing per contract | Track operation; **do not assume final update is finished yet**. |
| `400 Bad Request` | Malformed JSON body or invalid request structure | Fix request. |
| `401 Unauthorized` | Missing or invalid credentials | Handle authentication; do not auto-retry infinitely. |
| `403 Forbidden` | Caller lacks permission to modify resource/path | Do not resend same command while permissions have not changed. |
| `404 Not Found` | Resource not found or undisclosed per policy | Verify URI/permissions; avoid inferring beyond the signal. |
| `405 Method Not Allowed` | Endpoint does not support PATCH | Check `Allow` and API documentation. |
| `409 Conflict` | Current state/operation conflicts with proposed change | Re-GET, resolve business conflict. |
| `412 Precondition Failed` | `If-Match` or other precondition failed | Fetch new validator; do not overwrite automatically. |
| `415 Unsupported Media Type` | Patch `Content-Type` not supported by endpoint | Choose a media type published by docs/`Accept-Patch`. |
| `422 Unprocessable Content` | Syntactically valid and understood content, yet semantically unexecutable | Fix value/path or business data. |
| `428 Precondition Required` | Endpoint requires precondition but request omitted it | Send `If-Match` or specified precondition. |
| `429 Too Many Requests` | Rate limit exceeded | Respect `Retry-After` if present and bound retries. |
| `500` / `503` / `504` | Server, service, or gateway error | Write outcome **may be undetermined**; look up before risky retry. |

For errors with a body, **Problem Details** (RFC 9457) can be used:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-patch",
  "title": "Invalid partial update",
  "status": 422,
  "detail": "The field creditLimit cannot be modified by this operation.",
  "invalidParams": [
    {"name": "/creditLimit", "reason": "read-only"}
  ]
}
```

`invalidParams` in the example is an **API-defined extension member**; RFC 9457 does not mandate a specific extension field name. Do not expose sensitive information or internal traces in error responses.

If `PATCH` fails because a middle operation is invalid, **do not** return `200` and write in the body "updated 2/3 fields." That violates PATCH's atomicity requirement. If the business genuinely accepts independent partial processing, design a batch command with its own semantics and outcome contract, instead of calling a PATCH on the same resource and silently accepting a half-applied update.

## 14. Caching, Performance, and Change Trails

### 14.1. How does PATCH affect caching?

A successful PATCH usually makes cached representations of the target resource **no longer valid**. HTTP-compliant caches must invalidate stored responses for the target URI upon receiving a successful response to an unsafe method per RFC 9111 rules; URIs listed in `Location`/`Content-Location` also have related rules.

Do not assume a CDN automatically knows every related resource that must be refreshed. For example, PATCHing a cart item can change the total amount in `GET /carts/cart_44`; the parent's cache needs a proper refresh strategy. Consider ETag for changing data, `Cache-Control` policy, and explicit invalidation.

Per RFC 5789, a **PATCH response can be cacheable** when explicit freshness information and a `Content-Location` matching the request URI are present, though a cache cannot arbitrarily treat a PATCH body as a GET representation without meeting conditions. In many APIs writing private data, `Cache-Control: no-store` is the simpler choice if security policy requires it.

### 14.2. PATCH does not save CPU by default

Sending fewer bytes than PUT can reduce bandwidth, yet the server still has to read current state, check version, apply the patch, validate invariants, persist data, and update caches. With a large JSON Patch containing many array operations, processing and validation cost can even exceed a simple full update.

Limit **body size, operation count, JSON Pointer depth, array element count, and processing time** according to target load. Do not allow huge patch requests to exhaust resources or cause overload, especially on frequently called endpoints.

### 14.3. Audit and observability

An important update operation should include correlation/trace ID, resource ID, caller identity, before/after versions, changed fields, and validation result. Audits do not necessarily store full before/after payloads if they contain sensitive info; summaries or masked data can be recorded per policy.

When debugging timeouts, distinguish **client did not receive response** from **server did not commit**. Logs from gateway, service, and database sharing an operation ID help verify outcomes, especially when clients retry with an idempotency key.

## 15. Schema Evolution and PATCH Compatibility

Partial updates have a more delicate aspect than GET: clients may have hardcoded **field names and paths** into patch operations. Restructuring `/phoneNumber` to `/contact/phone` does not only alter response JSON; it changes the input clients send.

Changes that must be managed:

1. **Renaming or moving fields:** old clients' JSON Patch `path` and Merge Patch nested objects may no longer apply. Compatibility rules, time-limited aliases, or API versioning are needed.
2. **Adding read-only fields:** old clients must not be required to send the new field in PATCH if unrelated; new responses can include the new field per extension strategy.
3. **Changing null meaning:** in Merge Patch, `null` means delete member. Do not silently change it to "set value null" in a later version.
4. **Changing enums, validation, invariants:** clients may start receiving `409` or `422` when business rules tighten; document and test thoroughly.
5. **Adding JSON Patch support:** must publish the new `Content-Type`, semantics, operation limits, and server authorization; do not assume it from existing Merge Patch support.
6. **Changing field write permissions:** previously allowed operations may become rejected; manage transition and client compatibility.

### Example endpoint specification in contract documentation

```yaml
operation: updateCustomer
method: PATCH
path: /v1/customers/{customerId}
requestContentTypes:
  - application/merge-patch+json
writableFields:
  - displayName
  - phoneNumber
  - profile.city
  - profile.country
readonlyFields:
  - id
  - verifiedAt
  - creditLimit
requiresIfMatch: true
success:
  - 200
  - 204
errors:
  - 400
  - 401
  - 403
  - 404
  - 409
  - 412
  - 415
  - 422
  - 428
```

This is a **conceptual illustrative YAML sample**, not full OpenAPI syntax. When implementing, use standard OpenAPI schemas and responses or equivalent contract tools, along with authorization, validator, and business-level retry rules.

## 16. Testing PATCH Contracts: Don't Just Check for 200

A contract test suite should run through the public endpoint real clients use, including gateway, authentication, and caching if any. Compare **data state after the request**, not just the HTTP status.

| Scenario | Expectation |
|---|---|
| Merge Patch sends only `displayName` | Remaining fields stay unchanged. |
| Merge Patch sends nested field omitting one member | Omitted member stays unchanged; sent member updates per RFC 7396. |
| Merge Patch sends `null` | Corresponding member is removed or request is rejected if schema disallows. |
| Merge Patch replaces an array | Old array is replaced per contract; not implicitly treated as append. |
| JSON Patch `replace` on valid path | Exact path is updated; other fields stay unchanged. |
| JSON Patch `remove` on non-existent path | Fails with no partial change. |
| JSON Patch first operation valid, second fails | No state where "first operation committed." |
| JSON Patch using `test` mismatch | Entire patch fails, no changes written. |
| JSON Patch appends to `/tags/-` then resent | Observe duplication risk; ensure handling follows idempotency contract. |
| `If-Match` matches | Update succeeds, new validator published if supported. |
| `If-Match` stale or wrong | `412`, data not overwritten. |
| Missing `If-Match` when required | `428` or contract-defined response, not silent write. |
| PATCH to another user's resource | `403`/`404` per policy, no unauthorized data change. |
| Attempt to PATCH `isAdmin` or `creditLimit` | Rejected; no mass assignment occurs. |
| Unsupported `Content-Type` | `415`, body not processed as another format. |
| Two concurrent PATCHes on same resource | ETag/transaction rules protect against lost update. |
| Timeout after commit then retry same intent | No new effect beyond published idempotency guarantee; result can be looked up. |
| Data in related parent/subresource | Invariants, summary, and caches sync per committed level. |
| Oversized payload or invalid path | Rejected safely, no info leak and no partial update. |

### Quick test in a test environment with curl

Read resource and ETag:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/customers/c_17'
```

After obtaining a valid ETag, send Merge Patch:

```bash
curl -i --max-time 10 \
  -X PATCH \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "customer-c_17-v8"' \
  --data '{"displayName":"An Nguyen"}' \
  'https://api.example.test/v1/customers/c_17'
```

The `example.test` domain is for illustration only, not a live service. Do not put real credentials in shell history or logs; use your test environment's secret mechanism. In a test environment, you can supply a stale ETag to verify `412` and send two concurrent requests to confirm the server does not write improperly.

## 17. Scenario Exercise: Editing Shopping Cart and Delivery Address

An ordering app uses the following API:

```text
GET   /v1/carts/cart_44
PATCH /v1/carts/cart_44
GET   /v1/carts/cart_44/items/li_02
PATCH /v1/carts/cart_44/items/li_02
```

The server stores the cart:

```json
{
  "id": "cart_44",
  "status": "OPEN",
  "deliveryAddress": {
    "city": "Hanoi",
    "country": "VN"
  },
  "items": [
    {"id":"li_01","quantity":1},
    {"id":"li_02","quantity":2}
  ],
  "totalAmount": 350000
}
```

**Business rules:** The buyer can change delivery address and line item quantities while the cart is `OPEN`; total quantity must not exceed 10. `totalAmount` is server-calculated. Two devices may edit simultaneously.

**Questions:**

1. With JSON Merge Patch, what body changes only `deliveryAddress.city` to "Hai Phong" while keeping `country`? What happens if `{"deliveryAddress":null}` is sent?
2. With JSON Patch, how do you change `quantity` of the second line if the client updates the `items` array? What risk exists if array order has changed?
3. When should `PATCH /v1/carts/cart_44/items/li_02` be called instead of patching the `items` array on the parent resource?
4. Why should the client not be allowed to send `{"totalAmount":1000}` to change the cart price?
5. If device A sends PATCH with `If-Match: "cart-v5"` and device B already bumped the version to `v6`, what should the API return?
6. If the client times out after a JSON Patch appends tag `"gift"` to `/tags/-`, can it unconditionally resend the exact same request?
7. If PATCHing line `li_02` still matches the line's ETag yet total quantity across the cart exceeds 10, how must the server decide?

**Suggested answers:**

- **(1)** Send `{"deliveryAddress":{"city":"Hai Phong"}}`; per Merge Patch, `country` remains unchanged. Sending `{"deliveryAddress":null}` means removing the entire property (or being rejected by schema/constraints).
- **(2)** With JSON Patch on the cart, e.g., `{"op":"replace","path":"/items/1/quantity","value":3}` might match the observed representation, but index-based array paths easily hit the wrong element when order shifts. `If-Match` and verifying `id`, or a dedicated subresource, help prevent errors.
- **(3)** When `li_02` has its own identity, lifecycle, and operations, a line-item URI is clearer and reduces dependence on array order. The server must still enforce parent cart invariants.
- **(4)** `totalAmount` is derived from price, quantity, discounts, and taxes; direct editing breaks business integrity. The server only exposes it as a derived attribute and disallows editing via PATCH.
- **(5)** `412 Precondition Failed` when `If-Match` no longer matches; if the API mandates a precondition and the client omits it, `428` may apply.
- **(6)** No: appending to the end of an array can create duplicate tags. Must read current state, use preconditions, or use deduplication per contract.
- **(7)** Must reject the operation or apply valid policy handling, preserving cart-level invariants. Checking the line item's ETag is insufficient to permit violating the total quantity cap.

**Extension exercise:** Write an update permission matrix for paths `/deliveryAddress/city`, `/status`, `/totalAmount`, `/items/0/quantity`; then propose three tests verifying atomicity, race-condition protection, and mass-assignment prevention.

## 18. Conclusion

**PATCH requests applying a document describing changes to a resource; it does not define a single JSON merging mechanism.** JSON Merge Patch suits simple object-field changes, though `null` means removal and arrays are replaced whole. JSON Patch specifies concrete operations over JSON Pointers, including `add`, `remove`, `replace`, `move`, `copy`, and `test`; operations must be applied atomically.

A reliable PATCH contract must specify media types, writable fields/paths, null/array semantics, validation, authorization, preconditions like `If-Match`, status codes, and lost-response recovery. Do not assume using PATCH automatically solves concurrent updates, edit permissions, or retries. These guarantees must be designed and tested at both the HTTP and business layers.

**References:** [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789) (PATCH semantics, atomicity, Accept-Patch); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) (operations); [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901) (path syntax); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) (missing/null/arrays); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (methods, status codes, preconditions); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (contract description).
