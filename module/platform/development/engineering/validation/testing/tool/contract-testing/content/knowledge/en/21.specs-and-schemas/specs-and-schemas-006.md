# JSON Schema for Data Types, Required Fields, and Null Values

## Lesson Objectives

In contract testing, a JSON response may look right when read by eye yet still break a consumer because a data type changed, a required field was omitted, or a `null` value appeared where the consumer does not accept one. **JSON Schema** provides a way to declare data structure and constraints so these differences can be verified consistently.

Three concepts must be distinguished:

- **`type`** specifies the JSON type a value must have, such as `string`, `integer`, `number`, `boolean`, `object`, `array`, or `null`.
- **`required`** specifies which properties must be present in an object.
- **Nullability** specifies whether a property is allowed to carry the JSON value `null`.

`required` does not mean "cannot be null". A property can be required to appear while its value is still allowed to be `null` if the schema permits it. Conversely, a property may be optional, yet when it appears it must be a non-null string.

This lesson belongs to the **Specs and Schemas** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module: practicing contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD.

After this lesson, you will be able to:

- Read and write JSON Schemas for objects, nested objects, arrays, and scalar values.
- Distinguish an absent property, a property with value `null`, and a property with a valid value.
- Use `type`, `required`, `properties`, `additionalProperties`, `enum`, `const`, and composition keywords to express contracts.
- Understand how `integer` differs from `number`, and why `"123"` differs from `123`.
- Write schemas for Java/Spring API requests and responses.
- Understand the differences among JSON Schema, OpenAPI schemas, Jackson DTOs, and Bean Validation.
- Connect schema validation with Pact, Spring Cloud Contract, and provider tests.
- Assess compatibility impacts when adding fields, removing fields, changing types, or allowing `null`.
- Design fixtures and CI to catch breaking changes without over-constraining contracts.

## 1. What Data Types Does JSON Have?

JSON has six basic type groups: `object`, `array`, `string`, `number`, `boolean`, and `null`. JSON Schema uses the `type` keyword to constrain value types.

| JSON type | Example | Meaning |
| --- | --- | --- |
| `object` | `{"sku":"sku-42"}` | Collection of named properties |
| `array` | `["VND","USD"]` | Ordered list of elements |
| `string` | `"sku-42"` | Character string |
| `number` | `19.95` | JSON number, may have fractional part |
| `integer` | `199` | Number with no fractional part mathematically |
| `boolean` | `true` | True/false value |
| `null` | `null` | Explicitly represented empty value |

JSON has no dedicated date, decimal, long, UUID, or enum type. Those concepts are represented with `string` or `number` and can be further constrained using keywords such as `format`, `pattern`, `minimum`, `maximum`, or `enum`.

### 1.1. Types Must Match the Wire Type

Example response:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "available": true
}
~~~

Corresponding types:

- `sku`: `string`.
- `priceMinor`: `integer`.
- `available`: `boolean`.

The following payload is not equivalent:

~~~json
{
  "sku": "sku-42",
  "priceMinor": "199000",
  "available": "true"
}
~~~

In the second payload, `priceMinor` and `available` are strings because of the quotes. A Java consumer may deserialize the first payload into `long` and `boolean`, yet fail or misbehave on the second payload.

Do not merely check that a field exists or that a string could parse as a number. The contract must describe the exact JSON type the consumer receives.

### 1.2. `integer` and `number`

JSON Schema has both `integer` and `number`:

- `number` permits integer values or values with fractional parts.
- `integer` requires the value to be mathematically an integer.

For example:

~~~json
{"amount": 12}
{"amount": 12.5}
{"amount": 12.0}
~~~

Under JSON Schema semantics, `12.0` is mathematically an integer and can be treated as `integer`; validators should not rely solely on whether the lexical token contains a decimal point. When a contract calls for money in minor units, `integer` usually communicates intent more clearly than `number`.

JSON Schema `integer` does not impose Java `int` or `long` bounds. If numeric range limits are needed, use `minimum`/`maximum` or suitable constraints.

## 2. Minimal Schema for an Object

Example schema for a Pricing response:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string"
    },
    "priceMinor": {
      "type": "integer"
    },
    "currency": {
      "type": "string"
    },
    "available": {
      "type": "boolean"
    }
  }
}
~~~

This schema states that if those properties appear, they must have the specified types. However, the schema **does not require any property to be present** because there is no `required` keyword yet.

The following empty payload is still valid under the schema above:

~~~json
{}
~~~

This is an important point: declaring a property under `properties` does not make it mandatory.

### 2.1. Adding `required`

