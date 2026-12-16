# Capturing the Inputs Needed to Reproduce a Failing Result

## 1. Why Is a Red Test Not Enough to Fix a Bug?

A failing integration test emits an important signal: the system **failed to meet expectations on a specific run**. Yet a line like `expected 409, actual 201` or `projection not found` is not enough for another developer to reproduce the issue. They also need to know what request was sent, what data the database held beforehand, what external services returned, which application version ran, which transactions committed, and which events consumers received.

Within the **Data and Fixtures** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, the goal is designing integration tests verifying real interactions across **APIs, services, databases, messaging, and external dependencies**. Practice exercises involve **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**, requiring results that can be inspected and reproduced in CI.

**Capturing reproduction inputs** means recording the conditions sufficient to rerun **the exact business path and integration boundary that failed**, rather than merely screenshotting an assertion. A solid record must answer:

1. **Given:** what data and state existed *before* the action?
2. **When:** which call, message, sequence, or timing triggered the failure?
3. **Then:** what was expected, and what was actually observed?
4. **Environment:** which code versions, migrations, configs, and dependencies could change the outcome?
5. **Replay:** how can someone else reconstruct those conditions in an isolated test environment?

What to preserve is **reproducible causality**, not every line that ever appeared in logs. A massive log file can still lack the request body or seed values that drove a business branch.

### Learning objectives

After this lesson, learners can:

- Identify the input groups needed to reproduce HTTP, service, database, and messaging failures.
- Distinguish **initial state**, **triggering action**, **observed results**, and **diagnostic traces**.
- Design fixtures with controllable seeds, identifiers, and clocks; retain the actual values used.
- Record Spring, Testcontainers, migration, and test dependency settings needed to replay the same context.
- Produce a minimal, safe **reproduction bundle** with a replay recipe for local machines or CI.
- Accurately interpret limits when failures depend on concurrency, timing, or external environments.

## 2. Input Map of an Integration Test

Consider an ordering flow: an HTTP client sends `POST /api/orders`, `OrderService` checks inventory, writes PostgreSQL, publishes `OrderCreated` to Kafka, and a consumer updates a projection. A failure may depend on much more than request JSON:

```mermaid
flowchart LR
    IN["HTTP request\npath, headers, body"] --> APP["Spring Boot\ncontroller + service"]
    DB0[("PostgreSQL\nfixture before Act")] --> APP
    EXT["Inventory/payment\nstub response or sandbox"] --> APP
    APP --> DB1[("PostgreSQL\norders / outbox")]
    APP --> K[("Kafka\nrecord + consumer group")]
    K --> C["Consumer"]
    C --> DB2[("PostgreSQL\nprojection")]
    CFG["Code version / config / clock / seed"] -.-> APP
    CFG -.-> K
    CFG -.-> DB0
```

When a test fails, capture **the inputs that actually influence the failing branch**. Do not store only the final state, because once the test cleans up the DB or consumers process additional messages, final state may no longer show the initial conditions.

| Information group | Examples to capture | Why it is needed |
|---|---|---|
| Scenario identity | Test class/method, CI job, commit SHA, request ID | Links the report to the exact version and run. |
| Triggering action | HTTP method/path/query/body/relevant headers, or event topic/key/payload | Enables resending the exact operation and spotting contract mismatches. |
| Pre-Act DB fixture | Customer, SKU, inventory, balances, FK links, relevant existing rows | Business branches depend on state prior to invocation. |
| Dependency config | PostgreSQL/Kafka image/tag, schema migrations, topic/partition, HTTP stub mappings | Identical payloads can behave differently across dependency versions/configs. |
| Clock and randomness | Instant/zone, random seed, generated UUIDs, time bounds | Bugs can depend on expiry dates, sorting, or generated data. |
| Ordering and concurrency | Request ordering, thread counts, locks, retries, group IDs, offsets | Reproduces races, duplicates, retries, and eventual consistency. |
| Transactions | Whether fixtures committed, propagation/isolation, commit/rollback checkpoints | Data may not be visible to HTTP servers or consumers. |
| Expected vs. actual | Expected/actual statuses, DB rows, events, timeouts, assertions | Defines what to compare during replay. |
| Operational traces | SQLState, exception chain, container logs, correlation IDs | Helps pinpoint where failure arose, though never replaces inputs. |

