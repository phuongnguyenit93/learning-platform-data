# Defining Schemas with Types, Formats, Limits, and Constraints

An API does not communicate only through URLs, HTTP methods, and status codes. The calling system must also understand precisely **which data may be sent**, **which data may be received**, and **which conditions make a value valid**. That portion is described by a **schema** — a core component of an API contract.

This lesson belongs to the chapter **Data Representations and Schema Contracts** in the **INTEGRATION_API_FUNDAMENTALS** module. The focus is on designing schemas for data exchanged between systems: from data types, formats, and bounds to dependency rules, compatibility, validation errors, and security and reliability considerations.

After this lesson, learners can read and write a basic JSON Schema; select appropriate constraints; distinguish structural checks from business rules; identify schema changes that can break clients; and determine how to respond when data is invalid.

## 1. What Is a Schema in an API Contract?

Suppose an order service receives:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {"productId": "prd_R67T89", "quantity": 2}
  ],
  "deliveryMethod": "ship",
  "shippingAddress": {
    "line1": "12 Đường Số 5",
    "city": "Đà Nẵng",
    "country": "VN"
  }
}
```

If API documentation merely says "body is JSON," many questions remain:

- Must `quantity` be an integer or can it be `2.5`? Can it be `0`?
- Does `currency` allow any string or only `VND`, `USD`?
- Can `items` be an empty list or hold thousands of elements?
- Is `shippingAddress` required when `deliveryMethod` equals `ship`?
- Are clients allowed to add a `totalPrice` property to alter the charged price?
- How does the API respond if the payload breaks a rule?

A **schema** answers a large share of those questions in machine-readable form. For JSON, a common choice is **JSON Schema**; in the HTTP API ecosystem, **OpenAPI** can use the Schema Object to describe requests and responses. Schemas also power documentation generation, SDK type generation, contract testing, and boundary validation.

Distinguish three layers:

| Layer | Role | Example |
|---|---|---|
| Data representation | How data is encoded and transferred | JSON, UTF-8, `Content-Type: application/json` |
| Schema | Shape and checkable constraints on the data | `quantity` is an integer from 1 to 100 |
| Business rules and access control | Whether data fits system state, caller, and policies | Customer exists, product is active, caller is permitted to place order |

A payload that is **schema-valid** is not guaranteed to be accepted for business processing. A schema is a contract over structure and declared constraints, not a substitute for permission checks, data state, or transaction rules.

## 2. Four Decision Groups When Defining a Field

When designing a property, ask four groups of questions in order:

| Group | Question | Example constraints |
|---|---|---|
| **Type** | What kind of value is it? | `string`, `integer`, `boolean`, `array`, `object` |
| **Format** | Does the value follow a specific representation convention? | `date-time`, `date`, `email`, `uri` |
| **Limit** | How small/large, short/long, or few/many can it be? | `minimum`, `maxLength`, `maxItems` |
| **Constraint** | Which values are allowed and how do fields relate? | `required`, `enum`, `pattern`, `if/then` |

For example, for `quantity`:

```json
{
  "type": "integer",
  "minimum": 1,
  "maximum": 100
}
```

These are not four completely separate concepts: limits and constraints are also schema keywords. This grouping helps designers avoid omitting conditions when authoring contracts.

## 3. Choosing the Right Data Type

JSON provides six basic value types, while JSON Schema splits numeric types into `integer` and `number`:

| Type in JSON Schema | Meaning | Valid examples |
|---|---|---|
| `string` | Character string | `"VND"`, `"2026-11-30"` |
| `integer` | Number with an integer mathematical value | `1`, `100` |
| `number` | Numeric value; includes integers and non-integers | `2`, `2.5` |
| `boolean` | True/false value | `true`, `false` |
| `object` | Object with properties | `{"productId":"prd_R67T89"}` |
| `array` | Ordered list | `[{"quantity":2}]` |
| `null` | Null value | `null` |

**Types are part of the contract, not a hint for type coercion.** Under JSON Schema, `"2"` is a string and is not automatically valid for `{"type":"integer"}`. Likewise, `"false"` is not a boolean. Some libraries optionally coerce types before validation, but that is tool-specific behavior and must be explicitly agreed upon with clients.

### Integer, Number, and Monetary Amounts

- Use `integer` for quantities, page numbers, and counters when inherently integral.
- Use `number` for measurements allowing fractional parts, such as weight or ratios.
- Be careful with money and decimals requiring **exact precision**. Many runtimes use binary floating-point numbers, causing rounding discrepancies. You can pass the smallest currency unit as an integer (for instance, VND amount) or pass decimals as strings with clear rules.

Example monetary fields stored in the smallest unit:

```json
{
  "amountMinor": {
    "type": "integer",
    "minimum": 0,
    "description": "Monetary amount in the minor unit of the currency"
  },
  "currency": {
    "type": "string",
    "enum": ["VND", "USD"]
  }
}
```

**Note:** the snippet above shows two illustrative field definitions, not a complete object schema. Unit conversion rules depend on each currency's minor unit and must be documented. For order placement requests, totals must normally be **computed and verified by the server**, never trusting client-submitted price fields.

### Can a Field Be Null?

Three states—**missing field**, **field present with `null`**, and **field present with a value**—are not equivalent:

```json
{}
```

```json
{"middleName": null}
```

```json
{"middleName": "An"}
```

In JSON Schema 2020-12, both `string` and `null` can be permitted:

```json
{
  "type": ["string", "null"],
  "maxLength": 100
}
```

This **does not require** the field to be present. To require presence, add the field name to the containing object schema's `required` list. `required` checks **property presence**, while `type` checks **the value**. For example, `"middleName": null` is valid only when the schema permits `null`.

In OpenAPI 3.0, `nullable: true` was used; in OpenAPI 3.1 aligned with JSON Schema 2020-12, `type: ["string", "null"]` can be used. When working across OpenAPI versions, check the specification version before copying schemas.

## 4. Format: Formal Representation Conventions for a Value

Common formats:

| `format` | Illustrative value | Notes when applying |
|---|---|---|
| `date` | `"2026-11-30"` | Full date, without time |
| `date-time` | `"2026-11-30T10:00:00+07:00"` | Per RFC 3339; agree on timezone convention when integrating |
| `time` | `"10:00:00+07:00"` | Time per RFC 3339; needs date context to compare instants |
| `email` | `"support@example.test"` | Address syntax, does not prove mailbox exists |
| `uri` | `"https://api.example.test/v1/orders"` | String adhering to URI syntax |
| `uuid` | `"f42a6db1-55a0-4c5f-85cf-e971ea3e176d"` | UUID representation per convention |

Example:

```json
{
  "type": "string",
  "format": "date-time"
}
```

In JSON Schema 2020-12, **`format` can be merely an annotation**: tools only check format syntax when supported and configured with *format assertion* enabled. Never assume every JSON Schema validator rejects a malformed `date-time` string just because `format` is declared.

Even when format validation passes, business semantics still need checking:

- `2026-11-30T10:00:00+07:00` may be validly formatted yet fall outside an allowed schedule window.
- A syntactically valid email does not prove the user owns the address.
- A syntactically valid URI does not guarantee a safe or reachable resource; **never directly fetch client-supplied URIs** without SSRF, scheme, host, and destination network controls.

For scheduling or synchronization, prefer timestamps with offsets or a consistent UTC convention; document time precision (seconds/milliseconds), leap-second handling if relevant, and how business time zones are interpreted.

## 5. Limits on Counts, Lengths, and Ranges

### Strings

```json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 64,
  "pattern": "^[A-Za-z0-9_-]+$"
}
```

- `minLength` and `maxLength` bound Unicode character count as defined by JSON Schema (*code point* count, not byte count or user-perceived characters).
- `pattern` constrains strings using ECMA-262 regular expressions; `^` and `$` express full-string matching in many cases.
- `maxLength` does not replace request size limits at the gateway/server. A massive JSON payload still incurs parsing cost before the validator runs.

For personal names, addresses, and free text, do not blindly enforce ASCII-only `pattern` rules: that rejects Vietnamese and many other languages. Reserve patterns for structured codes like `customerId` or `trackingCode`.

### Numbers

```json
{
  "type": "number",
  "exclusiveMinimum": 0,
  "maximum": 70,
  "multipleOf": 0.1
}
```

This example describes a positive weight up to 70 in steps of 0.1 units. For decimals, agree on system precision and rounding. When exact minor-unit integers suffice, `integer` is usually easier to integrate.

Basic keywords:

| Keyword | Meaning |
|---|---|
| `minimum` / `maximum` | Inclusive bounds |
| `exclusiveMinimum` / `exclusiveMaximum` | Exclusive bounds |
| `multipleOf` | Value must be a multiple of the declared positive number |

### Arrays and Objects

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 50,
  "uniqueItems": true,
  "items": {"type": "string"}
}
```

