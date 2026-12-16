# Distinguishing Schema Validation from Business Semantics Verification

> **Chapter:** Data and Contracts  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson combines JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable test suites.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **structural/schema validity** from **semantic/business correctness** of the same data.
2. Identify schema forms in integration testing: **OpenAPI/JSON Schema**, **database DDL/migrations**, **message schemas** like Avro/JSON Schema/Protobuf, and distinguish them from behavioral contracts.
3. Explain why a JSON response with valid fields/types, a constraint-valid SQL row, or a decodable event **can still be business-wrong**.
4. Turn business requirements into **invariants**, cross-field relationships, state transitions, idempotency, transactions, and multi-component expectations.
5. Write JUnit/Spring Boot tests with PostgreSQL Testcontainers verifying **both HTTP response structure and post-commit data**, including accepted and rejected branches.
6. Choose appropriate verification methods for schema evolution, API contracts, Kafka events, and cross-service data.
7. Organize fixtures, correlation IDs, cleanup, retries, and failure reporting so CI results remain trustworthy.

## 1. Two Different Questions About the Same Data

Suppose a system receives an order for two books, each priced at **1,500 minor currency units**, currency `USD`. The right total must be `3,000` minor units. Initial stock has three copies.

The API returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/08ff5bfa-6b58-4b37-90c1-202a66d461bd

{
  "orderId": "08ff5bfa-6b58-4b37-90c1-202a66d461bd",
  "requestId": "2ee9d9e6-02ef-45b5-aebc-bf094d708c91",
  "sku": "BOOK-1",
  "quantity": 2,
  "totalMinor": 1500,
  "currency": "USD",
  "status": "CREATED"
}
```

This response may be **valid against JSON Schema**:

- `orderId` and `requestId` are properly formatted UUID strings.
- `sku` is a string; `quantity` is a positive integer.
- `totalMinor` is a non-negative integer; `currency` is a string.
- `status` is in the allowed status set.

Yet `totalMinor=1500` is **business-wrong** because `2 × 1500 = 3000`. If PostgreSQL writes that wrong value into `total_minor BIGINT NOT NULL`, the row still satisfies DDL. If the outbox also emits JSON with total 1500, the message still decodes properly even though the consumer receives **wrong content**.

**Schema checks ask:** "Does the data match the described shape, types, local constraints, and compatibility?"

**Business semantics checks ask:** "Does the data represent **business truth** and the relationships/causality the system must guarantee?"

Both layers complement one another; **both are necessary**, and neither can replace the other.

## 2. "Schema" Can Refer to Several Contract Forms

| Where Data Originates | Structural Schema/Contract | What It Checks Well | What It Alone Cannot Prove |
| --- | --- | --- | --- |
| **HTTP JSON request/response** | OpenAPI, JSON Schema, DTO serialization, Bean Validation | Required fields, types, enums, formats, min/max, HTTP media types | Total calculated accurately, order belongs to right user, valid state transition |
| **PostgreSQL** | DDL, migrations, `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys | Tables/columns/types, keys, data violating DB constraints | Two tables written in same transaction; total matches real catalog price |
| **Kafka/event** | Avro, Protobuf, JSON Schema, schema registry | Encode/decode, field types, version/compatibility per policy | Event refers to right order, right amount, right commit timing |
| **External HTTP provider** | OpenAPI/provider contract or stub contract | Request/response matches format/protocol | Real provider charged the right person/amount or refunded properly |
| **Read model/cache** | Redis/document/index structure | Data has expected fields/types | Projection reflects source data accurately and has converged |
| **Domain/application state** | Invariants, state machines, decision tables | Business rules and side effects | Needs tests running against real dependencies to prove every boundary |

Note: **Schema does not mean checking only field names and types.** JSON Schema can constrain `minimum`, `enum`, `pattern`, `oneOf`; PostgreSQL has `CHECK`, `UNIQUE`, foreign keys, or triggers; some business rules *can* be encoded at the schema level. However, those constraints usually govern only **part** of the behavior, especially when comparisons against another table, another message, or historical state are required.

### 2.1. Relationship Between Structure and Semantics

```mermaid
flowchart TD
    Input["Request / Message"] --> Schema{"Valid schema,<br/>types, format?"}
    Schema -->|"No"| Invalid["Reject at boundary<br/>per contract"]
    Schema -->|"Yes"| Domain{"Satisfies invariants,<br/>permissions, state?"}
    Domain -->|"No"| Rejected["Business error<br/>no wrong effects created"]
    Domain -->|"Yes"| Persist["DB Transaction / Outbox"]
    Persist --> Verify{"Post-commit state,<br/>event correlation right?"}
    Verify -->|"Yes"| Success["PASS within test scope"]
    Verify -->|"No"| Fail["FAIL: wrong semantics<br/>or side effect"]
```

A test stopping at the **Schema → Yes** branch misses many bugs. A test checking only the total amount while skipping serialization verification can miss a client failing to decode the response.

## 3. Same JSON Schema, Two Different Outcomes

