# Choose Data Formats with Explicit Schemas

Serialization converts application data into a representation for storage or network transmission; deserialization parses that representation back into structures that the program can use. If a format is overly flexible, the parser is uncontrolled, or the schema is unclear, input data can instantiate unexpected objects, cause type confusion, trigger excessive resource consumption, or invoke dangerous behavior inside deserialization libraries.

**Choosing a data format with an explicit schema** means selecting a format with a well-defined grammar, a verifiable data model, versioning rules, and a maintained parser. The system needs to know which fields are permitted, which data types are valid, what size/depth limits apply, and how to handle incompatible data. A schema helps both parties agree on the same data contract; it does not by itself prove the sender is trusted, grant authorization, or make an unsafe parser safe.

For public APIs, JSON combined with JSON Schema is typically easy to observe and interoperable. For service-to-service communication or events with tightly managed schemas, Protocol Buffers or Avro may be more suitable. CBOR is useful when a compact binary representation is needed, while XML/XSD fits systems with existing XML contracts or requirements for namespaces and document structure. Regardless of the chosen format, avoid native object serialization that can reconstruct arbitrary classes or trigger constructors/gadgets during deserialization.

## 1. Format, schema, and parser are three distinct components

A secure system must define three separate layers:

| Component | Role | Examples |
|---|---|---|
| Data format | Defines how bytes or text, tokens, and structure are represented | JSON, XML, Protocol Buffers, Avro, CBOR |
| Schema/contract | Defines fields, types, required/optional, enums, constraints, and version | JSON Schema, `.proto`, Avro schema, XSD, CDDL |
| Parser/serializer | Converts representations into runtime structures and vice versa | JSON parser, protobuf runtime, Avro decoder, XML parser |

A format having a standard grammar does not mean every payload is valid. A valid schema does not mean the parser is configured securely. A parser succeeding does not mean the data satisfies business rules.

A typical pipeline includes the following steps:

1. Limit bytes, header count, and receive duration before buffering the entire body.
2. Verify `Content-Type`, encoding, and protocol version against the endpoint contract.
3. Parse using a maintained library with resource limits and without enabling unnecessary dangerous features.
4. Validate structure against a server-trusted schema.
5. Map to a DTO/command containing only fields permitted by the endpoint.
6. Perform business validation, authentication, and authorization.
7. Serialize the response using a standard library and the corresponding schema/response DTO.

Do not skip a step simply because the preceding step succeeded. For example, JSON parsing into an object only proves valid JSON syntax; passing JSON Schema only proves the structure matches the schema; authorization must still verify that the principal has permission on the specific resource.

## 2. Why does an explicit schema reduce risk?

A schema establishes an inspectable boundary between external data and internal models. When a schema is defined per endpoint/message, the application can reject or intentionally handle:

- Unknown fields or fields not permitted in the current operation.
- Wrong data types, out-of-range values, overly long strings, or oversized arrays.
- Missing required fields, misunderstood nullability, or unsupported enums.
- Nested objects containing privileged fields or excessively deep structures.
- Old/new versions incompatible with the consumer.
- Payloads that do not match the selected `Content-Type` or schema registry entry.

A schema also clarifies the contract between producer and consumer, supporting code generation, change review, and compatibility testing. However, a schema cannot replace parser resource limits, permission checks, secret protection, or context-aware output handling.

### 2.1. The system must select the schema

Do not let a request decide which schema is loaded from a URL or file path. An XML document might contain `xsi:schemaLocation`; a payload might send a schema URL in metadata; a message might self-declare a class/type. Those values must not be used to load or select arbitrary definitions.

An endpoint should be bound to a server-configured schema/version or a controlled registry. If a schema uses imports/includes, the resolver must only be permitted to access allowlisted sources. Schema changes must go through review and controlled rollout.

### 2.2. Schema validation is not authorization

A schema may allow `role` as an enum of `reader`, `editor`, `admin`; that only confirms the value belongs to the syntactic set. It does not mean the caller is allowed to choose `admin`. Similarly, `tenantId`, `ownerId`, `accountId`, or `approved=true` may have valid types, yet they must not be trusted as authorization sources.

