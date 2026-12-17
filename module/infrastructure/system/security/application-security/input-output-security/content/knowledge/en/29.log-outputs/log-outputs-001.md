# Sanitizing Data Before Logging

## Objectives

Logs support operations, monitoring, and incident investigation, but log content is often constructed from requests, headers, cookies, business data, library errors, and output from other services. These values can contain secrets, personal data, untrusted content, or control characters. If logged verbatim, logs can become a place where credentials leak, where data is retained beyond its intended purpose, or a log injection channel that misleads readers and analysis tools about events.

Sanitizing data before logging is part of output control. An application needs to decide which fields truly need to be logged, strip or mask sensitive data, limit length and structure, and then serialize or encode according to the log format. Escaping characters only addresses representation; it does not make a secret appropriate to log. Conversely, redaction does not replace encoding when data is placed into a log line, JSON, terminal, dashboard, or search system.

The principle is to log by business field allowlist, keep only the minimum data needed for operational purposes, redact at the boundary before data leaves the application, and use a structured logger with a standard serializer. Do not concatenate untrusted strings into a log line. Do not log raw requests, cookies, tokens, passwords, private keys, or sensitive payloads merely for debugging convenience.

After this lesson, learners will be able to:

1. Explain data leakage and log injection risks when logging untrusted data.
2. Distinguish between data minimization, redaction, pseudonymization, validation, sanitization, and output encoding.
3. Determine which data is permitted to be logged based on purpose and sensitivity classification.
4. Design structured logging with a field allowlist and a standard serializer.
5. Handle CR, LF, tabs, control characters, delimiters, and multiline values.
6. Redact headers, cookies, query parameters, bodies, exceptions, and process output.
7. Limit the size, cardinality, and sensitivity of log fields.
8. Test for log injection, secret leakage, viewer context, and the log collection pipeline.

## 1. Why Does Log Data Need Control?

### 1.1. Logs Often Aggregate Data from Many Sources

A log event may contain:

- Request ID, route, method, status code, and processing duration.
- User ID, tenant ID, or service identity.
- Query parameters, headers, and cookies.
- Filename, path, object ID, and upload metadata.
- Error messages from the application or libraries.
- `stdout`, `stderr`, and exit codes of child processes.
- Payloads from queues, webhooks, or integrated services.
- Business data such as email addresses, phone numbers, physical addresses, or payment information.

Not every field is needed for investigation. Some fields may contain secrets or personal data. Client-sent data remains untrusted even if the request has passed authentication. Library exceptions and diagnostics may also contain input values or internal paths.

### 1.2. Logs Are a Data Store with Their Own Lifecycle

Logs can be sent through agents, queues, collectors, search clusters, SIEMs, dashboards, backups, and support systems. More people or services may have access to logs than to the original business system. Logs are often copied, retained long-term, indexed, and exported.

Therefore, writing a value into logs can expand the audience and retention period of that data. Deleting data in the database does not automatically delete copies already sent to a log platform or backup.

Evaluate logs as a data store:

- Who can view and export them?
- Where are logs sent?
- Are they encrypted in transit and at rest?
- How long is the retention period?
- Are there backups, replicas, or archives?
- Can data be deleted or restricted upon valid request?
- Which data is indexed or displayed on dashboards?
- Which vendors or service accounts have read access?

### 1.3. Two Main Risk Categories

**Data leakage:** logs store tokens, passwords, cookies, payment information, personal data, or private payloads. People with read access to logs may not be authorized to read the corresponding business data.

**Log injection:** untrusted data contains newlines, carriage returns, tabs, escape sequences, or delimiters that forge additional log events, alter fields, break parsers, or create misleading content in terminals and dashboards.

A system can face both risks at the same time. For example, a raw `Authorization` header both exposes credentials and contains client-controlled data that can corrupt log structure if concatenated directly into a text line.

## 2. Distinguishing Controls Before Logging

These terms answer different questions:

