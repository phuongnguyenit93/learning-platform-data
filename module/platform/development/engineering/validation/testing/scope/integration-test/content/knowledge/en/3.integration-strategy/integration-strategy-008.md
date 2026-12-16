# Choosing Deployment Order When Multiple Components Change Simultaneously

## 1. The Problem: Multiple Changes, One Integration Flow

When changing a standalone method, a team can usually edit code, run unit tests, and release in one step. Yet when a single business requirement changes the **API, service, database, message broker, and external services**, execution order becomes a critical engineering decision. Changes that are valid within each individual repository can still break the system when old and new versions run side by side.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies. This lesson focuses on **integration strategy**: how to sequence work, rollouts, and verification when multiple contracts change at once; using **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixtures, transactions, and data isolation to produce trustworthy CI signals.

After this lesson, you will be able to:

- Map components and identify dependency directions across changes.
- Distinguish **coding order**, **test execution order**, and **release order**.
- Choose ordering based on contract risk, compatibility, reversibility, and observability.
- Apply **expand → migrate → contract**, **consumer-ready-before-producer**, or **parallel versioning** per boundary.
- Design tests covering mixed old/new version combinations before changing a live user-facing system.
- Halt rollouts based on real signals and know the rollback path if a step fails.

Key takeaway: **“In what order do we finish components?” and “In what order do we roll versions out into the live environment?” are two different questions.** The right answer must be validated by testing intermediate states, not merely one end-to-end test run after everything has been upgraded.

## 2. Running Scenario: Adding an Express Reservation Policy

Suppose an e-commerce system has the following current flow:

```mermaid
flowchart LR
    C[Client] -->|POST /orders| API[Order API]
    API --> S[Order Service]
    S --> DB[(PostgreSQL: orders + outbox)]
    DB --> PUB[Outbox Publisher]
    PUB -->|order.created| K[(Kafka)]
    K --> CON[Reservation Consumer]
    CON -->|POST /reservations| INV[Inventory API]
```

New requirement: an order may specify `reservationMode = EXPRESS` to prioritize inventory reservation; if omitted, the legacy `STANDARD` behavior remains active.

Parts that must change together:

| Component | Current Behavior | Desired Behavior | Version-Skew Risk |
| --- | --- | --- | --- |
| Client / Order API | Body has `sku`, `quantity` | Add optional `reservationMode` | Old clients omit field; old APIs might reject unknown fields |
| Order Service | Creates order and outbox | Normalize, validate, and store mode | New value dropped between API layer and database |
| PostgreSQL | `orders` table lacks mode | Add `reservation_mode` column | New code reads/writes nonexistent column |
| Outbox / Kafka | `order.created` event v1 | Event carries mode so consumer knows how to handle | Old consumer mis-parses payload or ignores key field |
| Reservation Consumer | Does not need mode | Forward mode to Inventory | New consumer mishandles old events lacking mode |
| Inventory API | Handles standard reservation only | Accept new mode on request | New client calls old server causing 400/422 errors |

A failure-prone approach is merging all new code, testing each service with mocks, and deploying the producer first. The producer emits new events before the consumer can parse them, or the new app boots before migrations run and fails DB queries. Even if all services eventually work together, the window where **old and new versions coexist** can lose orders.

Treat every version combination that exists during rollout as a real state requiring verification.

## 3. Distinguishing Three Kinds of Ordering

| Ordering Type | Question Answered | Example with `reservationMode` |
| --- | --- | --- |
| **Development** | Where to write contracts, code, and fixtures first to catch false assumptions early? | Lock JSON/event contracts, write compatibility tests, update persistence/consumer then producer |
| **Testing** | Which boundary to start from to isolate faults, and when to run full flow? | DB migration → API↔DB → event producer/consumer → HTTP adapter → full flow |
| **Deployment** | Which version must be ready first so rollout does not break existing traffic? | Expand DB → Inventory supports mode → consumer reads old/new → producer emits new field |

**Development order does not have to match deployment order.** Two teams can code in parallel from a locked contract, yet rollout must respect compatibility. Likewise, an integration test suite can exercise multiple boundaries before any version is released.

