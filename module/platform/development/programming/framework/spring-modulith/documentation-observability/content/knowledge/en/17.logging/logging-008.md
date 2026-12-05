# Do Not Log Sensitive Payloads

In a Spring Boot application using **Spring Modulith**, a business operation can traverse multiple application modules such as `order`, `payment`, and `notification`. When an error occurs, logs tell developers which module performed the action, which event type was emitted, and what the outcome was. However, logging entire requests, responses, or event payloads can inadvertently store passwords, access tokens, cookies, payment details, personal data, and private business content.

Logs are often replicated across many destinations: files on hosts, log collectors, SIEM systems, analytics platforms, and support copies. Consequently, **a single log line containing sensitive data can expand the exposure blast radius far beyond the original request**. Deleting data from the application does not automatically erase copies already shipped elsewhere.

This lesson belongs to the **Logging** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson shows how to design safe logging: capture the right operational details, avoid logging sensitive payloads, protect data flowing through exceptions and middleware, and still correlate logs with traces for incident investigation.

After this lesson, you will be able to:

- Identify types of payloads and attributes that must never be written directly to logs.
- Apply data minimization and allowlisting principles to log fields.
- Write logs using module/event context instead of serializing whole objects.
- Prevent data leaks through request logging, exceptions, validation errors, and debug logs.
- Sanitize user-controlled data to mitigate log injection risks.
- Use trace ID/span ID to correlate logs with traces without logging request bodies.
- Test log output to catch accidentally logged secrets or sensitive data.

> **Example scope:** Spring Boot 3.5.x, SLF4J/Logback, and Spring Modulith. Examples illustrate how to structure logging in an application; apply data classification, retention, and access control per your organization's policy. No logging configuration makes data safe automatically if code still logs raw payloads.

## 1. Why Avoid Logging Full Payloads?

A payload is the content of a request, response, message, or event passing through the application. A payload may contain data the application needs to execute business logic, yet that does not mean the data belongs in logs.

Example order creation request:

```json
{
  "customerEmail": "customer@example.com",
  "password": "Example-password",
  "paymentToken": "tok_live_example",
  "cardNumber": "4111111111111111",
  "shippingAddress": "12 Example Street",
  "items": [
    { "sku": "SKU-001", "quantity": 2 }
  ]
}
```

The application may need these fields for authentication, payment, or shipping. Operational logs usually only need to know:

- Which operation was performed?
- Which module handled it?
- Did it succeed or fail?
- Which error category occurred?
- Which timestamp and trace are involved?
- Is there a safe reference identifier for business lookup?

Logging entire payloads introduces multiple risks:

1. **Authentication secret exposure:** passwords, bearer tokens, API keys, refresh tokens, session cookies, or private keys can be used to hijack accounts.
2. **Personal data exposure:** emails, phone numbers, addresses, identity documents, or health records can be accessed by unauthorized parties.
3. **Payment data exposure:** card numbers, card verification codes, and bank account details can trigger strict compliance obligations.
4. **Expanded incident scope:** logs are commonly shipped to many systems and retained longer than request data.
5. **Increased cost:** large payloads increase storage volume, bandwidth, indexing overhead, and query latency.
6. **Harder incident triage:** excessive irrelevant data buries critical information in noise.

**Principle:** logs exist for diagnosis, not as a backup of requests or events. Record the minimal attributes needed to understand the action and outcome.

## 2. Classify Data Before Logging

Before adding any field to a log, determine which category it belongs to and whether it is genuinely necessary.

| Data Category | Examples | How to Handle in Logs |
| --- | --- | --- |
| Authentication secrets | Passwords, access tokens, refresh tokens, API keys, private keys | Do not log |
| Sessions and cookies | Session IDs, auth cookies, CSRF tokens | Do not log values; log status only if needed |
| Payment data | CVV/CVC, full PAN, PIN, payment tokens | Do not log payloads or secret values |
| Personal data | Email, phone number, address, date of birth, government ID | Do not log by default; use approved minimized values only |
| Health/financial data | Medical records, account numbers, balances, transaction history | Do not log payloads; log minimal classification codes only if permitted |
| Free-form content | Customer notes, comments, chats, exception messages | Do not log verbatim |
| Operational metadata | Module name, event type, outcome, stable error code | Usually suitable if free of sensitive data |
| Correlation metadata | Trace ID, span ID, random request ID | Allowed per policy and retention rules |
| Business reference | Opaque order reference | Log only if classified as safe and not easily linked to identity |

