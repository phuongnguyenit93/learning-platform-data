# Unknown field rejection: rejecting JSON fields outside the API contract

An API accepting JSON typically describes a request with fields such as **itemCode**, **quantity**, and **shippingAddress**. But what happens if a client sends extra fields like **approved**, **tenantId**, **isAdmin**, or a field not documented in the contract at all? Some frameworks silently ignore unknown fields; some automatically bind them onto objects; others throw an error. This seemingly minor difference directly affects data consistency, the ability to catch malformed requests, and sometimes security boundaries.

**Unknown field rejection** is the policy of **rejecting a request when JSON contains a property not permitted by the schema for that specific endpoint and API version**. It is a form of **positive validation / structural allowlist**: clients may send only declared fields, not every field the application or ORM happens to be capable of handling.

This lesson belongs to the **APIs and JSON** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The topic contributes to injection prevention by keeping untrusted data within a pre-defined structure rather than letting it expand objects, override metadata, or trigger unintended code paths. However, **rejecting unknown fields does not replace authorization, SQL parameterization, NoSQL filter validation, output encoding, or sink-specific defenses**.

> **Principle:** Define the input contract on the server side; reject unknown properties on **every object in the contract**, not just at the root; never merge raw JSON into entities/configs/queries; distinguish disallowed properties from allowed properties with invalid values; and ensure the parser, validator, deserializer, and business logic all see **one consistent data representation**.

All illustrative payloads in this lesson are harmless JSON fixtures intended for unit/integration tests. Never send requests to services outside authorized scope.

## 1. Learning objectives

After this lesson, you will be able to:

- Accurately define **known field**, **unknown field**, **required field**, **optional field**, **nullable field**, **read-only field**, and **extension field**.
- Distinguish **reject**, **ignore**, **strip**, and **store extras** policies for undeclared fields.
- Explain why unknown field rejection helps catch typos, detect schema drift, and shrink the mass assignment surface.
- Design closed schemas for nested objects, arrays, and partial-update requests.
- Use JSON Schema **additionalProperties: false**, **properties**, **patternProperties**, and understand **unevaluatedProperties** in schema compositions.
- Apply strict parsing with Node.js/Ajv, TypeScript/Zod, Python/Pydantic, Java/Jackson, and .NET/System.Text.Json.
- Identify **duplicate JSON keys**, casing/Unicode differences, parser differentials, and prototype pollution risks from object merges.
- Avoid treating schema validation as permission to modify sensitive fields like **role**, **owner**, **tenant**, **approved**, or **price**.
- Design error responses with stable codes, safe field locations, and without reflecting dangerous payloads.
- Manage API version compatibility when adding or deprecating fields.
- Test root/nested/array requests, optional/null fields, duplicates, media types, policy rollout, and downstream injection.

## 2. What is an unknown field?

Suppose an endpoint:

~~~text
POST /v1/orders
Content-Type: application/json
~~~

only accepts:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2
}
~~~

The contract consists of:

| Property | Type | Required | Constraints |
| --- | --- | --- | --- |
| **itemCode** | string | Yes | 1–32 chars, matching item code grammar |
| **quantity** | integer | Yes | 1–100 |
| **note** | string | No | Max 300 chars |

Under this contract:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

has **approved** as an **unknown field**: it is not defined as an allowed property in this request. The endpoint should **reject** the payload if the policy is strict.

### 2.1. Unknown vs. invalid value

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": "two"
}
~~~

Here **quantity** is a **known field**, but has a **wrong-type value**. An appropriate reason code would be **field_type_invalid**, not **unknown_field**.

~~~json
{
  "itemCode": "BOOK-42"
}
~~~

Here **quantity** is a **missing required field**, not unknown.

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "note": null
}
~~~

**note** is still a known field, but whether **null** is accepted is a **nullability** decision, not unknown field rejection. If the contract requires a string when the field is present, **null** must be rejected.

### 2.2. A known field is not automatically writable

A database table might have columns:

~~~text
orderId
itemCode
quantity
unitPrice
createdBy
tenantId
approved
paymentStatus
~~~

Yet the **input contract for POST /orders** includes only itemCode, quantity, and note. The remaining fields **must not be set by the client**, even though they "exist" on the database entity.

The definition of **known** must depend on **endpoint + operation + version + applicable permissions**, not on the property list of an ORM/entity or shared serializer.

### 2.3. Four policies for out-of-schema fields

| Policy | Behavior | Consequence |
| --- | --- | --- |
| **Reject** | Refuse the request | Catches typos, schema drift, and disallowed fields |
| **Ignore** | Continue, silently leaving the field unused | Can mask client bugs/wrong assumptions |
| **Strip** | Remove out-of-schema fields then process | May fit some lenient ingestion, but loses error signals |
| **Store extras** | Keep arbitrary fields in a map/object | Fits controlled extensions, increases attack surface |

**Reject** generally fits sensitive command APIs, data mutations, or permission-controlled operations. **Ignore/strip** may have a place in some telemetry/ingestion pipelines or legacy compatibility, but must be an explicitly documented decision rather than an accidental library default.

## 3. Why does rejecting unknown fields relate to injection?

A request may flow through:

~~~mermaid
flowchart TD
    A["Client JSON bytes<br/>untrusted data"] --> B["Body parser<br/>duplicate, size, depth"]
    B --> C["Schema validator<br/>known fields + strict types"]
    C --> D["Input DTO<br/>only allowed properties"]
    D --> E["Authorization + domain validation"]
    E --> F["Business command<br/>trusted fields composed by server"]
    F --> G["DB / queue / templates / logs"]
    X["Unknown keys, nested extras,<br/>type confusion, prototype keys"] -.-> C
    Y["Uncontrolled raw body<br/>merge / spread"] -.-> E
    Z["Sink-specific<br/>parameterization / encoding"] -.-> G
~~~

Problems arise when the application allows a request property to **cross the data boundary and become control**:

- A **role** property gets assigned onto a user entity;
- A **tenantId** property overrides the authenticated tenant;
- An **approved** property enables a state meant to be set only by internal workflows;
- An arbitrary key is used as a NoSQL query field;
- An object receives special keys and is deep-merged into configuration;
- A key is used as a column name, log field name, filename, or template variable.

Unknown field rejection **reduces the likelihood of accepting out-of-contract structures**, but it cannot fix bugs where a **known field** is misused in context. For instance, **itemCode** must still be bound via SQL parameters and checked for access rights.

### 3.1. Mass assignment / overposting

An anti-pattern:

~~~javascript
// UNSAFE: using raw request object directly as DB write data.
await orderRepository.create(req.body);
~~~

If the entity/ORM has privileged fields, the code may inadvertently accept values outside the API contract.

The right approach:

~~~javascript
// request has already been validated into the endpoint's DTO.
const command = {
  itemCode: validated.itemCode,
  quantity: validated.quantity,
  note: validated.note ?? null,
  tenantId: authContext.tenantId,
  createdBy: authContext.principalId,
  approved: false
};

await orderService.create(command);
~~~

Here **tenantId**, **createdBy**, and **approved** are determined by the server. Never merge **req.body** or **validated** into the root entity if an input DTO could still carry unwanted keys.

### 3.2. Prototype pollution is not the same as mass assignment

In JavaScript, **JSON.parse** can create an own property named **__proto__** as ordinary data. Parsing that JSON string by itself **does not mean prototypes have been altered**.

Risk arises when subsequent code uses **unsafe deep merge**, setters, or libraries that process names like **__proto__**, **constructor**, or **prototype** in ways that affect the prototype chain or configuration logic.

A fixture:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "__proto__": {
    "isAdmin": true
  }
}
~~~

If the API only permits itemCode, quantity, and note, the **__proto__** property must be rejected by the allowlist. However, **a strict schema is only one layer**, not a guarantee that a merge helper elsewhere is safe. Avoid merging raw objects; construct objects from known fields and use patched libraries.

### 3.3. Parser differential

If the validator and business consumer interpret JSON differently, the following can happen:

~~~text
Raw JSON
  -> parser A / validator sees quantity=2
  -> parser B / business uses quantity=999
~~~

One source of discrepancy is **duplicate keys**; others include case sensitivity, Unicode normalization, coercion, and unknown-field handling.

The solution is to parse **once** with an explicitly configured parser, validate the exact representation that will be consumed, and avoid handing raw JSON to a second consumer with a different policy.

## 4. Closing the schema with JSON Schema

JSON Schema is a standard way to describe JSON structures. The example below uses the **2020-12** dialect for an order-creation endpoint:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/create-order-v1.json",
  "title": "CreateOrderRequest",
  "type": "object",
  "properties": {
    "itemCode": {
      "type": "string",
      "pattern": "^[A-Z0-9_-]{1,32}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 300
    }
  },
  "required": ["itemCode", "quantity"],
  "additionalProperties": false
}
~~~

**$id** in the example uses the **example.invalid** domain as an illustrative identifier; applications should bundle trusted schemas rather than fetching schema URLs from requests.

### 4.1. What does additionalProperties: false do?

In an object with declared **properties** and **patternProperties**, **additionalProperties: false** forbids property names not recognized by those same-scope keywords.

With the sample schema, the request:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

is rejected because **approved** is not in the schema's properties set.

Note: **additionalProperties** applies only to the **object schema that contains it**. It **does not automatically propagate down to nested objects**.

### 4.2. Required vs. additionalProperties

- **required:** specifies fields that must be **present**;
- **properties:** specifies rules for described fields;
- **additionalProperties: false:** blocks fields **outside the described set**;
- **type:** checks the JSON type;
- **minimum/maximum/pattern/maxLength:** checks the value domain.

An API needs all of these rules together. Having only **additionalProperties: false** does not force quantity to exist. Having only **required** does not prevent approved from appearing.

### 4.3. Strictness in nested objects

Extended contract:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

The nested object schema needs its own **additionalProperties: false**:

~~~json
{
  "type": "object",
  "properties": {
    "itemCode": { "type": "string" },
    "quantity": { "type": "integer" },
    "shippingAddress": {
      "type": "object",
      "properties": {
        "city": { "type": "string", "maxLength": 100 },
        "postalCode": {
          "type": "string",
          "maxLength": 20
        }
      },
      "required": ["city", "postalCode"],
      "additionalProperties": false
    }
  },
  "required": ["itemCode", "quantity"],
  "additionalProperties": false
}
~~~

A request adding **shippingAddress.adminZone** must be rejected. If the nested schema forgets the strict keyword, the root validator may consider **shippingAddress** a known field and let unknown nested keys pass through.