Be careful to distinguish **runtime order** from **rollout order**. Within a request, the API calls the service before the database; during deployment, the expanded schema must exist before the new service reads that column.

## 4. Mapping Changes and Dependency Relationships

Before assigning work across teams, build a table with four attributes:

1. **Changed contract:** HTTP request/response, SQL columns, event schemas, retries, transactions.
2. **Producers and consumers:** who creates data, who reads data, which versions are running.
3. **Compatibility:** can old versions read new data? Can new versions read old data?
4. **Reversibility:** can you roll back to the old binary and still read data created by the new binary?

Example dependency table:

| Change | Prerequisite to **Enable New Behavior** | Readiness Signal |
| --- | --- | --- |
| DB adds column | Expand migration succeeds | Column exists; old code still reads/writes as before |
| API accepts optional field | Service handles default explicitly | Both old and new requests accepted |
| Service writes mode | DB has column; event contract clear | Value persisted, outbox written in right transaction |
| Consumer reads mode | Default rule for old events; new HTTP adapter ready | Consumer runs cleanly on both v1 and v2 events |
| Inventory accepts mode | HTTP contract aligned with Inventory owners | Stub/contract tests and integration env pass |
| Producer emits EXPRESS | All relevant consumers and Inventory ready | Version matrix tested successfully |

Represent **A must be ready before enabling B** as a graph. You do not need to deploy every component strictly one by one; only serialize steps with mandatory dependencies.

```mermaid
flowchart TD
    DB[Expanded DB schema] --> WR[Service writes new mode]
    HTTP[Inventory supports mode] --> CS[Consumer can send mode]
    CS --> ON[Enable EXPRESS emission]
    WR --> ON
    TEST[Compatibility tests PASS] --> ON
    ON --> CL[Measure, backfill, retire legacy compatibility]
```

If the graph has a cycle—for instance, a new producer needs a new consumer and the new consumer only runs on new events—**break the cycle via dual-version reading, an intermediate adapter, or parallel channels/versions**. Never resolve cycles by hoping services deploy “at the exact same moment”: distributed systems still experience rolling restarts, caches, consumer lag, and in-flight requests.

## 5. Prioritization Rule: High Risk Must Be Verified Early

No single rigid order fits all systems. When multiple branches change, prioritize **designing and verifying high-risk points early**, even if final rollout schedules them later.

A simple scoring guide:

| Factor | Question | Score 1 | Score 3 | Score 5 |
| --- | --- | --- | --- | --- |
| Impact | If broken, how far does damage spread? | Rarely used branch | One business flow | Loss of money, orders, or mass data |
| Uncertainty | Have contracts/assumptions been proven? | Contract tests exist | Documented but untested | Provider behavior unknown |
| Hard to recover | If rollout fails, how easy is rollback? | Flip flag, roll back binary | Requires multi-team coordination | Destructive migration or external side effects |
| Hard to observe | Will failures surface in time? | Clear metrics/traces | Logs exist but require manual correlation | Silent failure, late discovery |

You can use the **sum** for initial triage ranking; do not treat it as an objective quantitative formula. On equal scores, prioritize **irreversible** changes or business-invariant violations first. Implementation time, resource constraints, and parallelization opportunities also matter.

Applied to the example:

- **Migrations and data constraints:** verify early because broken schema changes halt the whole flow and rolling back after new writes is hard.
- **Event compatibility:** verify early because malformed messages can linger in Kafka and keep failing across consumer restarts.
- **Inventory HTTP contract:** verify early because it may depend on another team’s release schedule.
- **UI/API field binding:** usually easier to fix, though regression tests must confirm legacy clients still work.

Risk-discovery priority order can therefore be: compatibility contracts → database migrations → consumer/HTTP adapter → producer/API → full flow, even while multiple code branches proceed in parallel.

## 6. Compatibility Strategies per Boundary

### 6.1. Database: Expand → Migrate → Contract

When adding `reservation_mode`, do not add a mandatory column or drop an old column in the same release as app code.

**Expand phase:** apply an additive migration letting legacy code keep running.