**Rule for choosing granularity:** preserve enough detail to reproduce the issue within test scope, omit unrelated noise, and redact sensitive info. If a failure occurred because of `shippingAddress.zone`, preserve that field or a synthetic value with the same property; dumping the entire unrelated customer record is unnecessary.

## 3. Distinguishing Inputs, Observations, and Conclusions

Three types of information often get mixed together:

**Inputs / preconditions:** values actively created by the test or state existing before Act. For example, pre-Act stock equals 2, request orders 3 units, HTTP stub returns `200` with a declared body.

**Observations:** HTTP 201 response, number of rows saved, Kafka messages received, exceptions, and when they occurred. These are measurements taken after triggering.

**Conclusions:** "The service allowed ordering beyond stock" or "the consumer mishandled duplicate events." Conclusions must rest on observations at the proper boundary; a CI setup error can cause an assertion failure without proving a product defect.

Example of a concise record:

```text
GIVEN:
  inventory[SKU-42].available = 2
  requestId = it-run-0031
  shipping service = HTTP stub returning shippingFee=15000
WHEN:
  POST /api/orders
  {"requestId":"it-run-0031","sku":"SKU-42","quantity":3}
EXPECTED:
  HTTP 409; no orders row for requestId
OBSERVED:
  HTTP 201; 1 orders row with quantity=3
CONCLUSION TO INVESTIGATE:
  Rule rejecting orders exceeding stock is not enforced as expected.
```

The info above is only illustrative; real replay also requires knowing the application version of the endpoint, schema, how stock was seeded, and whether another thread/consumer updated stock while the test ran.

## 4. Determining the Minimal Input Set by Risk

There is no fixed checklist for every test. An effective approach starts from the **failed assertion** and traces backward to every condition that could influence it.

### 4.1. When failing at the API

Capture method, path, query parameters, content type, actual body sent, **business-relevant** headers (locale, tenant, idempotency key, version, correlation ID), and describe auth with safe test data. Distinguish intended request headers from what the HTTP client actually transmitted; when suspecting serialization issues, pull the HTTP stub's request journal or sanitized logs.

Never store Authorization bearer tokens, session cookies, or passwords in a reproduction bundle. Replace them with **instructions to mint a fresh test token** carrying the relevant roles/claims. If a bug involves expiration, preserve the relative expiry offset or test timestamp without storing secret tokens.

### 4.2. When failing at the database

Capture the **schema and pre-action rows**: primary keys, foreign keys, business keys, statuses, fields involved in query/constraint predicates, and seed order. Record migration versions and the database engine. A final `orders` row does not tell you what `inventory.available` was at request time.

For transaction failures, record who opened the transaction, which data was already committed, and which connection/transaction the assertion used to read. `@Transactional` on a test calling a service on the same thread may roll back data, while an HTTP server running on another thread commits independently.

### 4.3. When failing at messaging

Capture topic/queue, message key, event ID, schema version, sanitized payload, headers, partition/offset if observed, consumer group, offset policy, publish order, and pre-consumer state. When replaying in Kafka, physical offsets may differ; **eventId, key, and logical order** usually matter more than recreating exact offsets.

If a message was delivered multiple times, record delivery count, order, intervals between deliveries, and consumer processing state before the second delivery. Recording only "OrderCreated event" is far too little.

### 4.4. When failing due to external dependencies

For Mockito, capture the exact method and stubbed arguments, configured return value or exception, and expected invocation count. For WireMock/MockWebServer, record method, path, query/header matchers, response body/status, delays, state resets, and scenario mapping order. **Stubs are test inputs**, not proof that the real external service returns those values.

If the test uses a provider sandbox, record environment name, contract version, test resource IDs, and creation steps; never copy real production data or credentials into artifacts.

### 4.5. When failing intermittently

Capture seeds, clock, timezone, locale, parallelism settings, repeat counts, schedules, worker/consumer IDs, thread names, retry policies, and wait intervals. For races, capturing a single payload **is often insufficient**: you need reproducible synchronization/timing conditions, such as two concurrent requests sharing `requestId` using a barrier to collide at the contention point.

## 5. Designing Fixtures That Are Both Isolated and Replayable

