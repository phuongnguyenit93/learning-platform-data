# Dependency Recovery and Restored Processing Capability

## 1. The Problem: A Dependency Coming Back Does Not Mean the System Has Recovered

An ordering application uses PostgreSQL to store orders, Kafka to emit events, Redis for caching, and an HTTP client to call pricing or payment services. When a dependency suffers an outage, users may see HTTP 503s, jobs stall, or consumers accumulate backlog. Seconds later the dependency accepts connections again; dashboards turn green. Yet the application may still:

- Hold connection pools full of stale, invalid connections.
- Have a circuit breaker stuck in OPEN without letting probe requests through.
- Mark a message as processed even though the database transaction never committed.
- Miss events while the consumer was stopped, or keep a backlog that never drains.
- Serve stale cache data, return fake fallback successes, or leave a Saga stuck compensating.
- Resend an HTTP POST without an idempotency key and create two side effects.
- Resume working only after an application restart, violating self-healing requirements.

Therefore, **dependency recovery** means the external resource is able to serve requests again, whereas **application recovery** means the application genuinely restores correct processing on the paths the business requires. The two are related, not equivalent.

In the **Errors and Resilience** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal is to design integration tests verifying real interactions among APIs, services, databases, messaging, and external dependencies. This lesson applies that mindset using **JUnit 5, Spring TestContext, Spring Boot, Testcontainers, WireMock, fixtures, transactions, and data isolation** to build CI-stable suites.

**Principle:** a recovery test must prove the full arc: **before fault → during fault → after dependency recovery → application processes successfully again**, while verifying requirements on data, retries, idempotency, and backlog. Asserting only that the dependency returns HTTP 200 or `SELECT 1` is not enough.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish startup dependency unavailability, runtime interruption, and post-fault recovery.
2. Describe a recovery contract by business capability rather than health check status alone.
3. Verify timeouts, bounded retries, backoff, circuit breakers, half-open probes, and bulkheads.
4. Detect stale broken connections, stale sessions, transaction rollbacks, and pools failing to recover.
5. Test HTTP dependency recovery with a real client and WireMock on a dynamic port.
6. Test PostgreSQL reconnection and new business writes after a controlled outage.
7. Test Kafka consumers draining backlog, committing offsets properly, and avoiding duplicate side effects.
8. Design negative tests for unknown outcomes, duplicate requests, and incomplete recovery.
9. Use fault injection, readiness barriers, Awaitility, and resource isolation to reduce flaky tests.
10. Collect evidence across APIs, DB, brokers, dependency journals, and metrics rather than logs alone.

## 2. Five Recovery Milestones to Observe Independently

```mermaid
flowchart TD
    A["Dependency healthy"] --> B["Dependency interrupted"]
    B --> C["Application detects fault\nand limits impact"]
    C --> D["Dependency responds again"]
    D --> E["Client/pool/breaker/listener\npermits retry/reprocessing"]
    E --> F["New requests or events\nprocessed successfully"]
    F --> G["Data accurate, no duplicates\nbacklog converges"]
```

| Milestone | Evidence | Not Yet Proven |
|---|---|---|
| 1. Dependency fails | WireMock returns 503; network cut; DB query fails | Application detected the fault |
| 2. Application reacts | HTTP 503/504; retry/backoff; breaker OPEN; job RETRY_PENDING | Dependency has recovered |
| 3. Dependency returns | Stub returns 200; DB accepts connections; broker accepts commands | Application can use it again |
| 4. Processing retries | Request flows through client/pool; consumer polls again | Mutation committed |
| 5. Business converges | DB readback, outbox/event, offset, accurate result, no duplicates | All other topologies tested |

A complete test should pick a specific **completion boundary**. For a price GET, HTTP 200 and valid JSON after provider recovery may suffice. For placing an order, you also need committed PostgreSQL rows, idempotency, and event/outbox verification. For Kafka, prove the event was consumed, the DB effect appeared, and the group offset advanced per policy.

### Recovery Deadlines Differ from Single-Request Timeouts

- **Connect timeout:** time allowed to establish a connection to the dependency.
- **Read/response timeout:** time allowed waiting for a response after connecting/sending.
- **Retry backoff:** delay between attempts.
- **Circuit breaker wait duration:** time spent in OPEN before allowing HALF_OPEN or probes.
- **Recovery objective:** maximum acceptable time from when the dependency returns until the use case succeeds again.
- **Backlog drain objective:** time for queued work to clear or drop below an acceptable threshold.

Do not arbitrarily sum timeouts as a substitute for assertions; define meaningful deadlines from contracts/SLOs and measure with monotonic clocks where appropriate.

## 3. Classifying Outages: Startup, Runtime, and Recovery

| Category | Example | Test Objective |
|---|---|---|
| Startup unavailable | PostgreSQL not accepting connections when Spring Boot creates DataSource | App fails fast or waits per startup policy; do not confuse with runtime resilience |
| Runtime hard outage | Container stopped, proxy drops TCP | Bounded timeout; request threads do not hang forever |
| Runtime soft outage | HTTP 503, 429, gRPC UNAVAILABLE | Proper error mapping, policy-compliant retries |
| Flapping | 200 → 503 → 200 → 503 repeatedly | No retry storm; breaker/health do not oscillate dangerously |
| Partial degradation | GET works, POST fails; one broker partition slow | Evaluate each capability individually |
| Latency spike | Provider responds after client timeout | Do not duplicate mutating requests when outcome is unknown |
| Stale connection | DB/socket closed while pool still considers it alive | Pool opens fresh connections and succeeds after recovery |
| Auth/secret rotation | Provider rotates credentials/certs | Recovers after valid refresh without leaking secrets |
| Schema/contract change | Provider returns incompatible payload | Do not treat HTTP 200 as processing success |
| Recovery under backlog | Thousands of queued events | Consumer resumes and drains backlog without data loss |

**Real outages** must be injected **after the system is ready** if you are testing runtime recovery. Starting a test with the dependency down tests initialization behavior; that test does not prove pools, breakers, or consumers recover after previously working.

## 4. Building a Recovery Contract per Capability

Before writing tests, define explicitly:

| Question | Example Answer for Order API |
|---|---|
| Which dependencies can fail? | Pricing HTTP API, PostgreSQL, Kafka, Redis |
| Which capabilities strictly depend on them? | POST order must commit DB; GET catalog can use cache |
| What is returned during outage? | 503 with code `PRICING_UNAVAILABLE`, no order created |
| Is there a fallback? | GET catalog may use stale cache up to 60s per policy |
| When dependency returns? | New valid requests succeed within 10s; no restart needed |
| What happens to pending work? | Outbox/Kafka drained without skipping offsets |
| Is idempotency required? | `RequestId` stays fixed across retries; single order created |
| If outcome is unknown? | Query status by `requestId` before resending the operation |
| Where is recovery verified? | HTTP, PostgreSQL readback, event journal, group offsets |
| Who is alerted if recovery fails? | Clear incident/metric signals, no false greens |