| Control | Question | Example |
|---|---|---|
| Data minimization | Does this field need to be logged? | Log only the route template instead of the full URL with query |
| Redaction | Does the sensitive part need to be masked or removed? | Strip the `Authorization` header and cookies |
| Pseudonymization | Is event correlation needed without exposing the original identifier? | Use an HMAC of the account ID |
| Validation | Does the value match the schema and bounds? | Status code is an integer within a valid range |
| Sanitization for logs | How must the value be transformed so it does not break log structure? | Strip or represent control characters |
| Serialization/output encoding | How is the value safely represented in a given format or sink? | JSON serializer, terminal-safe encoding |

No single generic sanitize function can replace all of these. Masking tokens must occur before serialization; a JSON serializer does not automatically know which fields are secrets. Conversely, redaction does not guarantee that the remaining value cannot introduce newlines or escape sequences into a log format.

### 2.1. Data Minimization Before Any Transformation

If you do not need a value, do not log it. This reduces risk better than trying to mask it after creating the log event.

For example, to investigate slow requests, you typically need the route template, method, status, duration, and request ID. You do not need to store the entire query string, body, cookies, or `Authorization` header.

Prefer logging:

- A route template like `/api/orders/{id}`, instead of a URL containing identifiers and queries.
- Error type and error code, instead of the entire request body.
- An internal tenant ID or approved reference code, instead of names and personal information.
- Payload size, instead of the payload itself.
- Validation outcome and rule code, instead of the rejected value.
- Request ID, instead of the session token.

### 2.2. Redaction Is Not Encoding

Redaction removes or replaces sensitive data, for example:

~~~text
Authorization: Bearer [REDACTED]
Cookie: [REDACTED]
password: [REDACTED]
~~~

After redaction, the remainder can still contain newlines, tabs, escape sequences, or abnormally long strings. You still need a serializer and encoding appropriate for the log sink.

Do not use masking characters such as asterisks to replace only part of a token if the remaining portion is still sufficient to reuse or guess the secret. For credentials, it is usually best to strip the entire value.

### 2.3. Pseudonymization Must Be Designed

Sometimes operations need to know whether multiple events belong to the same account without logging the original identifier. You can use an internal reference code or an HMAC with a separately managed key.

Do not use an unkeyed hash for identifiers with a small value space such as email addresses or phone numbers; an attacker can run dictionary attacks to deduce the original value. If using HMAC:

- Use a dedicated key for log correlation purposes.
- Do not reuse token-signing or business encryption keys.
- Restrict who has access to the key.
- Have a rotation plan and handle correlation across rotation periods.
- Do not log the key or the original input.
- Define the retention period for pseudonymous identifiers.

Pseudonymization does not mean anonymization. Values can still be linked to an individual if someone has the key or auxiliary data.

## 3. Classifying Data Before Designing a Log Schema

### 3.1. Category That Usually Must Not Be Logged

Unless there is a separately approved process and corresponding safeguards, do not log:

- Passwords, PINs, and verification answers.
- Session IDs, access tokens, refresh tokens, and API keys.
- `Authorization` headers, cookie values, and CSRF secrets.
- Private keys, signing keys, encryption keys, and credentials.
- Payment card data or authentication data.
- Full contents of medical records, identity documents, or sensitive personal data.
- Raw request/response bodies that may contain the above data.
- Uploaded file contents unnecessary for diagnostics.
- Secrets in environment variables or process command lines.

If you need to confirm whether a credential was sent, log a boolean or error code, not the credential.

### 3.2. Category Logged Only with Purpose

Some data can be useful but requires limits:

| Data | Appropriate logging approach |
|---|---|
| User/account identifier | Internal code or pseudonymous ID per policy |
| Email/phone | Omit, partially mask per purpose, or use a reference ID |
| IP address | Log only for security/operational purposes, with restricted access and retention |
| User-Agent | Limit length, normalize, and avoid logging in full if unnecessary |
| Query parameters | Allowlist necessary parameter names and values; strip tokens and personal data |
| File path | Log an asset ID or normalized relative path; do not log sensitive paths |
| Exception message | Error code and redacted message; stack traces in a controlled channel |
| SQL diagnostics | Query template or operation ID; do not log sensitive bind values |
| Process output | Log only status code or a bounded, redacted output excerpt |

### 3.3. Allowlist Fields Instead of Logging Entire Objects

