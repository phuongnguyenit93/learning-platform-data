# Backward Compatibility and Forward Compatibility of Data

## 1. Why Is Data Compatibility a Core Part of Integration Testing?

In multi-service systems, changing code does not mean all components immediately run the same version. A new API server may receive requests from an old mobile app; a new Kafka producer may emit events to an undeployed consumer; a newly upgraded consumer may replay events stored months earlier; a new Spring Boot service may query a migrated PostgreSQL schema while old pods are still serving requests.

An integration test running only **the current version against current data** can pass while missing rolling-deployment failures. For example, adding `correlationId` to `OrderCreated` is safe if old consumers ignore unknown fields, yet can crash an old consumer configured with a JSON parser that rejects all unknown properties.

This lesson belongs to the **Data and Contracts** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. We focus on verifying real interactions across APIs, services, databases, messaging, and external dependencies, applying JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so test suites run reliably in CI.

**Learning objectives:**

1. Define **backward compatibility** and **forward compatibility** accurately along the *producer → consumer* direction, without confusing them with "who deploys first or second".
2. Analyze changes affecting JSON, HTTP requests/responses, Avro/Protobuf events, and PostgreSQL schemas.
3. Distinguish **syntactic/schema compatibility** from **semantic/business compatibility**.
4. Write JUnit contract tests using versioned sample data to verify both directions.
5. Use PostgreSQL Testcontainers to verify old and new statements operate together after migrations.
6. Design an `expand → migrate → contract` rollout with evidence and criteria for retiring legacy compatibility.
7. Integrate contract tests into CI alongside necessary API, transaction, outbox, and Kafka tests.

## 2. Core Vocabulary: Producer, Consumer, and Version

A **producer** is the component creating data; a **consumer** is the component reading/interpreting data. Data may be HTTP JSON, a Kafka record, a database record, a file, or a response from another service.

Example with the `OrderCreated` event:

- `P1`: old producer version generating payloads per schema V1.
- `P2`: new producer version generating payloads per schema V2.
- `C1`: old consumer written against contract V1.
- `C2`: new consumer written against contract V2.

### 2.1. Two Definitions to Remember

**Backward compatibility:** **the new consumer reads/understands data created by the old producer**. In the illustrative matrix, `C2 ← P1` must work.

**Forward compatibility:** **the old consumer reads/understands data created by the new producer**. In the matrix, `C1 ← P2` must work.

**Full compatibility** requires both directions above to work across the supported version range. A contract definition may cover compatibility with the immediate prior version or with **all supported versions** (transitive); do not conflate those two scopes.

| Producer | Consumer | Meaning | Verification Goal |
| --- | --- | --- | --- |
| P1 | C1 | Old → old baseline | Existing behavior |
| P1 | C2 | **Backward** | New consumer reads historical data |
| P2 | C1 | **Forward** | New producer does not break un-upgraded consumers |
| P2 | C2 | New → new baseline | Post-upgrade functionality |

**Rule of thumb:** *Backward = new reader reads old writer; Forward = old reader reads new writer*. Annotate each test with the data-source → reader arrow to avoid mixing up definitions across multi-team docs.

### 2.2. A Green Matrix Does Not Mean All Business Outcomes Are Right

A consumer can deserialize JSON successfully and still miscalculate an order. For example, previously `totalMinor` meant **total inclusive of fees**, whereas in V2 the producer keeps the same field/type while silently changing it to **pre-fee total**. Both parsers succeed, yet the old consumer posts wrong accounting entries.

Therefore, compatibility requires two layers:

- **Structural compatibility:** data parses; fields/types/schemas still resolve.
- **Semantic compatibility:** meanings, units, required preconditions, side effects, idempotency, and invariants remain free of contract-breaking shifts.

## 3. A Running Example: The OrderCreated Event

Suppose an ordering system writes orders and outbox rows in PostgreSQL; a publisher converts outbox rows into Kafka `OrderCreated` events; a Billing consumer posts ledger entries, and a Fulfillment consumer prepares shipments.

V1:

~~~json
{
  "eventId": "evt-101",
  "orderId": "ord-101",
  "totalMinor": 250000
}
~~~

V2 **adds** an optional correlation ID field:

~~~json
{
  "eventId": "evt-102",
  "orderId": "ord-102",
  "totalMinor": 250000,
  "correlationId": "req-2026-a"
}
~~~

Business contract:

- `eventId` uniquely identifies an event so consumers can deduplicate.
- `orderId` identifies the created order.
- `totalMinor` is an integer representing minor units in a currency **agreed outside this example**. In multi-currency systems, the contract must carry currency or a verifiable reference; never guess units.
- `correlationId` is tracing metadata and **does not determine payment values**.
- C1 **is allowed to ignore** unrecognized fields; C2 **allows absence** of `correlationId` and uses a sensible fallback.

Under these conditions:

| Pair | Data | Expectation |
| --- | --- | --- |
| P1 → C2 | Missing `correlationId` | C2 reads the event without rejecting merely because the new field is absent |
| P2 → C1 | Has `correlationId` | C1 ignores the extra field and still processes the order accurately |
| P2 → C2 | Full V2 fields | C2 uses the correlation ID when logging |
| P1 → C1 | V1 fields | Legacy behavior unchanged |

**Warning:** if C1 rejects unknown JSON properties, then P2 → C1 is **not** forward-compatible. If C2 treats correlation ID as required, then P1 → C2 is **not** backward-compatible. Calling a field "additive" does not automatically guarantee both directions.

