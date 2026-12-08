# Payloads and Data Types in API DSLs

A Domain-Specific Language (DSL) typically exchanges data with applications, services, and storage systems via APIs. When sending a request or receiving a response, data is organized into a structured **payload**. A payload is not merely a JSON string; it is a contract describing the meaning, types, bounds, and interpretation rules of data between sender and receiver.

**Payloads and data types** are the foundation of a reliable API DSL. The payload defines the information transmitted, while data types define the shape and semantics of each value. A payload can contain scalars, objects, arrays, enums, dates and times, decimals, binary data, or nested structures. If the two sides interpret `null`, currency units, timezones, encoding, or schema versions differently, data can be corrupted even though the message is syntactically valid.

In a DSL, data types are typically declared in a schema or model, and then used to validate inputs, infer expression types, generate API documentation, serialize results, and validate payloads at runtime. A clear data contract helps compilers catch errors early, keeps application integrations stable, and allows systems to evolve without breaking active consumers.

## 1. What is a Payload?

### 1.1. Concept

A payload is the business data portion sent within a message. In HTTP APIs, the payload usually resides in the request body or response body. In a message broker, the payload is the content of the message. In a DSL, the payload can be the input to a rule, query data, a decision result, or an emitted event.

Request example:

~~~json
{
  "customerId": "C-102",
  "orderTotal": 1250000,
  "currency": "VND",
  "items": [
    {
      "productId": "P-10",
      "quantity": 2
    }
  ]
}
~~~

The payload above contains a customer identifier, order total, currency, and a list of products. Each field has its own type and meaning; consumers need to interpret them accurately before using the data.

### 1.2. Payload and envelope

In some protocols, a message has an envelope containing transport metadata and a payload containing the business content.

~~~json
{
  "messageId": "msg-901",
  "eventType": "OrderSubmitted",
  "occurredAt": "2026-11-15T08:30:00Z",
  "payload": {
    "orderId": "O-501",
    "customerId": "C-102",
    "total": {
      "amount": "1250000.00",
      "currency": "VND"
    }
  }
}
~~~

The envelope can contain a message ID, event type, timestamp, correlation ID, tenant, or schema version. The payload contains the domain-specific data. Separating the two parts lets the system process shared metadata without needing to understand every business structure.

### 1.3. A payload is not synonymous with the entire request

An HTTP request also includes a method, path, query parameters, headers, and authentication context. The body payload is only one part of the request. An API might read the version from a header, pagination from query parameters, and business data from the body.

### 1.4. Payloads across API styles

Payloads can appear in requests, responses, events, messages, commands, query results, or batches. Each case has different semantics. An event typically describes something that has already happened, whereas a command describes something the sender wants the system to perform.

## 2. Payload Contracts and Schemas

### 2.1. Data contract

A payload contract describes what the sender is allowed to transmit and what the receiver commits to understanding. A contract typically specifies:
- Field names and meanings.
- Data types.
- Required and optional fields.
- Nullability.
- Valid value ranges.
- Units of measurement and rounding rules.
- Date and time formats.
- Encoding rules.
- Nested structures.
- Schema version.
- Behavior when unknown fields are present.

### 2.2. Schema

A schema is a structured description of a payload. A schema can be declared using the DSL's own syntax, JSON Schema, Protocol Buffers, Avro, or another format.

Conceptual schema example:

~~~yaml
type: OrderRequest
fields:
  orderId:
    type: OrderId
    required: true
  customerId:
    type: CustomerId
    required: true
  note:
    type: String
    required: false
  items:
    type: List<OrderItem>
    required: true
    minItems: 1
~~~

### 2.3. Schema and validation

A schema can be used at design time for editor suggestions, at compile time for type checking, at build time to verify models, at runtime to validate data, and at integration time for consumers to verify responses or events.

A payload with valid JSON is not necessarily valid against the schema. For example, a `quantity` field might be a string instead of an integer, or a `currency` value might not be in the allowed enum.

### 2.4. The schema is part of the API

Schemas need to be versioned and released alongside the API. If a schema changes without updating documentation or code generators, clients may produce payloads that are no longer valid.

## 3. Primitive Data Types

### 3.1. Boolean

Boolean represents the two states `true` and `false`. It is suitable for explicit flags or conditions:

~~~json
{
  "active": true,
  "verified": false
}
~~~

Strings such as `"yes"`, `"no"`, `"true"`, or `"false"` should not be used when the contract requires a Boolean. Some systems have three-state logic due to `null` or missing; this must be clearly distinguished.

