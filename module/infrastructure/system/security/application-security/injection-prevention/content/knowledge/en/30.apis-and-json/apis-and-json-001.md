# JSON schema validation: controlling API structure and data before business processing

## 1. What is JSON schema validation and what problem does it solve?

**JSON (JavaScript Object Notation)** is a common data exchange format for REST APIs, webhooks, message queues, and integration systems. JSON has a simple syntax: object, array, string, number, boolean, and `null`. When a JSON parser successfully reads a request, it only proves that **the data representation can be parsed according to JSON syntax**; it does not prove that the request conforms to the API contract or that the sender has permission to request the corresponding operation.

**JSON Schema** is a declarative language for expressing constraints on **JSON data**: types, required fields, value sets, numeric bounds, string lengths, object/array structures, and conditional relationships. **JSON schema validation** is the process of checking a JSON instance against an application-approved schema and rejecting non-conforming data before passing it into business logic.

For example, an order-creation API only accepts `customerId`, a list of `items`, and `shippingMethod`. Without schema validation, a request could include extra `isAdmin`, `priceOverride`, an excessively large item quantity, or unexpected data types. JSON can be **syntactically valid yet wrong in intent**.

The lesson **"JSON schema validation"**, in the **APIs and JSON** chapter of the **Injection Prevention** module, situates JSON Schema within the defense system when untrusted data is interpreted as commands, queries, or executable syntax. The lesson connects to SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: a schema keeps data within an **approved shape and value domain**, but **does not** replace parameterized queries, output encoding, or authorization at the final sink.

### Learning objectives

After this lesson, readers will be able to:

1. Distinguish between **JSON parsing**, **JSON Schema validation**, **business validation**, and **authorization**.
2. Define schemas with concrete types, required fields, forbidden additional fields, and object/array limits.
3. Correctly use JSON Schema Draft 2020-12 keywords such as `type`, `properties`, `required`, `additionalProperties`, `unevaluatedProperties`, `enum`, and `oneOf`.
4. Understand the limitations of `pattern`, `format`, `default`, `readOnly`/`writeOnly`, and other metadata keywords.
5. Implement validation in Node.js/Ajv or Python/jsonschema in a way that **does not coerce types or silently modify requests**.
6. Handle tricky cases: duplicate JSON keys, parser differences, Unicode, numeric precision, `null`, and ignored fields.
7. Reduce the risk of mass assignment, operator injection, and DoS; separate schemas from user/tenant policies.
8. Design a test matrix and a safe schema versioning workflow.

## 2. Four boundaries: parser, schema, business logic, and sink

```mermaid
flowchart TD
    A["HTTP / queue / webhook: untrusted JSON bytes"] --> B["Byte limit, content type, decoding"]
    B --> C["Strict JSON parser: syntax / duplicate-key policy"]
    C --> D["Server-approved JSON Schema"]
    D --> E["Business validation and authorization"]
    E --> F["Typed DTO / service command"]
    F --> G["DB, file, URL, template... with dedicated safe APIs"]
    G --> H["Controlled response + audit"]
    A -.-> I["Do not use input as an arbitrary schema / query / command source"]
```

| Layer | What does it prove? | What can it not prove on its own? |
| --- | --- | --- |
| Transport | The request uses an allowed method/content type and is within byte limits | Whether JSON has the right fields or permissions |
| JSON parser | Data is syntactically valid JSON and follows decoder policy | Whether business types/fields are allowed |
| JSON Schema validator | The instance satisfies type, shape, enum, length, and structural constraints | Owner/tenant, inventory, actual price, SQL injection in the resolver |
| Service/business validation | Conditions depending on the database, permissions, and current state | Whether query/file/HTML is constructed in the right context |
| Backend sink | Values do not break SQL/NoSQL/OS/HTML... syntax | Correct business rules if the app bypasses ACLs |

**Example:** `{"customerId":"cus_42"}` may be schema-valid, but a caller from tenant A is not automatically allowed to place an order for `cus_42` belonging to tenant B. Conversely, a JSON object that passed schema validation can still cause SQL injection if code concatenates a string field into SQL text.

### Why validate right at the boundary?

- Reduces the chance of an unexpected field propagating deep into the system.
- Gives clients consistent errors with stable error codes.
- Establishes a reusable contract across tests, API documentation, and code review.
- Prevents many cases of **type confusion** and **over-posting** before the domain model is modified.
- Partially bounds processing workload before calling expensive backends.

However, if the transport layer already has to parse an unbounded JSON body before running the schema validator, the system **can still suffer DoS before validation begins**. Request size and resources must be constrained at every stage.

## 3. JSON and JSON Schema: two different languages

JSON instance:

```json
{
  "customerId": "cus_42",
  "items": [{"sku": "SKU-100", "quantity": 2}],
  "shippingMethod": "STANDARD"
}
```

A corresponding schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["customerId", "items", "shippingMethod"],
  "properties": {
    "customerId": {"type": "string"},
    "items": {"type": "array"},
    "shippingMethod": {"enum": ["STANDARD", "EXPRESS"]}
  },
  "additionalProperties": false
}
```

Two roles to distinguish:

- **Instance** is the data sent by the request. It must not decide its own policy.
- **Schema** is the server-chosen policy, stored/published as reviewed configuration or source code.

**Do not allow clients to send a JSON Schema to "prove" their own request is valid.** If callers can freely choose the schema, they can pick an overly broad schema or disable constraints. A system that offers a schema-design feature to customers is a separate use case: it must restrict the language, `$ref` sources, compile resources, and publish permissions.

### Drafts and dialects

JSON Schema has multiple versions/dialects, such as Draft 7, 2019-09, and 2020-12. Keywords, reference behavior, and library support **are not identical**. This lesson uses **Draft 2020-12** as its baseline and calls out validator-specific caveats.

Declaring `"$schema": "https://json-schema.org/draft/2020-12/schema"` specifies the dialect; it **does not automatically update or download a library**. The application must use a validator that genuinely supports that dialect, configured and tested on the deployed version.

## 4. Designing an order-creation API schema

Suppose the order-creation API only permits input consisting of:

- `customerId`: ID per the contract.
- `items`: from 1 to 20 line items, each with `sku` and `quantity`.
- `shippingMethod`: one of `STANDARD` or `EXPRESS`.
- `couponCode`: optional code.

Do not accept `totalPrice`, `isPaid`, `role`, `tenantId`, or a SQL filter from the client as authoritative fields.

### Full Draft 2020-12 schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:example:schemas:create-order:v1",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": ["customerId", "items", "shippingMethod"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 52,
      "pattern": "^cus_[A-Za-z0-9_-]{1,48}$"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "pattern": "^[A-Za-z0-9_-]+$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        },
        "additionalProperties": false
      }
    },
    "shippingMethod": {
      "enum": ["STANDARD", "EXPRESS"]
    },
    "couponCode": {
      "type": "string",
      "minLength": 1,
      "maxLength": 32
    }
  },
  "additionalProperties": false
}
```

