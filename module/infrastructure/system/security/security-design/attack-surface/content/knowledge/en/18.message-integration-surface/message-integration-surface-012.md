# Message serializer: the attack surface of message serialization

A **message serializer** is the component that converts in-memory data into a byte sequence for transmission over a queue, event bus, API, file, or storage; a **deserializer** performs the reverse, converting received bytes into data structures processed by the application. Serializers and deserializers appear in virtually every integration system: REST/JSON, gRPC/Protocol Buffers, message brokers, event streaming, XML integrations, caches, session stores, and binary formats.

This is a critical trust boundary. Data may be produced by another service, a partner, a webhook, a user, a pipeline, or a compromised system. When a consumer parses data, the parser handles untrusted bytes and can instantiate objects, nested structures, data types, or complex behaviors. Unsafe deserialization configurations can lead to code execution, file access, network calls, overwriting sensitive attributes, resource exhaustion, or semantic discrepancies between systems.

In managing the message and integration surface, you must inventory formats, serializers, deserializers, schemas, library versions, producers, consumers, parser options, size/depth limits, message provenance, signatures, encryption, retries, and failed-message storage. The objective is to ensure data is decoded under an explicit contract, parsers never instantiate arbitrary objects, consumers verify both structure and business authorization, and every message remains traceable across its lifecycle.

## How serialization and deserialization work

Serialization converts application data structures into a transferable or storable representation. That representation may be JSON text, XML, YAML, Protocol Buffers, Avro, CBOR, or a custom binary format. The consumer receives bytes, determines the format/version, parses, maps into data types, validates the schema, and executes business actions.

~~~mermaid
flowchart LR
    SOURCE[Producer data] --> MODEL[Application object]
    MODEL --> SERIALIZE[Serializer]
    SERIALIZE --> BYTES[Encoded bytes]
    BYTES --> TRANSPORT[Queue / API / file / stream]
    TRANSPORT --> RECEIVE[Consumer receives bytes]
    RECEIVE --> LIMIT[Size and framing limits]
    LIMIT --> VERIFY[Verify signature / origin if required]
    VERIFY --> PARSE[Safe deserializer]
    PARSE --> SCHEMA[Schema and type validation]
    SCHEMA --> BUSINESS[Business authorization and rules]
    BUSINESS --> ACTION[Database / API / side effect]
    PARSE --> REJECT[Reject / quarantine / DLQ]
    SCHEMA --> REJECT
    BUSINESS --> REJECT
~~~

These steps are not necessarily implemented inside one library. An API gateway might decode JSON ahead of the backend; a message broker might merely pass raw bytes; a consumer might decompress before parsing; a schema registry might supply schemas; a middleware layer might verify signatures. Identify precisely which layer performs which step, which bytes are signed, which bytes are decompressed, and which representation undergoes validation.

### A serializer is not a validator

Serializers typically ensure data matches a wire format, yet they do not prove business validity. Valid JSON can still carry another tenant's order ID, a negative amount, a prohibited URL, or a forged payment status. Even a valid schema does not prove the caller holds permission to perform the action.

### A deserializer is not a sandbox

Depending on the format and library, deserializers can instantiate objects and invoke constructors, hooks, converters, or resolvers. In formats supporting native object serialization, data can trigger complex execution during object reconstruction. Never treat parsing data as a passive operation.

## Why message serializers belong to the attack surface

Serializers and deserializers can be attacked across multiple layers:

- **Unsafe object deserialization:** data controls object types or gadget chains, leading to unintended behavior, file reads/writes, network calls, or code execution.
- **Type confusion:** the consumer interprets a field as a different type than the producer or intermediary service intended.
- **Schema mismatch:** producer and consumer use incompatible schema versions, altering field semantics or permissions.
- **Parser differentials:** two systems parse identical bytes under differing rules, enabling validation or signature bypasses.
- **Duplicate-key ambiguity:** an object contains repeated keys while parsers disagree on selecting the first vs. last value.
- **Resource exhaustion:** oversized messages, excessive nesting, high element counts, aliases/entities, or extreme compression ratios.
- **Injection through decoded values:** parsed values flow into SQL, shells, templates, URLs, paths, or HTML without context-appropriate handling.
- **Integrity/provenance failure:** consumers trust self-asserted producer or tenant fields inside payloads without verification.
- **Replay and duplicate processing:** valid messages are replayed or delivered repeatedly, duplicating side effects.
- **Sensitive data exposure:** payloads, tokens, or personal data are written to logs, traces, DLQs, or artifacts.

A safe parser cannot fix broken authorization at the consumer. Likewise, a valid signature does not prove a message remains valid or authorized at processing time.

