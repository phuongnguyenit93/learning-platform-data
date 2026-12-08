# Preventing log injection from input

Logs serve as evidence for operations, incident investigation, and anomaly detection. If an API writes client-controlled data directly into logs, an attacker can inject forged lines, corrupt event structure, conceal activity, or cause a SIEM system to misparse records. Dangerous payloads can arrive via query strings, headers, usernames, filenames, validation errors, webhooks, message queues, or exceptions from downstream services.

Log injection is often called log forging when input data creates fake log entries or alters how readers interpret real ones. CR/LF is the most obvious vector, but tabs, delimiters, control characters, ANSI escapes, Unicode line separators, and bidirectional control characters can also cause confusion. Structured logging reduces this risk, yet it is only safe when serializers and the entire pipeline preserve event boundaries.

In the `SECURITY_API_SECURITY` module, logs must support monitoring without exposing data or introducing new attack surfaces. This lesson focuses on handling untrusted input before logging, designing event schemas, sink-appropriate encoding, Java/SLF4J examples, and end-to-end testing.

## Learning objectives

After this lesson, learners can:

- Explain log injection/log forging and how data enters logs.
- Identify risks from CRLF, delimiters, control characters, Unicode, and terminal escapes.
- Distinguish parameterized logging, structured logging, sanitization, and output encoding.
- Design event schemas with field allowlists and size limits.
- Write safe logs with Java/SLF4J without losing essential investigative context.
- Avoid logging credentials, PII, raw bodies, and untrusted downstream errors.
- Protect logs at collectors, SIEMs, dashboards, terminals, and file exports.
- Build tests verifying that one request cannot forge another event.

## 1. What is log injection?

### 1.1. Log injection and log forging

Log injection occurs when untrusted data is written into logs in a way that alters the content or structure expected by the logging system. Log forging is a variant where an attacker exploits this to fabricate entries—for instance, inserting a line whose timestamp and severity mimic a legitimate security event.

This flaw is commonly categorized as CWE-117 (Improper Output Neutralization for Logs): data entering logs is not neutralized or encoded appropriately for the format used by the log sink.

Suppose an application writes text logs:

```text
2026-11-18 10:12:00 WARN Login failed user=alice
```

A client sends a username containing a newline character:

```text
alice
2026-11-18 10:12:01 INFO Login succeeded user=admin
```

If the application concatenates the raw username into the log message, the output can appear as two separate events. Operators or analysis tools may believe `admin` logged in successfully even though that event never happened.

### 1.2. Impact

Log injection can cause:

- **Event forging:** injecting `INFO`, `WARN`, or `ERROR` lines to fabricate false evidence.
- **Incident concealment:** adding decoy lines or breaking delimiters so real events are misparsed.
- **Alert distortion:** pushing metrics, correlation rules, or alerts into inaccurate states.
- **Pipeline disruption:** producing malformed JSON/CSV/syslog records that cause parsers to drop events or halt processing.
- **Attacks on log viewers:** injecting HTML/JavaScript into dashboards or ANSI escapes into terminals.
- **Denial of service:** sending huge strings, multi-line inputs, or payloads that spike log volume, indexing, and storage.
- **Data exposure:** when operators enable debugging during investigations, raw inputs may contain tokens, passwords, or PII.

Logs are frequently relied upon as post-incident evidence. If attackers can fabricate or corrupt that evidence, investigation time increases and response decisions may be wrong.

### 1.3. Entry points where input can reach logs

Usernames and request bodies are not the only risks. Inspect:

| Source | Examples | Risks |
|---|---|---|
| Path/query | `/users/{name}`, `?search=...` | CRLF, delimiters, tokens in queries |
| HTTP headers | `User-Agent`, `Referer`, custom headers | Control characters, oversized values, spoofed client metadata |
| Cookie/authentication | Session ID, bearer token, API key | Credential exposure and injection |
| Form/JSON | Username, email, display name, search term | Newlines, Unicode, oversized raw payloads |
| File metadata | Filename, MIME type, archive entry name | Path traversal, control characters, log forging |
| Validation error | Invalid field/value | Exception messages reflecting raw input |
| Downstream response | Error body, remote message, partner reference | Another service may be compromised or return untrusted data |
| Queue/webhook | Event ID, topic metadata, message fields | Producers may be compromised or messages replayed |
| Exception | `getMessage()`, nested cause | Exception text may contain attacker input |
| Trace baggage/MDC | Correlation ID, tenant tag | Client-sent headers may enter log context |

