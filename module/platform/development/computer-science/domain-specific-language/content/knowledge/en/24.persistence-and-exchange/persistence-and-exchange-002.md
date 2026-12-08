# Serialization

## 1. What is serialization?

Serialization is the process of converting a value, data structure, or program state into a sequence of bytes or formatted text so that it can be stored, transmitted over a network, or exchanged between components. The reverse process is called deserialization: reading the stored or received representation and reconstructing it into a usable value in a program.

In a DSL (Domain-Specific Language), serialization can be used for many kinds of data:

- Runtime values such as numbers, strings, dates, currencies, lists, and records.
- Configuration or business data written in the DSL.
- The AST or IR of a parsed program.
- Compiled rules, workflows, schemas, or policies.
- Execution results, session state, and information exchanged between services.

For example, a rule expressed in a DSL:

~~~text
rule high-value-order {
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

The system can serialize the rule structure into JSON for storage in a registry:

~~~json
{
  "kind": "Rule",
  "name": "high-value-order",
  "condition": {
    "kind": "GreaterThan",
    "left": { "kind": "MemberAccess", "target": "order", "member": "total" },
    "right": {
      "kind": "Money",
      "amount": "10000000",
      "currency": "VND"
    }
  },
  "action": {
    "kind": "Call",
    "name": "requireManualReview",
    "arguments": [
      { "kind": "MemberAccess", "target": "order", "member": "id" }
    ]
  }
}
~~~

Upon reloading, the system deserializes the JSON into typed nodes, which can then be inspected, displayed, or executed as a rule. Here JSON is a data representation; it does not automatically become executable DSL code.

Serialization creates a boundary between in-memory data and data that exists outside the process. Therefore, serialization design must consider structure, data types, versioning, compatibility, integrity, and safety when reading untrusted data.

## 2. How do serialization, encoding, and persistence differ?

These terms often appear together yet solve different problems:

| Concept | Purpose | Example |
|---|---|---|
| Serialization | Convert a data structure into a storable or transmittable representation | Object to JSON |
| Deserialization | Reconstruct a data structure from a serialized representation | JSON to object |
| Encoding | Transform characters or data into bytes according to a convention | UTF-8 |
| Compression | Reduce data size | gzip, zstd |
| Encryption | Protect confidentiality with cryptography | AES-GCM |
| Persistence | Save data for later reuse | Writing to a file or database |
| Transport | Move data between components | HTTP, message queue |

For example, a DSL object can be serialized to JSON text, encoded as UTF-8, compressed with gzip, and sent over HTTPS. Serialization defines the JSON structure; UTF-8 represents characters as bytes; gzip compresses bytes; TLS protects the transport channel. These are layers with distinct goals.

JSON should not be treated as an encoding, nor should serialization by itself be assumed to secure data. A JSON file can still contain secrets in readable form and can be tampered with unless an integrity protection mechanism is in place.

## 3. How does DSL serialization differ from ordinary object serialization?

A DSL typically has a data model carrying domain meaning. For instance, two values stored as strings are not necessarily interchangeable:

- `CustomerId` is a customer identifier.
- `OrderId` is an order identifier.
- `Money<VND>` is an amount of money in VND.
- `LocalDate` is a calendar date without a timezone.
- `Instant` is an absolute point in time.

If everything is serialized as a `String` or `Number` without preserving type information, the system may confuse values or lose domain constraints upon deserialization.

Example:

~~~json
{
  "customerId": "C-1024",
  "orderId": "C-1024",
  "total": 1250000
}
~~~

This representation does not state which currency `total` uses, and the two identifiers could be swapped if relying solely on string types. A richer typed representation:

~~~json
{
  "customerId": { "type": "CustomerId", "value": "C-1024" },
  "orderId": { "type": "OrderId", "value": "O-9001" },
  "total": {
    "type": "Money",
    "amount": "1250000",
    "currency": "VND"
  }
}
~~~

A schema can supply types for each field without repeating a `type` tag in every object. What matters is that the data contract preserves enough information to validate and restore domain types.

## 4. Value serialization and program serialization

In a DSL ecosystem, at least two targets must be distinguished:

### 4.1. Value serialization

Runtime values are data that a program reads or produces:

~~~text
customer = {
    id: CustomerId("C-1024"),
    active: true,
    balance: money(2500000, VND)
}
~~~

Value serialization must define how to represent Booleans, numbers, strings, dates, collections, objects, and domain types. It is commonly used in APIs, caches, messages, databases, or structured logs.

### 4.2. Program serialization

A DSL program can be represented as an AST, IR, or bytecode:

~~~text
BinaryExpression
  operator: GREATER_THAN
  left: MemberAccess(order, total)
  right: MoneyLiteral(10000000, VND)
~~~

Program serialization must store node kinds, parent-child relationships, literals, symbol references, and potentially source locations. It is commonly used in compiler caches, rule registries, IDEs, artifact distribution, or remote execution.

These two kinds of serialization have different requirements. Runtime values need to preserve data and types; an AST needs to preserve abstract syntax structure; bytecode needs to preserve the instruction contract and runtime ABI. One should not use the same unversioned format for everything merely because all of them can be represented in JSON.

## 5. Steps in the serialization process

A general workflow:

~~~mermaid
flowchart TD
    A["Object, value, or AST"] --> B["Select schema and version"]
    B --> C["Validate data"]
    C --> D["Convert to serializable model"]
    D --> E["Encoder / Serializer"]
    E --> F["Bytes or text"]
    F --> G["Store or transmit"]
    G --> H["Decoder / Deserializer"]
    H --> I["Check structure and version"]
    I --> J["Restore types and values"]
    J --> K["Domain validation"]
~~~

Main steps:

1. Identify the object and schema to store.
2. Verify that values are representable.
3. Convert the object or AST into a serializable model.
4. Encode into text or bytes.
5. Persist or send over transport.
6. Upon receipt, decode and check the format.
7. Deserialize into a typed structure.
8. Check domain constraints and permissions before further processing.

Deserialization should not stop at merely parsing syntax. Data may be valid JSON yet invalid against the schema or business rules.

## 6. Common serialization formats

There is no single best format for all situations. The choice depends on readability, size, speed, schema, compatibility, and tooling ecosystem.

| Format | Form | Strengths | Considerations |
|---|---|---|---|
| JSON | Text | Popular, readable, broad support | Limited data types, verbose |
| YAML | Text | Easy for writing config, supports comments | Indentation and implicit typing rules can cause confusion |
| XML | Text | Namespaces, schemas, and mature ecosystem | Verbose and syntax-heavy |
| Protocol Buffers | Binary | Explicit schema, compact, code generation support | Must manage field numbers and schemas |
| Avro | Binary or JSON | Schema evolution and data pipelines | Must manage writer/reader schemas |
| CBOR | Binary | Compact representation, supports more types than JSON | Hard to read directly |
| MessagePack | Binary | Close to JSON model but more compact | Schemas and domain types managed by application |
| Java Object Serialization | Binary | Integrates with Java object graphs | Security risks and tight coupling to classes |

### 6.1. JSON

JSON is generally well suited for APIs, configuration, and data interchange between services:

~~~json
{
  "ruleId": "high-value-order",
  "enabled": true,
  "threshold": {
    "amount": "10000000",
    "currency": "VND"
  }
}
~~~

JSON has basic types such as object, array, string, number, Boolean, and null. It does not natively define Date, exact Decimal, Money, enum, or reference. These types require conventions at the schema layer.

For monetary data or decimals requiring precision, representing them as strings or an amount/currency structure can be safer than relying on JSON numbers and how a runtime handles floating point.

### 6.2. YAML

YAML is commonly used for human-readable configuration:

~~~yaml
rule:
  id: high-value-order
  enabled: true
  threshold:
    amount: "10000000"
    currency: VND
~~~

YAML supports comments and various scalar types, though some parsers may interpret dates, numbers, or Booleans under different rules. For data that must be exchanged reliably across multiple implementations, clear schemas and type conventions should be defined.

### 6.3. XML

XML represents data as a tree of elements and attributes:

~~~xml
<rule id="high-value-order">
    <enabled>true</enabled>
    <threshold currency="VND">10000000</threshold>
</rule>
~~~

XML is suitable when namespaces, schema validation, structured documents, or compatibility with legacy systems are needed. Pay attention to external entity handling and safe parser configuration when reading untrusted XML.

### 6.4. Protocol Buffers

Protocol Buffers uses a schema to define messages and field numbers:

~~~proto
syntax = "proto3";

message Money {
  string amount = 1;
  string currency = 2;
}

message RuleMetadata {
  string rule_id = 1;
  bool enabled = 2;
  Money threshold = 3;
}
~~~

Field numbers are part of the wire format. Once a schema is published, the field number of a deleted field must never be reused for a different meaning. Old fields should be marked `reserved` if no longer used.

### 6.5. Other binary formats

CBOR and MessagePack can reduce size compared to JSON and suit devices or protocols needing efficiency. Avro is often useful in data pipelines because writer schemas and reader schemas can be used to handle schema evolution.

Even when choosing a binary format, a system still needs schemas, versioning, validation, and compatibility policies. More compact data does not automatically mean safer or easier-to-upgrade data.

## 7. Schemas and data contracts

A schema describes the structure and constraints of serializable data. It can specify:

- Field names and types.
- Required or optional fields.
- Default values.
- Collection types and element types.
- Enums and valid value sets.
- Length, range, and pattern constraints.
- How null or absent values are represented.
- Schema version.

Conceptual schema example:

~~~text
RuleDefinition {
    id: String              required
    enabled: Boolean        default true
    threshold: Money        required
    description: String     optional
}
~~~

When a serializer produces data, it must conform to the schema. When a deserializer reads data, it must validate structure and types before constructing objects. Thereafter, domain validation can check additional rules such as non-negative `threshold` or non-empty `id`.

### 7.1. Multi-layer validation

Validation can be separated into:

1. **Syntax validation:** whether bytes or text conform to JSON, YAML, or XML syntax.
2. **Schema validation:** whether fields, types, and structure match the schema.
3. **Type validation:** whether data can be converted into the corresponding DSL types.
4. **Domain validation:** whether values satisfy business rules.
5. **Authorization validation:** whether the caller has permission to load or use this data.

For example, valid JSON matching the schema can still contain `currency` as `"UNKNOWN"`. If the domain only permits `VND`, `USD`, and `EUR`, domain validation must reject that value.

## 8. Representing special data types

### 8.1. Integers and decimals

JSON numbers do not distinguish Integer, Decimal, BigDecimal, or fixed-width numeric types. The schema must specify the value domain and precision.

For financial decimals, a canonical decimal string can be stored:

~~~json
{
  "amount": "12345.6700"
}
~~~

Conventions must specify whether scale is preserved. `12345.6700` may have the same numeric value as `12345.67` yet carry different meaning if scale indicates measurement precision or the number of entered decimal places.

### 8.2. Dates and times

Distinguish between:

- `LocalDate`: calendar date, e.g., `2026-11-15`.
- `LocalTime`: time of day, without timezone.
- `LocalDateTime`: local date and time.
- `Instant`: absolute point on the timeline.
- `ZonedDateTime`: date and time with timezone.
- `Duration`: span of time.

Do not serialize all of them as strings without conventions. For `Instant`, use an explicit timezone or UTC format. For `LocalDate`, do not attach a timezone automatically, as doing so can shift the date when decoded in another environment.

### 8.3. Enums

Enums should be stored using stable names or managed codes:

~~~json
{
  "status": "APPROVED"
}
~~~

Storing an ordinal or list position can be dangerous if enum order changes between versions. If numeric codes are used, those codes must be treated as a stable contract and never reused.

### 8.4. Binary data

If a text format must contain bytes, Base64 is commonly used:

~~~json
{
  "content": "SGVsbG8="
}
~~~

Base64 is merely a representation of bytes as characters; it does not encrypt secrets. Large data can be transmitted as a separate binary part instead of embedding into JSON to avoid size inflation.

### 8.5. Null, absent, and default

These three states must be distinguished:

- Absent field: does not appear in the data.
- Null field: present with a `null` value.
- Default-valued field: explicitly written or assigned by the reader per schema.

For example:

~~~json
{}
~~~

differs from:

~~~json
{ "description": null }
~~~

and differs from:

~~~json
{ "description": "" }
~~~

The reader must know whether absent means use default, keep old value, or do not update the field. Null can be a valid value or indicate clearing the field depending on the contract.

## 9. Serializing collections and object graphs

An object can reference other objects, forming an object graph rather than a simple tree.

Example:

~~~text
Order
  customer -> Customer
  items -> List<OrderItem>
  shippingAddress -> Address
~~~

If two objects reference the same `Customer`, the serializer must decide:

- Duplicate the `Customer` data at each location.
- Record an ID and reference the shared object.
- Serialize only part of the relationship.

Duplicating data keeps the representation simple, yet can produce out-of-sync copies. Using ID/reference preserves relationships, yet requires a resolution mechanism during deserialization.

### 9.1. Reference cycles

An object graph can contain cycles:

~~~text
Customer.defaultOrder -> Order
Order.customer -> Customer
~~~

A naive tree-based serializer can loop infinitely if it does not track already-seen objects. Strategies:

- Forbid cycles and report an error.
- Convert relationships into IDs.
- Use a reference table or object identity.
- Serialize the graph by creating objects first and linking references afterward.

For data exchanged across multiple services, an ID/reference model is usually clearer than trying to preserve in-memory object identity.

### 9.2. Collections and ordering

Lists are ordered, so serialization must preserve element order. Sets may be unordered; if deterministic output is needed, the serializer should sort by a stable key or define a canonical order. Maps must specify key types and how to handle duplicate keys after normalization.

## 10. Serializing DSL ASTs and IRs

When needing to store a parsed program, the AST or IR can be serialized instead of storing the source text again. This reduces parse time upon loading, supports distributing checked rules, or persists compiler caches.

AST example:

~~~json
{
  "nodeType": "BinaryExpression",
  "operator": "GREATER_THAN",
  "left": {
    "nodeType": "MemberAccess",
    "target": { "nodeType": "Identifier", "name": "order" },
    "member": "total"
  },
  "right": {
    "nodeType": "IntegerLiteral",
    "value": "1000000"
  }
}
~~~

An AST serialization must decide:

- Node names and the version of the node schema.
- How operators and literals are represented.
- Parent/child relationships or child lists.
- Symbol references: storing name, ID, or module path.
- Whether source locations are preserved.
- Whether comments and trivia are preserved.
- Whether compiler metadata is public data or merely cache.

### 10.1. An AST is not necessarily a stable storage format

An internal AST may change frequently when the grammar or compiler is refactored. If the AST is persisted long-term, every node change may require migration.

One option is to define a separate **serialized IR** with a more stable schema than the internal AST. The compiler converts the AST to serialized IR when saving, and converts IR back to the current execution model when loading.

This decouples the compiler's internal lifecycle from the stored artifact contract.

### 10.2. Storing source or storing AST?

| Storage choice | Advantages | Limitations |
|---|---|---|
| DSL source | Easy to read, review, edit; can be re-parsed | Needs compatible parser; parses every time |
| AST | Preserves parsed structure; easy node processing | AST schema may change; may lose formatting/comments |
| IR | Suited for execution or optimization | Less close to source; needs versioning |
| Bytecode | Loads and runs fast | Coupled to instruction set and runtime ABI |

For human-edited configuration, source is usually a good source of truth. AST/IR/bytecode can be reproducible derived artifacts. If validated rules must be distributed without parsing at runtime, both source and artifacts can be stored along with version metadata.

## 11. Schema evolution and data compatibility

Schemas change over time. A new reader may receive data written by an old writer, or vice versa. Distinguish:

- **Backward-compatible schema change:** a new reader can read old data.
- **Forward-compatible schema change:** an old reader can read new data to a defined extent.
- **Full compatibility:** both directions are supported per the rules.

Schema v1 example:

~~~json
{
  "id": "rule-10",
  "enabled": true
}
~~~

Schema v2 adds an optional `description` field:

~~~json
{
  "id": "rule-10",
  "enabled": true,
  "description": "Review large orders"
}
~~~

Reader v1 can ignore the new field if the format and parser allow it. Reader v2 can read v1 data and assign `description` according to the default or absent policy.

### 11.1. Adding fields

Adding optional fields is usually easier to keep compatible than adding required fields. If a required field is added, old data lacking that field must be handled via defaults, migration, or explicit errors.

### 11.2. Renaming or removing fields

Direct renaming can prevent old readers from finding the field. Aliases can be supported during a transition period:

~~~text
old field: retryCount
new field: maxAttempts
~~~

New readers read both names while new writers only write the new name. If both appear together, a clear conflict rule must exist.

### 11.3. Changing field types

Changing an integer field to a string or object can break readers. If a change is necessary, add a new field, support reading both forms, and provide migration. Do not reuse the same field name with two incompatible types without a discriminator or schema version.

### 11.4. Enum evolution

When adding a new enum value, old readers may not recognize it. Depending on context, an unknown enum value, a safe fallback, or rejecting the data can be used. For statuses affecting business decisions, ignoring unknown values can be dangerous; fail closed if it cannot be handled safely.

## 12. Versioning serialized data

A payload should have a way to identify the schema or format version:

~~~json
{
  "schemaVersion": 2,
  "rule": {
    "id": "high-value-order",
    "enabled": true
  }
}
~~~

The version can be placed in the payload, transport header, artifact metadata, or schema registry. It must be clear which source is authoritative if the version is recorded in multiple places.

Some principles:

- Schema version differs from compiler version.
- Language version differs from AST or bytecode version.
- Do not change the meaning of an already published version.
- Readers should reject newer versions if they cannot be handled safely.
- Multiple writer versions can be supported during a transition window.
- Migrations must be tested and observable.

Do not use the software package version to infer the schema version if the two lifecycles evolve independently.

## 13. Canonical serialization and determinism

Two payloads can represent the same data yet differ in field order or whitespace:

~~~json
{ "enabled": true, "id": "rule-10" }
~~~

~~~json
{
  "id": "rule-10",
  "enabled": true
}
~~~

If byte comparison, hashing, digital signatures, or cache keys are needed, a canonical representation with clear rules is required:

- Field and key ordering.
- Number representation.
- String escaping.
- Unicode normalization.
- Whitespace handling.
- Representation of null and absent fields.
- Encoding and line endings.

Canonicalization is not just pretty-printing. It is a rule that uniquely determines a byte sequence for the same data under the chosen model.

### 13.1. Deterministic serialization

Deterministic serialization produces the same output for the same value and the same schema/configuration. This is useful for:

- Hashes and caches.
- Digital signatures.
- Change comparisons.
- Golden tests.
- Reproducible builds and artifacts.

If a map is unordered, the serializer must choose a stable ordering. If decimal numbers have multiple equivalent forms, canonical rules for sign, exponent, and trailing zeros are needed. If a timestamp is generated from the current clock, the output will be non-deterministic unless the timestamp is part of the input data.

### 13.2. Hashes and signatures

Do not sign a payload before having canonicalization rules. Two different byte representations of the same data will produce different hashes. A safe workflow is typically:

1. Validate data against the schema.
2. Canonicalize according to a deterministic standard.
3. Compute the hash over the canonical bytes.
4. Sign the hash or bytes using the chosen algorithm.
5. Upon receipt, canonicalize and verify the signature before trusting the content.

A digital signature proves origin and integrity under a key; it does not replace authorization or domain validation.

## 14. Streaming serialization and large data

For small data, a serializer can construct the entire byte array in memory. For large data, streaming enables writing or reading incrementally:

~~~text
DSL records
    |
    v
Streaming encoder
    |
    v
Output stream
    |
    v
File / network
~~~

Advantages:

- Reduces peak memory.
- Can process data larger than available memory.
- Begins transmission before all data is generated.
- Well suited for files, networks, and data pipelines.

In return, streaming can make rollback harder if an error occurs mid-way. Decisions are needed on handling partially written files, partial messages, or transactions. For files, one can write to a temporary file and then atomically rename upon completion. For networks, framing or a length prefix is needed so the receiver knows message boundaries.

### 14.1. Framing

A byte stream does not inherently indicate where each message ends. A protocol can use:

- Delimiters, such as newlines for NDJSON.
- Length prefixes, writing the length before the payload.
- Container formats with record boundaries.
- Dedicated connections or streams per message.

Do not use arbitrary delimiters if the delimiter can appear inside the payload without explicit escaping.

### 14.2. Partial failure and backpressure

When transmitting large data, the receiver may be slower than the sender. The system needs backpressure to avoid unbounded buffer accumulation. Timeouts, retries, checkpoints, and how to resume after connection drops must be specified.

Retrying a message with side effects also requires an idempotency key or deduplication mechanism to avoid duplicate processing.

## 15. Security during deserialization

Deserialization is a boundary receiving external data. Data may come from untrusted clients, be altered in transit, or be produced by another version. Therefore, never assume a payload is valid just because a parser can read it.

Risks:

- Oversized payloads exhausting memory.
- Deeply nested collections causing stack overflow.
- Excessive number of nodes or references.
- Extremely long strings causing high processing cost.
- Unpermitted data types being instantiated.
- Reference cycles or complex graphs causing loops.
- Deserialization triggering unexpected constructors, callbacks, or side effects.
- Payloads containing sensitive data being written to logs.

Mitigations:

1. Accept only published formats and schemas.
2. Limit payload size, nesting depth, element count, and string length.
3. Use an allowlist of types permitted for reconstruction.
4. Avoid automatically instantiating arbitrary classes from names in the payload.
5. Validate schema and domain constraints.
6. Check authorization before using data or executing rules.
7. Verify signatures or MACs when origin and integrity must be guaranteed.
8. Do not log full payloads if they may contain secrets or personal data.

### 15.1. Java native serialization

Java native serialization can reconstruct object graphs and supports custom hooks. However, reading untrusted object streams can trigger initialization or class logic and create gadget-chain risks.

For external data, formats with explicit schemas such as JSON with controlled DTOs or Protocol Buffers should generally be preferred. If legacy Java serialization must be read, filter classes, limit graphs, and enforce strict policies per platform guidance.

### 15.2. Do not use deserialization as authorization

A payload containing `role = "ADMIN"` does not prove the caller has admin privileges. Permissions must be verified from trusted server-side identity and policy. Deserialized data is merely input, not proof of authority.

## 16. Serialization and sensitive data

When storing or transmitting DSL objects, decide which fields are allowed to appear:

- Passwords, API keys, and tokens should not be serialized into ordinary artifacts.
- Personal information should only be included in payloads when necessary.
- Logs and traces require masking or redaction.
- Backups and cache files may need encryption at the storage layer.
- Transport needs authentication and channel protection.

Encryption at rest and encryption in transit address different risks. If a payload must be protected independently of transport or storage, envelope encryption can be used. Key management, rotation, and decryption permissions must be designed separately.

Do not invent custom encryption or signing algorithms. Use vetted libraries and protocols, configure modes properly, and manage keys securely.

## 17. Performance and data size

Serialization can consume significant CPU and memory when object graphs are large or messages are sent frequently.

Influencing factors:

- Object graph size.
- Allocations when creating buffers and strings.
- Reflection or metadata lookups.
- Conversions of numbers, dates, and Unicode.
- Compression.
- Copying between buffers.
- Schema resolution.

Optimization techniques:

- Use streaming for large data.
- Reuse buffers when libraries safely permit it.
- Avoid serializing fields unnecessary for the use case.
- Use schemas and code generation if reflection is a bottleneck.
- Choose binary formats when bandwidth or storage is an issue.
- Compress large payloads if CPU cost is justified.
- Measure actual latency, throughput, allocations, and sizes.

Do not choose a binary format solely because it appears faster. For small payloads, network or database time may far outweigh JSON parsing cost. Benchmark against representative data and real workloads.

## 18. Serialization in APIs and message exchange

When a DSL exchanges data via an API or message broker, serialization becomes part of the wire contract.

A message may have an envelope:

~~~json
{
  "messageType": "RuleEvaluationRequested",
  "schemaVersion": 2,
  "messageId": "msg-812",
  "correlationId": "req-551",
  "payload": {
    "ruleId": "high-value-order",
    "orderId": "O-9001"
  }
}
~~~

The envelope tells the receiver the message type, schema version, and how to correlate with the request. The payload contains the domain data.

The protocol must specify:

- Message type and schema version.
- Encoding and content type.
- Framing or message boundaries.
- Maximum size.
- Timeouts and retries.
- Idempotency and duplicate delivery.
- How unknown fields or unknown message types are handled.
- Authentication, authorization, and auditing.

If a message has side effects, the receiver should handle duplicate delivery safely. Message IDs or idempotency keys can support deduplication, provided processing state is persisted under a consistent policy.

## 19. Serialization and deserialization errors

Common errors:

| Error type | Cause | Handling |
|---|---|---|
| Malformed payload | JSON/XML/binary not matching format | Report location or byte offset |
| Schema mismatch | Missing required field or wrong type | State field and expected type |
| Unsupported version | Reader does not support schema version | Require compatible version or migration |
| Unknown enum | Unrecognized new enum value | Safe fallback or reject |
| Numeric overflow | Value exceeds target type range | Report value and bounds |
| Invalid encoding | Bytes invalid per encoding | Reject or apply explicit policy |
| Resource limit | Payload too large or too deep | Stop early and report limit |
| Integrity failure | Invalid signature or MAC | Do not use payload |

Diagnostics must distinguish format syntax errors from schema errors and domain errors. For example, a JSON parser may succeed, yet the `amount` field is the string `"abc"`; a schema may accept a string, yet the domain parser cannot convert it to `Decimal`.

Do not automatically replace invalid values with `0` or an empty string if doing so alters meaning. Fallbacks are only appropriate when explicitly defined by the contract and the replacement value is safe.

## 20. Process for designing serialization for a DSL

When designing a serialization mechanism, one can proceed in sequence:

1. **Identify objects to store or transmit.** Runtime values, AST, IR, bytecode, schemas, or execution results?
2. **Choose the source of truth.** DSL source, serialized IR, or compiled artifact?
3. **Define the schema.** Fields, types, nullability, defaults, and constraints.
4. **Select the format.** Balance readability, size, speed, schema, and ecosystem.
5. **Specify domain types.** `Money`, `Date`, `Identifier`, enums, and units of measure must have explicit representations.
6. **Design versioning.** Record schema/artifact version and reader/writer policies.
7. **Define evolution.** Adding, renaming, removing fields, and handling unknown fields.
8. **Specify determinism.** Key ordering, numbers, Unicode, encoding, and canonicalization.
9. **Set safety limits.** Payload size, nesting depth, object count, and allowed types.
10. **Integrate transport/storage.** Framing, compression, encryption, retries, and atomic writes.
11. **Design diagnostics.** Error codes, locations, fields, and relevant versions.
12. **Test compatibility and performance.** Use data from older versions and representative workloads.

## 21. Testing serialization

Serialization must be tested for structure, data, and version lifecycle.

### 21.1. Round-trip tests

A basic test:

~~~text
decoded = deserialize(serialize(value))
assert equivalent(decoded, value)
~~~

Not every object needs to preserve exact identity or internal state. Equivalence must be defined per contract: values, domain types, collection ordering, references, or committed fields.

### 21.2. Golden payloads

Save sample payloads and verify that new serializers produce output following published rules. For canonical formats, exact bytes can be compared. For non-canonical formats, parse and compare structure rather than comparing whitespace.

### 21.3. Schema compatibility tests

Test old writers with new readers and other compatibility directions in the support matrix. Cover new fields, missing fields, new enums, aliases, and defaults.

### 21.4. Negative tests

Test malformed payloads, wrong types, unsupported versions, reference cycles, overly deep payloads, and data exceeding limits. Verify the system rejects safely without crashing or executing side effects.

### 21.5. Fuzz tests

Fuzzing generates diverse mutated inputs to uncover parser, decoder, overflow, and resource exhaustion bugs. For deserializers processing untrusted data, fuzz testing is especially valuable.

### 21.6. Performance tests

Measure serialize/deserialize time, throughput, allocations, peak memory, and payload size with small, medium, and large data.

## 22. End-to-end example: saving and loading a DSL rule

Suppose an application stores a validated rule into a registry:

~~~text
rule high-value-order {
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

Saving workflow:

1. Parse source into AST.
2. Check names, types, and function call permissions.
3. Convert AST into a stable serialized rule model.
4. Attach `schemaVersion`, `languageVersion`, and `ruleId`.
5. Validate model against schema.
6. Canonicalize if hashing or signing is needed.
7. Serialize into JSON or binary.
8. Save payload alongside metadata and original source.

Loading workflow:

1. Read metadata and check `schemaVersion`.
2. Check payload size and integrity.
3. Deserialize into rule model.
4. Validate schema and domain constraints.
5. Convert model into internal AST/IR of the current runtime.
6. Resolve function registry and capabilities.
7. Execute in an isolated runtime context.

If the schema version is old, the system can run migrations before creating the AST. If the version is too new and cannot be interpreted safely, reject with clear diagnostics instead of ignoring unknown structures.

## 23. Common design mistakes

### Serializing internal objects directly

Changing internal classes or fields can render stored data unreadable. Use DTOs or serialized models with dedicated schemas and versions.

### Not preserving domain types

`Money`, `Date`, `Identifier`, and enums get turned into strings or numbers without conventions. Define representations and validation for each type.

### Using ordinals for enums

Changing enum order can cause old data to be interpreted as different states. Use stable names or codes.

### Not distinguishing absent and null

Readers can misinterpret update or default semantics. Explicitly specify the three states and test each case.

### Not versioning payloads

Readers do not know how to interpret data created from older schemas. Attach schema/artifact versions and maintain a compatibility policy.

### Deserializing arbitrary types

Reconstructing arbitrary classes or objects from payloads can trigger unwanted code. Use allowlists and controlled data models.

### Not limiting size and depth

Malicious or faulty payloads can exhaust memory and stack. Set resource limits before constructing large object graphs.

### Using non-canonical output for signatures or hashes

Differing key orders and number formatting make hashes unstable. Canonicalize before computing hashes or signing.

### Caching artifacts without a version key

Old AST/IR can be loaded into an incompatible compiler. Cache keys must include appropriate schema, compiler, or runtime versions.

### Confusing serialization with encryption

Base64 or JSON does not protect secrets. Use transport security and encryption suited to requirements, and manage keys separately.

## 24. Conclusion

Serialization converts values, data structures, or DSL programs into representations that can be stored and exchanged; deserialization reconstructs them into usable models. In a DSL, targets may be runtime values, configuration, ASTs, IRs, or bytecode, and each requires an appropriate serialization contract.

A good design requires clear schemas, accurate domain type representation, versioning, schema evolution rules, determinism, and multi-layer validation. Text formats such as JSON or YAML are convenient for humans; binary formats can be more efficient for large payloads or schema-backed communication. Choices must be grounded in actual requirements and ecosystem support.

Deserialization must be treated as a boundary accepting untrusted data. Limit resources, reconstruct only permitted types, validate schemas and domains, protect sensitive data, and handle unsupported versions safely. With those rules in place, serialization enables a DSL to persist, distribute, and execute programs reliably across processes and versions.
