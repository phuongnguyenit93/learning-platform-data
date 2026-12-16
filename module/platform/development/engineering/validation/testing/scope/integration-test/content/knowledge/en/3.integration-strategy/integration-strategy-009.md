# Assessing Residual Risk After Each Integration Level

> **Chapter:** Integration Strategy  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Context:** Design integration tests verifying real interactions across API, service, database, messaging, and external dependencies; apply JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

A green test is **evidence only for what the test actually observed**, not a guarantee that the whole system is defect-free. In an integration strategy, the question to answer after every level is: **Which risks were reduced by the new evidence, which risks remain, and what next step should verify them?**

## Learning Objectives

After this lesson, you will be able to:

1. Explain **residual risk** in integration testing and distinguish it from known defects, inherent risk, and test coverage.
2. List test levels from unit, module integration, persistence, adapters, messaging, up to cross-service coordination, and pinpoint what remains **unproven** at each level.
3. Build a risk register tied to boundaries, failure scenarios, evidence, confidence, owners, and next actions.
4. Evaluate how JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and async tests reduce or leave behind risk.
5. Select the next test level based on impact, failure likelihood, existing evidence, and CI environment cost.
6. Decide whether to accept, mitigate, or block a release when risk remains after testing.

## 1. What Is “Residual Risk”?

**Integration risk** is the possibility that a mismatch where components exchange data or coordinate state causes an unwanted outcome. Examples: API returns success yet misses writing a record, event is never published, consumer processes twice, or HTTP client retries repeat an external side effect.

**Inherent risk** is the risk before accounting for current controls and evidence. **Residual risk** is the portion of risk that can still materialize after executing controls and tests within a defined scope. It includes:

- **Untested behavior:** tests cover only the happy path, skipping rollbacks, timeouts, or message redelivery.
- **Tested behavior with insufficiently realistic scope:** repository was mocked so SQL constraints are unknown; HTTP adapter was mocked so real serialization/timeouts are unknown.
- **Behavior tested with non-representative data or environments:** production runs PostgreSQL while tests use H2; CI runs real Kafka yet partition or authentication config differs from production.
- **Unpredictable or hard-to-reproduce behavior:** race conditions, ill-timed network drops, node restarts, cross-team schema changes.
- **Limits of evidence:** a test passing once on one version, dataset, and topology does not prove all future conditions.

Defects already found and unfixed are **known open issues**; track them separately, as they generally raise current risk. **Green test counts** or **coverage percentages** do not themselves measure residual risk: high coverage can still miss commit, serialization, retry, or concurrent data bugs.

### Mental Model

```mermaid
flowchart LR
    R["Inherent risk at boundary"] --> C["Controls + tests at chosen scope"]
    C --> E["Evidence: what was observed and run conditions"]
    E --> G["Assessment: reduced / unclear / still high"]
    G --> N["Decision: test more, fix, monitor, or accept"]
    N --> R2["Residual risk with an assigned owner"]
```

**Do not mechanically subtract a coverage percentage from risk.** A test only updates the risk assessment when it can detect the relevant failure class and runs under sufficiently representative conditions. Failed, skipped, or flaky tests never count as risk-reducing evidence.

## 2. Defining “Integration Level” by Executed Boundary

There is no single mandatory integration-level sequence for every architecture. For analysis in this lesson, use the **L0–L6** scale below as a **practical analytical framework**, not official JUnit or Spring terminology.

