# Representing Validation Errors with Field Paths and Multiple Violations

## 1. Why Returning Only "Invalid Data" Is Not Enough

A partner sends a shipment creation request. The request has eight issues: malformed order ID pattern, empty recipient name, invalid phone format, two packages with out-of-range weights, missing home delivery address, an invalid pickup point ID, and an invalid timestamp. If the API returns only:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"message": "Invalid request"}
```

then the caller has no idea **which fields** need fixing. They must guess, make repeated calls, possibly log full personal data to investigate, increasing integration load and latency. A useful error contract must answer:

1. **What kind of error caused the failure?** Malformed JSON syntax, schema violation, cross-field constraint, authorization, or business conflict?
2. **Where is the error?** Body, query, path parameter, or header; for nested JSON, the exact property or array element.
3. **How many violations can be safely identified?** Clients can fix multiple fields in a single pass instead of probing one error at a time.
4. **Which data should the caller rely on to handle it?** HTTP status, stable error codes, and field paths; never branch logic on natural-language message wording.
5. **Did the API execute any side effects?** For validation errors committed to total rejection, no unintended partial shipment may be created.

In the **Designing Errors as Part of the Contract** chapter, errors are not arbitrary text added after coding finishes. They are **a response category with stable schemas and semantics**, just like success responses. Designing this supports reliable, secure, testable, and backward-compatible integration APIs across systems.

### 1.1. Distinguishing Overall Errors from Individual Violations

| Concept | Meaning | Example |
| --- | --- | --- |
| **HTTP status** | HTTP-layer signal of request outcome | `422 Unprocessable Content` |
| **Overall error code** | Request-level root cause classification | `INPUT_VALIDATION_FAILED` |
| **Violation** | A specific rule that was not satisfied | `OUT_OF_RANGE` at `/packages/0/weightGrams` |
| **Field path** | Locates the affected data | `/recipient/phone` |
| **Human-readable message** | Helps fix the issue; localizable | "Phone number format is invalid" |
| **Rule parameters** | Limits or conditions useful for display | `{"minimum": 1, "maximum": 30000}` |
| **Request/correlation ID** | Links response to logs and traces | `req-7731` |

A single request can receive **one overall error with multiple violations**. That does not mean multiple HTTP responses, nor does it mean the server partially committed valid fields.

## 2. Sample Contract: Shipment Request Creation API

To illustrate consistently, assume the API accepts:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "deliveryMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "Nguyen An",
    "phone": "+84901234567"
  },
  "packages": [
    {"weightGrams": 1200}
  ],
  "deliveryAddress": {
    "line1": "12 Nguyen Trai",
    "countryCode": "VN"
  },
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

The illustrative contract specifies:

| Data | Rule |
| --- | --- |
| `orderId` | Required; pattern `^ORD-[A-Z0-9]{4,12}$` |
| `deliveryMethod` | Required; `HOME_DELIVERY` or `PICKUP` |
| `recipient.name` | Required; string of 1–80 Unicode code points |
| `recipient.phone` | Required; international phone string per published rules |
| `packages` | Required array; 1–10 packages |
| `packages[i].weightGrams` | Integer 1–30,000 grams |
| `deliveryAddress` | Required if `HOME_DELIVERY`; forbidden if `PICKUP` |
| `deliveryAddress.line1` | Required if address present; string 1–160 characters |
| `deliveryAddress.countryCode` | Required if address present; supported country code |
| `pickupPointId` | Required if `PICKUP`; forbidden if `HOME_DELIVERY` |
| `readyAt` | Required; valid RFC 3339 date-time string with offset |

Beyond structure, the server checks **total weight does not exceed 50,000 grams**, permission on the order, and order state at write time. These are business conditions that may require custom logic rather than being decided solely by JSON Schema.

### 2.1. An Invalid Body with Multiple Causes

```json
{
  "orderId": "ORD-58",
  "deliveryMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "",
    "phone": "090-abc"
  },
  "packages": [
    {"weightGrams": 0},
    {"weightGrams": 35000}
  ],
  "pickupPointId": "PUP-HCM01",
  "readyAt": "2026-02-30T09:00:00Z"
}
```

This is **syntactically valid JSON**. The server can parse it into an object and detect eight violations: `orderId` fails the pattern; `name` is too short; `phone` is malformed; `weightGrams` at index 0 is below minimum; `weightGrams` at index 1 exceeds maximum; `deliveryAddress` is missing; `pickupPointId` is disallowed for home delivery; and `readyAt` is a nonexistent calendar date.

If the system enforces date-time format validation per contract, it has enough context to report the `readyAt` violation. Simply having `format: "date-time"` in JSON Schema does not automatically guarantee every validator rejects invalid dates: under some Draft 2020-12 configurations, `format` is treated as an annotation only.

## 3. A Structured Error Response with Multiple Violations

Two design directions are common:

- Create a **custom error format** with an `error` object and a `violations` array.
- Use **Problem Details for HTTP APIs** (RFC 9457), media type `application/problem+json`, extended with API-defined properties such as `code`, `requestId`, and `violations`.

This lesson picks the second direction for its primary example. **RFC 9457 does not predefine a standard `violations` array structure**; that is an **extension of the illustrative API contract**. Other APIs may use custom formats if documented and kept consistent.

### 3.1. Illustrative HTTP Response

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-7731
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "The request has 8 input data violations",
  "instance": "urn:example:problem-occurrence:req-7731",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-7731",
  "violations": [
    {
      "location": "body",
      "path": "/orderId",
      "code": "PATTERN_MISMATCH",
      "message": "Order ID does not match the required format",
      "params": {"patternId": "ORDER_ID"}
    },
    {
      "location": "body",
      "path": "/recipient/name",
      "code": "TOO_SHORT",
      "message": "Recipient name cannot be empty",
      "params": {"minLength": 1}
    },
    {
      "location": "body",
      "path": "/recipient/phone",
      "code": "INVALID_PHONE_FORMAT",
      "message": "Phone number does not match a supported format"
    },
    {
      "location": "body",
      "path": "/packages/0/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Weight must be between 1 and 30000 grams",
      "params": {"minimum": 1, "maximum": 30000}
    },
    {
      "location": "body",
      "path": "/packages/1/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Weight must be between 1 and 30000 grams",
      "params": {"minimum": 1, "maximum": 30000}
    },
    {
      "location": "body",
      "path": "/deliveryAddress",
      "code": "REQUIRED",
      "message": "Delivery address is required for home delivery"
    },
    {
      "location": "body",
      "path": "/pickupPointId",
      "code": "FORBIDDEN_FOR_METHOD",
      "message": "Do not provide a pickup point for home delivery"
    },
    {
      "location": "body",
      "path": "/readyAt",
      "code": "INVALID_DATE_TIME",
      "message": "Timestamp does not exist or is not valid RFC 3339"
    }
  ],
  "truncated": false
}
```