A good fixture combines **deterministic inputs** with **state free from interference by other tests**.

### 5.1. Dedicated data keys and specific runs

Two valid approaches depending on the goal:

- **Run isolation:** each test run generates a namespace like `it-<UUID>` to prevent key collisions during parallel runs. You must log the **actual generated values** to trace failures.
- **Exact replay:** run against a reset database/schema reusing the recorded namespace, row IDs, seeds, or requestId. This stays closer to the failing run, though it demands a completely isolated environment to avoid colliding with old data.

Example:

```java
String runId = "it-" + UUID.randomUUID();
String requestId = "order-" + runId;
String sku = "SKU-" + runId;

// Store runId/requestId/sku in diagnostic context when the test fails.
// For exact replay, reuse those values on a fresh test DB.
```

UUIDs provide isolation, yet **do not automatically guarantee verbatim replay**: the next run gets a different UUID unless you feed back the saved value. For tests needing only uniqueness, you can perform a logical replay with a fresh ID and identical input properties; reports should distinguish *exact replay* from *equivalent replay*.

### 5.2. Using controllable random seeds

If a fixture picks quantities, prices, item counts, or data ordering, avoid unlogged randomness:

```java
long fixtureSeed = 82_041L;
Random random = new Random(fixtureSeed);
int quantity = 1 + random.nextInt(5);

// Log both fixtureSeed and actual quantity.
// Java Random reproduces the sequence given the same algorithm,
// call order, and data-generation code.
```

**Recording only the seed is not always enough** if the fixture generator code, RNG call order, or library version changes. For critical cases, log the **actual generated values** too; the seed reproduces the generation process rather than replacing an input snapshot.

### 5.3. Controlling clocks and timezones

Failures involving expiry dates, billing cutoffs, timezones, or daylight saving depend on timestamps:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-02-28T23:59:59Z"),
    ZoneOffset.UTC
);
```

Design the application to inject `Clock` via dependency injection so tests can supply fixed clocks. In HTTP tests with Spring TestContext, configure test bean/clock overrides appropriately and record timestamps/timezones in the reproduction bundle. Never alter the CI machine's system clock, as that disrupts Docker, TLS, Kafka, and other tests.

### 5.4. Fixtures must commit when read by another thread

Example:

1. JUnit creates a customer row inside the test's uncommitted transaction.
2. Test sends HTTP request to the real server on `RANDOM_PORT`.
3. Controller runs on another server thread and cannot see the uncommitted row.
4. Endpoint returns `404 Customer not found` even though the test thinks the customer was created.

This is a **test precondition/transaction setup bug**, not proof that customer lookup is broken. Reproduction bundles must note **commit timing** and seeding method. For HTTP/consumers, prefer fixtures committed via SQL or a separate setup transaction, followed by explicit cleanup.

## 6. Sample Pattern: JUnit + Spring TestContext + PostgreSQL Testcontainers

Suppose a Spring Boot application exposes `POST /api/orders`. If `quantity` exceeds `inventory.available_quantity`, the expected contract is **HTTP 409 Conflict** and **no order saved**. The example illustrates an integration test catching a case where the app might wrongly return 201.

The application assumes migrations created:

- `inventory(sku, available_quantity)` with unique `sku`.
- `orders(id, request_id, sku, quantity)`.
- Request JSON with `requestId`, `sku`, `quantity`; error response with `code` and `message`.

Table and DTO names are an **illustrative contract** and must be adapted to your project before running. Uses Java 17+, Spring Boot Test, JUnit Jupiter, AssertJ, Spring JDBC, and Testcontainers PostgreSQL. Do not run this test on H2 when verifying real PostgreSQL behavior.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderInsufficientStockIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;
    private String sku;

    @Test
    void orderBeyondAvailableStock_mustReturn409WithoutSaving() {
        String runId = "it-" + UUID.randomUUID();
        requestId = "order-" + runId;
        sku = "SKU-" + runId;
        int available = 2;
        int requested = 3;

        // GIVEN: committed DB fixture, readable by the HTTP server.
        jdbc.update(
            "INSERT INTO inventory(sku, available_quantity) VALUES (?, ?)",
            sku, available
        );

        String actualStatus = "request not sent";
        Long matchingOrders = null;

        try {
            // WHEN: real HTTP call, preserving actual request sent.
            var payload = new CreateOrderRequest(
                requestId, sku, requested
            );
            ResponseEntity<OrderError> response =
                http.postForEntity(
                    "/api/orders", payload, OrderError.class
                );
            actualStatus = response.getStatusCode().toString();

            // OBSERVE: query DB after HTTP response, not relying on
            // objects in service persistence context.
            matchingOrders = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE request_id = ?",
                Long.class, requestId
            );

            // THEN: business contract expectations.
            assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CONFLICT);
            assertThat(matchingOrders).isZero();

        } catch (RuntimeException | AssertionError failure) {
            // Print only synthetic test data created in this test, never secrets.
            System.err.printf(
                "REPRO test=OrderInsufficientStockIT " +
                "requestId=%s sku=%s available=%d requested=%d " +
                "actualHttp=%s matchingOrders=%s postgresImage=%s%n",
                requestId, sku, available, requested,
                actualStatus, matchingOrders, "postgres:16-alpine"
            );
            throw failure;
        }
    }

    @AfterEach
    void cleanup() {
        // Assumes this scenario emits no outbox/events and has no other
        // FKs. With async side effects, cleanup must cover them too.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
        if (sku != null) {
            jdbc.update(
                "DELETE FROM inventory WHERE sku = ?", sku
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderError(String code, String message) {}
}
```

