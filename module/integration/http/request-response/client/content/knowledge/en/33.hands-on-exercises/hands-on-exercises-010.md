# Completing Metrics, Tracing, Testing, and Diagnostics for a Client

An HTTP client can return the right payload on the happy path and still be painful to operate: when the provider slows down, on-call engineers cannot tell whether time was spent in the pool, DNS, TCP/TLS, or reading the body; dashboards only show HTTP 5xx while many requests time out before receiving any response; traces break at the outbound call; logs expose URLs with sensitive query strings; and tests only assert status 200, missing truncated bodies or double-counted retries.

This hands-on exercise builds an integration client with all four operational pillars:

1. **Metrics:** measure attempts and logical operations separately alongside latency, outcomes, and resource saturation using bounded-cardinality labels.
2. **Tracing:** link inbound traces to outbound HTTP spans via W3C Trace Context, distinguishing the logical operation from individual attempts.
3. **Testing:** simulate HTTP 200, 429, 503, slow responses, connection resets, malformed JSON, and oversized bodies; verify metrics and traces are recorded accurately.
4. **Diagnosis:** use telemetry signals to isolate faults, pick safe mitigations, and verify recovery.

This lesson belongs to the **Hands-on Exercises** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. The module covers designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, pooling, observability, and testing abnormal network conditions. Examples use **Spring Boot 3.x, Java 21, `RestClient`, Micrometer, and MockWebServer** as the primary track, extending to `WebClient` and JDK `HttpClient` near the end.

> **Required deliverables:** an Inventory API adapter, low-cardinality metrics, outbound tracing with propagation, redacted logs, an integration test suite for network/HTTP faults, and a runbook helping on-call distinguish provider outages from client-side saturation.

All `.example` URLs, credentials, quotas, thresholds, and sample outputs in this lesson are synthetic. Use test providers, MockWebServer, or approved staging environments—never stress-test real APIs or trigger real payment side effects during this exercise.

## 1. Exercise Scenario and Architecture

An Order API needs to check stock levels before generating a quotation. It calls Inventory Provider via outbound HTTP:

- Inbound: `GET /api/orders/{orderId}/quote`.
- Outbound: `GET /v1/stock/{sku}` to Inventory Provider.
- Success: HTTP 200, JSON with matching SKU and non-negative `available`.
- Provider may return 404 (SKU not found), 429 (quota), 503 (temporarily unavailable), or fail to respond.
- Client enforces connect/read/operation deadlines, never blindly retries 4xx, and never logs SKUs, customer data, or credentials.
- Each logical lookup emits one logical operation observation; each HTTP send emits its own HTTP client observation.

### Flow Diagram

```mermaid
flowchart LR
    U["Caller / API request"] --> I["Order API"]
    I --> O["Logical inventory.lookup observation"]
    O --> A["Inventory RestClient adapter"]
    A --> H["HTTP client observation + trace span"]
    H --> P["Inventory Provider"]
    A --> M["Counters / timers"]
    H --> T["Trace exporter"]
    O --> L["Sanitized structured log"]
    P --> H
    H --> A
    A --> O
    O --> I
    M --> PR["Prometheus"]
    T --> OT["OTel collector / trace backend"]
    PR --> D["Dashboard + alerts"]
    OT --> D
```

### Measurement Boundaries

| Signal | Starts | Ends | Question answered |
| --- | --- | --- | --- |
| Inbound server request | API receives request | Response written | What did the caller experience? |
| Logical operation | Adapter starts lookup | Domain result/error completes | How long did one business lookup take? |
| HTTP attempt | Transport begins attempt | Response/body completes or errors | How did one HTTP exchange behave? |
| Pool acquire | Waiting for slot | Connection/stream granted | Is the client bottlenecked internally? |
| Trace span | Instrumented operation | Span ends | Which downstream spans were linked? |
| Structured event | Operation starts/finishes | Log event emitted | What state needs investigation? |

Never add logical operation latency to HTTP attempt latency: a logical operation can span multiple attempts, backoff delays, decoding, and validation. Likewise, never use HTTP attempt counts as business operation counts.

## 2. Inventory Client Contract

Start with a concise, explicit contract before writing code:

| Element | Lab contract |
| --- | --- |
| Base URL | Configured from environment, pointing only to test provider |
| Method/path | `GET /v1/stock/{sku}` |
| Path variable | Validated SKU; passed via URI template |
| Accept | `application/json` |
| Success | 200 + valid JSON + matching SKU |
| 404 | SKU absent; outcome `http_4xx` or domain `not_found` per API |
| 429 | Provider quota; outcome `http_429` |
| 5xx | Provider/intermediary failure; outcome `http_5xx` |
| Connect/read timeout | `transport_error` or finer phase-classified outcome |
| Malformed JSON | `contract_error` |
| Deadline | Overall operation bound enforced; no retries by default in baseline |
| Logging | Never log raw URLs, SKUs, bodies, `Authorization`, or `Cookie` |
| Metric labels | Strictly dependency, operation template, and fixed outcome set |

DTO:

```java
public record StockResponse(
        String sku,
        Integer available
) {}
```

Business validation:
- `sku` in the response must match the requested SKU;
- `available` must be non-null and non-negative;
- empty bodies, malformed JSON, or invalid schemas never count as logical success;
- never equate bare HTTP 200 with business success.

In the baseline, execute **one HTTP attempt only**. Retries are added in the extension exercises; starting with retries enabled makes it much harder to verify that a single error produces exact single-operation metrics and trace outcomes.

## 3. Project and Dependencies Setup

Create a Java 21 Spring Boot application. Use Spring Boot dependency management/BOM to select compatible versions rather than mixing mismatched major versions of Spring, Micrometer, OpenTelemetry, and Reactor.

### Illustrative Gradle Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

`mockwebserver` is a test dependency; use a version approved by your project's dependency policy. Check version alignment with your Spring Boot BOM rather than copying arbitrary numbers. If your project does not export OTLP traces, configure an exporter/collector matching your test stack.

### Application Configuration

```yaml
server:
  port: 8080

integration:
  inventory:
    base-url: http://localhost:8091

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 0.1
  metrics:
    distribution:
      percentiles-histogram:
        "http.client.requests": true
        "integration.client.operation.duration": true
```

- Load base URL from the environment so tests can point it at MockWebServer.
- Override `base-url` via `INTEGRATION_INVENTORY_BASE_URL` using Spring Boot relaxed binding; in tests, inject the MockWebServer URL via test properties.
- Expose the Prometheus endpoint only on controlled networks; never expose Actuator publicly unnecessarily.
- 10% sampling is illustrative only. Production requires sampling policies balanced for incident debugging, retention, and cost.
- Trace sampling never replaces metric counters/histograms for SLOs.
- Actual HTTP client meter names depend on Spring/Micrometer versions; verify via `/actuator/metrics` and `/actuator/prometheus`.

