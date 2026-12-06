# Default Values and the Impact When Callers Omit Parameters

> **Chapter:** Input Handling, Validation, and Updates  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A client sends a shipment creation request without **passing** `serviceLevel`. The service might automatically choose `STANDARD`, apply the partner's contracted tier, or reject the request because the customer must choose explicitly. Another client sends `"serviceLevel": null`; does that mean “no service”, “use default”, or “clear the current selection”? If the API does not specify, integrating systems will interpret it differently even though the JSON is completely valid.

Similarly, an update request containing only `"deliveryNote": "Leave at reception"` may mean **edit only the note** if sent via `PATCH`, yet with `PUT` it may be an incomplete representation for replacing the resource. The absence of a field is not always an error: sometimes it is an **important business instruction**.

In `INTEGRATION_API_FUNDAMENTALS`, an API is a **communication contract between systems**, spanning request–response, HTTP, data and metadata, errors, versioning, and compatibility. Default-value rules must be treated as part of the contract: **which fields can be omitted, who decides the fallback value, when that value is locked in, how the response reflects it, and how changing defaults affects older consumers**.

After this lesson, you will be able to:

1. Distinguish an **absent/omitted field** from `null`, empty string, number `0`, Boolean `false`, empty array, and empty object.
2. Define the meaning of default values for **query parameters, headers, and JSON bodies**, without confusing them with a client not sending a value.
3. Compare omitted-field rules across **resource creation**, **PUT replacement**, **PATCH updates**, and **GET queries**.
4. Design defaults with clear source, scope, resolution time, observability, and traceability.
5. Prevent security flaws, data loss, inconsistencies, retries producing different outcomes, and incompatible contract changes.
6. Write schemas, request/response examples, validation errors, and Given–When–Then criteria for boundary cases.

## 1. “Not Sending” Also Carries Information

Consider the illustrative endpoint:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

The provider supports three service tiers: `STANDARD`, `EXPRESS`, `SAME_DAY`. The request **does not contain** `serviceLevel`. At least three policies are possible:

| Policy | When `serviceLevel` is absent | Trade-off |
| --- | --- | --- |
| **Reject as required** | Return validation error: client must supply service level. | Explicit, but clients must know and choose. |
| **Use static default** | Select `STANDARD` per contract version. | Easy to integrate, yet requires governance if business wants to change the default. |
| **Use contextual value** | Select from partner contract or authenticated tenant config. | Fits per-customer policy, yet effective value must be stored for reconciliation. |

All three can be right depending on business needs. **No default HTTP or JSON rule** decides on the application's behalf which policy to pick.

### 1.1. A Default Rule Has an Owner

For every omissible field, an API should state:

1. Who owns the default decision: provider, tenant admin, user, or a value written into the contract?
2. Is the default **constant**, **context-dependent**, **time-dependent**, or **derived from other fields**?
3. Does it apply when the **field is absent**, when `null`, when empty string, or in multiple cases?
4. Is the value **locked in on request receipt**, when processing starts, at quote issuance, or at business completion?
5. Does the client receive the **effective applied value** and the reason/policy applied?
6. Does changing the default require versioning, notice, or a transition period?

Writing merely “optional: true” leaves those questions unanswered.

## 2. Seven Easily Conflated Input States

In JSON, a field may be **absent** or present with typed values:

```json
{}
```

```json
{ "deliveryNote": null }
```

```json
{ "deliveryNote": "" }
```

```json
{ "quantity": 0 }
```

```json
{ "notifyRecipient": false }
```

```json
{ "tags": [] }
```

```json
{ "address": {} }
```

| State | Key present in JSON? | Meaning that may be specified | What must never be assumed by default |
| --- | --- | --- | --- |
| **Absent** | No | No value provided; apply default on create or leave unchanged on PATCH, per contract. | Equating automatically with `null` or `false`. |
| **`null`** | Yes | “No value”, “delete” in JSON Merge Patch, or invalid. | Always applying the default. |
| **Empty string `""`** | Yes | Intentionally clearing text, or invalid because text is required. | Always equivalent to omitting. |
| **Number `0`** | Yes | Meaningful zero value, such as quantity 0 or zero fee. | Always meaning “not set”. |
| **Boolean `false`** | Yes | Caller actively disables the option. | “No value so default to true”. |
| **Empty array `[]`** | Yes | List provided with zero elements; sometimes means clear all. | Equivalent to omitting the field. |
| **Empty object `{}`** | Yes | Object present without properties; valid or not depends on schema. | Auto-populating child fields with unpublished defaults. |

**Key conclusion:** “Not sent” is determined by **field presence**, not by truthy/falsy checks on the value.

### 2.1. Common Bug When Using Fallback Operators

JavaScript example:

```js
const request = { notifyRecipient: false, maxResults: 0, note: "" };

// Wrong if false, 0, and "" are valid values:
const notifyA = request.notifyRecipient || true; // true
const limitA = request.maxResults || 20;          // 20
const noteA = request.note || "Ghi chú mặc định";

// Nullish coalescing preserves false, 0, "":
const notifyB = request.notifyRecipient ?? true; // false
const limitB = request.maxResults ?? 20;         // 0
const noteB = request.note ?? "Ghi chú mặc định"; // ""

// If defaults apply only when the key is truly absent:
const notifyC = Object.hasOwn(request, "notifyRecipient")
  ? request.notifyRecipient
  : true;
```

`??` still treats **`null` and `undefined`** as fallback cases. Therefore, if the contract dictates **`null` must be rejected** or carries distinct meaning, `??` alone is still inaccurate. Instead, **check presence first, then check type and value**. Standard JSON has no `undefined` literal; some JavaScript objects with `undefined` properties strip them upon serialization, yielding a different wire request than the in-memory object.

### 2.2. Identifying the Effective Value Per Field

With default `notifyRecipient = false`:

| Input | Effective value if contract says “default only when absent” |
| --- | --- |
| `notifyRecipient` omitted | `false`. |
| `"notifyRecipient": true` | `true`. |
| `"notifyRecipient": false` | `false`, an intentionally provided value. |
| `"notifyRecipient": null` | **Validation error**, if the field forbids null. |
| `"notifyRecipient": ""` | **Type error**. |
| `"notifyRecipient": 0` | **Type error**, unless the API publishes custom coercion rules. |

An API may support other rules, yet must **document and test** them; avoid converting `"false"` to Boolean or `""` to `false` based on implicit framework behavior.

## 3. Required, Optional, Nullable, and Default Are Not the Same

Four properties are often mixed up:

- **Required:** must the caller supply the key in the representation?
- **Optional:** the key may be omitted while the request remains valid in that context.
- **Nullable:** is `null` allowed when the key is present?
- **Default:** what value does the system use **under defined specific conditions**?

These properties **do not replace one another**.

| Field | Can omit? | Can send null? | Example rule |
| --- | --- | --- | --- |
| `orderId` | No | No | Required order identifier. |
| `serviceLevel` | Yes | No | Absent → `STANDARD`. |
| `notifyRecipient` | Yes | No | Absent → `false`. |
| `deliveryNote` on create | Yes | Yes | Absent → no note; `null` → no note per this contract. |
| `deliveryNote` on Merge Patch | Yes | Syntactically yes, yet **null means delete member** | Absent → keep unchanged; `null` → delete field. |
| `pageSize` on list | Yes | JSON null does not apply normally in query string | Absent → 20; present → check 1–100. |

**The same field name can carry different semantics in create vs. update operations**, yet the more they diverge, the more easily clients make mistakes. Whenever possible, design consistent rules or separate request schemas explicitly.

### 3.1. A Default Does Not Mean a Value Sent by the Client

If a client omits `serviceLevel` and the server picks `STANDARD`, distinguish:

- **Requested value:** client supplied no value.
- **Effective value:** server resolved `STANDARD`.
- **Source:** API version default policy or tenant policy.
- **Time:** when the default was applied.

Reconciliation and disputes usually care about the **effective value** rather than what the client originally sent.

## 4. Default Values in Query Parameters

Query parameters often have defaults for **pagination, sorting, filtering, or representation options**.

Example:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Illustrative contract:

- `pageSize`: if **absent**, defaults to `20`.
- `sort`: if **absent**, defaults to `createdAt:desc`, with tie-breaking rules for equal timestamps.
- `status`: if **absent**, returns only statuses the caller is authorized to view; possibly **all statuses within permitted scope**, if specified by the contract.
- `cursor`: if **absent**, queries the first page per published pagination rules.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "orderId": "ord_8245", "status": "PACKED" }
  ],
  "pageInfo": {
    "pageSize": 20,
    "sort": "createdAt:desc",
    "nextCursor": null
  }
}
```

### 4.1. Absent Query Param Differs from Empty-String Query Param

Consider:

```text
GET /v1/orders
GET /v1/orders?pageSize=
GET /v1/orders?pageSize=0
GET /v1/orders?pageSize=20
GET /v1/orders?status=
GET /v1/orders?status
```

HTTP does not dictate that these query strings mean the same thing. Servers and frameworks may parse `?status` and `?status=` identically; the API contract must define **observable behavior**. One clear option:

| Input | Example rule |
| --- | --- |
| No `pageSize` | Use `20`. |
| `pageSize=20` | Use value 20. |
| `pageSize=0` | Return error as outside 1–100; **do not** silently fall back to default. |
| `pageSize=` | Return error as not a valid integer. |
| No `status` | Apply no status filter beyond permission limits. |
| `status=` | Return empty-enum error; do not ignore filter by default. |

If `sort` uses newest creation time, you still need **deterministic sorting** when orders share `createdAt`, e.g., adding a stable tie-breaker key. Changing the default sort can destabilize pagination and break consumers even if the response schema stays identical.

### 4.2. Repeated Parameters

```text
GET /v1/orders?pageSize=20&pageSize=100
```

Some frameworks pick the first value, pick the last, or return a list. APIs should **reject invalid repetition** or explicitly publish multi-valued parameters. Never let callers exploit parsing differences between gateway and service to bypass limits or cache policies.

### 4.3. Do Not Treat Omitting a Filter as Bypassing Authorization

If a user omits `tenantId`, the server must never assume “all tenants”. A safe design derives the tenant from the authenticated token/principal and enforces internal data filtering. If an API lets admins view multiple tenants, that must be an **explicitly checked permission**, not a side effect of an omitted query parameter.

## 5. Default Values in Headers and Content Negotiation

Not just bodies/queries—**missing headers** also carry semantics. For example:

- If a request **omits `Accept`**, per HTTP semantics the client accepts available media types; the server picks a representation per its capabilities and contract, rather than assuming JSON is mandatory solely because the API usually returns JSON.
- If a request has a body yet **omits `Content-Type`**, the server must decide whether to accept unknown media types or return an error; do not silently parse JSON when the contract requires `application/json`.
- If an API defines `X-Client-Locale` or another optional header, document valid strings, which default applies when absent, and how an empty header value is handled.
- If an API supports `If-Match` for conditional updates, **omitting `If-Match`** does not equate to sending a default version. If the provider mandates conditional updates, it may return `428 Precondition Required` when the precondition is missing per policy.

### 5.1. Example Locale with Explicit Fallback Order

Suppose an API needs to generate a notification:

1. If the request sends a valid, permitted locale, prefer that value.
2. If omitted, use the user's saved locale within the authenticated account scope.
3. If the user has no saved setting, use the contract-published default locale, e.g., `vi-VN`.
4. Return `effectiveLocale` in the result or appropriate metadata.

An empty header `X-Client-Locale:` should not be treated as absent unless stated in the contract; and **never infer currency, timezone, or tax rules from locale** when business logic needs those values independently.

## 6. Defaults in Resource-Creating POSTs

In a resource-creating `POST`, omitting a field often yields a **provider-selected initial value**.

Example:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: shipment-ord_8245-attempt-1

{
  "shipmentRequestId": "srq_8245_1",
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

Assumed contract:
- `serviceLevel` omitted → `STANDARD`, as API v1 explicitly defines.
- `notifyRecipient` omitted → `false`, avoiding unsolicited notifications.
- `pickupInstruction` omitted → no pickup notes.
- `destinationAddress` is required in real deployments; this abbreviated example assumes the address is pulled from the order and **the system is authorized to retrieve it**, never pulling an arbitrary address.
- `shipmentRequestId` is a client-supplied intent ID; idempotency applies per contract.
- `tenantId` never defaults to “public”, instead coming from trusted authentication context.

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/srq_8245_1

{
  "shipmentRequestId": "srq_8245_1",
  "processingStatus": "PENDING",
  "effectiveRequest": {
    "serviceLevel": "STANDARD",
    "notifyRecipient": false,
    "packageWeightGrams": 850
  },
  "appliedDefaults": {
    "serviceLevel": "api-v1-default",
    "notifyRecipient": "api-v1-default"
  },
  "policyVersion": "shipment-defaults-v1"
}
```