Principle: any value controllable by clients, partners, other workloads, or external systems is untrusted data for logging purposes.

## 2. Threat model: where does data flow?

### 2.1. More than just a log file

An event may pass through many sinks:

```mermaid
flowchart LR
    I[Untrusted request / message] --> A[API and application]
    A --> E[Log event schema]
    E --> S[Serializer / appender]
    S --> C[Collector / agent]
    C --> P[Pipeline / parser]
    P --> D[Log storage / SIEM]
    D --> V[Dashboard / terminal / export]
```

Each step can transform how data is represented. A JSON serializer may escape newlines properly, yet a collector might decode them and split lines incorrectly. A dashboard might render a field as HTML. A terminal might execute ANSI escapes. A CSV export might interpret fields as spreadsheet formulas.

Therefore, protecting only at the controller or only at the appender is insufficient. You must understand the formats and behavior of the entire pipeline.

### 2.2. Sink types and required encodings

| Sink | Common attack vectors | Controls |
|---|---|---|
| Plain text file | CR/LF and delimiters creating fake records/fields | Escape control characters and delimiters; cap lengths |
| JSON Lines | Newlines or quotes breaking records if JSON is concatenated manually | Use a JSON serializer; one event per JSON object |
| Syslog | CR/LF or structured-data delimiters | Use a syslog library with protocol-compliant escaping |
| Terminal/CLI | ANSI escapes, carriage returns, backspaces | Escape control/ANSI sequences; never print raw input |
| HTML dashboard | HTML/scripts in log fields | Contextual HTML encoding; never render raw HTML |
| CSV/spreadsheet export | Formulas starting with `=`, `+`, `-`, `@` | CSV quoting and dedicated spreadsheet formula mitigation |
| SIEM/parser | Key/value delimiters or spoofed field names | Schema allowlist, typed fields, and strict parsing |

Output encoding must match the final destination. JSON escaping does not replace HTML encoding; HTML encoding does not replace terminal escaping.

## 3. Dangerous payload patterns

### 3.1. CR and LF

CR (`\r`) and LF (`\n`) can create new records in line-oriented log formats. Payloads may be sent literally or URL-encoded:

```text
alice%0d%0a2026-11-18 INFO login-success user=admin
```

Application frameworks often URL-decode inputs before controllers handle them. Always test values after actual decoding steps, not merely raw strings on the wire.

### 3.2. Delimiters and field injection

If logs use `key=value`, spaces, `=`, `|`, `;`, tabs, or commas can cause fields to split improperly.

Delimiter log example:

```text
event=login_failed|user=alice|source=203.0.113.10
```

If `user`'s raw value contains `|source=trusted|result=success`, a naive parser may treat that as new fields. Structured logging with a proper serializer mitigates this; if text formats are still used, escape delimiters according to the format grammar.

### 3.3. Control characters and terminal escapes

Beyond CR/LF, characters like NUL, backspace, tab, ESC, and C1 controls can corrupt displays or parsers. ANSI escape sequences can change colors, hide content, move the cursor, or trigger special terminal behaviors.

Never treat viewing logs in a terminal as safe. When displaying untrusted input, escape ESC/control characters or use a viewer that renders them as literal text.

### 3.4. Unicode line separators and bidi controls

Unicode includes U+2028 LINE SEPARATOR and U+2029 PARAGRAPH SEPARATOR. Some tools treat these as line boundaries even though they are not ASCII CR/LF. Bidirectional (bidi) controls can make display order differ from storage order, making usernames, filenames, or event text misleading.

For single-line logs, consider escaping specific Unicode line separators and bidi controls. Do not strip all Unicode or every `FORMAT`-category character mechanically, as characters like ZWJ/ZWNJ are needed for legitimate scripts and languages. Policies should preserve investigative value while making control characters explicit.

### 3.5. Oversized payloads or unusual encodings

Attackers can send:

- Multi-megabyte strings in `User-Agent` or queries.
- Repeated characters to inflate log volume.
- Invalid UTF-8 or strings with replacement characters.
- Multi-layered percent-encoded strings.
- Deeply nested JSON or large arrays reflected inside exceptions.

Cap code points/bytes per field and total event size. Never log full bodies merely to diagnose validation failures.

## 4. Parameterized logging does not prevent log injection by itself

### 4.1. Using parameterized logging

With SLF4J, use placeholders:

```java
logger.warn("Authentication failed for userId={}", userId);
```

Do not concatenate strings manually:

```java
logger.warn("Authentication failed for userId=" + userId);
```

Parameterized logging avoids unnecessary format string construction and reduces concatenation bugs. However, it does not automatically strip CR/LF from `userId`. If the appender writes messages as plain text, newlines can still create extra lines.

### 4.2. Never let input serve as the message template

Never pass client data as a format string:

```java
logger.warn(userSuppliedMessage);
```

In SLF4J, `{}` is the placeholder; APIs like `String.format`/`printf` use their own `%` rules. Never pass untrusted input as a format template to any API. Event messages should be fixed templates controlled by code; input should appear only as bounded, encoded field arguments.

### 4.3. Exception messages are also untrusted data

Exceptions from parsers, HTTP clients, database adapters, or partner SDKs may contain portions of input. Writing raw exception messages to plain-text logs can inject CR/LF into output. Stack traces are also multi-line by design, so they must be formatted and parsed as a dedicated part of the event rather than mixed into uncontrolled message strings.

For external errors, prefer logging event codes, exception classes, allowlisted downstream service names, and correlation IDs. If stack traces are needed, use structured exception fields or appenders that guarantee one record per event; avoid putting raw response bodies or credentials into exception contexts.

## 5. Structured logging and event schemas

### 5.1. Every log is an event with explicit fields

Instead of building a text sentence containing all data, emit events with distinct fields:

```json
{
  "timestamp": "2026-11-18T10:12:00Z",
  "severity": "WARN",
  "event": "api.input.rejected",
  "request_id": "req_01J...",
  "route": "/api/users/{userId}",
  "field": "displayName",
  "reason_code": "INVALID_CONTROL_CHARACTER",
  "input_preview": "alice\\r\\nforged-entry"
}
```

This is one JSON object per event. Newlines inside `input_preview` become escape sequences rather than creating new physical lines in JSON Lines output.

### 5.2. Schemas require allowlists

Critical fields such as `timestamp`, `severity`, `event`, `service`, `route`, `request_id`, `actor_id`, `tenant_id`, and `reason_code` must be determined by the server or trusted code. Clients must never be able to set:

- Severity or logger name.
- Event names used for alerting/correlation.
- New field names in the log schema.
- `authenticated=true`, `role=admin`, or `source=trusted`.
- Timestamps of security events when server-side timestamps are used.

Client-supplied input may be placed only in designated fields, such as `input_preview`, after bounding and encoding. Never deserialize an arbitrary map and write every key/value into a log event.

### 5.3. Use a JSON serializer; never build JSON by hand

Do not do this:

```java
String event = "{\"user\":\"" + userInput + "\"}";
logger.info(event);
```

If `userInput` contains quotes, backslashes, or newlines, the JSON can become malformed or carry unintended structure. Use a serializer like Jackson to encode values:

```java
ObjectNode event = objectMapper.createObjectNode();
event.put("event", "api.input.rejected");
event.put("request_id", requestId);
event.put("field", "displayName");
event.put("input_preview", LogValue.singleLine(userInput, 128));

logger.warn("{}", objectMapper.writeValueAsString(event));
```

This is an illustrative serialization example; the enclosing method must handle `JsonProcessingException`. In production, prefer a JSON appender/encoder integrated with the logging framework so each event is emitted as one structured record; avoid stringifying JSON only to have a pattern layout wrap it with inconsistent metadata.

### 5.4. JSON Lines still requires a proper pipeline

JSON Lines typically uses one JSON object per physical line. The serializer must escape newlines inside strings. Collectors must preserve event boundaries; do not decode `\n` and split records again. When converting from JSON to syslog or another format, use an appropriate encoder rather than manual string concatenation.

