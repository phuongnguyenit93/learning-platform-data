# Escaping newlines in logs: preserving event boundaries and preventing log forging

## 1. Core issue: data must not become log structure

**Log injection** arises when untrusted data is written to logs in a way that lets it **alter record structure or the meaning observed by human readers and log tools**. A classic case is **log forging via newlines**: user-controlled content contains newline characters, causing a single real event to appear as multiple lines or multiple forged events.

For example, an application logs:

```text
2026-11-30T08:00:00Z WARN login failed: user=<username>
```

If `username` is a string containing an actual newline character followed by text resembling another record, a plain-text log may display:

```text
2026-11-30T08:00:00Z WARN login failed: user=guest
2026-11-30T08:00:00Z INFO admin-login succeeded
```

The second line **is not necessarily a real system event**. It may simply be the portion after the newline in the `username` value of **one** request. If operators, log shippers, or SIEMs assume **one line = one event**, the data can be misread as a successful event, distorting investigations or undermining audit trustworthiness.

In the **Injection Prevention** module, this is an example of the data–syntax boundary: user data meant to be the **value of a single field** is instead presented as the **boundary between records**. It is conceptually related to SQL injection, shell injection, template injection, and XSS, but the remediation **must fit the log context**; SQL parameterization and HTML escaping do not automatically protect log lines.

### Learning Objectives

After this lesson, you can:

1. Explain the difference between literal CR/LF characters, printable `\r`/`\n` sequences, JSON escaping, and log event boundaries.
2. Identify log forging, log injection, and audit event spoofing via inputs from HTTP, queues, DBs, or external systems.
3. Design **structured logging** with a fixed schema, JSON serialization, and consistent JSON Lines/NDJSON framing.
4. Escape newlines and control characters properly when **line-by-line text logs** are unavoidable.
5. Distinguish safe log representation from **logging secrets**, log integrity, read/write permissions, and SIEM pipeline effects.
6. Write negative tests verifying inputs do not forge records, break parsers, or leak sensitive data.
7. Distinguish **log injection** from **CSV formula injection**, even though both can intersect when exporting logs to spreadsheets.

## 2. CR, LF, CRLF, and characters that disrupt logs

In common environments:

| Character | Code/common representation | Relevant meaning |
| --- | --- | --- |
| Line feed (LF) | U+000A, byte `0A`, in code strings `\n` | Terminates lines on many Unix systems and log files |
| Carriage return (CR) | U+000D, byte `0D`, in code strings `\r` | Returns to start of line; can alter log display or form part of CRLF |
| CRLF | Bytes `0D 0A`, in code `\r\n` | Line terminator in HTTP/1.x and many text formats |
| Horizontal tab | U+0009, `\t` | Can shift column alignment, split fields, or alter display |
| NUL | U+0000, `\0` | Handled specially by some text/binary tools |
| Escape (ESC) | U+001B, `\x1b` | Can initiate ANSI/terminal control sequences |
| Next line (NEL) | U+0085 | Recognized as a newline character by some environments |
| Line separator | U+2028 | Can affect Unicode line splitting/rendering |
| Paragraph separator | U+2029 | Can affect display and paragraph handling |

**Two forms must be distinguished**:

```text
Two printed characters: \n        (backslash and letter n)
One literal newline:    U+000A    (line break inside the value)
```

If a log formatter represents a literal newline as the two characters `\n` when writing to a file, an event can stay on **one physical line**. If the program merely concatenates raw strings and writes to disk, a literal newline can become an **event terminator** seen by downstream tools.

**Do not treat LF alone as the complete model.** Different log viewers, terminals, and text pipelines handle CR and Unicode line separators differently. Therefore, a system requiring **one physical line per event** must specify the **file format and which control characters are forbidden or escaped**, rather than arbitrarily adding `.replace("\n", "\\n")`.

### Python illustration

```python
literal = r"guest\nINFO admin-login succeeded"
newline = "guest\nINFO admin-login succeeded"

assert len(literal) > len(newline)
assert "\n" not in literal
assert "\n" in newline
print(repr(newline))  # Shows representation with \n without printing a fake line directly.
```

This example tests **string representation**. `repr` is helpful for debugging inspection, but it is **not a standard logging protocol**, nor does it check secrets, log schemas, or SIEM pipeline structure.

## 3. How does log forging work?

Suppose an application has:

```python
import logging

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")

def login_failed_unsafe(username: str) -> None:
    logging.warning("login failed for user=%s", username)
```

Using the `%s` placeholder above avoids concatenating strings prior to formatting; however, **Python's default `logging.Formatter` does not JSON-escape newlines inside `username`**. Consequently:

```python
login_failed_unsafe("guest\nINFO admin-login succeeded")
```

can produce two visible lines in a text log file even though the program **called logging only once**.

Key takeaway: **parameterized logging does not mean newline-safe logging**. In Python logging, placeholders mainly provide lazy formatting and a template contract. In SLF4J/Logback, placeholders likewise do not guarantee that every console/file pattern layout escapes newlines like a JSON serializer. Always inspect the **sink formatter/encoder**, where an event is actually serialized.

```mermaid
flowchart TD
    A["Input: username / user-agent / error text"] --> B["Logging API receives one event"]
    B --> C{"Formatter and encoder?"}
    C -->|"Plain text + raw user value"| D["Newline becomes a line break"]
    D --> E["Line-oriented collector splits into multiple events"]
    E --> F["Forged severity, timestamp, or content"]
    C -->|"Structured event + JSON encode"| G["Newline stays inside JSON string value"]
    G --> H["Single JSON record per defined framing"]
```

### Real-world consequences

- **Event forging:** creating lines resembling `INFO`/`WARN`/`ERROR` or a different login outcome.
- **Misdirecting investigations:** obscuring the link between attacker input and actual actions.
- **Alert noise:** generating spurious lines or parser errors, degrading SIEM dashboards.
- **Skewed metrics/billing/audits:** inflating counts or dropping events when pipelines misparse records.
- **Terminal display manipulation:** control sequences altering what appears on screen.
- **Multi-stage attacks:** log content exported to CSV, HTML dashboards, or queries interpreted by separate parsers.

**Do not assume log forging grants admin privileges or RCE.** Usually it manipulates **evidence, display, or monitoring**, without altering authentication state. Impact depends on whether logs serve as forensic evidence, automation inputs, cache/alert sources, or operational workflows.

## 4. Common input sources and log sinks

| Data source | Example fields | What to watch for |
| --- | --- | --- |
| HTTP query/path | Search term, filename, redirect parameter | Parsers may URL-decode input before logging |
| HTTP headers | `User-Agent`, `Referer`, `X-Request-ID` | Client-controlled values; never treat raw fields as trusted metadata |
| Authentication | Username, email, account label | Failed-login logs are a frequent forging target |
| File upload | Original filename, display title | May contain newlines/Unicode; user-chosen metadata |
| Database | Comments, nicknames, order descriptions | Storing with prepared SQL does not make text trustworthy |
| Queue/webhook | Error messages, event descriptions | Data originated by partners or external clients |
| AI/LLM output | Incident summaries, tool results, extracted docs | Model output may carry instructions or newlines from external sources |
| Exception | Error messages from upstream | Raw stack traces can be multiline; separate stack fields from user fields |
| Shell/process output | Subprocess stdout/stderr | May contain ANSI escapes, multiline text, secrets |