## 4. Compatibility Is a Property of a Producer/Consumer Pair

You cannot look at schema V2 alone and declare it "compatible" without knowing how consumers read the data.

~~~mermaid
flowchart LR
    P1["Producer V1"] --> C1["Consumer V1"]
    P1 -->|"Backward check"| C2["Consumer V2"]
    P2["Producer V2"] -->|"Forward check"| C1
    P2 --> C2
    R["Old events in Kafka / outbox / storage"] --> C2
    C1 --> A["Business effect / DB / external HTTP"]
    C2 --> A
~~~

A change can be safe for consumer A while breaking consumer B, for example:

- Billing C1 uses a tolerant serializer, while Analytics C1 uses a JSON Schema validator that rejects additional properties.
- An old consumer has a closed enum list and does not recognize a new `PARTIALLY_FULFILLED` value.
- A new consumer reads an absent field with a dangerous default, e.g., treating `discountMinor=null` as "unlimited discount".
- A consumer saved its checkpoint at an old offset and re-reads P1 records after upgrading to V2.

Therefore, maintain an **inventory of real consumers**, from online services to batch jobs, DLQ replay tools, partner integrations, and analytics warehouses. Schema registries check only configured rules; they do not know every consumer or business behavior.

## 5. HTTP APIs: Compatibility Direction Flips Between Requests and Responses

For HTTP, producer/consumer roles **flip with data direction**:

| Data Flow | Producer | Consumer | Backward Example | Forward Example |
| --- | --- | --- | --- | --- |
| HTTP request | API client | API server | New server accepts request from old client | Old server accepts request from new client |
| HTTP response | API server | API client | New client reads old server response | Old client reads new server response |
| Webhook callback | Service sending webhook | Partner receiving webhook | New partner reads old callback | Old partner reads new callback |

If `POST /orders` adds an **optional** `couponCode` field in V2, the new server must still accept V1 requests lacking that field: this is backward compatibility in its role as the new reader. Yet a new client sending `couponCode` to an old server may be rejected if the old server validates JSON against a closed schema: forward compatibility **is not guaranteed automatically**.

### 5.1. Seemingly Minor Response Changes Can Still Break Clients

Suppose response V1:

~~~json
{
  "orderId": "ord-101",
  "status": "CREATED"
}
~~~

V2:

~~~json
{
  "orderId": "ord-101",
  "status": "CREATED",
  "trackingUrl": "https://tracking.example.test/ord-101"
}
~~~

C1 ignoring `trackingUrl` is fine. Yet if a client uses a strict parser or checks exact field count, it can fail. Similarly, adding a new enum like `SPLIT_SHIPMENT` to `status` can leave an old `switch` statement unhandled. Adding a field and adding an enum value are **two distinct kinds of change**.

### 5.2. Request and Response Contracts Must Stay Independent

- **Request:** test required fields, defaults, absent/null/empty behaviors, unknown properties, and length bounds.
- **Response:** test HTTP codes, JSON shapes, data types, fields/paths, and behavior when the new server returns extra info.
- **Errors:** error codes and `ProblemDetail`/envelope structures are also versioned data. Adding a `violations` field is often acceptable; changing `code` or HTTP status semantics can be a breaking change.
- **Headers:** `Idempotency-Key`, `ETag`, `Location`, pagination tokens, and media types are also contracts. Making a header mandatory on the server when old clients do not send it is a breaking change for old requests.

**Do not confuse a tolerant reader with a permissive writer or lax input validation.** For public Internet requests, accepting arbitrary unknown properties can hide typos or expose mass assignment when binding to entities. You can keep strict inputs and explicit endpoint versions while keeping response/event consumers more tolerant. Whichever policy is chosen must be published and tested.

## 6. Changes That Are Usually Safe vs. Changes That Easily Break Contracts

| Change | Backward: C2 Reads P1? | Forward: C1 Reads P2? | Considerations |
| --- | --- | --- | --- |
| Add **optional** V2 field with fallback in new reader | Usually yes | If old reader ignores unknown | Are there strict consumers? |
| Add **required** field without default | Usually **no** | Depends on old reader | Historical data lacks the field |
| Remove V1 field | Depends on new reader | Usually no if old reader needs it | Semantic contract and validation |
| Rename field without alias | Usually no | Usually no | Renaming is effectively remove + add |
| Change `int` to `string` | Not guaranteed | Not guaranteed | JSON coercion is not a promise |
| Change unit from dollars to cents or vice versa | Parser may still pass | Parser may still pass | **Semantic breaking change** |
| Add enum value | Depends on new reader | C1 may fail | Unknown enum policy |
| Add new HTTP error code | Depends on client | Depends on client | Client retry/fallback behavior |
| Turn optional into required | P1 lacking field may be rejected by C2 | P2 still supplies field | Backward risk |
| Change `null` to "omitted field" | Depends on binding | Depends on binding | Null/missing/default semantics |
| Add nullable DB column | Usually smooth | Usually smooth | Old INSERTs, query mapping, ORM behavior |
| Drop/rename DB column while old app runs | High risk | High risk | Old SQL/ORM may break |

This table is a **heuristic**, not a guarantee independent of schema format or consumer code. Protobuf, Avro, Jackson, and JSON Schema follow different rules; verify with actual contracts and tools.

## 7. JUnit: Testing Old and New Data with Jackson

