# What a Passing Integration Test Can and Cannot Prove

## 1. What Does a "PASS" Result Actually Mean?

In the **Integration Overview** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, the goal is learning how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help produce reliable evidence in CI. Before writing more tests, however, you must understand precisely **what evidence a green test provides**.

A passing integration test can be stated carefully as:

> Given the code version, configuration, environment, input data, and dependencies set up in this run, the actual behavior satisfied **the conditions checked by the test**.

This is a **conditional and scoped** conclusion, not a certificate that the entire system is always right. If a test only calls `POST /api/orders`, checks HTTP `201 Created`, and stops, it has observed a successful HTTP response; passing alone does not prove an order row exists in PostgreSQL, an event was sent to Kafka, or duplicate order prevention works.

The strength of that conclusion can be visualized across four parts:

```text
EVIDENCE OF A TEST
  Executed scope:        HTTP → controller → service → repository → database
  Experimental setup:    code version + config + fixture + dependencies
  Observations:          HTTP status/body, data rows, events, exceptions...
  Assertions:            specific conditions the test compares against observations

PASS ⇒ The assertions held true under the conditional execution above.
PASS ⇏ All execution paths, datasets, and environments are correct.
```

When reading a test report, a more important question than "how many tests passed?" is **"which boundary does this test observe and which assertion protects which requirement?"**

## 2. What Can a Good Integration Test Confirm?

What you can conclude depends on **which components actually participate** and **what is observed**. A test can support the following conclusions when designed accordingly:

| What Can Be Confirmed | Conditions for a Valid Conclusion |
| --- | --- |
| API and inner layers collaborate properly for a scenario | Send the request through the real entry point, let real controller/service/repository execute, assert response and relevant side effects. |
| Integration configuration works in the test environment | Context starts successfully, datasource/client connects to the intended dependency, operations actually flow through that config. |
| Mappings, schemas, and SQL statements work with the tested database | Use a real database like PostgreSQL via Testcontainers; run migrations and execute actual writes/reads. |
| Data is persisted with the right state | After the operation, query via an independent connection or suitable observer, asserting meaningful records and values. |
| Transactions roll back in a specific failure case | Deliberately trigger the targeted failure, inspect response and data state **after** the failure, confirming data was not committed. |
| Producer emits a message with expected structure | Observe the message at the broker or a real receiver, asserting key, headers, payload, and correlation ID. |
| Consumer processes a message under tested conditions | Push a message into a real broker, wait with a bound, and assert the business state created by the consumer. |
| A known integration bug does not regress | Write a test pinning the input and conditions that caused the bug, ensuring assertions fail if the bug returns. |

For example, a test calling the ordering API and checking the corresponding row in PostgreSQL can show that **the HTTP → application → PostgreSQL flow works for that test data**. If Kafka is absent from the flow or never observed, that test cannot be used as evidence of successful event delivery.

"Can confirm" here does not mean mathematical proof across all inputs. Each run is one observed sample. Evidence quality rises when the environment resembles deployment on impactful dimensions, fixtures are realistic, assertions are strong enough, and tests repeat reliably.

## 3. What a Green Test **Cannot** Yet Prove

### 3.1. Does Not Prove Unexecuted Paths

The happy path for one order does not prove paths for out-of-stock items, malformed payloads, missing permissions, database timeouts, duplicate client requests, or two concurrent requests. One valid input does not represent every combination of inputs, initial states, and execution schedules.

Even a large suite only checks a **finite set of scenarios**. Thus the number of green tests never substitutes for selecting high-risk scenarios: schema mismatches, transaction bugs, race conditions, retries, migrations, or contract changes.

### 3.2. Does Not Prove Every Dependency Is Compatible When Mocks or Stubs Exist

For instance, using WireMock to simulate a payment partner can confirm that the application sends properly formatted requests and handles staged responses. It does **not** confirm that the real partner is up, accepts that request, keeps the same contract, or enforces the same rate-limit policy.

Similarly, mocking a repository narrows the scope to interaction between the service and the repository mock. Such tests help verify orchestration logic, yet do not prove Hibernate mappings, SQL, or transactions work against a real database.

