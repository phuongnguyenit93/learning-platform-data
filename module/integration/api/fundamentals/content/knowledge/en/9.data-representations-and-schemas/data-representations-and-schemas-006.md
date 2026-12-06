# Distinguishing Required Properties, Optional Properties, and Default Values

## 1. What Does an Omitted Field in JSON Mean?

Suppose a sales application calls an order creation API. The user selects two products without choosing a delivery type. The backend might apply standard delivery; however, if the client does not send `currency`, should the server infer VND from network location? And when a client sends `"note": null`, is that a request to delete the note, an unentered note, or an invalid value?

These questions cannot be answered merely by inspecting JSON. Both systems must agree on a **schema contract**: which properties must be present, which properties may be omitted, whether `null` is allowed, and how the server/client behaves when a value is not provided.

This lesson belongs to the chapter **Data Representations and Schema Contracts** in `INTEGRATION_API_FUNDAMENTALS`. In a module establishing the foundation of designing APIs as communication contracts between systems, distinguishing these properties directly affects request–response structure, validation, HTTP status codes, security, reliability, performance, version evolution, and compatibility.

After this lesson, learners will be able to:

1. Distinguish **required (must be present)**, **optional (may be omitted)**, **nullable (allows JSON null)**, and **default (a default value documented or applied)**.
2. Write JSON Schema/OpenAPI definitions that accurately express these constraints, including nested objects and conditional fields.
3. Design request, response, POST, PUT, and PATCH behavior when fields are omitted or carry `null`.
4. Specify whether the server or client **actually applies the default**, when it happens, and how to test it.
5. Assess security risks, version compatibility, and business bugs when field semantics are undocumented.

## 2. Four Concepts That Must Not Be Conflated

### 2.1. Required Properties (*required*)

A **required** property means its corresponding key **must appear** in the object being validated against the schema. In JSON Schema, this is expressed via the `required` list at the **containing object level**, not via a `required: true` flag inside the property itself.

Example:

```json
{
  "type": "object",
  "required": ["customerId"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    }
  }
}
```

Input `{}` is invalid because the `customerId` key is missing. Input `{"customerId":null}` is also invalid, **because its type is not `string`**, not because the key is missing. Input `{"customerId":""}` has the key, yet fails `minLength: 1`.

**`required` only checks presence; value validity still depends on other constraints.**

### 2.2. Optional Properties (*optional*)

An **optional** property may be absent. When present, it must still satisfy its own schema.

```json
{
  "type": "object",
  "properties": {
    "giftWrap": {
      "type": "boolean"
    }
  }
}
```

Under this schema:

- `{}` is valid because `giftWrap` is not required.
- `{"giftWrap":false}` is valid.
- `{"giftWrap":true}` is valid.
- `{"giftWrap":null}` is **invalid** because `null` is not a boolean.

Omitting a field differs from sending a value of the wrong type. Clients should also not interpret an optional property as "the server will definitely populate it" unless the contract explicitly specifies that behavior.

### 2.3. Nullable Values (*allowing null*)

In JSON, `null` is a specific value. A **nullable** field is one whose schema permits that value.

With JSON Schema 2020-12 and OpenAPI 3.1 using JSON Schema-based syntax:

```json
{
  "type": "object",
  "properties": {
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  }
}
```

`{}`, `{"note":"Deliver during business hours"}`, and `{"note":null}` are all valid. However, **these three cases can carry different business meanings**.

If a field must be present yet still allowed to take `null`:

```json
{
  "type": "object",
  "required": ["middleName"],
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  }
}
```

`{}` is invalid, whereas `{"middleName":null}` is valid. This demonstrates that **required and nullable are two independent axes**.

### 2.4. Default Values (*default*)

A default value is a value **defined to be used when a value is missing**, according to the rules of the system or library. In JSON Schema, the `default` keyword is an **annotation**: it describes a suggested value, while **standard validation does not automatically insert keys or mutate input data**.

Example:

```json
{
  "type": "object",
  "properties": {
    "deliveryPriority": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "default": "STANDARD"
    }
  }
}
```

Under this schema, `{}` **remains a valid object without `deliveryPriority`**. A JSON Schema validator must not be assumed to insert `"deliveryPriority":"STANDARD"` as a mandatory side effect of `default`. If the API wants to apply a default when the client omits a field, **the server must implement and publish that behavior** or use tooling explicitly configured to populate defaults.

> Quick rule of thumb: **`required` states whether the key must appear; `type` states which values are allowed; `default` documents the expected value when input is absent under a convention, without guaranteeing value insertion occurs automatically.**

## 3. Comparison Table: Missing Field, Null, and Valid Values

Consider a request with an optional `note` field (string or `null`) and an optional `deliveryPriority` field that is **not nullable**:

