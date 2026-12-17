# Protecting Logs from Attacker-Controlled Data

This lesson falls within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, in the **Monitoring and Auditing** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls prevent injection, XSS, unsafe file handling, and data leaks through logs, APIs, and shells.

Logs routinely record requests, errors, user actions, and processing outcomes. Many fields can be controlled directly or indirectly by an attacker: usernames, filenames, URLs, query parameters, headers, User-Agent, uploaded data, message contents, and exceptions embedding input. If an application logs these values as free-form strings, attackers can forge log lines, corrupt record structures, break dashboards, obscure audit trails, or introduce active code into log viewers.

The protective principle is to **treat all data originating from requests, files, integrations, or exceptions as untrusted both when writing logs and when rendering logs**. Prefer structured logging with fixed schemas and keys; serialize using standard loggers; bound and redact values; handle control characters according to the log format; and re-encode for the target log viewer context. Never log raw payloads, secrets, or entire exceptions just to retain extra detail.

## 1. Log Injection and Log Forging

Log injection occurs when untrusted data is written into logs in a way that alters the meaning or structure of a record. Log forging is when an attacker injects content causing human readers or analytical tools to believe a different event occurred.

For example, an application logs the request path by string concatenation:

~~~js
// Unsafe: path may contain CR/LF or forged content.
logger.info("Request path: " + req.url);
~~~

If the input value contains newline characters, a single event can split across multiple lines, making the continuation look like a brand-new event. In line-delimited log systems, an attacker can spoof timestamps, severities, actors, or error messages. In log parsers, delimiter characters can corrupt columns or fields.

Commonly abused inputs:

- URLs, paths, query strings, fragments, and redirect targets.
- Usernames, display names, emails, or user-supplied IDs.
- Headers such as User-Agent, Referer, X-Forwarded-For, or integration headers.
- Uploaded filenames, archive entries, object keys, and document metadata.
- Form contents, comments, chats, webhooks, or message queue payloads.
- Exception messages embedding user input or database values.
- Data returned by third-party services.

Not every unusual input is an attack. The goal of log controls is to ensure inputs cannot break structure, forge events, or leak data while retaining sufficient authorized details for investigation.

## 2. CR, LF, and Control Characters

Two critical characters for line-oriented logs are:

- CR (carriage return, U+000D): can return the cursor to the start of the line.
- LF (line feed, U+000A): typically starts a new line.

Combining CR/LF inside a value can create extra records or overwrite how lines appear on some terminals. Other control characters, tabs, NUL, escape sequences, and delimiters can also confuse parsers or interfaces.

Unicode also defines line separators such as U+0085, U+2028, and U+2029. Some systems, runtimes, or viewers treat them as line boundaries. Bidirectional control characters can cause text to render in a misleading visual order. Therefore, stripping only CR and LF may be insufficient across all formats and sinks.

Handling policies must match the log format:

- For JSON Lines, let the JSON serializer escape control characters inside string values; each event remains a single JSON object on one physical line.
- For syslog or key-value formats, use compliant encoders/formatters instead of manual string concatenation.
- For line-oriented plain text, represent control characters in visible escaped form such as `\\r`, `\\n`, `\\u2028`, or replace them with a defined symbol.
- For terminals, strip or escape ANSI/OSC escape sequences and control characters before displaying untrusted data.
- For permitted multi-line fields, store them in dedicated bounded fields with explicit serialization so they never spawn unintended new records.

Do not silently strip all non-ASCII characters. That can destroy evidence or break multilingual text. Maintain readable representations while preventing control characters from altering log structure.

## 3. Prefer Structured Logging Over String Concatenation

Structured logging stores events as distinct fields with fixed keys. The logger handles serializing values into the chosen format:

~~~js
logger.warn({
  event: "request.validation.failed",
  requestId: context.requestId,
  route: "profile.update",
  field: "displayName",
  reasonCode: "INVALID_LENGTH",
  inputLength: displayName.length
}, "Request rejected");
~~~

