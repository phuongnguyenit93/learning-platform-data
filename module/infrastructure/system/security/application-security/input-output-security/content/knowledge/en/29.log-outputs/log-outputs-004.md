# Limiting Message and Field Lengths

## Objectives and Scope

Logs assist operations, incident detection, and security investigations, yet logs themselves are an output sink receiving untrusted data. A single request may carry multi-megabyte strings, deeply nested fields, abnormal stack traces, or control characters. If an application writes that data verbatim, a sender can inflate storage and indexing costs, congest queues, forge multiline logs, obscure real events, or overwhelm dashboards and alerting systems.

Limiting message and field lengths is part of secure logging design. Budgets must be set for each field, the entire event, field count, object depth, array item count, and logging rate. Limits must preserve essential operational information without corrupting Unicode, creating log injection, or accidentally retaining part of a secret after string truncation.

This lesson belongs to the **Log Outputs** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. For logs, treat messages, fields, exceptions, and metadata as distinct sinks: log only necessary data, normalize or encode according to the log format, bound sizes, and protect sensitive data.

Core principles:

- Use structured logging with a schema and field allowlist; avoid arbitrary string concatenation.
- Limit by UTF-8 bytes at wire/storage boundaries, and optionally add character or item count limits per business needs.
- Set both per-field limits and total event limits; limit field count, depth, and array length.
- Redact or strip secrets before truncation; ideally, never pass secrets to the logger in the first place.
- Preserve valid Unicode and explicitly mark fields that were truncated.
- Neutralize control characters for the target log format; never let input create additional log records.
- Enforce quotas/rate limits for log ingestion and separate handling for critical audit events.

## 1. Why Do Log Lengths Need Limits?

Logs typically traverse multiple components: application, logging agent, queue, collector, parser, index, search cluster, alerting, and archive. An overly long message can be cut off at different layers, losing critical information or causing each component to process a different version.

Common risks include:

- **Resource exhaustion**: large messages increase RAM, CPU, network traffic, queue backlog, storage, and indexing costs.
- **Log flooding**: one request producing many fields, array items, or exception lines rapidly inflates log volume.
- **Log injection**: CR/LF or control characters make a forged message appear as a separate event, misleading investigations.
- **Alert evasion**: attackers push critical details past the truncation cutoff of collectors or dashboards.
- **Secret leakage**: stack traces, request bodies, URLs, or object serialization inadvertently log tokens, cookies, passwords, and personal data.
- **Parser failure**: JSON/log parsers reject events that are too large, too deeply nested, or malformed.
- **Cardinality explosion**: free-form fields or oversized data used as metric labels, index keys, or aggregation dimensions.

Log limits do not replace request limits. If an application accepts a huge body and only truncates when logging, the request can still exhaust resources beforehand. Bound inputs at the gateway/parser and log only a controlled summary.

## 2. Distinguishing Field Limits and Event Limits

An event can consist of a message and multiple fields. Limiting only the total event is insufficient because one field can consume nearly the entire budget; limiting only individual fields is also insufficient because an attacker can send thousands of small fields.

| Limit | Scope | Example purpose |
| --- | --- | --- |
| Message bytes | Main message content | Prevent exception messages or free descriptions from growing too large. |
| Field bytes | Each string field | Bound URLs, user-agents, filenames, input excerpts, or error details. |
| Event bytes | Entire serialized event | Ensure the event fits logger, queue, and collector limits. |
| Field count | Number of fields in an event | Prevent arbitrary objects with thousands of properties. |
| Array item count | Number of elements in list fields | Prevent huge validation error lists or header lists. |
| Object depth | Nesting depth of objects | Prevent recursive structures and parser resource exhaustion. |
| Stack bytes/lines | Stack trace or exception chain | Keep diagnostics bounded and prevent log overflow. |
| Rate/volume | Events or bytes over time | Prevent log floods and protect the pipeline. |

Budgets must be set close to the strictest downstream limit. For example, if a collector accepts at most 256 KiB per event, the application should set a lower event cap to leave room for metadata and serialization overhead. Do not assume logger, queue, and backend limits are identical.

### 2.1. Measurement Units: Bytes, Code Points, or Display Characters?

These three concepts differ:

- **Byte**: the unit transmitted and stored. UTF-8 uses one to four bytes per Unicode code point.
- **Code point**: a Unicode value; a non-ASCII character may require multiple UTF-8 bytes.
- **Grapheme cluster**: the unit a reader normally perceives as one character; one visible character can consist of multiple code points, such as a base letter plus combining marks or an emoji sequence.

Limits at queues, files, and networks should be measured in bytes after encoding in the target format, typically UTF-8. Display or business limits may additionally need code point or grapheme counts. Do not use `string.length` in JavaScript as a byte count: it counts UTF-16 code units, not UTF-8 bytes, and does not always match user-perceived character counts.

### 2.2. Setting Deliberate Budgets

No single maximum number fits every system. Choose limits based on:

- Event limits of the logger/agent/queue/index.
- Log type: application, access, security, audit, or diagnostic.
- Search and investigative needs: which fields need full detail versus summaries.
- Event frequency and number of tenants/users.
- Serialization format, compression, and metadata overhead.
- Storage capacity, retention, indexing, and cost.

For instance, a system might set a 8 KiB message cap, 2 KiB for typical string fields, 16 KiB for error stacks, up to 40 fields, and 32 KiB total per event. These are only illustrative numbers; measure against the actual pipeline and reserve headroom for envelope/metadata.

Do not raise limits just to let one large event pass through. If long evidence must be kept, use a separate evidence store with access control, encryption, retention, and auditing; operational logs should record only a reference ID and summary.

## 3. Designing Schemas and Field Allowlists

Structured logging separates events into clearly named and typed fields, for example:

```json
{
  "event": "file_upload_rejected",
  "requestId": "req_7f2c9b",
  "tenantId": "tenant_42",
  "reason": "file_too_large",
  "fileBytes": 12582912,
  "message": "Upload rejected by size policy"
}
```

A schema allows applying limits by field type. `event`, `reason`, and status should be enums/finite values; `fileBytes` is a non-negative integer; `requestId` has a fixed grammar and length; `message` is a bounded string. Do not serialize entire requests, ORM entities, or client-supplied objects.

### 3.1. Field Allowlists

For each event, define:

- Required and optional fields.
- Data types and value domains.
- Byte/character limits or item count limits.
- Whether sensitive data may be present.
- How to redact, truncate, or omit.
- Whether it may be used as a metric label or index dimension.

Example:

| Field | Type | Handling |
| --- | --- | --- |
| `event` | Enum | Accept only defined event names; do not truncate arbitrarily. |
| `requestId` | String with grammar | Validate length/charset; if invalid, omit or generate a new internal ID. |
| `tenantId` | Identifier | Obtain from authenticated principal; do not trust client-sent values. |
| `reason` | Enum | Map exception/domain outcome to a finite code. |
| `userInputExcerpt` | Untrusted string | Redact first, neutralize control characters, truncate by bytes, and mark. |
| `errors` | Array | Limit element count and each item; use error codes instead of arbitrary messages. |
| `stack` | Diagnostic text | Internal logs with narrow access only; limit bytes/lines and retention. |

Fields outside the schema should be dropped or routed to a tightly bounded `extra` area. Do not let clients submit arbitrary field names that cause the logger to dynamically attach properties.

### 3.2. Do Not Serialize Arbitrary Objects

Avoid logging patterns such as:

```ts
// Avoid: objects can be huge, deeply nested, or contain secrets.
logger.info({ request: req, body: req.body, user });

// Avoid: uncontrolled serialization of whole objects.
logger.info(JSON.stringify(errorOrRequest));
```

A request object can contain sockets, headers, cookies, sessions, bodies, file buffers, circular references, or getters with side effects. Exception objects can hold raw SQL, URLs, credentials, or attacker-controlled data.

Construct a small log DTO from an allowlist:

```ts
logger.info({
  event: "profile_update_rejected",
  requestId: validatedRequestId,
  actorId: actor.id,
  reason: "invalid_display_name",
  field: "displayName"
}, "Request validation failed");
```

Pass only selected and bounded values to the logger. Do not serialize entire objects hoping collector-side redaction will strip all secrets.

## 4. Truncating Properly