Suppose the Order response contract is described using JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedResponse",
  "type": "object",
  "required": [
    "orderId",
    "requestId",
    "sku",
    "quantity",
    "totalMinor",
    "currency",
    "status"
  ],
  "properties": {
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "requestId": {
      "type": "string",
      "format": "uuid"
    },
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "totalMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD"]
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "REJECTED"]
    }
  },
  "additionalProperties": false
}
```

This schema can reject `quantity=-1`, missing `orderId`, or `currency="EUR"`. Yet it **does not know** the SKU's authoritative unit price in the catalog, the pre-request stock level, or whether `requestId` was already used.

These two responses can be **equally valid structurally**:

| Field | Response A | Response B |
| --- | --- | --- |
| `quantity` | 2 | 2 |
| `totalMinor` | **3000** | **1500** |
| `currency` | USD | USD |
| `status` | CREATED | CREATED |
| Valid per schema? | Yes | Yes |
| Satisfies `total = 2 × 1500`? | **Yes** | **No** |

This is the essence of the difference: schemas keep data within a **broad valid space**, while business rules define a narrower, context-dependent **set of accurate states**.

### 3.1. Warnings on `format` and `additionalProperties`

In JSON Schema, how `format: "uuid"` is checked depends on **validator** version and configuration; in some environments `format` is purely an annotation unless format validation is enabled. Tests requiring real UUIDs must confirm the validator enforces formats or parse with `UUID.fromString(...)` themselves.

`additionalProperties: false` rejects extension fields. This may be an intentional contract choice, yet it can break old consumers when new fields are added to responses. During schema evolution, choose strictness based on producer/consumer agreements rather than locking down every object by default.

### 3.2. Successfully Decoding a Java Object Does Not Guarantee Contract Compliance

Jackson can produce a type-valid Java DTO where a missing field turns into `null` or a primitive default. Calling:

```java
OrderResponse response = objectMapper.readValue(
        responseJson, OrderResponse.class);
```

**does not automatically prove** the JSON satisfied every `required`/`additionalProperties`/`pattern` rule in JSON Schema. To verify schemas thoroughly, run a **validator compatible with the real schema** or maintain assertions covering the entire published structure.

Never equate "parsed without error" with "contract passed".

## 4. Turning Business Language into Verifiable Invariants

Pick a clear scenario: a single-line-item order. Catalog holds `unit_price_minor=1500`, `currency=USD`; inventory holds `available=3` and `reserved=0`. The API accepts `quantity=2`.

### 4.1. Invariants of a Successful Outcome

| Invariant | Concrete Rule | Where to Assert |
| --- | --- | --- |
| **Correct total** | `totalMinor = quantity × catalog.unitPriceMinor` | HTTP body, `orders` row, outbox payload |
| **Correct currency** | `currency` comes from catalog/pricing policy, not untrusted input | Body, DB, event |
| **Valid quantity** | `quantity > 0` and `quantity <= availableBefore` | Request rule, DB |
| **Non-negative stock** | `availableAfter >= 0` and `reservedAfter >= 0` | DB constraints and queries |
| **Stock conservation** | `availableAfter + reservedAfter = availableBefore + reservedBefore` | DB before/after |
| **Exact reservation** | `reservedAfter - reservedBefore = quantity` | DB |
| **One order per key** | `COUNT(orders WHERE request_id = key) = 1` | DB unique + query |
| **Outbox tied to right order** | `OrderCreated` outbox references order with matching key/amount | Join and JSON payload |
| **HTTP consistent with DB** | `orderId`/`status`/`totalMinor` in response match committed row | Response + DB |
| **Atomicity** | On transaction write failure, no half-committed state remains | Failure test with fault injection/constraint |

Some invariants can be partially expressed via `CHECK(total_minor >= 0)`, `UNIQUE(request_id)`, or `FOREIGN KEY`. Yet those constraints cannot deduce whether `total_minor` matched the catalog's published price at **order-placement time**, or whether the outbox was **committed together** with the order.

### 4.2. Invariants of a Rejected Outcome

If a customer requests **4** items while `available=3`:

- Status is `409 Conflict` per the **example contract**.
- Error body includes a stable code, e.g., `INSUFFICIENT_STOCK`.
- No new order or outbox event exists for `requestId`.
- `inventory.available=3` and `inventory.reserved=0` remain unchanged.
- No real charge or spurious `OrderCreated` message is published.

Checking only that the error body contains `code` and `message` fields is **schema-level**. Verifying **no side effects occurred** protects the business invariant.

### 4.3. Distinguishing Local Validation from State-Dependent Validation

| Rule | Which Layer Can Check It? | Notes |
| --- | --- | --- |
| `quantity` is an integer | JSON Schema / Bean Validation / DTO binding | Does not know stock yet |
| `quantity > 0` | JSON Schema `minimum: 1`, `@Positive`, DB `CHECK` | Local rule expressible in schema |
| SKU exists | Repository/service against real catalog | Cannot be inferred from non-empty string |
| User authorized to buy SKU | Authorization/domain policy | Needs identity and current state |
| Sufficient stock | Transaction + real inventory | Needs data, isolation/concurrency |
| Accurate total | Service + authoritative pricing data | May involve snapshots/promotions/tax rules |
| No double-charge on retry | Idempotency + provider contract | Needs observation across multiple requests |
| No duplicate event effects | DB/outbox/consumer semantics | At-least-once typically requires idempotency |

**Key takeaway:** Schema validation can block some invalid inputs before reaching the service. Semantic validation decides whether a command is allowed to **mutate business state**.

## 5. Reading Boundaries Correctly Across Components

```mermaid
flowchart LR
    HTTP["HTTP request<br/>JSON schema"] --> MVC["Spring MVC<br/>binding / validation"]
    MVC --> SERVICE["OrderService<br/>business invariants"]
    SERVICE --> DB[("PostgreSQL<br/>DDL + transactions")]
    SERVICE --> OUTBOX["Outbox payload<br/>event schema"]
    OUTBOX --> DB
    DB --> RELAY["Outbox relay"]
    RELAY --> KAFKA["Kafka broker"]
    KAFKA --> CONSUMER["Consumer<br/>version / semantics"]
    CONSUMER --> READ[("Projection / read model")]
    MVC --> RESPONSE["HTTP response<br/>contract"]