In this example, the event name, route, field, and reason code are application-defined constants. The input value is not copied verbatim into the event; only necessary metadata is logged. If an allowed value must be recorded, place it in its own field and let the serializer encode it properly.

Comparison:

| Logging Approach | Risk | Proper Practice |
|---|---|---|
| Concatenating userInput into log strings | CR/LF and delimiters can forge records | Structured events with separate fields |
| Using input as field names | Attackers can alter schemas or inject fake fields | Fixed keys in schema |
| Using input as log levels/event names | Corrupts classification or causes high cardinality | Code-selected severity and event names |
| Serializing entire requests/exceptions | Leaks tokens, passwords, SQL, or personal data | Allowlisted fields and reason codes |
| Hand-building JSON via strings | Quotes, backslashes, and control characters break JSON | Standard JSON serializer |

Structured logging does not automatically protect data. A JSON event with a `rawInput` field can still hold secrets; a dashboard can still render that value as HTML. Controls are required across event creation, transport, storage, querying, and display.

## 4. Never Let Input Control Event Structure

The log schema must be controlled by the application. Never let request data dictate:

- Event names, severities, or categories.
- Field names, nested object keys, or logger names.
- Format strings or templates executed by the logger.
- Log indices, partitions, tenants, or destinations without controlled mapping.
- Queries or filter expressions in the logging system.

Unsafe example:

~~~js
// Unsafe: both event name and field key come from input.
logger.log(req.body.level, {
  [req.body.fieldName]: req.body.value
});
~~~

The proper approach maps requests to predefined events:

~~~js
const eventByFailure = {
  invalid_type: "input.validation.invalid_type",
  too_large: "input.validation.too_large",
  unsupported_value: "input.validation.unsupported_value"
};

const eventName = eventByFailure[validationResult.code]
  ?? "input.validation.failed";

logger.warn({
  event: eventName,
  requestId: context.requestId,
  field: validationResult.knownField,
  outcome: "rejected"
});
~~~

`validationResult.code` and `knownField` must originate from internal schemas. Never pass client-supplied strings directly as keys or events. Bound enum values and cardinality so attackers cannot spawn millions of distinct event types.

## 5. Using Parameterized Logging APIs Correctly

Many loggers support message templates or placeholders. Use the library's structured/parameterized API instead of user-supplied format strings:

~~~js
// Fixed message template; value passed separately.
logger.info("Upload rejected for request {RequestId}", {
  RequestId: context.requestId
});
~~~

Do not do this:

~~~js
// Unsafe: input becomes the format/template.
logger.info(userSuppliedMessage);
~~~

For APIs like `logger.info(format, ...args)`, the format string must be a code-controlled constant. In C/C++ or printf-style APIs, never use untrusted data as the format string because format specifiers can distort argument interpretation. In .NET, Java, Node.js, or Python, verify the exact overload and logger behavior; identical method names do not guarantee identical serialization.

Passing arguments separately does not guarantee the logger escapes every control character for every output. Verify your active formatter—especially when writing to text files, consoles, syslog, JSON collectors, or web interfaces.

## 6. Redaction: Removing Secrets and Sensitive Data

Logs rarely need full raw values for investigation. Establish an allowlist of permitted fields and a denylist of sensitive fields to exclude. Fields to review:

- Passwords, password reset tokens, one-time codes, and authentication secrets.
- Cookies, Authorization headers, access tokens, refresh tokens, and API keys.
- Connection strings, private keys, signing secrets, and credentials.
- Payment details, health information, or personal data per policy.
- Request/response bodies that may hold user content or documents.
- Query parameters that may carry tokens or authentication details.

Field-based redaction example:

~~~js
function safeRequestAudit(req, context) {
  return {
    event: "http.request.completed",
    requestId: context.requestId,
    method: req.method,
    route: context.routeId,
    statusCode: context.statusCode,
    durationMs: context.durationMs,
    userRef: context.pseudonymousUserRef
  };
}

logger.info(safeRequestAudit(req, context));
~~~