`appliedDefaults` and `policyVersion` are **illustrative application fields**, not standard HTTP fields. They are useful when explaining why a request omitting `serviceLevel` produced a shipment using `STANDARD`.

**`202 Accepted` only means the request was accepted for processing per contract; it does not mean the shipment has been created.** During async processing, defaults should be locked/recorded at a published point so subsequent processing does not unexpectedly switch service tiers because a setting changed.

### 6.1. Initial Values Differ from Update Values

When creating a resource, “not sending” may mean **the provider chooses an initial value**. When editing an existing resource, “not sending” usually means **leave that field untouched**, especially with PATCH. Applying POST defaults to PATCH can accidentally wipe user configurations.

## 7. PUT: Replacing a Representation Differs from PATCH

`PUT` requests **creating or replacing the state of the target resource with the submitted representation**, per the resource's contract. Thus, if a client uses PUT while omitting an existing field, **replacement and full-representation rules** must be clear.

Suppose the current resource is:

```json
{
  "shipmentId": "shp_501",
  "serviceLevel": "EXPRESS",
  "notifyRecipient": true,
  "deliveryNote": "Gọi trước khi giao"
}
```

Client sends:

```http
PUT /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/json
If-Match: "prefs-v7"

{
  "notifyRecipient": false
}
```

There are multiple ways a server can be designed, yet **only one may be the published contract**:

- If PUT requires a **full representation**, a request missing `serviceLevel` and `deliveryNote` must be **rejected**.
- If the representation allows omitting optional fields upon **replacement**, the server must define whether old fields are removed, reset to initial defaults, or transitioned to another intentional state.
- If the server silently **preserves every omitted field**, the API is behaving like a partial update and should be redesigned to avoid misleading PUT semantics.

**There is no universal rule that “omitted fields in PUT auto-become null”** across all APIs. Yet assuming “omitted means keep” in PUT is dangerous for consumers expecting full replacement.

### 7.1. Why Can PUT Cause Data Loss?

An older client knows only `serviceLevel` and `notifyRecipient`. Later the provider adds `deliveryNote`, a newer client sets a note, and then the older client sends PUT with a representation lacking `deliveryNote`. If PUT replaces everything, the note disappears or resets to default. This is a form of **lost update caused by older clients unaware of new fields**.

Mitigations:

- Use `PATCH` for partial updates when appropriate.
- Require full `PUT`, returning errors when necessary fields are missing.
- Use `ETag`/`If-Match` to prevent unintentional overwrites of newer versions.
- Version schemas and establish migration strategies for older consumers.
- For resources with server-managed fields, clearly separate client-replaceable fields from server-managed ones.

## 8. PATCH: Omitting a Field Usually Means Unchanged

`PATCH` expresses **a set of changes**, unlike full representation replacement. Yet the meaning of `null` and empty values depends on the **PATCH document format**.

Distinguish two common formats:

1. `application/merge-patch+json` — JSON Merge Patch, per RFC 7396.
2. `application/json-patch+json` — JSON Patch, per RFC 6902.

They cannot be treated as identical merely because both use the PATCH method.

### 8.1. JSON Merge Patch: Absent Keeps Unchanged, Null Removes Member

Current state:

```json
{
  "serviceLevel": "EXPRESS",
  "notifyRecipient": true,
  "deliveryNote": "Gọi trước khi giao"
}
```

Merge Patch request:

```http
PATCH /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "prefs-v7"

{
  "notifyRecipient": false
}
```

Intended result of the patch document in the example:

```json
{
  "serviceLevel": "EXPRESS",
  "notifyRecipient": false,
  "deliveryNote": "Gọi trước khi giao"
}
```

`serviceLevel` and `deliveryNote` **do not appear in the patch**, so they are unchanged. `false` **is an explicitly requested value**, never converted to default `true`.

If sending:

```json
{ "deliveryNote": null }
```

under JSON Merge Patch semantics, `null` serves to **remove the `deliveryNote` member** from the target object (in the typical case). This **differs** from setting a property to a JSON null value if the API needs to preserve null as data. To express “set a literal null” on a field or handle complex structures, consider `JSON Patch` or another published mechanism.

### 8.2. JSON Patch: Operations Are Listed Explicitly

With `application/json-patch+json`, the client supplies operations such as `add`, `replace`, `remove`, and `test` on JSON Pointer paths.

Example setting Boolean to false and removing a note:

```http
PATCH /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "prefs-v7"

[
  { "op": "replace", "path": "/notifyRecipient", "value": false },
  { "op": "remove", "path": "/deliveryNote" }
]
```

Here there is no ambiguity over whether “`null` means delete or set null”: the action is determined by `op`. To set an explicit null value when allowed by contract, use an operation like `replace` with `"value": null`, after proper validation.

JSON Patch imposes rules on path existence, operation ordering, and error handling; both sides must obey the standard and the API's atomicity policy. Do not assume non-existent paths are created automatically.

### 8.3. Quick Comparison Table

