# Log injection: protecting record integrity and the log processing pipeline

## 1. What is log injection?

**Log injection** occurs when untrusted data enters a logging system and is interpreted as **log syntax or control information**, rather than merely as a value belonging to an application-defined event. The most common form is **log forging**: a sender introduces newline characters into a field that the application concatenates directly into text-based logs, creating the appearance of one or more independent events.

For example, a service intends to write one line:

```text
2026-11-30T08:00:00Z WARN login_failed user=alice
```

If `user` is taken from the request and concatenated unchecked into the log, a value containing carriage return and line feed (`CR`/`LF`) can cause monitoring systems, operators, or parsers to misinterpret the line count and event origin. This is a risk to **audit trail integrity**, even when the application does not execute code supplied by the sender.

In the **Log and CSV injection** chapter of the **Injection Prevention** module, log injection is a classic example of a data/syntax boundary. Similar to SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, the flaw arises when untrusted data gains the ability to influence a language or protocol **beyond its intended role as data**. However, log defense differs from SQL parameterization or HTML escaping: you must protect **record format, event schema, transport, and downstream log consumers**.

The concept is commonly associated with **CWE-117 – Improper Output Neutralization for Logs**. It should not be equated with every logging library vulnerability; a logger writing poorly controlled content and an older library executing unsafe lookups or code are two different classes of issues.

### Learning Objectives

After this lesson, readers can:

1. Identify untrusted input sources across HTTP, message queues, databases, and integrated systems.
2. Explain how `CR`, `LF`, control characters, or terminal escapes affect text logs.
3. Distinguish **log message**, **log event**, **log record boundary**, and **log viewer**.
4. Apply structured logging with fixed event names and properly serialized data fields.
5. Use loggers with placeholders without mistaking them for complete protection against log forging.
6. Design handling for legacy text logs that preserves data while encoding characters capable of altering structure.
7. Protect log collectors, dashboards, search, exports, and secondary processing pipelines.
8. Write unit/integration tests confirming that an input cannot forge a record or bypass correlation/authorization.

## 2. Threat model: from input to audit trail

Logs are usually written by the server, yet **part of the internal content** originates from users, devices, other services, or content the server has just processed.

Low-trust sources include:

- Usernames, emails, filenames, resource names, search parameters, and error descriptions from requests.
- HTTP methods, URL paths/queries, `User-Agent`, `Referer`, `X-Forwarded-For` headers, or client-declared IDs.
- Values in cookies, JSON bodies, XML payloads, CSV imports, queue messages, or webhooks.
- Error text from partner APIs, databases, or libraries; an error message may echo raw data from a request.
- Database fields previously entered by a user (**second-order log injection**).
- Worker output, command output, build logs, or LLM responses; do not trust content by default just because it comes from an internal service.

### Data boundaries and log structure

```mermaid
flowchart TD
    A["HTTP / DB / queue / external API"] --> B["Validation + authorization"]
    B --> C["Create event with fixed schema and name"]
    C --> D["Structured logger / serializer"]
    D --> E["Single JSON/structured event record"]
    E --> F["Collector and parser"]
    F --> G["Storage + access control"]
    G --> H["Dashboard / search / alert / CSV export"]
    A -.->|"Avoid direct concatenation into prefix/format/record boundary"| E
    H --> I["Escape or validate per final sink"]
```

What the application typically intends to record is:

```json
{
  "event": "login_failed",
  "result": "DENIED",
  "username": "alice",
  "request_id": "req-42"
}
```

In this case, `event` and `result` are decided by **server logic**. `username` may be user-supplied, but is treated strictly as a **field value**. Users must not be able to produce a record with event type `login_succeeded` or change `result` to `ALLOWED` simply by injecting log syntax into `username`.

**Principle:** logs reflect what the server actually observed or decided; never accept an "authenticated successfully" claim from user data and record it as an authoritative authentication outcome.

## 3. How log forging works via CR/LF

### 3.1. How one field turns into two lines

The following Java pattern is **unsafe** if the log backend outputs multiline text and does not neutralize control characters:

```java
// UNSAFE: rawUserName may contain newline characters.
logger.warn(
    "login_failed username=" + rawUserName +
    " source=web"
);
```

Suppose `rawUserName` is a string containing a name and a forged line:

```text
rawUserName (showing control characters for visibility):
alice\r\n2026-11-30T08:00:01Z INFO login_succeeded username=admin
```

If the logger and collector treat line breaks as record boundaries, the text log output may look like:

```text
2026-11-30T08:00:00Z WARN login_failed username=alice
2026-11-30T08:00:01Z INFO login_succeeded username=admin source=web
```

The second record is **not an actual successful login event**. It is merely user-submitted data, yet a human reader or downstream tool may interpret it as a legitimate event.

The example above uses synthetic data and benign messages with no side effects. There is no need to test against production accounts or real system logs to identify the design flaw.

### 3.2. Special characters to distinguish

