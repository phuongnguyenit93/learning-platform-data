# Load Testing, Dependency Failures, and Resilience

## 1. Integrated Exercise: API Correctness Under Non-Ideal Conditions

In the **INTEGRATION_API_REST** module, learners have covered resource design, URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, and error handling. This integrated exercise puts those concepts under high request load with slow or temporarily disconnected dependencies. The goal is not making every response return **200**, but upholding the contract and business invariants within committed resource limits.

**Assignment:** build and verify a simulated **Order API** with **Java 17+, Spring Boot 3, PostgreSQL**, calling an **Inventory API** over HTTP, using **Redis** for caching/rate limiting, running behind a gateway. Design load, fault-injection, and recovery experiments proving that:

- Normal read operations meet SLOs under permitted load.
- A slow or failing Inventory dependency does not hang independent `GET` requests.
- Client retries never create **two orders or two inventory reservations** for one operation.
- Orders never succeed with guessed prices/stock when a required dependency is unavailable.
- JWTs, tenant/object-level authorization, and `If-Match` preconditions are never bypassed.
- After removing faults, latency, error rates, circuit state, and backlogs return to thresholds while data stays consistent.

### Deliverables to Submit

A complete practice submission with **test code**, configs/fixtures, a measurement table across three phases (**baseline → fault → recovery**), an HTTP/security test matrix, database reconciliation evidence, and a short report stating **PASS / FAIL / INCONCLUSIVE** with a release decision.

**Safety boundaries:** target all workloads and faults at **localhost, a test namespace, or an owner-approved staging environment**, using synthetic data/credentials and bounded RPS, duration, VUs, and record counts. Never trigger traffic spikes, exhaust connections, restart DBs, or submit orders against production or live payment systems for coursework.

## 2. Sample System and Test Boundaries

~~~mermaid
flowchart LR
    C[Test client / k6 / REST Assured] --> G[Gateway / rate limiter]
    G --> S[Spring Boot Order API]
    S --> P[(PostgreSQL primary)]
    S --> R[(Redis: cache / quota)]
    S --> I[Inventory HTTP stub]
    S --> O[Outbox worker / audit]
    I --> S
~~~

In the learning environment, **Inventory** runs via WireMock or MockWebServer to return controlled **200, 503, delays, and connection resets**; to test TCP-level faults, place Toxiproxy in front of the stub. Never call real payment providers: if extending the exercise to payments, use an authorized payment sandbox only.

### 2.1. Minimal Endpoint Contract

| Endpoint | Normal behavior | Failure behavior |
| --- | --- | --- |
| **GET /api/v1/products/{id}** | `200` JSON product (public/authorized), `404` if not found | `503` if required data source fails; cacheable per policy |
| **GET /api/v1/orders/{id}** | `200` JSON matching tenant/owner, ETag and private cache policy | `401/403/404` per security policy; `503` when required DB fails |
| **POST /api/v1/orders** | `201 Created + Location` after inventory reservation and full order creation; requires `Idempotency-Key` | `400` invalid input, `401/403`, `409` conflict/fingerprint, `429` quota, `503` definite Inventory rejection |
| **PATCH /api/v1/orders/{id}** | Requires `If-Match`; `200` or `204` per contract; atomic revision increment | `412` stale ETag; `428` missing precondition if server mandates |
| **GET /api/v1/order-operations/{id}** | Returns status of durably accepted operation within tenant | `404` if unknown/hidden, `503` if authoritative store is down |

**Distinguish three outcomes of POST:**

1. **Not executed**: Inventory stub returns `503` **before confirming any reservation**. The server may return `503` Problem Details with no confirmed order.
2. **Committed**: inventory reserved and order committed; returns **201 + Location** and persists idempotency outcome.
3. **Unknown from the client's perspective**: request was sent, response dropped/timed out, and upstream **may** have reserved stock. Never assume failure and retry with a new key. Reuse the **same `Idempotency-Key`**, operation ID, and reconciliation/status endpoint; if the app **durably accepted** async processing, **`202 Accepted`** with a status resource is the proper contract.

Never promise that a single DB transaction makes an HTTP Inventory service atomic alongside the DB. The system requires a **reservation key**, idempotency, `PENDING/COMPLETED/FAILED` states, and compensation/reconciliation without distributed transactions.

### 2.2. Consistent JSON and Errors

Valid order creation example:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <test-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: lab-20261118-tenant-a-op-001

{"sku":"LAB-KB-001","quantity":1}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json
Cache-Control: no-store

{"id":"11111111-1111-4111-8111-111111111111",
 "status":"CONFIRMED","sku":"LAB-KB-001",
 "amountMinor":2590000,"currency":"VND","revision":1}
~~~

When Inventory definitely did not reserve stock, sample response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 3

{"type":"https://api.example.test/problems/inventory-unavailable",
 "title":"Inventory temporarily unavailable",
 "status":503,"code":"INVENTORY_UNAVAILABLE"}
~~~

**Retry-After: 3** is an illustrative hint when the server has grounds to guide retry timing; it does not promise recovery in exactly three seconds. If the gateway times out waiting on upstream, clients may see **504 Gateway Timeout**; client-side timeouts may not receive any HTTP status at all.

### 2.3. Scope of Responsibility and Assumptions

- JWT/role/tenant are verified by Spring Security; **body/query `tenantId` never overrides caller context**.
- Inventory stub and DB are test components; order data contains no real PII.
- You need not deploy a full production distributed system; you may simulate queues/outboxes to test invariants while explicitly documenting unproven limitations.
- **REST Assured** tests hit the embedded HTTP server so filter chains and serialization run; **k6** tests hit the test endpoint externally to generate measurable arrival rates.
- Real staging runs require explicit authorization and a rollback runbook; a local test does not prove resilience of production Kubernetes gateways or DB clusters.