| Input | POST create | PUT replace | JSON Merge Patch | JSON Patch |
| --- | --- | --- | --- | --- |
| Field omitted | May use initial default or error if required. | Depends on replacement representation rules; risks clearing/resetting. | Usually **keeps unmentioned fields**. | No operation means no change. |
| Send `null` | Valid null, error, or custom rule per creation schema. | Null is part of submitted representation if schema allows. | **Removes member** per merge patch semantics. | Changes only if specified by op; can set real null via `replace`. |
| Send `false`, `0`, `""` | Specific value must be validated. | Specific replacement value if valid. | Specific update value; **never** means absent. | Specific value inside operation. |
| Typical purpose | Initialize/execute operation. | Replace resource. | Update changed parts via object. | Update via explicit list of operations. |

**Note:** this table is a semantic guide. On `PATCH`, the server can still reject deleting a required field; “the format supports remove” does not mean business rules allow deleting every field.

## 9. Defaults in Update APIs Must Account for Current State

Suppose a shipping address has `countryCode = "VN"`. When a client sends a PATCH updating only the street number, do not **re-apply** default `countryCode = "VN"` if that could overwrite another existing value. A reliable rule:

1. **Fetch the current resource** by ID and permissions.
2. **Decode and validate the update document** per PATCH format.
3. **Apply requested changes**, keeping unchanged fields per contract.
4. **Validate the resulting state** against business invariants.
5. **Write conditionally** to avoid lost updates under concurrency.
6. **Return the new representation or metadata** to the client, with ETag/version when supported.

### 9.1. One “Field Optional” Label Cannot Cover Every Operation

A field may be:
- Required on creation.
- Immutable after creation.
- Auto-generated on save.
- Updatable before the order locks.
- Removable via a separate operation.
- Returned in responses yet forbidden in client requests.

Provide **separate schemas for create/update/response** or equivalent constraints, rather than one model doing everything. Do not assume “because a field appears in GET, POST/PATCH must accept it”.

## 10. Static, Context-Dependent, and Time-Dependent Defaults

| Default type | Example | Points to watch |
| --- | --- | --- |
| **Version-static** | `pageSize = 20` for API v1. | Changing to 50 is an observable behavioral change. |
| **Per-user** | Locale taken from account profile. | Must know which user applies and at what point in time. |
| **Per-tenant/partner** | `serviceLevel` taken from enterprise agreement. | Verify permissions and policy version; never trust arbitrary client-sent tenantId. |
| **Per-environment** | Default batch size differs in dev. | If affecting production contracts, publish clearly and test consistently. |
| **Time-dependent** | `requestedAt` omitted → provider receipt/write timestamp. | Clock and capture point; persist the resolved value. |
| **Derived from other fields** | `countryCode` from verified address. | Derive only when unambiguous; if ambiguous, ask caller to clarify. |
| **Business policy** | `priority` per registered SLA. | Requires audit/versioning and explainability. |

### 10.1. Dynamic Defaults Cannot Be Treated as Immutable Constants

If `pickupDate` resolves to “the next business day” when a request is **accepted**, retrying on another day might pick a new day if the system re-applies the default. That makes two submissions of **the same intent** yield different outcomes.

Typical solutions:
- Define an explicit **default resolution point**: on valid request receipt or business acceptance.
- **Persist resolved values alongside the intent** (effective request) before async processing.
- On retry with the same idempotency key within the supported TTL, return the existing status/result **without recomputing defaults into a new intent**.
- Support lookup by ID for recovery if the HTTP response is lost.

Not every default needs identical snapshotting; the degree of locking and mutability depends on the field's **business impact**.

### 10.2. Timezones Are an Easy Source of Bugs

Suppose a user requests “schedule pickup at 09:00 tomorrow” without sending a timezone. If the backend defaults to the server's timezone, users in other regions can get the wrong schedule. For **critical absolute times**, require timestamps with offset/UTC or an IANA timezone plus conversion/ambiguity rules; do not guess from locale.

For server-recorded timestamps such as `createdAt`, choosing UTC per contract is fine. Yet **defaulting a local-time string with no timezone to UTC** is a different decision and can be wrong for business logic.

## 11. Defaults Must Never Expand Permissions or Leak Data

Defaults can turn a seemingly harmless API into a security flaw:

| Insecure design | Risk | Appropriate approach |
| --- | --- | --- |
| Omitted `tenantId` → query all tenants. | Multi-tenant data leak. | Derive tenant scope from authenticated identity; enforce at data layer. |
| Omitted `includeSensitive` → `true`. | Returns unnecessary PII. | Minimal default; require explicit scope check for sensitive data. |
| Omitted `notifyRecipient` → `true`. | Sends unintended alerts, leaks recipient data. | Default `false` or enforce clear policy and permissions. |
| Omitted `visibility` → `public`. | Newly created resources exposed publicly. | Default privacy per business need and least privilege. |
| Omitted `role` → `admin`. | Privilege escalation. | Reject or assign intentional minimal role. |
| Omitted `pageSize` → unbounded. | DoS, high cost, accidental bulk data dump. | Bounded default and hard maximum. |
| Omitted `currency` → currency guessed by IP. | Wrong charges or unreliable inferred data. | Require explicit specification or authoritative source value. |
| Omitted `status` filter → return all records including hidden. | Data authorization bypass. | Security filter independent of user filters. |

In particular, **permission-related defaults** must prevent accidental scope expansion. Never trust `Origin`, self-declared headers, client-supplied tenant IDs, or omitted fields as grounds for granting permissions.

### 11.1. Defaults and the Least Privilege Principle

If a caller does not ask for a sensitive capability, the system should require **explicit opt-in/separate permission** rather than enabling it automatically. What constitutes a “safe” default depends on the specific domain, yet a steady rule is **never infer higher privileges when authentication or authorization data is missing**.

## 12. Validation Must Run Before or After Defaults at the Right Points