In this example:

- `422` is the convention chosen by this API for parseable JSON that **cannot be processed due to validation rules**. Another API could choose `400` for schema errors and still be reasonable if consistent.
- `type` identifies the **problem category**; `title` is a short summary; `status` echoes the HTTP status to aid contexts inspecting the representation alone; `detail` describes the specific incident; `instance` identifies the error occurrence as chosen by the application.
- `code` is the stable **request-level error code** for clients; `violations[].code` is the **specific rule code**, not an HTTP status.
- `location: "body"` indicates a path inside the JSON request body, not a server URL or filesystem path.
- `path` uses **JSON Pointer** syntax to pinpoint the field location, including array indices.
- `params` carries display parameters safe to share. Not every violation must include `params`.
- `truncated: false` indicates the response **was not capped by the example policy's violation limit**; if truncated, the server must signal it clearly.

**Note on `instance`:** A reference URI helps correlate the incident, yet does not imply a `GET`-able endpoint. Here, `urn:example:problem-occurrence:req-7731` is purely an illustrative identifier, not a public resource URI accessible to clients.

### 3.2. Which Fields Should Remain Stable?

| Field | What Should Clients Use It For? | Should Clients Depend on Exact Values? |
| --- | --- | --- |
| HTTP status | Distinguishing HTTP outcome classes | Yes, per semantics and contract |
| `type` | Identifying Problem Details category | Yes, if published and managed by the API |
| `code` | Request-level branching | Yes, per published code set |
| `violations[].code` | Deciding how to highlight/fix fields | Yes, per published code set |
| `location` + `path` | Attaching messages to input locations | Yes, per location rules and schema |
| `params` | Displaying limits, correction hints | Conditionally, per rule code |
| `message`/`detail` | Display and user support | **Never** parse or compare strings for decisions |
| `requestId` | Searching logs/traces and filing support tickets | Never use as a business identifier |
| `truncated` | Knowing the error list may be incomplete | Yes, if standardized |

When using Problem Details, `status` in the body **does not replace** the actual HTTP response status. Servers must keep them aligned; clients handling HTTP responses should prioritize the actual received status for HTTP-layer decisions.

## 4. JSON Pointer Field Paths: Pinpointing Exact Locations

**JSON Pointer** (RFC 6901) is a syntax referencing a location inside a JSON value. In the JSON string form commonly used in `path`:

- The **empty string `""`** references the entire root JSON value.
- `/recipient/name` references the `name` field inside the `recipient` object.
- `/packages/0/weightGrams` references the weight field of the array element at **index 0**.
- Each segment following `/` is a reference token ordered along the JSON structure.

Example:

```json
{
  "recipient": {
    "name": "Nguyen An"
  },
  "packages": [
    {"weightGrams": 1200},
    {"weightGrams": 800}
  ]
}
```

| Pointer | Location |
| --- | --- |
| `""` | Entire JSON object |
| `/recipient` | `recipient` object |
| `/recipient/name` | `name` property |
| `/packages` | `packages` array |
| `/packages/0` | First element |
| `/packages/1/weightGrams` | Weight of the second element |

### 4.1. `~` and `/` Characters in Property Names

JSON property names **can contain** slashes or tildes. Per RFC 6901, when encoding a property name into a JSON Pointer token:

1. Replace `~` with `~0`.
2. Replace `/` with `~1`.

Example:

```json
{
  "metadata": {
    "sales/region": "north",
    "owner~team": "ops"
  }
}
```

| Actual Property Name | Pointer |
| --- | --- |
| `sales/region` | `/metadata/sales~1region` |
| `owner~team` | `/metadata/owner~0team` |
| `a~1b` | `/metadata/a~01b` if this property exists |