```

A test suite can observe multiple layers:

1. **HTTP layer:** status, `Content-Type`, required fields, IDs, totals, and business errors.
2. **Database layer:** migrations, DDL constraints, real rows, stock adjustments, transactions, and uniqueness.
3. **Outbox layer:** right event type, aggregate ID, correlation/business keys, and payload.
4. **Kafka layer:** real record accepted by broker, decodable schema, right key/value.
5. **Consumer/read-model layer:** downstream side effects converge to the right state.

Not every test needs to span all layers. Document the **verified boundary**: for example, HTTP→DB→outbox does not prove the Kafka broker or consumer processed the message.

## 6. Example SQL Schema with Constraints Insufficient for Business Guarantees

Suppose the application's PostgreSQL migration creates:

```sql
CREATE TABLE catalog_items (
    sku              VARCHAR(100) PRIMARY KEY,
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor > 0),
    currency         CHAR(3) NOT NULL
);

CREATE TABLE inventory (
    sku       VARCHAR(100) PRIMARY KEY
              REFERENCES catalog_items(sku),
    available INTEGER NOT NULL CHECK (available >= 0),
    reserved  INTEGER NOT NULL CHECK (reserved >= 0)
);

CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(100) NOT NULL
                REFERENCES catalog_items(sku),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    currency    CHAR(3) NOT NULL,
    status      VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id   UUID PRIMARY KEY,
    order_id   UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(120) NOT NULL,
    payload    JSONB NOT NULL
);
```

**Assumption:** This is a minimal schema for the lesson, insufficient for a production e-commerce system; real migrations may require indexes, FKs/partitioning, timestamps, auditing, multi-item orders, tax/discounts, and other rules.

PostgreSQL can block:

- Order `quantity=0`.
- Inventory `available=-1`.
- Orders referencing a nonexistent `sku`.
- Two orders sharing the same `request_id`.
- An outbox row pointing to an `order_id` missing from `orders`.

Yet it **cannot automatically block** an order with `quantity=2, total_minor=1500` when catalog price is 1500 **per item**. Both `quantity > 0` and `total_minor >= 0` remain satisfied. Neither can the database verify that the service decreased `available` and increased `reserved` properly, or that event JSON has `totalMinor` matching the order.

Thus, **passing the database schema does not equal passing business invariants**.

### 6.1. Schema Migrations and Fixtures Are Two Separate Responsibilities

- **Migrations:** create tables/columns/constraints matching the application version. With Spring Boot, use Flyway/Liquibase and clean PostgreSQL Testcontainers.
- **Fixtures:** seed SKU priced at `1500`, stock `3`, and a dedicated request ID per test.
- **Action:** send HTTP `POST /orders` or call the real service.
- **Assertions:** verify response, row, stock, and outbox post-commit.
- **Cleanup:** delete only data owned by the test, in FK order.

If tests run a custom `CREATE TABLE` script differing from production migrations, they may test the **wrong schema** and still pass. If Hibernate auto-creates tables and masks missing migrations, tests likewise fail to prove the production database contract.

### 6.2. Unique Constraints Do Not Replace an Idempotency Contract

`UNIQUE(request_id)` blocks duplicate rows, yet when a client resends the same request key, the service must also decide whether to:

- Return the prior result for replays with the **same payload**.
- Reject key replays with a **different payload**, e.g., 409.
- Avoid creating duplicate charges/outbox events.
- Handle races between two concurrent requests cleanly.

Constraints are a **data safeguard**; retry/replay semantics belong to the application contract and require multi-action tests.

## 7. Illustrative Integration Test Suite: Valid JSON Must Also Be Business-Correct

### 7.1. Application Assumptions and Expected Outcomes

Uses Spring Boot 3.1+, Spring MVC, JUnit Jupiter, `TestRestTemplate`, `JdbcTemplate`, and PostgreSQL Testcontainers. The application provides:

- `POST /orders` accepting string UUID `requestId`, `sku`, `quantity`.
- Catalog/inventory fetched from PostgreSQL, ignoring any client-sent unit price.
- With `quantity=2` and `available=3`, API returns `201 Created`, `Location: /orders/{orderId}`, JSON `orderId`, `requestId`, `sku`, `quantity`, `totalMinor`, `currency`, `status=CREATED`.
- Service persists the order, decrements `available` to 1, increments `reserved` to 2, and inserts an `OrderCreated` outbox row containing `requestId` and `totalMinor`, all inside **one database transaction**.
- With `quantity=4`, API returns `409 Conflict` and JSON error body with `code=INSUFFICIENT_STOCK`, writing no order/outbox and leaving inventory untouched.
- Schema already exists via migrations. Any background Kafka relay must not interfere with test isolation; disable or control its lifecycle under test profiles.

**This is a hypothetical illustrative contract, not a universal HTTP rule.** When applying it, adapt code to your project's schema, DTOs, security, migrations, money policies, and business rules.

### 7.2. JUnit Test: One Class, Two Groups of Evidence

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderSchemaAndBusinessIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private String sku;
    private final long unitPriceMinor = 1500L;

    @BeforeEach
    void prepareCatalogAndInventory() {
        sku = "SKU-IT-" + UUID.randomUUID();

        // Standard JdbcTemplate auto-commits in this test.
        jdbc.update("""
                INSERT INTO catalog_items
                    (sku, unit_price_minor, currency)
                VALUES (?, ?, 'USD')
                """, sku, unitPriceMinor);

        jdbc.update("""
                INSERT INTO inventory (sku, available, reserved)
                VALUES (?, 3, 0)
                """, sku);
    }

    @AfterEach
    void cleanupOnlyThisSku() {
        // Assumes outbox_events has FK to orders.
        jdbc.update("""
                DELETE FROM outbox_events
                WHERE order_id IN (
                    SELECT id FROM orders WHERE sku = ?
                )
                """, sku);
        jdbc.update("DELETE FROM orders WHERE sku = ?", sku);
        jdbc.update("DELETE FROM inventory WHERE sku = ?", sku);
        jdbc.update("DELETE FROM catalog_items WHERE sku = ?", sku);
    }

    @Test
    void validStructureAndCorrectSemanticEffects()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        var response = http.postForEntity(
                "/orders",
                Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 2),
                String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getHeaders().getContentType())
                .isNotNull();
        assertThat(response.getHeaders().getContentType()
                .isCompatibleWith(MediaType.APPLICATION_JSON)).isTrue();

        JsonNode json = mapper.readTree(response.getBody());

        // A. Check partial structure/schema of the response.
        assertThat(json.isObject()).isTrue();
        assertThat(json.hasNonNull("orderId")).isTrue();
        assertThat(json.path("requestId").isTextual()).isTrue();
        assertThat(json.path("sku").isTextual()).isTrue();
        assertThat(json.path("quantity").isIntegralNumber()).isTrue();
        assertThat(json.path("totalMinor").isIntegralNumber()).isTrue();
        assertThat(json.path("currency").isTextual()).isTrue();
        assertThat(json.path("status").isTextual()).isTrue();

        UUID orderId = UUID.fromString(
                json.path("orderId").asText());

        // B. Business semantics, not inferable from JSON Schema.
        assertThat(json.path("requestId").asText())
                .isEqualTo(requestId.toString());
        assertThat(json.path("sku").asText()).isEqualTo(sku);
        assertThat(json.path("quantity").asInt()).isEqualTo(2);
        assertThat(json.path("totalMinor").asLong())
                .isEqualTo(2 * unitPriceMinor);
        assertThat(json.path("currency").asText())
                .isEqualTo("USD");
        assertThat(json.path("status").asText())
                .isEqualTo("CREATED");

        assertThat(response.getHeaders().getLocation())
                .isNotNull();
        assertThat(response.getHeaders().getLocation().getPath())
                .isEqualTo("/orders/" + orderId);

        // C. Data committed on real PostgreSQL.
        Map<String, Object> row = jdbc.queryForMap("""
                SELECT quantity, total_minor, currency, status
                FROM orders
                WHERE id = ? AND request_id = ? AND sku = ?
                """, orderId, requestId, sku);

        assertThat(((Number) row.get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(((Number) row.get("total_minor")).longValue())
                .isEqualTo(2 * unitPriceMinor);
        assertThat(row.get("currency")).isEqualTo("USD");
        assertThat(row.get("status")).isEqualTo("CREATED");

        Map<String, Object> inventory = jdbc.queryForMap("""
                SELECT available, reserved
                FROM inventory WHERE sku = ?
                """, sku);

        int available = ((Number) inventory.get("available"))
                .intValue();
        int reserved = ((Number) inventory.get("reserved"))
                .intValue();
        assertThat(available).isEqualTo(1);
        assertThat(reserved).isEqualTo(2);
        assertThat(available + reserved).isEqualTo(3);

        // D. Outbox event semantics match real order.
        Long events = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM outbox_events e
                JOIN orders o ON o.id = e.order_id
                WHERE o.request_id = ?
                  AND e.event_type = 'OrderCreated'
                  AND (e.payload ->> 'requestId') = ?
                  AND (e.payload ->> 'totalMinor')::bigint = ?
                """, Long.class,
                requestId, requestId.toString(),
                2 * unitPriceMinor);

        assertThat(events).isEqualTo(1L);
    }

    @Test
    void validJsonInputButInsufficientStockHasNoEffects()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        var response = http.postForEntity(
                "/orders",
                Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 4),
                String.class);

        // Input may satisfy JSON Schema completely, yet violate
        // the sufficient-stock rule.
        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CONFLICT);

        JsonNode error = mapper.readTree(response.getBody());
        assertThat(error.path("code").asText())
                .isEqualTo("INSUFFICIENT_STOCK");

        Long orders = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders WHERE request_id = ?
                """, Long.class, requestId);
        assertThat(orders).isZero();

        Long outbox = jdbc.queryForObject("""
                SELECT COUNT(*) FROM outbox_events
                WHERE (payload ->> 'requestId') = ?
                """, Long.class, requestId.toString());
        assertThat(outbox).isZero();

        Map<String, Object> inventory = jdbc.queryForMap("""
                SELECT available, reserved
                FROM inventory WHERE sku = ?
                """, sku);
        assertThat(((Number) inventory.get("available")).intValue())
                .isEqualTo(3);
        assertThat(((Number) inventory.get("reserved")).intValue())
                .isEqualTo(0);
    }
}
```