To require all four properties to be present:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "currency": { "type": "string" },
    "available": { "type": "boolean" }
  },
  "required": [
    "sku",
    "priceMinor",
    "currency",
    "available"
  ]
}
~~~

Now an empty object is invalid because the required properties are missing.

`required` is an array of property names at the current object level. It does not declare types, supply default values, or force a property to be non-null. Types are still declared under `properties` or other applicable schemas.

### 2.2. `required` Applies at Its Exact Object Level

Nested object example:

~~~json
{
  "type": "object",
  "properties": {
    "customer": {
      "type": "object",
      "properties": {
        "id": { "type": "string" },
        "email": { "type": "string" }
      },
      "required": ["id"]
    }
  },
  "required": ["customer"]
}
~~~

The schema above requires:

- The root object must contain `customer`.
- If `customer` is an object, it must contain `id`.
- `email` may be absent.

`required` at the root does not make `id` required. To require inner properties, declare `required` inside `customer`'s schema.

## 3. Missing, Null, and Value Are Three Distinct States

This is the most important part of the lesson.

Consider property `middleName`:

1. **Missing:** the object has no `middleName` key.
2. **Null:** the object has a `middleName` key with JSON value `null`.
3. **Value:** the object has a `middleName` key with a string, such as `"An"`.

Three payloads:

~~~json
{"firstName": "Minh"}
~~~

~~~json
{"firstName": "Minh", "middleName": null}
~~~

~~~json
{"firstName": "Minh", "middleName": "An"}
~~~

These three states have different semantics. An API may interpret them as:

- Missing: consumer provided no update; keep the existing value.
- Null: consumer explicitly clears the value.
- String: consumer sets a new value.

Or for a response:

- Missing: provider does not support or did not emit the field.
- Null: provider recognizes the field, which currently has no value.
- String: data is present.

If a contract conflates missing and `null`, consumers may accidentally ignore a clear directive or fail during deserialization.

### 3.1. Matrix Combining `required` and `null`

There are two independent axes:

| Is property required? | Does schema allow `null`? | Missing | `null` | Valid value |
| --- | --- | --- | --- | --- |
| No | No | PASS | FAIL | PASS |
| No | Yes | PASS | PASS | PASS |
| Yes | No | FAIL | FAIL | PASS |
| Yes | Yes | FAIL | PASS | PASS |

This table assumes a non-null value has the right type and meets other constraints.

**Remember:** `required` answers "must the key be present?"; `type` answers "what type must the value have?". Never use one keyword as a substitute for the other.

## 4. Allowing `null` with Union Types

In JSON Schema Draft 2020-12, you can declare a property accepting either `string` or `null` using a `type` array:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  }
}
~~~

Then:

~~~json
{"middleName": "An"}
~~~

and

~~~json
{"middleName": null}
~~~

are both valid. Since `middleName` is not in `required`, an object omitting the field is also valid.

To require the field while allowing `null`:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "type": ["string", "null"]
    }
  },
  "required": ["middleName"]
}
~~~

Results:

| Payload | Result | Reason |
| --- | --- | --- |
| `{}` | FAIL | Missing required key |
| `{"middleName": null}` | PASS | Key present and `null` is allowed |
| `{"middleName": "An"}` | PASS | Key present and is `string` |
| `{"middleName": 42}` | FAIL | Invalid type |

### 4.1. Equivalent Representation Using `anyOf`

Another way:

~~~json
{
  "type": "object",
  "properties": {
    "middleName": {
      "anyOf": [
        { "type": "string" },
        { "type": "null" }
      ]
    }
  }
}
~~~

The schema allows the value to match at least one schema in `anyOf`. For these two simple type branches, semantics match a union type.

You can use `oneOf` when a value must match exactly one branch. However, `oneOf` is more complex and can fail if a value matches multiple branches simultaneously. For string-or-null, a union type is usually easier to read.

### 4.2. Do Not Confuse `null` with an Empty String

These values are distinct:

~~~json
{"middleName": null}
{"middleName": ""}
{"middleName": " "}
~~~

- `null`: no value under JSON `null` semantics.
- empty string: string of length zero.
- whitespace string: string containing a space character.

To allow only non-empty strings, use `minLength: 1`. To reject whitespace-only strings as well, add an appropriate `pattern` or business validation. Allowing `null` does not imply allowing empty strings, and vice versa.

## 5. Optional Properties and Nullable Properties

These two terms are often confused:

- **Optional property:** a property that may be absent.
- **Nullable property:** a property that may appear with the value `null`.

Example schema:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    },
    "legalName": {
      "type": "string"
    }
  },
  "required": ["legalName"]
}
~~~

