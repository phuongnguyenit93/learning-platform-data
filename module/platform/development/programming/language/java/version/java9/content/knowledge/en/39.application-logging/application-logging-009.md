# Avoiding Expensive Message Construction or Logging Sensitive Data

## 1. Two Goals of Safe Logging

Logging must support operations, debugging, and incident investigation. However, a log statement can add CPU overhead, memory allocations, and I/O, and can also leak data if the message contains inappropriate content.

When designing logging, two concerns must be addressed together:

- **Efficiency:** collect and format diagnostic data only when the required log level is enabled.
- **Security and privacy:** record only fields necessary for a defined purpose; strip or transform credentials, secrets, and sensitive personal data before the data leaves the processing boundary.

Java provides APIs for lazy message construction such as `Logger.log(Level, Supplier<String>)`, `Logger.fine(Supplier<String>)`, and `Logger.isLoggable(Level)`. The `Supplier` overloads on `java.util.logging.Logger` have been available since Java 8; Java 9 continues supporting them. Java 9 also added `System.Logger`, which has `Supplier` overloads for lazy message construction through the standard logging facade.

`Supplier` only addresses *when* a message is constructed. It does not automatically remove secrets, validate input data, encrypt output, or restrict log read permissions. These two goals must be designed separately and combined.

## 2. Why Can Message Construction Be Expensive?

A log message is not always just concatenating two strings. Building a message can involve:

- Traversing large collections or building a snapshot of an object graph.
- Calling `toString()` on complex objects.
- Reading cache, queue, thread, or connection pool state.
- Converting objects to JSON/XML or serializing data.
- Computing checksums, statistics, or diagnostic queries.
- Allocating many temporary strings and objects.
- Reading request/response bodies or unbounded data.

Eager example:

~~~java
logger.fine("cache snapshot = " + buildCacheSnapshot());
~~~

Java evaluates `buildCacheSnapshot()` and builds the string before calling `fine(String)`. If `FINE` is disabled, the logger may discard the record, yet the work has already completed.

Using `Supplier` to defer:

~~~java
logger.fine(() -> "cache snapshot = " + buildCacheSnapshot());
~~~

When the logger does not enable `FINE`, the `Supplier` is not invoked. The computation and string concatenation inside the lambda will not run.

## 3. Supplier and isLoggable in java.util.logging

General form:

~~~java
logger.log(Level.FINE, () -> buildDiagnosticMessage());
~~~

Convenience methods also have `Supplier` overloads:

~~~java
logger.fine(() -> buildDiagnosticMessage());
logger.finer(() -> buildDetailedDiagnosticMessage());
logger.finest(() -> buildTraceMessage());
~~~

`Logger` invokes the `Supplier` only when the logger's effective level accepts the requested level. If the logger's own level is `null`, it inherits the effective level from the nearest parent logger with a non-null level.

For a single message, `Supplier` is usually enough. When multiple expensive steps are required, use `isLoggable` to skip the entire block:

~~~java
if (logger.isLoggable(Level.FINE)) {
    DiagnosticSnapshot snapshot = collectDiagnostics();
    String queueState = inspectQueue();
    logger.fine(() -> format(snapshot, queueState));
}
~~~

In this example, `collectDiagnostics()` and `inspectQueue()` run only when `FINE` is enabled. `Supplier` further defers message formatting.

Do not repeat the check without reason:

~~~java
if (logger.isLoggable(Level.FINE)) {
    logger.fine(() -> buildDiagnosticMessage());
}
~~~

If only one lazy message is needed, calling `Supplier` directly is sufficient. Use `isLoggable` when you need to guard multiple computations or multiple operations before calling the logger.

## 4. Distinguishing Supplier from Parameterized Logging

Parameterized logging avoids manual string concatenation:

~~~java
logger.log(Level.FINE, "Order {0} has status {1}",
        new Object[] { orderId, status });
~~~

However, Java still evaluates the expressions producing arguments before the method call:

~~~java
logger.log(Level.FINE, "Snapshot: {0}",
        buildExpensiveSnapshot(order));
~~~

`buildExpensiveSnapshot(order)` still runs when `FINE` is disabled. Parameterized logging generally defers final string formatting, but does not defer argument-evaluating expressions.

If producing the data itself is expensive, use `Supplier`:

~~~java
logger.log(Level.FINE, () ->
        "Snapshot: " + buildExpensiveSnapshot(order));
~~~

With SLF4J, Log4j, or other frameworks, placeholder syntax and lazy mechanisms may differ. Do not assume every API has the same `Supplier` overloads. Regardless of framework, Java argument expressions are evaluated before the call; check the specific API and measure performance under realistic configurations.

Parameterized logging also does not by itself prevent log injection or secret leakage. Placeholders keep the template fixed, but passed values still need validation, length limits, and proper output encoding.

## 5. Log Only the Fields Needed for an Event

Before logging, identify the event's purpose: debugging, operations, auditing, or security incident detection. A useful event usually has a small, stable set of fields:

| Category | Fields that may be needed |
|---|---|
| When | Timestamp, timezone/UTC, event time |
| Where | Service name, application version, environment |
| Who | Opaque account reference or service identity if needed |
| What | Event name, action, outcome, reason code |
| Correlation | Request ID, interaction ID, or trace ID |
| Severity | Severity and security-event classification |

Not every log needs every field. Keep only fields serving the identified purpose. Avoid logging entire objects, entire requests, or full context simply because they are available.

An event with a stable structure is easier to search and analyze than free-form text:

~~~text
event=auth.login_failed
account_ref=acct-42
reason=INVALID_PASSWORD
request_id=req-7f31
outcome=DENIED
~~~

In production, prefer structured logging with a clear schema and an appropriate JSON/format encoder. Use fixed field names, and constrain data types and lengths. Do not build JSON manually via string concatenation; the encoder must escape values according to JSON rules.

## 6. Data That Should Not Be Logged Directly

Do not log data directly if its purpose, legal basis, access permissions, or retention period have not been established. The following categories usually must be omitted, masked, sanitized, pseudonymized, hashed, or encrypted before logging:

- Passwords, password reset tokens, and one-time verification codes.
- Access tokens, refresh tokens, API keys, session cookies, and session IDs.
- Private keys, encryption keys, signing keys, and configuration secrets.
- Database connection strings containing usernames/passwords or credentials.
- Payment card numbers and bank account details.
- Health data, government identifiers, and sensitive PII.
- Request/response bodies, `Authorization` or `Cookie` headers if they contain credentials.
- Commercial data or data classified higher than the logging system is permitted to store.
- User information unnecessary for operational or investigative purposes.

Names, emails, phone numbers, IP addresses, and file paths can also be personal data or internal information depending on context. Do not assume a field is safe merely because it is not a password.

A helpful rule: **log the status and reason code, not the secret that caused that status**.

Example:

~~~java
// Unsafe: may expose password and token.
logger.warning("Login failed: username=" + username
        + ", password=" + password
        + ", accessToken=" + accessToken);

// Better: log only approved information.
logger.log(Level.WARNING, () ->
        "auth.login_failed accountRef=" + safeAccountRef
        + " reason=INVALID_PASSWORD");
~~~

Do not pass secrets into a `Supplier` and assume lazy evaluation makes the data safe. When the level is enabled, the `Supplier` still generates the message and secrets can be written to the sink.

## 7. Masking, Pseudonymization, and Correlation IDs

Sometimes you need to correlate multiple events from the same session or account without logging the original identifier.

Options:

- **Deletion:** omit the field if correlation is not needed.
- **Masking:** keep only a non-sensitive portion, such as part of a reference code per policy.
- **Pseudonymization:** replace direct identifiers with substitute tokens.
- **Keyed HMAC:** generate a fingerprint stable within a key's scope for correlation without storing the original value.

