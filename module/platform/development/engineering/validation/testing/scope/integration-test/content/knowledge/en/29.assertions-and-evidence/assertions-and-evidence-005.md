# Collecting Application Logs, Container Logs, and Correlation IDs

## Learning Objectives

An integration test sends `POST /api/orders` and expects `201 Created`. In CI, the test intermittently returns `503`, showing only one line: "expected 201 but was 503". Spring Boot logs say "Upstream timeout"; PostgreSQL Testcontainers has a rolled-back transaction; Kafka broker still holds messages from a previous attempt. With no way to tie these lines together, the team spends hours guessing whether the fault lies in the API, database, broker, or another test's fixture.

The lesson **Collecting Application Logs, Container Logs, and Correlation IDs** belongs to the **Assertions and Evidence** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module's scope is designing **integration tests** that verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

The focus here is not adding another `logger.info(...)` statement for appearances, but **designing an evidence stream**: emitting structured traces, propagating correlation IDs across boundaries, collecting logs from the right sources, checking assertions on state/contracts, attaching diagnostics on failure, protecting sensitive data, and cleaning up collection resources after tests.

After this lesson, you will be able to:

1. Distinguish **application logs**, **container logs**, **request journals**, **traces**, **metrics**, **database state**, and **assertion evidence**; know what each source proves.
2. Design `correlationId`/`requestId`, `traceId`/`spanId`, and `jobId`/`eventId` with clear scopes and formats without mixing identities across systems.
3. Generate or normalize correlation IDs at the API boundary, and safely attach them to responses and MDC.
4. Propagate context across outbound HTTP, `@Async`/executors, and Kafka listeners; clear/restore MDC in `finally` to prevent leaks across requests.
5. Capture Spring Boot logs using `OutputCaptureExtension` or Logback test appenders; capture PostgreSQL/Kafka/MinIO logs from Testcontainers with proper lifecycle handling.
6. Use WireMock request journals and SQL/job state as cross-check evidence instead of relying on fragile raw log text.
7. Build a failure timeline from multiple sources via correlation IDs even when process clocks skew.
8. Write tests for both success and failure, bound sizes, redact secrets/PII, and store CI artifacts only when needed.
9. Avoid flaky tests caused by global appenders, async logging, container startup, background messages, test parallelism, or thread reuse.
10. Create a checklist ensuring CI regressions supply actionable diagnostics without equating "logged success" to business correctness.

## 1. Assertions and Evidence Are Not the Same Thing

An **assertion** answers: does observed behavior satisfy the contract? **Evidence** helps explain why when an assertion fails.

| Source | Can verify | Does not prove on its own |
| --- | --- | --- |
| HTTP response | Status, headers, response body, API error code | Database committed, consumer finished processing |
| PostgreSQL row/query | Data state readable under transaction rules | Kafka received event or HTTP client closed stream cleanly |
| Application log | Code path, exception, attempt, correlation context | Whether the transaction ultimately committed |
| Testcontainers log | PostgreSQL/Kafka/MinIO startup, server errors, warnings | Application JVM logs (unless forwarded separately) |
| WireMock request journal | Real HTTP request reached mock server, headers/body | Business transaction in app committed |
| Kafka consumer observation | Event observed by broker/consumer at offset/group | Consumer side effect committed exactly once |
| Distributed trace | Spans/dependencies/timeline per instrumentation | Business correctness without checking DB/output |
| Metrics | Error counts, duration, queue/connection saturation | Root cause of an individual business event |
| JUnit failure + attachments | Test case, fixture, observed/expected, log snippets | That every log in the system belongs to this test |

**Principle:** Tests must still assert **authoritative state** such as HTTP contracts, committed DB rows, output bytes, or logical event IDs. Logs are **diagnostic evidence** and occasionally a contract of their own (audit/security logging), but a "success" log line must never replace verifying a DB commit.

### Insufficient vs. Sufficient Example

~~~java
// Insufficient evidence: request errors out without showing
// where it failed or which event was sent.
assertThat(response.statusCode()).isEqualTo(201);

// Better: on failure, report includes test-run ID, correlationId,
// HTTP status + sanitized body, jobId, DB state,
// downstream request journal, and container log excerpt.
assertThat(response.statusCode())
    .as("run=%s correlation=%s operation=%s",
        runId, correlationId, operationId)
    .isEqualTo(201);
~~~

Never put raw credentials, JWTs, full customer payloads, or full URLs with secret tokens inside `as(...)`; if failure reports are stored as CI artifacts, they may have broader access than runtime production logs.

## 2. Evidence Layers of an Integration Test

This lesson uses an **Order Placement Service** example:

1. Client sends `POST /api/orders` with `X-Correlation-ID` and `Idempotency-Key`.
2. Spring MVC authenticates, opens a PostgreSQL transaction, and saves the order and outbox.
3. Service calls an HTTP Inventory Provider to check stock, or receives an external callback.
4. Outbox relay publishes Kafka `OrderPlaced` after commit.
5. Consumer updates projection/index and sends notifications; a worker may run asynchronously.
6. Test verifies HTTP, DB rows, Kafka/projection, and cleanup.

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant A as Spring Boot API
    participant D as PostgreSQL Testcontainer
    participant H as Inventory HTTP Mock
    participant K as Kafka Testcontainer
    participant C as Order Projection Consumer
    T->>A: POST /orders X-Correlation-ID=cid-...
    A->>D: INSERT order + outbox transaction
    A->>H: GET /inventory X-Correlation-ID=cid-...
    H-->>A: 200 / 503
    A->>D: COMMIT or ROLLBACK
    A-->>T: HTTP result + correlation header
    A->>K: Publish event with correlation header
    K-->>C: Deliver event
    C->>D: Update projection
    T->>D: Await committed projection by operationId
    Note over T,K: On failure: snapshot app/container logs and request journal
~~~

**Important:** The diagram shows a use case involving HTTP, database, and messaging. The exact ordering of Inventory calls/transactions and outbox relay timing depends on the real architecture; keeping a DB transaction open across slow partner HTTP calls is discouraged unless necessary. Assertions must reflect your project's actual transactions/flows rather than extrapolating from an illustrative diagram.

### Two Kinds of Identifiers

- **Business identifiers:** `orderId`, `operationId`, `eventId`/`jobId` — tied to durable data, serving idempotency and state queries.
- **Observability identifiers:** `correlationId`, `traceId`, `spanId`, `testRunId` — tied to execution chains/diagnostics; may not persist across retries depending on design.

Keep **both**; never use a correlation ID as a business unique key, nor use raw user IDs/PII as correlation IDs.

## 3. Goals of a Failure Evidence Package

A minimal failure package should answer:

| Question | Field/evidence |
| --- | --- |
| Which test ran, and when? | Test class/method, run ID, commit revision |
| Which request? | `correlationId`, operation ID, sanitized HTTP method/path |
| Where did expected differ from actual? | HTTP status, DB state, event/output invariant |
| Which steps did the app take? | Application log entries by correlation/operation ID |
| Which dependency had an issue? | Container logs, WireMock journal, broker/database error |
| Did it fail before or after commit? | DB row/outbox state, transaction trace/event stage |
| Was there a retry/redelivery? | Attempt count, event ID, retry reason, consumer state |
| Did all work finish? | Worker future/probe, Kafka projection, active transactions |
| Any cross-test contamination? | Per-test namespaces, distinct IDs, timestamps |
| Was any sensitive data captured? | Redaction/allowlist fields and retention policy |

A huge log file lacking correlation IDs can provide less insight than ten well-scoped lines. Collecting "as much as possible" adds noise and data-leak risk; evidence design must prioritize **right source, right ID, right time window, and right access boundary**.

## 4. Identifier Model: correlationId, traceId, spanId, requestId

| Identifier | Scope | Where generated | How propagated |
| --- | --- | --- | --- |
| `correlationId` | One logical request/related business chain | API gateway or ingress service | HTTP header, MDC, event header |
| `requestId` | One HTTP hop/attempt | Current server/gateway | Response header/log; may differ per retry |
| `traceId` | One distributed trace per instrumentation | Tracing SDK/instrumentation | W3C `traceparent` or context headers |
| `spanId` | One operation/span within a trace | Tracing instrumentation | Hop span context |
| `operationId` | One business command, usually durable across retries | Business/application layer | DB unique key, event payload/headers |
| `eventId` | One logical message/event | Producer/outbox | Kafka record headers/payload |
| `jobId` | One durable background task | Job store | DB, scheduler, retry logs |
| `testRunId` | One CI/test suite run | Test harness | Fixture prefix, report metadata |

A system may reuse trace ID as correlation ID when tracing is the standard source, but **never assume the two are always identical**. `traceparent` has strict structure/version/validation rules; never treat an arbitrary UUID as a valid W3C trace ID.

### Example Linked Log