`legalName` is required and non-null. `nickname` is optional and nullable.

If you want `nickname` optional yet non-null when present:

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": "string"
    }
  }
}
~~~

If you want `nickname` required yet nullable, add `nickname` to `required` and keep the union type.

### 5.1. `PATCH` Requests Are Where Missing/Null/Value Matter Most

Suppose a profile update endpoint:

~~~http
PATCH /api/v1/customers/customer-17
Content-Type: application/json
~~~

A request:

~~~json
{"displayName": "Minh"}
~~~

may mean "update only `displayName`, leave `phone` unchanged".

A request:

~~~json
{"phone": null}
~~~

may mean "clear `phone`".

A request:

~~~json
{"phone": "+84901234567"}
~~~

means "set a new `phone`".

If the schema allows `phone` to be optional but forbids `null`, the client cannot express clearing it. If the schema allows `null` yet the server treats `null` as "no change", contract semantics remain ambiguous. Document update behavior alongside the JSON Schema.

### 5.2. Do Not Infer Identical Semantics for `PUT` and `PATCH`

`PUT` is typically used to replace a resource's representation; `PATCH` is typically used for partial updates. However, exact semantics are defined by the API. JSON Schema only validates shape, type, and presence; it does not decide whether an omitted field means keep, clear, or apply a default.

Do not infer `PATCH` semantics solely from a property not being listed in `required`.

## 6. `additionalProperties` and Field Evolution

By default, JSON Schema permits properties not listed in `properties` unless restricted by the schema. For example:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "required": ["sku"]
}
~~~

The following payload remains valid:

~~~json
{
  "sku": "sku-42",
  "newMetadata": {
    "source": "mobile"
  }
}
~~~

Because `additionalProperties` is not forbidden by default.

### 6.1. Forbidding Undeclared Fields

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "required": ["sku"],
  "additionalProperties": false
}
~~~

Now `newMetadata` causes validation to fail.

This strict setting is useful for catching typos or protecting request schemas from unexpected fields. However, for response contracts in systems needing additive evolution, forbidding all new fields can break older consumers when the provider adds compatible properties.

### 6.2. Constraining the Type of Additional Fields

`additionalProperties` can also accept a schema:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" }
  },
  "additionalProperties": {
    "type": "string"
  }
}
~~~

In this example, properties besides `sku` are allowed but must be strings.

Choose policies per boundary:

- Consumer-to-provider requests may need strict validation to reject out-of-contract input.
- Provider-to-consumer responses often benefit from tolerant reading to support additive fields.
- Event schemas may need different policies depending on the schema registry and consumer behavior.

## 7. Data Constraints Beyond Type

JSON Schema provides many keywords to make contracts concrete.

### 7.1. Strings

~~~json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 64,
  "pattern": "^[A-Z0-9-]+$"
}
~~~

- `minLength` and `maxLength` bound length.
- `pattern` applies a regular expression per JSON Schema semantics.
- `format` may act as an annotation or be validated depending on dialect and implementation configuration.

For instance, SKU must be non-empty and contain uppercase letters, digits, or hyphens.

### 7.2. Numbers and Integers

~~~json
{
  "type": "integer",
  "minimum": 0,
  "maximum": 1000000000
}
~~~

Used to ensure `priceMinor` is non-negative and within the range supported by the API. If `multipleOf` or precision rules are needed, check `multipleOf` and the validator's numeric semantics.

### 7.3. `enum` and `const`

~~~json
{
  "type": "string",
  "enum": ["VND", "USD", "EUR"]
}
~~~

`enum` restricts the set of allowed values. `const` requires a single fixed value:

~~~json
{
  "type": "string",
  "const": "OrderCreated"
}
~~~

This can constrain event types or version markers when those values are a stable part of the contract.

### 7.4. Arrays

~~~json
{
  "type": "array",
  "items": {
    "type": "string"
  },
  "minItems": 1,
  "maxItems": 20,
  "uniqueItems": true
}
~~~

The schema requires an array of 1 to 20 strings with no duplicate elements under JSON equality.

If each item is an object, declare its schema inside `items`; do not merely check that the outer value is an array.

### 7.5. Nested Objects

~~~json
{
  "type": "object",
  "properties": {
    "price": {
      "type": "object",
      "properties": {
        "amountMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "enum": ["VND", "USD"] }
      },
      "required": ["amountMinor", "currency"],
      "additionalProperties": false
    }
  },
  "required": ["price"]
}
~~~

`required` inside `price` only takes effect when `price` is an object; thus the outer `price` must also specify `type: "object"` and be required if the consumer always needs it.

## 8. Complete Schema for the Pricing Response