This is an array containing 1 to 50 strings that **must not be exact duplicates**. For arrays of objects, `uniqueItems: true` compares entire element values; it **does not** automatically mean "two objects sharing `productId` are duplicates." To ensure each `productId` appears at most once in `items`, add explicit validation or model the data differently.

For objects:

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string", "enum": ["pending", "confirmed"]}
  },
  "additionalProperties": false,
  "minProperties": 2,
  "maxProperties": 2
}
```

`properties` declares schemas per key; `required` lists mandatory keys; `additionalProperties: false` forbids keys outside `properties`. `minProperties` and `maxProperties` bound key counts, though they are not always necessary. With `required` and `additionalProperties: false` already set as shown, those two property-count bounds are redundant; they appear here to illustrate their meaning.

## 6. Interdependent Constraints

### Restricting Allowed Values with `enum` and `const`

```json
{
  "type": "string",
  "enum": ["draft", "submitted", "cancelled"]
}
```

`enum` defines an accepted set of values; `const` requires equality to a single exact value, often useful for discriminators or conditions. Unlike `pattern`, enums represent **a list of business values**; changing or adding enum values can also affect older clients.

### When One Field's Conditions Depend on Another Field

Suppose only home-delivery orders require an address:

- When `deliveryMethod = "ship"`, `shippingAddress` is required.
- When `deliveryMethod = "pickup"`, do not send `shippingAddress`.

This can be expressed with `if`, `then`, `else`:

```json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {
      "type": "string",
      "enum": ["ship", "pickup"]
    },
    "shippingAddress": {"type": "object"}
  },
  "if": {
    "properties": {
      "deliveryMethod": {"const": "ship"}
    },
    "required": ["deliveryMethod"]
  },
  "then": {
    "required": ["shippingAddress"]
  },
  "else": {
    "not": {
      "required": ["shippingAddress"]
    }
  }
}
```

When defining `shippingAddress` in a real contract, also add address fields and validate their values. Merely declaring `type: "object"` does not ensure a usable address.

Other composition mechanisms in JSON Schema:

- `allOf`: must satisfy **all** sub-schemas.
- `anyOf`: must satisfy **at least one** sub-schema.
- `oneOf`: must satisfy **exactly one** sub-schema.
- `not`: must not satisfy the sub-schema.
- `dependentRequired`: when key A is present, one or more keys B are also required.

Avoid overusing complex combinators when a contract can be expressed with clear objects and simple rules; SDK generation and error messages will be easier to understand.

## 7. A Complete JSON Schema for an Order Creation Request

Below is a **JSON Schema Draft 2020-12** schema for the body of `POST /v1/orders`. This is an educational example: IDs, enum values, and limits are illustrative design choices that must be tailored to real business rules.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.test/schemas/create-order-request.schema.json",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": [
    "customerId",
    "currency",
    "items",
    "deliveryMethod"
  ],
  "properties": {
    "customerId": {
      "type": "string",
      "pattern": "^cus_[A-Za-z0-9]{6,32}$"
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": {
            "type": "string",
            "pattern": "^prd_[A-Za-z0-9]{6,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          },
          "note": {
            "type": "string",
            "minLength": 1,
            "maxLength": 200
          }
        },
        "additionalProperties": false
      }
    },
    "deliveryMethod": {
      "type": "string",
      "enum": ["ship", "pickup"]
    },
    "shippingAddress": {
      "type": "object",
      "required": ["line1", "city", "country"],
      "properties": {
        "line1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 120
        },
        "country": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        }
      },
      "additionalProperties": false
    },
    "requestedAt": {
      "type": "string",
      "format": "date-time"
    },
    "clientReference": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    }
  },
  "if": {
    "properties": {
      "deliveryMethod": {"const": "ship"}
    },
    "required": ["deliveryMethod"]
  },
  "then": {
    "required": ["shippingAddress"]
  },
  "else": {
    "not": {
      "required": ["shippingAddress"]
    }
  },
  "additionalProperties": false
}
```