Truncation cuts content when it exceeds a limit. Decide whether to cut by bytes or characters, which portion to keep, and how to mark it. For log pipelines, byte caps are usually the most critical constraint.

### 4.1. Measuring UTF-8 Bytes

Example in JavaScript/TypeScript:

```ts
const encoder = new TextEncoder();

function truncateUtf8(value: string, maxBytes: number): string {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new RangeError("invalid maxBytes");
  }

  let result = "";
  let usedBytes = 0;
  const suffix = "…";
  const suffixBytes = encoder.encode(suffix).length;

  for (const codePoint of value) {
    const size = encoder.encode(codePoint).length;
    if (usedBytes + size > maxBytes) {
      if (usedBytes + suffixBytes <= maxBytes) result += suffix;
      return result;
    }
    result += codePoint;
    usedBytes += size;
  }

  return result;
}
```

Iterating by code point avoids splitting surrogate pairs and only appends the suffix if it still fits within the byte budget. This illustrative function allocates byte arrays per code point; for high throughput, use a tested optimized helper or streaming encoder. If user experience requires not splitting within a grapheme cluster, use grapheme segmentation while still checking the byte cap.

Do not use `value.slice(0, maxBytes)` to limit bytes. It slices by UTF-16 code unit and can corrupt non-BMP characters or exceed the UTF-8 budget.

### 4.2. Marking Truncation

Log readers need to know whether content was cut. Record separate metadata:

```json
{
  "message": "Invalid uploaded document…",
  "messageTruncated": true,
  "messageOriginalBytes": 18432
}
```

`messageOriginalBytes` is only a measurement and holds no original content. Do not rely on a suffix like `...` as the sole indicator because real content can also end with ellipsis.

For identifier fields such as request ID, tenant ID, account ID, or event name, do not truncate because two distinct values could collapse to the same prefix. Validate grammar/length; if invalid, drop the field, log a reason code, or generate an internal identifier.

### 4.3. Truncate After Redaction

Processing order matters. If strings are truncated first and redacted later, secrets may be split across the boundary so pattern detectors fail to recognize them. For example, a long token could be cut mid-string or a password could lie past a stripped prefix.

Recommended order:

1. Select permitted fields; exclude sensitive fields from the start.
2. Apply schema-based redaction for values needing partial retention.
3. Neutralize control characters according to log format.
4. Truncate to byte/field limits.
5. Serialize via the structured logger and verify total event bytes.

Regex-based redaction is only a supplemental layer and does not replace allowlists. If you cannot be certain whether a field might hold a secret, do not log its value; log its type, length, or status code instead.

### 4.4. Do Not Drop Essential Evidence

For security/audit events, keep core fields structured: event type, actor, resource, outcome, timestamp, request ID, and reason code. Do not let a long free-form message push these fields out of the event budget.

If long content must be preserved for investigation, store it in a separate evidence store under an approved workflow and log only the reference ID. Do not raise message caps indefinitely or log raw request bodies in standard events.

## 5. Neutralizing Control Characters and Preventing Log Injection

Log injection occurs when input contains newlines or control characters that corrupt record structure. For instance, a filename containing CR/LF can forge log lines in text-based logging systems. ANSI escapes can make terminals render colors or overwrite content; delimiters or tabs can break CSV/TSV formatting.

### 5.1. Prefer Structured Logging

A structured logger serializes fields into JSON or another format with proper escaping. Newlines inside a JSON string must be represented in escaped form rather than becoming a new record. Use the logger's serializer; do not concatenate JSON strings manually.

Example:

```ts
logger.warn({
  event: "upload_rejected",
  filename: safeFilenameForLog,
  reason: "unsupported_extension"
}, "Upload rejected");
```

Do not manually insert `\n` into messages to split across lines for readability. One event should be one record; stack traces, when needed, must go into a bounded field where the serializer handles newlines.

### 5.2. Plain-Text Logs and Terminals

If forced to write plain-text logs, neutralize CR, LF, NUL, tabs, and control characters per format. They can be replaced with spaces or visible markers. Do not strip only `\n` while leaving `\r`; some parsers/terminals interpret carriage returns independently.

ANSI escape sequences and Unicode line separators should also be considered if logs are viewed in terminals or multiline parsers. Policies must be consistent between the application and collector.