This is an accessible component-level test before Kafka integration: treat V1 and V2 JSON samples as **golden fixtures**, then deserialize them with readers representing both generations. Code uses Java records, Jackson, JUnit Jupiter, and AssertJ.

### 7.1. Contract Samples and Reader DTOs

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderEventCompatibilityTest {

    // Two payloads saved/locked as contract fixtures.
    private static final String EVENT_V1 = """
        {
          "eventId":"evt-v1",
          "orderId":"ord-1",
          "totalMinor":250000
        }
        """;

    private static final String EVENT_V2 = """
        {
          "eventId":"evt-v2",
          "orderId":"ord-2",
          "totalMinor":250000,
          "correlationId":"req-2"
        }
        """;

    // Snapshot DTO representing consumer V1.
    record OrderCreatedV1(
        String eventId, String orderId, Long totalMinor
    ) {}

    // Contract that consumer V2 must support.
    record OrderCreatedV2(
        String eventId,
        String orderId,
        Long totalMinor,
        String correlationId
    ) {}

    // Tolerance intentionally configured for event consumers.
    private final ObjectMapper oldConsumer =
        new ObjectMapper()
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false
            );

    private final ObjectMapper newConsumer =
        new ObjectMapper()
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false
            );

    @Test
    void backward_newReaderAcceptsOldWriterPayload()
            throws Exception {
        var event = newConsumer.readValue(
            EVENT_V1, OrderCreatedV2.class
        );

        assertThat(event.eventId()).isEqualTo("evt-v1");
        assertThat(event.orderId()).isEqualTo("ord-1");
        assertThat(event.totalMinor()).isEqualTo(250000L);
        assertThat(event.correlationId()).isNull();
        // Consumer V2 must have a fallback policy when metadata is missing.
    }

    @Test
    void forward_oldReaderAcceptsNewWriterPayload()
            throws Exception {
        var event = oldConsumer.readValue(
            EVENT_V2, OrderCreatedV1.class
        );

        assertThat(event.eventId()).isEqualTo("evt-v2");
        assertThat(event.orderId()).isEqualTo("ord-2");
        assertThat(event.totalMinor()).isEqualTo(250000L);
        // correlationId is absent in V1, yet event is still processed.
    }

    @Test
    void missingBusinessFieldMustNotSilentlyBecomeZero()
            throws Exception {
        var invalid = newConsumer.readValue(
            """
            {"eventId":"evt-x","orderId":"ord-x"}
            """,
            OrderCreatedV2.class
        );

        // Jackson record binding does not replace domain validation.
        assertThat(invalid.totalMinor()).isNull();
    }
}
~~~

**Mandatory caveats to state clearly:**

1. Both records are **representative reader models**, not proof that real V1/V2 service binaries ran.
2. Ignoring unknown properties is a **deliberate configuration of this event consumer**. Never assume every `ObjectMapper` or API client enables the same rule; Spring Boot and Jackson versions/settings can differ.
3. `Long` is used instead of `long` so a missing field surfaces clearly as `null`. With primitives, depending on binding, a missing field may become `0` and create a semantic bug.
4. The third test intentionally checks only what happens during deserialization; production consumers must **validate invariants** (e.g., `totalMinor != null`, valid range, and clear currency) before causing side effects.
5. For real compatibility tests, retain golden fixtures produced by the **real P1/P2 serializers**, and additionally run tests with the matching consumer binaries/adapters. Do not author brand-new sample JSON yourself and claim old versions are verified.

### 7.2. A Strict Consumer Test Showing Forward Compatibility Failure

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

ObjectMapper strictOldReader = new ObjectMapper()
    .configure(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
    );

assertThatThrownBy(() ->
    strictOldReader.readValue(EVENT_V2, OrderCreatedV1.class)
).isInstanceOf(
    com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException.class
);
~~~

This snippet sits inside a test method or harness with access to `EVENT_V2` and `OrderCreatedV1`. It demonstrates that merely adding one V2 field **can break** C1 if the old reader enforces a strict policy.

### 7.3. Why Deserialization Alone Is Not Enough

A consumer may parse V2 and then **discard the entire record due to validation/business rules**. Contract tests must go further and check:

- Is the event accepted or routed to DLQ?
- How is `eventId` used to prevent duplicate processing?
- Does `totalMinor` retain the same meaning and currency?
- Is data lacking metadata handled cleanly, or does it throw `NullPointerException`?
- Are database outputs, HTTP requests, or downstream messages right?

At the integration test level, keep the real consumer handler and use PostgreSQL/Kafka Testcontainers plus HTTP stubs to verify side effects rather than just verifying a single Mockito invocation.

## 8. Avro, Protobuf, and Schema Registry Have Their Own Rules

Although "backward/forward" share the same names, each format has distinct schema evolution rules.

### 8.1. Avro Writer Schema and Reader Schema

Avro reads data via **schema resolution between writer and reader**. When an old producer writes with an old writer schema and a new consumer uses a new reader schema:

- A field added in the **new reader schema** needs a **valid default** if the old writer omits it, or must be handled as permitted by the format/schema.
- Fields present in the writer that the reader does not need can be skipped during resolution.
- Renames, type promotions, unions, and enums follow specific rules; do not guess from JSON parser intuition.

