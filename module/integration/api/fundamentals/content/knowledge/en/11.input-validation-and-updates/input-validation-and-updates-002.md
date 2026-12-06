# Parsing and Type Conversion Before Business Rule Validation

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: the caller sends data over HTTP, and the receiver interprets it according to a consistent convention and responds predictably. This lesson belongs to the chapter **Input Handling, Validation, and Updates**, focusing on the critical boundary between **data received on the wire** and **data with clear enough meaning to apply business rules**.

A string `"20"` in a query may need to be converted into the integer `20`; a number `20` in JSON is already a number, yet still must be checked to ensure it is a valid integer. A date `"2026-12-05"` needs to be parsed as a calendar date, whereas a timestamp `"2026-12-05T08:00:00Z"` carries an absolute instant in time. If an API applies business rules before properly understanding data types and semantics, results can be wrong, inconsistent, or create security vulnerabilities.

After this lesson, you will be able to:

- Distinguish **decoding**, **parsing**, **type conversion**, **normalization**, **contract validation (schema validation)**, and **business validation**.
- Design an input-processing pipeline from path, query, header, and body into well-typed data.
- Identify ambiguous or lossy conversions such as string to boolean, float to integer, dates without timezones, and numeric-looking identifiers.
- Produce clear, safe, and actionable error responses for integrating applications.
- Design resource updates with authentication, validation, and version contention handling.

## 1. Why Parse Before Applying Business Rules?

Consider an order-listing API:

```http
GET /v1/orders?limit=20&includeArchived=false HTTP/1.1
Host: api.example.com
Accept: application/json
```

On the HTTP wire, values in the query are represented as **strings**:

| Value received from request | After contract interpretation | Next rule checked |
| --- | --- | --- |
| `limit="20"` | `limit: number = 20` (integer) | `1 ≤ limit ≤ 100` |
| `includeArchived="false"` | `includeArchived: boolean = false` | Whether the user is authorized to view archived orders |
| `orderId="o_902"` in path | `orderId` is a string identifier | Order exists and is within the caller's accessible scope |
| `deliveryDate="2026-12-05"` in body | Calendar date, without time | Delivery date falls within the allowed range |

If the program uses the raw query value `"false"` directly in a truthiness check in many languages, it may be treated as **true because it is a non-empty string**. The system then misreads the client's intent. Likewise, `"20abc"` must not turn into `20` simply because a number-conversion function accepts a valid prefix.

**The output of the parsing step must have a definite type and semantics.** Business rules should only operate on values that have passed that step, or reject the request when it cannot be unambiguously interpreted.

## 2. Six Layers of Input Processing: Do Not Confuse Responsibilities

These terms are often used interchangeably, yet each layer answers a different question.

| Layer | Question | Example |
| --- | --- | --- |
| **1. Protocol decoding** (*decode*) | How are bytes/characters on the wire restored? | Decode URL percent-encoding; receive UTF-8 of JSON |
| **2. Parsing** (*parse*) | Is the content syntactically valid? | Is JSON valid? Is date `2026-02-30` a real calendar date? |
| **3. Type conversion** (*convert*) | Is the value accurately converted to a domain type? | Query `"20"` → integer `20`; `"false"` → boolean `false` |
| **4. Intentional normalization** (*normalize*) | Is the representation brought into a consistent form? | Trim leading/trailing whitespace on an allowed field; uppercase country codes |
| **5. Contract validation** (*validate schema*) | Do types, required fields, bounds, and structure match the API schema? | `quantity` integer from 1 to 100; `items` non-empty |
| **6. Business validation** (*validate business*) | Is the structurally valid data valid in the current system state and permissions? | Quantity can only be changed if the order is not shipped; quantity does not exceed stock |

In a framework, type conversion and schema validation may be bundled in the same library. **The logical boundary must still stay clear**: a format error should not be treated as an inventory error; an order-state error should not be masked as “invalid JSON”.

An illustrative flow:

