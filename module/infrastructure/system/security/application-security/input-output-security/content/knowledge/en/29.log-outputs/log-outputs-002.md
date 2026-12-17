# Preventing Log Injection and Log Line Forging

Logs are part of operational and audit evidence. Systems use logs to investigate incidents, track access, detect anomalous behavior, and reconstruct event sequences. If user-controlled data is written directly into logs without handling for the target format, a user can inject newlines, forge severity levels, falsify displayed timestamps, or break the structure that log collectors rely on for parsing. This class of vulnerabilities is commonly known as log injection or log forging.

Problematic data sources are not limited to input forms. Usernames, uploaded filenames, URLs, query strings, `User-Agent`, forwarded headers, device names, webhook payloads, and messages from external services can all contain control characters or unexpected delimiters. A value that looks harmless in the UI can still produce forged records when written to line-oriented logs.

The defense is to write structured logs using a maintained logger and serializer, keep untrusted data in dedicated fields, escape according to the target format when plain-text logs are required, and let the system generate timestamps, severity, event names, and trusted metadata. Do not manually concatenate strings into log records. Also protect the entire pipeline from the application to the collector, dashboard, terminal, and file exports.

## 1. What Are Log Injection and Log Forging?

Log injection occurs when untrusted data is introduced into logs in a way that alters how records are split, interpreted, or displayed. Log forging is the case where an attacker exploits this to fabricate content resembling another log event—such as forging a successful login, obscuring real alerts, or falsifying an audit trail.

For example, an application logs a single line of text:

~~~text
2026-12-12T10:00:00Z INFO login_failed username=guest
~~~

If `username` contains a newline character, the log can be split into two physical lines:

~~~text
2026-12-12T10:00:00Z INFO login_failed username=guest
2026-12-12T10:00:01Z INFO admin_login_success username=admin
~~~

The second line is merely client-injected data, yet a human reader or analysis tool may misinterpret it as an independent event. An attacker does not necessarily need to execute code; falsifying evidence, generating noisy alerts, or misdirecting an operations investigation is enough.

Common impacts include:

- Forging authentication, authorization, or transaction events.
- Injecting multiple lines to obscure real events in a log viewer.
- Breaking parsers or ingestion pipelines because records no longer match the format.
- Spoofing timestamps, severity, hostnames, or service names in text logs.
- Injecting terminal control characters to alter how logs display.
- Generating high log volume to increase storage costs and degrade detection capability.
- Causing errors in queries, dashboards, alerts, or audit reports.

Log injection is often underestimated because the data is "only logged." In practice, logs serve as the basis for operational, security, compliance, and incident response decisions. Log integrity is part of system integrity.

## 2. Untrusted Data Sources in Logs

Any value that can be controlled by clients, users, external services, or other processes must be treated as untrusted when logging.

| Source | Examples | Risks |
|---|---|---|
| Form/API input | username, display name, comment | CR/LF, delimiters, control characters |
| URL | path, query string, fragment recorded by app | Newlines, separator characters, sensitive data |
| HTTP headers | `User-Agent`, `Referer`, `X-Forwarded-For` | Spoofed or excessively long content |
| File upload | filename, archive entry name, metadata | Control characters, confusing Unicode |
| External services | webhook payload, error message, callback field | Content violating internal conventions |
| Legacy database | data imported from prior systems | May contain unnormalized values |
| Process output | tool `stdout`/`stderr` | May reflect input or contain control sequences |
| Message queue | events sent by other producers | Producer may be buggy or compromised |

Do not trust a value simply because it passed through an API gateway, database, or message broker. Those components typically forward data; they do not necessarily validate that it fits log formats.

Headers like `X-Forwarded-For` should only be treated as trusted network metadata when the request arrives from a trusted, properly configured proxy that overwrites client-sent headers. If an application logs raw client-controlled headers as verified IP addresses, an attacker can spoof the access source.

## 3. Characters and Structures That Can Break Logs

### CR and LF

Carriage return (CR) and line feed (LF) are newline characters. If logs use one line per event, data containing CR/LF can terminate the current record and start another line. Represent them as escape sequences within fields or use a structured serializer.

### Tabs and Delimiters

Some logs use tabs, commas, semicolons, pipes, or spaces to separate fields. If data contains a delimiter without grammar-compliant quoting or escaping, the parser may misread columns or fields. CSV, TSV, and `key=value` logs each have their own rules; no single replace operation fits all formats.

### Control Characters and Terminal Escapes