### Layer-by-layer interpretation

| Constraint | Purpose | What still remains to be done |
| --- | --- | --- |
| `type: object` | Reject array, string, or number as the request root | Body limit, parser policy |
| `required` | Ensure the three fields are present | `null` must be handled via type, not just required |
| `properties` | Attach a dedicated schema to each known field | Does not block unknown fields on its own without `additionalProperties` |
| `additionalProperties: false` | Block undeclared root/item fields | Does not replace permissions on declared fields |
| `minItems` / `maxItems` | Bound the number of line items | Check inventory, total quantity, and price calculation |
| `type: integer` + `minimum` / `maximum` | Reject negative or oversized quantities | Per-SKU business cap and inventory |
| `enum` | Restrict the set of shipping methods | Whether the caller is allowed to choose EXPRESS in this region |
| `minLength` / `maxLength` | Limit length per spec semantics | Transport byte limits and normalization |
| `pattern` | Restrict identifier syntax | Validate the **entire ID** and ownership |
| `$id` / `$schema` | Identify schema and dialect | Version governance; do not use client-supplied IDs for arbitrary fetching |

**Important note on `$` in regex:** in many regex engines, `$` can match **before a trailing line terminator**, not only at the absolute end of the string. JSON Schema `pattern` has search-match semantics and does not automatically span the whole string. Therefore, for permission-critical identifiers, the service should use a **full-string validator** or exact narrow-format matching after schema validation; do not treat `"^...$"` as the sole guarantee against a trailing newline.

### Business steps after schema validation

A valid request must still go through:

1. Authenticating the principal and determining the tenant from a trusted context.
2. Verifying `customerId` falls within the scope the caller is allowed to order for.
3. Checking that each SKU exists, is purchasable, and meets quantity and inventory checks.
4. Calculating the price on the **server**, never using a client-supplied total.
5. Validating the coupon by time window, tenant, products, and eligibility.
6. Creating the order inside a transaction/service with consistency constraints.

**JSON Schema verifies that data has the right shape. Domain services verify that the action is permitted.**

## 5. Object keywords: `required`, `properties`, and additional fields

### 5.1. `properties` does not automatically make a field required

```json
{
  "type": "object",
  "properties": {
    "email": {"type": "string"}
  }
}
```

The schema above **still allows `{}`** because `email` is not in `required`. To require a field to appear, declare:

```json
{
  "type": "object",
  "required": ["email"],
  "properties": {
    "email": {"type": "string", "minLength": 1}
  },
  "additionalProperties": false
}
```

`required` checks that **the field exists**, and does not automatically forbid `null`. It is `type: string` inside `properties` that rejects `null`.

### 5.2. Additional fields: choose a deliberate policy

```json
{
  "type": "object",
  "properties": {
    "name": {"type": "string"}
  },
  "additionalProperties": false
}
```

Input `{"name":"A","isAdmin":true}` is rejected. This is a good choice for request objects with a narrow field set, especially before mapping to a domain command.

Conversely, `additionalProperties: true` or omitting this keyword allows fields not defined in `properties`, unless constrained elsewhere. This is sometimes valid for metadata objects, but must control namespace, type, length, key count, and **must not map to privileged attributes**.

### 5.3. `patternProperties` and `propertyNames`

If a system needs a custom map whose keys follow a rule:

```json
{
  "type": "object",
  "maxProperties": 10,
  "propertyNames": {
    "pattern": "^[a-z][a-z0-9_]{0,31}$"
  },
  "additionalProperties": {
    "type": "string",
    "maxLength": 100
  }
}
```

- `propertyNames` validates **key names**.
- `additionalProperties` as a schema validates the **values** of properties outside `properties`/`patternProperties`.
- `maxProperties` limits the number of keys.
- `patternProperties` uses regexes to select property names to which a subschema applies; regexes and semantics must be reviewed.

Do not use a user-supplied metadata object as an **ORM update object, command arguments, or query operators** merely because key names match a simple regex.

## 6. `additionalProperties` and `unevaluatedProperties` in schema composition

A common pitfall when using `allOf` is assuming `additionalProperties: false` "sees through" fields declared inside child schemas.

### Error-prone pattern

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      }
    }
  ],
  "additionalProperties": false
}
```

In this position, `additionalProperties` evaluates based on properties recognized in the **same schema object** per the keyword's rules; it does not simply treat all `properties` inside `allOf` as declared at the parent level. The result can end up rejecting `id` itself, contrary to what the developer expects.

With Draft 2020-12 and a fully compliant validator, `unevaluatedProperties` can close remaining fields **after** applicable subschemas have been evaluated:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "allOf": [
    {
      "properties": {
        "id": {"type": "string"}
      },
      "required": ["id"]
    },
    {
      "properties": {
        "status": {"enum": ["ACTIVE", "PAUSED"]}
      }
    }
  ],
  "unevaluatedProperties": false
}
```

**Points to note:**

- `unevaluatedProperties` depends on annotations and which subschema branches are evaluated; its semantics are more complex than `additionalProperties`.
- The library must support the right dialect; older validators may not recognize it or may not process it as expected.
- When using `$ref`, `if/then/else`, `oneOf`, and `anyOf`, test **every branch** and do not assume the allowed field list.
- Where possible, design request schemas to be **flat and explicit**; do not add unnecessary composition at the API security boundary.

## 7. Arrays, nested objects, and collection constraints

