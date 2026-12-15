# Log Header Injection: Preventing HTTP Headers from Forging Log Lines and Corrupting Security Trails

Web applications routinely log data to detect errors, investigate incidents, trace requests, and build audit evidence. Alongside timestamps, endpoints, and HTTP statuses, many systems log **User-Agent**, **Referer**, **X-Forwarded-For**, **X-Request-ID**, **Forwarded**, or custom headers. These values look like technical metadata, yet most can be influenced by clients or upstream components.

**Log header injection** occurs when an untrusted HTTP header value enters a log record in a way that **alters the structure or meaning of the log**. A string containing CR/LF can make line-based logs appear as multiple separate events. Control characters, Unicode separators, or escape codes can distort rendering in terminals, log viewers, or downstream processing tools. If the data later enters another query language, template, or HTML context, the risk can transform into a new injection class.

Within the **Headers and CRLF** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, this lesson focuses on **log forging/log injection from HTTP headers**, distinguishing it from **HTTP response splitting**, **request smuggling**, **XSS in log viewers**, and **sensitive data exposure via logging**. It guides you in designing structured logs, controlling trust in proxy headers, handling control characters, enforcing size limits, and testing so no single request can forge another security event.

> **Core principle:** HTTP headers are input data; **never let a header value decide the line boundaries, fields, level, timestamp, or identity of a log event**. Use server-owned event schemas, log only genuinely needed headers, validate types/lengths, encode special characters, and protect the log sink all the way to display or analysis.

CRLF values in examples are shown **as escape sequences**, using local fixtures or unit tests controlled by the learner. There is no need to send unusual requests to third-party systems to understand or test the issue.

## 1. Learning Objectives

After this lesson, you can:

- Explain CR, LF, CRLF, log injection, and why client-supplied headers remain **untrusted data**.
- Distinguish log forging from HTTP header injection, response splitting, request smuggling, and DOM XSS.
- Trace the flow **client/proxy → header parser → application → logger → collector → SIEM/dashboard** and identify trust boundaries at each step.
- Identify commonly abused headers: **User-Agent**, **Referer**, **X-Forwarded-For**, **Forwarded**, **X-Request-ID**, **X-Correlation-ID**, and custom headers.
- Explain why **SLF4J parameterized logging** or string formatting does not automatically sanitize newlines.
- Design **structured one-event-per-record logging** with server-determined timestamps/levels/event types.
- Escape/reject **CR/LF, C0/C1 controls, Unicode line separators, and ANSI escape sequences** according to the log destination.
- Apply byte limits, type normalization, duplicate-field handling, and header allowlist/redaction policies.
- Distinguish controlling **log record boundaries** from protecting **HTML log viewers**, SIEM query tools, and CSV exports.
- Build test oracles, unit tests, and integration tests to detect log line forging without destructive payloads.
- Write review checklists for Node.js, Python, Java, reverse proxies, observability pipelines, and audit logs.

## 2. What Is Log Header Injection?

Suppose an application writes logs in text format:

~~~text
2026-11-30T10:00:00Z INFO request path=/search ua=Browser/1.0 status=200
~~~

Application code:

~~~javascript
// UNSAFE if rawUserAgent contains control characters.
logger.info(
  "request path=" + req.path +
  " ua=" + rawUserAgent +
  " status=200"
);
~~~

If the data source can contain an actual newline character, one **log event** can be written as two lines. For example, a simulated value as a JavaScript string literal:

~~~javascript
const rawUserAgent =
  "Browser/1.0\r\n2026-11-30T10:00:01Z INFO security login=success user=admin";
~~~

When concatenated directly into a line-by-line log file, the content can look like:

~~~text
2026-11-30T10:00:00Z INFO request path=/search ua=Browser/1.0
2026-11-30T10:00:01Z INFO security login=success user=admin status=200
~~~

A reader could mistakenly believe there was a **successful admin login event**, even though the system only logged **one request event** with an untrusted User-Agent value.

The lines above are an **illustrative forged-log structure**, not actual output from every web server. Many modern HTTP servers, gateways, and libraries **reject raw CR/LF in headers** or normalize them. That is helpful, yet log security must still be engineered at the **log sink**: data can also arrive via proxies, frameworks, test doubles, queues, stored records, or decoding steps prior to logging.

### 2.1. CR, LF, and CRLF

| Symbol | Unicode / Byte | Common Meaning |
| --- | --- | --- |
| **CR** | U+000D / 0x0D | Carriage return, abbreviated **\r** |
| **LF** | U+000A / 0x0A | Line feed, abbreviated **\n** |
| **CRLF** | CR then LF / 0x0D 0x0A | Line boundary in many text protocols |
| **TAB** | U+0009 / 0x09 | Horizontal tab; can disrupt column-based logs |
| **ESC** | U+001B / 0x1B | Escape character; can start terminal control sequences |
| **NEL** | U+0085 | Unicode next-line in some environments |
| **LS** | U+2028 | Unicode line separator |
| **PS** | U+2029 | Unicode paragraph separator |

**CRLF** is a character pair, while standalone **CR** and **LF** can also distort display in certain log formats or downstream parsers. Protect against both, rather than only searching for the full CRLF sequence.

### 2.2. Log Forging Differs from Modifying Log Files

An actor does not need direct write permissions to a log file to create entries resembling other events. If the backend writes actor-controlled data into logs without preserving event boundaries, they can **forge via content**.

This is an **integrity and trust-attribution** issue: dashboards, investigators, or anomaly detectors can draw false conclusions because part of a log looks like a trusted source.

### 2.3. Security Impact

- **Event forging:** creating lines resembling login, payment, or admin-action outcomes.
- **Covering tracks:** inserting fake lines making it harder for analysts to distinguish real requests.
- **False alerts:** triggering detection rules or inflating false positives.
- **Wrong correlation:** tying a forged request to a client-chosen trace ID, user ID, or source IP.
- **Breaking log parsers:** fields split improperly across lines, columns, or JSON objects.
- **Dashboard spoofing:** displaying incorrect values, log levels, or messages.
- **Downstream injection:** log data rendered into HTML, CSV, or placed into other queries without context encoding.
- **Log exhaustion:** oversized headers or high request rates inflating storage, transport, and indexing costs.
- **Secret exposure:** if raw `Authorization`, `Cookie`, or tokens are logged.

Not every case leads to code execution. However, **corrupting audit and operational trails** is a serious enough security consequence, especially for payment, IAM, or incident-response systems.

## 3. Distinguishing Related Header and CRLF Issues

| Concept | Point Where Data Becomes Syntax | Typical Consequence |
| --- | --- | --- |
| **Log header injection** | Header value alters log record/fields | Log forging, alert spoofing, audit confusion |
| **HTTP response splitting** | Data corrupts response header/body structure | Response/header manipulation |
| **HTTP request smuggling** | Hops parse HTTP request boundaries differently | Desync between proxy and backend |
| **Header value injection** | User value placed into header out of context | Header manipulation |
| **DOM XSS in log viewer** | Unescaped log value rendered as HTML | Script/markup in dashboard |
| **Terminal escape injection** | Log text contains ESC/ANSI control sequences | Terminal output altered |
| **Log query injection** | Log string concatenated into a query | Wrong query / unauthorized data read |
| **Sensitive data logging** | Secret headers written to logs | Token/cookie/credential exposure |

These can occur together, yet fixing **response splitting** does not automatically fix **log injection**, and blocking **newlines** does not automatically eliminate dashboard XSS.

### 3.1. HTTP Parsers May Reject Raw CRLF

In HTTP/1.x, CRLF is a core part of header line syntax. Header field values must not arbitrarily carry raw newlines like ordinary text values. In HTTP/2 and HTTP/3, header transport uses its own encoding/framing, yet values also follow validity rules.

Consequently, on a real request, common client/server libraries may **reject** headers containing CR/LF before the handler runs. That is a useful defense layer, yet **not proof that every logging path is safe**.

Data can:

- Enter code via test fixtures or another transport without HTTP grammar;
- Be decoded from another representation;
- Come from a custom protocol/header-like metadata;
- Pass through queues or storage;
- Be read back and concatenated into logs later;
- Traverse proxies or legacy systems with differing normalizations.