### 7.3. Reading the Example Results by Layer

**Group A — structure:** the test checks status, media type, and required fields/types of the response. This is only **part of schema assertions**; to strictly validate `additionalProperties`, `enum`, `format`, or complex JSON Schemas, use a dedicated validator aligned with the real schema definition.

**Group B — response semantics:** `totalMinor = 2 × 1500`, right currency, consistent request ID and `Location`. A response containing all fields yet reporting total 1500 fails here.

**Group C — persistence semantics:** PostgreSQL row holds the right total and inventory shifts according to the conservation invariant, rather than merely holding a row with valid SQL types.

**Group D — event semantics:** outbox references the newly created order and holds matching `requestId`/`totalMinor`. It does not prove Kafka received or a consumer processed it; those belong to other tests.

**Rejection branch:** `quantity=4` is still a positive integer, so a JSON Schema checking only `minimum:1` will not reject it. Business rules based on current stock must reject **and leave no side effects**.

### 7.4. Conditions for Running the Pattern Successfully in a Project

- Requires Spring Boot, JUnit, Jackson, `spring-boot-starter-test`, JDBC, PostgreSQL driver, `spring-boot-testcontainers`, and Testcontainers PostgreSQL. `@ServiceConnection` is a Spring Boot 3.1+ utility; on unsupported versions, use `@DynamicPropertySource` to supply JDBC URL/credentials.
- Schemas must be created by migrations (Flyway/Liquibase or controlled mechanisms), not pre-existing tables on a developer machine.
- Table/column names, endpoints, status codes, response fields, JSON payloads, and transaction order in the sample are an **example contract**; adjust to the real application.
- The test does not declare `@Transactional`, because the real HTTP server handles its own transaction. Fixtures are written/committed before the HTTP call, with explicit cleanup by unique `sku`.
- If a background relay reads the outbox, cleanup races can occur; disable out-of-scope relays via test profiles or ensure the relay is quiescent and resources are isolated.
- `@DirtiesContext(AFTER_CLASS)` prevents Spring context caching from pointing to a stopped per-class static Testcontainers container; it incurs startup cost, so large suites should organize appropriate shared lifecycles.
- If a business flow is asynchronous and the API returns 202, do not assert data immediately as in a synchronous 201 contract; poll operation state with a deadline.

