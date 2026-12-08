# Limiting Sensitive Data in Logs

In the **Security** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore a principle that both protects information and directly shapes maintainability: **log only the data necessary for defined diagnostic, monitoring, and auditing purposes**.

The **CODE_QUALITY_FUNDAMENTALS** module aims to understand the properties that make source code **reliable, understandable, and maintainable**. Logs are vital evidence when systems fail. However, a single log line containing a password, access token, or personal data may be copied into centralized log platforms, backups, alerting tools, dashboards, or incident chat channels. Once replicated, the scope of exposure can far exceed that of the original request.

> **Core principle: never log sensitive data just because it happens to exist inside an object or request. Design log events with fields explicitly permitted for concrete diagnostic needs, and protect that data across its entire storage lifecycle.**

The goal is not to stop logging. The goal is to **preserve incident investigation capability without turning observability systems into vaults of secrets and excessive personal data**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish data needed for diagnostics from secrets, identifying details, and sensitive business data.
2. Explain the pathways through which sensitive data accidentally enters logs: request/response bodies, `toString()`, exceptions, URLs, headers, MDC, and third-party libraries.
3. Design log events using an **allowlist of permitted fields** instead of logging entire objects and trying to scrub parts afterward.
4. Use structured logging, stable error codes, and correlation IDs in a controlled way.
5. Understand the limits of masking, redaction, and pseudonymization, including when data is hashed.
6. Protect log access permissions, retention periods, transport paths, and copies.
7. Write tests and review checklists to detect sensitive data leaks through logs.
8. Balance investigation, auditing, performance, and data protection needs in Java systems.

## 2. Why Are Logs an Attack Surface?

Logs rarely stay only on the machine running the application. A typical pipeline looks like:

~~~text
Java Application
      |
      v
Logger / framework
      |
      v
File or container stdout
      |
      v
Log collection agent
      |
      v
Search / centralized log platform
      |
      +--> Dashboards and alerts
      +--> Long-term storage
      +--> Exports for incident investigation
      +--> Copies or third-party integrations
~~~

Each hop may have different access permissions, retention policies, and backup mechanisms. If a token appears in the very first log line, restricting read permissions on the final dashboard **does not erase copies already stored** in earlier layers.

### 2.1. Potential Consequences

- **Exposure of authentication secrets:** leaked tokens or session cookies can be used to access resources if still valid and lacking another defense layer.
- **Exposure of personal data:** emails, phone numbers, addresses, ID numbers, or behavioral traces become searchable outside their original business scope.
- **Widened incident blast radius:** a log snippet shared to debug an issue can unintentionally disclose information belonging to many users.
- **Higher governance burden:** teams must manage access controls, retention windows, deletion requests, and export governance.
- **Harder to modify code safely:** every new field added to a request DTO can silently enter logs if the application logs entire objects.

Never treat logs as "unimportant debug data." Many organizations rely on logs for incident forensics and compliance; precisely because they are retained and widely shared, they need explicit data contracts.

## 3. What Data Should Be Kept Out of Logs?

Sensitivity depends on context, purpose, and applicable regulations. The table below is a technical design guide, not an exhaustive list for every system.

| Data Group | Examples | Preferred Approach |
| --- | --- | --- |
| **Authentication secrets** | Passwords, OTPs, access/refresh tokens, API keys, private keys, session cookies. | Never log values; do not rely on partial masking as a primary safeguard. |
| **Payment data** | Full card numbers, card verification codes, raw provider payment payloads. | Never log raw payloads; use status codes or classified, permitted transaction identifiers only. |
| **Personal identifiers** | Email, phone, physical address, government IDs, precise location data. | Log only with clear purpose and authorization; prefer access-restricted internal reference IDs. |
| **Highly sensitive data** | Health records, biometrics, account details, private user content. | Avoid logging content; use error classifications or state codes instead. |
| **Request/response data** | Bodies, query strings, forms, `Authorization`, `Cookie` headers. | Never log wholesale; select safe fields per a log schema. |
| **Technical identifiers** | Request ID, order ID, IP, user-agent, device ID. | May still constitute personal data or enable activity correlation; evaluate purpose, retention, and access rights. |
| **Internal system details** | Connection strings, internal hostnames, parameterized SQL, secret configs. | Log only diagnostic essentials; avoid exposing internal config and raw inputs. |