No single pipeline order fits every API, yet separate:
1. **Syntax parsing:** valid JSON, basic types, and request formatting.
2. **Presence check:** are required fields present? Are nulls allowed?
3. **Validate submitted values:** types, enums, ranges, lengths, formats, usage rights.
4. **Apply defaults for permitted absent fields**, per policy and trusted context.
5. **Check invariants on effective state:** e.g., does the chosen service support the weight/address?
6. **Persist effective request and policy** if needed for durability, idempotency, and audit.

Some defaults may require checking permissions/context upfront; do not treat these steps as an immutable rigid sequence. The core point is **never “fix” an invalid value with a default when the contract only defaults on absence**.

### 12.1. Error Cases to Distinguish

| Request | Behavior under contract `pageSize` default 20, range 1–100 |
| --- | --- |
| `pageSize` omitted | Accepted, `effectivePageSize = 20`. |
| `pageSize=50` | Accepted, `effectivePageSize = 50`. |
| `pageSize=0` | Range error; do not use default. |
| `pageSize=500` | Range error, or cap only if the **contract explicitly states** capping; never silently truncate. |
| `pageSize=abc` | Integer type/format error. |
| `pageSize=` | Empty-value error. |
| `pageSize=20&pageSize=30` | Repeated-parameter error if API forbids multiple values. |

A “convenient” default should never turn broken inputs into surprising results.

### 12.2. HTTP Response When Validation Fails

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-field",
  "title": "Invalid request field",
  "status": 422,
  "code": "INVALID_SERVICE_LEVEL",
  "errors": [
    {
      "field": "serviceLevel",
      "reason": "Expected STANDARD, EXPRESS or SAME_DAY; null is not accepted."
    }
  ]
}
```

This is an **illustrative error schema**, using Problem Details and API-defined extension fields. For malformed JSON, `400 Bad Request` usually fits; for unsupported content types, `415 Unsupported Media Type` may be appropriate. No single mapping fits every validation error; HTTP codes, application error codes, and remediation must be published consistently.

Never return stack traces, DB details, or other tenants' data in error bodies.

## 13. Documenting Defaults in OpenAPI/JSON Schema Accurately

In OpenAPI 3.1, a request schema can be described as:

```yaml
openapi: 3.1.0
info:
  title: Shipment API
  version: 1.0.0
paths:
  /v1/shipment-requests:
    post:
      summary: Accept a shipment creation request
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
                - shipmentRequestId
                - orderId
                - packageWeightGrams
              properties:
                shipmentRequestId:
                  type: string
                orderId:
                  type: string
                packageWeightGrams:
                  type: integer
                  minimum: 1
                serviceLevel:
                  type: string
                  enum: [STANDARD, EXPRESS, SAME_DAY]
                  default: STANDARD
                  description: >-
                    If absent on creation, STANDARD applies per API v1
                    policy. Null and empty strings are invalid.
                notifyRecipient:
                  type: boolean
                  default: false
                  description: >-
                    If absent on creation, false applies.
              additionalProperties: false
      responses:
        "202":
          description: Request accepted for processing
        "422":
          description: Input invalid per contract
```

**Important point:** the `default` keyword in JSON Schema is an **annotation** describing the expected value; it **does not force validators to inject values into requests**. Some frameworks/generators apply defaults on their own, yet never assume every language and library behaves identically. The server must still **implement and test** default rules per contract.

### 13.1. Schema `required` Does Not Automatically Govern Null

`required` governs **key presence**; `type` governs valid types. In the example above, `serviceLevel` is not in `required`, so it can be absent; when present, its value must be a string in the enum, because `null` is not a string in the schema. If an API wants to accept null, declare it explicitly in schema/logic (e.g., OpenAPI 3.1 `type: [string, "null"]` when appropriate).

### 13.2. Do Not Reuse One Schema for All Update Contexts

A POST schema having `default: STANDARD` **does not mean** a Merge Patch schema should also fill in STANDARD when the field is absent. If a generator auto-populates defaults onto a PATCH object before the server sees it, a patch updating only `deliveryNote` might accidentally turn an EXPRESS shipment into STANDARD. Publish **distinct request schemas for POST, PUT, and each PATCH media type**, noting presence and nullability rules.

### 13.3. When Documentation States a Default Yet Implementation Differs

If OpenAPI says `pageSize default = 20` while the server actually uses 100, consumers built with codegen or docs will rely on wrong assumptions. Contract tests must send requests **without the parameter** and check the effective value. Inspecting schemas alone never proves runtime behavior.

## 14. Client-Side Defaults vs. Server-Side Defaults Have Different Responsibilities

Two places can assign values:

- **Client-side default:** an SDK or UI injects `serviceLevel: "STANDARD"` into the request before sending.
- **Server-side default:** the client **omits it**, and the server chooses the value per contract.

From the server's viewpoint, two requests are not necessarily equivalent when tenant policies can differ:

```json
{ "orderId": "ord_8245" }
```

```json
{ "orderId": "ord_8245", "serviceLevel": "STANDARD" }
```

If the tenant contract currently defaults to EXPRESS, the first request may pick EXPRESS while the second forces STANDARD. Having an SDK auto-fill STANDARD **prevents the server from applying tenant policy**. Therefore, SDKs should only inject defaults when **the contract genuinely intends for the client to decide**, and consumers must grasp the difference between “let the server decide” and “explicitly choose”.

### 14.1. Identical Intent Across Clients Must Yield Stable Semantics

A Java system sends empty strings when fields are left blank; a web app uses `undefined` causing JSON to drop the field; another SDK sends `null`. If the provider does not lock down meanings, different clients get different results.

Provide **wire-level request** examples for each case and test across SDKs/languages. Do not test only in-memory objects before serialization.

## 15. Dynamic Defaults, Idempotency, and Retries When Responses Are Lost

Suppose a shipment creation API lets callers omit `pickupWindow`. The provider picks “the earliest available pickup window” **at acceptance time**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Shipping API
    participant D as Request State Store
    C->>A: POST with Idempotency-Key K, no pickupWindow
    A->>A: Auth, validate, select effective window
    A->>D: Persist intent K + effectivePickupWindow + policyVersion
    D-->>A: Commit succeeds
    A--xC: Response lost due to network drop
    C->>A: POST retry same intent and K
    A->>D: Look up recorded request K
    D-->>A: Return locked intent/effective values
    A-->>C: Request status with same pickupWindow
```