## 8. Standalone Schema Assertions: What Is Enough and What Is Missing?

Three common ways to protect response contracts:

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **JsonPath/Jackson assertions** | Lightweight, easy to check a few key fields | Easily misses added/missing fields, enums, nested schemas |
| **JSON Schema/OpenAPI validator** | Centralized structure definition; catches type/required/format bugs when configured properly | Does not know catalog prices, stock, or DB state |
| **Consumer-driven contract tests** | Verifies producer satisfies consumer expectations across declared examples/interactions | Usually does not replace cross-transaction and concurrency invariants |

A sensible design pairs a **schema validator** for compatibility with **semantic assertions** for business rules. Both layers should share a **common case set** where feasible, avoiding situations where contract tests require field A while integration tests never observe field A.

### 8.1. Do Not Write Weak Assertions

Poor example:

```java
assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
assertThat(json.has("totalMinor")).isTrue();
```

These assertions fail to check:

- 201 or 202?
- Is `totalMinor` a number, string, or null?
- Does the amount equal quantity times unit price?
- Did the row commit, or did the response merely claim success?
- Does replaying the request create a second order?

Better practice: assert **201**, field is an integer, total matches the authoritative fixture, and DB row plus inventory/outbox remain consistent.

### 8.2. Do Not Write Brittle Assertions

Another poor example:

```java
assertThat(response.getBody()).isEqualTo("""
        {"orderId":"00000000-0000-0000-0000-000000000001",
         "sku":"BOOK-1","quantity":2,
         "totalMinor":3000,"status":"CREATED"}
        """);
```

Raw JSON strings can change field ordering, whitespace, or generated IDs without changing contract meaning. Use Jackson/JsonPath and assert meaningful relationships. If the schema specifies `additionalProperties: false`, run a real schema validator rather than comparing long, hard-to-maintain snapshots.

## 9. Verifying Event Contracts: Valid Avro/JSON Does Not Mean Accurate Facts

Suppose the outbox relay sends `OrderCreated` to Kafka:

```json
{
  "eventId": "3405144e-8b6a-4c52-b119-1d7ff9b53e2f",
  "eventType": "OrderCreated",
  "orderId": "08ff5bfa-6b58-4b37-90c1-202a66d461bd",
  "requestId": "2ee9d9e6-02ef-45b5-aebc-bf094d708c91",
  "totalMinor": 1500,
  "currency": "USD",
  "schemaVersion": 1
}
```

As long as `totalMinor` is an integer, the event can satisfy version 1 JSON Schema/Avro schema. The **wrong content 1500** will be consumed as fact and corrupt ledgers/reports.

### 9.1. Layers of Evidence with Kafka

1. **Serialization/schema:** producer encodes and consumer decodes the matching version; required fields are present.
2. **Transport:** record travels through a real Kafka broker, right topic/key, with acknowledgments per policy.
3. **Correlation:** `eventId`, `orderId`, `requestId` reference the right objects/traces.
4. **Semantics:** total, currency, status, version match business rules; events are emitted only for committed orders.
5. **Consumer effect:** read model or downstream state updates properly without creating duplicate effects on redelivery.