Do not apply one recovery contract to every endpoint. A GET may be safely retried; a payment charge or ticket reservation requires idempotency/reconciliation. A cache outage may permit degraded mode, whereas a database outage blocks mutations from completing.

## 5. Timeouts Are the First Boundary of Resilience

If an HTTP client lacks proper timeouts, calls to a hanging dependency hold threads/connections too long and exhaust server resources. For JDBC, connection acquisition timeout and query timeout serve distinct roles; for Kafka, poll/heartbeat/request timeouts carry separate semantics.

### HTTP Client Configuration Example

With Spring Boot 3.x and Spring Framework 6.x, configure `RestClient` with a `ClientHttpRequestFactory` supporting explicit timeouts:

```java
@Configuration(proxyBeanMethods = false)
class PricingClientConfiguration {

    @Bean
    RestClient pricingRestClient(
            RestClient.Builder builder,
            @Value("${pricing.base-url}") String baseUrl) {

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2));
        factory.setReadTimeout(Duration.ofSeconds(3));

        return builder
            .requestFactory(factory)
            .baseUrl(baseUrl)
            .build();
    }
}
```

**Versions/APIs:** timeout setter signatures and request factories vary across Spring Framework versions. Verify your exact version, HTTP client implementation, proxies, and actual timeout enforcement. Setting a connect timeout does not replace a read timeout. A request timeout also does not guarantee the provider never processed the request.

### What Must Be Checked

- During an outage, error responses return within a bounded deadline.
- Threads are not all blocked by accumulating waiting requests.
- Connections are not leaked and tasks are not held indefinitely after timeout.
- When the provider returns, the same application/client bean handles new requests successfully.
- Timeouts translate to contract errors without exposing stack traces or internal hostnames.

## 6. Bounded Retries: Recover Instead of Amplifying the Outage

Retries overcome transient errors, but can amplify traffic onto a newly recovering dependency.

| Policy | Meaning | Must Test |
|---|---|---|
| Max attempts | Do not retry indefinitely | Call count stays within limit |
| Exponential backoff | Increase interval between retries | Avoid synchronized bursts |
| Jitter | Spread retry timing across clients | Limit thundering herd |
| Retryable statuses | E.g., 503 or 429 per contract | Do not retry all 4xx |
| Overall deadline | Cap the entire operation | Stay within SLO even with per-request timeouts |
| Retry budget | Limit total retries under heavy load | Avoid exhausting all connections |
| Idempotency policy | Keep key stable for mutations | Avoid duplicate effects |
| `Retry-After` | Honor server guidance if supported by policy | Avoid pointless early calls |

### Bad Retry Pattern

```java
while (true) {
    try {
        return provider.submitPayment(request);
    } catch (Exception e) {
        // Immediate loop, no deadline, no idempotency.
    }
}
```

Issues: infinite loop, swallows cancellation, retries business declines, increases load, and can double-charge.

### Correct Mindset

```text
1. Classify failure: transient / permanent / outcome unknown.
2. Check action idempotency and remaining budget.
3. Wait using bounded backoff + jitter.
4. Retry with the same operation key when allowed.
5. If budget exhausted: expose retry-pending/failure state.
6. Upon recovery: reconcile and complete from durable state.
```

**Do not use fixed `Thread.sleep` as a test readiness strategy.** In tests, observe attempt counts and final state within a deadline; for retry schedulers, inject a test clock to compress wait times without altering production semantics.

## 7. Timeout After POST: Dependency Recovered, Outcome Still Unknown

Suppose the payment provider received `POST /authorize` and created an authorization, but the response was lost. The client times out; later the provider recovers.

Two different behaviors:

| Behavior | Risk |
|---|---|
| Resend POST with a new idempotency key | May create two authorizations |
| Query by `operationId` or retry with the same idempotency key | Retrieves the already-executed result, avoiding a second effect |

Contract example:

```http
POST /authorizations HTTP/1.1
Idempotency-Key: order-42:authorize:v1
Content-Type: application/json

{"orderId":"order-42","amount":125000}
```

On timeout, mark `OUTCOME_UNKNOWN`. Once upstream recovers:

1. Query the transaction/authorization by idempotency key or external reference if supported.
2. If the provider confirms creation, record the reference without creating a new one.
3. Only if confirmed not executed, retry with the **same key and payload** per provider contract.
4. If still indeterminate, keep the state requiring reconciliation/manual review.
5. Verify DB audit/outbox and downstream events produce no double effects.

**Note:** idempotency is not built into every provider. Fake servers in tests must simulate the real provider's semantics; do not assume merely sending the header makes a provider deduplicate.

## 8. Circuit Breaker: CLOSED, OPEN, and HALF_OPEN

Circuit breakers use recent failure data to fail fast on some requests instead of piling load onto an unhealthy dependency.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed / test calls permitted
    HALF_OPEN --> CLOSED: permitted calls successful
    HALF_OPEN --> OPEN: permitted calls fail
```

| State | Meaning | Test Objective |
|---|---|---|
| CLOSED | Calls allowed; breaker measures outcomes | Errors recorded accurately, threshold works |
| OPEN | Calls fail fast | Upstream receives no blocked requests |
| HALF_OPEN | Limited trial calls permitted | Recovery probes actually reach upstream |
| CLOSED after recovery | Normal traffic allowed | New requests succeed, metrics/state accurate |

### 8.1. Avoiding "Dependency Green Yet Requests Still Fail"

Right after the provider returns, the breaker may still be OPEN per configuration. Tests must not conclude "recovery finished" merely because calling the provider directly returns 200. Wait for the transition mechanism and **send calls through the application adapter**, then verify the breaker closes once enough probes succeed.

### 8.2. Illustrative Resilience4j Configuration

```yaml
resilience4j:
  circuitbreaker:
    instances:
      pricing:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 8
        minimumNumberOfCalls: 4
        failureRateThreshold: 50
        waitDurationInOpenState: 3s
        permittedNumberOfCallsInHalfOpenState: 2
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

Configuration takes effect only when the project integrates the proper Resilience4j Spring Boot starter/dependencies, annotations/decorators, and registry. Do not assume Spring Boot activates breakers from YAML keys alone.

### 8.3. Testing State Transitions

```text
Given: breaker CLOSED, real adapter calls provider fake over HTTP.
When: fail enough calls under configured threshold/window.
Then: breaker OPEN, rejected calls do not hit provider.

When: provider switches to healthy response.
And: open-state wait/transition policy permits probe.
Then: HALF_OPEN calls reach provider, succeed.
And: breaker becomes CLOSED after required successful probes.
And: later business requests succeed without restarting application.
```