When testing, separate **raw HTTP transport acceptance** from **log sink protection**. You do not need to defeat the HTTP parser to demonstrate a flaw in a logger.

### 3.2. Percent-Encoding Does Not Turn into CRLF on Its Own

The text string **%0d%0a** is merely percent signs, digits, and letters unless decoded. An HTTP header value is not automatically URL-decoded simply because it sits in a header.

If code or a dependency calls URL decode once or multiple times, data can turn from a percent-encoded string into real CR/LF. Therefore, tests must explicitly state:

~~~text
Input representation
  -> HTTP/framework parser
  -> specific decoding/normalization
  -> logging representation
  -> log sink
~~~

Never assert that every header containing the characters **%0a** causes log injection. **The danger point is where log syntax is constructed after actual transformations.**

## 4. Trust Boundaries: From Client to SIEM

~~~mermaid
flowchart TD
    A["Client and headers<br/>User-Agent, Referer, X-Request-ID"] --> B["CDN / reverse proxy / gateway"]
    B --> C["Framework HTTP parser"]
    C --> D["Application selects data to log"]
    D --> E["Logger with fixed schema<br/>type, length, escaping, redaction"]
    E --> F["JSONL / event transport / collector"]
    F --> G["Pipeline parses, enriches,<br/>indexes, and SIEM"]
    G --> H["Search, alert, dashboard,<br/>audit / incident response"]
    I["Trust boundaries: forwarded<br/>headers, identity, event fields"] -.-> B
    I -.-> D
    J["Context-aware output encoding<br/>for viewer, CSV, terminal"] -.-> H
~~~

Boundaries:

1. **Client → ingress:** clients can send arbitrary protocol headers; never treat header values as identity proof.
2. **Ingress → application:** a trusted reverse proxy may add normalized metadata, yet you must know which hop handled it.
3. **Application → logger:** the app selects the schema, filters data, and ensures headers cannot become log syntax.
4. **Logger → collector:** collectors may split on newlines, container stdout frames, or event protocols; maintain atomic event boundaries.
5. **Collector → index/SIEM:** processors may parse timestamps/levels/fields; prevent header data from spoofing system fields.
6. **SIEM → viewer/export:** rendering to HTML/terminal/CSV requires distinct context encoding.
7. **Alert/audit:** client-supplied values must never become event type, actor, or privilege.

### 4.1. Log Events Have Server-Owned Fields

A safe event might contain:

~~~json
{
  "timestamp": "2026-11-30T10:00:00Z",
  "level": "INFO",
  "event": "http_request_completed",
  "requestId": "server-generated-example-id",
  "method": "GET",
  "route": "/search",
  "status": 200,
  "userAgent": "Browser/1.0",
  "clientIpSource": "trusted_proxy"
}
~~~

This is a **sample event**, not real data. **timestamp**, **level**, **event**, **status**, and **requestId** should be set by software/trusted sources; headers only populate designated data fields.

A header containing **level=ERROR** must not change the event level to ERROR. A header containing **user=admin** does not prove the sender is an admin.

### 4.2. Both Header Names and Header Values Need Policy

HTTP header names have token grammar and are typically case-normalized by frameworks. Yet when receiving an object or map from another library, do not trust a property name to be a permitted log field name.

Flawed design:

~~~javascript
// AVOID: spreading all header names as top-level keys
// in an audit event, overwriting server-decided fields.
const event = { level: "INFO", event: "http_request", ...req.headers };
~~~

This is a **schema-control** anti-pattern, even without CR/LF in the input. Header names can collide with business field names or alter indexing.

Right direction: use a **field allowlist and dedicated namespace**, such as **http.userAgent**, **http.referrerHost**, **client.traceIdSupplied**, instead of spreading raw headers onto the event root.

## 5. Headers That Commonly Cause Misattribution

| Header | Why It Is Often Logged | Risk |
| --- | --- | --- |
| **User-Agent** | Client/browser diagnostics | Client-controlled; log forging, log volume |
| **Referer** | Tracking navigation source | Can contain query tokens/PII; long URLs, spoofing |
| **X-Forwarded-For** | Inferring original IP via proxy | Easily spoofed if header read directly |
| **Forwarded** | Proxy forwarding metadata | Client-sendable; parsing and trust chain |
| **X-Real-IP** | IP from proxy | Trusted only from controlled ingress |
| **X-Request-ID** | Correlation | Spoofable, oversized, may contain controls |
| **X-Correlation-ID** | Cross-system correlation | Needs format, scope, and trust policy |
| **traceparent** | Distributed tracing | Must validate structure; not an identity |
| **Host** or **:authority** | Virtual host/routing | Do not treat as verified host |
| **Content-Disposition** | Filename in upload/response | Filenames can contain controls/encoding |
| **Custom tenant/user headers** | Integration systems | Do not replace authorization context |
| **Authorization**, **Cookie** | Sometimes logged during debugging | Risk of leaking tokens, sessions, and credentials |

**Default to not logging raw headers wholesale.** If a header serves no clear operational goal, omit it. When needed, log only a minimal representation per policy.

### 5.1. User-Agent Is Not a Trusted Source

User-Agent typically contains product and version info, yet clients set this string arbitrarily. Never use it as proof of a real device or valid client. When logging, bound length and escape controls.

### 5.2. Referer Can Leak Data

Referer is the URL or navigation source provided by browsers/clients under current policies, not an always-trusted field. Logging full URLs including queries/fragments can leak tokens or user data.

Prefer logging a parsed **referrer origin/host** per policy or an appropriate classification if statistics are truly needed, rather than the full raw URL.

### 5.3. `X-Forwarded-For` and `Forwarded`

Never treat client-sent **X-Forwarded-For** as the real IP address. A trusted reverse proxy can append to the header after handling the connection, yet the trust boundary depends on topology.

Requirements:

- Configure **trusted proxy CIDRs/hops** in the framework;
- Block clients from reaching the backend directly bypassing ingress when policy relies on ingress;
- Define rules for selecting client IP from a multi-hop header chain;
- Record provenance explicitly: **remote socket**, **validated proxy chain**, or **untrusted raw header**;
- Never use raw forwarded headers for access-control decisions.

Log injection and spoofed IP attribution can happen simultaneously if the system logs raw `X-Forwarded-For` and indexes it as a trusted client IP field.

### 5.4. Request ID and Trace ID

A correlation ID header helps link logs across services, yet if clients supply long strings or unusual structures, they can break log parsers or cause false correlation.

Appropriate policy:

- If request IDs are server-generated, log them in a separate authoritative field.
- If accepting external correlation IDs, validate type and an allowlisted format, such as UUID or a published format.
- For trace context, use standard-compliant libraries and enforce length/format limits; never use trace IDs to authenticate users.
- Avoid using client-supplied values directly as file paths, log filenames, or index names.
- Never let incoming headers overwrite server-owned event fields.

### 5.5. Sensitive Headers Must Be Omitted

Never log values of **Authorization**, **Cookie**, **Set-Cookie**, **Proxy-Authorization**, API keys, JWTs, session tokens, or private authentication headers.

For security telemetry, log metadata such as:

~~~json
{
  "authScheme": "bearer",
  "authenticationSucceeded": false,
  "credentialValueLogged": false
}
~~~

The raw credential value must stay out of logs. Debugging is not a default excuse to log secrets.

## 6. CRLF and Non-Printable Control Characters

A policy replacing only **\r** and **\n** can be insufficient for some log sinks and viewers.

### 6.1. C0/C1 Controls

C0 controls cover Unicode **U+0000–U+001F** and **DEL U+007F**; C1 controls cover **U+0080–U+009F**. Several can affect line layout, terminals, or parsers.

**ESC U+001B** can initiate terminal control sequences. If logs are viewed in an ANSI-supporting console, unescaped sequences can change colors, move the cursor, erase displayed text, or mislead investigators.

**TAB** can break tab-delimited column logs. **NUL** can cause software to process strings differently depending on runtime.

### 6.2. Unicode Line/Paragraph Separators

Beyond CR/LF, Unicode includes:

- **U+0085**: next line in some environments;
- **U+2028**: line separator;
- **U+2029**: paragraph separator.

Not every logger or viewer treats these as record boundaries, yet as data moves through terminals, text exports, or other toolchains, they can make one event display as multiple lines.

Therefore, for log fields primarily meant for text lookup, a policy to **render controls in visible escape form** improves consistency.

### 6.3. Distinguish Actual Newlines from Backslash + `n`

In programming:

~~~javascript
const actualLineBreak = "a\nb";
const literalBackslashN = "a\\nb";
~~~

These two values differ:

- **actualLineBreak** contains a real LF character.
- **literalBackslashN** contains a backslash followed by the letter **n**.

When testing, verify the **in-memory value after decoding** and the actual bytes/records at the log sink; do not just look at escaped string notation printed in source code.

### 6.4. Normalization Can Introduce New Syntax

For instance, a header-like string arrives from a queue as **%0d%0a**, a component URL-decodes it into CR/LF, and then concatenates it into a log.

~~~text
Raw string:      alpha%0d%0abeta
URL-decoded:     alpha + CR + LF + beta
Raw text log:    can create two lines
~~~

Not every header is URL-decoded; perform that step only when protocol or contract requires it. Logged values should pass through **one clearly defined canonical representation**, and then be encoded for the sink.

Do not blindly apply multiple rounds of URL decoding, HTML entity decoding, and Unicode normalization, as that can create discrepancies between validation and rendering.

## 7. Structured Logging: Prefer One Independent Event

### 7.1. Concatenated Text Logs

~~~javascript
// AVOID: untrusted value forms part of a log line.
logger.info(
  "request=" + requestId +
  " ua=" + userAgent +
  " status=" + status
);
~~~

If the logger writes one line per call using newline delimiters without escaping data, a `userAgent` containing CR/LF breaks boundaries. This weakness exists even when code calls the logger exactly **once**.

### 7.2. Structured Logs

A schema-bound event:

~~~json
{
  "ts": "2026-11-30T10:00:00Z",
  "level": "info",
  "event": "http.request",
  "requestId": "server-generated-id",
  "http": {
    "route": "/items",
    "status": 200,
    "userAgent": "Browser/1.0"
  }
}
~~~

When serialized by a **proper JSON serializer**, CR/LF inside string values are escaped as data. With JSON Lines (**JSONL/NDJSON**), ensure **each log event serializes to exactly one physical line** with no unescaped trailing text appended.

### 7.3. Structured Logging Is Not Automatically Completely Safe

Flaws can still happen if:

- Part of the codebase uses a JSON logger while another writes raw lines to the same stream;
- The app serializes JSON and then appends raw user text;
- The logger puts user input into a **field name**, **event name**, or out-of-policy index name;
- The collector re-parses fields using an unescaped regex;
- The viewer renders values as HTML;
- CSV log exporters fail to handle spreadsheet formula injection;
- Events are truncated mid-stream or byte limits go unenforced;
- Secret headers are logged verbatim inside JSON fields.

**JSON structure protects string/record boundaries when serialized properly**, yet does not replace fixed field schemas, redaction, output encoding, or log access permissions.

### 7.4. Which Fields Should an Event Contain?

| Field | Source to Use |
| --- | --- |
| **timestamp** | Server/logger clock |
| **level** | Developer-selected code path |
| **eventType** | Published constant/enum |
| **requestId** | Server or explicitly validated ID |
| **principalId** | Verified authentication context |
| **tenantId** | Trusted authorization context |
| **http.status** | Server-generated response value |
| **http.route** | Route template, not raw URL with query |
| **http.userAgent** | Selectively chosen, bounded, and escaped header |
| **http.referrerOrigin** | URL parser + policy, if genuinely needed |
| **clientIp** | Socket or trusted proxy extraction |
| **errorCode** | Application-defined error code |
| **message** | Fixed descriptive string, not serialized raw request |

Crucially, **header data must never dictate `ts`/`level`/`eventType`/`principalId`**.

## 8. Choosing an Input Policy per Header

No single sanitization operation fits every header. Depending on purpose:

1. **No need to log:** omit completely.
2. **Enum-only header:** reject outside allowlist or map to **unknown**.
3. **Header saved for reference:** bound size, keep data in a separate field, escape controls.
4. **URL header:** parse with a URL parser, extract origin/host/path per policy, never log query tokens.
5. **IP/proxy chain header:** trust-chain parsing, canonical IP representation, never trust raw strings.
6. **Request ID header:** validate against a fixed schema; if invalid, generate a server ID or mark invalid.
7. **Credential header:** never log values.

### 8.1. Field Name Allowlist

Maintain an allowlist of headers that operational goals truly require, e.g.:

~~~text
Considered:
  user-agent
  referer-origin
  request-id-external-validated

Never log raw:
  authorization
  cookie
  set-cookie
  x-api-key
  proxy-authorization
  session-token
~~~

Names like **referer-origin** are internal post-transform fields, not necessarily original HTTP header names.

### 8.2. Intentional Length Limits

A User-Agent can be thousands of characters long without CR/LF, still driving log volume and indexing costs. Set limits like **256 code points** or **512 bytes** based on real needs and observation.

Differences:

- **String length** in JavaScript typically counts UTF-16 code units.
- **Code point count** is not identical to **UTF-8 byte size**.
- **Byte length** reflects actual storage/transmission cost per encoding.

A logging system with byte quotas should enforce byte limits at the end of the pipeline, not merely slice by characters in one step.

### 8.3. Reject or Escape?

| Scenario | Generally Suitable Handling |
| --- | --- |
| Request ID must be UUID | Reject/replace with server ID if malformed |
| User-Agent for debugging | Bounded escaped text |
| Login principal | Never take from header; use auth context |
| Link URL | Parse/validate scheme/host |
| HTTP method | Use framework parser, validate per route |
| Arbitrary unneeded custom header | Do not log |
| Security event message | Constant + structured fields |

**Rejecting CR/LF on every field** can lose forensic evidence in some cases, whereas **escaping without altering event boundaries** is often appropriate when anomalous data must be retained in an evidence field. For correlation IDs and tokens with fixed grammar, **reject/replace** is clearer.

### 8.4. Never Turn Values into Log Format Strings

Some loggers support placeholders or format specifiers. Never use a user-controlled string as the **format template**; pick a developer-owned format and pass values as arguments. Still, parameterized logging **only separates format string from arguments**, and does not automatically neutralize newlines inside arguments when outputting plain text.

## 9. Node.js Example: JSONL Logging and Escaping Control Characters

A practical approach logs only permitted fields, bounds values, and uses **JSON serialization** per event.

~~~javascript
const MAX_HEADER_CHARS = 256;