| Input | Key `note` present? | Value of `note` | Potentially valid? | Key takeaway |
|---|---:|---|---|---|
| `{}` | No | Absent | Yes | Not the same as `note = null`. |
| `{"note":null}` | Yes | `null` | Yes if null is allowed | May mean "no note" or "delete note" depending on the operation. |
| `{"note":""}` | Yes | Empty string | Yes unless empty is forbidden | Not automatically equivalent to `null`; needs business rules. |
| `{"note":"Deliver after 18:00"}` | Yes | Non-empty string | Yes if validation passes | Explicit value from the client. |
| `{"deliveryPriority":null}` | Yes | `null` | No | Schema only permits `STANDARD` or `EXPRESS`. |
| `{"deliveryPriority":"STANDARD"}` | Yes | String in enum | Yes | Client explicitly requested this value. |
| `{"deliveryPriority":"SAME_DAY"}` | Yes | String outside enum | No | Must not silently fall back to default and ignore the error. |

Values `false`, `0`, `""`, `[]`, and `{}` are all **distinct from JSON `null` and from a missing key**. Especially in request-handling code, checks like "if falsy, fill in default" can accidentally turn **`false` into `true`**, **`0` into 20**, or erase a user's intent to clear a list.

Incorrect pseudocode example:

```text
if not request.giftWrap:
    request.giftWrap = true
```

That condition treats both `false` and an absent field identically. Clearer contract handling:

```text
if key "giftWrap" is absent:
    effectiveGiftWrap = false
else:
    validate request.giftWrap is boolean
    effectiveGiftWrap = request.giftWrap
```

Never use a truthy/falsy check to decide whether a key exists.

## 4. Complete JSON Schema Example for an Order Creation Request