### 6.1. What does the snippet actually record?

- **Scenario identity:** test name and unique `requestId`/`sku` for this run.
- **Pre-Act fixture:** one SKU with stock equal to 2.
- **Triggering request:** `POST /api/orders` with `quantity = 3`.
- **Environment:** PostgreSQL 16 image `postgres:16-alpine` via Testcontainers and dynamic datasource.
- **Observations:** actual HTTP status and `orders` row count matching `requestId`.
- **Expected:** HTTP 409 and zero saved orders.

Printed failure output is only **part of a reproduction bundle**. For exact replay, CI should also attach commit SHA, migration versions, and test profile, while ensuring clean DB recreation can reuse the old `requestId`. If a bug occurs only on a mutable image tag that later updated, record the image digest in CI run metadata whenever possible rather than relying solely on the tag name.

### 6.2. Why separate diagnostics from assertions?

`try/catch` captures reproducible state and then **rethrows the error** so JUnit preserves the failure result. Never catch `AssertionError` and return success or fake a response. `matchingOrders` is queried *before* assertions so that even if HTTP status fails, you already know whether a row was persisted.

This remains a minimal example: if the HTTP call succeeds while `jdbc.queryForObject` fails because the schema was unready, the exception and diagnostics reveal DB reading broke; do not conclude the app persisted wrong data when no row could be observed.

### 6.3. Cleanup and evidence preservation must not conflict

`@AfterEach` runs after the test, so reproducible info must be collected **before cleanup**. In real systems, `order_items`, outboxes, Kafka events, and projection-writing consumers may exist; clean up by ownership identifiers in FK/async order. If cleanup fails, JUnit must surface the teardown failure without hiding or discarding the original error.

Never save **uncontrolled full DB dumps** just to reproduce one case: they easily contain PII and unrelated test data. Prefer a **fixture creation recipe** plus a snapshot of fields directly involved in the failing condition.

## 7. Reproduction Bundle: Minimal Transferable Record

A reproduction record should be concise, structured, linked to CI artifacts, and free of secrets. Below is an illustrative YAML format, **not lesson metadata**:

```yaml
reproduction:
  test: "OrderInsufficientStockIT.orderBeyondAvailableStock_mustReturn409WithoutSaving"
  ci_job: "orders-it-1842"
  commit: "<commit-sha-of-actual-failed-run>"
  profile: "integration-test"

environment:
  java: "17"
  spring_boot: "<version-from-build>"
  postgres_image: "postgres:16-alpine"
  postgres_image_digest: "<resolved-image-digest-if-recorded>"
  migrations: ["V001", "V002", "V003"]
  timezone: "UTC"
  db_isolation: "fresh-test-database"

fixture_before_act:
  inventory:
    - sku: "SKU-it-91a3"
      available_quantity: 2
  orders_for_request_id: 0
  fixture_committed: true

trigger:
  sequence: 1
  protocol: "HTTP"
  method: "POST"
  path: "/api/orders"
  content_type: "application/json"
  body:
    requestId: "order-it-91a3"
    sku: "SKU-it-91a3"
    quantity: 3

expected:
  http_status: 409
  orders_count: 0

observed:
  http_status: 201
  orders_count: 1
  request_id: "order-it-91a3"

replay:
  setup: "Start a fresh test DB and apply the migrations listed above"
  seed: "Insert inventory SKU-it-91a3, available_quantity=2"
  act: "Resend POST from trigger section"
  assert: "HTTP 409 and no orders row for requestId"
  cleanup: "Delete data by requestId/SKU in test DB"
```

