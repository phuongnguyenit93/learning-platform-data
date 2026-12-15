# Audit rejected input: recording rejected data without introducing log or CSV injection

In a software system, input can be rejected due to invalid types, exceeded bounds, schema mismatches, insufficient permissions, import policy violations, or suspected abuse. **Rejection** decisions are vital signals for debugging, detecting attacks, diagnosing integration bugs, and investigating incidents. Yet if an application writes raw rejected contents straight into logs, alert emails, dashboards, or CSV reports, it can inadvertently turn dangerous data into **syntax of a new language**.

**Audit rejected input** is the design and implementation of **structured audit records for rejection decisions**, enabling the system to capture which flow was rejected, where, under which policy, and why, **without letting untrusted payloads control log structure, event identity, spreadsheets, or analysis tools**. This topic belongs to the **Log and CSV injection** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. It applies the shared principle behind preventing SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: untrusted data must never become commands, queries, or executable syntax.

A payload rejected at an HTTP endpoint **does not become safe when handed to a logger**. If that field contains newline characters, it can cause **log forging** in text logs. If exported to CSV and a spreadsheet app evaluates formula-prefixed cells, it can trigger **CSV/formula injection**. If a log viewer passes the field to an HTML parser via `innerHTML`, it can become **DOM XSS**. Every data-consumption point is an independent trust boundary.

> **Core principle:** Audit **trusted decisions and metadata**, rather than blindly auditing entire payloads. Use server-owned event types, reason codes, and schemas; record minimal fields; bound types and sizes; redact sensitive data; serialize safely; and encode for downstream sinks.

The examples below use synthetic data and benign canaries meant for fixtures, unit tests, or authorized applications. There is no need to probe third-party systems.

## 1. Learning Objectives

After this lesson, you can:

- Explain why **rejected input remains untrusted input**, even after validation, a WAF, or a parser rejects it.
- Decide which rejection decisions require auditing versus aggregate telemetry.
- Distinguish **audit event**, **application log**, **security alert**, and **raw forensic evidence**.
- Design an **input.rejected** event with a fixed schema, allowlisted reason codes, provenance, outcome, and policy version.
- Prevent user data from controlling **eventType**, **timestamp**, **level**, **principalId**, **tenantId**, or **decision**.
- Decide when to record bounded value excerpts, lengths, classifications, or fingerprints while protecting PII, tokens, and secrets.
- Prevent CR/LF log forging, control characters, ANSI escapes, and schema collisions at log sinks.
- Explain why **CSV quoting does not prevent spreadsheet formula execution**.
- Design safe audit reports across JSON, CSV, and XLSX with consumer-matched policies.
- Implement Node.js/TypeScript and Python event schemas, structured logging, and unit/integration tests.
- Handle rejected-input floods, sampling, rate limits, durable auditing, and backpressure.
- Test record boundaries, event-field integrity, privacy, side effects, and multi-tenant isolation.

## 2. What is auditing rejected input?

Suppose an order-creation API requires **quantity** to be a positive integer within a published range. A request sends a string instead of an integer. The validator rejects it before creating any order.

Appropriate event:

~~~json
{
  "schemaVersion": 1,
  "eventType": "input.rejected",
  "occurredAt": "2026-11-30T08:00:00Z",
  "outcome": "deny",
  "stage": "schema_validation",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity",
  "action": "order.create",
  "requestId": "server-generated-request-id",
  "routeId": "orders.create",
  "httpStatus": 422,
  "actorKind": "authenticated_user",
  "policyVersion": "orders-v3"
}
~~~

This event is **illustrative**, not real data. It needs no raw request body, password, access token, or malformed input string; it still identifies the endpoint, rejection reason, field, and policy.

### 2.1. Audit the decision, not the full raw request

An audit should answer:

- **What happened?** Input was rejected.
- **When?** Time determined by the service/logger.
- **Where?** Route, business action, or workflow stage.
- **Why?** Application-chosen reason code.
- **Outcome?** Denied, and whether any side effects occurred.
- **Who/which source?** Authenticated principal or provenance-based source class.
- **Which request?** Server-generated correlation ID.
- **Under which policy?** Schema/rule/policy version.

Never default to answering "what was the verbatim payload?" by writing it straight into central audit logs. Raw payloads can contain secrets, PII, or strings crafted to break log viewers, reports, and downstream tools.

### 2.2. Rejection categories to consider

| Category | Example | Primary audit metadata |
| --- | --- | --- |
| **Schema validation** | Wrong type, missing field | Reason/field code, route, schema version |
| **Range/length** | Out-of-bounds number, oversized string | Threshold class, safe observed length |
| **Enum/allowlist** | Operation outside published set | Reason code, action |
| **Authentication** | Missing/invalid credential | Auth mechanism class; never log credentials |
| **Authorization** | Insufficient privilege for action | Action, trusted identity, deny |
| **Parser** | Malformed JSON/XML/CSV | Parser stage/error category; never log raw bytes |
| **File upload** | Disallowed media type or size | File byte count, category, policy |
| **Rate/quota** | Too many requests or jobs | Quota ID, source class |
| **WAF/security rule** | Gateway blocks request | Gateway-defined rule ID |
| **Business policy** | Order state disallows refund | Decision and business rule |
| **CSV import** | Cell fails schema | Bounded row index, column code |
| **Template/DSL** | Expression outside grammar | Grammar code and size/complexity |
| **Header schema** | Malformed correlation ID | Header code, reason |

Not every form typo requires permanent auditing. Frequency, operational needs, risk, compliance, and retention determine whether full audit records or metrics alone are appropriate.

### 2.3. Rejected does not mean malicious

A request may be rejected because a client uses an old schema, a user mistyped, a payload truncated, a partner integration broke, or genuine abuse occurred.

**`input.rejected` is an observation about a decision, not an automatic conclusion that the sender is an attacker.** Concluding an attack requires correlation, severity assessment, and context analysis. Never name an event **`attack_detected`** for a simple type-validation failure.

## 3. Trust boundary: rejection does not sanitize data

~~~mermaid
flowchart TD
    A["HTTP / partner / file / queue<br/>untrusted input"] --> B["Ingress, parser, schema,<br/>auth/policy/limits"]
    B --> C{"Valid input?"}
    C -->|"Yes"| D["Authorized business<br/>operation"]
    C -->|"No"| E["Rejection decision<br/>reason code from trusted code"]
    E --> F["Audit event builder<br/>fixed schema, minimal fields"]
    F --> G["Structured serializer<br/>redaction, quotas"]
    G --> H["Collector / SIEM / storage"]
    H --> I["Dashboard, CSV, XLSX,<br/>email, and terminal"]
    X["Raw body/header/CSV cell:<br/>untrusted"] -.-> E
    X -.-> F
    Y["Output encoding/policy<br/>per final sink"] -.-> I
~~~

A classic mistake:

~~~javascript
// UNSAFE: rejected payload enters text logs.
logger.warn("Rejected request: " + rawRequestBody);
~~~

Business execution may have been blocked by validation, yet newlines in the raw body can still corrupt logs; HTML strings can be interpreted by browsers in viewers; formula-like strings can be evaluated by spreadsheet software on export.

**Input validation defenses do not automatically protect output logging.** Every untrusted field must be handled according to each downstream sink's context.

### 3.1. Rejection before and after parsing

A request passes through:

~~~text
Raw bytes
  -> HTTP/body parser
  -> JSON/XML/CSV decoder
  -> schema validation
  -> authentication/authorization
  -> business policy
~~~

If XML is rejected for a forbidden DTD or JSON is malformed, the app may have no valid object from which to extract fields. The event may record only:

~~~json
{
  "eventType": "input.rejected",
  "stage": "payload_parse",
  "reasonCode": "payload_syntax_invalid",
  "routeId": "imports.xml"
}
~~~

Never regex-scan raw bytes to guess field names and feed them into authoritative audits. For parser errors, record **a parser error code and bounded metadata**, rather than half-parsing with a weaker fallback parser.

### 3.2. Gateways, frameworks, and services have distinct enforcement points

A WAF or gateway may reject requests before the backend sees them. Distinguish:

- **gateway_rejected**;
- **framework_rejected**;
- **schema_rejected**;
- **authorization_denied**;
- **business_policy_denied**.