This example avoids serializing `req.headers`, `req.cookies`, `req.body`, or `req` in full. Select only required fields and strip sensitive query strings. If logging IPs or user references is necessary, evaluate purpose, access control, and retention; pseudonymization does not automatically make data anonymous.

Redaction should occur before events leave the application. Collector and dashboard filtering layers can be added, yet secrets should never enter the pipeline under the assumption they will be masked at the final stage. Test redaction with synthetic markers across logs, traces, exports, and alerts.

## 7. Bounding Length and Cardinality

Attackers can send huge strings or generate vast numbers of distinct values to bloat log storage, indexing costs, and query load. Every field needs limits:

- Cap byte count or character count after encoding.
- Truncate explicitly with markers such as `truncated=true` and `originalLength` when length metadata is allowed.
- Never split mid-UTF-8 code point or corrupt JSON serialization.
- Cap field counts, array element counts, and object depth.
- Use enums or buckets for high-cardinality values.
- Rate limit repeated events and aggregate counts by reason code.

Never use raw URLs, raw user-agents, or arbitrary inputs as metric labels or tags. Metrics backends often bill or scale by label combinations; attackers can trigger cardinality explosion. Use normalized route templates, browser families, or reason codes.

Limits must not erase important indicators. For truncated values, record the truncation flag and original length when safe; do not secretly stash a raw copy “just in case”.

## 8. Canonicalization and Preserving Evidence

Inputs can represent the same content in multiple ways: percent-encoding, Unicode normalization, alternative line breaks, or escape sequences. If a system filters only one form, an attacker can slip an alternate representation past to the log viewer or parser.

Sound workflow:

1. Identify the source and format of the value.
2. Parse/canonicalize once according to protocol or application rules if comparison requires a canonical form.
3. Validate length, type, and value domain.
4. Record selected metadata; for values that must be logged, escape control characters per the log format.
5. Retain source context and validation outcomes if investigation requires it.

Do not repeatedly apply decoding or arbitrary Unicode normalization across all fields. Repeated decoding can turn benign data into control characters after validation has already passed. Parse strictly once per protocol, preserve raw evidence in a restricted forensic vault if legally required, and write a separate safe representation to routine logs.

Investigative logs need enough evidence to understand why an input was rejected without retaining the full payload. Record source, field, length, encoding, reason code, approved hash/HMAC, and a bounded escaped representation.

## 9. Escaping for Log Formats and Display Sinks

No single encoder fits every destination. Data traverses multiple layers:

~~~mermaid
flowchart LR
  A[Attacker-controlled input] --> B[Parse and validate]
  B --> C[Select safe audit fields]
  C --> D[Structured serializer]
  D --> E[Log transport and storage]
  E --> F[Log viewer / terminal / export]
  F --> G[Context-specific output encoding]
~~~

Each layer carries specific responsibilities:

| Sink | Control |
|---|---|
| JSON Lines file | JSON serializer escapes quotes, backslashes, and control characters |
| Syslog/key-value | Compliant formatter controlling delimiters and line breaks |
| Terminal/console | Escape control characters and ANSI/OSC sequences |
| HTML dashboard | Render via text nodes or HTML encoding; never use `innerHTML` |
| CSV export | Quote/escape per CSV rules; mitigate spreadsheet formula injection |
| SQL-based log search | Parameterized queries and access control; never concatenate filters from input |
| Alerts/email | Context-appropriate HTML/text template encoding and field limits |

Log viewer example:

~~~js
// Safe when the goal is displaying plain text.
messageCell.textContent = event.message;
sourceCell.textContent = event.source;
~~~

Do not do this:

~~~js
// Unsafe: log content is parsed as HTML.
messageCell.innerHTML = event.message;
~~~

Logs can contain XSS payloads deliberately sent earlier by an attacker. When an analyst opens the dashboard, an unsafe sink can turn logged data into stored XSS inside the monitoring system itself. Treat log pipelines and dashboards as applications handling untrusted data.

## 10. Protecting Terminals and Operational Tools

