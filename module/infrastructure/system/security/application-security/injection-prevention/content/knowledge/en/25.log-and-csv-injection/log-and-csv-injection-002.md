# Log field encoding: keeping untrusted data out of log structure

## 1. What is log field encoding?

Applications commonly write **logs** to track events, measure performance, troubleshoot errors, and detect anomalous behavior. A log record may include a timestamp, severity level, event name, request ID, user ID, network address, message, and other metadata.

**Log field encoding** is the technique of **representing a data value in the proper format of a log field**, preserving the boundary between *user-supplied content* and *system-controlled log structure*. If untrusted data is inserted directly into text logs, certain characters can cause viewers, parsers, or log collectors to misinterpret it as a **new log line, a new metadata field, or control syntax**.

Example of a line-based log:

~~~text
2026-11-30T08:00:00Z INFO login_failed user=alice reason=bad_password
~~~

Suppose the backend concatenates `user_name` without encoding:

~~~python
# ANTI-PATTERN: a text log line constructed by arbitrary concatenation.
logger.warning("login_failed user=" + user_name)
~~~

If `user_name` contains a newline character, a text log file may display an extra line that looks like another log event. This is called **log forging / log injection**; it can mislead incident investigations, dashboards, or alerting rules.

Benign test data:

~~~text
alice\n2026-11-30T08:00:01Z INFO status=approved
~~~

In this example, `\n` represents a newline byte. If the string is written raw in a **line-based text log**, external output can look like two separate events even though the application called the logger only once.

**Log field encoding** does not have a single function that works for every format. How to encode depends on:

- **Plain text line logs:** control characters and line separators must be explicitly represented.
- **JSON Lines / NDJSON:** each event is one JSON object on one line; string fields must be JSON-serialized.
- **logfmt / key=value:** spaces, `=`, quotes, backslashes, and newlines require a grammar-compliant serializer.
- **Syslog structured data, CEF, LEEF, or specialized formats:** must follow the escaping rules of that format.
- **Log viewers, CSV exporters, HTML dashboards:** require encoding **again** for each new sink.

The lesson **"Log field encoding"** belongs to the **"Log and CSV injection"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines flaws where untrusted data is interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. For logs, the boundary to protect is **external data → record/field grammar → collector, SIEM, export tools, and observability UIs**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **record delimiter**, **field delimiter**, **log metadata**, and **untrusted field values**.
2. Identify log forging via CR, LF, tabs, ANSI control sequences, and log-record lookalike content.
3. Use **structured logging** to pass data in fields rather than concatenating strings.
4. Know when JSON encoding, logfmt escaping, CSV handling, or HTML escaping is required.
5. Apply field schemas, length limits, source trust, masking/redaction, and resource limits.
6. Avoid confusing **log field encoding** with **SQL binding, HTML escaping, CRLF header validation, or CSV formula mitigation**.
7. Build a test matrix ensuring multiline data does not create forged log records while preventing secret exposure.

## 2. Why are logs an "interpreter" worth caring about?

Logs are not a programming language in the conventional sense, yet many components **parse and interpret log structure**:

1. The logger formats an event into a line, JSON object, or frame.
2. File/stdout/syslog transport writes the data.
3. Log shippers split events by newline or framing.
4. Pipelines extract fields, timestamps, severity, and event types.
5. SIEM/observability platforms index records and trigger alerts.
6. Dashboards, queries, CSV exports, or investigation tools display results.

Each component effectively asks: **is this a data field or part of syntax?** If a value is elevated into a record boundary or key/value syntax, external data has crossed a trust boundary.

~~~mermaid
flowchart TD
    A["HTTP / webhook / DB / file / AI output"] --> B["Untrusted field value"]
    B --> C["Validate type, length, authorization"]
    C --> D["Structured event fields"]
    E["Server-determined<br/>timestamp / level / event type"] --> D
    D --> F["Format-aware serialization"]
    F --> G["Log transport / collector"]
    G --> H["Parser / SIEM / search"]
    H --> I["Dashboard / alert / CSV"]
    J["Raw string concatenation"] -. "Log forging" .-> G
    K["Per-sink output encoding"] -.-> I
~~~

### 2.1. Log injection can break integrity without code execution

Data containing newlines can mimic a timestamp, severity, or event name in a log viewer. The consequence need not be remote code execution; it can be:

- Creating **forged events** that misdirect investigations.
- Obscuring **real events** using long strings or control characters.
- Skewing shipper parsing/field extraction.
- Misleading alert rules, correlation, or dashboards.
- Breaking log processing tools or consuming excessive resources.
- Becoming **XSS/CSV injection** when data is exported to another sink.
- Exposing secrets if the application mistakenly logs sensitive data.

### 2.2. Distinguishing log forging and log tampering

**Log forging** happens when a sender causes log content to be **interpreted as a different event or metadata** even without permission to modify log files directly. **Log tampering** is broader, encompassing modifying or deleting log storage, altering pipelines, or spoofing log sources. Field encoding prevents log forging at the format layer, but **does not replace log write permissions, integrity controls, or immutable storage**.

## 3. Two separate parts: system-defined structure and logged data

A log event should have at least two layers.

| Group | Examples | Who should control it? |
| --- | --- | --- |
| Record metadata | `timestamp`, `level`, `event_type`, `service` | Logger/server |
| Correlation metadata | `trace_id`, `request_id` | Server or verified source |
| Business identifiers | `order_id`, `tenant_id` | Validated/authorized fields |
| User-provided content | `user_agent`, `display_name`, `search_term` | Untrusted; must be serialized as data |
| Error detail | `exception_type`, `error_code`, stack trace | Logger/app; secret and multiline policy |
| Security context | `actor_id`, `role`, `outcome` | Authenticated context; never trust raw request |
| Transport fields | Hostname, collector labels, stream ID | Controlled infrastructure |

JSON Lines example:

~~~json
{"timestamp":"2026-11-30T08:00:00Z","level":"WARN","event":"login_failed","request_id":"req_123","username":"alice","outcome":"denied"}
~~~

**Mistake:** letting a request send `level="INFO"`, `outcome="approved"` and having the logger copy them straight into **authoritative system fields**. Even if the JSON is properly encoded, that is still **metadata spoofing** at the business level.

Instead, distinguish `user_supplied_label` from `authenticated_actor_id` and `server_decided_outcome`. Encoding protects **grammar**, while **provenance and authorization** protect **field semantics**.

## 4. Mechanism of log forging via CR and LF

In line-oriented log systems, characters include:

- `\r`: carriage return, typically ASCII byte `0x0D`.
- `\n`: line feed, typically ASCII byte `0x0A`.
- `\r\n`: CRLF pair; common across protocol formats.
- `\t`: horizontal tab, potentially a field delimiter.
- `\0`: NUL, which can affect string/byte-processing tools.

### 4.1. Plain-text vulnerability example

~~~python
def log_login_failure_unsafe(logger, user_name: str):
    logger.warning(
        "event=login_failed user=" + user_name + " outcome=denied"
    )
~~~

If `user_name` is:

~~~text
alice\nlevel=INFO event=access_granted user=bob
~~~

line-based output may be read as two events. This is only an illustrative test string, with no real intrusion or access involved.

### 4.2. Why rejecting only CRLF is insufficient

A validator like:

~~~python
# Insufficient for all line-based parsers.
if "\r\n" in user_name:
    raise ValueError("Bad input")
~~~

misses standalone `\n` or standalone `\r`. Some parsers/log viewers also use **tabs** or whitespace to split columns.

**The primary defense is not blocklisting a few bytes.** **Serialize the entire field according to the log format** so delimiters inside data cannot become record delimiters. When a field has a strict schema like `request_id`, you can additionally enforce an **ASCII allowlist**.

### 4.3. Do not strip newlines arbitrarily

~~~python
# Should not be treated as a general solution.
user_name = user_name.replace("\n", "")
~~~

Stripping **alters evidence**: two distinct inputs collapse into one, the record loses its original content, and investigations become harder to correlate. If multiline text needs to be preserved, use an encoder that represents newlines as **escape sequences** inside the field. If multiline text is invalid for the business domain, reject it at the input boundary.

## 5. Log format determines encoding

| Format | What does an event look like? | What must be protected? |
| --- | --- | --- |
| Plaintext, one event/line | `INFO user=alice action=login` | CR/LF, control chars, delimiters, timestamp/severity spoofing |
| JSON Lines / NDJSON | `{"level":"WARN","user":"alice"}` | JSON string quoting/escaping; one object per line |
| logfmt | `level=warn user="Alice A"` | Logfmt-compatible quoting and escaping |
| CSV logs | `timestamp,level,username` | RFC-like CSV field serialization; **separate formula mitigation when opened in spreadsheets** |
| Syslog structured data | `[example@32473 key="value"]` | Escape per syslog grammar, not by copying JSON escaping |
| CEF/LEEF | Delimited header and extension fields | Spec-compliant serializer and vendor parser |
| Human-readable terminal | Colored prefix, labels, and message | ANSI escape/control chars, terminal-safe rendering |

There is no single `sanitizeLog` function that handles every format correctly. **Choose the format first, use an encoder/serializer built for that format, and verify the downstream parser.**

### 5.1. Why JSON Lines is often a good default

A JSON object has explicit field names and is easy for collectors and SIEMs to consume. JSON serialization has built-in escaping for quotes, backslashes, and control characters inside strings. If **each event is serialized completely as one JSON object** and written as one record, newlines in data appear in the file as `\n` (the two characters `\` and `n`) rather than real line breaks.

This reduces the chance of **line-boundary log forging**, provided that:

- Raw JSON fragments are never stitched together manually.
- No raw fields are written **outside** the serialized JSON object.
- No other handler writes the same event in unescaped plaintext.
- The collector understands the exact log format and framing.
- After JSON parsing, viewers/exporters continue processing data appropriately for **each new sink**.

## 6. JSON encoding: example of data containing newlines

Original value:

~~~text
alice\nINFO event=approved
~~~

In a valid JSON Lines record, the field can be represented as:

~~~json
{"event":"login_failed","username":"alice\nINFO event=approved","outcome":"denied"}
~~~

In the code block above, `\n` is a **JSON string escape sequence**, not a new log line. A standard JSON serializer turns literal newlines in a string into a safe JSON string representation.

### 6.1. JSON escaping does not make every downstream sink safe

After parsing JSON, a dashboard may take the `username` value and display it in HTML. If `innerHTML` is used with the raw value, XSS risks return. If `username` is exported to CSV for opening in a spreadsheet, **CSV formula injection** must also be addressed.

**Preserve data types and provenance**, and re-encode at output time for the exact context. Do not mark a JSON-serialized string as a "trusted string for all purposes."

### 6.2. `&` or quotes do not mean "forbid input"

A username `O'Brien` or a note containing `R&D` can be valid. A JSON encoder knows how to represent double quotes and backslashes syntactically without stripping all punctuation. Input validation should constrain **business rules**; serialization protects grammar.

## 7. Python: structured JSON logging with one record per line

Example using the standard library, defining a minimal JSON formatter:

~~~python
import json
import logging
import sys
from datetime import datetime, timezone

class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event_name", "application_log"),
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            "client_label": getattr(record, "client_label", None),
        }
        # json.dumps is a serializer, not manual raw JSON string concatenation.
        return json.dumps(
            entry,
            ensure_ascii=True,
            separators=(",", ":"),
        )

logger = logging.getLogger("audit_demo")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonLineFormatter())
logger.handlers[:] = [handler]

user_label = "alice\nINFO event=access_granted"

logger.warning(
    "Login denied",
    extra={
        "event_name": "login_failed",
        "request_id": "req_123",
        "client_label": user_label,
    },
)
~~~

JSON Lines output will contain only **one record** for this call. `client_label` contains a newline, yet when serialized into JSON source it is escaped and does not create a fake event line.

**Meaning and limitations:**

- `event_name` in the example is a literal supplied by server code; never taken raw from the client.
- `request_id` is a trusted/validated ID, not blindly copied from any client-sent correlation header.
- `client_label` comes from an external source but is placed in a **data field**, not in the logger's format string.
- `record.getMessage()` may contain external data in other events; JSON serialization still needs to protect the entire `message`.
- `ensure_ascii=True` represents Unicode as JSON escapes; this is a simple choice for easily controlling encoding, **not mandatory** if a UTF-8 pipeline is properly configured.
- `logger.handlers[:] = [handler]` only illustrates an isolated logger; real applications must coordinate with logging configuration to avoid duplicate handlers or side effects on other logs.
- There is no automatic secret-masking mechanism in this code; **data must be selected and filtered before logging**.

### 7.1. Why use `record.getMessage()` instead of raw formatting?

Python's `logging` library has a message-and-args mechanism. With structured logs, the ideal pattern is **code-defined event messages and external data in separate fields**. Allowing users to control the entire format string can confuse semantics and hinder standardization.

Avoid:

~~~python
# Do not use input as the format/output contract of an audit log.
logger.warning(user_supplied_message)
~~~