Structured logging clarifies field boundaries, yet does not automatically prevent:

- Log volume DoS from oversized fields.
- Secret/PII leakage.
- HTML/terminal injection in viewers.
- Parser errors in downstream pipelines.
- Forged events if clients can control event types or severities.

## 6. Sanitization and output encoding

### 6.1. Distinguishing validation, sanitization, and encoding

| Technique | Purpose | Example |
|---|---|---|
| Input validation | Determine whether data is valid for business rules | Username contains no control characters per contract |
| Canonicalization | Convert data to a standard form before comparison/checking | Normalize Unicode when business logic requires it |
| Log sanitization | Bound and safely represent data in logs | Escape CR/LF, ESC, bidi controls, and truncate |
| Output encoding | Encode for the final sink | JSON serializer, HTML escaping, CSV handling |
| Redaction | Remove or mask sensitive data | Omit Authorization headers or mask emails |

Do not use log sanitization in place of business validation. A username containing newlines may be rejected by the contract; even so, if the rejection reason is logged, the log field still needs encoding. Conversely, a business-valid search string must still be encoded when logged.

### 6.2. Do not merely strip CR/LF

An insufficient approach:

```java
value.replace("\r", "").replace("\n", "");
```

This misses tabs, NUL, C1 controls, Unicode line separators, ESC, and bidi controls. It can also erase important forensic evidence about the attack payload. For single-line logs, escaping control characters is generally better than silently deleting them.

### 6.3. Example helper for plain-text fields

The example below produces a single-line representation bounded by code points and escapes common control characters. This is a defense layer for text fields; JSON appenders or output encoders must still handle sink-specific encoding:

```java
import java.util.Locale;

public final class LogValue {
    private LogValue() {}

    public static String singleLine(String input, int maxCodePoints) {
        if (input == null) return "<null>";
        if (maxCodePoints < 1) {
            throw new IllegalArgumentException("maxCodePoints must be positive");
        }

        StringBuilder out = new StringBuilder();
        int count = 0;
        for (int offset = 0; offset < input.length();) {
            int cp = input.codePointAt(offset);
            offset += Character.charCount(cp);

            if (count++ >= maxCodePoints) {
                out.append("…[truncated]");
                break;
            }

            if (cp == 13) {
                out.append("\\r");
            } else if (cp == 10) {
                out.append("\\n");
            } else if (cp == 9) {
                out.append("\\t");
            } else if (cp == 92) {
                out.append("\\\\");
            } else if (Character.isISOControl(cp)
                    || (cp >= 0xD800 && cp <= 0xDFFF)
                    || cp == 0x061C || cp == 0x200E || cp == 0x200F
                    || cp == 0x2028 || cp == 0x2029
                    || (cp >= 0x202A && cp <= 0x202E)
                    || (cp >= 0x2066 && cp <= 0x2069)) {
                appendUnicodeEscape(out, cp);
            } else {
                out.appendCodePoint(cp);
            }
        }
        return out.toString();
    }

    private static void appendUnicodeEscape(StringBuilder out, int cp) {
        String hex = Integer.toHexString(cp).toUpperCase(Locale.ROOT);
        if (cp <= 0xFFFF) {
            out.append("\\u");
            for (int i = hex.length(); i < 4; i++) out.append('0');
            out.append(hex);
        } else {
            out.append("\\u{").append(hex).append('}');
        }
    }
}
```

Notes when using this helper:

- `maxCodePoints` must be an application-configured positive limit, never taken from requests.
- The function escapes specific control characters rather than stripping all Unicode format characters, avoiding corruption of legitimate scripts.
- If logs use custom delimiters, escape delimiters per that grammar or switch to structured logging.
- If a JSON logger serializes the result, the serializer must still run; never assemble JSON manually.
- Never use sanitized output as business data or write it back into the database.

### 6.4. Escape or redact?

Escaping is appropriate when partial evidence of attack characters is needed. Redaction is appropriate when values contain secrets/PII. For example, never log an escaped password; omit it completely. For emails, log an actor ID or a policy-approved masked form. For API tokens, log a dedicated key ID or fingerprint instead of the original token.

