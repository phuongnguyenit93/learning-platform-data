# Checking Length Limits, Value Ranges, Formats, and Cross-Field Relationships

## 1. Validation Is Part of the API Contract, Not Just Input Checking

A sales system sends a delivery request to a shipping partner. The body is valid JSON, yet it may contain unusable data:

- A recipient name tens of thousands of characters long when the label-printing system only supports up to 80 characters.
- Weight is `0`, `-1`, or `"1000"` instead of a positive integer in grams.
- A phone number contains invalid characters, or a delivery timestamp lacks a timezone.
- **Home delivery** is selected, yet no address is provided.
- Every individual package is below the limit, yet the **total weight** of the packages exceeds what the service supports.

These are the four validation groups to distinguish:

1. **Length and size limits:** how many characters, elements, bytes, or records are permitted?
2. **Value ranges:** what minimum, maximum, value set, or arithmetic condition is valid?
3. **Format:** does the value match the expected type, structure, character pattern, and time/identifier convention?
4. **Cross-field relationships:** does a choice in field A dictate that field B is required, forbidden, or must satisfy a constraint with field C?

Without documenting and enforcing these rules, both sides can exchange messages over HTTP successfully yet process **data semantics** differently. In the integration API fundamentals module, validation is part of the **syntactic, semantic, and behavioral contract**: the caller must know what constitutes a valid request, and the provider must reject invalid requests consistently, safely, and testably.

| Check category | Valid example | Invalid example | Consequence if skipped |
| --- | --- | --- | --- |
| Length | Name of 1–80 characters | 81-character name; array over 10 packages | Data truncation, storage errors, excessive processing load |
| Value range | Weight 1–30,000 grams/package | 0, -5, 30,001, or out-of-bounds number | Incorrect fee calculation, meaningless state |
| Format | `+84901234567`; RFC 3339 timestamp | `090-ABC`; Feb 30 date | Two systems parse values differently |
| Field relationship | Home delivery has address | Home delivery chosen with only a pickup point ID | Contradictory request, cannot be fulfilled properly |

**Principle:** a request passing JSON Schema is not guaranteed to be authorized or compatible with the system's current state. Structural checks must be separated from business and authorization checks.

## 2. A Sample API Contract Used Throughout This Lesson

Suppose an API accepts delivery requests via `POST /v1/shipment-requests`. In this learning example, the client chooses one of two methods:

- `HOME_DELIVERY`: deliver to the customer's address.
- `PICKUP`: the recipient picks up at a pickup point with an identifier.

Example home delivery request:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: shipment-ORD-5831-v1