### 7.1. `items`, `minItems`, and `maxItems`

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 20,
  "items": {
    "type": "string",
    "minLength": 1,
    "maxLength": 64
  }
}
```

The schema constrains the **number of elements and the shape of each element**. It does not verify which user or tenant the IDs in the list belong to.

### 7.2. `uniqueItems` does not replace business uniqueness

```json
{
  "type": "array",
  "maxItems": 20,
  "uniqueItems": true,
  "items": {
    "type": "string"
  }
}
```

`uniqueItems` compares JSON values per validator semantics. Two objects differing in a secondary field may still be considered distinct even if business logic treats them as **the same SKU**. If each SKU must appear only once, check the **SKU set** at the service layer. Furthermore, deep-equality comparisons on large collections can incur substantial cost: **enforce `maxItems` first**.

### 7.3. `contains`, `minContains`, and `maxContains`

Draft 2020-12 supports constraining the number of elements satisfying a subschema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "array",
  "maxItems": 10,
  "contains": {
    "type": "object",
    "properties": {
      "primary": {"const": true}
    },
    "required": ["primary"]
  },
  "minContains": 1,
  "maxContains": 1
}
```

This example expresses the condition **exactly one object has `primary: true`** in the list. To ensure **every item** has a narrow schema, you must also add `items` and field policies. Do not use `contains` alone to replace validation of the entire collection.

### 7.4. Tuples and `prefixItems`

For fixed tuple-style data, Draft 2020-12 uses `prefixItems` and `items` appropriately. Do not confuse `items` syntax between Draft 7 and 2020-12 when upgrading versions.

However, for HTTP business APIs, **objects with named fields** are usually more readable, easier to extend, and less prone to positional mix-ups than tuples carrying implicit meaning.

## 8. Strings, Unicode, regex `pattern`, and `format`

### 8.1. `minLength` / `maxLength` are not byte limits

JSON Schema defines string length based on **Unicode code points** per standard semantics. In JavaScript, `string.length` counts **UTF-16 code units**, while `Buffer.byteLength` measures UTF-8 bytes when encoded. These values can differ for emoji or characters outside the BMP.

Example:

```js
const sample = "😀";

console.log(sample.length);                  // 2 UTF-16 units
console.log([...sample].length);             // 1 code point
console.log(Buffer.byteLength(sample, "utf8")); // 4 bytes
```

Therefore, **schema maxLength does not replace an HTTP body byte limit**. For storage- or index-critical fields, define whether limits are in characters, code points, graphemes, or bytes and enforce them according to the actual system used.

### 8.2. `pattern` has regex search semantics

The JSON Schema `pattern` keyword uses ECMA-262-oriented regexes in the specification. Validators may compile them using the runtime's regex engine; certain features or Unicode behaviors can differ across JavaScript, Python, or Java. Avoid complex non-portable regexes when schemas must run across multiple languages.

Crucially, `pattern` **does not span the full string by default**. The schema:

```json
{"type": "string", "pattern": "[A-Za-z0-9]+"}
```

can accept a string that merely **contains an alphanumeric segment** alongside other characters. If the contract requires only allowed characters, anchor properly for the engine and perform full-string checks in the service for sensitive identifiers.

A regex with poor backtracking can also cause **ReDoS** right inside schema validation; review `pattern` and `patternProperties` like source code, bound input lengths, and avoid letting users supply arbitrary schemas.

### 8.3. `format` is not automatically an assertion

A schema may declare:

```json
{
  "type": "string",
  "format": "email",
  "maxLength": 254
}
```

In JSON Schema Draft 2020-12, `format` distinguishes between the **annotation** and **assertion vocabularies**. Do not assume every validator **will reject** a malformed email merely because `format: email` is present. Format checking depends on dialect/vocabulary, library, plugins, and configuration.

With Ajv 8, common formats are typically provided via plugins such as `ajv-formats` when explicitly installed by the project; test the exact configuration. Even when an email/URI/date-time format passes validation, it **does not prove** the email exists, the URL is safe for the backend to fetch, or the sender is authorized.

### 8.4. `contentEncoding` and `contentMediaType`

Metadata concerning the content of a JSON string (such as encoding or media type) **should not be assumed to always decode, validate files, or sanitize content**. Check the validator/dialect policy; if accepting base64, bound the **post-decode bytes**, file format, and subsequent processing.

**Do not use JSON Schema to replace safe parsers** for HTML, XML, URLs, CSV, or languages embedded inside string values.

## 9. Numbers, precision, and `integer` in JSON

JSON has a `number` syntax, but runtimes store numbers differently.

```json
{
  "quantity": 2,
  "unitPriceCents": 125000
}
```

### Risks to control

- JSON Schema `type: integer` checks integral numeric values according to instance semantics. A value `1.0` may be treated as mathematically integer, depending on parser/coercion and representation.
- JavaScript `Number` uses IEEE-754 double: very large integers can lose precision before schema validation runs.
- JSON text like `1e309` can be converted by some parsers into a non-finite number; services must require `Number.isFinite` where appropriate.
- `NaN` and `Infinity` are not standard JSON literals, though some decoders accept them in non-standard modes. Disable that behavior at the boundary.
- For monetary amounts, use **integer cents** within an appropriate range or decimal strings with an exact parser; do not implicitly compute money using floating point.
- `minimum`/`maximum` bound value ranges; `exclusiveMinimum`/`exclusiveMaximum` have specific semantics and require the right JSON Schema version.
- `multipleOf` is useful for step increments but can hit numeric precision/implementation issues; test against the runtime's actual representation.

### Example schema for monetary amounts

```json
{
  "type": "integer",
  "minimum": 0,
  "maximum": 1000000000
}
```

This is a data-bounding rule; **it does not decide whether the client is allowed to declare the price**. If unit prices must come from a server-side catalog, the request **should not contain a price field** even though a schema could validate it.

## 10. Conditional logic: `oneOf`, `anyOf`, `allOf`, `if/then/else`

An API may support multiple data variants based on a **business discriminator**, such as contacting via email or SMS.