### 3.3. Does Not Guarantee Production Behavior

Testcontainers lets you run real PostgreSQL or a real broker in tests, yet production can still differ in version, transaction configuration, data volume, network latency, certificates, connection counts, permissions, replication, or multi-node topology.

Passing on a developer laptop or CI is only evidence for the environment executed. Higher confidence requires adding contract tests, staging tests, post-deployment monitoring, and risk-driven non-functional tests.

### 3.4. Does Not Prove Performance, Load Capacity, or Information Security

One request completing in an integration test does not imply the system sustains thousands of requests per second or is free of deadlocks. An endpoint returning `201` does not prove other roles cannot invoke it, sensitive data is protected, or all vulnerabilities are eliminated.

Those claims require dedicated test designs: concurrency/load, fault injection, security/authorization, and resilience testing.

### 3.5. Does Not Guarantee "Exactly Once" from Observing One Event

If a test emits one message and sees the consumer process it once, that only confirms the observed run. It does not prove the consumer avoids duplicate processing when the broker redelivers, when an ack is lost, or after a process restart. To evaluate idempotency, you must intentionally deliver duplicate messages or simulate retries, then check that side effects were recorded only once.

### 3.6. Does Not Prove the Test Is Reliable When Assertions Are Weak

A test lacking meaningful assertions can still turn green. For example, `assertThat(response).isNotNull()` does not prove the server returned the right status or data; merely checking "no exception thrown" can let business discrepancies slip through. Conversely, tests relying on execution order, fixed wait durations, or shared data can fail randomly even when production code has no bugs.

**Reliability of conclusions** is always bounded by the reliability of the environment, data, and assertion set.

## 4. Actual Scope Shifts with How the Test Is Wired

Two tests sharing the same name `shouldCreateOrder()` yet wired to different infrastructure provide vastly different evidence:

| Test Wiring | What Can Be Concluded | What Should Not Be Concluded |
| --- | --- | --- |
| Real service + mocked repository | Service calls repository with expected data in the staged scenario. | SQL, mappings, and commits to PostgreSQL are right. |
| `@SpringBootTest` + in-memory H2 | Integration flow works under H2-compatible configuration and SQL. | PostgreSQL-specific SQL or production migrations behave identically. |
| Spring Boot + real HTTP + PostgreSQL Testcontainers | Request traverses real layers and data is saved/read on PostgreSQL in the tested scenario. | Kafka, HTTP partners, or production clusters work if they did not participate. |
| Real HTTP client + WireMock | Client serializes requests and handles stubbed responses per assertions. | Real partner service accepts requests or is healthy. |
| Real producer/consumer + Testcontainers broker | Tested message send/receive and handling succeeded on that broker. | Events never duplicate, messages never drop, or production throughput is met. |
| UI test spanning multiple systems | Tested end-to-end flow works in the assembled environment. | Every integration and every failure condition works. |

Note: annotation names alone do not prove the execution path. `@SpringBootTest` only describes how the Spring context is created. A `@MockBean`/`@MockitoBean`, datasource-swapping profile, fake queue, or replacement bean can shrink the real test boundary far below what the name "integration test" suggests.

## 5. Example: From "API Returns 201" to Persisted Data Evidence

Suppose a service has the contract:

- `POST /api/orders` accepts `requestId`, `productId`, and `quantity`.
- For valid requests, the API returns `201 Created` and `status = PENDING`.
- The application inserts exactly one row into `orders(request_id, status, quantity)`.

