# Messages, Exceptions, and Contextual Information in Java Logging

A useful log event must answer three questions: **what happened, why it happened, and which request/task it belongs to**. In Java, the message, exception, and context are three distinct components. Concatenating them all into one long string makes systems hard to search, difficult to classify errors, and prone to leaking sensitive data.

This lesson focuses on writing clear messages, attaching Throwables properly, and propagating context across a processing flow. Examples use **java.util.logging (JUL)** built into the JDK, alongside current patterns from **SLF4J 2.x**, **Logback**, and **Log4j 2.x**. Deprecated logging APIs are not used. The standalone Java program at the end is Java 8 compatible and has deterministic stdout.

## 1. What Does a Log Event Contain?

| Component | Purpose | Example |
|---|---|---|
| Level | Severity level | INFO, WARN, ERROR |
| Logger name | Emitting component | com.example.orders.PaymentService |
| Message | Human-readable event description | Payment accepted |
| Arguments | Values replacing placeholders | orderId, amount |
| Throwable | Exception, stack trace, and cause | IOException |
| Context fields | Request, trace, tenant, operation | requestId, traceId |
| Timestamp | Time of the event | 2026-11-06T02:30:45Z |
| Source/thread | Origin and execution thread | class, method, thread |

Not every API or backend automatically outputs all fields. JUL stores Throwables in `LogRecord.getThrown()`; the handler/formatter decides how to render them. Backends such as Log4j Core can add timestamp, source location, and thread data depending on configuration. Distinguish **data the code sends to the logger** from **how the backend writes or renders the event**.

### 1.1. Messages Describe Events, Not Method Names

~~~text
Good:
Payment declined for order ORD-42; retryable=false

Good:
Inventory reservation completed for sku=SKU-17 quantity=2

Weak:
Something went wrong

Weak:
Error in processOrder()
~~~

Class/method names are usually already present in logger/source metadata. Messages should state business or operational meaning that a stack trace does not convey on its own.

### 1.2. Messages Need Enough Context to Be Read Standalone

A good message usually includes an action, subject, and outcome:

- Action: create, read, validate, pay, sync.
- Subject: order ID, job ID, resource, or operation.
- Outcome: succeeded, declined, retry, timeout.
- Known reason: quota exceeded, provider unavailable, validation failed.
- Necessary context: request ID or trace ID if not automatically added by the backend.

Do not dump every local variable into logs. Choose only fields that help investigate a specific situation.

## 2. Choose Levels by Operational Meaning

Level names differ across frameworks. JUL uses `SEVERE`, `WARNING`, `INFO`, `CONFIG`, `FINE`, `FINER`, and `FINEST`. SLF4J commonly uses `ERROR`, `WARN`, `INFO`, `DEBUG`, and `TRACE`. Do not map mechanically based solely on name.

| Meaning | SLF4J | Approximate JUL equivalent | Use when |
|---|---|---|---|
| Error causing operation failure | ERROR | SEVERE | Request/job did not complete |
| Anomaly that can still continue | WARN | WARNING | Fallback, retry, handled missing data |
| Significant operational event | INFO | INFO | Order created, job completed |
| Diagnostic investigation detail | DEBUG | FINE | Branch taken, allowed parameters |
| Very fine-grained trace | TRACE | FINER/FINEST | Deep analysis, usually off in production |

### 2.1. Do Not Turn Every Exception into ERROR

An expected input validation error returned as a business result is not necessarily a system error. Log at INFO or WARN per policy, or emit only a metric/audit event if a log adds no value. A provider failure that prevents a payment from completing usually requires ERROR where the failure is handled.

Evaluate levels by **impact and required action**, not by whether code entered a catch block.

### 2.2. Do Not Log the Same Incident at Every Layer

If the DAO logs ERROR, the service logs ERROR, the controller logs ERROR, and then the request filter logs ERROR for the same exception, a single error produces multiple identical stack traces. Pick the layer with sufficient context and final handling responsibility to log the exception once. Lower layers can add context by throwing an exception with a cause or returning a structured error result.

### 2.3. Retries Should Be Logged Intentionally

Do not log ERROR for every normal retry if retries are part of the design. You can log DEBUG for individual attempts, WARN when nearing the limit, and ERROR when the final attempt fails. Include attempt count, deadline, and retryable status to distinguish transient faults from final failures.