| Character/group | Example representation | Potential impact |
| --- | --- | --- |
| Line feed | `\n` / U+000A | Splits records in one-event-per-line formats. |
| Carriage return | `\r` / U+000D | Returns to start of line; depending on terminal/viewer, may overwrite displayed text. |
| CRLF | `\r\n` | Common text line delimiter. |
| Tab | `\t` / U+0009 | Shifts columns in tab-delimited logs. |
| Null | `\0` / U+0000 | Causes discrepancies in some parsers/string-handling libraries. |
| Escape | U+001B | Starts certain terminal control sequences such as ANSI CSI. |
| Backspace | U+0008 | Can alter display output in terminals. |
| Unicode separators | U+0085, U+2028, U+2029 | Treated as line or paragraph breaks by some renderers/parsers. |
| Custom delimiters | `|`, `,`, `=`, `:` | Can create spurious columns/key-values if ad-hoc text formats do not escape properly. |
| Unicode bidi controls | Directional control code points | Can mislead viewers about visual ordering, depending on the viewer. |

Not every character is treated as a delimiter by every log backend. Policy must be based on the **format actually used by the collector/viewer**. With structured JSON, `\n` inside a string is escaped by the serializer; with syslog/text formats or custom TSV, the rules may differ.

### 3.3. Why log injection matters beyond "ugly logs"

A forged or misrendered record can:

1. Trigger false alerts or mask a real event during incident investigation.
2. Skew statistics for failed logins, HTTP 5xx responses, or denied access attempts.
3. Break correlation across user ID, request ID, IP, and event.
4. Alter automated system decisions if automation relies on text logs as an unverified data source.
5. Cause impact when logs are exported to HTML dashboards, terminals, spreadsheets, or search queries.
6. Complicate forensic analysis if original values are stripped or logs only store an unschematized text string.

**Scope limitation:** log injection does not automatically mean an attacker can delete immutable logs or alter server-signed events. Risk severity depends on the logging system, retention, access permissions, collector, and consuming applications.

## 4. Attack surface at each logging layer

### 4.1. Plain-text appenders

Many appenders use a pattern such as:

```text
%d{ISO8601} %-5level [%thread] %logger - %msg%n
```

If `%msg` contains line breaks, one **logical logging call** can span multiple **physical lines**. A collector configured as "one line per record" may split them into multiple events.

### 4.2. Ad-hoc key-value logs

```js
// UNSAFE: rawUserAgent may contain format delimiters.
const line =
  "event=request_received|user_agent=" + rawUserAgent +
  "|status=200";
```

If the downstream parser splits on `|` and `=`, a user can affect the inferred field count or values. Instead of inventing a string-delimited format, use a schema and a serializer that supports escaping.

### 4.3. JSON Lines and multiline collection

JSON Lines/NDJSON typically uses **one JSON object per line**. A compliant JSON serializer escapes CR, LF, and many control characters **inside string fields**, avoiding record boundary breaks. However:

- The collector must parse **one JSON object per line**, rather than using a regex to guess level/timestamp from a message.
- If the appender prepends a text prefix before the JSON, the parser configuration must account for that prefix, or the prefix should be removed to emit true JSON Lines.
- If the application concatenates JSON strings with `+` instead of using a serializer, quotes/backslashes/newlines can still corrupt the structure.
- Stack traces can be multiline in text formats; in JSON, serialize `stack_trace` as **a single field** if genuinely needed and already redacted.
- A collector with multiline heuristics enabled can mis-merge lines or let user data interfere with boundaries; verify the actual configuration.
- Before storage, a proxy/shipper or viewer may decode or reformat strings; test the entire pipeline.

### 4.4. Display and export sinks

Logs may be rendered in terminals, admin pages, SIEM dashboards, alert emails, PDF reports, or CSV files. At each stage, **the language and parser change**.

Data that is safe inside a JSON string is not automatically safe if a downstream program later:

- inserts the string directly into `innerHTML`;
- concatenates it into a URL for navigation;
- uses it inside a SQL/DSL query for log search;
- writes it into a CSV cell opened in a spreadsheet;
- passes it to the command line of an investigation tool.

This is **second-order injection**: the log stores the data and a second system interprets it under a new syntax. Defenses at the source and at the **final sink** each have distinct roles.

## 5. Primary strategy: structured logging with a clear schema

### 5.1. Fixed events, data in fields

Instead of building prose from raw data:

```text
"User " + username + " failed to login from " + clientIp
```