Reading it step by step:

1. `$schema` declares the JSON Schema dialect used to interpret the document.
2. `type: "object"` requires the body to be a JSON object.
3. `required` mandates four primary fields.
4. `properties` defines types and constraints per field; the `items` array validates each element via its nested `items` schema.
5. `if/then/else` checks the dependency between delivery method and address.
6. `additionalProperties: false` disallows undeclared keys at both order level and order-line level.

This schema uses `format: "date-time"` on `requestedAt`; if the validator does not enable format assertions, an equivalent check is still needed in the application. It also **does not verify** whether the customer or products exist, prices are valid, the order is duplicated, stock is available, or the caller is authorized.

### Valid Payload

```json
{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {
      "productId": "prd_R67T89",
      "quantity": 2,
      "note": "Đóng gói riêng"
    }
  ],
  "deliveryMethod": "ship",
  "shippingAddress": {
    "line1": "12 Đường Số 5",
    "city": "Đà Nẵng",
    "country": "VN"
  },
  "requestedAt": "2026-11-30T10:00:00+07:00",
  "clientReference": "web-checkout-1042"
}
```

A counter-pickup request is also valid with `"deliveryMethod": "pickup"` and `shippingAddress` **omitted completely**.

### Invalid Payload

```json
{
  "customerId": "cus_A12B34",
  "currency": "VND",
  "items": [
    {"productId": "prd_R67T89", "quantity": 0}
  ],
  "deliveryMethod": "ship"
}
```