Below is a **JSON Schema Draft 2020-12** example for `POST /v1/orders`. The schema uses `required`, `properties`, `type`, `enum`, and `default`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["customerId", "currency", "items"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": {
            "type": "string",
            "minLength": 1
          },
          "quantity": {
            "type": "integer",
            "minimum": 1
          }
        },
        "additionalProperties": false
      }
    },
    "deliveryPriority": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "default": "STANDARD"
    },
    "giftWrap": {
      "type": "boolean",
      "default": false
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
```

### 4.1. Reading the Contract Property by Property

| Field | Required? | Allows null? | Documented default | Semantics assumed by the API |
|---|---:|---:|---|---|
| `customerId` | Yes | No | No | Identifies the customer authorized to place the order. |
| `currency` | Yes | No | No | Client must specify currency explicitly; do not guess from IP/locale. |
| `items` | Yes | No | No | Must contain at least one valid element. |
| `items[].productId` | Yes within each item | No | No | Must identify the product. |
| `items[].quantity` | Yes within each item | No | No | Must be an integer of 1 or more. |
| `deliveryPriority` | No | No | `STANDARD` | Server may apply `STANDARD` when omitted if defined by the contract. |
| `giftWrap` | No | No | `false` | Server may choose no gift wrap when no choice is supplied. |
| `note` | No | Yes | No | If present, only accepts a string up to 500 characters or `null`. |

**Note:** `additionalProperties: false` blocks undeclared keys in this example, while also making the schema stricter when new fields are added. Choosing whether to reject unknown fields or accept extensions must follow the API's security and compatibility policy; do not apply one choice blindly to all contracts.

### 4.2. Valid Inputs

Minimal schema-valid request:

```json
{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

Request explicitly specifying optional fields:

```json
{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "deliveryPriority": "EXPRESS",
  "giftWrap": false,
  "note": null
}
```

Sending `giftWrap` explicitly as `false` can matter for auditing: a client actively declining gift wrap differs from a client making no choice and the server applying a default. If business rules must tell them apart, the system must record the origin of the decision; looking only at the effective value `false` is insufficient.

### 4.3. Invalid Inputs and Reasons

| Abbreviated input | Reason it is invalid |
|---|---|
| `{"customerId":"c_17","items":[...]}` | Missing required `currency`. |
| `{"currency":"VND","items":[...]}` | Missing required `customerId`. |
| `{"customerId":null,"currency":"VND","items":[...]}` | Key `customerId` is present with the wrong type. |
| `{"customerId":"c_17","currency":"VND","items":[]}` | `items` fails `minItems: 1`. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204"}]}` | Missing `quantity` in array element. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":0}]}` | `quantity` is below minimum. |
| `{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":1}],"giftWrap":null}` | `giftWrap` is not nullable. |
| Extra `"isAdmin":true` | `additionalProperties: false` rejects undeclared fields. |

A request passing JSON Schema **is not guaranteed to be accepted by business logic**: `customerId` may not belong to the caller, the product may be discontinued, stock may be insufficient, or prices may be invalid. Schema validation is one contract layer, not a substitute for **authentication, authorization, and domain rules**.

## 5. Default in Schema Is Not Automatic Server Behavior

### 5.1. Separating Documentation, Validator, and Business Logic

Three independent steps:

1. **Schema declaration:** `"default":"STANDARD"` documents the suggested default value for `deliveryPriority`.
2. **Validation:** checks the key (if present), type, and enum; a missing key does not make the validator insert `STANDARD`.
3. **Request handling:** the server—**if specified by the contract**—applies `STANDARD` when the key is absent, then uses that result to calculate fees and save the order.

Some frameworks can be configured to auto-populate defaults during deserialization/validation; others do not. **Never assume tooling is already doing this work.** Test requests with omitted fields and verify the final data persisted by the system.

### 5.2. API Default Decision Table

For string enum `deliveryPriority`:

| Input | Example API behavior | Why? |
|---|---|---|
| Key omitted | Server applies `STANDARD` | Contract publishes default when absent. |
| `"deliveryPriority":"STANDARD"` | Use `STANDARD` | Valid value sent by the client. |
| `"deliveryPriority":"EXPRESS"` | Use `EXPRESS` | Valid value sent by the client. |
| `"deliveryPriority":null` | Reject in validation | Not nullable; do not treat `null` as a fallback signal. |
| `"deliveryPriority":"OVERNIGHT"` | Reject in validation | Not in enum; do not silently rewrite to `STANDARD`. |

Contract rules must specify whether **absence** alone triggers the default or whether other cases are allowed. "Smart fallbacks" turning `null`, empty strings, and unrecognized values into `STANDARD` can hide client bugs or alter business intent.

### 5.3. Client Default and Server Default Can Differ

A UI form may display `STANDARD` as its default choice. The client can either send `"deliveryPriority":"STANDARD"` explicitly or omit the field and let the server apply it. Both approaches produce the same order state when designed to match.

However, if an older client expects `STANDARD` while the server changes its default to `EXPRESS`, a client **explicitly sending `STANDARD`** preserves old behavior, whereas a client **omitting the field** will have its behavior changed. Thus, the source of defaults and how clients send data are part of **business compatibility**, not just schema syntax.

### 5.4. Conditional Defaults Need Extra Documentation

For example, the default shipping method may depend on destination address and item type. A static `default` field cannot express "if the address is on an island, choose a different method." Document such rules in business/API docs, return the effective selected value in the response, and never force clients to guess the outcome.

For money, currency, access permissions, or choices with legal impact, it is usually better to **require an explicit choice** than silently pick a default from the environment. Not every default is safe.

## 6. Each HTTP Operation Has Different Missing-Field Semantics

### 6.1. POST Creation: Omitted Fields May Trigger Defaults

A minimal request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

If the server contract defines `deliveryPriority` defaulting to `STANDARD` and `giftWrap` defaulting to `false`, the response can publish **the effective stored values**:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "o_204",
  "status": "CREATED",
  "customerId": "c_17",
  "currency": "VND",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "deliveryPriority": "STANDARD",
  "giftWrap": false,
  "totalAmount": 350000
}
```

The response includes `deliveryPriority` and `giftWrap` **not because JSON Schema inserted them**, but because the server applied and published them per the contract. Fields `id`, `status`, and `totalAmount` are server-managed data and must not be writable by clients by default.

### 6.2. PUT Resource Replacement: Omitted Fields Do Not Automatically Mean "Keep Unchanged"

PUT carries the semantics of creating or replacing the state of the **target resource** with the sent representation. If a property is omitted from a PUT request, clients should not assume the server will keep the old value like PATCH.

Example preferences resource:

```http
PUT /v1/preferences/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "locale": "vi-VN",
  "theme": "dark"
}
```

The contract must define whether `notificationsEnabled` is required in the PUT representation and how the server handles omitted fields (reject, reset to default, etc.). **Do not use PUT as an implicit field-by-field merge** and call that standard semantics. When responses contain server-managed fields that clients cannot send, build a separate PUT request schema and state clearly how post-replacement state is determined.

### 6.3. PATCH Partial Update: Omitted Fields Usually Mean Unchanged

With **JSON Merge Patch** (`application/merge-patch+json`), fields omitted from the patch document remain unchanged per format rules; fields with value `null` **remove the member** from the object per RFC 7396.

Suppose an order currently has `note`:

```json
{
  "id": "o_204",
  "note": "Call before delivery",
  "giftWrap": true
}
```

PATCH updating only the note:

```http
PATCH /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "order-o_204-v2"