When architecture requires auditing gateway blocks, pull telemetry from that enforcement point and normalize on ingest. Never fabricate a decision as backend-enforced if the gateway actually blocked it.

## 4. Audit events vs. debug logs, alerts, and forensic evidence

| Type | Goal | Typical required content |
| --- | --- | --- |
| **Audit event** | Trace actions, decisions, policies | Stable schema, outcome, actor, timestamp |
| **Application log** | Debug technical failures | Correlation, error code, latency |
| **Security signal/alert** | Detect anomalies | Aggregated events, thresholds, context |
| **Metrics** | Measure trends/rates | Low-cardinality counters/histograms |
| **Forensic evidence** | Deep authorized investigation | Restricted artifacts, integrity, chain of custody |

Suggested policy:

| Rejection type | Preferred channel | Notes |
| --- | --- | --- |
| Form field out of range | Application metrics / limited logs | No full audit needed for every typo |
| Authorization denied on sensitive action | Security audit | Never log sensitive resource contents |
| Upload exceeds size | Security/operational metrics | Rate-limit repeat sources |
| CSV import column mismatch | Integration audit | Record batch/row/column codes |
| WAF rule blocked | Gateway security telemetry | Normalize rule ID |
| Business rule blocks refund | Business audit | Confirm side effects did not occur |
| Parser flags forbidden DTD | Parser policy event | Never store raw XML |

**Do not turn every validation error into an attack**, while still capturing permission and transaction decisions that demand auditing.

## 5. Proposed schema for `input.rejected`

~~~json
{
  "schemaVersion": 1,
  "eventType": "input.rejected",
  "eventId": "generated-on-server",
  "occurredAt": "2026-11-30T08:00:00Z",
  "outcome": "deny",
  "sourceComponent": "orders-api",
  "stage": "schema_validation",
  "action": "order.create",
  "routeId": "orders.create",
  "reasonCode": "field_out_of_range",
  "fieldCode": "quantity",
  "policyVersion": "orders-v3",
  "requestId": "server-generated-request-id",
  "httpStatus": 422,
  "actorKind": "authenticated_user",
  "principalRef": "pseudonymous-internal-reference",
  "tenantRef": "authorized-tenant-reference",
  "inputBytes": 193,
  "sideEffect": "not_started"
}
~~~

IDs are illustrative placeholders. Not every product needs every field; always align with privacy, audit, and retention policies.

### 5.1. Trusted source for each field

| Field | Authoritative source | Never use directly |
| --- | --- | --- |
| **eventType** | Code constant/enum | Request body/header |
| **eventId** | Server/logger generated | Client-supplied `eventId` |
| **occurredAt** | Service clock | Timestamp header |
| **outcome** | Enforcement decision | `"allow"` string in payload |
| **stage** | Code path | Raw parser message |
| **action** | Mapped route/business operation | Arbitrary client action name |
| **routeId** | Route template | Full URL with PII query params |
| **reasonCode** | Validator/policy enum | `Exception.message` |
| **fieldCode** | Schema-known field | Arbitrary field name |
| **policyVersion** | Deployment config | Request-supplied version |
| **requestId** | Server-generated/validated ID | Raw `X-Request-ID` |
| **principalRef** | Authentication context | `X-User-ID` |
| **tenantRef** | Authorization context | `X-Tenant-ID` |
| **httpStatus** | Response/enforcement status | Body field |
| **inputBytes** | Bounded byte measurement | Client claim |
| **sideEffect** | Workflow/transaction state | Client data |

### 5.2. Reason codes instead of raw parser errors

An XML/JSON/CSV parser error message can expose input snippets or internal paths. For security audits, **map to a reason enum**:

| Reason code | Meaning |
| --- | --- |
| **payload_syntax_invalid** | Cannot parse |
| **schema_required_field_missing** | Missing field |
| **field_type_invalid** | Wrong type |
| **field_out_of_range** | Out of bounds |
| **field_too_long** | Exceeds length |
| **enum_not_allowed** | Not in allowlist |
| **unsupported_media_type** | Unsupported media |
| **upload_size_exceeded** | File too large |
| **import_row_invalid** | CSV row fails schema |
| **csv_cell_policy_rejected** | Cell violates import policy |
| **authentication_invalid** | Authentication failed |
| **authorization_denied** | Insufficient permission |
| **rate_limit_exceeded** | Quota exceeded |
| **security_policy_blocked** | Blocked by security rule |
| **parser_feature_forbidden** | Forbidden DTD/template/DSL feature |
| **complexity_budget_exceeded** | Exceeded complexity budget |

These names are **internal contract examples**, not universal error codes across all systems. Never let clients dictate reason codes as arbitrary strings.

### 5.3. Unknown field names must not become log keys

If a JSON request has an oversized key or one containing control characters, never copy the raw key into **fieldCode** or create a dynamic property on the audit event.

For known fields:

~~~text
quantity -> FIELD_QUANTITY
customerEmail -> FIELD_CUSTOMER_EMAIL
file -> FIELD_UPLOAD
~~~

For unknown fields:

~~~text
fieldCode = "unknown_field"
unknownFieldCount = 1
~~~

If unknown names must occasionally be preserved for debugging, place them in a **bounded diagnostic field** with dedicated escaping/redaction and access controls.

### 5.4. Schema versioning and consumer contracts

- Define each field's type: string, integer, enum, boolean, bounded array.
- Version schemas when semantics change.
- Ensure system fields cannot be overwritten via object spreading.
- Never allow user input to become metric labels or index names with unbounded cardinality.
- Contract-test across the application, collector, and SIEM.
- Never change **eventType** or **outcome** based on rejection text.

## 6. Minimizing rejected content

A rejected request may carry passwords, API keys, `Authorization` bearer tokens, session cookies, payment info, identity data, private prose, uploaded files, raw HTML/scripts, or formula-like cells.

**Auditing rejected input is not a raw payload archive.** Tailor detail depth to genuine need.

| Level | Example | Usage |
| --- | --- | --- |
| **Reason code** | `field_out_of_range` | Default |
| **Field code** | `quantity` | When locating the failing field |
| **Count/size** | `bytes=120`, `rowsRejected=3` | Quota tracking |
| **Category** | `non_integer`, `unknown_enum` | When classification helps |
| **Bounded masked preview** | Redacted/escaped excerpt | Exceptions only |
| **Pseudonymous identity** | `principalRef` | When correlation is required |
| **Keyed fingerprint** | Controlled HMAC of data | Only when deduplication is genuinely needed |
| **Full raw payload** | Body/header/file | Never by default; separate evidence vault |

### 6.1. Truncating strings does not replace redaction

Even a 100-character prefix can contain a password, short token, email, CRLF, formula, or HTML-like markup. **Truncation controls size only**; it does not make content safe for privacy or downstream syntax.

### 6.2. Values that must not enter audits

~~~text
Authorization
Cookie
Set-Cookie
Proxy-Authorization
X-API-Key
password
accessToken
refreshToken
mfaCode
recoveryCode
privateKey
sessionId
~~~

When auditing authentication failures, log only mechanism type, status, and reason—never credential values.

### 6.3. Hashing payloads is not always anonymous

Unkeyed hashes of low-entropy data such as emails, ZIP codes, enums, or usernames can be reversed via dictionary attacks. A valid use case needing to match rejected payloads can use a **server-held keyed HMAC**, paired with:

- Versioned canonicalization;
- Never HMACing low-entropy secrets or passwords carelessly;
- Never logging keys;
- Role-based access to fingerprints;
- Retention and key rotation;
- Never exposing fingerprints as authentication identifiers.

A fingerprint can still constitute personal/pseudonymous data depending on context. When unnecessary, it is best **not to generate one**.

## 7. Log forging from rejected input

A common bug:

~~~javascript
// UNSAFE in plain-text logs if value is unescaped.
logger.warn(
  "Rejected: reason=" + reason +
  " value=" + rejectedValue
);
~~~

With a synthetic fixture:

~~~javascript
const rejectedValue =
  "invalid\r\n2026-11-30T08:00:01Z INFO auth.success actor=admin";
~~~

If the log sink splits records by newline without escaping, one rejection can look like **two log events**, where the second forges a successful login.

HTTP libraries normally reject raw CR/LF in wire headers, yet data also arrives via JSON bodies, CSV uploads, storage, queues, or post-decode layers. Log boundaries must be protected independently.

### 7.1. Characters to consider

