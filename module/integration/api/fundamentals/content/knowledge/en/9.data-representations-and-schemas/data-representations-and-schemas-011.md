# Examples of Valid Data, Boundary Data, and Invalid Data

## 1. Why Does a Schema Contract Need All Three Groups of Examples?

Two systems can agree "the API accepts JSON" and still interpret data differently. The caller sends `"quantity": "2"`, whereas the provider expects an integer; or sends `"quantity": 0`, which is a valid numeric type yet meaningless for inventory reservation. Worse, the caller sends a maximum quantity the documentation never stated and hits errors only at deployment time.

For an API to serve as a **verifiable communication contract**, beyond listing fields and types, it should provide three groups of examples:

1. **Valid data:** matches structure, satisfies constraints, and meets the scenario's business conditions.
2. **Boundary data:** sits at or right next to limits; some cases remain valid while others must be rejected.
3. **Invalid data:** violates syntax, schema, semantics, or business conditions; clearly states the reason and expected response behavior.

Tests that only send the "happy path" miss bugs involving `0`, `null`, empty arrays, oversized strings, expired dates, large numbers, and duplicate entries. Tests using only invalid data fail to confirm that **contract-valid boundary values** are accepted.

| Group | Question to answer | Example in Inventory Reservation API |
| --- | --- | --- |
| Valid | Does the server accept and process contract-compliant data? | Reserve 2 items with well-formed SKU codes |
| Valid boundary | Does the server accept exact min/max bounds? | Quantity `1` or `100` when range is 1–100 |
| Invalid boundary | Does the server reject immediately outside bounds? | `0` or `101` |
| Structural error | Does the client receive an actionable error? | `quantity` as string, missing `items` |
| Business error | Schema-valid data cannot be executed? | Actual available stock is insufficient |

In the chapter **Data Representations and Schema Contracts**, these examples connect JSON representation with HTTP request–response flows, errors, security, compatibility, and integration testing.

## 2. Building a Sample Contract Used Throughout This Lesson

Suppose a sales system calls the **Inventory API** to reserve stock for an order. Example contract:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-ORD-0001

{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 2}
  ],
  "requester": {
    "accountId": "ACC-091",
    "note": "Prefer warehouse nearest customer"
  },
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

Business assumptions: the client requests reserving one or more item types for an order; the server **checks permissions, stock, order state, and time limits** before creating a reservation. The `Idempotency-Key` header prevents duplicates if the API implements idempotency; its scope and retention window must be published separately.

### 2.1. Illustrative Field Rules and Conditions

| Field path | JSON type | Required? | Example constraints |
| --- | --- | --- | --- |
| `orderId` | `string` | Yes | `ORD-` followed by 4–12 uppercase letters A–Z or digits |
| `items` | `array` | Yes | 1–20 elements |
| `items[i].sku` | `string` | Yes | `SKU-` followed by exactly 4 digits |
| `items[i].quantity` | `integer` (per schema) | Yes | From `1` to `100`, inclusive |
| `requester` | `object` | Yes | Object representing requester context |
| `requester.accountId` | `string` | Yes | `ACC-` followed by exactly 3 digits |
| `requester.note` | `string` | No | If present: 1–200 characters per `minLength`/`maxLength` |
| `expiresAt` | `string` | No | RFC 3339 instant, per `format: date-time` |

Beyond the schema, this example business contract states:

- Callers may reserve stock only for an `accountId` authorized by their token; **never trust `accountId` in the body as proof of permission**.
- `orderId` must belong to an order eligible for reservation; each SKU may appear **only once** in `items`.
- Total quantities and available stock must satisfy warehouse policy; the per-item `quantity` cap **does not imply** stock is available.
- `expiresAt`, if sent, must be in the future and no more than 24 hours after the server's evaluation time; if omitted, the server applies a published default expiration policy.

Constraints such as "future relative to server clock," "order not cancelled," "no duplicate SKUs by key," and "sufficient stock" **cannot be derived from data types alone**. They require separate semantic/business validation and dedicated tests.

### 2.2. JSON Schema as a Structural Contract