If a test calls the test-only API `transitionToHalfOpenState()` to skip waiting, it proves only HALF_OPEN handling—**not** automatic transition after the wait duration. Keep at least one test verifying real wait-based transition if the system relies on it.

### 8.4. Shared State Between Tests

A singleton breaker registry accumulates state/metrics. If tests run in parallel within the same context, another test can unexpectedly trip the breaker OPEN. Isolate by test class/instance/name or reset via supported APIs within a clear scope. Avoid overusing `@DirtiesContext` when a lighter reset exists.

## 9. Bulkheads, Rate Limiting, and Fallbacks During Recovery

Right when a provider comes back online, thousands of clients may retry simultaneously. Without concurrency bounds, recovery can trigger a second outage.

### Bulkhead

Limits concurrent calls to a dependency so it cannot exhaust all server threads or DB connections. Test:

- When upstream is slow, active calls stay within the limit.
- Excess calls receive fast rejection or degraded responses.
- After recovery, slots are released and new requests execute.
- Errors never leak semaphores/permits.

### Rate Limiter

Limits calls per time window to prevent retry storms. Tests should not depend on exact millisecond scheduling; assert across an appropriate measurement window.

### Fallback

A fallback may let a price GET show a cached price, but is dangerous if a payment POST returns `200 OK` when the payment was never processed.

**Distinguish two outcomes:**

- **Degraded success:** returns fallback per contract, explicitly marking `source=cache` or `stale=true`.
- **Dependency restored:** requests hit the real dependency and fresh data is processed successfully.

Recovery tests must verify the result source, not just HTTP 200. If errors persist while a fallback returns 200, metrics/health should still reflect dependency degradation.

## 10. Connection Pools and Stale Resources After Outage

Java applications commonly hold pools or long-lived clients:

- HikariCP pool for PostgreSQL.
- HTTP keep-alive connection pool for RestClient/WebClient.
- Kafka producer/consumer connections and group membership.
- Redis connection pool.
- gRPC channels / HTTP/2 multiplexed connections.

When the network drops, these resources can go stale. Dependency recovery does not automatically revive old sockets.

### DB HikariCP

A connection cut mid-transaction must never be returned as a committed transaction. HikariCP can detect/evict broken connections and open new ones, depending on driver, validation, timeouts, and server state.

Test:

1. Connect to DB normally, record baseline.
2. Trigger outage **after context is ready**.
3. An in-flight transaction fails/rolls back or enters unknown outcome depending on the commit boundary.
4. Restore DB/network.
5. Acquire a fresh connection from the pool and execute `SELECT 1`.
6. Execute a new business write and query the committed row.
7. Confirm no duplicate or partial rows from the failed attempt.
8. Verify no Spring `ApplicationContext` restart was needed if the recovery contract requires self-healing.

Do not assert only `HikariPool.getActiveConnections() == 0`. That internal metric does not prove the system can query or commit data.

### HTTP Keep-Alive

An old connection may fail on the first request after idle/outage; the pool should evict the broken socket and open a fresh connection. Tests should verify recovery **within the retry budget**, without demanding every client implementation succeed on the very first call unless required by contract.

### DNS and IP Rotation

Some dependencies recover on a new IP address while the client caches DNS or retains old connections. If your system supports failover/DNS rotation, test resolver TTLs, proxy endpoints, and client reconnection separately. A fixed WireMock server on the same localhost port **does not prove** DNS/IP failover.

## 11. HTTP Dependency Recovery: Illustrative Application Architecture

Consider `GET /api/prices/{sku}` calling a Pricing HTTP service. When upstream returns 503, the controller returns HTTP 503; when upstream recovers, **the same `RestClient` bean** succeeds without restarting the context.

### 11.1. `RestClient` Bean with Dynamic URL

```java
@Configuration(proxyBeanMethods = false)
class PricingClientConfig {

    @Bean
    RestClient pricingRestClient(
            RestClient.Builder builder,
            @Value("${pricing.base-url}") String baseUrl) {

        return builder.baseUrl(baseUrl).build();
    }
}
```

In production, configure timeouts and pooling as shown earlier; this snippet is kept short to focus on **recovery when upstream transitions from error to success**.

### 11.2. Real Service and HTTP Controller

```java
public record PriceResponse(
    String sku, BigDecimal unitPrice) {}

@Service
class PricingGateway {
    private final RestClient client;

    PricingGateway(RestClient pricingRestClient) {
        this.client = pricingRestClient;
    }

    PriceResponse getPrice(String sku) {
        return client.get()
            .uri("/prices/{sku}", sku)
            .retrieve()
            .body(PriceResponse.class);
    }
}

@RestController
class PricingController {
    private final PricingGateway gateway;

    PricingController(PricingGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/api/prices/{sku}")
    PriceResponse getPrice(@PathVariable String sku) {
        return gateway.getPrice(sku);
    }
}

@RestControllerAdvice
class PricingFailureAdvice {
    @ExceptionHandler(RestClientException.class)
    ResponseEntity<Map<String, String>> upstreamUnavailable(
            RestClientException error) {
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(Map.of("code", "PRICING_UNAVAILABLE"));
    }
}
```

Include Spring Web imports, `java.math.BigDecimal`, `java.util.Map`, stereotype annotations, `@Value`, and appropriate DTO packages. The error mapping here only illustrates the contract, not a full production exception taxonomy. A `404` from the Pricing provider could represent `PRICE_NOT_FOUND` rather than 503; real policies must classify statuses properly.

### 11.3. Why Not Mock `PricingGateway`?

If `@MockitoBean PricingGateway` returns stubbed data, the test only verifies controller mapping. It opens no sockets, does not test `RestClient` holding the base URL, produces no 503 network responses, and exercises no recovery boundary. To test HTTP dependency recovery, keep the **real adapter** and use a **real port-listening fake server** such as WireMock.

## 12. JUnit: Outage → Restore → Successful Request on the Same Context

The test below starts the Spring Boot embedded HTTP server and WireMock on a dynamic port. WireMock switches responses from 503 to 200 within the same test without restarting the application.