A test asserting only `201` would miss the bug "API returns success yet saves no data." The example below uses **JUnit 5**, **Spring Boot Test**, and **PostgreSQL via Testcontainers** to observe both HTTP and database state:

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class CreateOrderIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returnsCreatedAndPersistsOrder() {
        // Given: unique requestId for this run.
        requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "requestId", requestId,
                "productId", "SKU-42",
                "quantity", 2
        );

        // When: go through the application's real HTTP port.
        ResponseEntity<JsonNode> response =
                http.postForEntity("/api/orders", request, JsonNode.class);

        // Then: API satisfies the chosen contract.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        // And PostgreSQL has exactly one row with the expected data.
        List<Map<String, Object>> rows = jdbc.queryForList(
                "select status, quantity from orders where request_id = ?",
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
    }

    @AfterEach
    void cleanUp() {
        if (requestId != null) {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**Assumptions of the example:** the application has the endpoint/schema described above, migrations or schema creation configured, and test dependencies including `spring-boot-starter-test`, `org.testcontainers:junit-jupiter`, and Testcontainers' PostgreSQL module. This is a template to adapt to your domain, not code you can paste into any project and run immediately.

The example intentionally uses `RANDOM_PORT` so requests traverse the HTTP server, uses `JdbcTemplate` to query PostgreSQL by unique `requestId`, and cleans up data afterward. This prevents stale rows or other tests from causing false passes. When schemas have child tables or foreign keys, fixture cleanup must respect data relationships; real systems should adopt a unified reset/data-isolation strategy across the suite.

**What can be stated once the test PASSES:**

> Under this configuration and test data, the order creation endpoint returned `201`, the response status was `PENDING`, and PostgreSQL in the container held exactly one row identified by `requestId` with the expected `status`/`quantity`.

**What cannot yet be stated:** "Every order is persisted properly," "an event was sent to the broker," "retries cannot create duplicates," "all failure cases roll back," or "production definitely works."

In the real-HTTP model above, the request runs on a separate server thread. Never assume putting `@Transactional` on the test method rolls back all writes inside the request; the test thread's transaction and the server transaction are not automatically the same. To prove rollback, induce a controlled error and inspect data **after** the failed request.

## 6. Turning a Strong Claim Into a Suitable Set of Evidence

To broaden what you can conclude, add tests according to **observable requirements**, not just more test names:

| To Have Basis for Claiming | Scenario / Verification to Add |
| --- | --- |
| "Order is saved successfully" | Send HTTP request, assert response, and read the row from a real database. |
| "No partial data saved on failure" | Inject failure after an intermediate write, assert transaction rolled back and no invalid data remains. |
| "Repeated requests do not create two orders" | Resend the same idempotency key/request ID, assert contract response and only one record/side effect exists. |
| "Event is published" | Integrate a real broker, read the message on the target topic/queue, and assert key, payload, and headers. |
| "Consumer handles the event" | Send a real message into the broker, wait with a bound, verify data or state mutated by the consumer. |
| "Consumer is safe against redelivery" | Send duplicate messages with the same event ID, assert only one business side effect exists. |
| "Client handles partner errors properly" | Stage controlled `429`/`500`/timeout responses, assert retry/backoff/fallback per contract; use a real partner environment when verifying compatibility. |
| "Unauthorized callers cannot create orders" | Send requests with invalid tokens/roles across the real auth boundary, assert rejection and zero data created. |
| "System handles target load" | Run load tests with explicit concurrent users, workload, data, and latency/error-rate thresholds. |

Especially for async processing, avoid using `Thread.sleep(5000)` as stability proof. Replace it with condition-based waiting and a finite timeout, e.g., Awaitility waiting until the event record appears:

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(eventRepository.findByEventId(eventId)).hasSize(1);
});
```

This snippet is meaningful only if `eventRepository` is a real observation source tied to the contract and the record is created by the consumer under test. Condition waiting reduces flakiness yet **does not** prove the system always finishes under 10 seconds in every environment. To verify "no duplicate records," you must design a dedicated observation after sending duplicate messages or simulating redelivery.

## 7. Sources Creating a "False Sense of Safety" Even When CI Is Green

1. **Asserting the wrong thing to prove.** Checking only HTTP status yet concluding database commit; checking only that a mock method was called yet concluding the message reached the broker.
2. **Silently replacing real components with test doubles.** A profile may activate H2, mock beans, or fake clients; you must know which boundary is genuinely exercised.
3. **Test data distorting observations.** Leftover rows from an earlier test, fixed keys, or shared fixtures can make queries return "correct" even when the current run failed.
4. **Test-managed rollback masking transaction bugs.** Reading data inside the same test transaction is not equivalent to verifying committed data; with HTTP on a separate thread, test rollback does not cover all side effects.
5. **Asserting before async work completes.** Querying too early causes flaky failures; overly long fixed sleeps are both slow and unreliable.
6. **Ignoring failures in secondary paths.** API returns `201` while event publishing failed or outbox writing failed, if the test never checks that side effect.
7. **Test environment differs at production risk points.** Different DB engines, schema versions, isolation settings, or auth can leave CI green while deployment breaks.
8. **Order dependencies and shared resources.** Passing alone yet failing in parallel; evidence quality is low because execution conditions are uncontrolled.

Fixing these sources of distortion typically increases the value of 10 existing tests more than adding 100 tests repeating the same weak assertion.

## 8. Communicating Test Results Responsibly

When reporting to other engineers or decision-makers, state **scope, observations, conditions, and limitations**. Compare:

| Misleading Phrasing | Evidence-Backed Phrasing |
| --- | --- |
| "Ordering works flawlessly." | "The order creation flow with valid payloads returned `201` and saved one record in PostgreSQL Testcontainers." |
| "Payment integration is verified." | "The client called the simulated endpoint per the current contract and handled `200`, `400`, and `500` responses in staged cases." |
| "Kafka processes exactly once." | "When sending the same event ID twice in the test, the consumer created only one business record per that scenario's assertions." |
| "Transaction tests passed so data cannot be lost." | "Controlled failure scenarios rolled back observed DB changes; crash and distributed failure cases require separate testing." |
| "CI is green so deploying carries no risk." | "The CI integration suite passed on the declared images, configs, and fixtures; production risks outside test scope still require monitoring." |

For each test, you can use this reasoning template:

> **In** environment [config, dependencies, versions], **when** performing [inputs and actions], **we observed** [response/state/event] satisfying [assertions]. **This test does not yet cover** [untested failure paths, dependencies, or conditions].

Writing this way turns tests into living documentation of verified behavior while exposing gaps that need prioritizing.

## 9. Checklist Before Trusting a Green Integration Test

- **Boundary:** Which components did the real request traverse? Which components were mocked/stubbed or disabled?
- **Environment:** Which DB/broker, schema, version, profile, and configuration did the test run against?
- **Assertions:** Did it verify business outcomes and relevant side effects, or merely HTTP status / no exceptions?
- **Transactions:** Were results read from the test's transaction or from committed state?
- **Data:** Are fixtures valid, uniquely identifiable per run, and cleaned/isolated under parallel execution?
- **Asynchrony:** Did it wait on conditions with a sensible timeout and verify the real receiver?
- **Failure cases:** Did it exercise invalid inputs, timeouts, retries, rollbacks, redeliveries, or duplicates per risk?
- **Conclusions:** Does the post-test claim stay within what was actually observed?

### Reasoning Exercise

Suppose a `createOrder()` test boots the Spring context, mocks `PaymentClient`, sends an HTTP request, sees `201`, and verifies the saved order in PostgreSQL Testcontainers. Evaluate three claims:

1. **"Verified order persistence in PostgreSQL for a valid scenario."** Grounded, provided the assertion reads the newly created row and schema/test data are controlled.
2. **"Verified the real payment system accepts transactions."** Ungrounded, because `PaymentClient` is mocked.
3. **"Guaranteed no duplicate orders on retries."** Ungrounded, because no repeated requests were sent and idempotency was never tested.

Add another test sending the same `requestId` twice, then assert the row count and response per contract. Only then do you have concrete evidence for the **tested retry case**, still not covering all forms of concurrency and distributed failures.

## Conclusion

A passing integration test is **scoped yet highly valuable empirical evidence**: a real interaction satisfied meaningful assertions under controlled conditions. A test's value comes from defining the right integration boundary, using appropriate dependencies, observing real state, and never stating conclusions beyond what was actually tested. When limits are stated explicitly, green tests help teams decide accurately what to trust and what to test next.