A standalone JSON Schema **Draft 2020-12** for the request body:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateInventoryReservationRequest",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "items", "requester"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^SKU-[0-9]{4}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    },
    "requester": {
      "type": "object",
      "additionalProperties": false,
      "required": ["accountId"],
      "properties": {
        "accountId": {
          "type": "string",
          "pattern": "^ACC-[0-9]{3}$"
        },
        "note": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        }
      }
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

The schema above expresses **body constraints**: required fields, types, string patterns, element counts, and value bounds. It **does not describe** tokens, scopes, HTTP status codes, idempotency, inventory levels, or retry policies. Those belong to other layers of the API contract.

**Important note on `format`:** in JSON Schema Draft 2020-12, `format` may be only an **annotation**; whether it is enforced as an assertion depends on vocabulary, configuration, and validation library. If the API requires valid RFC 3339 timestamps, the provider must **enable format assertion or validate independently**; never assume declaring `format: "date-time"` makes every validator reject bad dates automatically.

`additionalProperties: false` here is an **intentional policy of the example API**. In APIs requiring flexible schema evolution, rejecting every new field can reduce backward compatibility; make this choice deliberately rather than mechanically.

## 3. Valid Data: More Than Just "Parseable JSON"

### 3.1. Minimal Valid Example

```json
{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 1}
  ],
  "requester": {
    "accountId": "ACC-091"
  }
}
```

This example passes schema constraints because:

- `orderId` matches the pattern and suffix length.
- `items` contains one element with both `sku` and `quantity`.
- `quantity = 1` sits exactly at the **valid lower bound**.
- `requester.accountId` matches the pattern.
- `note` and `expiresAt` are **optional**, so omitting them is valid.

This is **schema-valid**. To become a **business-successful** request, the token must also be valid, the caller authorized for `ACC-091`, order `ORD-0001` eligible for reservation, and at least one unit of `SKU-1024` in stock.

### 3.2. Full Valid Example in a Specific Context

```json
{
  "orderId": "ORD-ABCD1234",
  "items": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-2048", "quantity": 5}
  ],
  "requester": {
    "accountId": "ACC-091",
    "note": "Reserve stock for morning delivery order"
  },
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

Suppose the server receives this at **09:00 UTC on 2026-11-28**, both SKUs have sufficient stock, the order is open, and the caller is authorized: the expiration is one hour ahead of processing time, so the request can be accepted. If the exact same JSON is sent **after** 10:00 UTC, `expiresAt` no longer satisfies the "future" rule; valid in **data shape** yet invalid under **processing-time rules**.

This is a critical distinction: **business validity can depend on time and system state**, not only the JSON string.

### 3.3. A Success Response Must Also Have a Contract

For example, a successful reservation creation API can return:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/inventory-reservations/RSV-9027

{
  "reservationId": "RSV-9027",
  "orderId": "ORD-ABCD1234",
  "status": "ACTIVE",
  "reservedItems": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-2048", "quantity": 5}
  ],
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

`201 Created` indicates a resource was created; `Location` gives the new resource's URI. In an asynchronous workflow, the API might use `202 Accepted` and a progress-tracking URI, **never claiming "stock successfully reserved" merely because the command was queued**. Response types, statuses, and semantics must be documented and tested just like requests.

## 4. Boundary Data: Values Right At and Just Outside Limits

**Boundary-value analysis** picks values at limits and adjacent points. For an integer field in the closed interval `[1, 100]`, a minimal test set is usually `0, 1, 2, 99, 100, 101`. You do not need to test every integer from 1 to 100 to catch most `<`/`<=` or `>`/`>=` comparison bugs.

### 4.1. Boundaries of `quantity`

| `quantity` value | Schema result | Reason |
| --- | --- | --- |
| `-1` | Invalid | Below `minimum: 1` |
| `0` | Invalid | Outside lower bound |
| `1` | Valid | Inclusive **lower bound** |
| `2` | Valid | Just above lower bound |
| `99` | Valid | Just below upper bound |
| `100` | Valid | Inclusive **upper bound** |
| `101` | Invalid | Outside upper bound |
| `1.5` | Invalid | Not an integer value |
| `"1"` | Invalid | `string` type, not `integer` |
| `null` | Invalid | `null` type not allowed |

**Easily confused detail:** in JSON Schema, `integer` means **a numeric value with no fractional part**, not a syntactic requirement that the JSON number contain no decimal point. Representations like `1.0` or `1e0` have integer mathematical values; check how your validator handles them per spec rather than using naive string regexes to detect integers. When picking libraries in a specific language, check how parsers preserve numeric values and compatibility.

### 4.2. Boundaries of the `items` Array

Schema allows **1 to 20 elements**:

| Element count | Schema result | Reason |
| --- | --- | --- |
| `0` | Invalid | `minItems: 1` |
| `1` | Valid | Lower bound |
| `2` | Valid | Just above lower bound |
| `19` | Valid | Just below upper bound |
| `20` | Valid | Upper bound |
| `21` | Invalid | `maxItems: 20` |

You do not have to copy 20 JSON objects into docs manually. You can **generate boundary cases in code**:

```javascript
function requestWithItemCount(count) {
  return {
    orderId: "ORD-0001",
    items: Array.from({ length: count }, (_, i) => ({
      sku: "SKU-" + String(1000 + i).padStart(4, "0"),
      quantity: 1
    })),
    requester: { accountId: "ACC-091" }
  };
}