This payload violates **two** rules: `quantity` is below `minimum: 1` and `shippingAddress` is missing for a delivery order.

A few additional cases:

| Input data | Violated constraint |
|---|---|
| `"quantity": "2"` | Wrong type: string instead of integer |
| `"currency": "EUR"` | Not in declared `enum` |
| `"items": []` | `minItems: 1` |
| `"deliveryMethod": "pickup"` with `shippingAddress` present | `else/not` branch |
| `"totalPrice": 1` | Undeclared property, forbidden by `additionalProperties: false` |
| `"country": "Việt Nam"` | Fails two-uppercase-letter `pattern` |
| `"requestedAt": "mai lúc 10h"` | Not a `date-time`, if validator checks `format` |

Never accept `totalPrice` just because a client sends it: even if such a field were added, the backend would need to define explicitly whether it is informational or allowed to affect the transaction.

## 8. Designing Validation Error Responses So Clients Can Fix Issues

When data fails the schema, the server should return HTTP status codes, application error codes, and failing field locations **consistently**, giving enough detail for clients to correct inputs.

For example, an API chooses `422 Unprocessable Content` for syntactically valid JSON payloads violating constraints:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid request data",
  "status": 422,
  "detail": "There are 2 invalid fields or conditions.",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MINIMUM",
      "message": "Quantity must be 1 or greater."
    },
    {
      "pointer": "/shippingAddress",
      "code": "REQUIRED",
      "message": "Address is required when delivery is selected."
    }
  ]
}
```

In this example, `application/problem+json` follows the **Problem Details (RFC 9457)** model; the extension field `errors` is an API-specific choice that must be documented. `pointer` can use JSON Pointer syntax to locate errors, helping applications highlight exact form fields.

A common error classification policy:

| Scenario | Candidate HTTP status | Suggestion |
|---|---|---|
| Malformed JSON, cannot be parsed | `400 Bad Request` | No valid JSON object exists to validate |
| Parseable JSON violating schema | `400` or `422` per contract | Pick one consistent policy across endpoints |
| Unsupported `Content-Type` | `415 Unsupported Media Type` | E.g., sending XML to a JSON-only endpoint |
| Missing/invalid authentication credentials | `401 Unauthorized` | Authentication error, not schema error |
| Authenticated but lacking operation permissions | `403 Forbidden` | Authorization error |
| Schema-valid data conflicting with resource state | May be `409 Conflict` | E.g., a unique client reference already exists |

No universal rule forces all APIs to use `422` for schema errors. What matters is publishing and maintaining a consistent policy for HTTP codes, error codes, error paths, error-list size limits, and client behavior.

**Error message security:** never include raw tokens, passwords, card numbers, sensitive data, or internal backend structures in `message`. For errors involving sensitive fields, expose only enough detail to fix the input. Write detailed logs in access-controlled logging systems, linked via `requestId` when needed.

## 9. Where Does Schema Validation Sit in the Processing Flow?

A general flow:

```mermaid
flowchart TD
  A["Client sends HTTP request"] --> B["Check Content-Type and body size"]
  B --> C{"Parseable JSON?"}
  C -->|No| E400["400: Malformed JSON syntax"]
  C -->|Yes| D{"Payload satisfies schema?"}
  D -->|No| E422["400/422: Validation error"]
  D -->|Yes| E["Authenticate, authorize, and check business rules"]
  E --> F{"Permitted and system conditions met?"}
  F -->|No| G["Return corresponding business/auth error"]
  F -->|Yes| H["Process, persist, and respond"]