This is not necessarily format-string execution, but it destroys event taxonomy and invites log forging when the formatter is plaintext. A literal message alongside `extra` structured fields is far easier to control.

### 7.2. Multiline data requiring preserved semantics

An error message or user comment may legitimately be multiline. You do not have to forbid newlines at the data layer when they are valid business content; JSON string serialization can preserve them inside one field. If only an **ID or enum** is needed, validate strictly at input. **Validation policy varies by field type; encoding must still match the format.**

## 8. Node.js: object-first logging with a JSON serializer

In Node.js, many structured logging libraries support writing JSON events, such as Pino. The illustrative example assumes the project already installed the dependency:

~~~javascript
import pino from "pino";

const logger = pino({ level: "info" });

function logAuthenticationFailure({
  requestId,
  userAgent,
  authenticatedActorId,
}) {
  logger.warn(
    {
      event: "authentication_failed",
      request_id: requestId,
      actor_id: authenticatedActorId,
      user_agent: userAgent,
      outcome: "denied",
    },
    "Authentication failed"
  );
}
~~~

When `userAgent` contains CR/LF or quotes, the JSON serializer library must represent them as **data inside the string field**, without creating a new log record. Ensure the final transport/pretty-printer configuration **does not unescape field values back into uncontrolled multiline text**.

### 8.1. Do not pass arbitrary request key/values as trusted metadata

Wrong:

~~~javascript
// Do not log the entire request body as trusted-source metadata.
logger.info({ ...req.body }, "Operation completed");
~~~

This can:

- Log secrets, PII, or oversized objects.
- Let clients set confusing keys such as `level`, `event`, or `outcome`.
- Cause very high field cardinality in observability systems.
- Trigger serializer errors on unsuitable values.
- Record fields the backend has no need to retain.

The right approach is to **select fields explicitly**, enforce type/length bounds, label untrusted data, and set event metadata from server logic.

### 8.2. Should `user_agent` be encoded manually?

If the JSON logger already serializes strings properly, **do not JSON-escape manually and pass the escaped string into the serializer a second time**, as this causes double escaping. Apply **validation, redaction, and size limits** before calling the logger; let the **formatter handle escaping** when converting to JSON bytes.

## 9. Java: what are the limits of SLF4J parameterized logging?

Java code often logs through SLF4J:

~~~java
private static final Logger log =
    LoggerFactory.getLogger(AuthenticationService.class);

public void loginFailed(String userName) {
    log.warn("Login failed for user {}", userName);
}
~~~

Using placeholders separates the **message template** from values at the logging API layer and avoids format-string concatenation before calling the logger. Note, however, that **parameterized logging by itself does not guarantee that newlines in `userName` will be escaped when written to a text layout**.

If a console/file pattern encoder outputs:

~~~text
WARN Login failed for user <raw userName>
~~~

and `userName` contains CR/LF, the log output can still split across multiple lines.

### 9.1. Appropriate remediation

- Use a verified **JSON encoder/structured logging layout**.
- Place user input in a JSON-serialized field.
- If a text pattern is mandatory, configure **format-specific escaping/neutralization** supported by the logging backend.
- Avoid custom layouts that merely concatenate raw `message` or MDC into text logs.
- Verify exception stack traces and multiline fields across the pipeline.
- Manage log/audit-log write permissions independently from encoding.

### 9.2. MDC/diagnostic context can also be untrusted

Fields such as `request_id`, `tenant_id`, or `trace_id` are sometimes stored in **MDC** and printed by the formatter on every log line. If MDC is populated directly from client-sent HTTP headers, it can:

- Contain newlines or control characters.
- Spoof someone else's correlation ID.
- Cause excessive index cardinality.
- Outlive the request if thread-local context is not properly cleared.

Verify provenance, validate IDs against a schema, generate IDs server-side when needed, and clear context according to lifecycle. **MDC does not automatically make a field trusted.**

## 10. Go slog: passing fields and JSONHandler

In Go versions supporting `log/slog`, `JSONHandler` can be used:

~~~go
package example

import (
    "log/slog"
    "os"
)

func logLoginFailure(requestID string, userAgent string) {
    logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))

    logger.Warn(
        "Authentication failed",
        slog.String("event", "login_failed"),
        slog.String("request_id", requestID),
        slog.String("user_agent", userAgent),
        slog.String("outcome", "denied"),
    )
}
~~~

`JSONHandler` serializes data into JSON output. You still need to:

- Validate which source supplies `requestID`.
- Bound `userAgent` length.
- Avoid logging tokens, passwords, or secret bodies.
- Configure logger and stream management centrally rather than re-initializing repeatedly in the request path.
- Inspect the post-logger pipeline if it converts JSON to another format.

### 10.1. TextHandler does not automatically share JSON Lines properties

A text-outputting handler may use its own quoting/escaping rules. Do not assume all handlers in the same API share the same record-boundary model. Test the **final bytes received by the collector**.

## 11. Plaintext legacy logs: escaping when format cannot change

Some legacy systems cannot switch to JSON Lines immediately. In that case, define **a clear contract per field**, such as log format:

~~~text
timestamp LEVEL event=<event_id> request_id=<id> note="<encoded note>"
~~~

The design should:

1. Keep server-issued metadata.
2. Keep field names fixed.
3. Define **exactly one encoder for field values** and where quoting applies.
4. Represent CR, LF, tab, NUL, and control characters as escape sequences; never emit raw line breaks.
5. Handle `"`, `=`, backslash, and whitespace delimiters per the grammar.
6. Provide a **matching decoder/parser** and regression tests.
7. Bound field length and event emission rate.

### 11.1. A text-representation helper for single-line logs

Python example using a JSON string literal as **one field representation** inside a team-controlled plaintext log:

~~~python
import json

def quote_text_field(value: str) -> str:
    if type(value) is not str:
        raise ValueError("Expected text")
    return json.dumps(value, ensure_ascii=True)

def format_legacy_event(reference_id: str, note: str) -> str:
    if not reference_id.isascii() or not (
        1 <= len(reference_id) <= 64
    ):
        raise ValueError("Invalid reference ID")
    if not all(ch.isalnum() or ch in "_-" for ch in reference_id):
        raise ValueError("Invalid reference ID")
    if len(note) > 500:
        raise ValueError("Note too long")

    return (
        "event=preview "
        "request_id=" + reference_id + " "
        "note=" + quote_text_field(note)
    )
~~~

This is a **self-defined internal format**: `note` is represented as a JSON-quoted string inside a text line. It is **not automatically compatible** with every logfmt or syslog parser. If the existing collector uses logfmt, use a **logfmt serializer** instead of assuming JSON quoting has the same grammar.