```java
import java.time.Duration;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PricingDependencyRecoveryIT {

    static final WireMockServer provider =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        provider.start();
    }

    @DynamicPropertySource
    static void dependency(DynamicPropertyRegistry properties) {
        properties.add(
            "pricing.base-url", provider::baseUrl
        );
    }

    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetStub() {
        provider.resetAll();
    }

    @AfterAll
    static void stopStub() {
        provider.stop();
    }

    @Test
    void providerRecovers_sameAppProcessesNextRequest()
            throws Exception {

        provider.stubFor(get(urlEqualTo("/prices/SKU-42"))
            .willReturn(aResponse().withStatus(503)));

        ResponseEntity<String> duringOutage =
            http.getForEntity(
                "/api/prices/SKU-42", String.class
            );

        assertThat(duringOutage.getStatusCode())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);

        // Do not restart Spring ApplicationContext.
        // Change only the dependency's own behavior.
        provider.resetAll();
        provider.stubFor(get(urlEqualTo("/prices/SKU-42"))
            .willReturn(okJson("""
                {"sku":"SKU-42","unitPrice":125000}
                """)));

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                ResponseEntity<PriceResponse> recovered =
                    http.getForEntity(
                        "/api/prices/SKU-42",
                        PriceResponse.class
                    );

                assertThat(recovered.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
                assertThat(recovered.getBody())
                    .isNotNull();
                assertThat(recovered.getBody().sku())
                    .isEqualTo("SKU-42");
                assertThat(recovered.getBody().unitPrice())
                    .isEqualByComparingTo("125000");
            });

        assertThat(
            provider.findAll(getRequestedFor(
                urlEqualTo("/prices/SKU-42")
            ))
        ).isNotEmpty();
    }
}
```

### 12.1. Evidence Provided by the Test

- Spring Boot boots once with a real embedded server.
- `TestRestTemplate` sends a real HTTP request to the application.
- `PricingGateway` uses a real `RestClient` calling WireMock over TCP.
- During the outage, the app returns the contract error.
- After WireMock returns 200, **the same running Spring context** processes new requests and parses valid JSON.
- No application beans were reset between phases; only the dependency stub was reset.
- Awaitility enforces a bounded deadline without fixed sleeps.
- The WireMock request journal proves traffic reached the real HTTP fake upstream.

### 12.2. Not Yet Proven by the Test

- Connection pool reconnection after TCP reset: an HTTP 503 stub does not cut sockets.
- Circuit breaker half-open if the example app has not enabled a breaker.
- Retrying POST with side effects, deduplication, or database commit.
- Kafka consumer backlog drain.
- DNS failover, TLS, ingress, or multi-node topology.

Tests must have honest names and scopes. An HTTP 503→200 integration test is a solid start, but do not name it `allDependenciesResilientIT`.

### 12.3. Context and WireMock Lifecycle

Static WireMock starts before `@DynamicPropertySource` resolves. The example uses `@DirtiesContext(AFTER_CLASS)` so Spring TestContext caching does not retain a client pointing to a stopped server when a later class reuses the context. For larger suites, manage lifecycles with a shared extension rather than spinning up too many contexts; pick one model and verify it does not retain closed ports.

## 13. Simulating Network Timeouts, Resets, and Flapping Differ from HTTP 503

HTTP 503 is an **intentional response from the provider application**. It does not adequately simulate failures below HTTP:

| Fault | Example Mechanism | Distinction to Make |
|---|---|---|
| HTTP 503 | WireMock `withStatus(503)` | Server is still reachable |
| HTTP 429 | WireMock + `Retry-After` | Rate limiting, retry policy |
| Slow response | WireMock `withFixedDelay(...)` | Client read timeout, thread occupancy |
| Connection reset | TCP/proxy fault injection or WireMock fault | Stale socket, transport retry |
| Connection refused | No listener on endpoint | Connect timeout/refused |
| Packet loss/latency | Toxiproxy/toxic proxy | Network instability, backoff |
| Flapping | Toggle faults on/off via barrier | Breaker/queue recovery stability |
| DNS switch | Controlled backend/resolver swap | Cached DNS/client pooling |

### Timeout Tests Need Real Configuration

If the client read timeout is 500ms, a 2s provider delay creates a meaningful timeout test. Verify the **effective client request factory** actually applies that timeout; do not assume `WebClient`, `RestClient`, and underlying HTTP clients honor the same property.

### Toxiproxy/Testcontainers

You can place a TCP proxy between the application and the DB/broker; when injecting a fault, keep the DB process running while cutting network availability. This tests **runtime reconnection** more realistically than stopping and starting the entire database container.

```mermaid
flowchart LR
    A["Spring application"] --> T["Toxiproxy\nfault on/off"]
    T --> D[("PostgreSQL / Kafka")]
    X["JUnit test control"] -->|"enable/disable toxic"| T
```

Proxy host/port settings, advertised Kafka listeners, and Testcontainers networks depend on versions and architecture. Do not hardcode `localhost` inside containers; use mapped ports and appropriate hosts. For multi-broker Kafka, understand advertised listeners and how clients connect to each broker; proxying the bootstrap server **does not automatically route** all broker connections through the proxy.

## 14. PostgreSQL Recovery: Reconnecting and Committing New Data

TCP reachability to the database is not enough. The test must execute a **new business transaction** and read back the committed result.

### 14.1. Test Outline

```text
Given:
  Spring Boot context, HikariCP, PostgreSQL Testcontainers ready.
  Flyway/Liquibase migrations finished.
  Baseline order A already committed.

When:
  Network proxy blocks DB connections after app started.
  POST /api/orders with requestId=R1 is attempted.

Then:
  Request fails within bounded deadline.
  No partial transaction is visible.
  If commit outcome is unknown, query by R1 on recovery.

When:
  Restore proxy connectivity.
  POST /api/orders with requestId=R2.

Then:
  HTTP success according to contract.
  JDBC from a separate connection sees one committed R2 row.
  R1 is absent or present exactly once according to commit boundary.
  ApplicationContext was not restarted.
```

### 14.2. Why Both `SELECT 1` and a Business Write Are Needed

`SELECT 1` shows the pool can borrow a connection and the DB answers queries, but does not prove:

- The transaction manager can open/commit transactions.
- Repositories/ORMs point to the right DataSource.
- Migrations and constraints are valid.
- The write path does not hold a stale EntityManager/session.
- The application can write an outbox row alongside the business row.

If the goal is **order processing recovery**, go through the real HTTP/service/repository path, query the DB by `requestId`, and verify the outbox if required by the workflow.

### 14.3. Ambiguous Commit Boundaries

If the client loses the connection right at `COMMIT`, it may not know whether the DB committed. Do not blindly retry `INSERT` with a new ID. For order creation, use a unique `request_id` or idempotency record and query after recovery:

```sql
SELECT order_id, status
FROM orders
WHERE request_id = ?;
```

If the row exists, return the committed result per contract. Only if it is absent and the DB is confirmed healthy should you retry with the same operation identity. **Never assume** a single query resolves every unknown outcome in replicated/eventually consistent systems; know the source of truth and replication lag.

### 14.4. JDBC Transactions in JUnit

`@Transactional` on a test method does not roll back transactions executed by HTTP server threads or Kafka listeners. With `RANDOM_PORT`, seed fixtures must commit before the server reads them; cleanup must target `requestId`/schema/ephemeral containers rather than relying on test rollback.

## 15. Kafka Recovery: Consumers Resume and Drain Pending Messages

Kafka involves two distinct sides:

1. Producers can resume publishing after a broker outage.
2. Consumer groups can rejoin, process accurately, and commit offsets after dependency recovery.