When decoding a token, replace `~1` with `/` **first**, then replace `~0` with `~`. For example, `~01` decodes to the literal string `~1`, **not** `/`. Reversing that order causes clients to highlight the wrong field or introduces risks when handling untrusted data.

### 4.2. Missing Required Fields: Pointers Can Point Where No Value Exists Yet

Suppose the request omits `deliveryAddress`. In the response, the illustrative API selects:

```json
{
  "location": "body",
  "path": "/deliveryAddress",
  "code": "REQUIRED",
  "message": "Missing deliveryAddress field"
}
```

**This pointer indicates where the field must be added, even though it does not yet exist in the input.** Hence, clients cannot blindly run "read value at `path`" expecting a value back. The contract must clarify that `path` is **the field location associated with the violation**, not a guarantee the pointer resolves inside the submitted request.

An alternative is pointing to the parent object and adding `field: "deliveryAddress"`. Both work, **but should never be mixed inconsistently across endpoints**. This lesson points directly to the missing field to simplify UI mapping.

### 4.3. Whole-Body Errors and Multi-Field Errors

If the request should be an object but the client sends an array, the violation can point to the root:

```json
{
  "location": "body",
  "path": "",
  "code": "EXPECTED_OBJECT",
  "message": "Body must be a JSON object"
}
```

For the rule **total weight of all packages must not exceed 50,000 grams**, no single `weightGrams` field is solely at fault. You can use:

```json
{
  "location": "body",
  "path": "/packages",
  "code": "TOTAL_WEIGHT_EXCEEDED",
  "message": "Total weight exceeds 50000 grams",
  "params": {"maximumTotalGrams": 50000}
}
```

For a two-field rule like `readyAt` must precede `deliverBefore`, the API can set `path: "/deliverBefore"` as the target to adjust and add `relatedPaths: ["/readyAt"]` per extension contract. Do not duplicate a single violation into two fake errors just to attach both fields.

### 4.4. Distinguishing Body Pointers from HTTP Query, Path, and Header Parameters

`/recipient/name` is a **location inside the JSON body**, not the URI path `/v1/recipients/name`. For HTTP parameters, publish a distinct location structure:

```json
{
  "violations": [
    {
      "location": "query",
      "name": "limit",
      "code": "OUT_OF_RANGE",
      "message": "limit must be between 1 and 100"
    },
    {
      "location": "path",
      "name": "orderId",
      "code": "PATTERN_MISMATCH",
      "message": "Order ID format is invalid"
    },
    {
      "location": "header",
      "name": "If-Match",
      "code": "INVALID_HEADER_VALUE",
      "message": "Header does not match the required format"
    }
  ]
}
```

In this example, when `location = "body"`, `path` is a JSON Pointer; for `query`, `path`, or `header`, `name` holds the **HTTP parameter name**, avoiding treating query strings as JSON. Publish how repeated query parameters, repeated headers, and case-insensitive header names are handled.

**Never embed sensitive `Authorization` header contents into `message` or `params`.** Credential validation failures generally warrant a dedicated `401` response, not an ordinary `violation`.

## 5. How to Aggregate Multiple Violations in One Response

A request may fail on multiple independent fields. Returning multiple violations lets clients fix them in one pass; yet aggregation has boundaries around security, computation cost, and dependent conditions.

### 5.1. When Should Multiple Errors Be Collected?

- The JSON **parses cleanly**, body size is within limits, and multiple constraints can be evaluated.
- Rules are independent, e.g., `recipient.name` is too short and `packages/0/weightGrams` is `0`.
- The client is a form or sync system needing a clear error list to fix data.
- Validation does not require sensitive lookups or leak state of unauthorized resources.

If JSON is truncated mid-stream, there is no complete data tree to validate every field; **do not fabricate a full schema error array**. If a token lacks access to an entity, do not validate and leak internal state just to build a violation list.

### 5.2. Fail-Fast and Collect-All Are Both Valid Choices

| Strategy | Pros | Cons | Best Fit |
| --- | --- | --- | --- |
| **Fail-fast** | Low overhead; avoids deep processing of suspicious input | Client must fix and resubmit one by one | Broken syntax, auth failure, oversized body |
| **Collect-all** | Client fixes many errors in one round; UI-friendly | Higher cost; requires ordering and caps | Structural validation on authorized inputs |
| **Layered conditional** | Returns multiple errors at safe layers, stops before sensitive state | Client does not receive every potential violation | Most real-world integration APIs |

A sensible sequence: enforce size limits and required access checks; parse JSON; evaluate independent schema constraints; evaluate cross-field rules; finally enforce authorization/business conditions at appropriate points. Implementation order may vary, yet **never cause business side effects before required preconditions pass**, and never leak sensitive check outcomes to unauthorized callers.

### 5.3. Capping Violation Counts and Signaling Truncation

A body with 10,000 invalid elements could generate 10,000 error objects if collected unrestricted. That wastes CPU, memory, and bandwidth and creates an abuse surface. APIs should cap returned errors—for instance, **at most 20 violations** in this illustrative contract.

```json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "violations": [
    {
      "location": "body",
      "path": "/packages/0/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Invalid weight"
    }
  ],
  "truncated": true
}
```