Do not serialize an entire request, user object, ORM entity, or exception context into logs. Objects may gain new fields later such as `passwordHash`, `resetToken`, `internalNote`, or `paymentData`. Logging whole objects causes unintended schema expansion.

Construct log events from a list of permitted fields:

~~~javascript
logger.info({
  event: "order.update.completed",
  requestId: context.requestId,
  actorRef: context.actorLogRef,
  tenantRef: context.tenantLogRef,
  route: "PATCH /api/orders/{id}",
  statusCode: 200,
  durationMs: 84
});
~~~

The `actorRef` and `tenantRef` fields in this example are values generated per logging policy. Do not pass the entire context or user object to the logger.

### 3.4. Log Schemas Need Stability and Versioning

Define event names, field types, maximum lengths, and sensitivity for each field. For example:

| Field | Type | Limit | Classification |
|---|---|---|---|
| `event` | Enum/string allowlist | 80 characters | Internal |
| `requestId` | Formatted ID | 64 characters | Internal |
| `route` | Route template | 200 characters | Internal |
| `method` | Enum | 16 characters | Internal |
| `statusCode` | Integer | 100–599 | Internal |
| `durationMs` | Number | Non-negative, bounded | Internal |
| `actorRef` | Pseudonymous ID | 128 characters | Restricted |
| `errorCode` | Enum | 80 characters | Internal |
| `message` | Fixed template | 500 characters | Internal |
| `schemaVersion` | Integer/string | Per contract | Internal |

A schema helps detect anomalous fields, reduces cardinality, and keeps dashboards stable. Do not let clients decide arbitrary event names or keys if doing so increases the number of fields or indexes uncontrollably.

## 4. Preventing Log Injection

### 4.1. Newlines and Delimiters Can Forge Events

A simple text logger may write one event per line. If the message contains CR or LF from input, that data can create a new line that looks like a separate log event.

Dangerous pattern:

~~~javascript
logger.info("Login failed for user: " + userSuppliedName);
~~~

If `userSuppliedName` contains a newline and content resembling the log format, a reader may mistake part of the input for a system-generated event. Some parsers may also split events on newlines and misassign severity, timestamp, or source.

Do not concatenate untrusted data into message formats. Use structured fields and a standard serializer. If forced to write text lines, represent CR, LF, and control characters according to the chosen format's rules.

### 4.2. Control Characters and Terminal Escapes

Besides CR/LF, input can contain:

- Tabs and ASCII control characters.
- Escape sequences used to change colors or move the terminal cursor.
- Unicode line separators or paragraph separators.
- Invalid byte sequences under the encoding.
- Text-direction characters or zero-width characters that can make content display differently than expected.
- Special delimiters for CSV, syslog, or custom formats.

Do not merely strip two newline characters and consider logs safe. Define the permitted character set for each field. For identifiers, use a narrow character allowlist; for free text, keep necessary content but bound it, encode control characters, and render safely in the viewer.

### 4.3. Structured Logging Reduces Parsing Ambiguity

A JSON logger with a standard serializer represents quotes, backslashes, and newlines inside strings according to JSON syntax. A newline in a field is typically encoded as an escape sequence in JSON text rather than creating a new physical line in the event.

Example event:

~~~json
{
  "event": "authentication.failed",
  "requestId": "req-42",
  "userInput": "name with newline\nsecond part"
}
~~~

When the JSON serializer works properly, newlines inside strings are serialized as escaped characters in the JSON representation. Do not manually concatenate JSON strings or manually escape before passing to the serializer, as this can cause double-encoding or invalid JSON.

Structured logging still requires redaction, field allowlists, size limits, and viewer-safe rendering. A field can be valid JSON and still contain secrets or harmful data when exported to a terminal or HTML dashboard.

### 4.4. Text Logs Need Clear Encoding Rules

If the system is required to write text lines:

- Use a format with specified delimiters and quoting.
- Encode CR, LF, tabs, and control characters.
- Limit field length.
- Do not let input determine timestamp, severity, logger name, or source fields.
- Use fixed message templates.
- Record untrusted data in clearly marked fields.
- Test parsers and viewers with newlines, Unicode, and escape sequences.