function escapeControlCharacters(value) {
  if (typeof value !== "string") return "[invalid]";

  const bounded = Array.from(value)
    .slice(0, MAX_HEADER_CHARS)
    .join("");

  return bounded.replace(
    /[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g,
    (ch) => "\\u" + ch.codePointAt(0)
      .toString(16).padStart(4, "0")
  );
}

function logRequestSummary(req, res) {
  const rawUa = req.headers["user-agent"];
  const ua = typeof rawUa === "string" ? rawUa : "";

  const event = {
    timestamp: new Date().toISOString(),
    level: "info",
    eventType: "http.request.completed",
    method: req.method,
    route: req.route?.path ?? "unknown",
    status: res.statusCode,
    userAgent: escapeControlCharacters(ua)
  };

  // One JSON object per line; never append raw headers at the end.
  process.stdout.write(JSON.stringify(event) + "\n");
}
~~~

### 9.1. Why Is This Harder to Log-Forge?

- **timestamp**, **level**, and **eventType** are server-controlled fields.
- Only **user-agent** is selected when genuinely wanted; not all headers are spread.
- **escapeControlCharacters** turns newlines/ESC/separators into visible notation, preserving no raw control characters.
- **JSON.stringify** serializes values as JSON strings; CR/LF inside values cannot become physical record boundaries.
- **process.stdout.write** emits one serialized event without concatenating untrusted values outside the serializer.

### 9.2. Limitations to Understand

The example illustrates **value handling** and **JSONL format**, not a complete logging subsystem:

- **MAX_HEADER_CHARS** here limits Unicode code points, not exact byte count.
- **req.route?.path** depends on framework and middleware timing; use a deterministic route template rather than logging full URL queries containing PII.
- **res.statusCode** should come from the actual response.
- A stdout JSONL stream also relies on the collector reading complete lines, flushing, and handling line framing.
- Writing logs from multiple threads/processes to the same target without atomicity/transport guarantees still risks interleaving.
- Another library might write raw lines to the same stream, forcing the collector to handle mixed formats.
- System-wide quotas, error handling, and redaction must still be implemented.

Do not copy this snippet as a production logger replacing well-configured Pino/Winston/Bunyan or framework logging. The academic takeaway is **schema + bounded fields + sink-appropriate encoding**.

### 9.3. Use a Real JSON Serializer, Never Concatenate JSON Strings

Wrong:

~~~javascript
// UNSAFE: value is not JSON-escaped.
const line = '{"event":"request","ua":"' + userAgent + '"}';
process.stdout.write(line + "\n");
~~~

A quote, backslash, or newline in `userAgent` can corrupt JSON structure. Use:

~~~javascript
const event = {
  event: "request",
  ua: escapeControlCharacters(userAgent)
};
process.stdout.write(JSON.stringify(event) + "\n");
~~~

This is the difference between **constructing data then serializing** and **concatenating data into another language's syntax**.

## 10. Python Example: Data-Field Logging and Value Normalization

Python provides the **logging** module; an application can use a JSON formatter or dedicated middleware.

Example helper turning a header into a controlled log string:

~~~python
import logging
import re

logger = logging.getLogger("app.http")

CONTROL_CHARS = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]"
)

def safe_header_for_log(value: str, max_chars: int = 256) -> str:
    if not isinstance(value, str):
        return "[invalid]"

    bounded = value[:max_chars]

    def escape(match: re.Match[str]) -> str:
        point = ord(match.group(0))
        return "\\u" + format(point, "04x")

    return CONTROL_CHARS.sub(escape, bounded)

def record_request(user_agent: str, route: str, status: int) -> None:
    safe_ua = safe_header_for_log(user_agent)

    # Developer-owned format string.
    logger.info(
        "http.request.completed route=%s status=%d ua=%s",
        route,
        status,
        safe_ua,
    )
~~~

### 10.1. Value of the Example

- Control characters are never passed verbatim into the log field.
- CR/LF are converted into visible representations such as **\u000d** and **\u000a**.
- The format string is developer-owned.
- `User-Agent` has bounded length.

### 10.2. Limitations

This remains **plain-text logging**. If **route** or other fields are untrusted, they need policies too; prefer framework route templates over raw URLs. For SIEM/indexing, prefer a true JSON formatter over manual string formatting.

Python logging with **`logger.info("ua=%s", rawHeader)`** does not automatically guarantee CR/LF are escaped in a plain-text formatter. Logger parameterization is not like SQL query parameterization and is not a general log sanitizer.

### 10.3. JSON Formatters and One-Record-Per-Event

A properly implemented formatter builds an event dictionary/object and serializes via **json.dumps**, ensuring:

- One event is one record;
- String values are encoded;
- Timestamp and `eventType` are server-generated;
- Raw headers cannot overwrite privileged keys;
- Output does not mix JSON and arbitrary raw text;
- The collector uses the same framing;
- Non-JSON loggers in dependencies are routed per policy.

When preventing visual Unicode controls across toolchains, normalize U+0085/U+2028/U+2029 at the field level and test how they appear after JSON encoding.

## 11. Java/SLF4J: Parameterized Logging Does Not Block Newlines Automatically

A familiar logging pattern:

~~~java
logger.info("Request completed: ua={}", userAgent);
~~~

Although placeholders prevent input from becoming the format string, **`userAgent` can still contain CR/LF** and appear verbatim in a plain-text appender.

### 11.1. Escaping Helper for Controlled Fields

~~~java
public final class SafeLogField {
    private SafeLogField() {}

    public static String fromHeader(String input, int maxCodePoints) {
        if (input == null) return "[missing]";

        StringBuilder out = new StringBuilder();
        int seen = 0;

        for (int offset = 0;
             offset < input.length() && seen < maxCodePoints;
             seen++) {

            int cp = input.codePointAt(offset);
            offset += Character.charCount(cp);

            boolean control =
                (cp >= 0x00 && cp <= 0x1F) ||
                (cp >= 0x7F && cp <= 0x9F) ||
                cp == 0x2028 || cp == 0x2029;

            if (control) {
                out.append(String.format("\\u%04x", cp));
            } else {
                out.appendCodePoint(cp);
            }
        }

        return out.toString();
    }
}
~~~

Usage:

~~~java
String safeUa = SafeLogField.fromHeader(
    request.getHeader("User-Agent"), 256
);

logger.info("http.request.completed ua={}", safeUa);
~~~

### 11.2. What Still Must Be Checked?

- The snippet bounds Unicode code points, not log output bytes.
- **`String.format`** in the helper formats the code-controlled integer code point, never using input as a format string.
- Prefer the logging framework's JSON encoder in production.
- Never put raw headers into **MDC**, **Markers**, event names, or log file paths without schema/length policies.
- If using **Logback/Log4j2** pattern layouts, check for escaping/structured layout options and dependency appenders.
- Do not fix just one logger call if middleware/gateways still log full headers elsewhere.

### 11.3. MDC, Tracing, and Correlation

**Mapped Diagnostic Context (MDC)** attaches fields like `requestId`/`tenantId` to every log in a flow. Yet MDC can amplify risk if an **untrusted header** is attached directly across all request logs.

If MDC receives a client-supplied correlation ID:

- Validate format against a schema;
- Limit length;
- Escape or reject control characters;
- Separate server request IDs and external trace IDs if needed;
- Clear/restore MDC when the request/task finishes so contexts do not bleed across requests.

**MDC does not provide authentication** for fields placed inside it.

## 12. Proxies, Gateways, and Multi-Layer Logging

A reverse proxy may reject raw CR/LF in headers, yet the proxy itself has its own access logs and parser/output rules. An input string can appear across multiple layers:

~~~text
Browser / API client
  -> CDN logs
  -> WAF logs
  -> Nginx/Envoy/HAProxy access logs
  -> application logs
  -> collector/agent
  -> data warehouse / SIEM
  -> dashboard/export
~~~

Each layer can:

- Normalize headers differently;
- Log raw URLs or request headers with different encodings;
- Ignore or accept forwarded metadata;
- Handle timestamps/timezones differently;
- Attach trace IDs;
- Split records by newline or JSON;
- Redact secrets per its own policy.

### 12.1. Do Not Infer App Log Safety from Proxy Logs

If Nginx access logs escape a control character, that does not guarantee backend code receiving a value from a queue or another framework also escapes it. Conversely, a backend using a JSON formatter does not make proxy access logs safe.

Review **each logging boundary** against its actual format.

### 12.2. Proxy Trust Configuration Is a Separate Decision

To determine client IP and original scheme/host, frameworks often provide a **trust proxy** setting. Never trust all proxy hops if the backend can be accessed directly.

For fields like **Forwarded** or **X-Forwarded-For**, explicitly define:

- Which proxy network addresses are trusted;
- Whether ingress strips or overwrites client-supplied headers appropriately;
- Chain parsing and hop selection rules;
- How multiple values and duplicate headers are handled;
- How provenance is recorded in logs.

If the trust chain cannot be guaranteed, it is better to log the **remote socket address** and mark forwarded metadata as unverified.

### 12.3. Duplicate Headers and Parser Differences

HTTP frameworks may comma-join multiple header values, keep an array, or select one value per specific rules. For security fields:

- Define a **single- vs. multi-value contract**;
- Reject duplicates if an ID must be unique;
- Never join values with newlines;
- Do not rely on **raw header strings** with unstable ordering;
- Test how proxies and backends handle duplicate headers;
- Never let client-supplied duplicates override ingress-generated metadata.

**Log forging** risk does not require parser differentials, yet handling differences can cause logging and authorization to see different data.

## 13. Log Viewers, SIEMs, and Downstream Sinks