```mermaid
flowchart TD
    A["HTTP request: path, query, headers, body"] --> B["Size limits, routing, safe decoding"]
    B --> C["Authenticate and determine access context"]
    C --> D["Parse syntax and media type"]
    D --> E["Convert types and normalize per contract"]
    E --> F["Validate schema and writable fields"]
    F --> G["Check resource permissions, state, and business invariants"]
    G --> H["Execute atomically, persist, and respond"]
    B --> X["Appropriate HTTP error"]
    C --> X
    D --> X
    E --> X
    F --> X
    G --> X
```

The order between authentication, routing, and some parsing steps may vary by system; the goal is **not to execute business side effects before required conditions are met**. For contested update operations, version precondition checking and data writing must be guaranteed consistent at the storage layer to avoid race conditions.

## 3. Path and Query: From URL Strings to Explicit Types

### 3.1. Path Parameters Are Identifiers, Not Numbers by Default

Suppose the endpoint is:

```http
GET /v1/accounts/000123 HTTP/1.1
Host: api.example.com
```

If the system converts `"000123"` into the number `123`, leading zeros are lost. For accounts, customer codes, postal codes, ISBNs, phone numbers, or IDs that may contain leading zeros, **digits are merely characters forming an identifier**, not a quantity for arithmetic. Therefore, declare them as strings and validate patterns/lengths.

Path pipeline:

1. The router matches the template, e.g., `/v1/accounts/{accountId}`.
2. HTTP components handle percent-encoding according to a clear rule consistent with the proxy.
3. Validate `accountId` against an **identifier grammar**, e.g., alphanumeric/`_`/`-` only, 1 to 64 characters.
4. Use the validated ID to look up the resource safely; never concatenate the ID into file paths or SQL queries.
5. Check the resource and access permissions in the caller's context.

Do not repeatedly decode a URL segment, and do not assume a path is safe merely because the router matched a route. Strings with encoded `/`, `..`, control characters, or unusual Unicode representations must be handled consistently across layers.

### 3.2. Query Parameters Need Explicit Parsing Rules

Example:

```http
GET /v1/products?limit=20&available=false&minPrice=100000 HTTP/1.1
Host: api.example.com
```

A contract might specify:

| Query | Post-parse type | Parsing rule | Subsequent checks |
| --- | --- | --- | --- |
| `limit` | Integer | Accept decimal digits only; no exponents, floats, or stray symbols | 1–100, default 20 when omitted |
| `available` | Boolean | Accept exact `true` or `false` only | Optional, default per contract |
| `minPrice` | Integer representing VND | Non-negative integer string; do not guess locale commas/dots | Fits allowed price bounds |
| `sort` | Enum | Accept only values in the published list | Allowed sort fields |
| `tags` | String array | Specify `tags=a&tags=b` or comma-separated list | Element count limit, deduplicate if required by contract |

You cannot infer from `"false"` that it is boolean if the framework uses “non-empty string is true”. Parse using an explicit dictionary of valid values:

```text
"true"  -> true
"false" -> false
""      -> error (unless contract defines otherwise)
"0"     -> error (or false if contract explicitly publishes)
"yes"   -> error (or true if contract explicitly publishes)
```

Values such as `"01"`, `"+1"`, `"1e3"`, `"1.5"`, `"Infinity"` are not standard decimal integers for every API. **Do not implicitly broaden the set of accepted inputs** just because a programming language provides a casting function.

Pure TypeScript example illustrating how to parse `limit` with a strict contract:

```typescript
type Parsed<T> =
  | { ok: true; value: T }
  | { ok: false; code: string };

function parseLimit(params: URLSearchParams): Parsed<number> {
  const values = params.getAll("limit");

  if (values.length === 0) return { ok: true, value: 20 };
  if (values.length !== 1) return { ok: false, code: "duplicate_parameter" };

  const raw = values[0];

  // Choose to accept only 1 to 3 digit numbers with no leading zero.
  if (!/^[1-9][0-9]{0,2}$/.test(raw)) {
    return { ok: false, code: "invalid_integer" };
  }

  const limit = Number(raw);
  if (limit > 100) return { ok: false, code: "out_of_range" };

  return { ok: true, value: limit };
}
```

