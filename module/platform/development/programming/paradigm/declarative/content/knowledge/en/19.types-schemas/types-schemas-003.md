# Input Schemas, Output Schemas, and Intermediate Types

A program receives data from APIs, files, databases, or message queues, processes it, and produces results for another system. If you focus only on the algorithm in the middle without clearly describing the shape and meaning of data at the boundaries, the program easily runs into type conversion bugs, missing fields, invalid values, or schema changes that break consumers.

Data types and schemas help describe the contracts at those boundaries. The input schema specifies what data the program accepts. Intermediate types represent data after it has been parsed, validated, or normalized. The output schema describes the results published to consumers. Each layer serves a distinct purpose and may differ even when representing the same business concept.

In declarative programming, we describe data structures, value domains, and relationships; parsers, validators, mappers, compilers, or query engines perform the transformations. This article builds a data flow from input to output, compares static types with runtime schemas, explains how to design intermediate representations, manage nullability and versioning, and test contracts across components.

## 1. Why do we need schemas for input, output, and intermediate data?

Suppose a service receives an order creation request:

~~~json
{
  "customer_id": "C-1024",
  "items": [
    {"sku": "KEYBOARD-01", "quantity": 2},
    {"sku": "MOUSE-02", "quantity": 1}
  ],
  "currency": "VND"
}
~~~

Data coming from clients may miss fields, use wrong types, contain legacy attributes, or hold values the business rejects. After processing, the service may need to look up prices, apply tax policies, and produce a result:

~~~json
{
  "order_id": "O-9001",
  "customer_id": "C-1024",
  "subtotal": 450000,
  "currency": "VND",
  "status": "accepted"
}
~~~

Input and output are not the same:

- Input contains data the client is allowed to send.
- Intermediate data contains information clarified, enriched, or normalized for processing.
- Output contains results consumers are allowed to receive.

If a single class plays all three roles, internal fields could accidentally be accepted from clients or exposed in API responses. Separate schemas for each boundary define precisely what data may cross.

### 1.1. The data contract is part of the interface

A function may have the signature:

~~~java
OrderResult createOrder(CreateOrderRequest request);
~~~

The signature indicates Java types but leaves several things unsaid:

- which fields `request` may omit;
- whether empty strings are accepted;
- whether `quantity` must be greater than 0 or may be 0;
- which values `currency` allows;
- under what cases the result might lack `orderId`;
- which fields will be added in future versions.

Schemas add structural and value-domain rules. API documentation, the type system, and runtime validators should reflect one consistent contract.

### 1.2. One schema can serve multiple purposes

Depending on the tool, a schema can be used to:

- validate JSON or messages before processing;
- generate models or client code;
- generate API documentation;
- check table or record structures;
- check compatibility during version upgrades;
- define how data is serialized and deserialized;
- help engines optimize reading, filtering, or transforming data.

Not every schema can do all of these. Know whether a schema acts as a contract source, descriptive metadata, or an enforced runtime rule.

## 2. Three data layers in a pipeline

A pipeline typically has three main layers:

1. **Input contract:** data permitted to enter the system.
2. **Intermediate representation:** data represented for internal processing.
3. **Output contract:** data permitted to leave the system.

~~~mermaid
flowchart LR
    A["External input"] --> B["Parse"]
    B --> C["Validate input schema"]
    C --> D["Normalize / map"]
    D --> E["Intermediate model"]
    E --> F["Business transformations"]
    F --> G["Output model"]
    G --> H["Serialize / validate output"]
    H --> I["External output"]
~~~

### 2.1. Input contract

The input contract defines the format the program accepts. For example, an HTTP endpoint may accept JSON, a message consumer may receive Avro records, or a batch job may read CSV.

The input contract should specify:

- field names and types;
- required, optional, and nullable fields;
- datetime, decimal, and identifier formats;
- enum value sets;
- nesting rules and element counts;
- policy for unknown fields;
- supported schema versions.

### 2.2. Intermediate representation

The intermediate type is the form the program uses to represent information during processing. It can:

- rename fields from `snake_case` to `camelCase`;
- convert units from minutes to seconds or from cents to currency units;
- parse timestamp strings into `Instant`;
- turn reference IDs into looked-up objects;
- supply default values;
- distinguish `absent` from `null`;
- aggregate multiple source records into a structure convenient for computation.

The intermediate type does not have to mirror the input schema. It should reflect invariants that downstream processing steps can rely upon.