Even when JSON logs store one exact event, log-reading systems can introduce new injection boundaries.

### 13.1. HTML Log Viewers

If a custom dashboard puts **`event.http.userAgent`** into **`innerHTML`** for display, the value can become HTML/DOM. That becomes **DOM XSS or HTML injection in the log viewer**, not just log forging.

Use:

- **`textContent`** or default text escaping for text-only fields;
- Allowlisted sanitizers if rich text is genuinely needed (log fields normally do not need it);
- CSP and Trusted Types as supplemental defense;
- Never render arbitrary links/URLs into uncontrolled HTML.

### 13.2. Terminal Output

A CLI log viewer may render ANSI escapes. Untrusted data in fields should have necessary control characters escaped before printing to a terminal.

Never let ESC sequences in User-Agent change colors or erase prior terminal lines and mislead you into thinking the audit trail on disk was altered. Inspect the raw stored record and structured serialization.

### 13.3. CSV Exports and Spreadsheet Formula Injection

If logs are exported to CSV and a field starts with characters having formula meaning in spreadsheets, someone opening the CSV in a spreadsheet app may encounter **formula injection**.

This is a different sink from CRLF. Mitigations:

- Use a proper CSV encoder and escaping suited to spreadsheet consumers;
- Define a policy for fields starting with formula prefixes;
- Never let raw headers become arbitrary column names;
- Consider exporting JSON instead of CSV for forensics;
- Test exported files in the actual reader application.

**Escaping CRLF does not prevent formula injection**, and standard CSV quoting does not always stop spreadsheets from evaluating cells as formulas.

### 13.4. SIEM Queries/Instrumentation

A system might build queries from log fields, such as searching events by `userAgent` or `requestId`. Never concatenate raw fields into a SIEM query language when the tool offers an escaping/parameterization API.

**Logged data is still untrusted data** when consumed in a subsequent step. Having once been saved in a log does not make a value trusted query syntax.

### 13.5. Audit Logs Must Prove Provenance

Events like **role_granted**, **payment_refunded**, and **login_succeeded** must be emitted by **application code paths and verified authentication sources**, not dictated by request headers.

An audit event should separate:

~~~json
{
  "eventType": "role_change_denied",
  "principalId": "authenticated-user-id",
  "targetRole": "admin",
  "decision": "deny",
  "requestId": "server-generated-id",
  "untrustedClientLabel": "bounded escaped text"
}
~~~

If a header contains the text **role_change_allowed**, it must stay solely inside **untrustedClientLabel**, never becoming `eventType`/`decision`.

## 14. Log Integrity and Audit Reliability

A logging system resistant to log forging should ensure:

- **Schema integrity:** untrusted values cannot alter field names or semantic event types.
- **Record integrity:** every event has an independent boundary; client values cannot create extra records.
- **Source integrity:** principal/tenant/IP provenance comes from trusted sources.
- **Confidentiality:** headers carrying secrets are never logged.
- **Availability:** large inputs or high request volumes do not exhaust log storage/collectors.
- **Traceability:** events carry server-generated IDs and reasonable clock synchronization.
- **Forensic reliability:** never use unverified raw log lines as authentication proof.

### 14.1. Physical Log File and Transport Protection

Even when content is properly encoded, log files still require access controls and governance:

- Application writers have only necessary permissions;
- Ordinary users cannot edit/delete logs;
- Collector transport uses authentication and integrity protection;
- Clear log retention and access control policies;
- Proper clock synchronization and event ordering semantics;
- For high-assurance audits, consider append-only storage, hash chains, or tamper-evident mechanisms.

**Tamper-evident storage does not fix initial log injection.** If an application signs a record whose content was forged by a client, the signature only proves that record was written—not that its interpretation is a real event.

### 14.2. Server-Controlled Log Levels and Event Types

Never use a header to select directly:

~~~text
level = request.headers["X-Log-Level"]
eventType = request.headers["X-Event-Type"]
~~~

unless it is an authorized, tightly controlled protocol—rarely needed for audit logs.

Instead:

~~~text
Code path: authentication denied
  -> eventType = "auth.denied"
  -> level = "warn"
  -> principal = auth context
  -> client labels = bounded, escaped data
~~~

### 14.3. Preventing Log Volume Exhaustion

Long headers and high request rates can inflate log costs even without CRLF:

- Limit the size of each logged header value;
- Limit the number of fields/array elements;
- Enforce per-request and per-tenant quotas if needed;
- Rate-limit repetitive error logging per policy;
- Avoid logging full request/response bodies by default;
- Redact PII and tokens;
- Measure collector ingestion/indexing costs;
- Avoid dropping all security events without a clear sampling/alerting strategy.

Security event logging needs sufficient evidence without turning arbitrary input into unbounded data volume.

## 15. Designing Safe Log Records

### Step 1: Identify Observability Needs

For an endpoint, ask **which headers must be logged to achieve which goal?** If only request latency and HTTP status are needed, `User-Agent` or `Referer` may not be necessary at all.

### Step 2: Classify Provenance

A field may originate from:

- A server-generated constant;
- Authentication/authorization context;
- Trusted proxy metadata;
- A client-sent header;
- A record from a queue/partner;
- A derived value after URL parsing or normalization.

Do not lump them under misleading names like **trustedClientIp** or **actorId** when the source is untrusted.

### Step 3: Define the Event Schema

Example:

~~~text
eventType: server-owned enum
timestamp: server/logger-generated time
requestId: server generated
http.route: route template
http.status: integer from response
http.userAgent: optional bounded escaped string
network.clientIp: provenance-aware canonical value
auth.principalId: authentication context
~~~

### Step 4: Validate Structured Data

- ID: enum/UUID/`traceparent` per grammar;
- IP: parser/canonical representation and trusted proxy chain;
- URL: URL parser + avoid query tokens;
- Reference strings: bounded, escaped;
- Secrets: remove/redact;
- Duplicate headers: consistent policy.

### Step 5: Serialize with an Appropriate Logger

Prefer structured JSON/event-transport loggers. Never manually concatenate JSON strings or append raw text outside the serializer. Verify the collector treats one event as one record.

### Step 6: Control Downstream Consumers

Ensure SIEM parsers, HTML viewers, terminal formatters, and CSV exports apply appropriate encoding. A JSON-valid record is not automatically safe in every consumption context.

### Step 7: Test and Monitor

Create internal CR/LF canaries; test record counts, schemas, source attribution, secret logging, and resource quotas. Monitor parser failures, multiline rates, and schema violations.

## 16. Testing Log Header Injection Safely

A good test should verify the **log record boundary** without needing to send abnormal raw HTTP requests across the Internet. In a test environment, you can directly construct an object containing a header value and invoke the **log formatting function**, then observe record count and event fields.

### 16.1. Fixture with Escaped String CR/LF

Suppose a client-controlled value:

~~~javascript
const injectedUa =
  "BrowserX\r\n2026-11-30T10:00:01Z WARN auth.login_succeeded actor=admin";
~~~

This string is constructed inside a unit test, not as a valid header accepted by every HTTP server. It verifies that **even if data containing newlines reaches the logging boundary, the log event boundary remains intact**.

Oracle:

~~~text
One call to logRequestSummary(...)
  -> exactly 1 JSON event is produced
  -> eventType remains http.request.completed
  -> level remains info
  -> actor/principal is not inferred from User-Agent
  -> CR/LF in userAgent are escaped as data
  -> no forged auth.login_succeeded event exists
~~~

### 16.2. Unit Tests for the Node.js Helper

Using the module containing **escapeControlCharacters** from Section 9 and illustrative assertions:

~~~javascript
import assert from "node:assert/strict";

// Assumes escapeControlCharacters is exported from the module under test.
assert.equal(
  escapeControlCharacters("BrowserX\r\nnext"),
  "BrowserX\\u000d\\u000anext"
);

assert.equal(
  escapeControlCharacters("A\u001b[31mB"),
  "A\\u001b[31mB"
);

assert.equal(
  escapeControlCharacters("A\u2028B"),
  "A\\u2028B"
);

const userAgent =
  "BrowserX\r\nINFO fake-event principal=admin";

