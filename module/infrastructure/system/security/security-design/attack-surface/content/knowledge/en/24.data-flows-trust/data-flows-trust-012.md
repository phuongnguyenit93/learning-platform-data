# Serialization Boundary

## Learning Objectives

After this lesson, you will be able to:

- Explain how serialization and deserialization create data processing boundaries across APIs, queues, files, caches, and inter-service communication.
- Identify risks when untrusted data enters parsers or is instantiated into objects with behavior.
- Distinguish syntactic validity, schema validity, business semantics, and action authorization.
- Design deserialization workflows with limits on type, nesting depth, size, time, and resources.
- Protect signatures, canonicalization, encoding, and data transformation steps throughout the flow.
- Plan testing and monitoring for serialization points across the attack surface.

## 1. What Is a Serialization Boundary?

Serialization converts in-memory data or structures into a storable or transmittable representation, such as JSON, XML, YAML, Protocol Buffers, CBOR, or a custom binary format. Deserialization reads that representation and reconstructs data structures inside a program.

A **serialization boundary** is a point where data passes through an encoder, decoder, parser, or type converter to transition from one representation to another. This boundary appears in many places:

- A browser sends JSON to an API, and the API parses the request body.
- A service writes an event to a message broker; a worker reads and reconstructs the event.
- An application stores objects in a cache or database and restores them on read.
- A user uploads CSV, XML, YAML, image, or document files to the system.
- A service receives payloads from webhooks or partner integrations.
- A component converts data from JSON to Protobuf, XML to internal objects, or an old schema to a new schema.

Each boundary can expand the attack surface because parsers must handle data that may be tampered with, truncated, malformed, or crafted to trigger abnormal code paths. When a parser materializes data into objects, defects can go beyond rejecting a malformed string: the program might allocate excessive memory, spin in a CPU-heavy loop, instantiate unintended objects, or invoke unsafe initialization logic.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventory serialization points as part of entry points, data flows, and trust boundaries. Document the data source, format, parser library, configuration, permitted types, consumers, and permissions the data can influence.

## 2. Distinguishing Verification Layers

A payload can pass one step yet remain unsafe at the next. Never collapse everything into a single conclusion that "data is valid."

| Verification Layer | What Is Verified | Example | What Remains Unverified |
|---|---|---|---|
| Framing and transport | Message boundaries, length, and transport channel are handled properly. | Request body fits size limit; frame is untruncated. | Whether inner content is properly formatted. |
| Syntax | Bytes or text conform to format syntax. | JSON parses cleanly; XML is well-formed. | Whether fields have valid types and business meaning. |
| Schema and types | Structure, fields, types, version, and basic value ranges match contract. | `amount` is a decimal in allowed range; required fields exist. | Whether the sender is permitted to request that action. |
| Business semantics | Data relationships and state make sense in system context. | Order exists; currency and amount match transaction. | Whether the principal is authorized to alter the order. |
| Authentication and authorization | Source identity and resource/action permissions are verified. | Valid token; caller is authorized to update that order. | Whether data is safe to render, query, or pass to another parser. |

A JSON parser accepting `{"role":"admin"}` confirms only that it is valid JSON. A schema may confirm `role` is a string. Neither step proves the sender is authorized to choose that role. Likewise, well-formed XML does not mean safe XML; a successfully constructed object does not mean a trustworthy object.

## 3. Why Serialization Boundaries Are Attack Targets

### Parsers Process Externally Controlled Data

Parsers are often complex libraries handling many edge cases and prone to implementation flaws. Attackers can send malformed structures, excessive nesting, huge element counts, very long strings, extreme numbers, or field combinations that cause abnormal resource consumption.

### Deserialization Can Instantiate Behavioral Objects

Some frameworks and formats allow specifying concrete types, polymorphic types, class names, tags, or object graphs. If an application lets payloads select arbitrary types, object construction can trigger constructors, hooks, callbacks, or state-restoration methods. In environments with dangerous classes or unsafe dependencies, this can cause unintended behavior, file read/write, internal network access, or code execution.

This risk is commonly termed insecure deserialization. Not every serialization format automatically executes code; severity depends on the format, library, configuration, allowed types, and gadgets present in the runtime. Even so, secure designs avoid instantiating arbitrary objects from untrusted data.

### Parser Differentials Can Skew Decisions