For brevity, this example truncates the array to one element, whereas `truncated: true` indicates the system **did not return every violation found**; a real response could contain up to 20 items. **Do not treat `violations.length` as the total error count** when the list is truncated. Exposing the exact total error count is unnecessary, especially when computing all errors is expensive or involves sensitive data.

### 5.4. Ordering, Deduplication, and Conditional Errors

Some validators emit errors in schema field order; others follow input order. If clients rely on "the first element is the most important error," swapping libraries can break the contract. Therefore:

- If order **matters**, publish the ordering rule (e.g., schema/JSON Pointer order or a `priority` field).
- If order **is unspecified**, clients must not depend on array position for logic.
- One path can violate **multiple rules**: `/recipient/name` can violate both pattern and max length. Do not assume each `path` appears at most once.
- If `deliveryAddress` is missing, avoid emitting extra errors for missing `line1` and `countryCode` under an object **that does not exist**, unless intentionally designed that way. Reporting the missing parent object is clearer.
- If a field has the wrong type, such as `packages: "abc"`, avoid nonsensical downstream errors like missing `/packages/0/weightGrams` since array elements do not exist.

Deduplication should operate on **rule semantics**, not by merging arrays and filtering on `message` text, because messages can be localized.

## 6. Distinguishing Syntax, Validation, Authorization, and Business Conflicts

Not every rejected request is a "validation error," and HTTP does not force every data error onto a single status code.

| Scenario | Typically Appropriate HTTP Status | Field Violations Array? |
| --- | --- | --- |
| Malformed JSON, unparseable | `400 Bad Request` | May return whole-body error; do not assume valid field pointers |
| Unsupported `Content-Type` | `415 Unsupported Media Type` | Usually describes media type issue, not per-field errors |
| Body too large | `413 Content Too Large` | Do not parse full body just to build error list |
| Missing field, wrong type, out of bounds | `400` or `422 Unprocessable Content` per contract | Can return multiple violations |
| Conflicting field combination | `400` or `422` per contract | Can return one or more semantic violations |
| Missing valid authentication | `401 Unauthorized` | Do not expose sensitive business details |
| No permission on resource | `403 Forbidden` or `404` per policy | Do not put resource state into violations |
| Order cancelled, cannot ship | `409 Conflict` for state conflict | Use dedicated business error code |
| `If-Match` no longer matches | `412 Precondition Failed` | HTTP precondition error, not a field validation failure |
| Traffic limit exceeded | `429 Too Many Requests` | Throttle/`Retry-After`, do not edit JSON |
| Dependency/server error | Appropriate `5xx` | Never invent field errors to hide system failures |

With **`422`**, the assumption is that the server understands the media type and syntax of the content, yet cannot process the contained instructions. An API can equally use **`400` for validation**; publish one rule and test consistently rather than designing clients around `message` wording.

### 6.1. Broken JSON Syntax: No Reliable Field Pointer

Example body:

```text
{"recipient": {"name": "Nguyen An",}, "packages": [
```

The JSON has a syntax error. Parsers may provide **line/column/byte offset** where parsing failed, yet that is not necessarily a dereferenceable JSON Pointer field path. An appropriate response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-json",
  "title": "Invalid JSON",
  "status": 400,
  "code": "INVALID_JSON",
  "detail": "Unable to parse request body as JSON"
}
```

If an API wishes to expose parser position, use dedicated fields such as `line` and `column` with documented units/definitions. **Do not turn parser positions into fake JSON Pointers**, and never echo raw body fragments containing sensitive data in the error message.

### 6.2. Business Errors May Need Context Instead of Field Paths

A request has a properly formatted `orderId`, valid address, and valid weight, yet order `ORD-5831` is already cancelled. Error:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_NOT_SHIPPABLE",
  "detail": "Order is not in a state that permits creating a shipment"
}
```

Pointing to `/orderId` might help the UI locate the order, yet **the root cause is not a syntactic problem with `orderId`**. Distinguish `ORDER_NOT_SHIPPABLE` from `PATTERN_MISMATCH` so the client does not blindly swap a valid ID for another.

### 6.3. A Validation Error Response Is Not "Partial Success"

In the illustrative contract, when the server returns `422`, **no new shipment request is created**. Do not return `207 Multi-Status` simply because multiple fields failed: `207` belongs to WebDAV's multi-status model, not standard error reporting for multiple violations in a single JSON request. For batch APIs with per-item outcomes, define a **separate batch contract** covering partial success, rollback, and retries.

Even when a validation error causes total rejection, the server may still write technical/audit logs. Guaranteeing "no business side effect created" does not mean "write zero diagnostic traces."

## 7. Designing Machine-Readable Violation Codes

Violation codes should be **stable, concise, independent of display language**, and clearly defined in public docs.