### 3.2. Integer

Integer represents whole numbers, commonly used for quantities, counts, indices, or numeric IDs. Value ranges and bit widths must be specified: 32-bit, 64-bit, unsigned if the format supports it, or arbitrary-precision integers.

Do not assume every consumer can represent very large integers accurately. In JavaScript, integers exceeding `Number`'s safe integer limit can lose precision.

### 3.3. Decimal

Decimal represents exact decimal numbers according to a defined precision and scale. It is suitable for currency, rates, or quantities requiring controlled rounding.

~~~json
{
  "unitPrice": "1250.50"
}
~~~

For financial data, representing decimals as strings can prevent consumers from converting them into binary floating point. The contract must specify precision, scale, and rounding mode.

### 3.4. Float and Double

Float and Double typically use IEEE 754 floating point. They are suitable for measurements or scientific calculations where rounding error is acceptable. They should not be used for currency when exact accuracy down to the smallest unit is required.

### 3.5. String

String represents Unicode text. The contract must specify encoding, maximum length, whether empty strings are allowed, trimming or normalization rules, patterns, and case sensitivity.

### 3.6. Bytes and binary

Binary data can be transmitted as base64 in JSON or via multipart, binary protocols, or object storage references. Size limits, MIME types, and content verification rules must be defined.

### 3.7. Domain scalar types

Not every value should be represented as a raw primitive. A DSL can define `CustomerId`, `OrderId`, `EmailAddress`, `Money`, `Percentage`, `CountryCode`, or `PostalCode`. Domain types distinguish two strings or numbers with different semantics and enable checking specialized constraints.

## 4. Composite Data Types

### 4.1. Object or record

An object contains a set of named fields:

~~~json
{
  "id": "O-501",
  "status": "PENDING",
  "total": {
    "amount": "1250000.00",
    "currency": "VND"
  }
}
~~~

The schema specifies which fields are required, each field's type, and nested structures.

### 4.2. Array and list

An array contains multiple ordered elements:

~~~json
{
  "tags": ["priority", "online", "gift"]
}
~~~

The schema needs to specify the element type, minimum/maximum count, and whether duplicate elements are allowed if uniqueness is part of the contract.

### 4.3. Map and dictionary

A map associates keys with values:

~~~json
{
  "attributes": {
    "color": "blue",
    "size": "large"
  }
}
~~~

In JSON, object keys are strings. If the DSL needs numeric or enum keys, the serializer must specify how they are converted.

### 4.4. Tuple

A tuple is a fixed-position group of values:

~~~json
[
  "C-102",
  "An",
  true
]
~~~

Tuples are compact, but easily cause confusion if consumers do not know the positional order. Records are generally better suited for public APIs because fields are named.

### 4.5. Nested objects

Payloads can contain multi-level nested objects. Depth should be capped to avoid overly complex payloads that are hard to validate or cause resource exhaustion.

### 4.6. Union and polymorphic types

A union represents one of several types:

~~~json
{
  "kind": "CARD",
  "card": {
    "last4": "1234"
  }
}
~~~

A discriminator such as `kind` indicates which branch is being used. The schema must define how unrecognized discriminators are handled so older consumers can respond safely.

### 4.7. Recursive types

A type can reference itself, such as a category tree:

~~~text
Category {
    id: CategoryId
    name: String
    children: List<Category>
}
~~~

Recursive payloads require depth and size limits. Schemas or serializers must handle reference cycles if the in-memory model allows cycles.

## 5. Required, Optional, Nullable, and Missing

### 5.1. Required

A required field must appear in the payload. If absent, validation fails. If `customerId` is required, a payload containing only `orderId` will be invalid.

### 5.2. Optional

An optional field may be omitted. Optional does not automatically mean a `null` value is accepted.

~~~json
{
  "orderId": "O-501",
  "customerId": "C-102"
}
~~~

### 5.3. Nullable

A nullable field may appear with a `null` value:

~~~json
{
  "orderId": "O-501",
  "customerId": "C-102",
  "note": null
}
~~~

### 5.4. Missing differs from null

There are three states that may need to be distinguished:
1. Field is absent from the payload.
2. Field is present with value `null`.
3. Field is present with a concrete value.

In update APIs, missing can mean keeping the existing value; `null` can mean clearing the current value; a concrete value means updating. If the system conflates missing and `null`, the API may be unable to express patch operations accurately.

### 5.5. Optional and nullable in DSL types

Can be represented as:

~~~text
note: Optional<String>
email: Nullable<String>
nickname: Optional<Nullable<String>>
~~~