## Message format classification

Each format carries distinct semantics, extensibility, and risks. Choose formats based on integration contracts, compatibility requirements, inspectability, and parser complexity.

| Format | Characteristics | Risks and controls |
|---|---|---|
| JSON | Text-based, ubiquitous, inspectable, broadly compatible | Duplicate keys, number precision, depth/size, type coercion, and parser differences |
| XML | Tree structure, namespaces, attributes, and schemas | DTD/XXE, external entities, entity expansion, XInclude, and parser options |
| YAML | Configuration structure supporting aliases and tags | Unsafe object constructors, alias expansion, custom tags, and parser differences |
| Protocol Buffers | Binary, `.proto` schemas, field numbers | Schema evolution, unknown fields, field-number reuse, and parser limits |
| Avro | Binary or JSON encoding, writer/reader schemas | Schema registry access, compatibility, and resolution |
| CBOR | Binary representation for rich data types | Tag handling, indefinite lengths, depth/size, and implementation differences |
| MessagePack | Binary object representation | Type mapping, extension types, and parser resource limits |
| Native object formats | Runtime/language-specific object restoration | Constructor/hook/gadget execution and classpath/library dependencies |
| Custom binary | Application-specific formats | Framing, length overflows, parser complexity, and lack of tooling |

No format is inherently safe. JSON or Protobuf are generally easier to constrain to plain data than native object serialization, yet they still require schemas, bounds, authorization, and up-to-date parsers.

## Unsafe deserialization and native object serialization

Some runtimes serialize objects directly, embedding type metadata, class names, object graphs, or references. When a consumer deserializes untrusted data, the runtime may instantiate objects or trigger special hooks. If the classpath contains components with side effects inside constructors, callbacks, or lifecycle hooks, crafted data can trigger unintended execution chains.

Mechanisms requiring extreme caution:

- Python `pickle` and similar variants can execute arbitrary callables on unpickle; never unpickle untrusted data.
- Java native serialization can invoke methods/hooks during object restoration; avoid with external data, or enforce allowlists/filters where immediate replacement is infeasible.
- PHP `unserialize` can invoke object magic methods; never use on untrusted payloads.
- .NET `BinaryFormatter` is dangerous and officially marked insecure; never use to deserialize untrusted data, and migrate to explicit-schema data formats.
- Framework- or cache-specific object serialization mechanisms require similar scrutiny; never trust payloads merely because they arrive from an internal queue.

Prefer plain data transfer objects or schema-defined messages over arbitrary object graphs. Use JSON, Protobuf, Avro, or data formats with safe, type-bounded parsers that do not instantiate arbitrary classes.

### Gadget chains and side effects

A gadget chain is a sequence of existing classes/methods within an application or its dependencies triggered by crafted object graphs during deserialization. A gadget can read files, fetch URLs, mutate attributes, or trigger other behaviors. No new malicious class is required; legitimate dependencies often harbor exploitable gadgets.

Controls:

- Never deserialize native objects from untrusted sources.
- Minimize classpaths and remove unneeded dependencies.
- Where strictly unavoidable, apply deserialization class allowlists/filters and cap depth, reference counts, and size.
- Never let payloads specify arbitrary class names, type names, or implementations.
- Keep runtimes and dependencies patched; track gadget-chain advisories.
- Isolate consumers with minimal filesystem, network, and cloud privileges.
- Migrate progressively toward pure schema-defined data formats.

Class allowlists narrow the surface, yet they do not make native deserialization safe by default. Evaluate every constructor, hook, and behavior of allowlisted classes.

## Type confusion and polymorphic deserialization

Type confusion occurs when a value is interpreted as a different data type than the producer or API contract intended. For instance, a field expected to be a string is accepted as an object; a monetary amount is parsed as floating-point; a payload-supplied `role` field maps to internal permissions; or a type discriminator picks an unexpected class.

Polymorphic deserialization lets one field represent multiple subtypes. This is convenient for multi-event messages, yet dangerous if clients control type names or class discriminators.

Principles:

- Use an explicit set of schema-defined message types.
- Map type discriminators to a fixed internal enum/registry.
- Never allow payloads to pass full class names or arbitrary package names.
- Disable default typing or polymorphic auto-discovery unless required.
- Validate required fields, data types, ranges, and enums.
- Reject unsupported types per policy; never fall back to generic objects.
- Keep event types separate from actor roles/permissions.

For example, envelopes should use types like `order.created.v1` or `invoice.paid.v2`, mapped by the consumer to registered handlers. Never use Java/Python/.NET class names directly as message types.

## JSON: duplicate keys, data types, and number precision