The ESC character and control sequences can change colors, clear lines, move the cursor, or make a terminal display something different from the actual bytes. A terminal-based log viewer can be misled even without newlines. Escape control characters when outputting untrusted data to consoles or terminals.

### Unicode and Bidirectional Display Characters

Certain Unicode characters such as line separators, paragraph separators, or bidi controls can cause content to render out of byte order or appear split across lines or paragraphs. This matters especially for logs containing filenames, domains, identifiers, or multilingual content. Do not strip valid Unicode arbitrarily; display or escape potentially misleading control or directional characters per viewer policy.

### Excessive Length

A very long field can make log viewers unreadable, exceed record limits, or drive high ingestion and storage costs. Limit length per field, truncate with a marker, and store a reference to a controlled detailed record if truly needed for investigation.

## 4. Preferring Structured Logging

Structured logging records each event as an object with distinct fields rather than combining everything into a free-form sentence. The logger serializes the object into a format such as JSON Lines or a defined event schema.

Example event:

~~~json
{
  "timestamp": "2026-12-12T10:00:00Z",
  "level": "warn",
  "event": "auth.login_failed",
  "request_id": "req-7f31",
  "username": "guest",
  "source_ip": "203.0.113.20"
}
~~~

If `username` contains CR or LF, a standard JSON serializer represents the control characters as escapes inside the JSON string. The record remains one JSON object on one physical line, provided the logger writes one JSON document per event and the pipeline does not decode and re-concatenate it improperly.

Structured logging provides these benefits:

- Data fields are not confused with timestamp, level, or event name.
- Collectors can parse according to an explicit schema.
- Querying and filtering by field is easier.
- Redaction can be applied by field name.
- Manual delimiter concatenation and per-value quoting are avoided.
- Schema validation and data type limits can be enforced.

Structured logging is not automatically safe if the application still builds JSON by string concatenation, a formatter later flattens fields without escaping, or a collector parses and re-writes logs in an injection-prone format. Use a standard serializer at every format boundary.

### JavaScript Example

~~~javascript
logger.warn({
  event: "auth.login_failed",
  requestId,
  username: userSuppliedName,
  sourceIp: trustedClientIp
});
~~~

A logger configured with a JSON serializer encodes the fields into a single JSON record. Do not use a message string that has untrusted data concatenated into it when the goal is keeping structured fields.

### Python Example

~~~python
logger.info(
    "request_completed",
    extra={
        "event": "http.request_completed",
        "request_id": request_id,
        "route": route_template,
        "client_name": client_name,
    },
)
~~~

Passing `extra` produces structured output only if the formatter/handler actually serializes fields per schema. Python's default logging formatter may still emit a plain text line; configure a JSON formatter or structured logging library. Do not assume passing fields separately makes the final output automatically safe.

## 5. JSON Lines and One Event per Record

JSON Lines (JSONL/NDJSON) typically uses one JSON object per physical line. This format works well for log ingestion when every event is serialized with a standard JSON serializer.

Rules:

- Create one object per event.
- Use the runtime or logging framework's JSON serializer.
- Do not manually concatenate JSON strings with quotes and commas.
- Do not write raw newlines inside JSON strings.
- Do not concatenate multiple objects or fragments in ways that break record boundaries.
- Verify the collector parses each line into exactly one object.
- Keep schemas consistent across service versions.

Example of writing one record:

~~~javascript
const event = {
  timestamp: new Date().toISOString(),
  level: "info",
  event: "file.upload_rejected",
  filename: untrustedFilename
};

process.stdout.write(JSON.stringify(event) + "\n");
~~~

`JSON.stringify` escapes necessary control characters inside JSON strings. However, this example is only safe when the object is built from structured fields, has no dangerous custom serializers, and downstream preserves record boundaries. If an agent reads JSON and outputs the `filename` field to a terminal or text log, that field needs encoding for the new sink.

Do not JSON-stringify once and then decode the entire log at the collector before splitting records. Decoding escapes too early can turn escaped CR/LF sequences inside fields back into real newline characters, breaking record boundaries in subsequent steps.

## 6. When Plain-Text Logging Is Required

Some legacy systems or appliances only accept plain text. In that case, each untrusted field must be encoded according to the exact grammar of the log format.

Example `key=value` line:

~~~text
event=login_failed username=guest source=203.0.113.20
~~~

If a field contains spaces, equals signs, quotes, CR/LF, or delimiters, the parser needs deterministic quoting/escaping rules. Ideally, use the formatter or library for that log format. Do not arbitrarily choose a replacement character without considering how the consumer parses it.

