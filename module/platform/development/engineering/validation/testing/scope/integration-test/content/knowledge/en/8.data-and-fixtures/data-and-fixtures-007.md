# Handling Fixtures by Schema Version and Requirement

> **Chapter:** Data and Fixtures  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable test suites in CI.

## Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **database schema version**, **API/event contract version**, **business requirement revision**, and **fixture variant**; understand why they do not necessarily advance together.
2. Design fixtures with **requirement provenance, valid state, usage boundary, and ownership** instead of copying data arbitrarily.
3. Create and manage fixtures compatible with Flyway/Liquibase migrations, foreign keys, unique constraints, and reference data.
4. Test schema upgrades and contract compatibility **without silently altering old fixtures to hide bugs**.
5. Build fixtures via builders/factories, controlled SQL seeds, JSON/event payloads, and Testcontainers at the exact layer under verification.
6. Isolate request IDs, event IDs, transactions, and cleanup so multiple tests can rerun or run in parallel in CI.
7. Establish a traceability matrix from requirement → fixture → scenario → evidence to verify whether the current suite tests the true contract.

## 1. A Fixture Is Not Merely "Sample Data"

A **fixture** is a controlled set of preconditions that drives a test through the execution path under verification. A fixture may be:

- An inventory product row, an order in a specific state, or a set of foreign-key-related records in PostgreSQL.
- A simulated HTTP response from the Inventory API, including status, headers, body, and latency.
- An `OrderCreated` event with `eventId`, `schemaVersion`, and required fields.
- A set of JSON/CSV files, test certificates, clock/timezone values, or feature flag configurations.

Fixtures differ from **results to assert**: a test may create a product in *Given*, then must call `POST /orders` in *When* to prove the API creates an order. If it inserts the order row directly in *Given* and claims "the order creation API succeeded," the test skips the behavior under verification.

### A "proper" fixture answers six questions

| Attribute | Question | Example |
|---|---|---|
| **Requirement source** | Which business rule does the data serve? | `REQ-ORDER-02`: allow ordering only active SKUs |
| **Contract** | Under which schema do the API/event consumers interpret the data? | API request v2, `OrderCreated` event v1 |
| **DB state** | Up to which migration/schema version has been applied? | Flyway V12 added column `currency` |
| **Validity** | Do values satisfy constraints and domain invariants? | `quantity = 2`, `currency = VND` |
| **Identity & lifecycle** | Who owns it, can it run in parallel, how is it cleaned up? | Per-test `requestId`, deleted by correlation |
| **Oracle** | After execution, what evidence must appear? | HTTP `201`; committed order + outbox event |

A fixture may be valid under an old database schema yet invalid under a new one. It may also insert cleanly into the new database while **no longer satisfying new business requirements**. Thus, technical schemas and functional requirements must be managed together.

## 2. Four Version Axes to Distinguish

| Version axis | Who defines it? | When does it change? | How are fixtures affected? |
|---|---|---|---|
| **DB schema/migration** | Storage owners, Flyway/Liquibase | Adding columns, constraints, indexes, tables, relationships | SQL seeds, entity factories, and reference data must match |
| **API contract** | API specification and service provider | Changing fields, enums, validation, HTTP statuses | Fixture JSON requests/responses must match the exact version |
| **Event schema** | Producer/consumer contract, schema registry if used | Adding/changing fields, types, schema versions | Event fixtures must serialize/deserialize validly at the tested version |
| **Business requirement** | Product/domain owner + acceptance criteria | Changing limits, statuses, approval flows, idempotency | Values, preconditions, and expected outcomes must be updated |

A **fixture version** is how we **record representative datasets** for one or more of the axes above—not an official version replacing those axes. For example, one V12 database schema might need both API v1 and API v2 fixtures to verify compatibility; or API v2 might need two fixtures for ordering rules before and after an effective-date rule change.

```mermaid
flowchart TD
    R["Requirement REQ-ORDER-02 / revision B"] --> F["Fixture scenario: available SKU"]
    D["DB migrations up to V12"] --> F
    A["POST /orders contract v2"] --> F
    E["OrderCreated event v1"] --> F
    F --> T["Integration test"]
    T --> O["HTTP + PostgreSQL + outbox/event assertions"]
```

### Do not equate migration version with DTO version

For example, adding a `orders.currency NOT NULL` column in PostgreSQL does not force `POST /orders` to change immediately if the backend derives currency from product data or a valid business default. Conversely, adding an optional field to the API does not necessarily require a new migration.