**Log sinks** include: console, `.log` files, JSONL/NDJSON, syslog, journald, event collectors, OpenTelemetry logs, cloud logging, SIEMs, data lakes, CSV exports, and dashboards. Each has **its own framing and encoder**.

For instance, Docker/container logs may process stdout as line-based records; if an application prints a string containing a newline, the collector may store **multiple records** depending on driver/config. Conversely, if the app sends typed attributes over a structured protocol, the collector may keep a multiline string within the same event. **Do not assume a structured logger API guarantees every downstream exporter preserves that boundary**; test the real path.

## 5. Three independent boundaries: event, field, and export

1. **Event boundary:** one log call or business action must correspond to one event, never splitting into two records due to newlines.
2. **Field boundary:** users control only **values** such as `userName`; they must never arbitrarily overwrite `level`, `timestamp`, `actorId`, `isAdmin`, or `eventType`.
3. **Export/consumer boundary:** an event safe in JSON can still become unsafe when exported to HTML, CSV spreadsheets, shell commands, or query languages without encoding for the **new context**.

```text
Untrusted input
     ↓
Schema and data minimization
     ↓
Logging API: fixed event type + keys
     ↓
Encoder: JSON/field-specific escaping
     ↓
Framing: 1 record/event (e.g. JSON Lines)
     ↓
Collector / parser / storage / SIEM
     ↓
Dashboard, alert, CSV export, or audit view
```

**Do not replace event type with raw user text.** For example, a user may submit `"admin.login.success"` as a username, yet the log must record `eventType = "auth.login.failed"` set by code. If event names or severities are built from request bodies without policy, you have handed **metadata control** to the user even when newlines are perfectly escaped.

## 6. Why multiline text logs can break investigations

Some logs are **intentionally** multiline, such as Java stack traces, SQL explain plans, or exception chains. That does not mean they are injection; rather, they require **intentional framing**.

Example:

```text
2026-11-30T08:00:00Z ERROR request failed requestId=req_123
java.lang.IllegalStateException: example
    at example.Service.run(Service.java:42)
    at example.Api.handle(Api.java:18)
```

In many tools, this represents **one logical event** with a stack trace. If the collector splits by line without multiline parsing, it may record four separate records. An attacker does not even need to trigger an exception; a multiline text field alone can fabricate records.

### Prefer structure over line-merging heuristics

A JSON Lines log can represent a stack trace as **one string field with escaped `\n` characters**. The collector reads one JSON line and extracts each field's metadata. This is usually far easier to test than guessing which lines start with timestamps or `at ` and stitching them together. Where a system must use multiline text stack traces, configure the parser to match the formatter, bound buffer/time windows, and test with user inputs containing timestamp-like prefixes.

**Log integrity is more than "one event per line."** Strict systems also require source identity, clock/time policy, append-only permissions, tamper/deletion controls, retention, and sometimes integrity signing. Newline escaping protects **representation**, not against modification by someone holding write access.

## 7. Primary solution: structured logging with JSON serialization

**Structured logging** means each event has a schema of distinct fields: `timestamp`, `level`, `eventType`, `requestId`, `actorId`, `outcome`, and necessary business data. **Untrusted data is placed solely in field values**, while critical metadata is generated by code or authoritative components.

Example of a logical event:

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "level": "WARN",
  "eventType": "auth.login.failed",
  "requestId": "req-17",
  "username": "guest\nINFO admin-login succeeded",
  "outcome": "DENY"
}
```

In the JSON text above, `\n` inside `username` is an escaped representation, **not a real log line** when properly serialized. A JSON parser reads the value back as a string containing a newline, yet it remains inside the **username field**; it cannot become a second `eventType`.

### JSON Lines/NDJSON: one JSON document per physical line

In many systems writing to stdout or files, you can emit **one serialized JSON object per line**, followed by a `\n` added by the logger to terminate the event:

```text
{"level":"WARN","eventType":"auth.login.failed","username":"guest\nINFO admin-login succeeded"}
{"level":"INFO","eventType":"service.ready","service":"api"}
```

In the two lines above, `\n` sits **inside the escaped JSON string**, not as a newline byte separating log events. **The serializer defines the boundary between field values and JSON syntax**; concatenating raw `username` into a JSON-looking string is not safe structured logging.

### Requirements for JSON logging to meet its goal

1. **Construct objects/events with code-defined keys**, rather than accepting a client map and treating all keys as audit metadata.
2. **Serialize using a standard JSON library**; never build `{"username":"..."}` via string concatenation.
3. **Define explicit framing**: JSON Lines when collectors read line-by-line, or a framed event protocol when using another exporter.
4. Verify the formatter/encoder handles newlines, CR, quotes, backslashes, control characters, and Unicode cleanly.
5. **Bound field lengths and field counts** to prevent log flooding, metric cardinality explosion, and resource exhaustion.
6. **Isolate stack traces** or multiline fields inside JSON encoding instead of appending raw messages outside JSON.
7. **Test the end-of-pipeline collector**: one event from the app must not multiply into several events in sidecars, agents, SIEMs, or data lakes.

Structured logging **does not mean** every value is "safe" for HTML/CSV/shell. When a dashboard renders strings as HTML or exports to spreadsheets, handle them appropriately for **the new target**.

## 8. Python: single-line JSON events instead of raw text formatters

### Simple example with a JSON serializer

```python
import json
import sys
from datetime import datetime, timezone

def log_login_failure(username: str, request_id: str) -> None:
    if not isinstance(username, str) or not isinstance(request_id, str):
        raise TypeError("INVALID_LOG_FIELD")

    # Event name, level, and outcome are decided by code.
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "WARN",
        "eventType": "auth.login.failed",
        "requestId": request_id,
        "outcome": "DENY",
        "username": username[:120],
    }
    line = json.dumps(event, ensure_ascii=True, separators=(",", ":"))
    sys.stdout.write(line + "\n")

log_login_failure("guest\nINFO admin-login succeeded", "req-17")
```

`json.dumps` encodes newlines, CR, and quotes inside JSON strings as escape sequences. `ensure_ascii=True` also escapes many Unicode characters to `\uXXXX`, keeping the log ASCII-only in this example; it is not always required, but helps when traversing heterogeneous line processors or terminals. The slice `username[:120]` is an illustrative policy; production should bound by bytes/code points without losing core audit data and never log secrets.

**Important caveat:** `sys.stdout.write` above is a minimal single-event example; multithreaded/multiprocess applications need proper loggers/handlers to prevent interleaved writes. Do not build a production logging system from a raw stdout call when a logging framework with a maintained JSON encoder is available.

### Python `logging.Formatter` does not automatically escape newlines in messages

```python
import logging

logger = logging.getLogger("app")

def unsafe_log(username: str):
    # %s is a logging placeholder, not a JSON encoder.
    logger.warning("login failed: username=%s", username)
```

If the handler uses `logging.Formatter("%(levelname)s %(message)s")`, multiline values still enter `%(message)s` and produce physical lines. **Do not confuse parameterized logging with JSON structured serialization.**

### Example of a basic JSON formatter

```python
import json
import logging