Emit an **event whose name is decided by the server**:

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "level": "WARN",
  "event": "authentication_failed",
  "actor_id": "usr_42",
  "client_ip": "192.0.2.10",
  "reason_code": "BAD_CREDENTIALS",
  "request_id": "req_123",
  "display_name": "alice"
}
```

Characteristics of this design:

- `timestamp` comes from the server clock or a trusted timestamp whose source is marked.
- `event`, `level`, and `reason_code` are selected from a **code-defined** set of states, not arbitrary user text fields.
- `actor_id` comes from the authenticated principal; if unauthenticated, record `anonymous` or nullable per schema, rather than accepting identity claims from the client.
- `client_ip` may come from the socket connection or headers through a trusted proxy chain; do not trust `X-Forwarded-For` unless proxy configuration verifies it.
- `display_name` is display data only; even if it contains control characters, it remains the **value of a single field**.
- `request_id` and correlation IDs should be generated/validated against an explicit format; do not let raw headers determine trusted metadata.

### 5.2. Security schema template for audit events

| Field | Trusted source | Policy |
| --- | --- | --- |
| `event_type` | Code constant/enum | Never read from request. |
| `outcome` | Server's actual decision | Never copy from client claims. |
| `time_utc` | Server clock | Standardized format; store additional trace metadata if needed. |
| `request_id` | Server-issued or strictly validated | ID free of delimiters/controls; length-bounded. |
| `principal_id` | Identity layer | Never use display name as a security key. |
| `tenant_id` | Authenticated context | Enforce authorization; do not accept from arbitrary text. |
| `source_ip` | Connection/trusted proxy | Distinguish client-declared from observed value. |
| `user_input_excerpt` | Untrusted data | Log only when needed; size-limited, serialized, redacted. |
| `error_code` | Application enum | Do not use raw exception text as the event label. |
| `schema_version` | Released code | Supports collectors and migrations. |

**Structured logging does not mean "all content is trustworthy."** It separates data fields from log structure, but size limits, access control, sensitive-data protection, schema validation, and accurate appender/collector configuration are still required.

### 5.3. Preserving raw content and safe representation

If you need to investigate a string containing newlines, **do not silently strip all newlines and destroy evidence**. A JSON serializer can preserve the exact logical value inside the string field while escaping it in the **on-disk representation**, for example:

```json
{"event":"input_rejected","field":"display_name","value":"alice\r\nFAKE EVENT"}
```

This is **one valid JSON line** with `\r` and `\n` escape sequences inside the JSON string; when parsed, the logical value still contains CR and LF. Dashboard viewers must display it as data without splitting it into new events.

If privacy rules prohibit storing raw input, store a **bounded excerpt** plus diagnostic metadata; do not treat logs as storage for full request bodies.

## 6. Java with SLF4J: parameterized logging and structured fields

### 6.1. Avoiding concatenation and user-controlled format strings

Java snippet:

```java
// AVOID: building a free-form message by concatenating raw input.
logger.warn("Login failed, username=" + rawUsername);
```

Switch to a **fixed** message template:

```java
logger.warn(
    "Authentication failed for username={}",
    rawUsername
);
```

This separates the **message template** from the **argument** at the API level, reducing arbitrary formatting bugs and making structured field handling easier. However, it is **not enough to stop log forging** if a text-formatted appender still prints raw newlines from the argument into `%msg`.

**Two separate decisions are required:**

1. **Fixed message template/structured API:** prevent raw input from dictating message construction.
2. **Safe output layout/encoder:** ensure field values are escaped/serialized before reaching the collector or viewer.

### 6.2. SLF4J 2.x fluent API

When a project uses SLF4J 2.x, the `addKeyValue` API can attach separate fields:

```java
// Assumes the project uses SLF4J 2.x.
logger.atWarn()
    .addKeyValue("event_type", "authentication_failed")
    .addKeyValue("reason_code", "BAD_CREDENTIALS")
    .addKeyValue("request_id", validatedRequestId)
    .addKeyValue("username", rawUsername)
    .log("Authentication attempt denied");
```

**Verification point:** `addKeyValue` does not by itself guarantee JSON-safe output. The actual appender/layout must be configured to serialize fields into a **compliant structured event**, such as a JSON encoder maintained for your logging stack version. If the layout prints fields using a custom text format, CR/LF from `rawUsername` can still appear verbatim.

You must also ensure `validatedRequestId` is an application-controlled ID; do not turn a client header into a trusted correlation ID merely because it was passed to `addKeyValue`.

### 6.3. Java demo: a JSON object from event data

Example using Jackson (declared separately in the project):

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

public final class AuditEventJson {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String failedLogin(
            String validatedRequestId,
            String rawUsername
    ) throws JsonProcessingException {
        if (validatedRequestId == null ||
            !validatedRequestId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid request ID");
        }

        // The application should enforce character/length limits before logging.
        String displayValue = rawUsername == null ? "" : rawUsername;

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("time_utc", Instant.now().toString());
        event.put("event_type", "authentication_failed");
        event.put("outcome", "DENIED");
        event.put("request_id", validatedRequestId);
        event.put("username", displayValue);

        return MAPPER.writeValueAsString(event);
    }
}
```

`ObjectMapper.writeValueAsString` serializes quotes, backslashes, and control characters according to JSON rules rather than **concatenating fields into an ad-hoc log string**. For input containing `\r\n`, the JSON string output contains escape sequences, with no physical line breaks produced by that value.

**Limitations of this example:**

- This method **only returns a JSON string**; it does not replace a **JSON appender** configuration in production. If written to a text log with a prefix or an unstructured appender, test the actual pipeline.
- Never append raw fields manually after JSON serialization.
- If senders are allowed to submit very long strings, enforce limits before serialization and logging; the demo lacks a quota for `rawUsername`.
- Failed login events must not record passwords, tokens, or sensitive credentials even when the serializer encodes them properly.
- `ObjectMapper` must be dependency-managed and configured consistently; JSON output does not automatically protect HTML dashboards or CSV exports.

## 7. Java: when single-line text logs are unavoidable

Not every system can migrate immediately to structured logging. For **legacy text line logs**, untrusted data must at a minimum be encoded so it **cannot alter line boundaries or terminal presentation**.

### 7.1. Control-character encoding helper for text fields