Two components can interpret the same data differently due to rules around duplicate keys, Unicode, numbers, dates/times, nulls, booleans, encoding, or canonicalization. If a gateway inspects one interpretation while a backend service parses another, an attacker can bypass checks at the front layer and trigger behavior in the back layer.

### Data Can Cross Multiple Consecutive Boundaries

A request may be parsed into an object, normalized, serialized into a queue, re-parsed in a worker, stored in a database, and serialized again for another API. Each hop can alter representation, strip provenance metadata, or introduce new meanings. Validation at the first point does not guarantee data remains safe after every transformation.

## 4. Risk Categories to Identify

| Risk Category | How It Occurs | Potential Consequences |
|---|---|---|
| Insecure object deserialization | Payload controls class, type metadata, or object graph construction. | Unintended logic execution, resource access, or code execution depending on runtime conditions. |
| Type confusion and polymorphic abuse | Decoder accepts subtypes not covered by the contract. | Bypassed checks, unsafe casts, or privileged code paths triggered. |
| Parser differentials | Layers parse the same payload under differing rules. | Gateway, signature, or schema bypass; field misinterpretation. |
| Duplicate keys and ambiguity | An object contains repeated keys or ambiguous encodings. | Gateway and application pick different values. |
| Resource exhaustion | Oversized, deeply nested, high-element, hyper-compressed, or CPU-heavy payloads. | Exhausts RAM, CPU, threads, disk, or stalls the service. |
| XML External Entity (XXE) | XML parser processes unnecessary external entities or DTDs. | Local file reads, unintended outbound calls, or SSRF depending on config. |
| Unsafe YAML tags / constructors | YAML loader permits tags or constructors instantiating arbitrary types. | Unintended object creation or runtime behavior execution. |
| Encoding and canonicalization | Unicode, percent-encoding, separators, or numbers normalized inconsistently. | Bypassed checks, broken signatures, or wrong resource identifiers. |
| Schema/version drift | Producer and consumer run incompatible contract versions. | Lost fields, shifted semantics, unsafe fallbacks, or crashes. |
| Framing and truncation | Message length, frame boundaries, or decompression left unchecked. | Desynchronized messages, skipped data, or parser desync. |

When assessing risk, consider both exploitability and parser placement. A parser inside a worker allowed to read multiple buckets or call internal services has far greater impact than an isolated parser handling only a single temporary file.

## 5. Designing Safe Deserialization Boundaries

### Choose Formats and Parsers Deliberately

Prefer formats with explicit contracts and actively maintained libraries. For APIs and events, schema-backed JSON is usually easier to govern than runtime-coupled object serialization. For internal communication requiring performance or strict schemas, Protobuf or well-specified binary formats work well. Choosing a format never replaces configuring the parser securely.

Avoid native object serialization mechanisms when exchanging data with users, partners, or across distinct trust domains. Formats such as Java native serialization, PHP `unserialize`, Python `pickle`, and similar mechanisms can instantiate objects or invoke runtime-specific hooks; use them only when data and runtime sit strictly within a tightly controlled boundary with appropriate safeguards. Never deserialize untrusted data with these mechanisms.

### Use Type and Structure Allowlists

- Map payloads onto DTOs or simple data structures containing only required fields.
- Disable polymorphic typing or auto-typing if the application does not require it.
- Where polymorphism is required, define an explicit, narrow subtype allowlist.
- Never load class names, module names, or constructor paths dynamically from payloads.
- Never let payloads control callbacks, factories, plugins, arbitrary serializers, or arbitrary object references.
- Reject or strip unsupported fields per explicit policy; never silently interpret unknown fields as privileges or config.

### Enforce Resource Limits Before and During Parsing

Limits must span multiple layers because post-parse checks may arrive too late:

- Maximum body or frame size before buffering the full payload into memory.
- Read timeouts, parse timeouts, and overall processing deadlines.
- Nesting depth, element counts, field counts, string lengths, and numeric bounds.
- Maximum decompression ratio and total decompressed size.
- Maximum instantiated objects/nodes; worker memory and concurrency caps.
- Batch record limits and retry caps.

Do not rely solely on `Content-Length`, as headers can be missing or misleading. When streaming, count actual bytes and abort upon crossing thresholds. When compression is supported, cap both compressed and decompressed sizes to stop compression bombs.

### Enforce Strict Schema Validation

Specify required fields, optional fields, data types, value ranges, lengths, patterns, array bounds, unknown-field rules, and schema versions. Avoid implicit coercion such as parsing arbitrary strings into numbers or accepting inconsistent date/time formats. For monetary amounts, specify exact units, scale, rounding, and currency; never rely on binary floating point where exact decimals are required.