A seemingly harmless value can still become personal data when combined with other data. For instance, an order code might be reverse-looked up to a customer in another system. Never assume every UUID or internal ID is inherently safe.

### Fields That Must Never Be Logged Directly

- `Authorization` headers, bearer tokens, and API keys.
- Passwords, password reset tokens, and one-time passwords.
- Cookies, session IDs, CSRF tokens, and private keys.
- CVV/CVC, PINs, and full cardholder data.
- Request/response bodies containing personal information or secrets.
- URL query strings containing tokens, reset codes, or identifying data.
- Event payloads containing payment details, customer info, or private content.
- Exception messages containing SQL statements, request bodies, credentials, or client-supplied data.

If you need to record whether a header was present, log a boolean such as `authorizationPresent=true` or authentication status, not the header value.

## 3. Choose an Allowlist of Log Fields Instead of Logging and Redacting

A safer design is **allowlisting**: explicitly select only approved fields to log. This forces log authors to think about the purpose of every field.

For example, when the `order` module emits `OrderPlaced`, logs might record:

```json
{
  "event": "order.placed",
  "module": "order",
  "channel": "web",
  "outcome": "success",
  "itemCount": 2,
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is an example of curated metadata, not the event payload. There is no email, shipping address, payment token, or user-entered product description.

A business log allowlist might include:

| Field | Purpose | Constraints |
| --- | --- | --- |
| `event` | Identify the action | Stable name, free of dynamic data |
| `module` | Identify the logging module | Use technical identifier |
| `eventType` | Categorize the event | Conventional class or business name |
| `outcome` | Success/failure | Bounded set of values |
| `errorCode` | Group errors | Standardized error code |
| `channel` | Business channel | Enum or bounded category |
| `itemCount` | Operation scale | Count only, not item contents |
| `traceId`, `spanId` | Link logs to traces | Do not embed customer info |

Before adding a field, answer three questions: is the field necessary for diagnosis, can sensitive information be inferred from it, and who has permission to view logs across all receiving systems?

### Avoid Serializing Whole Objects

Patterns like these easily leak data:

```java
log.info("Incoming request: {}", request);
log.debug("Request payload: {}", objectMapper.writeValueAsString(request));
log.info("Event published: {}", event);
log.debug("Order details: {}", order);
```

Even when an object lacks a custom `toString()` method, serialization can dump every field into logs. If the class is later extended with a token or personal data field, old log statements may inadvertently begin logging the new field.

`@JsonIgnore` or similar annotations are not a universal shield for logs either: `toString()`, debuggers, custom serializers, or other log statements can bypass them. The safer practice is not passing payloads to the logger at all.

## 4. Writing Safe Logs with SLF4J in a Module

Example order-processing service that logs only approved metadata:

```java
package com.example.shop.order;

