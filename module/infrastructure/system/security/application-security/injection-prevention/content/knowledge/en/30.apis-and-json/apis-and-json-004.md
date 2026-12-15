# Nested object validation: validating nested JSON down to every field and trust boundary

> **Chapter:** APIs and JSON  
> **Lesson:** Nested object validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. Coverage spans SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defenses.

## Learning objectives

After this lesson, readers will be able to:

1. Distinguish **JSON syntax parsing** from **schema validation**, **business validation**, and **authorization** of a nested object graph.
2. Identify untrusted sources and sinks handling nested JSON: ORM updates, NoSQL filters, SQL queries, template rendering, URLs, emails, and internal tools.
3. Validate **data types, required fields, nullable values, unknown properties, ranges, lengths, collections, and nested arrays** at **every level**, including every element inside an array.
4. Use **JSON Schema**, DTOs/typed models, and structured validators rather than checking only root fields and passing the full object down to the database.
5. Understand common JSON Schema pitfalls including `additionalProperties`, `unevaluatedProperties`, `oneOf`, `allOf`, `$ref`, `format`, conditional schemas, and recursive references.
6. Avoid **mass assignment**, **prototype pollution**, **NoSQL operator injection**, and **nested IDOR/BOLA** when requests contain nested objects.
7. Apply examples in **Python/Pydantic v2/FastAPI**, **Node.js/Ajv**, **Java/Jackson/Jakarta Bean Validation**, and **Go encoding/json**.
8. Enforce body byte limits, parser depth, array sizes, total nodes, and CPU/memory caps **before or during parsing** where needed.
9. Write unit/integration/property-based tests covering wrong types, extra keys, invalid elements, authorization failures, and serialization/parser mismatches.

## 1. What is nested object validation?

An API receiving JSON data may encounter objects inside objects, arrays containing objects, or multi-level combinations:

```json
{
  "orderId": "O-2026-0042",
  "shipping": {
    "recipient": "Nguyen An",
    "address": {
      "city": "Ho Chi Minh",
      "country": "VN"
    }
  },
  "items": [
    {"sku": "BOOK-001", "quantity": 2},
    {"sku": "PEN-002", "quantity": 1}
  ]
}
```

**Nested object validation** is the process of confirming that the **entire data tree** obeys permitted structures, types, and rules at every position—not merely checking that `orderId`, `shipping`, and `items` exist.

For example:

- `shipping` must be an object, not a string or array.
- `shipping.address.city` must be a string within limits.
- Each `items[i]` must be an object with solely accepted fields.
- `quantity` must be an integer within the business range.
- `items[i].priceOverride` must not be chosen by the client.
- `shipping.address.internalRoute` must likewise be disallowed.
- Each `sku`/resource ID must be verified for permissions and existence, **not merely syntax**.

JSON that **parses validly** can still be an **invalid request in schema or permissions**.

## 2. Structure and trust: different levels of verification

| Level | Question | Example |
|---|---|---|
| **Transport** | Is the body too big, compressed, or wrong content type? | `Content-Type: application/json`, max bytes |
| **Parser** | Are the bytes syntactically valid JSON? | Braces, quotes, numbers |
| **Shape/schema** | Do objects and inner fields match types, required rules, and bounds? | `items` is an array of `LineItem` |
| **Semantic/business** | Are values sensible under business rules? | Quantity does not exceed stock/limit |
| **Authorization** | Is the caller allowed to modify that resource/field? | Does `shipping.addressId` belong to the account? |
| **Sink safety** | Which interpreter receives the post-validation data? | DB binding, HTML encoding, URL policy |
| **Resource budget** | Are parsing/validation/writes bounded? | Depth, nodes, items, CPU, writes |

You cannot replace all of these with a single `isValidJson()` function.

**Schema validation confirms shape, not authorization.** A properly formatted `userId` or `tenantId` can still point to someone else's resource.

**A successful parse also does not make values safe to pass into SQL, shell, template, or NoSQL queries.** Every downstream sink must separate data from its own syntax.

## 3. Threat model: source → parser → nested sinks

```text
HTTP JSON / webhook / message queue / DB record
                      |
                      v
        Body-size, content-type, parser
                      |
                      v
            Root object validation
                      |
               +------+------+
               |             |
               v             v
         Nested objects   Arrays of objects
               |             |
               +------+------+
                      |
                      v
       Unknown-key rejection + typed DTO
                      |
                      v
        Business rules + authorization
                      |
          +-----------+------------+
          |           |            |
          v           v            v
      SQL/ORM       NoSQL query   HTML/template
      updates       DSL/operators rendering
          |           |            |
          +-----------+------------+
                      |
                      v
                Side effects
```

**Sources** can include request bodies, multipart metadata, webhooks, stored database/queue payloads, or AI tool outputs. **Sinks** include:

- ORM `create`/`update` passed raw objects directly.
- MongoDB/NoSQL filters or update documents.
- JSON-to-SQL mappings.
- Template/HTML output.
- Commands/CLI arguments.
- HTTP headers/redirect URLs.
- Object storage paths and filenames.
- Background jobs, notifications, and external integrations.

**The very same nested field** may be harmless when rendered as text, yet dangerous when used as a SQL column name, NoSQL operator, or server-side property.

## 4. A classic mistake: validating only the root

Example to review:

```javascript
function acceptOrder(input) {
  if (!input || typeof input !== "object") {
    throw new Error("Invalid order");
  }

  if (!input.orderId || !input.items) {
    throw new Error("Missing fields");
  }

  return database.orders.create({ data: input });
}
```

Flaws:

1. `typeof [] === "object"` and `typeof null === "object"` in JavaScript.
2. `items` could be a string, object, or array holding wrong-typed data.
3. No limit on element count or nesting depth.
4. Unknown fields are not rejected, including high-privilege fields.
5. Callers can send `totalPrice`, `status`, or `tenantId` if the ORM maps them.
6. No verification of the resource/tenant referenced by `orderId`.
7. No error normalization or cap on DB operations.
8. No distinction between integer numbers and strings.
9. Potential prototype pollution during merge steps before the ORM, depending on code.

You need a **DTO/data allowlist** and **intentional field mapping**, rather than checking the root and spreading `input` into a model.

## 5. Sample contract: an order-creation request

Use the following model throughout this lesson:

```json
{
  "clientOrderRef": "web-0042",
  "shipping": {
    "recipient": "Nguyen An",
    "address": {
      "street": "12 Duong Hoa",
      "city": "Ho Chi Minh",
      "country": "VN"
    }
  },
  "items": [
    {
      "productId": "P-001",
      "quantity": 2,
      "options": {
        "giftWrap": false,
        "note": "Morning delivery"
      }
    }
  ]
}
```

Illustrative rules:

- Root may contain only `clientOrderRef`, `shipping`, and `items`.
- `shipping` and `shipping.address` are required objects.
- `street`, `city` are bounded, non-empty strings.
- `country` is an enum such as `VN`, `SG` per service scope.
- `items` holds 1–50 objects; **every element** must satisfy the schema.
- `productId` is an ID, never a NoSQL filter.
- `quantity` is an integer from 1 to 100.
- `options`, if present, contains only boolean `giftWrap` and string `note` up to 200 chars.
- `totalPrice`, `orderStatus`, `ownerId`, `tenantId`, and `discountOverride` are **server-owned** fields the client must not send.
- The server looks up products, prices, stock, and product-ID permissions **from trusted sources**, not from JSON.

These constraints are **business examples**, not a universal standard for every API.

## 6. When JSON parses cleanly yet types are wrong

All of these requests can be valid JSON:

```json
{"shipping": "12 Street", "items": []}
```

```json
{"shipping": [], "items": {}}
```

```json
{"shipping": null, "items": [null]}
```

```json
{"shipping": {"address": {"city": 42}}, "items": [{"quantity": "2"}]}
```

Never:

- Coerce `"2"` into an integer when the contract requires a **true JSON integer number** and strict checking.
- Accept `null` merely because the property exists.
- Treat `{}` and `[]` as logically "equivalent".
- Accept `true` as the number `1` in Python because `bool` subclasses `int`.
- Accept `items` as an object with `"0"`/`"1"` keys in place of an array.
- Treat whitespace trimming or Unicode normalization as a security fix for wrong types.

Coercion policies must be **explicit** and consistent across gateway, service, and database. For high-security APIs, **strict type checking** generally minimizes ambiguity.

## 7. Required, optional, missing, and explicit null

A nested field has at least four important states:

1. **Missing:** property does not appear.
2. **Present/null:** property appears with JSON `null`.
3. **Present/empty:** `""`, `[]`, or `{}`.
4. **Present/value:** properly typed value.

For example:

```json
{"shipping": {"address": {}}}
```

differs from:

```json
{"shipping": {"address": null}}
```

In PATCH APIs, this distinction matters even more:

- Missing may mean **do not update**.
- Null may mean **clear value**, if business logic permits.
- Empty string may be invalid input or a valid value.
- Empty array may mean **delete all items**, causing major side effects.
- A server-owned field must never be updated just because the request contains a property with that name.

Avoid expressions like `input.shipping?.address || defaultAddress` if they accidentally collapse missing/null/empty/malformed into one path and hide errors.

## 8. How "deep" is enough validation?

If data is 5 levels deep, validate down to **every leaf capable of affecting business logic**:

```text
root
  |
  +-- shipping
  |      |
  |      +-- address
  |             |
  |             +-- city
  |             +-- country
  |
  +-- items[]
         |
         +-- productId
         +-- quantity
         +-- options
                |
                +-- giftWrap
                +-- note
```

A complete schema specifies:

- Allowed property names on each object.
- Required fields on each object.
- Scalar types, ranges, lengths, enums/patterns.
- Array item schemas and min/max items.
- Optionality/nullability.
- Cross-field constraints when present.
- Resource/auth semantics for references.
- Complexity/resource ceilings across all parse paths.

This is often called **deep validation** or **recursive validation**, though you do not necessarily have to write manual recursive code; schema libraries can traverse the tree.

**Never call `Object.keys(root)` and conclude the entire subtree has been validated.**

## 9. Allowlist properties at every level

An unauthorized request example:

```json
{
  "clientOrderRef": "web-0042",
  "shipping": {
    "recipient": "Nguyen An",
    "address": {
      "city": "Ho Chi Minh",
      "country": "VN",
      "internalRoute": "priority"
    }
  },
  "items": [
    {
      "productId": "P-001",
      "quantity": 2,
      "unitPrice": 0
    }
  ]
}
```

Even though the root has only the three valid fields, `shipping.address.internalRoute` and `items[0].unitPrice` are **nested unknown properties**.

If policy requires a closed structure, reject at every level instead of putting only:

```json
{
  "type": "object",
  "additionalProperties": false
}
```

at the root. Root rules **do not automatically propagate** to nested object schemas.

**An API can accidentally mass-assign a field deep inside a nested object even when the root is properly validated.**

## 10. JSON Schema: a declarative contract language

**JSON Schema** describes JSON structures using keywords such as:

- `type`, `properties`, `required`.
- `additionalProperties`, `unevaluatedProperties`.
- `items`, `prefixItems`, `minItems`, `maxItems`, `uniqueItems`.
- `minLength`, `maxLength`, `pattern`, `enum`, `const`.
- `minimum`, `maximum`, `multipleOf`.
- `$defs`, `$ref`.
- `oneOf`, `anyOf`, `allOf`, `if`/`then`/`else`.
- `format` when the validator is configured to assert formats.

Keywords must be understood per the actual **dialect/draft** and validator/version. This lesson illustrates **JSON Schema draft 2020-12** for nested reference structures.

Do not use JSON Schema to accept arbitrary user-defined schemas at runtime without policy controls, because **schemas themselves can exhaust validator resources** or reference unauthorized resources.

## 11. Complete JSON Schema: the root and definitions

Example schema for the order contract:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/orders/create-v1",
  "type": "object",
  "properties": {
    "clientOrderRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "shipping": {
      "$ref": "#/$defs/shipping"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {"$ref": "#/$defs/lineItem"}
    }
  },
  "required": ["clientOrderRef", "shipping", "items"],
  "additionalProperties": false,
  "$defs": {
    "shipping": {
      "type": "object",
      "properties": {
        "recipient": {"type": "string", "minLength": 1, "maxLength": 100},
        "address": {"$ref": "#/$defs/address"}
      },
      "required": ["recipient", "address"],
      "additionalProperties": false
    },
    "address": {
      "type": "object",
      "properties": {
        "street": {"type": "string", "minLength": 1, "maxLength": 160},
        "city": {"type": "string", "minLength": 1, "maxLength": 80},
        "country": {"type": "string", "enum": ["VN", "SG"]}
      },
      "required": ["street", "city", "country"],
      "additionalProperties": false
    },
    "lineItem": {
      "type": "object",
      "properties": {
        "productId": {"type": "string", "minLength": 1, "maxLength": 64},
        "quantity": {"type": "integer", "minimum": 1, "maximum": 100},
        "options": {"$ref": "#/$defs/itemOptions"}
      },
      "required": ["productId", "quantity"],
      "additionalProperties": false
    },
    "itemOptions": {
      "type": "object",
      "properties": {
        "giftWrap": {"type": "boolean"},
        "note": {"type": "string", "maxLength": 200}
      },
      "additionalProperties": false
    }
  }
}
```

Key takeaways:

- `additionalProperties: false` is present at the **root and every nested object**.
- `items` has a dedicated schema for **each element**, not merely checking that it is an array.
- `options` is optional; **if supplied, it must be an object matching the schema**.
- `note` can be an empty string because the schema sets `maxLength` without `minLength`; to forbid empty strings, declare it.
- `productId` checks only **string shape**; verifying the product belongs to a valid catalog and the caller may use it still requires service/database policy.
- `$id` uses the illustrative `example.test` domain and does not require fetching the schema over the network when registered locally.

## 12. Running a schema only helps when the schema is precise

A common mistake is writing:

```json
{
  "type": "object",
  "properties": {
    "shipping": {"type": "object"},
    "items": {"type": "array"}
  }
}
```

This schema allows:

- `shipping` holding arbitrary keys/values.
- `items` holding strings, arrays, numbers, or malformed objects.
- Root missing both properties because `required` is absent.
- Root containing `isAdmin` or `tenantId` because `additionalProperties: false` is absent.
- Unbounded strings and unbounded arrays when length/cardinality limits are missing.

Never equate "using JSON Schema" with "nested fields are validated." **The proof lies in a complete contract and a validator genuinely enforcing that contract.**

## 13. Array item validation: every element needs a schema

Suppose `items` contains:

```json
[
  {"productId": "P-001", "quantity": 2},
  {"productId": "P-002", "quantity": "1"}
]
```

A root schema with `items: {"type":"array"}` will let this pass. With:

```json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 50,
  "items": {"$ref": "#/$defs/lineItem"}
}
```

the validator must check **every element**, catching `items[1].quantity` as a string instead of an integer.

Notes:

- In JSON Schema draft 2020-12, `items` handles typical homogeneous items; `prefixItems` serves positional prefixes with differing schemas.
- If business logic does not permit tuple-like arrays, do not introduce `prefixItems` without reason.
- `minItems`/`maxItems` bound cardinality, not **total request size caps** or CPU quotas.
- For nested arrays, `items` schemas may themselves contain `items`; enforce depth/size policies at each tier.
- Avoid validating only `items[0]` and assuming remaining elements match the first.

## 14. Bounding element counts and overall complexity

An array of at most 50 items is reasonable for the demo order, yet payloads might also contain:

- Nested options per item.
- Tag arrays per item.
- Schemas with recursive `$ref`.
- Very long strings if unbounded.
- A valid payload with many small objects within per-field caps whose total node count is still huge.

Therefore multiple budgets are needed:

```text
max HTTP body bytes
max JSON nesting depth
max total tokens/nodes
max total items per request
max items per collection
max properties per object
max scalar bytes/characters
max business-side effects
max parse/validation time + concurrency
```

**`maxItems` in JSON Schema is typically checked only after the parser has built the JSON tree** if the validator operates on the parsed tree. Body/parser-level limits are still required to stop resource exhaustion **before** schema validation.

## 15. Integer, number, and boolean can be interpreted differently

In JSON:

```json
{
  "quantity": 2,
  "giftWrap": false,
  "ratio": 0.5
}
```

`quantity` must be an integer. Values that may need rejection:

```json
{"quantity": "2"}
```

```json
{"quantity": true}
```

```json
{"quantity": 2.25}
```

Key points:

- JSON Schema `type: "integer"` is a **value-based** integer concept, and how validators represent it can vary by runtime language. For instance, a JSON number `2.0` may satisfy `integer` under the spec because its mathematical value is integral; if the API requires an exact **lexical representation**, enforce that at the parser.
- Python `isinstance(True, int)` returns `True`; in manual validators, use `type(value) is int` to reject booleans.
- JavaScript has a single common number type; check `Number.isInteger` and safe integers where exactness is required.
- Large JSON numbers lose precision in JavaScript; use string IDs or suitable numeric parsers for money and large integers.
- Never silently enable coercion from `"2"` to `2` when strict request validation is intended.

## 16. String length, Unicode, and normalization

For `shipping.address.city` or `options.note`, lengths must be bounded, yet "length" has multiple meanings:

- **UTF-8 byte length** on the wire.
- Unicode code points.
- UTF-16 code units in JavaScript `string.length`.
- Grapheme clusters perceived by users as "one character".
- Character count after Unicode normalization.

JSON Schema `minLength`/`maxLength` specify string length per the specification's Unicode rules; verify your actual library against non-BMP characters.

For example, `"🇻🇳"` counts differently across bytes/code points/graphemes.

Defenses:

1. Cap raw body bytes before parsing.
2. Validate scalar lengths per schema and runtime.
3. If business logic needs NFC normalization, apply the **same representation** during uniqueness checks and usage.
4. For usernames/identifiers, use narrower alphabets/grammars than for cities/display names.
5. Do not apply ASCII-only regexes to Unicode addresses if the product genuinely supports Vietnamese.
6. Never treat Unicode normalization as a defense against SQL/HTML/NoSQL injection; sinks still need their own structure/encoding.

## 17. Unknown keys: reject, strip, or ignore?

Three common policies exist:

| Policy | Behavior | Trade-offs |
|---|---|---|
| **Reject unknown** | Error if any property is outside the schema | Easy to audit; catches client typos early |
| **Strip/remove unknown** | Delete unapproved properties | Can be convenient, requires understanding mutation and mismatch |
| **Ignore unknown** | Keep present, code ignores them | Backward-compatible, dangerous if the object is forwarded |

For state-mutating endpoints or privileged actions, **rejecting unknown properties at every level** is usually easiest to defend.

If choosing strip for compatibility, ensure **only the verified and canonicalized object copy is used**, with nothing accessing the raw object afterward. Validators may mutate input depending on options; tests must clarify before/after state.

**Never simply ignore unknown keys and accidentally forward `req.body` to an ORM/NoSQL call later.**

## 18. Mass assignment in nested objects

**Mass assignment** happens when an application automatically binds multiple request fields onto an entity/domain object, including fields the caller has no permission to change.

Example:

```javascript
// Anti-pattern: spreading nested input straight into persisted object.
await db.user.update({
  where: { id: userId },
  data: {
    ...req.body.profile
  }
});
```

If `profile` carries an unauthorized `isVerified` or `creditLimit` field, the bug does not stem from syntax injection—it is a **field-level authorization** failure.

Better design:

```javascript
const validated = validateProfileInput(req.body.profile);