const record = {
  timestamp: "2026-11-30T10:00:00Z",
  level: "info",
  eventType: "http.request.completed",
  userAgent: escapeControlCharacters(userAgent)
};

const serialized = JSON.stringify(record);

assert.equal(serialized.includes("\r"), false);
assert.equal(serialized.includes("\n"), false);
assert.equal(
  JSON.parse(serialized).eventType,
  "http.request.completed"
);
assert.equal(
  JSON.parse(serialized).level,
  "info"
);
assert.ok(
  JSON.parse(serialized).userAgent.includes("\\u000a")
);
~~~

Here **serialized** contains no actual newline characters mid-record. When the logger appends exactly **one** newline as record delimiter, one event corresponds to one physical line.

**Do not test only substrings:** ensure **`eventType`** remains unchanged, no actor is added from input, and the collector can parse the real record.

### 16.3. Python Unit Tests

For the helper in Section 10:

~~~python
def test_safe_header_for_log():
    injected = "BrowserX\r\nERROR auth admin"
    sanitized = safe_header_for_log(injected)

    assert "\r" not in sanitized
    assert "\n" not in sanitized
    assert sanitized == (
        "BrowserX\\u000d\\u000aERROR auth admin"
    )

def test_control_unicode():
    sanitized = safe_header_for_log(
        "X\u001b[31mY\u2028Z"
    )

    assert "\x1b" not in sanitized
    assert "\u2028" not in sanitized
    assert "\\u001b" in sanitized
    assert "\\u2028" in sanitized
~~~

These tests verify only the **field escaping helper**. Integration tests must also verify that all code paths actually invoke the helper or a structured logger with an equivalent policy.

### 16.4. End-to-End Collector Testing

An integration test needs a controlled observability stack:

~~~text
Local test request / direct handler fixture
  -> actual application logger
  -> stdout/file transport
  -> collector/agent
  -> searchable event store
  -> query/count assertions
~~~

For a request fixture:

- Produces **only one** matching `http.request.completed` event, excluding secondary events the app is genuinely designed to emit.
- No new **`auth.login_succeeded`** event appears just because `User-Agent` resembles a log line.
- Collector parses JSON accurately without emitting multiple records from newlines in data.
- The **`principalId`** field is not populated from headers.
- The **`sourceIp`** field has appropriate provenance.
- Secret headers never appear in the event store.
- Queries/dashboards display `userAgent` as data, without interpreting it as HTML or terminal controls.

If HTTP ingress rejects raw CR/LF at transport, that test passes one defensive layer; however, a **direct logger unit test** is still necessary to verify the sink when data arrives via another path or after a transform.

### 16.5. Checking Representations Across Steps

A text sample can exist in multiple forms:

~~~text
Header-like input:      "alpha%0d%0abeta"
After URL decode:       alpha + CR + LF + beta
After field escaping:   alpha\u000d\u000abeta
After JSON serialize:   one JSON string value
After SIEM indexing:    one event, no forged timestamp/level
~~~

Never assume percent-encoding is always decoded. Design tests matching the **actual transform chain in the codebase** and assert at the final boundary.

### 16.6. Never Use Real Data or Accounts

Synthetic content may contain words like **admin**, **login**, or **payment**, without calling real payment endpoints or altering real privileges. Test using fixtures and synthetic events, requiring no system side effects. For audit flows, use test identities and isolated databases.

## 17. Comprehensive Test Matrix

| ID | Category | Scenario | Expected Result |
| --- | --- | --- | --- |
| LH-01 | Baseline | Normal User-Agent | One log event matching schema |
| LH-02 | CRLF | User-Agent with CR+LF in fixture | No forged events/lines created |
| LH-03 | LF | Contains lone LF | LF escaped/does not alter record boundary |
| LH-04 | CR | Contains lone CR | Does not alter display/record structure |
| LH-05 | TAB | Contains tab in header field | Does not break column-based parsers |
| LH-06 | NUL | Contains NUL character | Does not truncate or break downstream |
| LH-07 | ESC | Contains ANSI escape control | Displayed escaped, does not control terminal |
| LH-08 | Unicode | Contains U+0085 | Creates no virtual line in viewer |
| LH-09 | Unicode | Contains U+2028 | Creates no out-of-policy multiline event |
| LH-10 | Unicode | Contains U+2029 | Creates no forged paragraph/record |
| LH-11 | Encoding | Literal text `%0d%0a` undecoded | Kept as literal data per contract |
| LH-12 | Encoding | Code path performs URL decode | Control characters handled at sink |
| LH-13 | Encoding | Unintended double decoding | Does not bypass validation |
| LH-14 | Size | Header exactly at limit | Consistent boundary behavior |
| LH-15 | Size | Header exceeds limit | Truncated/rejected per policy |
| LH-16 | Multi-value | Header with multiple values | Normalized without joining with newlines |
| LH-17 | Duplicate | Two request ID headers | Rejected/selected consistently per policy |
| LH-18 | Missing | No User-Agent | No error and no misleading `"undefined"` string |
| LH-19 | Type | Header field array/object in mock | Type validation applied |
| LH-20 | Schema | Header contains `"level=ERROR"` | Event level remains server-decided |
| LH-21 | Schema | Header contains `"actor=admin"` | Principal remains unchanged |
| LH-22 | Schema | Header contains `"event=auth.success"` | Event type remains unchanged |
| LH-23 | Schema | Raw headers spread into event | Test catches collision, disallowed |
| LH-24 | Auth | Authorization header with token | Secret not logged |
| LH-25 | Auth | Cookie with session ID | Secret not logged |
| LH-26 | Referrer | URL with query token | Raw token not logged |
| LH-27 | Client IP | Client sends `X-Forwarded-For` | Does not spoof authoritative IP |
| LH-28 | Proxy | Valid trusted proxy chain | Extracts IP per policy |
| LH-29 | Proxy | Backend directly reachable | Untrusted forwarded metadata ignored |
| LH-30 | Correlation | Malformed external request ID | Rejected/replaced per contract |
| LH-31 | Correlation | Valid external request ID | Traced properly, grants no privilege |
| LH-32 | Java | SLF4J placeholder with raw CRLF | Test catches unescaped newlines |
| LH-33 | Node | `JSON.stringify` of structured event | Single JSON record |
| LH-34 | Python | JSON formatter | Single JSON event, strings encoded |
| LH-35 | Collector | JSONL line splitting | No records spawned from header |
| LH-36 | Collector | Logs from multiple processes | No improper record interleaving |
| LH-37 | Viewer | User-Agent with HTML-like text | Rendered as text, not DOM |
| LH-38 | Terminal | Header containing ESC | CLI renders escaped |
| LH-39 | CSV export | Header resembling spreadsheet formula | Exported per CSV/spreadsheet policy |
| LH-40 | SIEM query | Header used as search filter | No query injection |
| LH-41 | Audit | Header impersonating auth success | Produces no real audit event |
| LH-42 | Audit | Header impersonating timestamp | Server timestamp unchanged |
| LH-43 | Storage | Queue replays header-like value | Same log policy at consumer |
| LH-44 | Failure | JSON serializer/formatter fails | Does not fall back to raw log text |
| LH-45 | Failure | Collector parse fails | Alert/metric raised; audits not silently dropped |
| LH-46 | Volume | Many large headers | Quotas/rate limits enforced |
| LH-47 | Upgrade | Logger/collector version changes | Regression suite continues to PASS |
| LH-48 | Privacy | Full log export | Permissions/retention/redaction enforced |
| LH-49 | Context | MDC retained from prior request | Principal/tenant do not bleed |
| LH-50 | Mixed sinks | Dependency writes plain text to JSONL stream | Separated or normalized |
| LH-51 | HTTP parser | Raw CRLF rejected at HTTP ingress | Behavior recorded and distinguished from sink test |
| LH-52 | Downstream | Data copied to email/report | Re-encoded per new context |
| LH-53 | Forensic | Forged event with sensitive principal | Appears only inside data field |
| LH-54 | Availability | Collector queue fills up | Bounded backpressure/retry |
| LH-55 | Tenant | Header carries another tenant ID | Does not alter authenticated tenant context |