Validate cross-field relationships and business state after parsing. For example, `status=PAID` must not be accepted merely because it is a valid enum; verify against the transaction and permitted transitions from current state.

### Handle Errors Safely

Parser errors must lead to rejection or quarantine per policy. Never automatically fall back to a more lenient parser, skip signature checks, or enable permissive modes to "try to read anyway." Client-facing error messages should be concise; internal logs should record error codes and locations without storing raw sensitive payloads or secrets.

## 6. Encoding, Canonicalization, and Signatures

Canonicalization converts data into a standard representation so components compute or compare consistently. This is critical when data is signed, hashed, matched against policies, or used as lookup keys.

For example, two JSON objects may carry identical meaning while differing in key order or string escaping. If signatures cover raw bytes, any byte change alters the signature. If signatures cover a canonical representation, producer and consumer must use the exact same canonicalization algorithm and parsing rules.

Practical principles:

1. Clarify whether signatures cover raw bytes, selected headers, timestamps, or a canonical representation; follow the protocol specification.
2. When signing raw bodies, verify the signature over the exact received byte sequence before parsing or transforming content.
3. When protocols require canonicalization, use standard implementations and aligned versions; never hand-roll key sorting or Unicode normalization rules.
4. Reject duplicate keys and ambiguous forms if they could cause producer, gateway, and consumer to interpret data differently.
5. Specify charset and encoding explicitly; avoid arbitrary fallbacks among UTF-8, UTF-16, or locale encodings.
6. After parsing and verifying signatures, still validate schema, provenance, freshness, permissions, and business semantics.

A valid signature provides evidence only for the scope it covers. It does not prove the payload is business-valid, non-replayed, or that the sender is authorized to modify the target resource.

## 7. Format and Parser Configuration Examples

### JSON APIs

For JSON, decide how to handle duplicate keys, huge numbers, `null`, unknown fields, and nesting depth. Some libraries keep the last value on duplicate keys, while others keep the first or raise an error. If the API gateway and application behave differently, a request can be inspected under one payload and executed under another.

Example payload:

```json
{
  "account_id": "acct-204",
  "amount": "125.50",
  "currency": "VND",
  "memo": "Invoice payment"
}
```

The application should parse with bounded limits, reject duplicate keys, validate the schema, and verify `account_id` against the caller's identity server-side. The `amount` field should have an explicit type and representation in the contract; never let each component choose its own number-parsing behavior.

### XML

If DTDs and external entities are unneeded, disable them. Disable external general entities, external parameter entities, and network/file access from the parser; limit entity expansion, depth, and size. Verify configuration against the exact runtime library version deployed. For simple data exchange, consider a less feature-heavy format.

### YAML

YAML features a rich tag and type system. For external content, use safe loaders constructing only basic data types; disallow custom constructors or arbitrary tags. Bound alias expansion, depth, and node counts. Internal configuration files also require write protection since config files can control service behavior.

### Binary Formats and Schema Registries

Protobuf, Avro, and CBOR still require size, depth, and field-count limits. Schema registries manage compatibility but do not authenticate senders or enforce business permissions. Control who can publish schemas, review validation-relaxing changes, enforce compatibility modes, and define how consumers handle new fields or unknown enums.

## 8. Real-World Example: API Ingesting Data and Publishing to a Queue

Suppose an API receives a transfer-creation request and emits an event for a worker to process. If the API parses JSON and serializes an arbitrary object into the queue, the trust boundary stretches to the worker. The worker must never assume an event is verified merely because it came from an internal broker.

```mermaid
flowchart LR
    A[Client / T0] --> B[HTTP framing and body limit]
    B --> C[Safe JSON parser]
    C --> D[Schema and business rules]
    D --> E[Authentication and authorization]
    E --> F[Allowlisted event DTO]
    F --> G[Message broker]
    G --> H[Worker parse and schema/version check]
    H --> I[Permission, state and idempotency checks]
    I --> J[(Ledger / database)]
```

At the API, enforce size limits before parsing, reject ambiguous JSON, validate schemas, and check account ownership and caller permissions. Then construct a fresh event DTO containing only required fields, attaching event ID, schema version, and provenance metadata. Never serialize raw request objects or framework objects holding sessions, permissions, or internal references.