const boundaryCases = [0, 1, 2, 19, 20, 21].map(count => ({
  count,
  request: requestWithItemCount(count),
  schemaShouldAccept: count >= 1 && count <= 20
}));
```

All generated SKUs have four digits and are distinct in this example. However, `schemaShouldAccept` is merely an **expectation** from item count; confirmation requires running an actual validator and, where needed, testing business conditions.

### 4.3. String Length Boundaries

`requester.note` is optional, yet when present must be **1 to 200 characters** under JSON Schema:

| Value of `note` | Schema result |
| --- | --- |
| `note` field omitted | Valid |
| `""` | Invalid: length 0 |
| `"A"` | Valid: length 1 |
| 199-character string | Valid |
| 200-character string | Valid |
| 201-character string | Invalid |
| `null` | Invalid: not a string |

Example generating boundary strings:

```javascript
const noteCases = [
  { note: "", expected: "invalid" },
  { note: "A", expected: "valid" },
  { note: "x".repeat(200), expected: "valid" },
  { note: "x".repeat(201), expected: "invalid" }
];
```

In JSON Schema, `minLength` and `maxLength` count **Unicode characters as defined by the specification**, not simply UTF-8 bytes. For instance, accented characters or emoji can span multiple bytes or multiple UTF-16 code units in some languages; using JavaScript's `string.length` directly as a Unicode length validator may diverge from a compliant JSON Schema validator. Pick compliant validators and agree on Unicode normalization when needed by business rules.

### 4.4. Boundaries of `orderId` and String Patterns

The regex `^ORD-[A-Z0-9]{4,12}$` allows 4 to 12 uppercase alphanumeric characters **after** `ORD-`:

| Value | Pattern-valid? | Explanation |
| --- | --- | --- |
| `ORD-123` | No | Only 3 characters after prefix |
| `ORD-1234` | Yes | Meets 4 characters |
| `ORD-AB12CD34EF56` | Yes | Exactly 12 characters |
| `ORD-AB12CD34EF567` | No | 13 characters |
| `ord-1234` | No | Wrong prefix casing |
| `ORD-12_4` | No | Underscore not in allowed character set |
| `ORD-ABCD` | Yes | 4 valid uppercase letters |

**Do not equate** "pattern-valid ID" with "ID exists in the system." `ORD-ABCD` is structurally valid, yet no such order may exist; that error involves **resources or business logic**, not regex validation.

## 5. Invalid Data Due to Malformed JSON Syntax

Before applying a schema, the server must read the body as JSON. The examples below **are not valid JSON**:

### 5.1. Missing Comma Between Fields

```text
{
  "orderId": "ORD-0001"
  "items": []
}
```

A comma is missing between `"ORD-0001"` and `"items"`. You cannot use schema `required` to report this error because the JSON could not be parsed into an object.

### 5.2. Non-JSON Syntax

```text
{
  orderId: 'ORD-0001',
  "items": [],
}
```

JSON requires property names and strings in double quotes, and forbids trailing commas in objects/arrays. JSON also does not allow JavaScript comments.

### 5.3. Truncated Body

```text
{"orderId":"ORD-0001","items":[
```

Distinguish a **fully received body with broken JSON syntax** from a **network-interrupted request/response** yielding an incomplete body. Software may raise a parse error in both cases, yet root causes, retry safety, and incident monitoring differ.

An API typically returns `400 Bad Request` for syntactically invalid JSON bodies. If `Content-Type` is unsupported (such as sending `text/plain` to a JSON-only endpoint), `415 Unsupported Media Type` is more appropriate. Validators must never return business errors like "insufficient stock" when the request failed to decode.

## 6. Valid JSON That Fails the Schema

The examples below **parse cleanly as JSON** yet must be rejected against the published schema.

### 6.1. Missing Required Field

```json
{
  "orderId": "ORD-0001",
  "requester": {"accountId": "ACC-091"}
}
```

Missing `items`. The `required: ["orderId", "items", "requester"]` constraint is violated. Defaults do not materialize just because the schema knows the field; the API must state explicitly whether it populates fields automatically.

### 6.2. Wrong Data Type

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": "2"}],
  "requester": {"accountId": "ACC-091"}
}
```

`"2"` is a string even though it looks numeric. Under `type: "integer"`, this is invalid. If the server silently coerces `"2"` into `2` without publishing that rule, callers may keep sending malformed data and different clients will behave inconsistently.

### 6.3. Right Type, Exceeds Bounds

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 101}],
  "requester": {"accountId": "ACC-091"}
}
```

`101` is an integer, yet exceeds `maximum: 100`. **Right type does not mean valid against the whole schema.**

### 6.4. Empty Array

```json
{
  "orderId": "ORD-0001",
  "items": [],
  "requester": {"accountId": "ACC-091"}
}
```

`items` is still an array, yet violates `minItems: 1`. Unlike an omitted field, an empty array is **intentionally sent** by the client and can carry distinct semantics; the API must define explicitly if "reserve nothing" were ever allowed.

### 6.5. Invalid Code Format

```json
{
  "orderId": "ord_0001",
  "items": [{"sku": "1024", "quantity": 2}],
  "requester": {"accountId": "account-91"}
}
```

All three IDs fail their patterns. This is an **identifier syntax** validation error, not proof that the resources do not exist.

### 6.6. Disallowed Additional Field

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "debug": true
}
```