## 3. Writing Messages with Parameters

### 3.1. Avoid Eager String Concatenation

~~~java
// Bad: string is built before the logger checks the level.
logger.debug("Loading order " + orderId + " from " + region);

// SLF4J: parameterized message.
logger.debug("Loading order {} from {}", orderId, region);
~~~

Parameterized logging makes messages readable and reduces string creation when the level is disabled. However, **arguments are still evaluated before calling the logger**. If `buildExpensiveDiagnostic()` is CPU-heavy, placeholders do not automatically defer that method.

~~~java
if (logger.isDebugEnabled()) {
    logger.debug("Diagnostic state: {}", buildExpensiveDiagnostic());
}
~~~

### 3.2. Placeholders Differ Across APIs

| API | Placeholder pattern | Example |
|---|---|---|
| SLF4J | `{}` | `log.info("Order {}", id)` |
| Log4j API | `{}` | `log.info("Order {}", id)` |
| JUL | `{0}`, `{1}` | `log.log(Level.INFO, "Order {0}", id)` |
| JUL Supplier | Supplier returning message | `log.fine(() -> buildMessage())` |

JUL uses `MessageFormat`-style formatting, unlike SLF4J. Do not copy `"Order {}"` into JUL and expect the parameter to be substituted properly.

JUL provides Supplier overloads to build messages only when the level is enabled:

~~~java
logger.fine(() -> buildDiagnosticMessage());
~~~

### 3.3. Do Not Call toString() Before a Placeholder

~~~java
// Unnecessary:
logger.info("Order {}", orderId.toString());

// Good:
logger.info("Order {}", orderId);
~~~

The backend handles parameter objects. Calling `toString()` early is usually redundant and can force content creation before the logger knows whether the event will be emitted.

### 3.4. Keep Messages Stable; Put Varying Values in Fields

~~~text
Message: "Payment attempt failed"
Fields:
  orderId=ORD-42
  provider=acme-pay
  attempt=2
  retryable=true
~~~

This structure lets you search for all `Payment attempt failed` events and filter by provider, order, or retry count. Do not embed every ID into the message text, turning every line into a completely different sentence.

## 4. Logging Exceptions While Preserving Diagnostics

An exception has a type, stack trace, cause, and sometimes suppressed exceptions. Pass the **Throwable object** to the logging API so the backend can handle it completely.

### 4.1. SLF4J and Log4j: Pass Throwable Last

~~~java
try {
    paymentGateway.charge(order);
} catch (PaymentException ex) {
    logger.error("Payment failed for order {}", order.getId(), ex);
}
~~~

In SLF4J and Log4j APIs, the Throwable is passed as the final argument. The backend can record type, message, stack trace, and cause chain separately from the main message.

If you only log:

~~~java
logger.error("Payment failed: {}", ex.getMessage());
~~~

the event has no Throwable attached. You lose the stack trace and cause chain, which are often the most critical data for pinpointing where the error originated.

### 4.2. JUL Has Overloads Accepting Throwable

~~~java
try {
    paymentGateway.charge(order);
} catch (PaymentException ex) {
    logger.log(Level.SEVERE,
            "Payment failed for order " + order.getId(), ex);
}
~~~

JUL has `log(Level, String, Throwable)`. The Throwable is placed in the `thrown` field of `LogRecord`, not treated as a regular message parameter.

When both `MessageFormat` parameters and a `Throwable` are needed, you can create a `LogRecord`, call `setParameters` and `setThrown`, and then call `logger.log(record)`. The complete program below demonstrates that approach.

### 4.3. Preserve the Cause When Wrapping Exceptions

~~~java
try {
    remoteClient.send(command);
} catch (IOException cause) {
    throw new PaymentException(
            "Could not submit payment request", cause);
}
~~~

Exception constructors should accept the cause to preserve the original error chain. If a new exception is created with only a message, original details are lost and upper-layer logs cannot trace the network/database failure.

### 4.4. Do Not Log Only getMessage() or Call printStackTrace()