```java
public final class SafeLogText {
    private SafeLogText() {}

    public static String singleLine(
            String value,
            int maxCodePoints
    ) {
        if (value == null) return "(null)";
        if (maxCodePoints < 1 || maxCodePoints > 1024) {
            throw new IllegalArgumentException("Invalid limit");
        }

        StringBuilder out = new StringBuilder();
        int consumed = 0;

        for (int offset = 0; offset < value.length();) {
            if (consumed == maxCodePoints) {
                out.append("...(truncated)");
                break;
            }

            int cp = value.codePointAt(offset);
            offset += Character.charCount(cp);
            consumed++;

            switch (cp) {
                case '\r' -> out.append("\\r");
                case '\n' -> out.append("\\n");
                case '\t' -> out.append("\\t");
                case 0x1B -> out.append("\\u001B");
                case 0x2028 -> out.append("\\u2028");
                case 0x2029 -> out.append("\\u2029");
                default -> {
                    if (Character.isISOControl(cp)) {
                        out.append(String.format("\\u%04X", cp));
                    } else {
                        out.appendCodePoint(cp);
                    }
                }
            }
        }

        return out.toString();
    }
}
```

Usage with a **fixed message template**:

```java
logger.warn(
    "authentication_failed username={} request_id={}",
    SafeLogText.singleLine(rawUsername, 128),
    validatedRequestId
);
```

This helper:

- Represents CR, LF, tab, ESC, and certain line separators as **printable characters**.
- Caps the code point count so megabytes of data are not written into a single event.
- Does not by itself grant users permission to write or read audit logs.
- Targets **single-line text fields**, **not JSON encoding, HTML sanitization, or CSV formula neutralization**.
- May also need to handle Unicode bidi controls according to **viewer policy**, while preserving appropriate diagnostic information.

**Integrity note:** the helper above performs **truncation**, so do not rely on its output as the **sole copy of raw data** for forensic investigation. When needed, store evidence separately in a restricted-access store with retention and auditing; keep only the safe excerpt and a referencing event ID in the text log.

### 7.2. Why not simply strip `\n`?

```java
// Not recommended as a general defense.
String normalized = rawInput.replace("\n", "");
```

Problems:

1. `\r` can still affect some viewers or terminals.
2. Other control characters and Unicode separators remain.
3. Stripping characters alters the original data's meaning and makes it hard to distinguish "no newline" from "newline was removed."
4. If logs are exported to JSON/HTML/CSV, neutralization rules differ.
5. A legitimately multiline string (such as an error message) should be **serialized inside a field**, not necessarily stripped of content.

The better approach is **structured event + serializer**. If legacy constraints require text logs, use an encoder tailored to the final format and test on the real appender.

## 8. Python: JSON formatter and one event per line

Python's standard `logging` library supports placeholder-based message formatting. However, the default text formatter can emit newlines from `record.getMessage()` verbatim. The example below uses a **JSON formatter** to serialize one event into one line:

```python
import json
import logging
import sys
from datetime import datetime, timezone

class JsonLineFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "time_utc": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event_type", "application_log"),
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        return json.dumps(
            event,
            ensure_ascii=True,
            separators=(",", ":"),
        )

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonLineFormatter())

logger = logging.getLogger("security.audit")
logger.setLevel(logging.INFO)
logger.handlers.clear()
logger.addHandler(handler)
logger.propagate = False

def log_denied_request(raw_path: str, request_id: str):
    if len(raw_path) > 256:
        raw_path = raw_path[:256] + "...(truncated)"
    logger.warning(
        "Denied path=%s",
        raw_path,
        extra={
            "event_type": "request_denied",
            "request_id": request_id,
        },
    )
```

Because the example uses `json.dumps`, newlines in `raw_path` are escaped inside the JSON string. `ensure_ascii=True` also represents non-ASCII Unicode characters with escape sequences; this makes pure-line log pipelines easier to control, though it can reduce direct human readability. In production, choose a maintained standard serializer/encoder instead of writing a custom formatter, as long as **schema** and **one-event-per-record** are preserved.

**Production gaps to address:**

- Validate `request_id` against a schema rather than trusting an arbitrary header; bind it to a trusted request context.
- `raw_path` may contain credentials or secret query parameters; apply a redaction policy before logging.
- The demo truncates by Python string length, not exact UTF-8 byte quota, and does not replace a total event size limit.
- If logging adds exception stack traces or messages from external libraries, the JSON formatter must handle them in a dedicated bounded field; do not dump all of `record.__dict__` into output.
- If stdout is wrapped by another runtime/collector, verify JSON Lines after collection, not just the Python string before emission.

### Python placeholders do not solve every risk

```python
# Better than letting raw data control the format string:
logger.warning("Login failed username=%s", raw_username)

# Do not use a raw string as the format template:
logger.warning(raw_username, other_value)
```

In the second call, the message template is controlled by the sender; depending on the logger/args, formatting can raise errors or produce unpredictable results. Even with the first call, **text log output can still contain newlines** if the formatter does not encode them.

## 9. Node.js: creating JSON Lines with a serializer, not JSON string concatenation

In Node.js, a minimal event-writing helper can use `JSON.stringify` instead of assembling JSON manually from input:

```js
function writeAuditEvent({ eventType, requestId, userInput }) {
  const ALLOWED_EVENTS = new Set([
    "request_denied",
    "authentication_failed",
  ]);

  if (!ALLOWED_EVENTS.has(eventType)) {
    throw new Error("UNKNOWN_EVENT_TYPE");
  }
  if (typeof requestId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(requestId)) {
    throw new Error("INVALID_REQUEST_ID");
  }
  if (typeof userInput !== "string") {
    throw new Error("INVALID_USER_INPUT");
  }

  // Do not write unbounded raw input into logs.
  const excerpt = Array.from(userInput).slice(0, 160).join("");

  const event = {
    time_utc: new Date().toISOString(),
    event_type: eventType,
    request_id: requestId,
    input_excerpt: excerpt,
  };

  // JSON.stringify handles CR/LF/controls inside field values.
  // Also escape Unicode separators that can skew display
  // in some text pipelines.
  const line = JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029")
    .replace(/\u0085/g, "\\u0085");

  process.stdout.write(line + "\n");
}
```

In this example, `eventType` is accepted as an argument for testing convenience, but the **caller must derive it from server logic**. A public API must never accept `eventType` directly from a request and claim a corresponding security event occurred.

**Note:** `process.stdout.write` is subject to backpressure; high-throughput systems should use a standard logger/transport with queue management, drop policies, and metrics rather than treating the demo function above as a production logging framework. Events also need total byte limits, PII leak prevention, and appropriate retention policies.

### A JSON string is not a command or template

Never pass serialized event output into `eval`, a template compiler, a shell command, or a dynamic query. It is strictly **log data**. To search events, use a parameterized query API scoped by tenant/role.

## 10. MDC, correlation IDs, and forged metadata

**Mapped Diagnostic Context (MDC)** and request-context mechanisms attach request ID, tenant ID, trace ID, and principal across logs within a single request. Risk arises when the application reads **raw headers** or unverified data and labels it as authoritative metadata.

Unsafe example regarding metadata trustworthiness:

```java
// Do not trust raw client-sent X-User-Id.
MDC.put("principal_id", request.getHeader("X-User-Id"));
```

A value in `principal_id` can be self-declared by the user, and downstream analytics may treat it as the authenticated identity.

Better design:

```java
String principalId = authenticatedPrincipal.getId();
String requestId = validatedOrGeneratedRequestId;

try {
    MDC.put("principal_id", principalId);
    MDC.put("request_id", requestId);

    logger.info("Request processed");
} finally {
    MDC.remove("principal_id");
    MDC.remove("request_id");
}
```

With modern request-context stacks, use framework-supported scope APIs and propagation, avoiding manual MDC transfer to async tasks without cleanup. MDC is typically tied to a thread/context; **MDC leakage across a thread pool** can cause a later request's logs to carry the previous request's metadata.

### Checkpoints

- `principal_id` comes only from the authentication layer.
- `tenant_id` comes only from verified context with authorization checks.
- Trace/request IDs are server-generated, or accepted from a trusted upstream proxy and validated for format/length.
- Never allow users to override `level`, `event_type`, `outcome`, `time_utc`, or audit sequence fields.
- If logs take IPs from proxy headers, trust only hops/proxies defined in configuration.
- Clear context after each request/job; test under concurrency to catch metadata cross-contamination.

Structured logging protects the schema **only when the application does not treat client fields as authoritative truth**.

## 11. Sensitive data and log volume: syntactic safety is not enough

A syntactically valid JSON log can still violate security if it records **passwords, access tokens, session cookies, private keys, payment details, or unnecessary PII**.

### Minimization principles

1. **Log events, not full request dumps:** record `event_type`, error code, duration, request ID, and approved investigative fields.
2. **Do not log secrets:** always redact credential/token fields. Do not expect an encoder to "protect" them, because escaping does not make content confidential.
3. **Bound sizes:** each user field should have a code-point/byte quota; total event size and log rate also need caps.
4. **Separate evidence data:** if raw payloads must be preserved, store them in a separate access-controlled, encrypted store with proper retention; logs keep only a reference/metadata.
5. **Use codes/enums for errors:** avoid pushing raw exception messages containing raw SQL, paths, or request bodies into general logs.
6. **Prevent log-driven DoS:** avoid huge format strings, unbounded field counts, or per-byte logging loops over malformed data.
7. **Restrict log read access:** dashboards/collectors/log storage are sensitive assets requiring RBAC/tenant isolation, auditing, and retention.

### Useful event sample for incident response

```json
{
  "event_type": "input_rejected",
  "reason_code": "INVALID_DISPLAY_NAME",
  "request_id": "req_42",
  "field_name": "display_name",
  "input_length": 432,
  "input_excerpt": "alice\\r\\n...",
  "outcome": "DENIED"
}
```

This is an illustrative schema example. If `input_excerpt` contains two characters—backslash and `r`/`n`—that is a **neutralized representation**; if you need to store the original value containing CR/LF in JSON, the serializer handles escaping without changing the logical value. Clearly specify whether a field is a **transformed excerpt** or a **raw logical string** so investigators are not misled.

## 12. Log collectors, parsers, SIEM, and dashboards

The solution does not stop at `logger.info(...)`. Logs pass through multiple systems, and **each step can reinterpret the content**.

### 12.1. Choosing the format contract between app and collector

For JSON Lines:

- Each event is one JSON object serialized with a standard library.
- One event occupies **one physical line** on transports supporting line delimiting.
- The collector uses a JSON parser rather than a regex "guessing" `timestamp level message` from text.
- An allowlisted `schema_version`/`event_type` tells consumers how to decode records.
- Parse errors are metered and handled; never promote malformed logs into authoritative audit events.
- If the system still emits multiline text stack traces, configure multiline rules separately from JSON audit lines to prevent accidental merging.