| Level | Typical Test Scope | What Passing Tests Support Concluding | Main Remaining Risks |
|---|---|---|---|
| **L0 — Unit/logic** | Domain services, functions, mocked collaborators | Business rules and logic branches on chosen fixtures | HTTP mapping, SQL/schema, network, broker, commit, configuration |
| **L1 — Module integration** | Multiple real beans/modules inside one JVM | Cross-module contracts and call flows, DI, in-app data conversions | Real persistence, out-of-process protocols, latency, DB rollbacks |
| **L2 — Persistence** | Spring + repository/JPA/JDBC + real DB via Testcontainers | SQL dialect, migrations, constraints, transactions, data mapping in test scope | HTTP binding, external clients, event publish/consume, multi-service topology |
| **L3 — API and adapters** | Real API; real HTTP client hitting controlled stub server; real DB if in slice | Status/body, serialization, validation, HTTP error mapping, timeouts/retries, local side effects | Real provider, broker mechanics, async event handling, multi-instance behavior |
| **L4 — Messaging** | Real publisher/consumer and broker container | Schema/key/topic, listeners, ack/retry, duplicate handling, observed async outcomes | Full workflow coupling, production config, multi-node networking/infra |
| **L5 — Cross-service / E2E** | Multiple deployed services with required dependencies | Selected end-to-end business flows and inter-process interactions | Rare edge cases, large-scale configs, concurrent faults, production data |
| **L6 — Release & operations** | Staging/prod canary, metrics, traces, alerts, rollback | Impact detection under near-real environments and operational response | Rare faults, future load, dependency changes, unseen scenarios |

Two things to remember:

1. **Levels are not strictly sequential.** You can test an HTTP client standalone before full persistence exists, or test a Kafka adapter independently of the Orders API. A higher level does not automatically prove every condition of lower levels was checked.
2. **Realism must attach to the boundary.** `@SpringBootTest` only means the Spring context started; if the Kafka client is mocked, that test does not prove broker publish/consume. Conversely, `@DataJpaTest` against PostgreSQL Testcontainers can deliver strong persistence evidence despite being a slice.

### Example of Interpreting Evidence

When `OrderService` runs with a mocked `OrderRepository` and returns the right `orderId`, we have evidence for the simulated logic branch. **Risks remain** around wrong entity mapping, missing unique constraints, broken migrations, or transactions committing only one of two rows. After adding a real PostgreSQL test observing both order and outbox commit together, mapping and happy-path commit risks drop. **Rollback risk on failure remains** unless a test forces an outbox write error inside the transaction.

## 3. Decomposing Risk into Verifiable Scenarios

A statement like “Kafka is risky” is too broad to pick tests. Describe each scenario as a chain:

> **Trigger → Boundary deviation → Business consequence → Mitigation/evidence → Remainder.**

Example:

> Broker accepts event yet publisher loses ACK → publisher replays → consumer may emit two notifications → replay the same `eventId` through real broker and confirm only one notification record → risk remains when two consumer instances process concurrently on production topology.

### Risk Categories to Scan at Every Boundary

| Category | Risk-Discovery Questions | Example |
|---|---|---|
| **Data contract** | Do types, required fields, versions, enums, and JSON/event schemas match? | Producer sends `orderId` as number; consumer expects UUID |
| **Integrity** | Can partial writes happen, atomicity break, or constraints be bypassed? | Order saved yet outbox event never created |
| **Timing and asynchrony** | Are there delays, duplicates, late arrivals, or unguaranteed ordering? | Consumer reads event before required state is ready |
| **Dependency faults** | How do timeouts, connection refusals, `429`, `503`, or broker/DB restarts behave? | Infinite retries, false success returned, lost messages |
| **Concurrency** | Can parallel requests/consumers on the same key break invariants? | Two orders created due to missing unique constraint |
| **Config / operations** | Do tests match dialects, topics, auth, migrations, isolation, feature flags? | Tests pass on H2, fail on production PostgreSQL |
| **Observability / recovery** | On failure, are traces, correlation, alerts, and recovery paths present? | Outbox stuck for hours with no pending-age metric |

A risk register should use **stable IDs**. When tests change, update evidence for the corresponding risk; never delete a risk from the register just because one test passed.

## 4. Running Scenario: Ordering Across Database, Kafka, and External Service

Suppose a system follows this flow:

```mermaid
flowchart LR
    Client[Client] -->|POST /orders| API[Orders API]
    API --> S[OrderService]
    S -->|HTTPS| Inv[Inventory API]
    S -->|same transaction| DB[(PostgreSQL: orders)]
    S -->|same transaction| Out[(PostgreSQL: outbox)]
    Out --> Pub[Outbox Publisher]
    Pub -->|orders.created| Kafka[(Kafka)]
    Kafka --> Consumer[Notification Consumer]
    Consumer --> Notify[(Notifications DB)]
```

Illustrative contract:

- API accepts `requestId`, `customerId`, `sku`, and `quantity`; valid requests with available stock create **exactly one order**.
- `orders` and `outbox_events` are written **in the same PostgreSQL transaction**. Success returns `201` with `orderId` after transaction commit.
- Same `requestId` with same payload does not create a second order. Same key with different payload triggers the defined conflict error.
- Publisher emits `OrderCreated` **after commit** and may retry on broker errors; delivery mechanics can cause replays.
- Consumer uses `eventId` to avoid duplicate side effects; notifications follow **eventual consistency** and need not appear before the HTTP response.
- Inventory API is called over HTTP; timeouts, transient errors, and idempotency must follow defined policies.

This is an **assumed contract for the lesson**, not a description of a specific repository. In real implementation, align with actual API specs, schemas, events, and retry policies.

### Initial Risk Register

| ID | Failure Scenario | Consequence If It Occurs | Evidence Needed to Reduce Risk |
|---|---|---|---|
| **R1** | HTTP validation or DTO mapping bug | Accepts invalid requests or persists bad data | Real request, response, and saved row |
| **R2** | Order insert succeeds yet outbox insert fails | Lost event for a created order | Commit and failure-injection test inside the same real DB tx |
| **R3** | Two concurrent requests share `requestId` | Duplicate orders / double shipment | Concurrent requests + DB unique constraint |
| **R4** | Inventory times out or returns invalid payload | Creates order without stock confirmation, or retries break state | Real HTTP client against stub simulating timeouts/bad responses |
| **R5** | Publisher loses ACK and replays event | Consumer processes twice | Real Kafka + event replay + final side-effect check |
| **R6** | Kafka goes down right after order commits | Events delayed/lost; two systems drift out of sync | Controlled broker stop/start confirming outbox retains and resumes sending |
| **R7** | Multi-instance, config, or deployment diverges from CI | Failures surface only in live operations | Representative cross-service tests + staging/canary observation |

**Key point:** a passing test at one level reduces only the risks that exact test directly produces evidence for. For instance, `R5` is not reduced by `R2` passing, because PostgreSQL transactions prove nothing about Kafka redelivery.

## 5. Reading Residual Risk After Each Layer via Matrix

Given the scenarios above, suppose each layer ran some **passing** and stable tests. The matrix below describes **shifts in evidence**, not probability scores:

| After Level | Risks with New Evidence | Notable Risks Remaining | Useful Next Step |
|---|---|---|---|
| **L0** Pure logic | Portions of `R1` valid/invalid rules, in-code idempotency rules | `R1` HTTP mapping; `R2–R7` haven’t hit real dependencies | Integrate modules and API/DB in a thin slice |
| **L1** In-JVM modules | Bean/module wiring, domain conversions, exception propagation | SQL/tx `R2–R3`; real HTTP `R4`; events `R5–R6`; topology `R7` | Real database and Spring context tests |
| **L2** Real PostgreSQL | Mapping/schema, happy-path commit; if rollback and concurrency tested, reduces `R2–R3` | API JSON still unproven; `R4–R7` unexercised | HTTP requests, client timeout tests |
| **L3** API + HTTP adapters | Request/response and `R1` mapping; simulated client errors for `R4` | Real provider may still drift; `R5–R7` | Real Kafka tests, contract/provider sandbox if needed |
| **L4** Broker + consumer | Can reduce `R5–R6` if testing replay, retry, pause/recovery, side effects | Multi-version coordination, multi-instance not covered; `R7` | Selective E2E, staging-like configs |
| **L5** Multi-service | Partially reduces `R7` for exercised flows, versions, and configs | Rare races, live traffic, dependency changes, operational bugs | Canary, metrics/traces, alerts, rollback drills |
| **L6** Operations | Adds live data/load evidence and incident-detection proof | Risk never hits zero; evidence ages after changes | Continuous monitoring, updated risk register, targeted regression |