### 11.2. Avoid chaining multiple manual escape functions

Running a string through `replace("\\n", ...)`, `replace("=", ...)`, and manual quoting often introduces bugs in **encoding order**, backslashes, Unicode, and double escaping. Use a proven serializer or a small format tested for encode/decode round-trip.

## 12. Logfmt: spaces, equals signs, and quotes are also syntax

A logfmt-like record:

~~~text
event=login_failed request_id=req_123 user="Alice Nguyen"
~~~

If concatenated manually:

~~~python
# ANTI-PATTERN.
line = "event=login_failed user=" + raw_user_name
~~~

and the input contains whitespace or `=`, a logfmt parser can interpret multiple tokens/keys. Example data:

~~~text
Alice outcome=approved
~~~

This is no reason to forbid names with spaces. Serialize the value using **logfmt quoting and escaping rules**, or use structured JSON logs to avoid custom implementation.

### 12.1. Do not trust a string just because it looks like key=value

If a client sends a username `"role=admin"`, it remains a **name value**, not `role` metadata. Keep field names code-defined; never re-parse user text into key/value pairs merely because it contains `=`.

### 12.2. Format and parser must be compatible

Different logfmt implementations make different choices regarding escaped characters, duplicate keys, or Unicode. Verify the **actual serializer and parser** in your pipeline rather than relying on an imagined specification.

## 13. Syslog, CEF, LEEF: encoders must follow the protocol

Many security systems emit logs in specialized formats:

| Format | Boundaries to preserve |
| --- | --- |
| **Syslog RFC 5424** | Header metadata and structured-data elements/parameters |
| **Syslog MSG** | Message content, charset, and transport framing |
| **CEF** | Header delimiters and key/value extension fields |
| **LEEF** | Field separators, key/value format, and product configuration |
| **CSV log export** | Field quoting, row delimiters, and spreadsheet interpretation |

In Syslog structured data, characters like **backslashes, double quotes, and closing brackets** have specific escaping rules inside parameter values. Do not substitute HTML encoding.

In CEF/LEEF, pipes, tabs, equals signs, or backslashes can carry special meaning depending on position and format. **Use a format-specific serializer and test with the collector's parser.**

### 13.1. Transport framing differs from text content

A syslog message may travel over TCP, UDP, or another transport; message boundaries may rely on length-prefixing, delimiters, or protocol framing. Protecting log fields must account for both the **content serializer** and **transport framing**. A string that does not break JSON can still cause issues if a pipeline unwraps JSON and forwards raw text over another line-delimited protocol.

## 14. ANSI escape sequences and terminal control injection

Not every risk is CRLF. Data may contain **ESC** (`0x1B`) and escape sequences that terminals or log viewers interpret as formatting/display control directives.

A string containing control sequences can:

- Change terminal display colors or modes.
- Obscure earlier content or make it difficult for viewers to distinguish real records.
- Produce terminal behavior dependent on software, OS, and configuration.
- Interfere with copying, searching, or viewing directly via command-line tools.

### 14.1. JSON helps at storage, not yet at the UI

A JSON serializer can represent ESC as `\u001b`. Once the event is parsed, the field value contains the literal ESC character again. If a dashboard/CLI **prints the raw value to a terminal** without display-time escaping, the control sequence can still be executed by the terminal.

**Rule:** encode for storage/transport, then encode/neutralize **for the viewer sink** upon presentation. A terminal viewer should render control chars as clearly visible symbols.

### 14.2. Do not embed ANSI colors in externally sourced data

Colors/formatting should be chosen by the **viewer** based on the server-defined `level` field. Never let users submit raw ANSI formatting to be distributed to every terminal.

## 15. Unicode and normalization in log fields

Data may include accented Vietnamese, emoji, combining characters, zero-width characters, or Unicode line separators.

Key considerations:

- Unicode code points `U+2028` (line separator) and `U+2029` (paragraph separator) are **not ASCII LF/CR**, yet can affect how some viewers break lines.
- Zero-width/control-like characters can make two distinct strings appear identical.
- Unicode normalization (NFC/NFKC) can change how some identifiers compare or render.
- If data moves between UTF-8 and another encoding, decoding errors must be handled cleanly.
- Log storage/search tools may count characters vs. bytes differently for Unicode.

### 15.1. Do not use NFKC as a general log-injection defense

An ID with an ASCII contract can use an exact ASCII allowlist. A Vietnamese username, however, needs to retain valid characters. Choose normalization based on **business semantics**, rather than destroying evidence by silently transforming "unusual" characters and assuming safety.

**Log encoding** must run after determining the value to record; when investigations require comparing raw input, preserve a traceable representation without letting raw controls break the log stream.

### 15.2. JSON escaping and readability

`json.dumps(..., ensure_ascii=True)` turns non-ASCII characters into `\uXXXX` sequences, reducing surprises across heterogeneous systems at the cost of Vietnamese readability. If the entire pipeline guarantees UTF-8 and standard JSON parsers, `ensure_ascii=False` can also be valid; handle **U+2028/U+2029, UI rendering, and downstream consumers** according to your threat model.

## 16. Canonicalization and double-decoding

A request can carry data that has been percent-encoded or escaped across multiple layers:

~~~text
Raw query / HTTP headers
  -> URL decoding
  -> JSON/form parsing
  -> application normalization
  -> structured log event
  -> serializer
  -> collector parsing
  -> dashboard / export
~~~

For instance, the text `%0A` may be turned into LF by a **URL decoder** inside a URL-encoded component. Yet if a user literally enters the three characters `%0A` in a comment, the application should not decode it again unless the contract requires it.

### 16.1. Avoid validating a different representation from the one used

Anti-pattern:

~~~text
1. Check that raw query string has no literal LF.
2. A helper decodes %0A into LF.
3. Write the decoded value into an unescaped plaintext log.
~~~

Solution:

1. Parse/decode according to the protocol once in a controlled manner.
2. Validate the business schema on the **actual value to be used**.
3. Serialize the full event using the log format's encoder.
4. Do not unescape and concatenate into text records at a later layer.

### 16.2. Do not vaguely count characters instead of bytes

A string may be short in code points yet long in UTF-8 bytes. For log event size limits, define caps **in bytes after serialization**. When truncating, avoid splitting inside a UTF-8 code point or breaking the JSON string after encoding.

**Prefer truncating/rejecting input at the data layer**, then serialize; do not arbitrarily slice serialized JSON output and leave it unparseable.

## 17. Data minimization: encoding does not hide sensitive data

A properly JSON-encoded log field can still contain:

- Passwords, passphrases, or recovery codes.
- API keys, bearer tokens, session cookies.
- Full request bodies containing financial or personal data.
- OTPs, credentials, or service secrets.
- Overly detailed user addresses or identifiers.
- Internal configuration or database connection strings.

**Valid formatting does not mean permission to log.** Log security requires **schema/provenance, data minimization, redaction, and access control**.

### 17.1. Select what must be logged

Instead of:

~~~javascript
// ANTI-PATTERN: the full request may contain secrets.
logger.info({ request: req }, "User action");
~~~

Choose explicitly:

~~~javascript
logger.info(
  {
    event: "profile_update",
    actor_id: trustedActorId,
    request_id: validatedRequestId,
    fields_changed: ["display_name"],
    outcome: "success",
  },
  "Profile updated"
);
~~~

`trustedActorId` and `validatedRequestId` must come from appropriate sources. If `fields_changed` contains client-selected field names, allowlist them rather than logging an arbitrary array or treating it as authoritative metadata.

### 17.2. Redaction at collection time

Whenever possible, **never pass secrets into the logger in the first place**. When logging complex structures is unavoidable, allowlist fields; regex-based redaction on text logs after serialization easily misses alternative encodings.

Example:

~~~python
def safe_login_fields(actor_id: str, method: str) -> dict:
    allowed_methods = {"password", "passkey", "sso"}

    if method not in allowed_methods:
        method = "other"

    return {
        "event": "login_attempt",
        "actor_id": actor_id,
        "method": method,
        # Intentionally omits password, OTP, token, cookie.
    }
~~~

In a real system, `actor_id` must also be generated/loaded from an authenticated identity with privacy/retention policies applied.

### 17.3. Hashing does not automatically solve privacy

Hashing emails, IPs, or IDs can reduce direct readability, but linkage and guessing risks remain for small input spaces. Hash/pseudonymize only under an evaluated policy; never treat hashes as inherently non-sensitive data.

## 18. Field schema, cardinality, and resource limits

An attacker can abuse logging to inflate costs without breaking grammar:

- Sending megabyte-long user-agent strings.
- Creating millions of dynamic field names in JSON events.
- Generating highly varied random values that drive high index cardinality.
- Triggering repeated events that fill disk or queues.
- Producing giant exception messages/stack traces.
- Logging objects with circular references or unsuitable serializers.

### 18.1. Recommended bounds

| Component | Illustrative policy |
| --- | --- |
| `event` | Code-defined enum |
| `level` | Logger/server-defined enum |
| `request_id` | Length-bounded ASCII ID |
| `user_agent` | Max bytes/chars as needed, with truncation marker |
| `error_code` | Enum or stable code |
| `error_detail` | Secret-free, bounded message |
| `fields` | Explicit key set; never spread raw JSON |
| Event size | Total byte limit after serialization |
| Event rate | Rate limiting and sampling suited to log category |
| Exception stack | Bounded frames, redaction, without breaking record framing |

**Do not arbitrarily sample critical security audit events** if investigation/compliance requires complete capture. Classify logs so different policies apply appropriately.

### 18.2. Truncation can break integrity

If a string is sliced after JSON serialization, the record may lose its closing quote/brace and fail to parse. Truncate the **field value first**, attach a server-controlled `truncated=true` flag, and then serialize the whole event. When original evidence must be preserved intact, store it in a **separate protected channel** rather than stuffing raw bytes into log lines.

## 19. Log source integrity and auditability

Log field encoding protects syntax, but trustworthy audit logs also require:

1. **Authoritative timestamps**, never trusting a client-sent field to establish event time.
2. **Actor identity from authenticated context**, not just `user_id` in a request body.
3. **Server-decided event type and outcome**.
4. **Policies governing who can write/read/delete logs**, separating duties between application and operators where appropriate.
5. **Retention, rotation, access logging, and backups**.
6. **Time synchronization, correlation IDs, and service provenance**.
7. **Append-only/tamper-evident storage** where appropriate for critical audit events.

A user might inject zero CRLF characters and still produce `"outcome": "success"` if the application copies raw input into metadata. JSON escaping cannot fix that; **never grant clients control over event meaning**.

## 20. How log field encoding differs from format-string and template injection

Easily confused vulnerability classes:

- **Log forging:** characters inside a **field value** cause log parsers/viewers to misread records.
- **Format-string misuse:** data is passed as the **format template** to an unsuitable formatting function.
- **Template injection:** data is parsed as template expressions/code.
- **SQL injection:** data is concatenated into query source.
- **CSV formula injection:** a data field is interpreted as a formula by a spreadsheet.
- **HTML XSS:** log data rendered in a browser is interpreted as markup/script.

They can chain together in a single processing flow:

~~~mermaid
flowchart LR
    A["External User-Agent"] --> B["App structured log"]
    B --> C["Collector / SIEM"]
    C --> D["HTML Dashboard"]
    C --> E["CSV export"]
    D --> F["HTML/DOM sink"]
    E --> G["Spreadsheet formula parser"]
    H["JSON serialization"] -.-> B
    I["HTML text binding"] -.-> F
    J["CSV quoting + formula policy"] -.-> G
~~~

Output that is already safe at the **log sink** still requires controls at subsequent **HTML sinks** or **CSV sinks**.

## 21. CSV exports from logs: two additional boundaries

A SIEM often allows exporting investigation results to CSV. Two distinct issues arise:

1. **CSV structure injection:** commas, quotes, or newlines inside a field cause a CSV parser to misalign columns/rows if not properly serialized.
2. **CSV/spreadsheet formula injection:** when opening CSV in a spreadsheet, a user-controlled cell may be treated as a **formula**, depending on the application and import method.

Example log field containing text:

~~~text
=1+1
~~~

The string above is benign for illustration, but if a spreadsheet treats it as a formula, the cell may display `2` instead of literal `=1+1`. That is **a new interpretation** occurring after the log was JSON-serialized and CSV-exported.

### 21.1. CSV quoting does not reliably stop formula evaluation

Using a CSV library to quote commas, quotes, and newlines preserves **table structure**. Yet a valid cell starting with `=`, `+`, `-`, or `@` (plus variants with leading whitespace/control prefixes depending on the application) can still be evaluated as a formula by spreadsheets.

**CSV quoting protects delimiters; formula mitigation protects spreadsheet cell interpretation.** Both mechanisms must be implemented separately.

### 21.2. Do not alter canonical logs just for CSV

Do not prepend formula-neutralization characters to every log field at write time: doing so alters original data, impairs search/comparison, and is unnecessary for JSON consumers. Instead:

1. Keep canonical events serialized properly in the log format.
2. During CSV export, **select and restrict allowed columns**.
3. Use a CSV library for row/field quoting.
4. Apply a **formula-neutralization policy** to cells from untrusted sources.
5. Test with target spreadsheets/importers; never assume one prefix behaves identically across all products.

Some workflows prepend an apostrophe to force spreadsheets to treat values as text, yet the reliability and display behavior of this technique **depend on the software, import mode, and save/reopen behavior**. For high-risk scenarios, prefer exporting XLSX with string-typed cells via a trusted library, or use a viewer interface that does not evaluate formulas.

### 21.3. Do not export secrets just because they are in logs

CSV export is an act of **data retrieval and distribution**, requiring authorization checks by actor, tenant, role, and column type. CSV formula mitigation does not hide accidentally logged passwords/tokens, and CSV quoting does not replace authorization.

## 22. HTML dashboards: log data remains untrusted

A log viewer may display `user_agent`, `error_message`, URL paths, or account names. Even when events are safely stored in JSON Lines, after parsing the field values remain **externally supplied strings**.

Anti-pattern:

~~~javascript
// UNSAFE: a log field becomes HTML source.
details.innerHTML = logEvent.user_agent;
~~~

Safer approach:

~~~javascript
details.textContent = String(logEvent.user_agent ?? "");
~~~

If the dashboard requires rich text, use a strict policy-driven renderer/sanitizer rather than treating raw HTML from logs as "already protected content." For URL links in logs, also enforce a **URL scheme/origin policy** before rendering active links.

### 22.1. Do not use log values as dynamic CSS/attribute names

From log fields to the DOM, other sinks such as `href`, `style`, or event-handler sources can arise. Safe text binding is appropriate for **displaying text**, not replacing URL or CSS rules.

### 22.2. Log query/search also needs sink-specific injection prevention

If a dashboard turns a log field into a query expression for a SIEM/search service, use **query parameterization/ASTs or query-language escaping** rather than interpolating raw field values into query source. Safety in JSON storage does not protect log search grammar.

## 23. Python testing: each input produces only one JSON event

Use the standard library to test **serialization output** without triggering log injection on a real system:

~~~python
import json

def encode_event(note: str) -> str:
    if type(note) is not str or len(note) > 500:
        raise ValueError("Invalid note")
    return json.dumps(
        {
            "event": "note_added",
            "level": "INFO",
            "note": note,
        },
        ensure_ascii=True,
        separators=(",", ":"),
    )

def test_newline_does_not_create_second_record():
    note = "alice\nINFO event=approved"
    encoded = encode_event(note)

    # The JSON string contains an escape sequence, with no literal LF.
    assert "\n" not in encoded
    assert "\\n" in encoded

    parsed = json.loads(encoded)
    assert parsed["note"] == note
    assert parsed["event"] == "note_added"

def test_crlf_and_controls_stay_inside_field():
    note = "one\r\ntwo\tthird\u001b"
    encoded = encode_event(note)
    parsed = json.loads(encoded)

    assert "\r" not in encoded
    assert "\n" not in encoded
    assert "\u001b" not in encoded
    assert parsed["note"] == note

def test_quotes_and_backslashes_round_trip():
    note = 'A "quoted" value \\ and = sign'
    assert json.loads(encode_event(note))["note"] == note

def test_unicode_and_line_separators_round_trip():
    note = "Tiếng Việt 😀\u2028next"
    encoded = encode_event(note)

    assert "\n" not in encoded
    assert json.loads(encoded)["note"] == note

def test_reject_oversized_note():
    try:
        encode_event("x" * 501)
        assert False, "must reject oversized note"
    except ValueError:
        pass
~~~

This test illustrates **one serialization function**. It does not prove the entire production log pipeline is safe: handlers, collectors, multiline parsers, SIEM transformations, and HTML/CSV viewers must also be tested.

### 23.1. Which assertions matter most?

- One submitted event produces **one JSON record** in output.
- The string after JSON parsing matches the **original data** (round-trip), without silently stripping newlines.
- Server-controlled `event` and `level` cannot be overridden by the client.
- Special characters in a value **do not become separate keys**.
- Oversized input is handled per policy before serialization.
- No secrets appear in serialized output.

### 23.2. Do not check only `repr(encoded)`

In Python, a string may contain a literal newline or the two characters backslash + `n`. Output from `repr` can be confusing. Tests should verify that **literal `"\n"` does not appear in the JSON text**, while also parsing back with `json.loads` and comparing.

## 24. Node.js testing: single event with trusted metadata

Standalone JSON event creation example without external logger dependencies:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function encodeAuditEvent(userAgent, requestId) {
  if (typeof userAgent !== "string" ||
      userAgent.length > 400) {
    throw new Error("Invalid user agent");
  }
  if (typeof requestId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(requestId)) {
    throw new Error("Invalid request ID");
  }

  return JSON.stringify({
    level: "WARN",
    event: "login_failed",
    outcome: "denied",
    request_id: requestId,
    user_agent: userAgent,
  });
}

test("line break stays inside user_agent", () => {
  const input = "Demo\nINFO event=access_granted";
  const line = encodeAuditEvent(input, "req_123");

  assert.equal(line.includes("\n"), false);
  const parsed = JSON.parse(line);

  assert.equal(parsed.user_agent, input);
  assert.equal(parsed.event, "login_failed");
  assert.equal(parsed.outcome, "denied");
});

test("rejects forged or oversized request IDs", () => {
  assert.throws(() => encodeAuditEvent(
    "Demo", "req\nINFO"
  ));
  assert.throws(() => encodeAuditEvent(
    "Demo", "x".repeat(65)
  ));
});
~~~

For a production JSON logger, test the final bytes at the **transport**, not just `JSON.stringify` in isolation. A formatter or shipper may prepend raw prefixes or re-render fields back into plaintext.

## 25. Test matrix by log format and downstream consumer