### 12.2. HTML dashboards: escape for the right context

If a dashboard renders `event.message`, do not use:

```js
// UNSAFE if message is untrusted log data.
messageCell.innerHTML = event.message;
```

Use text binding:

```js
messageCell.textContent = event.message;
```

If linking to request details, build the URL from a validated request ID and a fixed route. **Do not treat JSON parsing or CR/LF neutralization as HTML sanitization.** Log data can contain untrusted markup; a log viewer is itself a web application vulnerable to DOM XSS.

### 12.3. Terminals and control sequences

A terminal log viewer may interpret raw ESC/ANSI sequences as color changes, cursor movement, or display manipulation. Before writing user data to a terminal, the renderer must **escape/display control sequences literally** according to a dedicated policy.

JSON serializers typically escape C0 control characters in JSON source, but if a UI parses the JSON and prints the raw field, display-confusion risks return. Test both the **raw log file** and **after viewer decoding**.

### 12.4. Log search and CSV export

- Searching logs via SQL or a search DSL must use query APIs/binding and permission scoping, never concatenating raw search text into queries.
- When exporting logs to CSV for opening in a spreadsheet, a cell starting with characters such as `=`, `+`, `-`, `@` may be interpreted as a formula by spreadsheet apps depending on format/locale/application. This is **CSV/formula injection** at a different sink and cannot be prevented by JSON escaping alone.
- When generating CSV, use an RFC 4180/format-compliant writer to quote delimiters/newlines, **and** apply a separate formula-injection policy tailored to target readers.
- A value modified to be safe for a terminal must not be assumed automatically safe for HTML, SQL, or CSV.

A log pipeline is a chain of multiple trust boundaries; **end-to-end testing** determines actual effectiveness.

## 13. Audit trail integrity beyond encoding

Neutralizing control characters protects **record boundaries**, but does not address cases where users can delete logs, alter server timestamps, or access storage without authorization.

An audit system should also consider:

- **Append-only/immutable storage** where required, paired with approved retention and deletion policies.
- Separate read/write permissions so ordinary application users cannot delete or overwrite historical logs.
- Time synchronization and explicit timezone storage; when needed, server-generated sequence/correlation IDs.
- Trusted transport between app and collector using authentication/TLS and per-environment access controls.
- Monitoring for missing logs, sequence gaps, parser errors, log drops, and storage capacity.
- Ensuring tenant A's logs never appear in tenant B's dashboard.
- Never relying on **client-submitted log text** as proof that the server performed an action.
- Signing/hash-chaining if the threat model requires tamper-evidence after write, with dedicated key management and rotation.

**Distinction:** log-injection prevention protects how data enters a record; audit-integrity controls protect events after they are written and during storage/transit. The two groups complement each other.

## 14. Testing: proving one input cannot create two events

A good test suite should measure both the **physical form** written to transport and the **logical form** after collector parsing.

### 14.1. Test matrix

| Test case | Test data | Expected result |
| --- | --- | --- |
| Normal value | `alice` | Event matches schema and username. |
| LF | `alice\nFAKE_EVENT` | Exactly **one** record; newline stays inside field value as escape. |
| CRLF | `alice\r\nINFO success` | No new audit record produced. |
| Carriage return | `alice\rADMIN` | Does not alter prefix display in text log viewer. |
| Tab and delimiter | `a\tb|level=ERROR` | Does not create new `level` field; remains user data. |
| Null/control | String with `\0` or `\u001B` | Serializer/renderer neutralizes or rejects per policy. |
| ANSI escape | ESC + `[31m` in field | Terminal viewer does not change colors or move cursor. |
| Unicode separators | U+0085, U+2028, U+2029 | Does not split events at parser/transport. |
| Bidi controls | Directional control characters | Viewer renders/marks per policy without masking event metadata. |
| Quotes/backslashes | `"` and `\` | Valid JSON serialization; accurate round-trip parsing. |
| JSON-looking text | `{"level":"ERROR"}` | Remains a field value; does not change event level. |
| Log-looking text | String with fake timestamp/level | Does not create a second logical event. |
| Raw event type | Caller requests `event=login_succeeded` | API prevents overriding server-decided event. |
| Malformed Request ID | `req\nx` | Rejected by validation or replaced with server ID. |
| Spoofed principal | Header `X-User-Id: admin` | Does not become authenticated principal. |
| Exception message | API error text with newline | Isolated in dedicated field with quota/redaction. |
| Oversized value | Text exceeding limit | Truncated/rejected per policy; no log flooding. |
| Secret in input | Fake token or password | Not exposed in logs; redaction applied before write. |
| Concurrent requests | Multiple requests with separate MDC | No tenant/principal/request ID leakage across threads. |
| Collector JSON parse | One JSON event on stdout | Collector receives exactly one event and field value. |
| Multiline heuristic | Stream with stack trace | Security events are not mis-merged or mis-copied. |
| Dashboard | Value with fake markup | Rendered as text; no HTML elements created. |
| Log search | Query text with special characters | Search engine uses binding/escaping for the DSL. |
| CSV export | Cell starting with `=1+1` | CSV formula-injection policy applied on export. |
| Second-order | Value stored in DB then logged by worker | Still serialized/neutralized at the sink. |
| Transport failure | Full queue/appender | Drop/retry/alert per policy; no fabricated audit results. |
| Clock metadata | Client sends fake time | Event server time is not overridden. |
| Integration audit | Test rejected login request | Single `authentication_failed` event with correct outcome. |

### 14.2. JUnit 5: verifying JSON event round-trip

For `AuditEventJson` in section 6, we can test:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class AuditEventJsonTest {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    @Test
    void newlineInputStaysInsideOneJsonEvent() throws Exception {
        String raw = "alice\r\n2026-11-30T08:00:01Z INFO success";

        String line = AuditEventJson.failedLogin("req_123", raw);

        // JSON line contains escape sequences, with no physical line breaks
        // introduced by the input data.
        assertFalse(line.contains("\r"));
        assertFalse(line.contains("\n"));

        JsonNode event = MAPPER.readTree(line);
        assertEquals("authentication_failed",
            event.get("event_type").asText());
        assertEquals("DENIED",
            event.get("outcome").asText());
        assertEquals(raw,
            event.get("username").asText());
    }

    @Test
    void requestIdCannotChangeRecordBoundary() {
        assertThrows(
            IllegalArgumentException.class,
            () -> AuditEventJson.failedLogin(
                "req_1\nFAKE", "alice"
            )
        );
    }
}
```