await db.user.update({
  where: { id: authorizedUserId },
  data: {
    displayName: validated.displayName,
    locale: validated.locale
  }
});
```

**Copy only permitted fields from the validated DTO**, never spreading whole nested user input into entities.

Similarly when using Java bean copying, Python `**data`, C# object mapping, or NoSQL `$set`, enforce a field allowlist per **action** (create/update/admin) and role.

## 19. Nested authorization: valid ID format is not enough

Nested JSON can carry resource references:

```json
{
  "orderId": "O-42",
  "items": [
    {"productId": "P-100", "quantity": 1}
  ],
  "shipping": {
    "addressId": "ADDR-900"
  }
}
```

The validator may confirm `ADDR-900` matches a string pattern. Yet:

- Does the address belong to the caller's **account/tenant**?
- Is the user permitted to ship to that address?
- Is the product sold in that tenant/region?
- Is the caller permitted to modify that order?
- Could a nested `ownerId` be altered unintentionally?
- Do the referenced object IDs actually exist and remain active?

These are **Broken Object Level Authorization (BOLA/IDOR)** or **field/property-level authorization** issues depending on the case.

The schema verifies **shape** only. Afterward, the service must **query resources scoped by principal/tenant**, rather than looking up by global ID and implicitly granting access.

## 20. Proper ordering when handling nested requests

```text
Authenticate request
        |
        v
Bounded body reader + JSON parser
        |
        v
Validate entire nested schema
        |
        v
Normalize to trusted typed DTO
        |
        v
Authorize action + nested resource IDs
        |
        v
Read server-owned fields (price/status/tenant)
        |
        v
Business invariants and work quotas
        |
        v
Transactional persistence / side effects
```

Details of ordering may vary to save cost or prevent enumeration, yet these minimum invariants must hold:

- Zero side effects before authorization.
- Never use raw objects as DB commands/update documents.
- Never trust client-sent `tenantId` or `role` when server-determined.
- Never read or return data for unauthorized resources.
- Never use validation errors to leak valid resource IDs.
- Use transactions/idempotency for multi-item updates.

**A validated DTO is not an authorized DTO.** Both steps must be carried out distinctly.

## 21. Prototype pollution: JSON.parse and merging are two separate stages

In JavaScript, property names like:

```text
__proto__
prototype
constructor
```

can participate in **prototype pollution** when input enters unsafe merge/deep-assign functions or path setters.

Key distinctions:

- `JSON.parse('{"__proto__":{...}}')` by itself normally creates an **own property** named `__proto__`; it does not automatically replace `Object.prototype` across the process.
- Risk usually appears **later**, when app/library code passes these keys through deep merges, path setters, or prototype-chain updates.
- A root schema with `additionalProperties: false` does not protect a nested map if the nested schema accepts arbitrary keys.
- Some serializers/normalizers traverse the prototype chain on property lookups instead of checking **own properties**.

Defenses:

1. Use typed schemas and **allowed property names** at every level.
2. Never deep-merge raw request objects into privileged configurations/defaults.
3. If arbitrary dictionary keys are needed, use `Map` or null-prototype objects with key policies and vetted libraries.
4. Never read fields via the prototype chain when schemas expect own properties.
5. Patch dependencies with merge/path-setter vulnerabilities; test on actual deployed versions.
6. Never assume banning one keyword is enough if the architecture still accepts arbitrary paths.

## 22. NoSQL operator injection hidden in nested filters

A search API may accept:

```json
{
  "filter": {
    "price": {
      "min": 100,
      "max": 500
    }
  }
}
```

If the application passes `req.body.filter` straight into a MongoDB query, a caller can substitute an **off-policy operator structure** (keys starting with `$` or query-engine syntax):

```javascript
// Anti-pattern:
const products = await collection
  .find(req.body.filter)
  .toArray();
```

Better design: clients send a **data DSL/DTO**:

```json
{
  "filter": {
    "minPrice": 100,
    "maxPrice": 500
  }
}
```

After nested schema validation, the server builds the filter with **code-owned operators**:

```javascript
const filter = {
  price: {
    $gte: validated.filter.minPrice,
    $lte: validated.filter.maxPrice
  }
};
```

`minPrice`/`maxPrice` must be numbers within range; they never become keys or operators.

**"Validating that `filter` is an object" is insufficient.** Every inner key and value must obey the application-defined query DSL grammar.

## 23. SQL, templates, XSS, and prompt injection after nested validation

A field like `items[0].options.note` can flow into multiple interpreters:

```text
JSON note (untrusted string)
    |
    +--> SQL parameter      -> use bind/prepared statement
    |
    +--> HTML text          -> context-aware HTML encoding
    |
    +--> PDF/HTML template  -> fixed template source, data binding
    |
    +--> shell argument     -> no shell joining; argv + operand policy
    |
    +--> URL / redirect     -> URL parse, origin/route allowlist
    |
    +--> LLM tool prompt    -> mark untrusted content,
                               never grant tool authority from note
```

A schema confirming `note` is a string up to 200 characters **does not strip special syntax** for subsequent parsers. The system must preserve **data/control separation** at every sink.

For instance, a string containing markup should not be globally forbidden if users legitimately need that text; instead, **encode it properly where displayed**. Conversely, fields acting as identifiers or query operators must obey narrower grammars.

## 24. JSON Schema $ref and $defs: reuse without dropping bounds

`$defs` defines reusable subschemas; `$ref` references a schema. Example:

```json
{
  "$defs": {
    "address": {
      "type": "object",
      "properties": {
        "city": {"type": "string"}
      },
      "required": ["city"],
      "additionalProperties": false
    }
  },
  "type": "object",
  "properties": {
    "billing": {"$ref": "#/$defs/address"},
    "shipping": {"$ref": "#/$defs/address"}
  },
  "additionalProperties": false
}
```

Benefits:

- Avoids forgetting validation on one of two nested objects.
- Keeps contracts consistent across endpoints and fields.
- Simplifies schema versioning.

Caveats:

- A `$ref` can point to a schema lacking proper bounds.
- Recursive `$ref` can allow unbounded depth unless business schemas cap depth.
- Remote reference resolution needs explicit policy: never let users instruct the validator to fetch arbitrary URLs (SSRF/resource risk).
- Verify validator dialect/version, caching, and offline bundling.
- Keep trusted schemas in code/packages or integrity-checked registries.

**Schema reuse improves consistency; it does not automatically ensure bounded parsing or authorization.**

## 25. additionalProperties with allOf/oneOf: scope traps

A schema using composition:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      }
    },
    {
      "type": "object",
      "properties": {
        "name": {"type": "string"}
      }
    }
  ]
}
```

Placing `additionalProperties: false` **in the wrong scope** while assuming all properties from every `allOf` subschema are jointly visible can cause the validator to reject valid fields or miss enforcement. `additionalProperties` sees only properties defined/recognized under the rules of the scope where it sits, rather than simply "merging all branches".

With **JSON Schema 2019-09/2020-12**, `unevaluatedProperties: false` supports a "no unevaluated properties" policy across composition; use a validator supporting exact annotation/evaluation semantics and write regression tests.