### 10.1. `oneOf`: exactly one branch

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "email"],
      "properties": {
        "kind": {"const": "EMAIL"},
        "email": {"type": "string", "minLength": 3, "maxLength": 254}
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "required": ["kind", "phone"],
      "properties": {
        "kind": {"const": "SMS"},
        "phone": {"type": "string", "minLength": 6, "maxLength": 24}
      },
      "additionalProperties": false
    }
  ]
}
```

`oneOf` requires **exactly one** branch to succeed. `anyOf` accepts **at least one**, while `allOf` requires **all**. With a fixed `kind` discriminator, `oneOf` branches are mutually exclusive and easier to review than overlapping branches.

**Note:** the validator still evaluates branches, so oversized schemas or deeply nested `oneOf` constructs can raise evaluation cost. Do not let clients create complex schemas and force the server to compile them without bounds.

### 10.2. `if/then/else`

```json
{
  "type": "object",
  "required": ["method"],
  "properties": {
    "method": {"enum": ["PICKUP", "DELIVERY"]},
    "address": {"type": "string", "minLength": 5, "maxLength": 500}
  },
  "if": {
    "properties": {
      "method": {"const": "DELIVERY"}
    },
    "required": ["method"]
  },
  "then": {
    "required": ["address"]
  },
  "else": {
    "not": {"required": ["address"]}
  },
  "additionalProperties": false
}
```

This schema requires `address` when `method = DELIVERY` and forbids `address` when `PICKUP`. The `required` inside `if` is critical: a subschema with only `properties.method` can be vacuously valid when the `method` field is absent.

### 10.3. `dependentRequired` and `dependentSchemas`

These keywords can be used when one field entails requiring another field or subschema. However, they still express only **data constraints** and have no awareness of inventory, the logged-in account, or current transaction state.

## 11. `$ref`, registries, and untrusted schemas

Schemas can reuse structures via `$defs` and `$ref`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "Sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    }
  },
  "type": "object",
  "properties": {
    "sku": {"$ref": "#/$defs/Sku"}
  },
  "required": ["sku"],
  "additionalProperties": false
}
```

`$ref` is a schema reuse/resolution mechanism, **not a case where request data may freely pick a URL for the backend to fetch**.

### Safe policy for reference resolution

1. Primary schemas and dependencies are **server-approved/version-pinned**.
2. Prefer internal `$defs`/`$ref` or an approved offline registry.
3. Do not accept arbitrary remote `$ref` values from requests or untrusted tenants.
4. If the product intentionally supports schema imports, enforce a scheme/origin allowlist, block off-policy redirects, restrict DNS/IPs, enforce timeouts and quotas; even better, **fetch/publish via a dedicated administrative pipeline**, not during request validation.
5. Cache and bound the number of schemas, references, recursion depth/cycles, and compilation attempts.
6. Understand `$dynamicRef` and `$dynamicAnchor` in Draft 2020-12 if used; do not treat every reference as a simple string substitution.
7. Do not let an unverified schema registry URL become a file/network read vector under the API process's privileges.

**SSRF does not occur automatically from `$ref` characters inside a JSON instance.** It depends on whether the **schema loader/validator actually fetches remote resources**. Some validators only resolve registered schemas and do not fetch externally by default. Risk arises if the application enables or implements an uncontrolled remote loader.

## 12. Node.js with Ajv: validating schemas before creating business commands

This example uses **Ajv 8 with the Draft 2020-12 dialect**. Import APIs and configuration may need adjustment for your actual ESM/CommonJS environment; check your project's exact library version.

### 12.1. Compile a trusted schema once

```js
import Ajv2020 from "ajv/dist/2020.js";

const schema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  required: ["customerId", "items", "shippingMethod"],
  properties: {
    customerId: {
      type: "string",
      minLength: 5,
      maxLength: 52,
      pattern: "^cus_[A-Za-z0-9_-]{1,48}$",
    },
    items: {
      type: "array",
      minItems: 1,
      maxItems: 20,
      items: {
        type: "object",
        required: ["sku", "quantity"],
        properties: {
          sku: {
            type: "string", minLength: 1, maxLength: 64,
            pattern: "^[A-Za-z0-9_-]+$",
          },
          quantity: {
            type: "integer", minimum: 1, maximum: 100,
          },
        },
        additionalProperties: false,
      },
    },
    shippingMethod: { enum: ["STANDARD", "EXPRESS"] },
    couponCode: {
      type: "string", minLength: 1, maxLength: 32,
    },
  },
  additionalProperties: false,
};

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false,
});

export const validateCreateOrder = ajv.compile(schema);
```

**Why do these options matter?**

- `strict: true` helps catch certain mistakes/ambiguities in **schema source** during compilation; it does not mean JSON input is automatically safe in every respect.
- `coerceTypes: false` prevents the validator from converting `"2"` into the number `2` or altering input types.
- `useDefaults: false` avoids auto-populating fields and creating unintended semantics.
- `removeAdditional: false` avoids silently deleting unknown fields; combine with `additionalProperties: false` to **reject out-of-contract requests**.
- `allErrors: false` limits the number of collected errors/cost and the risk of leaking details; it does not replace parser quotas.
- The schema is managed in code and compiled **once**, rather than creating a new validator from JSON sent by each client.
- No custom formats are used in this example; if adding `format`, register and test the appropriate plugin/vocabulary.

### 12.2. Receiving bytes and validating data

```js
import { TextDecoder } from "node:util";

const decoder = new TextDecoder("utf-8", { fatal: true });
const MAX_BODY_BYTES = 16 * 1024;

function badRequest() {
  // Real APIs should map this error to 400 with a stable code.
  return new Error("INVALID_CREATE_ORDER_REQUEST");
}

export function decodeCreateOrder(rawBody) {
  if (!Buffer.isBuffer(rawBody) ||
      rawBody.length < 1 ||
      rawBody.length > MAX_BODY_BYTES) {
    throw badRequest();
  }

  let data;
  try {
    const jsonText = decoder.decode(rawBody);
    data = JSON.parse(jsonText);
  } catch {
    throw badRequest();
  }

  // Depth/parse workload and duplicate keys must be constrained separately;
  // JavaScript's JSON.parse does not reject duplicate keys by itself.
  if (!validateCreateOrder(data)) {
    throw badRequest();
  }

  // Ensure regex matches the entire identifier, even when
  // $ may match before a trailing newline in an engine.
  function exactMatch(pattern, value) {
    const match = pattern.exec(value);
    return match !== null && match[0] === value;
  }

  if (!exactMatch(/^cus_[A-Za-z0-9_-]{1,48}$/, data.customerId) ||
      !data.items.every((item) =>
        exactMatch(/^[A-Za-z0-9_-]+$/, item.sku))) {
    throw badRequest();
  }

  // Build a new command with only valid fields;
  // do not spread data into privileged entities/state.
  return {
    customerId: data.customerId,
    items: data.items.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
    })),
    shippingMethod: data.shippingMethod,
    ...(Object.hasOwn(data, "couponCode")
      ? { couponCode: data.couponCode }
      : {}),
  };
}
```

Assume `validateCreateOrder` and `schema` live in the same module or are imported from a trusted configuration module. The function illustrates the **bytes → UTF-8 → JSON.parse → Ajv → new DTO** boundary.