## 4. Creating a RestClient With HTTP Observations

In Spring Boot, inject the auto-configured `RestClient.Builder` to preserve Boot's customizers and `ObservationRegistry`. Never call `RestClient.create()` independently per request.

```java
@ConfigurationProperties(prefix = "integration.inventory")
public record InventoryProperties(URI baseUrl) {}

@Configuration
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            InventoryProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

If constructing a builder manually outside Spring Boot auto-configuration, attach `ObservationRegistry` and an appropriate transport/request factory per your Spring version. Verify outbound HTTP observations are genuinely emitted rather than assuming Actuator's presence enables them automatically.

### Why Use URI Templates?

Calling `.uri("/v1/stock/{sku}", sku)` allows instrumentation to tag a stable route template. Never let raw URIs like `/v1/stock/ABC-123?token=...` become metric tags. Raw paths, query strings, and IDs explode cardinality and leak sensitive data.

### Adding Transport Timeouts

Set connect/read/request timeouts matching the chosen request factory and business deadline. With `SimpleClientHttpRequestFactory` in Spring 6.x, connect and read timeouts can be configured as follows:

```java
@Bean
RestClient inventoryRestClient(
        RestClient.Builder builder,
        InventoryProperties properties) {

    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(Duration.ofSeconds(1));
    factory.setReadTimeout(Duration.ofSeconds(2));

    return builder
            .baseUrl(properties.baseUrl().toString())
            .requestFactory(factory)
            .build();
}
```

This configures one specific request factory; `SimpleClientHttpRequestFactory` is not the optimal pooled client for every workload. When using Apache HttpClient 5 or JDK `HttpClient`, configure and classify phase timeouts per that transport. Read timeout is not an absolute business deadline; manage overall deadlines at the operation layer.

This is an alternative version of the bean shown earlier: keep exactly one `inventoryRestClient` bean in the application rather than registering both methods simultaneously.

## 5. Instrumenting Logical Operations With Observation and Timer

Spring HTTP observations measure transport-level requests. This lab adds a named **logical observation** to capture validation/domain completion and separate logical operations from HTTP attempts.

### Adapter Implementation

```java
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
class InventoryClient {
    private static final Set<String> OUTCOMES = Set.of(
            "success", "http_429", "http_5xx", "http_4xx",
            "http_unexpected", "transport_error", "contract_error",
            "internal_error");

    private final RestClient http;
    private final ObservationRegistry observations;
    private final MeterRegistry meters;
    private final Map<String, Timer> operationTimers;
    private final Map<String, Counter> operationCounters;

    InventoryClient(
            RestClient inventoryRestClient,
            ObservationRegistry observations,
            MeterRegistry meters) {
        this.http = inventoryRestClient;
        this.observations = observations;
        this.meters = meters;
        this.operationTimers = OUTCOMES.stream().collect(
                Collectors.toUnmodifiableMap(
                        outcome -> outcome,
                        outcome -> Timer.builder(
                                        "integration.client.operation.duration")
                                .tag("dependency", "inventory")
                                .tag("operation", "stock_lookup")
                                .tag("outcome", outcome)
                                .register(meters)));
        this.operationCounters = OUTCOMES.stream().collect(
                Collectors.toUnmodifiableMap(
                        outcome -> outcome,
                        outcome -> Counter.builder(
                                        "integration.client.operations")
                                .tag("dependency", "inventory")
                                .tag("operation", "stock_lookup")
                                .tag("outcome", outcome)
                                .register(meters)));
    }

    StockResponse lookup(String sku) {
        validateSku(sku);

        Observation operation = Observation
                .createNotStarted(
                        "integration.inventory.lookup", observations)
                .lowCardinalityKeyValue("dependency", "inventory")
                .lowCardinalityKeyValue("operation", "stock_lookup");

        Timer.Sample timer = Timer.start(meters);
        String outcome = "internal_error";
        operation.start();

        try (Observation.Scope ignored = operation.openScope()) {
            StockResponse body = http.get()
                    .uri("/v1/stock/{sku}", sku)
                    .retrieve()
                    .body(StockResponse.class);

            if (body == null
                    || body.sku() == null
                    || !sku.equals(body.sku())
                    || body.available() == null
                    || body.available() < 0) {
                throw new IllegalStateException(
                        "Inventory response violates contract");
            }

            outcome = "success";
            return body;

        } catch (RestClientResponseException ex) {
            outcome = classifyStatus(ex.getStatusCode().value());
            operation.error(new IllegalStateException(
                    "HTTP status " + ex.getStatusCode().value()));
            throw ex;

        } catch (ResourceAccessException ex) {
            outcome = "transport_error";
            operation.error(new IllegalStateException(
                    "Outbound transport failure"));
            throw ex;

        } catch (RestClientException ex) {
            outcome = "contract_error";
            operation.error(new IllegalStateException(
                    "Outbound response decoding or contract failure"));
            throw ex;

        } catch (IllegalStateException ex) {
            outcome = "contract_error";
            operation.error(new IllegalStateException(
                    "Inventory response violates contract"));
            throw ex;

        } catch (RuntimeException ex) {
            outcome = "internal_error";
            operation.error(new IllegalStateException(
                    "Internal integration client failure"));
            throw ex;

        } finally {
            operation.lowCardinalityKeyValue("outcome", outcome);
            operation.stop();

            timer.stop(operationTimers.get(outcome));
            operationCounters.get(outcome).increment();
        }
    }

    private static String classifyStatus(int status) {
        if (status == 429) return "http_429";
        if (status >= 500) return "http_5xx";
        if (status >= 400) return "http_4xx";
        return "http_unexpected";
    }