```sql
-- PostgreSQL example: migration compatible with legacy code.
ALTER TABLE orders
    ADD COLUMN reservation_mode VARCHAR(16);
```

**Migrate phase:** new service interprets `NULL` as `STANDARD` and starts writing mode for new orders. Backfill legacy rows in a controlled manner:

```sql
-- Illustrative example; large DBs require batching, lock/IO checks, and retries.
UPDATE orders
SET reservation_mode = 'STANDARD'
WHERE reservation_mode IS NULL;
```

While old code can still write `NULL` rows, do not rush to add `NOT NULL`. You can add a database default or wait until all writers have upgraded. Benchmark on realistic data before running huge backfills, which can cause locks, WAL spikes, and latency degradation.

**Contract phase:** only when no legacy code or consumer needs the old shape, enforce new constraints and remove unneeded fallbacks:

```sql
-- Run only after all write paths guarantee non-NULL reservation_mode.
ALTER TABLE orders
    ALTER COLUMN reservation_mode SET NOT NULL;
```

Adding the constraint is a **verification gate**, not an automatic step right after backfill. Check first that all writers run versions supporting the new field and zero `NULL` rows remain:

```sql
SELECT count(*) AS missing_mode
FROM orders
WHERE reservation_mode IS NULL;
```

Compatibility-breaking migrations like `DROP COLUMN`, `RENAME COLUMN`, or incompatible type changes break rolling deployments. To rename, add the new column first, synchronize data safely, switch readers/writers, and only then drop the old column. Dual-write techniques require tests for consistency and retry handling; two `UPDATE` statements are not automatically safe.

### 6.2. Events: Consumers Must Read Both Old and New Data

Legacy event:

```json
{
  "eventId": "e-100",
  "eventType": "order.created",
  "orderId": "o-100",
  "sku": "BOOK-1",
  "quantity": 2
}
```

New event:

```json
{
  "eventId": "e-101",
  "eventType": "order.created",
  "orderId": "o-101",
  "sku": "BOOK-1",
  "quantity": 2,
  "reservationMode": "EXPRESS"
}
```

A new consumer must handle legacy events: missing `reservationMode` defaults to `STANDARD`. Yet **whether old consumers can read new events** must be tested; strict deserializers may reject unknown fields. Merely adding a JSON field does not guarantee compatibility.

A safe rollout sequence is typically:

1. Lock the schema/contract and test both required compatibility directions.
2. Upgrade consumers to accept v1/v2 while still executing legacy behavior.
3. Confirm updated consumers are deployed across all subscribing groups; account for lag/replay and consumers owned by other teams.
4. Upgrade the producer, initially emitting compatible payloads; only afterward enable `EXPRESS` emission.

If old consumers cannot safely read the new schema, consider a **new event type/version or topic** with a planned bridge/migration. Never silently change the meaning of an existing field without updating the contract. Compatibility depends on serialization format (JSON, Avro, Protobuf), schema registry rules, defaults, and deserializer settings.

### 6.3. HTTP: Capability Provider Before Capability Caller

If the updated Inventory API understands `reservationMode`, rollout usually requires Inventory to be ready before Order Consumer sends the new mode. HTTP contract tests via WireMock/MockWebServer check request paths, bodies, headers, timeouts, and error mapping; however, **stubs reflect only assumptions**. Inventory’s owners must run matching tests on the real implementation or share consumer-driven contracts so stubs do not stay “green” while the real API differs.

During transition:

- New consumers still send the legacy request for `STANDARD` orders.
- `EXPRESS` orders enter the new path only once Inventory supports it and a feature flag permits it.
- If Inventory returns `5xx` or times out, apply retries/backoff and idempotency per policy; never automatically convert technical failures into customer-facing `REJECTED` states.

For external systems that cannot upgrade on your schedule, consider adapter translation, new endpoint versions, or keeping the feature off. Rollout order must follow the **provider’s actual readiness**, not projected dates.

### 6.4. API: Legacy Requests Remain Valid

Legacy clients continue sending:

```json
{"externalOrderId": "order-1", "sku": "BOOK-1", "quantity": 2}
```

New clients can send:

```json
{
  "externalOrderId": "order-2",
  "sku": "BOOK-1",
  "quantity": 2,
  "reservationMode": "EXPRESS"
}
```

In the new API, defaulting to `STANDARD` should be explicit in validators/mappers/services rather than relying passively on nullable Java fields. Also verify invalid values like `"SUPER_FAST"` return the contracted error (e.g., 400) rather than silently falling back to `STANDARD`.

If a new client hits an old API node during a rolling deployment, unknown fields may fail or be ignored. Enable new UI or caller behavior only once all API nodes serving that traffic support the contract, or use separate routes/versions.

## 7. An Execution Plan with Verification Gates

The plan below allows **parallel development** while enforcing **ordered rollout**. Each phase has entry conditions, PASS evidence, and actions on FAIL.

| Phase | Action | PASS Condition Before Proceeding | If FAIL |
| --- | --- | --- | --- |
| **0. Baseline** | Record current contracts—especially legacy requests, events, schemas | Legacy tests green on current code; baseline metrics/logs exist | Fix baseline before adding features |
| **1. Lock contracts** | Finalize defaults, enums, JSON schemas, SQL migrations, retries, idempotency | Consumer/provider reviews, v1/v2 fixtures, contract tests ready | Do not code against unagreed assumptions |
| **2. Expand DB** | Additive column migration run ahead of new app | Migration tested on real DB; old app still reads/writes | Stop migration/rollout; fix script |
| **3. Upgrade Inventory** | Provider accepts new mode while still accepting legacy requests | Provider tests pass both requests; metrics show no anomalies | Keep new client disabled |
| **4. Upgrade consumer** | Consumer reads old/new events without requiring new field | Replay tests pass v1/v2 via broker; HTTP adapter accurate | Do not emit new producer events |
| **5. Upgrade service/API** | Supports mode, writes DB/outbox in tx; defaults to `STANDARD` | API/DB/outbox integration tests pass; legacy requests still work | Keep feature flag off; roll back binary if safe |
| **6. Controlled enablement** | Enable `EXPRESS` for a small percentage / pilot tenant | Full flow passes; monitor errors, latency, backlog, order states | Disable flag; reconcile/resolve incomplete orders |
| **7. Contract cleanup** | Backfill, enforce constraints, drop legacy fallback when safe | No legacy writers/consumers left; data valid; recovery plan ready | Defer cleanup; keep compatibility |

Phases 3 and 4 can deploy in either order as long as both **remain backward-compatible** and the new feature stays disabled. What is mandatory is that before Phase 6, both Inventory and the consumer are ready. Even when an organization controls producer and consumer in one deploy, prove safety when instances restart asynchronously.

### Version Matrix to Verify

Notation: `P1/P2` = old/new producer, `C1/C2` = old/new consumer, `I1/I2` = old/new Inventory.

| Combination During Transition | Expected Behavior | Condition |
| --- | --- | --- |
| P1 → C1 → I1 | Works like baseline | Legacy behavior unchanged |
| P1 → C2 → I1 | Works with default `STANDARD` | C2 parses events lacking mode |
| P1 → C2 → I2 | Works as before | I2 still supports legacy requests |
| P2 (`STANDARD`) → C2 → I2 | Works | Compatible v2 contract or event |
| P2 (`EXPRESS`) → C2 → I2 | Works with express stock hold | Enable feature only after C2/I2 ready |
| P2 (`EXPRESS`) → C1 → I1 | **Must never happen** unless compatibility proven | Feature gate and rollout order block this combination |

You do not need to test every hypothetical combination if architecture prevents it from occurring. Still, prove prevention via rollout config, traffic routing, consumer groups, and feature flags—a table on paper is not enough.

## 8. Turning the Plan into Integration Tests

### 8.1. Testing Real Migrations and Compatibility

JUnit + Spring TestContext + PostgreSQL Testcontainers should run exact production migrations instead of ad-hoc test SQL. Two vital checks:

- **Old-data → new-reader:** a row created under the old schema/behavior (no mode) is read by the new service as `STANDARD`.
- **New-writer → new-reader:** an `EXPRESS` order persists and queries back accurately without mixing with `STANDARD`.

