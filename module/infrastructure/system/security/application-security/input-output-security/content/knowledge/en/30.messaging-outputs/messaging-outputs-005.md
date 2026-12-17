# Encode Payloads Using Maintained Serializers

Applications frequently emit data to message brokers, queues, event buses, or webhooks for other services to process. Payloads may contain user data, business state, resource identifiers, and metadata. If an application constructs JSON/XML via string concatenation or uses a custom hand-rolled serializer, data can break message structure, be misinterpreted, or cause injection at the consumer. Encoding discrepancies between producer and consumer can also break signatures, corrupt data, or cause deployment compatibility errors.

A maintained serializer is a serialization library or tool backed by an active community or vendor, clear documentation, security updates, and compatibility with the chosen message format. Using an appropriate serializer converts objects to bytes according to defined rules, handles escaping and data types consistently, and eliminates the need to write custom parsers or encoders.

This lesson covers protecting data when an application emits messages to other systems. The focus is on validating data against schemas, using maintained serializers suited to each format, managing byte encoding, preserving producer–consumer contracts, and testing actual serialized payloads before publishing.

## Learning Outcomes

After this lesson, developers will be able to:

- Distinguish serialization, character encoding, escaping, compression, encryption, and signing.
- Choose a maintained serializer appropriate for the message format.
- Serialize JSON, XML, and schema-based binary payloads without manual string concatenation.
- Validate payloads prior to serialization and verify byte size after encoding.
- Handle Unicode, large numbers, decimals, timestamps, null, and non-representable values.
- Explicitly set content type, charset, schema version, and message metadata.
- Prevent different serializers/parsers from interpreting the same payload incompatibly.
- Maintain schema evolution between producer and consumer.
- Compute signatures over the exact bytes or canonical representation.
- Test actual payloads, dependencies, serialization errors, and live publish paths.

## 1. What Is Serialization?

Serialization converts an in-memory data structure into a representation suitable for transmission or storage. That representation can be text such as JSON/XML or schema-defined binary bytes such as Protocol Buffers, Avro, or MessagePack.

Example in-application object:

~~~ts
const event = {
  eventId: "evt_1042",
  eventType: "invoice.paid",
  occurredAt: "2026-12-12T10:30:00.000Z",
  invoiceId: "inv_2007",
  amountMinor: 125000,
  currency: "VND"
};
~~~

The producer serializes this object into bytes in the format specified by the message contract. The broker stores/forwards those bytes; the consumer parses them using the same format and a compatible schema.

Serialization does not by itself verify that data is business-valid or that the caller is authorized to emit the message. Nor does it encrypt secrets. Those are separate control layers.

### 1.1 Distinguishing Commonly Confused Operations

| Operation | Purpose | Example |
|---|---|---|
| Validation | Check whether data conforms to the contract and rules | Valid `eventType`, non-negative `amountMinor` |
| Serialization | Convert objects into a wire representation | Object to JSON bytes |
| Character encoding | Convert characters into bytes | UTF-8 |
| Escaping | Represent characters with syntactic meaning inside a format | Quotes inside a JSON string |
| Compression | Reduce payload size | Gzip or Zstandard |
| Encryption | Keep content confidential | Encrypting payload per key policy |
| Signing / MAC | Verify origin and integrity | HMAC over message bytes |

Never use Base64 as encryption. Never use JSON escaping as validation. Never treat a serializer as an HTML sanitizer or SQL encoder. Each operation solves a different problem.

### 1.2 Why Never Manually Concatenate Payloads?

Unsafe example:

~~~ts
const payload =
  '{"eventType":"' + eventType +
  '","displayName":"' + displayName + '"}';

await broker.publish(topic, Buffer.from(payload));
~~~

If `displayName` contains quotes, backslashes, or control characters, the JSON string can become syntactically invalid or structurally altered. A similar bug in XML can break markup or inject unintended elements/attributes.

Use a serializer:

~~~ts
const payload = JSON.stringify({
  eventType,
  displayName
});

await broker.publish(topic, Buffer.from(payload, "utf8"));
~~~

The serializer handles escaping per the JSON grammar. The application must still validate schema, allowed fields, lengths, and business semantics before publishing.