### 2.3. Output contract

The output contract specifies published data. It can be a JSON response, event, exported file, report table, or record sent to another system.

Output needs to:

- have a stable structure for consumers;
- avoid exposing internal fields or secrets;
- clearly represent errors, statuses, and optional values;
- be compatible with current consumers or use versioning;
- have explicit number, datetime, and encoding formats.

## 3. Static types and runtime schemas

Types and schemas are related but not identical.

### 3.1. Static types

Static types are checked by the compiler or type checker before the program runs.

~~~java
public record LineItem(String sku, int quantity) {
}

public record CreateOrderCommand(
        String customerId,
        List<LineItem> items,
        Currency currency) {
}
~~~

The compiler can catch errors such as passing the wrong type, calling nonexistent methods, or missing constructor parameters. However, it does not guarantee `quantity` is greater than 0 or `customerId` exists in the database.

### 3.2. Runtime schemas

A runtime schema describes the structure of data read from outside or serialized into an interchange format.

JSON Schema example:

~~~json
{
  "type": "object",
  "properties": {
    "customer_id": {"type": "string"},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "sku": {"type": "string"},
          "quantity": {"type": "integer", "minimum": 1}
        },
        "required": ["sku", "quantity"]
      }
    },
    "currency": {"type": "string", "enum": ["VND", "USD"]}
  },
  "required": ["customer_id", "items", "currency"]
}
~~~

A validator can check whether a JSON instance conforms to the schema. The application then deserializes it into static types for processing.

### 3.3. Why do we need both?

Static types assist developers and compilers. Runtime schemas validate data at boundaries the compiler does not control, such as network requests or files generated by external systems.

A valid Java class does not prove incoming external JSON has the right structure. Conversely, JSON passing schema validation does not guarantee all domain invariants are satisfied.

## 4. Distinguishing parse, validate, map, and serialize

A clean pipeline separates steps:

| Step | Question | Example |
|---|---|---|
| Parse | Can text be converted to structure? | JSON text to tree |
| Validate | Does structure satisfy schema? | `quantity` is a positive integer |
| Map | Convert to which type for processing? | `CreateOrderRequest` to `CreateOrderCommand` |
| Normalize | Should representation be standardized? | Trim codes, normalize currency |
| Transform | What business result is produced? | Compute subtotal |
| Serialize | Represent result in which interchange format? | Record to JSON |
| Validate output | Does result match published contract? | Response does not omit `orderId` |

Frameworks may combine these steps, but separating them conceptually helps pinpoint root causes when errors occur.

### 4.1. Successful parsing does not mean valid data

The following JSON is syntactically valid:

~~~json
{"quantity": -5}
~~~

Yet it may violate a schema requiring `quantity` to be a positive integer.

### 4.2. Successful validation does not mean business success

A `customerId` may match the format yet not exist. A product code may be valid yet discontinued. A schema does not query the system to verify state-dependent conditions.

### 4.3. Mapping is not validation

A mapper might drop unknown fields, replace `null` with defaults, or coerce types. If mapping happens before validation, bad data can be masked. Explicitly define which conversions are policy and which are acceptance conditions.

## 5. Designing the input schema

The input schema should precisely describe what producers are allowed to send while staying flexible enough to support clients and older versions.

### 5.1. Field types

Common types:

- `string`: codes, names, text;
- `integer`: quantities, retry counts;
- `number`: numeric quantities;
- `boolean`: on/off flags;
- `object`: nested structures;
- `array`: ordered lists;
- `enum`: finite sets of values.

Do not use `string` for everything just because JSON makes it easy. Explicit types help validators and consumers detect invalid data.

### 5.2. Required, optional, and nullable

Three states must be distinguished:

- **Required:** the property must be present.
- **Optional:** the property may be absent.
- **Nullable:** the property may be present with a `null` value.

Optional does not imply nullable. In JSON Schema, a property may be omitted from `required`, yet if present it must still satisfy its type. To allow `null`, the schema must allow type `null`.

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {"type": ["string", "null"]}
  }
}
~~~

In this example `nickname` may be absent; if present, it may be a string or `null`.

### 5.3. Default values

A schema can document `default` metadata, yet not every validator inserts that value into instances. The JSON Schema `default` keyword is typically an annotation; the application or library must actively apply defaults.

Decide where defaults are applied:

- at the API adapter;
- in the mapper to command;
- in the constructor/domain factory;
- in the database.

Avoid having multiple layers apply defaults in conflicting ways.

### 5.4. Unknown fields

When receiving an object with properties undeclared in the schema, the system can:

- reject;
- ignore;
- preserve as extension data;
- emit a warning.

JSON Schema provides `additionalProperties` and `unevaluatedProperties` to control unknown fields depending on the dialect. Strict policies catch typos, while tolerant policies help older consumers when producers add new fields. Choose based on compatibility needs.

### 5.5. Formats and units

Certain values must be explicitly specified:

- whether timestamps are UTC or carry an offset;
- whether dates are date-only or date-time;
- whether monetary amounts are decimals or integers in smallest currency units;
- whether lengths are meters or centimeters;
- whether identifiers are case-sensitive.

Declaring `number` or `string` alone is insufficient to convey these semantics. Field names, schema descriptions, and domain types should state units and rules clearly.

## 6. Designing the output schema

Output schemas typically require high stability because multiple consumers depend on them.

A response may look like:

~~~json
{
  "order_id": "O-9001",
  "status": "accepted",
  "total": {
    "amount": "4500.00",
    "currency": "USD"
  },
  "created_at": "2026-12-09T10:30:00Z"
}
~~~

A corresponding output schema can declare:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "order_id": {"type": "string", "minLength": 1},
    "status": {
      "type": "string",
      "enum": ["accepted", "pending", "rejected"]
    },
    "total": {
      "type": "object",
      "properties": {
        "amount": {
          "type": "string",
          "pattern": "^-?[0-9]+\\.[0-9]{2}$"
        },
        "currency": {
          "type": "string",
          "enum": ["VND", "USD"]
        }
      },
      "required": ["amount", "currency"],
      "additionalProperties": false
    },
    "created_at": {"type": "string", "format": "date-time"}
  },
  "required": ["order_id", "status", "total", "created_at"],
  "additionalProperties": false
}
~~~

The pattern above illustrates a decimal string with exactly two digits after the dot; actual scale rules must match each currency. If `format: "date-time"` is mandatory, verify the validator enables format assertion mode.

### 6.1. Publish only necessary data

Output DTOs should contain only information consumers need. Do not directly serialize domain or persistence entities if they contain:

- password hashes or credentials;
- internal state;
- lazy relationships to many other objects;
- internal audit fields not meant to be public;
- private data outside the API contract.

### 6.2. Use meaningful output types

Instead of returning a map holding unclear values:

~~~java
Map<String, Object> result;
~~~

use records or classes with specific field names:

~~~java
public record MoneyView(String amount, String currency) {
}

public record OrderResponse(
        String orderId,
        String status,
        MoneyView total,
        Instant createdAt) {
}
~~~

Concrete types help the compiler, IDE, and consumers understand the contract clearly.

### 6.3. Error outputs also need schemas

API errors should have a stable structure, for example:

~~~json
{
  "code": "order.item.quantity.invalid",
  "message": "Quantity must be greater than 0",
  "field": "items[0].quantity",
  "trace_id": "req-7f31"
}
~~~

Consumers should rely on stable `code` values for handling; `message` is for display and may be localized. Do not force clients to parse prose text to drive logic.

## 7. Intermediate types: designing for subsequent processing steps

An intermediate type is not a copy of the input. It represents data after passing through transformation and validation steps.

Example input:

~~~json
{
  "customer_id": " C-1024 ",
  "requested_at": "2026-12-09T17:30:00+07:00",
  "items": [
    {"sku": "keyboard-01", "quantity": 2}
  ]
}
~~~

Intermediate model:

~~~java
public record OrderCommand(
        CustomerId customerId,
        Instant requestedAt,
        List<OrderLine> items) {
}

public record OrderLine(ProductCode productCode, PositiveQuantity quantity) {
}
~~~

The mapper can trim customer ID, convert the timestamp to `Instant`, normalize the product code, and construct `PositiveQuantity` only when quantity is positive.

### 7.1. Intermediate representations should make invariants explicit

If every `OrderLine` in processing must have a positive quantity, express that invariant in the type or constructor:

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

Once `PositiveQuantity` is successfully constructed, downstream steps do not need to repeat the same check everywhere. This embeds invariants into the data structure.

### 7.2. Intermediate types can hold enriched data

An enrichment step can look up `Product` to attach price and category:

~~~java
public record PricedOrderLine(
        ProductCode code,
        PositiveQuantity quantity,
        Money unitPrice) {
}
~~~

This type expresses that the price was determined when constructing the object. It differs from the input contract because clients must not supply `unitPrice` if pricing is system-determined.

### 7.3. Avoid putting unvalidated state into validated types

Do not construct a valid `OrderCommand` filled with placeholder values hoping a later step fixes them. Use separate types for raw input and validated commands, or use validation results capable of holding errors.

## 8. Raw types, validated types, and domain types

A system can organize data into layers:

| Layer | Example | Meaning |
|---|---|---|
| Raw input | `String`, JSON tree, byte array | Untrusted data |
| Parsed input | `CreateOrderRequest` | Has structure and basic types |
| Validated command | `CreateOrderCommand` | Satisfies input contract |
| Domain model | `Order`, `Money`, `CustomerId` | Expresses business concepts and invariants |
| Output DTO | `OrderResponse` | Published data for consumers |
| Serialized output | JSON bytes | Transport representation |

Not every application needs every layer. For small endpoints, a request DTO can serve as both parsed input and validated command. For systems with multiple data sources or complex rules, separating layers keeps protocol details from leaking into the domain.

### 8.1. Value objects make types more specific

`String` can represent email, customer ID, product code, or currency. The compiler cannot distinguish them if all are `String`.

Value object:

~~~java
public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("customer id is required");
        }
    }
}
~~~

This reduces mixing up data types and centralizes rules in one place.

### 8.2. Do not create a new type for every primitive

Specific types are helpful when they express a concept or invariant. Creating wrappers with no semantics or behavior that merely complicate code may not pay off.

## 9. Nested schemas and collections

Inputs/outputs often contain nested objects and lists. Schemas should reuse sub-definitions instead of duplicating structures.

JSON Schema example using `$defs`:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "lineItem": {
      "type": "object",
      "properties": {
        "sku": {"type": "string", "minLength": 1},
        "quantity": {"type": "integer", "minimum": 1}
      },
      "required": ["sku", "quantity"],
      "additionalProperties": false
    }
  },
  "type": "object",
  "properties": {
    "customer_id": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {"$ref": "#/$defs/lineItem"}
    }
  },
  "required": ["customer_id", "items"],
  "additionalProperties": false
}
~~~

### 9.1. Schema reuse has limits

A `LineItem` in a request might contain only `sku` and `quantity`. A `LineItem` in output might also include `unitPrice`, `discount`, and `total`. Sharing one schema solely because of matching names can cause input to accidentally accept internal fields or output to omit data.

Reuse definitions when semantics and lifecycles truly match—not merely based on current shape.

### 9.2. Ordered vs. unordered collections

Arrays typically preserve order. Sets express uniqueness without necessarily implying business order. Maps express key-value pairs. When converting between types, decide:

- does order matter?
- how are duplicate elements handled?
- are keys unique?
- must the result have a deterministic sort order?

Do not convert a `List` to a `Set` just to deduplicate if deduplicating alters input meaning.

## 10. Union types and multi-shape data

A field or object may take one of several shapes.

For example, a payment source can be a card or a bank transfer:

~~~json
{
  "method": "card",
  "token": "tok_abc123"
}
~~~

or:

~~~json
{
  "method": "bank_transfer",
  "account_reference": "BA-991"
}
~~~

### 10.1. Discriminated unions

The `method` field acts as a discriminator. It indicates which variant the object belongs to.

In JSON Schema, `oneOf` combined with `const` can be used:

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "method": {"const": "card"},
        "token": {"type": "string", "minLength": 1}
      },
      "required": ["method", "token"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "method": {"const": "bank_transfer"},
        "account_reference": {"type": "string", "minLength": 1}
      },
      "required": ["method", "account_reference"],
      "additionalProperties": false
    }
  ]
}
~~~

Consumers read `method` and process the corresponding variant. A clear discriminator avoids ambiguous objects mixing fields from multiple variants.

### 10.2. Unions in Java

Java lacks general algebraic data types like some functional languages, but sealed interfaces and records can model them:

~~~java
public sealed interface PaymentSource
        permits CardSource, BankTransferSource {
}

public record CardSource(String token) implements PaymentSource {
}

public record BankTransferSource(String accountReference)
        implements PaymentSource {
}
~~~