Example environment setup skeleton:

```java
@Testcontainers
@SpringBootTest
class ReservationModePersistenceIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    // Concrete tests must seed fixtures and query per project schema.
}
```

The illustration assumes Spring Boot, JUnit 5, Testcontainers PostgreSQL, database driver, and a migration tool. Annotations/imports vary by version. On supported Spring Boot integrations with Testcontainers, `@ServiceConnection` can replace `@DynamicPropertySource`; pick one pattern and apply it consistently.

Verify more than just the new app reading the new schema. With additive migrations, run the **old binary against the expanded schema** in a dedicated compatibility test or equivalent verification env. If the workflow cannot boot old binaries alongside test sources, use the previous release’s artifact/container in the compatibility pipeline.

### 8.2. Testing Service and Outbox Transactions

A key invariant: **no `EXPRESS` order may commit without its corresponding outbox event**. If the app updates both tables in a transaction, tests must prove:

1. Invoke the service to create an order and wait for the application transaction to finish.
2. Query from an independent connection/transaction: both order and outbox exist with matching `orderId` and mode.
3. Inject a controlled failure on outbox write: no committed order remains.

Do not wrap an entire HTTP test in a transaction and assume test rollback verifies service rollback. HTTP handlers often execute transactions on another thread. Likewise, `saveAndFlush()` in a `@DataJpaTest` proves SQL flushed, **not commit**.

### 8.3. Testing Old and New Events via Kafka

Test against a real broker in Testcontainers so serialization, topics, keys, consumer listeners, and offsets are meaningful. Assertion pattern focusing on **business outcomes**:

```java
// Assumes v1 event fixture was published to test Kafka and
// consumer runs inside the integration suite's Spring context.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadReservationMode(orderId))
            .isEqualTo(ReservationMode.STANDARD)
    );
```

Then publish a v2 event with `EXPRESS` and verify the mode forwards to the HTTP adapter. Use per-test `eventId` and `orderId`, isolated topics or consumer groups, and wait for consumer subscription/assignment readiness before sending. Avoid fixed `Thread.sleep()` since processing and broker startup times vary in CI.

When testing old-consumer + new-producer, you cannot simply start the new consumer in the test. Run the actual old consumer binary or test against a frozen contract/codec from the previous release.

### 8.4. Testing HTTP Adapter with Stubs and Provider Contracts

WireMock/MockWebServer can respond like Inventory:

```json
{
  "reservationId": "res-123",
  "status": "RESERVED",
  "mode": "EXPRESS"
}
```

For the new consumer’s adapter test, point Spring property `inventory.base-url` to the stub server on a random port. Trigger v2 event handling and verify:

- Real HTTP client uses the right method, path, JSON mode, and idempotency key.
- Only a valid `200` response transitions the order to success.
- Business `409`, transient `503`, and timeouts are classified per contract.
- Replaying the same `eventId` causes **no duplicate business side effects**. Counting HTTP requests alone cannot prove idempotency when retries occur.

Stub tests give developers fault control, yet never prove the real provider shares the contract. The Inventory team must run contract/provider tests against their implementation before the Order team enables the feature.

### 8.5. Testing HTTP API and Full Flow

An API-layer compatibility pattern:

```java
@Test
void requestWithoutModeStillBehavesAsStandard() {
    String id = "it-" + UUID.randomUUID();

    ResponseEntity<OrderResponse> response = http.post()
        .uri("/orders")
        .body(Map.of(
            "externalOrderId", id,
            "sku", "BOOK-1",
            "quantity", 2
        ))
        .retrieve()
        .toEntity(OrderResponse.class);

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);

    UUID orderId = Objects.requireNonNull(response.getBody()).orderId();

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(loadModeFromDatabase(orderId))
                .isEqualTo("STANDARD"));
}
```

`http`, `OrderResponse`, `loadModeFromDatabase`, and the endpoint are placeholders for the illustrative system, not built-in Spring APIs. In a real HTTP test using `RANDOM_PORT`, configure `http` with `RestClient` or `TestRestTemplate` targeting the app port; isolate database and messaging dependencies for the suite.