Exact names and semantics depend on the type system. What matters is specifying the distinction between the absence of a value and a `null` value.

### 5.6. Default values

A field may have a default when omitted. It must be specified whether the default is applied at the client, server, compiler, or persistence layer. If multiple layers apply defaults, results can diverge.

### 5.7. Three-state booleans

If a condition can be `true`, `false`, or `unknown`, an explicit representation type should be used. Do not coerce `unknown` to `false` if doing so changes business decisions.

## 6. Enums and Domain Types

### 6.1. Enum

An enum restricts values to a defined set of choices:

~~~text
enum OrderStatus {
    DRAFT
    PENDING
    PAID
    CANCELLED
    REFUNDED
}
~~~

### 6.2. Enum representation in payloads

Enums are typically serialized as stable strings:

~~~json
{
  "status": "PAID"
}
~~~

Avoid serializing by ordinal or numeric position if the enum order might change across versions.

### 6.3. Unknown enum values

An older consumer might receive a new enum value from a newer producer. The contract must specify whether to reject, preserve the raw string, map to `UNKNOWN`, or ignore the field if safe. For events and APIs requiring forward compatibility, preserving unknown values can be useful.

### 6.4. Enums and state transitions

An enum only describes the set of values. Valid transition rules, such as `PENDING` transitioning to `PAID`, must be described separately in a state machine or business rules.

### 6.5. Value objects

A value object combines values and invariants:

~~~text
Money {
    amount: Decimal
    currency: CurrencyCode
}
~~~

Constructors or validators can ensure the amount is valid, the currency is supported, and operations do not mix incompatible units.

## 7. Numbers, Units, and Precision

### 7.1. Precision and scale

Decimals are typically described by precision and scale. For example, `Decimal(18,2)` has at most 18 digits, with 2 digits after the decimal point. The schema must specify whether inputs exceeding the scale are rounded or rejected.

### 7.2. Rounding modes

Rounding modes such as `HALF_UP`, `HALF_EVEN`, `FLOOR`, and `CEILING` can produce different results. If a payload contains calculated values, producer and consumer must agree on the rule.

### 7.3. Currency

`Money` needs an explicit currency. Do not assume every amount is in VND or that every currency has two decimal places.

### 7.4. Units of measure

Quantities such as length, weight, temperature, or duration require units:

~~~json
{
  "distance": {
    "value": "12.5",
    "unit": "KM"
  }
}
~~~

### 7.5. Conversion

Unit conversions require specifying precision and when they are applied. Currency conversion also depends on exchange rates, rate sources, and valuation timestamps.

### 7.6. Overflow and range

Schemas can set minimum, maximum, or magnitude bounds. The runtime must handle overflow according to the contract rather than letting values wrap or silently lose precision.

### 7.7. NaN and Infinity

Standard JSON does not represent `NaN` or `Infinity` as regular numbers. If the system requires these values, a dedicated encoding must be defined or they must be rejected during serialization.

## 8. Dates, Times, and Durations

### 8.1. Date

`Date` represents a calendar date, not necessarily attached to a timezone:

~~~json
{
  "dueDate": "2026-12-01"
}
~~~

### 8.2. Time

`Time` represents a time of day:

~~~json
{
  "opensAt": "09:30:00"
}
~~~

### 8.3. Timestamp or Instant

`Instant` represents an absolute point in time, typically serialized per ISO 8601/RFC 3339 with an offset or `Z`:

~~~json
{
  "occurredAt": "2026-11-15T08:30:00Z"
}
~~~

### 8.4. Local date-time

`Local date-time` has no timezone. It suits local schedules, but is insufficient to determine an instant without a timezone or regional rule.

### 8.5. Timezone

A timezone such as `Asia/Ho_Chi_Minh` contains historical and daylight saving rules for a region. An offset like `+07:00` only describes the offset at a point in time and does not fully substitute for a timezone identity.

### 8.6. Time spans

`Duration` represents a length of time; `Period` can represent calendar days/months/years. Do not equate 1 month to a fixed number of seconds.

### 8.7. Precision and testing

Timestamps can have precision to seconds, milliseconds, or nanoseconds. Producer and consumer must agree. If rules depend on the current time, pass the timestamp in the payload or inject a clock so results are reproducible.

## 9. Identifiers and Sensitive Data

### 9.1. Identifier

IDs can be represented as strings, UUIDs, or dedicated opaque types. Consumers should not infer internal structure from an ID if the contract only guarantees it as an identifier.

### 9.2. Strongly typed identifiers