This is an **example of a specific policy**, not a mandatory HTTP rule. Another API might choose to allow leading zeros; in that case, it must be documented and tested uniformly. Repeated parameters like `?limit=10&limit=50` can represent an array for some field names, but if `limit` is defined as a scalar, its handling must be decided explicitly rather than relying on an accidental framework default.

## 4. Header: Parse According to Specific Protocol Syntax

Headers also contain character values, yet **a generic query parser must not be applied to all headers**. Each header type has its own HTTP semantics:

- `Content-Type: application/json` announces the media type of the request body; the server must compare it against supported media types. If unsupported, it typically returns `415 Unsupported Media Type`.
- `Accept: application/json` describes response types the client can handle; if the server cannot satisfy it, it may return `406 Not Acceptable`.
- `Authorization: Bearer <token>` is handled by the authentication mechanism; never treat the token itself as a user ID.
- `If-Match: "v8"` is an update precondition based on an ETag; do not strip all quotes and compare it as an arbitrary string. ETag matching semantics must follow HTTP, where `If-Match` uses **strong comparison**.
- `Idempotency-Key` only takes effect when the API actually supports request deduplication; syntax, scope, expiration, and the relationship between the key and payload must be checked.

When parsing headers, note: header names are case-insensitive; data may be folded or forwarded by intermediaries; **multiple values** and **duplicate values** must be handled according to the semantics of each specific header rather than a one-size-fits-all rule. Limiting header sizes and blocking invalid control characters is an important responsibility at the HTTP layer.

## 5. Body: Parsing JSON Is Not Yet Business Validity