Obtain the principal from a verified session/token/mTLS identity. Scope resources within the principal's tenant. Check action and field-level permissions on the server side. Map server-owned fields from context or workflow, not from the payload.

## 3. Comparing formats with schemas

No single format is best for every system. Choose based on compatibility, performance, observability, tooling, size, signing/verification requirements, and operational capability.

| Format | Common schema/contract | Strengths | Risks/controls needed |
|---|---|---|---|
| JSON | JSON Schema, OpenAPI, or equivalent contract | Human-readable, ubiquitous for web APIs, broad tooling | Duplicate keys, number precision, coercion/defaults, and parser resource limits |
| Protocol Buffers | `.proto` and generated code | Compact binary, typed, field numbers support evolution | Field number/`reserved` management, unknown fields, and cross-runtime compatibility |
| Avro | Writer/reader schema, schema registry | Suited for event/data pipelines, clear schema resolution | Schema registry/version policy, compatibility, and union/default semantics |
| CBOR | CDDL or application schema | Flexible binary representation, suited for devices/IoT | Requires clear profile for map keys, tags, duplicate keys, deterministic encoding, and parser limits |
| XML | XSD, namespace-aware contract | Enterprise ecosystem, namespaces, and document structure | XXE, external schema/DTD, entity expansion, and parser complexity |

### 3.1. JSON and JSON Schema

JSON integrates easily with HTTP APIs and can be described by JSON Schema. A schema defines `type`, `properties`, `required`, `enum`, `minimum`, `maximum`, `minLength`, `maxLength`, `items`, and other structural constraints.

Advantages include contracts that are easy to review, cross-language support, and alignment with OpenAPI. A limitation is that JSON itself carries no mandatory schema; both sides must agree on the schema/version. Parsers must also explicitly handle duplicate object keys, number ranges, depth, and payload size.

### 3.2. Protocol Buffers

Protocol Buffers use `.proto` schemas to define messages, field numbers, scalar types, enums, nested messages, and repeated fields. Generated code provides consistent data types across producers/consumers, and binary encoding is typically smaller than JSON.

Field numbers are part of the wire contract. Never reuse a number previously assigned to another field; when removing a field, mark the number/name as `reserved` to prevent old payloads from being misinterpreted. Changing `string` to `int32` or altering semantics without considering compatibility can cause old data to be misread even when the parser reports no error.

Unknown fields may be preserved or discarded depending on the runtime/API and conversion steps. Do not assume all implementations behave identically; test behavior on the actual runtime version. A schema still does not prevent mass assignment if the application maps every field into an entity with broad write permissions.

### 3.3. Avro

Avro typically uses a writer schema to describe serialized data and a reader schema for consumer decoding. Schema resolution defines how the reader handles new/old fields, defaults, and unions when the two versions differ. A schema registry can manage schema IDs, versions, and compatibility policies.

An important concern is that the schema registry must be authenticated and write-restricted. Producers must not be allowed to register arbitrary schemas without authorization. Consumers must verify schema ID/version, enforce payload limits, and avoid trusting every schema solely because it exists in the registry.

### 3.4. CBOR and CDDL

CBOR represents data in binary form with diverse value types, tags, and maps. CDDL can describe CBOR/JSON data structures. For systems using CBOR, define a clear profile specifying which tags are accepted, what map key types are allowed, how duplicate keys are handled, and maximum depth and element counts.

If signatures or hashes are required over the representation, both sides must standardize on deterministic/canonical encoding. Two semantically equivalent payloads can serialize to different bytes if map key ordering or encoding differs. Do not assume every parser produces identical byte representations.

### 3.5. XML and XSD

XML/XSD is suitable when a system requires namespaces, complex documents, or legacy/enterprise integration. XSD can describe elements, attributes, types, sequences, occurrences, enumerations, and certain identity constraints.

XML parsers must be configured against XXE: disable DTDs/external entities and XInclude when not needed, prohibit external schema loading, and limit entity expansion, depth, and size. Load XSDs from a server-trusted source; do not fetch schema URLs specified by the request. Schema validation does not prove the principal is authorized to perform the action in the document.

## 4. Avoid unsafe native object serialization