### 4.4. Arrays with object elements

~~~json
{
  "lines": [
    {"itemCode": "BOOK-42", "quantity": 2},
    {"itemCode": "PEN-01", "quantity": 3, "approved": true}
  ]
}
~~~

If **lines.items** is an object schema, it also needs additionalProperties false:

~~~json
{
  "type": "object",
  "properties": {
    "lines": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "properties": {
          "itemCode": {
            "type": "string",
            "maxLength": 32
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        },
        "required": ["itemCode", "quantity"],
        "additionalProperties": false
      }
    }
  },
  "required": ["lines"],
  "additionalProperties": false
}
~~~

A schema **strict only at the root** does not protect items inside arrays.

### 4.5. Rejecting unknown properties in dynamic maps

Not every object has fixed key names. For instance, an API might allow **labels** from a finite set of names:

~~~json
{
  "labels": {
    "region": "central",
    "source": "partner"
  }
}
~~~

It can be described as:

~~~json
{
  "type": "object",
  "properties": {
    "labels": {
      "type": "object",
      "properties": {
        "region": {"type": "string", "maxLength": 30},
        "source": {"type": "string", "maxLength": 30}
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

If the business genuinely needs dynamic keys, use **patternProperties** with a grammar/limit and forbid keys outside that grammar. Never let arbitrary keys pass directly into server configuration property names or a query DSL.

### 4.6. patternProperties is regex by key name, not automatic authorization

Example:

~~~json
{
  "type": "object",
  "patternProperties": {
    "^x_[a-z0-9_]{1,20}$": {
      "type": "string",
      "maxLength": 80
    }
  },
  "additionalProperties": false,
  "maxProperties": 10
}
~~~

Keys like **x_region** or **x_source** can be accepted, while **approved** is rejected. **patternProperties** uses regular expressions; without ^ and $, a pattern can partially match a key name, so anchor the grammar when full matching is intended.

This creates a controlled **extension bag**, not permission for the client to modify arbitrary server attributes. Extension keys remain data and must not be used as arbitrary class/property paths or SQL column names.

### 4.7. additionalProperties with allOf/oneOf/anyOf

A pitfall: **additionalProperties: false** does not automatically treat properties declared in **another schema inside allOf** as "known" within its scope.

Conceptual example:

~~~json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "itemCode": {"type": "string"}
      }
    },
    {
      "type": "object",
      "properties": {
        "quantity": {"type": "integer"}
      }
    }
  ],
  "additionalProperties": false
}
~~~

The **additionalProperties** keyword at the root does not "read" property declarations inside the two subschemas the way many developers intuitively assume. This pattern can end up rejecting even valid properties because the root did not declare them in the same scope.

With **JSON Schema 2019-09/2020-12**, **unevaluatedProperties: false** can help close the object after valid branches have evaluated properties, provided you understand its semantics and confirm the validator supports the dialect.

Conceptual example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "itemCode": {"type": "string"}
      },
      "required": ["itemCode"]
    },
    {
      "type": "object",
      "properties": {
        "quantity": {"type": "integer"}
      },
      "required": ["quantity"]
    }
  ],
  "unevaluatedProperties": false
}
~~~