Versioning mechanisms used in practice include migration names like `V12__add_currency.sql`, endpoint prefixes like `/v2/orders`, contract headers, event `schemaVersion` fields, or schema registry settings. Follow your project's contract; **do not infer compatibility from version numbers alone**.

## 3. End-to-End Scenario: Requirements and Schemas Evolving Together

Suppose an Orders system runs Spring Boot, PostgreSQL, and Kafka:

```mermaid
flowchart LR
    C["Client"] -->|"POST /orders"| API["Orders API"]
    API --> S["OrderService"]
    S -->|"check SKU"| INV["Inventory HTTP API"]
    S --> DB[("PostgreSQL: orders")]
    S --> OUT[("PostgreSQL: outbox_events")]
    OUT --> PUB["Outbox publisher"]
    PUB --> K[("Kafka")]
    K --> CONS["Notification consumer"]
```

**Illustrative contract — not describing a specific codebase:**

- **Revision A:** `POST /orders` accepts `requestId`, `customerId`, `sku`, `quantity`. Valid requests create an order and an outbox event in one transaction.
- **Revision B:** adds the rule `currency = VND` for a domestic product group; the DB adds a non-nullable `currency` column after transition. API v2 may accept `currency`, with documented validation rules.
- **Event v1:** `OrderCreated` contains `eventId`, `orderId`, and `occurredAt`.
- **Event v2:** adds `currency`, preserving or changing compatibility per design decisions. Producers and consumers may deploy at different times.

### Three corresponding fixture categories

| Fixture | Purpose | Expected status |
|---|---|---|
| `ORDER_A_VALID` | Test how the system/migration handles revision A data | May lack currency in legacy data snapshots |
| `ORDER_B_VALID_VND` | Test the new order flow under revision B | Has currency VND after applying migrations |
| `ORDER_EVENT_V1` and `ORDER_EVENT_V2` | Test producer/consumer compatibility across messaging | Each payload adheres to its own event schema |

When schema moves from A to B, **do not silently edit `ORDER_A_VALID` into B data and erase the legacy case** if the system still requires upgrading from older data. Keep a pre-migration fixture/snapshot for upgrade tests while updating everyday test fixtures to match the new schema.

## 4. Cataloging Fixtures by Requirement

A small catalog can live via names in code and scenario documentation; a separate metadata file is not strictly necessary. The goal is quickly identifying which fixtures need updates when contracts change.

| Fixture ID | Requirement | Boundary to test | Preconditions | Post-test evidence |
|---|---|---|---|---|
| `FX-ORD-01` | `REQ-ORDER-01` valid order creation | HTTP → service → PostgreSQL | Active SKU; fresh requestId | `201`, 1 order, 1 outbox |
| `FX-ORD-02` | `REQ-ORDER-02` reject out-of-stock | HTTP → Inventory stub | Stub returns out of stock | `409`, no order created |
| `FX-ORD-03` | `REQ-ORDER-03` idempotency | API + DB unique constraint | Resend same key and payload | Order/outbox counts stay unchanged |
| `FX-ORD-04` | `REQ-ORDER-04` rollback | Service → PostgreSQL | Induce outbox insert error before commit | No order/outbox left for the request |
| `FX-ORD-05` | `REQ-EVENT-02` legacy schema | Kafka → consumer | Valid v1 event | Consumer processes or rejects per contract |
| `FX-ORD-06` | `REQ-ORDER-05` currency | API v2 + DB schema B | Valid/invalid currency | Proper validation and persisted row |

**Important:** fixtures are not limited to the "happy path." They must cover **equivalence partitions and boundary points**. For example, `quantity = 1`, `20`, `0`, and `21` are meaningful only when the agreed rule is the range `[1,20]`; never guess range limits solely from data types.

### A reproducible scenario specification

```text
Scenario: SC-ORDER-VALID-V2
Requirement: REQ-ORDER-01 (revision B)
Database: PostgreSQL with migrations applied up to V12
API: POST /orders version v2
Event: OrderCreated v2
Given: SKU-BOOK-001 active; currency=VND; fresh requestId
When: Send HTTP POST /orders
Then: 201; 1 order with currency=VND; 1 outbox event with matching orderId
Not proven: Kafka published or consumer completed
```

Explicitly stating **what is not proven** prevents over-interpreting tests. A committed outbox row does not mean the broker received the event.