Some languages provide direct runtime object serialization mechanisms, such as Java native serialization, Python `pickle`, or PHP `unserialize` with objects. These formats can reconstruct complex classes/objects, invoke hooks/constructors, or trigger methods during deserialization. When input comes from an untrusted source, gadget chains in dependencies can lead to code execution, file access, or unintended behavior.

Do not deserialize native objects from requests, cookies, queues, or user-controlled file uploads. Prefer simple data formats with explicit schemas such as JSON/Protobuf/Avro/CBOR and map to typed DTOs. If a legacy system strictly requires native serialization, enforce a tight trust boundary, verify integrity/origin, allowlist specific classes if supported by the runtime, and maintain a deprecation plan; do not treat digital signatures as a substitute for parser/gadget controls.

### 4.1. Do not let the payload choose arbitrary classes/types

Avoid client-controlled metadata such as `@class`, `$type`, `__type`, `className`, or type discriminators that ask the runtime to instantiate an arbitrary class. If polymorphism is genuinely needed, use a schema-bounded enum/union discriminator and explicit mapping to an allowed set of DTOs.

For example, a payment API might accept `paymentMethod` as `card`, `bank_transfer`, or `wallet`; the server maps each choice to a specific handler after authentication and authorization. Never pass a client-supplied fully qualified class name into reflection instantiation.

### 4.2. A schema does not make every object safe

An object can conform to a schema and still contain path traversal, internal URLs, expressions, templates, or dangerous commands. A schema checks shape/type; each field still requires semantic validation and context-specific handling. Before using a value as a URL, file path, SQL parameter, shell argument, or HTML output, apply the appropriate protection for that sink.

## 5. JSON Schema example for an allowlisted API

The following example describes an address-creation request. The schema accepts only the fields the client is allowed to submit; server-owned fields such as `ownerId`, `tenantId`, `verified`, or `createdAt` are excluded from the contract.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/profile-address-create.json",
  "type": "object",
  "additionalProperties": false,
  "required": ["street", "city", "postalCode"],
  "properties": {
    "street": { "type": "string", "minLength": 1, "maxLength": 120 },
    "city": { "type": "string", "minLength": 1, "maxLength": 80 },
    "postalCode": { "type": "string", "minLength": 3, "maxLength": 16 },
    "label": { "type": "string", "maxLength": 40 }
  }
}
```

`additionalProperties: false` instructs the validator to reject undeclared keys. If an API needs to ignore unknown fields for compatibility, choose a different policy intentionally and still map only allowlisted fields into the command. Never ignore unknown fields and then merge the entire object into an entity.

### 5.1. Validating in the application

TypeScript example with Ajv:

```ts
import Ajv from 'ajv';

const ajv = new Ajv({
  strict: true,
  allErrors: true,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false
});

const validateAddress = ajv.compile(addressSchema);