~~~json
{
  "timestamp": "2026-12-12T08:15:21.320Z",
  "level": "WARN",
  "service": "order-api",
  "event": "inventory.lookup.failed",
  "correlationId": "9f2d1e6a-0c98-4545-a204-73b51caba9d4",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "operationId": "sample-op-001",
  "dependency": "inventory-service",
  "errorCode": "UPSTREAM_TIMEOUT",
  "attempt": 2
}
~~~

This is an **illustrative JSON log**, not a payload generated out-of-the-box by Testcontainers. Logs must not contain JWTs, credit cards, access keys, or response bodies with customer data. When logging `operationId`/`orderId`, evaluate whether they are sensitive or reversible to a user identity.

## 5. Rules for Designing Correlation IDs at the API Boundary

An HTTP client may send:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
X-Correlation-ID: 9f2d1e6a-0c98-4545-a204-73b51caba9d4
Content-Type: application/json
Idempotency-Key: order-cmd-abc123

{"sku":"SKU-42","quantity":1}
~~~

The application should:

1. Accept IDs from **trusted sources per policy**; for public clients, validate format/length before echoing or logging.
2. If missing/invalid, generate a sufficiently random ID such as a UUID; never trust unbounded input values.
3. Bind the ID to request scope (MDC and/or tracing context).
4. Echo a normalized correlation header in responses, including error paths.
5. Forward the ID on downstream HTTP/messaging calls if policy allows.
6. Clear/restore MDC when the request scope finishes.
7. Avoid logging raw unvalidated headers directly, since control characters enable **log injection**.
8. Never use correlation IDs as authentication/authorization evidence; callers may supply them freely.

**Format design:** UUIDs are easy to parse and bounded in length. An organization may choose ULIDs or specific ASCII tokens; tests must follow the declared contract rather than forcing UUIDs if the real system supports another format.

## 6. Spring `OncePerRequestFilter`: Binding Correlation and Cleaning Up MDC

In Spring Boot 3.x/Java 17+, an illustrative filter:

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class CorrelationIdFilter
        extends OncePerRequestFilter {

    public static final String HEADER = "X-Correlation-ID";
    public static final String MDC_KEY = "correlationId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String id = normalize(
            request.getHeader(HEADER));

        String previous = MDC.get(MDC_KEY);
        MDC.put(MDC_KEY, id);
        response.setHeader(HEADER, id);

        try {
            chain.doFilter(request, response);
        } finally {
            // Servlet containers reuse threads:
            // never leak request A's context to request B.
            if (previous == null) {
                MDC.remove(MDC_KEY);
            } else {
                MDC.put(MDC_KEY, previous);
            }
        }
    }

    private static String normalize(String input) {
        if (input == null || input.length() > 36) {
            return UUID.randomUUID().toString();
        }
        try {
            return UUID.fromString(input).toString();
        } catch (IllegalArgumentException invalid) {
            return UUID.randomUUID().toString();
        }
    }
}
~~~

**What is worth testing:**

- Missing header or log-breaking string → service generates a new ID.
- Valid ID is normalized and echoed.
- Error responses generated inside the filter chain still receive the header, unless the error occurred **before the filter** or the response was already committed externally.
- MDC is restored after both success **and** thrown exceptions.
- Two requests reusing the same worker thread cannot inherit an old correlation ID.
- `OncePerRequestFilter` has special defaults for async/error dispatches; never assume MDC automatically propagates to async workers just because the filter ran on the servlet thread.

In apps with dedicated tracing or gateways, the filter must coordinate with existing standards rather than creating conflicting headers or overwriting OpenTelemetry trace context.

### Why Not Put Raw Headers Straight into MDC?

Unvalidated `MDC.put("correlationId", request.getHeader(...))` can inject newlines, escape sequences, oversized strings, or user-controlled PII into logs. In structured JSON logs, encoders may escape characters, yet that **does not replace** bounded validation and logging policies.

## 7. Structured Application Logs by Event and Stage

Logging merely:

~~~java
log.info("Order processed");
~~~

cannot locate a request across 500 parallel tests. An event log should include at least:

- Stable **event name**, e.g., `order.create.started`, `inventory.lookup.failed`, `outbox.publish.succeeded`.
- Correlation ID/tracing context, `operationId`, or `jobId`.
- Workflow stage/attempt/status/errorCode.
- Source service/component, severity, timestamp.
- Properly sanitized/authorized resource IDs.
- Concise message and **classified** exception, without raw sensitive payloads.

SLF4J example:

~~~java
log.info(
    "event=order.create.started operationId={} skuHash={}",
    operationId,
    safeSkuHash);

try {
    inventoryClient.reserve(operationId, sku);
    log.info(
        "event=inventory.reserve.succeeded operationId={}",
        operationId);
} catch (UpstreamTimeoutException timeout) {
    log.warn(
        "event=inventory.reserve.failed "
        + "operationId={} errorCode={} attempt={}",
        operationId,
        "UPSTREAM_TIMEOUT",
        attempt);
    throw timeout;
}
~~~

If your JSON encoder supports structured fields/key-value pairs or OpenTelemetry logging, prefer schema-backed formats over parsing message text. `MDC` only holds context values like `correlationId`; **it does not configure log layouts or JSON encoders on its own**.

### Log Events Must Reflect Reality

Never log "Order committed" **before the transaction commits**. Log "attempted" or "prepared" inside the transaction, and emit success after commit/outbox confirmation when business-accurate. An `INFO success` line does not prove an external side effect was confirmed downstream.

## 8. Logging Exceptions: Stable Error Codes Beat Messages

Stack traces may be necessary for unusual failures, yet rigid tests should not assert entire stack traces or thread names:

~~~java
// Brittle across framework/SDK refactors.
assertThat(logText)
    .contains("java.net.SocketTimeoutException: Read timed out");
~~~

You can verify classifications and events:

~~~java
assertThat(events)
    .anySatisfy(event -> {
        assertThat(event.name())
            .isEqualTo("inventory.lookup.failed");
        assertThat(event.errorCode())
            .isEqualTo("UPSTREAM_TIMEOUT");
        assertThat(event.correlationId())
            .isEqualTo(correlationId);
    });
~~~

`events` here should be an application **test event probe/structured log capture** with matching types, not a built-in API. Use this assertion style only to test **logging contracts/diagnostics**; to prove error semantics, still assert HTTP responses, retry counts, DB state, and resource cleanup.

### Choosing the Right Level

| Situation | Suggested level | Content |
| --- | --- | --- |
| Notable business transition | INFO | event, ID, stage |
| Transient dependency failure with recovery | WARN | errorCode, attempt, target |
| Unhandled exception/systemic failure | ERROR | sanitized context, exception object |
| High-frequency repetitive details | DEBUG/TRACE | Enabled under control; never log secrets |
| Security/audit event | Audit channel/structured event | Verified actor/tenant, separate policy and retention |

Avoid logging the same exception at every layer and producing 10 stack traces for one failure; log primarily at the boundary owning the retry/failure decision while preserving correlation context for traceability.

## 9. Propagating Correlation IDs Across Outbound HTTP

If a service calls the Inventory API, outbound requests must carry the correlation ID **per inter-service contract**. Illustrative Spring `RestClient` interceptor:

~~~java
import java.io.IOException;

import org.slf4j.MDC;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor correlationInterceptor =
    new ClientHttpRequestInterceptor() {
        @Override
        public ClientHttpResponse intercept(
                HttpRequest request,
                byte[] body,
                ClientHttpRequestExecution execution)
                throws IOException {

            String id = MDC.get("correlationId");
            if (id != null) {
                request.getHeaders().set(
                    "X-Correlation-ID", id);
            }

            return execution.execute(request, body);
        }
    };

RestClient client = RestClient.builder()
    .baseUrl("http://inventory-test")
    .requestInterceptor(correlationInterceptor)
    .build();
~~~

**Crucial distinction:** MDC context lives only on the current thread; if the outbound call runs in an `@Async` worker without propagating context, the interceptor sees nothing. Also never forward untrusted user-supplied correlation IDs externally before validation.

### Testing with WireMock Request Journal

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

partner.stubFor(get(urlEqualTo("/inventory/SKU-42"))
    .willReturn(okJson(
        "{\"available\":true}")));

callOrderApiWithCorrelation(correlationId);

partner.verify(
    getRequestedFor(urlEqualTo("/inventory/SKU-42"))
        .withHeader("X-Correlation-ID",
            equalTo(correlationId)));
~~~

This is **evidence outbound HTTP reached the mock partner** with the right header. It is not proof the database committed, nor does it prove the real upstream logs the ID. For end-to-end confidence, add downstream service contract integration tests verifying header reception/logging or trace instrumentation in staging.

## 10. MDC Is ThreadLocal-Like Context: Prevent Leaks Across Thread Reuse

Standard MDC attaches to the current thread's execution context, while servlet containers, executors, and Kafka listeners **reuse threads**. Without `remove/restore` in `finally`, request A can taint request B's logs with the same `correlationId`.