Do not use HTML entity encoding to prevent log injection. `&lt;` or `&#10;` provides no protection across all log formats; encode/escape for the actual target format.

### 5.3. Do Not Trust Log Fields Simply Because the Source Is Internal

Data from databases, message queues, upstream APIs, or stored filenames can still originate from user input. When logging, treat any externally sourced field as untrusted even after traversing multiple services.

## 6. Bounding Messages, Exceptions, and Stack Traces

Free-form messages are helpful to humans but harder to govern than event codes and field schemas. Prefer stable event names/reason codes, short messages, and clearly typed fields.

### 6.1. Fixed Message Templates

Prefer:

```ts
logger.warn({
  event: "payment_declined",
  reason: "issuer_unavailable",
  paymentId: safePaymentId
}, "Payment attempt was declined");
```

Avoid interpolating entire inputs into messages:

```ts
// Avoid: input may be very long or contain control characters/secrets.
logger.warn(`Payment failed for ${request.body.email}: ${error.message}`);
```

If an excerpt is needed for investigation, put it in a dedicated field with redaction, control-character handling, and a byte limit. The primary message should remain short, stable, and free of sensitive data.

### 6.2. Exception Chains

Exceptions can contain nested causes, SQL, paths, URLs, inputs, or long stack traces. Do not call `JSON.stringify(error)` or serialize every property of an exception. Pick necessary properties:

- Error class or internal enum-mapped error code.
- Running service/operation.
- Request/correlation ID.
- Stack trace only in restricted internal logs, bounded in bytes and lines.
- Cause chain bounded in depth and element count.

Do not include raw exception messages in client responses. Do not log whole error objects if the logger serializer expands `cause`, custom properties, or request context.

### 6.3. Long Stack Traces

Bound stack traces by bytes and line count. Keep the useful top portion showing the failure site; if the full stack must be preserved for severe incidents, send it to a diagnostic store with dedicated retention and permissions. Log `stackTruncated=true`, original line count if known, and a reference ID when a full copy exists.

Do not let an input-triggered exception generate thousands of nested causes or unbounded lines. Limit depth, line count, line bytes, and total stack bytes.

## 7. Bounding Objects, Arrays, and Serialization

Structured logging does not mean logging arbitrary objects. Serializers must handle bounded data:

- Maximum properties per event.
- Maximum object depth.
- Maximum array elements.
- Key and string value lengths.
- Total bytes after JSON serialization.
- Circular references and objects with getters/proxies.
- Special types such as `Buffer`, streams, file handles, `Error`, `Date`, and `BigInt`.

Do not try to serialize file buffers or streams for logging. Log byte count, MIME detection result, checksum if genuinely needed, and policy-compliant object references.

### 7.1. Do Not Serialize First and Arbitrarily Slice the JSON String

Slicing an already-serialized JSON string can produce invalid JSON, drop braces, or cut mid-escape-sequence. Collectors may reject the entire event. Nor should you slice raw JSON bytes without understanding structure.

Instead:

1. Build the event from a schema allowlist.
2. Bound each field and collection before serialization.
3. Serialize using the logger.
4. Measure actual event size.
5. If over the event cap, drop optional fields in a defined priority order or emit a compact fallback event.

A compact fallback should retain event name, timestamp, request ID, severity, outcome, and reason code; record `eventTruncated=true` or `droppedFields` by enum. Do not drop mandatory audit fields.

### 7.2. Field Priority Order

Set priority levels:

- **Required**: event type, timestamp, severity, request/correlation ID, outcome, and error code.
- **Important**: permitted actor/resource reference, service/route template, tenant scope.
- **Optional**: user-agent excerpt, filename excerpt, message detail, debug context.
- **Never log**: passwords, tokens, cookies, private keys, raw file contents, secrets, or unnecessary data.

If an event exceeds the cap, drop only designated optional fields; do not randomly slice JSON or drop core fields.

## 8. Specific Fields and Sensitive Data

Each field carries different risks. A single blanket limit for all fields can lose essential data or retain too much sensitive data.