Do not invent an ad-hoc escaping rule that the collector does not understand. Producers and consumers must agree on the representation.

## 5. Redacting Sensitive Data by Source

### 5.1. HTTP Headers

Headers often contain sensitive data. Create an allowlist of headers that genuinely need logging, such as certain correlation headers or content type. Authentication headers to exclude include:

- `Authorization`.
- `Proxy-Authorization`.
- `Cookie`.
- `Set-Cookie`.
- Internal headers carrying tokens or credentials.
- Headers containing webhook signatures or secrets.

Do not log the entire headers object. A header name does not guarantee a safe value; custom headers can carry PII or tokens.

If you need to log `Content-Type`, `Content-Length`, or request ID, extract the exact parsed and bounded field. Do not log raw header blocks.

### 5.2. Query Strings and URLs

A full URL may contain access tokens, emails, reset codes, search queries, or personal information. Log the route template instead of the actual URL whenever possible.

If query parameters are needed:

1. Allowlist parameter names.
2. Strip sensitive parameters such as `token`, `code`, `key`, or `session`.
3. Log only bounded and redacted values.
4. Do not log fragments or URL userinfo.
5. Do not log post-redirect URLs if they may contain credentials.
6. Do not log the intact query string simply because request tracing wants a URL.

URLs also need encoding when displayed in dashboards; log storage is not an HTML context.

### 5.3. Cookies and Sessions

Do not log `Cookie` or `Set-Cookie` headers verbatim. Session IDs and tokens can allow session hijacking if logs are exposed.

If correlation by session is needed:

- Create a dedicated session reference for logs using HMAC or an ID that cannot be used as a credential.
- Do not use the session ID itself as the request correlation key.
- Do not log decoded tokens or sensitive payload claims.
- Redact cookie values in logging middleware before the event is constructed.
- Check all framework, reverse proxy, and error handler loggers.

`HttpOnly` and `Secure` do not protect cookies from the application itself writing them into logs.

### 5.4. Request and Response Bodies

Do not log raw bodies by default. If needed for diagnostics:

- Log only allowlisted fields per endpoint.
- Strip passwords, tokens, secrets, payment data, and sensitive data.
- Limit size and field count.
- Do not log multipart file contents or binary bodies.
- For JSON, parse against a schema and build a separate event from necessary fields.
- For XML, forms, or other messages, use the corresponding parser and an explicit schema.
- Avoid logging bodies before validation if data may contain malicious or oversized payloads.

Do not rely on a generic regex to find and remove secrets in all payloads. Secrets can appear under different field names or inside nested structures. A schema-aware allowlist is safer.

### 5.5. Exceptions and Stack Traces

Exception messages can include SQL, URLs, file paths, headers, tokens, or raw input. Do not log an entire exception object without understanding the framework's serializer.

Design events to include:

- A stable error code.
- Allowlisted exception type.
- Request ID.
- Operation or route template.
- A controlled message template.
- Stack trace in a location with restricted access if truly needed.
- Redacted context and necessary version information.

Do not return stack traces to clients. Do not put raw exception messages into HTML dashboards. If stack traces are needed for debugging, keep them in a restricted channel with shorter retention and appropriate redaction.

### 5.6. `stdout`, `stderr`, and OS Output

Process output can reflect input, internal paths, or file data. Do not log unbounded full output.

- Log only the status code, exit code, and necessary error category.
- If output excerpts are needed, limit byte/character counts.
- Redact tokens, paths, or sensitive data according to the tool's schema.
- Encode control characters before placing them into text logs.
- Do not log command lines containing secrets or raw arguments containing user data.
- Do not let process output dictate log level or event name.

## 6. Preserving Investigative Value When Sanitizing Logs

### 6.1. Keep Evidence at the Necessary Level

Sanitizing does not mean deleting all useful data. If a request contains a malformed identifier, logs may need to record the error type, length, format class, or keyed hash to detect patterns—without necessarily logging the raw value.

For example, instead of logging a malformed token, you can log:

~~~json
{
  "event": "token.validation.failed",
  "requestId": "req-42",
  "reason": "invalid_encoding",
  "inputLength": 173,
  "tokenFingerprint": "hmac:v2:..."
}
~~~