~~~java
String previous = MDC.get("correlationId");
MDC.put("correlationId", currentId);
try {
    handleBusinessOperation();
} finally {
    if (previous == null) {
        MDC.remove("correlationId");
    } else {
        MDC.put("correlationId", previous);
    }
}
~~~

If replacing the **entire** MDC context, snapshot `MDC.getCopyOfContextMap()` and restore the full map via `MDC.setContextMap(...)`/`MDC.clear()`. Never blindly call `MDC.clear()` inside a nested method when an outer scope owns trace/job/tenant fields.

### Using `MDCCloseable` for Narrow Scopes

~~~java
try (MDC.MDCCloseable ignored =
        MDC.putCloseable("correlationId", id)) {
    log.info("event=job.started");
}
~~~

`MDCCloseable.close()` removes the key bound by the API, yet in nested scopes with a previous value you still need to **restore the previous value** per design. The short `try-with-resources` form does not automatically restore an earlier value if the outer context already held that key.

## 11. Correlation IDs and OpenTelemetry Tracing Must Cooperate

Systems using Micrometer Tracing/OpenTelemetry may already populate `traceId`/`spanId` in logs and propagate W3C `traceparent` across HTTP spans. The app's `X-Correlation-ID` header is a **separate channel** linking business/test flows.

- Never fabricate a trace ID with `UUID.randomUUID()` and claim it obeys W3C Trace Context.
- Never overwrite `traceparent` when the tracing SDK manages it.
- Never assume one correlation ID equals one trace: retries or async events may open new traces while keeping the same `operationId`.
- In messaging, instrumentation can propagate trace context; `eventId`/`operationId` persist across redeliveries while trace spans may be new.
- If trace sampling drops spans, application logs with correlation IDs and business IDs remain valuable.
- Never use trace IDs/correlation IDs to authorize access to sensitive data.
- Prefer trace links over parent-child spans when processing Kafka events asynchronously long after the initial request.

Tests should assert **IDs are preserved/changed per contract**, not hardcode a system-wide `traceId`. If the tracing SDK is disabled in the test profile, do not claim trace propagation is verified simply because the correlation header appeared.

## 12. Which Log Assertions Have Value?

Three categories:

1. **Observability contract correctness:** request echoes valid correlation header, outbound propagation, job logs carry IDs, security logs omit credentials.
2. **Failure diagnostics:** collect logs/diagnostics automatically, without **necessarily** asserting every line appears on the happy path.
3. **Real business contracts:** HTTP responses, committed database rows, Kafka/event IDs, file/output bytes — always assert directly against authoritative sources.

| Test case | Right assertion | Avoid |
| --- | --- | --- |
| Valid header | Response echoes normalized ID, log event carries same ID | Asserting every single line contains the ID |
| Malicious header | ID replaced, raw injected value never logged | Echoing raw header |
| Outbound HTTP | WireMock verifies correlation header | Grepping app log for "sending request" alone |
| Async job | Job ID/correlation ID tied to completion | Assuming MDC auto-propagates |
| Kafka event | Event header + consumer state right | Relying on "received event" log |
| PostgreSQL rollback | DB row/outbox did not commit | "rollback" log as sole evidence |
| Resource cleanup | Pools/brokers/tasks settled | "cleanup done" log while workers still run |
| Security | No tokens/passwords in evidence package | Printing full bodies to debug |
| Failure report | Bounded snippets tied to the failing test | Dumping logs from all tests |

**Keep in mind:** Log message text can change during harmless refactors; if a log event is published as an ops/SIEM contract, use stable schema/field names and test specific fields. Do not accidentally turn debug-only log lines into public interfaces.

## 13. `OutputCaptureExtension`: Capturing Application Logs in Spring Boot Tests

Spring Boot Test provides `OutputCaptureExtension` to capture output written to `System.out`/`System.err` and logging systems writing to console within the captured scope. Suitable for short tests verifying a log event in the **same JVM**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class CorrelationLoggingTest {

    @Test
    void loggedErrorContainsStableCorrelationFields(
            CapturedOutput output) {

        serviceCallThatLogsFailure();

        assertThat(output.getOut())
            .contains("event=inventory.lookup.failed")
            .contains("UPSTREAM_TIMEOUT");
    }
}
~~~

`serviceCallThatLogsFailure()` is an app/test fixture method to implement, not a Spring API. If logging happens on a background thread, the test must **wait for the worker to finish and emit logs** before reading output.

### Scope of `OutputCaptureExtension`

- It captures output from the **test-running JVM/process**, not PostgreSQL/Kafka container logs.
- Logs must actually go to the target intercepted by the extension (e.g., console appender); file/remote-only appenders may not be captured.
- Logs emitted before capture starts or after the callback ends fall outside the window.
- Process-wide capture may include logs from parallel tests; **filter by `correlationId`/test case**, though avoiding parallel execution on global output-capture tests is still safer.
- With async logging appenders, writers may flush late; use contract-appropriate synchronization/flushing rather than blind `Thread.sleep`.
- Never assert exact full output string/line ordering when timestamps, thread names, or stack traces vary.

### Technique to Reduce Brittleness

~~~java
String all = output.getAll();

assertThat(all)
    .contains("event=inventory.lookup.failed")
    .contains("correlationId=" + correlationId);
~~~

If the app uses **JSON logging**, parse the relevant log records and check fields rather than substring matching. `CapturedOutput.getOut()`/`getErr()`/`getAll()` distinguish output streams, but do not perform structured parsing or redaction for you.

## 14. Logback `ListAppender`: Inspecting Events on a Specific Logger

When using Logback, a `ListAppender<ILoggingEvent>` can be temporarily attached to a target logger to observe events **before text encoding**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.slf4j.LoggerFactory;

@Test
void serviceLogsFailureWithCorrelationContext() {
    Logger logger = (Logger) LoggerFactory
        .getLogger(InventoryClient.class);

    ListAppender<ILoggingEvent> appender =
        new ListAppender<>();
    appender.start();
    logger.addAppender(appender);

    try {
        callInventoryUnderFailure(correlationId);

        assertThat(appender.list)
            .anySatisfy(event -> {
                assertThat(
                    event.getFormattedMessage())
                    .contains("inventory.lookup.failed");
                assertThat(
                    event.getMDCPropertyMap())
                    .containsEntry(
                        "correlationId", correlationId);
            });

    } finally {
        logger.detachAppender(appender);
        appender.stop();
    }
}
~~~

`InventoryClient`/`callInventoryUnderFailure` belong to the real module. **Guard appender cleanup in `finally`**, or the previous test's listener continues capturing subsequent tests' logs, leaking memory and cross-contaminating assertions.

### Parallel/Async Warning

`ListAppender.list` is typically an `ArrayList` not designed for concurrent unsynchronized writers; reading it while multiple threads log can race or lose/corrupt events. Attaching an appender to a shared logger mutates **JVM global state**.

Safer alternatives:

- Disable parallelism for logging-contract tests with global appenders, or isolate context/logger names in fixtures.
- Build a thread-safe test appender storing **immutable copies** of event fields in a bounded queue keyed by correlation ID rather than retaining mutable `ILoggingEvent`s forever.
- Wait for service/worker completion before snapshotting appender events.
- Never allow test appenders into production configuration.
- For strict concurrency checks, use an independent structured event collector/test sink instead of reading raw `ListAppender` across threads.

**Which tool to pick?** `OutputCaptureExtension` suits console log text; `ListAppender` suits Logback-specific MDC/levels/throwables; event probes or OpenTelemetry test exporters fit complex context propagation. Do not pick one simply because `contains` is short to type.

## 15. MDC Evidence Cannot Be Checked Only on the Test Thread

For instance, the test thread sets MDC:

~~~java
MDC.put("correlationId", "test-abc");
try {
    asyncWorker.process(jobId);
} finally {
    MDC.remove("correlationId");
}
~~~

This **does not guarantee** loggers running on an executor worker thread see `test-abc`. You must verify the ID propagates via task decorators/instrumentation or is stored with job/event data.

### Propagating MDC with `TaskDecorator`

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