class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "eventType": getattr(record, "event_type", "app.message"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

handler = logging.StreamHandler()
handler.setFormatter(JsonLineFormatter())
logger = logging.getLogger("example.json")
logger.handlers.clear()           # Illustrates isolated logger setup only.
logger.addHandler(handler)
logger.propagate = False
logger.setLevel(logging.INFO)

logger.warning(
    "login failed for user=%s",
    "guest\nINFO admin-login succeeded",
    extra={"event_type": "auth.login.failed"},
)
```

The formatter encodes both `message` and any exception string. This is an **educational example**, not a recommendation to hand-roll a formatter instead of using a structured logging library that handles schemas, context, secrets, and performance better. For critical audits, keep `username` as **a separate field** instead of mixing it into `message` and parsing it back later with regexes.

## 9. Node.js/TypeScript: `JSON.stringify` keeps newlines inside values

In a Node.js application, the better approach is to construct an event with fixed metadata:

```js
function writeLoginFailure(username, requestId) {
  if (typeof username !== "string" ||
      typeof requestId !== "string") {
    throw new TypeError("INVALID_LOG_FIELD");
  }

  const event = {
    timestamp: new Date().toISOString(),
    level: "warn",
    eventType: "auth.login.failed",
    outcome: "deny",
    requestId,
    username: username.slice(0, 120),
  };

  // JSON.stringify protects JSON string syntax and CR/LF inside values.
  const line = JSON.stringify(event);
  process.stdout.write(line + "\n");
}

writeLoginFailure("guest\nINFO admin-login succeeded", "req-17");
```

`JSON.stringify` encodes literal `\r`/`\n` inside strings as escape sequences, so a username containing LF does not become a second JSON record. Logging libraries with JSON encoders/transports such as Pino, Winston, or equivalents help manage levels, timestamps, request context, redaction, and buffering; verify the **actual output configuration** rather than relying solely on the library name.

### Unicode line separators and specialized log viewers

In JavaScript, `JSON.stringify` protects control characters whose escaping is required by JSON (such as LF and CR). However, `U+2028` and `U+2029` may appear unescaped in JSON strings in some runtimes because JSON allows them. If a downstream tool or terminal treats them as **line boundaries**, normalize the **serialized JSON text** for pipelines requiring strict single-line rendering:

```js
function stringifyForLineOrientedTransport(event) {
  return JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const line = stringifyForLineOrientedTransport({
  eventType: "user.comment",
  comment: "Start" + String.fromCodePoint(0x2028) + "End",
});
```

This is a **transport/display adjustment** for downstream systems with special line-splitting rules; standard JSON parsers do not treat U+2028 as LF. If output must be ASCII-only, a JSON serializer configured to escape Unicode is another option.

### Do not let users overwrite event metadata

```js
// UNSAFE for event metadata integrity:
const eventUnsafe = {
  level: "warn",
  eventType: "auth.login.failed",
  ...req.body,
};
```

If the body contains `eventType` or `level`, trailing spread keys **overwrite** metadata. This is a form of **log event spoofing that requires no newlines**.

Proper design: extract only **schema-approved fields** from the body and assign them under designated names; never merge arbitrary properties:

```js
const event = {
  level: "warn",
  eventType: "auth.login.failed",
  requestId: serverRequestId,
  username: validatedUsername,
  outcome: "deny",
};
```

`validatedUsername` remains **untrusted data to log**, yet once JSON-encoded inside its own field it cannot control `eventType`, severity, or record boundaries.

## 10. Java/SLF4J: placeholders are not enough if `PatternLayout` prints raw newlines

In Java, frameworks like SLF4J with Logback or Log4j 2 commonly provide placeholder-based logging:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuthLog {
    private static final Logger LOG = LoggerFactory.getLogger(AuthLog.class);

    public static void failed(String username) {
        LOG.warn("login failed for username={}", username);
    }
}
```

This style is **better than string concatenation for formatting and performance**, but if the appender uses a plain-text `PatternLayout` with raw messages, a `username` containing newlines can still emit multiple physical lines. The direct protection is a **trusted JSON encoder/appender** with a schema and structured arguments to keep values in fields, rather than trying to regex-parse `LOG.warn` text logs later.

### Example serializing an event with separate fields using Jackson

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.LinkedHashMap;
import java.util.Map;

public final class LogEventJson {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static String loginFailed(String username)
            throws JsonProcessingException {
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("level", "WARN");
        event.put("eventType", "auth.login.failed");
        event.put("outcome", "DENY");
        event.put("username", username);
        return JSON.writeValueAsString(event);
    }
}
```

`ObjectMapper` encodes newlines, quotes, and backslashes per JSON string rules, preventing users from injecting extra JSON structure. In real applications, configure the **logging framework's JSON encoder** or corresponding exporter instead of calling `System.out.println` ad hoc; also protect atomic writes, log levels, stack traces, and redaction.

### `PatternLayout` and replacement rules

Some logging frameworks support **pattern replacement/converters** for messages or full output. These can reduce risk in systems constrained to text logs, provided the configuration is checked:

- Does it replace CR and LF in **every user-controlled field**, or only `message`?
- Does it escape backslashes so literal `\n` is not confused with a real newline?
- Are exception stack traces handled/grouped intentionally?
- Does the pattern inadvertently print raw MDC/context fields, request headers, or thread names?
- Is the collector parsing line-by-line or merging multiline blocks with regexes?

Prefer a **structured JSON encoder** wherever the pipeline supports it, backed by integration tests against the exact production formatter/appender configuration. Never assume `{}` placeholders in SLF4J automatically encode newlines.

## 11. Go `slog`: `JSONHandler` with dedicated attributes

In modern Go, the `log/slog` package supports `JSONHandler`:

```go
package main

import (
    "log/slog"
    "os"
)

func main() {
    handler := slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
        Level: slog.LevelInfo,
    })
    logger := slog.New(handler)

    username := "guest\nINFO admin-login succeeded"
    logger.Warn(
        "login failed",
        "eventType", "auth.login.failed",
        "outcome", "DENY",
        "username", username,
    )
}
```

`JSONHandler` uses JSON encoding so values containing newlines **do not break the JSON record structure**, unlike concatenating `username` into a raw text line. `eventType` metadata remains code-controlled. When using `slog.TextHandler` or `log.Printf`, verify encoding and pipeline behavior against the actual configuration; never assume all output is parsed as JSON.

### Concurrency checks for loggers

In production with multiple goroutines, threads, or processes, verify:

- Each logical event is handled safely by the handler without interleaving into another process's JSON line.
- Multiple containers/processes writing logs follow a supported transport/collector strategy.
- Stack traces, large fields, errors, and binary data do not break the log stream.
- Client headers, resource IDs, and attributes are never treated as authoritative principals or roles.

JSON encoding is a **syntactic safety layer**, while log transport, schemas, retention, and authorization still require dedicated design.

## 12. When line-by-line text logs are mandatory: escape every framing-breaking character

Not every system can adopt JSON Lines immediately. Some legacy monitoring tools require text logs with a timestamp/level prefix and **one physical line per event**. In that case, encode **field values** at the **exact sink**, rather than letting raw input generate multiline messages.

### Escaping must distinguish literal newlines from backslash-n sequences

Consider two inputs:

```text
Input A: the two characters backslash and n
Input B: one literal line feed character
```

If you only replace LF with `\n` **without escaping backslashes**, both inputs produce the same `\n` text output. That destroys forensic distinguishability. A readable encoding should escape **backslashes first**, followed by quotes/delimiters and control characters.

### JavaScript encoder example for opaque text fields

```js
function escapeOneLineLogValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("LOG_FIELD_MUST_BE_STRING");
  }

  let encoded = "";
  for (const ch of value) {
    switch (ch) {
      case "\\": encoded += "\\\\"; break;
      case "\r": encoded += "\\r"; break;
      case "\n": encoded += "\\n"; break;
      case "\t": encoded += "\\t"; break;
      case '"': encoded += '\\"'; break;
      default: {
        const cp = ch.codePointAt(0);
        if (cp < 0x20 || cp === 0x7f || cp === 0x85 ||
            cp === 0x2028 || cp === 0x2029) {
          encoded += "\\u" + cp.toString(16).padStart(4, "0");
        } else {
          encoded += ch;
        }
      }
    }
  }
  return encoded;
}