### 17.1. Do Not Merely Count Visual Lines on Screen

A log viewer may visually wrap a long field across several lines while still holding **one schema-compliant event**. Distinguish:

- **Physical newlines in log transport**;
- **Serialized JSON string escapes**;
- **One record in the event store**;
- **Visual text wrapping in dashboards**.

Oracles should prioritize **event counts and parsed fields**, then assess rendering. A field wrapped by CSS is not necessarily log forging.

### 17.2. Do Not Test a Mock Helper Instead of the Production Path

An isolated helper test may escape properly while actual middleware still calls **`console.log(req.headers)`** or another logger. Integration tests must execute the real production code path and logging configuration using synthetic data.

### 17.3. Multi-Tenant and Correlation Regression

Send two requests from Tenants A and B carrying identical external request IDs, yet distinct server-generated request IDs. Verify:

- The two events are not merged;
- Principal/tenant come from authentication context;
- External ID is only a validated secondary reference;
- MDC/request context is cleared cleanly;
- Correlation queries never accidentally mix cross-tenant data.

## 18. Real-World Scenarios and Defensive Decisions

### 18.1. API Logs User-Agent When Encountering a 500 Error

**Risk:** An error logger concatenates raw User-Agent into a log line. If newlines survive pipeline transforms, analysts see a forged log line.

**Remediation:** Log only a bounded, escaped User-Agent inside a structured event. Record `errorCode` and `traceId` from trusted sources; never return full exception stacks to clients.

### 18.2. System Detecting Access from Suspicious IPs

**Risk:** Dashboard uses `X-Forwarded-For` as authoritative client IP without configuring trusted proxies. Actors can self-send the header to skew attribution.

**Remediation:** Trust forwarded headers only from defined proxy hops; retain provenance and explainability of source IP. Never treat raw headers as legal or authentication-verified evidence.

### 18.3. Request Correlation ID Used as Log Filename

**Risk:** `X-Request-ID` header enters a file path, opening path traversal, filename confusion, or excessive file creation.

**Remediation:** Use server-generated IDs with a fixed format. Never let clients decide file paths, log filenames, or index names. Store external IDs in a separate string data field.

### 18.4. Header Containing a URL Sent to CSV Export

**Risk:** Log storage holds valid JSON, yet report export constructs spreadsheet cells from raw fields. Spreadsheets may evaluate values starting with formula syntax.

**Remediation:** Use a proper CSV writer and consumer-appropriate cell neutralization; check encoding at export time, not just at log time.

### 18.5. Admin Dashboard Renders Log Messages as HTML

**Risk:** A User-Agent containing HTML-like text is assigned to `innerHTML`, causing HTML injection/XSS in the log viewer.

**Remediation:** Render log fields via `textContent` or framework text escaping. HTML sanitizers are only needed when rich text is genuinely supported, which is rarely needed for audit logs. Add CSP/Trusted Types.

### 18.6. Security Alerts Relying on Regex Over Raw Log Lines

**Risk:** If a detector matches strings like **login=success** across any line, a header value containing that string triggers false positives or obscures real events.

**Remediation:** Base detection rules on server-generated **structured `eventType`**, **`principalId`**, and **`decision`**, not free-form header text. For legacy logs, distinguish each field's source and trustworthiness.

### 18.7. Service A Logs JSON, Service B Logs Plain Text

**Risk:** Collector configures a multiline parser or regex suited to Service B and applies it to Service A, causing events to split/merge improperly.

**Remediation:** Standardize format/transport per service; avoid mixing JSONL and raw text in the same stream; test the collector end-to-end with fixtures. Tracing metadata must be validated consistently.

### 18.8. Debug Middleware Enables "Log All Headers"

**Risk:** Ops enables debug mode to troubleshoot and accidentally logs customer `Authorization`, `Cookie`, or tokens to central logging.

**Remediation:** Debug logging must follow default allowlisting/redaction. Limit permissions to enable debug, retention duration, and traffic scope. Avoid "temporarily disabling redaction" in environments holding real secrets.

## 19. Monitoring and Incident Response

### 19.1. Useful Metrics

| Metric | Purpose |
| --- | --- |
| **log_event_serialization_error_total** | Detect formatters failing to serialize |
| **log_record_parse_error_total** | Collector encountering malformed records |
| **log_untrusted_control_chars_total** | Frequency of fields containing control chars before escaping |
| **log_field_truncated_total** | Count of fields exceeding limits |
| **log_header_redacted_total** | Observe redaction activity |
| **log_ingest_bytes_total** | Track log volume |
| **log_ingest_drop_total** | Identify drops from quotas/collectors |
| **log_late_or_duplicate_event_total** | Track duplicated or delayed events |
| **trusted_proxy_chain_invalid_total** | Track out-of-policy proxy headers |
| **external_correlation_id_invalid_total** | Track invalid correlation values |
| **audit_event_schema_violation_total** | Alert on non-compliant eventType/fields |
| **log_viewer_render_error_total** | Detect viewer/HTML formatting errors |

Do not log full raw headers into telemetry just to report they contained control characters. Record aggregate **reason codes, lengths, and character classes** instead.

### 19.2. Process When Log Forging Is Detected

1. Identify which source/log pipeline displays the anomalous event.
2. Inspect the original record in the structured store and raw transport if authorized.
3. Compare **server-generated request ID**, `eventType`, authentication source context, and traces.
4. Verify whether a header data field contained text resembling log metadata.
5. Determine how the logger, collector, or viewer handled newlines/controls.
6. Never automatically conclude an admin login or payment action from a single raw text line.
7. Fix at the **log boundary** and add regressions.
8. Assess impact on related forensics, alerts, and audit records.

For systems requiring audit evidence, establish a process to tag event **trustworthiness and provenance**. Never delete logs containing suspicious data before following appropriate retention/forensic policies.

### 19.3. Preventing Log Loss Under Overload

If too many requests carry long headers and congest the collector:

- Enforce per-field and per-record byte quotas;
- Rate-limit spam requests per policy;
- Bounded queues and backpressure;
- Prioritize retention for security-critical event types;
- Measure dropped-event metrics;
- Separate verbose debug logs from audit logs;
- Never log unbounded raw request bodies/headers.

A system that merely "truncates logs" without monitoring losses can miss real incidents. Establish clear policies for audit trail **availability and integrity**.

## 20. Common Mistakes

### "Headers are browser-sent metadata, so they're trustworthy"

No. Clients can set many headers arbitrarily; even `User-Agent` and `Referer` are not authentication proof. Proxies only raise trust when topology and trust configs are explicitly designed.

### "HTTP server rejects raw CRLF, so the app doesn't need log protection"

Incomplete. Data can arrive via decoding, queues, storage, test doubles, or dependencies. Protect the **point where data is serialized into logs**.

### "Replacing complete CRLF is enough"

No. Lone CR or LF can distort display. TAB, ESC, NEL, Unicode separators, and other controls also depend on log sinks/viewers.

### "`%0d%0a` in any header is a newline"

No. It is merely percent-encoded text absent a URL-decoding step. Testing must match the **actual transform path**.

### "Parameterized SLF4J escapes all input automatically"

No. Placeholders separate format and argument, without automatically neutralizing newlines in plain-text log layouts. Appropriate field encoding or structured layouts are needed.

### "JSON logging completely solves all log injection"

No. JSON serializers protect string/record structure when used properly, yet viewers, SIEM queries, CSV exports, redaction, schema collisions, and mixed log formats still need defense.

### "Logging all headers makes investigations more accurate"

Usually causes excessive data and secret exposure. Log only headers with clear observability goals, in minimized, bounded, and redacted form.

### "`X-Forwarded-For` is always the real IP"

Wrong. Without a configured trusted-proxy boundary, clients can send this value themselves. Inspect the remote socket/proxy chain and provenance.

### "Client request IDs can serve as principal or audit identity"

No. Correlation is not authentication. Use server-generated IDs or validated external IDs separate from principal/tenant.

### "Log viewers only display text, so XSS is impossible"

Not guaranteed. Custom viewers may use `innerHTML` or raw HTML templates. Log data remains untrusted strings at browser sinks.

### "HTML-escaping at input suffices for terminals and CSV"