**Never copy placeholders as real data**: `commit`, versions, image digests, and migrations must come from the actual failing CI run. If any cannot be determined, write `unknown` and document the limitation rather than fabricating versions. `orders_for_request_id: 0` is meaningful only when observed pre-Act on the exact datasource/schema.

This YAML record does not replace error logs, test source, or migrations. It serves as an **index of elements needed to recreate** the failure and the reasoning chain: data → action → expected/actual.

### Data to keep directly vs. data to reference

| Keep directly in bundle | Reference or regenerate |
|---|---|
| Test ID, synthetic requestId/eventId, synthetic fixture values | Test source at commit SHA; do not copy the entire repo |
| HTTP method/path and sanitized body | Fresh test token minted via CI tooling |
| Seed, clock, timezone, action sequence | DB passwords, API keys, client secrets |
| Image name/tag/migrations and readiness status | Binary images pulled from registry with verified digests |
| Expected/actual, exception type, correlation ID | Full logs stored with access controls and retention limits |
| Minimal stub mappings used | Real production data; substitute synthetic fixtures with matching properties |

## 8. Recording Inputs Before Act and Evidence After Act

If you capture logs only when an assertion fails, the application may already have mutated the database, emitted messages, or cleanup may have erased data. A clear strategy:

```mermaid
flowchart TD
    A["Generate runId and fixture"] --> B["Log config + pre-Act inputs"]
    B --> C["Commit fixture / verify preconditions"]
    C --> D["Trigger request or message"]
    D --> E["Collect response, DB/broker observations"]
    E --> F{"Assertions pass?"}
    F -- "Yes" --> G["Keep minimal logs"]
    F -- "No" --> H["Export redacted reproduction bundle"]
    G --> I["Cleanup"]
    H --> I
```

**Pre-Act snapshot:** record fixture values and keys upfront instead of waiting until after Act to read `inventory.available_quantity`, because business logic may have decremented stock. For databases, verify `COUNT(*)` before and after to prove assertions did not falsely pass on stale rows.

**Post-Act observations:** capture responses, statuses, event IDs, row counts, SQLStates, or consumer errors with timestamps/IDs. These are outputs for pinpointing the failing boundary, not original inputs.

**Final cleanup:** run even on failure without deleting or rewriting the generated bundle. If a database must be preserved for deep investigation, do so only in a controlled isolated test environment with approval; defaulting to a state-recreation recipe is safer and cheaper.

## 9. Reproducing Failures from Messaging, Timing, and Concurrency

Not every bug needs only one JSON request and one SQL row. With messaging and concurrency, **time-ordered inputs** are part of the scenario.

### 9.1. Kafka and consumers

Suppose a test emits two `OrderCreated` records sharing `eventId` to verify idempotency. The bundle must record:

- Topic, event key, and `eventId`; payload/schema version of each record.
- Publish order, delivery count, relative intervals, or synchronization conditions between publishes.
- Consumer group and offset policy; DB state before sending records.
- Relevant broker/Testcontainers image and topic settings.
- Projection/rows before and after consumer processing, Awaitility deadline.
- Serialization/handler errors and correlation IDs from logs.

To replay, use a fresh group ID or reset offsets in an isolated environment matching the test goal. Do not expect physical Kafka offsets on a rerun to match identically, as offsets depend on topic history.

### 9.2. Awaiting asynchronous processing via asserted conditions

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