{"note":"Deliver during business hours"}
```

Under Merge Patch, `giftWrap` is unchanged. Sending `{"note":null}` removes the `note` field per the format. This is **not identical** to a POST order creation where `note: null` might simply mean "no note provided." The same JSON shape can carry different semantics because **the HTTP method and media type differ**.

With **JSON Patch** (`application/json-patch+json`), the `replace` operation can set a value to `null` if the schema permits it:

```json
[
  {"op": "replace", "path": "/note", "value": null}
]
```

In JSON Patch, this replaces the value with `null`, **not a `remove` operation**. To remove it, use `{"op":"remove","path":"/note"}` under RFC 6902's existing-path rules.

### 6.4. GET Response: Properties May Be Absent Due to Permissions or State

A response might omit `trackingNumber` before a shipment is created, or only expose `paymentSummary` when the caller has sufficient permissions. The API must document:

- Is the response property always present or only in certain states?
- Does absence mean "none," "not applicable," "not authorized to know," or "not yet calculated"?
- If `null` is used, how does `null` differ in meaning from an absent property?
- Is the default value actually present in the response, or merely a fallback the client should display when missing?

When a response has `"trackingNumber": null`, clients must interpret it according to **the published contract**; JSON alone does not explain all reasons why a value is `null`.

## 7. Required in Requests and Required in Responses Do Not Have to Match

Never reuse a single shared schema across all operations and assume identical `required` lists and write permissions. Example:

| Field | `POST /orders` request | `GET /orders/{id}` response | Why? |
|---|---|---|---|
| `customerId` | Required | Required if published by contract | Client specifies customer; server verifies permission. |
| `currency` | Required | Required | Avoids unsafe implicit currency assumptions. |
| `items` | Required | Required | Requires valid item list and consistent representation. |
| `deliveryPriority` | Optional, server applies default | Required after creation in example | Server has determined an effective value. |
| `giftWrap` | Optional, server applies default | Required after creation in example | Server has finalized the effective choice. |
| `note` | Optional, nullable | Optional/nullable per response rules | Note may be absent or deleted. |
| `id` | Not writable by client | Required | Server issues the identifier. |
| `status` | Not writable by client | Required | Server owns business state. |
| `totalAmount` | Not writable by client | Required once calculated | Prevent clients from forging payable amounts. |

A **response schema** might use:

```json
{
  "type": "object",
  "required": ["id", "status", "currency", "items", "deliveryPriority", "giftWrap"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"},
    "currency": {"type": "string"},
    "items": {"type": "array"},
    "deliveryPriority": {"type": "string"},
    "giftWrap": {"type": "boolean"},
    "note": {"type": ["string", "null"]}
  }
}
```

This is an illustrative partial schema; real validation requires full definitions for nested structures and status types. The key point is that **"optional in request" does not imply "optional in response."** The server can populate fields before returning the representation. Conversely, having a read-only field in the response does not mean the client may send it in a request.

### readOnly and writeOnly in OpenAPI

OpenAPI provides annotations like `readOnly` and `writeOnly` to express property visibility by communication direction. For example, a server-assigned `id` is read-only; a `password` sent during account creation can be write-only and never returned.

However, when combining `required` with `readOnly`/`writeOnly`, follow the **semantics of your OpenAPI version** and do not confuse a shared documentation schema with security enforcement. Marking `readOnly` in OpenAPI docs **does not stop a malicious client from sending that field**. The server must still enforce an allowlist of writable fields.

A clearer approach is defining separate **CreateOrderRequest**, **UpdateOrderRequest**, and **OrderResponse** schemas while reusing shared sub-schemas where appropriate.

## 8. OpenAPI 3.0 and OpenAPI 3.1: Watch Nullable Syntax

In OpenAPI **3.1**, the Schema Object is based on JSON Schema 2020-12, allowing union types such as:

```yaml
note:
  type:
    - string
    - "null"
  maxLength: 500
```

In **OpenAPI 3.0**, nullable fields are typically written as:

```yaml
note:
  type: string
  nullable: true
  maxLength: 500
```

Do not copy `nullable: true` from an OAS 3.0 document into OAS 3.1 and assume all JSON Schema 2020-12 validators interpret it identically. `nullable` is not a standard JSON Schema 2020-12 validation keyword.

### OpenAPI 3.1 Illustration for Order Creation Request

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
                - customerId
                - currency
                - items
              properties:
                customerId:
                  type: string
                  minLength: 1
                currency:
                  type: string
                  enum: [VND, USD]
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [productId, quantity]
                    properties:
                      productId:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
                deliveryPriority:
                  type: string
                  enum: [STANDARD, EXPRESS]
                  default: STANDARD
                giftWrap:
                  type: boolean
                  default: false
                note:
                  type: [string, "null"]
      responses:
        "201":
          description: Order created
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        "400":
          description: Invalid request
```

This is a **minimal structural example** focusing on `required`, `type`, and `default`, not a complete Orders API contract. Real response schemas, access controls, errors, size limits, idempotency, and business rules must be added before implementation.

Important note: `requestBody.required: true` in OpenAPI means **the request body must be present**, which is distinct from `schema.required` stating **which properties must exist inside the body object**.

## 9. Conditionally Required Fields: Not All Rules Apply Unconditionally

Some properties are required only when another field has a specific value. For example:

- If `deliveryMethod = "DELIVERY"`, `deliveryAddress` is required.
- If `deliveryMethod = "PICKUP"`, no delivery address is needed, though `pickupPointId` may be required.

Do not place both `deliveryAddress` and `pickupPointId` into unconditional `required`, as that would force clients to send both even when choosing only one fulfillment method.

JSON Schema can use `if`/`then` to express dependencies:

```json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {
      "type": "string",
      "enum": ["DELIVERY", "PICKUP"]
    },
    "deliveryAddress": {
      "type": "object",
      "required": ["city", "country"],
      "properties": {
        "city": {"type": "string", "minLength": 1},
        "country": {"type": "string", "minLength": 2}
      }
    },
    "pickupPointId": {
      "type": "string",
      "minLength": 1
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {"deliveryMethod": {"const": "DELIVERY"}},
        "required": ["deliveryMethod"]
      },
      "then": {"required": ["deliveryAddress"]}
    },
    {
      "if": {
        "properties": {"deliveryMethod": {"const": "PICKUP"}},
        "required": ["deliveryMethod"]
      },
      "then": {"required": ["pickupPointId"]}
    }
  ]
}
```

The schema above **requires** an address for `DELIVERY` and a pickup point for `PICKUP`; it **does not yet forbid** clients from also sending fields for the other option. If the business wants to prohibit irrelevant fields, add appropriate constraints or business validation.

### Other Dependency Rules

- `dependentRequired` can express: when property A is present, these other properties are required as well.
- `oneOf` is useful when a model has mutually exclusive variants and each variant has a clear schema.
- `minProperties`, `minItems`, and `minLength` ensure values carry sufficient content rather than just "key exists."
- Relational business constraints such as "delivery date is not earlier than creation date" or "buyer is authorized to use the address" require server-side validation, since JSON Schema has no domain semantics over database records.

**Do not use defaults to bypass conditional requirements.** If `deliveryMethod` is omitted and no safe option exists, the API should reject the request instead of silently picking `DELIVERY` and then demanding an address the client never intended to provide.

## 10. Decision Flowchart for a Request Field

```mermaid
flowchart TD
    A[Read request object] --> B{Is the key present?}
    B -- No --> C{Required in this context?}
    C -- Yes --> D[Reject missing field]
    C -- No --> E{Does API have default rule when missing?}
    E -- Yes --> F[Server applies default per contract]
    E -- No --> G[Keep as not provided]
    B -- Yes --> H{Is value null?}
    H -- Yes --> I{Does schema allow null?}
    I -- No --> J[Reject invalid type]
    I -- Yes --> K[Apply null semantics per operation]
    H -- No --> L{Valid type, enum, and constraints?}
    L -- No --> M[Reject validation]
    L -- Yes --> N[Apply client-provided value]
    F --> O[Check permissions and business rules]
    G --> O
    K --> O
    N --> O
    O --> P{Invariants and permissions valid?}
    P -- No --> Q[Reject business/auth error]
    P -- Yes --> R[Persist transactionally and return result]
```

This diagram is a **decision model** for a request contract, not a mechanism automatically executed by every JSON library. At step `K`, the meaning of `null` depends on POST/PUT/PATCH and media type; JSON Merge Patch has deletion semantics different from a creation JSON request.

## 11. Validation, HTTP Error Codes, and Structured Error Responses

The server must validate at least three layers:

1. **Syntax:** the body is valid JSON and `Content-Type` is supported.
2. **Schema:** `required`, `type`, `nullable`, `enum`, lengths, numeric ranges, nested structures, and conditional constraints.
3. **Business and authorization:** is the user allowed to create an order for `customerId`, are products still active, are totals valid, and are invariants preserved?

Commonly used status codes:

| Status | Illustrative scenario | Client action |
|---|---|---|
| `400 Bad Request` | Malformed JSON syntax or request fails API syntactic rules | Fix the request. |
| `415 Unsupported Media Type` | Sending `text/plain` when endpoint requires JSON | Use the correct `Content-Type`. |
| `422 Unprocessable Content` | Valid JSON missing required fields, wrong enum, or failing validation per API convention | Fix the data; do not retry verbatim. |
| `401 Unauthorized` | Missing or invalid credentials | Handle authentication. |
| `403 Forbidden` | Valid token but not permitted to place order for that customer | Do not assume changing schema fields resolves permissions. |
| `409 Conflict` | Current resource/business state disallows operation | Re-read state or revise business intent. |
| `412 Precondition Failed` | `If-Match`/precondition no longer matches in conditional update | Fetch latest version and resolve conflict. |
| `429 Too Many Requests` | Rate limit exceeded | Throttle retries and honor `Retry-After` if present. |

There is no single rule forcing all schema errors to be `400` or `422`. An API must **pick a consistent policy and publish it in the contract**. Validation errors should never be silently replaced with defaults to return `200` and "just let it run," as that hides client bugs.