Conceptual example:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {"id": {"type": "string"}},
      "required": ["id"]
    },
    {
      "type": "object",
      "properties": {"name": {"type": "string"}},
      "required": ["name"]
    }
  ],
  "unevaluatedProperties": false
}
```

**Do not mechanically replace `additionalProperties` with `unevaluatedProperties` everywhere.** For simple object schemas, `additionalProperties: false` is clearer; for composition, understand the dialect and run tests.

## 26. oneOf/anyOf and discriminating nested object variants

An API might accept two delivery methods:

```json
{"shipping": {"kind": "home", "address": {"city": "Hanoi"}}}
```

or:

```json
{"shipping": {"kind": "pickup", "pickupPointId": "PICK-42"}}
```

You can use `oneOf` with a `const` discriminator:

```json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "kind": {"const": "home"},
        "address": {"$ref": "#/$defs/address"}
      },
      "required": ["kind", "address"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "kind": {"const": "pickup"},
        "pickupPointId": {"type": "string", "minLength": 1}
      },
      "required": ["kind", "pickupPointId"],
      "additionalProperties": false
    }
  ]
}
```

Distinctions:

- `oneOf`: exactly **one** branch must validate.
- `anyOf`: **at least one** branch validates.
- `allOf`: all branches must validate.

Overlapping branches create validation ambiguity, cost from testing multiple branches, or unexpected acceptance when discriminator/unknown-field policies are missing. Using an explicit `kind` enum/const lets downstream code pick the variant **based on validated data**.

## 27. Conditional fields: if/then/else and dependencies

A nested object may have rules such as:

- `kind=home` → requires `address`.
- `kind=pickup` → requires `pickupPointId`.
- `giftWrap=true` → `giftMessage` may be required.
- `country=VN` → postal code format follows VN policy if required by the product.

JSON Schema offers `if`/`then`/`else`, `dependentRequired`, and related keywords. Still, **avoid giant condition trees that are hard to audit**.

Example:

```json
{
  "type": "object",
  "properties": {
    "giftWrap": {"type": "boolean"},
    "giftMessage": {"type": "string", "maxLength": 200}
  },
  "if": {
    "properties": {"giftWrap": {"const": true}},
    "required": ["giftWrap"]
  },
  "then": {
    "required": ["giftMessage"]
  },
  "additionalProperties": false
}
```

Here `required` inside `if` is critical: if `giftWrap` is absent, having only `properties` can validate vacuously and trigger `then` unexpectedly.

**Cross-field business rules** must be tested when fields are missing/null/false; schema conditional keywords should never replace authorization.

## 28. format, pattern, and the limits of schema validation

A nested field may be an email, URL, timestamp, UUID, or product code. JSON Schema defines `format`, yet **how it is enforced depends on validator and configuration**; in some modes, `format` is merely an annotation.

Example:

```json
{
  "type": "object",
  "properties": {
    "contactEmail": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    }
  },
  "additionalProperties": false
}
```

Do not conclude emails are validated unless the validator has the appropriate **format assertion/plugin** enabled. Likewise:

- `format: "uri"` does not check whether the URL targets an allowed origin.
- `format: "date-time"` does not establish timezone/business-time semantics.
- A regex `pattern` missing anchors may only **substring-match**, differing from full-string matching.
- Regex pattern checks can suffer **ReDoS** in backtracking engines with ambiguous constructs.
- Valid email format does not prove the mailbox exists or belongs to the user.
- Valid UUID syntax does not prove the resource exists or is authorized.

Distinguish **format**, **business policy**, and **authorization**.

## 29. API contracts: create and update do not share permissions

A create endpoint may allow clients to populate all of `shipping.address`, whereas an update endpoint might allow changing only `recipient` or `city`.

Reusing a single broad DTO across all actions risks:

- Server-owned fields getting modified off-policy.
- Immutable nested IDs getting changed.
- Null/missing semantics being misunderstood.
- Array replacements wiping unintended data.
- Operator-like keys slipping into update maps.

Design **action-specific input models**:

```text
CreateOrderRequest
UpdateShippingAddressRequest
ChangeLineItemQuantityRequest
CancelOrderRequest
```

Each model defines:

1. The exact fields the client is allowed to control.
2. Deep-enough nested schemas.
3. Action-specific business constraints.
4. Authorization on object IDs.
5. Explicit conversion into a domain command.

**Never use an Entity/ORM model or database document schema directly as an API request DTO** when it contains fields clients must not update.

## 30. PATCH: merge, replace, and null semantics

There are several ways to update nested objects:

- **PUT** usually represents replacing a resource per contract.
- **JSON Merge Patch** has specific semantics: `null` typically deletes members, and arrays are replaced wholesale.
- **JSON Patch** expresses `add`/`remove`/`replace`/`move`/`copy`/`test` operations by path.
- A custom PATCH API may differ from both standards.

Risk:

```json
{
  "shipping": {
    "address": {
      "country": null
    }
  }
}
```

If `null` deletes country, is that allowed? If country is simply omitted, is the old value preserved?

Another mistake is accepting dynamic paths:

```json
{"op": "replace", "path": "/ownerId", "value": "other-user"}
```

A valid operation shape **is not enough**: `path` must be allowlisted per role/action, and references must be authorized.

With JSON Patch, never turn arbitrary JSON Pointers into blanket permission to update any property. With Merge Patch, never deep-merge raw objects into database entities unless fields are restricted at every level.

## 31. Python/Pydantic v2: defining strict nested DTOs

An example using Pydantic v2:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class AddressInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    street: str = Field(min_length=1, max_length=160)
    city: str = Field(min_length=1, max_length=80)
    country: Literal["VN", "SG"]

class ShippingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    recipient: str = Field(min_length=1, max_length=100)
    address: AddressInput

class ItemOptionsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    giftWrap: bool = False
    note: str | None = Field(default=None, max_length=200)

class LineItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    productId: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=100)
    options: ItemOptionsInput | None = None

class CreateOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    clientOrderRef: str = Field(min_length=1, max_length=64)
    shipping: ShippingInput
    items: list[LineItemInput] = Field(
        min_length=1,
        max_length=50
    )
```

Benefits:

- Every nested class sets `extra="forbid"`, not just the root.
- `ShippingInput.address` requires an `AddressInput`.
- `items` requires a list of `LineItemInput`, each validated individually.
- `quantity` is range-bounded.
- `options` permits only `giftWrap` and `note`, rejecting nested `unitPrice`/`isAdmin`.
- `strict=True` curtails unintended coercion, though exact Pydantic v2 `model_validate`/`model_validate_json` behavior should still be verified per type.

**Each DTO must be constructed from untrusted data before business code touches those fields.** Type annotations do not validate objects if you call ORM/update with raw inputs.

## 32. Pydantic v2: explicit null vs. missing

In the model above:

```python
options: ItemOptionsInput | None = None
```

means `options` may be **missing or null**. If business logic must reject `null` when the field is present, adjust the schema/model and defaults accordingly.

Similarly:

```python
note: str | None = Field(default=None, max_length=200)
```

allows `note` to be absent or null.

In update APIs, you may need to know **which fields the client actually sent**:

```python
changes = update.model_dump(exclude_unset=True)
```

`exclude_unset=True` includes only fields supplied per model semantics; that differs from `exclude_none=True`, which can strip explicit nulls from updates.

**Never call `model_dump(exclude_unset=True)` and mass-assign all nested properties** if field-level permissions have not been checked. Dumping is a serialization/model-state operation, not authorization.

The methods/semantics above apply to Pydantic v2; never copy them to v1 assuming identical behavior.

## 33. Pydantic: business rules across nested fields

Some rules cannot be expressed solely with types and lengths:

- When `giftWrap=true`, `note` must contain text per product rules.
- `country` governs postal-code validation.
- A product category disallows a specific option.
- An item list must not contain duplicate product IDs.

Pydantic v2 supports `model_validator`:

```python
from pydantic import (
    BaseModel, ConfigDict, Field, model_validator
)

class GiftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    giftWrap: bool = False
    note: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def check_gift_message(self):
        if self.giftWrap and not self.note:
            raise ValueError(
                "Gift note is required when gift wrap is enabled"
            )
        return self
```

**Validate only side-effect-free internal invariants inside model validators.** Database lookups, permission checks, and price calculations do not belong in request-parsing constructors/validators; they belong in a service layer with clear transactions, cancellation, and authorization.

## 34. Pydantic: running validation and handling errors

```python
from pydantic import ValidationError

def parse_order_payload(data: object) -> CreateOrderInput:
    try:
        return CreateOrderInput.model_validate(data)
    except ValidationError as exc:
        # Never put full exc.errors() or raw input
        # into logs/responses if PII may be present.
        raise ValueError("INVALID_ORDER_PAYLOAD") from exc
```

Cases that must be rejected:

```python
bad_order = {
    "clientOrderRef": "web-0042",
    "shipping": {
        "recipient": "Nguyen An",
        "address": {
            "street": "12 Duong Hoa",
            "city": "Ho Chi Minh",
            "country": "VN",
            "internalRoute": "priority"
        }
    },
    "items": [
        {"productId": "P-001", "quantity": "2"}
    ]
}

# extra='forbid' and strict typing must reject this.
try:
    parse_order_payload(bad_order)
except ValueError:
    pass
```

In production, test for **exact error types/codes**. Never catch every exception and treat it as a validation failure: programming bugs, resource exhaustion, and DB failures must be classified separately.

## 35. FastAPI: nested models at the request boundary

FastAPI uses Pydantic models to validate request bodies:

```python
from fastapi import FastAPI, Depends, HTTPException

app = FastAPI()

@app.post("/orders")
async def create_order_api(
    payload: CreateOrderInput,
    principal = Depends(require_authenticated_user),
):
    # require_authenticated_user is an application-defined
    # dependency; example illustrates the boundary only.

    authorized_items = await authorize_products(
        principal=principal,
        product_ids=[x.productId for x in payload.items]
    )

    # Pricing/tenant/ownership are decided by the server.
    order_id = await create_order_transaction(
        principal=principal,
        payload=payload,
        authorized_items=authorized_items
    )

    return {"orderId": order_id}
```

Key points:

- Nested Pydantic models are validated before the handler accesses `payload`.
- `extra="forbid"` must be set on nested classes too.
- FastAPI does not automatically authorize `productId`; dependencies/services must do that.
- The API needs a request body size limit at the edge/server; validation runs **only after the parser reads the body**.
- Do not pass `payload.model_dump()` wholesale into the ORM if non-writable fields exist.
- If the app uses Pydantic aliases/camelCase fields, verify the client's schema/JSON serialization contract.

This is an architectural sketch, not a standalone runnable endpoint: `require_authenticated_user` and services must be implemented in the real application.

## 36. FastAPI: prevent unauthorized models/fields from being updated

Suppose the order entity has fields:

```text
id
ownerId
tenantId
status
totalPrice
shipping
items
createdAt
```

A mistake:

```python
# Anti-pattern if payload is raw or the model is too broad:
await database.update_order(order_id, **payload_dict)
```

Even after `payload_dict` passes shape validation, ensure the model includes only **action-permitted fields** and the persistence layer maps explicitly:

```python
command = {
    "client_order_ref": payload.clientOrderRef,
    "shipping_recipient": payload.shipping.recipient,
    "shipping_city": payload.shipping.address.city
}

# tenant, owner, status, prices come from server/session.
```

For nested arrays, map each item:

```python
line_commands = [
    {"product_id": item.productId, "quantity": item.quantity}
    for item in payload.items
]
```

**Never mistake a valid DTO field for permission to write any column.** Schema validation and field-level authorization must work together.

## 37. JavaScript/Ajv: validating nested JSON Schema