The fingerprint must be generated using a key dedicated to logging and cannot be used in place of the token. Do not use unkeyed hashes for low-entropy values.

### 6.2. Redaction Must Be Consistent and Testable

If the same field is redacted in middleware but not in an exception handler, data can still leak. Create a shared logging policy or schema-based helper, while avoiding an arbitrarily applied catch-all regex.

Explicitly specify:

- Which fields are always omitted.
- Which fields are partially masked.
- Which fields are pseudonymized.
- Which fields are logged verbatim because they are classified as non-sensitive.
- Which cases require escalation or separate auditing.
- How to test when the schema changes.

Do not automatically keep the last few characters of every secret. For some credentials, even a prefix or suffix can help guess or confirm the value.

### 6.3. Do Not Use Raw Logs as Audit Records

Audit events and diagnostic logs serve different purposes. Audits must record who performed which action, on which resource, when, and the outcome under an approved schema. Diagnostic logs serve debugging and operations.

Do not use raw request logging as an audit trail. Generate audit events from verified business fields with appropriate access control, integrity protection, and retention. Avoid putting secrets or full payloads into audit records.

## 7. Encoding by Log Format and Display Sink

### 7.1. JSON Logs

Use your library's JSON serializer. Do not manually concatenate brackets, quotes, or escape strings. Place data in string/number/boolean fields with a clear schema.

When a collector parses JSON and displays it in a dashboard, the dashboard still needs encoding for the HTML context. A valid string in JSON is not automatically safe when rendered as HTML.

### 7.2. Syslog and Text Formats

Syslog, journald, Windows Event Log, and other log transports have their own framing and metadata rules. Use official integrations rather than manually crafting a text line that looks like the system's format.

Do not let input determine facility, severity, hostname, or timestamp. Use the logger API and permitted metadata fields.

### 7.3. CSV Export

CSV carries formula injection risk when a field starts with characters that spreadsheet software can interpret as a formula, such as an equals sign or similar formula-opening characters. Log exports for operators should not put raw untrusted fields into CSV and assume they are plain text.

If exporting CSV:

- Use a CSV serializer to quote delimiters and quote characters.
- Apply an anti-formula-injection policy to untrusted fields.
- Distinguish the original value from the representation made safe to open in a spreadsheet.
- Do not alter the source data used for investigation.
- Document which transformations the export applied.

### 7.4. Terminals and Dashboards

Terminals can interpret ANSI escape sequences; dashboards can render HTML or Markdown. A log field that is safe in JSON can trigger different behavior when copied or displayed in another sink.

- Use text rendering instead of raw HTML.
- Encode control characters when displaying.
- Do not automatically render Markdown from untrusted log messages.
- Limit length and allow controlled viewing of the raw representation if needed for investigation.
- Do not let log values control CSS, link destinations, or component behavior.

### 7.5. One Piece of Data, Multiple Sinks

Do not create a single string "sanitized for everywhere." Keep events structured and apply the serializer/encoding at each boundary:

~~~text
Untrusted source
      |
      v
Classification and field allowlist
      |
      v
Redaction / pseudonymization / size limits
      |
      v
Structured event
      |
      +----> JSON serializer ---> log collector
      |
      +----> HTML text encoding ---> dashboard
      |
      +----> CSV serializer + formula policy ---> export
      |
      +----> terminal-safe rendering ---> console
~~~

Each sink has its own rules. Do not apply HTML entity encoding and store it as standard log data, because exporting it to JSON or a terminal can cause double-encoding and corrupt content.

## 8. Limiting Length, Structure, and Cardinality

### 8.1. Per-Field Limits

Very long input can inflate storage, indexing, and query costs, or cause denial of service in the log pipeline. Set limits per field and for the total event.

For example:

- Event names and route templates have fixed limits.
- Identifiers have schema-defined lengths.
- Error messages are bounded and use templates.
- `User-Agent` or external labels are truncated per policy.
- `stdout`/`stderr` have separate byte limits.
- Request bodies are not logged raw.

