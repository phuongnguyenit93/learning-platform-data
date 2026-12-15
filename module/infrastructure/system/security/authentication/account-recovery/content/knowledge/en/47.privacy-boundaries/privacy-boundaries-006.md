# Sensitive log redaction

## 1. Why are recovery logs a security boundary?

**Sensitive log redaction** is removing or replacing sensitive data in log events before that data reaches log storage, transmission, or display locations. In account recovery, logs can inadvertently contain the very secrets used to re-grant access: password reset tokens, OTPs, recovery codes, or new sessions.

For example, a service does not store plaintext tokens in the database, yet logs the full URL:

```text
GET /recovery/complete?token=TOKEN_PLACEHOLDER
```

If a real token appears in access logs, anyone with log read access can obtain it during its validity window. Protecting the token table is insufficient when another copy already sits in the observability system.

The goal is to record **what event occurred, when, what the outcome was, and which transaction it relates to**, while avoiding storing secrets that could replay recovery.

OWASP lists access tokens, session values, passwords, and many types of sensitive data among items that should not be logged directly. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

The schemas, flows, and code snippets in this article are design examples for recovery systems, not a complete filter applicable to every infrastructure.

## 2. Identifying sensitive data by usage

A field with an ordinary name like `value`, `payload`, or `message` can still carry a secret. Therefore, classification must be based on what the data is used for.

| Category | Example in recovery | Default log handling |
| --- | --- | --- |
| Authorization secrets | Reset token, recovery code, OTP, session cookie | Do not log value |
| Authenticator secrets | New password, TOTP seed, private key | Do not include in log events |
| Identifying information | Email, phone number, document identifier | Keep only with clear purpose and appropriate scope |
| Verification evidence | Document photos, facial photos, matching content | Do not copy into ordinary operational logs |
| Environment data | IP, fingerprint, User-Agent | Reduce granularity and limit retention per actual need |
| Security outcome | Invalid evidence, denied operation | Log controlled outcome codes |
| Transaction identifier | Server-generated correlation ID | Can be used to correlate events, with appropriate access controls |

An identifier without access-granting privileges can still link a user's activities. "Not a password" does not mean "needs no protection".

Do not log partial OTPs or recovery codes just for convenient searching. For secrets with a small value space, keeping a few characters can significantly reduce the remaining possibilities.

## 3. Distinguishing removal, masking, pseudonymization, and encryption

These techniques serve different purposes:

| Technique | Example | Limitation |
| --- | --- | --- |
| Removal | No `resetToken` field in the event | Suitable when the value is unnecessary for operations |
| Placeholder replacement | `token="[REDACTED]"` | A label only shows data was stripped, not that the whole pipeline is sealed |
| Partial masking | Show only part of an email | Can still identify when combined with other information |
| Pseudonymization | Use keyed derived identifier to link events | Remains linkable and requires key management |
| Encryption | Store data in a store with restricted decryption rights | Data still exists; anyone with the key can read it |

For recovery tokens, the simplest approach is usually not logging them and using a separate transaction ID for investigation. There is no need to create encrypted copies of tokens just because logs already have encryption.

Plain hashing does not make all data anonymous either:

- Short OTPs can be brute-forced across their entire value space if only a cheap hash is stored.
- Emails or phone numbers can be matched against a candidate list.
- A stable hash can link a person across multiple recovery attempts.
- A token hash used for verification in the business store is not automatically a field permitted to be emitted to logs.

If identifier pseudonymization is needed to detect abuse, separately design key scope, linkage duration, and usage permissions. Prefer random transaction IDs when the goal is solely tracing a single recovery attempt.

## 4. Mapping every place where data can be written

Application logs are only one place. Data can also pass through:

```text
browser or app
    → CDN / WAF / reverse proxy
    → gateway
    → HTTP middleware
    → recovery business code
    → client calling email, SMS, or verification services
    → observability agent
    → collector
    → log store / traces / alerts / exports
```

A filter inside the business logger cannot fix a token already recorded at the reverse proxy before the request reaches the application.

Points easily overlooked include:

- Access logs recording query strings or paths containing secrets.
- HTTP interceptors logging full request and response bodies.
- `Authorization`, `Cookie`, or `Set-Cookie` headers.
- Trace spans automatically capturing full URLs or exception messages.
- MDC, context, or baggage carrying emails, tokens, or user identifiers.
- Asynchronous log queues, disk buffers, and dead-letter queues.
- Error snapshots, session replay, and remote support tools.
- Alert messages, error emails, or exported log files for sharing.

OpenTelemetry emphasizes that implementers must understand the telemetry emitted by instrumentation libraries; systems do not automatically know which data is sensitive in every context. [OpenTelemetry: Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)

For recovery, control collection at every boundary that can see raw data, rather than waiting until data reaches a central store to process it.

## 5. Starting with an allowlist of loggable fields

An easily controllable design is creating dedicated log events consisting only of selected fields. Do not pass raw requests, accounts, or token objects to a logger and hope a filter finds all sensitive data.

Example event:

```json
{
  "eventType": "RECOVERY_EVIDENCE_CHECKED",
  "correlationId": "6c641a0e-1b79-4ed6-9bcb-19833d508f14",
  "operation": "RESET_PASSWORD",
  "outcome": "REJECTED",
  "reasonCode": "INVALID_EVIDENCE",
  "policyVersion": "recovery-log-example-v1"
}
```

This is illustrative data. The event shows that a verification attempt was rejected without containing tokens, emails, or new passwords.

Finite-valued fields such as `operation`, `outcome`, and `reasonCode` help restrict free-form content. If `tenantRef` or `accountRef` is needed, add them only when investigation goals require them and log read permissions match that scope.

Do not put internal outcomes into public responses. A restricted-access log may contain operational information that the recovery initiator is not permitted to know.

## 6. Java example: logging from a dedicated event type

The snippet below uses types with explicit value scopes. It illustrates how to avoid passing objects containing secrets into a logger, rather than implementing a full audit system.

```java
import java.util.Objects;
import java.util.UUID;

public final class RecoverySecurityLog {
    private static final System.Logger LOGGER =
            System.getLogger(RecoverySecurityLog.class.getName());

    public enum Operation {
        RESET_PASSWORD,
        REPLACE_MFA,
        REPLACE_PASSKEY
    }

    public enum Outcome {
        ACCEPTED,
        REJECTED,
        DEFERRED
    }

    public enum Reason {
        EVIDENCE_VERIFIED,
        INVALID_EVIDENCE,
        POLICY_REVIEW_REQUIRED
    }

    public record Event(
            UUID correlationId,
            Operation operation,
            Outcome outcome,
            Reason reason) {

        public Event {
            Objects.requireNonNull(correlationId);
            Objects.requireNonNull(operation);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reason);
        }
    }

    private RecoverySecurityLog() {
    }

    public static void write(Event event) {
        Objects.requireNonNull(event);

        LOGGER.log(
                System.Logger.Level.INFO,
                "event=RECOVERY_EVIDENCE_CHECKED "
                        + "correlationId={0} operation={1} "
                        + "outcome={2} reason={3}",
                event.correlationId(),
                event.operation(),
                event.outcome(),
                event.reason());
    }
}
```

Illustrative usage:

```java
UUID correlationId = UUID.randomUUID();

RecoverySecurityLog.write(
        new RecoverySecurityLog.Event(
                correlationId,
                RecoverySecurityLog.Operation.RESET_PASSWORD,
                RecoverySecurityLog.Outcome.REJECTED,
                RecoverySecurityLog.Reason.INVALID_EVIDENCE));
```

Here, the correlation ID is server-generated. The example does not accept message strings, tokens, or request bodies for logging. Combinations of outcome and reason still need to be used with accurate semantics by business code.

`System.Logger` supports message templates with `MessageFormat`-style parameters; the example uses `{0}`, `{1}` corresponding to this API. [Java SE 21: System.Logger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.Logger.html)

Using parameters does not automatically hide secrets. If `event.reason()` were replaced with a real token, the token would still be logged. The safety of the example comes from the data permitted into the event, combined with controlling other write points.