## 2. Choosing a Maintained Serializer

Serializers should be chosen based on the message format, runtime environment, and producer/consumer contract.

Selection criteria:

- Official documentation and clear APIs.
- Actively maintained with regular releases and security patches.
- Supports the format and schema version used by the system.
- Properly handles Unicode, data types, and parse/serialize errors.
- Provides options to restrict or control dangerous features.
- Does not require enabling arbitrary code execution during deserialization.
- Backed by tests and a trustworthy community or vendor.
- Complies with the organization's runtime and dependency policies.
- Supports schema versioning and compatibility management.
- Does not silently drop fields or coerce types without explicit configuration.

Never pick a library merely for a short API or popularity in a snippet. Check its version, maintenance status, security advisories, transitive dependencies, and default configuration.

### 2.1 Common Formats

| Format | Typical serializer | When suitable |
|---|---|---|
| JSON | Runtime JSON serializer or maintained library | Human-readable APIs/events with broad cross-language support |
| XML | XML serializer with node/element construction APIs | Integration contracts requiring XML or SOAP |
| Protocol Buffers | Official compiler and runtime | Strongly typed schemas, binary payloads, multi-language |
| Avro | Avro runtime and schema registry if used | Event streaming and schema evolution |
| MessagePack | Maintained MessagePack library | Compact binary payloads when both sides support it |
| CBOR | Maintained CBOR library | Typed binary data with matching ecosystem support |

Never change formats unilaterally on one side. Producer and consumer must agree on media type, schema, encoding, and versioning rules.

## 3. JSON: Use Standard Serializers and Validate Types

JSON is often chosen for events and messages because it is observable, widely supported, and easy to inspect with standard tools.

Node.js example:

~~~ts
type InvoicePaidEvent = {
  eventId: string;
  eventType: "invoice.paid";
  occurredAt: string;
  invoiceId: string;
  amountMinor: number;
  currency: string;
};

function serializeInvoicePaid(event: InvoicePaidEvent): Buffer {
  const json = JSON.stringify(event);
  return Buffer.from(json, "utf8");
}
~~~

In real applications, TypeScript types do not validate runtime data. Data coming from requests, databases, or other messages must still pass through a schema validator before being placed into an event.

### 3.1 JSON Edge Cases to Watch

JSON has specific value representation rules:

- Strings must escape quotes, backslashes, and control characters.
- Numbers cannot represent `NaN` or `Infinity` as valid JSON values.
- `undefined` is not a JSON value; in objects, `undefined` properties are typically omitted by `JSON.stringify`, while in arrays they may turn into `null`.
- `BigInt` is not directly serialized by default `JSON.stringify`.
- Dates must be converted to an agreed representation, typically ISO 8601 UTC.
- Monetary decimals must not accidentally be converted into imprecise floating-point numbers.
- Circular references can cause serializers to throw errors.
- Functions and symbols are not JSON values.

Do not let a serializer silently drop critical fields without detection. If an event requires `amount` or `occurredAt` and the value becomes `undefined`, validation must reject it before publishing.

### 3.2 Large Numbers and Decimals

JavaScript `Number` represents integers accurately only within a limited safe range. If an event contains account numbers, large numeric identifiers, or integers beyond safe bounds, encode them as strings per contract or use a format supporting exact integers.

For currency:

- Use integers in the smallest currency unit when appropriate for the domain, such as `amountMinor`.
- Or use a decimal type and a serializer with explicit decimal rules.
- Never convert `Decimal` to `Number` if precision loss is possible.
- Define scale, rounding, and currency explicitly.
- Consumers must parse using the same convention.

Do not rely on how numbers print in logs to verify that payloads preserved exact precision.

### 3.3 Timestamps and Timezones

Never serialize timestamps using the host machine's locale. Use a uniform format with an explicit timezone, typically ISO 8601 UTC or epoch time per contract.

Example:

~~~json
{
  "occurredAt": "2026-12-12T10:30:00.000Z"
}
~~~

Specify precision, UTC offset, null representation, and handling of missing timestamps. Never leave the consumer to infer timezone from locale.

### 3.4 JSON Escaping Is Not HTML Escaping