`debug` is undeclared and the schema sets `additionalProperties: false`, making the request invalid. If the provider wants to let clients attach extension metadata, update the schema design deliberately and communicate compatibility impacts.

### 6.7. `null` Is Not Synonymous with an Absent Field

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {
    "accountId": "ACC-091",
    "note": null
  },
  "expiresAt": null
}
```

In this example schema, `note` and `expiresAt` are **optional but not nullable**. Omitting them is valid; sending `null` is a type mismatch. If the API wants to accept `null`, declare it explicitly—for example `"type": ["string", "null"]`—while defining the business meaning of `null`.

In `PATCH` update APIs, `null` can mean **delete property** depending on patch format (such as JSON Merge Patch), differing from creation requests. Never copy a `POST` schema mechanically to `PATCH` without reviewing update semantics.

### 6.8. String-Shaped Date That Is Invalid

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "expiresAt": "2026-02-30T10:00:00Z"
}
```

This is valid JSON and `expiresAt` is a `string`, yet February 30 does not exist. **If the validator enforces `date-time` as an assertion or the server performs RFC 3339 date validation**, the request must be rejected. If the library treats `format` purely as an annotation and the server adds no check, this bug can slip past schema validation. That makes it a crucial test case for validator configuration.

## 7. Schema-Valid Yet Semantically or Business-Invalid

A schema describes structure, yet a request may still be disallowed despite passing every constraint in Section 2.

### 7.1. Duplicate SKU Across Two Lines

```json
{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-1024", "quantity": 3}
  ],
  "requester": {"accountId": "ACC-091"}
}
```

Each item satisfies the schema and the array holds two elements. Yet **this example's business rules forbid duplicate `sku` entries**, making the request semantically invalid. Note that JSON Schema's `uniqueItems: true`, if added, only forbids **two identical JSON elements**; it **does not** treat two objects with the same `sku` and different `quantity` values as duplicates by SKU key. Enforcing uniqueness on one field requires custom logic or a different data/schema model.