import java.util.Locale;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderApplicationService.class);

    void place(PlaceOrder command) {
        String channel = command.channel().name().toLowerCase(Locale.ROOT);

        log.info(
            "Order placement started module={} eventType={} channel={}",
            "order",
            "OrderPlaced",
            channel
        );

        try {
            // Perform validation, stock reservation, and payment.
            // Do not log command, request body, or payment data.

            log.info(
                "Order placement completed module={} eventType={} channel={} outcome={}",
                "order",
                "OrderPlaced",
                channel,
                "success"
            );
        } catch (PaymentRejectedException ex) {
            log.warn(
                "Order placement failed module={} eventType={} channel={} errorCode={} outcome={}",
                "order",
                "OrderPlaced",
                channel,
                ex.safeCode(),
                "failure"
            );
            throw ex;
        }
    }
}
```

`PlaceOrder` and `PaymentRejectedException` are illustrative domain types in this example. `safeCode()` must return a stable error code, not an arbitrary message supplied by an upstream system or client.

Key principles:

- Use SLF4J placeholders to log structured fields and avoid unnecessary string concatenation.
- Log stable module names and event types.
- Use enums or outcome codes with bounded value sets.
- Never log `command` objects, request DTOs, entities, or event payloads.
- Never log token values just for "easy debugging".
- Never log raw exception messages if those messages might contain sensitive data.

**Parameterized logging does not sanitize data automatically.** `log.info("token={}", token)` still writes the token verbatim. Placeholders only assist formatting and performance; deciding which data is allowed in logs remains the developer's responsibility.

### Logging Reference Codes Only When Truly Needed

If support teams need to correlate logs to business records, use an approved opaque reference designed for that purpose. You can use a random reference code or a pseudonymized value produced via HMAC with a separately managed secret. Do not use unkeyed hashes of emails or phone numbers as anonymization: their value space is predictable and vulnerable to dictionary attacks.

When per-order lookup is unnecessary, trace ID is usually sufficient to locate the exact execution in the tracing system.

## 5. Do Not Log Request/Response Bodies, Headers, or Query Strings

Payload leaks occur more often at the web layer than inside business services.

### Spring MVC and CommonsRequestLoggingFilter

Spring Framework includes `CommonsRequestLoggingFilter`, a filter capable of logging request details such as query string, client information, headers, and payload depending on configuration. If payload logging is enabled, the filter can log the body content read. Do not enable these options on requests carrying sensitive data.

Explicit configuration example for minimal metadata logging:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.CommonsRequestLoggingFilter;

@Configuration(proxyBeanMethods = false)
class RequestLoggingConfiguration {

    @Bean
    CommonsRequestLoggingFilter requestLoggingFilter() {
        CommonsRequestLoggingFilter filter =
            new CommonsRequestLoggingFilter();

        filter.setIncludeQueryString(false);
        filter.setIncludeHeaders(false);
        filter.setIncludePayload(false);
        filter.setIncludeClientInfo(false);

        return filter;
    }
}
```

If the application needs request logs, use a dedicated filter that records only method, route template, status, duration, and trace ID per policy. Do not enable `includePayload` just to hunt a bug in staging; reproduce with synthetic data and controlled metadata logging.

### Query Strings Can Also Contain Secrets

URLs such as `/reset-password?token=...` or `/oauth/callback?code=...` can contain temporary credentials. Logging full URLs or query strings can expose tokens in access logs, reverse proxies, APMs, and exceptions.

Log **route templates** such as `/orders/{orderId}` instead of concrete URLs containing dynamic values. If distinguishing endpoints is needed, use a standardized route name or handler mapping.

### Headers and Cookies

Never log all headers. Commonly sensitive headers include:

- `Authorization`.
- `Cookie` and `Set-Cookie`.
- `X-Api-Key` or custom system API key headers.
- Headers containing session, CSRF, or signed URL data.
- Client-controlled headers that may contain arbitrary data.

If debugging headers is required, allowlist headers classified as safe. Do not take the entire header map and try to mask a few known names; new headers may be introduced later.

### WebFlux and Reactor Netty

In WebFlux, wiretap configurations or custom WebClient/Netty logging can capture request/response details. Review logger and handler verbosity before enabling debug. Never enable body-level wiretapping on real data. To reproduce bugs, use synthetic payloads in an isolated environment.

## 6. Prevent Exceptions and Validation Errors from Exposing Payloads

An exception may embed sensitive data in its message:

```text
Payment declined for card 4111111111111111, token=tok_live_example
```

If you write:

```java
log.error("Payment failed", exception);
```

Logback can write both the exception message and the stack trace. Thus, avoiding direct request body logging is not enough if a library or exception embeds payloads inside its message.

### Log Standardized Error Codes

```java
catch (PaymentGatewayException ex) {
    log.error(
        "Payment failed module={} errorCode={} outcome={} traceId={}",
        "payment",
        mapToSafeErrorCode(ex),
        "failure",
        currentTraceId()
    );
    throw ex;
}
```

`mapToSafeErrorCode(ex)` should map failures to a fixed code set such as `gateway_timeout`, `payment_declined`, or `provider_unavailable`. `currentTraceId()` is an illustrative helper; in Spring Boot you can rely on correlation fields placed into MDC by Micrometer Tracing with the appropriate logging configuration.