Do not mechanically copy **unevaluatedProperties** into a validator running an older draft. Explicitly test cases across multiple branches of **oneOf**/**anyOf** to see which fields are actually evaluated.

### 4.8. JSON Schema is not an authorization schema

A JSON property may **be documented**, yet that does not mean the current caller is authorized to modify it. For example:

- Customers can edit **displayName**, not **role**.
- Partners can create orders, but cannot set **approved**.
- Operators can change ticket **status** along specific transitions.
- A billing worker sets **paid**, not the web client.

Separate schemas can be created per **operation/role** if needed, but final permissions must be enforced by **authorization/business policy**. The schema only constrains request shape.

## 5. Node.js: Ajv and non-mutating JSON Schema validation

**Ajv** is a popular JSON Schema validator in Node.js. For a strict API, configure it to **validate and reject**, without auto-removing or coercing input during validation when the contract does not intend it.

The sample uses the **Ajv 8 API with the 2020-12 dialect**. Dependencies and import APIs must be pinned/tested for your deployed version.

~~~javascript
import Ajv2020 from "ajv/dist/2020.js";

const createOrderSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  properties: {
    itemCode: {
      type: "string",
      pattern: "^[A-Z0-9_-]{1,32}$"
    },
    quantity: {
      type: "integer",
      minimum: 1,
      maximum: 100
    },
    note: {
      type: "string",
      maxLength: 300
    },
    shippingAddress: {
      type: "object",
      properties: {
        city: { type: "string", minLength: 1, maxLength: 100 },
        postalCode: { type: "string", maxLength: 20 }
      },
      required: ["city", "postalCode"],
      additionalProperties: false
    }
  },
  required: ["itemCode", "quantity"],
  additionalProperties: false
};

const ajv = new Ajv2020({
  strict: true,
  allErrors: true,
  removeAdditional: false,
  coerceTypes: false,
  useDefaults: false
});

const validateCreateOrder = ajv.compile(createOrderSchema);

export function validateCreateOrderBody(parsedJson) {
  const valid = validateCreateOrder(parsedJson);

  if (!valid) {
    return {
      ok: false,
      errorCode: "request_schema_invalid"
    };
  }

  // validated data obeys the controlled contract.
  return { ok: true, value: parsedJson };
}
~~~

### 5.1. Key options

| Option | Usage in example | Meaning |
| --- | --- | --- |
| **strict: true** | Enabled | Checks for ambiguous schema/config mistakes at compile time |
| **allErrors: true** | Enabled | Collects multiple validation errors; response/log size must be capped |
| **removeAdditional: false** | Deletion disabled | Does not silently strip unknown fields |
| **coerceTypes: false** | Coercion disabled | String **"2"** does not automatically become integer 2 |
| **useDefaults: false** | Auto defaults disabled | Does not insert data into the request during validation |

Ajv's **strict: true** checks **schema/configuration**, and does not automatically put **additionalProperties: false** on every JSON object. Closure must be declared on each object or enforced via an explicit schema-generation strategy.

### 5.2. Reject instead of silently stripping

A configuration such as:

~~~javascript
const ajv = new Ajv2020({
  removeAdditional: true
});
~~~

can cause the application to **delete unknown fields** during validation, depending on schema/options. When the goal is **unknown field rejection**, this is not the desired behavior: a request containing **approved** could be mutated into a different request before business logic sees it.

For APIs with legacy compatibility requiring stripping, explicitly call that the **strip** policy and test it separately. Do not label it as rejection.

### 5.3. Building a command after validation

~~~javascript
function toCreateOrderCommand(validated, auth) {
  return {
    itemCode: validated.itemCode,
    quantity: validated.quantity,
    note: validated.note ?? null,
    tenantId: auth.tenantId,
    createdBy: auth.principalId,
    approved: false
  };
}

function handleCreateOrder(parsedJson, authContext) {
  const result = validateCreateOrderBody(parsedJson);

  if (!result.ok) {
    return {
      status: 422,
      body: {
        code: "request_schema_invalid",
        message: "Request does not match this endpoint schema"
      }
    };
  }

  // Real authorization is needed before calling service/DB.
  if (!authContext.permissions.includes("order.create")) {
    return {
      status: 403,
      body: { code: "permission_denied" }
    };
  }

  const command = toCreateOrderCommand(
    result.value,
    authContext
  );

  // return orderService.create(command);
  return { status: 201, command };
}
~~~

This illustrates **boundary mapping**, not a complete production HTTP handler. Authentication, schema compilation lifecycle, request byte limits, duplicate key detection, DB transactions, API response formatting, and error logging must be implemented in their respective layers.

### 5.4. Do not let the client choose the validator or schema URL

Do not do this:

~~~javascript
// DO NOT: let raw client input decide the schema resource.
const schema = await fetch(req.body.schemaUrl);
const validate = ajv.compile(schema);
~~~

A client-controlled URL opens an SSRF surface and unbounded schema execution/compilation workload. Validators/schemas must be server-owned and pinned per API version, or retrieved from a controlled allowlist with dedicated limits.

### 5.5. Do not trust unbounded allErrors

If a request contains an object with thousands of unknown fields and **allErrors: true**, the validator may generate huge numbers of errors. Apply:

- Max request bytes;
- Max object keys/array items/depth;
- Limit on number of errors returned;
- Bounded log events;
- Rate/concurrency limits.

**allErrors** helps developer experience in some APIs, but rejected payloads must not become a CPU/response/log amplification tool.

## 6. TypeScript/Zod: strict objects at every level

**Zod** lets you define schemas alongside TypeScript type inference. Depending on version, object-creation APIs may **strip unknown fields** by default; therefore, to require rejection, you must explicitly use strict mode.

The sample below uses **Zod 4** syntax with **z.strictObject**:

~~~typescript
import * as z from "zod";

const ShippingAddress = z.strictObject({
  city: z.string().min(1).max(100),
  postalCode: z.string().max(20)
});

const CreateOrderRequest = z.strictObject({
  itemCode: z.string().regex(/^[A-Z0-9_-]{1,32}$/),
  quantity: z.number().int().min(1).max(100),
  note: z.string().max(300).optional(),
  shippingAddress: ShippingAddress.optional()
});

type CreateOrderRequestDto =
  z.infer<typeof CreateOrderRequest>;

export function parseCreateOrder(input: unknown) {
  const result = CreateOrderRequest.safeParse(input);

  if (!result.success) {
    return {
      ok: false as const,
      reasonCode: "request_schema_invalid"
    };
  }

  return {
    ok: true as const,
    dto: result.data
  };
}
~~~

### 6.1. Strict root and strict nested

The snippet defines **strictObject** for both the root request and shippingAddress. If only the root is strict, nested objects may be handled under a different policy (such as stripping) depending on the schema.

Test:

~~~typescript
const extraAtRoot = {
  itemCode: "BOOK-42",
  quantity: 2,
  approved: true
};

const extraNested = {
  itemCode: "BOOK-42",
  quantity: 2,
  shippingAddress: {
    city: "Da Nang",
    postalCode: "550000",
    approved: true
  }
};

console.assert(
  CreateOrderRequest.safeParse(extraAtRoot).success === false
);
console.assert(
  CreateOrderRequest.safeParse(extraNested).success === false
);
~~~

### 6.2. Do not trust TypeScript static types at runtime

TypeScript:

~~~typescript
type CreateOrderRequestDto = {
  itemCode: string;
  quantity: number;
};
~~~

only checks code **at compile time**. Data arriving from HTTP, queues, files, or JSON.parse is runtime data and is not automatically checked by TypeScript types at runtime.

A cast like:

~~~typescript
// UNSAFE: casting performs no runtime validation.
const dto = rawBody as CreateOrderRequestDto;
~~~

does not reject unknown fields. You need **safeParse/parse or a runtime validator** at ingress.

### 6.3. Parse output vs. raw input

If a schema includes transforms/defaults/coercions, **result.data** may differ from the raw input. Business logic must consume the **validated result.data**, rather than validating one object and still passing **rawBody** downstream.

With the strict schema in the example, data is not altered by default for the declared fields. However, if you add **transform** or **coerce**, review the semantics and test separately.

### 6.4. Evolving schemas across versions

Do not swap strictObject for a loose object just to keep an older client working. Instead:

- Maintain versioned routes/schemas;
- Use explicit extension fields (when needed);
- Maintain a migration plan;
- Track unknown-field metrics to guide rollout;
- Write backward/forward compatibility tests.

## 7. Duplicate JSON keys: undetectable after ordinary JSON.parse

Per JSON syntax, an object can be written in text with **the same member name appearing multiple times**; the JSON standard expects object member names to be unique so implementations behave interoperably. Parsers can handle duplicates differently.

Example fixture:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "quantity": 999
}
~~~

Some parsers keep the **last value**, some keep the **first value**, and some error or expose duplicates. Once a parser builds an object and discards duplicate information, **a schema validator receiving that object cannot recover that the raw JSON originally had two quantity keys**.

### 7.1. This is a parser issue, not just an unknown field issue

Both **quantity** entries are known fields. **additionalProperties: false** does not automatically reject duplicate property names. If a validation layer sees quantity=2 while another consumer sees quantity=999, outcomes can diverge.

### 7.2. Recommended policy

For critical command APIs:

- **Reject duplicate member names at the JSON parsing boundary** when supported by the runtime;
- Do not re-parse the raw body using a second JSON parser with different behavior;
- Do not let the gateway and app interpret duplicates differently when making permission decisions from JSON;
- Test raw JSON duplicate keys, not just already-parsed JS objects;
- Define duplicates accurately by **decoded Unicode string member name**, not just raw escaped bytes;
- Do not confuse duplicate keys with two distinct objects inside an array.

**JavaScript's JSON.parse provides no standard flag to reject duplicate keys.** If that guarantee is required, use a parser supporting duplicate detection during parsing, or a verified streaming/lexical validation step **before data collapses into a JS object**. Do not attempt to detect duplicates by regex-scanning raw JSON.

### 7.3. Same name after escaping

Two JSON keys can look different in raw bytes:

~~~json
{
  "role": "viewer",
  "\u0072ole": "admin"
}
~~~

After JSON escapes are decoded, both are the exact same string member name **role**. A semantically accurate duplicate-aware parser must handle this case.

Do not regex-search raw bytes for **"role"** and conclude there are no duplicates; the parser must understand JSON escaping.

## 8. Casing, Unicode, and field-name canonicalization

JSON object member names are strings; under exact string equality, **role**, **Role**, and **ROLE** are three distinct names. Frameworks can be configured with case-insensitive binding or naming policies.

### 8.1. Case-insensitive mappers create ambiguity if contracts are unclear

Suppose an API declares:

~~~json
{
  "displayName": "Alice"
}
~~~

Client sends:

~~~json
{
  "displayName": "Alice",
  "DisplayName": "Bob"
}
~~~

If validation uses a case-sensitive schema while the mapper binds case-insensitively, an out-of-schema field can affect a valid field.

To avoid parser/mapper differentials:

- Use one consistent field-naming rule;
- If the API is case-sensitive, reject **DisplayName** as unknown;
- Do not re-map to a DTO with an off-policy case-insensitive binder;
- If supporting a legacy case-insensitive contract, detect collisions after canonicalization and reject ambiguous values;
- Test the same key with casing variations.

### 8.2. Unicode normalization

Property names are also Unicode strings. JSON does not require property names to be Unicode-normalized. If a service normalizes field names before binding while the validator does not, names that are equivalent after normalization can cause discrepancies.

Safe approach for an API with fixed ASCII field names:

- Permit only the exact names declared in the schema;
- Do not auto-normalize unknown field names into known fields;
- If canonicalization is applied, run it at a single boundary before validation and reject collisions;
- Never let an unknown field name become an arbitrary DB column name or object property path;
- Do not confuse normalizing **field names** with normalizing **field values**.

### 8.3. Unknown field names in error messages

A property name can contain newlines, control characters, or HTML-like strings. Do not concatenate raw keys into log text:

~~~javascript
// DO NOT with untrusted property names:
logger.warn("Rejected unknown field: " + unknownName);
~~~

Instead log:

~~~json
{
  "eventType": "api.input.rejected",
  "reasonCode": "unknown_field",
  "routeId": "orders.create",
  "fieldCategory": "not_in_schema",
  "unknownFieldCount": 1
}
~~~

If you truly must return the field path to the client, use a **bounded, JSON-escaped representation** in a response with the proper content type; do not interpret it as HTML, insert it into headers, or use it as a log field name. For privacy-sensitive endpoints, consider returning only the reason code without listing keys.

## 9. Validation order: stopping dangerous data before side effects

A request should follow a clear pipeline:

~~~mermaid
flowchart LR
    A["HTTP input bytes"] --> B["Size/content-type limit"]
    B --> C["JSON parser<br/>duplicate policy"]
    C --> D["Strict schema<br/>unknown + types"]
    D --> E["Input DTO"]
    E --> F["Authentication/<br/>authorization"]
    F --> G["Business validation"]
    G --> H["Server command<br/>explicit mapping"]
    H --> I["DB/queue"]
    I --> J["Output encoding"]
    X["Reject + audit reason code<br/>without raw payload"] -.-> D
~~~

**The exact ordering of authentication and parsing** depends on architecture: a gateway may authenticate before body parsing, and some endpoints check auth before parsing data. The critical invariant is **never performing privileged mutations or side effects before input contract, authentication, and appropriate authorization all PASS**.

### 9.1. Content-Type and body shape

If an API expects JSON, specify supported content types, such as **application/json** or an advertised vendor media type. Do not assume:

- A form-urlencoded body is JSON;
- `text/plain` containing JSON is also accepted;
- A JSON array is allowed on an endpoint expecting an object;
- Root **null** or a primitive is a valid object;
- The body parser accepts off-contract comments/trailing commas.

Verify the root type is **object**, rather than merely calling JSON.parse and proceeding.

### 9.2. Resource limits before strict schema validation

A payload with tens of thousands of unknown fields can cause the parser and validator to consume significant CPU, RAM, and response/log bytes. Enforce:

- Request byte budget;
- JSON depth/object-key/array-item limits if needed;
- Parse/validation CPU/time budgets;
- Max validation errors;
- Bounded audit logs;
- Rate/concurrency limits;
- No echoing of raw request bodies in error responses.

### 9.3. Do not validate raw input and then consume a different representation

Anti-pattern:

~~~javascript
const valid = validateCreateOrderBody(req.body);

// Later consumes req.rawBody parsed by another tool.
if (valid.ok) {
  await orderRepository.create(
    anotherParser(req.rawBody)
  );
}
~~~

If the two parsers disagree on duplicates, casing, or numeric handling, security decisions rest on data different from what is actually used. **Validate and consume the exact same controlled DTO.**

### 9.4. Unknown field rejection must not replace authorization

Even a request containing solely known fields can still be unauthorized. For example, an **UpdateUserRequest** with a valid **displayName** where the caller attempts to edit a user in another tenant. Schema validity does not grant permissions.

You must check the authenticated actor, tenant scope, resource ownership, and per-field permissions per business rules.

## 10. Python/Pydantic v2: extra="forbid" and strict data types

In Python, a common way to build input DTOs is **Pydantic**. In Pydantic v2, **ConfigDict(extra="forbid")** requires rejecting extra fields. It must be applied to nested models as well, not only the root model.

~~~python
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationError,
)

class ShippingAddress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: StrictStr = Field(min_length=1, max_length=100)
    postalCode: StrictStr = Field(max_length=20)

class CreateOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    itemCode: StrictStr = Field(
        pattern=r"^[A-Z0-9_-]{1,32}$"
    )
    quantity: StrictInt = Field(ge=1, le=100)
    note: StrictStr = Field(default="", max_length=300)
    shippingAddress: ShippingAddress | None = None

def validate_create_order(parsed_json: object):
    try:
        return CreateOrderRequest.model_validate(parsed_json)
    except ValidationError:
        # Do not reflect raw error input or full JSON body.
        return None
~~~

### 10.1. Why set extra="forbid" on nested models too?

If only the root model is strict while **ShippingAddress** allows extras, the payload:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000",
    "approved": true
  }
}
~~~

may be handled under a different policy on the nested object. **The root knows shippingAddress is a known field**, yet the child structure still needs validation.

### 10.2. StrictInt prevents unintended coercions

Python has interactions between **bool** and **int** because bool is a subclass of int. If the contract genuinely requires a JSON integer, **StrictInt** reduces the risk of accepting booleans or numeric strings as integers under loose coercion.

~~~python
assert validate_create_order({
    "itemCode": "BOOK-42",
    "quantity": "2"
}) is None

assert validate_create_order({
    "itemCode": "BOOK-42",
    "quantity": True
}) is None
~~~

Choosing **strict types** also ensures validator and service see the same values. If business logic has a reason to accept numeric strings from legacy clients, that should be a controlled, explicitly documented conversion rather than happening silently unnoticed.

### 10.3. Nullability must be explicit

In the Python example, **shippingAddress: ShippingAddress | None = None** allows both missing and explicit **null**. This **differs** from the JSON Schema in Section 4 if Section 4 only allows an object when present.

To enforce a contract forbidding explicit null, add validation distinguishing **present** from **absent** fields, or define a different model/policy. Consistency across docs, schemas, and runtime validators must be tested.

Likewise, **note** in the Pydantic sample defaults to an empty string when missing. That is an application choice; do not implicitly treat a defaulted field as data the client actually supplied.

### 10.4. Duplicate keys must be checked before Pydantic

If code runs:

~~~python
import json

raw = b'{"itemCode":"BOOK-42","quantity":2,"quantity":999}'
parsed = json.loads(raw)
~~~

duplicate member names may already have been lost before calling **model_validate**. One parsing-stage check using the Python stdlib:

~~~python
import json

def reject_duplicate_pairs(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON member name")
        result[key] = value

    return result

def reject_nonstandard_number(token):
    raise ValueError("Non-standard JSON number")

def parse_json_strict(raw: bytes, max_bytes: int = 16384):
    if not isinstance(raw, bytes):
        raise ValueError("Expected byte input")

    if len(raw) == 0 or len(raw) > max_bytes:
        raise ValueError("Invalid request size")

    parsed = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonstandard_number,
    )

    if not isinstance(parsed, dict):
        raise ValueError("Root JSON object required")

    return parsed

request_dict = parse_json_strict(
    b'{"itemCode":"BOOK-42","quantity":2}'
)

dto = CreateOrderRequest.model_validate(request_dict)
~~~

**object_pairs_hook** runs for every parsed JSON object, so it detects duplicate keys in nested objects as well. It receives **decoded keys** rather than raw byte fragments, handling duplicates across JSON escaping too.

**Note:** This example focuses on duplicates and size. Python's default JSON decoder still has specific behaviors regarding numbers, recursion, Unicode, and encoding errors. For public or high-risk use cases, you still need depth/key-count/CPU/time limits and schema numeric range policies; do not treat object_pairs_hook as a universal JSON firewall.

### 10.5. Do not call model_dump and merge indiscriminately into entities

Even a validated DTO with valid **note** or **shippingAddress** fields should not be spread directly onto an ORM entity holding privileged fields.

~~~python
# DO NOT if the entity has internal fields:
# entity.__dict__.update(dto.model_dump())

# Better: explicitly assign allowed business fields.
entity.item_code = dto.itemCode
entity.quantity = dto.quantity
entity.note = dto.note

# Server context:
entity.tenant_id = auth_context.tenant_id
entity.created_by = auth_context.principal_id
~~~

Blocking unknown fields is the first line of defense; explicit assignment and authorization are the final line before mutation.

## 11. Java/Jackson: rejecting unknown properties and duplicate keys

In Java, **Jackson ObjectMapper** provides **FAIL_ON_UNKNOWN_PROPERTIES**. Default behavior can vary under framework wrappers (such as framework-supplied configuration), so **set the policy explicitly on the mapper used for requests**.

Example with Jackson 2.x and Java records:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class StrictJsonOrders {
    public record CreateOrderRequest(
        String itemCode,
        Integer quantity,
        String note
    ) {}

    private final ObjectMapper mapper;

    public StrictJsonOrders() {
        mapper = new ObjectMapper();

        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

        mapper.configure(
            JsonParser.Feature.STRICT_DUPLICATE_DETECTION,
            true
        );
    }

    public CreateOrderRequest parse(byte[] jsonBytes)
            throws Exception {
        if (jsonBytes == null || jsonBytes.length == 0
                || jsonBytes.length > 16384) {
            throw new IllegalArgumentException(
                "Invalid JSON size"
            );
        }

        CreateOrderRequest dto = mapper.readValue(
            jsonBytes, CreateOrderRequest.class
        );

        if (dto.itemCode() == null ||
            !dto.itemCode().matches("[A-Z0-9_-]{1,32}")) {
            throw new IllegalArgumentException(
                "Invalid itemCode"
            );
        }

        if (dto.quantity() == null ||
            dto.quantity() < 1 ||
            dto.quantity() > 100) {
            throw new IllegalArgumentException(
                "Invalid quantity"
            );
        }

        if (dto.note() != null &&
            dto.note().length() > 300) {
            throw new IllegalArgumentException(
                "Invalid note"
            );
        }

        return dto;
    }
}
~~~

### 11.1. Two independent policies

- **FAIL_ON_UNKNOWN_PROPERTIES:** handles fields that cannot be bound to the DTO under Jackson deserialization rules.
- **STRICT_DUPLICATE_DETECTION:** detects duplicate field names at the parser layer.

**Neither replaces the other.** An object with repeated `quantity` may contain only known fields yet remain ambiguous.

### 11.2. Jackson mechanisms that create exceptions

Review:

- **@JsonIgnoreProperties(ignoreUnknown=true)** can cause unknown fields to be ignored;
- **@JsonAnySetter** can collect arbitrary unknown fields into a map instead of treating them as unknown;
- Mix-ins/custom deserializers can alter mapping semantics;
- Naming strategies and case-insensitive properties can alter name matching;
- Polymorphic type handling can accept discriminators outside the business contract;
- Null/default/primitive values can obscure missing-field signals;
- A **Map<String,Object>** accepts arbitrary keys by the nature of a map.

Thus, **FAIL_ON_UNKNOWN_PROPERTIES=true does not guarantee a DTO with @JsonAnySetter will reject every unknown field**. Check annotations, DTO types, and actual behavior. If a Map is used for extensible metadata, enforce explicit key/value policies.

### 11.3. Do not use domain entities as request DTOs

~~~java
// DO NOT: entity contains approved, tenantId, paymentStatus...
// OrderEntity entity = mapper.readValue(body, OrderEntity.class);
~~~

Use a dedicated request DTO, then build a domain command using trusted context:

~~~java
public record CreateOrderCommand(
    String itemCode,
    int quantity,
    String tenantId,
    String createdBy
) {}

public CreateOrderCommand toCommand(
    StrictJsonOrders.CreateOrderRequest dto,
    AuthContext auth
) {
    // AuthContext is created by authentication middleware.
    return new CreateOrderCommand(
        dto.itemCode(),
        dto.quantity(),
        auth.tenantId(),
        auth.principalId()
    );
}
~~~

### 11.4. Field presence and coercion

With Java classes/records, a primitive **int** field can receive a zero/default when missing, or the mapper may apply string/number coercions. The example chose **Integer** to detect null/missing and validate range, though extra policy may still be needed to distinguish **missing** from explicit **null**.

For a truly tight contract:

- Use Bean Validation after binding alongside mapper configuration;
- Check coercion policies for your Jackson version;
- Check missing/null/default semantics;
- Test **"quantity": "2"**, **"quantity": true**, and **"quantity": null**;
- If missing vs. null must be distinguished, use constructor/record presence checks, JSON Schema validation, or an appropriate DTO strategy.

**Unknown field rejection is not type strictness.** Both must be configured.

### 11.5. Spring Boot and framework configuration

A framework may provide its own auto-configured ObjectMapper rather than the mapper you instantiated in an example. Therefore:

- Inspect the actual mapper used by the HTTP message converter;
- Enforce unknown-field policy at the right boundary;
- Review global vs. per-endpoint effects;
- Check DTO annotations and custom deserializers;
- Write integration tests hitting the real HTTP endpoint;
- Do not only unit test an ObjectMapper that the framework does not use.

Never claim "Jackson always rejects unknown fields" or "Spring always ignores them" without verifying the deployed configuration/version.

## 12. .NET/System.Text.Json: UnmappedMemberHandling.Disallow

Starting in **.NET 8**, **System.Text.Json** supports **UnmappedMemberHandling.Disallow** to reject JSON properties that do not map onto the .NET type. The policy can be placed on serializer options or via type attributes.

Example:

~~~csharp
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed class CreateOrderDto
{
    [JsonPropertyName("itemCode")]
    public string? ItemCode { get; set; }

    [JsonPropertyName("quantity")]
    public int? Quantity { get; set; }

    [JsonPropertyName("note")]
    public string? Note { get; set; }
}

public static class StrictOrderJson
{
    public static CreateOrderDto Parse(byte[] body)
    {
        if (body is null ||
            body.Length == 0 ||
            body.Length > 16384)
        {
            throw new ArgumentException("Invalid JSON size");
        }

        var options = new JsonSerializerOptions
        {
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow,
            PropertyNameCaseInsensitive = false,
            AllowTrailingCommas = false,
            ReadCommentHandling = JsonCommentHandling.Disallow
        };

        var dto = JsonSerializer.Deserialize<CreateOrderDto>(
            body, options
        );

        if (dto?.ItemCode is null ||
            !System.Text.RegularExpressions.Regex.IsMatch(
                dto.ItemCode, @"\A[A-Z0-9_-]{1,32}\z"
            ))
        {
            throw new ArgumentException("Invalid itemCode");
        }

        if (dto.Quantity is null ||
            dto.Quantity < 1 || dto.Quantity > 100)
        {
            throw new ArgumentException("Invalid quantity");
        }

        if (dto.Note is not null && dto.Note.Length > 300)
        {
            throw new ArgumentException("Invalid note");
        }

        return dto;
    }
}
~~~

### 12.1. Unmapped member is not a duplicate-key validator

JSON containing **quantity** twice can still bind to the same property. **UnmappedMemberHandling.Disallow** only governs unmapped members; it must not be treated as duplicate-member-name detection.

If the API must reject duplicates, add a **duplicate-aware validation** pass per the API/version used before deserialization discards duplicate information. With System.Text.Json, you can write a **Utf8JsonReader-based structural check** tracking property names per object scope, or use a vetted library; avoid unbounded allocations while tracking key sets.

### 12.2. Naming policy and case sensitivity

Check:

- **PropertyNameCaseInsensitive** is set according to policy;
- **JsonPropertyName** matches the API contract;
- **JsonNamingPolicy** does not unexpectedly map an unknown field onto a valid property;
- **JsonExtensionData** does not arbitrarily collect unknown fields when strictness is the goal;
- Nested DTO types are also configured with the strict policy;
- The options used by MVC/minimal APIs match the unit test settings.

If ASP.NET Core binding uses a different options instance, helper code creating a fresh options instance does not prove the real request pipeline rejects unknown fields.

### 12.3. Value validation and authorization remain separate steps

Check **quantity** 1–100, nullability, string lengths, and resource ownership after deserialization. A known field can have an invalid value; a valid field can require permissions the caller lacks.

Do not pass **CreateOrderDto** straight into a database entity via reflection-based property copying. Construct commands from trusted fields.

## 13. Unknown fields in nested arrays, maps, and patch operations

### 13.1. Every object has a contract

An API may accept:

~~~json
{
  "customer": {
    "name": "Alice",
    "contacts": [
      {"type": "email", "value": "alice@example.invalid"}
    ]
  }
}
~~~

Strictness must apply to:

1. Root object;
2. Customer object;
3. Each contact object inside the contacts array.

If the schema is strict only at the root, **customer.role** or **contacts[0].verified** may be ignored or reach the mapper depending on the framework.

### 13.2. Dynamic maps are a contracted exception

A **metadata** map may hold arbitrary names, but that must be an **intentional feature**:

~~~json
{
  "metadata": {
    "x_campaign": "autumn",
    "x_channel": "partner"
  }
}
~~~

Enforce:

- Pattern allowlist for keys;
- Forbid keys with special semantics like object prototype paths when passing through JS merges;
- MaxProperties;
- Max key/value length;
- Limit nested objects or accept only primitive strings;
- Do not use metadata keys as arbitrary DB column names, config keys, or log field names;
- Authorization wherever metadata is consumed;
- Sink-specific output encoding.

**"Putting extras into a metadata map" is not automatically safe if downstream code treats the map as control privileges.**

### 13.3. PATCH differs from POST

**PUT**, **PATCH**, and **POST** carry different semantics depending on the API.

With JSON Merge Patch:

~~~json
{
  "displayName": "Alice"
}
~~~

clients may send a subset of fields. Yet **partial update** does not mean **arbitrary field update**.

With JSON Patch (RFC 6902), payloads contain operations and a **path**:

~~~json
[
  {"op": "replace", "path": "/displayName", "value": "Alice"}
]
~~~

This format requires:

- Allowlist **op** values;
- Allowlist **path**/target fields by operation and permission;
- Validate **value** against the selected field;
- Reject unknown top-level fields in patch operation objects;
- Prevent arbitrary paths from editing **/role**, **/tenantId**, or **/approved**;
- Bound operation count and path depth;
- Check test/copy/move semantics and object state;
- Appropriate atomic transaction or rollback.