```

The ordering in this diagram only illustrates validation boundaries. In real systems, authentication and authorization **can—and usually should—occur earlier** to avoid wasting resources or leaking validation rules to unauthorized callers. Determine ordering across gateways, services, and handlers to fit security and performance policies.

Schema validation should sit at the **data ingestion boundary** before untrusted data travels deep into business logic. Services can also validate response schemas in contract tests or test environments to catch backend regressions.

Schemas cannot replace:

- Resource-specific authorization checks (preventing IDOR/BOLA).
- Database lookups for existence, state, ownership, or uniqueness.
- Body size and CPU/RAM resource controls before and inside parsers.
- Normalization, encoding controls, and context-aware escaping at injection sinks.
- Monetary, timestamp, and multi-record business invariants.

**Never trust data simply because it "passed validation":** a string matching `pattern` is still externally supplied data; when used in SQL, shell commands, HTML, or URLs, apply parameterization, context-appropriate escaping, and related defenses.

## 10. Compatibility When Changing a Schema

Schemas are part of the **contract clients depend on**. Small file edits can cause major integration failures.

| Change | Potential impact |
|---|---|
| Add **required** field to request | Old clients omit the field and get rejected: usually breaking |
| Add **optional** field to request | Often safer for old clients; new clients must verify old servers accept it |
| Change `quantity` from integer to string | Breaks data-type compatibility and SDKs |
| Reduce `maxItems` from 50 to 10 | Previously valid requests start failing |
| Tighten `pattern` or length limits | Can invalidate stored data or old client payloads |
| Add enum value to response | Can break clients treating enums as closed lists |
| Add optional field to response | Often safe for clients ignoring unknown fields; still risky if clients validate responses against closed schemas |
| Remove previously returned response field | Can break clients reading that field |
| Change `required` or `if/then` rules | Must be evaluated against real sent and received payloads |

Compatibility depends on **data flow direction**: requests go from client to server; responses go from server to client. Relaxing request constraints is usually easier for clients, whereas changing responses requires checking how older clients handle new data.

In particular, `additionalProperties: false` catches field typos and blocks undefined client parameters, yet can cause older clients to **reject responses** when the server adds new fields. A common policy is **strict request validation**, while for **responses** clients tolerate unknown fields when permitted by the contract. Never apply this rule blindly to every API; base it on change-management needs and client control.

Versioned schema governance helps operations:

1. Store schemas alongside API versions and published OpenAPI specifications.
2. Test valid and invalid payloads from active clients before deploying changes.
3. Audit changes to types, `required`, bounds, enums, and response structures.
4. Announce breaking changes in advance, provide transition periods, and apply compatibility/versioning strategies when needed.
5. Verify against real gateways, backends, SDKs, and integration pipelines—not just a single validator library.

## 11. Practice Exercise: Defining Rules Yourself

Suppose you must design `POST /v1/subscriptions`, with expected data:

```json
{
  "customerId": "cus_A12B34",
  "plan": "pro",
  "seats": 12,
  "autoRenew": true,
  "startDate": "2026-12-01",
  "couponCode": "WELCOME10"
}
```

Choose rules yourself and compare with the suggestions below:

| Field | Type and format | Suggested limits/constraints | Remaining business questions |
|---|---|---|---|
| `customerId` | string | Required, customer ID pattern | Does the customer exist and have permission to subscribe? |
| `plan` | string | Required, enum from published plan catalog | Is the plan still active? |
| `seats` | integer | Required, minimum 1, maximum per tier if any | Is the customer allowed to purchase that many seats? |
| `autoRenew` | boolean | May be required to avoid ambiguous defaults | Has the user accepted renewal terms? |
| `startDate` | string + `date` | Required or documented default value | Are backdated start dates allowed? |
| `couponCode` | string | Optional, suitable length and character set | Is the code still valid and applicable to this plan? |

A solid design must also decide: if `autoRenew` is omitted, does the server apply a default; does `couponCode: null` differ from omitting the field; can `plan` add values across versions; and where does the response publish computed values (price, renewal date)?

## 12. Review Checklist Before Publishing a Schema

Before considering a schema integration-ready as an API contract, verify:

- [ ] Every field has an appropriate type; optional, `required`, and `null` are clearly distinguished.
- [ ] Fields needing formal rules have `format`/`pattern` and a specified validator enforcing them.
- [ ] Sensible limits exist for lengths, counts, sizes, and value ranges.
- [ ] `enum`, `const`, and cross-field dependencies match business rules consistently.
- [ ] Handling of unknown properties in requests and responses is explicitly decided.
- [ ] Server-computed fields are identified so client-submitted values are not trusted.
- [ ] Valid examples, invalid examples, and validation error contracts are clear enough for clients to fix issues.
- [ ] Access control, resource limits, compatibility, and version changes have been considered.
- [ ] Contract tests run between the published schema and the actual validator.
- [ ] Only schema dialects, keywords, and `format` rules genuinely supported by the runtime environment are used.

When defining schemas, the goal is not cramming in as many keywords as possible. The goal is making **API inputs and outputs predictable, verifiable, and safe to evolve**. Choosing proper types helps systems understand values; formats standardize representation; limits protect resources; constraints maintain data consistency; and documentation plus contract tests keep integrations reliable over time.

### References

- **JSON Schema Draft 2020-12** (core, validation, vocabularies): https://json-schema.org/draft/2020-12
- **JSON Schema: Understanding JSON Schema** (keyword guide and examples): https://json-schema.org/understanding-json-schema/
- **OpenAPI Specification 3.1** (Schema Object and HTTP contract description): https://spec.openapis.org/oas/v3.1.1.html
- **RFC 3339** (Date and Time on the Internet): https://www.rfc-editor.org/rfc/rfc3339
- **RFC 9457** (Problem Details for HTTP APIs): https://www.rfc-editor.org/rfc/rfc9457