`ex.getMessage()` may be null, too short, non-unique, or lack a stack trace. When diagnostics are needed, pass the Throwable. Never call `printStackTrace()` because it writes directly to stderr, bypassing levels, context, structure, retention, routing, and redaction in the logging pipeline.

### 4.5. Log Once Where Responsibility Lies

Lower layers can add context and rethrow:

~~~java
catch (IOException cause) {
    throw new ReportExportException(
            "Export failed for report " + reportId, cause);
}
~~~

The final request-handling layer can log:

~~~java
logger.error("Report export failed for report {}", reportId, ex);
~~~

Do not log the same Throwable at every layer while continuing to rethrow it upward. If a lower layer can recover, log at an appropriate level or omit the stack trace; if the error is handled and terminates there, log with full context.

## 5. Context Linking Multiple Log Events

Within a request, a single log line alone may not show which other lines it relates to. Context adds shared fields:

- `requestId`: identifies an incoming request to the application.
- `traceId` and `spanId`: correlates logs with distributed traces when tracing is enabled.
- `operation`: business operation name.
- `tenantRef` or `actorRef`: approved identifier, possibly pseudonymized.
- `jobId` or `messageId`: correlates background processing runs.

~~~text
requestId=req-7 traceId=tr-91
  INFO  Request accepted
  DEBUG Loading order ORD-42
  INFO  Payment authorized
  INFO  Response completed status=200
~~~

A stable request ID ties multiple events together. Do not generate a new ID in each method and call all of them `requestId`.

### 5.1. Context Does Not Replace the Message

Context shows which request an event belongs to, yet the message still needs to describe the action. A log event containing only `requestId=req-7` does not answer what the request did. Combine clear messages with structured context fields.

### 5.2. MDC with SLF4J

MDC (Mapped Diagnostic Context) is a key-value map supported by logging frameworks. With the SLF4J API:

~~~java
MDC.put("requestId", requestId);
MDC.put("operation", "create-order");
try {
    orderService.create(command);
} finally {
    MDC.remove("operation");
    MDC.remove("requestId");
}
~~~

The backend layout can include these keys in log events. SLF4J forwards MDC to supporting backends such as Logback or Log4j. If the provider does not support MDC, do not assume values will appear in the output.

### 5.3. ThreadContext with Log4j

Log4j provides a Thread Context Map and Stack. To automatically clean up context when exiting a scope, use `CloseableThreadContext`:

~~~java
try (CloseableThreadContext.Instance ignored =
        CloseableThreadContext.put("requestId", requestId)
                .put("operation", "create-order")) {
    orderService.create(command);
}
~~~

Try-with-resources restores the context when the method finishes, even on exceptions. This prevents stale context from leaking into another request on a thread pool.

### 5.4. Clean Up Context in the Proper Scope

Thread pools reuse threads. If request A sets `requestId` and fails to clear it, request B running on the same worker can inherit A's context by mistake. Use `finally` or an `AutoCloseable` helper so context has a clear lifecycle.

Do not call `MDC.clear()` indiscriminately if the current scope inherits framework-managed context; remove only keys added by the scope itself, or save/restore prior context per application contract.

## 6. Context in Asynchronous Processing and Thread Pools

MDC/ThreadContext is usually bound to a thread. When a request submits work to an executor, context **must not be assumed to propagate automatically to another thread**.

~~~java
Map<String, String> captured = MDC.getCopyOfContextMap();

executor.submit(() -> {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        if (captured == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(captured);
        }
        backgroundService.run();
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
});
~~~

This is a **code snippet using SLF4J MDC**, requiring imports and a configured executor. Saving the previous context before running the task avoids polluting a worker reused from other work. In systems with framework/telemetry context propagation, prefer the supported built-in mechanism rather than writing duplicate wrappers.

Log4j allows snapshotting the current map/stack and initializing context on the worker via `CloseableThreadContext.putAll` and `pushAll`. Close the scope after the task finishes to clean up context.

Do not store entire requests/sessions in ThreadLocal/MDC. Keep only short, stable strings approved for logging.

## 7. Structured Logging: Fields Instead of String Cramming

~~~json
{
  "message": "Order accepted",
  "event": "order.accepted",
  "orderId": "ORD-42",
  "tenantRef": "T-9",
  "requestId": "req-7"
}
~~~