### 7.2. Quantity Within Bounds, Insufficient Warehouse Stock

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 100}],
  "requester": {"accountId": "ACC-091"}
}
```

`quantity: 100` sits right at the schema's upper bound. Yet if the warehouse only holds 20 available units, the server must reject it under **inventory rules**. Do not mutate schema `maximum` to 20 based on fluctuating stock; `maximum: 100` bounds request size, whereas actual stock is business state at processing time.

### 7.3. `expiresAt` in the Past or Too Far Ahead

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "expiresAt": "2026-11-27T08:00:00Z"
}
```

Suppose the server receives this at `2026-11-27T09:00:00Z`: the expiration is already in the past. The string is valid RFC 3339, yet violates "must be in the future." Similarly, an instant 25 hours ahead violates the 24-hour cap even while passing schema validation.

### 7.4. Valid Data, Unauthorized Caller

A request with schema-valid `requester.accountId: "ACC-091"` does not prove the token is authorized for that account. A caller holding a token for `ACC-092` attempting to reserve stock for `ACC-091` must be rejected by authorization policy. **Return an appropriate error without leaking stock or order details of another account.**

### 7.5. Schema-Valid, Order State Disallows Action

Order `ORD-0001` might already be `CANCELLED` or already have an active reservation. The API must decide whether creating a new reservation is allowed, conflicting, or requires reconciliation. JSON Schema cannot verify this state from the body alone.

| Scenario | Schema | Actual failure cause |
| --- | --- | --- |
| Two objects sharing `sku`, different quantities | May pass | Duplicate SKU forbidden by business rules |
| `quantity: 100` with stock 20 | Valid | Insufficient inventory |
| Properly formatted `expiresAt` in the past | Structurally/format-valid | Timestamp violates time rule |
| `accountId` of another tenant | Valid | Caller lacks permission |
| Pattern-valid `orderId` for cancelled order | Valid | Order state disallows operation |

## 8. Boundary Data Differs Across Protocol, Schema, and Business Layers

To classify cleanly, use a logical check chain. Actual runtime execution order can vary because servers/gateways often authenticate before reading the full body; the diagram below depicts **condition categories**, not a single mandatory implementation order.

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B{"HTTP, media type, body readable/parseable?"}
    B -->|No| E1["Protocol/syntax error: usually 400 or 415"]
    B -->|Yes| C{"Data matches JSON Schema?"}
    C -->|No| E2["Structural error: 400 or 422 per contract"]
    C -->|Yes| D{"Identity and permissions valid?"}
    D -->|No| E3["401/403 or 404 concealed per policy"]
    D -->|Yes| F{"Business conditions and state satisfied?"}
    F -->|No| E4["Business error: e.g., 409"]
    F -->|Yes| G["Execute, return success result per contract"]
```

**Never assume every 4xx error is a schema error.** `401` concerns authentication, `403` concerns permissions, `404` can mean missing or permission-hidden resource, `409` usually indicates state conflict, and `429` indicates rate limiting. HTTP status codes are **signals**, while `error.code` and the contract provide the machine-readable explanation.

### 8.1. Example Response for Structural Error

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
X-Request-Id: req-3107

{
  "error": {
    "code": "SCHEMA_VALIDATION_FAILED",
    "message": "Invalid input data",
    "requestId": "req-3107",
    "violations": [
      {
        "path": "/items/0/quantity",
        "rule": "maximum",
        "message": "quantity must not exceed 100"
      }
    ]
  }
}
```

`path` here uses **JSON Pointer**-style syntax to locate the failing field; the `error` structure is an **illustrative application convention**, not a mandatory HTTP template. An API might use `422 Unprocessable Content` for certain validation failures; publish consistent status selection rules.

Responses should not echo entire bodies containing personal data, secrets, or tokens into logs and `violations`. For sensitive fields, return only field names and rule codes; information that could reveal resource existence or inventory levels must also be permission-scoped.