final class MdcCopyingTaskDecorator
        implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable delegate) {
        // Snapshot at submission time,
        // while request MDC is still active.
        Map<String, String> captured =
            MDC.getCopyOfContextMap();

        return () -> {
            // Executor threads may already hold their own context.
            Map<String, String> previous =
                MDC.getCopyOfContextMap();

            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                delegate.run();

            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
~~~

Wiring:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncObservabilityConfig {

    @Bean("orderExecutor")
    ThreadPoolTaskExecutor orderExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("order-worker-");
        executor.setTaskDecorator(
            new MdcCopyingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

With `@Async("orderExecutor")`, the task decorator copies MDC context into tasks picked up by the executor. **Limitation:** Copying MDC **does not equal** copying Spring `SecurityContext`, Reactor `Context`, or OpenTelemetry tracing context; if those are used, configure the proper propagators (e.g., Micrometer Context Propagation in supported Spring setups). Never use `InheritableThreadLocal` to "fix" thread pools because worker threads are reused.

### Testing Cross-Request Contamination

1. Request A passes correlation ID A and triggers async job A.
2. Request B passes correlation ID B and triggers async job B on the **same executor**.
3. Collect worker logs/events by `jobId`/`operationId`.
4. Assert job A has A and job B has B.
5. A submission without MDC must not inherit leftover A/B from an earlier worker run.
6. Wait for all futures to complete; never shut down the shared Spring executor in `@AfterEach`.

A test observing only the HTTP controller logger **misses** MDC leaks across worker threads.

## 16. Spring `@Async`, `CompletableFuture`, and Errors Missing from Request Logs

When an HTTP API returns `202 Accepted`, a worker can throw an exception after the response ends. Controller `@RestControllerAdvice` cannot catch exceptions thrown later on an `@Async` thread.

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ExportAsyncWorker {
    private final ExportProcessor processor;

    ExportAsyncWorker(ExportProcessor processor) {
        this.processor = processor;
    }

    @Async("orderExecutor")
    public CompletableFuture<Void> run(UUID jobId) {
        processor.process(jobId);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

In tests:

~~~java
CompletableFuture<Void> future =
    exportAsyncWorker.run(jobId);

future.get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobRepository.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

If the worker fails, the `Future` completes exceptionally and the test should fail reporting **jobId, correlationId, attempt, DB status**—not merely wait for an `ERROR` log line. With `@Async void`, exceptions route to `AsyncUncaughtExceptionHandler`—establish a policy saving terminal job state and emitting structured log events, since logs never substitute for business outcomes.

### Do Not Rely on Log Lines to Decide Whether a Future Finished

A worker may log "started" before committing, log "completed" just before a cleanup error, or an async appender may emit logs late. Better evidence is **Future terminal + committed DB status/outbox state**. Logs diagnose which step failed, not replace transaction completion signals.

## 17. Collecting Testcontainers Logs: Application Logs Differ from Container Logs

`PostgreSQLContainer<?> postgres` runs PostgreSQL server inside a Docker container. `postgres.getLogs()` returns logs the **Docker container** wrote to stdout/stderr; it does **not** include logs from the Spring Boot Java process running outside the container.

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgresEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void canCollectContainerDiagnostics() {
        // Call only after the container has started.
        String serverLogs = postgres.getLogs();

        assertThat(serverLogs).isNotNull();

        // Do not assert the full log contains a fixed
        // image-version-specific startup message.
    }
}
~~~

**Value:** Docker logs show startup/recovery, authentication failures, connection resets, database errors, Kafka broker startup/rebalances, or MinIO request errors depending on server config. Yet a PostgreSQL query does not automatically leave a log entry: most servers **do not log every successful SQL statement** by default. Never assume a transaction rollback always logs a line containing `orderId`.

### Streaming Container Logs While Tests Run

Testcontainers can attach a log consumer:

~~~java
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.output.Slf4jLogConsumer;

var logger = LoggerFactory.getLogger(
    "testcontainers.postgres");

postgres.followOutput(
    new Slf4jLogConsumer(logger)
        .withPrefix("postgres-it"));
~~~

**Lifecycle notes:** Attaching a consumer after startup may miss early startup logs; to capture startup failures, call `getLogs()` or attach the consumer at the proper lifecycle stage. Never attach a new consumer on **every** test method against a shared container: that leaks duplicate listeners and floods logs. Manage consumers with the container/harness lifecycle, and never forward raw server secrets into CI stdout.

### Do Not Use "Non-Empty Log Output" as Proof the DB Works

A PostgreSQL container can produce startup logs even while rejecting connections. **Readiness** requires Testcontainers wait strategies/JDBC connectivity, and integration behavior requires real queries. Logs only assist in explaining failures.

## 18. Choosing When and How Much Container Log to Capture

Two strategies:

- **On-failure snapshot:** after a test fails, call `container.getLogs()` once for a bounded tail, alongside container identity/image and failure window.
- **Continuous collection:** stream via `followOutput` into a **bounded ring buffer** per container/test run, emitting only lines near the failure.

| Aspect | Snapshot on failure | Continuous ring buffer |
| --- | --- | --- |
| Startup logs | Available if Docker still retains them | Depends on when attached |
| Runtime cost | Lower on happy path | Continuous overhead |
| Log interleaving | Per container | Can select frames/metadata |
| Memory | Needs truncation/limits before reporting | Bounded by ring buffer |
| Early container stop | May lose access to logs | Buffer survives if already collected |
| Parallel tests | Logs from multiple tests on same container | Needs run ID/correlation filtering |

### Bounded Excerpt Utility

~~~java
static String tailChars(String raw, int maxChars) {
    if (raw == null || raw.isEmpty()) {
        return "";
    }
    int from = Math.max(0, raw.length() - maxChars);
    return raw.substring(from);
}
~~~

`tailChars` only bounds size **after** `getLogs()` has returned the string; if container output is huge, `getLogs()` itself still consumes memory/IO. In long-running setups use streaming bounded buffers or bounded Docker log retention; for short suites, a one-time snapshot on failure usually suffices.

### Why PostgreSQL Logs Often Lack `correlationId`

JDBC sends SQL over the network; the PostgreSQL server **has no automatic awareness of HTTP `X-Correlation-ID` headers**. You need an extra link:

- In the app: log events with `correlationId`, `operationId`, and query context.
- In the DB: PostgreSQL backend PID, `application_name`, transaction state, and SQLSTATE if server logging is configured.
- For specific transactions: optionally set a transaction-local setting or log DB operations in the app rather than assuming server logs carry MDC.

Knowing this prevents wasting time searching database logs for a `correlationId` that was never sent there.

## 19. PostgreSQL Diagnostic Logs: PID, SQLSTATE, and `application_name`

PostgreSQL emits error/wait statements based on server config. Illustrative log record:

~~~text
2026-12-12 08:15:21 UTC [184] app=order-api ERROR:
  deadlock detected
DETAIL: Process 184 waits for ShareLock on transaction 921;
  blocked by process 197.
~~~

There is no guarantee logs match this exact format across every image/version. PostgreSQL `log_line_prefix`, `log_min_error_statement`, `deadlock_timeout`, and logging privileges control what appears. Tests should **verify SQLSTATE via JDBC exceptions and database state**, using server logs to identify blockers.

### Cross-Check Query When Tests Hang or Wait on Locks

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    xact_start,
    query_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY pid;
~~~

Run diagnostic queries on a separate observer connection with a **query timeout**; the query itself opens a PostgreSQL session. If snapshots include query text or bind values, apply redaction. Never capture full `pg_stat_activity.query` from production-like environments into CI artifacts if it may expose sensitive data.

### Transaction-Scoped Correlation (Only When Needed)

In PostgreSQL, an application can bind a custom setting inside the **same transaction** for querying/auditing:

~~~sql
BEGIN;
SELECT set_config(
    'app.correlation_id',
    '9f2d1e6a-0c98-4545-a204-73b51caba9d4',
    true
);
-- SQL in this transaction...
COMMIT;
~~~

The third parameter `true` makes the setting transaction-local. In Java, **parameterize** the value via JDBC (never concatenate raw user headers into SQL) and ensure it runs on the exact transaction/connection. This **does not automatically print the custom setting in PostgreSQL server logs**: observing it requires querying/tagging or matching log configuration. Avoid changing session-level `SET` and forgetting to reset when Hikari reuses connections across tenants.

## 20. Collecting Kafka Container Logs and Message Evidence

In systems using Kafka Testcontainers, separate two data layers:

1. **Kafka broker/container logs:** server startup, controller/partition/replication issues, network/authorization errors.
2. **Application producer/consumer events:** event ID, correlation header, partition/offset, handler outcome, retry count, database projection.

~~~mermaid
sequenceDiagram
    participant P as Outbox Relay
    participant K as Kafka Broker
    participant C as Spring Kafka Listener
    participant D as PostgreSQL
    P->>K: ProducerRecord eventId + correlation header
    K-->>P: ACK topic/partition/offset
    K->>C: ConsumerRecord headers + payload
    C->>D: Persist projection/inbox
    D-->>C: COMMIT
    Note over P,C: App logs hold business IDs; broker logs hold server events
~~~

A Kafka broker log does **not** automatically contain the payload of every published message. In integration tests, inspect producer send results, an isolated test consumer group (if needed), or committed inbox/projection tables—using broker logs when broker errors occur.

### Attaching Correlation Headers to Producer Records

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.ProducerRecord;

ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "order-events", orderId.toString(), eventJson);

record.headers().add(
    "X-Correlation-ID",
    correlationId.getBytes(StandardCharsets.UTF_8));

record.headers().add(
    "X-Event-ID",
    eventId.toString().getBytes(StandardCharsets.UTF_8));

kafkaTemplate.send(record);
~~~

`kafkaTemplate`/`orderId`/`eventId`/`eventJson` come from the application/test harness. `eventId` must remain stable across retries/redeliveries per the idempotency contract; `correlationId` may be forwarded per policy, not as a security principal.

### Publish Evidence Must Distinguish Send from Commit

- `kafkaTemplate.send(...)` called: producer requested a send, does **not** prove broker ack.
- Send future completed successfully: broker acknowledged per `acks`/producer config, does **not** prove consumer committed projection.
- Consumer logged "received": listener started, does **not** prove processing transaction succeeded.
- DB inbox/projection committed with `eventId`: application-state evidence after consume.
- Broker logs: supplementary evidence when server errors occur.

## 21. Consumer Listeners: Set MDC Cleanly per Record

One listener thread can process many Kafka records sequentially. Omitting `MDC.remove` leaks event A's correlation ID into event B's logs.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.slf4j.MDC;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListener {
    private final OrderProjectionService projection;

    OrderEventListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "order-projection")
    void onRecord(ConsumerRecord<String, String> record) {
        String correlationId =
            trustedCorrelationId(record);

        String previous = MDC.get("correlationId");
        if (correlationId != null) {
            MDC.put("correlationId", correlationId);
        } else {
            MDC.remove("correlationId");
        }

        try {
            projection.apply(record.value());
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }

    private String trustedCorrelationId(
            ConsumerRecord<String, String> record) {
        Header raw = record.headers()
            .lastHeader("X-Correlation-ID");
        if (raw == null || raw.value() == null) {
            return null;
        }

        String value = new String(
            raw.value(), StandardCharsets.UTF_8);
        try {
            return java.util.UUID.fromString(value)
                .toString();
        } catch (IllegalArgumentException ignored) {
            return null;
        }
    }
}
~~~

`OrderProjectionService` is the service you implement. Tests must send **two distinct records on the same consumer group/thread**, one with ID A and one without a header or with ID B: log/event context must not carry A into the next record. In tracing-enabled systems, consumer instrumentation may manage spans/`traceparent` itself; custom MDC logic must cooperate with it.

### Kafka Error/Retry Handlers Also Need IDs

If a listener throws, Spring Kafka retries/recoverers may run in separate callbacks. Do not log IDs only inside the listener happy path; when routing to a DLT or skipping, preserve `eventId`/operation ID in headers/diagnostics per policy. Verify **idempotency/projections** via DB and DLT records, not by trusting `log.info("handled")`.

## 22. Async Evidence Does Not Arrive All at Once

A test sends HTTP `POST` and receives `202` before the outbox relay/Kafka consumer begins. Snapshotting all logs immediately after the response may miss `outbox.published` even when the system works fine.

~~~java
UUID operationId = submitOrderAndCommit();

await().atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            projectionRepository.existsFor(operationId))
            .isTrue();
    });

// After committed projection, snapshot log/event probes
// for this exact operationId for analysis if needed.
~~~

**Never use `Thread.sleep(1000)` to wait for logs.** It wastes time when workers are fast and flakes when CI is slow. Wait on an authoritative event: committed projection, consumer ack/offset when checking broker liveness, or a test probe signaling post-commit worker completion.

### Log Pipelines Also Have Eventual Consistency

If structured logs flow through an asynchronous appender/sidecar/remote aggregator, log lines can arrive after DB commit. Tests should not assume log aggregation finishes indexing within a few hundred milliseconds. When the logging pipeline itself is under test, use a dedicated exporter/test sink with queue/flush-aware deadlines rather than treating live log streaming as synchronous business truth.

## 23. Stitching Multi-Source Timelines: Causal Order Beats Milliseconds

Answering "which error came first?" is hard when the JVM, PostgreSQL, Kafka, and Docker containers use different clocks, timezones/precisions, or suffer transport delays.

Example evidence chain:

~~~text
run=ci-184 case=create-order operationId=op-7 correlationId=cid-3
T+000ms  JUnit HTTP request sent
T+012ms  Application order.create.started
T+025ms  Application db.transaction.started
T+071ms  PostgreSQL connection reset reported (server clock UTC)
T+079ms  Application db.transaction.failed SQLSTATE=08006
T+087ms  Application order.create.rejected HTTP=503
T+108ms  JUnit DB query confirms no committed order
T+142ms  JUnit next healthy request returns HTTP=201
~~~

Offsets are illustrative. If measurements come from the same test harness using `System.nanoTime()`, you can compare **relative durations** within that process. When timestamps come from separate processes, never deduce absolute ordering solely because `08:15:21.320Z` is earlier than `08:15:21.330Z` when clocks can skew.

### Sources Proving Causal Order

- HTTP request-response order on the same connection per contract.
- Producer send ACK / consumer group offset when verifying those semantics.
- PostgreSQL transaction commit and a post-commit query in another transaction.
- Outbox row + event ID and committed projection.
- Explicit event stage / attempt counter / job state machine.
- W3C trace parents/links when properly instrumented.

**Practice:** Order evidence by correlation/operation ID and stage, attach timestamps as aids, and keep **transaction/ACK semantics** as the source of truth for asserted ordering.

## 24. JUnit 5: Capturing Evidence When Tests Fail

A useful evidence mechanism must run **when assertions fail**, not only when the author remembers to insert `System.out.println` into one test. JUnit 5 provides extension points such as `TestWatcher`, `AfterTestExecutionCallback`, `AfterEachCallback`, and `TestExecutionExceptionHandler`.

### Choosing Lifecycle Points Without Losing Logs

| Hook | Timing | Notes |
| --- | --- | --- |
| `AfterTestExecutionCallback` | After test method, before user `@AfterEach` | Can snapshot DB/worker state before cleanup; test method may just have failed |
| `AfterEachCallback` | After user `@AfterEach` | Can observe cleanup; check ordering against other extensions |
| `TestWatcher.testFailed` | Test failure notification | Good for emitting reports; do not assume every setup/teardown error shares the same context |
| `TestExecutionExceptionHandler` | When test method throws | Intercept error to attach evidence, **must rethrow** or failure turns into pass |
| `BeforeAll/AfterAllCallback` | Test class lifecycle | Suitable for capturing container startup/shutdown diagnostics |

**One snapshot may not be enough:** waiting until after `@AfterEach` loses fixture rows/WireMock stubs reset during cleanup. Snapshotting too early misses unfinished Kafka/workers. Design two phases: **failure-time snapshot before cleanup** and **post-quiescence confirmation after cleanup**, both tagged with relevant IDs.

### Simple `TestWatcher`

~~~java
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.TestWatcher;

final class FailureEvidenceWatcher implements TestWatcher {
    private final TestEvidenceCollector evidence;

    FailureEvidenceWatcher(TestEvidenceCollector evidence) {
        this.evidence = evidence;
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        String caseName = context.getDisplayName();
        String safeReason =
            cause.getClass().getSimpleName();

        evidence.captureFailure(
            caseName, safeReason);
    }
}
~~~

`TestEvidenceCollector` is a **test-only** abstraction, not an off-the-shelf library; implement bounded capture, redaction, and artifact storage. Never stringify entire `Throwable.getMessage()` when messages might embed request bodies, SQL bind parameters, or secrets. Never rely on a watcher to alter test results—assertions and failures belong to JUnit.

### Registering the Watcher per Test Class

~~~java
import org.junit.jupiter.api.extension.RegisterExtension;

class OrderWorkflowIT {
    private final TestEvidenceCollector collector =
        new BoundedTestEvidenceCollector();

    @RegisterExtension
    final FailureEvidenceWatcher evidenceWatcher =
        new FailureEvidenceWatcher(collector);
}
~~~

In practice, `BoundedTestEvidenceCollector` is a **custom test-only implementation** of `TestEvidenceCollector` wired to the right beans/containers and test context. If `@SpringBootTest` needs field injection, ensure dependencies initialize before the watcher accesses them. This example illustrates **extension registration**, not complete Spring test-class wiring.

### When `@AfterEach` Also Fails

Some setup/teardown or container startup failures bypass the hook branch an author expected. For critical CI environments, keep **runner-level stdout/stderr logs**, class-level teardown Testcontainers logs while accessible, and JUnit XML test reports alongside extension failure reports. Never claim a `TestWatcher` catches every lifecycle failure without verifying against your framework/version.

## 25. Designing `TestEvidenceCollector` as Bounded and Per-Test

The collector accepts **permitted evidence sources** and a single test's correlation context. It does not need to "read every log since the suite began".

~~~java
record TestEvidenceKey(
    String runId,
    String testCase,
    String correlationId,
    String operationId
) {}

record EvidenceExcerpt(
    String source,
    String content,
    boolean truncated
) {}

record FailureEvidence(
    TestEvidenceKey key,
    String failureType,
    java.util.List<EvidenceExcerpt> excerpts
) {}
~~~

Suggested API:

~~~java
interface TestEvidenceCollector {
    void begin(TestEvidenceKey key);

    void captureFailure(
        String caseName, String failureType);

    void recordAppEvent(
        String eventName,
        String sanitizedMessage);

    void recordHttpObservation(
        String method, String path, int status);

    void recordDatabaseState(
        String entityType,
        String logicalId,
        String safeStatus);

    FailureEvidence snapshotForFailure(
        String exceptionType);

    void clearFor(TestEvidenceKey key);
}
~~~

**Implementations must be thread-safe** if workers/consumers record evidence across threads; store only **immutable records** in a bounded ring buffer or bounded queue partitioned by `TestEvidenceKey`. Never hold strong references to entire Spring contexts, exception graphs, HTTP response bodies, or Kafka `ConsumerRecord` payloads indefinitely in static maps.

### Example Evidence Package Schema

~~~json
{
  "runId": "it-2026-12-12-001",
  "testCase": "OrderWorkflowIT.createOrder_whenPartner503",
  "correlationId": "9f2d1e6a-0c98-4545-a204-73b51caba9d4",
  "operationId": "op-7",
  "failureType": "AssertionFailedError",
  "observed": {
    "httpStatus": 503,
    "dbOrderState": "NOT_COMMITTED",
    "outboxCount": 0,
    "wiremockRequestCount": 1
  },
  "sources": [
    "spring-application-log",
    "postgres-container-log",
    "wiremock-request-journal"
  ],
  "truncated": false
}
~~~

This is a **metadata/report** example, not a built-in library call. Favor safe, useful fields over dumping raw requests/responses. Where DB/outbox were not observed, report `UNKNOWN` or `NOT_OBSERVED` instead of writing `NOT_COMMITTED` based on a "rollback" log.

### Bounded Ring Buffer

If each test retains at most 200 event records and each message ≤ 2 KiB, collector memory stays predictable. When full, keep the **most recent** few hundred events and set `truncated=true`, optionally retaining key stage checkpoints in a dedicated buffer. Never silently drop events and report complete coverage.

## 26. End-to-End Test: Correlation Across HTTP, PostgreSQL, and WireMock

Assume an Order Service:

- `POST /api/orders` returns `201` with `X-Correlation-ID`.
- Controller calls `OrderService`, persisting the order to PostgreSQL upon commit.
- Service calls an inventory partner via `RestClient` and forwards the correlation ID.
- `operationId` is stored with the order and queryable via JDBC.
- Logging emits `order.create.started` and `order.create.completed` or an error event.

### Spring Boot + PostgreSQL Testcontainers Skeleton

~~~java
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderEvidenceIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Partner test server starts before Spring
    // resolves app.inventory.base-url.
    static final WireMockServer partner =
        new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void inventoryEndpoint(
            DynamicPropertyRegistry registry) {
        registry.add("app.inventory.base-url",
            partner::baseUrl);
    }

    @LocalServerPort int port;
    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @AfterAll
    static void stopPartner() {
        // Stop only after all requests/workers are quiescent.
        partner.stop();
    }

    // @Test methods follow.
}
~~~