Example V2 adding `correlationId` with a default:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.contract",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "totalMinor", "type": "long"},
    {
      "name": "correlationId",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

This is an **illustrative V2 schema**, assuming V1 had the first three fields. When reading V1 data, reader V2 can fall back to default `null` for the unwritten field. Still, compatibility checks must run against the **actual writer/reader schemas** and registry policy rather than merely grepping for `"default": null`.

### 8.2. Protobuf: Field Number Stability Is Key

Protobuf identifies fields on the wire by **field number**. Example:

~~~proto
syntax = "proto3";

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_minor = 3;
  string correlation_id = 4; // new field in V2
}
~~~

Points to remember:

- Adding a field with a **new field number** is generally friendly to binary wire compatibility because old readers can skip unknown fields.
- **Never reuse** the field number of a deleted field. Mark removed numbers/names `reserved` when evolving Protobuf schemas.
- Changing field numbers, meanings, or types incompatibly can corrupt decoded data.
- Default values in proto3 carry nuances around *field presence*; do not assume "field absent" and "field = 0" are distinguishable across all declarations.
- Unknown enum values and Protobuf JSON mappings need separate tests, because binary wire compatibility **does not guarantee** identical JSON representation/behavior.

### 8.3. Schema Registry Does Not Replace Integration Tests

A registry can be configured for `BACKWARD`, `FORWARD`, `FULL`, or `_TRANSITIVE` variants depending on product and policy. In principle:

| Common Mode | Relationship the Checker Enforces |
| --- | --- |
| BACKWARD | New reader compatible with old writer data |
| FORWARD | Old reader compatible with new writer data |
| FULL | Both backward and forward |
| BACKWARD_TRANSITIVE | New reader compatible with all older schemas in scope |
| FORWARD_TRANSITIVE | Old readers compatible with new writer in scope |
| FULL_TRANSITIVE | Bidirectional across the entire supported history |

**Never infer** that "Registry FULL ⇒ every business consumer works properly". A registry cannot tell if currency units changed, request keys remain unique, a consumer throws on a new status, or an HTTP response still satisfies a mobile app contract. Schema checks are **one layer**; contract integration tests are the next.

## 9. Kafka: Rolling Deploys, Replay, and Side Effects

An event change must be evaluated at least at three points in time:

1. **Before rollout:** P1 and C1 are running; the broker holds V1 records.
2. **During rollout:** C1 may still exist alongside C2; P2 may already be publishing V2 records.
3. **After rollout or during replay:** C2 may re-read V1 records from topics, DLQs, object storage, or historical outboxes.

~~~mermaid
sequenceDiagram
    participant P1 as Producer V1
    participant P2 as Producer V2
    participant K as Kafka topic
    participant C1 as Consumer V1
    participant C2 as Consumer V2
    P1->>K: OrderCreated V1
    K-->>C1: V1 baseline
    K-->>C2: V1 (backward check)
    Note over C1,C2: Rolling deployment: two consumer versions may coexist
    P2->>K: OrderCreated V2
    K-->>C1: V2 (forward check)
    K-->>C2: V2 baseline
~~~

In Kafka, do not merely start a new consumer at the latest offset and claim historical compatibility. If replay compatibility is a goal, actively produce/read V1 records and verify post-consume behavior.

### 9.1. What Must Contracts Cover?

| Boundary | What to Check |
| --- | --- |
| Producer → serializer | Schema ID/version, key, topic, encoding, headers |
| Broker → consumer | Deserialize V1/V2, unknown fields/enum policies |
| Consumer → DB | Proper upsert/insert, no wrong monetary types or statuses |
| Consumer → external HTTP API | Headers, JSON body, retries, and error codes match |
| Error path | DLQ/parking lot has traceable data, no infinite loops |
| Replay/duplicate | `eventId` idempotency, no duplicate side effects |
| Correlation | New optional `correlationId` does not break old-record handling |

With Testcontainers, a real Kafka broker catches serialization, topic/offset/consumer-group, or message-header errors. Use dedicated `eventId` and consumer groups per test so tests do not read another case's messages. When verifying real P1 payloads, store fixtures as **bytes produced by the P1 serializer** or run the P1 binary/adapter in compatibility tests.

### 9.2. Never Change Old Event Semantics for the Convenience of a New Model

If event V1 meant "OrderCreated once the transaction committed", never silently turn V2 into "OrderCreated when the request was first accepted" while keeping the same name and fields: old consumers might send emails or issue invoices for uncommitted orders.

When semantic contracts change significantly, consider:

- A new event type, e.g., `OrderAccepted` distinct from `OrderCreated`.
- A new topic/subject or explicit version with conversion contracts and adapters.
- A dual-publish/dual-consume window with clear deduplication.
- Verifying idempotency, ordering, and cutover before retiring the old version.

## 10. PostgreSQL: Expand–Migrate–Contract for Shared Schemas

The database is a **data contract** between application versions and storage. Rolling deployments can run application V1 and V2 concurrently against the same PostgreSQL schema. A migration breaking columns still used by V1 causes failures even if V2 passes all its own tests.

### 10.1. Three Safe Phases

**Expand:** extend the schema in a way that keeps application V1 working—for example, adding a nullable column, index, table, or new structure alongside the old column.

**Migrate:** deploy V2 supporting both old and new formats; backfill historical data; if needed, dual-write and reconcile during the transition.

**Contract:** drop old columns/code paths only after confirming zero remaining V1 app instances, batch jobs, triggers, reports, or consumers depend on them and backfill is complete.