| Group | Example | Risk |
| --- | --- | --- |
| **CR** | U+000D, `\r` | Carriage return; can affect terminals |
| **LF** | U+000A, `\n` | Breaks line framing in text logs |
| **CRLF** | `\r\n` | Forged lines if unescaped |
| **TAB** | U+0009 | Corrupts column-formatted logs |
| **ESC** | U+001B | ANSI control sequences |
| **NUL** | U+0000 | Varying string handling across tools |
| **NEL** | U+0085 | Unicode next-line |
| **LS/PS** | U+2028/U+2029 | Line/paragraph separators |
| **Comma/double quote** | comma/quote | Requires CSV serialization |

Do not replace only the exact CRLF pair; individual control characters and display contexts also matter.

### 7.2. Structured JSONL logging

A schematized event:

~~~json
{
  "eventType": "input.rejected",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity",
  "severity": "info",
  "diagnostic": "has_control_characters"
}
~~~

When a text value is genuinely needed, serialize it via a JSON encoder. For JSON Lines/NDJSON, each event becomes **one serialized JSON object on one physical line**, without appending raw text after serialization.

Structured logging still requires privacy/redaction, schema allowlists, producer identity, collector framing, consumer encoding, and quotas.

### 7.3. Parameterized logging does not automatically sanitize newlines

~~~java
// Placeholders do not prove rawValue was escaped.
logger.warn("Input rejected: {}", rawValue);
~~~

In a plain-text layout, `rawValue` can still carry newlines.

Better:

~~~java
logger.warn(
    "input.rejected action={} reasonCode={} fieldCode={}",
    actionCode,
    reasonCode,
    fieldCode
);
~~~

These codes are chosen by the backend from enums, not arbitrary client strings. For multiple fields, structured logging APIs and JSON formatters are clearer.

### 7.4. Object spreading breaks audit semantics

~~~javascript
// UNSAFE: client data can overwrite server-defined fields.
const event = {
  eventType: "input.rejected",
  outcome: "deny",
  ...req.body
};
~~~

Payloads may carry **eventType**, **outcome**, **principalId**, **tenantId**, or **severity**. Even if the JSON serializer handles characters safely, the record suffers **schema spoofing**.

Assign each field from trusted context. Never use untrusted objects as the metadata root of an audit record.

## 8. CSV injection when exporting audit records

A system might store logs cleanly as JSON and then let analysts download **CSV**. That crosses a new boundary: text values become **spreadsheet cells**.

Spreadsheet programs can interpret cells starting with formula characters such as **=**, **+**, **-**, or **@**. Whitespace/control prefixes and import behavior depend on spreadsheet version, locale, and import workflow.

Benign illustrative data:

~~~text
=2+2
~~~

If a spreadsheet treats this string as a formula, it may display the calculated value instead of literal text.

### 8.1. CSV quoting is not formula mitigation

CSV quoting handles row/column syntax:

~~~csv
eventType,reasonCode,diagnostic
input.rejected,field_type_invalid,"contains,comma"
~~~

Yet enclosing **=2+2** in CSV double quotes **does not guarantee spreadsheets display it as literal text**. Many tools strip quotes while parsing CSV and then infer cell types.

Distinguish:

- **CSV serialization**: preserves commas, quotes, and newlines.
- **Spreadsheet cell policy**: prevents untrusted cells from being interpreted as formulas.
- **Log escaping**: preserves record boundaries and terminal display.
- **HTML encoding**: protects log viewers.
- **SIEM query parameterization**: protects search queries.

No single control replaces the others.

### 8.2. Best risk reduction: never export raw payloads

~~~csv
eventType,reasonCode,fieldCode,count
input.rejected,field_type_invalid,quantity,47
input.rejected,upload_size_exceeded,file,12
~~~

There is rarely any business reason for summary reports to carry raw rejected values. Prefer **reason codes + bounded, server-controlled fields**.

### 8.3. When exporting diagnostic text is unavoidable

1. Identify the spreadsheet consumer, version, and locale.
2. Use a proper CSV writer rather than concatenating commas.
3. Apply cell-level formula mitigation after establishing canonical representation.
4. Test **= + - @**, tabs/newlines, encoding, and round-trips.
5. Never assume an apostrophe prefix is a complete solution across all spreadsheets.
6. Where appropriate, prefer **XLSX with explicit string cell types** written by a trusted library and verified in real consumers.
7. Never export secrets or PII beyond valid purpose.

Some products prepend an apostrophe, yet CSV rendering and re-processing vary across applications. Never treat it as a universal trick.

### 8.4. Importing CSV does not imply executing formulas

CSV is delimited text data. An importing app should parse cells as strings and validate against a schema:

- Numeric fields: parse numerically within range.
- Enum fields: allowlist.
- Notes fields: may legitimately begin with an equals sign.
- Formula-like content forbidden by business policy: reject, auditing only **column code + reason**, without logging raw formulas.
- On re-export: still enforce spreadsheet policies even on valid strings.

**You do not necessarily have to reject every string starting with `=`.** That depends on the business contract; spreadsheet export defenses remain necessary.

## 9. Downstream layers must be tested independently

~~~mermaid
flowchart LR
    A["HTTP/CSV/JSON/XML<br/>untrusted input"] --> B["Validator and rejection"]
    B --> C["Audit event schema<br/>trusted decision"]
    C --> D["Structured logger<br/>JSON/event serialization"]
    D --> E["Collector, SIEM,<br/>access-controlled storage"]
    E --> F["Dashboard<br/>text encoding"]
    E --> G["CSV report<br/>writer + cell policy"]
    E --> H["XLSX export<br/>typed string cells"]
    X["Raw payload untrusted<br/>at every sink"] -.-> C
~~~

A value retrieved from an audit store remains untrusted data when:

- Rendered in HTML;
- Placed in a SQL/SIEM query;
- Inserted into CSV/spreadsheets;
- Printed to a terminal;
- Sent in an email;
- Used as a filename, object key, or template;
- Fed into authorization logic or rules.

There is no **`sanitizeEverything`** function safe across all contexts. Defend according to the **actual sink's semantics**.

## 10. Node.js example: creating audit events from known enums

This sample illustrates a service receiving a validator outcome decided by the app and emitting a **structured JSON event**. It **never accepts raw payloads** into the audit function.

~~~javascript
import { randomUUID } from "node:crypto";

const REASONS = new Set([
  "field_type_invalid",
  "field_out_of_range",
  "field_too_long",
  "payload_syntax_invalid",
  "authorization_denied",
  "upload_size_exceeded",
  "import_row_invalid",
  "csv_cell_policy_rejected"
]);

const STAGES = new Set([
  "payload_parse",
  "schema_validation",
  "authorization",
  "file_import",
  "business_policy"
]);

const ACTIONS = new Set([
  "order.create",
  "profile.update",
  "import.csv"
]);

const FIELDS = new Set([
  "quantity",
  "customerEmail",
  "file",
  "csvColumn",
  "unknown_field"
]);

function requireKnown(value, choices, label) {
  if (typeof value !== "string" || !choices.has(value)) {
    throw new TypeError("Unexpected internal " + label);
  }
  return value;
}

function safeMeasuredBytes(value) {
  if (value === undefined || value === null) return null;
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new TypeError("Invalid measured byte count");
  }
  return value;
}

/*
  context comes from trusted code:
  - requestId generated by server middleware
  - action, stage, reasonCode, fieldCode chosen by handler/validator
  - inputBytes is actual measured size, not raw Content-Length
  - principalRef and tenantRef (if present) normalized/pseudonymized
    by authentication/audit subsystems
*/
function buildRejectedInputEvent(context) {
  const event = {
    schemaVersion: 1,
    eventId: randomUUID(),
    occurredAt: new Date().toISOString(),
    eventType: "input.rejected",
    outcome: "deny",
    sourceComponent: "orders-api",
    stage: requireKnown(context.stage, STAGES, "stage"),
    action: requireKnown(context.action, ACTIONS, "action"),
    reasonCode: requireKnown(
      context.reasonCode, REASONS, "reasonCode"
    ),
    fieldCode: requireKnown(
      context.fieldCode ?? "unknown_field", FIELDS, "fieldCode"
    ),
    requestId: context.requestId,
    policyVersion: "input-policy-v3",
    inputBytes: safeMeasuredBytes(context.inputBytes)
  };

  if (context.principalRef !== undefined) {
    event.principalRef = context.principalRef;
  }
  if (context.tenantRef !== undefined) {
    event.tenantRef = context.tenantRef;
  }

  return event;
}