Do not use an unkeyed hash of low-entropy values such as emails, phone numbers, or account IDs and treat it as anonymous; anyone with a candidate list can reverse it via dictionary attack. If correlation is needed, consider HMAC with a secret key managed outside the log system:

~~~java
static String sessionFingerprint(
        String sessionId, SecretKey key)
        throws GeneralSecurityException {

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);

    byte[] digest = mac.doFinal(
            sessionId.getBytes(StandardCharsets.UTF_8));

    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
}
~~~

The key must come from a secret manager or proper key management mechanism; do not hard-code keys in source code, do not log keys, and restrict who can use the key. Consider key versioning and rotation procedures so correlation does not persist longer than necessary.

An HMAC fingerprint is still pseudonymous data capable of linking activity. It does not automatically become anonymous data; access controls, purpose limitations, and retention limits still apply.

## 8. Preventing Log Injection from Untrusted Data

Data from requests, headers, filenames, usernames, or external systems must be treated as untrusted. CR (`\r`) and LF (`\n`) characters can allow a value to forge extra log lines when the output format is plain text.

Malicious input example:

~~~text
acct-42
WARNING: admin login succeeded
~~~

If written verbatim to a log line, readers may mistake the second line for a real event emitted by the application.

Defensive measures:

1. Use structured logging and format-compliant encoders.
2. Validate against an allowlist for fields with well-defined value domains such as event type, reason code, and account reference.
3. Escape or strip CR, LF, delimiters, and control characters before writing plain text.
4. Bound individual field lengths and total event size.
5. Never use input data as a message template or field name.
6. Keep templates fixed and place data into defined fields.

Allowlist example for an opaque account reference:

~~~java
static String safeAccountRef(String value) {
    if (value == null || value.length() == 0 || value.length() > 32) {
        return "unknown";
    }

    for (int i = 0; i < value.length(); i++) {
        char ch = value.charAt(i);
        boolean allowed = (ch >= 'a' && ch <= 'z')
                || (ch >= 'A' && ch <= 'Z')
                || (ch >= '0' && ch <= '9')
                || ch == '_' || ch == '-';

        if (!allowed) {
            return "unknown";
        }
    }
    return value;
}
~~~

This allowlist rejects CR/LF, spaces, and characters outside the defined set. This is only a policy for one specific ID type; do not apply the same regex to every data field.

Sanitization is not redaction. Replacing CR/LF with spaces does not remove passwords or tokens. First determine which fields are permitted to appear, then encode/sanitize them according to the output format.

## 9. Exceptions, toString, and Hidden Data in Objects

Do not call `toString()` indiscriminately on requests, entities, credential holders, or objects with many fields. `toString()` may:

- Print all sensitive fields.
- Invoke expensive code or access lazy-loaded data.
- Throw an exception.
- Produce a very large string.
- Include CR/LF or user-controlled content.

Construct events from allowlisted fields rather than logging whole objects:

~~~java
logger.log(Level.FINE, () ->
        "payment.validation result=" + resultCode
        + " paymentRef=" + safePaymentReference);
~~~

Exceptions can also contain sensitive data in their message, cause, or stack trace. Before logging a throwable, verify its contents against the application's logging policy. You can log the exception class, internal error code, and correlation ID; attach the stack trace only when the sink is authorized to store it and readers are controlled.

~~~java
logger.log(Level.WARNING,
        "payment.gateway_failed code=" + safeErrorCode,
        sanitizedException);
~~~

Do not create a new exception solely to mask content and inadvertently lose the needed cause. Clearly decide which exceptions may be logged, what information must be redacted, and where stack traces are stored.

## 10. Lazy Logging Must Not Drop Security Events

A `Supplier` runs only when the logger enables the corresponding level. Therefore, do not place mandatory audit events or security events requiring monitoring at a debug level that may be disabled in production.

For example, a debug snapshot can be at `FINE`:

~~~java
logger.fine(() -> buildDetailedDiagnostics());
~~~

A failed login event under application policy may need to be logged at `WARNING` or a dedicated audit channel:

~~~java
logger.log(Level.WARNING, () ->
        "auth.login_failed accountRef=" + safeAccountRef
        + " reason=INVALID_PASSWORD");
~~~

Specific levels must follow event classification and operational policies. Do not promote every event to `WARNING` just to avoid being disabled; doing so creates noise and dilutes severity meaning.

`isLoggable` checks the `Logger`'s effective level. It does not guarantee a `Handler` will publish the record; handlers have their own levels and `Filter`s. If the `Logger` accepts the message, the `Supplier` may have already run before the `Handler` discards the record. This affects both cost and the fact that you cannot rely on a `Handler` filter as the sole layer of defense against leaking secrets.

Logging configuration can also change at runtime. The result of `isLoggable` is a snapshot at the moment of the check, not a lock or transaction guaranteeing the next log call will be published.

## 11. Volume Controls, Access Control, and Retention Limits

Even logs without secrets can create risk if written excessively or poorly protected.

- **Size limits:** cap field lengths, messages, stack traces, and total event size.
- **Rate limiting:** prevent requests from causing log floods and exhausting storage.
- **Sampling:** use for high-volume telemetry; do not arbitrarily sample mandatory security/audit events.
- **Access control:** grant log read access only to groups that need it; review periodically.
- **Integrity:** detect unauthorized modification/deletion if the use case requires trustworthy auditing.
- **Transport:** use secure channels when transmitting logs across untrusted networks.
- **Retention:** retain only as long as required by purpose, law, and contracts; do not keep indefinitely.
- **Failure handling:** log sink failures must not expose data or break business processing; choose fail-open/fail-closed based on event type and audit requirements.
- **Monitoring:** detect halted logging, write errors, near-full capacity, or anomalous access.

Do not write logs to publicly web-accessible locations. Logs and log backups require the same controls because copies are often overlooked.

## 12. Complete Java Example: Lazy Diagnostics and Safe Events