`CustomerId` and `OrderId` may both serialize as strings, yet be two distinct types in the DSL. This prevents accidentally passing the wrong ID across domains.

### 9.3. Email and phone numbers

`EmailAddress` and `PhoneNumber` require validation per policy. A simple regex should not be treated as sufficient proof that an address can receive mail or a phone number is active.

### 9.4. Personal data

Payloads may contain personal data. Schemas should classify sensitive fields and specify intended purpose, access permissions, masking, and retention periods.

### 9.5. Secrets and tokens

Secrets should not be placed in ordinary business payloads or logs. Credentials must pass through dedicated authentication and secret management mechanisms.

## 10. Binary, File, and Media Payloads

### 10.1. Base64

JSON can carry binary data using base64:

~~~json
{
  "fileName": "invoice.pdf",
  "contentType": "application/pdf",
  "contentBase64": "JVBERi0xLjQK..."
}
~~~

Base64 increases data size and requires encoding/decoding. It fits small files or protocols requiring a single JSON body.

### 10.2. Multipart

Multipart allows sending metadata and binary parts separately. This suits larger files, though it requires handling boundaries, streaming, and per-part limits.

### 10.3. Object storage references

For large files, a payload can contain an object key or temporary URL. References need expiration times, access controls, and revocation mechanisms.

### 10.4. MIME types and file names

Content types describe the kind of content, but do not verify the actual content. Servers must check magic bytes or parse files safely when appropriate. User-supplied file names are untrusted data; never use them directly as filesystem paths.

### 10.5. Size and streaming

Large uploads should support streaming, quotas, timeouts, and cancellation. Do not read entire files into memory unnecessarily.

## 11. Data Types in API DSLs

### 11.1. Declaring request types

A DSL can describe a request:

~~~text
type CreateOrderRequest {
    customerId: CustomerId required
    items: List<OrderItem> minItems(1)
    note: Optional<String>
}
~~~

### 11.2. Declaring response types

~~~text
type CreateOrderResponse {
    orderId: OrderId
    status: OrderStatus
    total: Money
    createdAt: Instant
}
~~~

### 11.3. Declaring endpoints

~~~text
endpoint POST /orders {
    request: CreateOrderRequest
    response: 201 CreateOrderResponse
    errors: OrderApiError
}
~~~

This syntax is illustrative. A real DSL needs to define mappings between type declarations, HTTP statuses, headers, and serialization.

### 11.4. Different request and response types

Do not use the same type for every direction when permissions and lifecycles differ. `CreateOrderRequest` might allow clients to send `items` and `note`, whereas the response contains server-generated `orderId`, `status`, and `createdAt`.

### 11.5. Commands, queries, and events

- Command payloads request an action.
- Query payloads describe the data to retrieve.
- Event payloads describe an event that has occurred.

These kinds can share value types, yet need distinct semantics, idempotency, and retry behavior.

### 11.6. Headers and bodies

Authentication details, content negotiation, correlation IDs, or idempotency keys typically belong in headers or transport metadata. Business data belongs in the body. Do not duplicate the same information in multiple places without precedence rules.

## 12. Serialization and Deserialization

### 12.1. Serialization

Serialization converts in-memory values into a transmittable or storable representation, such as JSON, XML, or a binary format.

### 12.2. Deserialization

Deserialization reads a payload and produces typed values. It must verify structure, types, ranges, encodings, and discriminators.

### 12.3. Mapping

| DSL type | Common JSON representation |
|---|---|
| Boolean | true/false |
| Integer | number |
| Exact Decimal | string or number per contract |
| String | string |
| Date | ISO date string |
| Instant | ISO timestamp string |
| Enum | stable string |
| List<T> | array |
| Record | object |
| Binary | base64 or reference |
| Optional<T> | omitted or null per policy |

### 12.4. Canonical representation

If payloads need signing or hashing, both sides need canonicalization: field ordering, encoding, decimal numbers, Unicode normalization, and `null` representation must be defined.

### 12.5. Unknown fields and duplicate keys

Consumers may encounter new fields due to producer upgrades. Unknown fields can be ignored, preserved for round-tripping, or rejected if the schema requires strict validation. The policy should match the API type and safety requirements.

Some JSON parsers handle duplicate keys by taking the first or last value. APIs should reject duplicate keys if there is a risk of differing interpretations across components.

### 12.6. Encoding

JSON typically uses UTF-8 in API exchanges. Systems must define character sets and handle Unicode characters, combining characters, and control characters properly.

## 13. Payload Validation

### 13.1. Structural validation