## 3. Success Criteria: SLOs and Data Invariants Must Both Hold

Before running tests, establish a **measurement agreement**. These thresholds are **exercise assumptions**, not universal defaults for every REST API:

| Metric | Target at defined load | Notes |
| --- | --- | --- |
| GET products | **p95 < 250 ms; p99 < 600 ms** | Valid item/tenant/cache profile |
| GET orders | **p95 < 300 ms** | No ACL bypass, valid ETag |
| POST orders | **p95 < 800 ms** when Inventory is healthy | Zero duplicate orders/reservations |
| Unexpected HTTP errors | **< 0.5%** at baseline | Exclude intentional 401/403/409/429 and injected 503s |
| Steady-state recovery | **≤45 seconds after clearing fault** | Two consecutive 15-second windows meeting SLO |
| Data integrity | **0 duplicate charges/orders, 0 cross-tenant leaks** | Verified in authoritative DB/ledger |
| Fault boundary | GET independent of Inventory still serves within budget | Never mask POST failures with fake 200s |

**Measurement validity:** the load generator must actually achieve the target arrival rate; **dropped iterations** and load-generator CPU must not show capacity starvation. If the fault never triggered as configured, logs/metrics are missing, or p99 sample count is too small, report **INCONCLUSIVE**—never mark PASS.

### 3.1. Distinguishing Three Metric Groups

**Load:** offered arrival rate, achieved RPS, concurrent in-flight requests, dropped iterations, VU count, read/write mix, warm vs. cold cache.

**Latency and errors:** p50/p95/p99 by **route and outcome**, connect/TTFB/body timings, 2xx/4xx/5xx counts, socket timeouts, open-breaker latency, and rate-limit rejections.

**Correctness:** new DB rows, reservation ledger, idempotency fingerprints, tenant scope, outbox backlog, optimistic-lock conflicts, and ETag accuracy. HTTP `201` does not prove a reservation succeeded if backend logic has a bug.

Never average per-pod percentiles to compute "system p99." Aggregate histograms/distributions across all requests in the window, and never mix fast GETs with slow POSTs into one p95 compared against per-endpoint SLOs.

### 3.2. Open Load vs. Closed Load

- **Closed VUs:** a virtual user waits for a response before sending the next request. When the server slows down, send rate drops, easily **hiding tail latency / coordinated omission**.
- **Open arrival rate:** schedules requests at a fixed rate regardless of server latency, revealing how queues/pools absorb arrivals when upstream slows. Provision enough VUs and monitor dropped iterations.
- **Stress/spike/soak:** run only after baseline, with load caps, abort conditions, and approval; never change profiles mid-run and compare p99 directly.

## 4. Preparing the Lab and Test Data

Minimal stack:

| Component | Setup |
| --- | --- |
| Java | JDK 17+ and Maven/Gradle compatible with project's Spring Boot |
| Order API | Spring Boot 3, Spring MVC, Security Resource Server, Validation |
| Database | Test PostgreSQL / Testcontainers; schema with orders, idempotency operations, outbox |
| Cache/quota | Bounded test Redis or in-memory adapter, never shared with production |
| Inventory | WireMock/MockWebServer on localhost or test namespace |
| HTTP tests | JUnit Jupiter + REST Assured + SpringBootTest RANDOM_PORT |
| Load | k6 or equivalent open-arrival-rate generator |
| Metrics | Spring Boot Actuator/Micrometer + logs/traces tagged with experiment ID |

**Required fixtures:** at least two tenants A/B, reader/writer/admin principals with valid test-signed JWTs, a reader lacking POST permission, distinct product IDs, fixed Inventory stock, cross-tenant order IDs, multiple revisions for `If-Match`, and controllable TTL clock/config.

**Load data:** seed at least several hundred synthetic IDs so caching a single ID does not mask DB issues. Never use real user tokens, phone/card numbers, real emails, or data appearing in customer reports or production analytics. POST tests use dedicated SKUs/tenants with cleanup; 2 POST/s for 120 s creates ~240 test operations, so provision DB quotas and cleanup accordingly.

### 4.1. Pre-Run Guardrails

1. Verify **target hostname/namespace allowlist**, owner, and test duration.
2. Cap **RPS, VUs, duration, order count, and storage**; prepare kill/fault-reset commands.
3. Zero real external payments, SMS, emails, or webhooks; dangerous upstreams use stubs/sandboxes.
4. Enable metrics, request/correlation IDs, and authoritative DB queries; **redact Authorization/Cookie/PII**.
5. Isolate test transactions/rows; remember **`@Transactional` on a JUnit thread never rolls back HTTP requests handled on server threads**.
6. Define **immediate abort criteria** for any cross-tenant leak, duplicate charge, data loss, or impact outside test scope.

## 5. Designing Workload and Timeline

Run three rounds using the **exact same workload, seed, app version, and configuration**:

~~~text
0:00–0:30  Warm-up: establish connections, warm planned caches
0:30–2:30  Baseline: healthy Inventory, measure p95/p99 and domain invariants
2:30–3:00  Fault window: Inventory returns controlled 503/timeouts
3:00–4:00  Recovery window: clear fault, measure steady-state + backlog drain
4:00+      Reconcile orders/reservations and clean up
~~~

This illustrates the **sequence**, not a mandate that one script automatically drive faults. Mark **T1 (fault enabled)** and **T2 (fault cleared)** in metrics. When requests overlap windows, attribute each request cleanly rather than counting a pre-T1 request that finished after T1 as pure baseline evidence.