JSON is straightforward, yet parsers do not handle every edge case identically. One object may contain the same key multiple times. Some parsers keep the first value, others keep the last, and others raise an error. If a gateway inspects the first value while the backend uses the last, validation can be bypassed.

Example JSON with duplicate keys:

~~~json
{
  "tenant_id": "tenant-a",
  "tenant_id": "tenant-b",
  "amount": 100
}
~~~

Reject duplicate keys at the parse boundary or configure strict parser modes. Never allow gateways, signature verifiers, schema validators, and business services to interpret the same message differently.

Additional issues:

- JSON numbers often map to precision-limited numeric types; very large integers lose precision in JavaScript `Number`.
- Floating-point numbers are unsuitable for exact currency or decimal math requiring financial precision.
- Some parsers accept `NaN` or `Infinity` despite being outside standard JSON.
- Booleans, `null`, strings, and numbers should not implicitly coerce into each other.
- Unicode can have multiple representations; define normalization policies wherever identifiers are compared.
- Unknown fields may be dropped, retained, or forwarded; enforce explicit policies for versions and unknown fields.
- Deeply nested objects or massive arrays can spike memory/CPU usage.

For currency, prefer integers in minor units or decimal strings with explicit scale; avoid arbitrary floating-point numbers. For IDs, avoid converting long string identifiers into numbers.

### Strict JSON parsing example in Python

~~~python
import json

MAX_MESSAGE_BYTES = 256 * 1024

def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def reject_nonstandard_constant(value):
    raise ValueError("non-standard JSON number")

def parse_message(raw: bytes):
    if len(raw) > MAX_MESSAGE_BYTES:
        raise ValueError("message too large")

    text = raw.decode("utf-8", errors="strict")
    value = json.loads(
        text,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_nonstandard_constant,
    )

    if not isinstance(value, dict):
        raise ValueError("message root must be an object")

    return value
~~~

This example rejects duplicate keys, invalid UTF-8 encodings, and non-standard constants. A pre-parse byte cap does not replace limits on depth, element counts, or parse duration; use parsers/runtimes supporting resource caps or enforce post-evaluation bounds. Schema and business validation are still required after parsing.

## XML: DTD, XXE, and entity expansion

XML parsers may support Document Type Definitions (DTDs), external entities, XInclude, and external resource fetching. When processing untrusted XML with unsafe defaults, messages can force applications to read local files, call internal endpoints, or exhaust resources via entity expansion.

Controls:

- Disable DTDs unless required.
- Disable external general entities and external parameter entities.
- Disable XInclude if unused.
- Block parsers from fetching schemas or entities from arbitrary URLs.
- Use resolvers permitting only bundled or allowlisted schemas.
- Cap input sizes, entity expansion, nesting depth, and parse duration.
- Keep XML parsers and integration libraries updated.
- Audit all parse paths: SOAP, SAML, SVG, XML configs, file imports, and message brokers.

Do not rely solely on WAFs or post-parse validation. If the parser resolves an external entity before validation executes, side effects have already occurred.

## YAML: safe loaders and resource limits

YAML supports tags, anchors, and aliases. Some loaders instantiate objects from tags or invoke arbitrary constructors. Using unsafe loaders on untrusted YAML can lead to code execution or unintended object instantiation.

Principles:

- Use safe loaders producing only basic data types; never use unsafe loaders.
- Reject custom tags outside allowlists.
- Cap sizes, depth, node counts, and alias counts.
- Govern merge keys and duplicate keys under a consistent policy.
- Never load includes/schemas from payload-supplied paths or URLs.
- Validate schemas and business rules post-parse.

Safe loaders curb arbitrary object instantiation, yet they do not automatically stop parser DoS or invalid business data. Verify the specific loader and version.

## Protocol Buffers, Avro, and schema evolution

Schema-defined formats align producers and consumers on structure, yet schema updates must be governed. New fields, removed fields, or shifted semantics can cause older consumers to misinterpret data.

### Protocol Buffers

Protocol Buffers identify fields on the wire by field number. When evolving schemas:

- Never reuse deleted field numbers.
- Reserve removed field numbers and field names to prevent accidental reuse.
- Add new fields per system compatibility rules.
- Avoid changing types or cardinality in ways that break wire semantics.
- Verify older consumers handle unknown fields and default values safely.
- Cap message sizes, repeated field counts, recursion depth, and parse time.
- Govern extensions/custom options if used by the system.

Example:

~~~protobuf
syntax = "proto3";

message OrderCreatedV1 {
  string event_id = 1;
  string order_id = 2;
  string tenant_id = 3;
  int64 amount_minor = 4;
  string currency = 5;

  reserved 6, 7;
  reserved "legacy_status";
}
~~~