**Two common pitfalls:**

1. An identifier that is not a password **can still be sensitive** if it retrieves profiles or links user activity across events.
2. A value with a few masked characters or a hash **does not automatically become harmless**. Re-identification likelihood and sharing scope must still be evaluated.

## 4. Design from Diagnostic Purpose, Not Available Objects

Before adding a `log.info(...)` call, answer:

- Which event must be known? E.g., payment declined, shipment failed, quota exceeded.
- Which root causes do operators need to distinguish? E.g., timeout, invalid input, missing config.
- Which events need correlation within a single processing flow?
- Which data fields suffice to answer those questions?
- Can this be observed via metrics or a stable error code instead of request contents?

### 4.1. Comparing Over-Logging with Purposeful Logging

Example to avoid:

~~~java
// Avoid: request may contain email, cardToken, and other fields.
logger.info("Charging payment: {}", paymentRequest);
~~~

If `PaymentRequest` is a `record`, its default `toString()` includes all record components. Adding a sensitive field to the record in the future can leak data through logs without anyone touching the logging statement.

Better approach:

~~~java
logger.info("payment_attempt_completed event_id={} outcome={} error_code={}",
        eventId, outcome, errorCode);
~~~

In this example, `eventId` is a server-generated random ID for the attempt, while `outcome` and `errorCode` come from predefined value sets. There is no email, card token, full request, or raw response.

Event IDs also need classification and reasonable retention windows. **Replacing sensitive data with a reference ID does not eliminate all protection obligations**, though it generally helps limit what enters logs.

### 4.2. Allowlists Outperform Denylists When Designing Log Schemas

**Denylist:** "Log the entire request except `password`, `token`, and `secret`."

**Allowlist:** "Log only `eventId`, `operation`, `outcome`, `errorCode`."

If the request later adds `refreshCredential` or `medicalNote`, a denylist can miss it. With an allowlist, new fields never enter logs automatically; adding one requires deliberate review.

This is a form of **data minimization**: collecting only data that serves a known purpose.

## 5. Java Example: Designing a Safe Log Boundary for Payments

Suppose a service processes payment requests containing an email and a provider-issued payment token. Diagnostic requirements are:

- Know how many payments were **approved**, **declined**, or hit a **connection error**.
- Have a server-generated event ID to correlate processing steps internally.
- Keep emails, payment tokens, and raw provider error messages out of logs.
- Never treat logs as the authoritative financial record; transactions must be managed separately per contract.

### 5.1. Data Contracts and Events Containing Only Permitted Fields

Java 17+ example using `record`:

~~~java
import java.util.Objects;
import java.util.UUID;

record ChargeRequest(String email, String paymentToken, long amountCents) {
    ChargeRequest {
        Objects.requireNonNull(email, "email");
        Objects.requireNonNull(paymentToken, "paymentToken");
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}

enum ChargeStatus {
    APPROVED, DECLINED
}

record ChargeResult(ChargeStatus status) {}

record SafeChargeEvent(
        UUID eventId,
        String operation,
        String outcome,
        String errorCode) {}

interface ChargeEventSink {
    void record(SafeChargeEvent event);
}

interface PaymentGateway {
    ChargeResult charge(ChargeRequest request);
}

final class GatewayTimeoutException extends RuntimeException {
    GatewayTimeoutException(String message) {
        super(message);
    }
}
~~~

Notice **`SafeChargeEvent` has neither email nor paymentToken**. Once downstream handlers accept only this event type, accidentally passing the whole request to a logger becomes much less likely.

### 5.2. Business Processing and Emitting Events Through a Dedicated Port

~~~java
import java.util.Objects;
import java.util.UUID;

final class PaymentService {
    private final PaymentGateway gateway;
    private final ChargeEventSink eventSink;