**This is a skeleton for integration into a real app:** database schema/fixture migrations, application beans, and test helpers must be present. `@ServiceConnection` for PostgreSQL requires a supported Spring Boot version. `@DirtiesContext(AFTER_CLASS)` prevents Spring from reusing a cached context pointing to a stopped WireMock server. `@AfterAll` stops `partner` only after all requests/workers finish; never reset/stop another test's server. Where a project uses a WireMock JUnit/Spring extension managing lifecycle, prefer that over a manually managed static server.

### Testing HTTP Contract and Outbound Correlation

~~~java
@Test
void createOrderPropagatesCorrelation() {
    String correlationId = UUID.randomUUID().toString();
    UUID operationId = UUID.randomUUID();

    partner.stubFor(get(urlEqualTo(
        "/inventory/SKU-42"))
        .willReturn(okJson(
            "{\"available\":true}")));

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Correlation-ID", correlationId);
    headers.set("Idempotency-Key", operationId.toString());

    HttpEntity<String> request = new HttpEntity<>(
        "{\"sku\":\"SKU-42\",\"quantity\":1}",
        headers);

    ResponseEntity<String> response = http.exchange(
        "http://localhost:" + port + "/api/orders",
        HttpMethod.POST, request, String.class);

    assertThat(response.getStatusCode().value())
        .isEqualTo(201);
    assertThat(response.getHeaders()
        .getFirst("X-Correlation-ID"))
        .isEqualTo(correlationId);

    partner.verify(
        getRequestedFor(urlEqualTo(
            "/inventory/SKU-42"))
            .withHeader("X-Correlation-ID",
                equalTo(correlationId)));

    assertThat(
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders "
            + "WHERE operation_id = ?",
            Integer.class,
            operationId))
        .isEqualTo(1);
}
~~~