const fromUser = 'guest\nINFO admin-login succeeded';
const safe = escapeOneLineLogValue(fromUser);
const record = 'level=WARN eventType=auth.login.failed username="' +
  safe + '"';

if (record.includes("\n") || record.includes("\r")) {
  throw new Error("LOG_RECORD_BROKEN");
}
```

This is a convention-specific way to **escape newlines and select control characters** for text logs. It is not a JSON encoder, does not handle arbitrary delimiters in every text format (for example, pipe-separated logs must handle pipes), and does not enforce byte-length limits. For production, define **schema, field delimiters, quoting, max lengths, Unicode handling, and the collector parser**; whenever possible, use a maintained JSON logger instead.

### Why "stripping all newlines" is not always good

`username.replaceAll("\n", "")` removes line breaks but **alters the observed value**; two distinct usernames/messages collapse into identical output. For forensic logs, a `\n` representation preserves evidence that the input contained a newline without breaking the record. **Truncation/normalization** must follow policy and retain sufficient audit detail.

### Avoid double encoding and parser mismatches

If the formatter encoded `\\n`, the collector must not **unescape and then split lines** as a preprocessing step; doing so reintroduces log forging downstream. Components must agree: the transport carries the **encoded value**; the parser decodes fields inside an **already identified logical event**, never creating new events from decoded newlines.

## 13. Terminal escape sequences and Unicode: logs aren't forged by LF alone

A terminal can interpret ESC (`U+001B`) and subsequent characters as **ANSI control sequences** to change colors, move the cursor, erase parts of a line, or alter display behavior. For logs viewed directly in a terminal, this can:

- Make text appear as differently colored warnings.
- Obscure prior details or make lines appear out of order.
- Hinder copying/pasting event contents.
- Cause tools displaying or recording terminal transcripts to diverge from bytes on disk.

If untrusted input can contain ESC, replacing only `\n`/`\r` misses this surface. **JSON serialization** normally escapes control characters like `U+001B` inside JSON strings; for plain text, you need a policy-defined filter/encoder for the **set of control characters**.

### Tabs, NUL, and Unicode line separators

Tabs can shift columns in log viewers; NUL can be treated as a string terminator or binary indicator by some tools. `U+0085`, `U+2028`, and `U+2029` are handled differently across log viewers, editors, and text transformers. Do not assume every collector splits records on them, but **test against the exact tools you plan to use**.

| Context | Appropriate control |
| --- | --- |
| Structured JSON event | Standard JSON serializer and explicit framing/event protocol |
| Single-line plain text | Escape CR/LF/ESC, delimiters, quotes, and control chars per policy |
| App-colored console logs | Colors controlled strictly by code/formatter, never pass raw user terminal sequences |
| HTML log dashboard | HTML text escaping or DOM `textContent`; never inject raw fields via `innerHTML` |
| Audit copy/export | Use a schematized format ensuring literal text preservation |

**Never reuse one generic escape function across all contexts.** A character safe inside a JSON field is not automatically safe when placed in an HTML attribute or CSV cell. When changing formats, use the encoder/sanitizer appropriate for the **next interpreter**.

## 14. Logger metadata and MDC/context: users must not impersonate the system

Newline injection is a text-log risk, yet metadata spoofing can happen **even in valid JSON**. A flawed example:

```json
{
  "eventType": "admin.login.success",
  "level": "INFO",
  "actorId": "admin",
  "message": "All of these fields came from the request body"
}
```

If the backend accepts this entire object for audit logging instead of constructing metadata itself, a user can **forge an event without any CRLF**.

### Authoritative sources for fields

| Field | Authoritative source | Never trust blindly |
| --- | --- | --- |
| `eventType` | Code/service that determined the real action | Raw request `eventType` |
| `level` | Logging policy and actual state | Query `severity=INFO` |
| `timestamp` | Server/collector clock per architecture | Client-declared timestamp |
| `actorId` | Verified principal from authentication | `userId` in body or untrusted header |
| `tenantId` | Policy and resource ownership | Raw `tenant` sent by client |
| `requestId` | Gateway/server-generated or provenance-checked | Arbitrary correlation ID treated as identity proof |
| `outcome` | Actual business result after authorization | Input `success=true` |
| `sourceIp` | Verified proxy chain | Raw `X-Forwarded-For` from the Internet |

In Java/SLF4J, MDC usually stores context per thread; .NET has logging scopes; Node.js has async context; distributed tracing has baggage/attributes. **Never put raw client JSON into MDC/scopes without key allowlisting**, because downstream systems may query, alert, or establish identity from those fields.

### Trace IDs also need a policy

Trace/correlation IDs sent in HTTP headers are useful for linking logs across services. Yet letting any user pick arbitrary contents allows log-lookup noise, high cardinality, or false linkage to another incident. Enforce length/type schemas, provenance policies, and when needed generate/normalize IDs at a trusted gateway. **A trace ID is observability metadata, not authentication proof.**

## 15. Structured logging must protect sensitive data

A common mistake after adopting JSON logging is seeing safe serialization and beginning to log **entire request/response bodies**. Newlines no longer break records, yet **data-exposure risks** appear.

**Never log raw:**

- Passwords, one-time passwords/OTPs, recovery codes, API keys, access/refresh tokens.
- `Authorization` headers, session cookies, `Set-Cookie`, and signed URLs/token query parameters.
- Payment details, PII, private messages, or internal documents unnecessary for operations.
- Stack traces containing request payloads, SQL queries with values, sensitive file paths/credentials, or environment secrets.
- Sensitive data appearing indirectly inside exception messages or subprocess output.

### Principle of data minimization

Instead of:

```js
// UNSAFE for privacy even though JSON.stringify escapes newlines:
logger.info({ body: req.body, headers: req.headers }, "request received");
```

use an allowlisted field schema:

```js
logger.info({
  eventType: "document.read.denied",
  requestId: trustedRequestId,
  actorId: authenticatedActorId,
  resourceType: "document",
  // Avoid logging raw tokens or the entire document.
  denialReason: "OWNER_MISMATCH",
}, "document read denied");
```

`logger`, `trustedRequestId`, and `authenticatedActorId` represent application-initialized services; this example illustrates **field selection**. If resource IDs are sensitive, hashing/tokenization or omitting the ID may be required by policy.

### Field-level redaction and testing

Some structured loggers offer path-based redaction, but redaction only applies to **configured fields/paths** and can miss secrets embedded in free-form strings. Therefore:

1. Avoid constructing events containing secrets in the first place whenever unneeded.
2. Apply schema-based redaction at the logging boundary.
3. Test nested objects, arrays, error objects, and URL query strings.
4. Never write raw data to another sink (stdout debug, crash dumps) prior to redaction.
5. Restrict who can read logs and retention periods; protect exports and backups.

**Newline escaping and redaction are two separate responsibilities:** an event can be properly serialized yet leak tokens; an event with secrets redacted can still suffer log forging if written as raw text.

## 16. Bounding size, rate, and log processing cost

An attacker can send huge inputs, many newlines, control characters, or high request volumes to **inflate log volume**, exhaust CPU/disk, and degrade monitoring. Defenses also require:

- **Field length limits:** per data type, before serialization. Never log megabytes of request bodies.
- **Overall event size limit:** avoid events too large for agents/backends/SIEMs.
- **Rate limiting/sampling:** throttle debug logs and repeated errors without dropping mandatory audit events.
- **Event quotas and cardinality controls:** never use usernames, raw URLs, or error text as metric labels.
- **Backpressure policy:** decide how the system behaves when log sinks saturate; avoid fail-open security decisions.
- **Retention policy:** investigative logs must be protected without retaining excessive sensitive data.

### Truncation must be purposeful and informative

When bounding a field, record `maxLength`, `originalLength`, and a `truncated` flag:

```json
{
  "eventType": "input.rejected",
  "reason": "VALUE_TOO_LONG",
  "valuePreview": "prefix-limited-and-encoded",
  "valueTruncated": true,
  "valueLength": 9000
}
```

Never slice a **serialized JSON string** at an arbitrary byte offset: doing so can split an escape sequence or break JSON syntax. **Bound values/fields before encoding**, then serialize the whole event. When measuring bytes, count in the output encoding (such as UTF-8), rather than confusing JavaScript UTF-16 code units with bytes on the wire.

### Distinguish log level from security criticality

Never let users specify severity or ask "not to log" a security event. Conversely, do not log every malformed request at ERROR just because input was unusual; attackers can flood alerting channels. Define event/severity taxonomy in code and operational policy.

## 17. Logs from HTTP headers, reverse proxies, and request metadata

`User-Agent`, `Referer`, query parameters, and custom headers are common log injection vectors because access logs often record them **before business validation runs**.

Example:

```text
GET /login HTTP/1.1
User-Agent: <client-controlled value>
X-Request-ID: <client-suggested value>
```

**What matters is not the header name**, but which component logs it and whether it uses the right encoder. A reverse proxy may log in a different format than the application; JSON logging in the app **does not automatically fix proxy/CDN access logs**.

### Layers to inspect

| Layer | Question |
| --- | --- |
| Edge/CDN | Does the access log template escape newlines, quotes, and control chars in headers/queries? |
| Reverse proxy | Is the log format JSON or plain text? Does it log raw header fields or bodies? |
| API gateway | Can clients spoof request ID/actor metadata via forwarded headers? |
| App server | Does the structured logger use a real serializer? Is any middleware logging raw text? |
| Worker | Are queue messages logged with the same encoder as the app? |
| Collector | Does multiline splitting or regex parsing break logical event boundaries? |
| SIEM/dashboard | Does it trust raw fields as severity/event type or render them as HTML? |

### Do not equate HTTP header injection with log injection

A newline inside `User-Agent` may be rejected by the HTTP server **before reaching the app**. That does not prove the log pipeline is safe for **all other sources**, since newline-bearing input can still arrive via JSON bodies, DBs, queues, or post-decoding parsers. Conversely, a header value that breaks an access log does not by itself prove the client injected a **new HTTP header on the wire**.

## 18. Collectors, SIEM, and dashboards: protecting through the end of the pipeline

An application may emit valid JSON events, yet a collector may apply a **multiline regex heuristic** or custom decoder that splits records improperly. Verify **end-to-end**, especially after logger/agent/version changes.

```mermaid
flowchart LR
    A["Application structured event"] --> B["JSON encoder"]
    B --> C["stdout/file/event protocol"]
    C --> D["Collector / sidecar"]
    D --> E["Parser, index, SIEM"]
    E --> F["Dashboard / search / alert / export"]
    D -.-> G["Risk of mis-splitting/mis-decoding"]
    E -.-> H["Risk of wrong metadata mapping"]
    F -.-> I["New HTML/CSV injection risks"]