At the worker, verify producer or queue access per broker controls, re-check version and schema, cap payload sizes, prevent duplicate execution, and verify resource state before writing. Workers can receive messages from retries, dead-letter queues, or other producers, so checks must hold at the consumer.

Pseudocode example:

```text
function createTransfer(request, principal):
    body = readBodyWithLimit(request, MAX_BODY_BYTES)
    input = parseJsonStrict(body,
        rejectDuplicateKeys = true,
        maxDepth = 16,
        maxStringBytes = 4096,
        maxNumberDigits = 32)

    validateSchema(input, TransferRequestV1)
    validateBusinessRules(input)
    authorize(principal, "transfer:create", input.sourceAccount)

    event = TransferRequestedV1(
        eventId = newEventId(),
        sourceAccount = input.sourceAccount,
        destination = input.destination,
        amount = parseExactDecimal(input.amount),
        currency = input.currency,
        actorId = principal.subject)

    publishToAuthorizedQueue(serializeJson(event))
```

This pseudocode illustrates control order and boundaries. Function names, limits, and schemas must be replaced with libraries, contracts, and thresholds suited to the actual system. The worker still must perform independent checks before applying the event.

## 9. Real-World Example: Processing Partner-Submitted Files

A partner sends compressed XML files on a schedule. An ingestion pipeline might proceed as follows:

1. Authenticate channel and sender per integration contract; record partner ID, receipt timestamp, and original file hash.
2. Cap compressed file size, content type, upload duration, and submission frequency.
3. Decompress in an isolated staging zone, capping total decompressed size and archive entry count.
4. Parse using an XML parser with DTDs/external entities disabled; cap depth, node count, and parse time.
5. Validate against allowed schema versions, then validate business rules and cross-record relationships.
6. Map data into an allowlisted internal DTO; retain no class metadata or arbitrary parser structures.
7. Reconcile tenant, partner permissions, identifiers, and freshness; process idempotently before writing.
8. Quarantine failed files, log reason codes, and allow controlled replay once root causes are resolved.

A file hash identifies the received byte sequence; it does not prove sender identity without accompanying authentication. A partner signature proves origin and integrity within the signed scope; schemas, permissions, and business content still require verification.

## 10. Managing Schemas and Version Changes

Serialization boundaries often outlive a single application release. Producers may upgrade before consumers, messages may sit in queues for hours, cached data may span deployments, and archived files may be read years later. Thus, schema evolution is part of secure design.

- Include an explicit schema version in messages or envelopes.
- Define compatibility policies: whether new fields are required, how legacy consumers handle them, and whether unknown enums are rejected or mapped to an unknown state.
- Never repurpose old fields for new meanings or units.
- For breaking changes, introduce a new version or controlled migration.
- Validate schemas at both producers and consumers; do not rely solely on a registry.
- Control who can create and publish schemas, reviewing changes that relax validation.
- Keep representative test payloads and edge cases for all supported versions.
- Set deprecation dates for legacy schemas and plans for draining old messages.

When converting between two schemas, document source version, target version, and mapping rules. Dropped, renamed, or type-converted fields can strip security metadata or ownership if migrations are carelessly designed.

## 11. Testing Serialization Boundaries

Testing must cover formats, libraries, configurations, and real execution paths. Include these categories:

| Category | Representative Test Cases | Expected Result |
|---|---|---|
| Syntax | Malformed JSON/XML/YAML, invalid bytes, truncated payloads. | Controlled rejection; parser does not crash or fall back to weaker modes. |
| Duplicates and ambiguity | Duplicate JSON keys, equivalent Unicode, inconsistent encodings. | Rejected or handled by a single documented rule. |
| Schemas and types | Missing fields, unknown fields, wrong types, unknown enums, out-of-range numbers. | No out-of-contract actions; errors clearly categorized. |
| Object construction | Type metadata, class names, tags, or subtypes outside allowlists. | No arbitrary types loaded; payload rejected. |
| Resource exhaustion | Oversized payloads, deep nesting, high element counts, long strings, archive expansion. | Blocked within limits; service remains responsive to valid requests. |
| XML/YAML specifics | DTDs, external entities, alias expansion, custom tags. | Dangerous features disabled or payloads rejected. |
| Signatures | Altered raw body, differing canonicalization, stale timestamps, bad signatures. | Verification fails properly; payload never parsed/applied via trusted path. |
| Schema evolution | Old/new version messages, added/removed fields, new enums. | Consumers follow compatibility policy without unintended privilege elevation. |
| Multi-hop flows | Parse → transform → serialize → queue → re-parse. | Provenance metadata and control rules preserved at every hop. |