**Important limitations of the example:**

- `JSON.parse` by default **does not reject duplicate JSON object keys**. If the contract requires rejecting duplicates, use a JSON parser/streaming decoder that supports strict duplicate-key detection before creating a JS object; **do not use regex to scan for duplicate keys**.
- The 16 KiB body limit controls input bytes, but an extremely deeply nested JSON object can still make recursive parsers/validators consume resources. For high-threat inputs, use a parser with depth/node constraints or appropriate worker isolation; do not assume Ajv alone guarantees all quotas.
- For Unicode containing unusual characters, define decode and representation policies across components; `TextDecoder` with `fatal: true` rejects invalid UTF-8 byte sequences.
- An extremely large `number` can lose precision or become `Infinity` when parsed at runtime. The `quantity <= 100` limit here prevents accepting such values for quantity, but other numeric fields need appropriate bounds/`Number.isSafeInteger`.
- `pattern` in the illustrative schema does not by itself prove an ID has no trailing newline; the example adds **full-string validation on ID/SKU** after schema validation. The service must also verify that the actual ID belongs to the registry/tenant.
- In production, HTTP middleware must enforce limits **before buffering the entire body**, apply authentication/rate limiting, and minimize error details.

### 12.3. Never take schema source from a request field

```js
// POLICY-UNSAFE if the client chooses the schema itself.
// const validate = ajv.compile(req.body.schema);
// if (validate(req.body.data)) { ... }
```

If a product genuinely offers a "schema builder", that is a separate privileged feature: it must constrain dialects, keywords, references, compile cost, publish rights, and how schemas are applied; do not use it as the protective boundary for sensitive endpoints.

## 13. Python with jsonschema: checking the JSON parser and Draft 2020-12

Python's standard `json` module can be used with `jsonschema` to enforce schemas, with attention to **duplicate keys**, nonstandard numeric literals, and JSON byte limits.

### 13.1. Strict decoder for a narrow example

```python
import json
from jsonschema import Draft202012Validator

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["name", "quantity"],
    "properties": {
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100,
        },
        "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100,
        },
    },
    "additionalProperties": False,
}

Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def unique_keys(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("DUPLICATE_JSON_KEY")
        output[key] = value
    return output

def reject_nonstandard_number(value):
    raise ValueError("NON_STANDARD_JSON_NUMBER")

def parse_request(raw: bytes):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= 8192):
        raise ValueError("INVALID_BODY_SIZE")

    text = raw.decode("utf-8", errors="strict")

    data = json.loads(
        text,
        object_pairs_hook=unique_keys,
        parse_constant=reject_nonstandard_number,
    )

    VALIDATOR.validate(data)

    # Do not use raw dict to mass-assign internal entities.
    return {
        "name": data["name"],
        "quantity": data["quantity"],
    }
```

### Analysis

- `object_pairs_hook` receives key/value pairs in parser order and **rejects duplicate keys**, including in deeply nested objects.
- `parse_constant` rejects `NaN`/`Infinity` and non-standard JSON literals that `json.loads` can accept by default.
- `check_schema` validates the developer-managed schema against the dialect; never use a schema supplied by the request.
- `VALIDATOR.validate` checks the instance; on failure, the service must map it to a response with an **appropriate error code** without printing raw serialized errors containing PII/paths.
- Python `bool` is a subtype of `int` in the language, though `jsonschema` performs its own type checking; tests should verify `true` is not accepted as `integer`.
- Very large JSON numbers, deep nesting, and parser exceptions still require quotas and exception handling. The schema does not protect memory if the parser reads oversized data before validation.

**Engine differences:** JSON Schema `pattern` targets ECMA-262 semantics, whereas Python validators may rely on Python regexes in their implementation. If a schema uses complex patterns, test **the same fixtures across each language validator**, rather than assuming identical semantics.

### 13.2. Do not auto-fix input when the contract intends rejection

Some tools/validators support **coercion**, auto-filling defaults, or stripping unknown fields. Those features can be helpful for internal configuration, but they can cause an API to accept data different from what the client sent:

```text
Request:
    {"quantity": "2", "isAdmin": true}

Expected policy:
    INVALID_REQUEST

Unintended auto-mutation:
    quantity: "2" -> 2
    isAdmin: true -> removed
    request treated as valid
```

At a security boundary, it is usually better to **reject explicitly** and require the client to fix the request; if normalization/coercion is needed, define the exact transformation order, log audit trails, and test consistently across layers.

## 14. Duplicate keys, differing parsers, and canonical representation

JSON objects use property names, yet the same payload can be interpreted differently across parsers, middleware, or languages when **duplicate keys** are present.

Example:

```json
{
  "role": "viewer",
  "role": "admin"
}
```

Many decoders pick the **last value**, some reject it, and a signature-verification or gateway component may use a different library. If two components interpret it differently, a request may pass checks in one place yet carry a different meaning downstream.

### Recommended policy

1. Require **rejecting duplicate object member names** at the JSON decoder on the trust boundary if a deterministic contract is needed.
2. Enable strict duplicate detection in a supporting library. JSON Schema running **after parsing** cannot recover the fact that the source had duplicate keys once the parser overwrote them.
3. Enforce **invalid UTF-8** and string-escape rules per decoder policy; do not let gateway and backend decode differently.
4. Do not hand-roll duplicate detection with regex: JSON strings with quotes, escapes, and nesting make naive regexes error-prone.
5. If using HMAC/signatures over JSON, define what is signed (raw bytes or a canonicalized representation) along with parser/coercion policy; do not assume JSON objects have a single unique byte representation.
6. Check numeric precision and `1` versus `1.0` across parsers; business meaning should not hinge on implicit type coercion.
7. Enforce the same contract across **transport, deserializer, schema, and service**; do not run a second step that re-decodes/normalizes input after validation and consumes a different representation.

**Key takeaway:** schema validation checks **the JSON values received by the validator**, not proof that all components interpreted the raw bytes identically.

## 15. Schema validation does not stop injection at downstream sinks

### 15.1. SQL: valid strings are still untrusted data

```js
// UNSAFE even after the payload passed JSON Schema.
const sql = "SELECT * FROM orders WHERE customer_id = '" +
  request.customerId + "'";
```

A schema for `customerId: string` or a narrow ID regex reduces unusual input, **but does not replace SQL parameterization**. Keep SQL source fixed:

```js
async function listOrders(db, context, request) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  const result = await db.query(
    "SELECT id, state FROM orders " +
      "WHERE tenant_id = $1 AND customer_id = $2",
    [context.tenantId, request.customerId],
  );

  return result.rows;
}
```

You must also check that `request.customerId` belongs to the resource set the caller is allowed to view. SQL binding stops variable values from becoming SQL syntax; **it does not grant data permissions**.

### 15.2. NoSQL: do not pass raw objects/filters

```js
// UNSAFE when request.filter is a JSON object from the client.
// db.collection("orders").find(request.filter)
```

If users can choose the entire predicate, they can supply keys/operators outside the contract such as `$ne`, `$or`, or engine-specific operators/paths. Replace with a concrete input schema and a code-managed query builder:

```js
const doc = await db.collection("orders").findOne({
  tenantId: context.tenantId,
  customerId: { $eq: request.customerId },
});
```

Even a JSON object with `additionalProperties: false` still requires **authorization** and explicit mapping for each query field. Do not reuse client metadata as arbitrary collection names, operators, or update documents.

### 15.3. Regex, files, URLs, templates, shells, and HTML

| Sink | Mistake after schema validation | Additional defense |
| --- | --- | --- |
| Regex | Using a JSON string as regex source | Literal search or engine-appropriate escaping |
| File | Using a `filePath` field to open a file | File ID registry, path containment, no-follow/open-time controls |
| URL fetch | Fetching a URL with valid URI format | Scheme/host/IP/redirect/SSRF policy |
| OS command | Concatenating a field into a shell command string | Command/argument API and allowlist |
| Template | Turning a field into template source | Trusted template, text/data binding |
| HTML | Passing a JSON string into `innerHTML` | Context-aware output encoding/textContent/sanitizer |
| CSV | Exporting strings as spreadsheet cells | CSV quoting **and** formula-injection policy |

**There is no "universal sanitization" for all sinks.** JSON Schema bounds data at the boundary; when data enters another language, it requires APIs and encoding specific to that context.

## 16. Mass assignment, privileged fields, and field-level authorization

A request may contain fields that the client should never decide:

```json
{
  "customerId": "cus_42",
  "items": [{"sku": "SKU-100", "quantity": 2}],
  "shippingMethod": "STANDARD",
  "isPaid": true,
  "tenantId": "another_tenant",
  "totalPriceCents": 1
}
```

The order schema in Section 4 rejects this object due to `additionalProperties: false`. Yet schema checking is only **one layer**. The domain service must still avoid:

```js
// DO NOT: directly copy the request object into a database entity.
// await repository.insert({ ...requestBody });
```

### Controlled mapping

```js
async function createOrder(service, context, validated) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  return service.createAuthorized({
    tenantId: context.tenantId,
    principalId: context.principalId,
    customerId: validated.customerId,
    items: validated.items.map((item) => ({
      sku: item.sku,
      quantity: item.quantity,
    })),
    shippingMethod: validated.shippingMethod,
    ...(validated.couponCode !== undefined
      ? { couponCode: validated.couponCode }
      : {}),
  });
}
```

Inside `service.createAuthorized`, you must still check customer/SKU ownership, inventory, coupon eligibility, quotas, and calculate prices **on the server**. A schema can accept a regex-valid `customerId` without knowing whether the principal has access to that customer.

### Prototype pollution in JavaScript

`JSON.parse` alone does not mutate prototypes across all objects just because a payload contains a `__proto__` key. Risk typically arises when code **deep-merges**, sets properties by path, or uses unsafe map-handling libraries. `additionalProperties: false` keeps unknown keys out of narrow request objects, but you must also avoid merging raw input into configuration or privileged-state objects.

## 17. Resource limits: do not let parsers or validators become a DoS sink

A request can be **schema-invalid** yet still force the parser/validator to process a large volume of bytes before discovering it is invalid.

### Limits to combine

| Resource | Risk | Mitigation |
| --- | --- | --- |
| HTTP body bytes | Huge payload before parsing | Max body/upload bytes right at transport |
| Decompressed bytes | Small compressed body expanding large | Quota after decompression and before parsing |
| JSON nesting depth | Stack/heap or parser recursion | Depth limit in decoder/validator or isolated worker |
| Object/array node count | Overly wide JSON graph | Node/collection quota, schema `maxItems`/`maxProperties` |
| Field length | Very long text, complex Unicode | `maxLength` plus byte quotas |
| Regex complexity | `pattern`/`patternProperties` backtracking | Regex review, input bounds, appropriate engine/timeout |
| Schema compilation | Huge schema / many `$ref`s | Pre-compile trusted schemas, bounded cache |
| Validation errors | Huge number of generated/returned errors | Error count cap, redaction, no raw input leakage |
| CPU/time | Slow validation or business processing | Deadline/cancellation/worker quotas |
| Concurrency | Many valid requests at once | Rate limit, queue bound, memory budget |
| Backend data | Valid schema triggering huge queries | Pagination, query timeout, row limit |
| Logging | Oversized input/errors | Structured logs with redaction/truncation |

**`maxItems: 20` does not replace `maxDepth`**; `maxLength: 100` does not replace a total byte limit. A flat/narrow schema reduces cost, but if the body is huge or off-schema, the parser still has to read it to reject it.

### Validation must fail closed

- If the required schema cannot be loaded/compiled, **do not fall back to accept-all**.
- If the validator errors or times out, **do not proceed with the business command**.
- If a new schema has not been reviewed/published, do not dynamically load a client-specified version.
- If parsing/validation fails, the response must indicate rejection rather than returning a default object and continuing.
- If auto-coercion or unknown-field removal is used, it must be an intentional decision with corresponding tests; never let data pass silently.

## 18. Testing JSON schema validation at each boundary

### 18.1. Test matrix