This illustrative code assumes table `order_projection(event_id)` and an initialized `eventId`. Timing out after 20 seconds **does not prove Kafka broke**: the producer may not have sent, consumer may not be ready, transaction may be uncommitted, mapping may be wrong, or the test probe may read the wrong DB. For replay, log the wait condition, deadline, broker state, and event trace.

### 9.3. Race conditions need controllable execution schedules

For example, two HTTP requests with the same `idempotencyKey` enter the service concurrently and create two orders. Recording a list of two requests is insufficient if the bug triggers only when both transactions simultaneously pass a "does not exist" check.

Build scenarios with **barriers/latches at test-designed synchronization points**, or an executor signaling both requests to start together. Record worker count, isolation level, shared key, concurrency trigger, and reproduction rate. Do not rely on `Thread.sleep(100)` to guarantee a race occurs; that is merely a relative pause dependent on OS and CI scheduling.

### 9.4. Real timestamps vs. logical ordering

For async events, timestamps aid debugging, yet **causal ordering** usually matters more than absolute milliseconds:

```text
t0: fixture inventory committed
t1: POST /orders accepted
t2: orders row committed
t3: outbox event published
t4: consumer received event
t5: projection assertion timeout
```

If t3 or t4 was not observed, record `not observed` instead of filling in an idealized order. This is crucial to avoid misattributing root causes during replay.

## 10. Frequently Forgotten Environment Variables

Record each item whenever it can affect the test or is a required version constraint:

| Group | What to save or describe | What not to do |
|---|---|---|
| Source/build | Commit SHA, test class/method, JDK, relevant dependency versions | Write "latest" without a SHA. |
| Spring | Active profiles, feature flags, relevant property overrides | Dump every environment variable including secrets. |
| Database | Engine/image, migration identifiers, schema, transaction/isolation | Say only "PostgreSQL" when the bug involves schemas/versions. |
| HTTP | Logical base URL, dynamically assigned port if needed in logs, content type/contract | Hardcode Testcontainers host port for later replay. |
| Messaging | Broker image, topic/group, serializer/schema version | Assume broker started equals consumer ready. |
| Time/locale | Clock, timezone, locale, currency/rounding policy | Rely on the CI machine's current wall-clock time. |
| Runtime | Parallelism, retry/backoff, timeouts, test order if racing suspected | Blindly increase timeouts without investigating. |
| External doubles | Mock stubbings, HTTP stub mappings/delays, state resets | Infer real provider behavior from a stub. |
| Runner | OS/architecture, Docker availability, resource limits if impactful | Treat every CI failure as a product bug. |

**Note on dynamic config:** `@DynamicPropertySource` and Testcontainers assign JDBC URLs, mapped ports, or Kafka bootstrap servers per run. In the bundle, record **configuration paths** and chosen endpoints when investigating; during replay, always acquire fresh endpoints from the new container rather than hardcoding old ports.

## 11. Workflow When CI Reports a Failing Test

### Step 1 — Identify the exact run

Record build ID, job ID, commit SHA, test name, timestamp, and outcome. If the pipeline auto-retries, separate the **first failure** from **retries** without overwriting first-failure evidence.

### Step 2 — Confirm the failing stage

Determine whether failure happened during Docker/Testcontainers startup, Spring context/migrations, fixture setup, request execution, async outcome, or assertions. If Docker failed to provision, you have no evidence of a product defect; the reproduction recipe then describes runner infrastructure.

### Step 3 — Extract the exact Given

Record seeded fixtures and pre-Act state: row counts, business keys, key values, commit status, stub mappings, and clock. Filter queries by `requestId`/`eventId` to avoid mixing in other tests' data.

### Step 4 — Extract the exact When

Record the exact requests/messages along with execution order and retry policies. When using a real HTTP client, record actual transmitted headers/JSON rather than only the intended DTO.

### Step 5 — Extract the exact Then

Record expected/actual values and evidence near the failing boundary: sanitized response bodies, SQLStates, message keys/topics, consumer exceptions, row states. Attach correlation IDs linking HTTP to database/messaging.

### Step 6 — Minimize data while preserving the failure

Start from the failing fixture; progressively strip irrelevant rows/fields and rerun in isolation. If removing a field makes the bug disappear, that field must stay. This is **reproduction minimization**, not tweaking assertions to pass.

### Step 7 — Execute replay