### 15.1. Consumer Recovery Sequence

```mermaid
sequenceDiagram
    participant P as Event Producer
    participant K as Kafka Broker
    participant C as Spring Kafka Consumer
    participant D as PostgreSQL
    P->>K: Publish E1
    K-->>P: Producer ACK
    K->>C: Deliver E1
    C->>D: Apply E1 + inbox in transaction
    D-->>C: COMMIT
    C->>K: Commit next offset
    Note over K,C: Kafka/network becomes unavailable
    P--xK: Publish E2 fails / retry-pending
    Note over K,C: Connectivity restored
    P->>K: Retry E2 with stable eventId
    K-->>P: Producer ACK
    K->>C: Deliver E2 / possible duplicate
    C->>D: Idempotent apply + inbox
    D-->>C: COMMIT
    C->>K: Commit next offset
```

### 15.2. What to Verify After Outage

- Kafka broker/coordinator reconnects and the listener container is active.
- Consumer received partition assignments after rebalance, not just `container.isRunning() == true`.
- Pending/replayed records are consumed under the valid group/topic/partition.
- Business effects commit once per `eventId`.
- Committed group offset advances past processed business effects, never ahead of unprocessed records.
- Backlog decreases per target (you may need to wait for consumer catch-up).
- No unexpected DLT messages or swallowed failures.
- If a DLT policy activates, verify recovery isolation rather than labeling it business success.

### 15.3. Offset Commit Is Not Business Completion

A Kafka group's committed offset marks the next read position. If a listener commits the offset before the DB transaction completes, the broker may report zero lag while the business projection is missing data. Conversely, if DB commits before the offset commits, the record may be redelivered. Hence an inbox/idempotency layer is necessary for at-least-once effects.

### 15.4. `auto.offset.reset` Is Not a Recovery Strategy

A group with valid committed offsets resumes from that position upon reconnecting. Setting `auto.offset.reset=earliest` does not replay already-committed records. To test replay, explicitly use a new group or seek/reset offsets with understood test impact, without affecting production groups.

## 16. Kafka Testcontainers: Skeleton for Verifying Liveness and Progress

```java
@Testcontainers
@SpringBootTest
class KafkaRecoveryIT {

    // Initialize KafkaContainer matching your Testcontainers version:
    // static KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // Inject KafkaTemplate, JdbcTemplate, listener registry.
    // 1. Ensure partition assignment.
    // 2. Send E1, await committed DB projection.
    // 3. Inject network interruption after E1.
    // 4. Validate bounded failure/retry state.
    // 5. Remove interruption.
    // 6. Send or replay E2 with stable eventId.
    // 7. Await projection and group committed offset.
    // 8. Assert E2 effect one time, backlog converges.
}
```

This is an **architectural skeleton**, not a full runnable Kafka test because the container/broker property lines are commented out. Enable `KafkaContainer`, create topics/groups, configure serializers, migrations, and error handlers before running. `KafkaContainer` module/package names differ across Testcontainers versions; do not copy outdated classes missing dependencies.

### Probing Offsets with `AdminClient`

Use `AdminClient.listConsumerGroupOffsets(groupId)` and inspect `OffsetAndMetadata` for the topic-partition; assert that the committed position moves **past** the offset of the processed event. Pair this with DB readback to avoid false greens caused by consumer auto-commit or handlers swallowing errors.

Do not assert absolute message counts on a shared topic across parallel tests. Use unique `eventId`s and test-scoped group/topic namespaces.

## 17. Redis/Cache Recovery: Serving Fresh Values, Not Just Open TCP

A Redis outage can trigger in-memory fallback or cache misses. When Redis returns, a client may reconnect successfully yet still:

- Read stale values.
- Suffer cache stampedes when many requests miss simultaneously.
- Rely on an unflushed write-behind cache.
- Fail to invalidate after a DB transaction.
- Surface Redis errors as HTTP 500 on endpoints permitted to degrade.

### Cases to Cover

| Case | During Outage | After Recovery |
|---|---|---|
| Cache-aside, DB source of truth | DB queries continue if policy permits | Cache refreshes per TTL/invalidation |
| Cache-only session | Session may be inaccessible; auth fails closed | Valid remaining-TTL session reloads without granting wrong permissions |
| Redis rate limiter | Defined fail-open/fail-closed policy applied | Rate limiting resumes with accurate counter scope |
| Redis distributed lock | Must not grant invalid locks when store is lost | Fencing/lease semantics; never two workers holding the same lock |
| Write-behind cache | Pending queue persisted durably if required | Flush/reconciliation neither drops nor duplicates writes |

**Warning:** Spring Session Redis holding authentication sessions differs from a catalog data cache. Never apply "if Redis breaks, let everyone through" to authentication if it grants unauthorized access. Fail-open vs. fail-closed must follow domain and security requirements.

## 18. Health, Readiness, and Liveness: Recovery of Which Component?

Spring Boot Actuator exposes health indicators and Kubernetes probes. However:

- **Liveness** asks whether the process is alive and making progress. It should not depend on every external service such that a DB outage puts the cluster into a pod restart loop.
- **Readiness** asks whether the instance should receive traffic for defined capabilities; it can include critical dependencies per configuration.
- **Dependency health** asks whether an individual resource responds.
- **Business readiness** asks whether the use case (HTTP/DB/Kafka processing) can actually process work correctly.

### Examples of Divergent Outcomes

| Condition | Liveness | Readiness | Business Test |
|---|---|---|---|
| PostgreSQL down, DB-backed API | UP may be reasonable | DOWN/OUT_OF_SERVICE if DB critical | POST order fails within bound |
| Pricing down, catalog has cache fallback | UP | May be UP or DEGRADED per policy | GET returns stale marker; POST payment blocked |
| Kafka consumer paused while API stays up | UP | May be UP under HTTP-only readiness | Projection backlog makes no progress |
| PostgreSQL restored, pool still stale | UP | Health may fluctuate | Only a business write test decides |
| Provider restored, breaker OPEN | UP | Provider ping UP | App requests may still be rejected |

Actuator does not automatically add every dependency to the readiness group across all versions/configs. If deployment should stop routing traffic when the DB is down, configure the health group explicitly and verify it. Never treat `/actuator/health` returning UP as proof that all business workflows have recovered.

### When Should the Application Restart?

Some configuration/credential faults or memory corruption may warrant a restart. However, if the resilience contract promises **self-healing when a dependency returns**, integration tests must keep the same Spring context/process alive across the outage and prove new requests succeed. Restarting the application between phases only tests **cold startup**, not runtime recovery.

## 19. Designing Controlled Fault Injection

Inject faults at meaningful boundaries rather than indiscriminately killing environments:

| Target | Fault Injection | Verification Basis |
|---|---|---|
| HTTP status handling | WireMock 503/429 | Status mapping, retryable classification |
| Read timeout | Fixed delay exceeding read timeout | Deadline, cancellation/resource cleanup |
| TCP reset | Fault injection socket reset/close | Client/pool reconnection |
| PostgreSQL outage | Proxy cut after app startup | Transaction rollback, Hikari reconnect |
| Kafka broker outage | Controlled proxy/broker pause | Retry, rejoin, offset/backlog |
| Redis unavailable | Proxy cut or isolated container stop | Cache/session recovery per policy |
| Flapping upstream | Alternating fault/healthy via barrier | Breaker/retry storm bounds |
| Outbox relay fail | Stop relay after DB commit | Outbox replay, no lost commands |
| Worker crash | Stop consumer after DB commit before ACK | Idempotent replay, offset accuracy |

### Prerequisites

- Dependency is ready and a baseline request/event succeeded **before** fault injection.
- The test controls only its own test dependency, never shared endpoints.
- Faults are enabled/restored through confirmed control APIs, not vague clocks.
- Fault cleanup runs in `finally` or lifecycle hooks even when assertions fail.
- If fault injection itself fails to activate, the test must fail/block—never report recovery PASS.

### Separating Harness Failures from Product Failures

If the Docker daemon is stopped, Testcontainers fails to start, WireMock's port is occupied, or the Kafka topic wasn't created, that is a **test environment/setup failure**—not proof of faulty application resilience. Report the root cause clearly rather than silently skipping and masking broken pipelines.

## 20. Seven-Phase Testing to Prevent False Greens

An integration recovery scenario should follow this sequence:

```text
Phase 0: Provision isolated dependencies and migrate schema
Phase 1: Establish healthy baseline, prove app can process
Phase 2: Inject a specific fault and verify injection took effect
Phase 3: Observe bounded degradation and safe failure behavior
Phase 4: Restore dependency and prove it is actually reachable
Phase 5: Observe app-side recovery without restarting the context
Phase 6: Verify business state, retries, duplicates and backlog
Phase 7: Cleanup isolation and record evidence
```

### Phase 1: Baseline

Never skip this. If `GET /api/prices` never succeeded before the outage, the test cannot prove failures came from fault injection. If a Kafka listener has not received partition assignment yet, publishing events and expecting replay creates a test race.

### Phases 2–3: Evidence of Real Failure

WireMock's request journal must show calls when simulating 503. With proxies, verify traffic is actually blocked or DB queries fail within the deadline. Do not simply call `toxic.enable()` and assume the fault took effect.

### Phases 4–5: Dependency Readiness vs. Application Readiness

After restoration, pinging the dependency directly may succeed while the application's breaker is still OPEN or pool connections are stale. Only when requests through the real adapter/consumer succeed again is application recovery achieved.

### Phase 6: Check the Invariants

- Records committed prior to the outage still exist.
- Failed requests caused no unauthorized side effects.
- Retries created no duplicate payments, orders, or events.
- Kafka offsets never advanced past unprocessed records.
- Retry queues/DLTs hold no silently lost items outside policy.
- No stale cache data is presented as fresh by the API.
- Recovery holds consistently across multiple requests, not just one lucky probe.

## 21. Awaitility, Barriers, and Deadlines: Wait on Signals

### 21.1. Await Business Outcomes Instead of Sleeping

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

Polling fits eventually consistent outcomes. If a controller commits synchronously and already returned 201, an immediate query may suffice. Do not turn every test into open-ended polling.

### 21.2. Use Barriers for Precise Fault Windows

To test a crash specifically after DB commit and before Kafka ACK, place a boundary hook/latch in the test profile:

```text
1. Consumer processes E, commits DB.
2. Test hook signals "after-db-commit".
3. Test pauses before acknowledgment.
4. Stop/restart listener process or trigger rebalance.
5. Restore; record replays.
6. Verify inbox dedupe + committed business state.
```

A 500ms sleep cannot guarantee landing inside the target window.

### 21.3. Timeout Is Not Proof of Fault Handling

Asserting `assertThatThrownBy(...).isInstanceOf(TimeoutException.class)` only proves an operation exceeded a deadline under test conditions. If the timeout came from an overloaded CI runner rather than the injected fault, the test proves nothing. Correlate fault activation with dependency probes.

## 22. Regression Scenario Matrix

| Scenario | Behavior Under Fault | Behavior After Recovery | Minimum Assertion |
|---|---|---|---|
| HTTP 503 → 200 | Price GET receives 503 | Call GET via same RestClient | HTTP 200 + accurate price |
| HTTP socket reset | Request on pooled connection resets | New request through pool | No restart; bounded recovery |
| HTTP slow response | Client read timeout | Provider becomes fast again | Succeeds within deadline; no leak |
| HTTP 429 rate limit | Backoff/`Retry-After` | Limit lifted | No retry storm; new request succeeds |
| Circuit breaker OPEN | Short-circuit calls | HALF_OPEN probes | Breaker CLOSED, upstream called |
| Bulkhead saturated | Bounded rejections | Slow calls finish | Permits released, new requests run |
| PostgreSQL network cut | Transaction fails/rolls back/unknown | Query + business write | New row commits, no partials/duplicates |
| Hikari stale connection | Pool holds dead sockets | Acquire fresh connection | App keeps processing |
| Kafka broker outage | Producer/consumer retry-pending | Broker ready/group rejoins | Event processed, offset advances |
| Kafka duplicate replay | DB commit before offset commit | Record replays | Single business effect |
| Redis unavailable | Cache fallback/fail policy | Redis returns | Cache/source-of-truth accurate |
| Provider recovery after unknown POST | Operation outcome unknown | Query/retry same key | No double charge |
| Dependency flapping | Breaker/retry bounds | Upstream stabilizes | Throughput converges, no meltdown |
| Invalid schema after restore | HTTP 200 with bad payload | Contract fixed | App marks healthy only on valid payload |
| Saga compensation pending | Compensation provider outage | Provider restored | Compensation completes, state accurate |

You can split fast integration suites from heavier resilience/fault-injection suites to keep CI fast, provided you track which suite guarantees which evidence.

## 23. Observing Failures and Recovery via Metrics, Logs, and Tracing

A diagnosable recovery test captures **sanitized** telemetry:

| Signal | Value |
|---|---|
| `testRunId`/`requestId`/`eventId` | Isolates fixtures between runs |
| `dependencyName`/endpoint | Pinpoints failing boundary |
| Fault type + activation time | Confirms fault actually engaged |
| Failure category | Timeout, 503, auth, invalid payload, reset |
| Circuit breaker state/metrics | OPEN/HALF_OPEN/CLOSED, rejected calls |
| Hikari pool metrics | Active/idle/pending connections, connection timeouts |
| Kafka group assignment/offset/lag | Shows consumer rejoin and progress |
| DB transaction outcome | Commit, rollback, or unknown |
| Retry attempts/backoff | Separates valid retries from storms |
| Recovery time | Dependency restore → first successful business operation |
| Backlog drain time | Pending event → processed/committed |
| Duplicate suppression count | Confirms replay occurred without duplicate effects |
| DLT/recovery queue | Prevents mistaking isolated failures for completion |