**A JSON Patch path is an object navigation language**; checking unknown fields at the body root does not protect path strings.

### 13.4. Read-only and write-only fields

An API response may return **createdAt**, **orderId**, and **status**, yet create/update requests must not be allowed to set them. Do not reuse the same DTO schema for requests and responses simply because both are JSON.

- **Response DTO** may include server-derived fields;
- **Create DTO** contains only creatable input fields;
- **Update DTO** contains only modifiable fields;
- **Admin update DTO** may differ from user update DTO;
- **Internal event DTO** may contain fields that never belong in public APIs.

**readOnly/writeOnly** annotations in OpenAPI carry semantics in documentation/schema contexts; do not rely solely on annotations if the runtime validator does not enforce request/response directionality.

## 14. Unknown field rejection and other injection vectors

### 14.1. SQL injection

JSON schema may allow a string **searchTerm**, but if code does:

~~~javascript
// DO NOT:
const sql = "SELECT * FROM items WHERE name = '" +
  validated.searchTerm + "'";
~~~

a **known field** can still cause SQL injection. Use prepared statements or query builders with bound parameters.

### 14.2. NoSQL injection

If the API accepts a free-form filter object or query DSL:

~~~json
{
  "filter": {
    "status": "active"
  }
}
~~~

**filter** at the root is a known field, yet the nested object could contain unapproved operator keys. Define a filter grammar/typed fields instead of passing raw objects to the database driver.