Checks whether the payload is the required object, array, or scalar; required fields are present; field types are accurate; nesting is valid; and discriminators are valid.

### 13.2. Constraint validation

Checks `min`/`max`, `minLength`/`maxLength`, `pattern`, `minItems`/`maxItems`, `uniqueItems`, date/time ranges, precision, scale, and enum membership.

### 13.3. Semantic validation

A payload can satisfy the schema yet be invalid in the domain:
- Currency is unsupported for this market.
- End date is earlier than start date.
- Quantity is zero when business rules require a positive number.
- Customer does not belong to the calling tenant.
- Line totals do not match the invoice total.

Semantic validation requires the domain model and context, not just a JSON schema.

### 13.4. Phased validation

Can be divided into:
1. Parse payload.
2. Validate structure.
3. Convert to domain types.
4. Check invariants.
5. Check authorization.
6. Execute business logic.

This order prevents executing side effects before data and permissions have been verified.

### 13.5. Fail fast and collect errors

An API can stop at the first error or return a list of errors. For forms or batch imports, collecting errors lets users fix multiple errors at once. For dangerous or oversized payloads, failing fast can save resources.

### 13.6. Client and server validation

Client validation improves user experience, but does not replace server validation. Clients can be bypassed or modified; the server must always verify payloads before trusting them.

## 14. Error Payloads

### 14.1. Structured errors

APIs should return stable error payloads instead of just a plain message string:

~~~json
{
  "type": "https://api.example.com/errors/validation",
  "title": "Payload validation failed",
  "status": 400,
  "code": "INVALID_ORDER",
  "detail": "One or more fields are invalid.",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be greater than zero."
    }
  ],
  "correlationId": "req-702"
}
~~~

### 14.2. Error codes and messages

Error codes should be stable for client programmatic handling. Human-readable messages may be translated or reworded.

### 14.3. Do not disclose internals

Do not include stack traces, SQL, file paths, secrets, or internal system details in public error payloads. Record details in controlled logs and link them using a correlation ID.

### 14.4. Partial errors

For batch payloads, an API can return per-item results:

~~~json
{
  "results": [
    {"index": 0, "status": "ACCEPTED", "id": "O-1"},
    {"index": 1, "status": "REJECTED", "code": "INVALID_CURRENCY"}
  ]
}
~~~

The contract must specify whether the batch is atomic and whether a failed item affects other items.

## 15. Versioning Schemas and Payloads

### 15.1. Why is versioning needed?

Payloads are contracts between producers and consumers. When fields are added, changed, or removed, older clients can be affected. Versioning identifies the semantics of a message and manages migrations.

### 15.2. Version in path

For example, endpoints can use `/api/v1/orders` and `/api/v2/orders`. Path versions are easy to observe, but can create multiple endpoints to maintain.

### 15.3. Version in header

Media types or custom headers can be used to select versions. Negotiation and fallback behavior must be documented.

### 15.4. Version in payload

Events or files can include `schemaVersion`:

~~~json
{
  "schemaVersion": 2,
  "eventType": "OrderSubmitted",
  "payload": {
    "orderId": "O-501"
  }
}
~~~

### 15.5. Schema registry

A schema registry stores schemas by subject and version, supporting compatibility checks on publication. Producers and consumers can look up the corresponding schema to serialize and deserialize.

### 15.6. Do not confuse schema version with API version

An API version can encompass endpoints, auth, and behavior, whereas a schema version only describes data structure. They are related, but do not necessarily match.

## 16. Backward and Forward Compatibility

### 16.1. Backward compatibility

A newer consumer can read payloads produced by an older producer. For example, a newer consumer supports an optional field absent in older payloads.

### 16.2. Forward compatibility

An older consumer can read payloads produced by a newer producer if it ignores unknown fields and encounters no breaking semantic changes.

### 16.3. Changes typically less breaking

- Adding an optional field with a clear default.
- Adding non-required metadata.
- Expanding an enum if consumers handle unknown values.
- Adding a new endpoint while keeping the old endpoint.

Compatibility depends on parsers, schema policies, and how consumers use the data.

### 16.4. Changes typically breaking

- Removing a field in active use.
- Renaming a field.
- Changing a field's data type.
- Changing required to optional or vice versa in an incompatible direction.
- Changing nullability.
- Changing units or rounding.
- Changing semantics without changing structure.
- Changing discriminators or enum codes.

### 16.5. Expand-contract