Key point: a JSON string containing `\\r` and `\\n` holds **escape sequences in source**; when parsed, the `username` field recovers CR/LF as the original logical data. The test verifies not only "no newlines" but also that **event_type/outcome remain unchanged**.

**Limitation:** a helper producing valid JSON does not prove the production appender has JSON Lines enabled. An integration test against the real logging configuration and collector is required; if a formatter adds a prefix or raw suffix, characters or the pipeline may behave differently.

### 14.3. Pytest for JSON formatter

```python
import json
import logging

def test_json_formatter_keeps_one_record():
    record = logging.LogRecord(
        name="security.audit",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Denied username=%s",
        args=("alice\r\nFAKE EVENT",),
        exc_info=None,
    )
    record.event_type = "authentication_failed"
    record.request_id = "req_123"

    line = JsonLineFormatter().format(record)

    assert "\r" not in line
    assert "\n" not in line

    event = json.loads(line)
    assert event["event"] == "authentication_failed"
    assert event["request_id"] == "req_123"
    assert "alice\r\nFAKE EVENT" in event["message"]
```

This test only evaluates the formatter. An integration test should write through a real `StreamHandler`/transport and parse output using the collector configuration. If the formatter is attached to the wrong handler or logger propagation writes a duplicate in text format, a unit test on the formatter will miss it.

### 14.4. Tests protecting terminals and dashboards

- Render an event field containing ESC and Unicode separators through a terminal viewer in a simulated environment, confirming the output does not alter presentation unintentionally.
- Render text containing `<b>fake</b>` through the log dashboard, confirming the DOM contains no new `b` element from the field.
- Test linking from a log message to request details with a tampered ID, confirming the route is constructed from a validated ID.
- Test CSV export formatting in the target spreadsheet client rather than inferring safety solely from JSON Lines.

## 15. Static review and easily overlooked logger call sites

Indicators to look for during code review (depending on language/framework):

| Indicator | Question to answer |
| --- | --- |
| `logger.info("..." + request.getParameter(...))` | Can raw input alter line boundaries? |
| `logger.error(rawMessage)` | Is the message template controlled by external data? |
| `logger.warn("...", rawException.getMessage())` | Does the formatter/encoder neutralize newlines and apply redaction? |
| `MDC.put("tenant_id", request.getHeader(...))` | Is metadata authenticated/validated before attachment? |
| `console.log(rawJsonString)` | Is a JSON object or ad-hoc string being written, and is there any other prefix? |
| `appendToAuditFile(csvRow)` | Are text/CSV log files exposed to delimiter and formula injection? |
| `String.format(untrustedTemplate, ...)` | Can users dictate the format string or placeholder count? |
| `logViewer.innerHTML = message` | Is the dashboard vulnerable to DOM XSS from external log content? |
| `parseLogLineWithRegex(line)` | Can data mimic timestamp/level/event boundaries? |
| `batchUploadLogs(rawLogLines)` | Can clients forge audit events as server events? |

**Trace data flow** rather than concluding from API names alone. A `logger.info("{}")` with a properly configured JSON appender differs from a text-formatted logger printing raw newlines. Conversely, a "structured logger" library can still be misused if developers build a JSON message via string concatenation and emit it as a raw line.

### Note: logging framework vulnerabilities differ from log injection

Certain historical logging framework vulnerabilities (such as lookup features exploited in affected versions) can lead to far more severe consequences than log forging. **Upgrading libraries to patched versions, disabling dangerous features, and auditing configurations** are separate requirements; never cite CR/LF escaping as proof a library vulnerability is patched. Nor should you assume a library version is vulnerable merely because the application logs data.

## 16. Incident response workflow when log forging is found