{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901234567"
  },
  "packages": [
    {"weightGrams": 1200},
    {"weightGrams": 800}
  ],
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh",
    "countryCode": "VN",
    "postalCode": "700000"
  },
  "readyAt": "2026-12-01T09:00:00+07:00",
  "deliverBefore": "2026-12-02T18:00:00+07:00"
}
```

The resource names, statuses, limits, and timestamps in this lesson are **illustrative contract examples only**, not a live shipping service. The `example.test` domain is used for examples.

### 2.1. Structural Rules of the Request

| JSON path | Type | Required | Illustrative constraint |
| --- | --- | --- | --- |
| `orderId` | `string` | Yes | `ORD-` followed by 4–12 uppercase letters or digits |
| `fulfillmentMethod` | `string` | Yes | Only `HOME_DELIVERY` or `PICKUP` |
| `recipient` | `object` | Yes | Has `name` and `phone` |
| `recipient.name` | `string` | Yes | 1–80 characters per JSON Schema counting |
| `recipient.phone` | `string` | Yes | Starts with `+`, 2–15 digits total after `+` in an E.164-like pattern |
| `packages` | `array` | Yes | 1–10 packages |
| `packages[i].weightGrams` | `integer` | Yes per package | 1–30,000 grams |
| `deliveryAddress` | `object` | Yes if `HOME_DELIVERY` | `line1` 1–160, `city` 1–80, `countryCode` two uppercase letters; `postalCode` optional 1–16 |
| `pickupPointId` | `string` | Yes if `PICKUP` | `PUP-` and 4–12 uppercase letters or digits |
| `readyAt` | `string` | Yes | RFC 3339 date-time string with offset info |
| `deliverBefore` | `string` | No | If present, must also be an RFC 3339 date-time |

Example additional **cross-field and business rules**:

- `HOME_DELIVERY` **requires** `deliveryAddress` and **must not include** `pickupPointId`.
- `PICKUP` **requires** `pickupPointId` and **must not include** `deliveryAddress`.
- Total `weightGrams` across all packages **must not exceed 50,000 grams**, even though each individual package can reach 30,000 grams.
- `recipient.name` after applying the application's normalization policy **must not consist solely of whitespace**.
- `readyAt` must not be earlier than the server's evaluation time and must not be more than 7 days out; `deliverBefore`, if present, must be **after** `readyAt` and no more than 14 days after `readyAt`.
- The caller must have permission to create a shipment request for `orderId`; the order must be in a state that allows shipment creation.

Some rules belong in JSON Schema, while others **must be checked by application logic** or via a business service. Do not try to force every stateful or dynamic time condition into a regex.

## 3. Checking Length Limits: Choosing the Right Unit

“Maximum 80 characters” sounds simple, yet there are several ways to count:

- **UTF-8 bytes:** encoded size for transmission or storage.
- **Unicode code points:** the unit JSON Schema uses for `minLength`/`maxLength`; not equivalent to byte count.
- **Grapheme clusters (user-perceived characters):** for instance, an emoji made of multiple code points may render as one character.
- **Runtime code units:** for example, JavaScript's `String.length` counts UTF-16 code units, not always Unicode code points.

In JSON Schema, `minLength` and `maxLength` count Unicode characters per the specification's semantics. A Vietnamese accented character or emoji can have different counts in bytes, code units, and grapheme clusters. If the contract requires “80 display characters”, an appropriate measurement method must be defined; **you cannot assume a JSON Schema limit equals the display width on a label**.

### 3.1. Checking Boundaries of Recipient Name

For `recipient.name` with `minLength: 1`, `maxLength: 80`:

| Data | Schema result | Additional considerations |
| --- | --- | --- |
| Field omitted | Invalid | `name` is in `required` |
| `null` | Invalid | Not a `string` |
| `""` | Invalid | Below minimum length |
| `"A"` | Valid | Lower boundary of one code point |
| String of 80 code points | Valid | Upper boundary |
| String of 81 code points | Invalid | Exceeds `maxLength` |
| `"   "` | Valid by length | **Violates business rule** if whitespace-only is forbidden |
| Unicode string with combining marks | Depends on code point count | Agree on normalization rules for consistent comparison |

Example in JavaScript:

```javascript
const name = "😀";
console.log(name.length);             // 2 UTF-16 code units
console.log([...name].length);        // 1 Unicode code point
console.log(new TextEncoder().encode(name).length); // 4 UTF-8 bytes
```

These utilities illustrate measurement units, **not a complete JSON Schema validator**. In polyglot environments, use a compliant schema library and standardize Unicode policies; when limiting grapheme clusters is required, use proper grapheme segmentation rather than slicing strings by bytes.

### 3.2. Length Limits Differ from HTTP Size Limits

A schema may cap `name` at 80 code points and `packages` at 10 items, yet a request can still be huge due to repeated data, unexpected fields, or deep nesting if unconstrained. An API should enforce **body byte limits**, nesting depth, parse timeout, and per-request resource caps. Requests exceeding content limits can return `413 Content Too Large` per policy.

**Do not parse overly large payloads before checking total size**: parsing cost has already been incurred. Gateway/server controls and schema limits complement each other.

## 4. Checking Value Ranges: Right Type Is Not Enough

`weightGrams` is an integer from 1 to 30,000, inclusive:

```json
{
  "type": "integer",
  "minimum": 1,
  "maximum": 30000
}
```

Cases to test:

| Submitted value | Schema valid? | Explanation |
| --- | --- | --- |
| `-1` | No | Below minimum |
| `0` | No | Outside positive range |
| `1` | Yes | **Lower boundary** |
| `2` | Yes | Just above lower boundary |
| `29999` | Yes | Just below upper boundary |
| `30000` | Yes | **Upper boundary** |
| `30001` | No | Above maximum |
| `1500.5` | No | Non-integer value |
| `"1500"` | No | `string`, not `integer` |
| `null` | No | Not an `integer` |

**Detail:** `integer` in JSON Schema denotes a number with a mathematical integer value; `1.0` or `1e0` may be treated as an integer under this semantics. Do not forbid valid JSON numeric notations based solely on decimal points unless the contract requires it. When designing large numbers, also consider the precision limits of receiving runtimes.

### 4.1. Enum Value Ranges

`fulfillmentMethod` only accepts:

```json
{
  "type": "string",
  "enum": ["HOME_DELIVERY", "PICKUP"]
}
```

Values such as `"pickup"`, `"PICK-UP"`, `""`, or `null` do not match the enum. The server should not auto-change casing or guess synonyms when the contract requires fixed values. For responses, adding a new enum value can also affect older clients treating the enum as a closed set.

### 4.2. Do Not Confuse Field Limits with Aggregate Limits

A request with two packages of 30,000 grams each **is valid under per-package limits**; yet the total is 60,000 grams, exceeding the service's 50,000-gram rule. This is an **aggregate constraint across multiple elements**, which cannot be determined from each element's `maximum`.

Similarly, a money transfer API might cap each transaction at 10 million while also checking daily total volume; an e-commerce API might cap each line at 100 items while keeping the order total under 300. **Name each limit level and distinguish structural validation from dynamic business state.**

## 5. Checking Formats: Patterns, Date-Times, and Identifiers

A `string` value is not necessarily in the right format. JSON Schema provides `pattern` for regular expressions and `format` for described string types such as date-time, email, and URI.

### 5.1. Patterns Check Shape, Not Existence

Example for an order ID:

```json
{
  "type": "string",
  "pattern": "^ORD-[A-Z0-9]{4,12}$"
}
```

| Data | Pattern result | Reason |
| --- | --- | --- |
| `ORD-5831` | Pass | 4 digits after prefix |
| `ORD-ABC123` | Pass | Valid uppercase letters and digits |
| `ORD-123` | Fail | Only 3 suffix characters |
| `ORD-ABC1234567890` | Fail | Over 12 suffix characters |
| `ord-5831` | Fail | Wrong letter case |
| `ORD-58_1` | Fail | Underscore not in character set |

Even `ORD-5831` matching the pattern may not exist in the system; checking existence, state, and permissions is **a separate step**.

### 5.2. Phone Numbers Need Multiple Verification Layers

Illustrative pattern:

```json
{
  "type": "string",
  "pattern": "^\\+[1-9][0-9]{1,14}$"
}
```

This pattern requires `+`, a non-zero first digit, and 2–15 digits total afterward. It models an **E.164-like international shape**, but **does not confirm** country code validity, regional length, or whether the number is active. To validate real phone numbers, use a country metadata library and a phone ownership verification flow when business rules require it.

| String | Valid per illustrative pattern? |
| --- | --- |
| `+84901234567` | Yes |
| `0901234567` | No, missing `+` prefix and country code |
| `+084901234567` | No, starts with 0 after `+` |
| `+84 901234567` | No, contains space |
| `+84-901234567` | No, contains hyphen |
| `+999999999999999` | Matches pattern yet **does not guarantee a real phone number** |

Do not use JSON numeric types for phone numbers, postal codes, or IDs: these values may contain `+`, leading zeros, or exceed safe numeric precision.

### 5.3. Date-Times Must Have Timezone and Ordering Rules

`readyAt` and `deliverBefore` use **RFC 3339** strings, for example:

```json
{
  "readyAt": "2026-12-01T09:00:00+07:00",
  "deliverBefore": "2026-12-02T18:00:00+07:00"
}
```

For instance, `2026-02-30T10:00:00Z` is not an existing calendar date; `2026-12-01T09:00:00` lacks an offset under this contract's rules. Two strings with different offsets can still refer to **the same instant**. Therefore, “after/before” comparisons must be based on **parsed and normalized instants**, not lexicographical string comparison.

**Beware of `format` in JSON Schema:** Draft 2020-12 separates `format` as annotation vs. format assertion. A validator might **not reject** an invalid date if it treats `format` merely as annotation. The API must verify validator configuration or perform additional date-time validation if required by the contract.

For dynamic time rules such as “`readyAt` must be within the next 7 days relative to the server clock”, standard JSON Schema cannot know `now`; application-side validation with a trusted clock and exact rule documentation is required.

### 5.4. Country Codes and Postal Codes

Pattern `^[A-Z]{2}$` checks that `countryCode` has **two uppercase letters**, but does not prove it is a country code supported by the service. `ZZ` passes the pattern; checking against the accepted country list is a separate step.

Do not apply a single global postal code regex across all countries. Some countries do not use postal codes in all addresses, some use letters, and some require preserving leading zeros. If an API ships to multiple countries, `postalCode` rules may **depend on `countryCode`**; each supported case must be documented and tested.

## 6. Checking Cross-Field Relationships

This group is harder because **each individual field may be valid while the whole request is contradictory**.

### 6.1. Conditionally Required or Forbidden Fields

With `fulfillmentMethod`:

| Method | `deliveryAddress` | `pickupPointId` | Valid? |
| --- | --- | --- | --- |
| `HOME_DELIVERY` | Present and schema-valid | Absent | Yes |
| `HOME_DELIVERY` | Absent | Absent | No: missing address |
| `HOME_DELIVERY` | Present | Present | No: pickup point info not allowed |
| `PICKUP` | Absent | Present and matches pattern | Yes |
| `PICKUP` | Present | Present | No: two conflicting options |
| `PICKUP` | Absent | Absent | No: missing pickup point |

**Valid example for `PICKUP`**:

```json
{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "PICKUP",
  "recipient": {"name": "Nguyễn An", "phone": "+84901234567"},
  "packages": [{"weightGrams": 1200}],
  "pickupPointId": "PUP-HCM01",
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

**Invalid example** even though each field has the right type:

```json
{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "PICKUP",
  "recipient": {"name": "Nguyễn An", "phone": "+84901234567"},
  "packages": [{"weightGrams": 1200}],
  "pickupPointId": "PUP-HCM01",
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh",
    "countryCode": "VN"
  },
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

The server should not silently pick one of two conflicting pieces of information without a rule; returning a clear validation error helps the consumer fix the request.

### 6.2. Arithmetic Relationships Across Elements

Suppose:

```json
{
  "packages": [
    {"weightGrams": 30000},
    {"weightGrams": 30000}
  ]
}
```

Each `weightGrams` hits the 30,000 schema limit, and `packages` has two items so it fits 1–10; however, the 60,000-gram total exceeds the business limit of 50,000. For this rule, the server must sum over parsed and validated elements, guarding against integer overflow in finite-number runtimes.

### 6.3. Temporal Relationships

If `deliverBefore` appears, it must satisfy:

\[
\mathrm{readyAt} < \mathrm{deliverBefore} \le \mathrm{readyAt} + 14\ \text{days}
\]

and `readyAt` must lie between **the server's check time** and 7 days later under the example policy. These checks must compare **time values**, not string lengths or hour digits.

| Case | Result |
| --- | --- |
| `deliverBefore` one hour after `readyAt` | Valid temporal relationship |
| `deliverBefore` equal to `readyAt` | Invalid if the rule requires **strictly after** |
| `deliverBefore` before `readyAt` | Invalid |
| `deliverBefore` 15 days after `readyAt` | Invalid |
| `readyAt` already in the past when received | Invalid |
| Both fields valid RFC 3339 with different offsets | Must normalize to instants before comparing |

### 6.4. State- and Permission-Dependent Relationships

Beyond the data inside JSON, the server must also verify:

- Does `pickupPointId` exist, is it active, and does it support pickups?
- Does `orderId` belong to an account that the caller's token is authorized to ship?
- Is the order already canceled, delivered, or already tied to an active shipment request?
- Does the chosen time fall within the pickup point's operating hours?

These conditions **cannot be proven solely by static regex or JSON Schema**. They depend on business data, clocks, and authorization policies; they must be separated from syntax errors so the client can take appropriate action.

## 7. JSON Schema Combining Structural Constraints

Below is a more complete JSON Schema **Draft 2020-12** for the example API body. It expresses length limits, value ranges, patterns, and `HOME_DELIVERY`/`PICKUP` conditional rules. Total weight, dynamic date-time comparisons, and permissions remain checked by the application.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateShipmentRequest",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "orderId",
    "fulfillmentMethod",
    "recipient",
    "packages",
    "readyAt"
  ],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "fulfillmentMethod": {
      "type": "string",
      "enum": ["HOME_DELIVERY", "PICKUP"]
    },
    "recipient": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "phone"],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80
        },
        "phone": {
          "type": "string",
          "pattern": "^\\+[1-9][0-9]{1,14}$"
        }
      }
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["weightGrams"],
        "properties": {
          "weightGrams": {
            "type": "integer",
            "minimum": 1,
            "maximum": 30000
          }
        }
      }
    },
    "deliveryAddress": {
      "type": "object",
      "additionalProperties": false,
      "required": ["line1", "city", "countryCode"],
      "properties": {
        "line1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 160
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80
        },
        "countryCode": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        },
        "postalCode": {
          "type": "string",
          "minLength": 1,
          "maxLength": 16
        }
      }
    },
    "pickupPointId": {
      "type": "string",
      "pattern": "^PUP-[A-Z0-9]{4,12}$"
    },
    "readyAt": {
      "type": "string",
      "format": "date-time"
    },
    "deliverBefore": {
      "type": "string",
      "format": "date-time"
    }
  },
  "if": {
    "properties": {
      "fulfillmentMethod": {"const": "HOME_DELIVERY"}
    },
    "required": ["fulfillmentMethod"]
  },
  "then": {
    "required": ["deliveryAddress"],
    "not": {"required": ["pickupPointId"]}
  },
  "else": {
    "required": ["pickupPointId"],
    "not": {"required": ["deliveryAddress"]}
  }
}
```

### 7.1. Explaining `if`, `then`, `else`

The schema has `required` on `fulfillmentMethod` and an enum restricting it to two values. The `if` branch checks whether the method is `HOME_DELIVERY`; when true, the `then` branch requires the address and forbids the pickup point field. If it is not `HOME_DELIVERY`, the `else` branch requires the pickup point and forbids the address.

**Why add `required` inside `if`?** If a condition only specifies `properties`, omitting the checked field can make the condition *vacuously true*; `required` ensures the condition expresses the exact intent. Although `required` is also at the top level in this schema, stating it explicitly inside the conditional branch prevents misunderstandings when schemas are reused.

**`not` with `required`** means “must not have this property”, which differs from “property sent as `null`”. In the schema, `deliveryAddress: null` and `pickupPointId: null` also fail the type check and are not a substitute for omitting the field entirely.

### 7.2. JSON Schema Alone Is Not Enough for Every Constraint

| Rule | Checked by the example JSON Schema? | Complete handling |
| --- | --- | --- |
| `name` 1–80 code points | Yes | `minLength`/`maxLength` and explicit Unicode policy |
| `weightGrams` integer 1–30,000 | Yes | `type`/`minimum`/`maximum` |
| Only two fulfillment methods | Yes | `enum` |
| `HOME_DELIVERY` requires address | Yes | `if`/`then`/`else` |
| Total weight not exceeding 50,000 | No with the keywords used in this schema | Aggregate logic in application |
| Valid RFC 3339 date-time | Conditionally | Enable format assertion or perform actual date-time check |
| `deliverBefore > readyAt` | No with standard keywords | Parse into instants and compare in application |
| `readyAt` within 7 days of now | Not statically | Use server clock |
| `recipient.name` not whitespace-only | No in current schema | Published trim/normalization policy and separate check |
| `orderId` real and authorized for caller | No | Resource lookup and authorization |
| `pickupPointId` currently active | No | Pickup point status check |

A validator tool may add **custom keywords**, in which case versioning and cross-language/runtime consistency testing are needed. Do not label rules understood only by a customized framework as “standard JSON Schema”.

### 7.3. Do Not Assume This Schema Matches All OpenAPI Versions

The example above is JSON Schema Draft 2020-12. If the API is published via OpenAPI, choose a supported version and schema dialect, especially since different OpenAPI versions relate differently to JSON Schema. **Do not copy every keyword into an older OpenAPI version and assume validators will execute them identically.**

## 8. Multi-Layer Validation Pipeline on the Server

A controllable application pipeline consists of multiple gates:

```mermaid
flowchart TD
    A["HTTP request from partner"] --> B["Body limit, media type, initial auth"]
    B --> C{"Body decodes as JSON?"}
    C -->|No| D["400: Invalid JSON"]
    C -->|Yes| E{"Matches schema and static constraints?"}
    E -->|No| F["400/422: Field error"]
    E -->|Yes| G{"Cross-field and temporal rules valid?"}
    G -->|No| H["422: Unprocessable content per rules"]
    G -->|Yes| I{"Caller authorized and business state valid?"}
    I -->|No| J["401/403/404/409 depending on cause"]
    I -->|Yes| K["Execute safely and persist state"]
    K --> L["201 or 202 per actual outcome"]
```

This diagram shows **logical classification**. Technical ordering can differ: a gateway may check the token before reading the body, enforce quotas before entering the service, or reject oversized bodies before parsing. What matters is **performing no business side effects before essential protective conditions are verified**, and maintaining consistency under concurrency.

### 8.1. Pseudocode Enforcing Cross-Field Rules

```text
function validateShipment(request, now):
    violations = []

    // 1. Assume request already passed parsing and schema validation.
    if request.fulfillmentMethod == "HOME_DELIVERY":
        // Schema already checked deliveryAddress is present and pickupPointId is absent.
        if trimAndNormalize(request.deliveryAddress.line1) is empty:
            add violations("/deliveryAddress/line1", "BLANK_TEXT")

    if trimAndNormalize(request.recipient.name) is empty:
        add violations("/recipient/name", "BLANK_TEXT")

    totalWeight = sum(weightGrams for package in request.packages)
    if totalWeight > 50000:
        add violations("/packages", "TOTAL_WEIGHT_EXCEEDED")

    readyAt = parseRfc3339Instant(request.readyAt)
    if readyAt < now or readyAt > now + 7 days:
        add violations("/readyAt", "READY_AT_OUT_OF_RANGE")

    if request.deliverBefore exists:
        deliverBefore = parseRfc3339Instant(request.deliverBefore)
        if deliverBefore <= readyAt or deliverBefore > readyAt + 14 days:
            add violations("/deliverBefore", "DELIVERY_WINDOW_INVALID")

    return violations
```

This is **pseudocode** and cannot be run verbatim. In production code, handle date-time **parse failures** with validation errors rather than using an invalid value; use explicit offset/instant types and avoid arithmetic overflow; apply only the normalization/trim rules published by the contract without altering unauthorized data.

### 8.2. Validate Early, Yet Re-Check When State Changes

Suppose a request passes validation, and the service reads that pickup point `PUP-HCM01` is open. Before persisting the shipment request, the pickup point is disabled. If the service relies solely on the earlier check, it may create an unfulfillable request.

State-related invariants must be protected at the **write boundary** using transactions, conditional updates, atomic checks, or suitable consistency mechanisms. Upfront request validation **does not replace** race-condition protection and does not guarantee exactly-once execution on client retries.

### 8.3. Checking Cross-Field Relationships on PUT or PATCH Updates

In an API supporting updates, distinguish **a field missing in a creation request**, **a field unmentioned in a change document**, and **a field requested to be deleted**. Do not mechanically apply full-resource `required` rules to a `PATCH` body containing only modified fields.

For example, an existing shipment request has `fulfillmentMethod: "HOME_DELIVERY"` and `deliveryAddress`. If business rules allow switching to pickup, the client can send a JSON Merge Patch:

```http
PATCH /v1/shipment-requests/REQ-7001 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "req-7001-rev-4"

{
  "fulfillmentMethod": "PICKUP",
  "pickupPointId": "PUP-HCM01",
  "deliveryAddress": null
}
```

Under **JSON Merge Patch**, omitted properties are kept, while `null` here requests **deleting the `deliveryAddress` property**. The server must safely apply the patch onto the current state and then **re-validate all relationships**: after the change, only `pickupPointId` exists and `deliveryAddress` is gone. If only `{"fulfillmentMethod":"PICKUP"}` were sent, the resulting resource would still retain the old address and lack a pickup point, making it invalid under the example contract.

`If-Match` detects when the resource version has changed: if the ETag does not match, the response is typically `412 Precondition Failed`. If the order is already shipped and business rules **forbid changing the fulfillment method**, the request can be rejected with a state error such as `409 Conflict`, even if the resulting record satisfies the schema. Update preconditions, permissions, and validation must be enforced appropriately at the write point.

With `PUT`, the server typically uses the submitted representation to **create/replace the target resource state** per contract; omitting a property does not implicitly mean “keep the old value” as in Merge Patch. Therefore, **schemas for POST, PUT, and each PATCH format may differ**, yet invariants of the **resulting state** must still be uniformly protected.

## 9. HTTP Error Reporting and Response Contract

A good client needs to know **which field failed**, **which rule was violated**, and **whether to fix the request or handle state**.

| Situation | Potentially appropriate HTTP status | Meaning |
| --- | --- | --- |
| Malformed JSON syntax | `400 Bad Request` | Body cannot be parsed |
| Unsupported `Content-Type` | `415 Unsupported Media Type` | Wrong message media format |
| Body too large | `413 Content Too Large` | Exceeds server/gateway size limit |
| Missing field or schema type/range error | `400` or `422 Unprocessable Content` per convention | Data does not match contract |
| Related fields conflict despite valid JSON | `422` or `400` per convention | Content fails processing conditions |
| Missing valid authentication | `401 Unauthorized` | Insufficient credentials |
| Unauthorized for order | `403 Forbidden` or `404` to avoid disclosure | Authorization boundary |
| Order canceled or conflicting shipment exists | `409 Conflict` | Business state disallows action |
| Rate limit exceeded | `429 Too Many Requests` | Need to throttle requests |
| Dependent service temporarily unavailable | `503 Service Unavailable` | Operational outage, not schema error |

**There is no universal rule that all schema violations must return 422.** The example contract picks `400` for syntax/structure errors, `422` for cross-field/temporal rules, and `409` for state conflicts. Other APIs may split them differently, as long as it is consistent, detailed, and does not force clients to parse human-readable text.

### 9.1. Example Response Pinpointing Error Fields

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json
X-Request-Id: req-7731

{
  "error": {
    "code": "INPUT_RELATION_INVALID",
    "message": "Các trường dữ liệu không thỏa điều kiện xử lý",
    "requestId": "req-7731",
    "violations": [
      {
        "path": "/pickupPointId",
        "rule": "FORBIDDEN_FOR_HOME_DELIVERY"
      },
      {
        "path": "/deliverBefore",
        "rule": "MUST_BE_AFTER_READY_AT"
      }
    ]
  }
}
```

`path` in the example has a **JSON Pointer** shape, and `rule` is an API-defined machine-readable code. This is an **illustrative error format**, not the sole standard required by HTTP. Another structure such as Problem Details can be chosen if published clearly in the contract.

Errors should identify which field to fix, yet **must not echo full phone numbers, addresses, tokens, or sensitive content** into responses/logs. Sensitive fields may also require generic rejections to avoid leaking resource existence or permissions.

### 9.2. When Should Multiple Errors Be Returned at Once?

For independent structural errors such as `name` being too long and `packages` being empty, returning a `violations` array helps the client fix everything quickly. For business errors involving sensitive data or state dependencies, **it is not always necessary to return every error**: consider security, query cost, and consistency.

When returning multiple errors, cap the count, define a clear order/priority if clients rely on it, and never let a huge request force the server to build an enormous error response.

## 10. Test Matrix: Valid, Boundary, Format Errors, and Relationship Errors

Each test must set up baseline state: caller permissions, order status, active pickup points, test clock, and service limits. Then distinguish **schema outcomes** from **end-to-end system outcomes**.

| ID | Input or variation | Expected check |
| --- | --- | --- |
| V01 | `HOME_DELIVERY` with full address, one 1,000-gram package | Valid schema and relationships; succeeds if authorized |
| V02 | `PICKUP` with `pickupPointId`, no address | Valid conditional branch |
| B01 | Empty recipient name `""` | Fails `minLength` |
| B02 | Name of exactly 1 code point | Valid length |
| B03 | Name of exactly 80 code points | Valid at upper boundary |
| B04 | Name of 81 code points | Fails `maxLength` |
| B05 | Whitespace-only name | Schema may pass; fails non-blank rule after normalization |
| B06 | `packages: []` | Fails `minItems` |
| B07 | `packages` with exactly 10 items | Valid array size |
| B08 | `packages` with 11 items | Fails `maxItems` |
| B09 | `weightGrams: 0` | Out of range |
| B10 | `weightGrams: 1` | Valid lower boundary |
| B11 | `weightGrams: 30000` | Valid upper boundary |
| B12 | `weightGrams: 30001` | Out of range |
| T01 | `weightGrams: "1200"` | Data type mismatch |
| T02 | `phone: "0901234567"` | Fails international pattern of example contract |
| T03 | `orderId: "ord-5831"` | Fails pattern |
| T04 | `readyAt: "2026-02-30T10:00:00Z"` | Invalid date; must reject if format is enforced |
| T05 | `countryCode: "vn"` | Fails two-uppercase-letter pattern |
| R01 | `HOME_DELIVERY` missing address | Fails `then` branch |
| R02 | `HOME_DELIVERY` also includes `pickupPointId` | Forbidden property via `not` |
| R03 | `PICKUP` missing `pickupPointId` | Fails `else` branch |
| R04 | `PICKUP` includes both address and pickup point | Cross-field relationship error |
| R05 | Two packages, 30,000 grams each | Schema passes but total 60,000 > 50,000 |
| R06 | `deliverBefore = readyAt` | Fails temporal rule |
| R07 | `deliverBefore` 15 days after `readyAt` | Fails window duration limit |
| R08 | `readyAt` in the past | Fails timestamp condition |
| S01 | Token unauthorized for `orderId` | Authorization error, not treated as bad JSON |
| S02 | `pickupPointId` matches pattern but is closed | State/business error |
| S03 | Order already canceled | Business state error |
| S04 | Same intent resent after timeout | Does not create two requests if idempotency is guaranteed |

### 10.1. Testing One Change at a Time

For boundary tests, start from a **known-valid request** and change only one field. For example, while testing `weightGrams: 30001`, do not simultaneously make `phone` invalid; otherwise, the client might only see the other error and fail to prove the maximum check works.

For cross-field tests, include both **accept cases** and **reject cases** for each branch: valid `HOME_DELIVERY` with address, valid `PICKUP` with pickup point, and then forbidden combinations. Also include timestamp cases representing the same instant with different offsets to catch string-comparison bugs.

### 10.2. Testing Errors and Side Effects

Asserting that the server returns `400` or `422` is not enough. If the API promises “a rejected request creates no shipment request”, verify **no new resource was created**, inventory was not decremented, no erroneous business event was published, and the idempotency key was not mishandled. Technical logs/audit records may still be written for rejected requests.

### 10.3. Table-Driven Test Generation

```text
base = valid HOME_DELIVERY request, authorized, fixed clock

tests = [
    {path: "/recipient/name", value: "", expect: "minLength"},
    {path: "/recipient/name", value: repeat("x", 81), expect: "maxLength"},
    {path: "/packages/0/weightGrams", value: 0, expect: "minimum"},
    {path: "/packages/0/weightGrams", value: 30001, expect: "maximum"},
    {path: "/recipient/phone", value: "0901234567", expect: "pattern"}
]

for case in tests:
    body = deepCopy(base)
    setJsonPointer(body, case.path, case.value)
    response = callValidationEndpoint(body)
    assert response.error.violations contains rule case.expect
    assert no unintended business side effect
```

This is **pseudocode**, not runnable verbatim. In real systems, validation must be tested using the actual library/schema and full HTTP endpoint; clocks, pickup point data, permissions, quotas, and order state must be pinned or mocked so tests are not flaky.

## 11. Security and Reliability in Input Validation

Validation is a necessary defensive layer, but does not replace other controls:

### 11.1. Do Not Trust Client Data to Determine Permissions

A client can send an `orderId` matching the pattern that points to another account's order. The server must authenticate and **verify permissions on that specific order**; never allow shipment creation merely because the payload matches the schema. Similarly, a pattern-valid `pickupPointId` outside the service area can still be rejected.

### 11.2. Preventing Asymmetric Processing Costs

Enforcing body limits, item counts, lengths, nesting depth, and timeouts prevents oversized requests. Regexes used for validation should be designed to avoid catastrophic backtracking on untrusted input. Use safe parse/validation libraries, cap returned error counts, and limit logging of sensitive payloads.

### 11.3. Validation Does Not Replace Injection Protection

Even a string passing `minLength`/`maxLength` with no forbidden characters is not automatically safe when placed into SQL, shell commands, or HTML. Use **parameterized queries**, appropriate data-access APIs, and context-appropriate output escaping/encoding. Never rely on regexes “blocking dangerous characters” as the sole defense.

### 11.4. Distinguishing Retryable Errors from Unfixable Client Errors

A request receiving `400` because of `weightGrams: 0` will not become valid if the client resends it unchanged. Conversely, `503` when a dependent service is temporarily unavailable is an operational error where retries can be considered. For resource-creating `POST` requests, after a timeout **you cannot assume the request was not processed**; an idempotency/reconciliation mechanism is needed. Validation contracts must align with the overall API's retry strategy and error codes.

## 12. Compatibility Impact of Validation Changes

Changing a limit can be a **breaking change** even when the URL and field schema look similar:

| Change | Impact on consumers |
| --- | --- |
| Reduce `name.maxLength` from 80 to 60 | Previously valid requests may now be rejected |
| Increase `packages.maxItems` from 10 to 20 | Sender can send more, but servers/downstream consumers must handle the new load |
| Rename `weightGrams` to `weightKg` | Changes unit/semantics, breaks compatibility without clear mapping |
| Start requiring `pickupPointId` for `HOME_DELIVERY` | Changes field relationships, breaks older clients |
| Allow optional address for `PICKUP` | Relaxes conditions; still requires agreeing on which field takes effect |
| Change `postalCode` rules per country | May make previously valid addresses invalid |
| Enable format assertion for `date-time` previously unchecked | Previously accepted invalid dates will fail; notice needed for clients |
| Switch from ignoring unknown fields to `additionalProperties: false` | Breaks clients sending extension metadata |

If validation must be tightened for safety reasons, still **assess affected consumers, warn in advance, and publish a transition window when possible**. “Making data cleaner” is not a reason to silently alter an active contract.

### 12.1. Versioning Rules Go Beyond the `/v2` Path

When moving from `/v1` to `/v2`, document exactly what changed: limits, enums, optional fields, relationships, errors, and interpretation. Keeping `/v1` while tightening a value range can still be a breaking behavioral change. A sound integration system uses contract tests and boundary datasets to detect both **syntactic and semantic differences**.

## 13. Practice Exercise: Identifying the Four Constraint Types

A hypothetical payment integration API receives:

```json
{
  "paymentReference": "PAY-1042",
  "currency": "VND",
  "amountMinor": 150000,
  "payerEmail": "customer@example.test",
  "refundRequested": false,
  "refundAmountMinor": null
}
```

Suppose:

- `paymentReference` is an 8–32 character string, patterned with prefix `PAY-`.
- `currency` accepts only `VND` or `USD`.
- `amountMinor` is a positive integer up to 1,000,000,000.
- `payerEmail`, if present, must follow the email format per application policy.
- If `refundRequested = true`, `refundAmountMinor` is required as an integer from 1 up to `amountMinor`; if `false`, the refund amount field must not hold any non-`null` value or may be required to be absent, depending on the rule you choose and publish.
- The client may only create transactions in accounts allowed by its token; refunds are rejected if the payment is not yet completed.

Answer:

1. Which rules are **length**, **value range**, **format**, and **cross-field relationships**?
2. How will `amountMinor: 0`, `1`, `1000000000`, and `1000000001` be handled?
3. Does `payerEmail` matching a pattern prove the mailbox exists and the sender owns it?
4. If `refundRequested = true` but `refundAmountMinor > amountMinor`, must both fields be checked together?
5. If the request matches the schema yet the payment has already been fully refunded, should this be treated as a format error or a business state error?
6. If the application decides `null` and an omitted field represent two distinct states, how should that be expressed in schema and examples?

**Hint:** `paymentReference` combines length and pattern; `amountMinor` needs integer/minimum/maximum; `currency` needs an enum; email validates shape without proving ownership; `refundAmountMinor` depends on the flag and original amount; payment state and permissions are checked at the business layer. Each rule needs valid, boundary, and invalid test cases with predictable error codes.

## 14. Pre-Handoff Contract Checklist

1. **Quantified limits:** which limits are measured in bytes, code points, items, quantities, currency, or time?
2. **Inclusive/exclusive bounds:** `minimum`, `maximum`, and comparison operators in cross-field conditions are explicitly stated.
3. **Meaningful formats:** patterns, enums, date-time standards, timezones, and identifiers do not rely solely on superficial checks.
4. **Explicit field relationships:** which fields are conditionally required, forbidden in another branch, or constrained by totals or temporal order?
5. **Distinguish missing, `null`, empty string, and 0:** never use truthiness in place of validation.
6. **Server enforces both schema and business invariants:** especially access permissions, resource state, and mutable conditions.
7. **Specific yet safe errors:** HTTP status, machine-readable error code, field location, request ID, limited sensitive data exposure.
8. **Test valid and boundary cases:** both individual fields and combinations, timestamps, and race conditions.
9. **Load controls in place:** limits on request body size, item counts, regex complexity, parse time, and error count returned.
10. **Validation changes managed as contract changes:** check consumer compatibility before deployment.

## 15. Summary

To validate API inputs properly, do not stop at “can the JSON be parsed?”. Define **length and counting units**, **value ranges and inclusive bounds**, **formats and normalization rules**, and then check **cross-field relationships** such as conditional choices, aggregates, and temporal order. Beyond that, always verify permissions and state-dependent business invariants.

A clear API contract empowers consumers to **build valid requests from the start**, providers to **reject invalid ones consistently and safely**, and both sides to **test the impact when schemas or rules evolve**. That is the foundation of reliable, maintainable, and scalable integrations.