## 5. Organizing Fixtures by Purpose Instead of Table Name

A logical layout (illustrative only, **not an instruction to create extra files in this task**):

```text
src/test/
  java/.../
    fixtures/
      ProductFixtureFactory.java
      OrderRequestFactory.java
      KafkaEventFixtureFactory.java
    integration/
      OrderHttpIT.java
      OutboxTransactionIT.java
      OrderEventCompatibilityIT.java
  resources/
    fixtures/
      api/orders/v1/valid-request.json
      api/orders/v2/valid-vnd-request.json
      events/order-created/v1.json
      events/order-created/v2.json
      migrations/legacy/orders-before-v12.sql
```

Three principles:

1. **Data serving the same behavior belongs together semantically.** A name like `valid-vnd-request` communicates intent better than `data1.json`.
2. **Separate compatibility test data from current fixtures.** V1 snapshots must remain intact independently when v2 contracts arrive; never overwrite old values with v2.
3. **Choose the format to fit the goal:** JSON files excel at comparing payloads by version; factories/builders generate objects with clear variants; SQL builds DB relationships or legacy pre-migration state.

Never copy a full production dump into the source repository as a default fixture: real data carries sensitive-data risks, instability, difficult reviews, and unclear causality. Use synthetic, minimal data sufficient to establish the state under test.

## 6. Fixture Factories: Valid Defaults and Targeted Overrides

A factory with a **valid baseline per revision** cuts repetition across tests. Each test overrides only the field relevant to the condition it proves.

Example using a Java record in a hypothetical application:

```java
import java.util.UUID;

record CreateOrderRequest(
    String requestId,
    String customerId,
    String sku,
    int quantity,
    String currency
) {}

final class OrderRequestFixtures {
    private OrderRequestFixtures() {}

    static CreateOrderRequest validV2() {
        return new CreateOrderRequest(
            "it-" + UUID.randomUUID(),
            "customer-001",
            "BOOK-001",
            2,
            "VND"
        );
    }

    static CreateOrderRequest withQuantity(
            CreateOrderRequest original, int quantity) {
        return new CreateOrderRequest(
            original.requestId(), original.customerId(),
            original.sku(), quantity, original.currency()
        );
    }

    static CreateOrderRequest withCurrency(
            CreateOrderRequest original, String currency) {
        return new CreateOrderRequest(
            original.requestId(), original.customerId(),
            original.sku(), original.quantity(), currency
        );
    }
}
```

Usage:

```java
CreateOrderRequest valid = OrderRequestFixtures.validV2();
CreateOrderRequest invalid =
    OrderRequestFixtures.withQuantity(valid, 0);
```

**Benefits:** when revision B makes `currency` mandatory, only one place defines the valid baseline. The invalid-quantity test still retains a valid SKU and currency, preventing errors from unrelated fields from masking the condition under test.

**Limitations:** this is illustrative Java code for a hypothetical contract, not an existing project API. HTTP fixtures must match the real JSON wire contract. A factory that defaults `currency` **does not prove** the API accepts legacy requests missing `currency`.

### Do not turn factories into places that hide requirements

If every fixture auto-populates new fields, old tests may keep passing while no longer verifying **v1 request compatibility**. Keep deliberate cases for:

- Full v2 requests with currency.
- Legacy requests omitting the `currency` field, if the API must still support them.
- Requests with explicit `currency: null` (distinct from **missing field**) when the contract distinguishes the two.
- Invalid currencies and boundary values under current rules.

To test an **absent field**, use a JSON fixture omitting the key or a DTO/serializer that truly omits it. A Java record with a `null` field often serializes as `"currency": null`, which is not equivalent to an absent key.

## 7. Database Fixtures Must Follow Migrations, Not Replace Them

In Spring Boot + PostgreSQL, the real schema should be created by the application's own migration tool (such as Flyway or Liquibase). If tests build simplified tables manually with SQL or rely on Hibernate `create-drop` while production uses migrations, tests can miss:

- Migrations failing to run on real PostgreSQL.
- Missing or altered unique/foreign-key constraints.
- Defaults, check constraints, column types, indexes, or triggers differing from production.
- Legacy data incompatible with new constraints.

### Standard order of a typical test