| Scenario | Input/condition | Invariant to verify |
| --- | --- | --- |
| LF in user field | `Alice\nINFO ...` | Does not create a new event |
| CRLF | `Alice\r\nX-Demo` | Does not alter record boundary |
| Standalone CR | `Alice\rMore` | Does not manipulate viewer/parser |
| Tab | `Alice\trole=admin` | Does not create fake columns/fields in tab-delimited formats |
| JSON quote | Text containing `"` | String is escaped; JSON parses cleanly |
| Backslash | `a\\b` | Accurate round-trip |
| NUL | `\u0000` | Does not corrupt parser/transport |
| ANSI ESC | `\u001b` | Storage emits no raw control; terminal viewer does not execute |
| Unicode | Vietnamese text, emoji | Data is preserved |
| U+2028/U+2029 | Unicode line separators | Proper record framing/display |
| logfmt value | `Alice outcome=approved` | Does not create a new `outcome` key |
| Syslog structured data | Quote, backslash, closing bracket | Escaped per syslog grammar |
| CEF/LEEF | Pipe, tab, equal sign | Serializer matches format |
| Long field | Very long user agent | Bounded with clear marker |
| High cardinality | Dynamic keys from request | Fixed field names, bounded index dimensions |
| Metadata spoofing | Input with `level`/`event` keys | Server-controlled values are not overridden |
| Password/token | Request containing secrets | Absent from logs |
| Proxy/shipper | Multiline parser active | Does not split a JSON object on data newlines |
| Log viewer | Value with HTML-like text | Rendered via text binding/contextual encoding |
| Terminal viewer | Parsed field containing ESC | Controls escaped on display |
| CSV export | Cell starting with `=1+1` | CSV quoting plus separate formula policy |
| Cross-tenant export | Actor A views tenant B logs | Denied |
| SIEM query | Raw field with query syntax | Uses query builder/escaping for search language |
| Crash/retry | Partial write / duplicate event | Clear framing/idempotency/dedup policy |
| Version upgrade | Logger/collector change | Regression tests still pass |

### 25.1. Why end-to-end pipeline testing matters

A unit test only proves `json.dumps` escapes properly, whereas production might:

1. Write a JSON line.
2. Have a shipper parse the JSON.
3. Transform the event into a string `"INFO " + username`.
4. Write that string into a new plaintext file.
5. Have a viewer treat newlines as record delimiters again.

This is **second-order log injection**: the same data is safe at one boundary yet elevated to syntax at a downstream step. Always test the **actual transformations and exporters**.

## 26. Case study: login logs and investigative report export

A multi-tenant platform lets operators inspect failed login attempts.

### 26.1. Flawed design

Controller logs:

~~~javascript
// ANTI-PATTERN: raw input mixed with metadata on a text line.
logger.warn(
  "tenant=" + req.body.tenant_id +
  " user=" + req.body.user_name +
  " outcome=denied"
);
~~~

A dashboard then parses by splitting whitespace, while a CSV exporter joins fields with commas.

**Possible flaws:**

- Client self-declares `tenant_id`, falsifying the event origin.
- `user_name` with newline/tab creates forged records/fields.
- Text parser misinterprets `outcome=approved` embedded in a username.
- CSV exporter fails to quote fields properly.
- If a cell is treated as a formula by a spreadsheet, CSV formula injection arises.
- If the dashboard renders raw HTML from log values, XSS occurs.
- If logs include request bodies, passwords or tokens may leak.

### 26.2. Better design

The API creates a **schematized event** from classified data:

~~~javascript
function auditLoginFailure({
  logger,
  trustedTenantId,
  trustedRequestId,
  submittedUserName,
}) {
  if (typeof submittedUserName !== "string" ||
      submittedUserName.length > 120) {
    throw new Error("Invalid username");
  }

  logger.warn(
    {
      event: "login_failed",
      outcome: "denied",
      tenant_id: trustedTenantId,
      request_id: trustedRequestId,
      submitted_user_name: submittedUserName,
    },
    "Authentication failed"
  );
}
~~~

Assume `trustedTenantId` and `trustedRequestId` are verified/generated by the backend rather than taken straight from request JSON. The logger is a **JSON structured logger** configured compatibly with the collector.

### 26.3. Exporting investigative data

1. Authenticate the role allowed to read audit logs.
2. Scope log queries by tenant/resource.
3. Select an explicit column set; exclude secret fields from export.
4. Serialize CSV using a syntax-compliant library without raw delimiter concatenation.
5. Apply a formula-neutralization policy to text cells from external sources.
6. Display CSV or HTML tables using sink-appropriate escaping/binding.
7. Log the export action with non-sensitive metadata.
8. Enforce retention/access/audit policies.

### 26.4. Acceptance criteria

- One login failure produces **one event** even if the username contains newlines.
- `outcome` metadata is always determined by backend logic.
- Tenant ID in logs comes from the proper authentication source.
- The SIEM does not create forged events after transformations.
- The dashboard never renders raw HTML from usernames.
- The CSV exporter preserves column/row structure and applies a formula policy.
- Tenant A users cannot read tenant B's audit records.
- No passwords, tokens, or cookies appear in logs.

## 27. Searching code and reviewing logging sinks

During system review, search for patterns such as:

~~~text
logger.info("..." + requestValue)
logger.warn(userInput)
console.log(userValue)
print("event=" + userValue)
audit.append(rawUserText)
MDC.put("requestId", clientHeader)
logEvent = { ...requestBody }
logfmtLine = "user=" + rawName
syslogMessage = prefix + rawText
csvFile.write(rawLogField)
dashboard.innerHTML = event.field
~~~

These are **signals to inspect**, not proof that every call is vulnerable. The goal is to determine:

- Which formatter/handler is actually active?
- Is the string serialized as a field value or concatenated into format source?
- Which metadata fields can the user control?
- Is there downstream log shipping or reformatting?
- Are any audit or SIEM fields relied upon as formal evidence?
- Are values exported to HTML, CSV, email, shell, or search expressions?

### 27.1. Be careful with exception logging

Stack traces are multiline by default. Emitting a multiline stack trace is **not automatically log injection** if the pipeline intentionally uses multiline framing, JSON arrays, or an exception field to keep one logical event. However, if the collector splits every stack-trace line into an independent event, event correlation breaks.

The design should establish a clear contract: exception type, redacted message, bounded stack trace, and event grouping. Never place raw exception messages containing secrets or user data into an unbounded event.

## 28. Common misconceptions

**"Using `logger.info("{}", userInput)` eliminates log injection."** No. Parameterized logging separates the message format at the API level, yet a text layout can still emit raw CR/LF. Format-aware serialization is required.

**"Just strip `\n`."** No. Standalone CR, tabs, ANSI ESC, field delimiters, and downstream transformations remain. For legitimately multiline data, stripping also destroys evidence.

**"JSON Lines is always safe everywhere."** No. JSON serialization protects record grammar at write time, but after parsing data can still flow into HTML, CSV, terminals, or another text log.

**"No CRLF means no log injection."** No. Logfmt, syslog, CEF/LEEF, and terminals have other delimiters and control characters.

**"Logs are only for reading, so there is no serious injection."** False. Log data can affect alerts, investigations, metrics, dashboards, exports, and automated workflows.

