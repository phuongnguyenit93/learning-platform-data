# Validate Message Schema Before Processing

A message entering an application via a queue, webhook, internal API, or integration pipeline is still untrusted data. A message can be sent by a compromised producer, an older service version, a misconfigured partner, or an actor intentionally crafting an anomalous payload. If a consumer reads fields directly and executes business logic, malformed data can corrupt state, bypass authorization checks, trigger injection, or cause the service to consume excessive resources.

Validating the schema before processing means checking whether a message conforms to the published contract before using that data to invoke business logic or produce side effects. The contract should clearly specify the message type, version, required fields, data types, length and count limits, allowed value sets, and the structure of nested objects. This is an application security boundary, not merely a data quality check.

Schema validation does not prove that a message came from a legitimate sender, that the sender is authorized to perform the action, or that the content is safe when rendered in HTML. Those require separate checks. A schema-valid message can still contain a nonexistent invoice ID, reference another tenant's resource, or include malicious text designed to attack a downstream receiving system.

## 1. Placing Schema Validation at the Right Point in the Processing Flow

A secure consumer should pass through steps with clear boundaries:

1. Authenticate the receiving channel and producer identity using the messaging system's mechanisms, such as TLS/mTLS, broker credentials, or webhook signatures.
2. Validate transport metadata, content type, and message size limits before parsing the content. If compression is used, also enforce limits on the decompressed size.
3. Decode using a supported encoding, typically UTF-8, then parse the JSON syntax or agreed format.
4. Validate structure and data types against the schema bound to the message type and its version.
5. Check business rules, reference validity, and the producer's authorization for the requested action.
6. Handle idempotency, execute business logic within an appropriate transaction, and only then acknowledge the message.

```mermaid
flowchart TD
    A[Receive message] --> B[Authenticate channel and byte limits]
    B --> C[Decode and parse]
    C --> D[Validate schema and version]
    D --> E[Check business rules and authorization]
    E --> F[Idempotency and transaction]
    F --> G[Acknowledge]
    B -->|Invalid| X[Quarantine or DLQ]
    C -->|Encoding or syntax error| X
    D -->|Invalid schema or version| X
    E -->|Unmet conditions or unauthorized| X
```

Do not update the database, send emails, call payment services, or emit downstream messages before the message passes the required checks. If an invalid message is retried indefinitely, it can become a poison message and block a partition or queue. Classify errors: data/schema errors are usually unrecoverable through retries and should be quarantined or routed to a dead-letter queue (DLQ) per policy; transient infrastructure errors can be retried with backoff and a retry limit.

## 2. Designing a Clear, Versioned Message Contract