An order creation request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 2 }
  ],
  "shippingAddress": {
    "city": "Da Nang"
  }
}
```

Reading the body requires distinguishing these steps:

1. **Receive the right media type and enforce size limits:** is `Content-Type` supported, and does the body exceed byte limits or nesting depth?
2. **Parse syntax:** does JSON have valid brackets, commas, encoding, and string literals?
3. **Check post-parse types:** is `items` an array? Is `quantity` an integer? Is `customerId` a string?
4. **Validate structure/schema:** does `items` have elements? Is `shippingAddress.city` required? Are there unknown or read-only fields?
5. **Check business rules:** is the customer allowed to place orders, is the product still on sale, do quantity and stock meet policy?

For example, all three bodies below create different situations:

| Body | Assessment |
| --- | --- |
| `{"quantity": 2}` | Valid JSON, `quantity` is a number; still must be checked as an integer and within range |
| `{"quantity": "2"}` | Valid JSON, but `quantity` is a **string**; if the schema requires an integer, usually reject rather than coerce |
| `{"quantity": 2,}` | **JSON syntax error** due to trailing comma; never reaches schema or business validation |

**JSON distinguishes strings, numbers, booleans, and `null`**, but a JSON parser does not know “quantity must be positive”, “what range prices are allowed in”, or “whether the user may edit this field”. Those belong to subsequent layers.

### Do Not Auto-Convert Body Types When the Schema Publishes the Type

With a `quantity: integer` contract, receiving `{"quantity":"2"}` and silently converting it to `2` might seem convenient, but raises questions: should `"2.0"`, `"02"`, `"2e0"`, or `" 2 "` be accepted? A client sending an invalid schema might work by accident and then break when switching frameworks or backend languages.

Default recommendation: **query/path are strings on the wire so they must be parsed into domain types; JSON bodies should be validated against the exact types published by the schema**. Only allow type coercion in the body when it is an intentional, clearly documented, and tested choice.

## 6. Data Types Prone to Conversion Errors

### 6.1. Integers, Floats, and Currency

An API managing quantities should not use arbitrary floating-point numbers:

- `2` is valid for quantity if the rule is 1 to 100.
- `2.5` is invalid if the unit of goods is indivisible.
- `0` may be valid for inventory stock yet invalid for order quantity; this is a **field rule**, not a parser property.
- `"2"` is a JSON string, not automatically an integer.

For currency, avoid binary floating-point numbers for exact monetary calculations. Prices can be represented in the **smallest meaningful unit in the contract**, such as integer VND, or using a decimal type with rules on decimal places and rounding. Do not accept `"1,500.50"` unless the API defines locale, separators, and units.

Some languages use numeric types with finite integer precision (such as JavaScript `Number`). Financial identifiers or very large integers must be handled with appropriate types and schemas, never silently rounded. For out-of-range quantities, reject the request per contract rather than accepting an inaccurate value.

### 6.2. Boolean

The boolean type has only two logical values. Input from query strings needs exact mapping; JSON body `true` and `false` are already true booleans. Never write truthiness coercion logic for query strings:

```javascript
Boolean("false"); // true: non-empty string
Boolean("0");     // true: non-empty string
```

If the client omits `includeArchived`, the default may be `false`; however, **omitted**, `false`, `null`, and empty string do not necessarily share the same semantics. Default rules must be specified at the field level.

### 6.3. Dates and Times

Distinguish clearly:

| Data | Meaning | Example |
| --- | --- | --- |
| **Calendar date** | Delivery date or birth date, without time/timezone attached | `2026-12-05` |
| **Absolute instant** | Event occurring at a specific instant | `2026-12-05T08:00:00Z` |
| **Local time** | Appointment time in a specific timezone | `2026-12-05T15:00:00` with `Asia/Ho_Chi_Minh` |

A timestamp lacking an offset/timezone can be interpreted differently by different servers. For timestamps transmitted via APIs, prefer RFC 3339 format with `Z` or an explicit offset, such as `2026-12-05T15:00:00+07:00`. For calendar dates, keep a date-only type; do not automatically add or subtract an offset to turn it into an instant and shift the date.

Date-parsing functions in libraries do not always guarantee a date exists: `2026-02-30` must be rejected instead of being “rolled over” into March. When business logic compares a delivery date against the current date, the reference timezone and daylight saving rules (if any) must be defined.

### 6.4. Strings, Unicode, and Whitespace

Strings must have clear policies on length, character set, normalization, and whitespace.

- `trim()` fits certain display-name fields or manually entered codes if the contract allows; **do not** blindly `trim` passwords, digital signatures, tokens, or data where whitespace is significant.
- Changing case on classification codes may be reasonable, whereas changing the case of an ID or secret code can corrupt the identifier.
- Unicode can have multiple representations for visually identical characters. If Unicode normalization is needed, choose a rule and apply it consistently across writes, searches, and comparisons; do not arbitrarily alter strings in paths or signatures.
- Length limits should state the unit of measurement (bytes, Unicode code points, or library-specific display characters) when it affects compatibility.

### 6.5. Arrays, Enums, Objects, and Special Values

- Multi-value query: `?tag=a&tag=b` should only be accepted when `tag` is declared as an array. Some APIs use `tag=a,b`, though no single format fits every API.
- Enum: `status=paid` is valid if `paid` is published; whether `status=PAID` is valid depends on the case-sensitivity policy.
- Nested objects: validate both structure and child fields, and limit element counts, JSON depth, and total bytes.
- `null` differs from a missing field: on a `PATCH` endpoint using JSON Merge Patch, `null` means **delete the property** per the format; on other schemas, `null` may be a valid business value or prohibited.
- JSON with duplicate keys, such as `{"quantity":2,"quantity":1000}`, can be interpreted differently by parsers; have a clear policy, preferring rejection when detected, especially on fields affecting permissions and payments.

## 7. Missing, Empty, Null, and Default Values

This group of cases frequently causes bugs in partial updates. Consider a `phoneNumber` field on a `PATCH` request:

| Input | **Possible** designed interpretation | Points to watch |
| --- | --- | --- |
| `phoneNumber` omitted | Do not change the phone number | Common for partial updates |
| `"phoneNumber": null` | Clear the phone number or reject | Depends on patch type and contract |
| `"phoneNumber": ""` | Set empty string or reject | Do not equate to `null` automatically |
| `"phoneNumber": "   "` | May reject after validation or published normalization | Do not turn into empty string by default |
| `"phoneNumber": "0901234567"` | Accept if formatting and permissions pass | Must check business conditions |

Specifically with **JSON Merge Patch** (`application/merge-patch+json`), an object missing a field retains that field, while `null` indicates removing the field. With **JSON Patch** (`application/json-patch+json`), changes live in elements with `op`, `path`, and `value`; `null` can be written as a value when using an appropriate replace operation. Do not apply a single `null` semantics across every body type.

**Only apply defaults when the field is missing**, if the contract specifies so; avoid defaulting on `null`, `0`, or `false` because that can alter the client's intent.

Incorrect example in JavaScript:

```javascript
const limit = input.limit || 20;
// Wrong if 0 is a value that should be detected and rejected,
// or if false/empty string needs separate handling.
```

A clearer expression is to distinguish “present or absent”, then parse and validate:

```typescript
const rawLimit = params.get("limit");
const limit = rawLimit === null ? 20 : parseStrictInteger(rawLimit);
// parseStrictInteger is a parser function defined per the API contract.
```

This is not a requirement to use a specific library; the goal is to preserve the distinction between **absent** and **present but invalid**.

## 8. End-to-End Example: Updating a Line Item Quantity

Suppose the system lets sales staff change quantities on **incomplete** orders. The endpoint uses JSON Merge Patch and conditional updates:

```http
PATCH /v1/orders/o_902/items/it_18 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "quantity": 3
}
```

**Input contract** of the endpoint:

| Source | Field | Parse/schema conditions |
| --- | --- | --- |
| Path | `orderId` | String matching order ID pattern; do not auto-cast to number |
| Path | `itemId` | String matching line-item ID pattern |
| Header | `Authorization` | Bearer token syntax and authentication per supported mechanism |
| Header | `Content-Type` | Must be a Merge Patch media type accepted by the API |
| Header | `If-Match` | Valid strong ETag, matched against the target resource version |
| Body | `quantity` | JSON integer type, from 1 to 100; writable field |
| Body | Other fields | Rejected if not in the update schema |

**Business rules after validation:**

- The staff member is authorized to edit order `o_902` and line item `it_18`.
- The line item belongs to the specified order.
- The order has not transitioned to a state where editing is forbidden by the contract.
- The product still satisfies quantity or published reservation rules.
- The version seen by the client has not been updated by another transaction.

**Illustrative sequence:**

1. Receive request, enforce size limits, and route to the right method/path.
2. Verify credentials and permission scope; validate media type.
3. Parse body as JSON Merge Patch, ensuring valid syntax.
4. Check that `quantity` is a JSON integer; do not accept `"3"`, float `3.5`, or `null` if deletion is not allowed.
5. Check range `1..100` and writable fields.
6. Read related state, verify resource-specific permissions and business rules.
7. Verify `If-Match` and perform the version-conditional update **atomically**.
8. Return success or the appropriate error; do not partially write when the update transaction requires atomicity.

Example success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v9"

{
  "id": "it_18",
  "orderId": "o_902",
  "quantity": 3
}
```