Keep full-flow tests to a few representative journeys: `STANDARD` request with old client; `EXPRESS` request with new client; Inventory `503` then recovery; event replay. Each test verifies business outcomes after traversing DB, outbox, Kafka, and HTTP stub. Pure serialization or persistence details belong at narrower boundaries.

## 9. Test Strategy When Multiple Teams Code in Parallel

A database team, Order API team, consumer team, and Inventory team can develop in parallel **once contracts are agreed**. To catch errors before waiting for all branches to merge, use these “handoff checkpoints”:

| Milestone | Responsible Group | Automated Evidence |
| --- | --- | --- |
| Contract agreement | API, service, Inventory, messaging | JSON examples, schema versions, default and error rules |
| On schema changes | Database / Order service | Migrations on PostgreSQL Testcontainers; old/new reads |
| On payload changes | Producer / Consumer | Contract tests with v1/v2 event fixtures; broker integration tests |
| On HTTP client changes | Consumer / Inventory | HTTP stub tests; provider-side verification |
| Pre-merge | Individual teams | Unit + targeted integration + relevant contract tests |
| Post-merge / pre-release | Integration group | CI integration suite covering realistic version combinations |
| Before and after flag flip | Release / on-call | Smoke, metrics, traces, backlog, and error budgets against thresholds |

**Contract fixtures are shared assets:** old/new JSON versions, headers, error examples, schemas, and default assumptions must be reviewed like code. Do not merely snapshot raw JSON while ignoring business semantics: tests must verify which fields actually drive stock reservation.

A cost-effective test ordering:

```mermaid
flowchart TD
    U[Unit tests and static checks] --> C[Contract/schema checks]
    C --> DB[DB/migration integration]
    DB --> B[Boundary integration: API, Kafka, HTTP]
    B --> V[Compatibility matrix: old/new]
    V --> E[Full-flow integration]
    E --> R[Release smoke + metrics]
```

Independent test branches can run **in parallel in CI**; the arrows show increasing cost and confidence prerequisites, not a requirement to serialize every job. If a change touches only API validation without touching Kafka, the targeted suite can be smaller; still retain a regression gate covering core flows.

### Testcontainers, Fixtures, and Repeatability

- PostgreSQL and Kafka should use throwaway containers or suite-isolated environments, avoiding other developers’ databases/topics.
- When running tests in parallel, generate independent `externalOrderId`, `eventId`, and consumer groups. Never `TRUNCATE` shared tables while other tests run.
- With HTTP tests hitting a real server or Kafka listeners, `@Transactional` on the JUnit thread **does not roll back** transactions committed on server/consumer threads. Clean up by business key or use disposable infrastructure.
- Wait for readiness explicitly and poll outcomes via Awaitility; never use fixed `Thread.sleep(5000)`.
- Disable or explicitly control background publishers/listeners outside test scope to avoid unexpected race conditions.
- Capture `orderId`, `eventId`, topic, offset, outbox state, and HTTP stub request journals on failure; these facts pinpoint the broken seam.

## 10. Planning Releases with Rollback Capability

Multi-component deployment does not finish when CI turns green. Define **go/no-go criteria** at every phase, plus stop and rollback plans when a component fails.

**Before enabling `EXPRESS`:**

1. Expand migration completed; legacy app operates normally.
2. Live Inventory accepts new-mode requests per contract, with telemetry for verification.
3. Consumers read both v1 and v2 events; no incompatible legacy consumer receives new events.
4. New producer has a feature flag to **stop emitting new behavior** without rolling back the schema.
5. CI passes across version combinations expected during rollout; correlation IDs span API → outbox → Kafka → Inventory.

**During rollout:** enable the new mode for a small cohort; watch request error rates, time to reach `CONFIRMED`/`REJECTED`, Kafka consumer lag, pending outbox counts, HTTP retries, duplicate counts, and orders stuck in intermediate states. Stop thresholds must be agreed beforehand—e.g., alert when stuck orders or errors exceed acceptable bounds—rather than invented mid-incident.