In Node.js, **Ajv** compiles JSON Schemas into validators. Example using the draft 2020-12 schema from Section 11:

```javascript
const Ajv2020 = require("ajv/dist/2020").default;

// "orderSchema" is a constant schema object in source code,
// matching the JSON Schema in section 11.
const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false
});

const validateOrderSchema = ajv.compile(orderSchema);

function validateOrder(body) {
  if (!validateOrderSchema(body)) {
    throw new Error("INVALID_ORDER_PAYLOAD");
  }
  return body;
}
```

Meaning of options:

- `strict: true` enforces Ajv's strict schema compile/validation rules; **it does not auto-enable `additionalProperties: false` at every level**.
- `allErrors: false` avoids collecting extra errors, reducing overhead and PII exposure.
- `coerceTypes: false` prevents silently turning string `"2"` into a number.
- `removeAdditional: false` avoids mutating input by deleting extra keys.
- `useDefaults: false` prevents auto-inserting field defaults from the schema.
- Compile schemas **once at startup**, never compiling arbitrary schemas per request.
- When using `format`, configure the appropriate plugin (e.g., `ajv-formats`); never assume `format` is always asserted.

**Ajv validates JSON data only**; it does not authenticate users, tenants, or resource IDs.

## 38. Node.js: body limits and parser boundaries

Express typically parses JSON request bodies via middleware:

```javascript
const express = require("express");
const app = express();

app.use(express.json({
  limit: "64kb",
  strict: true,
  inflate: false
}));

app.post("/orders", async (req, res) => {
  try {
    const order = validateOrder(req.body);
    // Authorization and domain mapping happen next.
    return res.status(202).json({
      status: "VALIDATED_ONLY"
    });
  } catch {
    return res.status(400).json({
      error: "INVALID_ORDER_PAYLOAD"
    });
  }
});
```

This snippet demonstrates **only the validation stage**, without creating an order. Status `VALIDATED_ONLY` avoids implying that DB writes completed.

Notes:

- `limit` applies at the body parser; reverse proxies and other routes also need limits.
- `inflate:false` rejects compressed bodies in this middleware; if compression is required, cap decompressed output size.
- `JSON.parse` can consume RAM/CPU before Ajv runs. For large payloads or adversarial inputs, use streaming parsers and depth/token budgets.
- Ensure no other route bypasses middleware and calls `JSON.parse` on unbounded raw bytes.
- Never return raw validation errors containing the full request to clients.
- Never pass the raw body as the DB update object after checks, bypassing the normalized DTO/mapping.

## 39. Node.js: building domain commands via field allowlists

Even after `validateOrderSchema(body)` succeeds, construct **a new object with code-chosen keys**:

```javascript
function toCreateOrderCommand(body, principal) {
  const order = validateOrder(body);

  return {
    ownerId: principal.userId,
    tenantId: principal.tenantId,
    clientOrderRef: order.clientOrderRef,
    shipping: {
      recipient: order.shipping.recipient,
      address: {
        street: order.shipping.address.street,
        city: order.shipping.address.city,
        country: order.shipping.address.country
      }
    },
    items: order.items.map(item => ({
      productId: item.productId,
      quantity: item.quantity,
      options: item.options
        ? {
            giftWrap: item.options.giftWrap ?? false,
            note: item.options.note ?? null
          }
        : null
    }))
  };
}
```

What this code **does not do yet**:

- Verify the user is authorized to create orders in the tenant.
- Verify each `productId` belongs to the catalog and is purchasable.
- Look up price/discount/stock on the server.
- Check aggregate item counts across repeated requests.
- Enforce idempotency and transactions.
- Enforce output encoding for text fields.

**Explicit field mapping** reduces mass assignment and prototype-sensitive key copying compared to `...req.body`. Still, authorization and business invariants remain mandatory.

## 40. Ajv and prototype pollution: never deep-merge raw requests

Example to review:

```javascript
// Risky if the merge function has unsafe path/key handling:
const merged = deepMerge(configDefaults, req.body.settings);
```

If `settings` is a user-controlled nested dictionary, certain deep-merge implementations can suffer prototype pollution.

Defenses:

1. Nested schema restricts keys such as `theme`, `language`, `notifications.email`.
2. Reject undeclared keys (including inside nested objects).
3. Never spread/deep-merge raw objects into server configuration.
4. Build a **new config from known fields**.
5. Use `Object.hasOwn()` when checking own properties and avoid trusting inherited keys.
6. If arbitrary key-value storage is required, use `Map` or null-prototype dictionaries with explicit key policies.
7. Test `"__proto__"` markers at **every level**, not just the root.
8. Do not assume `JSON.parse` directly pollutes `Object.prototype`; review the **post-parse steps**.

When testing, use harmless markers and verify **no unintended properties appear**; never modify prototypes on a live production application.

## 41. TypeScript: typings do not replace runtime validation

Example:

```typescript
interface LineItem {
  productId: string;
  quantity: number;
}

interface CreateOrder {
  items: LineItem[];
}

const body = JSON.parse(rawText) as CreateOrder;
```

`as CreateOrder` is purely a **compile-time type assertion**; runtime does not verify that `body.items` is an array or `quantity` is a number.

Design:

- Parse JSON with body-size/parser limits.
- Validate schemas at runtime with Ajv, Zod, Valibot, io-ts, or a suitable library.
- Use `unknown` at input boundaries; narrow types only after validation.
- Derive static types from runtime schemas where possible to prevent drift.
- Never pass `any`/unchecked objects into database updates.
- Perform authorization and business checks after validation.

**TypeScript interfaces do not exist as security boundaries when bytes arrive over the network.**

## 42. Java/Jackson: unknown fields and parser constraints

Java backends often use Jackson to map JSON to DTOs. Two control layers:

1. **Parser-internal:** limit nesting depth, string length, and number length via `StreamReadConstraints` per Jackson version.
2. **DTO mapping:** unknown properties/typing and nested Java Bean Validation.

Configuration example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(24)
            .maxStringLength(4096)
            .maxNumberLength(48)
            .build()
    )
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    true
);
```

Notes:

- `FAIL_ON_UNKNOWN_PROPERTIES` matters for nested POJOs unless annotations/configs override it. For `Map<String,Object>`, arbitrary keys are map data and are not automatically rejected.
- Custom deserializers can bypass expected behaviors; review versions/options.
- Parser constraints do not replace collection `@Size` or field-level validation.
- Never enable polymorphic typing for untrusted type selectors without a type allowlist/threat model.
- In Spring controllers, verify **the actual configured ObjectMapper** is used, rather than merely creating a safe instance in tests.

## 43. Java Jakarta Bean Validation: @Valid for nested objects

Annotations such as `@NotNull`, `@NotBlank`, `@Size`, `@Min`, and `@Max` express constraints. **`@Valid` triggers cascade validation** into nested objects.

Record example:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

record AddressInput(
    @NotBlank @Size(max=160) String street,
    @NotBlank @Size(max=80) String city,
    @NotNull String country
) {}

record ShippingInput(
    @NotBlank @Size(max=100) String recipient,
    @NotNull @Valid AddressInput address
) {}

record LineItemInput(
    @NotBlank @Size(max=64) String productId,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}

record CreateOrderInput(
    @NotBlank @Size(max=64) String clientOrderRef,
    @NotNull @Valid ShippingInput shipping,
    @NotEmpty @Size(max=50)
    List<@NotNull @Valid LineItemInput> items
) {}
```

Understand:

- `@Valid` on `shipping` and list elements ensures validation **cascades** into nested structures.
- `@NotNull` is required when missing/null must fail; `@Size` alone does not necessarily reject null.
- `country` still needs an enum/allowlist; `@NotNull` checks only non-nullity.
- Java `String` has different Unicode/length semantics from JSON Schema; test if strict parity is needed.
- Bean Validation runs **after object mapping**; Jackson parser limits and body limits must come first.
- Without an active Bean Validation provider/middleware, annotations alone do nothing.

## 44. Spring controller: cascade validation and authorization

Spring MVC example using the DTO above:

```java
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public OrderResponse create(
        @Valid @RequestBody CreateOrderInput input
    ) {
        // The service must retrieve principal/tenant from
        // authentication context, never from JSON.
        return service.createAuthorized(input);
    }
}
```

Test that:

- The controller genuinely triggers Bean Validation.
- When `items[3].quantity` is invalid, the handler never reaches persistence.
- Jackson unknown-field policy is active, including on nested classes.
- Spring error handlers never echo raw nested contents or secrets.
- `service.createAuthorized` authorizes the action and every resource ID.
- `@Valid` does not replace price/stock/tenant logic.

**Never use a JPA Entity as `@RequestBody` when clients may update only a subset of fields.** Entities carry associations and server-owned fields that are difficult to guard with annotations alone.

## 45. Go encoding/json: strict nested objects with structs

Go's `encoding/json` provides `DisallowUnknownFields` to reject unknown JSON object keys when decoding into structs.

Example:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type Address struct {
    Street  string `json:"street"`
    City    string `json:"city"`
    Country string `json:"country"`
}

type Shipping struct {
    Recipient string  `json:"recipient"`
    Address   Address `json:"address"`
}

type LineItem struct {
    ProductID string `json:"productId"`
    Quantity  int    `json:"quantity"`
}

type CreateOrder struct {
    ClientOrderRef string     `json:"clientOrderRef"`
    Shipping       Shipping   `json:"shipping"`
    Items          []LineItem `json:"items"`
}