An event should have a stable envelope so the consumer knows what kind of data it is receiving. For example:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_7f2c91",
  "type": "invoice.created",
  "occurredAt": "2026-12-12T09:30:00Z",
  "payload": {
    "invoiceId": "inv_4821",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

In this contract, `schemaVersion` selects the schema version, `eventId` supports identification and deduplication, `type` identifies the event's meaning, `occurredAt` is the timestamp in an agreed format, and `payload` holds the business data. Field names and their semantics must remain consistent between producer and consumer. Do not use a generic field like `data` to carry multiple unrelated payload shapes without an explicit discriminator.

The schema should define at least the following rules:

- Required and optional fields. Clearly distinguish a missing field from a field with a `null` value; these two states are only equivalent if the contract specifies so.
- Exact data types: string, integer, boolean, array, object. Avoid accepting a value as a number in one place and a string in another just because a library can auto-convert it.
- Value domains: `const` or `enum` for event types, statuses, and currency codes; `minimum`, `maximum`, `minLength`, `maxLength`, and `maxItems` for bounds.
- Nested structure and policy for undeclared properties. For messages with security or financial impact, a closed schema is usually appropriate: reject fields outside the contract.
- Meaningful format rules, such as RFC 3339 timestamps, along with overall message size limits.

The following example describes the contract for the `invoice.created` event using JSON Schema 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["schemaVersion", "eventId", "type", "occurredAt", "payload"],
  "properties": {
    "schemaVersion": { "const": 1 },
    "eventId": {
      "type": "string",
      "pattern": "^evt_[A-Za-z0-9_-]{1,64}$"
    },
    "type": { "const": "invoice.created" },
    "occurredAt": {
      "type": "string",
      "format": "date-time",
      "maxLength": 40
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": ["invoiceId", "amountMinor", "currency"],
      "properties": {
        "invoiceId": {
          "type": "string",
          "pattern": "^inv_[A-Za-z0-9_-]{1,64}$"
        },
        "amountMinor": {
          "type": "integer",
          "minimum": 0,
          "maximum": 1000000000000
        },
        "currency": { "enum": ["VND", "USD"] }
      }
    }
  }
}
```

`additionalProperties: false` on both the envelope and `payload` prevents producers from arbitrarily adding fields that the consumer does not understand. `amountMinor` represents the monetary amount in the smallest currency unit to avoid floating-point precision errors; an upper bound also prevents accepting excessively large numbers. ID patterns are anchored at both the start and end of the string and bounded in length. Because the schema includes `format: date-time`, the validation library must have format validation enabled; do not assume every JSON Schema validator checks `format` the same way.

Use only local, version-controlled schemas. Do not fetch `$ref` from a URL supplied by the message or allow the payload to choose an arbitrary schema; doing so can open paths to unexpected network access, runtime contract changes, or uncontrolled resource consumption.

## 3. Bounding and Parsing Data Before Schema Validation

A schema can only inspect an object after the parser has constructed it. Therefore, before `JSON.parse`, the application must still bound raw input. A message may be huge, compressed at an anomalous ratio, contain invalid encoding, or have deeply nested structures. Setting `maxLength` in the schema alone does not protect the step that reads and parses all input bytes.

For JSON over a queue or webhook, agree on the supported `Content-Type` and charset, enforce byte limits before parsing, reject invalid encodings, and catch syntax errors. If compression is allowed, apply limits to both compressed and decompressed data. For parsers or formats supporting complex nested structures, add depth and element-count limits. Do not guess the encoding or silently replace invalid characters with replacement characters.

An easily overlooked detail is that JSON allows popular parsers to handle objects with duplicate keys according to their own rules; JavaScript's `JSON.parse` keeps the last occurrence. JSON Schema inspects the parsed object, so it cannot detect duplicate keys in the raw bytes. If signatures, policies, or multiple implementations depend on a single unambiguous interpretation, use a parser capable of rejecting duplicate keys or a well-defined canonical format.

## 4. Example: Validating Before the Consumer Uses the Message

The Node.js example below uses Ajv with JSON Schema 2020-12. The schema is compiled once at service startup; each message only runs the compiled validation function. `ajv-formats` provides `date-time` format validation.

```javascript
import { TextDecoder } from "node:util";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

const MAX_MESSAGE_BYTES = 64 * 1024;

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false,
  ownProperties: true
});
addFormats(ajv);

const invoiceCreatedSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  additionalProperties: false,
  required: ["schemaVersion", "eventId", "type", "occurredAt", "payload"],
  properties: {
    schemaVersion: { const: 1 },
    eventId: { type: "string", pattern: "^evt_[A-Za-z0-9_-]{1,64}$" },
    type: { const: "invoice.created" },
    occurredAt: { type: "string", format: "date-time", maxLength: 40 },
    payload: {
      type: "object",
      additionalProperties: false,
      required: ["invoiceId", "amountMinor", "currency"],
      properties: {
        invoiceId: { type: "string", pattern: "^inv_[A-Za-z0-9_-]{1,64}$" },
        amountMinor: {
          type: "integer",
          minimum: 0,
          maximum: 1000000000000
        },
        currency: { enum: ["VND", "USD"] }
      }
    }
  }
};

const validateInvoiceCreated = ajv.compile(invoiceCreatedSchema);