**Illustrative workload:**

- **20 GET products/sec**, across many IDs, with reader token; this flow should depend minimally on Inventory.
- **2 POST orders/sec** into a test tenant with unique per-operation idempotency keys, creating synthetic data.
- Run GET orders, PATCH with `If-Match`, and 429 quota tests in **separate scenarios** so intentional 401/429s do not pollute the main read baseline error budget.
- During faults, keep offered arrival rate constant (within approved caps) to measure **bulkhead + retry pressure**; never ramp load during an outage.

**Note:** k6 does not verify DB transactional correctness; after each window, reconcile authoritative state via test fixtures/audit queries alongside JUnit/API tests.

## 6. k6: GET Test with Open Arrival Rate

This script demonstrates a read scenario at **20 req/s for 2 minutes**, picking synthetic product IDs at random. Requires environment variables and must target only authorized test environments.

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { Rate } from "k6/metrics";

const contractFailure = new Rate("contract_failure");
const ids = (__ENV.PRODUCT_IDS || "")
    .split(",").map(x => x.trim()).filter(Boolean);
const base = __ENV.API_BASE_URL;
const token = __ENV.TEST_READ_TOKEN;

export const options = {
    scenarios: {
        catalog_read: {
            executor: "constant-arrival-rate",
            rate: 20,
            timeUnit: "1s",
            duration: "2m",
            preAllocatedVUs: 25,
            maxVUs: 60,
            exec: "readCatalog"
        }
    },
    thresholds: {
        "http_req_duration{scenario:catalog_read}": [
            "p(95)<250", "p(99)<600"
        ],
        "contract_failure": ["rate<0.005"],
        "dropped_iterations": ["count==0"]
    }
};

export function setup() {
    if (__ENV.LAB_AUTHORIZED !== "yes" ||
        !base || !token || ids.length === 0) {
        throw new Error("Lab authorization or fixtures missing");
    }
}

function matchesProduct(response, id) {
    if (response.status !== 200) return false;
    const type = response.headers["Content-Type"] || "";
    if (!type.includes("application/json")) return false;
    try {
        return response.json("id") === id;
    } catch (e) {
        return false;
    }
}

export function readCatalog() {
    const id = ids[Math.floor(Math.random() * ids.length)];
    const url = base + "/api/v1/products/" + encodeURIComponent(id);
    const res = http.get(url, {
        headers: {
            Authorization: "Bearer " + token,
            Accept: "application/json"
        },
        tags: { operation: "get_product" },
        timeout: "2s"
    });

    const correct = matchesProduct(res, id);
    check(res, { "product contract valid": () => correct });
    contractFailure.add(!correct, { operation: "get_product" });
}
~~~

**Interpreting results properly:** inspect achieved RPS, duration, percentiles, **`dropped_iterations`**, load-generator CPU, and status breakdown. k6's `http_req_duration` measures specific phases while DNS/TLS/connect/blocked have separate metrics. Never treat every `200` as "valid" if the JSON ID mismatches or came from another tenant.

To include a **POST scenario** in the same run, see section 7. `LAB_AUTHORIZED` is a script guardrail, **not a substitute for operational approval**. Obtain tokens from a test issuer/secret manager; never commit them to repositories or print them in logs.

## 7. Extending Workload with POST Without Creating Duplicate Transactions

For POST, **each logical operation** needs its own `Idempotency-Key`; retries of **the same operation** reuse that exact key. Never reuse one key across distinct operations, and never mint a new key when a timeout leaves backend state ambiguous.

Illustrative k6 **independent write scenario** at 2 req/s against a test tenant:

~~~javascript
import http from "k6/http";
import exec from "k6/execution";
import { check } from "k6";
import { Rate } from "k6/metrics";

const invalidWrites = new Rate("invalid_write_outcome");

export const options = {
    scenarios: {
        create_orders: {
            executor: "constant-arrival-rate",
            rate: 2,
            timeUnit: "1s",
            duration: "2m",
            preAllocatedVUs: 8,
            maxVUs: 30,
            exec: "createOrder"
        }
    },
    thresholds: {
        "http_req_duration{scenario:create_orders}": ["p(95)<800"],
        "invalid_write_outcome": ["rate<0.005"],
        "dropped_iterations": ["count==0"]
    }
};

export function setup() {
    const required = ["API_BASE_URL", "TEST_WRITE_TOKEN",
        "LAB_RUN_ID", "TEST_SKU"];
    if (__ENV.LAB_AUTHORIZED !== "yes" ||
        required.some(name => !__ENV[name])) {
        throw new Error("Use authorized synthetic test environment");
    }
}

export function createOrder() {
    const logicalId = __ENV.LAB_RUN_ID + "-"
        + exec.scenario.iterationInTest;
    const res = http.post(
        __ENV.API_BASE_URL + "/api/v1/orders",
        JSON.stringify({ sku: __ENV.TEST_SKU, quantity: 1 }),
        {
            headers: {
                Authorization: "Bearer " + __ENV.TEST_WRITE_TOKEN,
                "Idempotency-Key": logicalId,
                "Content-Type": "application/json",
                Accept: "application/json"
            },
            tags: { operation: "create_order" },
            timeout: "3s"
        }
    );

    let valid = res.status === 201
        && Boolean(res.headers.Location);
    if (valid) {
        try { valid = Boolean(res.json("id")); }
        catch (e) { valid = false; }
    }
    check(res, { "201 + Location + order id": () => valid });
    invalidWrites.add(!valid);
}
~~~