If the server recomputed the default on retry, `pickupWindow` could change simply because time elapsed. That breaks idempotency's **same-intent** expectation.

An appropriate contract can promise:

1. Dynamic defaults are chosen and recorded **once** when the business intent is accepted.
2. Same idempotency key, same principal/scope, and matching payload per published comparison rules return the existing status/result.
3. Same key with a different payload returns an appropriate conflict error.
4. Keys have an explicit retention TTL; past TTL, recognition of the old intent is not guaranteed.
5. A lookup endpoint by durable ID exists for reconciliation when outcomes are uncertain.

**No HTTP 500/502/504 proves an operation did not occur.** Therefore clients must not mint a new idempotency key on every retry of a POST with side effects.

### 15.1. Are Omitted and Explicit Default Considered the Same Payload?

Two requests:

```json
{ "orderId": "ord_8245" }
```

```json
{ "orderId": "ord_8245", "serviceLevel": "STANDARD" }
```

may produce **the same effective value** under a static policy, yet may not share the same intent: the first defers choice to the server, while the second chooses explicitly. The provider must specify whether idempotency compares **raw request**, **normalized request**, or **effective request**. Never assume they are equivalent across all versions or tenants.

## 16. Defaults Affect Versioning and Compatibility

This point is easily missed: **keeping the schema unchanged while changing a default can still be a behavioral breaking change**.

For example, API v1 has:
- `serviceLevel` absent → `STANDARD`.
- In v2, the provider switches it to `EXPRESS` to upgrade service quality.

Older consumers omitting the field and budgeting for STANDARD rates might suddenly be charged EXPRESS rates. The JSON request stayed identical, yet **the business contract changed**.

### 16.1. Change Impact Assessment Table

| Change | Potential impact | Guidance |
| --- | --- | --- |
| Default `pageSize` from 20 to 100 | Consumers download more data, higher latency/bandwidth. | Version or announce and assess load/compatibility. |
| Default sort from newest-first to oldest-first | Cursor/pagination and reports change order. | Keep sort stable; assess client impact. |
| Default `notifyRecipient` from false to true | May send unsolicited alerts. | Require opt-in/consent policy, cautious migration. |
| Default `serviceLevel` from STANDARD to EXPRESS | Cost and SLA change. | Release explicit version/policy; never change silently. |
| Add new field with safe default | Older clients can keep working, yet must test. | Ensure default does not violate invariants or security. |
| Switch from missing-field error to auto-default | Previously clients had to declare; now unexpected values may appear. | Evaluate business impact and announce. |
| `null` previously rejected, now means delete | Older clients sending null by bug might delete data accidentally. | Controlled contract change; test consumers. |
| Framework auto-injects defaults on PATCH | Unrelated fields get overwritten. | Separate create and update schemas/pipelines. |

### 16.2. Governing Changes

- Publish **default policies** per API version or policy code when relevant to reconciliation.
- Inventory which consumers omit which fields and depend on current behavior.
- Consider preserving old defaults in older versions while letting consumers **opt in** to new policies.
- Persist effective values on historical transactions; never recompute under new policies during audits.
- Update OpenAPI docs, SDKs, request/response examples, and tests.
- Monitor the rate of clients omitting fields to estimate impact.

**Not every default change requires bumping the URL version**, yet the decision must reflect compatibility impact and published commitments, not merely whether the structural schema changed.

## 17. Observability and Audit: Knowing Which Default Was Used

If an API stores only the raw request body, investigations may not reveal whether a value was chosen by the client, user profile, tenant policy, or environment.

A record may include:

| Data | Purpose |
| --- | --- |
| `requestId` | Trace individual HTTP exchanges. |
| `businessRequestId` or `shipmentRequestId` | Correlate retries of the same intent. |
| **List of absent fields** | Know which fields the client omitted (only when needed for audit). |
| **Effective values** | Know what the system actually locked in and used. |
| `defaultSource` | API constant, tenant policy, user preference, or derived state. |
| `policyVersion` | Explain differences between two deployment periods. |
| `resolvedAt` | Timestamp when default was chosen, especially dynamic values. |
| **Validation errors** | Know which values were rejected instead of auto-changed. |

Not all metadata must be exposed publicly in responses. Sensitive details can stay in access-controlled logs/audits, returning only the effective values and policy IDs **needed by consumers**. Avoid logging access tokens, private addresses, or full sensitive payloads merely to record default history.

### 17.1. Useful Metrics

- Rate of requests **omitting** each key field by API version.
- Rate of default application by source/policy.
- Validation error rate for `null`, empty enums, empty query params, or wrong types.
- Adoption rate of default choices after policy changes.
- Impact on latency, cost, retries, and business outcomes when defaults change.

Metrics should be aggregated along dimensions that do not create unbounded cardinality or leak user data.

## 18. Integration Scenario: Scheduling Pickup

**Context:** An e-commerce platform submits a pickup request for order `ord_8245`. The API fields are:

| Field | When omitted | When client sends a specific value |
| --- | --- | --- |
| `orderId` | **Error** because required. | Must be an existing order with access rights. |
| `serviceLevel` | Pick `STANDARD` per v1 policy. | Accepts only `STANDARD`, `EXPRESS`, `SAME_DAY`. |
| `notifyRecipient` | `false`. | Both `true` and `false` are meaningful instructions. |
| `pickupWindow` | Pick earliest operationally available window and snapshot at acceptance. | Must be a valid window by date, region, and permissions. |
| `customerNote` | No note. | `""` may mean clear/no note; `null` handled per published schema. |
| `tenantId` | Derived from authenticated identity; **cannot** expand access. | If API supports tenant selection, enforce separate permission check. |

### 18.1. Happy Path