To read the table properly, also ask: **Which failure paths did that layer actually test?** An L2 suite with only happy paths leaves `R2` exposed when outbox inserts fail. An L4 suite asserting only “producer called send” provides zero evidence about the broker, consumer, or idempotency.

### Evaluating After Every Layer with Five Questions

1. **Real scope:** Which components, processes, databases, and brokers ran for real? What was mocked/stubbed?
2. **Tested conditions:** Happy path only, or validation failures, timeouts, rollbacks, retries, concurrency?
3. **Oracle:** What exactly did the test observe—method calls, HTTP body, post-commit row, received message, or final side effect?
4. **Representativeness:** Are PostgreSQL/Kafka versions, migrations, configs, topology, and data close enough to the target environment to generalize?
5. **Blind spots:** Which scenarios remain unrun or undetectable by current assertions?

After the five questions, record each risk’s status: **reduced with evidence**, **insufficient evidence**, **high/needs action**, or **accepted under specific conditions**. Never mark “resolved” simply because a test title sounds on-topic.

## 6. Scoring Priority Without Creating False Certainty

A simple qualitative scale helps order test work. **This is an internal prioritization tool**, not a calibrated probability model.

| Score | Impact `I` | Likelihood `L`, by Grounded Judgment |
|---:|---|---|
| 1 | Minor impact, easy to fix or recover | Very rare under expected conditions |
| 2 | Degrades part of a feature | Unlikely yet has an activation path |
| 3 | Disrupts one business flow | Plausible in specific failure situations |
| 4 | Local data loss, many users impacted | Evidence of past bugs or common conditions |
| 5 | Severe loss, hard-to-reverse broken transactions | Frequent or lacks safeguards under common conditions |

`P = I × L` can **rank items within the same team**, provided you record why each score was chosen. **The product is neither actual probability nor monetary loss.** A risk with `I = 5` still warrants attention even when `L` is low. Typically, as tests yield new evidence, you update **likelihood or confidence**, rather than lowering the impact if an incident occurs.

Alongside `I` and `L`, track:

- **Assessment confidence:** high/medium/low; “unknown” never defaults to “low risk.”
- **Detectability:** if it fails, do alerts/metrics catch it or only customers?
- **Recoverability:** are replay, reconciliation, or rollback/compensation clearly defined?
- **Evidence scope:** which tests/versions/configs ran, when, and with what outcomes?

Example register entry after running a suite:

| Risk | Before Tests | New Evidence | After Tests | Confidence | Remaining / Actions |
|---|---|---|---|---|---|
| `R2` non-atomic order/outbox | High | Real PostgreSQL test: both rows commit; forced outbox insert failure pre-commit verifies rollback | Reduced | High within one database transaction | Still watch migration/schema errors; add other write branches |
| `R3` duplicate requests | High | Idempotency logic unit tests pass | Insufficient evidence | Low | Run two concurrent HTTP requests + real unique constraint |
| `R4` HTTP timeout | Medium/high | HTTP client stub test with timeout and bounded retries | Partially reduced | Medium | Real provider may process request before timeout; needs idempotency/reconciliation |
| `R5` duplicate event | High | Real broker and consumer test replays same `eventId`, single effect | Reduced | Medium | Add concurrent contention across two consumer instances |

Whenever schema, migrations, or dependency versions change and invalidate old evidence, **re-evaluate**: never keep a reduced risk rating just because an older test passed once.

## 7. Technical Example: Assessing Risk After Persistence Level

A real API → Spring Boot → PostgreSQL test proves mapping/commits for the order-creation slice. The example below uses **JUnit 5**, **Spring TestContext**, **TestRestTemplate**, and **PostgreSQL Testcontainers**.