| `violations[].code` | Typical Condition | Safe Parameters That Can Be Provided |
| --- | --- | --- |
| `REQUIRED` | Missing required property | `field` if using parent object path |
| `TYPE_MISMATCH` | String sent instead of number or object | `expectedType` |
| `TOO_SHORT` | Length below minimum | `minLength` |
| `TOO_LONG` | Length exceeds maximum | `maxLength` |
| `OUT_OF_RANGE` | Number outside `minimum`/`maximum` | `minimum`, `maximum`, `unit` |
| `PATTERN_MISMATCH` | Order ID or identifier fails pattern | `patternId` instead of exposing complex regex |
| `INVALID_PHONE_FORMAT` | Phone number fails supported formats | Published format identifier |
| `INVALID_DATE_TIME` | Invalid timestamp string | `format: date-time` or rule name |
| `INVALID_ENUM_VALUE` | Value not in accepted set | Allowed values list if non-sensitive |
| `TOO_MANY_ITEMS` | Array exceeds limit | `maxItems` |
| `DUPLICATE_ITEM` | Two elements duplicate by business key | `relatedPaths` if helpful |
| `FORBIDDEN_FOR_METHOD` | Field disallowed for current option | `method` when safe |
| `INVALID_COMBINATION` | Two fields conflict | `relatedPaths` or constraint name |
| `TOTAL_WEIGHT_EXCEEDED` | Total weight exceeds supported maximum | `maximumTotalGrams` |

There is no need to invent a distinct code for every property: `OUT_OF_RANGE` works across many paths alongside `minimum`/`maximum`. Yet when clients need a distinct business decision, a specialized code like `TOTAL_WEIGHT_EXCEEDED` is appropriate.

### 7.1. Never Use `message` as a Control Key

Today the server returns "Recipient name cannot be empty"; tomorrow the content team changes it to "Please enter recipient name," or the response switches to English. The exact same violation should keep `code: "TOO_SHORT"` and `path: "/recipient/name"`.

Clients can:

- Display the server-localized `message`.
- Or translate locally using `code` and meaningful `params`, if both parties agree.

Do not parse the number `80` out of a sentence to determine `maxLength`; use schema-defined parameters if the client needs to render constraints.

### 7.2. Context in `params` Must Be Documented

`params: {"maximum": 30000}` is ambiguous if the client does not know the unit. Publish `"unit": "gram"` or fix the unit in the field's schema. Never place raw user-entered values, tokens, full addresses, or lists of entities they lack permission to view inside `params`.

Parameters should be included only when **useful, stable, and non-sensitive**. Not every validation rule needs `params`.

## 8. Defining a Schema for Error Responses

An API team should specify error responses in OpenAPI or matching contract specs, rather than burying examples in a README. Below is an **illustrative JSON Schema Draft 2020-12** for the validation extension of Problem Details:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ValidationProblem",
  "type": "object",
  "required": ["type", "title", "status", "code", "violations"],
  "properties": {
    "type": {"type": "string"},
    "title": {"type": "string"},
    "status": {"type": "integer", "const": 422},
    "detail": {"type": "string"},
    "instance": {"type": "string"},
    "code": {"type": "string", "const": "INPUT_VALIDATION_FAILED"},
    "requestId": {"type": "string"},
    "truncated": {"type": "boolean"},
    "violations": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "required": ["location", "code", "message"],
        "properties": {
          "location": {
            "type": "string",
            "enum": ["body", "query", "path", "header"]
          },
          "path": {"type": "string"},
          "name": {"type": "string"},
          "code": {"type": "string", "minLength": 1},
          "message": {"type": "string"},
          "params": {"type": "object"},
          "relatedPaths": {
            "type": "array",
            "items": {"type": "string"}
          }
        },
        "if": {
          "properties": {"location": {"const": "body"}},
          "required": ["location"]
        },
        "then": {"required": ["path"]},
        "else": {"required": ["name"]}
      }
    }
  }
}
```

This schema describes only **the validation error response under the example API's convention**: fixed `422` status, at most 20 items, `location: body` requiring `path`, and other HTTP locations requiring `name`. If an API returns `400` for some validation errors, add appropriate schemas/responses rather than altering the number manually at runtime and creating contract mismatches.

Because Problem Details permits **extension members**, this schema does not forbid extra properties. Clients should ignore unfamiliar extensions while validating fields they actually consume. If considering disallowing extra fields, evaluate the compatibility impact when the provider adds new metadata.

**A schema alone does not prove `path` is a valid JSON Pointer or targets the right node**; `type: "string"` is insufficient. The server must test pointer generation logic (including escaping `~` and `/`), `path` values for missing fields, and `location` mapping. Also verify that `status` in the body matches the actual HTTP status and media type is `application/problem+json`.

### 8.1. API Design Choices and Shared Standards Must Be Kept Distinct

Problem Details standardizes core members, **not `code` naming or `violations` structure across all providers**. Therefore, when publishing:

1. Specify the version of the error contract.
2. Provide concrete examples for scalar fields, arrays, and multi-field errors.
3. Publish the violation code catalog and HTTP status mappings.
4. Distinguish **required** fields from optional ones.
5. Document pointer syntax, ordering, list caps, and `truncated` behavior.
6. Define how adding new error codes or `params` affects consumers.

## 9. How Clients Read and Map Multiple Errors to the UI

A UI or consumer service must **classify the response first**, before inspecting `violations`. Never assume every non-2xx response contains a field violation array.

```mermaid
flowchart TD
    A["Client receives HTTP response"] --> B{"Complete response received?"}
    B -->|No| N["Network/timeout error: outcome may be unknown"]
    B -->|Yes| C{"Published Content-Type + status + error type?"}
    C -->|"422 + validation problem"| D["Read violations and validate schema"]
    C -->|"401/403"| E["Handle auth/permissions"]
    C -->|"409/412"| F["Handle conflict/current state"]
    C -->|"429/503"| G["Throttle requests/safe retry"]
    C -->|"Other"| H["Handle overall error per contract"]
    D --> I["Group by location and path/name"]
    I --> J["Highlight fields and show form-level errors"]