```mermaid
flowchart TD
    A["Start PostgreSQL Testcontainers"] --> B["Configure Spring datasource"]
    B --> C["Run Flyway/Liquibase migrations"]
    C --> D["Seed fixtures matching current schema"]
    D --> E["Invoke public entry point: API/service/message"]
    E --> F["Assert committed data and side effects"]
    F --> G["Clean up by owner/lifecycle"]
```

**Do not insert rows belonging to the new schema before required migrations complete.** Conversely, if the goal is **testing migration from old data**, prepare a database at the older version first and only then run the new migrations; that is a different test from a business test running on the current schema.

### SQL fixtures: list column names and preserve relationships

```sql
-- Example assuming schema already has products(sku, status, currency).
INSERT INTO products (sku, status, currency)
VALUES ('BOOK-001', 'ACTIVE', 'VND');
```

Write **explicit column lists** instead of `INSERT INTO products VALUES (...)` which depends on column order. For tables with foreign keys, insert parents before children and clean up in relationship order. If multiple tests share a database, avoid creating identical fixed keys without state control: allocate per-scenario SKUs or use read-only reference fixtures seeded once.

Never use `ON CONFLICT DO NOTHING` to silently ignore all data errors without checking conflict types: it can leave tests running against stale rows with wrong values. Use upserts/idempotent seeds only when keys, values, and ownership are clearly defined and assertions verify actual state.

## 8. Schema Migrations: Current Data and Historical Data Are Two Different Tests

Suppose the pre-migration state is:

```sql
-- Schema A: orders(id, request_id, quantity)
INSERT INTO orders (id, request_id, quantity)
VALUES ('11111111-1111-1111-1111-111111111111', 'legacy-order', 2);
```

Revision B requires a non-nullable `currency` column. A safe rollout can proceed in phases:

1. **Expand:** add the `currency` column as nullable or with a domain-appropriate default.
2. **Backfill:** populate currency for legacy data according to agreed business rules; do not arbitrarily assign one value to every record if the original data cannot justify it.
3. **Update writers/readers:** new code reads/writes the field per contract, supporting coexistence during rolling deployments.
4. **Validate:** compare old and new rows, checking for nulls, invalid states, and uniqueness.
5. **Contract:** once all supported versions are compatible, enforce `NOT NULL` or drop legacy paths.

**Do not put `ALTER TABLE ... SET NOT NULL` before data backfill completes**, unless another migration design guarantees the constraint holds safely.

### Two non-interchangeable test categories

| Test | Database before main action | Action | Oracle |
|---|---|---|---|
| **Business logic on current schema** | Fresh PostgreSQL with all current migrations applied | Seed fixture B; call API v2 | Correct request handling and persistence |
| **Schema upgrade from historical data** | PostgreSQL at schema A with valid fixture A | Run migration A → B | Old rows retain meaning, new fields accurate, constraints valid |

For migration tests, never start with an empty DB that already ran all migrations and then import SQL A that no longer fits the schema: that fails to reproduce the real upgrade. Initialize the DB at the **pre-migration version** with legacy data, execute the migrations in sequence, and verify data integrity.

### Compatibility matrix must be made explicit

| Writer | Reader | Conditions that may require verification |
|---|---|---|
| Code A | Schema A | Pre-upgrade baseline behavior |
| Code A | Expanded Schema B | During rolling deployments, old writers still write using old contracts |
| Code B | Schema B | Current behavior and new constraints |
| Code B/event v2 | Consumer v1 | Forward/backward compatibility **only if required by the contract** |

Do not assume every combination must run or be supported. Build the matrix from your deployment plan: blue/green, rolling upgrades, backward compatibility windows, and organizational versioning policies.

## 9. API Fixtures: Keeping Legacy Payloads to Verify Compatibility

When an API moves from v1 to v2, first answer: **must v2 accept v1 requests?** If the contract says "yes," preserve v1 fixtures verbatim so tests actually send legacy payloads over HTTP.

Two example JSON payloads:

**API v1 — without currency:**

```json
{
  "requestId": "req-legacy-001",
  "customerId": "customer-001",
  "sku": "BOOK-001",
  "quantity": 2
}
```

**API v2 — with currency:**

```json
{
  "requestId": "req-v2-001",
  "customerId": "customer-001",
  "sku": "BOOK-001",
  "quantity": 2,
  "currency": "VND"
}
```

Both IDs are illustrative. When tests run in parallel, substitute unique request IDs while **preserving the exact structural differences in JSON**.