Request variants and how they are classified:

| Case | Detection layer | Example response |
| --- | --- | --- |
| JSON body is `{"quantity": 3,}` | Syntax parsing | `400 Bad Request` |
| Body is `{"quantity": "3"}` | Schema/type check | `422 Unprocessable Content` or `400` per API policy |
| Body is `{"quantity": 101}` | Range check | `422` or `400` per API policy |
| Body has `"unitPrice": 1` when client cannot edit price | Writable field check | Appropriate validation or permission error |
| Header `Content-Type: text/plain` | Media type | `415 Unsupported Media Type` |
| Staff lacks update permission | Authentication/authorization | `401` or `403` depending on cause |
| Order already shipped; business rule forbids edits | Business/state | `409 Conflict` or specified business error code |
| ETag in `If-Match` mismatches | Update precondition | `412 Precondition Failed` |
| Endpoint requires `If-Match` but it is missing | Precondition | `428 Precondition Required` |

Classification between `400` and `422`, or between `409` and `422`, is not chosen identically by every API. **The contract must specify a consistent classification**, and the error meaning must still help the client decide whether to fix syntax, fix data, or re-read state.

## 9. Designing Accurate and Actionable Error Responses

A good error tells the client **which field, where it is located, and which rule failed**, without leaking sensitive data or implementation details. Problem Details for HTTP APIs (`application/problem+json`) can be used:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "One or more request fields are invalid.",
  "errors": [
    {
      "in": "body",
      "field": "quantity",
      "code": "expected_integer",
      "message": "quantity must be an integer."
    }
  ]
}
```

`type`, `title`, `status`, and `detail` are components of Problem Details. The `errors` array is an **API extension** that must be documented; the `in` attribute indicates whether the error came from `path`, `query`, `header`, or `body`. For large payloads, cap the number of returned errors, prefer stable error codes, and avoid messages that expose credentials, SQL statements, stack traces, or sensitive content.

Maintain an **error mapping** by category:

- **Malformed request:** invalid HTTP/URI/JSON syntax or uninterpretable → typically `400`.
- **Unsupported media type:** cannot process declared body type → `415`.
- **Schema/field/value:** structure understood but wrong type or constraint → typically `422` or `400` per contract.
- **Authentication/authorization:** missing auth or unauthorized → `401`/`403`, sometimes `404` to avoid revealing resource existence per policy.
- **Business conflict:** resource state forbids the operation → possibly `409`.
- **Conditional update:** `If-Match` unsatisfied → `412`; required condition missing → `428`.

Do not “catch every exception and return 400”: system errors, database timeouts, or broken dependencies can be `5xx` errors and need dedicated observability and handling. Returning the wrong error category makes it hard for integrating clients to decide whether to fix the request, re-authenticate, or retry.

## 10. Security and Reliability of Parsing

Input is untrusted in **every location**: path, query, header, and body. Type-accurate parsing is necessary but not sufficient for security.

**Protecting input boundaries**

- Limit total request size, number of headers/query parameters, JSON depth, array element counts, and parser execution time to prevent overload.
- Choose a policy for duplicate parameters or keys. Proxies, API gateways, and servers may differ in handling repeated values; do not let parsing discrepancies become a vulnerability.
- Decode URLs and Unicode consistently; prevent double decoding, path traversal, control characters, or delimiter mishandling.
- Use parameterized SQL queries and safe file APIs; **parsed values must still never be concatenated directly into SQL or system paths**.
- Enforce a writable-field allowlist to prevent *mass assignment*: clients must not set `isAdmin`, `createdAt`, or `unitPrice` if they are read-only fields.
- Enforce per-resource authorization; do not assume a well-formed ID implies the caller is allowed to view/edit it.

**Ensuring reliable updates**

- Use `If-Match` or a suitable versioning mechanism to prevent concurrent update overwrites when business logic requires it.
- If an API accepts multiple changes in one request, define transaction boundaries and ensure state is not partially written if a later check fails.
- For requests that may be retried, design idempotent semantics or an idempotency key mechanism when needed. Do not confuse HTTP method idempotency with the server never producing unintended side effects in all cases.
- Monitor parse/validation error rates by endpoint and error code, while **not logging full tokens, personal data, or sensitive payloads**.

## 11. Testing Type Conversion and Validation Contracts

Do not test only a valid request; test **boundaries that clients in different languages may interpret differently**.

| Data type | Cases to test | What to verify |
| --- | --- | --- |
| Query integer | `limit=1`, `limit=100`, `limit=0`, `limit=101`, `limit=1.5`, `limit=abc`, `limit=01` | Accepted/rejected values and stable default |
| Query boolean | `true`, `false`, `0`, `yes`, omitted, repeated parameter | No ambiguous truthiness |
| JSON number | `3`, `3.0`, `3.5`, `"3"`, `null`, very large numbers | Parser and schema behave as defined |
| Dates | Valid dates, `2026-02-30`, timestamp missing offset | No wrong date shift or default timezone dependency |
| String/ID | Leading zeros, whitespace, Unicode, URL-encoded characters | Identifier preserved and not double-decoded |
| JSON structure | Bad commas, duplicate keys, unknown fields, deep objects, huge arrays | Not silently accepted; resource limits enforced |
| Updates | Missing field, `null`, read-only field, matching/mismatching ETag | No unintended writes; conflicts detected |
| Permissions & state | Valid ID without permission, locked resource, shipped status | Distinguish valid parse from execution permission |

In integration tests, send **real HTTP requests** through the intended components (gateway/router/server), because those components determine how repeated queries, percent-encoding, headers, and bodies are received. For client SDKs, test serialization to ensure clients emit the right JSON types and URI representations.

A good test suite must prove: the same valid request always produces the same interpretation; invalid requests are always rejected consistently; and rejected requests produce no unintended data writes.

## 12. Practice Exercises

### Exercise A: Distinguishing Parsing from Business Logic

Given the request:

```http
PATCH /v1/orders/o_902/items/it_18 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "v8"
Authorization: Bearer <access_token>