func DecodeOrder(w http.ResponseWriter, r *http.Request) (CreateOrder, error) {
    var out CreateOrder

    r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(&out); err != nil {
        return out, err
    }

    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        return out, errors.New("unexpected trailing JSON")
    }

    // Incomplete on its own: must validate required/ranges/null,
    // nested collections, and authorization.
    return out, nil
}
```

Benefit: structs explicitly enumerate API fields; unknown keys in nested structs are also rejected under this option.

**Limitations to remember:**

- `DisallowUnknownFields` is not complete schema validation.
- A `string` field given null/missing can take a zero value without error; check presence/null per contract.
- `int` has zero value `0` when missing; use validation/`*int` or custom decoding for required semantics.
- Duplicate keys can be accepted silently by the decoder; if policy rejects duplicates, add a dedicated check.
- `map[string]any` allows arbitrary keys and lacks struct unknown-field enforcement.
- Body limits bound raw bytes, not max depth or total node budgets.

## 46. Go: validating semantic fields after Decode

A dedicated validator:

```go
func ValidateOrder(in CreateOrder) error {
    if len(in.ClientOrderRef) == 0 ||
       len(in.ClientOrderRef) > 64 {
        return errors.New("invalid order reference")
    }

    if len(in.Shipping.Recipient) == 0 ||
       len(in.Shipping.Recipient) > 100 ||
       len(in.Shipping.Address.City) == 0 {
        return errors.New("invalid shipping")
    }

    if len(in.Items) == 0 ||
       len(in.Items) > 50 {
        return errors.New("invalid items")
    }

    for _, item := range in.Items {
        if len(item.ProductID) == 0 ||
           len(item.ProductID) > 64 ||
           item.Quantity < 1 ||
           item.Quantity > 100 {
            return errors.New("invalid item")
        }
    }

    return nil
}
```

This demo checks a subset and omits exact country enum/Unicode rules, item uniqueness, options, nested ownership, and distinguishing null from missing.

In Go, options include:

- Struct pointers/`json.RawMessage` or custom `UnmarshalJSON` to distinguish **missing, null, and value**.
- An appropriate schema validator for complex contracts.
- Manual validators for domain constraints, ensuring every nested path is checked.
- Byte caps before the decoder and total work caps in the business layer.

Never equate decoding into a struct with **authorization**.

## 47. Cross-service validation: prevent gateway and backend disagreement

A system may span API gateway, BFF, Service A, queue consumers, and Service B.

```text
Client JSON
    |
    v
Gateway validator (schema v1)
    |
    v
BFF transforms payload
    |
    v
Service (schema v2)
    |
    v
Queue event
    |
    v
Worker (schema v3)
```

Risks:

- The gateway ignores unknown nested keys, while the service consumes them.
- One side coerces `"2"` to `2`, while the other uses raw values.
- Duplicate keys are resolved differently.
- Null/missing/empty objects normalize differently.
- Schema version drift on allowed fields.
- Authorization runs only at the gateway while workers consume payloads from other sources.
- An event validated under v1 is later read by v3 code after a migration.

Design:

1. Share/define **explicit contract versions**.
2. Validate at **each service's trust boundary**, not solely at the gateway.
3. Domain services check authorization from trusted principal/service identities.
4. Align policies for duplicate keys, strict types, unknown properties, and error handling.
5. Never trust older events merely because they reside in a queue.
6. Maintain consumer-driven contract tests and migration/backward-compatibility tests.

## 48. Resource limits for nested validation

Nested objects can exhaust resources in several ways:

- Deeply nested arrays/objects.
- Very wide objects with many keys.
- Arrays with many elements.
- Large strings and numeric literals.
- Recursive schema references.
- `oneOf`/`anyOf` with too many branches.
- Regex `pattern` vulnerable to ReDoS.
- Custom validators calling DB/HTTP inside a loop.
- Logging entire nested error details.

Layers:

| Stage | Protection |
|---|---|
| HTTP/network | Body byte limit, read deadline |
| Decompression | Output byte cap, ratio/CPU policy |
| JSON parser | Max nesting depth/tokens/string size where supported by API |
| Schema validator | Max items/properties, bounded schema recursion and branches |
| Business | Max operations/DB writes, concurrency |
| Worker | CPU/memory budget, cancellation |
| Logging | Bounded error count, redaction |

**`maxItems` after `JSON.parse` can be too late to stop initial allocation**, so body/parser limits must run first. Especially when adversarial inputs may contain very deep nesting, consider streaming parsers.

## 49. JSON Pointer paths and validation errors

Validators often report error locations as:

```text
/items/1/quantity
/shipping/address/city
/items/0/options/giftWrap
```

These are **JSON Pointer-style paths** per RFC 6901, with escape rules for `~` and `/` in key names. Some libraries use dot paths or custom formats.

Error responses should:

- Expose only field paths necessary for the client.
- Use stable error codes such as `INVALID_QUANTITY`.
- Avoid leaking raw values/PII, stack traces, or internal schema paths.
- Bound the number of errors/error fields to avoid response amplification.
- Avoid putting raw nested input into log/metric labels.
- Ensure the error serializer handles HTML/JSON context safely.
- Never pass client-supplied error paths straight into SQL/log/template sinks.

Example:

```json
{
  "error": {
    "code": "INVALID_ORDER_REQUEST",
    "fields": [
      {"path": "/items/1/quantity", "code": "EXPECTED_INTEGER"}
    ]
  }
}
```

**A path in an error response is user guidance, not permission to operate on objects via a JSON Pointer API.**

## 50. Validating nested resources without leaking others' permissions

A request contains a `shipping.addressId` or `items[].productId` outside the tenant.

If the API responds:

```text
Address ID exists but belongs to another user.
```

it discloses the existence of unauthorized resources.

An appropriate policy can:

- Return a generic `INVALID_REFERENCE` or `NOT_FOUND` per threat model.
- Query resources by `id + tenant/account scope` instead of querying globally and revealing the owner.
- Use least-privilege DB/service accounts.
- Avoid logging raw address/product IDs unnecessarily; redact per policy.
- Prevent unbounded database lookups driven by very long arrays.
- Batch/cache multi-ID verification with bounded scope so other tenants are unaffected.

**Nested object validation bounds the count and format of references; authorization decides whether they may be used.**

## 51. Business invariants across items

An order may enforce rules such as:

- No duplicate product IDs.
- Total quantity must not exceed 100.
- Certain options apply only to specific product categories.
- Cannot combine two shipping types.
- Prices come from the server catalog, not the request.
- Currency/pricing units cannot be confused by numeric types.

JavaScript example after schema validation:

```javascript
function validateOrderBusinessShape(order) {
  const ids = new Set();
  let totalQuantity = 0;

  for (const item of order.items) {
    if (ids.has(item.productId)) {
      throw new Error("DUPLICATE_PRODUCT");
    }
    ids.add(item.productId);

    totalQuantity += item.quantity;
    if (totalQuantity > 100) {
      throw new Error("QUANTITY_LIMIT");
    }
  }
}
```

This function performs no DB lookups or order creation; it checks internal constraints and runs in bounded complexity because `items` is already capped.

Next, the service must verify **product availability/ownership**, compute pricing, and commit transactionally. Never let callers choose `totalPrice` or `ownerId` in JSON even if validly typed.

## 52. Unit testing: positive and negative cases

A test suite needs a canonical valid request:

```javascript
const validOrder = {
  clientOrderRef: "web-0042",
  shipping: {
    recipient: "Nguyen An",
    address: {
      street: "12 Duong Hoa",
      city: "Ho Chi Minh",
      country: "VN"
    }
  },
  items: [
    {
      productId: "P-001",
      quantity: 2,
      options: { giftWrap: false, note: "Morning delivery" }
    }
  ]
};
```

With Ajv `validateOrder` (already compiled schema):

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts valid nested payload", () => {
  assert.doesNotThrow(() =>
    validateOrder(structuredClone(validOrder))
  );
});

test("rejects nested extra properties", () => {
  const x = structuredClone(validOrder);
  x.shipping.address.internalRoute = "priority";

  assert.throws(() => validateOrder(x));
});

test("rejects invalid item element", () => {
  const x = structuredClone(validOrder);
  x.items[0].quantity = "2";

  assert.throws(() => validateOrder(x));
});

test("rejects unknown price field", () => {
  const x = structuredClone(validOrder);
  x.items[0].unitPrice = 0;

  assert.throws(() => validateOrder(x));
});
```

This runs on Node versions supporting `structuredClone` with `validateOrder`/schema from earlier sections. Do not treat a test passing on one fixed object as proof that the parser, auth, and ORM mapping are all safe.

## 53. Pydantic pytest: rejecting nested fields and type coercion

With `CreateOrderInput` from Section 31:

```python
from copy import deepcopy
import pytest
from pydantic import ValidationError

VALID = {
    "clientOrderRef": "web-0042",
    "shipping": {
        "recipient": "Nguyen An",
        "address": {
            "street": "12 Duong Hoa",
            "city": "Ho Chi Minh",
            "country": "VN"
        }
    },
    "items": [{
        "productId": "P-001",
        "quantity": 2,
        "options": {"giftWrap": False}
    }]
}

def test_valid_nested_request():
    parsed = CreateOrderInput.model_validate(VALID)
    assert parsed.items[0].quantity == 2

def test_nested_unknown_key_rejected():
    body = deepcopy(VALID)
    body["shipping"]["address"]["internalRoute"] = "x"
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)

def test_wrong_type_rejected():
    body = deepcopy(VALID)
    body["items"][0]["quantity"] = "2"
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)

def test_null_required_object_rejected():
    body = deepcopy(VALID)
    body["shipping"]["address"] = None
    with pytest.raises(ValidationError):
        CreateOrderInput.model_validate(body)
```