~~~mermaid
flowchart LR
    A["Schema V1 + App V1"] --> B["Expand: add compatible column/feature"]
    B --> C["App V1 and V2 coexist"]
    C --> D["Migrate/backfill + verify data"]
    D --> E["Disable old read/write paths after cutover"]
    E --> F["Contract: remove old schema"]
~~~

Initial example:

~~~sql
CREATE TABLE orders (
    id VARCHAR(36) PRIMARY KEY,
    total_minor BIGINT NOT NULL
);
~~~

V2 wants to add correlation ID:

~~~sql
-- Expand phase: V1 can still INSERT the two old columns.
ALTER TABLE orders
ADD COLUMN correlation_id VARCHAR(64);
~~~

While V1 and V2 run together, the new column is **nullable** because V1 code does not know to populate it. Avoid adding immediately:

~~~sql
-- Caution: can break V1 app INSERTs and historical data.
ALTER TABLE orders
ADD COLUMN correlation_id VARCHAR(64) NOT NULL;
~~~

If correlation ID must eventually be required, determine valid values for legacy rows, backfill, verify data, ensure all live writers supply a value, and only then apply the constraint—while still considering historical read/replay use cases.

### 10.2. Renaming a Column Is Harder

Suppose renaming `customer_id` to `buyer_id`. A direct rename breaks V1's SQL. Safer strategy:

1. Expand: add `buyer_id` alongside `customer_id`.
2. V2 reads compatibly from old data and writes both columns during a transition period if needed.
3. Backfill `buyer_id` from `customer_id` in batches, monitoring consistency and performance.
4. Deploy all new readers/writers; monitor any un-upgraded workloads.
5. Contract: remove old code paths and drop `customer_id` in a separate migration.

**Watch out for dual-write:** V1 code may still write only `customer_id`, so V2 must continue falling back when reading rows written by V1. If V2 writes both and V1 updates an old value, divergence can arise; establish a clear source of truth, trigger, or sync strategy.

### 10.3. Structural Compatibility Is Not Enough: Transactions and Constraints

A column-adding migration can pass basic SQL tests yet still fail when:

- A V1 ORM uses native `SELECT *` with positional mapping.
- A trigger changes side effects or a new default alters the meaning of V1 writes.
- A new check constraint blocks legacy INSERTs.
- V2 reads incorrectly when the new column is null.
- Backfilling alongside live traffic causes locks, timeouts, or races.
- Outbox events written in the same transaction emit schema V2 that consumer C1 cannot read.

Therefore, tests need both **feasible DDL/DML** and application/transaction/message behavior checks.

## 11. PostgreSQL Testcontainers: A Contract Test for the Expand Phase

The example below runs real PostgreSQL via Testcontainers and executes both V1- and V2-assumed SQL statements after migration. It illustrates verifying a **rolling-deployable database contract**, yet **does not replace** running real V1/V2 application binaries.

Required dependencies: JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL, and JUnit Jupiter integration; a Docker/container runtime must be ready.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrdersSchemaCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void expandedSchemaSupportsOldAndNewSql() throws Exception {
        try (var connection = DriverManager.getConnection(
                pg.getJdbcUrl(),
                pg.getUsername(),
                pg.getPassword());
             Statement sql = connection.createStatement()) {

            // Initial V1 schema and writer.
            sql.execute("""
                CREATE TABLE orders (
                    id VARCHAR(36) PRIMARY KEY,
                    total_minor BIGINT NOT NULL
                )
                """);
            sql.execute("""
                INSERT INTO orders(id, total_minor)
                VALUES ('ord-v1', 1000)
                """);

            // Expand schema in a way V1 survives.
            sql.execute("""
                ALTER TABLE orders
                ADD COLUMN correlation_id VARCHAR(64)
                """);

            // V1 writer still inserts after migration.
            sql.execute("""
                INSERT INTO orders(id, total_minor)
                VALUES ('ord-old', 2000)
                """);

            // V2 writer uses new field.
            sql.execute("""
                INSERT INTO orders(
                    id, total_minor, correlation_id
                )
                VALUES ('ord-new', 3000, 'req-new')
                """);

            // V1 reader still SELECTs the two old columns.
            try (ResultSet rows = sql.executeQuery("""
                SELECT id, total_minor
                FROM orders
                ORDER BY id
                """)) {
                int count = 0;
                while (rows.next()) {
                    assertThat(rows.getLong("total_minor"))
                        .isPositive();
                    count++;
                }
                assertThat(count).isEqualTo(3);
            }

            // V2 reader must handle rows created by V1 writer:
            // correlation_id absent, represented as SQL NULL.
            try (ResultSet row = sql.executeQuery("""
                SELECT correlation_id
                FROM orders
                WHERE id = 'ord-old'
                """)) {
                assertThat(row.next()).isTrue();
                assertThat(row.getString("correlation_id")).isNull();
            }

            // V2 reader gets new value when V2 writer supplies it.
            try (ResultSet row = sql.executeQuery("""
                SELECT correlation_id
                FROM orders
                WHERE id = 'ord-new'
                """)) {
                assertThat(row.next()).isTrue();
                assertThat(row.getString("correlation_id"))
                    .isEqualTo("req-new");
            }
        }
    }
}
~~~

### What the Test Proved

- Expanded DDL executes on real PostgreSQL.
- V1-style `INSERT` continues working after adding the nullable column.
- V2-style `INSERT` writes the correlation ID.
- V1 queries still retrieve old fields; V2 queries see `null` from V1 writes.
- Test data is isolated inside a class-scoped Testcontainers container.