When truncating strings, avoid cutting mid-UTF-8 byte sequence or mid-encoded representation, which causes consumer parse errors. Use a library that truncates at valid code point or byte boundaries. Record a `truncated` flag and `originalLength` if needed.

### 8.2. Avoiding High-Cardinality Fields

Do not put raw URLs, queries, emails, or user input into metric labels or high-cardinality index fields. That increases costs, degrades performance, and can expose personal data in metrics systems.

Use route templates, event types, error codes, and finite enums. If identifiers are needed for tracing, place them in controlled log events, not metric labels.

### 8.3. Controlling Nested Objects and Arrays

Deeply nested objects or very large arrays can consume excessive CPU and memory during serialization. Do not log the entire request object. Select specific fields, and limit element count, depth, and size. If nested structures are needed, use a clear schema and a bounded serializer.

## 9. Implementation Examples

### 9.1. Dangerous Pattern: String Concatenation and Logging Raw Headers

~~~javascript
logger.info(
  "Request failed: user=" + userName +
  " authorization=" + request.headers.authorization +
  " path=" + request.url
);
~~~

This pattern can log credentials, sensitive query strings, and input containing newlines. It also ties the message to a text format and easily enables log injection.

### 9.2. Better Pattern: Structured Event and Field Allowlist

~~~javascript
logger.warn({
  event: "request.validation.failed",
  requestId: context.requestId,
  route: "POST /api/profile",
  method: "POST",
  statusCode: 400,
  actorRef: context.actorLogRef,
  reasonCode: "invalid_display_name",
  inputLength: boundedLength
});
~~~

This example does not log the raw display name or the entire request. `actorLogRef` is a reference generated per policy; `reasonCode` is a server-determined enum. The logger uses a JSON serializer instead of string concatenation.

### 9.3. Redacting Headers by Allowlist

~~~javascript
const safeHeaders = {
  "content-type": getBoundedHeader(request, "content-type"),
  "x-request-id": validateRequestId(request.headers["x-request-id"])
};

logger.info({
  event: "request.received",
  requestId: context.requestId,
  headers: safeHeaders
});
~~~

Do not copy the entire headers object and try to delete a few sensitive keys. An allowlist prevents new headers from automatically appearing in logs when the system is upgraded.

### 9.4. Redacting Exceptions

~~~javascript
try {
  await processRequest();
} catch (error) {
  logger.error({
    event: "request.processing.failed",
    requestId: context.requestId,
    errorCode: mapToStableErrorCode(error),
    errorType: allowlistedErrorType(error),
    route: context.routeTemplate
  });

  throw mapToPublicError(error);
}
~~~

If a stack trace is needed, send it to a separate diagnostic sink with restricted access and a redaction policy. Do not serialize the entire error object at every log level.

### 9.5. Handling Text Fields with Control Characters

For a text field that needs to be retained for investigation, create a dedicated log representation:

~~~javascript
function toSafeLogText(value, maxLength) {
  const text = String(value);
  const bounded = truncateByCodePoint(text, maxLength);

  return bounded.replace(
    /[\u0000-\u001F\u007F]/g,
    (character) => visibleEscape(character)
  );
}
~~~

This is a conceptual example. The `visibleEscape` function must have deterministic rules for each control character and sink. With a structured JSON logger, prefer the standard serializer to escape JSON syntax; this helper is only for text fields whose policy requires rendering control characters in visible form. Do not use it in place of redaction or a field allowlist.

## 10. Safe Logging Workflow

A pipeline can apply the following steps:

1. **Determine event purpose:** authentication, authorization, validation, process execution, or operations.
2. **Select schema:** event name and field allowlist defined by the application.
3. **Classify sources:** user input, secrets, PII, internal identifiers, diagnostics, or trusted metadata.
4. **Omit unnecessary data:** do not put raw bodies, cookies, tokens, or whole objects into events.
5. **Redact or pseudonymize:** apply per-field policies before serialization.
6. **Validate and bound:** check types, lengths, element counts, cardinality, and control characters.
7. **Create structured event:** do not concatenate input into messages or keys.
8. **Serialize:** use the appropriate JSON/syslog/event API.
9. **Send to collector:** use authenticated and encrypted transport per infrastructure standards.
10. **Display and export:** encode for HTML, terminal, CSV, or the destination sink.
11. **Retention and access:** restrict who reads, retention period, and deletion workflow.
12. **Test and monitor:** detect secret leakage, injection, and schema drift.