    PaymentService(PaymentGateway gateway, ChargeEventSink eventSink) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.eventSink = Objects.requireNonNull(eventSink, "eventSink");
    }

    ChargeResult charge(ChargeRequest request) {
        Objects.requireNonNull(request, "request");
        UUID eventId = UUID.randomUUID();

        try {
            ChargeResult result = gateway.charge(request);

            eventSink.record(new SafeChargeEvent(
                    eventId,
                    "PAYMENT_CHARGE",
                    result.status().name(),
                    "NONE"));

            return result;
        } catch (GatewayTimeoutException exception) {
            eventSink.record(new SafeChargeEvent(
                    eventId,
                    "PAYMENT_CHARGE",
                    "ERROR",
                    "GATEWAY_TIMEOUT"));
            throw exception;
        }
    }
}
~~~

In this example:

- `eventId` is server-generated rather than copying an untrusted client string verbatim.
- Outcomes and error codes are **finite, diagnostically meaningful values**.
- Even if `GatewayTimeoutException`'s message holds raw provider responses, the event never copies that message.
- The `ChargeEventSink` port lets tests verify log contents without shipping events to a centralized log server.

**Important limitation:** the code above only illustrates **constraining log event data**, not designing payment transaction consistency. If `eventSink.record(...)` throws an exception, `charge`'s behavior could also change; real transactions must decide whether logging is best-effort or mandatory audit, using durable event recording where needed. Never equate an application log line with an unlosable transaction ledger.

### 5.3. Safe Logging Implementation with SLF4J

Example using `org.slf4j` API and a compatible logging provider:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class Slf4jChargeEventSink implements ChargeEventSink {
    private static final Logger LOG =
            LoggerFactory.getLogger(Slf4jChargeEventSink.class);

    @Override
    public void record(SafeChargeEvent event) {
        LOG.info(
                "payment_attempt event_id={} operation={} outcome={} error_code={}",
                event.eventId(),
                event.operation(),
                event.outcome(),
                event.errorCode());
    }
}
~~~

The example leaves JSON formatting and logger configuration open; it demonstrates **a logging call with permitted fields**. When using structured logging, keep field names and types consistent so search/alerting pipelines handle them reliably.

**Do not substitute** `LOG.info("request={}", request)`, `LOG.info("exception={}", exception)`, or `LOG.error("payment failed", exception)` indiscriminately: `toString()`, messages, or stack traces from external libraries **can** contain sensitive information. When stack traces are needed, inspect data sources, tooling, and protection policies instead of assuming every exception is safe to log.

### 5.4. Testing the Log Contract Directly

Use an in-memory sink to assert emitted event contents independent of external log config:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryChargeEventSink implements ChargeEventSink {
    final List<SafeChargeEvent> events = new ArrayList<>();

    @Override
    public void record(SafeChargeEvent event) {
        events.add(event);
    }
}
~~~

JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class PaymentServiceLoggingTest {
    @Test
    void approvedPaymentProducesOnlySafeEventFields() {
        var events = new InMemoryChargeEventSink();
        PaymentGateway gateway = request ->
                new ChargeResult(ChargeStatus.APPROVED);
        var service = new PaymentService(gateway, events);

        var request = new ChargeRequest(
                "private@example.test",
                "sensitive-payment-token",
                100_000);

        ChargeResult result = service.charge(request);

        assertEquals(ChargeStatus.APPROVED, result.status());
        assertEquals(1, events.events.size());

        SafeChargeEvent event = events.events.get(0);
        assertNotNull(event.eventId());
        assertEquals("PAYMENT_CHARGE", event.operation());
        assertEquals("APPROVED", event.outcome());
        assertEquals("NONE", event.errorCode());
    }

    @Test
    void timeoutUsesStableErrorCodeInsteadOfRawMessage() {
        var events = new InMemoryChargeEventSink();
        PaymentGateway gateway = request -> {
            throw new GatewayTimeoutException(
                    "Provider response contained a credential");
        };
        var service = new PaymentService(gateway, events);

        assertThrows(GatewayTimeoutException.class,
                () -> service.charge(new ChargeRequest(
                        "private@example.test",
                        "another-sensitive-token",
                        100_000)));

        assertEquals(1, events.events.size());
        SafeChargeEvent event = events.events.get(0);
        assertEquals("ERROR", event.outcome());
        assertEquals("GATEWAY_TIMEOUT", event.errorCode());
    }
}
~~~