Tests calling only `ObjectMapper.readTree` or an Avro deserializer verify **layer 1**. Never conclude layers 2–5 are verified.

### 9.2. Comparing Events Against Authoritative Sources

A producer/relay integration test can:

- Create an order and wait for the outbox commit.
- Wait for a test consumer to receive `OrderCreated` from Kafka Testcontainers by dedicated `requestId`.
- Parse payload/schema, assert `totalMinor` matches the PostgreSQL row, `orderId` matches, currency matches.
- Check event count per contract while remembering Kafka may provide **at-least-once delivery**, so consumers require idempotency.
- Use deadlines/polling and correlation-key filtering; never `Thread.sleep` and read an arbitrary record.

**Caution:** Comparing an event against **an equally wrong DB row** can let tests stay green. Compare additionally against an **independent oracle** (fixture price 1500 × quantity 2 = 3000) rather than just comparing two copies of the same wrong number.

## 10. Schema Evolution and Semantic Compatibility Are Not the Same

Contract changes raise at least two distinct questions:

- **Structural compatibility:** can old consumers still parse/deserialize new payloads?
- **Semantic compatibility:** do old consumers still **understand the meaning** of new payloads accurately?

### 10.1. Example Change That Preserves Schema Yet Breaks Business Logic

Previously `totalMinor` was the post-discount total inclusive of tax. A new version keeps the integer field yet changes its meaning to **pre-tax total** without changing field name or version. The schema registry may still report **compatible**, yet the accounting consumer will record wrong numbers.

This is a **semantic breaking change** even though structural compatibility passes.

### 10.2. Example Structural Change That Preserves Meaning

A producer adds an optional `promotionCode` field while keeping old fields with unchanged semantics. Under a consumer strategy that ignores unrecognized fields and a matching schema policy, the change can be backward compatible. However, if the consumer's JSON Schema declares `additionalProperties: false`, that new field may be rejected.

### 10.3. Questions to Ask Before Bumping Versions

| Question | Appropriate Test |
|---|---|
| Do renamed/removed/added fields have valid defaults? | Schema registry/OpenAPI compatibility test |
| Did a numeric type change from integer to string? | Serialization/consumer contract test |
| Does `status=CREATED` still denote only committed orders? | Semantic integration test |
| Did `totalMinor` calculation/tax/discount rules change? | Business invariant + golden cases |
| Did event ID/key change idempotency behavior? | Retry/duplicate consumer integration test |
| Can new producer and old consumer coexist during rollout? | Compatibility test across relevant versions |
| After migrations add a column, do old queries still run? | Database migration/upgrade test |

**Versioning is more than incrementing a number.** When core meaning changes, a new contract or explicit versioning/consumer migration path is needed.

## 11. Negative Tests Must Also Check "No Side Effects"

A rejected request can return a schema-valid JSON error while the service still:

- Inserts an order before validation finishes.
- Decrements inventory and forgets to roll back.
- Writes an outbox event causing a Kafka consumer to process a failed transaction.
- Calls a payment provider prior to permission checks, creating an unauthorized charge.

Therefore, a semantic negative test should verify two groups:

| Group | Assertion |
|---|---|
| **HTTP error contract** | Exact 400/403/409/... status, `Content-Type`/`ProblemDetail` or error code |
| **State isolation** | No new rows/charges/events; inventory, balance, and permission states unchanged |

### 11.1. Determine Exact Error Precedence

Suppose a user is unauthorized to buy an SKU and the SKU is also out of stock. The system may prioritize **403** to avoid leaking stock information, or apply a different mapping per policy. Tests must know the **precedence rules** across auth, validation, and business logic.

A schema validator can detect a missing `quantity`, yet does not govern how security is enforced. If a test expects 400 yet gets 403 due to missing CSRF/authentication, that may be a **wrong test setup**, not a controller bug.

### 11.2. Watch Out for Eventual Consistency

If an API returns 202 and workers execute asynchronously, counting rows immediately after the response may miss side effects. A test proving "no invalid order was created" must pick the **workflow completion point** and a reasonable deadline rather than asserting zero too early.

For asynchronous workflows, final outcomes must carry clear states (REJECTED/FAILED/COMPLETED) observed via correlation ID.

## 12. Transactions, Isolation, and Concurrency: Schemas Block Errors but Do Not Prove Everything

### 12.1. Cross-Table Atomicity

When an order succeeds, suppose both `orders` and `outbox_events` must be written. A proper transaction must prevent this state:

```text
orders:        has Order #123
outbox_events: missing corresponding OrderCreated
```

A DB foreign key can stop an outbox row from pointing to a nonexistent order, yet **does not force every order to have an outbox row**. Semantic tests should inject a failure during outbox writing and prove the order does not remain after rollback (if that is the contract).

### 12.2. Oversell Races

Suppose inventory has only 1 remaining. Two schema-valid requests simultaneously ask for `quantity=1`:

```text
request A: quantity=1, requestId=A
request B: quantity=1, requestId=B
prior inventory.available = 1
```

A correct system must guarantee per the example rules:

- At most **one** order secures the item.
- Inventory never goes negative.
- Total reserved/sold never exceeds initial stock.
- Successful order/outbox counts match the deducted quantity.