### 8.2. Example Response for Business Conflict

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
X-Request-Id: req-3108

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Insufficient available stock",
    "requestId": "req-3108"
  }
}
```

When the contract guarantees no reservation is created upon `INSUFFICIENT_STOCK`, the client can guide the user to lower the quantity or pick another product. **Do not blindly retry the same `quantity: 100` request** merely because the status was non-2xx. If stock levels change later, that is a new business context requiring separate evaluation.

## 9. Comprehensive Test Matrix for Sample Data

For every case, verify at least **validation outcome**, **expected status/error code**, and **absence of unintended side effects on rejection** when promised by the contract.

| Test ID | Data / operation | Expected schema result | Overall outcome to verify |
| --- | --- | --- | --- |
| V01 | Minimal request with `quantity: 1` | Pass | Succeeds if authorized and stock is sufficient |
| V02 | Two distinct SKUs, `quantity: 2` and `5` | Pass | Creates one reservation with accurate lines |
| B01 | `quantity: 0` | Fail | `minimum` boundary error |
| B02 | `quantity: 1` | Pass | Lower bound accepted |
| B03 | `quantity: 100` | Pass | Schema accepted; business may reject on stock |
| B04 | `quantity: 101` | Fail | `maximum` boundary error |
| B05 | `items: []` | Fail | `minItems` error |
| B06 | `items` with 20 valid elements | Pass | Upper bound accepted |
| B07 | `items` with 21 elements | Fail | `maxItems` error |
| B08 | Omit `requester.note` | Pass | Optional field |
| B09 | `requester.note: ""` | Fail | Present yet violates `minLength` |
| B10 | `note` exactly 200 chars | Pass | Upper bound accepted |
| B11 | `note` 201 chars | Fail | `maxLength` error |
| B12 | `orderId: "ORD-123"` | Fail | Below min length after prefix |
| B13 | `orderId` with 12-char pattern-valid suffix | Pass | Pattern upper bound accepted |
| B14 | `orderId` with 13-char suffix | Fail | Exceeds allowed length |
| I01 | JSON missing comma | Unparseable | `400` for syntax |
| I02 | `quantity: "2"` | Fail | Data type error |
| I03 | `quantity: null` | Fail | `null` disallowed |
| I04 | Missing `items` | Fail | `required` error |
| I05 | Extra `debug` field | Fail | `additionalProperties` error |
| I06 | `expiresAt` is Feb 30 | Fail if `date-time` enforced as assertion | Verify validator enforces format check |
| S01 | Two items with duplicate `sku` | Pass | Rejected by business uniqueness rule |
| S02 | Schema-valid quantity exceeding stock | Pass | `409 INSUFFICIENT_STOCK` per example contract |
| S03 | `expiresAt` in the past | Structurally/format-valid | Rejected by timestamp rule |
| S04 | Token belonging to another account | Pass | Rejected by authorization; no data leak |
| S05 | Order already `CANCELLED` | Pass | Rejected due to business state |

**Test prerequisites:** fix baseline fixtures (inventory, order states, caller identity) and freeze/control clocks when testing `expiresAt`. Otherwise, the exact same dataset can yield varying outcomes as time or stock changes, causing flaky tests.

## 10. Writing Automated Tests Instead of Copying Hundreds of JSONs

With a Draft 2020-12-compatible JSON Schema validator library, use **table-driven testing**: define one valid base request, mutate one property per test case, run validation, and compare against expected results.

### 10.1. Schema Check Pseudocode

```text
baseRequest = {
  orderId: "ORD-0001",
  items: [{sku: "SKU-1024", quantity: 2}],
  requester: {accountId: "ACC-091"}
}

cases = [
  {name: "min-valid", change: quantity=1, expectSchemaPass: true},
  {name: "below-min", change: quantity=0, expectSchemaPass: false},
  {name: "max-valid", change: quantity=100, expectSchemaPass: true},
  {name: "above-max", change: quantity=101, expectSchemaPass: false},
  {name: "wrong-type", change: quantity="2", expectSchemaPass: false},
  {name: "missing-items", change: remove items, expectSchemaPass: false}
]

for each testCase:
  body = deepCopy(baseRequest)
  applyChange(body, testCase.change)
  actualPass = validateJsonSchema(body)
  assert actualPass == testCase.expectSchemaPass