An illustrative schema using JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/pricing/price-response-v1.json",
  "title": "PriceResponse",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "priceMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD", "EUR"]
    },
    "available": {
      "type": "boolean"
    },
    "discountMinor": {
      "type": ["integer", "null"],
      "minimum": 0
    },
    "description": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "required": [
    "sku",
    "priceMinor",
    "currency",
    "available",
    "discountMinor"
  ],
  "additionalProperties": true
}
~~~

Semantics:

- `sku`, `priceMinor`, `currency`, and `available` must be present and match their types.
- `discountMinor` must be present, though it may be an `integer` or `null`.
- `description` is optional; if present, it is a `string` or `null`.
- Unlisted fields are permitted because `additionalProperties` is `true`.

Payloads:

**Payload A — PASS: discount is `null`.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": null
}
~~~

**Payload B — FAIL: missing `discountMinor`.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

**Payload C — FAIL: `discountMinor` is a string.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": "0"
}
~~~

**Payload D — PASS: `description` omitted.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true,
  "discountMinor": 0
}
~~~

**Payload E — FAIL: `currency` outside enum.**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "GBP",
  "available": true,
  "discountMinor": 0
}
~~~

This example clearly shows that `type`, `required`, and `null` are independent conditions.

## 9. Schema Composition: `allOf`, `anyOf`, `oneOf`, and `not`

When schemas grow large, subschemas can be reused or combined.

### 9.1. `allOf`

The value must be valid against all schemas in the array:

~~~json
{
  "allOf": [
    { "type": "object" },
    {
      "required": ["sku"],
      "properties": {
        "sku": { "type": "string" }
      }
    }
  ]
}
~~~

Often used to combine a base schema with extra constraints. Be careful with `additionalProperties: false` inside one branch: properties declared in another branch are not automatically recognized as declared inside the branch containing `additionalProperties`. In Draft 2019-09/2020-12, `unevaluatedProperties` can suit certain composition patterns better, provided your validator/dialect supports it.

### 9.2. `anyOf`

The value must match at least one schema:

~~~json
{
  "anyOf": [
    { "type": "string" },
    { "type": "null" }
  ]
}
~~~

Useful for expressing multiple valid shapes. For simple nullable scalars, a union type is shorter.

### 9.3. `oneOf`

The value must match exactly one schema. Useful for mutually exclusive variants, such as card vs. bank transfer payment methods, though branches must be designed so no single payload matches more than one branch.

### 9.4. `not`

The value must not be valid against the subschema. It can exclude a specific shape, though complex schemas using `not` are harder to read and diagnose. Prefer direct `type`, `enum`, or constraint declarations whenever possible.

## 10. `format`, Date/Time, and UUID

Core JSON Schema does not introduce a separate date/time type. Values typically remain `string`:

~~~json
{
  "type": "string",
  "format": "date-time"
}
~~~

`format` may be treated as an annotation or an assertion depending on dialect/vocabulary and validator configuration. Some validators do not enable format assertions by default. If consumers depend on exact formatting, verify validator configuration and write tests proving malformed strings are rejected.

Examples:

- `date`: date in the corresponding format.
- `date-time`: RFC 3339 timestamp with timezone.
- `uuid`: UUID-formatted identifier if the validator supports that format.
- `email`: email address checked at the implementation's enforcement level.

Do not rely on `format` as a guarantee that every implementation checks identically. If a strict pattern is required, add `pattern`; however, regexes must also be tested against the actual validator.

## 11. `default` Does Not Auto-Populate Values

A schema can declare:

~~~json
{
  "type": "object",
  "properties": {
    "currency": {
      "type": "string",
      "default": "VND"
    }
  }
}
~~~

The `default` keyword is primarily an annotation describing a suggested default value. JSON Schema validation does not inject a `currency` property into an instance just because the schema has `default`.

If the provider intends to return a default `currency`, the implementation must actually emit that field. If the consumer sends a request omitting `currency` and the server applies `VND`, that is API behavior requiring its own test.

Similarly, `required` does not create fields, and `nullable` does not imply a `null` default.

## 12. JSON Schema, OpenAPI, Jackson, and Bean Validation

These layers often appear together in Java/Spring yet serve different purposes.

| Tool/concept | Purpose | Important note |
| --- | --- | --- |
| JSON Schema | Describe/validate JSON instances | Has dialect/version and validator semantics |
| OpenAPI Schema Object | Describe schemas in API documents | OpenAPI 3.0 and 3.1 have key differences |
| Jackson DTO | Map JSON to Java objects and back | Serializer/deserializer settings affect missing/`null` |
| Jakarta Bean Validation | Validate objects after deserialization | Does not always replace JSON wire type/presence checks |
| Pact matching rules | Verify consumer/provider interactions | Not automatically equivalent to JSON Schema validation |
| Spring Cloud Contract DSL | Generate provider tests/stubs from contract source | Matcher behavior depends on DSL/tool version |