```mermaid
flowchart TD
    A[Client sends request] --> B[Parse JSON and authenticate]
    B --> C{Required fields present?}
    C -- No --> E[Schema validation error]
    C -- Yes --> D[Check types, permissions, and bounds]
    D --> F{Submitted values valid?}
    F -- No --> E
    F -- Yes --> G[Apply defaults for permitted absent fields]
    G --> H[Check invariants on effective request]
    H --> I{Eligible for processing?}
    I -- No --> E
    I -- Yes --> J[Persist intent + effective values + policy version]
    J --> K[Return 202 + lookup ID]
    K --> L[Worker processes locked effective values]
```

If a request times out before receiving a response, the client must reuse the same intent and idempotency key/lookup path per contract. Never recompute dynamic defaults for the same intent solely because the client missed the 202.

### 18.2. Updating After Creation

After the request is recorded, the user wants to change **only** the note and disable notifications. If the API supports Merge Patch:

```http
PATCH /v1/shipment-requests/srq_8245_1 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "request-v3"

{
  "notifyRecipient": false,
  "customerNote": "Giao tại quầy lễ tân"
}
```

Under Merge Patch semantics, `serviceLevel` and `pickupWindow` **must not be re-defaulted** just because they are absent from the update document. If edits are forbidden once the shipment is dispatched, the server must return an appropriate state error; a JSON-valid patch does not guarantee business validity.

## 19. Given–When–Then Acceptance Criteria

The criteria below express **observable behavior** of the example API without imposing a specific framework or DB.

### AC-01 — Absent Field Uses Right Default on Create

```gherkin
Given API v1 specifies serviceLevel defaults to STANDARD when absent
And orderId and required fields are validly supplied
When client sends POST creating a shipment request without the serviceLevel key
Then provider applies effective serviceLevel equal to STANDARD
And response or status API lets consumer inspect the locked value
And provider does not interpret absence as null or an unexpected error
```

### AC-02 — Explicit False Is Not Flipped to True

```gherkin
Given notifyRecipient defaults to false when omitted
When client sends notifyRecipient equal to false
Then effective notifyRecipient remains false
And system does not use truthy/falsy fallbacks to replace false with another value
```

### AC-03 — Explicit Null Rejected If Schema Disallows It

```gherkin
Given serviceLevel is a string enum and does not accept null
When client sends serviceLevel equal to null
Then API returns a validation error per contract
And does not treat null as absent to apply STANDARD
And records no invalid business intent
```

### AC-04 — Query Param Zero Not Treated as Absent

```gherkin
Given pageSize defaults to 20 when omitted and is valid from 1 to 100
When client sends GET /v1/orders?pageSize=0
Then API returns a range error per contract
And does not silently substitute pageSize 20
```

### AC-05 — Merge Patch Absence Keeps Other Fields Unchanged

```gherkin
Given shipment preferences have serviceLevel EXPRESS and notifyRecipient true
When client sends Merge Patch with only notifyRecipient false
Then notifyRecipient becomes false
And serviceLevel remains EXPRESS
And provider does not apply default STANDARD to fields omitted from the patch
```

### AC-06 — Merge Patch Null Removes Member per Format

```gherkin
Given shipment preferences have deliveryNote as a string
And contract permits removing deliveryNote
When client sends JSON Merge Patch with deliveryNote equal to null
Then the deliveryNote member is removed per merge patch semantics
And API does not silently interpret this as an empty string
```

### AC-07 — PUT Does Not Silently Keep Missing Fields Outside Contract

```gherkin
Given PUT /v1/shipments/{id}/preferences requires a full representation
When client sends PUT with only notifyRecipient and omits required serviceLevel
Then API rejects the incomplete representation
And does not overwrite or reset other fields
```

### AC-08 — Dynamic Default Stable Across Same-Intent Retries

```gherkin
Given API accepted intent K and selected effective pickupWindow W1
And the first HTTP response was lost on the network
When client resends the same payload and idempotency key K within the supported TTL
Then system returns the status of the same intent K
And pickupWindow remains W1
And does not pick a new window W2 merely because time passed
```

### AC-09 — Missing Tenant Does Not Expand Access Scope

```gherkin
Given consumer is authenticated in tenant A
When client calls GET /v1/orders without tenantId
Then API reads only resources within authorized tenant A scope
And does not treat missing tenantId as all tenants
```

### AC-10 — Default Changes Governed by Contract

```gherkin
Given legacy consumer uses API v1 with default serviceLevel STANDARD
And provider releases a new policy choosing EXPRESS for opt-in consumers
When legacy consumer still sends v1 requests without serviceLevel
Then legacy consumer receives STANDARD behavior through the committed compatibility window
And opt-in consumers apply the new policy per published version
```

### AC-11 — SDK Does Not Accidentally Override “Let Server Decide”

```gherkin
Given tenant has policy default serviceLevel EXPRESS
And consumer did not choose an explicit serviceLevel
When SDK serializes the shipment creation request
Then SDK leaves serviceLevel absent if contract delegates selection to the server
And provider applies EXPRESS per tenant policy
```

## 20. Practice Exercise: Learner Profile and Certificate Issuance API

**Context:** A learning platform has `POST /v1/certificate-requests` to request certificate issuance and `PATCH /v1/learners/{id}` to update profiles. Certificate issuance runs asynchronously. Several fields can be omitted:

- `certificateLanguage`: if missing, use the learner's chosen valid language; otherwise use `vi-VN`.
- `sendEmail`: if missing, default to `false` to prevent unexpected emails.
- `completionAttemptId`: required, identifying a valid completion attempt.
- `displayName` on profile: if omitted in PATCH, unchanged; if removal is needed, follow media type and contract.
- `issuedAt`: recorded by the server upon successful issuance; clients cannot set it.
- `certificateTemplate`: if missing, select template based on the verified course/policy and record template version.

**Tasks:**