| Field | Risks | Handling |
| --- | --- | --- |
| URL | Queries with tokens/PII, excessive length, fragments, control chars | Parse URL; strip sensitive queries/fragments or allowlist parameters; bound length. |
| Filename/path | CR/LF, traversal strings, internal paths, Unicode confusables | Log basename/opaque object ID; do not log absolute paths; limit bytes. |
| User-agent | Easy to spoof and can be very long | Limit bytes; treat as untrusted; do not use for identity. |
| User input | Secrets, PII, markup, control chars, long payloads | Do not log raw by default; if excerpt needed, redact and truncate. |
| Identifier | May be used for correlation and authorization | Validate grammar/length; do not truncate and cause collisions. |
| Header | `Cookie`, `Authorization`, API keys, arbitrary headers | Allowlist needed headers; redact secrets; limit total and per-value size. |
| Validation errors | Many errors, large field names/values | Limit error count, field paths, and reason codes; omit raw values by default. |
| Stack trace | Multiline, path/source details, cause chains | Log internally only; limit lines/depth/bytes and access. |

Do not log all request headers for debugging convenience. Usually you only need method, route template, status, request ID, content length, and a few allowlisted redacted headers.

## 9. Log Event Budgets and Fallbacks

The entire event needs a post-serialization budget. Illustrative policy example:

| Component | Example Budget |
| --- | ---: |
| Message | 2 KiB |
| Typical string field | 1 KiB |
| Error stack | 8 KiB |
| Field count | 40 |
| Array field | 20 items |
| Object depth | 4 levels |
| Total event | 16 KiB |

These numbers are examples only. The event cap must be less than or equal to the safe limit of the logger/transport/collector with headroom for timestamp, level, service metadata, and JSON escaping.

### 9.1. Compact Fallback Events

If an event exceeds the cap after serialization:

- Drop optional fields in priority order.
- Truncate free-form fields by byte cap and mark them.
- Bound arrays/objects before serialization.
- If still over the cap, emit a small fallback event with event type, request ID, severity, and reason code.
- Do not retry infinitely by sending the oversized event through another queue.

Fallbacks should be measured via metrics so you know when a schema or producer emits too much data. Do not silently drop the entire event because that blinds monitoring.

### 9.2. Log Pipelines Also Need Limits

Applications must limit events, yet collectors and backends must also enforce:

- Maximum line/event bytes.
- Maximum nested depth, field count, and array length.
- Queue capacity, backpressure, and drop policies.
- Per-service/per-tenant ingest rate or byte quotas.
- Retention and index policies.
- Dead-letter or quarantine handling for unparseable records.

Do not let one service send oversized events that congest a shared pipeline used for audits or security alerts.

## 10. Critical Logging vs. Best-Effort Logging

Not all logs have the same reliability requirements:

- **Diagnostic/application logs**: usually best-effort; logging failures should not fail business requests, though dropped-event metrics must exist.
- **Security telemetry**: must ensure critical events reach a protected pipeline with queuing/retries and alerts on data loss.
- **Audit records**: may be part of a transaction or compliance requirement; require dedicated durability, integrity, ordering, and failure semantics.

Do not use message limits as an excuse to drop mandatory audit events. For audits, schemas should stay small, fixed, and retain required fields; long payloads are referenced via a controlled evidence store. If a mandatory audit record cannot be written, the system needs a fail-closed policy or pause on sensitive operations depending on business requirements.

## 11. Implementation Examples

### 11.1. Normalizing Text Fields and UTF-8 Truncation

```ts
const encoder = new TextEncoder();

function normalizeLogText(value: string, maxBytes: number) {
  // Neutralize control characters for a single-line log field.
  const normalized = value.replace(/[\u0000-\u001F\u007F-\u009F\u2028\u2029]/gu, " ");
  const truncated = truncateUtf8(normalized, maxBytes);
  return {
    value: truncated,
    truncated: truncated !== normalized,
    originalBytes: encoder.encode(normalized).length
  };
}
```

This example targets a single-line text field. With JSON structured logging, the serializer still escapes characters per JSON rules; neutralization acts as an extra layer for log viewers/terminals. Do not apply this helper to identifiers or fields with dedicated grammars; those must be validated and invalid values rejected.