Both requests pass JSON Schema and Bean Validation; race bugs emerge only when testing **concurrency and DB state after both requests complete**.

To test this, launch two concurrent HTTP client calls with controlled barriers/latches, isolated data, and timeouts, then assert **final invariants** rather than insisting request A must win. Never use `Thread.sleep` to "create a race" and expect reproducible CI results.

### 12.3. JUnit Transactions Do Not Roll Back HTTP Server Transactions

With `@SpringBootTest(RANDOM_PORT)`, HTTP requests execute on a separate server thread and transaction. Putting `@Transactional` on a JUnit test method **will not roll back** changes committed by the server.

To test post-commit semantics:

1. Seed fixtures and **commit before** making the HTTP call.
2. Use unique business IDs/namespaces per test run.
3. Call the real API; wait for the response per contract.
4. Query the real DB post-commit or wait for workflow convergence.
5. Clean up by owned keys in foreign-key order; never `TRUNCATE` shared tables.

## 13. Choosing the Right Test for Each Bug Class

| Risk Type | Priority Test Layer | Example Assertion |
|---|---|---|
| Missing or retyped JSON field | OpenAPI/JSON Schema validation, web slice | `orderId` UUID, `totalMinor` integer |
| Wrong DTO mapping and HTTP status | `@WebMvcTest`/`MockMvc` | 400/201 + contract-compliant body |
| SQL DDL/migration missing constraint | PostgreSQL Testcontainers + migrations | DB blocks duplicates/negatives |
| Wrong total, inventory, and transaction | `@SpringBootTest` + real PostgreSQL | Price × quantity, stock conservation, atomic outbox |
| HTTP client calls provider with wrong headers | HTTP stub/contract test | Auth header, payload, timeout/error mapping |
| Event changes field/type | Avro/JSON Schema/Protobuf compatibility test | Consumer decodes cleanly |
| Event matches schema yet wrong amount/order ID | Kafka Testcontainers + DB/oracle | Event and business state align |
| Consumer reads duplicate event | Messaging integration test | Idempotent effect by event ID |
| Managed database/IAM/TLS queries | Dedicated staging/sandbox | Permissions/schema/transport work |
| Races between transactions | Concurrent integration test | Final invariant, no oversell |

**Placing tests at the right layer** saves CI from booting the full app, database, and broker for pure JSON mapping errors. Still, critical cross-boundary invariants require integration tests against real dependencies.

## 14. Diagnosing "Schema Green, Business Red"

| Symptom | Why Schema Tests Missed It | Next Diagnostic Step |
|---|---|---|
| JSON returns `totalMinor=1500` instead of `3000` | 1500 is still a valid integer | Compare against authoritative fixture price × quantity |
| `orders` row exists yet inventory unchanged | DDL does not force service to reserve | Query inventory before/after |
| Outbox has right event type yet wrong `orderId` | Event field is still a valid UUID | Join against new order and correlation ID |
| Two replays create two charges for one order | DB unique blocked second order; provider is external | Assert provider requests per idempotency key |
| Insufficient-stock error returns 409 yet deducts stock | Error status/shape valid | Assert zero side effects |
| Kafka message parses yet consumer records wrong money | Schema does not check field usage | Assert read model/ledger against oracle |
| Backward-compatible schema yet consumer miscalculates | Field meaning changed | Semantic version/consumer contract tests |
| Passes solo, fails in parallel | Colliding fixtures/namespaces | Isolate request IDs, topics, groups, schemas |
| Test gets 201 yet DB query finds nothing | Async timing or unclear transaction contract | Clarify 201/202, commits, and polling |
| Database `CHECK` blocks yet controller returns 500 | Schema protected data; error mapping failed | Assert both DB constraint and HTTP contract |

Failure reports should record **which schema was validated** and **which business invariant failed**, alongside non-sensitive correlation IDs. Reporting only "expected 3000 but was 1500" without stating the price source can cause maintainers to mistake fixture setup for an application bug.

## 15. Exercise: Protecting the Enrollment Contract Across API, Database, and Events

**Context:** a learning platform has `POST /enrollments`, PostgreSQL, outbox, and Kafka. When a learner enrolls in a course:

- Request must contain valid `learnerId`, `courseId`.
- Course must be open and have remaining seats.
- Same learner/course cannot enroll twice.
- On success, save enrollment, increment `seats_reserved` by one, and insert an `EnrollmentCreated` outbox event in the same transaction.
- Response `201` has `enrollmentId`, `courseId`, `learnerId`, `state=ENROLLED`, and right `Location`.
- Consumer eventually receives the event and updates a read model; this is a separate asynchronous step.

### 15.1. Matrix Design

| Case | Request Schema | Business State | Response | Required Evidence |
|---|---|---|---|---|
| A — valid | Pass | Course open, seats available, not enrolled | 201 | Enrollment row, reserved +1, right outbox |
| B — missing courseId | **Fail** | No need to read domain state | 400 per contract | No enrollment/outbox written |
| C — course closed | Pass | Cannot enroll | 409 per contract | Inventory/seat count unchanged |
| D — full capacity | Pass | No capacity left | 409 per contract | No row/outbox written |
| E — replay same key | Pass | Already has prior result | Per replay contract | No duplicate side effects written |
| F — two learners race for last seat | Pass | Only one seat | One succeeds, one fails per contract | Reserved does not exceed capacity |
| G — event has wrong learnerId | Event schema passes | Content references wrong ID | Insufficient if validating schema only | Consumer/read model and DB correlation fail |