For example, allow only:

~~~text
status == one of ["active", "inactive"]
pageSize integer 1..100
~~~

and build the query from validated parameters without accepting arbitrary nested query operators.

### 14.3. OS command injection

If a request has a known field **filename**, that does not make it safe to concatenate filename contents into a shell command. Use safe filesystem APIs, path containment, argument arrays, and least privilege.

### 14.4. XSS, template, and HTML injection

A known field **displayName** may contain HTML-like characters. The schema accepts it as a data string, but rendering must apply context-appropriate text encoding/HTML escaping. Never compile user text as template source.

### 14.5. XPath, LDAP, and expression injection

Fields like **directoryQuery**, **searchPath**, or **filterExpression** may be known fields while still carrying privileged syntax for downstream engines. Do not concatenate raw strings into LDAP/XPath/DSL queries; use parameterization, variable binding, or appropriate grammar allowlists.

### 14.6. Prompt injection

A known field **comment** or **documentText** can hold instructions aimed at an AI agent. Unknown field rejection preserves the API shape, **but does not make text inside a known field an authoritative instruction**. When passing to LLMs/tools, keep data and authority separated, restrict tool permissions, and control outputs/side effects.

### 14.7. Log and CSV injection

Do not log entire rejected JSON bodies for debugging if bodies contain tokens, PII, or control chars. When exporting known-field data to spreadsheets, still enforce cell formula policy; unknown field rejection does not protect CSV consumers.

**In summary:** Strict schemas control **structure**, while sink injection defenses control **how values are interpreted**.

## 15. Error responses when an unknown field appears

A strict API should return errors clear enough for developers without reflecting untrusted data in ways that cause information disclosure or injection.

Example response in a system-chosen problem details style:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://example.invalid/problems/request-schema-invalid",
  "title": "Request schema validation failed",
  "status": 422,
  "code": "request_schema_invalid",
  "errors": [
    {
      "code": "unknown_field",
      "path": "/approved"
    }
  ],
  "requestId": "server-generated-request-id"
}
~~~

This is an **illustrative contract**. Not every system must use HTTP 422: **400 Bad Request** is also commonly used for schema-invalid requests; the policy should be consistent across endpoints and documented in API docs. The primary goal is **not silently accepting unknown fields**.

### 15.1. When to use 400 vs. 422?

One viable classification:

| Case | Possible status | Explanation |
| --- | --- | --- |
| Invalid JSON syntax | **400** | Request could not be parsed |
| Forbidden duplicate JSON keys | **400** | JSON representation violates parser policy |
| Root is not an object | **400** or **422** | Depends on how contract classifies body shape |
| Unknown field | **400** or **422** | Schema validation error |
| Known field wrong type/range | **422** or **400** | Type/semantic validation |
| Unauthenticated | **401** | Authentication required, per challenge policy |
| Unauthorized | **403** or appropriate outcome | Authorization |
| Resource state conflict | **409** when appropriate | Business conflict |
| Body exceeds size | **413** | Request entity/content too large |
| Unsupported content type | **415** | Unsupported Media Type |

Never let the client pick the status code from raw JSON body values. Generate responses via **server-defined error mapping**.

### 15.2. Should the unknown field name be returned to the client?

Advantages:

- Developers spot typos quickly;
- Clients see schema/version discrepancies;
- Helps troubleshoot integrations.

Risks:

- Client-chosen keys can contain control characters or HTML-like text;
- Keys can be very long;
- Logs/monitors can be flooded;
- Internal schema/field names may be exposed beyond what the public API needs;
- Returning many errors consumes bandwidth/CPU.

A balanced policy can:

- Return only a **bounded number of paths**;
- Encode properly as JSON strings;
- Never place raw paths into HTTP response headers;
- Never write raw keys into plain-text logs;
- Never place client-supplied paths into HTML templates;
- Optionally return only the **unknown_field** code on sensitive APIs.

### 15.3. JSON Pointer requires proper escaping

In some APIs, errors attach paths using **JSON Pointer**. In JSON Pointer, tokens use **~0** to represent **~** and **~1** to represent **/**.

For example, if the real field name is **a/b**, the corresponding pointer token is **a~1b**. Joining raw keys directly with **/** produces wrong or confusing paths.

An illustrative helper:

~~~javascript
function pointerToken(rawKey) {
  return rawKey
    .replaceAll("~", "~0")
    .replaceAll("/", "~1");
}

function pointerForProperty(rawKey) {
  // Size/field-count bounds are still needed at call sites.
  return "/" + pointerToken(rawKey);
}

console.assert(pointerForProperty("a/b") === "/a~1b");
console.assert(pointerForProperty("a~b") === "/a~0b");
~~~

JSON Pointer escaping **only protects pointer syntax**; it does not stop HTML/XSS/log/SQL injection. If the path goes elsewhere, encode it for that sink.

### 15.4. Do not echo the entire payload

Anti-pattern:

~~~javascript
// DO NOT: response may expose tokens/PII or huge payloads.
return {
  error: "Bad fields",
  receivedBody: req.body
};
~~~

Replace with an error code and bounded field path metadata. For request correlation, use a **server-generated requestId**; never echo Authorization headers or raw request dumps.

### 15.5. Logging rejected fields

A recommended event:

~~~json
{
  "schemaVersion": 1,
  "eventType": "api.request.rejected",
  "routeId": "orders.create",
  "reasonCode": "unknown_field",
  "unknownFieldCount": 1,
  "schemaVersionRef": "create-order-v1",
  "requestId": "server-generated-request-id",
  "outcome": "deny"
}
~~~

If diagnostic fields are needed, enforce PII, size, and output-escaping policies. Never let a raw unknown key become:

- A root-level log event field name;
- An unbounded-cardinality metric label;
- A log eventType or severity;
- SQL/SIEM query text;
- A filename or object key.

### 15.6. Validation errors must also be bounded

A request with 50,000 unknown properties should not produce 50,000 response errors or log events. Instead:

- Limit body size;
- Limit object keys/depth;
- Stop or cap error collection;
- Return a **request_schema_invalid** summary;
- Record a bounded **unknownFieldCount**;
- Rate limit callers producing repeated errors;
- Do not label a user an attacker based on a single typo.

## 16. API versioning and compatibility policy

**Strict unknown field rejection** catches contract mismatches, yet it also creates compatibility risks if clients send new fields before servers upgrade. This is a trade-off to design for, not a reason to abandon strictness.

### 16.1. Contract extension example

**v1**:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2
}
~~~

**v2**:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "giftWrap": true
}
~~~

If a strict v1 server receives a v2 request containing **giftWrap**, it rejects it. That is correct per the v1 contract, though it can cause errors when client/server rollouts are out of sync.

### 16.2. Deployment strategies

- Versioned routes/media types or explicit contract negotiation;
- Clients send only fields supported by the server version;
- Servers add fields in a new version with dedicated policies and tests;
- Update OpenAPI/JSON Schema/Pydantic/Jackson DTOs together;
- Use feature flags when needed, ensuring flags never expose unauthorized fields;
- Run compatibility tests across client releases and server versions;
- Maintain deprecation windows and telemetry for older clients.

### 16.3. Observe → warn → reject

If a legacy system currently ignores extras, switching immediately to rejection could break real users. A phased rollout can look like:

1. **Inventory:** Count routes relying on implicit ignore/strip;
2. **Observe:** Record a bounded **unknown_field_total** metric per route/schema version without raw keys;
3. **Investigate:** Distinguish typos, new client fields, legitimate extensions, and privileged fields;
4. **Document:** Publish schemas and error contracts;
5. **Warn:** During transition, responses can warn about deprecated/invalid fields per contract;
6. **Enforce:** Enable strict rejection per endpoint/tenant cohort as appropriate;
7. **Monitor:** Watch 4xx spikes, support tickets, and client versions;
8. **Remove legacy:** Do not leave ignore enabled indefinitely just because migration lacks an owner.