Logs are often inspected via terminals, SSH sessions, CI outputs, or support tools. Escape sequences can alter colors, move cursors, erase text, or craft deceptive links and displays. Some terminals support OSC sequences capable of interacting with the clipboard or opening URLs depending on configuration.

When displaying untrusted fields in a terminal:

- Escape or render visible representations of control characters rather than emitting raw control bytes.
- Disable or strip untrusted ANSI/OSC sequences.
- Cap line lengths and line counts.
- Never allow inputs to control log colors, severities, or trusted prefixes.
- Keep raw originals only in restricted storage when required for investigation under clear policy.

Do not confuse terminal colors with genuine event severity. Severity must be a field chosen by the logger and application, never color codes or prefixes dictated by input.

## 11. Exceptions and Stack Traces Can Contain Input

Exceptions from parsers, databases, filesystems, or HTTP clients sometimes embed raw input directly inside the message. For example, a parse error may quote a JSON snippet; a path error may include a filename; a SQL error may expose a query or parameter.

Do not dump raw exceptions into every log channel:

~~~js
// Can leak input data or internal details.
logger.error(error);
~~~

Instead, classify the error and select safe fields:

~~~js
logger.error({
  event: "upload.processing.failed",
  requestId: context.requestId,
  operation: "document.convert",
  errorClass: classifyError(error),
  errorCode: safeErrorCode(error),
  outcome: "failed"
}, "Upload processing failed");
~~~

`classifyError` and `safeErrorCode` must map to internal enums; never emit raw `error.message`, `error.stack`, `error.path`, or `error.query` without review. If stack traces are required for debugging, route them to a diagnostic system with restricted access, redaction, and shorter retention; never return them in public responses.

## 12. Logging Pipelines and Access Control

Logs pass through many components: application loggers, stdout, container runtimes, agents, message queues, collectors, indexers, object storage, SIEMs, and dashboards. Every hop can transform data, add metadata, or retain a copy.

Review the entire pipeline:

- Identify where logs are serialized and where they are re-parsed.
- Disable framework/driver debug logging if it dumps raw payloads or secrets.
- Ensure collectors do not split records erroneously on embedded newlines.
- Restrict read, search, export, and admin privileges on logs.
- Encrypt in transit and at rest per platform policy.
- Set retention and automated deletion; avoid indefinite log storage.
- Audit sensitive log queries and exports.
- Use server-generated correlation IDs to link events instead of copying payloads between services.

Not everyone operating an application needs read access to all production log content. Apply roles and environment/tenant partitioning where appropriate. Dashboard-level redaction does not erase raw records already persisted by the collector.

## 13. Rate Limiting and Preventing Log Flooding

An attacker can trigger thousands of error requests or send large payloads to spike log write rates. Log flooding drives up costs, fills disks, chokes collectors, and masks real incidents.

Countermeasures:

- Rate limit by endpoint, actor, or relevant signal.
- Deduplicate repeated events and aggregate counters over time windows.
- Cap event size and field counts.
- Use queues with quotas, backpressure, and controlled drop policies.
- Prioritize retaining high-value security signals; emit aggregate metrics for routine noise.
- Alert when drop rates, queue lag, disk usage, or event volumes cross thresholds.

Never silently drop all logs under load. Emit metrics tracking sampled/dropped events and ensure critical security events have dedicated delivery paths. Sampling must be designed per event class; for instance, never sample away permission changes or sensitive data access events.

## 14. Common Mistakes