export function decodeAndValidateMessage(rawBody) {
  if (!(rawBody instanceof Uint8Array)) {
    return { ok: false, reason: "invalid_body_type" };
  }

  if (rawBody.byteLength > MAX_MESSAGE_BYTES) {
    return { ok: false, reason: "message_too_large" };
  }

  let jsonText;
  try {
    jsonText = new TextDecoder("utf-8", { fatal: true }).decode(rawBody);
  } catch {
    return { ok: false, reason: "invalid_utf8" };
  }

  let message;
  try {
    message = JSON.parse(jsonText);
  } catch {
    return { ok: false, reason: "invalid_json" };
  }

  if (!validateInvoiceCreated(message)) {
    const firstError = validateInvoiceCreated.errors?.[0];
    return {
      ok: false,
      reason: "schema_invalid",
      diagnostic: firstError
        ? { path: firstError.instancePath, rule: firstError.keyword }
        : undefined
    };
  }

  return { ok: true, value: message };
}
```

The options `coerceTypes: false`, `removeAdditional: false`, and `useDefaults: false` ensure the validation step does not silently alter the message. If the consumer automatically converts the string `"125000"` to a number, strips unexpected fields, or injects default values, the producer and consumer may disagree on what message was accepted. Require the producer to send data matching the contract; if version conversion is needed, perform it in a separate, controlled, testable migration step.

After the function returns `ok: true`, the consumer must still verify that the producer is authorized to emit this event type, that the invoice reference belongs to the current tenant, and whether `eventId` has already been processed. Producer identity and tenant context must come from the authenticated channel or trusted configuration—never derive permissions from an arbitrary `tenantId` field in the payload. Use `eventId` or an appropriate idempotency key so a redelivered message does not trigger a second transaction or side effect.

Pass only validated fields into business objects constructed by the application. Avoid recursively merging untrusted objects into configuration, session, or privileged objects; avoid using message data as property names, file paths, shell commands, or concatenated query strings. A schema reduces the input surface, while how the data is used must still remain safe.

## 5. Distinguishing Schema Validation from Other Data Controls

These controls often appear together but solve different problems:

| Control | Question to answer | Example with a message |
|---|---|---|
| Parse | Do the input bytes match the agreed syntax and encoding? | Valid UTF-8 and parseable JSON. |
| Input/schema validation | Does the data match the allowed structure, types, value domains, and bounds? | `amountMinor` is an integer within the allowed range; `payload` has all required fields. |
| Canonicalization | Do equivalent representations need to be normalized into a defined canonical form? | Normalize identifiers or timestamps per business convention before comparison. |
| Semantic/business validation | Are the values valid in the current business state and context? | The invoice exists, has not been canceled, and belongs to the right tenant. |
| Authentication/authorization | Who sent the message and is that identity authorized to perform the action? | The billing service producer is authorized to emit `invoice.created`. |
| Sanitization | Does content need to be stripped or transformed according to a specific policy? | Strip disallowed metadata from a free-text field according to business rules. |
| Output encoding | How will the data be safely represented in the target context? | Encode when rendering HTML; encode URL components; serialize JSON properly. |

Schema validation does not replace canonicalization, sanitization, or output encoding. There is no single "sanitize everything" function that is safe for HTML, JavaScript, URLs, SQL, and shell at the same time. If a message contains text rendered on a web page, the consumer must apply context-appropriate encoding at the point of rendering. `JSON.stringify` produces valid JSON representation but does not automatically make a string safe for HTML. If a message provides a filename or command, design an interface that accepts allowlisted IDs or enums rather than arbitrary paths or commands.

Canonicalization also requires clear rules. Do not arbitrarily trim, change case, or Unicode-normalize every field; such operations can alter IDs, signatures, or data semantics. For webhooks signed over the raw body, verify the signature using the exact bytes and algorithm specified by the provider before parsing or transforming content. If a protocol signs canonical JSON, both producer and consumer must use the exact same specified canonicalization standard.

For messages referencing files, the schema should accept a system-issued `objectId` or reference ID along with bounded metadata such as declared size and expected content type. Do not accept arbitrary filesystem paths. The storage service must still verify access permissions, actual size, actual content, and scan the file per policy; a producer-declared `mediaType` does not prove the file bytes have that type.

## 6. Error Handling, DLQ, and Safe Logging

Classifying errors helps consumers recover properly and prevents malicious data from turning into a prolonged outage:

- Invalid encoding, malformed JSON, oversized messages, missing required fields, wrong types, or unsupported schema versions: treat as message errors; reject or quarantine per policy, and do not retry indefinitely.
- Producer unauthorized to emit the event or invalid references: reject processing, record an appropriate security event, and quarantine if investigation is required.
- Temporarily unavailable database or dependent service timeout: retry with backoff, retry limits, and idempotency guarantees.
- Unknown errors: apply retry limits, alert, and transition to a controlled error-handling workflow; do not swallow the error and acknowledge as if business processing succeeded.

Only acknowledge a failed message after the necessary information has been durably written to quarantine/DLQ per policy. If writing to the DLQ fails, preserve retry capability or pause the stream appropriately; premature acknowledgment can lose the message. For valid messages, acknowledge after the business transaction and idempotency marker have been committed per design.

Logs should record the broker-assigned message ID, event type (if validated), schema version, consumer, error code, and timestamp. Do not log the entire raw payload, tokens, personal data, secrets, or sensitive field values. Validator diagnostics should be bounded and filtered; do not return stack traces, internal schemas, or implementation details to external producers. If the DLQ needs to store raw messages for investigation, restrict access, encrypt at rest, set retention periods, and establish proper deletion procedures.

Monitor rejected message counts by error type, schema version, and consumer to detect schema-drifting producers or anomalous activity. Avoid using event IDs, emails, or sender-controlled values as high-cardinality metric labels. Alert when error rates spike or DLQ backlog exceeds thresholds.

## 7. Evolving Schemas Without Weakening Controls

A schema is a contract between services that may be deployed at different times. Producer, consumer, and operations teams must agree on a compatibility policy:

- Increment the version when a change could cause older consumers to misinterpret data, change field meaning, or alter types/value domains in an incompatible way.
- Only add optional fields to the current version when the compatibility policy permits and all relevant consumers can handle them. With closed schemas using `additionalProperties: false`, adding fields typically requires coordinated rollout or a new version.
- Do not change the meaning of an existing field within the same version. When migration is needed, release a new schema and maintain compatible consumers during a defined transition period.
- Reject unsupported versions with explicit behavior; do not fall back to a similar-looking schema or skip validation.
- If extensions are needed, create a dedicated `extensions` section with rules for key names, types, sizes, and counts. Do not open the entire envelope to arbitrary properties merely for extensibility convenience.

A schema registry can be used to store immutable schemas by version, check compatibility during CI/CD when registering new schemas, and help producers/consumers reference the same contract. The registry must be protected by access controls; consumers should pin or load verified schemas by version and never let the payload dictate the schema URL.

## 8. Testing Message Boundaries

Testing must prove both that valid messages are processed correctly and that invalid messages produce no side effects. A practical test suite should cover:

- Valid messages for every still-supported version.
- Each missing required field; `null` where only string or integer is accepted; type mismatches and out-of-enum values.
- Undeclared properties in the envelope and nested objects; overly long strings, arrays with too many items, negative numbers, or out-of-bounds numbers.
- Malformed timestamps, unknown schema versions, mismatched event types and schemas, and `payload` being `null`, an array, or a primitive instead of an object.
- Invalid UTF-8 bytes, malformed JSON, oversized bodies, compressed payloads whose decompressed size is too large, and nested structures exceeding parser limits.
- Duplicate JSON keys if the protocol requires rejecting them; signature verification on the exact raw body if the message is signed.
- Duplicate messages, unauthorized producers, cross-tenant resource references, and dependency failures occurring mid-transaction.

For every rejected case, verify that no business records, payments, notifications, or downstream events were created. Contract testing between producer and consumer helps catch schema changes before deployment. Fuzz testing can be added for parsers and validators at ingestion boundaries to uncover edge cases missed by manual fixtures.

## Pre-Production Consumer Checklist

- [ ] Identify supported producers, event types, schema versions, and encodings.
- [ ] Bound byte size, decompressed size, nesting depth, and element counts to match service capacity.
- [ ] Catch parse errors; schema validates required fields, types, value domains, unexpected fields, and nested objects.
- [ ] Validator does not silently coerce types, drop fields, or inject unintended defaults.
- [ ] Verify business rules, producer identity, tenant permissions, and idempotency after schema validation passes.
- [ ] Quarantine invalid messages in a controlled manner; apply bounded retries for transient errors; acknowledge at the right time.
- [ ] Logs and DLQ do not expose secrets or personal data outside policy.
- [ ] Output-encode data per context when emitting to HTML, JavaScript, URLs, JSON, SQL, or shell.
- [ ] Maintain contract tests and a schema version release process.

A consumer should only pass a message to business processing once it has cleared the corresponding transport, parse, schema, semantic, and authorization checks. Keeping these steps independent makes it clear where failures occur, reduces injection risk, and prevents malformed data from causing unintended side effects in the system.