Example error response per RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "invalidParams": [
    {"name": "/currency", "reason": "required"},
    {"name": "/giftWrap", "reason": "expected boolean"}
  ]
}
```

`invalidParams` is an **API-defined extension member**, not a mandatory RFC 9457 field. Errors should pinpoint the exact path and reason without exposing secrets, sensitive values, or unnecessary internal structures. Specifically, when a property is both missing and required, reporting "required" differs from reporting "null value is not allowed."

## 12. Security Risks When Conflating Defaults, Optionality, and Write Permissions

### 12.1. Do Not Let Clients Modify Server-Owned Fields

Suppose a response contains:

```json
{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "isFraudReviewed": false
}
```

A client might observe these fields, yet must not be allowed to send:

```json
{
  "status": "PAID",
  "totalAmount": 1000,
  "isFraudReviewed": true
}
```

to alter business state. If the backend deserializes the entire request straight into a storage entity, **mass assignment** can occur. Use separate request schemas, field allowlists, and resource/field authorization, and reject attempts to update disallowed fields.

### 12.2. Security-Related Defaults Must Be Safe

For example, when creating an API key with an optional `scope` field: if the server defaults to `"scope":"admin"` when omitted, a client omitting `scope` receives elevated privileges unexpectedly. **Least privilege** demands restricted defaults or requiring explicit client selection when risk is high. Test **absent**, **`null`**, **empty string**, and **unrecognized** inputs; never let them all collapse into high privileges.

### 12.3. Do Not Rely on the UI to Enforce Safe Defaults

A web app may hide a checkbox or prefill a safe default, yet other clients can send requests directly. The server must enforce the committed defaults and validation itself rather than assuming all clients run the same form.

### 12.4. Avoid Information Leaks via Default Values

Defaults derived from IP address, time, location, or user records can produce different decisions and inadvertently reveal personal characteristics. If such behavior exists, govern privacy and document the data sources used. For critical data, prefer explicit input.

## 13. Impact on Compatibility and Schema Evolution

### 13.1. Adding a Required Field to a Request Usually Breaks Old Clients

An API currently accepts:

```json
{"customerId":"c_17","currency":"VND","items":[{"productId":"p_204","quantity":1}]}
```

If a new version requires `deliveryMethod` which older clients do not send, they will start receiving errors. Changing an **optional field to required in a request** is usually a **breaking change**.

A safer evolution path can be:

- Keep the new field optional with a **genuinely safe** default consistently applied by the server.
- Release a new contract version if explicit selection must be required.
- Announce migration deadlines, track the rate of clients still omitting the field, and run compatibility tests.

Do not add a default just to mask an important business change: if a decision affects money, permissions, or compliance, a new version and explicit consent may be more appropriate.

### 13.2. Adding Optional Fields Is Often Easier to Keep Compatible, Though Not Always

If clients/servers ignore unrecognized fields per the contract, adding optional fields is often easier to roll out gradually. However, for a request schema with `additionalProperties: false`, new clients sending the new field to an **old server** may be rejected. Conversely, old clients with strict parsers may fail when a new response adds fields.

Evaluate **compatibility direction**:

| Change | Old client → new server | New client → old server | Notes |
|---|---|---|---|
| Add optional request field with safe default | Usually keeps working | May be rejected if client sends field unknown to old server | Requires unknown-field policy and ordered rollout. |
| Add required request field with no migration path | Risk of failure | Not necessarily failing if old server ignores it | Usually a breaking change for old clients. |
| Change optional request field to required | Immediate failure risk | Does not solve old clients | Needs versioning or migration. |
| Change required request field to optional | Usually relaxes validation | New client omitting field may be rejected by old server | Old server may still require the field. |
| Add response field | May fail with overly strict client parsers | New client may not see field when calling old server | Client must handle the field not appearing yet. |
| Change response optional field to required | New server sends more consistently | New client may break if old server omits it | Verify rollout sequence. |
| Change default meaning or value | May alter outcome even with identical JSON request | Depends on old server | **Can break business compatibility** while remaining schema-valid. |
| Begin allowing `null` | Old clients may not handle `null` | Depends on rollout path | Relaxing server does not mean old clients accept it. |

### 13.3. Changing a Default Can Be a Hidden Breaking Change

For example, `deliveryPriority` defaults to `STANDARD` in version 1 and changes to `EXPRESS` in version 2. Old clients still send valid requests omitting the field, yet fees, SLAs, and business outcomes change. **Syntactic schema compatibility does not guarantee behavioral compatibility.**

Version the API or tie default selection to explicit rules; in some domains, preserving the old default for older clients is necessary. In particular, test both requests **explicitly sending the old value** and requests **omitting the field**.

### 13.4. Changing Requiredness in Responses Has Its Own Risks

If the server always returned `deliveryPriority` without marking it `required` in the schema, updating the schema to match reality might not change response bytes. Yet if a new code generator now treats the field as non-optional, new clients can still crash against old servers, stale caches, or exceptional states omitting the field. Contracts must reflect actual behavior and follow a proper rollout process.

## 14. Defaults, Consistency, and Performance Across Multiple Systems

### 14.1. All Instances Must Enforce the Same Policy

If an API runs across multiple server instances:

- Instance A uses default `STANDARD`.
- Instance B uses default `EXPRESS`.
- The client omits `deliveryPriority`.

Sending identical requests twice can yield different outcomes depending on which instance handles them. Centralize default configuration or version explicitly, and test and observe discrepancies during multi-version deployments.

### 14.2. Preserve Business Intent on Retry

A client sends an order creation POST omitting `deliveryPriority`, hits a timeout, and retries. If the default changes in the meantime, two executions can yield different outcomes unless the server uses an idempotency mechanism. For critical operations, the contract may require an `Idempotency-Key` and persist the **effective outcome** resolved on the first attempt so retries with the same intent do not cause extra side effects.

**Not receiving a response is insufficient to conclude the first request failed.** Having a valid schema alone does not solve deduplication, consistency, or distributed transactions.

### 14.3. Default Values for Query Parameters

In a list-reading API:

```http
GET /v1/products?sort=createdAt HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server might choose `limit=20` when the `limit` parameter is omitted and enforce `limit <= 100` per contract. Note that a query parameter **differs from a JSON property**; defaults and validation for queries are described in OpenAPI parameter definitions, rather than directly applying JSON body key logic.