**Imports** for `assertThat` and `get/urlEqualTo/okJson/getRequestedFor/equalTo` must be added to the test class (AssertJ/WireMock static imports). API/SQL fields are examples to wire into a real app. The core lesson: one test holds three independent evidence layers — **HTTP response**, **outbound request to downstream**, and **committed database state**.

### Additional Checks Needed

- Invalid headers are regenerated without echoing raw attacker input.
- When the API fails, the correlation header still appears on error responses per contract.
- Tests send two requests with distinct IDs; MDC never leaks.
- DB rows queried strictly by `operationId`, never suite-wide `SELECT COUNT(*) FROM orders`.
- Outbound requests are not replaced by method-only mocks (when verifying HTTP integration).
- For async processing, wait for terminal projection/outbox via Awaitility with isolated IDs before final assertions.
- Clean up by IDs in `finally`/`@AfterEach` after no workers remain in-flight.

## 27. Failure Scenario: Collecting Evidence Without Logging Secrets

Simulate the partner returning `503`:

~~~java
partner.stubFor(get(urlEqualTo(
    "/inventory/SKU-42"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader(
            "Content-Type", "application/json")
        .withBody(
            "{\"code\":\"TEMPORARY_FAILURE\"}")));
~~~

After the HTTP call:

1. Assert the API returns `503`/normalized application error code without exposing the raw upstream body verbatim.
2. Verify WireMock received the request with the correlation header.
3. Query PostgreSQL to confirm business row/outbox **did not commit** per use-case contract.
4. Capture app event `inventory.lookup.failed` with matching `correlationId`/`operationId` and app `errorCode`.
5. If needed, pull PostgreSQL container tail logs; if no relevant records exist, report **NO_RELEVANT_CONTAINER_LOG** instead of fabricating one.
6. If retries exist, verify attempt counts and post-retry outcome; correlation ID/operation ID semantics remain intact.
7. Wait for workers/HTTP pools to settle, clean up fixtures, and issue a healthy follow-up request to confirm liveness.

### Log Assertions Do Not Replace Data Assertions

~~~java
// Enough to verify the logging contract:
assertThat(capturedEvents)
    .anyMatch(e ->
        e.correlationId().equals(correlationId)
        && e.name().equals(
            "inventory.lookup.failed"));

// Yet you must still verify rollback in the DB:
assertThat(orderRowCount(operationId)).isZero();
assertThat(outboxRowCount(operationId)).isZero();
~~~

A "rollback completed" log line can be emitted before the transaction truly rolls back, or on a different attempt; only committed DB reads and transaction semantics answer data state.

### Reproducing Timeout Failures with Stage Evidence

When WireMock deliberately delays past the HTTP timeout, record:

- Inbound correlation ID + operation ID.
- WireMock request timestamp/hit count and delay configuration.
- App exception classification `UPSTREAM_TIMEOUT`.
- Retry attempt count/decision and circuit breaker state (if any).
- Connection pool leased/active counts after worker terminal state.
- Response status/code, DB/outbox state, and follow-up request outcome.

Do not merely print a stack trace and conclude "timeout worked", since timeouts can happen before calling HTTP (DB pool) or after the response.

## 28. Security and Data Privacy: Evidence Must Not Become a Leak Vector

**Log injection, PII exposure, and over-collection** are real risks for CI evidence systems. Tests usually use fake credentials, yet can point at staging sandboxes or load production-like fixtures; never assume all data is harmless.

| Data | Should it be logged? | Alternative |
| --- | --- | --- |
| Random, bounded correlation ID | Yes, per policy | Validated UUID/ULID |
| Trace ID/span ID | Yes, per policy | Tracing instrumentation |
| Internal operation ID | Yes when classified non-sensitive | Test-only token/controlled hash |
| Authorization/JWT/API key | **No** | Boolean "auth-present", error category |
| Cookie/session ID | **No** | Request category/truncated safe ID |
| Customer email, phone, address | Not raw | Redacted/aggregated field |
| Credit-card/bank/medical data | **No** | Status code or synthetic fixture |
| Raw request body | Very restricted in sandbox only | Allowlisted fields, payload hash/size |
| SQL bind parameters with PII | Avoid | SQLSTATE, query name, duration |
| Database URL with password | **No** | Sanitized host role/pool name |
| Raw Kafka message payload | Avoid | Event ID, schema version, count |
| Full presigned URL | **No** | Host category, expiry class, status |
| Testcontainers secrets | No | Controlled container ID/image |

### Redaction Must Not Happen Only at Artifact Export Time

If logs already print a secret to CI stdout and only redact it inside an attachment, the secret still persists in console logs and log storage. **Prevent logging at the source**, configure structured allowlists/redacting encoders, and enforce the contract with tests. Collectors act as a second line of defense stripping dangerous patterns/fields before saving.

### Anti-Leak Regression Test

~~~java
@Test
void errorLogDoesNotIncludeCredentials(
        CapturedOutput output) {
    String secretMarker =
        "test-only-secret-never-log-123";

    triggerInvalidAuthorization(secretMarker);

    assertThat(output.getAll())
        .doesNotContain(secretMarker);

    assertThat(output.getAll())
        .contains("errorCode=AUTH_FAILED");
}
~~~

`triggerInvalidAuthorization` must traverse the real request path and ensure logs flushed/workers finished before asserting. This checks against logging a **synthetic fixture marker**; never use production secrets as test vectors. Checking raw console output alone may miss secrets routed to file appenders or remote exporters; security logging contracts should verify the full pipeline per architecture.

### Correlation IDs Must Also Be Bounded

Clients can send headers with 10 MB of text, CRLFs, or binary control bytes. Putting them straight into MDC and logs risks memory pressure, broken line structure, or log-processing attacks. Validate length/format before echoing, storing, or forwarding. Correlation IDs are **not** fields for carrying usernames or emails.

## 29. Size Caps, Retention, and Artifact Structure

An evidence system needs explicit budgets:

- **Per-test:** at most X event records, Y KiB application logs, Z KiB container log tail.
- **Per-run:** total artifact cap, maximum failures exporting full diagnostics.
- **Per-container:** bounded buffer or Docker log retention; never call `getLogs()` repeatedly in a polling loop.
- **Per-item:** truncate messages/stacks past permitted size and mark truncated.
- **Retention:** configure artifact retention based on operational need and data sensitivity.
- **Access:** role-based CI job/artifact access; never expose internal contents as public artifacts.
- **Expiry:** purge expired artifacts per policy; never retain full stack/broker logs indefinitely.
- **Naming:** run ID/test case slug, never concatenating raw HTTP paths/user inputs into filenames.

### Truncated Records Still Have Value

~~~json
{
  "source": "postgres-container",
  "correlationId": null,
  "window": "failure-nearby",
  "truncated": true,
  "maxBytes": 65536,
  "encoding": "UTF-8",
  "recordCountObserved": null
}
~~~

This explicitly shows **the source's limitations**: PostgreSQL container logs lack `correlationId` by default, the tail was truncated, and total record count cannot be inferred. Never create false confidence by marking `truncated=false` when the collector dropped earlier data.

### Distinguish Raw Originals from Filtered Reports

If policy permits keeping raw diagnostics in a separate restricted environment, standard CI reports should still remain **sanitized and bounded**. Never create a secret-bearing original file and scrub only the report copy; consoles or leftover artifacts may still retain it.

## 30. CI Integration: Traceable Logs, Reports, and Artifacts

A minimal CI run should capture:

1. **JUnit XML**: pass/fail, test class/method, exception class, elapsed time.
2. **Application stdout/stderr**: level-controlled app logs with correlation fields.
3. **Container diagnostic excerpts** on failure: PostgreSQL/Kafka/MinIO, relevant sources only.
4. **Structured failure evidence**: `runId`, `testCase`, `correlationId`, `operationId`, DB/HTTP/Kafka observations, truncated flags.
5. **CI environment facts**: commit revision, test profile, Docker/Testcontainers image tags, Java/Spring versions from build metadata.
6. **Attachment policy**: redaction, size caps, retention, access permissions.

Do not force a vendor-specific format if the build lacks one. Reports can be sanitized JSON/YAML/Markdown attached by a JUnit extension/test runner through CI's built-in artifact mechanism—though **this authoring task creates no extra artifact files**, as workers only write the assigned Markdown/YAML files.

### Example Failure Report Structure

~~~text
Test: OrderWorkflowIT.createOrder_whenInventory503
Run: ci-184   Revision: 47fa...
Correlation: 9f2d1e6a-0c98-4545-a204-73b51caba9d4
Operation: op-7

Expected:
  HTTP 201, DB order ACTIVE, outbox one event

Observed:
  HTTP 503, errorCode UPSTREAM_UNAVAILABLE
  DB order absent, outbox absent
  Inventory WireMock requests 1, status 503

Application evidence:
  order.create.started
  inventory.lookup.failed attempt=1 errorCode=UPSTREAM_503
  order.create.rejected

Container evidence:
  PostgreSQL server: no relevant error found in bounded tail
  Kafka broker: no publish expected because DB rolled back

Cleanup:
  HTTP client pool leased=0
  JDBC pool active=0
  Test-owned job attempts=0
  No leftover fixture IDs
~~~

These values are an **illustrative report**; to state "JDBC active=0" or "no leftover fixture" in a real report, the harness must actually measure and verify after quiescence. Never assume cleanup succeeded simply because the test method returned.

### Failure Diagnostics Must Not Mask the Original Error

If the collector throws while reporting, the test must still preserve the original failure. You can attach a suppressed exception/diagnostic warning about collector failure, yet never replace `AssertionFailedError` with "unable to get Docker logs" while losing assertion details. Collectors must run with deadlines and size caps so diagnostics never turn a CI failure into an infinite hang.

## 31. Cross-Test Isolation: Keep Other Cases' Logs and IDs Out of Evidence

A Spring `ApplicationContext` or Kafka/Testcontainers instance may be **shared** across multiple test methods/classes. When shared:

- Test A's `ListAppender` stays attached while test B runs.
- Global `CapturedOutput` catches logs from parallel tests.
- Request A's `MDC` remains on an executor thread when job B starts.
- Kafka events from test A get consumed while test B asserts log/event counts.
- Container logs lack test IDs so tails mix startup/requests across tests.
- A WireMock reset wipes journals/stubs of a concurrently running test.
- A mutable singleton `correlationId` test probe gets overwritten.
- `ApplicationContext` cache keeps beans until another class reuses the context.
- Test A leaves uncleaned DB fixtures while test B runs whole-table counts.

### Isolation Principles

| Layer | Practice |
| --- | --- |
| HTTP | Per-test `correlationId`; assert responses by ID |
| Business | Unique `operationId`/`orderId`/`jobId`; query by exact ID |
| Kafka | Unique `eventId`, topic/group namespaces, or isolated observer groups |
| Database | Committed fixtures with test-run IDs; clean up by exact ID |
| WireMock | Dedicated server, or reset only when no tests are parallel/in-flight |
| Spring logs | Scope events by logger + correlation ID; detach appenders after test |
| MDC | Snapshot/restore in `finally` at every boundary |
| Executor | `TaskDecorator`/context propagation; await submitted workers |
| Testcontainers logs | Tag container instance, time window, and source clearly |
| CI artifacts | Filenames from sanitized run/test IDs; never overwrite reports |
| Spring context | Use `@DirtiesContext` only when truly dirtying context, not as data cleanup |

### When Is Parallel Execution Safe?

Pure HTTP/API tests with per-request IDs, namespaced database fixtures, independent containers, and no global logger mutations can run in parallel if the application supports it. Tests mutating static Logback appenders, global clocks, global WireMock stubs, shared Kafka topics, or container lifecycles generally need **isolation/serialization**. Never assume filtering logs by ID resolves shared-resource contention.

## 32. False Positives and False Negatives When Asserting Logs

| Anti-pattern | Why it fails | Better approach |
| --- | --- | --- |
| Assert exact full log string | Timestamps/threads/stacks vary | Assert structured event fields |
| Use `contains("ERROR")` | Errors from other tests/containers also match | Filter by `correlationId`/source |
| Wait only on logger output | Logging may be async | Await business state/worker terminal |
| `Thread.sleep(500)` waiting for logs | CI scheduling jitter | Completion probe/flush |
| Equate app logs with container logs | Different processes/streams | Collect each source separately |
| Use Docker logs to prove DB commit | Server doesn't log every commit | Query committed DB state |
| Treat Kafka broker logs as payload journal | Broker logs rarely hold business payloads | Consumer/outbox projection |
| Assume MDC propagates across `@Async` | Different threads lack context by default | `TaskDecorator`/propagator |
| Forget `MDC.remove` in listener | Record B inherits A's ID | `finally` restore/clear |
| Read `ListAppender` across threads | `ArrayList`/data races | Thread-safe bounded event probe |
| Reset WireMock too early | Erases request evidence | Capture before reset, after quiescence |
| Stop container before grabbing logs | Loses snapshot ability | Gather before lifecycle teardown |
| Log raw response bodies for debug | Secrets/PII leak | Allowlisted fields/redaction |
| Grep a fixed trace ID | Trace SDK generates dynamic IDs | Verify format/propagation relation |
| No relevant log ⇒ service never ran | Log level/sampling/exporter may drop | Assert request journal/DB/events |
| Success log ⇒ business success | Log may happen before commit | Assert durable state |
| Collect logs unbounded | Memory/artifact bloat | Bounded capture + `truncated` flag |

**Lesson:** Log evidence can mislead in both directions—*false positives* when another test's log passes an assert, and *false negatives* when the app worked yet logs hadn't flushed or changed format. Correlation IDs and authoritative data sources remain foundational.

## 33. Test Matrix for Application, Container, and Correlation Evidence

| Test case | How triggered | Expected evidence |
| --- | --- | --- |
| Valid header | HTTP with UUID | Echoed header, MDC/event carry exact ID |
| Missing header | HTTP without header | New valid-format ID generated and echoed |
| Oversized/CRLF header | Malicious input | Raw value not echoed, no log injection |
| API exception | Downstream 503 | Error response + correlation ID |
| Outbound HTTP propagation | WireMock stub | Outbound header carries same ID |
| `@Async` worker | Trigger job via API | Worker events carry ID/`jobId`, no leaks |
| Thread reuse | Two jobs IDs A/B | ID A never logged under job B |
| Kafka producer | Outbox publish | Record headers carry `eventId`/correlation |
| Kafka consumer | Deliver A then B | Listener context restored cleanly |
| Kafka duplicate/redelivery | Replay same `eventId` | One logical projection, logs record attempts |
| PostgreSQL failure | SQLSTATE/fault | App `errorCode` + DB rollback evidence |
| PostgreSQL server diagnostic | Lock timeout/deadlock | Container log (if configured) + DB query |
| Container startup failure | Invalid config/test image | Startup stderr/tail aids diagnosis |
| WireMock 503 | External fault | Journal hit count/status and app event |
| HTTP parser failure | Invalid JSON | Error event, response pool recovered |
| DB commit vs. log order | Simulated commit failure | No false "committed" log |
| Background exception after 202 | Async fault | Job FAILED/state, logs carry exact job ID |
| Test failure snapshot | Assertion fail | Structured package per test ID |
| Teardown error | Cleanup fault | Original failure kept, cleanup diagnostics attached |
| Full log buffer | High-volume events | `truncated` flag, bounded memory |
| Secret marker | Synthetic auth token | Absent from captured logs |
| Shared container logs | Shared Docker instance | Source/run/window clear, no false attribution |
| Appender attach/detach | Mid-test assertion failure | Zero leaked appenders |
| Parallel reruns | Repeated suite | Unique IDs, no stale MDC/log mixing |
| CI artifact | Failing test | Valid retention/access/size cap |

This is a **coverage matrix**, not a mandate that every case share one test class or run Kafka/PostgreSQL/MinIO together. Pick the right boundary per use case; split into logging-contract, HTTP integration, messaging integration, and failure-evidence smoke tests.

## 34. Hands-On Exercise: Building an Evidence Chain for a Failing Order

**Context:** Spring Boot Order API uses PostgreSQL transactions, calls an HTTP Inventory Provider, and emits Kafka `OrderPlaced` via outbox. `OrderWorkflowIT` fails intermittently in CI, currently reporting only an HTTP status mismatch.

Steps:

1. Diagram the processes/resources: JUnit, Spring API, PostgreSQL Testcontainers, WireMock, Kafka Testcontainers, consumer.
2. Define `correlationId`, `operationId`, `eventId`, and `runId`: formats, scopes, generators, and propagation targets.
3. Implement `OncePerRequestFilter` to validate/normalize/echo `X-Correlation-ID` and restore MDC in `finally`.
4. Add stable structured event names for controller/service/transaction/error boundaries without logging raw bodies/credentials.
5. Attach a `RestClient` interceptor forwarding the normalized header to Inventory WireMock.
6. Write HTTP tests for valid/invalid/missing correlation headers, checking response headers and downstream request journal.
7. Implement `MdcCopyingTaskDecorator` or your official context propagation mechanism so `@Async` workers preserve IDs; test cross-request thread reuse.
8. Attach correlation ID/`eventId` to Kafka record headers from the outbox; listener reads/validates and restores MDC per record.
9. Configure PostgreSQL Testcontainers with real migrations; verify committed DB rows/outbox/projection by `operationId`.
10. Capture Spring logs via `OutputCaptureExtension` for simple tests; use Logback `ListAppender`/test sinks when verifying structured MDC fields.
11. Simulate partner `503` and invalid JSON via WireMock; assert HTTP error/DB rollback while capturing error events.
12. Collect PostgreSQL/Kafka container logs via `getLogs` on faults; record source/time window without assuming business IDs appear in server logs.
13. Build a bounded collector keyed by `TestEvidenceKey`: app events, HTTP observations, DB state, container tails, and `truncated` flags.
14. Register a JUnit failure extension; snapshot before cleanup on failure and verify post-cleanup state after worker quiescence.
15. Write a test with a synthetic secret marker, asserting the marker never appears in stdout/event packages.
16. Run two requests A/B on shared executors/Kafka listeners, confirming zero correlation/MDC leaks.
17. Run the suite twice, including a teardown-failure case; verify no leftover listeners/appenders/gates and no oversized artifacts.
18. Draft a sample CI failure report containing expected/actual, `correlationId`, `operationId`, app events, WireMock hit count, DB/outbox observations, bounded container excerpts, and cleanup state.

**Completion criteria:** On an intentional failure test, anyone reading the report can identify **which request**, **which operation**, **which service/dependency failed**, **whether DB committed or rolled back**, **whether Kafka published/consumed**, **whether workers are still running**, and **which logs came from which JVM/container**; all data is sanitized and traceable by IDs. Never report "PASS" simply because application logs show success when the database lacks committed state.

## 35. Review Checklist and Summary

| Question | Required evidence |
| --- | --- |
| Distinguished assertions from diagnostic evidence? | HTTP/DB/outbox assertions independent of logs |
| Separated app logs from container logs by source? | JVM stdout vs. Docker PostgreSQL/Kafka |
| Defined format/length policy for correlation IDs? | Validation/normalization tests |
| Handled missing or malicious headers? | Generated ID, no raw echo |
| Returned correlation ID on error responses? | Error-path HTTP tests |
| Restored MDC in `finally`? | Thread reuse A/B test |
| Used stable log event names and error codes? | Structured logging contract |
| Logged accurate stage/attempt/commit semantics? | No false "committed" events |
| Propagated correlation on outbound HTTP? | WireMock request journal |
| Preserved `traceparent` per instrumentation? | No fabricated trace IDs |
| Distinguished trace/span ID from operation/event ID? | Clear propagation model |
| Propagated context across `@Async` executors? | `TaskDecorator`/context tests |
| Attached `eventId`/correlation headers on Kafka producers? | Consumer observation |
| Prevented MDC leaks between records in Kafka listeners? | Two-record test |
| Used `OutputCaptureExtension` within proper scope? | App console logs only |
| Detached/stopped Logback appenders in `finally`? | No leaked appenders |
| Awaited workers before async log snapshots? | Completion/quiescence |
| Collected container logs from right container/lifecycle? | Testcontainers `getLogs`/`followOutput` |
| Avoided inferring DB commit from PostgreSQL logs? | Query durable DB state |
| Used `pg_stat_activity`/SQLSTATE when needed? | Scoped diagnostic queries |
| Avoided treating Kafka broker logs as message journals? | Real event/offset/projection evidence |
| Assembled failure timelines by IDs? | Per-test reports |
| Accounted for clock skew across processes? | Causal/commit ordering |
| Used bounded log buffers and `truncated` flags? | Size caps + metadata |
| Blocked raw tokens/passwords/PII in logs? | Synthetic secret regressions |
| Enforced retention/access controls on CI reports? | Artifact policy |
| Preserved original errors in JUnit failure capture? | Original assertions preserved |
| Used two-phase snapshots when teardown deletes evidence? | Pre-cleanup + post-quiescence |
| Avoided deleting fixtures while workers run? | Await terminal/complete |
| Avoided resetting shared WireMock prematurely? | Test isolation |
| Avoided assuming log output stability under parallel runs? | Scoped capture, namespaces |
| Prevented correlation IDs from acting as security tokens? | Independent auth decisions |
| Ran repeated runs proving zero state/log leaks? | CI reruns |
| Documented evidence source limitations? | Explicit `NOT_OBSERVED`/`UNKNOWN` |

**Summary:** An assertion tells you **whether behavior is right or wrong**; a well-built evidence collection system tells you **why** it failed without needing repeated CI reruns. In integration tests, place correlation IDs at HTTP/messaging/background boundaries, emit structured application logs with thread-safe MDC cleanup, gather container logs from the right processes, and link everything to committed PostgreSQL state, Kafka events, and HTTP request journals.

**Key Takeaway:** Do not simply "print more logs". Build an **identifiable, bounded, data-protected, causally ordered evidence trail**, where HTTP/DB/event assertions remain the ultimate source of business verification. When tests fail, reports should point straight to the right request, dependency, transaction, and cleanup issue—without leaking secrets or introducing new flaky tests.