### 12.1. OpenAPI 3.0 vs. 3.1 on Nullability

In OpenAPI 3.0, `nullable: true` is the common way to permit `null` in a Schema Object:

~~~yaml
type: string
nullable: true
~~~

OpenAPI 3.1 aligns more closely with JSON Schema Draft 2020-12 semantics; union types like the following align with JSON Schema:

~~~yaml
type:
  - string
  - "null"
~~~

Do not mix OpenAPI 3.0's `nullable: true` into standalone JSON Schema and expect every validator to handle both identically. Identify whether a document is standalone JSON Schema or an OpenAPI Schema Object, and which OpenAPI version applies.

### 12.2. Jackson Can Blur the Line Between Missing and Null

When deserializing JSON into a Java DTO, a reference field becomes `null` in both cases:

- The JSON omits the property.
- The JSON contains the property with value `null`.

If an application must distinguish those two states, a plain DTO with nullable fields may not suffice. You may need a custom deserializer, presence flags, a wrapper/patch model, or an explicit update command representation.

When serializing responses, settings like `JsonInclude.NON_NULL` omit `null` fields, turning `null` into missing on the wire. This is a significant contract change if consumers expect the key to appear with `null`.

### 12.3. Bean Validation Does Not Automatically Replace JSON Schema

Example DTO:

~~~java
public record PriceResponse(
    @NotBlank String sku,
    @NotNull Long priceMinor,
    @NotBlank String currency,
    @NotNull Boolean available
) {}
~~~

Bean Validation annotations validate objects after the framework constructs them and invokes validation. They do not necessarily catch every wire-level difference:

- A missing field may deserialize to `null` and get caught by `@NotNull`, depending on DTO, constructor, and deserializer.
- Unknown JSON fields may be ignored or rejected depending on Jackson configuration.
- Type coercion may turn strings into numbers depending on configuration.
- `null` and missing fields may become indistinguishable.
- Validation executes only when controllers/frameworks invoke it properly.

Use JSON Schema or contract matchers to check wire representation; use Bean Validation for object constraints; test real serialization/deserialization whenever both layers affect consumers.

## 13. Combining JSON Schema with Pact

Pact consumer-driven testing describes interactions consumers need. Pact artifacts store request/response examples and matching rules per the Pact Specification. That does not mean Pact automatically uses a standalone JSON Schema as the entire contract.

Ways to combine them:

1. Consumer tests produce Pact interactions with sufficiently specific matching rules.
2. A separate step validates fixtures/requests/responses against JSON Schema.
3. Provider verification executes Pact interactions against the provider.
4. CI manages clear relationships between schema artifact/versions and Pact artifact/versions.
5. Never treat a passing schema validation as a substitute for provider verification.

For example, a consumer needs:

- `priceMinor` to be a number/integer.
- `currency` to be `"VND"` in this interaction.
- `available` to be a boolean.

Pact Java DSL can express type matchers for numbers/booleans and exact values for currency. JSON Schema can validate sample payloads more broadly for types, enums, and required properties. Both checks reinforce each other, while ensuring Pact matchers are never looser than the schema the consumer truly needs.

### 13.1. Contracts Should Describe Consumer Behavior, Not Just Generic Schemas

A shared JSON Schema may allow `currency` to be `VND`, `USD`, or `EUR`. Yet Checkout may support only `VND` in a given flow. Pact interactions should capture the specific expectations the consumer depends on, while schemas can describe the broader set of valid API values.

Do not use a broad schema to conclude every consumer handles every value.

## 14. Combining JSON Schema with Spring Cloud Contract

Spring Cloud Contract describes interactions using Groovy/YAML DSL and generates provider tests/stubs. The contract DSL has matchers for bodies and headers; schema validation can be added in provider tests or test utilities if needed.

Example contract body:

~~~groovy
response {
    status OK()
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND",
        available: true
    )
    bodyMatchers {
        jsonPath('$.priceMinor', byType())
        jsonPath('$.available', byType())
    }
}
~~~

These are illustrative matchers in SCC DSL; exact syntax and support depend on your project's version.

If the project has JSON Schema artifacts, add tests verifying serialized response instances against those schemas. Ensure schema validation runs on the serialized JSON body, not merely on a Java DTO before Jackson emits JSON.