| Mistake | Why Unsafe | Fix |
|---|---|---|
| Concatenating URLs or usernames into log lines | CR/LF can forge records | Structured logging and format-compliant serialization |
| Stripping only CR/LF | Misses control chars, Unicode separators, and escape sequences | Format- and sink-specific policies |
| Building JSON via string concatenation | Quotes/backslashes/control chars break structure | Standard JSON serializer |
| Using input as event names or keys | Attackers alter schemas and spike cardinality | Static keys and event names |
| Logging entire requests or exceptions | Leaks tokens, PII, SQL, and paths | Field allowlists, reason codes, and redaction |
| Assuming structured logging protects every viewer | Dashboards/terminals can still interpret active content | Encode at each sink |
| Rendering logs with `innerHTML` | Stored payloads become stored XSS | Use `textContent` or HTML encoding |
| Using raw inputs as metric labels | Cardinality explosion and high cost | Route templates, enums, and buckets |
| Logging without bounds | Attackers trigger log flooding or disk exhaustion | Field limits, rate limits, quotas, and aggregation |
| Redacting only in the UI | Secrets remain in collectors and exports | Exclude secrets at the source; inspect the full pipeline |

## 15. Testing Log Injection and Redaction

Tests must confirm untrusted data cannot forge records, break JSON, manipulate terminals, or execute inside dashboards. Use safe fixtures; never test against production logs.

Test matrix:

| Test Input | Expected Result |
|---|---|
| Strings containing CR/LF | No forged log records or extra schema-breaking lines created |
| Tabs, NUL, and control characters | Escaped/stripped per policy; parsers still succeed |
| U+0085, U+2028, U+2029 | Does not break target format record boundaries |
| ANSI/OSC escape sequences | Does not alter terminal state or cause unintended actions |
| Quotes, backslashes, and delimiters | JSON/key-value records still parse cleanly |
| Very long strings | Bounded/truncated with marker; no log flood |
| Client-supplied keys/event names | Cannot affect schema or severity |
| Synthetic password/token markers | Never appear in logs, traces, alerts, or exports |
| HTML/script markers in messages | Dashboard renders as plain text; no DOM nodes or script execution |
| URLs with sensitive queries | Queries/fragments redacted per policy |
| Exceptions containing input | Logs contain only selected error class/code |
| Repeated events | Rate limits/deduplication engage and drop/sample metrics emit |

After executing fixtures, inspect raw log files, post-collector events, dashboard queries, terminal outputs, and exports. Never stop at unit-testing the logger string; pipelines often re-parse and re-serialize downstream. Use synthetic markers like `TEST_TOKEN_DO_NOT_LOG` to verify redaction across every layer.

## 16. Review Checklist

- [ ] All fields originating from requests, files, integrations, or exceptions are treated as untrusted.
- [ ] Event names, severities, logger names, and field keys are strictly application-controlled.
- [ ] Structured logging uses a standard serializer; JSON or log lines are never hand-concatenated.
- [ ] CR/LF, Unicode line separators, and control characters are handled per target format.
- [ ] Terminal output strips or escapes untrusted ANSI and OSC sequences.
- [ ] Passwords, cookies, tokens, API keys, secrets, and raw request bodies are never logged.
- [ ] Exceptions are classified; full objects or raw messages are never serialized blindly.
- [ ] Fields enforce bounds on length, count, depth, and cardinality.
- [ ] Inputs are never used as arbitrary metric labels or partition keys.
- [ ] Log viewers render content as text and encode for HTML contexts.
- [ ] CSV, email, alerts, syslog, and other sinks apply dedicated encoding/formatting.
- [ ] Collectors, APMs, tracing, and debug loggers do not auto-collect out-of-policy data.
- [ ] Logs enforce appropriate access controls, encryption, retention, and export auditing.
- [ ] Rate limits, deduplication, quotas, backpressure, and log drop metrics are in place.
- [ ] Tests cover CR/LF, Unicode, control sequences, secret markers, and stored XSS in viewers.

## Conclusion

Protecting logs from attacker-controlled data requires preserving the boundary between data and event structure at every layer. Use structured logging with fixed keys, standard serializers, field allowlists, redaction, and size bounds; handle CR/LF, Unicode separators, and control sequences according to each log format. Never log raw requests, secrets, or uncontrolled exceptions. When displaying logs, encode for the specific HTML, terminal, CSV, or alert context because the log viewer itself processes untrusted data. Test the entire pipeline from logger to collector and dashboard to prevent log forging, log flooding, data leaks, and stored XSS.