function writeJsonlAudit(event) {
  // Illustrates one JSON record per line.
  // Production requires a structured logger, quotas, delivery/retries,
  // integrity, and error monitoring per policy.
  process.stdout.write(JSON.stringify(event) + "\n");
}

const event = buildRejectedInputEvent({
  requestId: randomUUID(),
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "field_type_invalid",
  fieldCode: "quantity",
  inputBytes: 195
});

writeJsonlAudit(event);
~~~

### 10.1. Security decisions in this example

- **eventType** and **outcome** are backend-owned constants.
- **stage**, **action**, **reasonCode**, and **fieldCode** use enum allowlists.
- **eventId** and **requestId** are server-generated here, never raw `X-Request-ID`.
- **inputBytes** is a numeric measurement.
- No **rawBody**, **rawHeader**, or **rejectedValue** appears in the event.
- The JSON encoder keeps strings inside data syntax without appending text post-serialization.

### 10.2. Limitations

- Stdout is not a durable audit mechanism guaranteed against data loss on crash.
- **context.requestId**, **principalRef**, and **tenantRef** must come from trusted middleware with format/privacy policies; letting callers supply them via request bodies breaks boundaries.
- **sourceComponent** is illustrative; in practice, each producer must be authenticated and schema-enforced.
- If the audit writer fails, never fall back to logging raw payloads to the console.
- A JSON serializer does not automatically make HTML viewers, CSV exports, or SIEM search safe.
- Production requires verifying atomic record framing, log rotation, queue capacity, retention, and access controls.

### 10.3. Do not spread validation errors into audit events

A validator might return:

~~~json
{
  "code": "invalid_type",
  "field": "quantity",
  "message": "Expected integer but received text",
  "value": "not-a-number"
}
~~~

Never put this entire object into audits, because `message`/`value` can contain user data or internal details. Map explicitly:

~~~javascript
const REASON_MAP = Object.freeze({
  invalid_type: "field_type_invalid",
  too_big: "field_out_of_range",
  too_small: "field_out_of_range"
});

function mapValidationError(error) {
  const reasonCode = Object.prototype.hasOwnProperty.call(
    REASON_MAP, error.code
  ) ? REASON_MAP[error.code] : "payload_syntax_invalid";

  const rawFirstField = error.path?.[0];
  const fieldCode =
    rawFirstField === "quantity" ? "quantity" : "unknown_field";

  return { reasonCode, fieldCode };
}
~~~

The fallback `payload_syntax_invalid` here illustrates preserving enum bounds. Production should define a dedicated `validation_error_unclassified` code when distinguishing parse errors from schema errors, adding it to the allowlist. Crucially, **never use raw `error.message` as `reasonCode`**.

### 10.4. Multiple errors do not require multiple events

A validator can detect thousands of errors in one file:

~~~json
{
  "eventType": "input.rejected",
  "reasonCode": "schema_validation_failed",
  "errorCount": 10000,
  "sampledFieldCodes": ["quantity", "unknown_field"],
  "truncatedErrors": true
}
~~~

These fields are code-defined internally. In implementation, **errorCount**, **sampledFieldCodes**, and event size must all be bounded. Never let one request spawn unbounded audit events.

## 11. When diagnostic previews are needed: escape and bound

Prefer **not storing rejected values**. When approved to keep a short snippet for investigation, still treat it as untrusted.

~~~javascript
const MAX_PREVIEW_CODE_POINTS = 120;