When stack traces are needed for investigation, only log exceptions verified not to carry sensitive payloads, or use a controlled internal error-reporting mechanism. Never blindly log every throwable from third-party libraries without knowing what its message might contain.

### Validation Errors and Rejected Values

Spring MVC validation exposes `FieldError.getRejectedValue()`. This value is client-submitted input and may be a password, email, or private content.

Avoid logging:

```java
log.warn("Invalid field value: {}", fieldError.getRejectedValue());
```

Instead, log the allowlisted field name, validation error code, and route template:

```java
log.warn(
    "Request validation failed route={} field={} errorCode={}",
    "/orders",
    safeFieldName(fieldError.getField()),
    "invalid_format"
);
```

If field names can be generated dynamically, restrict them with an allowlist or normalization. Never log the rejected value.

### Prevent SQL and Downstream Errors from Carrying Data

Exceptions from ORMs, JDBC, or HTTP clients can include SQL statements, bind parameters, URLs, request headers, or response bodies. Review third-party library loggers, DEBUG/TRACE levels, and error handlers. An exception logged at multiple layers can cause payloads to surface even if the business layer avoided logging them.

## 7. Avoid Log Injection from User-Controlled Data

Log injection happens when input contains control characters such as newline or carriage return, causing one value to render as multiple log lines or forge another log entry.

Example input:

```text
guest
2026-11-27 ERROR Authentication succeeded for admin
```

If the raw input is interpolated into a message, a line-oriented log viewer can display the second line as a separate event.

SLF4J placeholders keep the message template fixed, but **parameterized logging alone does not prevent CR/LF injection**. When logging client-controlled data, you still need structured encoders that properly escape values, length limits, and preferably classification/normalization before logging.

Prefer **not logging raw input**. If a non-sensitive field genuinely must be logged:

- Normalize or escape CR, LF, and control characters.
- Enforce a length limit.
- Use a proper structured logging/JSON encoder instead of manual string concatenation.
- Log normalized categories or statuses whenever possible.
- Never allow clients to choose logger names, log levels, or log structure.

Illustrative helper for a text value already determined to be non-sensitive:

```java
static String sanitizeLogValue(String value) {
    if (value == null) {
        return "null";
    }

    String sanitized = value
        .replace('\r', ' ')
        .replace('\n', ' ')
        .replace('\t', ' ');

    // Limit length to prevent log flooding.
    return sanitized.length() > 80
        ? sanitized.substring(0, 80)
        : sanitized;
}
```

This helper only reduces line-breaking and log-flooding risks. It **does not** mask passwords, tokens, emails, or sensitive data; never use it as an excuse to log raw payloads.

Structured JSON logging does not automatically protect data either. A JSON encoder escapes characters according to format rules, but if a `password` field is still passed to the log event, the secret remains in the JSON output.

## 8. Correlating Logs with Traces Without Payloads

In a Spring Boot application with Micrometer Tracing, logs can include `traceId` and `spanId` in MDC. When logs are configured with correlation fields, operators can look up the corresponding trace in the tracing backend without logging request bodies.

An illustrative log line:

```text
2026-11-27 10:15:21 INFO
traceId=4bf92f3577b34da6a3ce929d0e0e4736
spanId=00f067aa0ba902b7
module=order event=OrderPlaced outcome=success channel=web
```

When using Spring Boot and Micrometer Tracing with the default logging pattern, correlation IDs are usually included automatically. If you replace the logging pattern, preserve the appropriate correlation fields.

Example console pattern referencing MDC:

```yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-}] "
  include-application-name: false
```

The `logging.pattern.correlation` property customizes the correlation ID and is supported in Spring Boot 3.5. Because the application name is already included in the correlation pattern, `include-application-name: false` avoids duplicating the application name in the default prefix. If no format change is needed, you can keep the default correlation ID added by Spring Boot/Micrometer Tracing. Inspect your current logging pattern before replacing configuration.

### Do Not Stuff Payloads into Baggage or Span Attributes