**Never use observe-only mode for fields posing serious mass assignment risks.** On sensitive mutation paths, mitigate immediately via explicit mapping and authorization even while rolling out strict error semantics carefully.

### 16.4. Backward and forward compatibility

- **Backward compatibility:** Old clients still work with new servers under the promised contract.
- **Forward compatibility:** Whether data sent by new clients that old servers do not yet understand is accepted.

Strict rejection is generally **not forward-compatible with unknown new input fields**. Yet in state-mutating command APIs, silently ignoring a field the client expects the server to act on is dangerous: the client may assume **giftWrap=true** took effect when the server actually ignored it.

A clear policy states: **If the server does not understand a client instruction, report an error rather than pretending success**.

### 16.5. JSON responses differ from JSON requests

A client reading a JSON response from the server may need to **tolerate unknown output fields** for display-only extensions. That policy differs from a **server receiving command input**.

Do not generalize that all JSON in every direction must reject all unknown fields. It depends on data direction, permissions, and the semantic contract.

### 16.6. Event schemas and API schemas

An internal event bus may evolve schemas under its own compatibility rules (versioned event types, required fields, unknown-field tolerance) rather than matching public HTTP POST.

However, **an internal event can still originate from an untrusted source** or be sent out of contract by another producer. Enforce producer authentication, schema registries, per-consumer validation, and field ownership; never treat "internal" as automatic authorization.

## 17. Schema drift, observability, and cross-team boundaries

An API contract often lives in many places:

~~~text
OpenAPI
  -> JSON Schema
  -> HTTP validation middleware
  -> Language DTO
  -> Business mapping
  -> Database entity
  -> Client SDK
  -> API tests
~~~

If these layers diverge, unknown field rejection may exist only on paper.

### 17.1. Where is the source of truth?

An architecture can choose:

- Schema as source of truth, generating DTOs/OpenAPI;
- Code-first DTOs generating schemas;
- OpenAPI-first generating validators;
- Cross-client/server contract tests.

What matters is not a specific tool, but:

- One clear **owner**;
- Pinned schemas/versions;
- A real runtime validator;
- No new fields introduced without review;
- Policy tests covering root/nested/array;
- No framework request binder bypassing validation.

### 17.2. Common forms of drift

| Drift | Outcome |
| --- | --- |
| OpenAPI says additionalProperties=false, runtime ignores extras | API fails to enforce contract |
| Root strict, nested DTO loose | Nested unknown fields slip through |
| Tight TypeScript types, no runtime validation | Raw JSON reaches the service |
| Strict unit-test Jackson mapper, loose Spring converter | HTTP endpoint still accepts unknowns |
| Pydantic root forbid, nested model defaults to ignore | Nested extras get swallowed |
| Strict .NET DTO, different minimal API options | Helper test passes, endpoint fails |
| New backend schema, old SDK emits legacy field | 4xx spikes during rollout |
| Request DTO reuses response DTO | Clients can write server-owned fields |
| Parser A and B differ on duplicate policy | Conflicting data |
| Client sends snake_case, server expects camelCase | Unknown fields or silent ignores |

### 17.3. Useful metrics

| Metric | Role |
| --- | --- |
| **api_unknown_field_rejected_total** | Track requests rejected for unknown fields |
| **api_schema_validation_failed_total** | Total schema errors by reason |
| **api_request_body_too_large_total** | Exceeded byte limit |
| **api_json_duplicate_key_rejected_total** | Duplicate member names |
| **api_unsupported_media_type_total** | Wrong Content-Type |
| **api_validation_error_truncated_total** | Returned error list was capped |
| **api_schema_version_usage_total** | Adoption per schema version |
| **api_legacy_unknown_field_total** | Counts during observe-only phase |
| **api_authorization_denied_total** | Distinguish authz denials from schema rejections |
| **api_validation_latency_ms** | Parser/schema overhead |
| **api_validation_cpu_budget_exceeded_total** | Signals of abuse/performance issues |

Metric labels should stay low-cardinality: route template, schema version, reason code, classified client cohort. **Do not use raw unknown keys, emails, URLs, requestId, or raw bodies** as metric labels, as that causes cardinality explosion and data leaks.

### 17.4. Distinguishing client errors from abuse signals

An unknown field may stem from:

- Clients on an older schema;
- SDKs emitting deprecated fields;
- Integration typos;
- Clients probing a new feature;
- Unusual/intentional probing requests.

**A single unknown field does not prove an attack.** Alerting needs correlation, frequency, sensitive actions, authentication context, and corroborating evidence.

### 17.5. Auditing rejections properly

Log codes like **unknown_field**, routeId, schemaVersion, server-generated timestamp, requestId, principal class, or tenant reference per privacy policy.

Do not log entire rejected payloads. If an investigation requires preserving raw bodies, use a separate evidence pipeline with encryption, access controls, retention, and explicit approval.

## 18. Practice: designing a user-update endpoint

Suppose an API has the endpoint:

~~~text
PATCH /v1/users/{userId}/profile
~~~

Users may edit:

~~~json
{
  "displayName": "Alice",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

But must not edit **role**, **tenantId**, **emailVerified**, or **billingStatus**.

### 18.1. An out-of-contract request

~~~json
{
  "displayName": "Alice",
  "role": "admin"
}
~~~

Expected behavior:

- Strict API rejects with reason **unknown_field** or **field_not_writable** per policy;
- Role is not modified;
- ORM.update is not called with the raw request body;
- Audit logs decision/reason without raw payload;
- No excessive internal permission details are leaked.

### 18.2. Separating validation and authorization

A request containing only:

~~~json
{
  "displayName": "Alice"
}
~~~

still requires:

- Authentication;
- Verifying target userId is owned/permitted by caller;
- Rate/quota checks;
- Validating displayName length/characters per use case;
- Concurrent lost-update protection if needed;
- Explicit field assignment;
- Committing the transaction;
- Returning a properly encoded response.

**A valid schema does not equal permission to update any user.**

### 18.3. Using a field allowlist on updates

A PATCH API may accept a dynamic subset of fields:

~~~python
ALLOWED_PROFILE_FIELDS = {"displayName", "timezone"}

def update_profile(validated_data, target_user, auth_context):
    authorize_profile_update(auth_context, target_user)

    for name in validated_data:
        if name not in ALLOWED_PROFILE_FIELDS:
            raise ValueError("Field not writable")

    if "displayName" in validated_data:
        target_user.display_name = validated_data["displayName"]

    if "timezone" in validated_data:
        target_user.timezone = validated_data["timezone"]

    return target_user
~~~

This is an **illustrative example** of a per-field write allowlist; **authorize_profile_update** must be implemented by the application rather than being a Python built-in. DTO/schema validation must run beforehand to check value types/ranges.

### 18.4. Why not use a database column allowlist as the API contract?

Columns like **role** or **tenantId** exist in the database but do not belong in profile patches. Those columns must be changed through separate business actions with dedicated authorization, not a routine profile endpoint.

The set of **valid DB columns** is usually far broader than the set of **client-editable fields**. Never use ORM metadata to auto-expose an API write surface.

## 19. Testing unknown field rejection systematically

Do not just test one JSON payload with **approved** at the root. An implementation might reject root extras yet ignore fields inside arrays, bind case-insensitively, or parse duplicate keys differently.

A good test suite separates:

1. **Parser policy:** raw bytes, duplicate keys, JSON syntax, content type, and size.
2. **Schema policy:** known/unknown, required/optional/null, nested/array, validation combinators.
3. **Mapper policy:** DTOs, coercion, naming strategies, extras handling.
4. **Authorization:** actor/tenant/resource and field-level permissions.
5. **Downstream:** DB mapping, NoSQL filters, logs, reports/HTML, and queues.
6. **Operations:** schema versions, logging privacy, performance, rollout.

### 19.1. Basic test oracle

For a strict create-order API, the oracle is:

~~~text
Input with allowed fields only:
  -> schema PASS
  -> DTO with exactly declared properties
  -> authorization/validation continue

Input with any undeclared property:
  -> schema FAIL
  -> reasonCode = unknown_field or request_schema_invalid
  -> no business mutation
  -> no implicit strip-and-success
  -> no raw payload leak
  -> log/event count bounded
~~~

Valid cases must still pass authorization. Unknown field rejection happens **before the business command**, not as proof that all side effects are permitted.

### 19.2. Use raw JSON to test duplicates

Do not write duplicate fixtures like:

~~~javascript
const body = {
  quantity: 2,
  quantity: 999
};
~~~

because the JavaScript object literal is already collapsed before the test receives data. Send **raw JSON bytes/strings** to the application's real parser:

~~~javascript
const rawJson =
  '{"itemCode":"BOOK-42","quantity":2,"quantity":999}';
~~~

Expect **duplicate member rejection** at the parse boundary when required by policy, not just validation after JSON.parse.

### 19.3. Test unknown fields at multiple depths

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000",
    "adminZone": true
  }
}
~~~

If **adminZone** is outside the shippingAddress schema, the response must reject it. For arrays, a single element containing an extra property must also fail the request if the contract requires strict items.

### 19.4. Test that parser and business logic share one representation

An integration test should traverse:

~~~text
Raw HTTP JSON body
  -> actual middleware/body parser
  -> actual strict validator
  -> request DTO
  -> authorization
  -> service/business command
  -> test DB/queue
  -> audit/response
~~~

When testing real endpoints, assert **no mutation** and **no privileged field update**, not merely an HTTP 4xx status.

## 20. Detailed test matrix