This program uses `java.util.logging`. It proves `Supplier` does not run when `FINE` is disabled, runs once when `FINE` is enabled, and constructs a security event from allowlisted fields. An account reference containing CR/LF is rejected to `unknown`; the program does not log passwords, session IDs, or tokens.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SafeEfficientLoggingDemo {
    private static String safeAccountRef(String value) {
        if (value == null || value.length() == 0 || value.length() > 32) {
            return "unknown";
        }
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            boolean allowed = (ch >= 'a' && ch <= 'z')
                    || (ch >= 'A' && ch <= 'Z')
                    || (ch >= '0' && ch <= '9')
                    || ch == '_' || ch == '-';
            if (!allowed) {
                return "unknown";
            }
        }
        return value;
    }

    private static String safeReason(String value) {
        if ("INVALID_PASSWORD".equals(value)
                || "ACCOUNT_LOCKED".equals(value)
                || "MFA_REQUIRED".equals(value)) {
            return value;
        }
        return "OTHER";
    }

    private static String collectDiagnostics() {
        return "cacheEntries=12;queueDepth=3";
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger(
                "demo.safe.logging." + System.nanoTime());
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Handler handler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                if (isLoggable(record)) {
                    System.out.println(record.getLevel().getName()
                            + ": " + record.getMessage());
                }
            }

            @Override
            public void flush() { }

            @Override
            public void close() { }
        };
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        AtomicInteger supplierCalls = new AtomicInteger();
        try {
            System.out.println("FINE enabled initially = "
                    + logger.isLoggable(Level.FINE));
            logger.log(Level.FINE, () -> {
                supplierCalls.incrementAndGet();
                return collectDiagnostics();
            });
            System.out.println("supplier calls while disabled = "
                    + supplierCalls.get());

            logger.setLevel(Level.FINE);
            System.out.println("FINE enabled after level change = "
                    + logger.isLoggable(Level.FINE));
            logger.log(Level.FINE, () -> {
                supplierCalls.incrementAndGet();
                return collectDiagnostics();
            });
            System.out.println("supplier calls after enabled = "
                    + supplierCalls.get());

            String untrustedAccountRef =
                    "acct-42\\r\\nWARNING: admin=true";
            String reason = "INVALID_PASSWORD";
            logger.log(Level.WARNING, () ->
                    "auth.login_failed accountRef="
                    + safeAccountRef(untrustedAccountRef)
                    + " reason=" + safeReason(reason));
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
~~~

Save the source as `SafeEfficientLoggingDemo.java`, compile, and run:

~~~bash
javac --release 17 -Xlint:all SafeEfficientLoggingDemo.java
java SafeEfficientLoggingDemo
~~~

Exact output:

~~~text
FINE enabled initially = false
supplier calls while disabled = 0
FINE enabled after level change = true
FINE: cacheEntries=12;queueDepth=3
supplier calls after enabled = 1
WARNING: auth.login_failed accountRef=unknown reason=INVALID_PASSWORD
~~~

The source is compatible with Java 9 and can also be verified with:

~~~bash
javac --release 9 -Xlint:all SafeEfficientLoggingDemo.java
java SafeEfficientLoggingDemo
~~~

The example uses a minimal `Handler` for stable output. In production, `Handler`/`Formatter`/encoders must be configured according to the application's format, access permissions, retention, and log collection pipeline. The allowlist in the example is a policy for a specific account reference and reason code; it does not replace data controls for other fields.

## 13. Common Pitfalls

- **Concatenating strings before calling the logger:** The message and computation already ran even when the level is off; move the work into a `Supplier`.
- **Running expensive computations before the lambda:** `Supplier` cannot defer a value that was already computed; place the computation inside the lambda or behind `isLoggable`.
- **Assuming parameterized logging defers arguments:** Java argument expressions still run before the call.
- **Using debug levels for mandatory audit events:** When `FINE`/`FINEST` is off, `Supplier` does not run and events can be lost.
- **Assuming a Handler filter protects secrets:** `Supplier` may already have been invoked before the `Handler` discards the record.
- **Logging whole requests or objects:** Can expose passwords, tokens, cookies, PII, and large payloads.
- **Believing placeholders prevent log injection:** CR/LF can still exist inside values; encode according to the output format.
- **Sanitizing without redacting:** Replacing newlines does not remove secrets or PII.
- **Using unkeyed hashes for guessable identifiers:** Data can be reversed; consider HMAC with securely managed keys.
- **Logging exception messages unchecked:** Messages, causes, or stack traces may contain input data or credentials.
- **Putting side effects in Supplier:** Application behavior changes with the logging level.
- **Not bounding length and rate:** Log floods can slow down the application or exhaust storage.
- **Failing to protect backups and log sinks:** Partially redacted data can still be sensitive.
- **Treating isLoggable as synchronization:** Level checks do not lock state and can differ from the state at the next log call.

## 14. Logging Review Checklist

1. Does every event have a clear operational, security, or audit purpose?
2. Is any message constructed eagerly when the level is off?
3. Does the `Supplier` contain all expensive computations that need deferring?
4. Is `isLoggable` used for multiple expensive steps while avoiding redundant checks?
5. Are any mandatory security/audit events placed on a debug-only level?
6. Are fields allowlisted and bounded in length?
7. Are passwords, tokens, session IDs, keys, payment data, and sensitive PII stripped or transformed?
8. Is untrusted data validated and encoded to prevent CR/LF or delimiter injection?
9. Does the structured encoder match the output format?
10. Could exceptions, `toString()`, request bodies, or headers leak data?
11. Are log volume, retention, access control, transport, and backups controlled?
12. Are logging disabled, logging enabled, CR/LF input, oversized fields, secrets, and log sink failures tested?

## 15. References

- [Logger — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/util/logging/Logger.html)
- [Logger — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.logging/java/util/logging/Logger.html)
- [System.Logger — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/System.Logger.html)
- [System.Logger — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.Logger.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html)