{
  "quantity": "5"
}
```

Suppose the contract requires `quantity` to be a JSON integer from 1 to 100 and the order must not yet be shipped. Question: does the system need to query the order's status before deciding whether `quantity` is valid?

**Suggested answer:** No. JSON parses successfully, but `"5"` is a string, violating the schema right at the type-checking layer. The server can reject it before running the “has the order shipped” rule. Only after fixing the body to `{"quantity":5}` are the value, permissions, and corresponding business state evaluated.

### Exercise B: Choosing Type Conversion

For endpoint `GET /v1/products?available=false&limit=20`, mark true/false and explain:

1. `Boolean("false")` can be used to parse `available`.
2. `limit=20.5` should be rounded to `20` so the client does not get an error.
3. If `limit` is omitted, the server can use default `20` when published in the contract.
4. `available` can be a query string over HTTP yet become a boolean after parsing.
5. If `limit=2&limit=50`, the framework may pick whichever value it wants because HTTP defines uniqueness.

**Answers:** (1) False, because non-empty strings evaluate to true; (2) False, if an integer is required, do not auto-round; (3) True; (4) True; (5) False, the contract must specify how to interpret or reject repeated parameters.

### Exercise C: Designing Error Responses

A client sends `{"quantity":0}`, which is valid JSON syntax and a valid integer type, but the contract requires `quantity ≥ 1`. Propose an HTTP status code and error payload.

**Reference answer:** Use `422 Unprocessable Content` if the contract classifies content-constraint violations under `422` (or `400` if that is the uniform policy). Return a stable error code such as `out_of_range`, `in=body`, `field=quantity`, the allowed range `1..100`, and write no data.

## 13. Key Takeaways and Pre-Release Checklist

**Parsing answers “can the data be interpreted accurately?”; schema validation answers “does the data obey the contract?”; business validation answers “is the operation valid under current state and permissions?”.** These three questions must remain distinct, even if the system executes them in a shared pipeline.

Before publishing an endpoint, verify:

- Each field resides in path, query, header, or body; the schema states type, requiredness, format, and bounds.
- Missing values, `null`, empty strings, `0`, `false`, unknown fields, and duplicate parameters/keys have published behavior.
- Decoding and type conversion rules are explicit, without relying on implicit casting or default timezones.
- Permission, state, and business invariant checks occur once inputs are meaningful; necessary updates are protected against contention.
- Error responses include HTTP status, field location, and stable error codes without leaking internal details.
- Tests cover valid and boundary inputs, parse errors, schema errors, permission errors, and business errors.

When this sequence is followed properly, the API becomes **easier to integrate**, reduces client–server discrepancies, and better protects data consistency, security, and performance as the system scales.

### Reference Standards

- **RFC 9110 — HTTP Semantics:** methods, headers, conditional updates, and status code meanings.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** URI syntax and percent-encoding.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** syntax, value types, and notes on duplicate member names.
- **RFC 3339 — Date and Time on the Internet: Timestamps:** timestamp format and offsets.
- **RFC 7396 — JSON Merge Patch:** update semantics and `null` values.
- **RFC 6902 — JSON Patch:** list of update operations.
- **RFC 9457 — Problem Details for HTTP APIs:** error representation structure.