**"Logs read from the database are already sanitized."** No. Prepared SQL only protects queries. Retrieved data can still cause log forging if inserted raw into log sources.

**"JSON escaping hides secrets."** No. A `password` in JSON is still a password; it is merely syntactically valid.

**"A client-entered field can serve as `event` or `outcome` once encoded."** No. Encoding does not establish the provenance of security metadata.

**"`ensure_ascii=True` is mandatory for safety."** No. Standard UTF-8 JSON can also be safe when pipelines and UIs are properly configured. What matters is serialization/framing and downstream sinks.

**"CSV quoting stops Excel from executing formulas."** Not reliably. CSV quoting preserves cell boundaries, while formulas are interpreted by spreadsheets **after cell parsing**; a separate formula policy is needed.

**"Prepending a single quote always makes CSV safe."** Do not claim this. Results depend on the spreadsheet, import mode, and save/reopen steps; test against target products.

**"Logging all request headers improves investigations."** It easily leaks tokens/cookies, blows up cardinality, creates log injection, and discloses sensitive info. Log only necessary, processed fields.

**"Internal log viewers do not need XSS protection."** False. Low-privilege users can influence data viewed by high-privilege staff. Every viewer needs contextual output encoding.

**"No logger error means the field is safe."** Insufficient. Inspect serialized bytes and downstream parsers.

## 29. Code review checklist for log field encoding

1. Does every log sink have an **explicit format**: JSON Lines, plaintext, logfmt, syslog, CEF/LEEF, or CSV?
2. Do events have **schematized fields** with server-determined names and metadata?
3. Is any raw user input concatenated into a **log source line**?
4. Are message templates literal/controlled strings rather than client-supplied formats?
5. Is a **format-appropriate serializer** used instead of ad-hoc delimiter replacement?
6. Are CR, LF, tab, NUL, ESC, and field separators handled properly?
7. Is there a JSON Lines formatter/handler compatible with the collector producing exactly one event per record?
8. If plaintext logs are used, are values quoted/escaped with a clear round-trip parser?
9. Do Syslog/CEF/LEEF use grammar-compliant serializers rather than blindly copying HTML/JSON escaping?
10. Do MDC/correlation IDs come from trusted sources with schema and length limits?
11. Are event level, type, outcome, tenant, and authenticated actor decided by the backend?
12. Are fields explicitly selected rather than dumping entire requests, responses, or objects?
13. Are secrets, tokens, passwords, cookies, and PII excluded or redacted at the source?
14. Are log sizes, rates, fields/cardinality, and exception stacks bounded?
15. Is Unicode/normalization under contract without confusing U+2028/U+2029 with CR/LF?
16. Does any decoding/transformation occur after validation but before logging?
17. Does downstream reformatting turn fields back into raw text lines?
18. Do terminal viewers escape ANSI/control sequences after JSON parsing?
19. Do dashboards render text via safe binding, avoiding raw `innerHTML`?
20. Do CSV exporters use a CSV serializer plus a **separate formula-neutralization policy**?
21. Do audit log exports enforce tenant/role authorization and field restrictions?
22. Do SIEM/search queries built from log fields use builders/escaping matching the query language?
23. Do loggers/shippers handle atomic records, retries, duplicates, and partial writes properly?
24. Does the system enforce retention, access control, and log-tampering detection/remediation?
25. Do tests include negative cases for CR/LF/control chars, logfmt delimiters, Unicode, PII, HTML, and CSV?
26. After upgrading logger/collector/dashboard versions, are pipeline regression tests run?

## 30. Practice exercises

### Exercise 1 — Analyzing a newline flaw

~~~python
logger.info("user=" + request.args["name"])
~~~

**Task:** explain why input containing LF can expose a line-oriented logger to log forging. Rewrite it using a structured JSON event and write a test ensuring one input produces only one record.

### Exercise 2 — Why placeholders are not enough

Java code:

~~~java
log.warn("Login denied for {}", userName);
~~~

The application uses a console text pattern formatter.

**Task:** distinguish parameterized messages from output encoding. State what must be verified in the layout/encoder before considering the output safe.

### Exercise 3 — logfmt field injection

A service logs `"event=profile_update user=" + userName`, and `userName` is `"Alice role=admin"`.

**Task:** explain what a key/value parser might misinterpret; redesign using a logfmt serializer or a JSON event with server-managed metadata.

### Exercise 4 — Stored log input

A note field is stored safely using prepared SQL. A background job later reads it and writes it to an unescaped plaintext log.

**Task:** identify the **second-order sink**, explain why SQL binding does not solve it, and test round-trip field encoding.

### Exercise 5 — SIEM to CSV

A dashboard exports a `user_agent` with value `=1+1` to CSV.

**Task:** distinguish CSV quoting from formula mitigation. Design an export with allowlisted columns, authorization, and testing in the target spreadsheet/importer; explain why canonical JSON logs should not be altered at write time.

### Exercise 6 — ANSI and terminals

Log storage uses standard JSON Lines; a terminal tool parses the JSON and prints raw `user_agent`.

**Task:** explain why ESC can still pose a risk at the viewer even though the original JSON file contained no raw control sequence; propose terminal-safe rendering.

### Exercise 7 — Metadata provenance

Client sends:

~~~json
{
  "tenant_id": "tenant_b",
  "outcome": "approved",
  "user_name": "alice"
}
~~~

**Task:** classify which fields may be taken from the client as raw data, which fields must be determined by the backend, and why JSON escaping does not replace authentication/authorization.

## 31. Summary

**Log field encoding** is the technique of keeping untrusted strings in the **role of a log field value**, preventing CR/LF, delimiters, or control sequences from becoming **event structure and metadata**. Log forging can distort investigations and alerts even without code execution, so data flow must be protected from the logger through the collector to the SIEM/dashboard.

The strongest default defense is **schema-driven structured logging**, using a JSON Lines serializer or format-appropriate encoder; keeping **timestamp, severity, event type, outcome, and authoritative identity** under server control; bounding sizes, cardinality, and rates; avoiding logging secrets; and enforcing access controls and audit integrity. For plaintext/logfmt/syslog/CEF, use a **dedicated serializer** rather than ad-hoc replacements.

Once logs are parsed, the data remains **untrusted data**: exporting to **HTML** requires safe text binding/contextual escaping, exporting to **CSV** requires CSV quoting and **separate formula mitigation**, rendering in a **terminal** requires neutralizing control sequences, and building **search queries** requires grammar protection and authorization. This is the unifying principle of the injection-prevention module: **every sink/interpreter has its own data–syntax boundary; safety at an earlier sink does not automatically confer safety at the next sink**.