### 14.1. One Source of Truth or Two?

Maintaining both JSON Schema and SCC contract sources creates drift risk:

- Schema allows `discountMinor` to be `null`, while SCC contract does not.
- Schema requires `currency`, while generated stubs omit it.
- SCC matcher accepts `number` more broadly than schema's `integer`.
- One side allows new fields while the other sets `additionalProperties: false`.

Assign clear responsibilities:

- Schemas describe shared payload structure across consumers.
- Pact/SCC describe specific interactions at a boundary.
- CI checks that related fixtures and contracts do not conflict.
- Whenever `type`, `required`, or nullability changes, review both schemas and affected interactions.

Do not maintain two independent contract definitions just to have multiple formats.

## 15. Designing Request and Response Schemas

Requests and responses may require different policies.

### 15.1. Request Schema

Requests are data sent by consumers. Providers typically specify:

- Fields required for processing.
- Which fields may be `null`.
- Which fields are disallowed.
- Whether unknown fields are rejected or ignored.
- How defaults apply.
- Error responses when types are wrong or fields are missing.

Example order creation request:

~~~json
{
  "type": "object",
  "properties": {
    "customerId": { "type": "string", "minLength": 1 },
    "currency": { "type": "string", "enum": ["VND", "USD"] },
    "note": { "type": ["string", "null"], "maxLength": 500 }
  },
  "required": ["customerId", "currency"],
  "additionalProperties": false
}
~~~

`note` is optional and nullable; if absent, the provider can apply default semantics; if `null`, the provider must handle `null` per policy. `additionalProperties: false` causes the provider to reject unlisted fields when enforced by a validator.

### 15.2. Response Schema

Responses are data sent by the provider. Consumers often benefit from tolerant reading:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" },
    "status": { "type": "string", "enum": ["CREATED", "PENDING"] },
    "note": { "type": ["string", "null"] }
  },
  "required": ["orderId", "status"],
  "additionalProperties": true
}
~~~

Here `note` is optional and nullable; consumers accept extra fields. This supports additive evolution without implying consumers should ignore every field or accept every status.

### 15.3. Weighing Strictness in Each Direction

| Direction | Strictness to consider | Reason |
| --- | --- | --- |
| Consumer request → provider | Strict input validation can be useful | Catches typos, wrong types, or disallowed fields |
| Provider response → consumer | Tolerant of additive fields when safe | Prevents old consumers from breaking when provider adds fields |
| Event producer → event consumer | Depends on schema governance | Multiple consumers may upgrade out of sync |
| Internal commands | Can be stricter than public responses | Coordinated ownership and rollouts are easier |

These are design guidelines, not mandatory rules for every API. Decisions must reflect actual consumers and compatibility policies.

## 16. Schema Evolution: Adding, Removing, and Changing Types

Every change should consider all three states: missing, `null`, and value.

| Change | Potential impact | What to check |
| --- | --- | --- |
| Add optional field | Usually additive if consumers ignore unknown fields | Consumer deserializers and strict schemas |
| Add required field to request | Older consumers not sending the field will fail | Deployed consumer versions |
| Add required field to response | Older consumers may not know the field; exact schemas may fail | Consumer strictness and generated contracts |
| Change string to integer | Breaking type change | Java DTOs, serializers, and Pact matchers |
| Allow `null` | Consumers may receive a state previously impossible | Null handling in code |
| Remove nullability | Provider may stop returning `null`; usually narrows domain | Consumers relying on `null` behavior |
| Change `null` to missing | Can alter PATCH/response semantics | Presence handling and serializers |
| Remove optional field | Consumers may still read the field | Still-deployed consumer versions |
| Change enum values | Consumer parsers/switches may fail | Unknown enum handling |
| Set `additionalProperties: false` | New additive fields get rejected | All producer/consumer payloads |

### 16.1. Adding a Field Is Not Automatically Breaking or Non-Breaking

If a provider adds `description` to a response and consumers ignore unknown fields, the change is usually compatible. However, if a consumer enforces a strict schema with `additionalProperties: false`, or a Java deserializer is configured to fail on unknown properties, the consumer can fail.

Conversely, adding an optional field to a request does not guarantee an older provider understands it. If a consumer begins sending the new field while an older provider rejects unknown properties, the request can fail.

Assess compatibility by direction of change and actual parsing policies.

### 16.2. Nullability Changes Can Break Java Code

If `priceMinor` was previously always an integer, a consumer may use primitive `long`. If the provider begins returning `null`, primitives cannot represent `null` and deserialization can fail or silently substitute defaults depending on configuration.