Similarly, do not log an entire Java record or entity containing `newPassword`, `otp`, or `resetToken`: `toString()` or serializers can expose those fields.

## 7. Redaction filters must handle structure properly

An allowlist at the source is the primary layer. When processing data from other sources is required, filters should understand structure rather than matching strings with a single pattern.

### 7.1. JSON and nested fields

Secrets can appear inside:

```json
{
  "request": {
    "credentials": {
      "value": "SECRET_PLACEHOLDER"
    }
  }
}
```

A filter that only removes fields named `token` will miss this. You should define an allowlisted schema or remove the entire credentials subtree based on context.

Also handle arrays, duplicate field names, truncated values, encoded data, and variants that the pipeline's parser actually supports. If unparseable, do not log the raw payload as a fallback.

### 7.2. Headers and cookies

Header names are case-insensitive, and a single header can have multiple values. Policy must apply to all `Authorization`, `Cookie`, and `Set-Cookie` headers, even when collection sources change representation.

Do not redact a single session cookie while accidentally keeping another cookie containing recovery state intact.

### 7.3. URLs and paths

Prefer logging route names or path patterns, such as:

```text
route=/recovery/complete
```

instead of full URLs with query strings. If a token is in the path, stripping only the query string is insufficient.

If URLs must be processed, account for decoding, repeated parameter names, and malformed data. A simple regular expression looking for `token=...` is insufficient as the sole boundary across all formats.

### 7.4. Unrecognized fields

New fields should not automatically be emitted to logs simply because they are absent from a blocklist. A versioned event schema can drop fields outside the allowlist or reject additional data while keeping the core event safe.

Regex is useful as an additional detection layer, but does not fully understand data semantics or every secret representation.

## 8. Exceptions, log injection, and free-form data

An error calling an email provider can carry full URLs, request bodies, or response contents inside the exception. Logging a safe message while attaching the entire `Throwable` can still leak data.

An appropriate approach can be:

1. Map the error to a controlled code such as `DELIVERY_PROVIDER_UNAVAILABLE`.
2. Keep the correlation ID to link with the transaction.
3. Do not directly emit `exception.getMessage()` unless you know what it can contain.
4. Collect additional diagnostics only through a path that handles sensitive data.

Inspect cause messages, suppressed exceptions, and attributes automatically captured by error-logging tools as well. Stack traces are not inherently clean data.

Log injection is a distinct but related issue. If an identifier containing newline characters is concatenated directly into text-based logs, it can forge lines resembling another event. Redacting secrets does not guarantee log integrity.

Use controlled fields, encoders appropriate for the output format, and length limits. If free-form data must be kept, handle control characters and display contexts; do not treat structured logging as a guarantee that every export interface or log viewer handles it safely.

## 9. Redaction must happen before the first copy is created

A pipeline can be designed as follows:

```mermaid
flowchart LR
    A[Business event] --> B[Build log data per allowlisted schema]
    B --> C[Validate types, length, and sensitive data]
    C --> D[Minimized log queue]
    D --> E[Collector with additional filter layer]
    E --> F[Access-controlled store and alerts]
```

If an asynchronous queue holds the original request object, masking at file write time is too late for that buffer. If a collector receives raw data over the network, masking at the collector does not protect records already created at the agent.

Therefore, construct safe log payloads before entering the first queue, file, or export path controlled by that component. At components upstream of the application such as gateways, configure collection separately.

A processing layer at the collector remains useful to catch remaining mistakes, but each signal type must be examined: log bodies, trace attributes, resource attributes, exception events, and metric labels do not necessarily pass through the same rules.

Sampling only reduces the number of stored events; it does not redact secrets inside selected events. Encrypted transport and log-store authorization also do not replace data minimization.

## 10. When filters or logging systems encounter errors

A dangerous fallback pattern is:

```text
Failed to parse payload
    → log raw payload for debugging
```

The anomalous payload itself may contain secrets or have been intentionally crafted to bypass filters.

A safer fallback behavior:

```json
{
  "eventType": "RECOVERY_LOG_PAYLOAD_OMITTED",
  "correlationId": "server-generated-reference",
  "reasonCode": "UNSUPPORTED_PAYLOAD_FORMAT"
}
```

Keep a minimal event so operations knows data was dropped, without attaching the original payload. For error-handling queues, also do not automatically move unredacted payloads into a dead-letter queue with broader read permissions.

Separate two concerns:

- **Protecting secrets:** filter errors must not cause the system to emit raw data.
- **Ensuring audit:** policy for sensitive operations must define how to proceed when required audit events cannot be written.

A technical alert can report the count of dropped payloads or log-store disconnection status without containing user identifiers. Do not automatically lower verification requirements or grant access simply because logging infrastructure fails.

## 11. Preserving investigation capability without storing tokens

A transaction ID can correlate events:

```text
RECOVERY_REQUEST_ACCEPTED
    → RECOVERY_EVIDENCE_CHECKED
    → RECOVERY_POLICY_EVALUATED
    → RECOVERY_COMPLETED
    → SESSION_INVALIDATION_REQUESTED
```

Each event can keep timestamps, operation type, outcome, and policy version. When detailed account investigation is needed, authorized personnel use a separate lookup workflow rather than pulling emails and secrets from logs.

Distinguish "requested" from "completed". For example, `SESSION_INVALIDATION_REQUESTED` does not prove all sessions have been invalidated. Designing clear event names enables investigation without recording sensitive content.

Do not use correlation IDs like passwords to access data. If a support endpoint for looking up transactions only requires an ID found in logs, log read access can turn into account read access.

When per-account activity tracking is needed, consider an audit store with tighter permissions than general operational logs. Minimal data and linkability must be chosen according to specific investigation questions.

## 12. Access control, retention, and handling log leak incidents

Redacted logs can still reveal recovery timestamps, types of methods replaced, or account behavior. Role-based authorization, export limits, and appropriate access logging are required.

Retention periods need to consider:

- Active log stores.
- Search indices and replicas.
- Buffers, local files, and dead-letter queues.
- Exports for support, alerting tools, and backups.

If real tokens are discovered to have been logged, merely fixing the log template does not resolve existing copies. Incident response should determine scope, restrict access, and invalidate active secrets when appropriate, while preserving evidence through controlled channels.

Do not copy the leaked token verbatim into a ticket to report "this token was leaked". Use transaction IDs and record location details with appropriate access controls.

Similarly, do not enable full body logging in production as a default diagnostic approach. Diagnostic needs should be met with selective events; every additional collection path must preserve defined data boundaries.

## 13. Common design mistakes

| Practice | Why it is insufficient | Better design direction |
| --- | --- | --- |
| Masking only in the log viewer UI | Raw data remains in storage and exports | Exclude data before storing or transmitting |
| Masking the `password` field | Tokens may reside in URLs, headers, or `value` | Rely on schema and context |
| Applying only at INFO level | DEBUG and exceptions still leak | Enforce data rules at all levels |
| Hashing OTPs then logging | Small OTP space can still be brute-forced | Use independent transaction IDs |
| Stripping only query strings | Tokens can be in paths or bodies | Minimize data by route and structure |
| Logging whole entities for debug convenience | Serializers may expose new secret fields | Create dedicated events with an allowlist |
| Collector already has a filter | Agents or proxies may have stored it earlier | Control at every collection point |
| Logs are encrypted so keep everything | Those with decryption rights can still read secrets | Minimize data first, protect storage second |
| Logging original payload when filter fails | Creates a bypass around redaction | Keep minimal event, drop unsafe part |
| Logging nothing related to recovery | Loses investigation signals and abuse detection | Log structured events with minimal data |

## 14. Guiding principles

A good recovery log explains the outcome without containing secrets to replay the operation. Start from the investigation questions that need answers, select allowlisted fields, and build dedicated events before data enters logging infrastructure.

Combine data reduction at the source, additional filter layers, access controls, and appropriate retention periods. Apply that same principle to URLs, bodies, exceptions, traces, alerts, and exports so logs serve account protection without becoming a mirror of the recovery secret store.