Reserved field numbers and names must never be repurposed. For instance, using integer `amount_minor` avoids floating-point precision issues; minor units must be explicitly defined per currency/domain.

### Avro and schema registries

Avro typically resolves data using writer and reader schemas. Control:

- Who can register or modify schemas.
- How compatibility modes are configured.
- Which schema versions consumers fetch.
- Whether message schema IDs are verified against a trusted registry.
- Whether registry endpoints enforce authentication and authorization.
- Whether schema evolution alters semantics or field defaults.
- How consumers handle unknown/removed fields.

Never allow messages to specify arbitrary schema URLs or registry endpoints. Use preconfigured registries, secure caches, and appropriate schema ID/subject allowlists.

## CBOR, MessagePack, and custom binary formats

Binary formats shrink payloads and boost performance, yet parsers must handle length prefixes, tags, nested structures, extension types, and truncated data safely.

Controls:

- Validate frame lengths before allocating buffers.
- Reject negative lengths, overflows, truncated frames, and unauthorized trailing data.
- Cap depth, item counts, string lengths, and binary blob sizes.
- Accept only explicitly defined tags/extension types.
- Never map extension payloads to arbitrary classes.
- Enforce explicit endianness, integer ranges, and signedness.
- Use maintained parsers and fuzz-test in development environments.
- Define versions and compatibility rules for custom formats.

Never roll your own binary parser when maintained standard libraries exist. If a custom format is unavoidable, document framing, keep parser state machines simple, test malformed inputs, and bound resources per field.

## Envelopes, message types, and schema versions

A message envelope helps consumers identify event type, version, timestamps, and correlation. Envelopes should stay minimal with explicit schemas.

Example:

~~~json
{
  "message_id": "01JEXAMPLE0000000000000000",
  "message_type": "order.created",
  "schema_version": 1,
  "issued_at": "2026-11-28T10:30:00Z",
  "expires_at": "2026-11-28T11:00:00Z",
  "producer_id": "orders-api",
  "correlation_id": "req-7f3a",
  "payload": {
    "order_id": "ord-123",
    "tenant_id": "tenant-a"
  }
}
~~~

Fields like `producer_id`, `tenant_id`, `issued_at`, or `role` inside a payload do not constitute trust proof on their own. Consumers must verify provenance via broker ACLs, workload identity, signatures, or appropriate trust mechanisms. Producer-supplied timestamps can drift; enforce clock-skew and expiry policies. Message IDs must drive idempotency/replay tracking rather than serving merely as log fields.

Schema versions should version the data contract rather than class names or runtime versions. Consumers must define:

- Supported versions.
- Whether backward/forward compatibility applies.
- Whether unknown fields are ignored, preserved, or rejected.
- How long deprecated fields remain readable.
- Whether older consumers can process newer events safely.
- Whether producers can roll back without consumers misinterpreting messages.

## Content-Type, framing, and parser consistency

Some systems determine formats via `Content-Type`, headers, magic bytes, or schema IDs. If layers disagree, a single byte sequence can be parsed differently.

Principles:

- Select formats from endpoint/topic configurations or `Content-Type` allowlists.
- Never allow clients to select parser classes, serializer plugins, or schema URLs.
- Reject unsupported `Content-Type` values or payloads mismatched with declared types.
- Define charsets, encodings, and byte orders explicitly where required by the format.
- Validate framing and length prefixes prior to parsing.
- Avoid parsing once at a gateway under one format and re-parsing at the backend under another.
- When using canonicalization, sign/verify over a clearly defined representation.
- Reject trailing bytes or concatenated documents unless allowed by the contract.

Parser differentials across WAFs, gateways, schema validators, and consumers enable bypasses. Standardize parser semantics or test every discrepancy capable of affecting security decisions.

## Provenance verification, signatures, and integrity

Broker authentication proves a producer is allowed to publish under broker policies; it does not always prove an individual message was created by a specific business service if multiple producers share credentials or broker ACLs are broad. For high-impact messages, consider message-level provenance verification.

Mechanisms:

- HMAC using dedicated secrets between producer and consumer.
- Digital signatures with producer private keys and consumer-trusted public keys.
- Broker ACLs and workload identities scoped to specific topics/queues.
- mTLS between producers and brokers.
- Envelope- or protocol-level integrity protection.

When verifying signatures:

- Define the exact signed byte sequence, including covered headers/metadata.
- Never parse and re-serialize before verifying unless using standardized, consistent canonicalization.
- Enforce modern algorithms and fixed settings; never let payloads select arbitrary algorithms.
- Select keys by key ID looked up in a configured trust store; never fetch public keys from message-supplied URLs.
- Use constant-time comparison for MACs when supported by the library.
- Enforce key rotation, key revocation, and versioning.
- Bind signatures to message type, audience/topic, producer, and lifespan to prevent cross-context reuse.

For instance, a signature for `order.created` must not validate as proof for `payment.refund`. Apply domain separation or sign an envelope binding message type, topic/audience, message ID, and payload bytes.

Signatures do not prevent replays. Consumers still need expiry, idempotency keys, nonces, or processed-state tracking. Encryption does not replace integrity either; when both confidentiality and integrity are needed, use authenticated encryption or vetted protocols.

## Compression and resource limits

Messages may be compressed to cut transit and storage overhead. If a consumer decompresses externally controlled data without bounds, a tiny payload can expand massively, exhausting CPU, memory, or disk.

Controls:

- Cap compressed byte size.
- Cap decompressed byte size.
- Cap compression ratios and decompression time.
- Cap compression layers; avoid unnecessary nested compression.
- Verify format checksums/integrity.
- Decompress via streaming with byte quotas when libraries support it.
- Never pre-allocate buffers solely from message-declared lengths prior to bounds checks.
- Cap structural depth, field counts, array lengths, string lengths, and total node counts.
- Apply timeouts and concurrency limits to parsers.

Broker-side caps do not substitute for consumer-side caps. Brokers may cap wire message size while consumers still unpack HTTP payloads, files, archives, or intermediate compressed layers.

## Schema validation and business validation

Validation should be layered:

1. **Transport/framing:** does the message have valid byte lengths, `Content-Type`, framing, and encoding?
2. **Parser safety:** does the parser enforce resource caps and avoid arbitrary object constructors?
3. **Schema validation:** do fields, types, required keys, ranges, and versions match the contract?
4. **Semantic validation:** do values make sense in the business context?
5. **Authorization:** does the producer/actor hold permission to execute the action on the target resource/tenant?
6. **State validation:** is the operation valid given current state and not already processed?

For instance, a schema-valid message carrying `order_id` and `tenant_id` still does not prove the producer is authorized to update that order. The consumer must look up the order in the backend, verify tenant and state, and only then execute side effects.

Never rely solely on producer-side validation. Consumers must verify independently because messages can originate from older producers, compromised producers, replays, or operational tools. Never trust `role`, `is_admin`, `user_id`, or `tenant_id` merely because they appear in payloads.

## Injection after deserialization

Once parsed, data can flow into dangerous sinks. Serializers do not sanitize data for downstream usage contexts.

| Sink | Risk | Control |
|---|---|---|
| SQL queries | SQL injection | Parameterized queries, allowlisted identifiers, and least-privilege DB roles |
| Shells/processes | Command injection | Avoid command string concatenation; use argument-array APIs and allowlists |
| URL fetchers | SSRF | Scheme/host allowlists, DNS/redirect validation, and egress controls |
| Filesystems | Path traversal | Resource IDs, canonicalization, and containment checks |
| HTML/templates | XSS/template injection | Context-aware output encoding and properly sandboxed templates |
| LDAP/query languages | Injection | Parameterized APIs or grammar-appropriate escaping |
| Logs | Log injection or secret leaks | Structured logging, field sanitization, and redaction |
| Configuration loaders | Unsafe object construction or config overrides | Safe loaders, allowlisted fields, and schema validation |

Never concatenate parsed values directly into commands, paths, URLs, or templates. Use parameterized APIs and enforce authorization right at the execution point.

## Replay, duplicates, and idempotency

Messages valid by signature or schema can still be resent. Queues may provide at-least-once delivery, retries, or redrives; event streams may let consumers rewind offsets. Therefore, consumers must guard against duplicates and replays.

- Assign stable message IDs or idempotency keys.
- Persist processing state in a datastore with appropriate consistency guarantees.
- Check whether the message was already processed prior to side effects.
- Enforce `issued_at`/`expires_at` with bounded clock skew where suitable.
- Bind signatures to audience/topic and message type.
- Never rely on standalone timestamps as anti-replay defense.
- Maintain approved workflows for DLQ redrives and historical event replays.
- Design transactional outbox/inbox patterns when coordinating messages with databases.

If a consumer crashes after executing a side effect but before acknowledging, the message may be redelivered. Idempotency must guard the side effect itself, not merely record message receipt.

## Error handling, quarantine, and DLQs

Malformed or schema-invalid messages must follow policy. Never infinitely retry a payload guaranteed to fail parsing.

Classification:

- **Transient errors:** temporary DB errors, timeouts, or unavailable dependencies; retry with backoff.
- **Permanent validation errors:** invalid schemas, out-of-range fields, or unsupported types; reject/quarantine.
- **Security validation failures:** invalid signatures, unauthorized producers, replays, or suspicious payloads; audit and alert.
- **Poison messages:** consistently crash or error consumers; cap attempts and route to the DLQ.

DLQs may store malicious payloads, secrets, or personal data. Enforce encryption, restricted read permissions, retention, auditing, and redrive procedures. Never manually edit messages and push them back into queues without validation, owners, and evidence. Error logs should record message ID, schema version, parser error category, and correlation ID; avoid logging full payloads.

## Designing a message serializer inventory

Each message flow needs a serializer/deserializer entry documenting format, producer, consumer, parser, and controls.

| Field | Information to record |
|---|---|
| Message flow ID | Integration flow identifier |
| Topic / queue / endpoint | Message transport resource |
| Producer / owner | Emitting workload and accountable team |
| Consumers | Receiving workloads, services, functions, or partners |
| Format / encoding | JSON, XML, YAML, Protobuf, Avro, CBOR, or custom |
| Serializer library | Name, version, and configuration |
| Deserializer library | Name, version, parser options, and runtime |
| Schema / version | Schema ID, subject, compatibility, and owner |
| Type mapping | Message types, discriminators, and handler allowlists |
| Content-Type / framing | Headers, charset, length prefixes, and format detection |
| Size / depth limits | Compressed/uncompressed size, depth, node, array, and string limits |
| Compression | Codec, ratio caps, and decompression policies |
| Provenance / integrity | Broker identity, HMAC/signatures, key IDs, and audiences |
| Encryption | TLS, payload encryption, key references, and rotation |
| Validation | Schema, semantic, authorization, and state validation |
| Replay / idempotency | Message IDs, deduplication stores, expiry, and replay policies |
| Error handling | Retries, quarantine, DLQ, redrives, and retention |
| Sensitive data | Classification, redaction, and data retention |
| Monitoring | Parse failures, unknown schemas, signature failures, and latency |
| Lifecycle / evidence | Active/deprecated, tests, owner, and verification date |

Never store private keys, HMAC secrets, tokens, or sensitive payloads in the inventory. Use protected key references and schema registry references. Explicitly document whether parsers support native object deserialization or polymorphic typing; these are crucial attack-surface properties.

## Message serializer discovery and assessment workflow

### 1. Define message flow scope

Enumerate in-scope queues, topics, streams, API endpoints, webhooks, file exchanges, caches, and integrations. Identify producers, consumers, owners, environments, and data categories. Include DLQs, retry paths, replay tools, and schema registries.

### 2. Locate serializers and deserializers

Inspect source code, dependency manifests, runtime configs, framework middleware, message handlers, and deployments. Hunt for native object serialization, polymorphic typing, custom converters, XML parsers, YAML loaders, schema registry clients, and compression libraries.

### 3. Identify formats and schemas

Record `Content-Type`, encodings, framing, schema IDs/versions, type discriminators, and compatibility rules. Determine which parsers run at gateways, broker adapters, and consumers. Check whether all systems interpret identical payloads consistently.

### 4. Evaluate parser safety

Verify parsers do not instantiate arbitrary objects, fetch external entities/schemas, permit arbitrary type resolvers, and enforce limits on bytes, depth, nodes, arrays, strings, decompression, and parse duration. Check dependency versions and live configs.

### 5. Evaluate provenance and integrity

Identify broker ACLs, workload identities, mTLS, HMAC, or signatures. Check which bytes are signed, key lookups, audience/topic bindings, rotation, expiry, and replay controls. Never treat payload `producer_id` as proof without verification.

### 6. Evaluate validation and business actions

Check schemas, types, ranges, duplicate keys, unknown fields, tenants, object ownership, roles, states, and idempotency. Trace parsed data onward to SQL, shells, URLs, paths, templates, files, or API calls.

### 7. Scoped testing

Use fixtures and synthetic messages. Test malformed inputs, duplicate keys, unknown types, oversized/deep payloads, invalid signatures, expired messages, replays, schema mismatches, compression limits, and DLQs. Never send exploit payloads or destructive messages into out-of-scope systems.

### 8. Record findings, prioritize, and update the inventory

Document the flow, producer/consumer, format, parser, schema, key references, limits, validation, owner, evidence, and priority. Track remediation and update whenever libraries, schemas, message types, producers, consumers, or transports change.

## Example: serialized and processed payment events

A Payment API emits `payment.completed` events to a topic. A billing worker receives messages, updates invoices, and sends notifications. Messages carry event ID, payment ID, order ID, tenant ID, currency, and amount. Only the Payment API may publish to the topic; the billing worker may consume only the declared topic.