1. **Reproduce with synthetic data in an isolated environment.** Use `alice\r\nFAKE EVENT` or text with a fake timestamp; do not touch production audit logs.
2. **Identify the actual log sink and parser.** Document the logger, appender/layout, collector agent, stream transport, dashboard, and exports.
3. **Distinguish logical events from physical lines.** Check how many lines one logging call produces and how many records the collector creates.
4. **Trace the input source.** Which header/query/body/DB/error text feeds the affected field? Is stored data later logged by a background job?
5. **Fix at the event contract.** Use server-defined event types/levels, schematized fields, and a JSON/structured serializer; if legacy text logs remain, use a sink-appropriate single-line encoder.
6. **Audit metadata/authorization.** Can principal, tenant, request ID, or outcome be client-declared or leaked across requests?
7. **Check downstream consumers.** Are dashboards, search, exports, and alerts parsing text instead of structured fields, or rendering raw HTML?
8. **Add regression tests** covering CR, LF, Unicode separators, ANSI ESC, multiline stacks, concurrent requests, and second-order data.
9. **Assess historical integrity.** If logs already contain forged records, flag potential contamination and cross-check independent audit sources before relying on them as evidence.
10. **Monitor after remediation.** Watch parser errors, event counts, log volume, alert mismatches, and post-deployment behavior.

Do not "patch" by blocklisting a specific string like `login_succeeded` or a specific fake timestamp. Attackers do not need that exact keyword; the root flaw is **input-controlled record boundaries**.

## 17. Common misconceptions

- **"Logs are just text, so injection isn't possible."** Text logs have delimiters; collectors and dashboards are parsers with their own schemas and behaviors.
- **"It's only injection if JavaScript runs."** Log forging can mislead investigations even without code execution.
- **"Using logger placeholders stops CRLF."** Placeholders separate format from args at the API level; text layouts can still print raw newlines.
- **"Once JSON.stringify/json.dumps runs, the whole pipeline is safe."** Collectors or viewers can decode and forward data to another sink; JSON escaping does not protect secrets either.
- **"Stripping `\n` is enough."** `\r`, ANSI ESC, Unicode separators, delimiters, and downstream contexts still exist.
- **"Not seeing a forged log in the console means the parser missed it."** The console or viewer may have reformatted output; test the raw file/transport and collector.
- **"Structured logs automatically verify identity."** A `principal_id` field is still wrong if populated from an untrusted header.
- **"Logging the entire request makes investigation easier."** It can expose tokens/PII or cause DoS; log minimal, purposeful data.
- **"Sanitizing before database storage means no checks are needed when logging."** Log sinks and schemas have distinct rules; stored data remains low-trust.
- **"Valid log body syntax is enough for alerting systems to trust it."** Verify event source, schema, permissions, and integrity.
- **"CSP prevents log injection."** CSP can help a web log dashboard against some XSS vectors, but it does not protect record boundaries in an appender.
- **"CSV export follows the same rules as JSON logs."** Spreadsheet formula semantics differ from JSON string escaping.
- **"Log4Shell and CRLF log forging are the same bug."** They have different root causes and fixes; frameworks must be patched and configured separately.
- **"A passing formatter unit test proves production is safe."** Appenders, propagation, shippers, collectors, and viewers must be tested end-to-end.
- **"Rejecting logs leaves no forensic evidence."** Design logs to capture sufficient diagnostic information while preserving meaning and restricting raw-data access when needed.

## 18. Implementation and code review checklist

1. Have all log fields that may receive data from users, request headers/queries/bodies, databases, queues, partner APIs, or LLMs been identified?
2. Are event type, outcome, severity, server timestamp, principal, and tenant determined by the server rather than copied from the client?
3. Is raw data being concatenated into log prefixes, message formats, delimiters, or custom key-value text records?
4. For audit/security events, are **structured logging/JSON appenders** and fixed schemas prioritized?
5. Does the log serializer escape CR, LF, quotes, backslashes, and control characters appropriately for the format?
6. Does the collector parse JSON Lines/event formats directly instead of guessing event boundaries from message content?
7. If text logs are mandatory, is there a **single-line field** encoder with Unicode/control policies and quotas?
8. Is there a clear distinction between raw logical values in JSON and neutralized/truncated excerpts for viewers?
9. Are request IDs, trace IDs, and MDC fields validated/issued by trusted components and cleaned up across scopes/async execution?
10. Are passwords, tokens, cookies, private keys, and unnecessary sensitive data excluded from logs before writing?
11. Are there clear policies for input length, total event bytes, concurrency, buffers/backpressure, log rate, and retention?
12. Does the dashboard render log messages as text or properly sink-sanitized HTML, avoiding direct `innerHTML`?
13. Does log search/querying use DSL binding/escaping, and does CSV export have separate formula-injection controls?
14. Does the audit system enforce RBAC, append-only/retention, transport integrity, and alerts on log drops/parser errors?
15. Do tests cover CR/LF, Unicode separators, ANSI ESC, delimiters, JSON round-trip, fake timestamps, multiline stacks, and request/tenant concurrency?
16. Are there integration tests exercising the real **logger → appender → collector → storage → viewer/export** path?
17. Are cases checked where DB-stored data is later logged by background jobs (second-order)?
18. Are logging framework patching requirements kept distinct from log-data neutralization requirements?
19. If log contamination is discovered, does the investigation procedure cross-check independent audit trails and document evidence trustworthiness?

**Core principle:** **a log event is a system-defined structure; user data may exist only inside bounded fields.** Use structured logging and proper serializers, keep event type/outcome/identity separate from raw input, neutralize control characters where text logs remain, and test the entire pipeline from appender to dashboard/CSV export. What must be proven is that **an input may contain newlines, yet cannot produce a forged audit event that the system trusts as real**.