If a provider switches `description` from `null` to omitted, consumers may lose the ability to distinguish "known to have no description" from "field was not sent".

Do not treat `null` as a minor serialization detail; it is a wire value that can impact business logic.

## 17. Java/Spring Example: Checking Missing vs. Null at the Boundary

Simple DTO:

~~~java
public record CustomerPatch(
    String displayName,
    String phone
) {}
~~~

This DTO does not inherently preserve the difference between missing and explicit `null` after deserialization. If a `PATCH` endpoint needs all three states, use a dedicated model:

~~~java
public sealed interface FieldUpdate<T> {
    record Absent<T>() implements FieldUpdate<T> {}
    record Present<T>(T value) implements FieldUpdate<T> {}
}
~~~

A custom deserializer/patch parser can map:

- Key absent → `Absent`.
- Key with `null` → `Present(null)`.
- Key with value → `Present(value)`.

This is a modeling concept, not a complete Jackson implementation. In a real project, test the parser against three separate JSON instances and ensure serializers do not strip semantics.

### 17.1. Testing Three Independent Payloads

| JSON input | Expected state |
| --- | --- |
| `{}` | No phone change requested |
| `{"phone":null}` | Request to clear phone if API specifies |
| `{"phone":"+84901234567"}` | Update phone |

If the implementation collapses all three into a single Java `null`, the API cannot enforce distinct semantics. JSON Schema confirms valid payload structure; application code must preserve presence information to execute the behavior.

## 18. Validation Test Strategy in Java/Spring

A practical test suite can be layered:

1. **Schema unit tests:** validate PASS/FAIL fixtures against JSON Schema.
2. **Serialization tests:** Jackson serializes/deserializes types, missing, and `null` properly.
3. **Controller/API tests:** actual requests/responses conform to the schema.
4. **Consumer contract tests:** Pact interactions or specific consumer expectations.
5. **Provider verification:** provider satisfies Pact/SCC contracts.
6. **Compatibility checks:** schema/contract evolution does not break supported consumer versions.

Example test cases for `PriceResponse`:

| Case | Input/response | Result |
| --- | --- | --- |
| Happy path | `priceMinor: 199000` | PASS |
| Missing required | Omit `priceMinor` | FAIL |
| Disallowed explicit null | `priceMinor: null` | FAIL |
| Wrong type | `priceMinor: "199000"` | FAIL |
| Negative amount | `priceMinor: -1` | FAIL if `minimum: 0` |
| Nullable optional | `description: null` | PASS if schema permits |
| Omitted optional | Omit `description` | PASS if not required |
| Unknown property | Add `source` | Depends on `additionalProperties` |
| Currency outside enum | `currency: "GBP"` | FAIL if enum restricted |

### 18.1. Do Not Validate Only the DTO Before Serialization

If the goal is checking the wire contract, capture the actual JSON serialized by the application or actual HTTP body, and validate that instance. A DTO can have proper Java types while the serializer:

- Drops `null` fields.
- Renames properties.
- Serializes enums by name or ordinal.
- Formats dates/times differently.
- Coerces numeric types.
- Adds wrappers or nested structures.

Apply schemas at the exact boundary being protected.

### 18.2. Do Not Substitute Schema Validation for Business Validation

A schema can verify `priceMinor` is a non-negative integer. It does not check whether the price matches campaigns, taxes, discounts, or customer eligibility.

Separate responsibilities:

- Schema: structure, types, presence, and expressible data constraints.
- Bean Validation: object-level input constraints.
- Domain/service tests: business invariants.
- Contract tests: behavior consumers depend on at the boundary.
- Integration tests: persistence, messaging, and collaborating systems.

## 19. Troubleshooting

| Symptom | Possible cause | Investigation |
| --- | --- | --- |
| Field listed in `properties`, omitted yet PASSes | `required` not declared | Add `required` at the right object level |
| Field required, yet `null` PASSes | Schema allows `null` via type union/`anyOf` | Specify non-null type if needed |
| Optional field fails on `null` | `null` omitted from `type` | Add `null` to union if intended |
| `"42"` PASSes where integer needed | Validator/coercion layer converts string to number or schema lacks type check | Validate raw JSON instance, check coercion |
| `12.5` PASSes for integer | Schema uses `number` instead of `integer` or validator uses different semantics | Verify schema and validator dialect |
| `null` becomes missing | Jackson `NON_NULL` or custom serialization | Inspect serialized HTTP body |
| Missing and `null` collapse into Java `null` | DTO/deserializer loses presence info | Use patch model or custom deserializer |
| New field breaks old consumers | `additionalProperties: false` or fail on unknown properties | Check schemas and Jackson config |
| `format: date-time` misses invalid strings | Format assertions disabled or different dialect | Check validator configuration |
| OpenAPI 3.0 rejects type array with `null` | Using JSON Schema 2020-12 syntax inside OAS 3.0 Schema Object | Use `nullable` for OAS 3.0 or upgrade to OAS 3.1 |
| SCC contract PASSes yet schema FAILs | Two sets of matchers/constraints are not equivalent | Compare source and generated behavior |
| Pact PASSes yet schema FAILs | Pact interaction omits full schema constraints | Add schema validation or needed matchers |
| Schema PASSes yet provider behavior wrong | Schema only validates instance shape | Run provider verification and business tests |
| CI uses stale schema | Schema artifact/version not pinned | Record schema version/checksum and dependencies |
| `allOf` with `additionalProperties` rejects fields | Composition branches do not share evaluated properties as expected | Check `unevaluatedProperties` and dialect support |