Also test `missing`, empty/overlong arrays, true-vs-int, Unicode, nested objects passed as lists, invalid enums, and server-owned properties at multiple levels.

## 54. Property-based tests: generating small trees and finding counterexamples

Property-based testing can generate bounded variations:

- Arrays of 0, 1, 50, 51 items.
- Quantity = 0, 1, 100, 101, boolean, decimal, string, null.
- Nested objects missing/null/array/string.
- Root and every nested object with extra keys.
- Special property names like `__proto__` inside objects.
- Unicode strings near limits.
- Duplicate product IDs.
- Nested `$`-prefixed keys in filter regions.
- Raw-text JSON containing duplicate keys (to test the parser).
- Schema references and discriminator branches.

Key properties:

```text
For every accepted request:
  all nested properties belong to allowed schemas
  every array element satisfies item schema
  no server-owned property comes from client input
  reference authorization is checked before side effects
  total business work remains within budget

For every rejected request:
  no DB write / email / job side effect occurs
  error response does not leak raw values
  no fallback parser or raw-object mapping is used
```

Cap test case count, depth, and bytes. **Never run an unbounded random JSON generator** against shared services, as the test suite itself can cause unintended load.

## 55. Integration test: valid schema but unauthorized nested ID

An endpoint with a complete JSON Schema still needs tests for **authorization and side effects**.

Context:

- User A belongs to tenant T1.
- `ADDR-T1` belongs to T1; `ADDR-T2` belongs to tenant T2.
- The API accepts `shipping.addressId`.
- Both IDs are validly formatted.

Scenario:

```text
Authenticate user A (tenant T1)
        |
        v
POST /orders
  shipping.addressId = ADDR-T2
        |
        v
Nested schema validation: PASS (valid ID string)
        |
        v
Resource authorization: MUST FAIL
        |
        v
No order rows / queue messages / payments
```

An integration test should assert:

1. A well-formatted request referencing an out-of-tenant ID receives the appropriate error, typically `403`/`404` per policy.
2. Zero DB writes.
3. Zero background jobs or emails enqueued.
4. Zero out-of-scope resources read into the response.
5. Requests with valid in-tenant nested IDs succeed properly.
6. Error messages do not disclose owners or sensitive data.
7. Order price and status are backend-computed, not taken from JSON.
8. Batches with multiple IDs never skip authorization merely because the first element is valid.

**Nested object validation is the structural gate; authorization is the permission gate for every referenced resource.**

## 56. Unit and integration tests for duplicate JSON keys

Raw JSON can contain:

```json
{
  "shipping": {
    "address": {
      "country": "VN",
      "country": "SG"
    }
  }
}
```

One parser may pick the **last key**, while another picks the **first key** or rejects it. After parsing, the object may retain only one `country`, and the validator never sees the duplicate.

Therefore:

- If policy requires rejecting duplicates, **detect them inside the parser** or streaming token layer before keys collapse.
- Write tests using raw JSON text, not just in-memory objects, because object literals do not preserve duplicate keys the way wire representations do.
- Test the exact same payload across gateway, BFF, and backend.
- Test duplicate keys at the root, inside nested objects, and inside array elements.
- Never claim "JSON Schema validated it" as proof that duplicate keys are handled properly.
- Verify schema/parser errors turn into lightweight responses without triggering side effects.

A small test fixture suffices to prove **parser discrepancy**; no huge payloads or dangerous data are needed.

## 57. Nested object merging: security bugs after the validator

Suppose a form lets users edit:

```json
{
  "preferences": {
    "language": "vi",
    "notifications": {
      "email": true
    }
  }
}
```

An implementation may validate `preferences` against a schema and then run:

```javascript
// Review carefully when merging into privileged server config:
const nextConfig = deepMerge(
  currentServerConfig,
  requestBody.preferences
);
```

Risks can include:

- The deep-merge library having prototype pollution or unsafe path behaviors.
- Mutation modifying shared/defaults objects.
- `notifications.email` being interpreted with unexpected semantics.
- Keys being defaulted or transformed in the validator while the raw body is still used.
- A server-owned field on a sibling object being overwritten by unbounded merging.
- Nested arrays having merge semantics instead of replace semantics, causing surprises.

Better approach:

```javascript
const preferences = validatePreferences(requestBody.preferences);

const nextPreferences = {
  language: preferences.language,
  notifications: {
    email: preferences.notifications.email
  }
};
```

Create a **new contract-compliant object**, and let the persistence layer update strictly those fields. Use deep merge only on trusted internal data or with fully audited implementations and schemas.

## 58. Testing mutation, coercion, and raw objects

A validator may:

- Reject invalid input.
- Coerce `"2"` to `2`.
- Remove extra keys.
- Insert defaults.
- Trim/normalize strings.
- Map aliases to internal field names.

If the system later reuses the raw object, a **check/use mismatch** occurs:

```text
Raw request
  |
  v
Validator (creates normalized copy)
  |
  +--> Validated copy -> used for permission checks
  |
  +--> Raw original --> ORM update  (WRONG)
```

Safe rules:

1. Define explicitly whether the validator **mutates or returns a copy**.
2. Keep raw input strictly within bounded parsing/telemetry; never use it as a domain command.
3. Pass the **validated result** through all subsequent business steps.
4. Never proceed if any validation errors occur.
5. With coercion, keep request schema, authorization, and DB types consistent.
6. Test that no discrepancies arise after input normalization.
7. Never deep-merge raw objects after a DTO has been created.

**Validating and then ignoring the validation output is nearly equivalent to not validating at all.**

## 59. Schema versioning and backward compatibility

APIs evolve over time:

```text
OrderCreate v1:
  shipping.address.city
OrderCreate v2:
  shipping.address.city
  shipping.address.postalCode (optional)
OrderCreate v3:
  new delivery variants
```

When adding a new field:

- Does `additionalProperties` on the updated nested object need adjustment?
- Will v1 clients be rejected by an overly tight server schema?
- Could a v2 field be **ignored** by an older backend so the user assumes it was saved?
- Is version negotiation needed at the API/route/header level?
- Can older queue consumers read the new event?
- Are schema migrations needed for stored records?
- Did null/missing semantics change?
- Could any user gain unintended write access to the new field?

Deployment practices:

1. Version contracts/schemas deliberately.
2. Write positive/negative tests per version.
3. If accepting unknown fields for compatibility, keep them **isolated** rather than forwarding them into entity updates.
4. Promote a new field to a business capability only after authorization review.
5. Keep OpenAPI/JSON Schema/DTOs synchronized with actual code.
6. Test deserializing older events in background jobs.

**Strict validation should pair with explicit versioning**, rather than disabling unknown-field checks whenever changes happen.

## 60. Case study: privilege escalation via nested profile update

### 60.1. Context

An API lets users update their profile:

```json
{
  "profile": {
    "displayName": "Nguyen An",
    "preferences": {
      "theme": "dark",
      "language": "vi"
    }
  }
}
```

The database entity contains more fields:

```text
UserEntity
  id
  tenantId
  isAdmin
  profile
    displayName
    preferences
      theme
      language
    verified
```

### 60.2. Design flaw

The controller checks only that root `profile` is an object, then invokes the mapper:

```javascript
await userRepository.update(currentUserId, {
  ...req.body.profile
});
```

A request adding nested `profile.verified` or `profile.preferences.securityOverride` can slip into the update if the mapper/ORM supports it. No CRLF, SQL quoting, or template syntax is needed for **mass assignment** to happen.

If deep-merged into configuration objects, **prototype pollution** or unauthorized settings changes may also occur, depending on the implementation.

### 60.3. Alternative design

```text
Authenticate session -> currentUserId, tenantId
                  |
                  v
Strict ProfileUpdate schema
  profile.displayName
  profile.preferences.theme
  profile.preferences.language
  no unknown keys at any level
                  |
                  v
Field-level authorization
                  |
                  v
Explicit update command
  displayName
  theme
  language
                  |
                  v
Database update by currentUserId + tenantId
```

Do not accept `verified`/`isAdmin` in the input model; if a workflow requires changing them, create a separate privileged endpoint/command.

### 60.4. Regression tests

| Case | Expected |
|---|---|
| Valid profile | Updates only permitted fields |
| `profile.verified` present | Reject |
| `profile.preferences.securityOverride` | Reject |
| `profile.preferences` is an array | Reject |
| `theme` wrong enum | Reject |
| `language` is null | Reject if contract is non-nullable |
| `__proto__` in nested object | Reject; prototype unchanged |
| Raw JSON duplicate keys | Reject if required by parser policy |
| Tenant T1 user edits T2 ID | Reject; no DB write |
| Missing profile | Reject |
| Empty profile | Reject or explicit no-op per contract |
| Impact on `isAdmin` | No change |
| Validation error | No events/emails/side effects |

### 60.5. Lesson

**It is not only "does the schema match?", but which data is allowed to become a state-changing operation.** Strict nested validation + explicit field mapping + authorization protect distinct layers, and all three are required.

## 61. Common misconceptions

### "If JSON parsed cleanly, the data is valid"

No. A JSON parser verifies syntax/representation only, not nested types, business rules, or access permissions.

### "Validating the root object is enough"

No. `additionalProperties: false` and `items` schemas must be applied properly to every nested object and array.

### "TypeScript interfaces protect the API"

No. Type assertions do not exist as runtime checks when bytes arrive from the network.

### "Schema libraries automatically verify permissions"

No. A properly formatted product/address ID can still belong to another tenant.

### "additionalProperties: false at the root blocks all unknown keys"

No. It does not automatically apply to nested objects. Composition with `allOf` also has scoping semantics that must be tested separately.