**This script targets the healthy baseline**; during an intentional 503 fault window, do not apply a `201` threshold and call contract-accurate `503`s "failures." Faults need dedicated scenarios, expected error statuses, latency checks, and DB outcome checks.

Set a **new `LAB_RUN_ID` per run**, keeping the same key across retries of one operation. `iterationInTest` is scenario-scoped and not unique across separate runs on its own. If the API enforces quotas, provision enough stock and isolated test tenants, estimate total orders (~240 at 2 POST/s for 120 s), and clean up afterward.

### 7.1. Testing Races and Key Replays

1. POST with key K and body A while Inventory is healthy → `201` + order ID.
2. POST again with **same K + body A + tenant** → per demo contract returns same order ID without adding DB rows or reservations.
3. POST **K + body B** → `409` idempotency fingerprint conflict.
4. POST K under tenant B → cannot read tenant A's outcome even if string K matches.
5. Send **two concurrent POSTs with key K** → only one operation is atomically accepted.
6. When a client times out and doesn't know if upstream committed, query the operation or retry with the **exact same key**; never generate a new key.

## 8. Java/Spring: Bounded Timeouts and Failure Classification

Spring Boot 3 `RestClient` example with a simple transport illustrating **connect timeout and read timeout**:

~~~java
@Configuration
class InventoryHttpConfig {
    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder, Environment environment) {
        String url = Objects.requireNonNull(
            environment.getProperty("inventory.base-url"));

        var transport = new SimpleClientHttpRequestFactory();
        transport.setConnectTimeout(Duration.ofMillis(200));
        transport.setReadTimeout(Duration.ofMillis(350));

        return builder.baseUrl(url).requestFactory(transport).build();
    }
}
~~~

Add appropriate Spring Framework/Java imports. **`SimpleClientHttpRequestFactory` lacks a bounded connection pool**: production requires Apache HttpClient 5 or an equivalent transport with max connections, acquisition timeouts, idle eviction, and an overall operation deadline. Read timeout alone does not cover queue waits, backoff, and retries.

### 8.1. Inventory Gateway: Distinguishing Known Failure from Unknown Outcome

~~~java
public record ReservationRequest(
        UUID tenantId, String sku, int quantity, String operationKey) {}

public record ReservationReceipt(String reservationId, String state) {}

@Service
public class InventoryGateway {
    private final RestClient client;

    public InventoryGateway(
            @Qualifier("inventoryRestClient") RestClient client) {
        this.client = client;
    }

    public ReservationReceipt reserve(ReservationRequest request) {
        try {
            return client.post()
                .uri("/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", request.operationKey())
                .body(request)
                .retrieve()
                .body(ReservationReceipt.class);
        } catch (HttpServerErrorException.ServiceUnavailable ex) {
            // Known-no-effect ONLY if Inventory contract guarantees it.
            throw new InventoryUnavailableException(ex);
        } catch (ResourceAccessException ex) {
            // Request may already have been accepted by upstream.
            throw new ReservationOutcomeUnknownException(ex);
        }
    }
}
~~~

**Skeleton requires** imports, null/receipt-state validation, service-to-service authentication, trusted tenant propagation, and custom exceptions. Never lump HTTP `401`/`403`, schema violations, or wrong-tenant errors into transient timeouts. **A `503` does not inherently prove upstream caused zero side effects**; assuming known-no-effect holds only when the provider/stub explicitly guarantees it.

### 8.2. Resilience Applied to the Right Dependency

| Mechanism | Test criterion |
| --- | --- |
| **Timeout / overall deadline** | Never waits on Inventory forever; encompasses pool, connect, read, and retry/backoff |
| **Bulkhead / queue bound** | Failing Inventory does not exhaust threads/connections needed by independent GETs |
| **Circuit breaker** | After consecutive failures, short-circuits calls; bounded half-open probes and cooldown |
| **Retry** | Never retries 400/401/403; retries only transient safe/idempotent calls within budget |
| **Admission control** | `429`/`503` on quota/saturation per contract without bypassing ACLs |
| **Idempotency / outbox** | POST/replays create zero duplicates; committed events are never lost |

Illustrative configuration with Resilience4j (or compatible version):

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventory:
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
  retry:
    instances:
      inventoryLookup:
        maxAttempts: 2
        waitDuration: 100ms
  bulkhead:
    instances:
      inventory:
        maxConcurrentCalls: 12
        maxWaitDuration: 0ms
~~~

These parameters are **starting points for measurement**, not fixed recommendations. `inventoryLookup` is for read-only GETs; **never blindly attach this retry to `POST reserve`** without proving idempotency and handling unknown outcomes. Verify Resilience4j decorators/annotations actually wrap calls at runtime rather than assuming YAML alone activates them.

### 8.3. Order Consistency Under Failure

Persist **operation key + tenant + actor + fingerprint + outcome + state** with appropriate unique constraints:

- **`201`** only when reservation and order are both confirmed complete per contract.
- **`202`** only when the operation is **durably persisted/queued** for later processing, with a status resource and worker/reconciliation.
- **`503`/timeout** when minimum guarantees cannot be met; never assume upstream didn't commit if a response dropped.
- When workers retry or outbox delivery is **at-least-once**, reuse the same business key so Inventory/Payment deduplicate.
- A DB **`@Transactional`** never automatically makes an HTTP dependency transactional.

## 9. Fault Injection with WireMock / MockWebServer

Every fault experiment must document **hypothesis, dependency, scope, duration, abort criteria, and fault-clearing procedure**. Prefer an Inventory HTTP stub in local/test namespaces; use Toxiproxy or resource restarts only when authorized with explicit bounds.