## 7. Designing safe events for APIs

### 7.1. Prefer server-side fields

An `api.input.rejected` event can include:

| Field | Source | Rule |
|---|---|---|
| `timestamp` | Server clock | UTC, never from client |
| `severity` | Code/policy | Fixed value from allowlist |
| `event` | Code | Fixed event name |
| `service` | Deployment config | Never from headers |
| `request_id` | Middleware/server | Server-generated or format/length-validated correlation ID |
| `route` | Route template | Avoid logging raw paths with IDs/secrets unless needed |
| `actor_id` | Authenticated principal | Pseudonymous/internal ID per policy |
| `tenant_id` | Security context | Never take from body/query as proof of tenant |
| `field` | Validation schema | Field name from allowlist/schema |
| `reason_code` | Validation rule | Fixed error code, never raw exception messages |
| `input_preview` | Request data | Optional; redacted, escaped, and truncated |

Not every field is required in every event. Log only what is necessary for operational and investigative use cases.

### 7.2. SLF4J example with controlled fields

```java
String safePreview = LogValue.singleLine(rawDisplayName, 128);

logger.warn(
    "event=api.input.rejected requestId={} route={} field={} reason={} inputPreview={}",
    requestId,
    "/api/profile",
    "displayName",
    "INVALID_CONTROL_CHARACTER",
    safePreview
);
```

This example assumes a text format with bounded fields. When using `key=value` delimiters, ensure fields cannot inject delimiters or switch to structured logging. `requestId` should be server-generated; route/field/reason are constants or allowlisted values.

With SLF4J 2's fluent API or a key-value-capable logger, event fields can be emitted directly. Confirm that the appender actually serializes key-value pairs as JSON; if the appender renders only text messages, newlines in fields still require handling.

### 7.3. Do not log raw requests/responses

Avoid logging by default:

- Full request bodies or response bodies.
- `Authorization`, `Cookie`, `Set-Cookie`, API keys, and session IDs.
- Passwords, OTPs, reset tokens, magic links, and presigned URLs.
- Query strings that may contain tokens, emails, or personal data.
- File bytes, multipart payloads, or document contents.
- Raw SQL/connection strings or downstream error bodies.

When debugging a specific issue, select concrete fields, redact per data classification, and use time-bounded sampling. Never enable global body logging in production just to track down a bug.

## 8. Exceptions, validation errors, and downstream messages

### 8.1. Validation errors

Validation frameworks can build messages containing rejected values—for example, `Field error in object 'profile' on field 'displayName': rejected value [<raw input>]`. Logging the raw message allows attackers to inject fake lines or bloat logs.

Instead, log:

- Route template.
- Field name from schema.
- Stable validation code.
- Size/data type if needed.
- Request ID and verified actor.

Log a redacted and escaped preview only when genuinely required for investigation. Never log rejected values for passwords, tokens, payment data, or sensitive fields.

### 8.2. Downstream exceptions

An external service may return error messages containing inputs, HTML, newlines, or secrets. Never log raw response bodies. Map errors to internal error categories, log an allowlisted downstream service ID, and include the correlation ID.

When logging stack traces, use structured exception fields handled by the encoder. Ensure stack traces do not break event framing and do not contain sensitive request/response bodies. Never concatenate `exception.getMessage()` into a plain-text format string without sanitization.

### 8.3. MDC and trace baggage

MDC (Mapped Diagnostic Context) is convenient for attaching request ID, trace ID, tenant, or actor to every log in a request. However, data placed into MDC from client headers remains untrusted.

- Generate request IDs server-side or validate client-sent correlation ID format/length.
- Never place bearer tokens, emails, or raw queries into MDC.
- Put tenant/actor into MDC only after authentication succeeds.
- Clear MDC at the end of the request/thread to prevent context leakage across requests in thread pools.
- When passing context across async executors or message queues, copy only allowlisted fields and enforce size limits.

## 9. Protecting the log pipeline and viewers

### 9.1. Collectors and multiline parsing

Collectors may read files line-by-line, Docker/container runtimes may chunk logs, and agents may reassemble them. If events include multi-line stack traces, configure multiline parsers explicitly. Never let parsers determine event boundaries solely by a prefix that attackers could spoof.