| ID | Category | Fixture/scenario | Expected outcome |
| --- | --- | --- | --- |
| UF-01 | Baseline | Only valid itemCode, quantity | Schema PASS |
| UF-02 | Baseline | Valid optional note included | Schema PASS |
| UF-03 | Root extra | Includes approved=true | Reject unknown |
| UF-04 | Root extra | Includes unknown tenantId | Reject unknown |
| UF-05 | Root extra | Includes isAdmin=true | Reject unknown |
| UF-06 | Root extra | Includes empty property name "" | Reject if undeclared |
| UF-07 | Root extra | Very long key name | Reject, bounded error |
| UF-08 | Root extra | 1000 unknown fields | Reject, no log flood |
| UF-09 | Missing | Missing quantity | Required-field error |
| UF-10 | Missing | Missing itemCode | Required-field error |
| UF-11 | Optional | Omitted note | Valid if optional |
| UF-12 | Null | note=null | Per nullability; sample schema rejects |
| UF-13 | Null | quantity=null | Reject type/required constraint |
| UF-14 | Type | quantity="2" | Reject if no coercion |
| UF-15 | Type | quantity=true | Reject, do not confuse boolean/integer |
| UF-16 | Type | quantity=2.5 | Reject integer |
| UF-17 | Range | quantity=0 | Reject minimum |
| UF-18 | Range | quantity=101 | Reject maximum |
| UF-19 | Type | itemCode is array | Reject |
| UF-20 | String | itemCode over 32 chars | Reject |
| UF-21 | String | itemCode with off-pattern chars | Reject |
| UF-22 | Root type | JSON array at root | Reject if root object required |
| UF-23 | Root type | JSON null at root | Reject |
| UF-24 | Root type | JSON number/string at root | Reject |
| UF-25 | Nested | shippingAddress has adminZone | Reject nested unknown |
| UF-26 | Nested | shippingAddress missing city | Required-field error |
| UF-27 | Nested | shippingAddress is string | Reject type |
| UF-28 | Nested | shippingAddress property with different casing | Reject if case-sensitive |
| UF-29 | Array | One line item has extra approved | Reject nested array item |
| UF-30 | Array | One item missing required field | Reject |
| UF-31 | Array | Array exceeds maxItems | Reject quota |
| UF-32 | Array | Array has null item outside contract | Reject |
| UF-33 | Dynamic map | Key does not match patternProperties | Reject |
| UF-34 | Dynamic map | Key matches pattern but wrong value type | Reject |
| UF-35 | Dynamic map | Exceeds maxProperties | Reject |
| UF-36 | Prototype | JSON key __proto__ at root | Reject unknown |
| UF-37 | Prototype | Key constructor in nested metadata | Reject if outside grammar |
| UF-38 | Prototype | Deep merge raw object | Never use unsafe merge |
| UF-39 | Duplicate | Repeated quantity in raw JSON | Reject per parser policy |
| UF-40 | Duplicate | Same key after \u escape | Reject duplicate |
| UF-41 | Duplicate | Nested object with repeated key | Reject |
| UF-42 | Duplicate | Same key in two distinct array objects | Not treated as global duplicate |
| UF-43 | Case | itemCode + ItemCode | Reject extra/collision |
| UF-44 | Case | ITEMCODE instead of itemCode | Reject if case-sensitive |
| UF-45 | Unicode | Key transformed after normalization | Reject collision |
| UF-46 | JSON syntax | Off-spec JSON comments | Reject per strict parser |
| UF-47 | JSON syntax | Trailing comma | Reject if contract disallows |
| UF-48 | JSON syntax | Malformed raw body | 400, business service not called |
| UF-49 | JSON number | NaN/Infinity per parser extension | Reject outside standard JSON |
| UF-50 | Body size | Exceeds max request bytes | Reject before expensive parse |
| UF-51 | Resource | Deeply nested JSON | Depth/time limit |
| UF-52 | Resource | Many array items | Bounded |
| UF-53 | Resource | allErrors creates too many errors | Error cap, no log flood |
| UF-54 | Content-Type | text/plain sending JSON | 415 or published policy |
| UF-55 | Content-Type | Valid application/json | Correct JSON parser |
| UF-56 | Encoding | Malformed UTF-8 | Reject per encoding policy |
| UF-57 | Ajv | additionalProperties=false at root | Reject root unknown |
| UF-58 | Ajv | Nested schema missing closure | Test catches gap |
| UF-59 | Ajv | Unintended removeAdditional=true | Test catches silent stripping |
| UF-60 | Ajv | Unintended coerceTypes=true | Test catches coercion |
| UF-61 | Ajv | allOf + additionalProperties wrong scope | Test catches contract mismatch |
| UF-62 | JSON Schema | unevaluatedProperties in 2020-12 | Correctly computes evaluated properties |
| UF-63 | Zod | strictObject at root | Reject extra |
| UF-64 | Zod | Non-strict nested object | Test catches strip/ignore |
| UF-65 | TypeScript | Cast raw input as DTO | Must not be treated as runtime validation |
| UF-66 | Pydantic | extra="forbid" at root | Reject unknown |
| UF-67 | Pydantic | Nested model extra="forbid" | Reject nested unknown |
| UF-68 | Pydantic | StrictInt receives true or "2" | Reject |
| UF-69 | Pydantic | object_pairs_hook duplicate keys | Reject before model_validate |
| UF-70 | Jackson | FAIL_ON_UNKNOWN_PROPERTIES true | Reject unmapped |
| UF-71 | Jackson | @JsonAnySetter captures unknowns | Review/reject per policy |
| UF-72 | Jackson | Ignore unknown annotation | Do not accidentally bypass |
| UF-73 | Jackson | STRICT_DUPLICATE_DETECTION | Reject raw duplicates |
| UF-74 | Jackson | Framework ObjectMapper differs from unit mapper | HTTP integration test PASS |
| UF-75 | .NET | UnmappedMemberHandling.Disallow | Reject unknown |
| UF-76 | .NET | JsonExtensionData on DTO | Must not break strict policy |
| UF-77 | .NET | Out-of-contract PropertyNameCaseInsensitive | Do not accept unintended aliases |
| UF-78 | .NET | Raw duplicate keys | Separate duplicate policy |
| UF-79 | Mass assignment | Raw body contains approved | Entity does not change approved |
| UF-80 | Authz | Valid request fields but unauthorized user | 403/deny, no mutation |
| UF-81 | Tenant | Request contains another tenantId | Do not override auth tenant |
| UF-82 | PATCH | Path /role outside allowlist | Reject |
| UF-83 | PATCH | op outside allowed operations | Reject |
| UF-84 | PATCH | Known field but not writable | Reject per field-level auth |
| UF-85 | Versioning | v2 client sends new field to v1 | Strict v1 rejects per contract |
| UF-86 | Versioning | Old client sends deprecated field | Per migration/version policy |
| UF-87 | Logging | Key contains CRLF | Does not break log record framing |
| UF-88 | Logging | Raw input contains credentials | Do not log tokens/passwords |
| UF-89 | Response | Error path contains slash or tilde | Proper JSON Pointer escaping |
| UF-90 | Response | Very long/HTML-like key | Bounded, JSON-encoded, no HTML |
| UF-91 | Metrics | Continuously varying raw field names | Does not cause unbounded cardinality |
| UF-92 | SQL | Known searchTerm contains quote | Query uses parameters |
| UF-93 | NoSQL | Known filter object has unknown operator | Filter grammar rejects |
| UF-94 | HTML | Known displayName contains markup | Encode for HTML sink |
| UF-95 | CSV | Known note starts with = | Spreadsheet cell policy |
| UF-96 | Queue | Validation PASS but queue consumer reads different raw body | Consume same typed representation |
| UF-97 | Security | 1000 unknown requests | Rate limiting/telemetry remains stable |
| UF-98 | Rollout | Observe→reject by route | Measure metrics, preserve sensitive controls |
| UF-99 | Upgrade | Ajv/Zod/Jackson/.NET upgraded | Strictness regression PASS |
| UF-100 | Privacy | Analyst exports validation logs | Appropriate access controls/retention |

### 20.1. Test "unknown at all levels"

Principle pattern:

~~~text
Given strict CreateOrder schema:
  root unknown field -> reject
  shippingAddress unknown field -> reject
  lines[i] unknown field -> reject
  dynamic map unknown key -> reject unless matches explicit grammar
  JSON Patch path outside writable set -> reject
~~~

If an object is intentionally dynamic, it needs its **own contract** rather than implicitly dropping strictness.

### 20.2. Test for "false assurance" when a framework silently strips

A very useful test:

~~~json
{
  "itemCode": "BOOK-42",
  "quantity": 2,
  "approved": true
}
~~~

If the API returns 201 and creates an order as though **approved** did not exist, the active policy is **ignore/strip**, not **unknown field rejection**, even if the entity stays safe via explicit mapping.

That may be a compatibility choice, but the test result must name the policy accurately. If the requirement is rejection, the test must FAIL.

### 20.3. Test business side effects

For any invalid/unknown request:

- Do not create the order;
- Do not flip approved/paid state;
- Do not write resources to another tenant;
- Do not enqueue background jobs;
- Do not update privileged caches/sessions;
- Do not emit fake audit events;
- Do not return a 2xx success.

An error response returned after data has already been written indicates validation/authorization ran **too late**.

### 20.4. Test API contracts per version

A v1 endpoint may reject **giftWrap** as unknown while v2 permits it. Tests must specify the request version and schema. Do not alter the v1 contract just because a v2 SDK launched.

### 20.5. Test non-HTTP data sources too

The same JSON structure can arrive from:

- API gateway;
- Message queue;
- Kafka/event bus;
- Config import;
- Webhook;
- Stored JSON in a database;
- File upload;
- Background task;
- Partner API.

Do not assume "internal" data is exempt from schema validation if the producer may be another system or objects may be stored/transformed before the consumer reads them.

## 21. Common mistakes

### "TypeScript interfaces already define fields, so the API won't accept extras"

False. TypeScript checks statically and does not validate HTTP JSON at runtime. A parser and runtime validator are required.

### "additionalProperties: false at the root makes the entire JSON strict"

No. Nested objects and array item objects have their own schemas. Closure is needed at every level.

### "Schemas only need required"

No. Required ensures fields are present, and does not stop clients from adding role, tenantId, or unknown keys.

### "Ignoring unknown fields means the same thing as rejecting them"

No. Ignore/strip can return 2xx and hide errors. Reject must report an invalid request and perform no action.

### "Validation stripped extras, so it doesn't matter what the client sent"

That is the strip policy. It may be acceptable for some ingestion flows, but it does not satisfy strict rejection and can hide contract mismatches.

### "Knowing which DB columns exist tells us which API fields are writable"

No. Database entities contain many server-managed fields. Public API write allowlists must be narrow per operation and permission.

### "JSON.parse automatically rejects duplicate property names"

There is no such guarantee. Duplicates require policy at the parser boundary; after parsing, that information may already be gone.

### "Ajv strict=true automatically closes every object"

No. Ajv strict mode mainly validates schema/options. You must declare additionalProperties/unevaluatedProperties in the appropriate scopes.

### "An allOf schema with additionalProperties=false at the root understands child properties"

Not always. You must understand keyword scoping; 2020-12 unevaluatedProperties has different semantics and requires validator support.

### "Pydantic root extra=forbid makes nested models strict too"

Not automatically if nested models have a different policy. Configure each model or use a tested base model/convention.