| Case | What the fixture must express | What to verify |
|---|---|---|
| Valid v1 | **Absent** `currency` key | API v2 still accepts or rejects per compatibility policy |
| Valid v2 | `"currency": "VND"` | Validation, conversion, and DB persistence are right |
| v2 missing required field | Absent `currency` key | Returns proper error if v2 requires this field |
| v2 sending explicit null | `"currency": null` | Does it differ from missing the key? |
| v2 sending unknown enum | `"currency": "XYZ"` | Does not silently coerce into a valid currency |
| v2 wrong type | `"quantity": "two"` | Binding/validation returns contracted error |

**Do not equate "missing field" with "null field value."** Depending on Jackson and Bean Validation configuration, those two payloads may take different paths. Send real JSON over the API when testing wire contracts instead of instantiating a DTO and calling the service directly.

### Valid factory data alone is not enough

The current factory should supply a **valid baseline** so error tests isolate changing a single condition. Yet when breaking API changes happen, keep **now-invalid** payloads that have testing value:

- Legacy clients guaranteed support during an upgrade window.
- Removed enums to verify clear error responses.
- Fields with changed types to verify parsers do not silently drop data.

These fixtures do not belong in "v2 happy path"; name and annotate them clearly as **legacy/negative/compatibility** so reviewers do not mistake them for unupdated broken data.

## 10. Event Fixtures: Message Versions and Consumer Contracts

In messaging integration tests, an event fixture is the **wire payload** the consumer actually receives—not just a Java object passed straight into a listener method.

Example of two revisions of `OrderCreated`:

**Event v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "event-001",
  "orderId": "order-001",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

**Event v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "event-002",
  "orderId": "order-002",
  "currency": "VND",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

These are illustrative JSON payloads, not pre-existing schema registry definitions. With Avro, Protobuf, or JSON Schema, fixtures must follow the exact encoding, subject/version, and compatibility modes of that system.

### Questions to answer before writing tests

1. Is consumer v1 required to accept v2, and are unknown fields ignored or rejected?
2. How must consumer v2 handle event v1 when the `currency` field is absent?
3. Does the producer emit v1 and v2 concurrently during a transition phase?
4. When an event fails to parse or carries an unsupported schema version, how does the system retry, dead-letter, or alert?
5. Are there ordering constraints by `orderId`/Kafka key? What happens on duplicate `eventId` delivery?

Never assume "adding an optional field is always backward-compatible." Compatibility depends on serialization formats and consumer policies—for instance, a deserializer configured to fail on unknown fields behaves very differently from one that ignores them.

### Testing through a real broker

A test can:

1. Start Kafka Testcontainers and configure bootstrap servers for the Spring listener.
2. Send the **raw v1 JSON fixture** to the topic the real consumer subscribes to, using a scenario-unique `eventId`.
3. Poll with a timeout to observe side effects in the consumer's database.
4. Repeat with v2; verify compatibility rules or deliberate rejections.
5. Resend the same `eventId` to check idempotency, **wait for evidence that the redelivery was processed**, and verify no duplicate side effects.

```java
// Illustrative assertion snippet after publishing the fixture event.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

`await()` is Awaitility; `notificationRepository` and `eventId` belong to a hypothetical app. The 15-second limit merely illustrates a CI wait cap, not a fixed SLA. Calling `listener.handle(event)` directly proves nothing about deserialization, topics, consumer groups, or offsets/acks.

## 11. JUnit + Spring TestContext + Testcontainers: Current-Schema Fixtures

The following example verifies revision B with:

- A real HTTP endpoint at Spring Boot `RANDOM_PORT`;
- Real PostgreSQL in Testcontainers;
- Migrations running automatically via configured application mechanisms;
- An SKU fixture with currency VND;
- Unique request ID/SKU to reduce cross-test interference in CI.

**Assumed system code:** `POST /orders` takes `requestId`, `customerId`, `sku`, `quantity`, `currency` and returns `orderId`; the database has `products(sku, status, currency)`, `orders(id, request_id, sku, quantity, currency)`, and `outbox_events(aggregate_id, event_type)`. Tables are created by project migrations. Any Inventory dependency called by business logic must be stubbed/configured so it does not fail outside the test's target scope.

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
class CurrentSchemaFixtureIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void v2FixtureCreatesOrderAndOutbox() {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Given: parent/reference data, DO NOT insert the order under test.
        jdbc.update(
            "INSERT INTO products (sku, status, currency) VALUES (?, ?, ?)",
            sku, "ACTIVE", "VND"
        );

        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", sku,
            "quantity", 2,
            "currency", "VND"
        );

        // When: traverse the service's public HTTP entry point.
        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        // Then: observe contract and committed data.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText()
        );

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ? AND sku = ? " +
            "AND quantity = ? AND currency = ?",
            Long.class, orderId, requestId, sku, 2, "VND"
        );
        Long eventCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated"
        );
        assertThat(orderCount).isEqualTo(1L);
        assertThat(eventCount).isEqualTo(1L);
    }
}
```