```

### 9.1. JavaScript JSON Pointer Mapping Example

The following sample **only converts pointers into location tokens** without indexing objects via untrusted keys:

```javascript
function decodeJsonPointer(pointer) {
  if (pointer === "") return [];
  if (typeof pointer !== "string" || !pointer.startsWith("/")) {
    throw new Error("Invalid JSON Pointer");
  }
  return pointer
    .slice(1)
    .split("/")
    .map(token => token.replace(/~1/g, "/").replace(/~0/g, "~"));
}

const examples = [
  "/recipient/name",
  "/packages/1/weightGrams",
  "/metadata/sales~1region",
  "/metadata/owner~0team"
];

for (const path of examples) {
  console.log(path, decodeJsonPointer(path));
}
// /recipient/name           -> ["recipient", "name"]
// /packages/1/weightGrams   -> ["packages", "1", "weightGrams"]
// /metadata/sales~1region   -> ["metadata", "sales/region"]
// /metadata/owner~0team     -> ["metadata", "owner~team"]
```

In production, also **validate legal `~` escapes** (accepting only `~0` and `~1`), cap pointer length and token count, and never use untrusted tokens to access sensitive properties like `__proto__` in dynamic writes. Map pointers against **known form field registries**, rather than letting servers dictate arbitrary object structures.

### 9.2. Attaching Errors to Dynamic Arrays

If a form has two packages and receives `path: "/packages/1/weightGrams"`, the client attaches the error to the weight input of **the second package in the submitted request**. The path reflects **the position in the validated input**, not a permanent package ID.

If the user deletes or reorders packages **after submitting** but before the response arrives, indexing directly into the live UI with index 1 could highlight the wrong row. Solve this by retaining a request form snapshot/version, matching request IDs, or mapping indices back to stable UI row IDs built when sending the request.

### 9.3. Displaying Multi-Field and Form-Wide Errors

| Violation | Suggested Client Handling |
| --- | --- |
| `/recipient/name` `TOO_SHORT` | Highlight name input, show name guidance |
| `/packages/0/weightGrams` `OUT_OF_RANGE` | Highlight first package's weight |
| `/packages` `TOTAL_WEIGHT_EXCEEDED` | Show error on the package list section, not randomly on one package |
| `/deliveryAddress` `REQUIRED` | Expand address section and prompt for input |
| `""` `EXPECTED_OBJECT` | Show top-level form/request error |
| `location: "query", name: "limit"` | Fix request parameter or report integration bug; do not force onto JSON form |

**APIs should not return error codes that force clients to guess fixes.** Likewise, callers should not silently alter business-meaningful values (like reducing order quantity from 30 to 20) without user confirmation or authorized rules.

## 10. Security, Reliability, and Performance of Error Responses

### 10.1. Do Not Leak Input Data or Internal State

Error responses may be stored at clients, gateways, logs, APMs, or support tools. Therefore:

- Never echo bearer tokens, passwords, API keys, card details, full addresses, or entire bodies in `detail`/`message`.
- Never include raw SQL, stack traces, table names, shards, or file paths in consumer error codes.
- Never reveal "order ID exists in another tenant" just to return a detailed violation.
- Return only public-safe `params`; length bounds are usually safe, whereas another account's balance is not.
- Enforce proper authentication and authorization **before disclosing business or resource-specific errors**, matching the API's security model.

An `X-Request-Id` helps both sides correlate logs, yet **is not an authorization secret** and should not embed personal data or guessable internal IDs.

### 10.2. Bounding Validation Cost and Violation Counts

Collecting multiple errors can grow expensive on huge inputs or complex regexes. Providers should cap:

- Body size and JSON nesting depth prior to heavy validation.
- Array element counts and cross-field checks.
- Number of violations collected/returned.
- Execution time and resources allocated to regex evaluation.
- Cost of rules requiring database or partner lookups.

An API does not need a database query to notice `quantity: "abc"` has the wrong type. Conversely, checking "sufficient inventory" relies on dynamic state and **should not be disguised as a static schema error**.

### 10.3. Failed Validation and Business Side Effects

In the illustrative shipment creation API, a `422 INPUT_VALIDATION_FAILED` response commits to **creating no shipment request**. The provider must verify all prerequisites before writing, or guarantee rollback/proper transaction semantics. Never create several packages and then return `422` as if the whole request were rejected, unless the API explicitly publishes a partial-processing model.

In distributed systems, passing validation at read time does not guarantee conditions still hold at write time; protect invariants against race conditions. Validation errors **do not solve** `POST` retries after timeouts: clients still need idempotency keys or result reconciliation when responses are lost.

### 10.4. Observing Errors Without Metric Cardinality Explosion

Track failed validation counts and rates of `code`/`violations[].code`, endpoint, consumer version, and deployment region. **Never put raw `path` values containing IDs, UUIDs, or arbitrary dynamic indices into unbounded metric labels**, as that causes cardinality spikes. Normalize paths like `/packages/{index}/weightGrams` for aggregation if needed.

Log sufficient correlation IDs and rule codes; avoid storing sensitive raw payloads. A spike in `TYPE_MISMATCH` after a new SDK release points to consumer integration issues, whereas a spike in `409` usually calls for analyzing business state separately from schema errors.

## 11. Validation in POST, PUT, and PATCH: Where Do Pointers Point?

In a creation `POST` whose body is the resource representation, `path` naturally targets the input body. Update methods have different semantics:

| Method / Format | Point to Clarify |
| --- | --- |
| `POST` create resource | Pointer normally targets the submitted creation body |
| `PUT` replace resource | Pointer targets the replacement representation; missing fields differ in meaning from PATCH |
| `PATCH application/merge-patch+json` | Body contains only changes; omitted fields stay intact, `null` requests property removal per JSON Merge Patch |
| `PATCH application/json-patch+json` | Body is an **array of operations**; pointer to a faulty operation differs from pointer to the target field on the resource |

JSON Patch example:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: shipping.example.test
Content-Type: application/json-patch+json
If-Match: "shipment-rev-4"

[
  {"op": "replace", "path": "/packages/0/weightGrams", "value": -2}
]
```