A migration strategy:
1. Add the new field, keeping the old field.
2. Producer writes both during the transition period.
3. Consumers switch to the new field.
4. Monitor older consumers.
5. Stop writing the old field once all consumers have migrated.
6. Remove the old field in a major version or new schema.

### 16.6. Compatibility tests

Test producer/consumer version pairs: old producer with new consumer; new producer with old consumer; payloads missing optional fields; payloads with unknown fields; new enum values; decimals or timestamps at new precisions.

## 17. Payloads in Event-Driven Systems

### 17.1. Event payloads

Events describe occurrences that have happened:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-15T08:30:00Z",
  "schemaVersion": 1,
  "payload": {
    "orderId": "O-501",
    "amount": "1250000.00",
    "currency": "VND"
  }
}
~~~

### 17.2. Immutable events

Events are typically treated as immutable historical data. When schemas change, old events should not be silently edited; consumers may need upcasters or adapters to read multiple versions.

### 17.3. Command payloads

Commands request an action to be performed. They may need an idempotency key, actor, and deadline. Commands typically undergo different authorization than events.

### 17.4. Correlation and causation

Correlation IDs link messages within a workflow. Causation IDs indicate which message caused the current event. They typically belong to envelope metadata.

### 17.5. Event ordering and duplicate delivery

If event order matters, a partition key, sequence number, or aggregate version is needed. Timestamps alone are not always enough to establish order. Message brokers can deliver events more than once; consumers need idempotency or deduplication by event ID when side effects must not repeat.

## 18. Large Payloads and Batches

### 18.1. Batch payloads

Batches group multiple items to reduce overhead:

~~~json
{
  "batchId": "batch-22",
  "items": [
    {"externalId": "A1", "quantity": 2},
    {"externalId": "A2", "quantity": 5}
  ]
}
~~~

### 18.2. Atomic and partial success

The API must specify whether a batch is atomic or each item is independent. If one item fails, does the entire batch roll back or do valid items still get processed?

### 18.3. Size limits

Set limits on total body bytes, item count, JSON depth, string length, field count, and binary size.

### 18.4. Pagination

Large response payloads should support page size, cursors, or continuation tokens. Cursors should be treated as opaque and may expire.

### 18.5. Streaming and compression

For large data, streaming avoids holding the entire body in memory. Timeouts, cancellation, backpressure, and total data caps must be supported. Compression reduces transmission size, but can introduce decompression bomb risks; limit both compressed size and decompressed size.

## 19. Payload Security

### 19.1. Validate every input

Do not trust payloads from clients, message brokers, or file imports. Validate structure, types, value ranges, and permissions before processing.

### 19.2. Mass assignment

Do not map every field in a payload directly onto a domain object or database entity. Clients could send internal fields such as `isAdmin`, `approvedBy`, or `balance`. Only allow fields exposed in the request schema.

### 19.3. Injection

Payloads may contain data used in SQL, expressions, templates, or commands. Use parameterized queries and safe APIs; never concatenate input strings into executable statements.

### 19.4. Path traversal

File names or paths in payloads must be normalized and restricted to permitted storage areas.

### 19.5. Oversized and deeply nested payloads

Limit size, depth, and element counts to prevent exhausting CPU, memory, or stack space.

### 19.6. Sensitive data

Do not log full payloads by default. Mask or omit tokens, passwords, payment data, and personal information.

### 19.7. Authorization

A payload may contain `customerId` or `tenantId`, but a client sending an ID does not prove they have permission to access it. The server must verify permissions on the resource.

### 19.8. Replay and idempotency

For commands with side effects, use nonces, timestamps, idempotency keys, or appropriate replay protection mechanisms.

### 19.9. Content type and parser safety

Verify `Content-Type`, bound parsers, and reject unsupported formats. Do not automatically deserialize arbitrary types from untrusted payloads.

## 20. Performance and Payload Optimization

### 20.1. Right-sized payloads

Send only the fields consumers need. Overly wide payloads increase bandwidth, latency, serialization cost, and data exposure risk.

### 20.2. Projection and denormalization

APIs or query DSLs can support field selection to return partial records. Denormalization can reduce the number of requests, but increases size and the risk of inconsistent data.

### 20.3. Binary formats and compression

Binary serialization can shrink size and speed up parsing, though it requires schema management and debugging tools. Compression helps with large payloads; measure CPU and latency after decompression.

### 20.4. Caching

Cache keys must account for resource identity, schema version, tenant, authorization, and query parameters affecting results. Do not cache sensitive responses under underspecified keys.

### 20.5. Payload size budgets