A JSON serializer produces valid JSON. It does not automatically make JSON safe to embed inside HTML or `<script>` blocks. When JSON payloads are rendered on web pages, handle the HTML/JavaScript context separately and use the framework's script-safe embedding mechanisms.

Similarly, JSON strings must never be concatenated into SQL, shell, or HTML without applying the right protection for the downstream sink. Serialization protects JSON grammar, not every subsequent grammar.

## 4. XML: Use an XML Serializer, Not String Concatenation

XML has distinct syntactic characters and structures. Less-than signs, ampersands, attribute quotes, and namespaces all carry syntactic meaning.

Never construct XML by concatenating input:

~~~ts
const xml =
  "<customer><name>" + customerName +
  "</name></customer>";
~~~

Use a maintained XML builder/serializer to create elements and text nodes:

~~~ts
const document = xmlBuilder.create({ version: "1.0", encoding: "UTF-8" });
document.ele("customer")
  .ele("name", {}, customerName);

const xml = document.end({ prettyPrint: false });
~~~

Specific APIs depend on the XML library in use; this example illustrates adding data as a text node. Never hand-write XML escaping by replacing just a few characters.

### 4.1 Namespaces and Attributes

- Use fixed namespace URIs defined by the schema.
- Element and attribute names must be defined by the application.
- Data values are passed into the serializer's text/attribute APIs.
- Never take arbitrary element names, namespaces, or attribute names from requests.
- Never insert raw XML fragments unless validated against schema and context.
- Test special characters and Unicode.

If dynamic extension elements are required, map extension types to an allowlist of namespaces and names. Never allow external data to define arbitrary XML structure.

### 4.2 XML Declaration and Encoding

If the XML declaration states UTF-8, the actual bytes must be UTF-8 encoded. Never build a UTF-16 string and transmit bytes in another encoding while the header or declaration claims UTF-8.

Set `Content-Type` or message metadata per contract, such as `application/xml; charset=utf-8`. Test the actual wire bytes, not just log strings.

### 4.3 XML Serializers Do Not Replace Schema Validation

A serializer can produce well-formed XML whose payload still violates XSD or business rules. If the consumer requires XSD compliance, validate output against the corresponding schema before publishing or in tests. Do not unnecessarily enable DTD or external entity features on consumer parsers; parser configuration is a separate receiving-side control.

## 5. Schema-Based Binary Serializers

With Protocol Buffers, Avro, or similar formats, a schema defines fields and data types. Code generators or runtime serializers convert objects to bytes per the wire format.

Benefits:

- Explicit cross-language contracts.
- Typed fields and data definitions.
- Smaller payload size compared to JSON.
- Built-in schema compatibility rules defined by the format.
- Little need for manual byte-structure parsing.

However, schema-based serializers do not verify authorization or all business rules. A message can still be schema-valid while being business-invalid.

### 5.1 Protocol Buffers

Typical workflow:

1. Define messages in schema files.
2. Generate code via the appropriate compiler.
3. Validate values and required business fields in the application.
4. Construct messages via generated APIs.
5. Serialize to bytes using the official runtime.
6. Publish bytes alongside content type/schema metadata per contract.
7. Consumer parses using compatible schema/generated code.

Never write wire formats manually via bit manipulation or byte concatenation. Never change published field numbers; field numbers are part of the contract. Mark removed fields as `reserved` per format guidelines to prevent accidental reuse.

### 5.2 Avro and Schema Registries

Avro typically pairs writer/reader schemas and often integrates with a schema registry. Producers serialize records using a writer schema; consumers decode using a compatible reader schema.

Manage:

- Schema subject and version.
- Chosen compatibility mode.
- Default values for new fields per Avro rules.
- Removed fields or type changes.
- Schema ID or framing metadata inside messages.
- Fallback policies when consumers cannot resolve a schema.
- Registry access controls and schema caching.

Do not just verify that the schema registry accepted the schema. Test real producers and consumers across supported versions.

## 6. Never Serialize Internal Objects Directly

Never send raw domain entities or database records directly into messages. Internal objects may hold fields outside the event contract:

- Password hashes, reset tokens, or API credentials.
- Internal notes, risk scores, or moderation states.
- Tenant/owner metadata unnecessary for consumers.
- ORM relations, lazy proxies, or internal metadata.
- Fields added to the model in future changes.
- Personal data unnecessary for the event's purpose.

Construct dedicated event DTOs using an allowlist:

~~~ts
type InvoicePaidPayload = {
  eventId: string;
  eventType: "invoice.paid";
  occurredAt: string;
  invoiceId: string;
  amountMinor: number;
  currency: string;
};

function toInvoicePaidPayload(
  invoice: InvoiceEntity,
  eventId: string,
  occurredAt: string
): InvoicePaidPayload {
  return {
    eventId,
    eventType: "invoice.paid",
    occurredAt,
    invoiceId: invoice.publicId,
    amountMinor: invoice.amountMinor,
    currency: invoice.currency
  };
}
~~~

Only published fields enter the payload. Never spread an entire entity and delete sensitive fields. Dedicated DTOs also clarify schema reviews and versioning.

## 7. Validate Before Serializing

Serializers check representation syntax, not necessarily business contracts. Before serializing:

- Check that the event type is in the allowed list.
- Validate required fields and runtime types.
- Bound string lengths and array element counts.
- Bound nesting depth and total data size.
- Validate enums and numeric ranges.
- Validate timestamps and timezones.
- Verify no sensitive fields slipped into the DTO.
- Verify tenant, owner, and permission to emit the event.
- Define handling for `null`, missing fields, and defaults.
- Confirm the payload contains no data disallowed for sharing with consumers.

Never silently coerce every type to string or drop invalid fields just to push the message out. If a payload fails the contract, reject publishing, route to controlled error handling, or emit a designed failure event.

### 7.1 Reject Unknown Fields in Event DTOs

When payloads are built from requests or untrusted objects, use a runtime schema with explicit unknown-field policies. For producers building internal events, allowlisted DTOs remain the primary safeguard preventing internal fields from leaking out.

Unknown fields arriving in messages from other producers should follow the compatibility contract: tolerant consumers may ignore new optional fields, but must never ignore new fields carrying mandatory security semantics.

## 8. Character Encoding and Wire Bytes

In-memory runtime strings are not always identical to wire bytes. Producers must define encoding explicitly.

For text JSON/XML, UTF-8 is the standard choice and should be documented in the contract or content metadata. Node.js example:

~~~ts
const json = JSON.stringify(payload);
const bytes = Buffer.from(json, "utf8");
~~~

Consumers must decode using the agreed encoding. Never guess the charset from leading bytes or host locale.

Verify:

- Declared encoding matches actual bytes.
- No double encoding or double decoding occurs.
- Unicode supplementary characters are preserved intact.
- Combining characters are handled per contract.
- Invalid byte sequences are rejected or handled explicitly.
- Bad characters are not silently replaced with question marks when business data fidelity matters.

For binary serializers, never convert raw bytes to UTF-8 strings. Use byte arrays/`Buffer` directly. Convert binary data to Base64 only when the transport or envelope requires text representation, and decode exactly once at the consumer.

## 9. Compression, Encryption, and Signing

These steps frequently surround serialization but serve distinct purposes.

A typical message pipeline might be:

1. Validate payload.
2. Construct event DTO.
3. Serialize per format and schema.
4. Compress if needed.
5. Sign or compute MAC over the specified representation.
6. Encrypt if payload confidentiality is required.
7. Wrap in envelope and publish.

The exact order depends on protocol and design. Producer and consumer must agree on precisely which bytes are signed, encrypted, or compressed.

### 9.1 Signing Requires a Stable Representation

If a signature is computed over JSON bytes, changing key order, whitespace, escaping, or timestamp formatting changes the signature even when logical data is identical.

Two common approaches:

- Sign the exact serialized bytes and transmit those exact bytes unaltered.
- Apply a well-specified canonicalization standard and sign the canonical bytes.

Never hand-write JSON canonicalization by simply sorting keys and assuming numbers, Unicode, escaping, and duplicate keys are handled. Use a maintained standard/library aligned with the signing protocol.

Never parse and re-serialize a payload before verifying a signature if the protocol specifies verifying over raw bytes. The order of parsing, canonicalizing, and verifying must match the specification.