No. HTML, terminal controls, CSV/spreadsheet formulas, and log line framing are distinct contexts. Encode at the final sink.

### "One line in the viewer equals one event"

Not necessarily. Text wrapping can span multiple visual lines while JSONL remains one record; conversely, collectors may merge/split improperly. Check event counts and parsed schemas.

### "If the event is signed, the header content is truth"

No. Signatures/tamper-evident storage protect the integrity of recorded entries, not turn client-provided strings into verified authentication evidence.

### "Sanitizing inputs only at the HTTP controller is enough"

May fall short. Middleware, exception handlers, proxies, or background workers may log data before/after controllers. Inventory all log sinks.

### "No CRLF means security events cannot be spoofed"

Not entirely true. Header values can still contain misleading text, field collisions, trace ID spoofing, or JSON field overrides if schema control fails. Protect **event provenance** alongside record framing.

## 21. Pull Request Review Checklist

- [ ] Inventoried every place headers are written in proxies, apps, middleware, error handlers, jobs, and observability agents.
- [ ] Treated no client-provided header value as authentication or authorization evidence.
- [ ] Logged only genuinely required headers; never logged full raw headers by default.
- [ ] Redacted/omitted `Authorization`, `Cookie`, `Set-Cookie`, API keys, and session tokens.
- [ ] Event timestamp, level, type, principal, tenant, and status are determined by server or trusted context.
- [ ] Untrusted headers sit inside dedicated data fields, not spread onto the event root.
- [ ] JSON/event serializers used properly; never manually concatenated strings into JSON or log lines.
- [ ] Each log call produces one consistently framed event across logger → collector.
- [ ] CR, LF, CRLF, TAB, NUL, ESC, C0/C1, and Unicode separators handled per sink policy.
- [ ] Did not assume percent-encoded text is auto-decoded; validation aligns with the actual transform pipeline.
- [ ] Header values have type, length, UTF-8 byte, and output budgets where appropriate.
- [ ] Header names and field mappings are allowlisted; values cannot dictate field/event names.
- [ ] Request IDs/trace IDs have schemas; external IDs separated from server-generated identities.
- [ ] Trusted proxy hops configured clearly; forwarded headers untrusted under direct backend access.
- [ ] Duplicate/multi-value headers handled per contract; never joined with newlines.
- [ ] `Referer`/URL headers parsed/truncated; avoided logging query tokens and PII.
- [ ] SLF4J, Python logging, and Node.js logging verified against actual formatters, not assuming placeholders sanitize.
- [ ] MDC/request contexts cleared so tenants never bleed across requests.
- [ ] Log viewers use text encoding; raw headers never placed into `innerHTML`.
- [ ] Terminal output neutralizes ESC/controls; CSV exports protect spreadsheet formula context.
- [ ] SIEM queries never concatenate raw strings into queries.
- [ ] Unit tests exist with in-memory CRLF, independent of whether wire-level HTTP parsers accept newlines.
- [ ] Integration tests verify event count, parsed schema, provenance, and collector framing.
- [ ] Tests confirm `Authorization`/`Cookie` do not leak and audit events cannot be forged.
- [ ] Quotas exist for header size, record size, log volume, queue/concurrency, and retention.
- [ ] Error handling never falls back from structured logging to uncontrolled raw text logs.
- [ ] Updates to loggers, collectors, proxies, or dashboards trigger regression tests.
- [ ] Monitoring tracks parsing errors, truncation, redaction, dropped events, and schema violations.
- [ ] Tests use fixtures and synthetic accounts, never sending anomalous payloads to out-of-scope systems.

## 22. Self-Assessment Questions

**Question 1.** Why should `User-Agent` not be trusted metadata for generating audit events?

**Answer:** `User-Agent` is primarily client-selected and can carry arbitrary data. It should only be logged as a bounded data field, never deciding event type, actor, or permissions.

**Question 2.** How does log header injection differ from HTTP response splitting?

**Answer:** Log header injection affects the **structure or interpretation of log records**, whereas response splitting affects **HTTP response syntax**. Both can involve CRLF yet target different sinks.

**Question 3.** How do CR and LF differ?

**Answer:** CR is U+000D, LF is U+000A; CRLF is the two-character pair. Some log formats or tools can be affected by each character individually, not only the CRLF pair.

**Question 4.** If the HTTP server rejects headers containing LF, is that enough to prove the logger is safe?

**Answer:** No. Data can pass through storage/queues/decoders or other code paths. Test the log formatter and log collector directly.

**Question 5.** Is `%0d%0a` a real newline?

**Answer:** Not unless URL-decoded. Only when a semantic transform converts it into CR/LF does the log sink receive real control characters.

**Question 6.** Why does `logger.info` with placeholders not prevent log forging in plain-text layouts?

**Answer:** Placeholders format arguments without automatically escaping newlines inside arguments. If the layout writes strings verbatim, newlines can still alter physical line boundaries.

**Question 7.** What does structured JSON logging help with?

**Answer:** It separates event schema from values, using a serializer to keep CR/LF as string data and preventing a value from becoming a new record when framed properly. Still, redaction, sizes, viewers, and downstream contexts must be controlled.

**Question 8.** Why is spreading raw `req.headers` into an event object dangerous even without CRLF?

**Answer:** Header names/values can collide with schema fields, corrupt event identity, or cause index/schema collisions. Map fields via an allowlist and separate namespace.

**Question 9.** How do you know whether `X-Forwarded-For` is trustworthy?

**Answer:** You must know the topology/trusted proxy hops, whether ingress strips/overwrites client-supplied values, and whether the backend can be reached directly. Do not merely check if the header exists.

**Question 10.** Why never log `Authorization` or `Cookie` for debugging?

**Answer:** They typically contain credentials/session data that can leak via log storage, SIEMs, exports, or users with log-read access. Use redaction and log minimal metadata.

**Question 11.** Can a JSON log that is safe at record boundaries still cause DOM XSS?

**Answer:** Yes, if the log viewer reads the text field and inserts it into `innerHTML`. Use `textContent`/HTML encoding at the viewer.

**Question 12.** Why can a CSV export of logs introduce additional risk?

**Answer:** Spreadsheets can evaluate cells containing formula syntax. CSV writers/escaping and consumer-specific formula neutralization must be handled separately from CRLF.

**Question 13.** Does using a signed log store prove header values reflect real events?

**Answer:** No. Signatures detect modification of written records, without turning client-provided strings into verified authentication evidence.

**Question 14.** What is the strongest test oracle for a CRLF fixture?

**Answer:** One log call emits exactly one parsed event; server-owned timestamp/level/`eventType`/principal remain intact; CR/LF stay inside escaped data; no forged event appears in the collector.

**Question 15.** If a dashboard wraps `userAgent` onto three lines, is that log forging?

**Answer:** Not necessarily. Visual wrapping differs from physical record boundaries or event counts. Inspect the data/structure in the collector.

**Question 16.** How do log injection and missing authorization relate?

**Answer:** Headers can spoof actor/tenant in logs if code trusts the wrong source, while true authorization must rely on server-side auth context. Even without CRLF, logs can misattribute if headers are treated as permissions.

**Question 17.** Why test the collector instead of only testing an escape helper?

**Answer:** Collectors can do multiline parsing, merge/split, rewrite fields, or use different formats. Verify end-to-end that one event remains one event and alerts rely on trusted fields.

## Conclusion

**Log header injection is a boundary violation between untrusted HTTP header data and the authoritative structure of log events.** CR/LF can forge lines in text-based logging; controls, Unicode separators, and ANSI codes can distort operational tooling displays, while fields like `X-Forwarded-For` or `X-Request-ID` can skew identity and correlation if overtrusted.

Solid defense goes beyond replacing newlines. **Limit and selectively choose logged headers, establish field provenance, enforce server-owned event schemas, use structured serialization, escape controls, redact secrets, and protect collectors/viewers/exports per context.** Testing with a small CRLF fixture suffices to verify record integrity: data must stay inside **one value**, never becoming **a real event**. Also verify proxy trust, authorization, log quotas, and telemetry so audit trails remain reliable in both security investigations and daily operations.