| Fault | Controlled injection | Expected result |
| --- | --- | --- |
| **HTTP 503 definite-no-effect** | Inventory stub returns 503 before reserving | POST `503` Problem Details, zero confirmed orders |
| **Slow response headers** | 800 ms delay, shorter client deadline | Bounded wait; servlet pool not exhausted |
| **Connection reset** | Proxy/stub resets socket after request bytes | `UNKNOWN` outcome, reconciled by operation key |
| **Intermittent 429** | Stub returns `429` + `Retry-After` | No retry storm; bounded attempts |
| **Healthy recovery** | Clear fault, return 200 | Circuit/queues/latency return within thresholds |
| **Redis unavailable** | Isolate Redis in lab | Cache/quota follows fail policy; zero tenant leaks |
| **DB pool saturation** | Small test pool, bounded duration | Fail fast, zero deadlocks, pool recovers |
| **Replica lag** | Delay test replica | Fresh reads never break read-your-writes |
| **Pod restart** | Permitted staging namespace only | Readiness/routing preserves committed writes |

Stubbing `503` with WireMock:

~~~java
WireMockServer inventory = new WireMockServer(
    WireMockConfiguration.options().dynamicPort());
inventory.start();

inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Content-Type", "application/problem+json")
            .withBody("{\"status\":503,\"code\":\"INVENTORY_DOWN\"}"))
);

// Point inventory.base-url at inventory.baseUrl().
// Always reset and stop the stub after the experiment.
~~~

Tests must verify the Order API **actually called the stub**, not an external Inventory service. A simulated HTTP `503` does not exercise connect/read timeouts; use delayed headers, resets, and Toxiproxy in separate tests. Record stub request counts and the fault window to prove the fault actually fired.

### 9.1. Testable Experiment Hypothesis Template

~~~text
Experiment: INV-503-01
Baseline: 20 GET/s + 2 POST/s, 2 minutes
Fault: Inventory /reservations returns 503 for 30 seconds
Safety: synthetic tenant; max 60 VUs; no real payment
Hypothesis: POST fails fast, independent GET still meets p95
Expected HTTP: POST 503 + Problem Details, GET 200
Expected state: 0 CONFIRMED orders for rejected keys
Abort: cross-tenant leak, duplicate charge, out-of-scope overload
Recovery: clear fault, measure T2->T4 and reconcile by key
~~~

If the fault wasn't actually injected yet tests stayed green, the outcome is **INCONCLUSIVE**. Never report PASS just because logs printed `"Inventory unavailable"`: verify actual request counts, statuses, delays, and metrics.

## 10. Observing HTTP, JVM, and Domain State Simultaneously

| Layer | What to capture |
| --- | --- |
| **k6** | offered/achieved req/s, VUs, dropped iterations, p95/p99, status codes |
| **Gateway / Spring HTTP** | route template, status class, 429/502/503/504, latency |
| **JVM / pools** | CPU, GC pauses, memory, thread pools, HTTP/DB pool pending acquires |
| **Resilience** | circuit OPEN/HALF_OPEN/CLOSED, bulkhead rejects, retries/timeouts |
| **Inventory** | request count/key, confirmed reservations, actual fault profile |
| **PostgreSQL** | order/outbox/idempotency rows, lock waits, DB pool usage |
| **Redis** | cache hits, errors, quota rejects, invalidations |
| **Security** | JWT validation, tenant ACL denials, zero cross-tenant leaks |

Attach **experiment ID and correlation ID** to traces. Keep raw userIds, orderIds, tenantIds, bearer tokens, and PII out of metric labels and CI logs. **Good HTTP 2xx/latency numbers are not enough**: reconcile the DB and reservation ledger to prove business correctness.

## 11. Recovery: Do Not Equate Health UP with Full Recovery

Define milestones:

~~~text
T0: baseline meets SLO
T1: fault enabled and confirmed active
T2: fault cleared, Inventory responding healthy
T3: API serving minimum functionality
T4: p95/errors/queues pass gate over two consecutive 15s windows
T5: DB, idempotency, reservations, and outbox reconciliation complete
~~~

- **Time to minimum service = T3 − T2.**
- **Time to steady-state recovery = T4 − T2.**
- **Time to data reconciliation = T5 − T2.**

**RTO** is the target recovery time objective; **RPO** is the acceptable data loss under the failure model. For committed orders, reconcile the authoritative DB/ledger before claiming RPO=0. Client timeouts do not prove a transaction failed to commit.

**Practice gate:**

1. Clear fault, confirm stub returns 200, and record T2.
2. Issue GETs and **a small number of fresh POST probes with distinct keys**—never loop creating unbounded orders.
3. Observe breaker half-open/closed transitions, shrinking pool pending counts, and zero retry bursts.
4. Verify p95/error rate across **two consecutive 15-second windows**; record T4.
5. Reconcile operations from the fault window and drain backlogs; record T5.
6. If T4 exceeds budget or data is inconsistent, mark **FAIL**; if samples/metrics are missing, mark **INCONCLUSIVE**.

## 12. Java + REST Assured: Dependency Failures Do Not Forge Order Success

Integration tests use Spring Boot `RANDOM_PORT`, REST Assured/JUnit 5, and an Inventory WireMock stub. This is a **test skeleton**: add imports, valid test token setup, `@DynamicPropertySource` pointing `inventory.base-url` to the stub, an isolated test database/container, and cleanup.