~~~json
{
  "message_id": "evt-01JEXAMPLE",
  "message_type": "payment.completed",
  "schema_version": 2,
  "issued_at": "2026-11-28T10:30:00Z",
  "producer_id": "payment-api",
  "audience": "billing-worker",
  "payload": {
    "payment_id": "pay-123",
    "order_id": "ord-456",
    "tenant_id": "tenant-a",
    "amount_minor": 12500,
    "currency": "VND"
  }
}
~~~

The consumer must not trust `producer_id` or `tenant_id` solely on the payload's say-so. Processing flow:

1. Broker authenticates the publisher's workload identity and enforces topic publish policies.
2. Consumer receives bytes and checks `Content-Type`, size, and supported schema version.
3. If message signatures are used, the consumer verifies over the specified byte representation prior to parsing.
4. Deserializer uses a safe parser with resource bounds enforced.
5. Consumer validates schema, event type, amount range, currency, and required fields.
6. Consumer looks up the payment/order in the database, verifying tenant and current state.
7. Idempotency store checks whether the event ID was already processed.
8. Consumer updates the invoice transactionally and records processing status.
9. Post-commit, consumer acknowledges the message; permanent errors route to quarantine/DLQ per policy.

If the payload claims an amount differing from the payment record, the consumer relies on the authoritative business source or rejects per rules. If the event is replayed, idempotency prevents duplicate updates or notifications. If the schema version is unsupported, the message is quarantined rather than guessed.

### Scenarios to verify

| Scenario | Expected result |
|---|---|
| Legitimate publisher sends schema-valid event | Consumer parses and processes per permissions |
| Another principal publishes to topic | Broker rejects |
| Message carries type outside allowlist | Rejected/quarantined |
| JSON contains duplicate keys | Strict parser rejects |
| Message is oversized or overly deep | Rejected before excessive resource consumption |
| Invalid signature or untrusted key | Payload is not processed |
| Audience mismatches consumer | Rejected |
| Payload tenant mismatches payment record | Rejected and audited |
| Event ID already processed | Zero duplicate side effects |
| Unsupported schema version | Quarantined/DLQ and alerted |

## Message serializer risk prioritization

Factors to weigh when ranking:

- Consumers deserializing native objects or letting payloads pick arbitrary classes/types.
- Parsers allowing external entities, unsafe YAML constructors, or arbitrary schema URLs.
- Messages arriving from the Internet, partners, or producers holding broad publish rights.
- Missing size/depth/decompression limits.
- Gateways and backends parsing identical payloads differently.
- Duplicate keys or numeric precision capable of altering transaction semantics.
- Consumers trusting tenant, role, producer, or amount directly from payloads.
- Signed messages lacking audience/topic/type bindings or anti-replay checks.
- Parsed values reaching SQL, shells, URLs, paths, or templates without controls.
- DLQs/logs/traces retaining sensitive data or malicious payloads.

| Priority | Indicators | Action |
|---|---|---|
| Critical | Unsafe deserialization from untrusted sources capable of code/side-effect execution; parsers reaching privileged data or networks | Halt dangerous parse paths per incident workflows, isolate consumers, and migrate to safe formats |
| High | Broad type resolvers, missing parser limits, unverified signatures/provenance, or payload-driven business authorization | Narrow types, bound parsers, authenticate producers, and enforce consumer authorization |
| Medium | Incomplete schema versioning, duplicate-key handling, numeric ranges, DLQs, or monitoring | Add strict validation, inventory entries, and scheduled tests |
| Low | Explicit formats/schemas, safe parsers, verified provenance, and tested bounds | Maintain lifecycle reviews |

Actual priority depends on message provenance, consumer privileges, data sensitivity, exploitability, and post-parse actions. Even a parser ingesting solely internal messages carries risk if multiple producers or workloads can publish.

## Testing and post-remediation verification

Tests should demonstrate that parsers safely reject malformed data and consumers execute only authorized actions:

- Unsupported formats and `Content-Type` values are rejected.
- Parsers do not instantiate arbitrary classes/objects from payloads.
- XML DTDs/external entities are disabled unless needed.
- YAML uses safe loaders with bounded aliases/depth/resources.
- JSON duplicate keys, non-standard numbers, and wrong types are rejected per policy.
- Protobuf/Avro schema versions and unknown fields follow the contract.
- Type discriminators select only allowlisted handlers.
- Payload byte size, decompressed size, depth, array counts, and parse times are capped.
- Signatures/HMAC verify over exact representations using keys from trust stores.
- Audience, topic, message type, expiry, and producer identity are validated.
- Message replays/duplicates create zero repeated side effects.
- Tenant, object, role, and business state are verified from authoritative sources.
- Parsed values pass through parameterized APIs or context-appropriate encoding.
- Error logs exclude secrets and full sensitive payloads.
- DLQs, quarantine, and redrives enforce proper permissions, retention, and auditing.