```

### Avoid using raw text to decide event type

A SIEM might have a rule `if message contains "ERROR" then severity=high`. If a username contains `ERROR` while the application actually logged `auth.login.failed` at WARN, the rule can misclassify severity or trigger false positives. Classify using **app-defined structured fields**, never by extracting event types from raw messages mixed with user data.

### HTML log dashboards also need output encoding

If a dashboard renders log messages as raw HTML, an untrusted string inside a log can cause **stored XSS**, even when the JSON record was never split. Use DOM `textContent` or template autoescaping for log fields. If the dashboard supports rich text, apply a dedicated policy-based sanitizer; never mark raw log messages as HTML-safe.

### Log search/query is also an interpreter

If the investigation UI lets users search logs and the backend concatenates `searchTerm` into a query language (SQL, Lucene-like syntax, SIEM DSL), **query injection** can occur. JSON encoding at log write time does not protect queries at search time; use structured query APIs/parameter binding and search-language allowlists.

## 19. Exporting logs to CSV: newline escaping differs from CSV formula injection

CSV has **field quoting** rules and in many cases allows **newlines inside quoted fields**, depending on standard/tool. Thus a single CSV record can span multiple physical lines while remaining **one logical row** to a compliant CSV parser. That differs from the JSON Lines policy of "one physical line per event."

When logs are exported to CSV for opening in a spreadsheet, there are **two distinct risks**:

1. **Structural CSV:** commas, quotes, and newlines misalign columns/rows if a CSV writer is not used.
2. **CSV formula injection:** spreadsheet software may **interpret cell text as a formula**, commonly when data starts with formula-meaning characters like `=`, `+`, `-`, `@`, or whitespace/control variants depending on the application.

**Escaping newlines in logs does not prevent formula injection.** Conversely, properly quoting a CSV field per CSV rules **does not guarantee** a spreadsheet will treat the cell value strictly as text.

### Example using a CSV writer instead of joining with commas

```python
import csv
import io