~~~java
@Test
void definiteInventory503DoesNotConfirmOrder() {
    inventoryStub.stubFor(
        post(urlEqualTo("/reservations"))
            .willReturn(aResponse().withStatus(503)));

    String key = UUID.randomUUID().toString();
    String token = tokenFactory.forTenantWriter("tenant-a");

    given()
        .spec(apiSpec(port))
        .auth().oauth2(token)
        .contentType(ContentType.JSON)
        .header("Idempotency-Key", key)
        .body("{\"sku\":\"LAB-KB-001\",\"quantity\":1}")
    .when()
        .post("/orders")
    .then()
        .statusCode(503)
        .contentType("application/problem+json")
        .body("code", equalTo("INVENTORY_UNAVAILABLE"));

    assertEquals(0,
        orders.countConfirmedByOperationKey("tenant-a", key));
    assertEquals(0,
        inventoryLedger.countAcceptedReservations("tenant-a", key));
}
~~~

**Important limitation:** asserting zero reservations is valid only when the **stub/provider guarantees known-no-effect**. On socket resets after upstream acceptance, treat as `UNKNOWN`/reconcile rather than assuming zero side effects from a client exception. **`@Transactional` on a JUnit test method does not roll back commits made by HTTP server threads**. Use an isolated test DB or explicit cleanup.

Add tests with delayed headers exceeding client timeout, asserting completion within a budget **that allows headroom** instead of tight millisecond margins that flake. Capture sufficient samples in performance runs and verify Inventory-independent GETs succeed even when the Inventory bulkhead is saturated.

## 13. OpenAPI 3.1: Grounding HTTP Tests in a Public Contract

An integrated exercise must publish methods, parameters, auth, requests/responses, and errors before writing assertions. Condensed OpenAPI snippet for order creation and lookup:

~~~yaml
openapi: 3.1.0
info:
  title: Resilient Order API Lab
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      security: [{ bearerAuth: [] }]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              additionalProperties: false
              properties:
                sku: { type: string, minLength: 1 }
                quantity: { type: integer, minimum: 1, maximum: 50 }
      responses:
        '201':
          description: Order created and confirmed
          headers:
            Location:
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '202':
          description: Operation durably accepted for further processing
          headers:
            Location:
              schema: { type: string }
        '400': { description: Invalid input }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '409': { description: Idempotency fingerprint conflict }
        '429':
          description: Quota exceeded
          headers:
            Retry-After:
              schema: { type: string }
        '503':
          description: Required dependency unavailable
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
  /api/v1/orders/{id}:
    get:
      operationId: getOrder
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
        - in: header
          name: If-None-Match
          schema: { type: string }
      responses:
        '200':
          description: Visible order
          headers:
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '304': { description: Representation unchanged, no body }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Visible order not found }
        '503': { description: Unable to load required core data }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, bearerFormat: JWT }
  schemas:
    Order:
      type: object
      required: [id, status, sku, amountMinor, currency, revision]
      properties:
        id: { type: string, format: uuid }
        status: { type: string, enum: [PENDING, CONFIRMED, FAILED] }
        sku: { type: string }
        amountMinor: { type: integer, format: int64, minimum: 0 }
        currency: { type: string, minLength: 3, maxLength: 3 }
        revision: { type: integer, format: int64, minimum: 0 }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
~~~

**In real implementations, also add** the `202` status resource schema, `PATCH`/`If-Match`, security scopes, `412`/`428`/`504`, and response examples. **`Retry-After`** is policy-dependent and not mandatory on every `429`/`503`. Never use **`206 Partial Content`** to represent an incomplete order; `206` is for HTTP Range requests. Never return `207` or `202` arbitrarily to hide side-effect failures.

**Security of `202`:** status resources and operation receipts must remain tenant/owner-scoped; clients must never guess another user's operation ID to inspect orders. **`201` replays** may return `201` or another documented status; tests must verify the actual published replay policy rather than generic HTTP assumptions.

## 14. Mandatory Test Matrix

Each case must run under **known setup conditions and contract expectations**, never sending random requests and guessing expected statuses.

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| B01 | GET products at 20 req/s baseline | Achieves arrival rate, p95/p99, valid JSON body |
| B02 | POST orders at 2 req/s baseline | `201 + Location`, one order per key |
| B03 | Increasing payload/order count | Stays within quota/size; stable memory and DB |
| B04 | Insufficient generator VUs | Dropped iterations > 0; test must NOT report PASS |
| H01 | GET order after PATCH with `If-Match` | New ETag/`200` or `204` PATCH; GET reflects new revision |
| H02 | PATCH with stale ETag | `412`, no overwrite |
| H03 | GET with matching `If-None-Match` | `304` only if matching representation and authorized |
| H04 | GET list limit/cursor | Preserves ACLs, no unbounded queries |
| F01 | Inventory `503` known-no-effect | POST `503` + Problem, 0 confirmed orders |
| F02 | Inventory headers delayed > client budget | Bounded timeout; independent GET still serves |
| F03 | Inventory connection reset | `UNKNOWN`, same key/reconcile; no double reservation |
| F04 | Intermittent Inventory `429`/`503` | Retry budget stays within deadline; no storm |
| F05 | Circuit OPEN | Calls fail fast without hammering upstream |
| F06 | Half-open and recovery | Bounded probes, transitions back to CLOSED properly |
| F07 | Bulkhead full | Controlled rejection; servlet/DB pools stay unblocked |
| F08 | Redis unavailable | Clear cache/rate-limit policy; never fail-open security |
| F09 | PostgreSQL pool exhausted | Bounded acquire timeout, zero deadlocks |
| F10 | Gateway returns `502`/`504` | No hostnames/stack traces leaked; policy-aligned error |
| I01 | POST same key and body | Replayed outcome, zero duplicate orders |
| I02 | Same key, different body | `409` fingerprint conflict, old order untouched |
| I03 | Two concurrent POSTs with same key | Atomic uniqueness/idempotency |
| I04 | Client timeout after reservation | Reconciles via operation ID, never uses a new key |
| S01 | Missing/invalid JWT | `401` + proper Bearer challenge, zero side effects |
| S02 | Token lacking POST permission | `403`, zero reservations/orders |
| S03 | Tenant B calls GET/PATCH on Tenant A's order | `403`/`404` per policy, zero data leaks |
| S04 | Client injects `price`/`tenantId` outside DTO | No mass assignment or trusting body prices |
| S05 | Cache populated by admin/user A accessed by B | Never replays cross-tenant privileges or data |
| R01 | Fault cleared while circuit still OPEN | Do not conclude recovery solely from health `200` |
| R02 | Two consecutive 15s windows post-T2 pass gate | `T4 − T2 ≤ 45s` per lab SLO |
| R03 | Post-outage backlog/outbox | Drains within budget without lost or duplicate actions |
| R04 | Post-recovery reconciliation of all operations | Zero missing confirmations or duplicate charges |
| O01 | Logs/metrics during fault | Includes trace/experiment ID; zero tokens/PII |