| Test case | Payload/scenario | Expected |
| --- | --- | --- |
| Valid request | Complete customerId/items/shippingMethod | Parse/validate succeeds |
| Wrong root type | `[]`, `null`, string | Reject |
| Missing required | Missing `items` | Reject |
| Required with `null` | `items: null` | Reject via `type: array` |
| Empty field | `items: []` | Reject via `minItems` |
| Too many items | 21 lines | Reject via `maxItems` |
| Wrong item type | Array containing string instead of object | Reject |
| Unknown item field | Extra `priceOverride` | Reject via nested `additionalProperties` |
| Unknown root field | Extra `isAdmin` | Reject |
| Overlong string | `sku` > 64 chars | Reject |
| Malformed identifier | `customerId` breaks pattern | Reject |
| Identifier with trailing newline | `"cus_42\n"` | Enforce full-string policy; do not rely solely on `$` anchor |
| Numeric string | `quantity: "2"` | Reject if coercion is disabled |
| Decimal quantity | `quantity: 1.5` | Reject |
| Out-of-range quantity | `0` or `101` | Reject |
| Oversized number | Value beyond range/safe integer | Reject without silent precision loss |
| Nonstandard number | JSON literal `NaN` / `Infinity` | Strict JSON parser rejects |
| Unknown shipping method | `"DRONE"` | Reject via enum |
| Coupon omitted | No `couponCode` | Valid if optional |
| Coupon null | `couponCode: null` | Reject if type is string only |
| Duplicate JSON key | Two `shippingMethod`s | Strict parser rejects if policy requires |
| Invalid UTF-8 | Broken byte sequence | Strict transport/parser rejects |
| Schema source tampering | Request sends `$schema`/`$ref` to control policy | Treated as unknown field, does not load new schema |
| Remote schema reference | Registry pointed to external URL | Do not fetch outside allowlist |
| Regex input | Text with metacharacters | Must not break syntax at downstream sink |
| Unknown property with `allOf` | Unevaluated field | `unevaluatedProperties` works per dialect |
| `oneOf` overlap | Two branches both match | Reject if not exactly one |
| Conditional rule | DELIVERY missing address | Reject |
| Business array uniqueness | Duplicate SKU across distinct objects | Service checks duplicate SKUs |
| Cross-tenant customer | Valid ID belonging to another owner | Authorization rejects |
| Backend SQL | SQL-like string fragment | Query parameter binding; does not alter SQL source |
| MongoDB operator | Raw `$ne` object in request | Schema/builder prevents arbitrary operators in query |
| Mass assignment | `isPaid`, `tenantId` | Does not create privileged state |
| Depth/size budget | Deep/wide/oversized payload | Quota blocks before side effects |
| Error response | Input with fake token/PII | Does not echo secrets or stack traces |
| Schema upgrade | Adding new field/`oneOf` | Compatibility and security regression |

### 18.2. Vitest for Ajv schema

```js
import { describe, expect, it } from "vitest";

// Assumes validateCreateOrder is exported from the trusted module
// containing the schema/ajv from section 12.
import { validateCreateOrder, decodeCreateOrder } from "./order-schema.js";

const valid = {
  customerId: "cus_42",
  items: [{ sku: "SKU-100", quantity: 2 }],
  shippingMethod: "STANDARD",
};

describe("CreateOrder JSON Schema", () => {
  it("accepts a contract-compliant request", () => {
    expect(validateCreateOrder(valid)).toBe(true);
  });

  it("rejects undeclared root and item fields", () => {
    expect(validateCreateOrder({
      ...valid,
      isPaid: true,
    })).toBe(false);

    expect(validateCreateOrder({
      ...valid,
      items: [{ sku: "SKU-100", quantity: 2, price: 1 }],
    })).toBe(false);
  });

  it("does not coerce numeric strings", () => {
    expect(validateCreateOrder({
      ...valid,
      items: [{ sku: "SKU-100", quantity: "2" }],
    })).toBe(false);
  });

  it("enforces list bounds and enum", () => {
    expect(validateCreateOrder({
      ...valid,
      items: Array.from({ length: 21 },
        () => ({ sku: "SKU-100", quantity: 1 })),
    })).toBe(false);

    expect(validateCreateOrder({
      ...valid,
      shippingMethod: "DRONE",
    })).toBe(false);
  });

  it("rejects identifier with trailing newline", () => {
    const payload = Buffer.from(JSON.stringify({
      ...valid,
      customerId: "cus_42\n",
    }));
    expect(() => decodeCreateOrder(payload))
      .toThrow("INVALID_CREATE_ORDER_REQUEST");
  });
});
```

**These tests operate on already-parsed JSON objects** and do not yet test raw bytes or duplicate keys. Add tests at the HTTP decoder/strict JSON parser and integration tests into the service to verify permissions and zero side effects on invalid requests.

### 18.3. Pytest for strict decoder

```python
import pytest
from jsonschema.exceptions import ValidationError

def test_valid_payload():
    data = parse_request(b'{"name":"box","quantity":2}')
    assert data == {"name": "box", "quantity": 2}

def test_unknown_field():
    with pytest.raises(ValidationError):
        parse_request(
            b'{"name":"box","quantity":2,"isAdmin":true}'
        )

def test_duplicate_key():
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        parse_request(
            b'{"name":"box","quantity":2,"quantity":5}'
        )

def test_nonstandard_number():
    with pytest.raises(ValueError, match="NON_STANDARD_JSON_NUMBER"):
        parse_request(
            b'{"name":"box","quantity":NaN}'
        )

def test_numeric_string():
    with pytest.raises(ValidationError):
        parse_request(
            b'{"name":"box","quantity":"2"}'
        )
```

Exception assertions are one part of testing; you must also verify **no database writes, file reads, or external requests** occur when data is rejected. Do not use sensitive production data as fixtures.

### 18.4. Property-based testing and integration

- Generate a small bounded set of inputs: `null`, missing, unknown, nested, emoji, control characters, out-of-range numbers, duplicate keys.
- Verify the same instance is consistently accepted/rejected across gateway and backend if multiple JSON Schema implementations are used.
- Run integration tests through the **actual endpoint**, ensuring size/quotas apply before the parser, not only calling `ajv.validate` in unit tests.
- Use two users/tenants with synthetic data to verify object-level authorization.
- When changing schema versions, re-run fixtures from old clients and previously rejected inputs.
- Test error redaction, logging, monitoring, and downstream sinks (SQL/NoSQL/HTML/CSV).
- If there is a user-supplied schema feature, test remote refs, cache/compile quotas, and publish permissions in an isolated environment.

## 19. Schema evolution, compatibility, and API contract governance

### 19.1. Strict validation and extensibility

`additionalProperties: false` helps prevent over-posting on narrow request schemas, but can break compatibility between older/newer clients when fields are added. Explicit versioning is required:

1. Maintain versioned request contracts and server-defined schemas.
2. Check client impact when changing required fields, enums, or ranges.
3. When adding optional fields, update the approved schema and publish in sync.
4. Do not blindly drop `additionalProperties: false` on every object "for easier compatibility".
5. If the API needs extensible metadata, place it in a dedicated `metadata` object with its own schema, key/size limits, and **no mapping to privileged attributes**.
6. Include version tracking in telemetry/contract tests; never let users send arbitrary schemas to bypass validation.