Example requests:

- `GET /v1/products` — server applies limit 20 per contract.
- `GET /v1/products?limit=20` — client explicitly requests 20.
- `GET /v1/products?limit=0` — requires a policy: allow `0` or reject; do not treat `0` as "missing."
- `GET /v1/products?limit=abc` — wrong value type; return an error rather than defaulting to 20 unless the contract allows it.

Two different URIs can produce **different cache keys** at gateways/CDNs even if they resolve to the same semantics. If normalizing URLs or caching, do so deliberately while preserving pagination, `Vary`, permissions, and validators. Large defaults can also raise load and latency; choose based on client needs and system capacity.

### 14.4. The Server Should Expose Effective Values When Needed

If a request omits a field and the server applies a default, returning the **finalized value** in the response prevents clients from guessing. This is especially useful when defaults depend on policies, versions, or system conditions. Distinguish:

- **Raw input:** what did the client send?
- **Effective value:** what did the server actually select after defaults/validation?
- **Stored value:** what was ultimately recorded in the authoritative store?
- **Presented value:** what does the client display from the response representation?

These four concepts may match, though not always. Important audits should record the source of the choice when decisions must be explained.

## 15. Contract Testing with a Field-State Matrix

A test suite that only verifies "all fields present returns 201" is insufficient. Every field should be tested for **absent, null, empty value, valid type, wrong type, unknown enum, size boundaries**, and conditional contexts.

| Field/case | Input | Expectation |
|---|---|---|
| `customerId` required | Absent | Validation error per published status. |
| `customerId` required | `null` | Type error. |
| `customerId` required | `""` | `minLength` error. |
| `currency` required | Absent | Validation error, do not guess VND. |
| `items` required | `[]` | `minItems` error. |
| `items[].quantity` required | An item missing `quantity` | Error pointing to the corresponding array element. |
| `deliveryPriority` optional | Absent | Server actually applies `STANDARD` per contract. |
| `deliveryPriority` optional | `null` | Rejected; not treated as omitted. |
| `deliveryPriority` optional | `EXPRESS` | Uses the explicit choice, not overwritten by default. |
| `giftWrap` optional | Absent | Applies `false` if committed by server. |
| `giftWrap` optional | `false` | Keeps `false`, not falsy-coerced to `true`. |
| `note` optional nullable | Absent | Follows published POST semantics. |
| `note` optional nullable | `null` | Valid in POST if permitted; verify post-processing representation. |
| `note` optional nullable | String exceeding 500 chars | Rejected per limit. |
| Unknown fields disallowed | Extra `{"isAdmin":true}` | Rejected per schema/mass-assignment policy. |
| Conditional field | `deliveryMethod=DELIVERY` with no address | Error for missing conditional field. |
| PATCH Merge Patch | `note` omitted | Existing note remains unchanged. |
| PATCH Merge Patch | `"note":null` | Removes member per RFC 7396 if business permits. |
| PUT | Omitted field in replacement representation | Behaves per PUT contract, not treated as PATCH. |
| Multi-version | Old client omits new field | New server handles per compatibility policy. |
| Timeout after commit | Retry with same idempotency key | Does not create a second business side effect. |

Beyond validator tests, verify the **database/authoritative state**, response, audit logs, and API gateway path. An endpoint might return `201` yet fail to persist the documented default, or persist the right value while omitting a field promised as required in the response. Both are contract bugs.

## 16. Case Study Exercise: Course Enrollment API

A learning platform wants to provide:

```text
POST  /v1/enrollments
GET   /v1/enrollments/{id}
PATCH /v1/enrollments/{id}
```

Business requirements:

- `studentId` and `courseId` are required when enrolling.
- `enrollmentMode` is optional; if omitted, the system uses `SELF_PACED`; two valid values exist: `SELF_PACED`, `INSTRUCTOR_LED`.
- `reminderEnabled` is optional, defaulting to `false`.
- `mentorNote` is optional and can be a string or `null`.
- `status` is system-managed; clients cannot directly set it to `COMPLETED`.
- If `enrollmentMode` is `INSTRUCTOR_LED`, `cohortId` must be provided.
- When PATCHing `mentorNote` via Merge Patch, sending `null` deletes the existing note.
- Learners may only view and edit information permitted by policy; they cannot modify someone else's enrollment.