### "Coercion is safe because it's convenient for clients"

Not always. Auto-converting `"2"` to `2` can create cross-service discrepancies or mask malformed data.

### "Rejecting `__proto__` at the root prevents prototype pollution"

No. Nested maps and deep merges/path setters must also be controlled. `JSON.parse` itself is not always where prototypes get polluted.

### "Mapping into a DTO eliminates the need for business authorization"

No. DTOs verify shape, not whether the user is allowed to use each resource ID.

### "If maxItems=50 in JSON Schema, the parser cannot build over 50 objects"

No. Many JSON Schema validators run after the parser; body/parser limits must come beforehand.

### "Ignoring unknown keys is the same as rejecting them"

No. Clients may assume a field was saved, or other code may forward the raw object. Choose an explicit policy and test it.

### "If a JSON Patch path is valid, the operation is allowed"

No. JSON Pointer/patch paths must be allowlisted per action/role, and referenced resources require authorization.

### "Checking the first item is enough for an array"

No. Every element must match the schema/variant contract, including the last element.

### "A regex pattern inside a nested schema won't burn CPU"

No. Backtracking regexes and schema recursion can cause ReDoS or heavy validation costs without bounds.

### "A valid schema means data is safe for HTML/SQL/shell"

No. Data still requires prepared statements, output encoding, argv, and syntax/data separation at each respective sink.

## 62. Codebase review process

1. **Inventory entrypoints:** HTTP POST/PUT/PATCH, GraphQL input objects, WebSocket JSON, webhooks, queues, imports, cache/DB records.
2. **Inventory data models:** JSON Schema, Pydantic, Zod/Ajv, Jackson DTOs, Jakarta Bean Validation, Go structs, custom validators.
3. **Inventory downstream sinks:** ORM updates, NoSQL filters, SQL, templates, redirects, commands, outbound APIs.
4. **Confirm root type** and required/null/missing semantics.
5. **Descend into every nested object**: are type, required, property allowlists, and constraints present?
6. **Descend into every array**: item type/schema, min/max items, null-item handling, duplicate policy.
7. **Inspect variant handling**: `oneOf`/`anyOf`/`allOf`, discriminators, and unevaluated properties.
8. **Inspect coercion/defaults**: does the validator mutate the object, and is the normalized version used?
9. **Verify strict unknown-field policy** in parser/DTOs and at all nested levels.
10. **Check prototype-sensitive keys** around object merges and dynamic property setters.
11. **Check NoSQL operators**: do keys/operators come from code or raw JSON?
12. **Check mass assignment**: do entity updates copy entire nested requests?
13. **Check authorization** for actions, tenants, nested references, and field-level permissions.
14. **Check request budgets**: raw bytes, decompression, parser depth, tokens, item counts, validation CPU.
15. **Check error paths**: no raw nested data leaks, capped error count and response bytes.
16. **Check service boundaries**: gateway/service/worker share contract versions and duplicate-key semantics.
17. **Add tests** for nested invalid types, extra keys, null/missing, arrays, and cross-field invariants.
18. **Add auth/side-effect integration tests** with object IDs from other tenants.
19. **Ensure explicit domain mapping**, never passing raw bodies as DB updates.
20. **Review when upgrading runtimes/schema libraries**, as changes to default coercion or parser limits need regression tests.

**Reading a single line `validate(req.body)` is not enough.** You must check *what is validated, to what depth, how the result is consumed, and which permissions were verified*.

## 63. Nested object validation implementation checklist

- [ ] API accepts only expected content types and enforces byte/decompression limits.
- [ ] JSON parsing does not bypass depth/token limits when workloads require them.
- [ ] Root type and required fields are defined.
- [ ] Missing, null, and empty have explicit semantics.
- [ ] Every nested object has allowed properties, required fields, and type constraints.
- [ ] Unknown properties are rejected or handled consistently at **all levels**.
- [ ] Every array has an item schema enforced for **every element**.
- [ ] Arrays enforce min/max items and aggregate quotas where needed.
- [ ] Strings enforce appropriate length/format/pattern; Unicode semantics are accounted for.
- [ ] Numbers enforce range, integer/coercion policy, and precision policy.
- [ ] Optional/nullable fields are explicitly declared.
- [ ] `allOf`/`oneOf`/`anyOf`/`unevaluatedProperties` are tested on the actual dialect/validator.
- [ ] `$ref`/recursive schemas enforce loader and resource bounds; arbitrary URLs are never fetched.
- [ ] JSON Schema `format` uses an assertion/plugin if business logic relies on it.
- [ ] Regex patterns in validators avoid ReDoS.
- [ ] TypeScript types are not used in place of runtime validation.
- [ ] Python Pydantic strict/extra forbid are applied on every nested class.
- [ ] Node Ajv does not silently coerce/remove keys outside the contract.
- [ ] Java Jakarta Bean Validation uses `@Valid` for nested DTOs and list elements.
- [ ] Jackson parser limits/body limits run before mapping.
- [ ] Go decoders reject unknown fields; required/null are checked explicitly.
- [ ] Parser duplicate-key semantics match policy.
- [ ] Object paths/setters/merges prevent prototype pollution.
- [ ] User-supplied JSON is never used directly as NoSQL filters/operators.
- [ ] Raw requests are never spread/deep-merged into privileged domain entities.
- [ ] Create/update/PATCH have separate schemas and field permissions.
- [ ] JSON Patch paths/operations are allowlisted if supported.
- [ ] DTO → domain command mapping extracts only known fields.
- [ ] Tenant/user/owner come from authentication/server, never input.
- [ ] Nested IDs are authorized, not merely format-validated.
- [ ] Prices, status, privileges, and server-owned data are not taken from raw requests.
- [ ] Cross-field invariants, uniqueness, and business quotas are checked.
- [ ] Schema validation runs before DB writes, events, emails, and external calls.
- [ ] Validation errors are bounded without leaking raw values or stack traces.
- [ ] Unit tests include positive payloads and wrong types/null/missing/extra keys at multiple levels.
- [ ] Unit tests cover the last array element, not only the first.
- [ ] Integration tests check unauthorized references and **zero side effects**.
- [ ] Property-based tests bound depth/bytes/cases.
- [ ] Contract tests ensure gateway/worker/backend consistency on schema changes.
- [ ] Clear versioning governs schemas and DTO migrations.
- [ ] Metrics by validation code/path enforce bounded cardinality and redaction.

## 64. Relationship to other injection classes

Nested object validation is not a universal substitute for all injection defenses; it is **the boundary before data enters other interpreters**.

| Class | Where does nested JSON introduce risk? | Proper defense |
|---|---|---|
| **NoSQL injection** | `filter`/`update` accepting arbitrary nested operators | DSL schema, server-built operator keys |
| **Mass assignment** | Nested request updating unauthorized entity fields | Field allowlist + action-level authorization |
| **Prototype pollution** | Deep merge/path setter from unknown nested keys | Strict keys, safe object handling, library review |
| **SQL injection** | String field concatenated into query | Parameter binding, identifier allowlist |
| **OS command/argument injection** | Nested options turned into shell syntax | Fixed executable/argv, option/operand policy |
| **LDAP/XPath injection** | Nested string used as filter/expression source | Context-specific builder/binding |
| **Template injection/SSTI** | Nested text compiled as template | Trusted template source + data binding |
| **XSS/HTML injection** | Nested display text entering HTML/DOM | Contextual encoding, safe DOM APIs |
| **HTTP/email header injection** | Nested filename/subject entering metadata | Structured header APIs, field grammar |
| **XXE/XML/entity injection** | Nested XML payloads/embedded strings | XML parser hardening, no external resolution |
| **Regex ReDoS** | Pattern validation on nested strings | Simple patterns, bounded input, engine policy |
| **Deserialization DoS** | Deep arrays/objects, long strings | Parser depth/token/byte and CPU quotas |
| **CSV formula injection** | Nested data exported to CSV cells | Formula-safe export policy |
| **Prompt injection** | Nested user content becoming agent instructions | Source separation, tool authorization |
| **BOLA/IDOR** | Nested resource IDs outside tenant | Per-resource authorization, scoped queries |

A schema-valid `shipping.address.city` may still need HTML escaping when rendered. A format-valid `productId` may still belong to another tenant. A syntactically valid JSON `filter` object may still carry operators outside the API contract.

**Unifying principle:** data may only choose values **within approved bounds**, never define query syntax, write authority, or resource access rights.

## 65. Summary

**Nested object validation** means verifying the entire JSON tree against a **pre-defined contract**, from the root down through every nested object, array item, and leaf field. A secure API asks not merely "is the JSON valid?", but also:

1. **Shape:** Are object/array/scalar types, required/null rules, allowed properties, and item constraints enforced at every level?
2. **Resources:** Do parser/validator byte/depth/node/size budgets apply early enough to prevent DoS?
3. **Semantics:** Are cross-field invariants and business constraints verified?
4. **Permissions:** Is every nested resource ID and writable field within the caller's authority?
5. **Sinks:** Post-validation, is data mapped onto known fields, bound into SQL/NoSQL, encoded for HTML, and kept out of template/command syntax?
6. **Tests:** Are invalid nested inputs rejected before any side effects, and verified against production runtimes/frameworks?

The most practical strategy is **bounded parser → strict nested schema/DTO → normalized known-field mapping → business validation → per-resource authorization → transactional side effects**, paired with regression tests for wrong types, null/missing, unknown keys, arrays, duplicate keys, prototype pollution, and nested tenant IDs.

**Nested JSON data is safe when every boundary has an explicit contract and clear access control; the depth of data must never become the depth to which a sender's control can infiltrate the system.**