With structured fields, search systems can filter `event=order.accepted` or `orderId=ORD-42` without parsing free-form sentences.

### 7.1. SLF4J 2 Fluent API

SLF4J 2.0 provides a fluent API to attach key-values:

~~~java
logger.atInfo()
        .addKeyValue("event", "order.accepted")
        .addKeyValue("orderId", orderId)
        .addKeyValue("requestId", requestId)
        .log("Order accepted");
~~~

The fluent API requires `slf4j-api 2.0+`. For fields to be emitted as JSON or queryable structures, the backend/layout must be configured to support it. If a layout only prints plain text, do not assume fields automatically turn into JSON.

### 7.2. Keep Field Schemas Consistent

Use the same key names across services: `requestId` must not sometimes be `request_id` and other times `rid`. Clearly define meaning, data type, origin, and null policy. In multi-service systems, schema consistency makes cross-service querying much easier.

Do not put entire objects, large lists, or raw payloads into a single field. Request IDs are useful in log search, yet not always suitable as metric labels.

## 8. Data Protection and Preventing Log Injection

Logs are often retained for a long time and accessible to multiple teams. Treat logging as a controlled data channel.

**Never log directly:**

- Passwords, access tokens, refresh tokens, API keys, private keys.
- Cookies, session secrets, authorization headers.
- Full payment card numbers or payment authentication data.
- Full request/response bodies if they contain personal information.
- Personal identifying data unnecessary for investigation.
- SQL parameters containing secrets or sensitive content.

When actor/customer tracing is needed, use an internal ID or a policy-approved pseudonymous reference. Do not log a string just because it appears inside an exception.

### 8.1. Log Injection via Newlines and Control Characters

Untrusted input can contain newlines, tabs, or control characters that forge multiple log lines or break parsers. Use structured logging/escaping layouts; when plain text must be written, normalize or escape input data per policy.

Parameterized logging helps formatting and performance, yet **does not automatically sanitize malicious data**. Field values can still contain unwanted strings; the output encoder must handle them properly.

### 8.2. Separate Operational Logs and Audit Logs

Operational logs serve debugging/health; audit logs record actions requiring verification. Audits typically need separate schemas, write permissions, retention, and integrity. Do not assume a DEBUG line can substitute for an audit event with business/legal requirements.

### 8.3. Control Access and Retention

Restrict who can read logs, retention duration, exports, and edit/delete permissions. Do not add secrets to MDC assuming the formatter will redact them automatically. It is best **not to put secrets into context in the first place**.

## 9. Distinguishing Logging APIs and Backends

An application can code against a facade API while the backend handles writing files, console, JSON, async appenders, and rotation.

| Component | Current examples | Role |
|---|---|---|
| JDK logging | `java.util.logging` | Built-in JDK API and implementation |
| Facade/API | `SLF4J 2.x` | Common API decoupling code from backend |
| Backend | `Logback`, `Log4j 2 Core` | Filters, formats, and dispatches events |
| Context API | `SLF4J MDC`, `Log4j ThreadContext` | Attaches execution-context data |

### 9.1. Choose a Compatible Provider

For applications using SLF4J, runtime dependencies must include **one compatible provider**. SLF4J 2.x uses provider discovery; the provider must match the API's major/minor version. If no provider is present, logs may not be written as expected. Check startup warnings and the dependency tree.

Do not pull multiple conflicting backends/providers into the same application. Avoid bridge loops causing recursive routing. In library code, avoid forcing consumers onto a specific backend when a facade API suffices.

### 9.2. JUL When External Libraries Are Not Needed

`java.util.logging` fits small examples, applications preferring built-in JDK logging, or libraries avoiding extra dependencies. JUL supports levels, parameterized messages, Suppliers for lazy messages, and attaching Throwables to `LogRecord`.

### 9.3. Output Configuration Is Part of Quality

Code may send the right message/exception/context, yet backend configuration can filter the wrong level, drop stack traces, omit MDC, or write duplicates due to handler/additivity settings. When deploying, inspect actual output in console/files/collectors, not just logger calls.

## 10. Standalone Java Program: Message, Throwable, and Context

The file **`LoggingContextDemo.java`** below uses only the JDK, needing no Maven dependencies. It uses a Handler collecting `LogRecord` instances to demonstrate:

1. A message with multiple JUL parameters `{0}`, `{1}`, `{2}`.
2. Request ID, route, and status passed into the message as context data.
3. An exception placed into `LogRecord.setThrown`, preserving the cause chain.
4. The Handler reading records to print the message and type/cause deterministically.
5. No dependence on timestamps, terminal colors, or environment-specific stack trace formatting.

~~~java
import java.io.IOException;
import java.text.MessageFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LoggingContextDemo {
    static final class CaptureHandler extends Handler {
        private final List<LogRecord> records = new ArrayList<>();

        @Override
        public void publish(LogRecord record) {
            if (isLoggable(record)) {
                records.add(record);
            }
        }

        @Override
        public void flush() {
        }

        @Override
        public void close() {
        }

        List<LogRecord> records() {
            return Collections.unmodifiableList(
                    new ArrayList<>(records));
        }
    }

    static String format(LogRecord record) {
        Object[] parameters = record.getParameters();
        if (parameters == null || parameters.length == 0) {
            return record.getMessage();
        }
        return new MessageFormat(record.getMessage()).format(parameters);
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger("com.example.orders");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);

        CaptureHandler capture = new CaptureHandler();
        capture.setLevel(Level.ALL);
        logger.addHandler(capture);

        logger.log(Level.INFO,
                "Request {0} completed route={1} status={2}",
                new Object[]{"req-7", "/orders", 200});

        try {
            throw new IOException("connection reset");
        } catch (IOException cause) {
            IllegalStateException failure =
                    new IllegalStateException(
                            "Payment provider unavailable", cause);
            LogRecord record = new LogRecord(
                    Level.SEVERE,
                    "Payment attempt failed for order {0}");
            record.setLoggerName(logger.getName());
            record.setSourceClassName(LoggingContextDemo.class.getName());
            record.setSourceMethodName("main");
            record.setParameters(new Object[]{"ORD-42"});
            record.setThrown(failure);
            logger.log(record);
        }

        for (LogRecord record : capture.records()) {
            System.out.println(record.getLevel() + " | " + format(record));
            Throwable thrown = record.getThrown();
            if (thrown != null) {
                System.out.println("Exception: "
                        + thrown.getClass().getSimpleName()
                        + " | cause="
                        + thrown.getCause().getClass().getSimpleName());
            }
        }

        logger.removeHandler(capture);
        capture.close();
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 LoggingContextDemo.java
java LoggingContextDemo
~~~

Verified stdout:

~~~text
INFO | Request req-7 completed route=/orders status=200
SEVERE | Payment attempt failed for order ORD-42
Exception: IllegalStateException | cause=IOException
~~~

**Note:** `CaptureHandler` only prints `LogRecord` components for deterministic stdout. In real applications, JUL handlers/formatters or SLF4J/Log4j backends determine how full stack traces are rendered. The example does not simulate framework MDC; request/route/status are passed explicitly as message parameters.

## 11. Testing Log Events

Do not test only that a method throws no exception. Logs are also testable output.

| What to verify | How to verify |
|---|---|
| Level | INFO/WARNING/SEVERE matches scenario |
| Message template | Clear event name/action |
| Arguments | ID, status, attempt are correct |
| Throwable | LogRecord/LoggingEvent holds exact exception |
| Cause chain | Original exception is preserved |
| Context | requestId/traceId present when needed |
| Cleanup | Context does not leak to next task |
| Privacy | No forbidden tokens/passwords/PII |
| Noise | No unnecessary duplicate stack traces |
| Structured fields | Stable key names and types |

### 11.1. Testing JUL with a Handler

Attach a Handler in a unit test, invoke the method, and inspect received `LogRecord` fields: level, message, parameters, `getThrown()`, logger name. After the test, remove the handler and restore logger level/`useParentHandlers` to avoid affecting other tests.

### 11.2. Testing SLF4J/Logback or Log4j

Use a backend-appropriate test appender/recorder to inspect events; avoid verbatim stack trace comparisons if formatting depends on the JDK. Assert exception type, cause, event fields, and level. For structured logging, parse JSON into objects and assert field types/values rather than merely checking if a string contains a key name.

### 11.3. Testing MDC Cleanup with a Thread Pool

Run two consecutive tasks on the same worker: the first sets `requestId` and finishes; the second sets no context. Assert that the second task's logs do not carry the old `requestId`. This catches context leaks that tests spawning fresh threads often miss.

## 12. Logging Implementation Workflow for a Service

1. Choose the coding API based on runtime and project standards: built-in JUL, or SLF4J 2.x facade to decouple code from backend.
2. Select one compatible backend/provider matching the API and target JDK; verify the dependency tree and startup warnings.
3. Define level policy: which events are INFO, which warnings are WARN, and which failures need ERROR.
4. Establish stable message templates; determine required arguments/fields for investigation.
5. Standardize context keys such as `requestId`, `traceId`, `operation`, `jobId`; specify where they are created, propagated, and cleared.
6. Define exception boundaries: which layer logs stack traces, which layers only wrap and rethrow causes.
7. Choose text or structured JSON layouts, then verify the backend actually outputs Throwables and context.
8. Set data policies: which fields are allowed, which must be omitted/masked, retention, and access control.
9. Write tests for messages, levels, exceptions, context cleanup, and log injection.
10. Measure log volume under realistic workloads; downgrade noisy events or move details to DEBUG/TRACE.

### 12.1. Sample Event Contract

| Field | Type | Required | Meaning |
|---|---|---|---|
| `event` | String | Yes | `payment.attempt.failed` |
| `orderId` | String | If permitted | Order ID |
| `requestId` | String | When part of request | Correlates request |
| `provider` | String | Yes | Provider |
| `attempt` | Integer | Yes | Attempt number |
| `retryable` | Boolean | Yes | Whether retryable |
| `error.type` | String | When exception present | Exception type |
| `traceId` | String | When tracing enabled | Correlates distributed trace |

Do not include `cardNumber`, `authorizationHeader`, or raw payment tokens in the contract. When a field has no value, standardize whether to omit it or represent null; avoid mixing placeholder strings like `unknown`, `n/a`, and empty strings.

## 13. Common Mistakes

**1. Generic messages:** “Error occurred”. Clearly state the operation, object, and outcome.

**2. Concatenating strings before knowing if the level is enabled:** use placeholders or a Supplier.

**3. Using the wrong placeholder:** SLF4J uses `{}`; JUL uses `{0}`.

**4. Logging `exception.getMessage()` instead of Throwable:** loses stack trace/cause.

**5. Calling `printStackTrace()`:** bypasses the logging pipeline.

**6. Wrapping exceptions without passing cause:** loses the root error.

**7. Logging the same exception at every layer:** creates duplicate stack traces.

**8. Logging ERROR for every validation failure:** pollutes operational signals.

**9. Logging WARN for every normal retry:** makes real alerts harder to distinguish.

**10. Setting MDC without removing it:** context leaks across thread pools.

**11. Assuming MDC propagates automatically to executors:** capture/restore or use supported context propagation.

**12. Storing entire requests in ThreadLocal:** increases memory and data-leak risks.

**13. Inconsistent field names:** standardize the schema.

**14. Building JSON via string concatenation:** use structured logging and a proper layout.

**15. Believing parameterized logging stops log injection:** escaping/sanitization per output format is still required.

**16. Logging passwords/tokens/secret headers:** omit or pseudonymize before logging.

**17. Logging entire exception messages unchecked:** they may contain sensitive data.

**18. Logging and swallowing exceptions:** caller thinks the operation succeeded; return an error or handle explicitly.

**19. Not verifying provider/backend with SLF4J:** API compiles, yet logs go nowhere.

**20. Pulling multiple providers onto the classpath:** can cause conflicts or misrouting.

**21. Checking only the console:** production appenders may format/filter differently.

**22. Logging every iteration of large loops:** increases cost, volume, and hides signal.

**23. Using unbounded request IDs as metric labels:** log search and metric cardinality have different requirements.

## 14. Pre-Production Checklist

1. Do messages describe specific events and outcomes?
2. Do levels match operational impact?
3. Are varying values passed as parameters/fields?
4. Are exceptions attached as Throwables with causes preserved?
5. Is the same stack trace logged across multiple layers?
6. Are `requestId`/`traceId` consistent across related events?
7. Is MDC/ThreadContext cleaned up on all success/error paths?
8. Do async tasks have context propagation and cleanup?
9. Are prohibited passwords, tokens, cookies, and personal data excluded?
10. Is untrusted text escaped/sanitized to prevent log injection?
11. Do field names/types follow a stable schema?
12. Does the backend actually output exceptions and context fields?
13. Are level filters, rotation, retention, and access permissions appropriate?
14. Are there tests for events, exceptions, context cleanup, and sensitive data?
15. Do logs provide sufficient diagnostic value without unnecessary noise?

## 15. Self-Study Exercises

1. What questions should a good log message answer?
2. Why should you not log merely a method name as the message?
3. When should INFO, WARN, and ERROR be used?
4. Why is an expected validation error not necessarily an ERROR?
5. How do SLF4J placeholders differ from JUL placeholders?
6. Does parameterized logging defer evaluating all arguments?
7. Why pass a Throwable instead of `exception.getMessage()`?
8. Where does JUL store the Throwable in `LogRecord`?
9. Why should `printStackTrace()` not be called in applications?
10. When wrapping a new exception, why must the cause be passed?
11. What problem arises when logging the same exception in DAO, service, and controller?
12. What is MDC used for?
13. Why must context be removed when a thread pool reuses workers?
14. Does context automatically propagate to executor tasks?
15. Which auto-closing scope can Log4j `ThreadContext` use?
16. How does structured logging differ from cramming key-values into one string?
17. Which version is required for SLF4J's fluent key-value API?
18. Why does parameterized logging not prevent log injection by itself?
19. Which data should never be logged?
20. Why do operational logs not replace audit logs?
21. Which fields of `LogRecord` should be tested?
22. What problem can occur if an application lacks an SLF4J provider?
23. Why should conflicting providers not be added?
24. When should an exception be logged once at a boundary layer?

**Suggested Answers:** (1) What happened, why, and which request/task it belongs to. (2) Does not describe business outcome. (3) By impact and ability to continue. (4) Because it is a normal business outcome. (5) SLF4J uses `{}`, JUL uses `{0}` per MessageFormat. (6) No, argument expressions are still evaluated upfront; Supplier/guard can defer. (7) Preserves stack trace/cause. (8) `LogRecord.getThrown()`. (9) It bypasses the pipeline. (10) Preserves the causal chain. (11) Duplicate noise. (12) Correlates logs using key-values per execution context. (13) Prevents leaking old context. (14) Do not assume so. (15) `CloseableThreadContext`. (16) Fields can be queried/filtered independently. (17) SLF4J 2.0+. (18) Input values can still contain newlines/malicious characters. (19) Credentials, tokens, cookies, unnecessary PII. (20) Audits have distinct integrity/retention requirements. (21) Level, message, params, thrown, logger/source. (22) Logs may fall back to NOP/no output or warnings. (23) Ambiguous conflict/routing. (24) At the final handling point that has full context and owns the response.

## Summary

A good log event combines **an event-describing message**, **a Throwable preserving stack trace/cause**, and **context fields linking the request/task**. Use placeholders matching the API, pick levels by impact, log exceptions at the responsible handling layer, and clear MDC/ThreadContext after every scope. When crossing to thread pools, propagate context deliberately. Use structured fields when queryability is needed, protect sensitive data, and test logs as part of application output. JUL is built into the JDK; SLF4J 2.x, Logback, and Log4j 2.x are current options requiring proper backend/provider configuration.

### Current Official Documentation

- [Oracle Java SE 26 — java.util.logging.Logger](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html)
- [Oracle Java SE 26 — LogRecord](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html)
- [SLF4J 2.x Manual](https://www.slf4j.org/manual.html)
- [SLF4J FAQ — Provider and Fluent API](https://www.slf4j.org/faq.html)
- [Apache Log4j 2 — API and best practices](https://logging.apache.org/log4j/2.x/manual/api.html)
- [Apache Log4j 2 — Thread Context](https://logging.apache.org/log4j/2.x/manual/thread-context.html)
- [Apache Log4j 2 — Structured Messages](https://logging.apache.org/log4j/2.x/manual/messages.html)
- [Logback — Current Manual](https://logback.qos.ch/manual/)