### What the Test **Did Not** Prove

- Hibernate/JPA or R2DBC mappings of real V1/V2 application binaries.
- Whether multi-table `orders + outbox` transactions commit/roll back properly.
- Whether V1 code using `SELECT *`, ORM schema validation, or custom native SQL still runs.
- Whether the project's Flyway/Liquibase migrations execute in order.
- Whether migration locks/concurrency/backfills are safe under large data volumes.
- Old Kafka consumers reading V2 events.

For broader integration scope, create fixtures under schema V1, run real versioned Flyway/Liquibase migrations in PostgreSQL Testcontainers, and exercise real V1/V2 applications or persistence adapters for reads/writes. Retain **historical sample data**, rather than creating a fresh DB directly from schema V2.

## 12. Spring Boot and Spring TestContext in Compatibility Tests

A Spring Boot integration test can use `@SpringBootTest` and `@DynamicPropertySource` to inject the dynamic PostgreSQL Testcontainers JDBC URL:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderApiCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // Real test needs:
    // - V1 migrations/fixtures loaded in proper scope;
    // - TestRestTemplate/WebTestClient sending V1/V2 requests;
    // - post-commit assertions on response, DB, and outbox;
    // - cleanup by ID or dedicated test DB.
}
~~~

This is an **integration skeleton**, not a standalone runnable test class: it needs imports, the Spring Boot application, schemas/migrations, and appropriate test methods. With `RANDOM_PORT`, HTTP requests run on a separate server thread/transaction; `@Transactional` on a JUnit method **does not roll back** server-committed data. Clean up by request key or fresh resources for isolation.

In real classes, test:

1. **V1 client-version** request bodies are still accepted by the new controller/service.
2. V2 responses are decodable by **V1 client adapters**, not just asserting HTTP `200`.
3. A row created prior to migration is still read cleanly by the V2 repository.
4. V1 writers (if old pods remain) can still write through the expanded schema.
5. A failed operation rolls back both `orders` and `outbox_events` in a real transaction.
6. Committed outbox payloads conform to the Kafka contract old/new consumers must support.

Never use a cached Spring context to silently alter schemas or endpoints across test classes. Container lifecycles must align with Spring TestContext caching; if a cached context outlives a stopped class-scoped container, subsequent classes may retain stale datasource URLs. Consider `@DirtiesContext(AFTER_CLASS)` or a shared suite container with a matching lifecycle.

## 13. Testing Compatibility Across HTTP, Kafka, DB, and External Dependencies

A single real-world change can span multiple contracts. For example, adding `correlationId` across HTTP requests, order rows, and Kafka events:

~~~mermaid
flowchart TD
    A["Client V1 or V2"] --> B["Spring MVC API"]
    B --> C["OrderService + PostgreSQL"]
    C --> D["Outbox event writer"]
    D --> E["Kafka topic"]
    E --> F["Consumer V1 / Consumer V2"]
    F --> G["External HTTP API / data store"]
    H["Golden fixtures V1/V2"] --> I["Contract test matrix"]
    I -. "HTTP response/request" .-> B
    I -. "Schema and transaction" .-> C
    I -. "Event decode/replay" .-> F
    I -. "Side effect" .-> G
~~~

| Boundary | Minimal Test | Real-Interaction Test When Needed |
| --- | --- | --- |
| HTTP request | V2 controller accepts V1 request; check defaults/nulls | `MockMvc` or real HTTP client over `RANDOM_PORT` |
| HTTP response | V1 client parses V2 response with new field | Consumer-driven contract/client adapter test |
| PostgreSQL | V1 SQL survives expand; V2 reads V1 rows | Testcontainers + real migrations + repository |
| Service transaction | Optional field does not alter invariants | Real Spring beans, post-HTTP commit/rollback |
| Outbox | Event writes right payload/version | Real DB, read committed outbox |
| Kafka | C1 reads V2 and C2 reads V1 | Kafka Testcontainers with real serializers/consumers |
| HTTP outbound | New adapter still serves old partner contract | HTTP stub/WireMock checking body, headers, status |
| Historical data | Pre-rollout persisted events/rows still readable | Snapshots/golden fixtures and controlled replay |

**Important:** a single test suite does not need to boot every service. Split by boundary, yet keep at least a few end-to-end/contract integration tests covering critical business paths so cross-layer interactions do not go unverified.

## 14. Organizing Golden Fixtures and Version Matrices in CI

### 14.1. Sample Data Must Represent Real Versions

A golden fixture should contain:

- Real payloads or bytes produced by the corresponding producer version.
- Event/API/subject name, schema version, encoding, and required headers.
- **Happy path**, missing optional fields, unknown enums, defaults, nulls, and error paths.
- Independently determined expected business outcomes, not copied from actual output.
- Provenance/version metadata, never sensitive production data.

If fixtures are JSON text, readable formatting works; if Protobuf/Avro binary, store matching bytes/schemas and avoid converting to JSON and overlooking wire-format issues. Never use real user data, secrets, or unsanitized production records.

### 14.2. Contract Matrix to Run

~~~text
contract/
  events/
    order-created/
      v1.json    # Golden payload from producer V1
      v2.json    # Golden payload from producer V2
  http/
    orders/
      request-v1.json
      response-v1.json
      response-v2.json
~~~