    private static void validateSku(String sku) {
        if (sku == null || !sku.matches("[A-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

This snippet illustrates the lab design; Timer/Counter maps are registered once in the constructor using only allowlisted outcomes. Note:
- `RestClientResponseException` must be caught before `RestClientException`; `ResourceAccessException` also subclasses `RestClientException`, so catch ordering is significant.
- `outcome` is a fixed enum-like set. Never use exception messages, SKUs, raw paths, arbitrary hosts, or request IDs as metric tags.
- Avoid passing raw provider/client exceptions into `Observation.error` if your trace exporter records exception messages/stack events; pass a sanitized placeholder error to mark the span while still propagating the original exception to the caller. Also inspect framework/agent HTTP instrumentation and exporter/collector redaction settings.
- The logical operation `Observation` is created once; `RestClient`'s HTTP observation runs at the transport layer. These two spans/measurements cover distinct boundaries and are not duplicates.
- `Timer.Sample` here starts after `validateSku`, measuring the adapter call from post-validation to domain result. To include validation, start `Observation`/`Timer` before `validateSku`. Framework HTTP timers measure the HTTP request per framework semantics.
- To count invalid input inside operation metrics, move `validateSku` inside the observation; to exclude invalid caller inputs from dependency metrics, keep validation outside and track it at ingress.
- Because `validateSku` runs before `Observation`, invalid inputs trigger zero provider attempts; track business validation metrics at the API ingress layer if needed.
- Never log raw exception messages in production if they may contain URLs, queries, or bodies; log classified error codes/exception classes and a safe trace reference.

### Exercise 1 — Complete the Adapter

1. Implement `InventoryClient` and configure `RestClient` as above.
2. Refactor `Timer`/`Counter` registration so instruments register once.
3. Add configuration properties or constructor configuration for base URL/timeouts as required by your project.
4. Add an absolute operation deadline if callers require a bounded total duration.
5. Verify the response body is deserialized and validated before marking the logical outcome `success`.

**Passing condition:** one successful lookup emits one logical operation `success` and one HTTP request observation; 503/timeout emits one terminal logical failure and creates zero tags containing SKUs or raw URIs.

## 6. Metrics: Attempts, Operations, Latency, and Cardinality

Name metrics clearly by boundary, with explicit units and fixed outcomes.

| Metric | Type | Labels | Meaning |
| --- | --- | --- | --- |
| `http.client.requests` | Framework timer/summary | `method`, URI template, `status`, client name | Transport-level HTTP attempt |
| `integration.client.operations` | Counter | `dependency`, `operation`, `outcome` | Completed logical operation |
| `integration.client.operation.duration` | Timer | `dependency`, `operation`, `outcome` | Logical operation duration |
| `integration.client.retries` | Counter | `dependency`, `operation`, `reason` | Retry attempts if retries enabled |
| `integration.client.inflight` | Gauge | `dependency`, `operation` | In-flight logical/HTTP calls |
| `http.client.pool.pending` | Gauge if transport supports | `dependency`/`pool` | Waiting for pool acquisition |
| `http.client.pool.active` | Gauge if transport supports | `dependency`/`pool` | Active connections/streams |

`http.client.requests` is a standard Spring/Micrometer meter, though exact tags, naming, and availability depend on framework, transport, and version. Always inspect the actual scrape output. Never register your own meter with the same name and override framework semantics.

### Cardinality: Which Tags Are Allowed?

**Good (bounded):**
- `dependency=inventory|payments|catalog`;
- `operation=stock_lookup|authorize|catalog_search`;
- `outcome=success|http_429|http_5xx|transport_error|contract_error`;
- `method=GET|POST`;
- `status=200|404|429|503` when framework uses bounded status tags per policy.

**Never use as metric tags:**
- SKU, `orderId`, `customerId`, arbitrary tenant IDs;
- raw URLs / query strings;
- idempotency keys, trace IDs, span IDs;
- exception messages, stack traces, access tokens;
- request/response bodies or arbitrary provider error text.

Trace IDs belong in controlled trace/log contexts; putting trace IDs in metric labels creates nearly one time series per request. Never do that.

### Exercise 2 — Verify Cardinality

Run lookups for 10,000 distinct SKUs against the mock harness. Confirm the number of meter time series does not grow with SKU count. If the `uri` tag carries a raw path, fix the call to use a URI template and re-verify the exporter output. To investigate a single SKU, use redacted, access-controlled logs/traces—never add SKUs to metrics.

### Separating Provider Errors From Client Errors

- `http_5xx`, `http_429`: HTTP response received from server/gateway.
- `transport_error`: DNS/TCP/TLS/reset/timeout before or during response.
- `contract_error`: response (possibly 2xx) violating schema/domain rules.
- `local_rejected`: limiter/bulkhead/circuit rejected before HTTP send.
- `cancelled`: caller cancelled the operation.
- `fallback`: returned contract-approved fallback result.

An HTTP 503 and a DNS timeout have completely different evidence. Never label an exception as status 503 simply because the provider "seems down".

## 7. Distributed Tracing and W3C Trace Context

Tracing answers "which components did this request pass through, and which step was slow?". When an inbound request carries trace context, `RestClient`'s outbound observation creates a child HTTP client span and propagates context to the provider.

### Tracing Configuration

With Spring Boot + Micrometer Tracing OTel bridge, inject the Boot-configured `RestClient.Builder` so outbound observations link to the current trace. Export traces to an OTLP collector or environment-appropriate exporter.

```text
Incoming request:
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Outbound HTTP:
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-<new-span-id>-01
```

The trace ID stays constant across the trace, while the outbound call receives a fresh span ID. Never manually copy the inbound `traceparent` header verbatim onto outbound requests: instrumentation must create a proper child span context.

### Tracing Does Not Replace Metrics

- Metrics provide counters and histograms across **all traffic** for SLOs.
- Traces are typically sampled; sampled traces explain individual execution paths.
- Never compute error ratios from traces when sampling is incomplete.
- Never turn trace IDs into metric labels.
- If propagation is off or inbound requests lack context, a new trace starts; verify instrumentation and sampling settings.

### Exercise 3 — Verify Trace Propagation

1. Send an inbound request carrying a valid W3C `traceparent` to Order API.
2. Have MockWebServer record outbound request headers.
3. Assert the outbound request carries a `traceparent` with the same trace ID and a different span ID from the inbound parent span.
4. Verify the trace backend displays server span → logical `integration.inventory.lookup` span → HTTP client span (when both logical observation and transport instrumentation are enabled).
5. Disable sampling in tests only for deterministic span assertions; never extrapolate production trace volume from test sampling settings.

Never forward arbitrary caller baggage to external providers. Baggage can leak PII/secrets and inflate headers; strictly allowlist keys, bound sizes, and restrict propagation scope.

## 8. Structured Logs: Diagnostic Value Without Leakage

An operation-completion event can contain:

```json
{
  "event": "outbound_operation_completed",
  "dependency": "inventory",
  "operation": "stock_lookup",
  "outcome": "http_503",
  "duration_ms": 742,
  "attempt_count": 1,
  "http_status": 503,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error_code": "INVENTORY_UNAVAILABLE"
}
```

Safe fields here are fixed dependency/operation names, allowlisted outcomes/error codes, durations, and statuses. Log `trace_id` only if logging policies permit and log storage has proper ACLs and retention. Never log:
- `Authorization`, `Cookie`, Bearer/access/refresh tokens, or client secrets;
- raw URIs with signed queries, SKUs, or order/customer PII;
- request/response bodies, payment data, or raw exception messages;
- full provider headers without redaction.

### Sample SLF4J Structured Event

With SLF4J 2.x, fluent key-value logging emits structured events without concatenating raw URLs or bodies:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

final class InventoryOperationLog {
    private static final Logger log =
            LoggerFactory.getLogger(InventoryOperationLog.class);

    void completed(String outcome, long durationMs, int attemptCount) {
        String traceId = MDC.get("traceId");
        log.atInfo()
                .addKeyValue("event", "outbound_operation_completed")
                .addKeyValue("dependency", "inventory")
                .addKeyValue("operation", "stock_lookup")
                .addKeyValue("outcome", outcome)
                .addKeyValue("duration_ms", durationMs)
                .addKeyValue("attempt_count", attemptCount)
                .addKeyValue("trace_id",
                        traceId == null ? "unavailable" : traceId)
                .log("Outbound operation completed");
    }
}
```

This uses SLF4J 2.x; configure your logging backend to serialize key-value pairs as structured JSON. MDC key names vary by tracing bridge and logger config, so verify `traceId` is populated before relying on it. Never log raw exception messages or headers in this event; emit fixed error codes.

### Exercise 4 — Verify Redaction

Build a test request containing synthetic sensitive markers such as `Bearer TEST_SECRET_DO_NOT_LOG`, a fake cookie, and query `?signature=TEST_SIGNATURE`. Run it through the test harness, capture log output, and assert none of those markers appear. Also assert the emitted event contains `dependency`, `operation`, `outcome`, `duration`, and trace reference. Never use real secrets.

## 9. MockWebServer Test Harness

MockWebServer lets you enqueue responses, delay responses, drop sockets, and inspect actual requests sent by the client. Use it to test the adapter without touching external providers.

### Fixture Setup

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

class InventoryClientIntegrationTest {
    static final MockWebServer server = new MockWebServer();

    SimpleMeterRegistry meters;
    InventoryClient client;

    @BeforeAll
    static void startServer() throws Exception {
        server.start();
    }

    @AfterAll
    static void stopServer() throws Exception {
        server.shutdown();
    }

    @BeforeEach
    void createClient() {
        meters = new SimpleMeterRegistry();

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(1));
        factory.setReadTimeout(Duration.ofMillis(300));

        RestClient rest = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .requestFactory(factory)
                .build();

        client = new InventoryClient(
                rest,
                ObservationRegistry.create(),
                meters);
    }

    private double count(String outcome) {
        var counter = meters.find("integration.client.operations")
                .tags("dependency", "inventory",
                      "operation", "stock_lookup",
                      "outcome", outcome)
                .counter();
        return counter == null ? 0.0 : counter.count();
    }
}
```

This is an adapter-level unit/integration harness; creating `RestClient.builder()` manually here does not verify Spring Boot Micrometer Tracing propagation. Trace propagation requires a Boot auto-configured application context as noted in section 12.

### Each Test Must Enqueue Its Own Responses

MockWebServer stores responses in a queue. Each test enqueues exact responses before calling the adapter; avoid parallel tests sharing one queue without isolated server instances. For concurrency tests, use dedicated servers or explicit request-matching dispatchers.

## 10. Testing Happy Paths, Contracts, and HTTP Errors

### Test 200 + Body + Request Shape

```java
@Test
void returnsValidatedStockAndRecordsSuccess() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"SKU-42","available":12}
                """));

    StockResponse stock = client.lookup("SKU-42");

    assertEquals("SKU-42", stock.sku());
    assertEquals(12, stock.available());
    assertEquals(1.0, count("success"));

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);
    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/v1/stock/SKU-42", request.getPath());
    assertEquals("application/json",
            request.getHeader("Accept"));
}
```

This verifies method, path, headers, and domain payload. Also assert the logical `Timer` count equals 1. Never assert status alone; if the response returns a different SKU or negative availability, the adapter must reject it.

### Test Provider 503

```java
@Test
void recordsProvider5xxSeparatelyFromTransportFailure() {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Content-Type", "application/problem+json")
            .setBody("{\"title\":\"Unavailable\"}"));

    assertThrows(RestClientResponseException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("http_5xx"));
    assertEquals(0.0, count("transport_error"));
}
```

503 produced an HTTP response, so it must never be recorded as a DNS/TCP timeout. Test 429 similarly asserting outcome `http_429`; the `Retry-After` response header can be passed to a policy layer, while the baseline does not retry.

### Test Contract Mismatch and Malformed JSON

```java
@Test
void rejectsMismatchedSku() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"sku\":\"SKU-OTHER\",\"available\":12}"));

    assertThrows(IllegalStateException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("contract_error"));
}

@Test
void malformedJsonIsNotAValidBusinessSuccess() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{"));

    assertThrows(RestClientException.class,
            () -> client.lookup("SKU-42"));

    // Select outcome matching the adapter's exception taxonomy:
    // converter/JSON parse failures must classify as contract_error.
}
```

Exercise: refine exception mapping so malformed JSON classifies as `contract_error` while other configuration/client-side errors carry their own distinct outcomes. Never lump all exceptions under provider outage.

### Exercise 5 — Cardinality and Single Terminal Outcome Tests

- Send 100 distinct SKUs; verify meter IDs vary only across fixed `dependency`/`operation`/`outcome` tags.
- One 503 lookup increments exactly one terminal logical counter.
- Zero HTTP requests are sent when SKU fails validation before the adapter calls `RestClient`.
- When adding retries in the extension exercise, the logical counter increments once per operation while attempt counters and HTTP observations increment per attempt.

## 11. Testing Timeouts, Resets, Body Lifecycle, and Response Size

### Timeout When Provider Sends No Response

```java
@Test
void noResponseBecomesTransportTimeout() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.NO_RESPONSE));

    assertThrows(ResourceAccessException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("transport_error"));
}
```

The 300 ms timeout in the fixture is an illustrative test threshold. On CI, OS/scheduler load varies; pick timeouts well separated from normal delays without being overly tight. Never assert exact elapsed milliseconds; assert error class, outcome counter, and whether the server received the request.

### Connection Reset

```java
@Test
void connectionResetIsNotHttp503() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));

    assertThrows(ResourceAccessException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("transport_error"));
    assertEquals(0.0, count("http_5xx"));
}
```

A socket reset produces no HTTP response status. Depending on when the reset occurs, the server may have already received the request; for POST side effects, never conclude the server didn't process the request solely from a transport exception.

### Slow Response Bodies

Use MockWebServer body throttling or delayed responses to verify timeouts and body completion. Distinguish:
- delayed headers;
- fast headers followed by slow-dripped body;
- mid-body disconnect;
- client cancellation before the body finishes reading.

With synchronous `RestClient`, read-timeout behavior depends on the request factory. With `WebClient`/Reactor Netty, response timeout and publisher timeout differ in semantics; test against your real transport.

### Response Size Limits

A tiny DTO in the lab can be read directly via message converters, whereas production must bound:
- maximum `Content-Length` when present;
- actual bytes read when chunked/streaming;
- decoded bytes after decompression;
- JSON nesting depth and collection sizes;
- memory buffering / converter limits.

If a provider returns an oversized body, fail cleanly with a bounded outcome such as `response_too_large`, close body/connection resources properly, and never let an OOM enforce your size limit. Exercise: add a response-size cap in the request factory/interceptor or use a streaming parser with a byte counter; test an oversized body and confirm the body is closed.

### Transport Test Matrix

| Scenario | Expected result | Metric outcome |
| --- | --- | --- |
| 200 + valid schema | Domain success | `success` |
| 200 + SKU mismatch | Reject response | `contract_error` |
| 200 + malformed JSON | Converter/contract failure | `contract_error` |
| 404 | HTTP response, policy-specific | `http_4xx` |
| 429 + `Retry-After` | HTTP response, quota signal | `http_429` |
| 503 | HTTP response | `http_5xx` |
| DNS/TCP/TLS failure | No HTTP status | `transport_error` or phase-specific |
| `NO_RESPONSE`/read timeout | Timeout | `transport_error`/`response_timeout` |
| Disconnect mid-body | Incomplete body | `transport_error`/`response_incomplete` |
| Body exceeds cap | Reject bounded response | `response_too_large` |
| Caller cancellation | Local cancellation | `cancelled` |
| Limiter/bulkhead rejection | No HTTP sent | `local_rejected` |

## 12. Testing Observation and Trace Propagation

Unit tests using a standalone `ObservationRegistry` only exercise the code path; they do not prove spans are exported. Add a Spring Boot context test with a tracing bridge verifying:
- named logical observation exists;
- `RestClient` outbound HTTP observation is created;
- outbound headers contain `traceparent`;
- the child span shares the trace with the inbound server span;
- error status/events are recorded on HTTP failures;
- no duplicate HTTP spans arise from a custom interceptor duplicating instrumentation.

### Inspecting Requests With MockWebServer

MockWebServer retains received requests:

```java
RecordedRequest recorded =
        server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(recorded);
String traceparent = recorded.getHeader("traceparent");
assertNotNull(traceparent);
assertTrue(traceparent.startsWith("00-"));
```

This is a minimum header-presence assertion. Complete tests must parse `traceparent` per W3C format, verify trace ID and span ID, and inspect an in-memory test span exporter/handler to prove parent-child linkage. Checking only header existence lets malformed values or verbatim copied parent headers slip through.

### Deterministic Testing and Sampling

- In tests, configure a deterministic sampler or in-memory span exporter to avoid collector dependencies.
- Production sampling may be probabilistic; do not expect every request to emit a stored trace.
- Metrics must still record 100% of traffic even when traces are dropped by sampling.
- Verify logs exclude raw bodies/secrets when tracing errors.
- If the framework already instruments `RestClient`, do not add a custom tracing interceptor creating a second HTTP span.

## 13. Prometheus Queries, Dashboards, and Alert Rules

Metrics must answer three on-call questions: are logical operations succeeding, where are attempts failing, and are the client or provider exhausting resources?

Metric names in these examples are lab custom names. For framework HTTP metrics, substitute the exact metric names and tags exported by your runtime version.

### Query 1 — Logical Operation Error Ratio

```promql
sum by (dependency, operation) (
  rate(integration_client_operations_total{
    outcome!="success"
  }[5m])
)
/
sum by (dependency, operation) (
  rate(integration_client_operations_total[5m])
)
```

Pair this query with a volume gate and handle zero denominators / no-data cleanly. Whether `fallback`, `cancelled`, or `local_rejected` counts as an error must follow SLI/business eligibility—never exclude them just to make error rates look prettier.

### Query 2 — Transport HTTP 5xx Ratio

```promql
sum by (client_name, uri) (
  rate(http_client_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (client_name, uri) (
  rate(http_client_requests_seconds_count[5m])
)
```

`http_client_requests_seconds_count` follows typical Prometheus Timer conventions. Spring/Micrometer versions may export different names/tags. Always inspect `/actuator/prometheus` before copying queries; never assume `uri` is a route template rather than a raw path without verifying.

### Query 3 — p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name, uri) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Always aggregate histogram buckets across dimensions before computing quantiles—never average per-pod p95s. Compare against operation timeouts/SLOs; view p95 latency alongside timeout/error/drop rates since timed-out requests may omit completed latency samples.

### Query 4 — Retry Amplification

```promql
sum by (dependency, operation) (
  rate(integration_client_retries_total[5m])
)
/
sum by (dependency, operation) (
  rate(integration_client_operations_total[5m])
)
```

This measures retries per logical operation per the lab metric contract. For total attempts per operation, the numerator must count all attempts (initial + retries) over the same logical operation cohort. Never conflate retry counts with total HTTP attempts.

### Dashboard Panels

| Panel | Visualization | What to look for |
| --- | --- | --- |
| Logical operation volume | Rate | `success`, `http_429`, `http_5xx`, `transport`, `contract` |
| Logical error ratio | Time series | Error ratio + minimum volume gate |
| HTTP status distribution | Stacked rate | 2xx/4xx/429/5xx |
| Latency | p50/p95/p99 | Logical duration and HTTP attempt duration separated |
| Retry amplification | Ratio + count | Attempts/operation, retry budget rejections |
| Connection pool | Active/pending/idle | Acquire wait, saturation |
| Circuit breaker | State timeline | `CLOSED`/`OPEN`/`HALF_OPEN` |
| Rate limiter | Granted/rejected | Per-dependency quota pressure |
| Tracing | Exemplars/trace links | Sampled slow/error paths |
| Business state | Gauge/age histogram | `UNKNOWN` backlog, reconciliation age |

### Illustrative Alert Rules

```yaml
groups:
  - name: inventory-client
    rules:
      - alert: InventoryClientHighLogicalErrorRate
        expr: |
          (
            sum(rate(integration_client_operations_total{
              dependency="inventory",
              outcome=~"http_5xx|transport_error|contract_error"
            }[5m]))
            /
            sum(rate(integration_client_operations_total{
              dependency="inventory"
            }[5m]))
          ) > 0.02
          and
          sum(rate(integration_client_operations_total{
            dependency="inventory"
          }[5m])) > 1
        for: 5m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: Inventory client logical errors are elevated
          runbook: https://runbooks.example/inventory-client

      - alert: InventoryClientRetryAmplification
        expr: |
          (
            sum(rate(integration_client_retries_total{
              dependency="inventory"
            }[5m]))
            /
            sum(rate(integration_client_operations_total{
              dependency="inventory"
            }[5m]))
          ) > 0.25
        for: 10m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: Inventory retry rate is elevated
```

The 2%, 1 op/s, 0.25 retry ratio, and `for` windows are illustrative examples. Calibrate against real SLOs, traffic eligibility, low-traffic behavior, multi-window burn rates, and real owners. These alerts do not replace telemetry-health alerts: if scraping/exporting fails, expressions go `no data` rather than zero errors.

### Exercise 6 — Build a Dashboard and Alerts

1. Export Prometheus metrics from a test/staging app.
2. Verify actual metric names and label keys.
3. Build panels for logical operations, HTTP attempts, p95/p99, statuses, retries, pools, and circuit state.
4. Inject a `200 → 503 → 429` sequence in the test namespace.
5. Verify the dashboard reflects statuses/outcomes accurately and alerts fire only when volume and duration gates are met.
6. Shut down the test scraper/exporter and verify a dedicated telemetry alert fires or panels show `No data`.

## 14. Diagnostic Workflow: From Symptom to Root Cause

When Inventory lookups slow down or fail, never raise timeouts or retries before identifying the phase. Use this table to map symptoms to evidence.

| Symptom | Evidence to inspect | Likely root cause | First action |
| --- | --- | --- | --- |
| Rising HTTP 503 | status, provider request IDs, provider health | Provider/origin/proxy unavailable | Shed optional traffic, bounded retries, contact provider |
| Rising HTTP 429 | `Retry-After`, quota scope, account | Rate/quota exceeded | Throttle per account, honor `Retry-After` |
| Transport timeouts, no status | DNS/connect/TLS/read phase, socket metrics | Network, silent provider, or tight client timeout | Isolate phase; never label HTTP 5xx |
| Rising pool pending | active/max/pending, response duration, stream close | Pool exhaustion/leak/slow downstream | Inspect body lifecycle, concurrency, admission |
| Rising p95 with low 5xx | timeouts, slow-call rate, body sizes, pool | Slow provider or client-side queueing | Compare logical vs. attempt latency |
| Rising CPU/GC | allocations, JSON sizes, logging, compression | Decode/buffering/serialization pressure | Profile payloads/allocations; cap/stream |
| Broken traces | inbound/outbound `traceparent`, instrumentation | Unmanaged builder, lost context | Inject Boot builder, test propagation |
| Rising metric cardinality | label values, URI tags | Raw paths/IDs/exception messages in tags | Remove high-cardinality tags |
| HTTP 200 with business failures | response schema, SKU/account match | Contract drift / mismatched data | Count `contract_error`, quarantine bad payloads |
| Missing metrics | scrape targets, exporter health, rule eval | Telemetry pipeline outage | Separate no-data alert; never assume zero failures |

### Quick Decision Tree

```mermaid
flowchart TD
    A["Alert: inventory lookup failures/latency"] --> B{"HTTP response received?"}
    B -->|Yes| C{"Which status?"}
    C -->|429| R["Check quota + Retry-After; reduce admission"]
    C -->|5xx| S["Check provider/proxy; breaker + bounded retry"]
    C -->|2xx| V["Check body/schema/business validation"]
    C -->|4xx| Q["Check caller/credential/route contract"]
    B -->|No| D{"Which phase?"}
    D -->|DNS/TCP/TLS| N["Check resolver, egress, certificates/trust"]
    D -->|Pool acquire| P["Check active/pending, concurrency, leaks"]
    D -->|Response/read| T["Check provider latency, body size, read timeout"]
    D -->|Unknown| O["Use traces + transport metrics; keep error class unknown"]
    R --> Z["Verify goodput, pool, and quota recovery"]
    S --> Z
    V --> Z
    Q --> Z
    N --> Z
    P --> Z
    T --> Z
    O --> Z
```

### Runbook for Slow Providers

1. Identify dependency, operation, environment, and region.
2. Compare logical operations against HTTP attempts; compute retries/operation.
3. Separate 429/5xx from transport errors; pinpoint any timeout phase.
4. Inspect pool active/pending, request/response bytes, CPU/GC, and in-flight counts.
5. Open sampled slow/error traces; compare logical spans against HTTP client spans.
6. Verify body release/cancellation cleanup, retry ownership, deadlines, and provider quotas.
7. Mitigate per contract: throttle admission, shed optional calls, trip breakers, or serve approved stale cache.
8. For `UNKNOWN` writes, reconcile by operation/idempotency key—never emit a duplicate side effect.
9. Confirm recovery across goodput, latency, queues/pools, error ratios, and business backlogs.

## 15. Layered Fault-Injection Experiments

Run experiments in a test namespace with MockWebServer, never against real providers.

| Run | Fault | Signal that must change | What must not happen |
| --- | --- | --- | --- |
| F0 | Happy path 200 | `success` + HTTP 2xx | Duplicate observations |
| F1 | 429 | `http_429` + `Retry-After` visible | Immediate retry ignoring header |
| F2 | 503 | `http_5xx` | Recorded as transport timeout |
| F3 | `NO_RESPONSE` | Transport timeout | Fake HTTP status assigned |
| F4 | Disconnect mid-body | Incomplete response | Partial body parsed as success |
| F5 | Malformed JSON | Contract/client conversion error | Logical success |
| F6 | SKU mismatch | `contract_error` | Full body logged |
| F7 | Oversized body | `response_too_large` | OOM from unbounded buffering |
| F8 | Slow body | Full-body/operation latency rises | Measure headers and declare complete |
| F9 | Trace context | `traceparent` child span | Verbatim copy of parent span ID |
| F10 | 10k distinct SKUs | Stable metric series count | Series growing with SKUs |
| F11 | Exporter down | Telemetry alert / no data | No-data treated as zero failures |

### Execution Order

- Start with F0 to validate the harness and baseline.
- Enable one fault at a time while keeping request mix and timeouts constant for comparison.
- Capture both metrics and traces; verify structured logs using synthetic secret markers.
- After every fault, send a valid request through the same client to confirm pools/buffers were released.
- Re-run the suite after enabling retries, rate limiters, or circuit breakers; check attempt counts and logical counts separately.
- Record environment, dependency versions, test fixtures, timeouts, sample counts, and limits.

### Exercise 7 — Comparing Two Measurement Runs

Run 100 consecutive lookups:
- Run A: provider always returns 200 in 20 ms.
- Run B: 90% return 200 in 20 ms, 10% return 503; baseline with no retries.

Compare:
- logical operations = 100 in both runs;
- HTTP attempts = 100 in both runs;
- success/error counters;
- p50/p95/p99 latencies;
- trace spans carrying accurate statuses/errors;
- provider 5xx ratio vs. logical error ratio.

Then enable at most one 503 retry in a test-only adapter. Run C may produce more than 100 HTTP attempts while keeping logical operations at 100. Evaluate how much goodput improves, how latency/deadlines shift, and whether attempts/operation stay within retry budgets.

## 16. Capstone Diagnostic Case: Rising p99, Low 5xx, High Pool Pending

Suppose a test/staging dashboard shows:

| Signal | Baseline | During incident |
| --- | ---: | ---: |
| Logical operations/s | 80 | 80 |
| HTTP 5xx ratio | 0.2% | 0.3% |
| Client timeout ratio | 0.1% | 4.0% |
| Logical p95 | 180 ms | 1,400 ms |
| Pool active | 20/80 | 80/80 |
| Pool pending | 0 | 140 |
| Average attempts/operation | 1.00 | 1.00 |
| Response size p95 | 16 KiB | 1 MiB |
| Client CPU | 35% | 88% |
| GC pause p95 | 8 ms | 90 ms |

### Questions

1. Why did the 5xx ratio stay nearly flat while user-visible failures rose?
2. Which evidence shows the client/pool or response processing is the bottleneck?
3. Which trace spans help separate pool wait, HTTP response, and body processing?
4. Should max connections immediately be raised from 80 to 500?
5. Should timeouts be retried to boost the success ratio?
6. Which follow-up experiment isolates response size from concurrency?
7. Which metrics should be added if the framework does not expose pool acquire wait?
8. How do you confirm a large response body does not hold a connection after caller cancellation?

### Diagnostic Analysis Guide

- 5xx counts HTTP 5xx responses only. Client timeouts often occur without an HTTP status, leaving 5xx flat while user-visible failures climb.
- Pool active maxed at 80/80 with 140 pending, rising timeouts, response size p95 jumping from 16 KiB to 1 MiB, and spiking CPU/GC all point to pool/queue occupancy combined with heavy body processing.
- Inspect the logical operation span alongside the outbound HTTP client span; if the transport does not instrument pool acquisition, add transport pool metrics or custom acquire timing. Compare time-to-headers against full-body completion.
- Never raise connections blindly. First evaluate provider capacity, pool lifecycle, concurrency, response body sizes, and client CPU/GC; enlarging the pool pushes more load upstream.
- Never retry timeouts by default. That amplifies load—especially when operations hold connections long or perform POST side effects.
- Hold RPS/concurrency constant while sweeping response sizes (16 KiB / 256 KiB / 1 MiB); then hold size constant while sweeping concurrency. Record planned/started/completed for every run.
- Add pool active/idle/pending/acquire-timeout metrics if supported by the transport; otherwise instrument admission semaphores and request lifecycles.
- After cancellation, assert publishers/streams terminated, buffers released, pool pending dropped, and a subsequent valid request completes on the same client. Check that no orphaned background futures/subscriptions linger.

## 17. Extending to WebClient and JDK HttpClient

The main lab uses `RestClient` for a straightforward synchronous flow. When switching transports, keep the exact **contract, metric taxonomy, trace boundaries, and test scenarios** while swapping request execution and transport-specific metrics.

### WebClient

Inject `WebClient.Builder` from Spring Boot to inherit observation customizers:

```java
@Configuration
class InventoryReactiveConfiguration {
    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            InventoryProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .build();
    }
}
```

A reactive GET can be written as:

```java
Mono<StockResponse> lookupReactive(
        WebClient client, String sku) {
    return client.get()
            .uri("/v1/stock/{sku}", sku)
            .retrieve()
            .bodyToMono(StockResponse.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Empty inventory body")))
            .timeout(Duration.ofSeconds(2))
            .filter(body -> sku.equals(body.sku())
                    && body.available() != null
                    && body.available() >= 0)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Invalid inventory contract")));
}
```

- Boot-configured `WebClient` emits HTTP observations/traces when an observation registry and tracing bridge are enabled.
- Publisher timeouts do not distinguish pool acquire, connect, response headers, and body reads on their own; pair with Reactor Netty transport metrics.
- When streaming `DataBuffer`s, release buffers cleanly and hold resource permits until body completion or cancellation cleanup.
- Never call `block()` on the Netty event loop.
- Never add a filter creating duplicate spans when the framework/agent already instruments calls.

### JDK HttpClient

JDK `HttpClient` provides transport and async execution. Raw JDK clients do not emit Spring `RestClient`/`WebClient` Micrometer observations out of the box; verify Java agent instrumentation or wrap boundaries explicitly.

```java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .version(HttpClient.Version.HTTP_2)
        .build();

URI uri = UriComponentsBuilder.fromUriString(baseUrl)
        .pathSegment("v1", "stock", sku)
        .build()
        .encode()
        .toUri();

HttpRequest request = HttpRequest.newBuilder()
        .uri(uri)
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = transport.send(
        request, HttpResponse.BodyHandlers.ofString());
```

This snippet illustrates synchronous transport only; import `org.springframework.web.util.UriComponentsBuilder` to construct path segments and encode SKUs safely. Production should use a body handler bounded to the expected response size (`ofString` materializes the body). `HttpRequest` timeout does not replace an absolute logical deadline across retries/backoff. With raw JDK clients, add logical `Observation`/`Timer` wrappers, outcome classification, verified W3C propagation instrumentation, and MockWebServer tests.

### Comparing Instrumentation Boundaries

| Client | HTTP instrumentation | Transport metrics | What to verify |
| --- | --- | --- | --- |
| Spring `RestClient` | Spring/Micrometer observation when builder is auto-configured | Depends on request factory | URI template, status, duration, `traceparent` |
| Spring `WebClient` | Spring/Micrometer observation when builder is auto-configured | Reactor Netty metrics if enabled | Pool acquire, active/pending, response/body semantics |
| Raw JDK `HttpClient` | Requires agent/instrumentation or custom observation | Custom or agent/transport telemetry | HTTP spans, propagation, full-body timing |

Never benchmark the three clients against each other from a single run when connection pools, HTTP versions, TLS, body handling, concurrency, and timeouts differ. This exercise focuses on observability and testing; benchmarking requires its own controlled workload manifest.

## 18. Final Assignment, Rubric, and Diagnostic Answers

### Final Assignment — Delivering an Operable Client

Complete these deliverables in your lab project:

| Deliverable | Contents | Evidence |
| --- | --- | --- |
| D1 — Adapter | `InventoryClient` with URI templates, timeouts, and body validation | Unit/integration tests |
| D2 — Metrics | Attempts vs. logical operations, fixed outcomes, latency histograms | Prometheus scrape output |
| D3 — Tracing | Inbound → logical operation → outbound HTTP child span | Trace screenshot / exported span test |
| D4 — Logs | Structured events with outcome/latency/trace ref; redacted secrets | Captured log + redaction test |
| D5 — Fault tests | 200/404/429/503/timeout/reset/malformed/oversized | JUnit test report |
| D6 — Dashboard | Volume, errors, p95/p99, retries, pool, circuit | Dashboard export/image |
| D7 — Runbook | Symptom → evidence → safe mitigation → recovery | Runbook markdown |
| D8 — Diagnosis | Analysis of rising p99 / high pool pending case | One-page incident note |

### Grading Rubric

| Criterion | Points | Passing bar |
| --- | ---: | --- |
| Contract/adapter correctness | 15 | Accurate URI template, status, schema, timeouts |
| Metrics taxonomy/cardinality | 20 | Attempts/logical separated; bounded labels; no double counting |
| Trace propagation | 15 | W3C trace context and parent-child spans verified |
| Log privacy | 10 | Zero tokens/bodies/PII leaked; sufficient diagnostic fields |
| Fault-injection tests | 20 | HTTP/transport/contract/cancellation tests with assertions |
| Dashboard/alerts | 10 | Queries match real metrics; volume gate and no-data policy |
| Runbook/diagnosis | 10 | Phase diagnosis, mitigations, and recovery checks |
| **Total** | **100** | |

**Automatic fail regardless of score:** metrics contain credentials/PII/raw IDs; an HTTP timeout is assigned a fake 503 status; a malformed response counts as success; or a write retry creates a new idempotency key when the prior outcome was unknown.

### Answers to the Section 16 Diagnostic Case

1. HTTP 5xx counts only responses returning 5xx statuses. Client timeouts receive no response, leaving 5xx flat while user-visible failures climb.
2. Active pool maxed at 80/80, 140 pending, rising timeouts, response size p95 jumping from 16 KiB to 1 MiB, and spiking CPU/GC all point to queue/pool saturation combined with body-processing pressure.
3. Inspect the logical operation span and outbound HTTP client span; if pool acquisition is uninstrumented, add transport pool metrics or custom acquire timing. Compare time-to-headers with full-body completion.
4. Do not raise max connections immediately. First verify provider capacity, pool lifecycle, concurrency, response body sizes, and client CPU/GC; enlarging the pool can flood the provider.
5. Do not retry timeouts by default. Retrying amplifies load and is unsafe for write operations. Retry only when transient, safe, within deadline/budget, and allowed by limiters/circuits.
6. Hold RPS/concurrency constant while sweeping response sizes (16 KiB / 256 KiB / 1 MiB); then hold size constant while sweeping concurrency. Record planned/started/completed per run.
7. Pool active/idle/pending/acquire-timeout, in-flight requests, body bytes, response read duration, and cancellation/release metrics. If the transport omits pool metrics, instrument admission semaphores and request lifecycles.
8. After cancel, assert publishers/streams terminated, buffers released, pool pending dropped, and a subsequent valid request completes via the same client. Confirm zero lingering background futures/subscriptions.

### Extension Exercises

**A. Observable Retries:** add at most one GET retry on 503; never retry 401/403/TLS trust/contract errors. Record attempt outcomes separately while emitting one terminal logical outcome, tracking backoff and deadline.

**B. Retry-After:** test delta-seconds and HTTP-dates; if wait exceeds remaining deadline, do not retry synchronously. Never retry earlier than the provider's requested minimum delay.

**C. Circuit Breaker:** add `CLOSED`/`OPEN`/`HALF_OPEN`; test failure thresholds, minimum calls, permitted probes, and fail-fast on `OPEN`. Local limiter rejections must not count as provider failures.

**D. Rate Limiting:** add a token bucket per dependency/account; test bursts, refills, and multiple replicas. Prove per-process quotas do not exceed global quotas across replicas.

**E. Trace Exemplars:** if your registry/exporter supports exemplars, link histogram buckets to sampled traces without putting trace IDs into metric labels.

## 19. Acceptance Checklist and References

### Acceptance Checklist

- [ ] Adapter uses URI templates and a reused `RestClient`/`WebClient`.
- [ ] HTTP transport observations and logical operation observations have distinct boundaries.
- [ ] HTTP attempt counts are never conflated with logical operation counts.
- [ ] Outcome taxonomy separates HTTP statuses, transport errors, contract errors, cancellations, and local rejections.
- [ ] Metric tags come strictly from a bounded `dependency`/`operation`/`outcome` allowlist; zero SKUs, user IDs, raw URIs, trace IDs, or exception messages.
- [ ] Timers/histograms measure exact boundaries and are read alongside error/timeout fractions.
- [ ] W3C `traceparent` propagates; outbound spans are child spans, never verbatim copies of parent span IDs.
- [ ] Trace sampling is never used as an SLO denominator.
- [ ] Structured logs carry error codes, durations, dependency/operation, and controlled trace references.
- [ ] `Authorization`, `Cookie`, tokens, signed queries, request/response bodies, and PII never appear in logs.
- [ ] MockWebServer tests cover 200, 4xx/429, 503, timeouts, resets, malformed JSON, and incomplete bodies.
- [ ] Response size caps / decoded byte limits are enforced for large payloads.
- [ ] Cancellation and stream cleanup release bodies, buffers, and pool permits.
- [ ] PromQL queries use metric names and tags verified from actual scrape outputs.
- [ ] Histogram buckets are aggregated prior to `histogram_quantile`.
- [ ] Alerts enforce volume gates, sustained windows, owners/runbooks, and telemetry no-data alerts.
- [ ] Runbook separates provider statuses, DNS/TCP/TLS, pool acquire, response/body, and contract validation.
- [ ] After fault injection, a subsequent valid request succeeds and metrics/traces do not duplicate.
- [ ] If retries are enabled, they enforce a single retry owner, attempt caps, deadlines, budgets, jitter, and idempotency/reconciliation policies.

### References

- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer meters, metric export, and histogram configuration.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, sampling, and context propagation.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html) — Observation API and instrumentation boundaries.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` builder, request factories, and response handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client and body handling.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation lifecycle, conventions, and handlers.
- [Micrometer — Metrics](https://docs.micrometer.io/micrometer/reference/concepts.html) — counters, timers, tags, and cardinality.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — propagating trace context across services.
- [W3C Trace Context](https://www.rfc-editor.org/TR/trace-context/) — `traceparent`/`tracestate` wire format.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/) — HTTP client span/metric attributes.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — buckets, quantiles, and aggregation.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, and `absent` functions.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — rule expressions, `for`, labels, and annotations.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fixtures, delayed responses, and socket policies.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `WebClient` transport, connection pools, and metrics.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP transport, timeouts, and asynchronous requests.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors, and saturation.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — SLO-based alerting and error budgets.