**A test's PASS verdict** must cover **HTTP observations + authoritative data + timing bounds** where relevant. For example, F01 cannot PASS just by returning `503` if the DB silently committed a `CONFIRMED` order.

### 14.1. Race Testing and Data Reconciliation

In the test DB, verify that each operation key produced at most one authoritative record:

~~~sql
SELECT tenant_id, idempotency_key, count(*)
FROM order_operations
GROUP BY tenant_id, idempotency_key
HAVING count(*) > 1;
~~~

**Expect 0 rows** when the unique constraint is properly designed. This does not catch duplicate **upstream reservations**: also reconcile the Inventory ledger by operation key. Compare `CONFIRMED` order counts against verified receipts; `PENDING` may be temporarily valid in a `202` workflow, yet must not remain stuck past the reconciliation SLA.

Verify **zero cross-tenant orders** appear in responses, even for statuses/resources hidden from the caller. On `PATCH`, CAS must execute in the DB, not just as a Java `if`-check before `save`.

## 15. End-to-End Lab Execution Steps

### Step 0 – Lock Down Contract and Environment

Submit endpoint/status specs, invariants, OpenAPI, test tenants, token scopes, Inventory stub base URL, DB cleanup plan, and run duration. Confirm the API cannot trigger real payments or notifications. Configure load caps and abort guardrails in k6/staging.

### Step 1 – Verify Correctness Before Speed

Run REST Assured/JUnit for **`201`/Location, `400`, `401`, `403`, `404`, `409`, `412`, `428`, `429`, `503`, and Problem Details** on implemented endpoints. Seed at least two tenants and a foreign-order test. Verify server-computed stock/pricing, ignoring client inputs. Until contract tests pass, **never use load tests to gloss over correctness bugs**.

### Step 2 – Healthy Baseline

Run the read scenario then the write scenario in the permitted environment. If running concurrently, document the combined profile explicitly and prevent write tests from corrupting data. Record offered/achieved RPS, p95/p99, CPU, DB pool usage, quota rejects, and post-POST row counts. Verify **`dropped iterations == 0`** per assumption; otherwise adjust generator capacity or target load before interpreting results.

### Step 3 – Faults Under Steady Load

Keep the same app version and offered arrival rate. Inject **503, delay, and reset** faults individually on the Inventory stub in separate windows; log T1/T2, actual faulted requests, and observability data. Verify catalog GETs still succeed, POST fails semantically, and circuits/bulkheads/retries cause no amplification. Do not stack multiple faults before understanding each single fault.

### Step 4 – Clear Faults and Evaluate Recovery

Clear the stub fault, confirm Inventory is healthy, and record T2. Monitor until passing the two-window gate; record T4 and elapsed time. Never manually reset circuits or drop backlogs just to look good. If recovery misses budget, record **FAIL** with evidence: queues, breakers, pools, retry counts, and p95.

### Step 5 – Reconcile and Clean Up Data

Inspect DB orders, idempotency operations, Inventory reservations, outboxes, and status resources. Resolve `UNKNOWN` operations via the defined mechanism without minting new keys to "retry." Purge synthetic records by namespace/test-run ID, stop stubs/proxies, and confirm clean state before closing the report.

### Step 6 – Report and Review

Submit: **test code/configs**, results matrix, baseline–fault–recovery charts/tables, DB/ledger queries, T1–T5 timings, release decision, and residual risks. If load-generation evidence is missing or environment permissions/scope were unavailable, record **INCONCLUSIVE / not executed**—never fabricate numbers.

## 16. Reading Results: Illustrative Sample Numbers, Not an Actual Run

The table below holds **synthetic data for analysis practice**, not actual measurements from a system or repository:

| Metric | Baseline | Fault 503 Inventory | Post-recovery | Assessment |
| --- | ---: | ---: | ---: | --- |
| Offered GET/s | 20 | 20 | 20 | Constant load maintained |
| Achieved GET/s | 20 | 20 | 20 | Generator had sufficient capacity |
| GET p95 (ms) | 140 | 175 | 148 | Under 250 target |
| POST p95 (ms) | 490 | 110 | 515 | During fault, **fast 503** meets fail-fast goal |
| POST 503 | 0% | 100% | 0% | Fault took effect; isolated from baseline SLO |
| Confirmed orders for 503 known-no-effect keys | 0 | 0 | 0 | Invariant holds for this fault |
| Circuit OPEN then CLOSED | CLOSED | OPEN | CLOSED | Verify logged state transitions |
| Dropped iterations | 0 | 0 | 0 | No sign of generator VU starvation |