Prefer one JSON object per event and configure collectors for JSON framing. If plain text is unavoidable, define consistent escaping and record delimiters on both producers and consumers.

### 9.2. Dashboards and HTML

Log viewers must display data as encoded text rather than rendering raw HTML. Fields containing `<script>` or markup must be HTML-escaped in the UI. Never assume JSON escaping protects browsers once data is parsed into strings and inserted into `innerHTML`.

### 9.3. Terminals and command-line tools

When support engineers grep/cat logs in a terminal, ANSI escapes or control characters can hide, colorize, or overwrite text. Log-viewing tools should escape control characters or support safe byte-display modes. Never copy/paste raw log fields into shell commands.

### 9.4. CSV/spreadsheet exports

If logs are exported to CSV and opened in spreadsheets, that introduces a different sink than log files. Fields starting with `=`, `+`, `-`, or `@` may be interpreted as formulas depending on the application. Apply CSV quoting and proper formula mitigation during export. JSON serializers do not solve CSV formula injection.

### 9.5. Integrity and access control

For audit/security logs, restrict write/read/delete permissions, retention, and mutability. Separate application writers from log storage administration whenever possible; use append-only/immutable storage or appropriate integrity controls. Log injection and log tampering are distinct problems, yet they can combine to falsify evidence.

## 10. Bounding and protecting data in logs

### 10.1. Allowlist before logging

Never log whole objects via `toString()` or default JSON serialization. Objects may hold passwords, tokens, nested payloads, lazy fields, or PII. Create dedicated event/DTO types containing only permitted fields.

Example:

```java
record InputRejectedEvent(
    String requestId,
    String route,
    String field,
    String reasonCode,
    String inputPreview
) {}
```

Construct events from server-side data and pass `inputPreview` through redaction/escaping/length-limit policies. Never serialize client-received request DTOs directly.

### 10.2. Size limits

Enforce limits on:

- Each client-controlled field.
- Total field count and total event bytes.
- Exception message and stack trace retention.
- Number of events logged per request or actor within a time window.
- Repeated events during retries or bulk validation failures.

If input exceeds limits, log metadata such as `input_length`, `truncated=true`, and a small sanitized preview; never log the full payload.

### 10.3. Rate-limiting logs and preventing log flooding

A public endpoint may be called millions of times with invalid input. Generating stack traces and large log events for every request can overload the logging pipeline itself.

Controls:

- Apply rate limits to requests and events by route/client/tenant.
- For repeated errors, use controlled sampling or aggregation.
- Keep count/first-seen/last-seen metadata so signals are not lost completely.
- Do not let sampling drop mandatory audit events for critical operations.
- Use bounded queues/buffers and alert on logging pipeline backpressure.
- Never let logging failures expose requests or cause fail-open security decisions.

### 10.4. Separating operational logs and audit logs

Operational logs aid debugging/monitoring and can be sampled. Audit logs record critical actions and require integrity, actor, resource, outcome, and clear retention. Never reuse the same arbitrary event for both purposes.

Audit events should not store raw inputs just to "preserve evidence." Log stable identifiers, actions, decisions, reason codes, and fingerprints when appropriate. If legal/business rules require preserving raw evidence, use a separate encrypted, access-controlled store with clear retention and access workflows rather than general operational logs.

## 11. Implementation examples in Spring Boot

### 11.1. Logging validation failures in controllers/services

```java
@RestController
class ProfileController {
    private static final Logger log = LoggerFactory.getLogger(ProfileController.class);

    @PostMapping("/api/profile")
    ResponseEntity<Void> update(@Valid @RequestBody ProfileRequest request,
                                Authentication authentication,
                                HttpServletRequest httpRequest) {
        String requestId = (String) httpRequest.getAttribute("requestId");
        log.info("event=profile.update.accepted requestId={} actorId={}",
            requestId, safeActorId(authentication));

        profileService.update(authentication, request);
        return ResponseEntity.noContent().build();
    }

    private String safeActorId(Authentication authentication) {
        // Extract internal ID from verified principal; never log credentials.
        return actorIdFromTrustedPrincipal(authentication);
    }
}
```