### 10.1. Redaction Boundaries

Redaction should occur as close to the source as possible, before the event enters a logger or queue. If redaction happens only at the dashboard, raw secrets still reside in log storage and may be accessible via APIs or other exports.

Inspect automatic logging paths of frameworks, proxies, WAFs, APM agents, tracing SDKs, and exception middleware. An application might not log cookies itself, yet a reverse proxy or debug middleware might log full headers.

### 10.2. Do Not Let Log Failures Break Requests

A logger can fail due to a full disk, unavailable collector, or oversized event. Define a policy for logging failures: do not leak data on retry, do not fall back to raw console output, do not retry infinitely, and do not let sensitive requests be written to an uncontrolled channel.

For mandatory security audits, a durable queue or separate audit service may be required. Do not equate best-effort diagnostic logs with mandatory audit records.

## 11. Retention, Access Control, and Protecting the Log Pipeline

### 11.1. Access Control

Apply role-based access or purpose-based policies:

- Support staff view only fields needed for support.
- SREs view metrics and diagnostics without secrets.
- The security team accesses security events per procedure.
- Exports and bulk searches require separate permissions.
- Service accounts read only necessary indexes.

Do not use a shared account for everyone. Audit query and export operations on sensitive logs.

### 11.2. Retention and Deletion

Choose retention periods based on purpose, legal requirements, and investigative needs. Do not retain all logs indefinitely. Distinguish diagnostics, security events, and audit records because retention needs can differ.

When data needs to be deleted or restricted, account for primary indexes, replicas, backups, archives, and exports. Do not promise immediate deletion if backup systems have separate lifecycles; policy must state this clearly.

### 11.3. Integrity and Transport

Use authenticated transport, encryption in transit, and collector authorization. For critical audit events, consider integrity protection, sequencing, or immutable storage per the threat model.

Do not let client applications submit log events directly that could spoof actors or severity without authentication. Collectors must verify source, service identity, and platform-supplied metadata.

## 12. Testing and Acceptance Criteria

### 12.1. Data Matrix

| Input Data | Expected Check |
|---|---|
| `Authorization` header | Does not appear in logs |
| Cookie/session token | Does not appear; use only non-reusable reference if needed |
| Password/reset token | Completely removed |
| Email/phone | Omitted or pseudonymized/masked per policy |
| Query containing token | Route template logged; secret parameter stripped |
| Body with nested secret | Schema allowlist omits sensitive fields |
| Exception containing URL/path | Redacted message; raw diagnostics only in restricted sink |
| `stdout`/`stderr` with credentials | Redaction and size limit before logging |
| User text with CR/LF | Does not forge log events |
| ANSI/terminal escape | Does not control terminal viewer |
| Unicode separator/control | Handled per field policy |
| Deeply nested object/large array | Bounded by depth and element count |

### 12.2. Format and Sink Testing

- Re-parse JSON logs to verify valid events.
- Send text with newlines and delimiters, confirming only one event is produced.
- Verify dashboards render logs as text rather than HTML.
- Verify terminals do not execute ANSI escapes from input.
- Verify CSV exports do not generate unintended formulas.
- Verify collectors do not split or merge events improperly.
- Verify truncation preserves valid encoding and sets an indicator flag.
- Verify non-schema fields are rejected or stripped.
- Verify the log pipeline does not inject raw headers/bodies automatically.

### 12.3. Secret Leakage Testing

Create fixtures containing synthetic values for passwords, tokens, cookies, API keys, emails, and payment information. Run them through all error paths:

- Authentication failure.
- Authorization denial.
- Validation error.
- Database or HTTP client exceptions.
- Upload/parser failure.
- Process timeout and `stderr`.
- Retry, circuit breaker, and fallback.
- Proxy, APM, and tracing middleware.

Then search for the fixture markers in the log collector and exports. Do not use real secrets in tests. Every leakage bug must have a regression test at the exact logger or middleware producing the event.