```

This is **pseudocode**, not a standalone runnable program, because `deepCopy`, `applyChange`, and `validateJsonSchema` must be implemented using suitable libraries. Separate business tests: they require a server environment simulating stock, authentication/authorization, and order state—not just running a JSON Schema validator.

### 10.2. Assert Exact Expected Outcomes

Do not test merely that the server "returned an error" with a generic assertion. For wrong-type inputs, verify the server points to `/items/0/quantity` and rule `type`; for boundary `101`, rule `maximum`. For business errors, assert stable codes like `INSUFFICIENT_STOCK` rather than matching localized display prose verbatim.

When sending invalid requests, also verify **no reservation was created** and inventory did not decrease. Still, derive postconditions from **the specific API's contract**: a multi-step transaction might record audit logs even when rejected; what must be avoided are business side effects violating commitments.

### 10.3. Test Response Schemas, Not Just Requests

A server might accept a valid request yet return a non-conforming response, such as:

```json
{
  "reservationId": 9027,
  "status": "ACTIVE",
  "reservedItems": [
    {"sku": "SKU-1024", "quantity": "2"}
  ]
}
```

If the response contract requires `reservationId` and `quantity` to have different types, this is a **provider-side contract violation**. Test both success and error response bodies, HTTP statuses, `Content-Type`, `Location` on resource creation, and empty-body handling on `204 No Content` if supported.

## 11. Edge Cases Often Missed Across Multiple Systems and Languages

### 11.1. Distinguishing `0`, `false`, `""`, `null`, and Absent Fields

These five cases differ in JSON:

| Representation | JSON type / state | Implementation risk |
| --- | --- | --- |
| `0` | `number` | May be valid in another domain; must not be treated as "missing" due to falsiness |
| `false` | `boolean` | Explicit negative value; must not be omitted during serialization due to falsiness |
| `""` | Empty `string` | May violate `minLength` yet differs from `null` |
| `null` | `null` type | Not synonymous with absent if schema/semantics differ |
| Field omitted | Property absent | Valid or invalid depends on `required` and default rules |

In some languages, `if (!value)` conflates several of the above and misbehaves. API validation must separate **field presence**, **value type**, and **value constraints**.

### 11.2. Large Numbers and Precision

JSON has a `number` type without a dedicated currency decimal type. Very large integers can exceed the exact precision range of IEEE 754 binary64 runtimes such as JavaScript. Define safe numeric bounds, and for money consider **minor-unit integers** with currency or decimal string representations with explicit rules.

Example monetary representation:

```json
{
  "amountMinor": 150000,
  "currency": "VND"
}
```

This field makes sense only when the contract defines **which unit `amountMinor` uses for `currency`**. Looking at `150000` alone is insufficient to determine the monetary amount. In this lesson's reservation API, `quantity` is a product item count, not money or box count; name and type alone are not enough if units are misunderstood.

### 11.3. Unicode Data, Whitespace, and Normalization

Names or notes may contain Vietnamese diacritics, emoji, leading/trailing spaces, or visually equivalent Unicode sequences with different code-point representations. If business rules require trimming, Unicode normalization, forbidding control characters, or display length caps, **put those rules into the contract and tests**. Never silently trim every field, especially passwords, signatures, or identifiers where whitespace can be significant.

### 11.4. Duplicate Property Names and Key Order

A JSON object must never use property ordering as business meaning. For example, the server should not require `orderId` to appear before `items` unless a custom contract dictates it. If a request contains **two identical JSON keys** inside the same object, parsers behave differently; some keep the last value while others error. Integrating systems should enforce a clear policy (usually rejecting ambiguous input), especially before verifying signatures or authorization.

### 11.5. HTTP Metadata and Request Size

Schemas do not replace protocol rules: `Content-Type`, encoding, body limits, auth, request IDs, and idempotency must all be handled. Valid JSON with an oversized body may be rejected with `413 Content Too Large`; a schema-valid request missing a token may receive `401 Unauthorized`. Never label all of those as `SCHEMA_VALIDATION_FAILED`.

## 12. Schema Compatibility: Examples of Contract-Breaking Changes

| Change from current version | Possible impact |
| --- | --- |
| Change `quantity` from integer to string | Clients sending numbers per old contract get rejected; breaks compatibility |
| Lower `maximum` from 100 to 50 | Previously valid requests with 51–100 become invalid |
| Change `items.minItems` from 1 to 2 | Previously valid single-SKU requests fail |
| Change `requester.note` from optional to required | Old clients omitting `note` hit `required` errors |
| Allow adding optional `metadata` | Can evolve compatibly if server/client and extra-field policies align |
| Change `additionalProperties` from `false` to `true` | Server relaxes input acceptance, yet requires security and unexpected-data review |
| Tighten `orderId` regex or change ID space | Previously valid IDs may become invalid |
| Change `expiresAt` meaning from UTC to local time | Severe semantic risk even though `string` type did not change |
| Add enum value to response | Old clients may break if assuming a closed enum list |

**Contracts have multiple layers:** syntax/schema, field meaning, behavior/errors, and security. A change that looks like "just tightening validation" can break consumer workflows. Before rolling out, test valid/invalid sets on both sides, notify partners, and plan migrations for incompatible changes.

## 13. Practice Exercise: Designing Your Own Example Set

A shipping API accepts:

```json
{
  "shipmentId": "SHP-9027",
  "packages": [
    {
      "weightGrams": 500,
      "fragile": false
    }
  ],
  "deliveryNote": "Call before delivery"
}
```

Suppose the contract specifies:

- `shipmentId` is a non-empty string matching a published pattern.
- `packages` has 1–10 elements.
- `weightGrams` is an integer from 1 to 30,000, inclusive.
- `fragile` is a required boolean.
- `deliveryNote` is optional, up to 300 characters if present; an empty string is allowed in this scenario.
- Total shipment weight cannot exceed 50,000 grams; each shipment belongs only to an authorized caller.

Create **at least 12 test cases**, split into: 3 valid, 4 boundary (both valid bounds and out-of-bounds), 3 type/schema errors, and 2 business or authorization errors.

Check questions:

1. Is `packages` with 10 elements each having `weightGrams: 30000` schema-valid? Is it business-valid for **total weight**?
2. Is `fragile: "false"` equivalent to `false`?
3. Must `deliveryNote` omitted, `null`, and `""` mean the same thing?
4. For weights `0` and `30001`, which validation category applies?
5. If the token lacks permission for `shipmentId`, can authorization be skipped because the schema passed?

**Suggested answers:** an array of 10 items each with weight 30,000 satisfies both element-count and per-item weight bounds, yet **the 300,000-gram total exceeds the 50,000 limit**, making it business-invalid. `"false"` is a string, not a boolean. Omitted fields equal `null`/`""` only if explicitly stated by the contract. `0`/`30001` violate numeric bounds. Authorization must always be verified independently of schemas.

## 14. Checklist Before Handing Over a Data Contract

1. **Include minimal and full valid examples:** demonstrate required fields, optional fields, types, and meanings.
2. **Include both accepted and rejected boundaries:** minimum/maximum, minItems/maxItems, minLength/maxLength, patterns, and timestamps.
3. **Include invalid examples across layers:** JSON syntax, media type, schema, semantics, authorization, and business state.
4. **Distinguish `null`, absent field, empty string, and `0`:** never rely on language truthiness.
5. **Validators enforce standards and settings accurately:** especially `format`, integers, Unicode, additional properties, and duplicate keys.
6. **Stable and helpful error responses:** proper HTTP status, machine-readable error code, safe field path, request ID.
7. **No bad business side effects on rejected requests:** check stock, state, related records, and atomicity per contract.
8. **Protect sensitive data:** never echo tokens/payloads into errors or logs; enforce object-level authorization.
9. **Maintain a test matrix and controlled fixtures:** clock, stock, state, identities, and quotas.
10. **Assess compatibility on schema changes:** today's valid boundary must not silently turn into tomorrow's client error.

## 15. Summary

**Valid data examples** prove a request meets committed requirements; **boundary data** uncovers bugs at the threshold between allowed and rejected; **invalid data** verifies the server detects and explains root causes accurately. Distinguish **valid JSON**, **JSON Schema compliance**, and **business-permitted execution**: these three levels are not identical.

In integration APIs, a solid data contract not only lists types, but also publishes bounds, field meanings, `null`/missing rules, timestamps, permissions, error codes, and postconditions. Combining realistic examples with a test matrix enables two systems to exchange data reliably, limit production incidents, and manage compatible changes as the API grows.