These tests check the **event schema** at the application boundary. Because `SafeChargeEvent` carries no fields from `ChargeRequest`, the example reduces the risk of email and token leakage through this port.

However, these tests **do not prove the entire system cannot leak**. HTTP libraries, provider SDKs, web filters, automatic tracing, or another logger can still log data before or after `PaymentService`. Test actual logging configurations at appropriate boundaries.

## 6. Common Leakage Paths in Java Applications

### 6.1. Logging Full Requests/Responses or Objects via `toString()`

Statements like these deserve careful review:

~~~java
logger.debug("request={}", request);
logger.info("customer={}", customer);
logger.warn("provider response={}", response);
~~~

If an object gains a sensitive field, logs change without anyone modifying the logging call. With `record`, IDEs and libraries also auto-generate `toString()` listing every field.

**Improvement:** create event DTOs with allowlisted fields; avoid using request/response objects as default log payloads. When an identifier is genuinely needed to trace an incident, pick a classified technical identifier with controlled read access and retention.

### 6.2. Headers, Cookies, and Query Strings

Be cautious with logging:

- All HTTP headers, especially `Authorization` and `Cookie`.
- Full URLs containing query parameters like `access_token`, recovery codes, or user details.
- Query strings of authentication forms or password-reset links.
- Payloads of login, payment, or customer-support endpoints.

Even if the application logs safely, reverse proxies or middleware can log full URLs automatically. Inspect configuration across the **entire collection pipeline**, not only `logger.info` calls written by the app team.

### 6.3. Exception Messages, Stack Traces, and Cause Chains

An exception can carry:

- Request URLs sent to providers.
- SQL queries with parameter values.
- HTTP response bodies.
- Internal paths or fragments of user input.
- Configuration values interpolated into error messages.

Thus, `logger.error("failure", ex)` is not always safe. One design pattern is logging **categorized error codes** to standard logs, while detailed diagnostics are restricted to controlled mechanisms only when needed and data-reviewed.

Do not strip away all diagnostics indiscriminately; instead, identify **the exact layer of information needed** and where it may safely reside.

### 6.4. Logs Generated Automatically by Frameworks or Libraries

Risk sources can hide in:

- HTTP clients with wire logging enabled.
- ORM/SQL loggers printing bound parameter values.
- Middleware logging request/response bodies.
- Security frameworks logging authentication details.
- Trace collectors automatically attaching attributes from headers.
- Exception handlers dumping full request contexts.

**Development teams cannot only check logging calls in business code.** Inventory all components that emit logs, verify environment-specific configs, and review when upgrading libraries.

### 6.5. Data in MDC or Shared Contexts

Mapped Diagnostic Context (MDC) is often used to attach a correlation ID across many log lines. Placing emails, phone numbers, or tokens into MDC means **every log line in that scope** can carry that data without log authors realizing it.

MDC also has a lifecycle requiring management, especially with thread pools. Uncleaned context can bleed into subsequent requests when threads are reused.

## 7. Correlation IDs: Enough for Tracing Without Using Secrets

A **correlation ID** links events belonging to the same request or transaction. Instead of logging an email on every line, the system can use a random identifier carrying no direct business meaning.

Example with SLF4J MDC:

~~~java
import java.util.UUID;
import org.slf4j.MDC;

static void handleRequest(Runnable action) {
    String eventId = UUID.randomUUID().toString();
    MDC.put("event_id", eventId);
    try {
        action.run();
    } finally {
        MDC.remove("event_id");
    }
}
~~~

Points to note:

1. The ID is generated server-side, rather than copying an untrusted client string into logs.
2. `remove()` in `finally` ensures context cleanup after execution, even on exceptions.
3. `MDC` depends on the logging backend and usually binds to the current execution thread; it **does not automatically propagate across threads** in async work.
4. The ID can still link multiple events together, so access control and retention remain necessary.

If accepting a correlation ID from an upstream system, establish a trust policy, validate format, bound length, and handle control characters. Never trust client-supplied IDs verbatim and inject them into logs.

## 8. Log Injection and Untrusted Data

Beyond exposing information, logs risk **content forgery** if user-controlled values are inserted directly. Strings containing newlines or control characters can make one message look like multiple separate entries in text-based log systems.

Example to avoid:

~~~java
// userInput may contain newlines or control characters.
logger.info("search text: " + userInput);
~~~

The issue is not only string concatenation versus placeholders. **Placeholders alone do not guarantee every sink handles untrusted strings safely**. Key practices:

- Do not log search text unless truly necessary.
- When external values are needed, enforce length limits, character sets, and logging allowability.
- Use encoders or structured logging suitable for the receiving system's format.
- Never place untrusted strings into log format templates or field names.
- Test the path all the way to the actual sink; do not assume JSON format automatically solves everything.

### 8.1. Structured Logging Helps but Does Not Eliminate Risk

Structured logging uses key-value pairs like `operation=PAYMENT_CHARGE`, `outcome=DECLINED`, `error_code=GATEWAY_TIMEOUT`. It aids searching, aggregation, and consistent filtering policies.

Yet a JSON field named `rawAuthorizationHeader` remains dangerous if it holds a token. **Good structure does not replace good data selection**.

## 9. Masking, Redaction, and Pseudonymization: Uses and Limits

Three common terms:

- **Masking:** hiding part or all of the characters on display, e.g., showing only trailing digits per policy.
- **Redaction:** removing or replacing sensitive content from messages or fields.
- **Pseudonymization:** using a substitute identifier to reduce direct linkage to a person, while re-linking may remain possible under controlled management.

| Technique | Potential Benefit | Limits to Remember |
| --- | --- | --- |
| Omit sensitive data from events upfront | Prevents spread at the source; easy schema verification. | Requires clear permitted-field design and reviewing other loggers. |
| Redaction before sending | Reduces risk for some unavoidable fields. | Can miss new formats, encoded content, or field-name variations. |
| Filtering at log collector | Adds defense in depth across multiple apps. | Original data may already exist in app, stdout, temp files, or agents. |
| Masking at display time | Reduces exposure to dashboard viewers. | Original values may still sit in storage or exports. |
| Reference IDs / pseudonyms | Supports event correlation without repeating raw data. | Codes may still identify individuals when combined with other data; mapping keys and access must be managed. |

### 9.1. Why Regex Redaction Is Not Enough as a Primary Defense

A regex replacing `password=...` may miss:

- `pwd`, `passphrase`, or new field names.
- Nested JSON or differently escaped data.
- Data embedded inside third-party exception messages.
- Secret values URL-encoded or Base64-encoded.
- Secrets split across multiple fields or lines.

When new inputs appear that filters do not recognize, data leaks through. Thus, **putting the right data into logs at the source** is more reliable than logging everything and hoping filters catch it all.

### 9.2. Hashing Is Not Safe Anonymization

Hashing an email or phone number with SHA-256 does not guarantee the original value cannot be recovered. Predictable domains can be guessed and matched against hash tables; identical inputs produce identical hashes, allowing activity correlation across occurrences.

If a stable identifier is needed to link events, consider random IDs or keyed derivation such as HMAC **after assessing purpose, key management, and linkability**. Never assume hashing personal data allows indefinite retention or unrestricted sharing.

### 9.3. Encrypting Logs Does Not Replace Data Minimization

Encryption in transit and at rest reduces unauthorized access risk, yet anyone authorized to decrypt can still see the data. Decrypted copies, search indices, and data exports carry their own risks. **Minimal collection** remains foundational.

## 10. Controlling Log Lifecycles After Writing

Source code is safer when log schemas restrict data from the start, yet risks persist across collection and operations.