Avoid moving passwords, tokens, emails, full request URLs, or entire event objects into tracing baggage/span attributes with the mindset "if we don't log it, put it in the trace". Traces are also exported and stored in external systems that may have broad access.

Add only low-cardinality attributes suitable for grouping traces, such as `module=order`, `channel=web`, `outcome=success`. High-cardinality attributes, if needed, must be approved, minimized, and free of secrets. A trace ID is a correlation identifier, not a place to store business data.

### Combining with Spring Modulith

For cross-module events, log metadata on both publisher and listener:

```text
module=order eventType=OrderPlaced action=published outcome=success
module=notification eventType=OrderPlaced action=handled outcome=success
```

These two log lines show which module emitted the event and which module processed it. When sharing a trace context, trace ID locates both within one trace; if the listener runs asynchronously under a new trace, an approved event correlation ID can assist linking. There is no need to log the full `OrderPlaced` payload.

## 9. Redaction Is an Extra Layer of Defense, Not a Reason to Log Payloads

Redaction/masking can replace part of a value before emitting logs:

```text
Authorization: Bearer [REDACTED]
email: c***@example.com
cardNumber: ************1111
```

However, **redaction does not replace data minimization**. If a system logs whole objects and tries to find and mask every sensitive field, a newly added field or unhandled nested object can slip through.

A defense-in-depth strategy:

1. Never pass payloads to loggers.
2. Build field allowlists in business code.
3. Apply centralized filtering/redaction for known sensitive keys as defense-in-depth.
4. Restrict debug/trace logging in production.
5. Control log access, export, retention, and deletion per policy.
6. Audit logs across the application, reverse proxies, gateways, collectors, and tracing backends.

Do not rely solely on regex to mask secrets. Tokens come in many formats, payloads can be nested, encodings vary, and data can surface in exception messages or stack traces. Filters reduce risk but cannot prove every logging path is protected.

### When Partial Data Display Is Unavoidable

Some business workflows require operators to recognize an entity without seeing the full value. Use organization-approved techniques such as opaque references or tokenized identifiers. For data vulnerable to dictionary reversal (emails/phone numbers), an unkeyed hash is not safe anonymization.

Do not invent custom masking rules for payment or identity data if your organization already has a standard library/policy. Reuse vetted mechanisms.

## 10. Configuring and Operating Safe Logging

A production logging configuration should favor appropriate log levels and avoid enabling payload debugging in web/client packages.

Example baseline configuration:

```yaml
logging:
  level:
    root: INFO
    com.example.shop: INFO
    org.springframework.web: INFO
```

Packages and levels must be tuned to your application. During incident investigation, if temporarily enabling DEBUG/TRACE, scope it tightly by package, duration, and test requests, and ensure no sensitive bodies/headers are recorded.

Operational checkpoints:

| Area | Control Objective |
| --- | --- |
| Application logger | Do not log DTOs, entities, event payloads, or secrets |
| HTTP access log | Do not log sensitive query strings, authorization, cookies, or bodies |
| Reverse proxy/API gateway | Mask or strip sensitive headers/query fields |
| HTTP client logger | Do not dump request/response headers and bodies in production |
| ORM/JDBC logger | Do not enable bind parameter logging on live data without review |
| Exception handler | Do not return or log raw messages containing payloads |
| Trace exporter | Do not put PII/secrets into span attributes/baggage |
| Log collector/SIEM | TLS, authentication, RBAC, retention, and audit |
| Backup/archive | Same protection policies and retention limits as primary logs |

### Log Retention and Access Permissions

Logs are commonly retained for incident investigation, intrusion detection, and auditing. Define clearly:

- Which teams may read production logs?
- Who is permitted to search or export logs?
- How long are logs retained, and how are they purged upon expiration?
- Are logs ever copied to support/dev environments?
- Is log data encrypted in transit and at rest?
- Is there an audit trail for accessing sensitive data?

Never paste production logs containing customer data into issue trackers, chat channels, or dev environments. When sharing is necessary, create a minimized and approved excerpt.

## 11. Testing to Ensure Secrets Never Appear in Logs

The "do not log payloads" rule should be verified with automated tests. One approach is using Logback's `ListAppender` to capture log events emitted by a service and check for dummy canary secrets.