There are at least **two distinct locations**:

- `/0/value`: where the value `-2` lives **inside the patch request document**.
- `/packages/0/weightGrams`: the target resource location the patch intends to modify.

If the API has only a `path` field, clients can confuse the two scopes. Options include adding `pathSpace: "request-body"` or `"target-resource"` per contract, or keeping `path` always on the request body with `targetPath` for the resource target. **Never silently flip the meaning of `path` between POST and PATCH without publishing it.**

If a patch is structurally valid yet stale relative to the current resource version, `412 Precondition Failed` applies when `If-Match` fails. If business state forbids updates, `409 Conflict` may apply. Every update must still verify permissions, post-patch state schema, and ensure invalid data is never persisted.

## 12. Compatibility of the Error Contract

Changing the error contract can break clients even when success endpoints stay unchanged.

| Change | Risk to Consumers |
| --- | --- |
| Changing `code: "INPUT_VALIDATION_FAILED"` to a new code | Overall error handling branches stop working |
| Changing `path` from JSON Pointer to `recipient.name` | Client can no longer resolve field locations |
| Switching array indices from 0-based to 1-based | Errors attach to the wrong elements |
| Merging `location`/`name` into mixed path strings | Client cannot separate query/header/body |
| Removing `violations` or changing array to object | Breaks parsers and error UI |
| Changing `status` from 422 to 200 and "reporting errors in body" | Violates HTTP expectations, disrupts gateways/SDKs |
| Switching `message` from Vietnamese to English | Safe if clients rely on `code` rather than text |
| Adding new violation codes or `params` | Clients need fallbacks for unrecognized codes |
| Removing list caps or changing `truncated` | Can spike load and mislead UI error counts |

To evolve safely:

1. Keep **paths and meanings** stable for published rules.
2. Clients need **fallbacks** for new error codes and must not crash on unfamiliar extension properties.
3. For breaking changes, publish a new version/contract or proper transition window.
4. Test **HTTP status, media type, response schema, error codes, pointers, and postconditions**, not just body text.
5. Evaluate adding/tightening request validation: rejecting a field value that used to be accepted is a behavioral change for consumers, even with a well-formed error response.

## 13. Test Matrix Specific to Multi-Violation Errors

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| E01 | Valid request | No validation problem; success outcome per contract |
| E02 | Empty `recipient.name` | Single `TOO_SHORT` violation with pointer `/recipient/name` |
| E03 | `packages[0].weightGrams = 0` | `OUT_OF_RANGE` at `/packages/0/weightGrams` |
| E04 | `packages[1].weightGrams = 35000` | Pointer targets second element, not first |
| E05 | Two independent invalid fields | Single response contains both violations, neither dropped |
| E06 | Missing `deliveryAddress` with `HOME_DELIVERY` | `REQUIRED` at `/deliveryAddress` even though property is absent |
| E07 | `HOME_DELIVERY` with `pickupPointId` | `FORBIDDEN_FOR_METHOD` on disallowed field |
| E08 | Total weight violation | Error at `/packages` or published cross-field convention |
| E09 | JSON root is an array instead of object | Whole-body error with `path: ""` when JSON tree exists |
| E10 | Malformed JSON syntax | `400 INVALID_JSON`, no fabricated field pointers |
| E11 | Content type `text/plain` | `415` or media type response per contract |
| E12 | Oversized body | `413`, do not parse or echo full body |
| E13 | Field name containing `/` or `~` | Pointer properly escaped with `~1` and `~0` |
| E14 | More than 20 identifiable violations | At most 20 items and `truncated: true` per contract |
| E15 | Single field violates two rules | Both codes expressed or documented precedence applied |
| E16 | Independent error while parent object has wrong type | Avoid flood of meaningless child errors |
| E17 | Token lacks permission on order | No state or internal error fields leaked |
| E18 | API returns translated `message` | `code` and `path` keep meaning, client handles identically |
| E19 | Server sends HTTP 422 with body `status: 400` | Contract test catches inconsistency |
| E20 | Form reorders array while awaiting response | Client does not attach error to wrong row |
| E21 | `PATCH` with invalid value | Distinguishes patch document pointer from target resource pointer |
| E22 | Request rejected for validation | No shipment request or unintended business side effects created |
| E23 | `type` or `code` unknown to old client | Client falls back safely |
| E24 | Request ID logged in header and body | Correlates logs; contains no secrets |