**On failure:** first **turn off the new feature**, halt creating new-format data, and restore the proven processing path. If rolling back binaries, confirm old binaries can read already-written data/schemas/events. Avoid destructive migration rollbacks or “deleting all bad events” before reconciling side effects. Orders stranded mid-state may require replay, retries, operational tooling, or business compensation.

**Once stable:** backfill data and retire legacy compatibility. Keep necessary regression/compatibility tests for replaying older messages or rolling back within the support window.

## 11. Mistakes That Make Deployment Order Dangerous

| Mistake | Why It Fails | How to Fix |
| --- | --- | --- |
| Deploying new event producer before consumers | Old consumers fail to parse payload; backlog/DLQ grows | Upgrade compatible consumers first or use parallel versions |
| Changing DB schema and code in one release without expand phase | Old and new binaries cannot coexist | Compatible migrations, backfill, contract cleanup last |
| Confusing “simultaneous merge” with “simultaneous deploy” | Rolling restarts and in-flight requests create mixed states | Test version matrix, use feature gates |
| Using Java mocks then claiming SQL/Kafka work | Skips schemas, serializers, transactions, broker | Use Testcontainers for verified boundaries |
| Stubbing Inventory with desired response without verifying provider | Stub encodes wrong assumptions | Provider-side contract verification |
| Testing happy path only when all services are on v2 | Misses old/new skew and post-rollback replays | Test mandatory intermediate states |
| Reading data in the same test tx and assuming commit | Persistence context hides commit failures | Query independently post-commit |
| Waiting for messages with fixed sleeps | CI flakes from startup/latency variance | Awaitility + readiness signals |
| Rolling back code after dropping columns or old event schemas | Old binary can no longer read new data | Defer contract cleanup; plan rollback window upfront |
| Generating a fresh idempotency key on every retry | Creates multiple stock holds | Use a key stable per business operation and test replays |

## 12. Practice Exercise: Choosing Order Across Three Changing Teams

**Context:** Team A adds `reservationMode` to the API and `orders` table; Team B adds the field to `order.created` and `ReservationConsumer`; Team C adds mode support to Inventory API. All want to ship the same week, yet Inventory deploys only at the end of the week.

Complete these steps:

1. Draw the change dependency graph with `A must be ready before enabling B` edges.
2. Choose the order for writing contracts, writing tests, merging, and deploying across all three teams; clearly separate the three orderings.
3. Design two event fixtures: v1 without `reservationMode` and v2 with `EXPRESS`. State the required outcomes for the new consumer.
4. Define requirements so Team A can deploy ahead of Team C **safely**.
5. Propose three CI gates required before enabling `EXPRESS`, including at least one integration test on PostgreSQL or Kafka Testcontainers.
6. Suppose post-rollout, consumer lag climbs and Inventory returns 503: choose whether to halt, roll back, or retry, and list the telemetry needed before deciding.

**Suggested approach:** ship the expand migration and dual-version API/consumer code early; keep `EXPRESS` disabled, continuing on the `STANDARD` path; wait for Inventory to verify the new contract, then open the feature flag gradually by cohort. Never allow the producer to emit a mode that live consumers/Inventory cannot yet handle safely.

### Plan Review Checklist

- [ ] Component/contract table exists identifying producers, consumers, and providers.
- [ ] Compatibility decisions cover legacy clients, legacy events, and legacy DB rows.
- [ ] Deployment order follows real dependencies, including rollback steps.
- [ ] Dedicated tests cover migrations, transactions/outbox, Kafka, and HTTP contracts.
- [ ] Version combinations guaranteed to coexist during rollout are tested.
- [ ] Fixtures and test isolation support repeatable CI runs without cross-test coupling.
- [ ] Readiness signals, conditional polling, and async diagnostic logs exist.
- [ ] Feature kill-switch and plan for data created before rollback exist.

## 13. Conclusion

When multiple components change simultaneously, a good deployment order is not just a list of repositories to merge. It is a **sequence of compatible states** proven by contract tests, integration tests, and operational signals. Identify dependencies, lock contracts, expand schemas and read compatibility first, enable new producer/behavior flags only after consumers and external dependencies are ready, and defer breaking cleanup until transition finishes. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and test data control supply the technical proof to advance step by step while keeping the system operable and recoverable.