### What does this test actually prove?

- `@DynamicPropertySource` injects the PostgreSQL container's URL/credentials into Spring TestContext; it does **not** rely on a hardcoded `localhost:5432` port.
- `RANDOM_PORT` and `TestRestTemplate` route the test through HTTP binding, validation, controller, service, and persistence.
- The fixture prepares an **existing product**, while creating `orders`/`outbox_events` goes through the public API.
- Assertions run SQL queries verifying that the order stored `currency = VND` and an outbox event exists after the request, not merely checking a returned service DTO.
- UUID suffixes prevent different test runs from accidentally colliding on SKU/request IDs.

### What this test does not prove yet

- It does not prove migrating data from A to B, because this class runs on the **already-migrated current schema**.
- A happy path committing both order and outbox **does not prove rollback** when inserting the outbox fails; that requires injecting a fault right before commit.
- An existing outbox row **does not prove Kafka received the event** or that consumers processed it.
- It does not prove API v1 is still accepted, consumers read event v1, or concurrent requests with duplicate keys are safe.

**Example reliability note:** adapt the code to your project's actual schema, migrations, DTOs, and dependencies. Do not treat this snippet as already executed or verified to compile in any specific repository.

## 12. Migration Tests from Legacy Fixtures: Do Not Rebuild with the New Schema

A migration test should be designed **independently** from business tests on the current schema. Recommended sequence:

```mermaid
flowchart LR
    C["Empty PostgreSQL container"] --> M1["Apply migrations up to version A"]
    M1 --> F["Insert legacy fixture A"]
    F --> M2["Apply migrations A → B"]
    M2 --> Q["Query/assert transformed data"]
    Q --> N["Validate constraints and code B behavior"]
```