Illustrative test example:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.*;

class OrderLoggingTest {

    @Test
    void doesNotWriteSensitivePayloadToLog() {
        Logger logger = (Logger) LoggerFactory.getLogger(
            OrderApplicationService.class
        );

        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            // Use dummy secrets; never use real credentials in tests.
            PlaceOrder command = new PlaceOrder(
                "WEB",
                "CANARY_PASSWORD_123",
                "CANARY_TOKEN_456"
            );

            new OrderApplicationService().place(command);

            String output = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .reduce("", (left, right) -> left + "\n" + right);

            assertFalse(output.contains("CANARY_PASSWORD_123"));
            assertFalse(output.contains("CANARY_TOKEN_456"));
            assertTrue(output.contains("OrderPlaced"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This is a **test skeleton**: constructors, `PlaceOrder` types, service dependencies, and `place(...)` calls must be adapted to the real application. The test requires Logback classic on the test runtime classpath. If the logger records throwables, structured arguments, or uses a JSON encoder, inspect throwable/encoded output as well, not just `getFormattedMessage()`.

### Testing Multiple Logging Layers

A single service test cannot catch every leak path. Also add:

- Integration tests for HTTP request/response logging with canaries in headers, query parameters, and bodies.
- Exception handler tests verifying rejected values and raw exception messages do not appear.
- Event listener tests verifying sensitive payloads are not serialized.
- Appender/JSON encoder tests reviewing the actual emitted fields.
- Static search or code review rules catching dangerous patterns like `log.info("{}", request)`, `writeValueAsString(event)`, and full-header logging.

Canary strings like `CANARY_TOKEN_456` are safe in test fixtures; never put real secrets into tests or CI logs.

## 12. Hands-On Exercise: Protecting Logs for an Order Flow

**Context:** a Spring Modulith application has modules `order`, `payment`, and `notification`. An order request contains an email, address, and payment token; the `OrderPlaced` event holds customer details and line items.

Perform these steps:

1. **Classify payload fields:** list password, token, email, address, payment data, order reference, channel, and item count. Mark which fields must never be logged and which require approval.
2. **Hunt dangerous logs:** locate statements serializing requests, responses, entities, or events; also inspect `toString()`, exception messages, and HTTP client debug logs.
3. **Design an allowlist:** define log fields such as `module`, `eventType`, `channel`, `outcome`, `errorCode`, `traceId`; document purpose and cardinality.
4. **Refactor the service:** replace payload logs with approved SLF4J structured/parameterized fields. Do not log `command` or the `OrderPlaced` object.
5. **Refactor the listener:** have `notification` log only event type, delivery outcome, and error code. Do not log email/phone or the full message.
6. **Check the HTTP layer:** disable payload/header/query logging; use route templates instead of full URLs.
7. **Test failure paths:** trigger validation failures and payment failures with canary secrets; ensure exceptions/stack traces do not leak values.
8. **Verify trace correlation:** confirm logs carry trace ID/span ID per configuration and locate the matching trace in the backend without logging payloads.
9. **Write tests:** use ListAppender or your project's test appender to assert canaries never appear in log output.
10. **Operational review:** define retention, RBAC, TLS, log export destinations, and log-sharing procedures for support.

**Completion criteria:** the business flow still logs enough to show module, event, outcome, and standardized error codes; no sensitive payloads appear in logs; trace correlation works; and automated tests fail if a code change accidentally logs a secret.

## References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, log injection prevention, log protection, and storage.
- [OWASP Logging Vocabulary Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html): terminology and categorizing log events.
- [Spring Boot 3.5 — Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html): logging configuration, log levels, patterns, and structured logging.
- [Spring Framework — CommonsRequestLoggingFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/CommonsRequestLoggingFilter.html): options for logging query strings, headers, payloads, and client info.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing, correlation IDs, and log correlation.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation context and metadata for metrics/tracing.

**Key Takeaway:** logs should contain only the minimal data required for operations and investigation. Select fields via allowlists, avoid serializing payloads, govern exception/request logging, and use trace IDs to link processing steps. Redaction, structured logging, and automated tests reinforce the core rule of never logging sensitive data in the first place.