Run message fixtures, parser unit tests, contract tests, and integration tests in approved environments. Run fuzz testing in isolated environments with CPU/memory caps and zero connection to production data. Never test gadget chains or code-execution payloads against live user-facing systems.

## Maintaining the inventory across the lifecycle

The message serializer surface changes when adding producers/consumers, upgrading libraries, changing schemas, or swapping brokers. Update the inventory when:

- Adding or removing topics, queues, endpoints, producers, or consumers.
- Changing JSON/XML/YAML/Protobuf/Avro/CBOR or custom formats.
- Updating serializer/deserializer libraries, versions, or parser options.
- Enabling polymorphic typing, custom converters, or native serialization.
- Changing schemas, field types, field numbers, defaults, or compatibility modes.
- Changing `Content-Type`, charsets, framing, compression, or size limits.
- Changing HMAC/signature algorithms, keys, audiences, or trust stores.
- Changing retry, DLQ, redrive, replay, or idempotency logic.
- Discovering parser vulnerabilities, type confusion, duplicate-key ambiguity, or resource exhaustion.

Integrate schema compatibility checks, dependency scanning, parser configuration reviews, and malformed-input tests into CI/CD. Schema updates require owner and consumer-impact reviews. When retiring a message type, revoke producer permissions, stop consumers, handle retention/DLQs, and update the schema registry.

Useful metrics include percentage of flows with schemas/owners, consumers using native deserialization, parsers lacking resource limits, unknown schema/type counts, parse failure rates, signature failures, duplicate/replay counts, DLQ age, messages logging sensitive payloads, and consumer update lag after schema changes.

## Common misconceptions

- **"JSON is always safe."** JSON avoids many native object deserialization risks, yet it remains susceptible to duplicate keys, type confusion, parser DoS, and post-parse injection.
- **"Messages from internal brokers are trustworthy."** Producers can be compromised or hold overly broad publish rights; consumers must still validate data.
- **"A valid schema means a valid action."** Schemas do not prove permissions on tenants, objects, or transactions.
- **"Validating after deserializing is enough."** Side effects from unsafe constructors or external entities can fire during parsing itself.
- **"Safe YAML loaders prevent all DoS."** They curb arbitrary object construction, yet alias, depth, size, and timeout limits remain essential.
- **"Valid signatures prevent replays."** Signatures verify integrity/provenance; consumers still need expiry and idempotency.
- **"Encryption guarantees messages cannot be tampered with."** Encryption does not inherently guarantee integrity without authenticated encryption or MAC/signatures.
- **"Unknown fields should always be ignored."** Depending on the contract, new fields can alter semantics; enforce clear compatibility policies.
- **"Polymorphic typing is convenient so enabling it globally is fine."** Payload-controlled type discriminators expand instantiable classes.
- **"Broker message size limits are enough."** Decompression and deeply nested structures consume far more resources than wire bytes.
- **"Producer-asserted `tenant_id` suffices for data partitioning."** Consumers must verify tenants from identities and authoritative sources.
- **"DLQs only hold failed messages so they aren't sensitive."** DLQs can hold malicious payloads, secrets, or personal data.

## Self-check

1. How do serialization and deserialization differ, and why is a deserializer a trust boundary?
2. How can unsafe native object deserialization trigger gadget chains?
3. How can duplicate JSON keys cause parser differentials?
4. Why must XML parsers disable DTDs and external entities when handling untrusted data?
5. Which resource limits do safe YAML loaders still require?
6. How must Protobuf field numbers and Avro schema compatibility be managed?
7. Which fields/contexts should message signatures bind to curb replays and cross-context abuse?
8. Distinguish parser validation, schema validation, business validation, and authorization.
9. Which bounds are needed for compressed and nested messages?
10. Which changes should trigger a review of the message serializer inventory?

## Conclusion

Message serializers govern how data is represented, transmitted, and reconstructed across components, making serializers/deserializers an integral part of the integration attack surface. Secure governance prioritizes explicit-schema data formats, avoids native object deserialization, restricts parser types and resources, handles encoding/framing consistently, verifies provenance and integrity when required, and enforces business authorization post-parse. Anti-replay, idempotency, controlled DLQs, and lifecycle inventorying keep messages from becoming vehicles for malicious data or unauthorized actions.