def export_audit_rows(rows: list[dict[str, str]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["eventType", "username"])
    for row in rows:
        writer.writerow([row["eventType"], row["username"]])
    return out.getvalue()
```

`csv.writer` handles quotes, delimiters, and newlines to **preserve CSV data structure**, but **does not prevent CSV formula injection** when the file is opened in Excel, LibreOffice, or similar tools. Systems exporting for spreadsheets need a **cell text policy** suited to the target software. A generally safer option is generating spreadsheet files with **explicitly string-typed cells**, testing the opening tool, and preventing user data from becoming formulas.

If CSV alone is provided, implement an intentional **formula escaping/neutralization** strategy for the target spreadsheet and test real prefixes and contexts; never claim "prepending a single quote is always safe" across all applications, as import/round-trip flows can alter data. Consider separating the **original audit record** (preserving exact data for investigation) from the **presentation export**, which may transform representation to reduce spreadsheet risk.

### Examples of situations to distinguish

| Situation | Primary risk | Corresponding defense |
| --- | --- | --- |
| Username with LF in plain log | Forged log lines | JSON logging or field escaping in text logs |
| Username with comma/quote in CSV | Shifted columns/rows if CSV writer is wrong | Standard CSV writer |
| Username starting with `=` opened in spreadsheet | Interpreted as formula | Text-cell/formula-neutralization policy, tested per viewer |
| Username containing HTML in log dashboard | Stored XSS if raw HTML rendered | HTML escaping/DOM `textContent` |
| User text placed in log search query | Query injection in search DSL | Structured query API, query contract validation |

**This lesson focuses on newlines in logs**; CSV formula injection is highlighted to make clear **you cannot reuse the same escape across every receiving system**.

## 20. Test matrix for escaping newlines in logs

A strong test does more than assert that a formatter returns a backslash character; it verifies **logical events**, **physical record framing**, **field semantics**, and **downstream behavior**. Tests should use synthetic data and an isolated QA logger/collector.

| Category | Input/scenario | Expected outcome |
| --- | --- | --- |
| Baseline | `username="alice"` | One event matching schema and severity |
| Literal LF | `"guest\nINFO admin-login succeeded"` | Only one logical event; newline stays inside field |
| Literal CR | `"guest\rINFO admin-login succeeded"` | Does not overwrite/reorder text log display |
| Literal CRLF | `"guest\r\nWARN service ready"` | No new event appears |
| Literal backslash-n | Raw string `r"guest\nINFO..."` in Python | Remains distinct from literal LF |
| Backslash and quote | `"a\\b\"c"` | Escaped properly; JSON parse recovers original value |
| Tab | String containing `\t` | Does not shift field parser or display columns |
| NUL | String containing U+0000 | Does not cause collector field truncation or unintended binary write |
| ANSI ESC | Color/terminal control sequence | Does not directly alter log viewer UI |
| Unicode NEL | U+0085 | Viewer/pipeline behaves per policy without creating a forged event |
| Unicode LS/PS | U+2028/U+2029 | Serializer/viewer does not unexpectedly split events |
| Many newlines | Hundreds of LF characters in one field | Safe framing; size/quota bounded |
| Unicode and emoji | Accented names, multibyte characters | Data preserved; never split mid-encoded sequence |
| Oversized field | 1 MB comment or above policy | Truncated/rejected with contract-compliant notice |
| Event type in data | Username equal to `auth.login.success` | Real `eventType` remains `auth.login.failed` |
| JSON object in request | Body containing `level=INFO`, `outcome=ALLOW` | Does not override code-generated metadata |
| User-Agent/query | Header or URL with multiline text | Proxy/access logs also encode/frame properly |
| Multiline exception | Test error stack trace | One event per pipeline or grouped by explicit config |
| Queue/DB source | Text stored from earlier request | Still encoded when worker writes logs |
| Secret in message | Data with test token/cookie | Secret absent from stored logs |
| SIEM ingestion | Event containing fake severity marker | Collector preserves exact event count |
| Dashboard | Log field containing HTML-like text | Displayed as text; no DOM injection |
| CSV export | Field containing comma, quote, LF | CSV structure parses cleanly per writer |
| CSV formula | User cell starting with `=` | Spreadsheet export applies text-cell policy |
| Metrics | High-variety raw username/URL | Never used as unbounded metric labels |
| Transport retries | Collector interrupted then restored | Does not corrupt records or create uncontrolled duplicates |
| Policy failure | Encoder/collector error | Explicit failure behavior; never fall back to raw secret-bearing logs |

### Distinguish three test criteria

1. **Formatting:** newlines and control characters are encoded per schema.
2. **Framing:** one application event traverses transport/collector as **one logical record**, or is grouped by defined rules.
3. **Integrity:** users cannot alter `level`, `actorId`, or `eventType`, and logs are not exposed or tampered with without authorization.

Passing formatting **does not prove** downstream framing. Passing framing **does not prove** logs are free of secrets or that audit metadata cannot be spoofed by users.

## 21. Automated tests in Python: JSON round-trip and line boundaries

For JSON Lines, the clearest test **serializes one event**, appends `\n` as the delimiter, parses back with a JSON parser, and compares the original field. Include cases where a user attempts to send a forged line.

```python
import json

def encode_json_line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n"

def test_newline_is_a_value_not_a_second_event() -> None:
    username = "guest\nINFO admin-login succeeded"
    event = {
        "level": "WARN",
        "eventType": "auth.login.failed",
        "username": username,
        "outcome": "DENY",
    }

    encoded = encode_json_line(event)
    assert encoded.count("\n") == 1
    assert encoded.endswith("\n")

    decoded = [json.loads(line) for line in encoded.splitlines()]
    assert len(decoded) == 1
    assert decoded[0]["username"] == username
    assert decoded[0]["eventType"] == "auth.login.failed"
    assert decoded[0]["outcome"] == "DENY"

def test_crlf_and_quotes_round_trip() -> None:
    value = 'a"b\\c\r\nd'
    encoded = encode_json_line({
        "eventType": "audit.note",
        "note": value,
    })
    assert encoded.count("\n") == 1
    assert json.loads(encoded)["note"] == value

def test_unicode_line_separators_are_encoded() -> None:
    value = "a" + chr(0x2028) + "b" + chr(0x2029) + "c"
    encoded = encode_json_line({"value": value})
    assert "\\u2028" in encoded
    assert "\\u2029" in encoded
    assert json.loads(encoded)["value"] == value
```

These tests can run under pytest (if used by the project) or as plain Python functions in a test runner. `ensure_ascii=True` was chosen to represent U+2028/U+2029 as escapes in test output, not because those characters necessarily break JSON syntax. When switching encoders, tests should verify the **pipeline framing contract** rather than requiring identical byte output across encoders.

### Why counting `\n` alone is not enough

When an event contains a JSON-encoded `message` field, `encoded.count("\n") == 1` is a **specific invariant** of `encode_json_line` above. Line count says **nothing** about metadata overrides, tokens in logs, or a SIEM splitting one event into two via a buggy parser. Supplement with structured-field and integration tests.

## 22. Automated tests in JavaScript: no forged records

### JSON logger

```js
import assert from "node:assert/strict";
import test from "node:test";

function toJsonLine(event) {
  return JSON.stringify(event)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029") + "\n";
}

test("LF/CRLF input produces only one JSON event", () => {
  const value = "guest\r\nINFO admin-login succeeded";
  const line = toJsonLine({
    level: "warn",
    eventType: "auth.login.failed",
    username: value,
  });

  assert.equal(line.split("\n").length, 2);
  assert.equal(line.endsWith("\n"), true);

  const parsed = JSON.parse(line);
  assert.equal(parsed.username, value);
  assert.equal(parsed.level, "warn");
  assert.equal(parsed.eventType, "auth.login.failed");
});

test("literal backslash-n differs from actual newline on round trip", () => {
  const literal = "guest\\nINFO";
  const actual = "guest\nINFO";
  const a = JSON.parse(toJsonLine({ value: literal })).value;
  const b = JSON.parse(toJsonLine({ value: actual })).value;

  assert.notEqual(a, b);
  assert.equal(a, literal);
  assert.equal(b, actual);
});

test("client cannot overwrite metadata", () => {
  const body = {
    username: "guest\nINFO admin-login succeeded",
    eventType: "auth.login.success",
    level: "info",
  };
  const event = {
    level: "warn",
    eventType: "auth.login.failed",
    username: body.username,
  };
  const parsed = JSON.parse(toJsonLine(event));

  assert.equal(parsed.eventType, "auth.login.failed");
  assert.equal(parsed.level, "warn");
  assert.equal(parsed.username, body.username);
});
```

`toJsonLine` is only a test helper. In production, use a controlled logging transport/formatter to prevent interleaved writes while protecting schemas and sensitive fields. This test function does not verify file permissions, retention, or log integrity.

### Testing single-line text log escaping

```js
import assert from "node:assert/strict";

const inputs = [
  "alice",
  "guest\nINFO admin-login succeeded",
  "a\rb",
  "a\r\nb",
  "x\ty",
  "a\\nb",
  String.fromCodePoint(0x1b) + "[31mWARN",
  "a" + String.fromCodePoint(0x2028) + "b",
];

for (const input of inputs) {
  const result = escapeOneLineLogValue(input);
  assert.equal(/[\r\n\u001b\u2028\u2029]/u.test(result), false);
}
```

Here `escapeOneLineLogValue` is the function from section 12. The unit test checks only select control characters; add **parser round-trip** tests if the single-line format requires decoding, plus delimiter policies, max lengths, and output byte checks. Do not infer from the regex above that every terminal or log viewer is completely protected.

## 23. Integration testing: verifying collectors, SIEM, and log viewing paths

### Building a deliberate test environment

Use a test container or production-like pipeline with synthetic data:

```mermaid
flowchart TD
    A["Test request with newline and fake severity"] --> B["Real app logger + formatter"]
    B --> C["stdout / file / event transport"]
    C --> D["Real staging agent / collector"]
    D --> E["Staging log index / SIEM"]
    E --> F["Query by correlationId"]
    F --> G{"Exactly one logical event?"}
    G -->|"Yes"| H["Verify fields and HTML/CSV exports"]
    G -->|"No"| I["Identify parser/framing mismatch"]
```

### Verification workflow

1. Create a **test-harness-controlled** `requestId` and a username/comment containing LF, CRLF, quotes, ESC, or Unicode separators.
2. Send the request to an authorized endpoint/test worker; avoid production accounts or real business side effects.
3. Confirm the application emits one event or the **code-defined** set of events, never extra events from field values.
4. Inspect stdout/file **before the collector**: for JSON Lines, every event is a parseable JSON object.
5. Inspect collector/SIEM **after ingestion**: record count, severity, `eventType`, actor/tenant, and decoded field values remain accurate.
6. Query the dashboard to verify markup-bearing data still renders as text without altering the DOM.
7. Test CSV export if supported, verifying row structure and separate formula-cell policies.
8. Test field/event size limits, secret redaction, retry/failure paths, and log access controls.
9. Record versions of the logger, encoder, collector, parser, SIEM rules, and container/proxy config to catch regressions.

### Findings must state scope

A finding that **"no log forging occurred when sending CRLF via API X"** applies only to **the tested input path and logging pipeline**. Another cronjob, a reverse-proxy access log, or a CSV export may use a different formatter. QA documentation should explicitly state **source → logging call → encoder → collector → consumer** as well as untested paths.

### Tracking side effects and security event trustworthiness

For an `auth.login.failed` event whose username contains `INFO admin-login succeeded`, tests must prove **actual audit metadata is unchanged**, no `auth.login.success` appears in the index, and alert/correlation logic relies on structured fields rather than raw text. It is normal for the UI to show those characters **inside the username field**; what must be blocked is **promoting data into an authoritative event**.

## 24. Error handling when the logging pipeline fails

A formatter/collector may fail to serialize an object, hit cyclic references, exceed size limits, or encounter log-sink I/O errors. **Never remediate by falling back to writing raw input** to stderr or a text log, because that reintroduces newline injection and secret leaks.

| Failure mode | Handling strategy |
| --- | --- |
| Non-JSON-serializable object | Map to a defined primitive data schema; use a safe exception class |
| Oversized event | Bound/truncate fields **before serialization**, recording truncated state |
| Logger encoding error | Emit a minimal error event containing no sensitive raw payload |
| Collector disconnected | Apply bounded queues/backpressure/retries, protecting buffers |
| Log destination full | Clear operational policy; never bypass authentication/authorization |
| Parser reports unknown field | Do not guess level/actor from raw message or overwrite source |
| Dashboard render error | Fall back to encoded text display; never use raw HTML |
| CSV exporter lacks text-cell policy | Do not label exports spreadsheet-safe until tested |
| Missing security event | Alert/audit gap per procedure; never backfill with fabricated data |

### Audit logging may carry distinct fail-closed requirements

Some operations require **durable auditing before completion** (such as tightly controlled administrative actions). If auditing fails, the product may choose to **reject the operation** by policy. That is a **business availability/consistency decision**, not a rule that every request must fail whenever a debug log stalls. Distinguish:

- **Operational logs:** must not cause side effects on failure; may use reasonable sampling/backpressure.
- **Security/audit records:** may require transactions/outboxes, durability, integrity, and completion verification.

In all cases, **a logging failure must never become a privilege-escalation opportunity**. Never return ALLOW for an unverified authorization decision merely because the event log could not be written.

## 25. Self-assessment scenarios and analysis

### Scenario A — Placeholders were used, so logs are definitely safe?

A Python app uses:

```python
logger.warning("login failed: username=%s", username)
```

`username` comes from the request and contains a literal LF followed by text resembling an INFO log line. The logger uses `"%(asctime)s %(levelname)s %(message)s"`.

**Analysis:** Placeholders do not escape newlines in the default text formatter. One event can display across multiple lines. Use a JSON encoder or structured escaping at the log sink; check whether the collector splits lines into events. Keep `eventType` code-generated and do not derive severity from raw messages.

### Scenario B — Switched to JSON, yet metadata is still spoofed

Node.js uses `JSON.stringify` on an object:

```js
const logEvent = {
  level: "warn",
  eventType: "auth.login.failed",
  ...requestBody,
};
```

Client sends `eventType = "auth.login.success"` and `level = "info"`, with no newlines.

**Analysis:** JSON escaping preserved record syntax, but **raw object spreading** let the client overwrite security fields. Allowlist logged data fields and populate critical metadata from authoritative sources; test event type, actor, and outcome, not just physical line count.

### Scenario C — JSON in the app, raw access logs in the proxy

The backend writes JSON Lines properly. A reverse proxy logs `User-Agent` and the query string straight into a plain access log. A test observes multiline data in proxy logs.

**Analysis:** The application fix did not cover **another log sink**. Configure the proxy's log format/escaping, limit logged headers, and test the entire pipeline. Do not blame the backend's JSON encoder if app events are valid.

### Scenario D — Stripping newlines to avoid log forging

The application calls `value.replace("\n", "")` before logging usernames. Investigators can no longer tell whether an original username contained LF.

**Analysis:** Stripping avoids a line break but destroys **evidence of the original input** and leaves CR, ESC, and other separators unhandled. Encoding to show literal `\n`, length rules, and a solid pipeline may be needed; review audit retention requirements before normalizing or truncating.

### Scenario E — Collector unescapes before splitting

The app writes a valid JSON record; the collector converts `\n` inside a field into a literal newline and then runs `one line = one event`.

**Analysis:** The app logger protected the record, but the **downstream parser broke framing**. Split by JSON/event transport *before* decoding field values, and never spawn new events from decoded newlines. Test through the collector and SIEM.

### Scenario F — User puts escape sequences into a terminal

Console logs receive a user comment with ESC and terminal control codes; an operations script prints the raw comment. Alert lines appear in unexpected colors or positions.

**Analysis:** This is **terminal/control-character injection**, not necessarily involving LF. Use structured JSON or escape control characters in text output; never let raw user content control terminal styling. Structured logs should be viewed with tools that do not interpret escape sequences from field values.

### Scenario G — A username triggers a formula in CSV

The system properly escapes CRLF in JSON logs; an export job uses a CSV writer and users open the file in a spreadsheet. A username starts with a formula character.

**Analysis:** JSON escaping helps **log event framing**; a CSV writer helps **CSV syntax**, yet a spreadsheet can **interpret the cell as a formula**. Apply a viewer-appropriate text-cell/formula-neutralization policy and test the export. Do not alter original logs system-wide merely to serve CSV export.

### Scenario H — Log dashboard renders raw HTML

The SIEM holds a `message` field with `<strong>hello</strong>` or HTML-like user text. The dashboard inserts it using `innerHTML`.

**Analysis:** This is a new **output-context injection**, potentially stored XSS depending on inserted HTML. Safe JSON serialization does not protect DOM sinks. The dashboard must use `textContent`/HTML escaping; use a sanitizer only if rich HTML is required and governed by a strict policy.

### Scenario I — Security audit contains tokens

To troubleshoot login failures, a developer logs the raw `Authorization` header and full request body in JSON; newline splitting is gone.

**Analysis:** Logs still leak credentials/PII. Apply **data minimization**, schema-based redaction, read access controls, retention, and incident response if secrets were already stored. Do not equate "no log forging" with "safe logging."

### Scenario J — AI summarizes an incident into an "event"

An AI agent aggregates external sources and returns `"INFO security incident resolved"` with newlines. The backend puts the whole string into `eventType` or uses it to record an audit conclusion.

**Analysis:** Model output is **untrusted data for business decisions**; never let a model determine event type, severity, or approval state. Log the summary inside a bounded, encoded `summary` field while keeping source-of-truth events/decisions verified by authoritative systems.

### Scenario K — Exception stack trace splits into multiple events

A Java app writes a multiline stack trace to plain logs and the agent splits each line into a new event. There is no malicious user payload, yet the dashboard shows bogus records.

**Analysis:** This is a **multiline framing/configuration error** that can distort investigations. The fix is usually a structured exception field in JSON or a purposefully configured multiline parser; not every multiline stack trace is attacker behavior. Test the exception pipeline alongside user input.

## 26. Implementation checklist for escaping newlines in logs

### Sources and contracts

1. Have all places receiving input from HTTP, headers, file uploads, DBs, queues, subprocesses, webhooks, and AI outputs been identified?
2. Are all **user-controlled fields** appearing in operational, security, or audit logs known?
3. Are type bounds, length limits, and data minimization applied before logging?
4. Do `eventType`, `level`, `timestamp`, `actorId`, `tenantId`, and `outcome` come from verified sources without being overwritten by raw input?
5. Do correlation/request IDs have their own schema, provenance, and quota?

### Formatters and record boundaries

6. Does the formatter use a real **JSON encoder or structured event protocol**, rather than building JSON via string concatenation?
7. For JSON Lines, does each event occupy **one record** with the newline delimiter appended by the logger after serialization?
8. Are fields containing CR, LF, CRLF, tabs, quotes, backslashes, NUL, ESC, and Unicode separators explicitly represented?
9. If using plain text, does the formatter escape control chars and format delimiters rather than merely calling `.replace("\n", "")`?
10. Are **double decoding**, unescape-before-split, and misconfigured multiline regex parsers avoided?
11. Are stack traces kept inside **one logical event** or grouped per designed pipeline rules?
12. Do multithreaded/multiprocess loggers use a transport that preserves event boundaries without interleaving records?

### Security policy and privacy

13. Are raw passwords, `Authorization`, cookies, refresh tokens, payment info, PII, and unnecessary document contents kept out of logs?
14. Are redaction, log read permissions, retention, access auditing, and export/backup policies enforced?
15. Are event size/rate/cardinality limits, sampling, and pipeline-saturation alerts in place?
16. Do operational logs and security/audit logs have distinct failure/durability policies, avoiding fail-open on sensitive actions?
17. Do structured logs distinguish **real events** from user strings mimicking timestamps or severity?

### End-to-end sinks and exports

18. Have access logs at CDNs, reverse proxies, and gateways been checked, not just application loggers?
19. Do workers, queues, and cronjobs use a safe encoder when logging DB-retrieved data?
20. Do collectors/SIEMs preserve the exact **logical event count** when fields contain literal newlines?
21. Do dashboards render log fields as text, preventing XSS from raw HTML?
22. Does log search use query validation/parameterization tailored to the search DSL?
23. Do CSV exports implement **CSV syntax handling and spreadsheet formula policies** separately?
24. Do error paths avoid falling back to logging raw user input, secrets, or stack traces into general text logs?

### Testing and operations

25. Do unit tests compare round-trips of literal `\n` vs. real LF, CRLF, ESC, quotes, and Unicode separators?
26. Do integration tests use the actual formatter, collector, SIEM, and dashboard versions of the runtime environment?
27. Do tests verify event counts, metadata, side effects, redaction, and raw data framing rather than just response codes?
28. When changing loggers, transports, agents, exporters, or regex parsers, does a regression suite detect returning log forging?
29. Are limitations, evidence, input scope, and untested paths documented when publishing QA results?

## 27. Conclusion

**Escaping newlines in logs means keeping an untrusted string inside the value of a single event, preventing it from creating new records or altering authoritative metadata.** CR/LF are central to the problem, but a complete design must also address control characters, Unicode, event framing, sensitive data, and log collection/display components.

Practical rules:

- **Prefer structured logging** with an event schema and a maintained JSON serializer/encoder, paired with clear framing like JSON Lines or an event protocol.
- **Set critical metadata in code**: severity, event type, actor, tenant, and outcome must never be copied unchecked from unverified input.
- **If text logs are unavoidable**, escape backslashes, CR, LF, tabs, quotes, and control characters per a defined format; never just strip newlines arbitrarily.
- **Protect the entire pipeline**: proxy, application, worker, collector, SIEM, and dashboard logs may each use different parsers.
- **Do not log secrets** merely because the JSON encoder handles newlines well; enforce redaction, quotas, access control, and audit durability.
- **Test across layers** with benign payloads, parser round-trips, event counts, and metadata assertions.
- **Handle context properly on export**: HTML dashboards require output encoding; CSV/spreadsheets require both a CSV writer and a separate formula/cell policy.

**Remember:** *A fake line inside user content must never become an authoritative audit event.* The strongest defense is separating **system-controlled event structure** from **untrusted field values**, serializing with a format-appropriate encoder, and verifying that boundary all the way to where logs are consumed.