Size budgets can be set per endpoint or event. Monitor P50/P95/P99 rather than only averages to catch outlier payloads.

## 21. Data Types and Code Generation

### 21.1. Generating client models

From a schema, tools can generate classes or types for Java, TypeScript, Kotlin, or other languages. Generated types reduce mistakes in field names and types.

### 21.2. Type mapping

| DSL type | Illustrative Java | Illustrative TypeScript |
|---|---|---|
| Boolean | boolean/Boolean | boolean |
| Integer | int/long | number or bigint |
| Decimal | BigDecimal | string or decimal library |
| String | String | string |
| Instant | Instant | string/Date wrapper |
| List<T> | List<T> | T[] |
| Optional<T> | Optional<T> | T or undefined per contract |
| Record | class/record | interface/type |
| Enum | enum | string union/enum |

Actual mappings must consider nullability and wire format, not only target language types.

### 21.3. Generated validators and documentation

Schemas can generate validators to check required fields, ranges, enums, and nested structures. Complex business rules still require dedicated logic. The same schema can also produce API references, payload examples, and data type documentation.

### 21.4. Generated code and compatibility

When a schema changes, generated code must be regenerated and tested. Do not manually edit generated files if changes will be overwritten on the next generation run.

## 22. Testing Payloads and Data Types

### 22.1. Schema tests

Verify valid payloads are accepted and invalid-schema payloads are rejected with the right error codes.

### 22.2. Boundary tests

Test empty strings and max lengths; numbers at min/max and beyond bounds; decimals with exact scale and exceeding scale; empty arrays, `minItems`, and `maxItems`; dates before, on, and after limits; payloads at and exceeding byte limits.

### 22.3. Null/missing tests

Separately test omitted fields, `null` fields, populated fields, and default application.

### 22.4. Serialization round-trip

Serialize and then deserialize a value and compare semantics:

~~~text
decode(encode(value)) == value
~~~

For types with precision or normalization, equality must follow the contract rather than necessarily comparing bytes or object identity.

### 22.5. Compatibility tests

Run payloads from older producer versions against newer consumer versions and vice versa across the supported matrix.

### 22.6. Fuzz and property-based tests

Fuzz parsers and deserializers with malformed data to catch crashes, parser ambiguities, memory exhaustion, or Unicode bugs. Generate diverse valid values per schema, then verify serializers/deserializers preserve data and validators do not falsely reject them.

### 22.7. Contract and security tests

Consumer-driven contract tests verify producers provide the fields and semantics consumers use. Security tests should try disallowed fields, oversized payloads, high nesting depths, duplicate keys, injection strings, path traversal, and sensitive data in logs.

## 23. Comprehensive Example: Order Creation API

### 23.1. Domain schema

~~~text
type Money {
    amount: Decimal(18,2)
    currency: CurrencyCode
}

type OrderItemRequest {
    productId: ProductId
    quantity: Integer min(1) max(1000)
    unitPrice: Money
}

type CreateOrderRequest {
    customerId: CustomerId
    items: List<OrderItemRequest> minItems(1)
    note: Optional<String>
}

type CreateOrderResponse {
    orderId: OrderId
    status: OrderStatus
    total: Money
    createdAt: Instant
}
~~~

### 23.2. Request payload

~~~json
{
  "customerId": "C-102",
  "items": [
    {
      "productId": "P-10",
      "quantity": 2,
      "unitPrice": {
        "amount": "125000.00",
        "currency": "VND"
      }
    }
  ],
  "note": "Deliver during business hours"
}
~~~

### 23.3. Response payload

~~~json
{
  "orderId": "O-501",
  "status": "PENDING",
  "total": {
    "amount": "250000.00",
    "currency": "VND"
  },
  "createdAt": "2026-11-15T08:30:00Z"
}
~~~

### 23.4. Validation and idempotency

The server checks that `customerId` exists and the caller is authorized to place the order; `items` is non-empty; `quantity` is an integer within the allowed range; `unitPrice` has a valid currency; `note` does not exceed the length limit. If the client retries the request due to a timeout, an idempotency key helps avoid creating two orders.

## 24. Example: OrderPaid Event Payload

### 24.1. Event contract and payload

~~~text
event OrderPaid {
    eventId: EventId
    occurredAt: Instant
    orderId: OrderId
    amount: Money
    paymentMethod: PaymentMethod
}
~~~

~~~json
{
  "eventId": "evt-1001",
  "schemaVersion": 1,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-15T08:30:00Z",
  "payload": {
    "orderId": "O-501",
    "amount": {
      "amount": "250000.00",
      "currency": "VND"
    },
    "paymentMethod": "CARD"
  }
}
~~~