Never log bearer tokens, session cookies, database passwords, full payment bodies, provider secrets, or PII. During provider outages, excessive per-retry logging can also overload the system; use appropriate sampling or aggregation in tests and operations.

### Cross-System Correlation

Carry the same `requestId`/`eventId` across API → DB/outbox → Kafka → consumer → provider. Never use a Kafka offset as a business event identity: replays or republishes can assign the same `eventId` to a different offset.

## 24. Test Fixtures, Transactions, and Data Isolation in CI

### 24.1. Ensuring Tests Do Not Interfere with One Another

- Dedicated PostgreSQL container/schema or test-namespaced keys.
- Dedicated Kafka topics/group IDs per test class/run where needed.
- Dedicated WireMock server with journal/stubs reset before each method.
- Dedicated Redis namespace/DB; never flush shared data.
- Circuit breaker registry/test bean state properly reset between scenarios.
- Fault proxies target only test dependencies, never stopping shared containers.
- Never clean up DB rows while listeners/workers are still processing old events.

### 24.2. Spring TestContext Caching

Contexts store dynamic properties pointing to mapped Testcontainers/WireMock ports. If a server stops and another class reuses the same cache key, HTTP clients can retain dead endpoints. Align context and container lifecycles; use `@DirtiesContext` deliberately for tests altering bean configs/ports, or reset state in a controlled manner without slowing down the whole suite unnecessarily.

### 24.3. JUnit Transaction Scope

With real HTTP calls to `RANDOM_PORT`, the server executes transactions on another thread; with Kafka consumers, transactions run on listener threads. `@Transactional` on a JUnit method does not roll back commits on either side. Clean up by deleting ordered rows by ID after async workers stop, or use disposable databases.

### 24.4. Build Discovery

Do not treat a green build as verified resilience if `*IT` classes were not executed by Gradle/Maven. Check JUnit XML executed counts, skipped counts, tags, test tasks, and Docker/CI network availability. If critical container tests lack Docker, report an infrastructure blocker rather than swapping in mocks and calling it PASS.

## 25. Lab: Dependency Recovery and Restored Processing

**Context:** Order API creates orders in PostgreSQL, calls Pricing over HTTP, writes an outbox, and emits Kafka events to update a projection. A circuit breaker protects Pricing, and order submission uses an idempotency key.

### Exercise A — HTTP Dependency Recovers

**Given:** Pricing WireMock returns price 125000 for SKU-42.

**When:** baseline GET succeeds; switch provider to 503; GET returns contract error; switch provider back to 200.

**Then:** without restarting the Spring context, real HTTP GET succeeds again; response JSON is valid, WireMock journal logs requests, and the breaker (if enabled) returns to CLOSED per policy.

### Exercise B — PostgreSQL Disconnects While Running

**Given:** DB/Testcontainers/migrations ready; baseline order committed.

**When:** proxy cuts DB connections, call POST with `requestId` R1.

**Then:** request fails/enters unknown outcome within bounded time; no invalid partial commit; after restoring connectivity, POST with R2 succeeds and JDBC readback shows R2; R1 is reconciled under its same identity.

### Exercise C — Kafka Broker Interruption

**Given:** consumer assigned, event E1 processed and DB committed.

**When:** broker/network outage leaves event E2 pending; restore broker.

**Then:** producer/consumer retry properly; E2 updates projection, committed group offset advances past E2 after the business effect; replaying E1/E2 produces no duplicates.

### Exercise D — Timeout After Provider Executed POST

**Given:** Payment stub creates an authorization, then response is lost.

**When:** client times out and provider recovers.

**Then:** lookup or retry with the same idempotency key; only one authorization exists; order status reflects real outcome; never send a second payment with a new key.

### Exercise E — Circuit Breaker HALF_OPEN

**Given:** breaker opens after meeting the failure threshold.

**When:** Pricing recovers and the breaker permits trial calls.

**Then:** real HALF_OPEN probes are sent and enough succeed to transition to CLOSED; later requests succeed without short-circuiting. Direct WireMock 200 pings do not count as breaker recovery.

### Exercise F — Flapping and Backlog Drain

**Given:** upstream alternates 503/200, Kafka holds backlog E1..E20.

**When:** dependency stabilizes.

**Then:** concurrency/retry budgets hold, consumer drains events within deadline, and DB projections are accurate; failed/DLT events are classified rather than silently dropped.

### Evidence Sheet

| Milestone | Expected | Where to Verify |
|---|---|---|
| Baseline | Use case works before outage | HTTP/DB/event |
| Fault activation | Fault actually impacts request | WireMock journal/proxy/DB error |
| Degraded behavior | Bounded failure time, no bad side effects | HTTP status, DB readback |
| Dependency restored | Dependency reachable directly | Health/query/stub |
| Application restored | Requests/consumer resume without restart | API, listener progress |
| Business data | Accurate commit, no duplicates | JDBC/inbox/outbox |
| Kafka progress | Records processed, offsets accurate | `AdminClient` group offsets |
| Resilience controls | Breaker/permits/retries behave properly | Metrics/state/journal |
| Cleanup | No leaked consumers, sessions, proxy faults | CI fixtures/lifecycle |

**Pass Criteria:** at least one test proves **healthy → unavailable → healthy** against a real dependency or socketed HTTP fake, verifying the application processes requests again using **the same context**. Workflows with persistence/messaging must add DB readback and group/broker progress per contract.

## 26. Common Mistakes and Fixes

### Mistake 1 — Treating Health UP as Business Recovery

Health endpoints may only ping dependencies. **Fix:** send real requests through the adapter/service and assert outcomes.

### Mistake 2 — Restarting the Spring Context When the Dependency Returns

That tests startup, not self-healing. **Fix:** keep the same context/client bean across outage and recovery.

### Mistake 3 — Using `@MockitoBean` for Dependency Adapters

Exercises no real connections, network, timeouts, or pools. **Fix:** use real adapters against socketed fake servers, or Testcontainers for DB/brokers.

### Mistake 4 — Stubbing 503 Then 200 Without Sending a New Request

Only the dependency recovered; app recovery is unproven. **Fix:** send a post-recovery request and assert the valid payload.

### Mistake 5 — Retrying POST with a New Key After Timeout

Risks creating a second side effect. **Fix:** idempotency/reconciliation keyed by operation key.

### Mistake 6 — Circuit Breaker Left Permanently OPEN After Outage

Provider is healthy yet the app short-circuits. **Fix:** test open wait / HALF_OPEN trials / close transitions.

### Mistake 7 — Treating a 200 Fallback as Recovery