> The code is a skeleton for a hypothetical app; it requires `POST /orders`, migrations for `orders` and `outbox_events`, matching Spring Boot/Testcontainers dependencies, and valid SKU fixtures. Do not treat it as standalone runnable code without an application.

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderPersistenceRiskIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderAndOutboxAreCommittedTogetherOnSuccess() {
        String requestId = UUID.randomUUID().toString();
        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-a",
            "sku", "book-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("orderId").asText());

        Integer orderRows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId
        );
        Integer eventRows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Integer.class, orderId
        );

        assertThat(orderRows).isEqualTo(1);
        assertThat(eventRows).isEqualTo(1);
    }
}
```

### Valid Conclusions and Limits After This Test

**Can reduce risk for:**

- HTTP request traverses web layer, serialization, service, repository, and real PostgreSQL; both tables hold data after the success response.
- SQL queries inspect **persisted state**, avoiding mere `verify(save)` on mocks.
- If app migrations actually run in the test context, provides evidence for schema/mapping on the tested PostgreSQL version.

**Still remaining:**

- Both rows appearing together on the happy path **does not prove rollback** when one insert fails. Force an outbox insert error inside the same transaction and verify no order remains for that `requestId`.
- One succeeding request **does not prove duplicate prevention under concurrency**; test unique constraints with near-simultaneous calls from two clients and count rows by key.
- An event in the outbox table **does not prove Kafka received it**. Kafka outages, lost publisher ACKs, and consumer replays must be tested separately.
- The test does not mimic all production configs, latencies, or infra failures; if Inventory API is mocked, the real HTTP adapter remains unproven.

### Transaction Subtlety

In Spring TestContext, `@Transactional` on a test method usually creates a **test-thread** transaction that rolls back after the test. With `@SpringBootTest(RANDOM_PORT)`, HTTP requests run on a server thread in their own transaction, committing independently. Thus **test-thread rollback does not delete data written by HTTP**. Tests should use unique `requestId` values, isolated data, and proper cleanup or dedicated databases.

In suites sharing Spring contexts, `static @Container` fields typically stop after the test class. If a cached context is reused with a datasource pointing to a stopped container, subsequent test classes fail. Align container and Spring context lifecycles so setup issues do not distort evidence.

### Actually Testing the Rollback Scenario

Design `R2-failure` in sequence:

1. Generate a fresh `requestId` and valid fixture.
2. Use controlled fault injection so the **outbox insert fails before transaction commit**—for example, a fixture violating a real outbox table constraint if appropriate for the schema.
3. Call the real API, assert failure response per contract, and query PostgreSQL using an independent connection/transaction after the request finishes.
4. Verify **neither** an order **nor** an outbox event exists for this request.
5. Log the failure cause and verify the test actually reached the outbox write path. If the request failed earlier during validation, the test **does not** prove insert rollback.

Do not inject failure at the Kafka publish step **after** PostgreSQL commits and expect the order row to roll back. With the outbox pattern, proper behavior on broker failure is usually **retaining committed events to retry sending**.

## 8. Assessing Residual Risk After HTTP Adapter and Messaging

### L3 — HTTP Provider Simulated via Protocol Stub

Suppose `OrderService` calls Inventory API. Use the **real HTTP client** pointed at WireMock or a stub server to check:

- Do request method/path/headers/body match the contract?
- Is `200` with a valid payload parsed and mapped properly?
- Are `400/409` distinguished from `429/503` per business/transient error policy?
- Are timeouts bounded, retries finite, and error responses never misread as “in stock”?
- Is the case where the provider processed the request yet the client lost the response handled as an **indeterminate outcome**?

After these tests, **adapter** HTTP serialization/timeout risk drops. However, the **real provider** may still differ in schema, auth, TLS, rate limits, and high-load behavior. Cross-team contract tests or selected sandbox compatibility checks may be warranted by impact.

If Inventory API performs a **stock-holding** side effect, verify idempotency and compensation: local DB rollback does not undo an already-succeeded operation in an external service.

### L4 — Real Broker Does Not Mean Workflow Completion

With Testcontainers Kafka and real producer, serializer, broker, and consumer, check these outcomes:

| Scenario | Evidence Needed | Risk Remaining After PASS |
|---|---|---|
| Event published cleanly | Topic receives expected key, schema/version, and payload | Unclear if consumer creates right outcome |
| Consumer handles event | Final side effect observed for `eventId` | Unclear if duplicate/race handling is safe |
| Broker disconnected | Outbox retains unacked events and resumes sending | May not withstand all network/partition fault modes |
| Event redelivered | Receiving same `eventId` twice produces only one logical effect | May not be safe when two consumer instances race concurrently |
| Invalid payload | Error/dead-letter flow or rejection matches policy | May not cover all schema evolution versions |

Because messaging is async, assertions must wait **by condition with a timeout**, instead of hardcoded `Thread.sleep` followed by a read. Example when the consumer has a repository:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId)).isEqualTo(1L);
});
```