### 15.2. Hands-On Steps

1. Describe request and response schemas using JSON Schema or OpenAPI: required/type/format plus a few local constraints.
2. Pick **three invariants not inferable** from schema alone: e.g., course open, capacity, no-duplicate.
3. Spin up PostgreSQL Testcontainers; run migrations creating `courses`/`enrollments`/`outbox_events`.
4. Seed course/learner with dedicated IDs, committing fixtures before the HTTP request.
5. Call `POST /enrollments` via `WebTestClient` (WebFlux) or `TestRestTemplate` (MVC); verify HTTP contract.
6. Query DB by `requestId`/`courseId` and assert post-commit invariants.
7. Use a separate Kafka test to verify the `EnrollmentCreated` record has exact learner/course IDs and the consumer read model converges.
8. Try altering an event field to a **type-valid value with the wrong learner ID**; explain why a schema validator can still pass while semantic assertions fail.

### 15.3. Solution Outline

```text
STRUCTURAL CHECKS
  - request learnerId, courseId are valid UUID strings
  - response enrollmentId is UUID, state is in enum
  - Kafka event has valid type/schemaVersion

SEMANTIC CHECKS
  - course.open = true and reservedBefore < capacity
  - enrollment belongs to exact requested learner and course
  - reservedAfter = reservedBefore + 1 on success
  - no duplicate enrollment for same learner/course
  - outbox.order? NO: this must be the corresponding enrollmentId
  - event learnerId/courseId match enrollment row
  - on rejection, reserved and enrollment/outbox stay unchanged
```

The line "`outbox.order? NO`" intentionally highlights a **copy/paste invariant trap from the Order domain into Enrollment**. In the Enrollment exercise, the real correlation field must be `enrollmentId` (or whatever business key the contract defines). A schema validator struggles to catch referencing the wrong aggregate type when both are UUIDs.

### Self-Assessment Questions

1. **Does passing JSON Schema mean the response is business-correct?** No. It can lack oracles for total/stock/permissions/state.
2. **Is `CHECK(quantity>0)` schema or business logic?** It is a local business rule **encoded into the database schema**; cross-component invariants still need checking.
3. **Why is an order row with the right total insufficient to prove the event is right?** The event might reuse stale data, a wrong ID, or a wrong version.
4. **Why can a schema registry report compatible yet still cause a bug?** A field keeps its type while changing meaning; old consumers misinterpret it.
5. **Why must rejection tests verify the DB did not change?** Status 409 may be returned even though the service wrote data before failing.
6. **When should Testcontainers be used instead of testing only JSON serializers?** When evidence of SQL, constraints, transactions, outbox, or a real broker is needed.
7. **Why are two responses with the same total not proof the total is right?** You need an independent oracle from controlled price/quantity rather than comparing two copies of the same wrong value.

## 16. Pre-CI Checklist for Schema and Semantic Contract Tests

- [ ] I clearly identify **which schema** is being checked: HTTP, database, event, or consumer.
- [ ] I do not confuse successful parsing/deserialization with full JSON Schema validation.
- [ ] I understand JSON Schema can express some rules (`minimum`, enum), yet cannot enforce full state/transactions alone.
- [ ] Tests compute expected values from an **independent oracle** (fixtures/business rules), not two copies of the same potentially wrong data.
- [ ] HTTP status, headers, media types, and response bodies match the contract.
- [ ] IDs, quantities, totals, currencies, statuses, and `Location` are verified for **relationships**, not just data types.
- [ ] Real PostgreSQL runs actual migrations/constraints rather than hand-rolled test schemas.
- [ ] Success cases verify rows, inventory/balances, and outbox post-commit by business key.
- [ ] Rejection cases verify **zero unintended side effects**.
- [ ] Idempotency/replay tests span multiple requests, not just a single table's unique constraint.
- [ ] Under concurrency, tests assert final invariants instead of guessing which request wins.
- [ ] Event schema/version and correlation/amount/aggregate semantics are verified together.
- [ ] Kafka/consumer tests use deadline polling and isolated topics/groups/event IDs; never inferred solely from outbox rows.
- [ ] Tests use committed fixtures and cleanup removes only owned resources.
- [ ] Real HTTP server tests do not rely on JUnit `@Transactional` to roll back server transactions.
- [ ] Spring context caching, Testcontainers lifecycle, background workers, and readiness are managed explicitly.
- [ ] Tests do not assert dynamic fields/timestamps by hardcoded literals unless required by contract.
- [ ] CI reports distinguish structural compatibility, semantic invariant, transaction, and infrastructure failures.
- [ ] Credentials, tokens, PII, and full sensitive payloads are never printed into test logs.
- [ ] Field meaning changes are treated as contract changes even when schemas remain compatible.

## Remember

**Valid schema** means data conforms to the structure and constraints described by the schema; **correct business semantics** means data and its side effects reflect domain rules across time and across components. A type-valid JSON response, a constraint-valid PostgreSQL row, or a decodable Kafka event can still contain the wrong total, status, or correlation ID. Combine **schema/contract validation** with **invariant assertions across real HTTP, database, and messaging**; use JUnit, Spring TestContext, Testcontainers, transactions, isolated fixtures, and deadline-bounded polling to protect both structure and meaning in CI.