## 20. Hands-On Exercise

You are building the Pricing API for Checkout. Expected response:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": null,
  "description": null,
  "available": true
}
~~~

### Part A — Write the JSON Schema

1. Declare a Draft 2020-12 schema for the root object.
2. Require `sku`, `priceMinor`, `currency`, `discountMinor`, `available`.
3. Allow `discountMinor` to be `integer` or `null`.
4. Allow `description` to be optional and nullable.
5. Restrict `currency` with an `enum`.
6. Forbid or permit additional properties according to a public API decision.
7. Add `minimum` constraints for price and discount.

### Part B — Test Missing, Null, and Type

8. Create a fixture omitting `discountMinor`.
9. Create a fixture with `discountMinor: null`.
10. Create a fixture with `discountMinor: "0"`.
11. Create a fixture omitting `description`.
12. Create a fixture with `description: null`.
13. Create a fixture with `priceMinor: 199000.0` and check how the validator handles it under `integer` semantics.
14. Record PASS/FAIL and the deciding keyword for each fixture.

### Part C — Java/Spring and Contract Testing

15. Create a Java DTO for the response and test Jackson serialization.
16. Verify whether `NON_NULL` turns `null` into missing.
17. Write a consumer Pact interaction with suitable type matchers.
18. Write provider verification or an SCC contract for the same response.
19. Verify JSON Schema and Pact/SCC matchers do not conflict.
20. Assess the impact if the provider adds a field, changes a type, or removes nullability.
21. Design CI to validate schema fixtures and run provider verification.
22. For a `PATCH` request, model missing, `null`, and value separately to preserve semantics.

**Completion criteria:** accurately distinguish missing, `null`, and value; schemas check types and `required` at each object level; understand JSON Schema limits compared with Jackson, Bean Validation, Pact, and Spring Cloud Contract; and include tests for key evolutionary changes.

## 21. JSON Schema Review Checklist for Contract Testing

- [ ] `$schema` declares the exact dialect supported by the validator.
- [ ] Root and nested objects declare `type: "object"`.
- [ ] `properties` describe exact JSON wire types.
- [ ] `required` is placed at the right object level.
- [ ] Required/non-null fields do not accidentally accept `null`.
- [ ] Optional/nullable fields have documented semantics.
- [ ] Missing, `null`, and empty strings are distinguished.
- [ ] `number` and `integer` are used accurately.
- [ ] String constraints, `enum`, and `format` are meaningful to consumers.
- [ ] Array items are validated with the right structure.
- [ ] `additionalProperties` matches the compatibility policy.
- [ ] `default` is not mistaken for auto-populating data during validation.
- [ ] OpenAPI 3.0 and 3.1 nullability syntaxes are never mixed.
- [ ] Jackson serialization does not alter presence/null semantics unintentionally.
- [ ] Pact/SCC matchers do not conflict with schemas.
- [ ] Schema validation executes on JSON at the appropriate boundary.
- [ ] Fixtures exist for missing, `null`, wrong types, and additional fields.
- [ ] Schema versions are managed and traceable in CI.
- [ ] Business invariants are verified at the right layer rather than relying solely on schemas.

## Summary

**JSON Schema separates three questions: is the property present, what type is the value, and is `null` allowed?** `required` checks presence; `type` constrains value types; nullability must be explicitly declared via union types or appropriate schema composition. Missing, `null`, and values carry distinct semantics, especially in `PATCH` requests and event payloads. In Java/Spring, align schemas with Jackson serialization/deserialization, Bean Validation, and Pact/Spring Cloud Contract matching rules. By validating real JSON at the boundary, testing fixtures across all three states, and versioning schemas alongside contract artifacts, teams catch breaking type or nullability changes early.