Spin up the matching engine/version, run migrations, seed recorded fixtures, configure clocks/stubs, and resend the trigger. Check whether the same failure signature recurs. If it does not reproduce, document differences (timing, payload, image, profile) and investigate further.

### Step 8 — Turn into a stable regression test

After fixing the root cause, preserve the minimal scenario: sufficient Given, Act across the boundary being protected, and Then based on observable outcomes. Ensure standalone, suite, and CI runs never depend on stale data; store replay elements as fixtures rather than relying on one-off run artifacts.

## 12. Common Mistakes That Prevent Bug Reproduction

### 12.1. Sending only a stack trace or assertion screenshot

`Expected 201 but was 500` does not show request bodies or database state. Include sanitized request/fixtures, versions, correlation IDs, and server root cause.

### 12.2. Not saving randomly generated IDs and seeds

Tests using `UUID.randomUUID()` or Faker often report only "some random customer failed." Log actual values, seeds, library/versions, and generation order when relevant.

### 12.3. Saving DB state only after side effects occurred

Inventory being 0 after a request does not prove initial inventory was 0. Capture snapshots/fixtures **before** Act, then record postconditions.

### 12.4. Treating rolled-back data as irrelevant

JUnit transactions may roll back same-thread service calls, whereas HTTP servers and Kafka consumers use separate transactions. If setup data never committed, producers/consumers cannot see the fixture; document transaction boundaries and commit timing.

### 12.5. Saving only one request when failure requires a sequence

Bugs in idempotency, retries, state machines, or duplicate events depend on request/message sequences and intermediate state. Reproduction bundles must express the sequence rather than detaching the last request from history.

### 12.6. Copying raw secrets or PII into CI artifacts

API keys, Authorization headers, cookies, payment details, or personal info should never be stored for replay. Use freshly minted test tokens, synthetic accounts, redaction, and synthetic data reproducing the same triggering traits.

### 12.7. Hardcoding container info from the failing run

Host ports of `PostgreSQLContainer` and Kafka bootstrap servers change across runs. On replay, fetch fresh endpoints from Testcontainers; use tags/digests and migrations to recreate dependencies instead of reusing old host ports.

### 12.8. Rerunning the test until green and deleting first-run logs

"Passes on retry" does not prove the root cause vanished. It may stem from races, fixture leaks, or dependency readiness. Keep initial failure evidence, retry counts, and wait intervals.

### 12.9. Fixture builders computing expected values via production code

If a fixture calls the product's pricing/calculation code to build expected values, the test can repeat the bug and still pass. Expectations must come from an independent business contract; reproduction bundles should explicitly include both inputs and expected results.

### 12.10. Dumping excessive data without rerun instructions

A multi-gigabyte database dump does not replace migration commands, fixture seeds, and request triggers. Recipients need a **small, safe, ordered** recipe alongside knowing which artifacts exist strictly for diagnosis.

## 13. Practice Exercise: Reproducing an Intermittent Failure

**Context:** In CI, `duplicateOrder_shouldNotCreateSecondOrder` fails intermittently. The application accepts two `POST /api/orders` requests with the same `requestId`, writes to PostgreSQL, emits a Kafka event, and a consumer updates a projection.

### Tasks

1. List the **mandatory inputs** to reproduce: `requestId`, body, `orders` state before Act, migration version, test profile, Kafka topic/group, retry policy, and how the two requests were dispatched.
2. Separate **input data** from **post-Act evidence** such as each request's HTTP status, two `orderId`s, outbox events, and projection row counts.
3. Design fixtures with unique `requestId` and isolated DB. For exact replay, reuse the old ID in a fresh environment.
4. Write a recipe using controlled synchronization instead of `Thread.sleep(50)` to reliably hit the race window.
5. Explain why asserting "at least one order exists" misses duplicates, and replace it with `COUNT(*) == 1` on the exact `requestId`.
6. Specify cleanup ensuring data from both requests and async messages do not linger after failure.
7. Identify info to redact from CI artifacts if auth tokens or customer data are involved.

### Sample investigation sheet