### 10.1. Need-to-Know Access Control

Not every engineer or support team needs to read all logs in every environment. Apply access permissions aligned with responsibilities, log access activities when appropriate, and maintain clear procedures for granting incident-investigation access.

Review permissions for:

- Production logs versus test logs.
- Dashboards, search queries, file downloads, and data exports.
- Alerting tools sending log snippets to chat/email.
- Log-collector service accounts and third-party integrations.

A dashboard displaying only a few fields does not mean users lack permission to query raw log records from the storage API.

### 10.2. Retention Periods and Data Deletion

Logs need a **retention policy** tied to purpose: short-term debugging, anomaly detection, or required auditing. Upon expiration, ensure deletion or expiration in primary storage and address copies, exports, and backups per organizational policy.

Avoid keeping logs "just in case one day we need them" with no defined bound. Longer retention expands the pool of exposed data; too-short retention may leave insufficient investigation evidence. This tradeoff must be decided based on real risks and requirements.

### 10.3. Secure Transport and Storage

Common checkpoints:

- Log transport channels between applications, agents, and central systems are properly protected.
- Storage repositories and backups have managed access controls.
- Export operations have policies and auditability.
- Sensitive logs are not written to temp files or public locations outside chosen workflows.
- Protections also extend to APMs, tracing, metric labels, and crash dumps when they can capture similar data.

Log management must span **the entire data journey**, not just Java logger configurations.

## 11. When Investigating Harder-Than-Usual Incidents

Sometimes a production bug only reproduces on specific data or rare timing. Teams may want to enable `DEBUG` level and log full requests to diagnose fast. That is when risk spikes sharply.

A sounder procedure:

1. **Formulate concrete diagnostic questions:** which state, branch, or error code needs confirmation?
2. **Increase observability with safe fields:** event IDs, error codes, timestamps, durations, record counts, or categorized states.
3. **Prefer reproducing in test environments** using synthetic data or policy-compliant sanitized data.
4. If production data is truly required, **evaluate and approve the collection scope**, restrict viewers, bound duration, and enforce retention per organizational process.
5. **Turn off elevated diagnostics** immediately afterward; review generated logs or exports.
6. Add tests/contracts so future occurrences of the same bug do not require logging sensitive data.

Never assume "only turning on DEBUG for a few minutes" makes logging tokens or personal data safe.

## 12. Testing and Verification to Reduce Leakage Risk

Protecting log data requires **both design and test evidence**.

### 12.1. Unit Tests for Event Schemas

In the `SafeChargeEvent` example, tests verify that events contain only allowed fields and expected outcome codes. This catches accidental changes passing `ChargeRequest` into the service's event port.

However, asserting `event.outcome()` alone will not automatically catch someone later editing a logger to print `request.toString()` elsewhere. Do not stop at a single unit test.

### 12.2. Integration Tests with Real Loggers and Config

For critical flows, use special test data (sentinels) shaped like sensitive values without being **real secrets**, run requests in an isolated environment, capture logs from the real sink, and assert the sentinel does not appear.

Example flow:

~~~text
Create test request with distinctively marked fake email/token
                     |
                     v
Execute through app and framework layers in test environment
                     |
                     v
Capture logs after the active formatter/collector
                     |
                     v
Scan for sentinel markers and verify schema
                     |
                     v
Fail test if unauthorized data is detected
~~~

This check catches unintended body/header logging configs. Yet "sentinel not found" **does not prove every secret format is protected**; safe log design at the source and continuous change reviews remain essential.

### 12.3. Reviewing High-Risk Logging Points

In code reviews, deliberately check statements that:

- Log `request`, `response`, `headers`, `body`, or DTO objects directly.
- Log `exception.getMessage()` or full stack traces from external dependencies.
- Enable SQL query logging with parameters.
- Put user IDs, emails, or tokens into MDC.
- Print configurations, environment variables, or connection objects.
- Modify formatters, loggers, or HTTP/APM library settings.

Do not search only for the string `password`. A request object can carry sensitive data under completely different field names.

### 12.4. Static Analysis and Team Conventions