Fuzzing effectively uncovers parser crashes, infinite loops, memory bugs, and edge cases. Fuzz only in authorized environments with resource limits and test data. Regression corpora should retain triggering payloads after stripping secrets and personal data.

## 12. Monitoring and Response

Track metrics and events tied directly to parsers:

- Rejected payloads by parser, format, schema version, and error code.
- Rates of parse timeouts, size caps, depth caps, or decompression caps triggered.
- CPU, RAM, active workers, and latency per payload type.
- Frequency of unknown fields, schema mismatches, and unsupported versions.
- Spikes in bad signatures, duplicate events, message replays, and dead-letter queues.
- Changes to parser library versions, parser configs, schema registries, and schema publish rights.

Logs should include correlation IDs, producer identities, formats, schema versions, sizes, validation outcomes, and reason codes. Never log full payloads, tokens, keys, passwords, or sensitive data without explicit need and safeguards. For suspicious payloads, store sanitized samples in a quarantine store with restricted access and clear retention.

When exploitation or abnormal parser behavior is detected, temporarily throttle offending payload types or producers, isolate workers, preserve evidence, audit already-processed messages, and revoke credentials if leakage is suspected. Never delete logs or messages before confirming investigative and evidence-preservation requirements.

## 13. Serialization Boundary Review Checklist

- [ ] Sources, destinations, formats, parsers, libraries, and runtime versions are inventoried.
- [ ] Data controllable by users, partners, or producers is identified.
- [ ] Framing and real byte limits execute before buffering full payloads.
- [ ] Parsers are securely configured; DTDs, external entities, custom constructors, and auto-typing are disabled when unneeded.
- [ ] Types and subtypes are allowlisted; payloads cannot load arbitrary classes or callbacks.
- [ ] Limits exist for nesting depth, node counts, string lengths, decompressed size, time, and concurrency.
- [ ] Duplicate keys, encodings, and canonicalization rules match across gateway, producer, and consumer.
- [ ] Schemas, versions, types, ranges, and business rules are verified.
- [ ] Source identity and resource permissions are verified independently of parsing success.
- [ ] Signatures are verified over the exact byte scope or canonical representation specified.
- [ ] Transformed data retains provenance, event IDs, and required version metadata.
- [ ] Consumers re-validate payloads and handle them idempotently; internal queue messages are not blindly trusted.
- [ ] Negative tests, appropriate fuzzing, parser monitoring, and quarantine procedures exist.
- [ ] Schema, parser, or publish-permission changes are reviewed and monitored.

## 14. Self-Check

**Scenario 1:** An API gateway parses JSON and verifies the `role` field is a string. A backend service uses that value to grant administrative rights. Is this valid authorization control?

**Suggested answer:** No. Type checking verifies structure only. Roles must come from an authoritative identity source bound to an authenticated principal; resource and action permissions must be enforced server-side.

**Scenario 2:** An XML payload carries a valid signature, yet the parser is configured to allow external entities. Can it be processed immediately?

**Suggested answer:** No. Signatures do not neutralize parser risks. Verify signature scope properly, use a parser with DTDs/external entities disabled when unneeded, enforce resource limits, and validate schema and semantics before applying data.

**Scenario 3:** A producer validates a message before pushing it to a queue. Does the worker still need to parse and re-validate the schema?

**Suggested answer:** Yes. Queues may receive messages from multiple producers, messages may be stale or replayed, schemas may evolve, and the worker executes actions. Consumers must verify producers per policy, re-check schema/version, permissions, state, and idempotency.

**Applied exercise:** Choose a serialization point in your system, such as a JSON API, webhook, queue event, XML/YAML file, or cached object. Trace bytes → parser → data structure → checks → action. Document who controls the input, which types are allowed, resource limits, potential parser differentials, how signatures are verified, and where permissions are checked. Craft at least five negative payloads covering bad syntax, bad schema, duplicate/ambiguous fields, exceeded limits, and disallowed types; describe expected outcomes at the parser and consumer.

## Conclusion

A serialization boundary is a transition point where data enters a parser, materializes into new structures, and influences application behavior. Secure design controls formats, parsers, allowed types, resource limits, schemas, canonicalization, provenance, and permissions at every stage. Treat every parse and re-serialization step as part of the data flow requiring inventory, testing, and monitoring; successfully parsed data still needs contextual verification before the system trusts or acts upon it.