### "With Jackson FAIL_ON_UNKNOWN_PROPERTIES enabled, @JsonAnySetter won't capture extras either"

Do not assume that. A custom setter or any-setter can capture properties so they are not treated as unmapped as intuitively expected. Test the actual DTO.

### ".NET UnmappedMemberHandling.Disallow also rejects duplicate keys"

No. Unknown/unmapped members and duplicate keys are two separate issues requiring separate tests/parser policies.

### "Case/Unicode folding keys to known fields makes APIs friendlier without risk"

Inconsistent canonicalization between validator and mapper can cause collisions. Maintain one clear naming policy and reject ambiguities.

### "A known field is always safe to pass into SQL/HTML/XPath"

No. The schema knows **name/type**, while sinks still require parameterization/encoding and context-specific validation.

### "Schema validation alone is enough, authorization isn't needed"

No. Well-shaped input can still target another tenant's resource or perform an unauthorized action.

### "When clients send new fields, old servers should just ignore them for compatibility"

That can trick clients into thinking the server executed an instruction it actually skipped. Maintain explicit versioning/compatibility policies, especially for command APIs.

### "Returning raw field names in every error/log is harmless"

Field names are client-chosen input and can be long or contain control characters or HTML. Apply bounded encoding, JSON Pointer handling, and privacy policies.

### "An unknown field guarantees an attack is underway"

No. A typo or SDK version skew can also produce unknowns. Monitor trends/correlation rather than labeling a single event an attack.

### "Unit testing validator objects is enough, HTTP integration tests aren't needed"

Frameworks may use different parsers, body binders, or serializer settings. Tests must run through the real endpoint.

### "Once mapped to a DTO, all fields can be merged into the entity"

A DTO may still hold metadata or fields not meant for entity mutation. Use explicit mapping and business authorization.

## 22. Pull request review checklist

- [ ] Identify operation, version, and data direction (request/response/event).
- [ ] Have a JSON input contract and a clear owner/source of truth.
- [ ] Define the unknown-field policy: reject, ignore, strip, or extension map.
- [ ] For sensitive command APIs, unknown fields are rejected rather than silently ignored.
- [ ] A runtime validator is actually invoked, not just TypeScript interfaces.
- [ ] Strictness applies at root, nested objects, arrays, and patch operation objects.
- [ ] additionalProperties/unevaluatedProperties match the JSON Schema draft/scope.
- [ ] required, optional, nullability, default, type, and range all have tests.
- [ ] When using allOf/oneOf/anyOf, field closure behaves correctly.
- [ ] Dynamic metadata maps enforce published grammar/limits.
- [ ] The JSON parser has an explicit duplicate-member-names policy.
- [ ] Raw JSON is not re-parsed by a consumer with differing duplicate/casing semantics.
- [ ] Raw JSON is not regex-scanned to detect duplicate keys manually.
- [ ] Naming/case/Unicode normalization is consistent between validation and binding.
- [ ] Body size, depth, key count, array size, and validation error count are bounded.
- [ ] Content-Type, encoding, and root type are checked.
- [ ] Ajv removeAdditional/coerceTypes/useDefaults match the reject policy.
- [ ] Zod uses strict objects on all nested models that require strictness.
- [ ] Pydantic sets extra=forbid on root and nested models.
- [ ] Jackson FAIL_ON_UNKNOWN_PROPERTIES/duplicate detection are configured on the real HTTP converter.
- [ ] Jackson AnySetter/IgnoreProperties/custom deserializers do not accidentally bypass policy.
- [ ] .NET UnmappedMemberHandling.Disallow is applied to the actual serializer options/DTOs.
- [ ] Extension data annotations and naming policies have been reviewed.
- [ ] Raw request JSON is not used as an ORM entity or config object.
- [ ] Raw objects are not merged into security-sensitive settings.
- [ ] Clients cannot set role, tenantId, approved, paid, createdBy, or server-generated IDs.
- [ ] Create, update, admin, and response DTOs are separated by privilege.
- [ ] Update/PATCH enforce field/path/op allowlists and authorization.
- [ ] Authentication and authorization run before business mutations.
- [ ] SQL/NoSQL/OS/HTML/XPath/template/CSV sinks remain protected per context.
- [ ] Error responses use stable codes and statuses per API contract.
- [ ] Full raw request bodies and secrets are not echoed.
- [ ] Error paths are JSON Pointer escaped and size-bounded when returned to clients.
- [ ] Logging does not use raw unknown keys as event fields or metric labels.
- [ ] Telemetry detects schema drift without cardinality explosion.
- [ ] Strictness rollout has a compatibility/deprecation plan when needed.
- [ ] Unit tests cover raw duplicate JSON, key escapes, and nested extras.
- [ ] Integration tests run through the real HTTP parser, validation, service, and DB.
- [ ] Invalid/unknown requests produce zero business side effects.
- [ ] Strictness regressions PASS after runtime/serializer/framework upgrades.
- [ ] Step 4 readback/status and Step 6 content QA are properly distinguished in the workflow.

## 23. Self-assessment questions

**Question 1.** What is unknown field rejection?

**Answer:** The policy of rejecting JSON when an object contains a property not defined or permitted by the contract of that endpoint and API version.

**Question 2.** How does an unknown field differ from an invalid value?

**Answer:** Unknown means a property name not in the schema; invalid value means a known field with the wrong type or out-of-range value. Both require validation, with different reason codes.

**Question 3.** Does additionalProperties:false at the root close all nested objects?

**Answer:** No. It applies within that object schema's scope; nested object and array item schemas need their own corresponding policy.

**Question 4.** How do required and additionalProperties differ?

**Answer:** Required mandates that fields be present, while additionalProperties governs fields outside the declared set; they address two opposite dimensions.

**Question 5.** Why do ignore and strip not satisfy unknown field rejection?

**Answer:** They continue processing the request instead of failing. Clients may assume an instruction took effect even though the server discarded it.

**Question 6.** Why shouldn't an input DTO reuse the domain entity?

**Answer:** Domain entities often contain internal fields like role, tenantId, approved, and paymentStatus. Separate DTOs reduce overposting and separate client permissions from server authority.

**Question 7.** Does a strict schema replace SQL parameterization?

**Answer:** No. A known string field can still contain quotes or query syntax; sinks must still parameterize/encode accordingly.

**Question 8.** Does Ajv strict:true automatically block all unknown fields?

**Answer:** No. It checks schema/config strictness; additionalProperties/unevaluatedProperties must still be declared in the right places.

**Question 9.** Why avoid enabling removeAdditional when rejection is required?

**Answer:** It can delete unknown fields and continue, allowing out-of-contract requests to succeed after mutation.

**Question 10.** Do TypeScript type assertions validate JSON?

**Answer:** No. They affect only the compiler; a runtime validator is still required.

**Question 11.** Are duplicate JSON keys handled by additionalProperties:false?

**Answer:** No. Both keys with the same name may be known fields. Duplicates must be caught while parsing raw JSON before information is lost.

**Question 12.** Why does raw JSON with two quantity keys require dedicated testing?

**Answer:** Parsers, validators, and consumers may pick first vs. last values differently, creating parser differentials and wrong decisions.

**Question 13.** Does JSON.parse immediately cause prototype pollution upon encountering __proto__?

**Answer:** Not automatically. Risk arises when an object containing special keys is merged/assigned into configuration objects by unsafe code.

**Question 14.** Is Pydantic extra=forbid at the root sufficient for ShippingAddress?

**Answer:** Not if nested models use a different policy. Each model in the contract must be configured and tested.

**Question 15.** Does Jackson FAIL_ON_UNKNOWN_PROPERTIES replace duplicate detection?

**Answer:** No. The two mechanisms mitigate different risks; you must also check AnySetter, annotations, and the mapper actually used by the framework.

**Question 16.** Does .NET UnmappedMemberHandling.Disallow prevent duplicate member names?

**Answer:** It should not be treated as a duplicate validator; a separate parser check/policy is needed if the API must reject duplicates.

**Question 17.** Why must JSON Patch validate path/op rather than only rejecting unknown root fields?

**Answer:** Because JSON Patch expresses operations via op and path; clients can pick unauthorized paths like /role even when the operation object satisfies the root schema.

**Question 18.** When is an extension map appropriate?

**Answer:** When business requirements genuinely need dynamic metadata keys, accompanied by key/value grammars, count/size/depth limits, and preventing keys from controlling external permissions or configuration.

**Question 19.** Can unknown field rejection cause issues when server and client versions differ?

**Answer:** Yes. Newer clients sending new fields to strict older servers will be rejected. Version negotiation, compatibility tests, and rollout plans are required rather than silently ignoring command-bearing fields.

**Question 20.** Why shouldn't raw unknown keys be logged?

**Answer:** Keys are untrusted and may contain control chars, HTML-like text, PII, or extreme length, causing log injection, data leaks, or high metric cardinality.

**Question 21.** What should an unknown-field error return?

**Answer:** Consistent HTTP status (400/422 per API), reason code, bounded/escaped path when needed, and a server requestId; avoid echoing raw bodies.

**Question 22.** Why does a valid schema still require authorization?

**Answer:** Schemas only describe data shape. A well-shaped request can still target a resource or tenant the caller is not permitted to modify.

**Question 23.** Why test the real endpoint rather than only the model validator?

**Answer:** Middleware, body parsers, and serializer settings may differ from unit-test helpers, allowing unknown fields through or performing unintended coercion.

**Question 24.** What are the core invariants of unknown field rejection?

**Answer:** Every object is accepted per contract; every field outside the allowlist is rejected per policy; duplicate/case ambiguities cannot alter consumed data; no mutations occur before validation/authorization; server-owned fields cannot be overwritten by clients; all downstream sinks maintain their own defenses.

## Conclusion

**Unknown field rejection turns a JSON request contract into an enforced boundary rather than passive documentation.** It catches typos and schema drift, cuts the risk of accepting unintended fields, and defends against mass assignment and certain object-mapping abuses. Yet it works only when the parser, validator, deserializer, and business code all interpret and operate on **the exact same controlled data structure**.

A solid implementation must **close schemas across root/nested/arrays, separate input DTOs from domain entities, reject duplicate/case ambiguities per policy, bound resources, return bounded errors, govern API versions, and execute side effects only after authorization**. Never mistake **additionalProperties:false** or **extra=forbid** for a silver bullet against all injections: known-field values still need SQL/NoSQL parameterization, HTML encoding, path/URL safety, and sink-specific controls. When these layers work together, JSON supplies **only the data fields the endpoint permitted**, unable to expand its own authority over application behavior.