| Field | Value or data to collect |
|---|---|
| Test + commit | `duplicateOrder_shouldNotCreateSecondOrder` at the exact failing CI commit |
| Given | No order with `requestId`; customer/stock fixtures committed |
| When | Two POSTs with same `requestId`, payloads, ordering, and synchronization |
| Database | PostgreSQL image/version, migrations, isolation level |
| Broker | Kafka image, topic/group, eventId/key, initial consumer state |
| Expected | Only one order, one business effect per idempotency contract |
| Observed | HTTP status per request, order count/IDs, event/projection counts |
| Timing | Concurrency level, trigger/barrier, observed transaction timing |
| Replay | Spin up clean DB/topic, seed, dispatch both requests, await final state, compare |
| Cleanup | Delete by test ID, await side effects or isolate and destroy resources |

**Analysis approach:** if sending two requests sequentially does not reproduce the bug while sending them concurrently creates two orders, concurrency is a **decisive input**. Preserve that contention condition in the regression test. If failure happens only because another test shared `requestId`, fix fixture isolation rather than blaming product idempotency.

## 14. Reproduction Bundle Review Checklist

- [ ] Clear test ID, commit, CI job, and failure signature?
- [ ] Recorded actual sent requests/messages including method/path/body/relevant business headers?
- [ ] Pre-Act fixtures sufficient to trigger the branch: keys, FKs, quantities, statuses, and seed order?
- [ ] Fixtures needed by HTTP servers/consumers committed before they read?
- [ ] Randomly generated values, seeds, and clock/timezone captured when relevant?
- [ ] Described mocks/stubs/fakes and actually configured responses/delays?
- [ ] Dependency engines/images, migrations, Spring profiles, and feature flags documented for replay?
- [ ] For async, recorded topics/groups/keys/schemas/offset policies, publish order, and deadlines?
- [ ] For concurrency, recorded request count, synchronization conditions, and contention points?
- [ ] Expected and actual kept separate and tied to assertions/observation points?
- [ ] Recipe provided for clean environment setup, seeding, Act, Assert, and cleanup?
- [ ] Logs/artifacts scrubbed of PII and secrets; only minimal relevant data kept?
- [ ] Distinguished exact replay from equivalent replay and noted reproduction limits?
- [ ] On retries, preserved first failure results rather than keeping only the passing run?
- [ ] Regression test after fix no longer depends on other tests' data or ordering?

## 15. Self-Check Questions

**1. Are HTTP 500 and a stack trace alone enough to reproduce a bug?** Usually no; you need the request, pre-Act fixture state, configs/versions, and root cause to recreate the same conditions.

**2. Do random UUIDs make tests strictly repeatable?** No. They provide isolation; exact replay requires saving generated IDs and reusing them in a clean test environment. Equivalent replay can use fresh IDs while keeping identical input characteristics.

**3. Why record inventory before sending an order?** Because the request may update inventory; post-Act values do not necessarily reflect the precondition that selected the branch.

**4. Can a Kafka consumer timeout failure always be reproduced via an HTTP request alone?** Not always; it may require topics, groups, event payloads, partition assignments, transactions, consumer state, and publish timing.

**5. Why does `@Transactional` on an HTTP test fail to guarantee committed fixtures or complete cleanup?** The HTTP server runs in a different thread from JUnit's transaction; uncommitted data may be invisible, and server-committed rows are not rolled back with the test transaction.

**6. Should access tokens used during a failing test be stored?** No. Keep roles/claims, relevant expiry/properties, and instructions to mint fresh test tokens while redacting real tokens and personal info.

**7. Does a seed always reproduce randomly generated values?** Not if algorithms, library versions, or call sequences changed; record actual generated values too when they matter.

**8. Why save ordering and synchronization conditions for concurrency bugs?** Because identical payloads produce different outcomes sequentially versus concurrently; the execution schedule is part of the input.

**9. When should data from a failure be minimized?** After preserving the reproduction and verifying repeatability, strip unrelated fields/rows to build a small, understandable regression test that keeps the failure signature.

**Conclusion:** To reproduce failing integration test results, capture **inputs and pre-Act state**, **the actual triggered actions**, **dependency and timing configurations**, and **expected/actual outcomes with error traces**. A concise reproduction bundle with isolated fixtures, clear transaction boundaries, controlled seeds/IDs, and replay instructions lets the team turn a red CI run into an investigable, fixable bug protected by a stable regression test.