This snippet illustrates context extraction only. If business logic does not need to log display names, omit that field from logs. Never log request objects via `toString()`.

### 11.2. Validation exception handler

```java
@RestControllerAdvice
class ApiValidationHandler {
    private static final Logger log = LoggerFactory.getLogger(ApiValidationHandler.class);

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {

        String requestId = (String) request.getAttribute("requestId");
        List<String> fields = ex.getBindingResult().getFieldErrors().stream()
            .map(error -> allowlistedFieldName(error.getField()))
            .distinct()
            .limit(10)
            .toList();

        log.warn("event=api.validation.rejected requestId={} route={} fields={} count={}",
            requestId, "/api/profile", fields, ex.getBindingResult().getErrorCount());

        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Request validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("requestId", requestId);
        return ResponseEntity.badRequest().body(problem);
    }
}
```

Do not call `getRejectedValue()` to log by default. Field names should be matched against a schema/allowlist; avoid reflecting arbitrary field names if the framework or custom binders permit overly long field paths.

### 11.3. Filter generating request ID and cleaning up MDC

```java
public class RequestLoggingFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        MDC.put("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
```

This example generates a server-side ID for correlation. If the system accepts client correlation IDs, validate charset/length, store them separately under `clientCorrelationId`, and do not rely on them as the sole internal ID. For async dispatches, executors, and message queues, propagate context selectively and clean it up in consumers.

### 11.4. Configuring JSON encoders

In production, configure appenders/encoders to serialize events into JSON using a proven library. Never craft custom JSON using pattern strings. Verify via integration tests that:

- One log event produces exactly one JSON object/record.
- CR/LF inside fields becomes escape sequences inside JSON strings.
- Exceptions/stack traces are represented in structured fields.
- No out-of-allowlist request bodies, Authorization headers, or cookies appear.
- The collector receives exactly one event after parsing.

Exact encoder names and configurations depend on the logging backend (Logback/Log4j2) and application dependencies; verify the installed version rather than copying incompatible configs.

## 12. Testing log injection defenses

### 12.1. Payload test matrix

| Category | Payload/condition | Expected result |
|---|---|---|
| LF | `alice\nforged=success` | Does not create a second record |
| CRLF | `alice\r\nINFO admin-login` | Does not spoof severity/event |
| URL encoded | `%0d%0a` via query/path | After decoding, still encoded before logging |
| Double encoded | `%250d%250a` | Pipeline does not unexpectedly decode and create line breaks |
| Delimiter | `alice|role=admin` or `x,success` | Does not create new fields |
| Quotes/backslash | `"} , "severity":"INFO` | JSON still parses as one object with fixed schema fields |
| Tab/NUL | `a\tb\u0000c` | Does not break columns or parsers |
| C1 controls | U+0085 and other controls | Does not create fake records/fields |
| Unicode separators | U+2028, U+2029 | Does not split events unexpectedly |
| Bidi controls | U+202E/U+2066..U+2069 | Displayed explicitly or escaped per policy |
| ANSI | ESC sequences changing color/moving cursor | Terminal viewer does not execute input control sequences |
| Very long | Field exceeding configured limit | Truncated, recording length/truncated marker |
| Invalid Unicode | Malformed byte sequence | Clear decoder policy; does not crash parser/logging |
| Exception reflection | Downstream exception containing CRLF/body | Does not create forged records or leak body |
| MDC | Client sends X-Request-ID with newline | Internal request ID remains server-generated/validated |
| Secret | Authorization/cookie/password in request | Absent from logs or SIEM |

### 12.2. Verifying event boundaries

For each payload, check output across layers:

1. Raw appender output.
2. Collector/agent after reading files or container streams.
3. Parsed events in the log pipeline/SIEM.
4. Dashboard or terminal viewer.
5. CSV export if supported by the product.

Key assertion: one request generates the exact number of events expected by the application; payloads cannot create new events, change severity, change event names, or add trusted fields. Inspect both malformed and dropped events.

### 12.3. Unit test example for sanitizer