### Requests to Classify

**A. Minimal:**

```json
{"studentId":"s_11","courseId":"course_9"}
```

**B. Optional field with null:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":null,
  "reminderEnabled":false,
  "mentorNote":null
}
```

**C. Conditionally missing field:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":"INSTRUCTOR_LED"
}
```

**D. Attempt to set server-owned status:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "status":"COMPLETED"
}
```

**E. Explicit choices sent:**

```json
{
  "studentId":"s_11",
  "courseId":"course_9",
  "enrollmentMode":"INSTRUCTOR_LED",
  "cohortId":"cohort_5",
  "reminderEnabled":false
}
```

### Questions

1. Which requests are schema-valid as described? Which must be rejected and why?
2. Write a JSON Schema 2020-12 expressing `required`, `enum`, `default`, nullability, and the conditional `cohortId` constraint.
3. If the client omits `reminderEnabled`, does having `"default": false` in the schema already guarantee the database stores `false`?
4. Why must a request sending `reminderEnabled: false` not be handled identically to omitting the field?
5. Must `mentorNote: null` in POST and in PATCH Merge Patch carry the same semantics?
6. When adding a required `acceptTerms` field, what problems could old clients face? Should it silently default to `true`?
7. If a client times out after creating an enrollment and retries, what mechanism prevents duplicate enrollments?

### Suggested Solutions

- **A:** Structurally valid for required fields if the API applies defaults `SELF_PACED` and `false` on the server. The system must still verify enrollment permissions.
- **B:** Invalid because `enrollmentMode` is not nullable; `reminderEnabled: false` and `mentorNote: null` are valid on their own.
- **C:** Invalid because `INSTRUCTOR_LED` requires `cohortId`.
- **D:** Must be rejected or handled under anti-mass-assignment policy: `status` is system-owned, not a writable field in `CreateEnrollmentRequest`.
- **E:** Structurally valid if IDs and permissions are valid; `false` is an explicit value that must be preserved.
- **Default:** JSON Schema only documents defaults; the backend must implement applying and storing them properly. Test both responses and final stored data.
- **Null and PATCH:** In JSON Merge Patch, `null` requests deleting the member; a regular POST JSON may allow `null` to signify no note. The two semantics are not automatically identical.
- **Adding `acceptTerms`:** Never default to `true` for "compatibility," as this can represent significant legal/user consent. Establish a new version/explicit confirmation flow, notify clients, and store proper consent records.
- **Retry:** Clients need a stable intent identifier or idempotency key; the server deduplicates on the same intent and returns a retrievable result, without treating a lost response as a failure.

Extended exercise: write a test matrix for the six fields above covering `null`, empty strings, out-of-list enums, an older API version, and two concurrent POSTs with the same intent identifier.

## 17. Checklist Before Publishing a Schema

- [ ] Every **request property** specifies: required/optional, type, nullability, bounds, and write permission.
- [ ] Every **response property** has an explicit presence policy, independent of the request schema.
- [ ] Documentation specifies **when and where** defaults are actually applied; never confuse a JSON Schema annotation with server processing.
- [ ] **Absent, `null`, empty string, `0`, and `false`** are not accidentally conflated.
- [ ] Conditional fields are validated in context; business invariants have clear enforcement points.
- [ ] POST, PUT, and PATCH semantics are accurately documented, especially Merge Patch `null` and partial updates.
- [ ] Server enforces both field-level and object-level authorization; never mass-assign read-only fields.
- [ ] Request and response schemas have extension/compatibility strategies tested across old and new versions.
- [ ] Validation returns structured status and errors with paths and reasons without leaking sensitive data.
- [ ] Defaults carrying financial, authorization, or legal impact are carefully reviewed; require explicit choice when needed.
- [ ] Effective values are returned and traceable when tied to business decisions.
- [ ] Gateways, caches, multiple instances, and retries do not silently alter defaults or create duplicate side effects.
- [ ] Contract tests cover edge cases: missing, `null`, wrong type, invalid enum, conditionals, versions, and lost responses.

## 18. Key Takeaways

**Required, optional, nullable, and default are distinct concepts.** A `required` property must have the key present; an optional property may be absent; nullable permits JSON `null`; `default` in JSON Schema is an annotation and **does not insert data during validation**.

Field semantics also depend on the HTTP operation and media type: POST may apply defaults on omission, PUT typically describes replacement state, and PATCH with JSON Merge Patch preserves omitted fields while deleting fields set to `null`. A solid contract specifies **where defaults are applied, write permissions, validation, errors, returned state, and compatibility**, especially when data impacts money, security, or user permissions.

**References:** [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/) (required, type, default annotation); [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) (validation and annotation semantics); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (request/response schemas, version-specific keywords); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (POST, PUT, PATCH context and status codes); [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