Sample post-migration assertions (assuming the agreed rule is that this legacy row's currency must become VND):

```sql
SELECT request_id, quantity, currency
FROM orders
WHERE request_id = 'legacy-order';

-- Expected: one row, quantity still 2, currency = 'VND'.
```

Beyond row values, verify **schema constraints** such as `NOT NULL`, foreign keys, and unique indexes via real SQL/JDBC tests or metadata checks. A migration can succeed without errors yet **transform data semantics wrongly**; assert before/after data rather than calling `migrate()` and merely asserting "no exception thrown."

### Be careful with migration ordering

- In Flyway, versioned migrations follow strict ordering recorded in schema history. Never casually edit already-released migrations to "make a test pass"; add a new migration per policy.
- In Liquibase, changeSets carry ID/author and checksums; fixture data should execute at deliberate test checkpoints without mutating deployed migration history.
- For upgrade tests, enforce a **pause at version A** before running subsequent steps; do not let Spring auto-migrate everything before inserting legacy fixtures.
- If a migration requires data from an external system to backfill, establish concrete rules and test dependencies; never invent arbitrary values just to satisfy constraints.

## 13. Fixtures, Transactions, and Parallel Execution

Even "versioned" fixtures can flake if multiple tests write to one database/schema or reuse event IDs. Address both **compatibility** and **independence**.

| Scenario | Risk | Strategy |
|---|---|---|
| Two tests share a fixed `requestId` | Unique constraint conflict, tests pick up wrong orders | Per-test IDs; share IDs only inside idempotency scenarios |
| Two tests seed the same mutable SKU | Test A mutates state and breaks Test B | Dedicated SKUs or immutable reference data |
| `@AfterEach TRUNCATE orders` on shared DB | Deletes other tests' rows | Ownership/key cleanup or dedicated container/schema |
| HTTP test annotated `@Transactional` | Confuses test-thread rollback with server transaction | Independent cleanup, query rows after commit |
| Kafka consumer picks up old events | False passes or false fails from out-of-scope events | Explicit topic/group/offset management, filter by `eventId` |
| Test affected by current clock/timezone | Non-deterministic fixtures | Inject `Clock` or fixed instants when contract allows |
| Fixture snapshots depend on DB row order | Intermittent passes or false fails | Query by key, assert row content; never rely on implicit ordering |
| Container stopped while Spring context cached | DataSource points to dead endpoint | Align container and context lifecycles |

### Transactions: know when data is committed

In Spring tests calling repositories on the **same thread**, test `@Transactional` can roll back at test end. However, with `@SpringBootTest(RANDOM_PORT)`, HTTP requests execute on a **server thread** with an independent business transaction. Rolling back the test thread **does not delete rows the server committed**.

Transaction failure tests must set up valid fixtures, inject faults inside the exact transaction boundary, confirm the request fails, and query using an independent connection/transaction. If a request is rejected at validation before any insert runs, the test **does not prove database rollback**.

### Choosing isolation scope

1. **Dedicated container/schema** for migration tests or destructive operations.
2. **Test class/suite sharing a container** when using unique data keys and properly scoped cleanup.
3. **JUnit `@TempDir` temporary directory** when fixtures are JSON/CSV files; never hardcode `/tmp/fixture.json`.
4. **Dedicated Kafka topics/groups** for independent consumer tests if brokers are shared. In redelivery scenarios, preserve the event ID to test deduplication properly.

You do not need a separate PostgreSQL container for every small assertion when CI cost prohibits it; however, **migration tests** changing schema state generally warrant dedicated databases/containers.

## 14. Process for Updating Fixtures When Requirements or Schemas Change

When a change arrives, do not start by patching every JSON/SQL file until the build turns green. Follow this sequence:

1. **Identify the root change:** requirement ID/revision, migration, API/event schema, code version, and rollout phase.
2. **Find dependent fixtures:** request-mapping catalogs, SQL seeds, event payloads, legacy snapshots, fixture factories.
3. **Classify fixtures:** current baseline needing upgrade, legacy fixtures to retain, or error fixtures whose expected outcome changed.
4. **Rewrite expected behavior from the contract:** HTTP status, persisted values, event schema, missing-field fallback, migration backfill.
5. **Run tests at real boundaries:** DB migrations on PostgreSQL, API over HTTP, messaging through Kafka if affected by the contract.
6. **Verify both positive and negative cases:** new schema is valid; old schema is either still supported or rejected per contract.
7. **Check CI and cleanup:** unique keys, readiness, timeouts, container lifecycles; observe results strictly for the scenario.
8. **Review and preserve traceability:** document why the fixture changed and link the requirement/migration in the code change or pull request.

### When is it safe to delete a legacy fixture?

Only when it is confirmed that **contracts and transition plans no longer require** testing that data/version and an owner signs off. For example, API v1 is officially retired, no legacy clients retain commitments, and upgrading from older storage versions is no longer a supported path.

"The old fixture made the test fail" is **never** enough reason to delete it. A failure may signal broken backward compatibility or a faulty migration.

## 15. Anti-Patterns That Often Cause False-Green Tests

| Practice | Problem | Fix |
|---|---|---|
| Mutating v1 JSON into v2 whenever DTOs change | Loses proof of legacy client compatibility | Preserve v1 fixtures; create v2 fixtures independently |
| Using `ddl-auto=create-drop` to bypass broken migrations | Test schema diverges from production | Run Flyway/Liquibase on real PostgreSQL |
| Using H2 to validate production PostgreSQL SQL | Dialects, constraints, and transactions differ | PostgreSQL Testcontainers |
| Seeding excessive unnamed/untraced data | Hard to tell which rows affect assertions | Minimal fixtures with IDs/requirements |
| Using production dumps as default fixtures | Sensitive data risk, hard to reproduce | Synthetic data and explicit reference seeds |
| Pre-inserting orders when testing "order creation API" | Skips the behavior under verification | Seed only products; call HTTP API to create orders |
| Auto-populating new fields in every payload | Never tests missing-field/legacy requests | Keep raw compatibility JSON fixtures |
| `INSERT ... ON CONFLICT DO NOTHING` on every record | Masks bugs or reuses wrong rows | Constrain seeds and verify state |
| Using `Thread.sleep` to wait for consumers | Flaky tests and premature conclusions | Poll side effects by event ID with timeouts |
| Counting `SELECT COUNT(*) FROM orders` | Can count rows from other tests | Filter by request ID and target attributes |

**Review principle:** every fixture should exist for a **stateable test condition**. If a field changes and nobody can explain which requirement it supports, clarify before altering the baseline.

## 16. Practice Exercise: Upgrading Orders from Revision A to B

**Context:** An ordering system has PostgreSQL schema A with `orders(id, request_id, sku, quantity)`. A new requirement adds `currency`, currently allowing VND. `OrderCreated` event v2 adds currency. The service uses Spring Boot, Testcontainers, Flyway, and Kafka.

### Tasks

1. Write **two fixtures**: legacy data in schema A and valid data for revision B. Explain why both cannot be written to the same schema at the same test instant.
2. Build an **A → B migration** test: DB at schema A, seed legacy rows, run upgrade migrations, verify row counts, preserved values, and properly derived currency.
3. Write a **v2 request factory** with a valid baseline plus variants for missing currency, null currency, and invalid enum; separate API v1 compatibility tests per approved policy.
4. Write an **HTTP → PostgreSQL integration test** using Testcontainers: seed SKU, invoke `POST /orders`, assert `201` and post-commit order/outbox data.
5. Create **v1/v2 event fixtures** and publish through Kafka; specify how the consumer must process or reject each version. Resend the same event ID to verify no duplicate side effects.
6. Design fixtures/cleanup for **two concurrently running CI jobs**: request IDs, SKUs, event IDs, topics/groups, schemas, and container lifecycles.
7. Build a **requirement → fixture → test → oracle** traceability matrix highlighting any unverified gaps.

### Suggested acceptance table

| Scenario | Fixture | Execution path | Oracle |
|---|---|---|---|
| `MIG-A-B` | Legacy rows in schema A | Flyway/Liquibase upgrade on PostgreSQL | Legacy data accurate after backfill; new constraints valid |
| `API-B-OK` | Product B + valid v2 request | HTTP → Spring → PostgreSQL | `201`; order currency VND; 1 outbox |
| `API-B-NULL` | v2 request with currency null | HTTP → validation | Error per contract; no order/event created |
| `API-A-COMPAT` | Raw v1 request | HTTP v2 endpoint if support committed | Response/fallback matches compatibility policy |
| `EVENT-V1` | Raw `OrderCreated` v1 | Kafka → consumer | Compatible or controlled rejection per contract |
| `EVENT-V2-REPLAY` | v2 with unchanged event ID | Kafka → consumer → persistence | One logical side effect across two deliveries |

**Passing criteria:** each fixture explicitly states schema/contract/requirement revisions, is created at the **right time** relative to migrations, uses scoped IDs, and asserts against real outputs. When ambiguity exists around currency fallbacks or v1 event handling, learners should raise questions for confirmation rather than guessing to force tests green.

## 17. Pre-CI Fixture Review Checklist

- [ ] Fixtures have business-meaningful names, requirement IDs/revisions, and clear applicability scopes.
- [ ] DB migration versions, API/event schema versions, requirement revisions, and fixture variants are distinguished.
- [ ] Business tests seed data only **after current migrations** finish.
- [ ] Upgrade tests establish **old schema + legacy data first**, then apply new migrations.
- [ ] Legacy fixtures are preserved whenever backward compatibility remains required.
- [ ] JSON API tests distinguish **missing fields**, **null**, **wrong types**, and boundary values.
- [ ] Event fixtures carry contracted versions, event IDs, and payloads/keys; messaging tests run through a broker when that is the target boundary.
- [ ] Fixture factories provide valid baselines and targeted field overrides without masking legacy cases.
- [ ] SQL seeds specify explicit column lists and uphold foreign keys, unique constraints, and reference data.
- [ ] Tests use real PostgreSQL and migrations when verifying mappings, schemas, or transactions.
- [ ] Data/request/event IDs are scoped per scenario; cleanup never deletes other tests' data.
- [ ] Test-thread transaction rollbacks are not mistaken for HTTP server commits.
- [ ] Async assertions use timeouts and wait for completion evidence, never fixed sleeps.
- [ ] Every fixture change is justified by a specific requirement, contract, or migration.
- [ ] A fixture → scenario → oracle traceability matrix exists with unverified gaps clearly noted.

**Takeaway:** A good fixture is not a dataset that is "always valid regardless of version," but a **purposeful precondition tied to a specific schema, contract, and requirement with clear verification evidence**. Protect legacy data needed for upgrade tests, update baselines for current schemas, use Testcontainers for real dependencies, and isolate fixtures so CI can rerun cleanly without state contamination.