Pattern matching or `switch` over sealed hierarchies lets the compiler help check known variants. When a new subtype is added, exhaustive handlers may need updating.

## 11. Null, absent, and unknown states

A field without a value can carry several meanings:

- not sent;
- sent with `null`;
- unknown;
- not applicable;
- known not to exist;
- present but empty.

Lumping all of these into `null` can lose essential information.

### 11.1. PATCH and the difference between absent and null

In an update API:

~~~json
{}
~~~

may mean leave `nickname` unchanged.

~~~json
{"nickname": null}
~~~

may mean clear `nickname`.

~~~json
{"nickname": ""}
~~~

may mean set `nickname` to the empty string, if the contract allows.

A DTO using a plain nullable `String` cannot distinguish absent from explicit `null` after deserialization. Use a wrapper like `JsonNullable`, a tri-state type, or a dedicated representation if update semantics require the distinction.

### 11.2. Optional does not automatically solve every case

Java `Optional<T>` typically represents an absent return value or internal API value. It does not automatically distinguish absent, `null`, and empty in every serializer. Verify framework binding semantics and design DTOs according to the contract.

### 11.3. Do not use null to represent multiple business states

If a field has states `pending`, `approved`, `rejected`, `unknown`, use an enum or sealed type. A single `null` cannot explain which state occurred.

## 12. Type conversion and data normalization

The mapper translates representations across layers. A good conversion has clear rules, is testable, and does not silently lose information.

For example:

| Input | Intermediate | Rule |
|---|---|---|
| `customer_id` as string | `CustomerId` | Trim and check non-empty |
| Timestamp with offset | `Instant` | Convert to an absolute point in time |
| `quantity` integer | `PositiveQuantity` | Must be greater than 0 |
| `currency` string | `Currency` | Parse into supported currency set |
| `amount` decimal string | `Money` | Parse accurately and attach currency |

### 12.1. Type coercion is not validation

Converting string `"12"` to integer may succeed, but what about `"12.5"`? Empty string? Out-of-range integer? Coercion policy must be explicit:

- strict: reject if type does not match;
- coercive: allow rule-based conversion;
- tolerant: preserve raw value and emit diagnostics.

For public APIs, strict typing is usually more predictable. If coercion is accepted, document and test it explicitly.

### 12.2. Monetary amounts

Do not use binary floating point for money calculations needing decimal precision. Use `BigDecimal` paired with currency:

~~~java
public record Money(BigDecimal amount, Currency currency) {
}
~~~

Exchange schemas can use decimal strings or integers in minor units. What matters is specifying scale, rounding mode, and currency; never leave consumers guessing.

### 12.3. Dates and times

`LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `Instant` carry different meanings:

- `LocalDate`: calendar date, without time or timezone.
- `LocalDateTime`: local date and time, without an offset.
- `OffsetDateTime`: date and time with an offset.
- `Instant`: a point on the UTC timeline.

Output schemas should state format and timezone semantics explicitly. Converting `LocalDateTime` to `Instant` requires a specific timezone and cannot be inferred unambiguously.

## 13. Mapping between schemas and types

Many ecosystems can generate types from schemas or schemas from types.

### 13.1. Schema-first

In schema-first:

1. Design OpenAPI, JSON Schema, Avro, or Protobuf.
2. Review and version the contract.
3. Generate model/client/server interfaces.
4. Implement business logic.
5. Test real data against the schema.

The advantage is producers and consumers can inspect a single contract before writing code. The risk is auto-generated models may not express all domain invariants.

### 13.2. Code-first

In code-first:

1. Define Java/Kotlin/TypeScript types.
2. Use annotations or reflection to generate schemas/docs.
3. Publish the contract.
4. Test the generated schema.

The advantage is reduced duplication between code and docs. The risk is changing a class or annotation may unintentionally alter the public contract.

### 13.3. Verifying generated schemas

Do not assume a code-generated schema is always right. Verify:

- `required` and `nullable`;
- enum values;
- field naming strategy;
- date/time formats;
- polymorphism;
- defaults and unknown-field behavior;
- schema versions and reference resolution.

## 14. Common schema systems

Each format fits a set of needs.

| Tool | Common goal | Key considerations |
|---|---|---|
| JSON Schema | Validate JSON structure and values | Dialect, format assertions, composition |
| OpenAPI Schema | Describe API requests/responses | OpenAPI version and JSON Schema subset |
| Avro | Record schemas and serialization in data pipelines | Schema registry, reader/writer resolution |
| Protocol Buffers | Message contracts and code generation | Field numbers, reserved fields, wire compatibility |
| SQL DDL | Table schemas and data constraints | `NULL` semantics, migrations, transactions |
| CUE | Combine structure, types, and constraints | Evaluation and unification |
| TypeScript types | Static typing during client development | Does not automatically validate runtime JSON |

### 14.1. JSON Schema

Fits JSON data, API requests/responses, and configuration. Can describe types, `required`, enums, ranges, patterns, arrays, and composite structures.

### 14.2. OpenAPI

OpenAPI describes the entire HTTP interface, including paths, methods, parameters, request bodies, responses, and security. Schemas are part of the API contract; pay attention to differences across OpenAPI versions when using keywords.

### 14.3. Avro

Avro uses writer schemas and reader schemas to serialize/deserialize records. Schema resolution allows a newer reader to read data from an older writer in compatible cases. Defaults and field additions must follow Avro rules.

### 14.4. Protocol Buffers

Protobuf uses field numbers in the wire format. When modifying messages, never reuse deleted field numbers; reserve removed field numbers/names. Changing field types or data meaning can break compatibility even when code compiles.

### 14.5. SQL schemas

SQL DDL defines tables, columns, keys, constraints, and indexes. Database schemas protect invariants at storage, yet do not replace API contracts because the two boundaries serve different goals.

## 15. Schema evolution and compatibility

Schemas change when products add fields, drop fields, change types, or alter semantics. A safe change for a producer can break consumers.

### 15.1. Backward compatibility

A new schema is backward-compatible if new consumers can read data written under the old schema according to the format's rules.

For example, adding an optional field with an appropriate default is usually more compatible than adding a required field without a default.

### 15.2. Forward compatibility

A new schema is forward-compatible if old consumers can read data written under the new schema. This typically requires old consumers to ignore unknown fields or the format to tolerate unknown fields.

### 15.3. Full compatibility

Full compatibility typically requires both backward and forward directions. Exact definitions depend on the schema registry and serialization format; consult the policy of the tool in use.

### 15.4. Safer vs. riskier changes

| Change | Typical risk |
|---|---|
| Add optional field | Usually low risk if consumers handle unknown fields |
| Add required field | Old consumers/producers may fail to supply it |
| Remove field | Old consumers may still read it |
| Rename field | Equivalent to removing and adding |
| Change type | Easily breaks serialization and clients |
| Narrow enum | Producers may send removed values |
| Widen enum | Strict consumers may reject new values |
| Change unit or semantics | Dangerous even when type is unchanged |

### 15.5. Type compatibility does not guarantee semantic compatibility

Changing `amount` from VND to thousands of VND while keeping type `integer` causes no compiler error. This is a semantic change. Schemas should state units explicitly, or use field names/structures expressing the unit.

## 16. Contract versioning

There are several ways to version:

- URL versions such as `/v1/orders`;
- header or media type versions;
- version field inside messages;
- schema registry versions;
- event type versions.

Not every change requires a new endpoint version. Compatible optional fields can be added, whereas semantic changes or field removals typically need a transition plan.

### 16.1. Expand and contract

A safe migration workflow can include:

1. Expand the schema to accept both old and new forms.
2. Deploy consumers able to read both.
3. Switch producers to write the new form.
4. Monitor data and consumers still using old fields.
5. Stop writing the old form.
6. After a transition period, remove old fields in an appropriate version.

### 16.2. Deprecation

Mark old fields as deprecated, announce sunset dates, and provide replacement fields. Do not remove them immediately upon adding new fields while consumers have not migrated.

### 16.3. Schema registry

In event-driven systems, a schema registry can store schema versions and check compatibility before producers register new schemas. Registries catch risky changes early but do not replace integration testing with real consumers.

## 17. Type narrowing and boundary validation

Raw data types are usually too broad. Validation narrows the value domain so downstream steps can rely on stronger types.

TypeScript example:

~~~typescript
type RawRequest = {
  quantity: unknown;
};

type ValidRequest = {
  quantity: number;
};

function parseQuantity(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value <= 0) {
    throw new Error("quantity must be a positive integer");
  }
  return value;
}
~~~

Once `parseQuantity` returns, callers can trust the value is a positive integer. In larger codebases, return structured errors instead of throwing plain strings.

### 17.1. Validation produces evidence

Validation results can be viewed as evidence that data satisfies a set of predicates. However, that evidence holds only if the data is not mutated afterward.

Immutable records, value objects, or copying validated data prevent mutable objects from being altered after validation.

### 17.2. Do not validate and then keep using raw input

A common mistake is validating one object and then continuing to use a separate raw object or data mutable from external sources. Construct the validated command from the checked data itself and pass that command downstream.

## 18. Schemas and declarative processing pipelines

In a declarative pipeline, each step can declare its input type and output type:

~~~text
RawJson
  -> ParsedRequest
  -> ValidatedCommand
  -> EnrichedOrder
  -> PricedOrder
  -> OrderResponse
  -> JsonOutput
~~~

Each transformation can be expressed as a function:

~~~text
f: A -> B
parse: RawJson -> Result<ParsedRequest, ParseError>
validate: ParsedRequest -> Result<ValidatedCommand, ValidationErrors>
price: EnrichedOrder -> PricedOrder
~~~

Making input and output types explicit allows step-by-step pipeline checking, rather than one large function taking an arbitrary map and returning another map.

### 18.1. Composing steps

If steps return `Result`/`Either`, they can be composed via `map`/`flatMap` so errors propagate through the pipeline without deep nested `if` statements.

~~~java
Result<ParsedRequest, ParseError> parsed = parse(rawJson);
Result<ValidatedCommand, ValidationErrors> validated =
        parsed.flatMap(this::validate);
Result<EnrichedOrder, LookupError> enriched =
        validated.flatMap(this::enrich);
~~~

This illustrates result data types. Standard Java has no built-in `Result` type; applications can use sealed interfaces, libraries, or custom types.

### 18.2. Dedicated error types

`ParseError`, `ValidationErrors`, and `LookupError` represent different failure classes. Classification helps the API adapter decide which errors are client input mistakes, which are missing reference data, and which are dependency failures.

## 19. Testing schemas and type mappings

Testing should cover valid data, boundary data, and cross-version compatibility.

### 19.1. Positive cases

Valid instances prove the schema is not overly strict:

- all required fields present;
- values within domain;
- valid union variants;
- optional fields absent;
- properly structured nested data.

### 19.2. Negative cases

Invalid instances prove the schema is not overly permissive:

- wrong types;
- missing required fields;
- disallowed nulls;
- unknown enum values;
- out-of-range numbers;
- empty arrays when at least one element is required;
- objects containing disallowed properties.

### 19.3. Mapping tests

Verify input maps accurately to intermediate types:

- `snake_case` maps to the right fields;
- timestamps preserve the exact instant;
- decimals lose no precision;
- absent and `null` retain their semantics;
- unknown enums are handled per policy;
- no sensitive fields leak into output DTOs.

### 19.4. Contract tests

Producers can publish sample outputs; consumers verify that data still satisfies the contract they expect. Contract tests are valuable when multiple services deploy independently.

### 19.5. Compatibility tests

When modifying a schema:

- validate fixtures from previous versions using the new reader;
- test new producers with old consumers;
- verify defaults and unknown fields;
- verify serialization round trips;
- check schema registry policies if applicable.

## 20. End-to-end example: order from API to event

Processing flow:

1. API receives JSON request.
2. JSON Schema checks structure and value domains.
3. Request DTO maps to a validated command.
4. Domain service looks up customer and products.
5. Prices are determined by the system, never trusting client-submitted prices.
6. Order aggregate is created.
7. Output DTO is created for the HTTP response.
8. Event schema is used to emit `OrderCreated`.

### 20.1. Input contract

~~~json
{
  "customer_id": "C-1024",
  "items": [
    {"sku": "KEYBOARD-01", "quantity": 2}
  ]
}
~~~

### 20.2. Intermediate command

~~~java
public record CreateOrderCommand(
        CustomerId customerId,
        List<OrderLine> lines) {
}
~~~

The command does not contain client-supplied `unitPrice`. Prices are fetched from the catalog or pricing service.

### 20.3. Domain model

~~~java
public record OrderLine(
        ProductCode productCode,
        PositiveQuantity quantity,
        Money unitPrice) {
}
~~~

At this point, data has everything needed to compute totals and verify domain invariants.

### 20.4. Output contract

~~~json
{
  "order_id": "O-9001",
  "status": "accepted",
  "total": {
    "amount": "450000.00",
    "currency": "VND"
  }
}
~~~

### 20.5. Event contract

`OrderCreated` events can include `orderId`, `customerId`, `total`, and `occurredAt`. Event schemas must remain stable because consumers may process them later and do not deploy in lockstep with producers.

Separating input, domain, and output prevents clients from controlling internal price fields, keeps the domain independent of JSON naming, and keeps events decoupled from request structures.

## 21. Common design mistakes

- **Using one DTO across all boundaries:** internal fields can leak into input or output.
- **Treating static types as runtime validation:** external data can still be invalid.
- **Treating schema pass as business pass:** schemas do not verify database records or permissions.
- **Mixing parsing with normalization:** invalid data can be silently altered.
- **Confusing optional with nullable:** absent and `null` can mean different things.
- **Using `string` for every concept:** IDs, currencies, and codes are easily mixed up.
- **Omitting units:** identical numeric types can have different semantics.
- **Reusing schemas by name:** two structures sharing a name may have different lifecycles.
- **Lacking an output contract:** consumers become coupled to internal structures.
- **Changing types or semantics without versioning:** breaks consumers with no compile errors on the producer.
- **Validating a raw object then using different data:** validation evidence no longer applies.
- **Trusting client-sent prices or permissions:** system-determined fields must be produced in enrichment/domain steps.
- **Not testing auto-generated schemas:** annotations or naming strategies can produce wrong contracts.

## 22. Workflow for designing schemas in a data flow

1. Identify producers and consumers at each boundary.
2. Author input contracts in the transport format.
3. Specify required, optional, nullable, unknown fields, and defaults.
4. Parse and validate before executing business logic.
5. Map to intermediate types representing guaranteed invariants.
6. Enrich data from authoritative sources when needed.
7. Perform transformations on domain/intermediate types.
8. Map to separate output DTOs or event models.
9. Serialize and validate output contracts.
10. Version schemas and run compatibility tests.

~~~mermaid
flowchart TD
    A["Producer"] --> B["Input schema"]
    B --> C["Parse + validate"]
    C --> D["Validated type"]
    D --> E["Enrich / transform"]
    E --> F["Domain or intermediate type"]
    F --> G["Output mapping"]
    G --> H["Output schema"]
    H --> I["Consumer"]
    B -. "Version / compatibility" .-> J["Contract tests"]
    H -. "Version / compatibility" .-> J
~~~

## 23. Self-check exercises

### Exercise 1: Three data layers

An API accepts `email` and `password`, creates a `User` aggregate, and returns `UserResponse`. List the fields belonging to input, intermediate/domain, and output. Which field must never be returned?

### Exercise 2: Type or schema?

A Java record has a `quantity` field of type `int`. Why does the compiler not guarantee `quantity` is greater than 0? Propose an appropriate runtime schema and domain type.

### Exercise 3: Optional and nullable

For a `PATCH` API, distinguish three requests: `nickname` omitted, `nickname` set to `null`, and `nickname` set to an empty string. Design a type capable of preserving all three states.

### Exercise 4: Intermediate representation

Input contains a timestamp string with an offset and `quantity` as an integer. Design an intermediate type using `Instant` and `PositiveQuantity`; state conditions under which mapping can fail.

### Exercise 5: Discriminated union

A `Notification` can be an email or SMS. Design the discriminator, `oneOf` schema, and corresponding sealed interface.

### Exercise 6: Schema evolution

A producer adds an optional field. Analyze the conditions under which old consumers can still read it. What changes if the producer adds a required field?

### Exercise 7: Schema-first vs. code-first

Compare the two approaches for an API used by multiple teams. Propose how to verify code-generated schemas do not accidentally alter the contract.

### Exercise 8: Contract tests

Design a test verifying that an `OrderCreated` event emitted by the producer is still accepted by an older consumer version.

## 24. Key takeaways

Input schemas describe what data producers may send. Intermediate types represent parsed, validated, normalized, or enriched data so subsequent steps can rely on clear invariants. Output schemas describe data published to consumers. The three layers can differ because they serve distinct boundaries and lifecycles.

Static types support the compiler, while runtime schemas validate data crossing protocols or files. Parsing, validation, mapping, normalization, transformation, and serialization serve separate purposes. Separating them cleanly, using value objects for key invariants, distinguishing absent from `null`, managing schema versions, and testing compatibility make pipelines easier to understand, safer to change, and more reliable.