### 13.1. Scenario-Based Tests

```gherkin
Feature: Return list of violations for shipment requests

  Scenario: Multiple independent fields are invalid
    Given the caller is authenticated and authorized to use the API
    And the body is valid JSON but recipient name is empty
    And the first package weight is 0
    When the client calls POST /v1/shipment-requests
    Then the server returns HTTP 422 and Content-Type application/problem+json
    And the overall code is INPUT_VALIDATION_FAILED
    And violations contains TOO_SHORT at /recipient/name
    And violations contains OUT_OF_RANGE at /packages/0/weightGrams
    And no new shipment request is created

  Scenario: Missing a required field
    Given a HOME_DELIVERY body omits deliveryAddress
    When the client sends valid values for all other fields
    Then violations contains REQUIRED at /deliveryAddress
    And the client does not need to resolve a value at that pointer

  Scenario: Capping errors
    Given a body has more than 20 identifiable violations
    When the server validates and inspects the body
    Then the response contains at most 20 violations
    And truncated is true
```

These scenarios intentionally select `422` and a cap of 20 per the **illustrative API**; do not treat those as universal mandates across all REST APIs. When implementing, test against the actual service schema and error rules.

## 14. Practice Exercise: Designing Errors for a Course Enrollment API

Suppose `POST /v1/enrollments` receives:

```json
{
  "courseId": "CRS-101",
  "learner": {
    "email": "not-an-email",
    "displayName": ""
  },
  "sessions": [
    {"sessionId": "SES-001", "seats": 0},
    {"sessionId": "SES-002", "seats": 101}
  ],
  "deliveryMode": "ONLINE",
  "campusId": "CAMPUS-1"
}
```

Example contract: `displayName` is 1–80 characters, `email` must match a supported format, `seats` is 1 to 10, when `ONLINE` **`campusId` must not be sent**, when `ON_CAMPUS` `campusId` is required. Questions:

1. Identify at least five violations in the request and construct the corresponding JSON Pointer `path`s.
2. Write an HTTP `422` Problem Details response with a request-level `code` and `violations` array. Should `params` be included for `seats`?
3. If the request omits `learner` completely, should the error point to `/learner` or simultaneously report missing `/learner/email` and `/learner/displayName`? Choose a convention and explain.
4. If `email` is malformed yet belongs to a user the caller is unauthorized to view, may the response return details showing the account exists?
5. If 100 invalid sessions are submitted, should the server return all 100 errors or enforce a cap? How does the client know the response was truncated?
6. If the client reorders `sessions` while waiting for the response, how should index-based errors be mapped?

**Hints:** Possible pointers include `/learner/email`, `/learner/displayName`, `/sessions/0/seats`, `/sessions/1/seats`, and `/campusId`. `params: {"minimum":1,"maximum":10}` is helpful for seat errors. For a missing parent object, report a single `REQUIRED` error at `/learner` if that is the API convention; never disclose details about users or courses the caller lacks permission to see. Clients should map errors against the submitted request snapshot, not a mutated form order.

## 15. Checklist Before Publishing an Error Contract

1. **Semantically accurate HTTP statuses:** distinguish 400/415/413 from 422, 401/403, 409/412, and system errors.
2. **Consistent error format:** clear media type, `type`, `code`, `requestId`, `violations`, and optional fields.
3. **Machine-readable codes:** stable request-level and rule-level codes; `message` may be localized.
4. **Uniform paths:** body uses JSON Pointer, arrays use 0-based indices, `~` and `/` escaped properly.
5. **Missing fields and root errors have conventions:** pointers can target missing locations; `""` represents whole-body issues when meaningful.
6. **Separate HTTP locations:** query, path parameter, header, and body are never mixed into one path syntax.
7. **Clear cross-field relationships:** composite errors have an appropriate primary location or `relatedPaths` per contract.
8. **Bounded multiple violations:** define collect-all vs. fail-fast, ordering, precedence, maximum count, and `truncated`.
9. **Information protection:** never echo secrets/PII, never disclose unauthorized resource existence, bound validation cost.
10. **Test schemas and postconditions:** HTTP status/body aligned, errors produce no unintended side effects, clients fall back on new codes.
11. **Clear update rules:** POST/PUT/PATCH must clarify whether pointers target input or target resources.
12. **Compatibility plan:** never silently change pointer syntax or code meanings once consumers depend on them.

## 16. Summary

A good validation error does not just say "invalid request"—it **represents each individual violation**, including **field location, rule code, message, and needed bounds**. JSON Pointer pinpoints nested properties and array elements; a structured `violations` array lets callers fix multiple errors in a single round-trip without guessing from prose.

Combined with **appropriate HTTP status codes**, Problem Details or a clearly documented error format, violation caps, access control, sensitive-data filtering, concurrency handling, and contract testing, error responses become a stable interface between systems. **Accurate paths, stable error codes, and all-or-nothing rejection semantics** form the foundation for APIs that are easy to integrate, secure, and backward-compatible over time.