### 24.2. Consumer behavior

The consumer verifies the schema version, event ID, type, and access permissions. If a duplicate event arrives, it checks idempotency before executing side effects.

### 24.3. Schema evolution

If an optional `paymentReference` field is added, older consumers must ignore unknown fields or use an appropriate schema version. Do not change `amount` from `Decimal` to `Float` without a migration plan.

## 25. Common Mistakes

### 25.1. Checking only JSON syntax

Successful JSON parsing does not mean a payload has the right types, complete fields, or business validity. Schema and semantic validation are required.

### 25.2. Using String for everything

Representing dates, money, IDs, and statuses as arbitrary strings loses type safety and forces each consumer to parse them independently.

### 25.3. Using Float for money

Floating point can introduce precision errors. Use `Decimal` or integers in minor units with an explicit contract.

### 25.4. Not distinguishing missing and null

Update APIs may need two distinct meanings: leave field unchanged and clear field. Represent them explicitly.

### 25.5. Using enum ordinals

Changing enum order can cause old data to be interpreted as a different state. Use string codes or published stable numeric codes.

### 25.6. Not versioning schemas

Producers and consumers can be deployed on mismatched versions without knowing which payloads are supported.

### 25.7. Allowing unknown fields indiscriminately

Ignoring unknown fields can be useful, but for fields controlling permissions or critical decisions, ignoring them can cause misinterpretation. Set policies by payload kind.

### 25.8. Not bounding payloads

Oversized or overly deep bodies can exhaust resources. Set quotas and timeouts.

### 25.9. Logging full payloads

Logs can expose sensitive data. Mask them or log only necessary metadata.

### 25.10. Sharing request and response types

Requests and responses have different write permissions, lifecycles, and fields. Separating types prevents clients from sending fields only the server should set.

### 25.11. Not testing compatibility

Small schema changes can break older clients. Run compatibility tests and controlled rollouts.

## 26. Workflow for Designing Payload Contracts

A practical workflow can include:
1. Identify message purpose: request, response, command, query, event, or batch.
2. Identify consumers and producers: who creates, who reads, and what the data lifecycle is.
3. Design shape: scalar, record, array, map, tuple, or union.
4. Choose domain types: `Money`, ID, `Date`, `Instant`, enums, and value objects.
5. Define required/optional/null: document the semantics of missing and `null`.
6. Set constraints: range, length, precision, scale, item count, and patterns.
7. Define serialization: JSON, binary, encoding, date format, and decimal representation.
8. Define validation: structural, semantic, authorization, and error mapping.
9. Version the schema: define compatibility policies and migrations.
10. Review security: sensitive data, size limits, injection, and replay.
11. Create examples and docs: valid, invalid, and error response payloads.
12. Generate types and validators if using code generation.
13. Write contract tests: serialization round-trip, boundaries, and compatibility.
14. Monitor operations: payload sizes, validation errors, schema versions, and consumer adoption.

## 27. Self-Assessment Questions

1. How does a payload differ from an envelope and from an entire HTTP request?
2. What must a payload contract describe beyond data types?
3. Distinguish `Integer`, `Decimal`, and floating point.
4. Why should `Money` contain both `amount` and `currency`?
5. How do `required`, `optional`, `nullable`, and `missing` differ?
6. Why should enums not be serialized by ordinal?
7. What concepts do `Date`, `LocalDateTime`, and `Instant` represent?
8. When should base64, multipart, or object storage references be used?
9. How does structural validation differ from semantic validation?
10. How should unknown fields and unknown enum values be handled?
11. How does a schema version differ from an API version?
12. How does expand-contract help change payloads safely?
13. Why do event payloads need an event ID and idempotency?
14. What limits should be placed on large payloads?
15. What does a serialization round-trip test verify?

## Conclusion

Payloads are the data exchanged between components, while data types and schemas define how that data is interpreted. An API DSL must clearly describe shape, scalar and composite types, required/optional/nullability, enums, units, precision, dates and times, binary data, and nested structures. The contract also needs to specify serialization, validation, error payloads, versioning, and compatibility between producers and consumers.

Good payload design starts from business semantics and only then chooses the wire representation. Domain types prevent confusion between values that look alike but mean different things. Schema versions and compatibility tests enable controlled evolution; size caps, server-side validation, authorization, and masking protect the system when receiving untrusted data. When payload contracts are documented and tested as part of the API DSL, services can exchange data consistently, safely, and with clean upgrade paths.