### 9.2 Encryption Does Not Replace Serialization

Encryption keeps bytes confidential; it does not verify that the payload matches a schema. Valid ciphertext can still decrypt into contract-violating data. Validate after decryption and before the consumer runs business logic.

Manage keys, nonces/IVs, algorithms, and rotation per dedicated cryptographic policy. Never invent encryption algorithms or use Base64 in place of encryption.

## 10. Message Envelopes and Metadata

Payloads usually travel with metadata such as:

- Message ID or event ID.
- Event type.
- Schema version or schema ID.
- Content type.
- Encoding/charset.
- Occurred-at timestamp.
- Correlation ID and causation ID.
- Producer identity or source.
- Trace context.
- Idempotency key if needed.

Include only necessary metadata. Never place tokens, secrets, or personal data in broker headers without valid justification and policy controls.

JSON envelope example:

~~~json
{
  "eventId": "evt_1042",
  "eventType": "invoice.paid",
  "schemaVersion": 2,
  "occurredAt": "2026-12-12T10:30:00.000Z",
  "data": {
    "invoiceId": "inv_2007",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

The contract must define which fields belong in the envelope, which belong in `data`, and which metadata the broker carries outside the payload. Never allow the same field to appear in both headers and body with conflicting values without explicit precedence rules.

## 11. Schema Evolution and Producer/Consumer Compatibility

Messages can remain in queues longer than a single deployment lifecycle. New producers and old consumers may run concurrently during rollouts. Therefore, schema changes must be managed.

Types of changes:

- Adding optional fields.
- Adding required fields.
- Removing fields.
- Renaming fields.
- Changing data types.
- Changing enums.
- Changing nested structures.
- Changing semantics while keeping the same type.

A syntactically compatible change is not always business-compatible. For example, a `status` field remaining a string with a new meaning can cause older consumers to misprocess it.

### 11.1 Safe Rollout Rules

- Define a compatibility policy: backward, forward, or full compatibility.
- Add new fields as optional/defaulted if the format supports it and the contract permits.
- Deploy consumers capable of reading both old and new schemas before producers emit new fields.
- Never change the type of a published field while older consumers remain un-upgraded.
- Never reuse removed field numbers/tags in Protobuf.
- For Avro, validate writer/reader schemas and defaults.
- For JSON, define handling for unknown fields, missing fields, and `null` explicitly.
- Version events when semantics change significantly.
- Keep consumers capable of handling old messages throughout retention/replay windows.

### 11.2 Unknown Enums and Future Values

A consumer may receive a new enum value unknown to its current version. If the enum affects permissions, payments, or security states, never default-map it to a safe state or ignore it.

Explicitly decide:
- Can the unknown enum be preserved as an opaque value?
- Should the event be skipped or routed to a dead-letter queue?
- Can the consumer safely continue parts independent of that field?
- Does the new field alter authorization or side effects?

Fail closed or quarantine the message when it cannot be safely interpreted. Never turn an unknown security state into a default success.

## 12. Serializers Must Be Safe Against Untrusted Content

A standard serializer preserves format syntax, yet does not stop every form of data abuse.

Examples:

- A JSON serializer emits valid JSON, yet the payload may still be oversized or hold sensitive fields.
- An XML serializer escapes text, yet the data may still contain unwanted business content.
- A binary serializer enforces types, yet consumers can still run out of resources on huge messages or deep nesting.
- A CSV serializer emits valid rows/columns, yet spreadsheet applications may interpret cells starting with `=`, `+`, `-`, or `@` as formulas depending on the app and locale.

Enforce limits on size, field count, array length, nesting depth, and processing time. If serialized output exceeds broker limits, reject or split per protocol instead of arbitrarily truncating bytes.

### 12.1 CSV and Spreadsheet Formula Injection

When messages or exports generate CSV files opened in spreadsheets, cells starting with special characters such as `=`, `+`, `-`, or `@` may be evaluated as formulas depending on the spreadsheet application and locale.

CSV serializers handle commas, quotes, and newlines per CSV grammar. They do not automatically protect spreadsheets from formula injection.

When output targets spreadsheets:
- Identify the actual consumer and product policy.
- Apply formula neutralization following guidance tested on target spreadsheet apps.
- Retain raw data separately if required for auditing.
- Never treat CSV quoting as formula protection.
- Test in real spreadsheet applications.

Do not apply spreadsheet transformations to machine-to-machine CSVs if doing so corrupts contracted data; distinguish machine formats from user-facing exports.

## 13. Payload Size and Structural Limits

Oversized or deeply nested messages can exhaust resources across producers, brokers, and consumers.

Contract limits:

- Total serialized byte size.
- Field count per object.
- String length.
- Array element count.
- Nested object depth.
- Binary attachment count.
- Pre- and post-compression sizes.
- Serialization/deserialization duration.
- Retry count and total message retention duration.

Never truncate JSON/XML strings or binary bytes to force a payload under a limit. Truncation breaks syntax or corrupts semantics. If a payload is too large, store it in access-controlled object storage and send a controlled reference, or implement protocol-level chunking.

Compression bombs primarily threaten decompressing consumers: bound decompressed sizes and compression ratios. Serializers alone do not enforce those bounds.

## 14. Serialization Errors and Publish Handling

Serialization can fail due to circular references, unsupported types, schema mismatches, missing fields, or limit breaches.

Rules:

- Validate before serializing.
- Handle exceptions in a controlled manner.
- Never publish empty or partial payloads.
- Never silently fall back to another format unknown to consumers.
- Log operation/event IDs and error codes, not full sensitive payloads.
- Distinguish permanent data errors from transient broker errors.
- Never retry deterministic serialization errors indefinitely.
- Route invalid messages to dead-letter or quarantine per policy.
- Ensure idempotency if publish retries can create duplicates.

If serialization succeeds but publishing fails, manage transactions/outbox per architecture. Never assume a message reached the broker just because the serializer returned bytes.

### 14.1 Transactional Outbox

In systems needing synchronization between database changes and events, a transactional outbox writes event records within the same business transaction. A separate publisher reads the outbox, serializes per contract, and sends to the broker.

Outbox records must still be validated and serialized. If a new schema is incompatible with older pending events, the publisher needs a versioning strategy rather than silently forcing old data through a new serializer.

## 15. Never Use Serializers for Arbitrary Object Execution

Avoid deserialization mechanisms capable of instantiating arbitrary classes, calling constructors, setters, or hooks from untrusted payloads. Some general-purpose serializers or native object formats with polymorphic type metadata create execution risks when consumers deserialize untrusted inputs.

Prefer:
- Explicit data schemas.
- Plain data objects/records.
- Type allowlists.
- Disabling default polymorphic typing.
- Never deserializing native object graphs from untrusted sources.
- Validating type discriminators when required by contract.
- Restricting instantiable classes/subtypes.

Even though this lesson focuses on producer output serializers, format and metadata choices must account for consumers. Payloads emitted by a producer may be consumed by many services or external systems.

## 16. Testing Serializers and Payloads

Tests must verify that emitted bytes conform to the contract and that consumers can decode them.

### 16.1 Unit Tests

- Quotes, backslashes, newlines, and control characters.
- Vietnamese Unicode, combining marks, and supplementary characters.
- Null, missing, and optional fields.
- Large integers, decimals, and timestamps.
- Empty arrays, nested objects, and boundary values.
- Unsupported types, circular references, and invalid values.
- Unknown fields and forbidden internal fields.
- Payloads exceeding byte limits.
- XML namespaces, text, and attribute escaping.
- Binary serializers with exact schema versions.

### 16.2 Round-Trip and Cross-Language Tests

- Serialize using the producer runtime.
- Deserialize using a different consumer runtime/language.
- Compare data semantically, not just formatted text.
- Verify defaults, nulls, missing fields, and enums.
- Verify UTF-8 bytes or binary framing.
- Verify schema IDs/versions.
- Verify signatures over exact bytes/canonical representations.
- Test old messages with new consumers and new messages with old consumers per compatibility policy.

Round-trip tests within a single library are insufficient. Producer and consumer in the same codebase can share a wrong assumption; cross-language tests uncover encoding and schema discrepancies.

### 16.3 Broker Integration Tests

- Publish actual messages to test topics/queues.
- Consumers read the exact content type and schema.
- Broker metadata and payload do not conflict.
- Retries do not cause duplicate side effects outside policy.
- Invalid messages route properly to dead-letter/quarantine.
- Oversized messages are rejected cleanly.
- No secrets or internal fields appear in payloads.
- Logs do not record sensitive raw payloads.
- Unavailability of the schema registry is handled per policy.

### 16.4 Dependency Testing

- Verify exact serializer versions in use.
- Track security advisories and CVEs.
- Pin dependencies via lockfiles or dependency management.
- Scan transitive dependencies.
- Maintain upgrade schedules and compatibility tests.
- Avoid maintaining unpatched custom forks without clear ownership.
- Confirm release artifacts bundle the exact tested serializer version.

## 17. Common Implementation Mistakes

- **Manually concatenating JSON/XML:** special characters can break structure.
- **Using regex to escape formats:** fails to cover full grammar rules.
- **Using unmaintained serializers:** misses security patches and spec updates.
- **Serializing internal entities:** leaks secret fields or newly added metadata.
- **Trusting compile-time type annotations:** does not replace runtime validation.
- **Not specifying UTF-8:** producer and consumer may decode differently.
- **Converting binary bytes to UTF-8 strings:** corrupts payloads.
- **Using Base64 instead of encryption:** only changes encoding, provides no confidentiality.
- **Using a JSON serializer as an HTML encoder:** wrong context for downstream rendering.
- **Not specifying decimal/timestamp rules:** causes precision loss or wrong timezones.
- **Signing objects before serializing and then re-serializing:** signed bytes may differ from transmitted bytes.
- **Changing schemas outside compatibility policy:** older consumers may misparse or drop critical fields.
- **Enabling broad polymorphic deserialization:** consumers may instantiate types outside allowlists.
- **Truncating oversized payloads:** creates malformed messages or data loss.
- **Retrying serialization errors indefinitely:** repeats deterministic failures and builds backlogs.
- **Testing round-trips only in the same runtime:** misses cross-language/driver differentials.

## 18. Pre-Release Checklist

- [ ] Message format and schema are explicitly published.
- [ ] Serializer is actively maintained with documentation and security patches.
- [ ] Dependency versions are pinned and scanned for advisories.
- [ ] No manual concatenation of JSON, XML, or binary payloads.
- [ ] Payloads are validated at runtime prior to serialization.
- [ ] Event DTOs use allowlists; no internal entities serialized directly.
- [ ] JSON explicitly handles `undefined`, `BigInt`, decimals, dates, and number ranges.
- [ ] XML uses builders/serializers with consistent namespaces and encoding.
- [ ] Binary serializers use official generated/runtime APIs.
- [ ] UTF-8 or binary encoding is specified and verified on the wire.
- [ ] Content type, schema ID/version, and message metadata are consistent.
- [ ] Base64 is not used as encryption, nor JSON escaping as HTML encoding.
- [ ] Signing/MAC applies to the exact specified bytes or canonical form.
- [ ] Schema evolution has a compatibility policy and rollout plan.
- [ ] Unknown enums/fields have safe handling policies.
- [ ] Payload size, depth, string, and collection bounds are enforced.
- [ ] Unsafe polymorphic deserialization is disabled.
- [ ] Serialization failures do not publish partial payloads or retry indefinitely.
- [ ] Logs exclude sensitive raw payloads.
- [ ] Unit, round-trip, cross-language, and broker integration tests are in place.
- [ ] Release artifacts use the exact tested serializer version.

## Conclusion

Safe payload encoding with maintained serializers starts with an explicit message contract. Validate data at runtime, build allowlisted DTOs, and use dedicated serializers for JSON, XML, or binary formats. Never hand-assemble payloads, and never confuse serialization with validation, HTML escaping, encryption, or signing. Specify UTF-8/bytes, numeric types, timestamps, schema versions, and size limits; test producer–consumer pairs across real runtimes and brokers. Manage dependencies and schema evolution as part of security. A payload should be published only when its structure, encoding, and semantics all match the published contract.