This directory tree is purely a **logical design pattern**, not a requirement to create files outside the two assigned in this task.

A pipeline should include steps to:

1. Validate schemas/protocols when PRs alter contracts.
2. Run V2 readers against P1 fixtures (**backward**).
3. Run V1 readers against P2 fixtures (**forward**) if V1 consumers still require support.
4. Run V2 producers/serializers generating real payloads and compare schemas/behavior.
5. Run integration tests with PostgreSQL/Kafka Testcontainers on critical flows.
6. Verify side effects and idempotency, not just parsing.
7. Record matrix outcomes and version blockers before rollout.

### 14.3. Beware Tests That Only Keep Old DTOs Inside New Source Code

A Java record `OrderCreatedV1` hand-written inside the new test suite may **fail to reflect** the serializer/parser/validation of the real deployed C1 binary. For higher confidence:

- Run the C1 consumer artifact in the compatibility pipeline when feasible, or use consumer-driven contracts captured from V1.
- Retain contract test fixtures produced and approved by P1/C1.
- Set explicit version support windows (e.g., N and N−1); never let nonexistent legacy clients block changes indefinitely.
- For systems with long replay windows, extend scope to all event schemas still residing in topics/archives.

## 15. Safe Rollouts: More Than Picking Who Deploys First

If V2 is **only backward-compatible**—C2 reads P1, yet C1 cannot read P2—the safe path is usually **upgrading all required consumers to C2 first**, then rolling out P2. Still, account for unmanaged consumers, batch jobs, or partner clients.

If V2 is **forward-compatible**, C1 can read P2, making producer-first rollouts easier, yet old data must still be handled when C2 reads history.

When both directions are supported, flexibility increases, though business semantics still need verification.

| Deployment State | What Can Happen | What Must Be Proven |
| --- | --- | --- |
| Fully old | P1 + C1 | Regression tests |
| New consumer first | P1 + C1/C2 | **Backward**, C2 handles historical events |
| New producer first | P1/P2 + C1 | **Forward**, C1 handles V2 |
| Mixed rolling | P1/P2 + C1/C2 | Full compatibility during coexistence window |
| Post-upgrade | P2 + C2 | V2 behavior accurate |
| Replay/DLQ from past | P1 data + C2 | Backward across retention/history |
| App rollback after migration | App V1 + expanded schema | Schema still supports V1 |

**An executed migration cannot always be rolled back** simply by redeploying the old binary. Once a column is dropped, data does not return on its own. Keep the expand phase independent and V1-compatible; schedule drop/contract steps safely after cutover.

### Criteria for Exiting the Migrate Phase

- Zero measurable traffic, consumers, or scheduled jobs using old fields within scope.
- Data backfill is complete and reconciled for counts/constraints.
- V2 handles legacy rows/events still within retention.
- Consumer C1 is outside the required support window before making forward-breaking changes.
- Plans exist for DLQ/replay and archived legacy data.
- CI passes compatibility and regression tests; production monitoring reports no spikes in deserialization/errors.
- Realistic rollback paths evaluated for both application and schema.

## 16. Schema Evolution and Security/Data Validation

Compatibility does not mean "accept anything to avoid errors":

### 16.1. Unknown Input Fields

If a server ignores all unknown request fields, a client accidentally sending `disocuntCode` instead of `discountCode` gets HTTP `201` without applying the discount. In public APIs, strict schema validation or explicit versioning may be the right choice. For Kafka consumers, ignoring unknown fields is often helpful because producers/consumers upgrade asynchronously. Policies must distinguish **trusted internal events** from **untrusted external inputs**.

### 16.2. Missing, Null, Empty, and Default

These four states are not always equivalent:

| State | Example | Question to Answer |
| --- | --- | --- |
| Missing | No `correlationId` key | What fallback does the new reader use? |
| Explicit null | `"correlationId": null` | Permitted or validation error? |
| Empty | `"correlationId": ""` | Treated as missing? |
| Default | `"correlationId": "unknown"` | Does it skew analytics or collide IDs? |

A parser-convenient default can break business invariants. For example, defaulting `totalMinor=0` when missing makes a consumer post wrong transactions; fail validation and route the record to an intentional error path instead.

### 16.3. Unknown Enums and Safe Handling

When `OrderStatus` gains a new value, not every old consumer has a valid interpretation for it. An `UNKNOWN` value may preserve deserialization, yet the consumer must decide: display generic info, skip the event, retry/DLQ, or block side effects. **Never** coerce `UNKNOWN` into `PAID` or `DELIVERED`.

### 16.4. Do Not Leak Sensitive Data When Adding Fields

A new field may contain PII, tokens, or sensitive data. Schema compatibility does not govern access control. Evaluate:

- Should the new field be serialized into events broadcast to all consumers?
- Do old services log full raw payloads?
- Do data retention and deletion rights change?
- Can tracing headers be spoofed to pollute logs?
- Does a new HTTP request field open mass assignment onto an entity?

These requirements require security tests and separate reviews alongside compatibility tests.

## 17. Common Bugs and Diagnostics