Caches can be stale. **Fix:** assert the data source and flag degraded mode.

### Mistake 8 — Raising Timeouts to Mask Readiness Bugs

If a consumer isn't assigned yet, longer timeouts do not guarantee reads. **Fix:** barrier on group assignment/subscription readiness.

### Mistake 9 — Treating Successful Hikari `SELECT 1` as Transaction Recovery

A ping query does not test business commits. **Fix:** execute real writes with JDBC readback.

### Mistake 10 — Treating Zero Kafka Lag as Business Success

Offsets might commit before transactions. **Fix:** verify inbox/projection, offsets, and DLT together.

### Mistake 11 — Fixed `Thread.sleep` to Wait for Dependencies

Provides no guarantee that conditions are met. **Fix:** use Awaitility deadlines, probes, and barriers.

### Mistake 12 — Skipping Cleanup When Recovery Tests Fail

Active proxy toxics or lingering sockets/containers break subsequent tests. **Fix:** `finally` blocks and clean lifecycles.

### Mistake 13 — Fault Injection Fails Silently While Test Passes

The test never actually simulated the outage. **Fix:** assert expected error/timeout behavior during the outage phase.

### Mistake 14 — Running In-Memory DBs to Claim PostgreSQL Reconnect Verification

H2 lacks PostgreSQL pooling and network semantics. **Fix:** use real PostgreSQL Testcontainers when in scope.

### Mistake 15 — Asserting Kafka Offset Equals Zero on Every Run

Shared topics/groups may retain prior state. **Fix:** compare offsets using the test event's record metadata and isolated groups.

## 27. Pre-Merge Review Checklist

- [ ] Test verifies a healthy baseline **before** inducing the outage?
- [ ] Fault is injected at the right dependency after application startup?
- [ ] Assertion confirms the fault actually took effect rather than just calling the inject API?
- [ ] Requests during outage fail or degrade within a bounded deadline?
- [ ] Retries classify transient/permanent/unknown outcomes and bound attempts?
- [ ] Backoff/jitter or retry storm controls are active across multiple clients?
- [ ] Mutating POSTs use stable idempotency keys/reconciliation on timeout?
- [ ] Circuit breaker OPEN/HALF_OPEN/CLOSED transitions are tested per policy?
- [ ] Fallbacks are not mistaken for dependency recovery?
- [ ] Stale connection pools replace broken connections without restarting the app?
- [ ] Recovery is proven with requests/events flowing through **real adapters**?
- [ ] For DB, business rows are queried after commit, not just `SELECT 1`?
- [ ] For Kafka, listeners receive assignments and backlog/offsets progress accurately by group?
- [ ] Offsets do not commit ahead of incomplete business effects?
- [ ] Inbox/outbox and deduplication protect against replays/duplicates?
- [ ] Redis/session/cache recovery follows defined fail-open/fail-closed rules?
- [ ] Readiness/liveness are interpreted accurately without replacing business probes?
- [ ] Bounded timeouts and Awaitility/barriers replace arbitrary sleeps?
- [ ] Flapping or sustained multi-request recovery stability is tested?
- [ ] Docker/Testcontainers setup errors are separated from product failures?
- [ ] Test resources, fault proxies, WireMock, and consumers are cleaned up?
- [ ] Test IDs, topics, groups, schemas, and breaker states are isolated?
- [ ] JUnit rollback is not relied upon for separate HTTP/Kafka transactions?
- [ ] CI genuinely runs required ITs without silently skipping tests?
- [ ] Logs/metrics provide trace visibility without leaking tokens, passwords, or PII?

## 28. Self-Check Questions

**1. Is a dependency returning HTTP 200 enough to conclude the application recovered?** No. You must invoke through the application and observe valid business outcomes.

**2. Why establish a healthy baseline before fault injection?** To prove failures stem from the controlled fault rather than an unready application.

**3. How does HTTP 503 differ from a connection reset?** 503 is an HTTP response from the server; a connection reset is a transport failure that can affect pools and reconnection.

**4. Why distinguish read timeouts from connect timeouts?** A connection may have been established while the provider failed to reply; they cover different wait phases.

**5. Does retrying every exception forever improve resilience?** No. It causes retry storms, exhausts resources, and duplicates side effects.

**6. Why does a timed-out payment POST need an idempotency key?** The provider may have processed the charge before the response was lost; retrying with a different key can double-charge.

**7. What is circuit breaker `HALF_OPEN` for?** It lets a bounded number of trial requests through to test dependency health and decide whether to return to `CLOSED`.

**8. The provider is healthy, but the breaker is OPEN: has the app recovered?** Not from the consumer's contract perspective if requests are still short-circuited.

**9. Does a 200 fallback cache response mean the dependency recovered?** No. Distinguish degraded successes from live provider data.

**10. Is HikariCP acquiring a new connection and running `SELECT 1` enough?** Not for write workloads; verify transaction commits and data readback.

**11. Why doesn't JUnit `@Transactional` roll back API calls over `RANDOM_PORT`?** The HTTP server runs on a separate thread and transaction outside the test's transaction.

**12. Does zero Kafka consumer group lag prove the projection is correct?** No. Offsets may have committed prematurely or a DLT handler may have skipped records; assert DB state.

**13. After a broker outage, what must a consumer prove beyond `isRunning()`?** Partition assignment, record processing, DB effects, offset progress, and backlog convergence.

**14. Does `auto.offset.reset=earliest` make an existing group replay everything?** No, not when the group already has valid committed offsets.

**15. Why use Toxiproxy instead of just returning HTTP 503?** When testing TCP/network outages, stale sockets, or pool reconnection that 503 does not simulate.

**16. Does Readiness UP always mean all workflows work?** No. Health groups check only configured indicators; business probes are still needed.

**17. Why avoid restarting the app in runtime recovery tests?** Restarting clears broken state and proves only cold startup, not client/pool self-healing.

**18. Is `Thread.sleep(1000)` to wait for consumer readiness reliable?** No under CI load; use assignment/ready barriers and bounded deadlines.

**19. On an unknown DB commit outcome, should we resend `INSERT` with a new ID?** Not automatically. Query by operation identity and deduplicate/reconcile to prevent duplicates.

**20. What is the core question when declaring a system recovered?** Once the dependency is ready, **has the application resumed processing through real integration paths**, is business state accurate, and was no pending work lost or duplicated?

**Conclusion:** Recovery is not the single moment a health check turns green. A system has truly **resumed processing** only when clients, pools, breakers, and consumers reconnect, new requests and events traverse application boundaries, transactions and side effects reach valid states, backlogs drain, and retries create no duplicates. Using JUnit, Spring TestContext, WireMock, PostgreSQL/Kafka Testcontainers, controlled fault injection, Awaitility, and isolated fixtures, integration tests can prove both failure handling and recovery without relying on app restarts or assumptions drawn solely from dependency status.