To avoid processing huge strings inside the helper, bound requests/inputs upstream and consider streaming or optimized measurement/truncation helpers. `originalBytes` here is computed on the normalized value; if initial bytes are needed, measure before normalization without keeping the raw value in logs.

### 11.2. Structured Event with Field Budgets

```ts
const message = normalizeLogText(errorSummary, 2048);
const userAgent = normalizeLogText(request.headers["user-agent"] ?? "", 512);

logger.warn({
  event: "request_validation_failed",
  requestId: validatedRequestId,
  reason: "invalid_payload",
  message: message.value,
  messageTruncated: message.truncated,
  messageBytes: message.originalBytes,
  userAgent: userAgent.value,
  userAgentTruncated: userAgent.truncated
}, "Request validation failed");
```

This example does not log the request body or `Authorization`/`Cookie` headers. `errorSummary` must come from reason codes or redacted data; do not pull arbitrary exception messages directly. The logger/transport still needs an event-level cap after serialization.

### 11.3. Limiting Validation Error Counts

```ts
const MAX_ERRORS = 20;
const errors = validationResult.errors.slice(0, MAX_ERRORS).map(error => ({
  field: truncateUtf8(validateFieldPath(error.path), 128),
  reason: mapValidationReason(error.code)
}));

logger.info({
  event: "request_validation_failed",
  errorCount: validationResult.errors.length,
  errors,
  errorsTruncated: validationResult.errors.length > MAX_ERRORS
}, "Request rejected by validation");
```

`validateFieldPath` and `mapValidationReason` are illustrative helpers; field paths must be bounded and must not contain raw values. Logging total error count and a truncation flag shows the list was shortened without logging every input.

## 12. Testing Length and Field Limits

Tests must verify both processed content and final event size. Required cases include:

| Test Input | Expectation |
| --- | --- |
| ASCII string exactly at limit | Kept intact. |
| String one byte over limit | Truncated per policy, clearly marked. |
| Multi-byte UTF-8 Vietnamese text | Does not exceed byte cap, no corrupted characters. |
| Non-BMP emoji | Does not leave lone surrogates or replacement characters from bad slicing. |
| Grapheme with base + combining mark | Truncation behavior is defined; if UX requires, do not split mid-grapheme. |
| CR/LF, NUL, tab, and ANSI escape | Does not forge records or break terminal format. |
| String containing token/secret | Secret removed/redacted before truncation. |
| Array with thousands of items | Item count bounded and omitted items marked. |
| Deeply nested/circular object | Does not cause stack overflow or serializer hang. |
| Very long exception chain | Depth, line count, and stack bytes bounded. |
| Event with many small fields | Event-level cap still enforced. |
| Oversized identifier field | Validated/rejected/omitted; not truncated into collisions. |

### 12.1. Testing Byte Boundaries

For each field cap, test:

- Size equal to exact cap.
- Size at cap + 1 byte.
- Trailing character requiring 2, 3, or 4 UTF-8 bytes.
- Whether the truncation suffix fits within budget.
- Whether JSON serializer escaping expands size.
- Total event size after serialization remains under the event cap.

Do not check only `string.length`; measure actual UTF-8 output byte count. If the log collector receives compressed payloads, still bound logical event bytes before compression because a small compressed event can decompress into massive data.

### 12.2. Testing Log Injection

Feed canaries containing CR/LF, tabs, NUL, ANSI escapes, and Unicode line separators into untrusted fields. After logging and ingestion:

- One input event still corresponds to one logical record.
- No forged events appear with input-created severity or event names.
- JSON parsers parse the record cleanly.
- Terminal viewers are not recolored or overwritten outside policy.
- Fields remain accurately searchable after normalization.

### 12.3. Testing Redaction and Failure Paths

- Secrets at the beginning, middle, and end of fields are stripped/redacted before truncation.
- Secrets split across a cap boundary do not leak through.
- Logger failures or full queues do not silently drop mandatory audit events without alerting.
- Diagnostic logs may drop per policy while incrementing dropped counters.
- Fallback events still retain request ID, event code, and outcome.
- Logs contain no raw request bodies, cookies, authorization headers, or file bytes.

## 13. Monitoring and Operations

Track bounded metrics:

- Truncated event counts and rates by event type/field.
- Compact fallback or dropped event counts.
- Event bytes p50/p95/p99 and cap-exceeded rates.
- Dropped field/array item counts.
- Queue depth, ingestion latency, and collector parse failures.
- Redaction counts by rule code, not by raw secret.
- Audit write failures and security telemetry delivery failures.

Do not use raw field values as metric labels. Use low-cardinality dimensions such as event type, service, severity, reason code, and policy version.

If a field is frequently truncated, revisit the schema: you may be logging the wrong data, using messages instead of codes, or logging whole objects. Do not raise limits without evaluating storage, queue, and downstream impact.

## 14. Common Design Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Limiting only total event | One field can consume the entire budget and crowd out critical fields. | Enforce both per-field and event-level caps. |
| Limiting only individual fields | Thousands of small fields still produce massive events. | Limit field count, arrays, depth, and event bytes. |
| Using `string.length` as byte limit | UTF-8 Unicode can exceed budgets or be sliced incorrectly. | Measure bytes after UTF-8 encoding. |
| Slicing strings by UTF-16 index | Can split surrogate pairs or graphemes. | Truncate on UTF-8/code point boundaries; consider graphemes. |
| Truncating before redaction | Cut secrets may no longer match redaction rules. | Omit/redact first, truncate afterward. |
| Serializing entire request/error objects | Oversized logs and leaked tokens, cookies, bodies, or internal data. | Build an allowlisted event DTO. |
| Slicing raw JSON strings post-serialization | JSON can become invalid and rejected by collectors. | Limit fields before serialization; schema-driven compact fallback. |
| Stripping LF while keeping CR/control chars | Log injection or terminal manipulation can still occur. | Structured serialization and control-character neutralization. |
| Truncating identifiers | Distinct IDs can collapse to the same prefix. | Validate/reject invalid identifiers; never truncate arbitrarily. |
| Logging unbounded stack traces | Queues/indexes/storage overload and potential path/secret exposure. | Bound bytes, lines, depth, and access permissions. |
| Raising message caps to keep evidence | Increases DoS risk and pipeline-wide costs. | Separate evidence store; logs keep only references. |
| Dropping over-cap logs without metrics | Silent loss of observability. | Small fallback events and dropped/truncated metrics. |

## 15. Review Checklist

- [ ] Each event uses a schema/field allowlist and short message templates.
- [ ] Per-field byte limits, event byte limits, field count, array count, and object depth limits are enforced.
- [ ] Byte caps are measured on actual UTF-8 output rather than character counts.
- [ ] Requests/parsers enforce limits before logging; do not rely on log truncation to control large inputs.
- [ ] Unnecessary secrets and PII are removed or redacted before truncation.
- [ ] Truncation preserves valid Unicode, includes markers/metadata, and is not arbitrarily applied to identifiers.
- [ ] Control characters, CR/LF, ANSI escapes, and line separators are handled per log format.
- [ ] Structured logger serializers are used; JSON or log records are not manually concatenated.
- [ ] Whole requests, sessions, ORM entities, file buffers, or exception objects are not serialized.
- [ ] Stack traces/cause chains are bounded in bytes, lines, depth, and access.
- [ ] Event caps leave headroom for JSON escaping and metadata; compact fallbacks retain required fields.
- [ ] Critical audit events have dedicated durability/failure policies; diagnostic logs have drop metrics.
- [ ] Collectors, queues, and indexes also enforce event size, depth, field count, rate, and storage limits.
- [ ] Tests cover UTF-8 boundaries, control characters, redaction order, large arrays, deep objects, and event caps.
- [ ] Metrics do not use raw user input as labels; log retention and access are controlled.

## Conclusion

Limiting message and field lengths keeps logs structured, costs predictable, and investigations effective even when input is attacker-controlled. Use structured logging with schema allowlists, limit both individual fields and total events, measure UTF-8 bytes rather than just counting characters, and bound arrays, object depth, stack traces, and logging rates. Remove or redact secrets before neutralizing control characters and truncating; explicitly flag truncated portions, never truncate identifiers, and never slice raw JSON arbitrarily after serialization. For long evidence or mandatory audits, use dedicated stores and appropriate durability workflows rather than endlessly relaxing operational log limits.