1. Build a presence matrix for `certificateLanguage`, `sendEmail`, `completionAttemptId`, and `displayName` across absent, null, empty, `false`, and valid values.
2. Propose JSON request and response containing **effective language**, **effective template**, `policyVersion`, and `issuanceRequestId`.
3. Write the differences among POST create request, PUT replace profile (if supported), JSON Merge Patch, and JSON Patch.
4. When a `202` response is lost and the client retries with the same idempotency key, how do you preserve the locked default language/template?
5. If a user changes profile language after the request was accepted yet before PDF generation, **at which time** is the language taken? Propose a rule and rationale.
6. When older clients do not know about `sendEmail`, how do you ensure upgrading versions does not accidentally trigger emails?
7. Write test criteria for a client sending `sendEmail: false`, a case `certificateLanguage: null`, and a Merge Patch leaving other fields untouched.
8. Identify the authoritative sources of tenant, profile language, issuance timestamp, and action permissions.

### 20.1. Suggested Solution

A minimal request:

```http
POST /v1/certificate-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cert-completion-cmp_123

{
  "completionAttemptId": "cmp_123"
}
```

The provider can lock and return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_123

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "PENDING",
  "effectiveRequest": {
    "certificateLanguage": "vi-VN",
    "sendEmail": false,
    "certificateTemplate": "tpl_course_v4"
  },
  "defaultPolicyVersion": "certificate-defaults-v1"
}
```

If a learner changes language after the provider accepted the request, a reasonable policy is **keeping the language locked at acceptance time**, so retries and workers yield stable outputs. Yet if business rules prefer reflecting the latest setting **at issuance time**, that can also be a valid policy; it must be publicly locked down, audited, and tested.

Never use `clientRequestId`, `idempotencyKey`, or `traceId` in place of the issued certificate ID. Each identifier has a distinct responsibility.

## 21. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Assuming every optional field has a default. | Clients do not know which fields are auto-filled. | Explicitly document “absent → ...” or “absent → no value”. |
| Treating `null` as “not sent”. | Delete/set-null/reject get confused. | Separate presence and value; check media type. |
| Using `x || default` for Booleans, numbers, and strings. | `false`, `0`, `""` get overwritten. | Explicitly check presence and valid values. |
| Using `??` when null has distinct meaning. | Null turns into an unintended default. | Distinguish null from omitted via key check. |
| Applying POST defaults to PATCH. | Updating one field resets others. | Separate create and partial-update schemas/mappings. |
| Assuming PUT missing fields always keep old values. | Overwrites lose data on replacement. | Enforce full PUT contract; use PATCH for partial changes. |
| Assuming JSON Merge Patch null always means “set null”. | Accidentally deletes members. | Follow RFC 7396; use JSON Patch if literal null is needed. |
| Silently turning query `pageSize=0` into 20. | Clients struggle to catch input errors. | Default only when truly absent; invalid → validation error. |
| Omitted tenant ID → view all tenants. | Multi-tenant data leak. | Derive tenant from auth context; enforce permissions independently. |
| Using locale to default currency/timezone. | Wrong schedules or amounts. | Each quantity has its own data source and rules. |
| SDK auto-fills defaults when server owns them. | Tenant policy bypassed; client loses “let server choose”. | Document which side decides defaults. |
| Changing defaults without changing schema and calling it compatible. | Costs, results, pagination, and UI shift unexpectedly. | Assess behavioral breaking changes; version/policy appropriately. |
| Recomputing dynamic defaults on every retry. | Same intent yields different outcomes; hard to reconcile. | Snapshot effective values on acceptance. |
| Writing `default` in OpenAPI and assuming validators fill it in. | Documentation diverges from runtime behavior. | Implement defaults intentionally and test end-to-end. |
| Assuming ETag removes the need for omitted-field rules. | Prevents some lost updates yet can still reset fields wrongly. | Combine ETag with PUT/PATCH semantics. |
| Omitting effective values when defaults affect money/permissions/service. | Consumers do not know what the system actually selected. | Return effective values or appropriate lookup/audit paths. |

## 22. Pre-Release Checklist for API Defaults

- [ ] Every field documents **required vs. optional per operation**.
- [ ] Absent, null, empty string, zero, false, empty array/object, and valid values are distinguished.
- [ ] Default rules explicitly state **trigger conditions**, not just a sample value.
- [ ] Ownership of default application is clear: server, SDK, tenant policy, or user preference.
- [ ] Defaults are classified as static, dynamic, contextual, or derived.
- [ ] Critical defaults have a **resolution point** and are persisted with business state.
- [ ] For GET/query, empty params, 0, wrong types, duplicates, and bounded pagination are handled.
- [ ] For headers, missing `Accept`, `Content-Type`, or `If-Match` is not confused with an arbitrary default.
- [ ] For POST, auto-initialized, required, and server-managed fields are distinguished.
- [ ] For PUT, full-representation/replacement rules and dropped-field risks are defined.
- [ ] For PATCH, media type and omitted/null semantics are locked; creation defaults are never applied to patches.
- [ ] Defaults never escalate privileges, expose sensitive data, or widen tenant scope.
- [ ] Validation separates missing from invalid; corrupted input is never silently replaced with a default.
- [ ] OpenAPI/schemas match runtime; `default` annotations are not assumed self-executing.
- [ ] SDKs and backend agree on **let server choose** vs. **explicit client selection**.
- [ ] Idempotency/retries do not alter dynamic defaults once an intent is recorded.
- [ ] Responses or status APIs expose important effective values and policy/version when needed.
- [ ] `false`/`0`/`""`/`null`/omitted, boundary values, and concurrent updates are tested.
- [ ] Default changes are evaluated as **contract changes**, even when JSON schemas stay identical.
- [ ] Appropriate metrics/audits exist to investigate wrong defaults without logging personal data.
- [ ] Given–When–Then criteria cover create, query, PUT, PATCH, security, retry, and legacy consumer compatibility.

**Key takeaway:** in API design, **omitting a parameter** does not mean **sending an empty value**, nor does it mean “the server always uses one fixed default”. The meaning of absence depends on **the operation type, parameter location, media type, resource state, and business contract**. A reliable API must define **when defaults apply, who decides, and how effective values are locked and verified**, while preventing unintended overwrites, privilege escalation, inconsistent retries, and incompatible behavioral changes across integrated systems.