### 12.4. Acceptance Criteria

Ready for release when:

- Event schemas and field allowlists are defined.
- No raw credentials, tokens, cookies, passwords, or private keys are logged.
- Personal data is logged only with a clear purpose and policy.
- Redaction/pseudonymization occurs before events leave the application.
- Structured loggers use a standard serializer.
- Control characters and newlines cannot forge events.
- Fields have length, size, and cardinality limits.
- Exceptions, request bodies, and process output have dedicated policies.
- Dashboards, terminals, and CSV exports encode per sink.
- Access control, retention, transport, and auditing for the log platform are configured.
- Tests cover all error paths and logging middleware.

## 13. Common Mistakes

- **Logging the entire request:** can store passwords, tokens, cookies, and PII.
- **Logging whole objects:** new sensitive fields can automatically appear when schemas change.
- **Masking only in the dashboard:** raw secrets still remain in storage and exports.
- **Assuming the JSON serializer redacts automatically:** a serializer only formats data; it does not classify secrets.
- **Concatenating input into log lines:** newlines and delimiters can forge events.
- **Removing only CR/LF:** tabs, escapes, and Unicode controls can still cause confusion.
- **Using a generic regex to find secrets:** nested fields or differing names can be missed.
- **Hashing identifiers without a key:** low-entropy values can be brute-forced via dictionary.
- **Logging raw exceptions:** messages can contain queries, paths, tokens, or input.
- **Logging unbounded `stdout`/`stderr`:** can expose data and exhaust the log pipeline.
- **Encoding once for all sinks:** JSON, HTML, terminal, and CSV have different rules.
- **HTML-encoding before storing logs:** can cause double-encoding when displayed or exported elsewhere.
- **Arbitrary string slicing:** can break UTF-8 or event structure.
- **Using identifiers as metric labels:** creates high cardinality and increases costs.
- **Treating diagnostic logs as audit records:** lacks appropriate schema, integrity, or retention guarantees.
- **Ignoring proxies/APMs:** external middleware may log raw headers or bodies.
- **Not controlling retention and exports:** logs can persist long-term and spread across multiple systems.

## 14. Review Checklist

Before releasing or changing logging, verify:

- [ ] The purpose of each event and schema field is defined.
- [ ] Only necessary fields are logged per allowlist; entire requests or objects are not serialized.
- [ ] Passwords, tokens, cookies, API keys, private keys, and credentials are stripped.
- [ ] PII is omitted, masked, or pseudonymized per approved policy.
- [ ] Redaction occurs before the logger/queue/collector, not only in the dashboard.
- [ ] Pseudonymous IDs use HMAC with a dedicated key when correlation is needed; unkeyed hashes are not used for low-entropy identifiers.
- [ ] CR, LF, tabs, control characters, and Unicode separators are handled according to format.
- [ ] Structured logging uses a standard serializer without manual JSON string building.
- [ ] Text logs have specified quoting/escaping and framing.
- [ ] Field lengths, event sizes, nesting depth, and cardinality are bounded.
- [ ] Headers, queries, cookies, bodies, exceptions, and process output have dedicated policies.
- [ ] `stdout`/`stderr` and external service errors are redacted, bounded, and encoded.
- [ ] Dashboards render logs as text; terminals and CSVs have dedicated policies.
- [ ] Log transport is authenticated and encrypted; collectors enforce access control.
- [ ] Retention, backups, replicas, exports, and deletion have a clear lifecycle.
- [ ] Security/audit events are distinguished from diagnostic logs.
- [ ] Tests cover log injection, secret leakage, malformed Unicode, and all error paths.
- [ ] Proxies, WAFs, APMs, tracing, and framework middleware do not log raw data outside policy.

Sanitizing data before logging starts with deciding not to log what is unnecessary. Next, redaction or pseudonymization protects sensitive data; validation and limits control structure; serializers and encoding protect each log format and sink. Use schema-defined events and field allowlists, avoid concatenating input into log lines, control both exceptions and automatic middleware, and test from the application through to the collector and dashboard. That way, logs remain useful for operations and investigation without becoming a secret store or an event-forging channel.