Some patterns can be flagged by linters or automated checks, such as logging `Authorization` headers or objects with fields marked sensitive. However, automated tools can miss dynamic data flows or third-party libraries.

A simple yet clear team rule can be: **log events according to permitted schemas, never log arbitrary business objects, and require review whenever adding a new field to production events**.

## 13. Practical Scenario: Payment Failure Triggers Token Leak in Logs

Suppose a system experiences timeouts calling a payment provider. To find the root cause, a developer adds:

~~~java
// Do not deploy:
logger.error("Payment failure request={} error={}", request, exception);
~~~

`request` contains email and payment token. `exception` may carry raw provider responses. After deployment, logs ship to collectors, alerts, and long-term storage.

### 13.1. Analyzing the Mistake

- **Valid diagnostic goal:** know which step timed out, how many requests failed, and whether retries occurred.
- **Excess data collected:** email, token, and raw error messages were unnecessary for counting timeouts.
- **Risk scope:** multiple copies of the log line may exist, not just one server file.
- **Design flaw:** instead of logging a diagnostic schema, code let request and exception types dictate logged contents.

### 13.2. How to Improve

An event might only need:

~~~text
operation=PAYMENT_CHARGE
outcome=ERROR
error_code=GATEWAY_TIMEOUT
event_id=<server-generated random ID>
duration_ms=<measured duration>
retry_decision=SCHEDULED
~~~

These values are **example diagnostic fields**, not real system logs. If retry counts or processing durations have specific security constraints, evaluate them against policy too.

Next steps:

1. Remove logging full requests and exceptions from the regular log path.
2. Check HTTP client/SDK configuration to eliminate similar automatic log sources.
3. Add schema and sentinel tests in the integration environment.
4. If sensitive data **already reached production logs**, treat it as a potential exposure: identify affected systems and copies, restrict access, assess scope, revoke/rotate active tokens if appropriate, and delete or isolate data per procedure.
5. Add review rules to prevent recurrence.

Critically, **address already-disseminated data**. Fixing the log line in a new release does not erase old copies.

## 14. Tradeoff: Security vs. Diagnosability

### 14.1. Too Little Logging Also Has a Cost

If an app logs only "error" for every failure, operators struggle to tell timeouts, invalid inputs, misconfigurations, and business errors apart. That leads to slow investigations, wrong fixes, or missing incident evidence.

The solution is not logging everything, but picking a **field set sufficient for diagnosis**: operation, outcome, stable error code, timestamp, policy version, latency, and correlation ID if needed.

### 14.2. Adding Even Safe Fields Has a Cost

Every new log field increases volume, changes dashboard schemas, expands metric cardinality, or adds activity-correlation power. Confirm need and policy before adding fields, even when not blatantly secret.

### 14.3. Auditing Does Not Mean Unrestricted Logging

Certain critical events need audit evidence with stronger retention and integrity guarantees than normal application logs. When business rules require transaction records, design an **audit trail with dedicated contracts and protections**: required fields, access permissions, write timing, loss tolerance, and tamper resistance.

Never satisfy audit requirements by dumping secret-laden requests into `logger.info`. **Permitted audit data** must also stay bounded by purpose and policy.

## 15. Decision Workflow When Adding a Log Event

When writing or reviewing a new logging statement, follow six steps:

**Step 1 — Define purpose.** Which operational or diagnostic question does this log line answer? If none, consider omitting it.

**Step 2 — Assess data sensitivity.** Could fields contain tokens, customer data, private content, or linkable identifiers? Can they be expressed as status codes?

**Step 3 — Design an allowlist schema.** Log only the safe fields actually needed. Avoid passing raw requests, exceptions, JSON payloads, or `toString()` objects.

**Step 4 — Review sources and lifecycle.** Which apps, proxies, APMs, collectors, dashboards, and exports will carry this line? Who has read access and for how long?

**Step 5 — Verify with evidence.** Code reviews, schema tests, and integration tests at key log points using fake data. Do not rely solely on regex redaction.