Suppose **T2=180s** and the second stable window finishes at **T4=210s**; steady-state recovery time is **30s**, within the 45s budget. You still need **T5 reconciliation**; finding two confirmed orders sharing a key or an unhandled orphan reservation forces **FAIL even if HTTP metrics passed**.

**Why is `POST p95=110ms` during the outage NOT a "performance improvement"?** Because most operations failed fast instead of completing business work; always break down latency by **success/error/business outcome**. Low p95 with 100% 503s is still a complete outage of order creation.

### 16.1. Conclusion Rating Scale

- **PASS:** target load achieved, fault genuinely applied, HTTP contracts and domain invariants held, recovery passed gates.
- **FAIL:** at least one invariant or SLO violated within defined scope, backed by clear evidence.
- **INCONCLUSIVE:** k6 failed to sustain load, missing metrics, flawed fixtures, fault didn't fire, or insufficient sample size.
- **NOT RUN:** lacked authorization or environment readiness; clearly distinguish from PASS.

**Never polish reports by stripping 5xx responses or failed transactions from samples without explicit annotation.** Group metrics meaningfully, yet always report user-visible failure rates honestly.

## 17. Common Mistakes and Advanced Challenges

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at average latency | Hides p99 and queue waits | Track percentiles per endpoint |
| Closed VUs labeled as constant load | Offered rate drops as server slows | Open arrival rate + achieved-rate metrics |
| Testing a single product ID | Caching hides database cost | Many IDs; separate warm/cold caches |
| Retrying timed-out POST with a new key | Duplicate orders/reservations | Same key + reconciliation |
| Catching all exceptions and returning `201` | Fake successes | Classify known vs. unknown failures |
| Circuit open while retries keep hammering | Amplifies storms on downed upstream | Retry budgets and decorator ordering |
| Checking HTTP `503` without inspecting DB | Misses committed transactions | Reconcile Order/Inventory ledgers |
| Skipping JWT/tenant checks under faults | Cross-tenant leaks or fail-open auth | Run security-negative tests during faults |
| `@Transactional` on JUnit test method | Fails to roll back server HTTP transactions | Isolate test DB and clean up explicitly |
| Treating health `200` as full recovery | Ignores lingering backlogs/open circuits | Stable windows + T5 reconciliation |
| Restarting DB/proxies without rollback plan | Breaks shared environments | Stay within approved scope and abort plan |
| Logging full request headers | Leaks tokens, cookies, PII | Redact headers and bound metric labels |

**Challenges for advanced learners:** enforce read-your-writes despite lagging read replicas; measure gateway `429`s and `Retry-After` behavior; test outbox consumer restarts and at-least-once deduplication; tune idempotency TTLs/scopes; test fallback caches for optional fields without ever skipping permission checks.

## 18. Grading Rubric and Handover Checklist

| Category | Points | Required evidence |
|---|---:|---|
| **API contract & security** | 20 | OpenAPI, JWT/tenant ACLs, accurate `201/202/409/429/503/412` |
| **Load design & measurement** | 20 | Representative workload, bounded RPS/VUs, achieved rate/p95/p99 |
| **Fault injection & resilience** | 25 | Stub/transport faults, bounded timeouts/retries, circuit/bulkhead |
| **Correctness & reconciliation** | 20 | Order/Inventory ledgers, idempotency, zero duplicates/cross-tenant leaks |
| **Recovery & reporting** | 15 | T2–T5 timings, stable windows, PASS/FAIL/INCONCLUSIVE, cleanup |
| **Total** | **100** | Zero critical business/security violations |

**Automatic disqualification for safety violations:** causing unauthorized side effects in production; leaking tokens/PII; crossing tenant boundaries; disabling authentication or faking POST success with dummy data; or reporting PASS without reconciling duplicate money/stock.

**Final checklist:**

- [ ] Test scope, owner, environment, synthetic data, and RPS/VU/duration caps defined.
- [ ] OpenAPI, `Idempotency-Key`, ETag/`If-Match`, and Problem Details align with implementation.
- [ ] Baseline achieves target load with zero dropped iterations or generator saturation.
- [ ] Faults (`503`/delay/reset) verifiably reached the Inventory test stub.
- [ ] Timeouts, retries, circuit breakers, and bulkheads isolate independent GETs and prevent storms.
- [ ] JWT, tenant/object ACLs, and input validation stay active in every failure mode.
- [ ] Zero duplicate orders/reservations and zero fake successes.
- [ ] T2/T3/T4/T5, recovery gates, and business ledger reconciliation measured and reported.
- [ ] Logs/traces sanitized; proxies stopped and synthetic data cleaned after runs.
- [ ] Release decision backed by evidence, explicitly marking any inconclusive outcomes.

**Remember:** a reliable REST system is not one that **never returns errors**. It is one that **returns the right errors, preserves invariants, contains the blast radius of failing dependencies, and recovers measurably**.

### Reference Materials for Post-Lab Review

- **RFC 9110 – HTTP Semantics**, **RFC 9457 – Problem Details for HTTP APIs**, **OpenAPI Specification 3.1**.
- **Spring Boot / Spring MVC / Spring Security / Spring Transactions**, **Micrometer/Actuator**.
- **k6 documentation**: `constant-arrival-rate`, custom metrics, checks, thresholds, dropped iterations.
- **WireMock, MockWebServer, Toxiproxy, Testcontainers, REST Assured, JUnit Jupiter**.
- **Resilience4j documentation**: timeout/time limiter, retry, circuit breaker, bulkhead.
- **OWASP API Security Top 10**: BOLA/BOPLA and unrestricted resource consumption; **Google SRE Workbook**: SLOs/error budgets and incident recovery.