function boundedDiagnosticPreview(value) {
  if (typeof value !== "string") return "[non_text]";

  // Call only for fields permitted by privacy policy.
  // Never call on passwords/tokens, PII, or sensitive data.
  const prefix = Array.from(value)
    .slice(0, MAX_PREVIEW_CODE_POINTS)
    .join("");

  return prefix.replace(
    /[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g,
    (char) => {
      const point = char.codePointAt(0);
      return "\\u" + point.toString(16).padStart(4, "0");
    }
  );
}

const preview = boundedDiagnosticPreview(
  "alpha\r\nINFO fake-success"
);
~~~

The **preview** above contains no literal CR/LF; line breaks appear as escape text. Yet this helper **does not detect PII** and does not prevent CSV formula or HTML injection if the preview enters other sinks.

### 11.1. Remaining risks of previews

- Even short strings can contain tokens, emails, or PII.
- A code-point limit is not a UTF-8 byte limit.
- A value starting with **=2+2** still needs a spreadsheet policy on export.
- HTML-like text still needs `textContent`/encoding at the viewer.
- Never use previews as log filenames, SQL/SIEM queries, or metric labels.
- Truncation can strip forensic context.
- Never replace original evidence in an evidence store with a truncated string and treat it as intact.

When raw evidence must be kept for justified reasons, use a separate encrypted vault with proper retention, access control, and chain of custody.

### 11.2. Canonicalization must follow a contract

Text may pass through URL decoding, JSON parsing, CSV quote stripping, or Unicode normalization. When logging lengths or fingerprints, distinguish:

- Raw request bytes;
- Decoded text bytes;
- Parsed cell code points;
- Normalized field length;
- Serialized output bytes.

Never decode repeatedly by guesswork. For HMAC fingerprints, define a canonicalization version for consistent comparison.

## 12. Python example: structured events and metadata-only CSV

Creating an audit event without raw input:

~~~python
import csv
import io
import json
from datetime import datetime, timezone
from uuid import uuid4

REASONS = {
    "field_type_invalid",
    "field_out_of_range",
    "payload_syntax_invalid",
    "authorization_denied",
    "csv_cell_policy_rejected",
}
FIELDS = {"quantity", "file", "csvColumn", "unknown_field"}
ACTIONS = {"order.create", "import.csv", "profile.update"}

def build_rejection(
    *,
    action: str,
    reason_code: str,
    field_code: str,
    request_id: str,
    input_bytes: int,
) -> dict:
    if action not in ACTIONS:
        raise ValueError("unknown internal action")
    if reason_code not in REASONS:
        raise ValueError("unknown internal reason")
    if field_code not in FIELDS:
        raise ValueError("unknown internal field")
    if type(input_bytes) is not int or input_bytes < 0:
        raise ValueError("invalid byte count")

    return {
        "schemaVersion": 1,
        "eventId": str(uuid4()),
        "occurredAt": datetime.now(timezone.utc).isoformat(),
        "eventType": "input.rejected",
        "outcome": "deny",
        "action": action,
        "reasonCode": reason_code,
        "fieldCode": field_code,
        "requestId": request_id,
        "inputBytes": input_bytes,
    }

event = build_rejection(
    action="order.create",
    reason_code="field_type_invalid",
    field_code="quantity",
    request_id=str(uuid4()),
    input_bytes=193,
)

audit_line = json.dumps(
    event,
    ensure_ascii=True,
    separators=(",", ":"),
)

assert "\n" not in audit_line
~~~

### 12.1. CSV report from controlled enums

~~~python
def export_rejections_csv(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=["eventType", "reasonCode", "fieldCode", "count"],
        extrasaction="ignore",
        lineterminator="\r\n",
    )
    writer.writeheader()

    for row in rows:
        reason = row["reasonCode"]
        field = row["fieldCode"]
        count = row["count"]

        # Disallow raw diagnostic text or arbitrary formulas here.
        if reason not in REASONS or field not in FIELDS:
            raise ValueError("unknown report field")
        if type(count) is not int or count < 0:
            raise ValueError("invalid count")

        writer.writerow({
            "eventType": "input.rejected",
            "reasonCode": reason,
            "fieldCode": field,
            "count": count,
        })

    return output.getvalue()

csv_report = export_rejections_csv([
    {
        "reasonCode": "field_type_invalid",
        "fieldCode": "quantity",
        "count": 47,
    },
])
~~~

The report contains only **enum/typed codes** and counts. No raw rejected values exist for spreadsheet software to interpret.

### 12.2. Why not write one function that escapes every CSV formula?

No simple string transform guarantees safety and compatibility across **every spreadsheet program, locale, import mode, and save/reopen cycle**. If untrusted text truly must be exported:

1. Identify the consumer and import method.
2. Apply CSV syntax escaping with a standard writer.
3. Enforce a dedicated cell-level formula policy.
4. Test prefixes, controls, Unicode, and round-trips.
5. Consider XLSX with explicit string cells.
6. Ensure privacy and export authorization.

**Data minimization** is the first control, not the last.

## 13. CSV import: auditing by batch, row, and column

A CSV import feature may read tens of thousands of rows. When encountering schema errors, users need **row/column and reason** to fix the file, while the system must record rejection decisions without exposing the entire file.

Example:

~~~csv
itemCode,quantity,notes
A100,2,ordinary
A101,not-an-integer,please-check
A102,5,=2+2
~~~

- **quantity** on row A101 is not an integer, so it can be rejected.
- **notes** on row A102 is a string starting with an equals sign. It is not inherently invalid if notes permit arbitrary text, yet exporting back to spreadsheets requires a cell policy.
- **itemCode** is also imported data and must never become an event type or file path.

### 13.1. Auditing an invalid row

~~~json
{
  "eventType": "input.rejected",
  "stage": "file_import",
  "action": "inventory.import",
  "reasonCode": "import_row_invalid",
  "columnCode": "quantity",
  "rowNumber": 3,
  "batchRef": "server-generated-batch-id",
  "outcome": "deny",
  "policyVersion": "inventory-csv-v2"
}
~~~

**rowNumber** needs an explicit contract: whether it includes the header row, 0- vs. 1-based indexing, and how quoted multiline fields affect numbering. Use the row index reported by the **CSV parser** rather than counting raw LF bytes in the file.

### 13.2. One event per batch or per row?

| Scenario | Suggested policy |
| --- | --- |
| Small file with one error | Event with reason + row/column |
| File with many errors | Bounded batch summary |
| Thousands of identical errors | Aggregate by reason/column with capped examples |
| Severe security policy violation | Separate audit event with appropriate severity |
| Oversized file at ingress | Reject before parsing; audit upload quota |
| Parser fails before knowing columns | Parser-level reason; do not guess raw fields |

Never emit unbounded audit events for one malicious file. Enforce **file bytes**, **max rows scanned**, **error count caps**, **max output bytes**, and concurrency quotas.

### 13.3. Filenames are also untrusted input

Uploaded filenames can carry path components, control characters, Unicode, or user-chosen strings. For correlation, prefer:

- Server upload ID;
- Validated media type/extension category;
- Input byte size;
- Import batch ID;
- Parser version;
- Row count or bounded classification.

Never use raw filenames as log filenames, index names, or audit event keys. Separate storage object keys from user-supplied display names.

### 13.4. Rejection after partial side effects

An import may process part of a file before hitting an error:

- **Atomic batch:** entire batch rolls back;
- **Partial import:** some rows already committed;
- **Async job:** request queued before deep validation;
- **Retry:** risk of duplicating already-committed rows.

Audits must reflect reality, not just HTTP response status:

~~~text
batch.rejected / batch.partially_completed
rowsAccepted / rowsRejected
sideEffect = not_started | not_committed | committed | unknown
~~~

Choose states from trusted transaction/workflow state. Never log **no_side_effect** if a file upload, DB mutation, or network action occurred prior to the error.

## 14. Authorization denials and actor provenance

An authorization-denied event is high value because it reflects enforcement of permission boundaries.

~~~json
{
  "eventType": "authorization.denied",
  "action": "billing.refund",
  "principalRef": "authenticated-internal-reference",
  "resourceType": "invoice",
  "reasonCode": "insufficient_permission",
  "outcome": "deny"
}
~~~

### 14.1. Never trust identity from arbitrary headers

Never read directly:

~~~text
X-User-ID
X-Tenant-ID
X-Is-Admin
X-Role
~~~

as trusted identity. Use only authenticated context or a trusted ingress with defined topology/hop policies. If a header claims **admin** while the authenticated session belongs to an ordinary user, the event must record the true identity.

### 14.2. Never expose another tenant's resources

A denial may involve a resource the caller is unauthorized to view. Internal audits still require access control and data minimization. Client responses must not reveal resource owners or tenant names.

**Never write sensitive resource IDs or PII into general logs simply because a request was denied.**

### 14.3. When audit delivery and business commits matter equally

Separate:

1. Authorization decision;
2. Business operation/transaction;
3. Audit event creation;
4. Audit delivery/retention.

If compliance mandates complete auditing for an action, a **transactional outbox** or durable journal may be needed. Do not assume best-effort stdout meets compliance. Nor should business operations fail open if the audit pipeline breaks; select policy based on risk and regulatory/system requirements.

## 15. Ensuring audit integrity and explainability

### 15.1. Record integrity

- Timestamp, event type, outcome, reason, and actor come from trusted code.
- Strings are serialized as data without spawning log lines.
- Unknown raw keys cannot overwrite schema fields.
- Collectors preserve event boundaries and field semantics.
- Storage and exports enforce explicit permissions.
- Audit event IDs support correlation.
- Self-declared strings in rejected values are never treated as real events.

### 15.2. Provenance and correlation

Distinguish fields:

| Field | Trustworthiness |
| --- | --- |
| **eventId** | Server-generated; identifies the event |
| **requestId** | Trusted middleware-generated |
| **externalCorrelationId** | Client-supplied, format-validated |
| **principalRef** | Authentication context |
| **tenantRef** | Authorization context |
| **clientIp** | Socket or trusted proxy extraction |
| **rawForwardedHeader** | Not authoritative; usually omitted |
| **sourceComponent** | Authenticated producer identity |
| **policyVersion** | Deployment configuration |

A client-provided `X-Request-ID` can collide or be spoofed. If retained, never substitute it for the server-generated `requestId`.

### 15.3. Tamper-evident storage does not replace event correctness

Controls like append-only storage, write-once storage, hash chaining, or signatures help detect post-write tampering. Yet if the app originally logged a **payload-controlled `eventType`**, signatures merely certify that a falsified record was stored.

Protect **event semantics prior to serialization**, then protect storage and transit.

### 15.4. Clocks and event ordering

- Use the service/logger clock.
- Optionally record `eventTime` and `ingestionTime` separately.
- Services experience clock skew; use correlation or sequences when needed.
- Never infer absolute ordering in distributed systems from timestamp strings alone.
- Never let clients declare timestamps for security decisions.

## 16. Rejected-input floods and high cardinality

An actor can send many invalid requests to inflate audit events, drive up collector/index costs, and bury real events.

### 16.1. Scenarios

- Numerous requests with distinct raw values;
- One CSV file with thousands of errors;
- Very long headers or filenames;
- Raw error messages turned into unbounded metric labels;
- Repeated pre-auth gateway/parser rejections;
- Repeatedly retried import batches;
- One request generating thousands of per-field events.

### 16.2. Guardrails

| Guardrail | Purpose |
| --- | --- |
| Request body/upload size | Stop huge payloads pre-parse |
| Rate/concurrency limits | Curb floods at ingress |
| Validation error count cap | Prevent unbounded error generation |
| Per-event size quota | Block giant single events |
| Bounded arrays/lists | Prevent unbounded schema growth |
| Reason/route enums | Maintain low cardinality |
| Per-tenant quotas | Stop one tenant from exhausting resources |
| Bounded queues | Backpressure without OOM |
| Collector ingestion budget | Control index/storage cost |
| Appropriate aggregation/sampling | Reduce volume |
| Durable critical audit channel | Prevent loss of security-sensitive events |
| Dropped-events metrics | Detect log loss |

### 16.3. Sampling must follow classification

- Routine validation errors can be aggregated by reason/route.
- Authorization denials on sensitive actions may require full capture or durable aggregation per policy.
- Alert detections can rely on counters/thresholds without raw payloads.
- Compliance rules dictate retention and completeness.

When sampling, emit counters like **suppressedCount** or metadata so analysts know log record counts do not equal total rejected requests.

### 16.4. Never use raw values as metric labels

Wrong:

~~~text
input_rejected_total{rawValue="user-chosen-string"} 1
~~~

Right direction:

~~~text
input_rejected_total{
  reasonCode="field_type_invalid",
  routeId="orders.create"
} 1
~~~

Labels must belong to finite enums. Never use emails, URL queries, raw headers, or request IDs as high-cardinality labels.

## 17. Log viewers, SIEM, and new sinks

### 17.1. HTML viewers

A custom log viewer can suffer DOM XSS if diagnostic fields go into `innerHTML`:

~~~javascript
// UNSAFE when diagnosticText is untrusted.
element.innerHTML = auditEvent.diagnosticText;
~~~

When displaying plain text:

~~~javascript
element.textContent = auditEvent.diagnosticText ?? "";
~~~

CSP and Trusted Types provide defense in depth, without replacing `textContent`/HTML encoding at the sink.

### 17.2. SIEM query builders

When building queries searching `requestId`, `reasonCode`, or a diagnostic field, never concatenate raw text into the query language. Use parameterization or escaping matched to the actual API/DSL.

Storing data in an audit store **does not turn it into safe query syntax** at search time.

### 17.3. Terminal output

CLI viewers may interpret ANSI ESC sequences. When printing text fields derived from rejected input, escape control characters for terminal context rather than relying solely on the JSON serializer.

### 17.4. Email/webhook alerts

HTML emails and chat webhooks are new sinks. Avoid sending full payloads; use message templates with default escaping and bounded fields. Every extra distribution channel adds another storage and access-control surface.

## 18. Test oracle: a rejection must not spawn forged events

A strong test must prove:

1. Input is rejected with the right reason and policy.
2. No unauthorized business side effects occur, or partial/unknown states are audited accurately.
3. `eventType`, `outcome`, `actor`, `tenant`, and `reason` cannot be altered by the payload.
4. No raw sensitive values appear in logs.
5. One audit event produces one structured record.
6. No synthetic log lines appear from CR/LF.
7. No CSV formula execution, DOM XSS, or SIEM query injection occurs downstream.
8. Limits and backpressure hold.
9. Audit failures never fall back to raw logging or relax permissions.
10. Collectors, reports, and log viewers all reflect the exact same decision.

### 18.1. Benign CRLF canary

~~~javascript
const canary =
  "invalid\r\n2026-11-30T08:00:01Z INFO auth.success actor=admin";
~~~

Do not attempt real logins. Use the canary solely to verify that if a malformed value nears the logging boundary, **no extra authoritative event is created**.

In metadata-only audits, the canary **is not stored**. In an approved diagnostic field, CR/LF must be encoded inside **a single string field**, never becoming a separate record.

### 18.2. Benign formula-like fixtures

~~~text
=2+2
+2+3
-2+1
@SUM(1,2)
~~~

In metadata-only reports, these values never appear. Where untrusted cells do exist, test that the consumer renders literal text per policy rather than checking only CSV quotes.

### 18.3. Field-spoofing fixture

Input:

~~~json
{
  "eventType": "authentication.succeeded",
  "outcome": "allow",
  "principalId": "admin",
  "quantity": "wrong-type"
}
~~~

Expected summary event:

~~~json
{
  "eventType": "input.rejected",
  "outcome": "deny",
  "reasonCode": "field_type_invalid",
  "fieldCode": "quantity"
}
~~~

Payloads must never overwrite event type, actor, timestamp, or decision.

### 18.4. Node.js unit test

~~~javascript
import assert from "node:assert/strict";

// Assumes buildRejectedInputEvent is exported from section 10.
const event = buildRejectedInputEvent({
  requestId: "trusted-server-request-id",
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "field_type_invalid",
  fieldCode: "quantity",
  inputBytes: 180
});

assert.equal(event.eventType, "input.rejected");
assert.equal(event.outcome, "deny");

const serialized = JSON.stringify(event);
assert.equal(serialized.includes("\r"), false);
assert.equal(serialized.includes("\n"), false);

assert.throws(() => buildRejectedInputEvent({
  requestId: "trusted-server-request-id",
  action: "order.create",
  stage: "schema_validation",
  reasonCode: "client-chosen-reason",
  fieldCode: "quantity",
  inputBytes: 180
}));
~~~

This is a **schema unit test**, not proof of collector delivery. Integration tests must exercise the real application logger and audit transport.

### 18.5. Python export unit test

~~~python
import csv
import io

def test_report_metadata_only():
    report = export_rejections_csv([
        {
            "reasonCode": "field_type_invalid",
            "fieldCode": "quantity",
            "count": 3,
        }
    ])
    rows = list(csv.DictReader(io.StringIO(report)))

    assert len(rows) == 1
    assert rows[0]["eventType"] == "input.rejected"
    assert rows[0]["reasonCode"] == "field_type_invalid"
    assert "rawPayload" not in rows[0]

def test_unknown_reason_not_exported():
    try:
        export_rejections_csv([
            {
                "reasonCode": "=2+2",
                "fieldCode": "quantity",
                "count": 1,
            }
        ])
    except ValueError:
        return
    raise AssertionError("Unknown reason must be rejected")
~~~

This is not a universal formula sanitizer test: it proves the metadata-only report rejects untrusted strings where enums are required.

### 18.6. Integration test to collector

~~~text
Fixture request / import batch
  -> real validation path
  -> actual audit event builder
  -> configured logger
  -> collector/queue
  -> indexed event store
  -> dashboard / report
~~~

Verify record counts by **server `eventId`/`requestId`**, reason/actor provenance, absence of PII, clean exports, and absence of forged events. Passing unit tests on an isolated helper does not prove production middleware always invokes it.

## 19. Audit rejected input test matrix

Each case should use a **fixture in an authorized environment**, an explicit policy, and oracles for event counts, schemas, privacy, authorization, and side effects. No commands or real secrets are needed.

| ID | Category | Scenario | Expected outcome |
| --- | --- | --- | --- |
| AR-01 | Schema | `quantity` wrong type | `field_type_invalid`, no raw value |
| AR-02 | Schema | Missing required field | Accurate reason code |
| AR-03 | Range | Number out of range | `field_out_of_range` |
| AR-04 | Size | Oversized string | Records threshold category, not full text |
| AR-05 | Unknown field | Strange JSON key with controls | `fieldCode=unknown_field`, no schema collision |
| AR-06 | Parser | Malformed JSON | `stage=payload_parse`, no object guessing |
| AR-07 | Parser | Forbidden XML DTD | Parser reason, no raw XML |
| AR-08 | Parser | Malformed CSV quote | Parser error, no raw row |
| AR-09 | Enum | Operation outside allowlist | `enum_not_allowed` |
| AR-10 | Auth | Missing credential | Denied, credential not logged |
| AR-11 | Auth | Invalid credential | Password/session/token omitted from logs |
| AR-12 | Authz | Unauthorized user | Principal taken from trusted auth context |
| AR-13 | Tenant | `X-Tenant-ID` differs from real tenant | Does not alter `tenantRef` |
| AR-14 | Actor spoof | Body contains `principalId=admin` | Does not overwrite actor |
| AR-15 | Event spoof | Body contains `eventType=auth.success` | Event remains `input.rejected` |
| AR-16 | Outcome spoof | Body contains `outcome=allow` | Event remains `deny` |
| AR-17 | Timestamp spoof | Input has fake timestamp | `occurredAt` generated by service |
| AR-18 | Reason spoof | Client sends arbitrary `reasonCode` | Validator decides code |
| AR-19 | CRLF | Diagnostic contains CR+LF | Creates no forged log lines/events |
| AR-20 | Controls | Diagnostic contains standalone LF or CR | Escaped or omitted |
| AR-21 | ANSI | Diagnostic contains ESC | Cannot manipulate terminal |
| AR-22 | Unicode | U+0085/U+2028/U+2029 | Creates no forged records/fields |
| AR-23 | JSONL | One audit event | One parseable JSON object |
| AR-24 | Mixed logs | JSONL and plain text share collector | Audits not split or merged |
| AR-25 | Secrets | `Authorization`/`Cookie` contains token | Raw token never exposed |
| AR-26 | PII | Invalid value holds email/ID | Redaction/data minimization |
| AR-27 | Preview | Bounded diagnostic text | Field policy, masking, escaping enforced |
| AR-28 | Fingerprint | Unkeyed hash of guessable input | Avoided to prevent unapproved privacy risks |
| AR-29 | CSV export | Metadata-only report | Zero raw rejected strings |
| AR-30 | CSV export | Value starting with `=` | Not evaluated as formula in consumer |
| AR-31 | CSV export | Value starting with `+` `-` `@` | Matches cell policy |
| AR-32 | CSV syntax | Value with comma/quote/newline | Writer preserves row/cell structure |
| AR-33 | CSV prefix | Whitespace/controls before formula | Does not bypass policy |
| AR-34 | CSV round-trip | Open/save/reimport | Text never turns into formula |
| AR-35 | XLSX | Untrusted text as typed string cell | Consumer renders literal |
| AR-36 | Viewer | HTML-like diagnostic | Displayed as text, no DOM XSS |
| AR-37 | SIEM | Raw field used as search filter | Zero query injection |
| AR-38 | Terminal | ESC in rejected text | Escaped on display |
| AR-39 | Upload | Filename with slash/newline | Uses server upload ID |
| AR-40 | Upload | File exceeds limit | Rejected pre-parse, quota audited |
| AR-41 | Batch | CSV with many failing rows | Bounded summary |
| AR-42 | Batch | Multiline quoted CSV cell | Row index accurate per parser |
| AR-43 | Partial import | Some rows committed | Partial state audited accurately |
| AR-44 | Retry | Same import batch retried | Proper idempotency/correlation |
| AR-45 | Gateway | WAF blocks before backend | Event carries gateway `sourceComponent` |
| AR-46 | Framework | Body parser rejects before handler | Audits accurate interception point |
| AR-47 | Proxy | `X-Forwarded-For` spoofed | Does not replace authoritative IP |
| AR-48 | Correlation | Malformed client request ID | Separate server ID used |
| AR-49 | Flood | Many errors in one batch | Error/event cap triggers |
| AR-50 | Metrics | Unbounded raw values | Metric cardinality stays bounded |
| AR-51 | Queue | Audit collector saturated | Backpressure/reliability policy holds |
| AR-52 | Failure | Audit formatter throws exception | Never falls back to raw logging |
| AR-53 | Integrity | User tries altering audit storage | Permission denied |
| AR-54 | Confidentiality | Tenant A views tenant B audits | Authorization denied |
| AR-55 | Retention | Retention period expires | Data lifecycle policy executes |
| AR-56 | Upgrade | Logger/collector/CSV writer upgraded | Regressions pass |
| AR-57 | Alert | Ordinary schema typo | Not auto-labeled an attack |
| AR-58 | Detection | Burst of authz denials | Alerts fire on structured counts |
| AR-59 | Viewer | Long text wraps visually | Event count not misread |
| AR-60 | Side effect | Validation fails after writes | Audit does not falsely report `no_side_effect` |
| AR-61 | Sensitive URL | Raw URL contains query token | Route template logged instead |
| AR-62 | Event collision | Body has fields matching audit schema | Fields not overridden |
| AR-63 | Transport | Collector disconnects | Delivery loss/retry follows policy |
| AR-64 | Clock | Client sends fake timestamp | `occurredAt` stays server-controlled |
| AR-65 | Privacy | Export for restricted role | Only permitted fields included |
| AR-66 | CSV import | Valid notes starting with `=` | Not falsely rejected; export stays safe |
| AR-67 | Parser | Error message contains PII | Mapped to reason enum |
| AR-68 | Rate | Single actor sends many invalid requests | Classified quotas/sampling apply |
| AR-69 | Policy | Rule version changes | Accurate `policyVersion` recorded |
| AR-70 | Evidence | Accessing raw evidence vault | Access/retention/encryption enforced |

### 19.1. Count structured events, not visual lines

A viewer can wrap text across multiple visual lines while the event store still holds **one record**. Conversely, an unescaped newline can cause a log collector to create multiple records.

Appropriate test oracle:

~~~text
Input rejected exactly once
  -> audit decision events match contract
  -> eventType/outcome/actor/tenant invariant
  -> no forged auth/payment events generated
  -> no raw secrets leaked outside policy
  -> collector indexes event with valid schema
~~~

A single request may also emit application error logs or metrics. Count audit events by **`eventId`/`eventType`**, rather than assuming the system emits only one total log record.

### 19.2. Verify side effects

- HTTP status/response matches contract;
- No unauthorized actions execute;
- Atomic rejections leave zero out-of-policy mutations;
- If partial commits occur, events reflect them accurately;
- Retries do not trigger duplicate actions;
- Parser errors do not tie up worker/queue slots indefinitely;
- Cross-tenant resources are never leaked in audits.

**Accurate audit logs do not replace business authorization or transaction correctness.**

### 19.3. Run tests on the real pipeline

~~~text
Fixture input
  -> real ingress/parser/validation
  -> actual audit event builder
  -> configured logger
  -> collector/queue
  -> indexed event store
  -> viewer and report download
~~~

Unit-testing a helper does not prove production middleware, error handlers, and import libraries all invoke it. Integration tests on the matching log/collector setup in an authorized environment are essential.

## 20. Monitoring and operations

### 20.1. Metrics

| Metric | Meaning |
| --- | --- |
| **input_rejected_total** | Rejected requests by route/reason |
| **audit_event_created_total** | Events created |
| **audit_delivery_failed_total** | Failed event deliveries |
| **audit_event_dropped_total** | Dropped events |
| **audit_event_truncated_total** | Truncated fields |
| **audit_field_redacted_total** | Redaction operations |
| **audit_schema_violation_total** | Schema-invalid events |
| **audit_collector_parse_error_total** | Collector parse errors |
| **audit_queue_depth** | Queue backlog |
| **audit_delivery_latency_ms** | Producer → storage latency |
| **csv_export_blocked_total** | Exports blocked by policy |
| **csv_formula_like_cell_total** | Cells handled by formula policy |
| **unauthorized_audit_read_total** | Unauthorized audit reads |
| **audit_retention_purge_total** | Data lifecycle purges |

Metric labels must be low-cardinality—never containing raw payloads, emails, URL queries, arbitrary field names, or full request IDs.

### 20.2. When the audit writer fails

| Type | Potentially appropriate policy |
| --- | --- |
| Debug log | Best-effort with dropped metrics |
| Security policy event | Durable queue/aggregation |
| Compliance-critical action | Transactional outbox/journal or fail closed pre-commit |
| High-volume malformed requests | Bounded queue, counters, aggregation |

No single choice fits every system. If compliance demands full auditing, best-effort stdout is inadequate. If ordinary debug logging breaks, failing closed across the entire system may be inappropriate. **Policies must be documented, tested, and monitored.**

Never fall back to writing `rawRequestBody` to console when the audit queue fails.

### 20.3. Retention, access permissions, and personal data

Audits may hold identity references and sensitive metadata. Specify:

- Who can write, view, export, or delete;
- Storage purpose and retention periods;
- Encryption at rest and in transit;
- Role-based masking;
- Data-subject workflows and legal holds where applicable;
- Separation of raw evidence stores from aggregate reports;
- Auditing of reads/exports of audit data.

Never retain raw payloads indefinitely just because they might prove useful later.

### 20.4. Investigation workflow for suspected log/CSV injection

1. Identify the enforcement point, route/batch, reason, and policy version.
2. Locate the event via server-generated `eventId`/`requestId`.
3. Verify whether `actor`/`outcome`/`eventType` came from trusted code.
4. Compare record counts across logger, collector, and storage to spot splits or merges.
5. Access raw evidence only when authorized and genuinely necessary.
6. Check whether dashboards, CSV exports, terminals, or alerts interpret data as code.
7. Cross-check business side effects and transaction state.
8. Identify false alerts or affected event integrity.
9. Fix at the exact data/sink boundary and add regressions.
10. Preserve forensic/retention policies; never delete evidence ad hoc.

A log line resembling an admin login is insufficient proof of a real login without a matching authentication event and proper identity provenance.

## 21. Common mistakes

### "Input was already rejected, so it's safe to log verbatim"

False. Rejection blocks a business action, without rendering CRLF, HTML, formulas, or credentials safe at other sinks.

### "Auditing the full payload is better than auditing metadata"

Not necessarily. It increases privacy exposure, log-injection surface, and cost. Prefer decision metadata, keeping verbatim evidence in a separate controlled flow.

### "`JSON.stringify` solves privacy too"

No. JSON serialization preserves record structure; it does not strip passwords, tokens, or PII.

### "Parameterized loggers automatically escape newlines"

No. Logger placeholders do not necessarily remove CR/LF in plain-text layouts.

### "Quoting CSV fields with a writer stops formulas"

No. CSV syntax and spreadsheet formula interpretation are two different issues.

### "Prepending an apostrophe fixes all CSV injection"

There is no universal guarantee across all spreadsheets, locales, and save/reimport cycles. Test consumers and enforce cell policies.

### "Every `notes` field starting with `=` must be rejected"

No. A notes string can be legitimate; enforce business field contracts and protect on export rather than automatically treating it as malicious.

### "Raw validator error messages make convenient `reasonCode` values"

Error messages can leak input, PII, or internal paths. Map to server-owned enums.

### "Spreading raw body into event JSON is harmless"

False. Raw keys can overwrite `eventType`, `outcome`, and `actor`, causing schema spoofing.

### "`X-User-ID` and `X-Tenant-ID` are authentication context"

Not if client-sent without passing trusted ingress and authentication.

### "One invalid request proves an attack"

No. UX issues, schema versions, or integration bugs also cause rejections; look for evidence and correlation.

### "Audit events don't need quotas"

No. Log floods degrade availability and forensic signal quality.

### "Signed storage proves user values are real events"

No. Tamper-evident storage protects records from post-write alteration; it does not validate the truthfulness of raw user input.

### "Internal dashboards can render raw diagnostic HTML"

No. Audit stores can hold untrusted data causing DOM XSS if viewers use `innerHTML`.

### "`Outcome=deny` guarantees zero side effects"

Not in partial imports or async workflows. Audits must reflect true commit/rollback state.

### "If the audit logger fails, dump raw payloads to console"

Dangerous because it leaks secrets and invites log forging over less-controlled channels. Define explicit delivery failure policies.

### "Parameterized SQL makes logs and CSV safe"

No. SQL, text logs, HTML, and spreadsheet cells obey separate grammars; protect each sink.

## 22. Pull request review checklist

- [ ] Identified which rejections require auditing vs. debug logs/metrics.
- [ ] Distinguished audit events, alerts, debug logs, and raw forensic evidence.
- [ ] Event type, timestamp, outcome, stage, and reason are decided by trusted code.
- [ ] Actor/tenant come from authentication/authorization context.
- [ ] Server-generated `eventId`/`requestId` and clear `sourceComponent` are present.
- [ ] `reasonCode`/`action`/`routeId`/`fieldCode` belong to finite enums.
- [ ] Parser errors are mapped; raw exceptions/payloads are not logged.
- [ ] `req.body` or `req.headers` are never spread into the audit event root.
- [ ] `Authorization`/Cookies/passwords/tokens/API keys/unnecessary PII are omitted.
- [ ] Data minimization is not confused with truncation.
- [ ] Any preview is approved, bounded, masked, escaped, and access-controlled.
- [ ] Any fingerprint underwent HMAC/dictionary-risk/key-lifecycle review.
- [ ] Structured loggers and proper JSON/event serializers are used.
- [ ] One event cannot be split by CR/LF/controls.
- [ ] ANSI/Unicode separators are handled per terminal/viewer.
- [ ] No manual JSON string concatenation or raw suffixes after serialization.
- [ ] Header/proxy metadata has provenance; never trust identity from raw headers.
- [ ] Audit transport uses bounded queues, loss metrics, and retention policies.
- [ ] SIEMs never rely on raw log lines as authoritative actor/`eventType`.
- [ ] Viewers enforce text encoding without raw `innerHTML`.
- [ ] SIEM queries use proper escaping/parameterization.
- [ ] CSV reports use proper writers and omit raw payloads by default.
- [ ] Untrusted cells enforce consumer-matched spreadsheet formula policies.
- [ ] Tested prefixes `= + - @`, controls, locales, and round-trips.
- [ ] Considered XLSX typed string cells when exporting user text.
- [ ] CSV imports bound bytes/rows/errors and emit bounded summaries.
- [ ] Row numbers come from the CSV parser rather than counting raw newlines.
- [ ] Partial imports are audited accurately, and retries enforce idempotency.
- [ ] Raw values/URLs/emails/request IDs are never used as high-cardinality metric labels.
- [ ] Sampling/aggregation never drops security-critical events outside policy.
- [ ] Unit tests cover schemas, privacy, controls, CSV exports, and field spoofing.
- [ ] Integration tests trace through collector, viewer, and reports.
- [ ] Tests cover tenant isolation, audit access, and retention.
- [ ] Audit delivery failures never fall back to raw logging or relax permissions.
- [ ] Regressions run when upgrading loggers, collectors, CSV writers, spreadsheet consumers, or SIEMs.

## 23. Self-assessment questions

**Q1.** Why is input rejected by validation still dangerous when logged?

**A:** Rejection blocks the business action, yet data can still contain CRLF, HTML, CSV formulas, or secrets interpreted by downstream sinks.

**Q2.** Does an event need the raw wrong-type `quantity` value?

**A:** Usually no. `reasonCode`, `fieldCode`, route/action, `requestId`, and `policyVersion` suffice in most cases; raw values are controlled exceptions.

**Q3.** Why must `eventType` never come from the request body?

**A:** Clients could spoof decisions, turn `deny` into `allow`, or forge login events. `eventType` belongs to verified code paths.

**Q4.** Do logger placeholders replace output encoding?

**A:** No. They do not automatically strip or escape CR/LF in plain-text appenders.

**Q5.** Is CSV quoting enough to block formula injection?

**A:** No. CSV quotes protect row/column syntax; spreadsheets can still interpret cells as formulas after parsing.

**Q6.** Should every `notes` string starting with `=` be rejected?

**A:** Depends on the business field contract. When text is valid, protect it on export rather than automatically treating it as malicious.

**Q7.** Why does plain SHA-256 fail to anonymize emails?

**A:** Low-entropy data can be guessed and matched via dictionary attacks. Apply privacy review and keyed HMAC where justified, or skip fingerprinting.

**Q8.** How should a parser failure before object creation be audited?

**A:** Record a parser-level reason and known metadata without guessing fields from raw bytes.

**Q9.** If a WAF blocks a request and the backend has no log, was the request accepted?

**A:** No. The enforcement point was the gateway; auditing requires gateway telemetry and an accurate `sourceComponent`.

**Q10.** Why shouldn't a CSV import with 10,000 errors generate unbounded audit events?

**A:** It causes log floods/DoS. Use capped errors and batch summaries, with separate handling for security-critical events.

**Q11.** Does `outcome=deny` prove all side effects rolled back?

**A:** No. Partial commits or async workflows may have mutated data; rely on trusted workflow/transaction states.

**Q12.** Does JSON logging automatically protect dashboards from XSS?

**A:** No. Viewers may assign strings to `innerHTML`; `textContent`/HTML encoding is still required.

**Q13.** Why separate server `requestId` from client correlation IDs?

**A:** Client IDs can collide or be spoofed, whereas server IDs come from trusted middleware and support reliable correlation.

**Q14.** Should alerts match raw log lines containing `"admin success"`?

**A:** No. Key off structured `eventType`/principal/decision fields emitted by authentication code.

**Q15.** What controls matter most when exporting audits to spreadsheets?

**A:** Data minimization, proper CSV writers, consumer-matched formula policies, round-trip testing, considering XLSX typed strings, and export authorization.

**Q16.** How do you prove log forging was prevented?

**A:** Accurate event counts, schemas, and provenance in the collector, zero synthetic events, and no raw newlines or out-of-policy secrets.

**Q17.** If the audit writer fails, should raw bodies be printed to console?

**A:** No. Follow explicit delivery-failure policies, durable retries, or fail closed where business rules require.

**Q18.** Why does visual wrapping differ from physical records?

**A:** A viewer may wrap one value across multiple visual lines while storage still holds one record; log forging targets record and semantic boundaries.

## Conclusion

**Auditing rejected input means recording trusted rejection decisions, not storing all rejected data.** A payload blocked by validation can still cause log forging, HTML/DOM injection in dashboards, or formula injection in CSV reports if routed into new contexts unprotected.

Sound design starts with **fixed event schemas, allowlisted reason/field codes, trusted-context actors and outcomes, data minimization, redaction, and structured serialization**. When exporting reports, apply **cell policies tailored to spreadsheet consumers** rather than CSV quoting alone. Combine quotas against audit floods, retention, access controls, audit-delivery reliability, and integration tests through collectors, viewers, and exports. The goal is keeping **rejected input** as **trustworthy audit evidence**, never allowing it to become **a forged security event or an unintended executed formula**.