This is an isolated assertion snippet requiring Awaitility plus actual fixtures, broker, and consumer. The `15`-second value illustrates only the **test wait bound**, not an SLA commitment. Testing idempotency requires **actually replaying the same `eventId`** and ensuring the consumer has time to process the replay; counting one row before the second message arrives produces a false green.

Additionally, inspect **publisher/outbox state** alongside consumer side effects. If the outbox marks an event sent before the broker confirms, a test observing only happy-path consumer success still misses event-loss risk under mid-flight faults.

## 9. Evidence Reliability and Risk in the Tests Themselves

Tests can be buggy or give misleading signals. Residual risk evaluation must factor in **oracle quality and repeatability**:

| Test Smell | Why Risk Assessment Goes Wrong | How to Improve |
|---|---|---|
| Asserting only `2xx` | Mis-saved side effects or lost events go unseen | Query database, check events/consumer outcomes per goal |
| Verifying mocks instead of running target dependencies | Fails to exercise protocols, SQL, brokers, transactions | Swap the boundary needing proof with a real dependency |
| Using H2 to judge PostgreSQL | Dialects/constraints/isolation differ | PostgreSQL Testcontainers and real migrations |
| Arbitrary `Thread.sleep` in Kafka tests | Races cause both false positives and flakiness | Bounded polling, correlation IDs, clear completion states |
| Shared fixtures/resources | Prior test mutates data for next test | Unique IDs, isolated schemas/topics/groups, or controlled cleanup |
| Ignoring flaky tests in CI | Risk becomes invisible | Mark missing evidence, fix root cause, track flaky rate |
| Test environment differs starkly from production | Evidence does not represent guaranteed boundary | Document gaps, add matching staging/canary tests |
| Post-request assertion before commit | Observed state gets misinterpreted | Clarify thread/transaction/commit boundaries |

To preserve evidence, every major result should record: **scenario ID, risk ID, git revision/build, timestamp, image/schema versions, environment, pass/fail/skip status, correlation logs, and evaluator**. A report reading “100% tests passed” while 40% of high-risk scenarios sit `@Disabled` does **not** mean risk was reduced.

### Risk Can Climb Back Up

Residual risk does not decline monotonically. After changing contracts, migrations, libraries, retry policies, topology, or traffic patterns, old tests may lose representativeness. When that happens, **reopen** affected risks, identify which tests must rerun, and check whether new scenarios are needed. If a test fails because CI ran out of resources, you cannot conclude the product is broken, yet you also have **no PASS evidence** for the behavior under review.

## 10. Choosing the Next Test Level by Risk-Reduction Value

“Just add E2E tests” is costly and slows feedback without necessarily fixing key blind spots. Pick the next step in order:

1. **Identify the highest remaining risk** by impact, exposure, recoverability, and existing evidence confidence.
2. **Form a concrete failure hypothesis:** e.g., “when outbox insert fails, the order still commits.”
3. **Pick the minimal sufficiently real boundary** to expose the bug: Spring + real PostgreSQL for transactions, HTTP stub for client timeouts, real Kafka for serializer/ack/replay.
4. **Define the oracle before coding:** which rows must exist/not exist, which status must hold, within what bound.
5. **Estimate CI cost and stability:** container startup, fixtures, networking, parallelism, logs; avoid overly broad tests when a smaller layer checks the same risk more reliably.
6. **Update the risk register after execution** with real results. If a test catches a bug, fix and re-verify; if skipped, keep status as lacking evidence.

### Decision Example After a Review

Suppose the current suite has: 300 passing unit tests, 20 passing PostgreSQL repository tests, 2 passing HTTP happy-path tests; no negative transactions, Kafka, or concurrent requests yet.

| Next Option | Target Risk | Why Useful | Example Decision |
|---|---|---|---|
| Add 100 unit tests for already-stable DTO mapping | Partial `R1` | Useful if new branches appear, adds little commit-bug evidence | Later |
| Outbox rollback test with real PostgreSQL | `R2` — lost events | Severe data impact; environment already available | **Do first** |
| Two requests sharing `requestId` | `R3` — duplicate orders | Unique constraint and races lack evidence | **Do early** |
| Kafka producer/consumer + replay | `R5–R6` | Verifies new broker and delivery risks | **Do next** |
| A 12-service E2E with no final-state assertions | Hard to tell | Expensive, weak oracle | Redesign scope first |

This ordering reflects **example risks and evidence**, not a fixed priority for every organization. A payment or healthcare data system may weight impacts and verification mandates differently.

## 11. Decision Gates Before Advancing Changes Through CI and Release

Each integration level should end with a **conditional decision**, not merely a green/red badge. The flow below gives dev and QA a grounded decision structure:

```mermaid
flowchart TD
    A["Run tests at chosen level"] --> B{"Evidence valid and sufficient?"}
    B -->|No| C["Fix test/env or record missing evidence"]
    B -->|Yes| D{"Any severe product bugs?"}
    D -->|Yes| E["File issue, fix bug, rerun"]
    D -->|No| F["Update each risk ID"]
    F --> G{"Any risk above acceptance threshold?"}
    G -->|Yes| H["Add tests/controls or block release"]
    G -->|No| I["Record approver + monitoring conditions"]
```

A short reviewer summary might read:

```text
Build: checkout-api / commit abc123
Executed: L2 PostgreSQL + L3 HTTP adapter + L4 Kafka adapter
R2: Reduced — PASS for commit and rollback on outbox insert failure
R3: Insufficient evidence — concurrent requests not yet run
R5: Partially reduced — sequential replay PASS; multi-consumer race untested
R6: High — publisher recovery test FAILED on broker restart
Decision: Hold current event-driven feature from release
Action: Fix recovery, re-verify, add pending-outbox-age alert
Owner: Order team / Messaging team
```

If an organization accepts a residual risk, record **who accepted it, within what scope, for how long, based on what evidence, and what conditions trigger re-review**. For example, enable only for a small cohort with alerts and a fast kill-switch. Risk acceptance is an accountable engineering governance decision, not an automatic side effect of green CI.

### Linking Tests to Operational Observability

Some faults are very hard to reproduce fully in CI. Compensate with metrics meaningful to each boundary:

- **Orders/outbox:** unsent outbox event count, oldest pending record age, publish error count, commit → publish latency.
- **Messaging:** retry counts, dead-letter counts, consumer lag, blocked duplicate count, time to final side effect.
- **HTTP dependencies:** timeout rate, `429/5xx`, retry counts, indeterminate-outcome requests, circuit-breaker state.
- **API and data:** error rate per route, idempotency conflicts, transaction rollbacks, out-of-sync records caught by reconciliation.

Metrics and thresholds must reflect business expectations and system behavior. Metrics **detect** incidents, yet do not prevent data loss by themselves; pair them with incident-response and recovery procedures when alerts fire.