function parseAddressRequest(rawBody: unknown): CreateAddressInput {
  if (!validateAddress(rawBody)) {
    throw new BadRequestError('request does not match the address schema');
  }

  const input = rawBody as CreateAddressInput;
  return {
    street: input.street,
    city: input.city,
    postalCode: input.postalCode,
    label: input.label
  };
}
```

This example assumes `addressSchema` is a server-managed schema and `CreateAddressInput` is defined accordingly. Disabling implicit coercion/defaults/removal prevents the validator from silently transforming or stripping out-of-contract fields. The application still needs to cap body size before parsing JSON and use a parser capable of rejecting duplicate keys if duplicate keys are disallowed.

After validation, derive `ownerId` and `tenantId` from the authenticated principal, verify permission to create an address within that tenant, and invoke the service with an explicit command. Do not use `rawBody` or the raw parsed object directly to update an entity.

## 6. Duplicate keys, number precision, and parser ambiguity

Schema validation typically runs after the parser has constructed an object. If a format permits multiple representations of a value or the parser resolves ambiguity on its own, the schema may no longer see the original representation.

### 6.1. Duplicate JSON object keys

The JSON RFC recommends that member names within an object be unique; when keys repeat, behavior can differ across parsers. Some parsers keep the last value, while other tools may raise an error or retain multiple occurrences. If a proxy/WAF inspects the first key while the application parser uses the last key, validation and execution can diverge.

For sensitive APIs, use a parser with duplicate-key rejection enabled or inspect the raw token stream before constructing objects. Do not rely on JavaScript's `JSON.parse()` to detect duplicate keys because once parsed, the object retains no record of repeated occurrences. Test the exact same payload across the gateway, validator, and application parser.

### 6.2. Number range and precision

JSON numbers do not inherently carry the integer/decimal bounds of the target language. A large value can exceed JavaScript's safe integer range or be rounded; monetary decimals can lose precision if converted to floating point. A schema can define `minimum`, `maximum`, or `multipleOf`, but the application must parse using an appropriate numeric type.

For large IDs or integers requiring exact precision, consider representing them as strings with a strict grammar. For money, use a decimal type or fixed-point integer in the smallest currency unit and enforce range checks. Never allow one parser to round a number while another service uses the original value for business decisions.

### 6.3. Unicode, normalization, and encoding

Specify the transport charset (typically UTF-8 for JSON) and reject unsupported encodings. If a field is compared as an identifier, username, or key, define Unicode normalization/case-folding policy in a single place. Do not arbitrarily normalize after authorization or signature verification has inspected a different representation.

Canonicalization should be applied before representation-dependent checks according to a consistent contract. Retain the raw representation if needed for auditing, but never mix raw and canonical values for routing, lookup, or authorization.

## 7. Parser limits and protection against resource exhaustion

A schema can restrict `maxLength`, array size, or nesting in logical data, but the parser has already consumed resources reading and building structures before the validator runs. Therefore, limits must be enforced across multiple layers:

- Request body bytes before buffering the full payload.
- Header size, header count, and request read timeout.
- Nesting depth, node/member count, string length, and array element count.
- Number of objects/records in a batch or message.
- Parse/validation time and memory usage.
- Decompressed size if the payload uses compression.
- Number of validation errors collected; avoid `allErrors` generating massive outputs on malicious payloads.

For very large JSON payloads, consider a streaming parser and batch record processing. For XML, disable unnecessary external entities/DTDs and limit expansion. For Protobuf/Avro/CBOR, configure the parser/runtime message, recursion, and collection limits provided by the implementation. Never assume a binary format is automatically immune to DoS.

## 8. Versioning and schema evolution

Schemas evolve over time. Producers and consumers may not be deployed simultaneously, so clear compatibility rules are essential.

### 8.1. Rules for safe changes

- Adding optional fields is usually more compatible than adding required fields.
- Do not change the meaning or type of an existing field without a versioning/migration plan.
- Never reuse field numbers in Protocol Buffers.
- Clearly define defaults and union resolution in Avro.
- Define how unknown fields are handled across each runtime and version.
- Keep endpoint/version contracts separate when semantics change significantly.
- Test new producers against old consumers and vice versa.

Backward compatibility and forward compatibility are not the same. An old consumer may ignore a new field, whereas an old producer cannot populate a field that a new consumer requires. Registry policies must specify the compatibility mode enforced and the subject/topic scope.

### 8.2. Unknown field policy

Depending on the format, unknown fields may be rejected, ignored, or preserved. The choice depends on compatibility goals and security boundaries:

| Scenario | Appropriate behavior |
|---|---|
| Public write API with mass assignment risk | Usually reject unknown fields to catch client mistakes or over-posting |
| Event consumer needing to forward new fields it does not understand | May preserve unknown fields if supported by the runtime/contract and properly protected |
| Endpoint with server-owned fields | Exclude those fields from the write DTO; reject or ignore per contract, and never bind them to entities |
| Signed/canonical payload | Use agreed schema/version and canonicalization; do not silently strip fields after signature verification |

Do not apply a single global unknown-field policy to every endpoint. Behavior must be documented and tested at the producer, gateway, consumer, and persistence layers.

### 8.3. Schema registry and supply chain

When using a schema registry, authenticate services allowed to register or modify schemas, control read access per subject/topic, and audit changes. Pin or verify the schema ID/version supported by the consumer. Do not fetch schemas from URLs inside payloads; do not run code generation from unreviewed schemas in build pipelines.

A schema is part of the supply chain: a malicious or incompatible schema can crash consumers, misinterpret data, or widen accepted fields. Manage schemas like source code with review, versioning, tests, and a release process.

## 9. Signatures, hashes, and canonical serialization

If data is signed or hashed, producer and consumer must agree on the protected representation. Two semantically identical objects can serialize to different bytes due to map key order, whitespace, number formatting, Unicode, or default fields. A hash/signature over raw bytes only verifies that exact byte representation.

For JSON, do not assume every runtime's stringify produces identical bytes. If JSON signing is required, choose a standardized canonicalization scheme and use compatible implementations on both sides. For CBOR, use a deterministic encoding profile when signatures/hashes are required. For XML, use standard XML Signature and canonicalization, and precisely identify the signed node.

A valid signature only helps verify integrity and the signing source under a trust policy. It does not prove the principal is authorized to execute a business operation. After verifying a signature, still perform schema validation, replay protection, audience/recipient checks, and authorization.

Do not canonicalize after signature verification and then process a different object than the one verified. The parser and canonicalizer must be consistent; prevent signature wrapping or selecting the wrong same-named node in XML.

## 10. Choosing a format by context

A practical selection guide:

| Context | Typical suitable choice | Rationale and conditions |
|---|---|---|
| Public REST API | JSON + JSON Schema/OpenAPI | Easy to debug and integrate; requires strict validation, duplicate-key policy, and body limits |
| High-performance service-to-service | Protobuf + `.proto` | Typed, binary, code generation; requires field number and compatibility management |
| Event streaming/data lake | Avro + schema registry | Writer/reader schema resolution and compatibility; registry requires access control |
| Devices/IoT or constrained networks | CBOR + CDDL/profile | Compact binary; must define tags, deterministic encoding, and parser limits |
| Enterprise/legacy document integration | XML + XSD | Namespaces and schema tooling; parser must prevent XXE and external resource loading |
| Internal configuration | JSON/YAML with a safe parser and explicit schema | Prevent untrusted configuration from creating arbitrary objects/classes or calling constructors |

Do not choose a binary format merely believing it is safer than text. A protobuf message can still carry malicious URLs, IDOR targets, or out-of-quota values; a JSON API can still be secure when the parser, schema, mapping, and authorization are implemented properly. Choose the format your team can safely operate, test, and upgrade.

## 11. Implementation checklist

- [ ] The format has a standard grammar and a maintained parser.
- [ ] Schemas/contracts are managed on the server or a trusted registry with explicit versions.
- [ ] Each endpoint/message uses an appropriate schema rather than sharing one entity across all operations.
- [ ] `Content-Type`, charset, protocol version, and compression are validated.
- [ ] Body bytes, headers, depth, strings, arrays, record counts, and parse time are bounded.
- [ ] The parser rejects or explicitly handles duplicate keys, malformed encoding, and ambiguity.
- [ ] Arbitrary native objects/classes are not deserialized from untrusted sources.
- [ ] Polymorphic type discriminators are selected strictly from a union/enum allowlist.
- [ ] Schema validation is separated from business validation, authentication, and authorization.
- [ ] DTO/command allowlists prevent mass assignment; server-owned fields come from server context.
- [ ] Unknown field policy is defined per endpoint and format.
- [ ] Version evolution includes bidirectional compatibility tests and a migration plan.
- [ ] Schema registries enforce authentication, authorization, auditing, and review.
- [ ] When signing/hashing, canonical serialization is standardized and verified prior to processing.
- [ ] Responses are serialized via standard libraries; output encoding is applied per downstream sink.
- [ ] Tests cover malformed payloads, oversized/deep inputs, duplicate keys, unknown fields, schema mismatches, and parser versions.

Data formats with explicit schemas align both parties on structure, types, versions, and handling of incompatible data. JSON Schema, Protobuf, Avro, CDDL, and XSD each have appropriate use cases; selection should depend on context and operational capability. Security also relies on safe parsers, resource limits, allowlisted mapping, consistent canonicalization, and server-side authorization. Avoid native object deserialization on untrusted input and never mistake schema validation for proof that the data or sender is authorized to perform an action.