### 19.2. OpenAPI and JSON Schema differ across versions

OpenAPI 3.0 uses a **Schema Object** with its own specifics that do not align completely with JSON Schema Draft 2020-12. OpenAPI 3.1 aligns better with JSON Schema, though dialects/vocabularies and tooling still matter. Do not copy a schema between OpenAPI 3.0, OpenAPI 3.1, and a 2020-12 validator assuming every keyword shares identical semantics.

**An OpenAPI document does not perform runtime validation by itself.** Confirm that the running middleware/validator genuinely enforces the intended contract, including requests/responses, unknown fields, and error handling.

### 19.3. Recording validation outcomes and policy changes

Logs should capture event name, endpoint, schema version, error code, request ID, trusted principal/tenant, and processing duration. Do not dump raw requests containing tokens, passwords, personal data, or excessively long strings. If error paths are needed, include only allowlisted field names and avoid exposing sensitive field contents.

For schema registries or dynamic configs, govern edit permissions and review workflows; loosening a schema can be a **security change**, not just a documentation update.

## 20. Common misconceptions

- **"Successful JSON parsing means the request is valid."** The parser only checks syntax/representation, not schema or permissions.
- **"JSON Schema blocks SQL injection."** The resolver must still parameterize SQL, allowlist identifiers, and enforce authorization.
- **"`properties` automatically makes all fields required."** `required` is needed separately.
- **"`required` automatically forbids `null`."** Type constraints or separate semantic policies are needed.
- **"`type: integer` suffices for all numbers."** Range, precision, and business domain must still be checked.
- **"`maxLength` is a UTF-8 byte limit."** String length and transport byte size have different semantics.
- **"`pattern` automatically full-matches."** Regexes typically use search semantics; IDs require a full-string policy.
- **"`format: email` is always enforced by every validator."** Appropriate assertion/plugin/configuration is required.
- **"`default` is automatically inserted into the JSON instance."** Defaults are metadata/annotations unless a tool actively mutates the instance.
- **"`readOnly`/`writeOnly` is authorization."** They do not replace service and runtime permission checks.
- **"`additionalProperties: false` always sees fields inside `allOf`."** Keyword scope is limited; check `unevaluatedProperties` in the right dialect.
- **"`uniqueItems` guarantees no duplicate SKUs in business terms."** It compares JSON values, not business keys.
- **"`oneOf` means only one field."** `oneOf` requires exactly one **subschema** to match, not a field count.
- **"Schema validators automatically block JSON duplicate keys."** Once the parser overwrites them, duplicate info is usually lost.
- **"Adding `$ref` automatically fetches external URLs."** Depends on loader/provider; remote refs require explicit policy.
- **"Unknown fields should be auto-deleted for convenience."** Auto-removal can mask client bugs and alter request semantics.
- **"Signed JSON can skip schema validation."** Authenticity does not prove the publisher is authorized to command every operation.
- **"Schema-validated data is safe for HTML/regex/URL/files."** Each sink has its own syntax and permission rules.
- **"Strict schema alone prevents DoS."** Parsing, reference resolution, regexes, and request volume still need quotas.
- **"Data from DB/queue is always trusted."** If users ever wrote the field, re-parsing it later must still treat it as external data.
- **"Passing unit tests on the validator means the production endpoint is safe."** You must test bytes, middleware, service ACLs, backend sinks, and concurrency.

## 21. Implementation and code review checklist: JSON schema validation

1. Are all JSON inputs from HTTP, webhooks, queues, databases, files, or third parties clearly identified?
2. Does the API bound **raw body bytes, decompressed bytes, content type, and request rate** before parsing?
3. Does the JSON decoder enforce policies for invalid UTF-8, duplicate keys, nonstandard numbers, and numeric precision?
4. Does every command request have a **server-approved** schema rather than a client-supplied one?
5. Does the schema declare the proper `$schema`/dialect and is it supported by the actual runtime validator?
6. Do root/child objects have appropriate `type`, `required`, `properties`, `additionalProperties`, or `unevaluatedProperties`?
7. Do lists enforce `minItems`/`maxItems`, and do nested objects enforce field/size limits and business-key uniqueness?
8. Do strings specify `minLength`/`maxLength`, charset/normalization policy, and regexes reviewed against bypass/ReDoS?
9. Do numbers enforce exact type, range, precision/safe integer, and avoid unsafe floating point for money?
10. Do enums/discriminators permit only approved actions, and are all `oneOf`/`if/then/else` branches tested?
11. Are `format`, `contentEncoding`, `default`, `readOnly`, and `writeOnly` understood accurately rather than treated as automatic defenses?
12. Are `$ref` and schema registries controlled for source, version, remote loading, redirects, and quotas?
13. Does the validator **reject** unknown fields/type mismatches instead of silently coercing/removing them outside the contract?
14. Are request DTOs mapped explicitly to avoid mass assignment into entities/config/privileged state?
15. Are ID/tenant/owner/role/price/status checked for **permissions and semantics** in the service after schema validation?
16. Do SQL/NoSQL, regex, shell, file, URL, and HTML resolvers apply defenses specific to the **sink context**?
17. Are byte/depth/node/regex/compile/CPU/time/concurrency limits enforced across parse–validate–execute?
18. Do errors/logs mask secrets, cap error counts, and retain sufficient audit metadata?
19. When adding fields or changing schema versions, are there regression tests for client compatibility and permissions?
20. Do tests cover duplicate keys, null/missing, unknown fields, arrays, enums, Unicode, numeric boundaries, conditional branches, remote refs, and malformed bytes?
21. Do integration tests call the **actual HTTP endpoint** and verify no DB writes/file/network side effects occur on rejected requests?
22. If multiple languages/tools share a schema, are cross-validator tests run to catch pattern, format, and number semantic differences?

**Core principle:** **a JSON request must pass syntax, schema, business logic, and access control before causing side effects**. Use a **JSON Schema with an explicit dialect, narrow structure, resource limits, and strictly configured validator**; reject out-of-contract fields/types and test parser consistency. Never treat the schema as the sole barrier: all validated values must still be **parameterized, encoded, or handled via safe APIs at the final sink**, and every action requires **authorization** grounded in trusted server state.