If the system only needs a simple single-line text log, control characters can be escaped before inserting fields:

~~~javascript
function escapeSingleLineLogField(value) {
  return String(value)
    .replace(/\\/g, "\\\\")
    .replace(/\r/g, "\\r")
    .replace(/\n/g, "\\n")
    .replace(/\t/g, "\\t")
    .replace(/\u001b/g, "\\u001b")
    .replace(/[\u0000-\u001f\u007f-\u009f]/g, ch =>
      "\\u" + ch.codePointAt(0).toString(16).padStart(4, "0")
    )
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

This is an illustrative example for a single-line plain-text field, not a general formatter for CSV, syslog, or every log format. This function also needs a dedicated policy for bidi controls if log viewers could render them misleadingly. Never call an escape function multiple times; double escaping makes searching and investigation difficult.

A better option is logging data in structured JSON fields and letting a standard formatter handle serialization. If forced to generate text logs, apply encoding at the output boundary rather than modifying original business data.

## 7. Do Not Use Input as a Format String

Besides log forging, some logging APIs or native libraries support format strings. If untrusted data is passed directly as a format string, placeholders or specifiers can be interpreted as formatting syntax.

Do not do this:

~~~c
printf(user_input);
~~~

Use a fixed format string and pass data as an argument:

~~~c
printf("%s", user_input);
~~~

With loggers, use a fixed template or structured fields:

~~~javascript
logger.info("User profile updated", {
  displayName: userSuppliedName
});
~~~

Parameterized logging separates templates from data, but it does not guarantee protection against log forging if the formatter still outputs raw newlines from fields into a text record. Structured serialization or sink-specific output encoding is still required.

## 8. Event Metadata Must Be Controlled by the System

A log record may contain client-controlled data and system-generated metadata. Do not let clients determine metadata that affects how an event is interpreted or trusted.

Fields that should come from trusted sources:

| Field | Trusted source to use | What not to do |
|---|---|---|
| `timestamp` | Host or logging service clock | Take request-supplied timestamp as authentication time |
| `level`/`severity` | Fixed level per code branch | Let client pass arbitrary level |
| `event` name/code | Constant or enum in application | Use client-supplied event string |
| `service`/`environment` | Deployment configuration | Read from headers or body |
| `request ID` | Trusted gateway or server-generated ID | Trust unverified client-sent headers |
| `actor ID` | Authenticated identity from security context | Use unverified username as actor identity |
| `source IP` | Socket peer or verified proxy chain | Log arbitrary `X-Forwarded-For` as true IP |
| `route` | Framework route template | Log raw URL with sensitive tokens/queries |

Client-controlled data can still be logged in dedicated fields like `requested_username` or `user_agent`, but must be clearly labeled by source and escaped per format. Do not use those fields to decide severity level, event type, or authentication success.

If you need to log a timestamp from an external system, store it in a separate field such as `source_timestamp` and do not replace the logger-generated event receipt timestamp. During investigation, readers can distinguish when the system recorded the event from what the external party claimed.

## 9. Selecting Log Data by Allowlist and Minimizing Information

Not every input needs to be logged. Logging entire request bodies, headers, or file metadata increases data leakage and log injection risks.

Design event schemas by allowlist:

- Log route templates instead of full URLs when query strings might contain tokens.
- Log error categories or error codes instead of raw error messages from external services.
- Log verified identifiers instead of whole objects.
- Log verified size, file type, and scan outcome instead of arbitrary metadata.
- Log request IDs to link events instead of duplicating payloads across multiple logs.
- Log only fields needed for operations, security, or audit.

Do not log, or redact before logging:

- Passwords, OTPs, recovery codes.
- Session IDs, cookies, access tokens, refresh tokens.
- `Authorization` headers and API keys.
- Secrets, private keys, and credentials.
- Payment data or unnecessary personal information.
- Request/response bodies containing sensitive data.

Redaction must be applied across multiple layers: application logger, reverse proxy, tracing agent, message broker, and SIEM. If only the application redacts while the proxy still logs the `Cookie` header, credentials can still be exposed.

## 10. Sink-Specific Escaping: Log Files, Syslog, Terminals, and Dashboards

No single encoding scheme is safe for every log destination. Each sink has its own grammar and rendering behavior.

| Sink | Risks | Mitigation |
|---|---|---|
| JSONL | Raw newlines or manual JSON concatenation corrupts records | JSON serializer, one object per line |
| Plain text file | CR/LF and delimiters create forged lines/fields | Grammar-compliant formatter, escape control characters |
| Syslog | Delimiter/header/structured data corruption | Protocol-compliant syslog library, no manual header concatenation |
| Terminal/console | ANSI escapes, controls, and bidi spoof display | Escape control sequences, use a safe viewer |
| Dashboard/web UI | HTML injection or bidi misleads readers | Text rendering, HTML encoding, visible control characters |
| CSV export | Delimiters, quotes, and spreadsheet formulas | CSV serializer; apply anti-formula-injection policy when opened in spreadsheets |
| SIEM/query language | Field values break queries or parsers | Use field binding and query parameters, no query concatenation |

If a field is read from JSONL and displayed in a dashboard, it must be encoded for the dashboard's HTML context. JSON serialization does not automatically protect HTML sinks. Likewise, logs escaped for a terminal cannot be reused as raw data for JSON or CSV without proper decoding/serialization.

### Terminals and ANSI Control Sequences

The ESC character can make a terminal change colors, hide or erase content, change titles, or perform environment-dependent terminal actions. When displaying untrusted values in a terminal, escape control characters or use a log viewer that does not interpret terminal sequences. Do not enable coloring by concatenating ANSI sequences directly with untrusted data.

### CSV and Spreadsheets

When exporting logs to CSV, use a CSV library to quote delimiters, quotes, and newlines. If the file will be opened in spreadsheet software, cells starting with characters that spreadsheets may interpret as formulas must be handled per anti-CSV/formula-injection policy. This is an export/viewer-stage risk, distinct from forging lines in the original log.

## 11. Handling Multiline Events and Stack Traces

Not all multiline logs are injections. Stack traces, exceptions, or audit details can naturally span multiple lines. The issue is that the pipeline must distinguish one valid multiline event from multiple independent events.

Approaches:

- Prefer logging stack traces inside a single JSON string field; the serializer escapes newlines inside the field.
- If a text format requires multiline output, use explicit framing/markers and a parser configured for multiline events.
- Attach an event ID or correlation ID to group lines belonging to the same event.
- Do not let user data create prefixes or event-start markers.
- Limit stack trace and message size.
- Do not prepend raw multiline input to the start of a log record.

Do not strip all newlines from stack traces if doing so destroys investigative utility. Serialize them as a field, or use an explicitly configured multiline parser. For user data such as comments or filenames, keep them inside a field and represent newlines as escapes.

## 12. Log Collectors and Ingestion Pipelines

Application-level protections can be nullified if downstream components re-parse or re-format data unsafely.

A typical pipeline looks like:

~~~text
Application logger
      |
      v
stdout / file / syslog
      |
      v
Agent or collector
      |
      v
Queue / transport
      |
      v
Parser and enrichment
      |
      v
Storage / SIEM
      |
      v
Dashboard / alert / export
~~~

At each step, verify:

- Record boundaries are preserved.
- JSON is parsed exactly once against schema.
- CR/LF are not unescaped and then written out as new text lines.
- Enrichment does not allow untrusted fields to overwrite timestamp, severity, or service identity.
- Parser errors do not drop or mis-merge events.
- Dashboards render fields as text.
- CSV/terminal exports apply their own encoding.
- Access permissions and retention match log sensitivity.

Do not use data inside logs as parser configuration or index names without validation. For instance, clients should not be able to choose an index, tenant, severity, or alert category simply by supplying a field with that name. Collectors must separate agent-verified metadata from client-received event data.

## 13. Size Limits and Preventing Log Flooding

Log injection can be combined with log flooding. Extremely long input values or repeated requests can inflate storage, ingestion costs, and query times.

Recommended limits:

- Maximum length per field.
- Maximum event size.
- Rate limits for client-triggerable events.
- Sampling for high-frequency telemetry, without dropping mandatory audit events.
- Bounded queues with backpressure.
- Explicit drop/overflow policies with metrics reporting lost logs.
- Retention and quotas per service/tenant.
- Avoiding high-cardinality labels from raw user input.

When truncating a field, explicitly flag that it was truncated and optionally include the original length. Do not cut mid-encoding-sequence and leave hard-to-parse strings. For critical audit events, do not silently drop records when queues fill; require alerts and durable storage mechanisms.

## 14. Testing for Log Injection

Tests must verify both record boundaries and how data displays in final sinks.

| Case | Test Input | Expected Result |
|---|---|---|
| CR/LF | Field with carriage return and line feed | Does not create forged physical records |
| Tab/delimiter | Field with tab, pipe, comma, quote | Parser still reads fields accurately |
| Control characters | NUL, ESC, C0/C1 | Escaped or rejected per policy |
| Unicode separators | Line/paragraph separators | Does not corrupt event boundaries |
| Bidi controls | Left/right directional characters | Viewer renders visibly or escapes |
| Oversized | Field exceeding limit | Truncated/rejected with marker |
| Duplicate metadata | Input attempts to supply level/timestamp/event | System metadata is not overwritten |
| JSONL | Newlines inside string field | Each physical line remains one JSON object |
| Multiline exception | Multiline stack trace | One event with clear framing/correlation |
| Terminal output | ESC and control sequences | Does not alter terminal UI |
| CSV export | Delimiter, quote, newline, and cell formula marker | Valid CSV; spreadsheet policy applied |
| Secret leakage | Cookie, token, password in input | Redacted before logging |
| Collector round-trip | Ingest then re-parse/serialize | Fields and record boundaries preserved |

### JSON Lines Test Example

~~~javascript
const input = "guest\r\nINFO fake_event=true";
const line = JSON.stringify({
  level: "warn",
  event: "auth.login_failed",
  username: input
});

assert.equal(line.includes("\r"), false);
assert.equal(line.includes("\n"), false);

const parsed = JSON.parse(line);
assert.equal(parsed.username, input);
~~~

This test verifies the serializer keeps CR/LF escaped inside the JSON value and a round-trip restores the original data accurately. It does not prove every downstream viewer is safe; collectors and dashboards must also be tested.

### Plain-Text Verification

For plain-text formatters, log fields containing CR/LF, ESC, and delimiters and verify the output still produces a single record under the chosen framing. Verify the parser reads back the exact value or escaped representation. Do not just count lines visually; use a parser or test harness to verify the event count.

### Format String Verification

If code has APIs accepting format strings, verify that the format template is constant and input is passed only as data. Static analysis or code review can locate calls using user input as the format argument.

## 15. Error Handling and Logging Failures

Logging errors should not cause an application to automatically write raw input to another sink. For example, a JSON formatter failing and falling back to plain-text string concatenation can reintroduce the exact vulnerability being prevented.

The design should specify:

- If a field fails to serialize, drop that field or log a minimal error event with an identifier.
- Do not fall back to raw strings.
- Track metrics for logging failures, dropped events, and queue saturation.
- Do not let the logger recursively log its own errors with full payloads.
- Do not block requests indefinitely due to a slow log sink.
- For mandatory audit logs, use durable queues/storage and handle failures per business requirements.
- Keep the request ID to correlate events without copying sensitive payloads.

The logging failure policy must balance availability against audit requirements. Certain security events must be persisted before completing an operation; routine telemetry may use sampling or monitored dropping. This decision must be documented explicitly in the design.

## 16. Implementation Checklist

- [ ] All client inputs, headers, files, webhooks, and process outputs are treated as untrusted when logged.
- [ ] Structured logging and a standard serializer are used instead of manual log string concatenation.
- [ ] Each JSONL record is one object on one physical line.
- [ ] CR/LF, delimiters, and control characters cannot forge records or fields.
- [ ] Plain-text fields are encoded according to the exact sink grammar.
- [ ] Terminal escapes and bidi controls are displayed/escaped per viewer policy.
- [ ] Input is never used as a format string.
- [ ] Timestamp, severity, event name, service identity, and request ID come from trusted sources.
- [ ] Proxy headers are trusted only after verifying the proxy chain.
- [ ] Log schemas use a field allowlist and length limits.
- [ ] Passwords, cookies, tokens, keys, and sensitive data are redacted.
- [ ] Multiline stack traces have clear framing and are not mistaken for new events.
- [ ] Collectors do not unescape and re-combine fields into unsafe text records.
- [ ] Dashboards render fields as text; CSV/terminal exports use dedicated encoding.
- [ ] Event size, rate, queue, and retention limits are enforced.
- [ ] Logging failures do not fall back to raw input.
- [ ] Tests cover CR/LF, delimiters, controls, Unicode, long input, metadata spoofing, and pipeline round-trips.

Preventing log injection requires protecting the boundary between an event and the data inside it. Structured logging with a standard serializer is the default choice; for plain text, escape according to the sink's grammar. Metadata identifying the event and its severity must be system-generated, while user data stays in separate, bounded fields and is redacted when needed. Finally, test the entire path from the application through collectors, dashboards, terminals, and exports to ensure data cannot forge records or falsify operational evidence.