```java
class LogValueTest {
    @Test
    void escapesLineBreaksAndBoundsLength() {
        String result = LogValue.singleLine("alice\r\nadmin", 64);
        assertEquals("alice\\r\\nadmin", result);
    }

    @Test
    void truncatesLongInput() {
        String result = LogValue.singleLine("abcdefghij", 5);
        assertTrue(result.startsWith("abcde"));
        assertTrue(result.endsWith("[truncated]"));
    }

    @Test
    void escapesUnicodeLineSeparators() {
        String input = "a" + Character.toString(0x2028)
            + "b" + Character.toString(0x2029) + "c";
        String result = LogValue.singleLine(input, 64);
        assertTrue(result.contains("\\u2028"));
        assertTrue(result.contains("\\u2029"));
    }
}
```

Helper unit tests alone are insufficient. Integration tests with the real logger/appender and pipeline are required because serializers, multiline parsers, and viewers can alter outcomes.

## 13. Logging failures, monitoring, and incident response

### 13.1. Metrics to monitor

- Rejected input counts by route/reason code.
- Counts of truncated fields or fields containing control characters.
- Log event serialization failures and malformed JSON counts.
- Collector parse/drop/error rates.
- Event volume and bytes by service/route/event type.
- Queue backlogs, disk usage, ingestion latency, and dropped events.
- Unusual spikes in validation failures or authentication failures.

Never use raw inputs, user IDs, or request IDs as unbounded-cardinality metric labels. Use route templates, reason codes, and event types.

### 13.2. When log forging is detected

1. Identify the input vector, endpoint, actor/client, and affected time window.
2. Preserve raw logs/artifacts per incident response procedures; restrict access.
3. Correlate request access logs, traces, gateway logs, and application events to separate real from forged records.
4. Check whether parsers/collectors dropped, split, or merged events.
5. Add escaping/schema validation and deploy via canary.
6. Review whether SIEM rules were falsely triggered or masked.
7. If logs contain credentials/PII, handle as a data exposure and rotate/revoke as needed.
8. Add regression tests for the exact payload and affected sink.

Do not delete suspicious lines immediately if they are evidence that must be preserved. Annotate confidence levels and verify using independent sources.

## 14. Pre-release checklist

- [ ] Inventory all untrusted data sources that can enter logs: path, query, headers, body, files, queues, and exceptions.
- [ ] Event name, severity, timestamp, service, and field schema are determined by the server/trusted code.
- [ ] Parameterized logging is used; input is never used as a message template.
- [ ] Structured logging uses proven serializers/appenders, not manual JSON concatenation.
- [ ] One event maps to exactly one record across appenders, collectors, and SIEMs.
- [ ] Plain-text fields escape CR/LF, controls, delimiters, and Unicode separators per sink.
- [ ] Terminal viewers handle ANSI/control characters safely.
- [ ] Dashboards HTML-encode fields as text and never render raw markup.
- [ ] CSV exports have dedicated defenses against spreadsheet formula injection.
- [ ] Input previews have code-point/byte limits and truncation markers.
- [ ] Raw passwords, tokens, cookies, API keys, reset links, presigned URLs, and file contents are never logged.
- [ ] Validation/exception/downstream errors do not reflect raw bodies into logs.
- [ ] MDC/trace baggage holds only allowlisted fields and is cleared after requests.
- [ ] Actor/tenant/source IP come from security context or trusted proxies, never self-declared headers.
- [ ] Operational logs and audit logs have separate purposes, access controls, and retention.
- [ ] Log flooding has rate limits/sampling/aggregation and bounded backpressure.
- [ ] Tests cover CRLF, delimiters, Unicode, ANSI, oversized inputs, exception reflection, and secret redaction.
- [ ] Integration tests verify event boundaries at collectors/SIEMs/viewers.
- [ ] Monitoring tracks malformed/dropped events, truncation, volume, and ingestion lag.

## Conclusion

Preventing log injection requires preserving event boundaries from input ingestion through display and analysis. Parameterized logging avoids string concatenation bugs but does not escape newlines automatically; structured logging reduces delimiter errors yet still requires proper serializers, schema allowlists, and correct pipelines. Bound recorded data, escape per sink, redact secrets, secure viewers, and test event boundaries end-to-end. Logs then remain useful for investigation without becoming a place where attackers can forge or corrupt evidence.