| Symptom | Root Mistake | Fix |
| --- | --- | --- |
| C2 fails replaying V1 records | New field treated as required | Add proper default/fallback; test P1 → C2 |
| C1 fails receiving V2 events | Unknown fields/enums rejected | Test P2 → C1; choose tolerance or version event |
| JSON parses yet money is wrong | Unit/semantics changed while keeping type | Contract invariants and independent expected amounts |
| Old mobile app breaks when server adds field | Strict response consumer | Test V1 client adapter against V2 response |
| New server rejects old client requests | New field made required | Make optional/default or version API |
| Deploying migration early breaks V1 SQL | Column renamed/dropped too soon | Expand first, migrate, contract later |
| Old `INSERT` fails | New `NOT NULL` column without suitable default | Keep nullable during coexistence |
| New consumer skips historical events | Tests only consume from latest offset | Golden V1 events + replay tests |
| Registry reports FULL yet business fails | Only checked structural rules | Integration tests verifying side effects |
| Hand-built V1 DTO in test diverges from old binary | Simulation lacks real config | Artifacts/contract fixtures from real versions |
| Order-dependent test outcomes | Shared DB/topic, missing cleanup | Dedicated request/event IDs and Testcontainers |
| SQL passes yet JPA app fails | ORM mapping/native query differs from assumptions | Run real repository/app artifacts |
| App rollback fails after DB migration | Schema already contracted/dropped | Keep expand compatible long enough |
| Asserting only HTTP 200 | Skipped DB/Kafka outputs | Test invariants and forbidden side effects |

## 18. Exercise: Evaluating OrderCreated V3 Changes

A team proposes changing `OrderCreated` from V2 to V3:

- Add optional `couponCode`.
- Change `totalMinor` to a decimal string `totalAmount`, removing the old field.
- Add status `PARTIALLY_FULFILLED`.
- Add column `orders.coupon_code` and make it `NOT NULL` immediately.
- Deploy Producer V3 ahead of old consumers.
- V1/V2 events still sit in Kafka; ops may replay a year of data.

**Tasks:**

1. For each change, classify backward/forward and semantic compatibility risks.
2. Propose a rolling-deployable V3 contract that prevents C1/C2 from misreading.
3. Choose producer/consumer rollout order; explain when producer-first is acceptable.
4. Propose a PostgreSQL migration using `expand → migrate → contract`.
5. Design at least four tests: JSON schema, old consumer reading new event, new consumer reading old event, and DB SQL/version coexistence.
6. Add real Kafka broker tests for replay/idempotency and HTTP adapters if consumers call external dependencies.
7. State criteria allowing removal of `totalMinor` and enforcement of new constraints on `coupon_code`.

### Suggested Solutions

| Change | Assessment | Handling |
| --- | --- | --- |
| Add optional `couponCode` | Potentially compatible if old consumers are tolerant | Test both P2→C1 and P1→C2; check nulls/defaults |
| Remove `totalMinor`, replace with string | **Breaking** for consumers needing old field | Keep old field temporarily or use explicit new event type/version |
| Add enum value | C1 may fail to handle | Unknown-value policy or separate event/contract version |
| Immediate `coupon_code NOT NULL` | Breaks V1/V2 writers omitting column | Add nullable first; backfill and verify new writers before constraining |
| Producer V3 before consumers | Dangerous without forward compatibility | Upgrade consumers first, or keep P3 output compatible during transition |
| Replay V1/V2 | C3 must stay backward-compatible with history | Golden fixtures, Kafka replay, and invariant tests |

Before deleting `totalMinor`, confirm every dependent consumer has stopped using it or migrated to the new contract; historical data and replay pipelines still need adapters. For `coupon_code`, "no coupon" is a valid business state in many systems, so `NOT NULL` might **never** belong if the domain permits couponless orders.

## 19. Pre-Release Checklist for New Contracts

- [ ] Producer, consumer, and supported version range explicitly documented.
- [ ] Backward tests actually verify **C2 reading P1 data**.
- [ ] Forward tests actually verify **C1 reading P2 data**.
- [ ] Historical data, DLQs, and replay considered per retention policy.
- [ ] JSON parse success never equated with business correctness.
- [ ] Additive fields have verified optional/default behavior.
- [ ] Missing/null/empty/default and unknown enum behaviors evaluated.
- [ ] Unit, meaning, or idempotency of old fields never altered without versioning the contract.
- [ ] HTTP requests and responses evaluated separately per producer/consumer direction.
- [ ] Kafka tests cover serializer, schema version, topic, headers, and consumer behavior.
- [ ] PostgreSQL migrations support two application versions running concurrently.
- [ ] Expand/backfill/contract split into verifiable steps with cutover criteria.
- [ ] Test data clearly versioned, sourced from old artifacts/serializers when possible.
- [ ] JUnit contract tests run both directions, not just hypothetical DTOs lacking config.
- [ ] Spring TestContext/Testcontainers used at right boundaries to test real DB/API/messages.
- [ ] Assertions verify side effects, rollbacks, deduplication, and output data.
- [ ] Fixtures, topics, consumer groups, and request keys isolated in CI.
- [ ] Compatibility failures caught before rollout, not post-prod deploy.
- [ ] Security/validation never weakened nor sensitive fields exposed merely for reader tolerance.
- [ ] Application rollback plans and schema/database rollback limits documented.

**Conclusion:** **backward compatibility** means a new consumer reads old producer data; **forward compatibility** means an old consumer reads new producer data. In integrated systems, both must be verified against **real version pairs** and **business behavior**, not just field names. Using golden fixtures, JUnit contract tests, PostgreSQL/Kafka Testcontainers, and `expand–migrate–contract` rollouts catches API, event, or database changes before they break un-upgraded components or historical data in CI.
