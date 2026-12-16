# Keeping Sensitive Data Out of Logs While Ensuring Useful Diagnostic Context

Logs help pinpoint root causes of incidents, trace execution flows, and audit actions. However, logs are also retained long-term, replicated across multiple systems, and accessible to many people. Therefore, each log entry must provide enough context for diagnostics while restricting data strictly to its purpose. In Clean Architecture, business policy does not depend on a specific logger; adapters at the boundary are responsible for logging according to the system's security conventions.

## 1. Choosing Diagnostic Context Over Dumping Full Data

A useful log typically answers: what operation occurred, where, on which object, when, and with what outcome. Prefer structured metadata:

| Field | Purpose | Example |
| --- | --- | --- |
| `event` | Stable event name | `order_payment_failed` |
| `request_id` | Correlate logs within a single request | `req-7f2a` |
| `trace_id` | Connect spans across services | `4bf92f...` |
| `use_case` | Identify the application flow | `PlaceOrder` |
| `entity_id` | Locate the business object | `order-1842` |
| `outcome` | Classify the result | `rejected`, `failed`, `success` |
| `error_code` | Stable error classification | `PAYMENT_DECLINED` |

Include only fields that operations teams actually use. Avoid logging raw requests or responses, cookies, authorization headers, passwords, tokens, secret keys, payment card data, and personal information unnecessary for diagnostics. Email addresses or phone numbers remain personal data even when written to internal application logs.

## 2. Logging via an Allowlist

Define an allowlist of fields permitted for each event type. Do not log an entire object and then try to strip a few sensitive properties: new fields may be added to the object later and automatically end up in logs.

For example, with SLF4J, the adapter logs only the order ID, error code, and correlation IDs:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class PaymentLoggingAdapter {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentLoggingAdapter.class);

    void paymentFailed(
        String orderId,
        String errorCode,
        String requestId,
        String traceId
    ) {
        log.warn(
            "event=order_payment_failed order_id={} error_code={} request_id={} trace_id={}",
            orderId, errorCode, requestId, traceId
        );
    }
}
```

Do not pass `PaymentRequest`, `Customer`, `Authentication`, or full exceptions directly to the logger. Those objects may hold secrets or personal data in nested fields. When a stack trace is needed to investigate a technical error, write the exception to a security-controlled log and ensure the message does not embed sensitive input data; for normal business errors, a stable error code is usually more helpful than a stack trace.

## 3. Keeping Dependencies Pointing the Right Way

Use cases and the domain should not depend on SLF4J, Logback, or platform APIs. If the application needs to emit an operational or audit event from a business flow, declare a small port with constrained data:

```java
record PaymentFailureEvent(
    String orderId,
    String errorCode,
    String requestId,
    String traceId
) {}

interface PaymentDiagnostics {
    void paymentFailed(PaymentFailureEvent event);
}
```

The use case emits the event with only the necessary values. The adapter implementing `PaymentDiagnostics` uses the infrastructure logger and log format. If logging is purely for technical observation inside an HTTP adapter, log directly in that adapter without adding a port to the domain. Do not turn every log statement into a business abstraction.

## 4. Propagating Context Across Services

Request IDs and trace IDs join logs for an operation moving through controllers, use cases, repositories, and external services. Accept or generate IDs at the communication boundary, pass them through the appropriate context, and include them in structured logs. Do not use email addresses, phone numbers, or tokens as correlation IDs.

With SLF4J's MDC, clear the context after the request so data from a prior flow does not leak into the next request when threads are reused:

```java
import org.slf4j.MDC;

void handleRequest(String requestId, String traceId, Runnable action) {
    try {
        MDC.put("request_id", requestId);
        MDC.put("trace_id", traceId);
        action.run();
    } finally {
        MDC.remove("request_id");
        MDC.remove("trace_id");
    }
}
```

In asynchronous or reactive applications, thread-based MDC may not propagate automatically across executors or schedulers. Use the framework's context propagation mechanism or pass context explicitly; test both restoration and cleanup of context. Do not store authentication credentials in MDC, because MDC fields are typically included automatically in every log within that context scope.

## 5. Testing to Prevent Sensitive Data from Appearing in Logs

Test logging by capturing actual log output and verifying that allowed fields are present while secrets do not appear. With Logback, `ListAppender` can be used:

```java
import static org.junit.jupiter.api.Assertions.*;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class PaymentLoggingAdapterTest {
    @Test
    void logs_diagnostic_context_without_secrets() {
        Logger logger = (Logger) LoggerFactory.getLogger(PaymentLoggingAdapter.class);
        var appender = new ListAppender<ILoggingEvent>();
        appender.start();
        logger.addAppender(appender);
        try {
            new PaymentLoggingAdapter().paymentFailed(
                "order-1842", "PAYMENT_DECLINED", "req-7f2a", "trace-91bc"
            );

            assertEquals(1, appender.list.size());
            String message = appender.list.get(0).getFormattedMessage();
            assertTrue(message.contains("order-1842"));
            assertTrue(message.contains("PAYMENT_DECLINED"));
            assertTrue(message.contains("req-7f2a"));
            assertFalse(message.contains("Bearer "));
            assertFalse(message.contains("password"));
            assertFalse(message.contains("4111111111111111"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

Beyond adapter tests, add HTTP-layer tests that send requests containing tokens or dummy sensitive data and verify they do not appear in captured logs. Use dummy values, never real secrets, in test fixtures. Also test exception messages, nested objects, and failure branches, since sensitive data often leaks in debug logs or during error handling.

## 6. Protecting Logs After They Are Written

Restrict log read access by role, encrypt in transit and at rest, set retention periods aligned with operational or audit purposes, and control exports to external tools. Redaction is a secondary safeguard, not a substitute for not collecting the data in the first place. Hashes or pseudonyms can still link back to individuals if correlated with reference data; evaluate them as sensitive-risk data.

## 7. Review Checklist

- Every event type has an allowlist of fields and a clear diagnostic purpose.
- Full requests/responses, credentials, secrets, or unnecessary personal data are never logged.
- Logs include an appropriate event name, outcome, error code, and correlation context.
- Context is propagated across the execution flow and cleaned up after the request, even on failure.
- Tests verify that useful fields are present and sensitive data is absent in both success and failure paths.
- Log access permissions, encryption, and retention periods are properly configured.

Effective system observability does not require storing all data the application sees. Logging via an allowlist, combined with correlation IDs and stable error codes, enables incident investigation while keeping sensitive data out of logs and preserving Clean Architecture boundaries.