## 12. Practice Exercise: Reassessing After Three Integration Rounds

**Context:** a ticketing system exposes a booking API, writes `bookings` and `outbox_events` in PostgreSQL, emits `BookingCreated` via Kafka, and a consumer holds seats in the seating system. Business goals are no duplicate bookings for the same idempotency key, no lost events for committed bookings, and no double seat holds on message redelivery.

The team ran:

- **Round A:** 80 unit tests passed; repository and Kafka client were mocked.
- **Round B:** 12 PostgreSQL Testcontainers tests passed for CRUD and unique constraints; outbox insert failure rollback was not tested.
- **Round C:** HTTP API tests and 6 Kafka tests passed for normal publish/consume; no timeouts, event replays, or broker restarts.

### Tasks

1. Write at least **5 risk IDs**, each with trigger, consequence, and impact level. Separate transaction, idempotency, HTTP contract, publish/consume, and recovery defects.
2. After each round **A/B/C**, identify what evidence is genuinely new; which risks decreased and which still lack evidence. Explain why 80 unit tests do not prove PostgreSQL transactions.
3. Choose the **next three priority scenarios**. For each, state real boundaries, fixtures, fault conditions, oracle, isolation, and conclusion limits.
4. A Kafka test uses `Thread.sleep(1000)` then asserts the consumer incremented a counter. Point out false-positive/flaky risks and rewrite the oracle using bounded polling by `eventId`.
5. Write a short release assessment: which risks must block if failure paths fail, and which can be accepted conditionally; name the decision maker, monitoring metrics, and rollback path.

### A Reference Reasoning Approach

| Risk | After A | After B | After C | Valuable Next Test |
|---|---|---|---|---|
| Duplicate booking for same key | Mocked logic only | Partially reduced via unique constraint | Two concurrent HTTP requests unproven | Concurrent API calls, query exactly one booking |
| Booking commits without outbox | No real evidence | CRUD green, rollback failure path untested | Unchanged if happy path only | Inject outbox insert failure and check rollback |
| Kafka redelivery double-holds seats | No evidence | No evidence | Normal publish/consume green, replay missing | Replay same `eventId`, verify one hold |
| Broker restart drops events | No evidence | Outbox exists on success | Happy path does not prove recovery | Controlled broker restart and verify event resend |
| Wrong HTTP payload mapping | Unit checks logic | DB mapping possibly checked | API test may reduce if asserting body and row | Add boundary cases and negative responses |

This analysis shows **raising integration level does not automatically lower all risks**: after Round C, having many Kafka happy-path tests still does not substitute for broker restart or event replay cases.

## 13. Checklist for Assessing Residual Risk After Each Level

- [ ] Clearly recorded test level, versions, config, data, **real** boundaries, and stubbed/mocked dependencies.
- [ ] Each risk ID has trigger, consequence, owner, and matching evidence.
- [ ] Tests observe **post-commit** state or final side effects as appropriate; not just counting mock calls.
- [ ] Separated happy paths, validation, transaction failures, timeouts, retries, concurrency, duplicate messages, and recovery.
- [ ] For transactions, identified thread/transaction boundaries and included appropriate failure-path tests.
- [ ] For messaging, verified wait bounds, correlation/event IDs, replay capability, and idempotency.
- [ ] Fixtures, topics, consumer groups, and test data stay isolated across repeated or parallel CI runs.
- [ ] Skipped/flaky/failed tests marked as **missing evidence or remaining risk**, never converted to PASS.
- [ ] Risk register updated whenever schemas, dependencies, topology, or logic change.
- [ ] Next decision documented: add tests, fix bugs, monitor, conditionally accept, or block release.

**Conclusion:** An effective integration strategy is a chain of **uncertainty reduction backed by clearly scoped evidence**. After each level, what matters is not “how many tests ran,” but **which risks can now be judged with greater confidence, which risks can still cause harm, and which verification step is most worth investing in next**.