**Step 6 — Re-evaluate on change.** When adding new fields, upgrading SDKs, enabling debug modes, or changing collection pipelines, re-check leakage risk and retention rules.

A constructive code review comment might read:

> "The goal of this log is diagnosing payment timeouts. We only need `eventId`, `operation`, `errorCode`, and duration. Logging the whole `ChargeRequest` sends tokens and emails into centralized logs. Recommend switching to an allowlisted event schema and adding a test verifying fake sensitive data does not reach the sink."

Such feedback states **risk, purpose, and a concrete solution**, which is far more helpful than a vague "don't log sensitive info."

## 16. Case Studies

### Case A: Request DTO Evolves

A service has `logger.debug("request={}", request)`. Initially `request` holds only a task ID. Months later, another team adds `email` and `resetToken` to the record without touching the log line.

**Question:** Where does the risk come from? Why must DTO reviews consider logging?

**Hint:** A record's `toString()` changes alongside its fields; logging silently depends on the data type. Switch to an allowlisted event schema and inspect other direct usages of `request`.

### Case B: Masking Emails by Hashing

A team logs SHA-256 of emails to join events across sessions. They assert "hashes are no longer user data, so we can keep them forever."

**Question:** What does this conclusion miss?

**Hint:** Hashes can be dictionary-attacked, especially over predictable domains; identical hashes link activities across time. Evaluate purpose, access rights, retention, derivation methods, and re-identification risk.

### Case C: Bug Appears Only in Production

Operations proposes enabling HTTP wire logging for all requests for a week to catch connection failures.

**Question:** Which risks must be checked, and what solutions should be tried first?

**Hint:** Wire logging captures headers, cookies, query strings, and bodies. First identify needed signals (status, duration, error code, categorized endpoint); use safe log schemas, metrics, and bounded traces, escalating to controlled detailed capture only if truly necessary.

### Case D: Log Line Deleted Yet Data Remains Exposed

A token was logged for a day. A developer deletes the statement, deploys a new build, and declares the incident closed.

**Question:** What steps remain beyond changing code?

**Hint:** Identify downstream systems and copies that received the data, restrict access, assess scope, address still-valid tokens, and delete/quarantine or notify per applicable procedures. Fixing code only prevents new lines from that statement.

## 17. Secure Logging Review Checklist

- [ ] The log line serves a concrete diagnostic/monitoring/audit purpose.
- [ ] Schema includes only permitted fields, never raw requests/responses.
- [ ] Never logs passwords, OTPs, API keys, access/refresh tokens, session cookies, or payment secrets.
- [ ] Emails, phone numbers, addresses, IPs, and linkable identifiers are classified per context.
- [ ] I reviewed `toString()` of DTOs/records and potential future field additions.
- [ ] External exception messages or stack traces are not assumed safe by default.
- [ ] HTTP client, ORM, framework, proxy, and APM logs have been reviewed.
- [ ] Correlation IDs have trusted sources, valid formats, and properly cleaned MDC lifecycles.
- [ ] Untrusted data is not inserted verbatim while bypassing encoding/length limits.
- [ ] Redaction and masking act as supplementary layers, not replacements for minimal collection at source.
- [ ] If hashes or substitute IDs are used, linkability and re-identification risks are assessed.
- [ ] Log access rights, exports, retention limits, and copies are governed.
- [ ] Tests use fake data to verify schemas and critical log paths.
- [ ] DEBUG mode or enhanced capture has controlled scope and active duration.
- [ ] When leaked data is discovered, procedures exist to evaluate and clean up existing copies.

## 18. Conclusion

**Limiting sensitive data in logs** is part of security quality, not merely a formatting convention. Useful logs tell you **what happened, at which step, and under which error category**, without automatically capturing every piece of data the application processes.

In **CODE_QUALITY_FUNDAMENTALS**, reliable and maintainable code should establish **clear logging contracts**, prefer **data allowlists**, avoid secrets and raw request payloads, govern **log access and lifecycles**, and test high-risk paths. Good observability and data protection are not opposites: a well-designed diagnostic event enables faster investigation **with less sensitive information**.
