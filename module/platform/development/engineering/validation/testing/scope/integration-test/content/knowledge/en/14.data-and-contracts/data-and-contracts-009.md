# Verifying Data Preserves Its Meaning Across Multiple Transformations

> **Chapter:** Data and Contracts  
> **Module Scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace data paths across HTTP JSON, DTOs, domain models, persistence entities, PostgreSQL, outboxes, events, and downstream consumers.
2. Distinguish **byte preservation**, **structural preservation**, and **business-meaning preservation**; determine when data is permitted to change representation.
3. Identify invariants that must be preserved: identities, currencies, precision, quantities, instants, statuses, optionality, and cross-field relationships.
4. Design integration tests that catch lost decimals, wrong rounding, time-zone shifts, conflating `null` with absent fields, shifted enum meanings, and dropped Unicode characters.
5. Verify mappings with JUnit, Spring TestContext, and PostgreSQL Testcontainers; inspect **committed** data and real outbox payloads rather than only comparing in-memory DTOs.
6. Separate pure mapping tests, database integration, API–DB integration, and messaging contracts; articulate clear CI versioning/schema evolution strategies.

## 2. A Value May Change Form, Never Meaning

Consider a request to order two items priced at **19.95 USD** each, total payable **39.90 USD**:

~~~json
{
  "requestKey": "it-order-73",
  "sku": "BOOK-73",
  "quantity": 2,
  "unitPrice": "19.95",
  "currency": "USD",
  "customerNote": "Giao sau 17 giờ"
}
~~~

The system may traverse multiple layers:

~~~mermaid
flowchart TD
    HTTP["HTTP JSON: unitPrice = '19.95', quantity = 2"] --> DTO[Request DTO + validation]
    DTO --> DM[Domain: Money + Quantity + RequestKey]
    DM --> ENT[Persistence mapping]
    ENT --> DB["PostgreSQL: NUMERIC(19,2), UUID, TIMESTAMPTZ"]
    DB --> OB[Transactional outbox: JSONB]
    OB --> MSG["Event JSON: totalMinorUnits = 3990, currency = USD"]
    MSG --> CON[Consumer deserialization + domain mapping]
    CON --> PAY[Payment domain: 39.90 USD]
~~~

At HTTP, `unitPrice` is a decimal string. In the domain, it is a `Money` object. In PostgreSQL, values may be stored as `NUMERIC(19,2)`. In the event, the total may be represented in **minor units**, i.e., **3,990 cents**. The consumer reconstructs a money object from that number.

The representations differ, yet **monetary amount, currency, and field role** must stay equivalent per contract:

~~~text
2 × 19.95 USD
    = 39.90 USD
    = 3990 minor units of USD
~~~

If the consumer interprets `3990` as **3,990 USD** instead of **3,990 cents**, the data kept the exact digits yet lost its meaning. That is severe *semantic drift*.

## 3. Three Levels of Data Preservation

| Level | Question to Check | Example |
|---|---|---|
| **Byte-level** | Are the encoded bytes identical? | Hashes/signatures, payloads requiring verbatim reproduction |
| **Structural** | Do fields, types, and structural relations correspond? | JSON field `quantity`, UUIDs, event schemas |
| **Semantic** | Do fields still represent the same business truth? | `"39.90"` USD ↔ `3990` cents |

Most business integration tests check **semantic equivalence**, yet byte-level requirements such as digital signatures or verbatim user inputs must not be overlooked.

### 3.1. Semantic Equivalence Is Not String Comparison

~~~text
"39.90" != "39.9"             (different strings)
BigDecimal("39.90") compareTo
BigDecimal("39.9") == 0       (same numeric magnitude)
USD 39.90 != EUR 39.90        (different currencies)
2026-02-23T10:00:00Z
    == 2026-02-23T17:00:00+07:00 (same Instant)
~~~

In Java, `BigDecimal.equals()` checks scale too, so `new BigDecimal("39.90").equals(new BigDecimal("39.9"))` returns `false`; `compareTo()` returns `0`. Still, **scale itself can carry meaning** in display or quantity contracts. Explicitly decide which fields need value equality and which need formatting equality.

### 3.2. Write Meaning-Based Oracles Before Picking Assertions

For example, the ordering contract specifies:

- `quantity` is item count, a positive integer.
- `unitPrice` is price per unit, exact decimal, no binary floating point.
- `currency` is a supported currency code.
- `total = unitPrice × quantity`, unaltered by serialization/deserialization.
- `requestKey` represents the same operation across API, DB, and events.
- `customerNote` preserves its exact content after save and readback.
- `occurredAt` represents the same **absolute instant**; offsets may change if the contract specifies only `Instant`.

These invariants form an **oracle** far stronger than asserting two JSON objects share field names.

## 4. Mapping Transformations and Where Information Easily Drops

| Boundary | Input Representation | Output Representation | Risk |
|---|---|---|---|
| JSON → DTO | `"19.95"`, `"USD"`, `2` | `String/BigDecimal`, currency enum, int | Parser uses `double`; missing fields default to 0 |
| DTO → domain | Price, currency, quantity | `Money`, `Quantity`, aggregate | Dropped currency, wrong unit multiplication, unclear defaults |
| Domain → entity | Money + order ID | `NUMERIC`, `UUID`, `TIMESTAMPTZ` | Rounding/scale loss, string truncation, time-zone shift |
| Entity → database → entity | SQL parameters/result sets | Reconstructed domain | Precision, nullability, DB enums, database defaults |
| Domain → outbox | Typed event | JSON/JSONB or Avro/Protobuf | Field names, version, serializer, enums |
| Outbox → broker | Payload + headers | Message with key, timestamp, metadata | Encoding, ordering, duplicate delivery |
| Broker → consumer | Message bytes | Consumer DTO/domain | Dropped fields, unknown versions, wrong currency/exponent |
| Consumer → downstream DB | Domain from event | Payment row/projection | Idempotency, bad mapping, unit drift |

Never assume every transformation is invertible. For example, summing line items is a many-to-one transformation; from **39.90 USD** you cannot uniquely deduce two items at **19.95 USD**. If consumers need line-item details, the event contract must include them or provide a reliable query mechanism.

## 5. Designing Explicit Contracts Through Data Types

### 5.1. Separate Money, Quantity, and Identity

Common mistake:

~~~java
record Order(String id, double price, int units, String moneyType) {}
~~~

`double` introduces representation errors, `moneyType` lacks rules, `units` omits scale/unit, and `id` hides identifier type. A clearer model:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

record OrderId(UUID value) {}
record ProductSku(String value) {}
record Quantity(int pieces) {}
record Money(BigDecimal amount, String currency) {}
~~~

Explicit domain types make clear that `Money.amount` uses **major currency units** while `event.totalMinorUnits` uses **minor units**. Still, types alone do not validate everything: constructors/services must reject negatives, unsupported currencies, invalid scales, and quantity limits.

### 5.2. Define Exact Conversion to Minor Units

Use exponents **strictly per contract**. In this example, `USD` has two decimal digits:

~~~java
import java.math.BigDecimal;

public final class MoneyUnits {
    private MoneyUnits() {}

    public static long usdToMinorUnits(BigDecimal dollars) {
        if (dollars == null || dollars.signum() < 0) {
            throw new IllegalArgumentException("Invalid USD amount");
        }
        return dollars.movePointRight(2).longValueExact();
    }

    public static BigDecimal usdFromMinorUnits(long cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative minor units");
        }
        return BigDecimal.valueOf(cents, 2);
    }
}
~~~

`longValueExact()` deliberately **rejects** amounts that cannot be represented in whole cents (e.g., `19.999`) or overflow `long`, never silently truncating fractions. When business logic genuinely rounds, publish the `RoundingMode` and **rounding stage** (unit price, line item, or invoice total) and test that exact rule.

Never assume a universal exponent across all currencies. Common currencies like JPY use exponent 0 while USD uses 2; ISO 4217 data and payment-provider policies can vary. When adding currencies, consult approved mapping tables and contracts rather than multiplying everything by `100`.

### 5.3. Preserve Calculation Order

With prices, discounts, and taxes, algebraically similar expressions can yield different results when rounded at multiple stages:

~~~text
round(unitPrice × quantity × taxRate)
versus
round(unitPrice × taxRate) × quantity
~~~

Contracts must specify **units**, **rounding policies**, **tax/discount application order**, and **smallest units**. Tests must go beyond round numbers like `10.00` and cover boundary values where rounding rules diverge.

## 6. Non-Monetary Cases Prone to Meaning Loss

### 6.1. Time: Instant, Offset, and Local Time

~~~json
{
  "occurredAt": "2026-02-23T10:00:00Z",
  "displayOffset": "+07:00"
}
~~~

`2026-02-23T10:00:00Z` and `2026-02-23T17:00:00+07:00` represent the **same Instant**, yet different strings. When the contract specifies **when an event occurred**, compare parsed `Instant`s; when it specifies a **local appointment time**, retain the time zone/zone ID or appropriate local info rather than `Instant` alone.

| Concept | Example | Meaning Scope |
|---|---|---|
| `Instant` | `2026-02-23T10:00:00Z` | A point on the UTC timeline |
| `OffsetDateTime` | `2026-02-23T17:00:00+07:00` | Date-time with offset; convertible to Instant |
| `LocalDateTime` | `2026-02-23T17:00:00` | Local time **without time zone**, insufficient to deduce a unique Instant |
| `LocalDate` | `2026-02-23` | Calendar date, not a timestamp |
| `ZoneId` | `Asia/Ho_Chi_Minh` | Time-zone rule set for interpreting local times |

PostgreSQL `TIMESTAMPTZ` stores an absolute instant (without preserving the original zone name). If a system must render "9:00 AM in city X" in the future, store the zone/local time per contract as well. Tests should include non-UTC offsets, microsecond/nanosecond precision, and DST edge cases **in DST-observing zones**.

### 6.2. Null, Missing, Blank, and Zero

These values are **not automatically synonymous**:

~~~json
{}
~~~

~~~json
{"discountPercent": null}
~~~

~~~json
{"discountPercent": 0}
~~~

~~~json
{"customerNote": ""}
~~~

In a PATCH contract, an **absent** field may mean "keep unchanged"; `null` may mean "clear", while `0` may mean "set to zero". In a POST contract, both missing and null may be rejected by validation. Binding into primitive `int` defaulting to `0` strips the app of its ability to distinguish "client omitted" from "client sent 0".

Tests should cover **missing / explicit null / empty string / zero / whitespace** independently. Do not compare already-bound objects while ignoring field-presence differences in JSON.

### 6.3. Enums, State Names, and Versioning

For example, the domain has `PENDING_PAYMENT`, while an older consumer only knows `PENDING`. If a mapper silently maps every unrecognized status to `COMPLETED`, an event may be treated as paid when payment never happened.

Contracts must specify:

- Valid values and what each means.
- Handling of unknown enums: error, dead-letter queue, or a controlled `UNKNOWN` state.
- Rules for adding new values without breaking old consumers.
- Deliberate status name mappers when layers use different vocabularies.

Tests must verify more than enum deserialization; assert the matching **consumer behavior**, e.g., `PENDING_PAYMENT` never triggers "paid" logic.

### 6.4. UUIDs, Natural Keys, and Correlation

A `UUID` can differ in uppercase/lowercase while representing the same value. If the contract treats it as an identifier, compare as `UUID`; if signatures/legacy systems require verbatim text, enforce canonical formatting per spec. Never confuse `eventId` (a single event emission) with `orderId` (aggregate) or `requestKey` (idempotency/correlation).

In events:

~~~json
{
  "eventId": "9fad8790-d9ae-4e96-b65e-892db4492539",
  "orderId": "94cbcc55-d2aa-4589-bf13-3f3e536d8b6b",
  "requestKey": "it-order-73"
}
~~~

All three are strings, yet **they are not interchangeable**. A consumer deduplicating by `orderId` may accidentally merge distinct events for the same order; deduplicating by `eventId` alongside business invariants is usually far clearer.

### 6.5. Unicode and User Strings

~~~text
"Giao sau 17 giờ"
"Giao sau 17 giờ "       (trailing space)
~~~

Vietnamese characters also have multiple Unicode representations (precomposed and decomposed). Policies depend on field type:

- **Free-form notes:** normally preserve input verbatim without stripping accents, trimming, or altering characters.
- **SKUs:** may enforce canonical form and case-insensitive matching per contract.
- **Display names:** may normalize to Unicode NFC if specified by the product, yet must be documented and tested.
- **Signatures/hashes:** require exact byte-level canonicalization.

Never assume "normalize all strings" preserves meaning. An inappropriate transformation can alter personal names or legally significant fields.

### 6.6. Physical Units and Ratios

`weight=1000` is meaningless without knowing grams vs. kilograms. Conversions like `1000 g ↔ 1 kg` must carry **units** and precision rules. Likewise, `0.05` means 5% or 0.05% depending on the contract. Such bugs pass serialization unit tests because the field remains a valid number.

## 7. Boundary-by-Boundary Testing Strategy

| Test Level | Goal | Appropriate Tools | Limitations |
|---|---|---|---|
| Mapping unit test | Money/DTO/event conversion functions | JUnit, AssertJ, Jackson | Does not prove SQL migrations or real broker |
| Property-based/boundary test | Boundary values through mappers | JUnit parameterized/property testing | Does not prove server responses |
| Repository integration | Numeric precision, UUID, time zones, SQL constraints | PostgreSQL Testcontainers, JDBC/JPA/R2DBC | Does not prove API JSON |
| API–DB integration | JSON → domain → committed PostgreSQL + outbox | Spring TestContext, MockMvc/WebTestClient, Testcontainers | Does not prove Kafka delivery |
| Publisher/contract test | Outbox JSON → serializer/broker/schema | Testcontainers broker or schema-contract tools | Does not prove downstream committed |
| Consumer integration | Message → consumer domain → downstream DB | Real broker, consumer, database probe | Does not prove full E2E alone |

Each layer needs a specific oracle. A test checking only `ObjectMapper.readValue(...)` is not proof that the controller accepts the JSON or the transaction committed. Conversely, a giant E2E test asserting only HTTP `201` can miss a consumer misinterpreting currency.

## 8. Unit and Property Tests for Conversion Rules

Before booting Spring contexts, lock down pure conversions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class MoneyUnitsTest {

    @ParameterizedTest
    @CsvSource({
        "0.00, 0",
        "0.01, 1",
        "19.95, 1995",
        "39.90, 3990",
        "1000000.00, 100000000"
    })
    void usdDecimalToMinorUnitsIsExact(String decimal, long cents) {
        BigDecimal amount = new BigDecimal(decimal);

        assertThat(MoneyUnits.usdToMinorUnits(amount))
            .isEqualTo(cents);
        assertThat(MoneyUnits.usdFromMinorUnits(cents))
            .isEqualByComparingTo(amount);
    }

    @Test
    void rejectsFractionOfOneCentInsteadOfTruncating() {
        assertThatThrownBy(() ->
            MoneyUnits.usdToMinorUnits(new BigDecimal("19.999")))
            .isInstanceOf(ArithmeticException.class);
    }

    @Test
    void rejectsNegativeValues() {
        assertThatThrownBy(() ->
            MoneyUnits.usdToMinorUnits(new BigDecimal("-0.01")))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Values `0.01` and `19.999` matter more than examples using only `100.00`. If an implementation uses `double` and casts to `long`, boundary tests catch truncation or precision drift.

### 8.1. Invariant Properties to Broaden Test Data

For all valid non-negative `long` `cents`:

~~~text
usdToMinorUnits(usdFromMinorUnits(cents)) == cents
~~~

And for all valid USD `amount`s with at most two fractional digits within range:

~~~text
usdFromMinorUnits(usdToMinorUnits(amount))
  numerically equal to amount
~~~

These are two useful **round-trip properties** for property-based testing. Still, pure tests alone do not prove the controller's JSON DTO, JDBC mapping, PostgreSQL `NUMERIC`, or event serializer actually use those functions.

### 8.2. Non-Invertible Transformations Need Independent Oracles

For example, `normalize(customerNote)` may trim or alter Unicode; `decode(encode(x)) == x` holds only if the encoding is designed to be **lossless**. Where policy permits canonicalization, compare against an explicitly defined canonicalization function rather than just verifying "it parses back".

For sum calculations:

~~~text
unitPrice × quantity → total
~~~

To check the reverse, preserve the original fields or provide another piece of evidence. Never write a mathematically nonexistent inverse test and accept guessed values.

## 9. Illustrative PostgreSQL Schema and Outbox Contract

An ordering system may define migrations:

~~~sql
create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0),
    unit_price numeric(19, 2) not null
        check (unit_price >= 0),
    total_amount numeric(19, 2) not null
        check (total_amount >= 0),
    currency varchar(3) not null,
    customer_note text,
    occurred_at timestamptz not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);

create index idx_outbox_events_order_id
    on outbox_events(order_id);
~~~

**Lesson assumption:** this represents a sample Spring Boot application requiring real implementation/migrations. Examples must not be mistaken for schemas already present in a repository for workers to read. Declaring `NUMERIC(19,2)` does not prove mappers/validation are right; the database may round when coercing scale per engine rules. If the contract requires **rejecting** three decimal places, validation must run **before SQL writes**.

### 9.1. Event Contract Version 1

Outbox payload may look like:

~~~json
{
  "eventVersion": 1,
  "eventId": "cf40e9c1-8017-4a07-ac80-10a3873a38f8",
  "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
  "requestKey": "it-order-73",
  "totalMinorUnits": 3990,
  "currency": "USD",
  "customerNote": "Giao sau 17 giờ",
  "occurredAt": "2026-02-23T10:00:00Z"
}
~~~

Here `eventVersion=1` is the **payload contract version**, distinct from optimistic-locking record versions and API URI versions. `eventId` is the business message identifier for deduplication; `orderId` points to the persisted order; `requestKey` enables tracing/idempotency.

**Invariants to prove post-transformation:**

~~~text
event.orderId == orders.id
event.requestKey == orders.request_key
event.totalMinorUnits
  == exactMinorUnits(orders.total_amount, orders.currency)
orders.total_amount == orders.unit_price * orders.quantity
event.currency == orders.currency
event.customerNote == orders.customer_note
event.occurredAt == orders.occurred_at (same Instant)
event.eventId == outbox_events.id
~~~

For `occurredAt`, if the schema stores microseconds while the domain holds nanoseconds, establish a **shared precision rule** before comparing strictly. For instance, contracts can require normalizing timestamps to microsecond precision before both DB persistence and event serialization. Never round arbitrarily inside tests to hide timing mismatches.

### 9.2. Why `JSONB` Rather Than Literal String Comparison?

PostgreSQL `JSONB` can reorder keys or change whitespace. Consequently, comparing `payload` strings against a fixed JSON literal is usually **a poor semantic assertion**. Parse JSON into a tree or typed DTO and compare meaningful fields.

Conversely, if payloads are digitally signed using canonical JSON bytes, byte-level fidelity is a separate contract; never rely on JSONB serialization to preserve verbatim bytes for signature verification.

## 10. JUnit + Spring TestContext + Testcontainers: Verifying the Full API → DB → Outbox Chain

### 10.1. Run Preconditions and Boundaries

Example assumes:

- Java 17+, Spring Boot 3.1+, JUnit Jupiter, AssertJ, Jackson, Spring MVC, and Spring JDBC.
- PostgreSQL running in Docker via Testcontainers; `spring-boot-testcontainers` and PostgreSQL JDBC driver declared properly.
- Migrations created `orders` and `outbox_events` per Section 9.
- Application exposes `POST /orders` accepting Section 2 inputs, validates `Money` accurately, and returns `201` with `orderId`.
- Service creates order and outbox inside **the same database transaction**, capturing timestamp once and reusing that exact value for both row and event.
- Asynchronous outbox publisher is disabled **via a real application configuration flag**, allowing the API–DB test to inspect outbox rows without racing against a worker.

This code **illustrates an application implementing the stated contract**. If an application component, migration, dependency, or configuration property does not exist yet, the snippet cannot run standalone; implement them properly before adding to the suite.

### 10.2. Initializing PostgreSQL Testcontainers via Service Connection

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresContractITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot 3.1+ can derive connection details from `PostgreSQLContainer<?>` when supported. Never hardcode `localhost:5432`: Testcontainers uses dynamic host ports. On older Spring Boot versions, use `@DynamicPropertySource` and manage container lifecycles per your Testcontainers/Spring Framework version.

### 10.3. Test Preserving Meaning Across Four Representations

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    // HYPOTHETICAL property; app must actually support disabling publisher.
    "orders.outbox.publisher.enabled=false"
})
@AutoConfigureMockMvc
@Import(PostgresContractITConfig.class)
class OrderMeaningPreservationIT {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    record StoredOrder(
        UUID id,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total,
        String currency,
        String note,
        Instant occurredAt
    ) {}

    @Test
    void preservesMeaningFromHttpToDatabaseToOutbox()
            throws Exception {
        // Given: concrete values with decimals and Vietnamese characters.
        String requestKey = "it-" + UUID.randomUUID();
        String note = "Giao sau 17 giờ";

        String request = """
            {
              "requestKey": "%s",
              "sku": "BOOK-73",
              "quantity": 2,
              "unitPrice": "19.95",
              "currency": "USD",
              "customerNote": "%s"
            }
            """.formatted(requestKey, note);

        try {
            // When: traverse JSON decoder, controller, service, and DB.
            var response = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andReturn();

            JsonNode body = json.readTree(
                response.getResponse().getContentAsString());
            UUID orderId = UUID.fromString(
                body.required("orderId").asText());

            // Then 1: query real PostgreSQL after request finishes.
            StoredOrder row = jdbc.queryForObject(
                "select id, quantity, unit_price, total_amount, " +
                "currency, customer_note, occurred_at " +
                "from orders where request_key = ?",
                (rs, index) -> new StoredOrder(
                    UUID.fromString(rs.getString("id")),
                    rs.getInt("quantity"),
                    rs.getBigDecimal("unit_price"),
                    rs.getBigDecimal("total_amount"),
                    rs.getString("currency"),
                    rs.getString("customer_note"),
                    rs.getObject(
                        "occurred_at", OffsetDateTime.class).toInstant()
                ),
                requestKey);

            assertThat(row.id()).isEqualTo(orderId);
            assertThat(row.quantity()).isEqualTo(2);
            assertThat(row.unitPrice())
                .isEqualByComparingTo("19.95");
            assertThat(row.total()).isEqualByComparingTo("39.90");
            assertThat(row.currency()).isEqualTo("USD");
            assertThat(row.note()).isEqualTo(note);

            // Then 2: committed outbox JSONB payload.
            String outboxText = jdbc.queryForObject(
                "select payload::text from outbox_events " +
                "where order_id = ?",
                String.class, orderId);
            String eventIdText = jdbc.queryForObject(
                "select id::text from outbox_events " +
                "where order_id = ?",
                String.class, orderId);

            JsonNode event = json.readTree(outboxText);
            assertThat(event.required("eventVersion").asInt())
                .isEqualTo(1);
            assertThat(UUID.fromString(
                event.required("eventId").asText()))
                .isEqualTo(UUID.fromString(eventIdText));
            assertThat(UUID.fromString(
                event.required("orderId").asText()))
                .isEqualTo(row.id());
            assertThat(event.required("requestKey").asText())
                .isEqualTo(requestKey);
            assertThat(event.required("currency").asText())
                .isEqualTo(row.currency());
            assertThat(event.required("customerNote").asText())
                .isEqualTo(row.note());

            JsonNode amountNode =
                event.required("totalMinorUnits");
            assertThat(amountNode.isIntegralNumber()).isTrue();
            assertThat(amountNode.longValue())
                .isEqualTo(3990L);
            assertThat(MoneyUnits.usdFromMinorUnits(
                amountNode.longValue()))
                .isEqualByComparingTo(row.total());

            Instant eventTime = OffsetDateTime.parse(
                event.required("occurredAt").asText()
            ).toInstant();
            assertThat(eventTime).isEqualTo(row.occurredAt());
        } finally {
            // Child before parent, strictly data owned by request key.
            jdbc.update(
                "delete from outbox_events where order_id in " +
                "(select id from orders where request_key = ?)",
                requestKey);
            jdbc.update(
                "delete from orders where request_key = ?",
                requestKey);
        }
    }
}
~~~

This test clarifies **four representations**:

1. HTTP uses decimal string `"19.95"` and UTF-8 note.
2. Spring service handles `BigDecimal`/domain logic by quantity.
3. PostgreSQL persists real `NUMERIC`, `UUID`, and `TIMESTAMPTZ`.
4. Outbox JSONB stores the total as `totalMinorUnits = 3990` with matching timestamp/identity semantics.

**Key verification:** the event is parsed as a JSON node, `totalMinorUnits` is checked as an integer and compared via exact conversion rather than comparing two JSON strings. `OffsetDateTime.parse(...).toInstant()` allows the event to use a different offset string while keeping the exact same absolute instant.

**On timestamp precision:** strict equality in the example requires the service to normalize timestamps to PostgreSQL's storable resolution and reuse that normalized value when creating the payload. If the app stores microseconds yet serializes unnormalized nanoseconds, establish a precision policy before adjusting the oracle; never accept arbitrary drift.

**On static fixtures:** request key is a unique UUID; test queries/cleanups scope by owner. SKU `BOOK-73` in the illustrative schema is just text without an inventory FK. If a real app has product/inventory tables, seed valid products and stock before the request, clean up in FK order, and avoid sharing SKUs in parallel runs.

**On transactions:** this test avoids `@Transactional` on the JUnit method because the goal is observing post-commit service state. With `MockMvc`, test and server may share a process/thread, so test-managed rollbacks can mask after-commit behavior. Pick proper transaction boundaries and query the DB **before cleanup**.

### 10.4. Why Check JSON Node Type Instead of `asLong()`?

If the serializer writes:

~~~json
{"totalMinorUnits": "3990"}
~~~

`JsonNode.asLong()` may coerce the string to a number and let the test PASS even though the contract mandates a JSON **integer**. Therefore, `isIntegralNumber()` checks structure first, while value `3990` and reconstructing `39.90 USD` check semantics. Both assertions complement each other.

## 11. From Outbox to Consumer: Testing the Receiving-Side Contract

The API–DB test in Section 10 confirms the payload committed in PostgreSQL. It **does not prove** the broker received the right bytes, the serializer attached proper metadata, or the consumer uses the right units.

### 11.1. Distinct Evidence Checkpoints

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant PG as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    participant CON as Payment Consumer
    participant DB as Payment Database
    API->>PG: COMMIT order + outbox
    PG-->>API: Transaction complete
    API-->>API: HTTP 201
    PUB->>PG: Read outbox
    PUB->>K: Publish OrderPlacedV1
    K-->>PUB: Message acknowledged
    K->>CON: Deliver event (may duplicate)
    CON->>CON: Validate schema and semantics
    CON->>DB: Commit payment intent
~~~

A system can PASS early checks yet fail downstream:

- Publisher serializes `totalMinorUnits` as decimal `39.90` while consumer expects integer `3990`.
- Event headers lack content type/schema version, causing consumer to pick the wrong deserializer.
- Consumer treats `occurredAt` as local time and shifts the offset again.
- Consumer processes the same `eventId` twice and records two payments.
- Publisher filters payload, dropping `customerNote` or altering business status.

### 11.2. Consumer DTOs Must Validate Required Fields

With Jackson plus an appropriate Java time module, a receiving-side contract can be declared:

~~~java
import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.UUID;

public record OrderPlacedV1(
    Integer eventVersion,
    UUID eventId,
    UUID orderId,
    String requestKey,
    Long totalMinorUnits,
    String currency,
    String customerNote,
    OffsetDateTime occurredAt
) {
    public OrderPlacedV1 {
        Objects.requireNonNull(eventVersion, "eventVersion");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(requestKey, "requestKey");
        Objects.requireNonNull(totalMinorUnits, "totalMinorUnits");
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (eventVersion != 1) {
            throw new IllegalArgumentException("Unsupported eventVersion");
        }
        if (!currency.equals("USD") || totalMinorUnits < 0) {
            throw new IllegalArgumentException("Invalid money contract");
        }
        if (requestKey.isBlank()) {
            throw new IllegalArgumentException("Blank requestKey");
        }
    }
}
~~~

This is an **illustrative contract for a consumer supporting only USD/v1**. When supporting multiple currencies, look up exponents by currency code/version instead of hardcoding USD everywhere.

Using `Long` instead of primitive `long` and `Integer` instead of `int` in DTOs catches missing required fields (surfacing as `null`) rather than silently defaulting to `0`. Still, how Jackson invokes canonical constructors and handles unknown fields depends on configuration; test deserialization using **the real consumer's `ObjectMapper`**.

### 11.3. Deserialization Test with Validation and Semantic Checks

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderPlacedConsumerContractIT {
    @Autowired ObjectMapper mapper;

    @Test
    void reconstructsSameAmountAndInstantFromEvent() throws Exception {
        String payload = """
            {
              "eventVersion": 1,
              "eventId": "cf40e9c1-8017-4a07-ac80-10a3873a38f8",
              "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
              "requestKey": "it-order-73",
              "totalMinorUnits": 3990,
              "currency": "USD",
              "customerNote": "Giao sau 17 giờ",
              "occurredAt": "2026-02-23T17:00:00+07:00"
            }
            """;

        OrderPlacedV1 event =
            mapper.readValue(payload, OrderPlacedV1.class);

        BigDecimal restored = MoneyUnits.usdFromMinorUnits(
            event.totalMinorUnits());

        assertThat(restored).isEqualByComparingTo("39.90");
        assertThat(event.currency()).isEqualTo("USD");
        assertThat(event.customerNote())
            .isEqualTo("Giao sau 17 giờ");
        assertThat(event.occurredAt().toInstant())
            .isEqualTo(Instant.parse("2026-02-23T10:00:00Z"));
    }
}
~~~

This test verifies the consumer's **JSON → DTO → domain** path, including a non-UTC offset and Unicode note. It **does not call Kafka**; hence it is valuable as a consumer mapping/contract test, yet cannot replace messaging integration.

With real consumers, prefer injecting the `ObjectMapper`/deserializer **actually configured by the listener**, rather than constructing a default mapper in the test that diverges from production. Also verify that absent required fields—such as missing `totalMinorUnits`, `currency`, or `eventVersion`—are rejected.

### 11.4. Real Brokers Require Delivery and Final-Effect Assertions

In a separate test using Kafka Testcontainers, verify:

1. Producer builds messages with right keys, headers, schema version, and byte payload.
2. Consumer reads and validates events from the real broker.
3. Payment database stores **39.90 USD**, not 3990 USD or 39.90 of the wrong currency.
4. Timestamps/`orderId`/`requestKey` in projections/downstream remain contract-equivalent.
5. On redelivery, `eventId` prevents duplicate payment effects when the contract demands an idempotent consumer.

**Do not equate:** outbox row exists ≠ broker received; broker received ≠ consumer processed; consumer acked ≠ downstream state committed with accurate meaning. Each conclusion demands its own observation.

## 12. Schema Evolution: Adding, Renaming, or Shifting Field Meaning

### 12.1. Syntactic Compatibility Alone Is Insufficient

Suppose producer v2 emits:

~~~json
{
  "eventVersion": 2,
  "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
  "amount": 3990,
  "currency": "USD",
  "amountUnit": "minor"
}
~~~

If an old consumer sees `amount` and interprets it as **major USD units**, the payload parses cleanly yet the money is off by 100×. **Changing a field's meaning while keeping its name/type** is often more dangerous than adding a new field.

### 12.2. Classifying Contract Changes

| Change | Compatibility Risk | Minimal Test |
|---|---|---|
| Add optional field with clear default | Old consumer may ignore if configured to allow | New producer → old consumer |
| Add required field | New consumer may reject old events | Old producer → new consumer |
| Rename field | Old consumer cannot find field | Intentional alias/migration/separate version |
| Change type `integer → string` | Parse may fail or silently coerce | Assert JSON type and value |
| Change `USD dollars → cents` | Economic drift despite passing parse | Semantic invariant + new version/field |
| Change enum/status | Consumer may misinterpret state | Behavioral contract for unknown/new values |
| Change timestamp precision | Loses event ordering/resolution | Test `Instant` + precision policy |
| Remove used field | Consumer loses unrecoverable info | Consumer-driven contract + migration plan |

With Avro/Protobuf/JSON Schema, **schema compatibility** checks read/write mechanics under schema rules, yet never proves values retain business meaning. With Protobuf, understand field-presence/default rules per field and version; `0` may be indistinguishable from absent in declarations lacking explicit presence.

### 12.3. Consumer-Driven Contracts

A contract test suite should cover **message samples actually supported by consumers**, not just current producer samples:

~~~text
Contract case 1:
  Producer v1 -> Consumer v1: full fields -> accepted.

Contract case 2:
  Producer v1 -> Consumer v2: missing new optional field
  -> consumer still reconstructs same Money and Instant.

Contract case 3:
  Producer v2 -> Consumer v1: extra field
  -> behavior per explicit compatibility policy.

Contract case 4:
  Unknown eventVersion / unknown currency
  -> reject or quarantine, never silently reinterpret amount.
~~~

Never assume "ignore unknown fields" is always safe: for some consumers, a new field alters business conditions or validation. Policies for accepting/ignoring fields and handling unsupported versions must be published.

### 12.4. Database Migrations Are Contracts Too

For example, changing `NUMERIC(19,2)` to `BIGINT total_minor_units`:

~~~text
Old database: total_amount = 39.90 USD
New database: total_minor_units = 3990, currency = USD
~~~

Migrations must convert accurately by currency exponent and policy, then verify sample rows and boundary data. Never do `cast(total_amount as bigint)` to create minor units: that yields `40` or `39` depending on rounding, losing `3990 cents`.

During rolling upgrades where two app versions access the DB concurrently, use `expand–migrate–contract` or monitored dual-read/dual-write strategies. Integration tests of the new version alone against the new schema **are insufficient** to prove compatibility while old consumers/instances still run.

## 13. Designing Negative Tests: Intentionally Corrupting Meaning

A good test must **fail when real bugs appear**, not just PASS on easy data.

| Bug Intentionally Introduced in Mapper | Why Dangerous | Test That Catches It |
|---|---|---|
| `new BigDecimal(double)` or casting `double → long` | Precision error or dropped fraction | `0.01`, `19.95`, `19.999` |
| Dropping `currency` from event | `3990` loses its unit | Assert currency required; consumer rejects when missing |
| Missing `quantity` bound as `0` | Empty order treated as valid | Test missing/null/0/negative separately |
| `LocalDateTime` using `systemDefault()` | Time shifts per runner time zone | Change test time zone, compare `Instant` |
| Stripping Vietnamese accents or trimming notes | Corrupts user-submitted content | Notes with accents, whitespace, and decomposed Unicode |
| Treating unknown enum as `COMPLETED` | Wrong business status | Send unknown enum and assert controlled error |
| Setting `eventId = orderId` when contract distinguishes them | Wrong dedup across multiple events per order | Two events sharing `orderId` with distinct `eventId`s |
| Serializing decimals as JSON strings when contract demands integer | Consumer coercion may mask schema violation | `isIntegralNumber()` before comparing values |
| Creating outbox outside DB transaction | Order rolls back while event remains | Fault injection after insert, query both tables |
| Duplicate event causes two payments | Non-idempotent retry/delivery | Publish same `eventId` twice, assert one side effect |

### 13.1. Testing Atomicity When Conversion Fails

Suppose a service decrements stock before discovering `unitPrice = "19.999"` cannot be represented in exact cents. If validation runs **after DB writes** without a transaction, the system can leave stock deducted with no order.

An API–DB test should verify:

~~~gherkin
Scenario: Price with invalid precision must be rejected atomically
  Given the test product has 5 units available
  When POST /orders with unitPrice = "19.999" and quantity = 2
  Then the API returns a validation error per contract
    And inventory still has 5
    And no order exists for the test requestKey
    And no outbox event exists for that operation
~~~

Ideally, validation rejects **before starting writes**. Still, tests need post-error state assertions to catch refactors that accidentally push validation later. Checking real PostgreSQL differs from unit tests asserting only an exception.

### 13.2. Absent Field Differs from Zero

~~~gherkin
Scenario Outline: Preserve presence meaning of quantity
  When sending <payload> to POST /orders
  Then result must be <behavior>

Examples:
  | payload                 | behavior                  |
  | {"unitPrice":"19.95"}   | reject missing quantity   |
  | {"quantity":null}       | reject null quantity      |
  | {"quantity":0}          | reject non-positive value |
  | {"quantity":2}          | validate other fields     |
~~~

The JSONs in the table are **snippets**, not complete requests; real tests must supply all other required fields so rejection specifically tests `quantity`, not missing `sku` or `currency`. Never accept `quantity=0` as valid simply because Java primitives default to 0.

## 14. Fixtures and Oracles to Prevent Data Contamination

### 14.1. Data Must Be Diverse Yet Test-Owned

A fixture suite for semantic transformations should include:

| Category | Illustrative Value | Intent |
|---|---|---|
| Normal amount | `19.95 USD`, quantity `2` | Total `39.90 USD` |
| Smallest amount | `0.01 USD` | No lost cent |
| Invalid precision | `19.999 USD` | Reject instead of silent rounding |
| Very large amount | Near `NUMERIC(19,2)` and `long` minor-unit limits | Catch overflows |
| Other currency | `JPY` or unsupported currency | Catch wrong exponents / intentional rejection |
| Time | Same Instant in `Z` and `+07:00` | No double-applied offsets |
| Strings | `"Giao sau 17 giờ"` | UTF-8 and accented Unicode |
| Optional fields | Missing, null, blank, valid value | Distinguish presence semantics |
| Identifiers | Fresh `UUID` per test, unique `requestKey` | Never confuse `orderId`/`eventId` |
| Event version | `1`, new version, missing version | Compatibility/error handling |

With a shared database in a suite, every scenario must have its own `requestKey`, `orderId`, and `eventId`. Reuse fixed SKUs only when they are immutable reference data or live inside an isolated database/schema.

### 14.2. Seed the Right Given—Never Seed the Outcome You Are Proving

To test an endpoint creating orders and outbox rows, **never** pre-seed an order/outbox with the same request key. Seed only the products/inventory/customers needed for the request, let `When` invoke the real API to produce the outcome, and let `Then` query PostgreSQL.

With FK-linked tables, seed **parent before child** and clean up **child before parent** unless cascading is explicitly contracted. If a test creates event rows, never delete outbox rows before asserting the mapping preserved monetary values, timestamps, and correlation IDs.

### 14.3. Data Cleanup Is Not Proof of Rollback

When a request fails precision/validation checks:

1. Send the request and verify the HTTP error contract.
2. Query the database by `requestKey`/correlation to assert **zero bad rows committed**.
3. If a real broker is active, check the non-emission condition at an observable checkpoint.
4. **Only afterward**, clean up fixtures.

If cleanup deletes bad data before assertions, tests can pass green even when bad state committed. With Spring, `@Transactional` on a test method can obscure service commit boundaries; when observing post-commit data, avoid relying on the same rolling-back persistence context/transaction.

### 14.4. When Pipelines Have Retries or At-Least-Once Delivery

A valid event may appear physically multiple times on Kafka while preserving the same meaning:

~~~text
eventId E, orderId O, amount 3990 cents USD
  --delivery 1--> consumer saves payment O = 39.90 USD
  --delivery 2--> consumer recognizes E was already processed
                  and creates no second payment
~~~

Here **idempotency does not mean skipping payload checks**. If an event arrives with the same `eventId` yet unexpectedly altered content, define handling explicitly (e.g., reject/alert) rather than silently treating them as identical economic outcomes without checks.

## 15. Designing CI Pipelines by Evidence Layer

### 15.1. Splitting Test Groups

| Job / Group | Real Components | Passing Condition |
|---|---|---|
| Mapping unit/parameterized | Java `BigDecimal`, Money, canonicalization | Preserves money/units and rejects invalid inputs |
| Serialization/consumer contract | Jackson/JSON schema/versions and consumer mapper | JSON types, required fields, `Instant`, and currency right |
| PostgreSQL integration | JdbcTemplate/JPA/R2DBC + Testcontainers + migrations | Precision, UUID, time zones, constraints right on real DB |
| API → DB/outbox | Spring MVC/WebFlux + service + PostgreSQL | Request mapping, total, note, committed order/outbox right |
| Broker integration | Kafka Testcontainers and producer/consumer | Real serializer/deserializer, headers, event ID, side effects right |
| E2E as needed | Multiple real services | Cross-service final state matches contract, not just HTTP status |

A test group skipped due to missing Docker must never let a required pipeline report a false "PASS". If CI separates unit and integration runners, integration jobs must run in environments with Docker API, images, network, and resources available.

### 15.2. Environment Controls

- Pin PostgreSQL/Kafka image versions, migrations, and serializer dependencies per project policy.
- Run tests under a non-developer-default time zone in at least one pipeline if contracts involve timestamps/time zones.
- Use real PostgreSQL to catch scale/precision, FKs, JSONB, and `TIMESTAMPTZ`; H2 can differ semantically.
- Ensure test `ObjectMapper`/serializers match the exact configuration used by real producers/consumers.
- If using Schema Registry/Avro/Protobuf, manage schema versions and compatibility rules; tests must use the exact artifacts/schemas used by the real app.
- Avoid running unnecessary background outbox pollers in API–DB tests if they erase observable payloads, unless the test intentionally covers the publisher.
- Use finite timeouts, correlation IDs, and observable wait conditions; never rely on fixed `Thread.sleep` for consumers.
- Log non-sensitive diagnostic keys: `requestKey`, `eventId`, event version, currency, and exception classes; never log payment details/PII violating policy.

### 15.3. Beware Overly Weak Assertions

| Weak Assertion | Bugs It Can Miss | Better Assertion |
|---|---|---|
| `status == 201` | Wrong total/outbox | Query DB and parse outbox payload |
| `amount != null` | Amount off by unit/100× | Compare via minor units and currency |
| `JSON contains "3990"` | String instead of integer, or in wrong field | Parse JSON, assert type and value |
| `occurredAt non-empty string` | Time-zone shift or wrong event time | Parse as `Instant`, compare against reference |
| `customerNote.length() > 0` | Dropped accents or trimmed text | Assert exact/canonical per policy |
| `eventVersion != null` | Consumer misinterprets unsupported version | Assert version and version-specific behavior |
| `consumer acked message` | Payment saved wrong amount or duplicated | Query downstream by `eventId`/`orderId` |
| `count(orders) == 1` on shared DB | Another test's data causes false pass | Query by scenario's `requestKey` |

## 16. Practice Exercises

### Exercise A — Spot Meaning Loss Across Mapping

A developer writes:

~~~java
record OrderRequest(double unitPrice, int quantity) {}

long totalMinorUnits(OrderRequest request) {
    return (long) (request.unitPrice() *
                   request.quantity() * 100);
}
~~~

Analyze:

1. Is `double` appropriate for exact decimal monetary contracts?
2. What problems can the `(long)` cast cause with fractions and overflow?
3. Where are currency and exponent handled?
4. If `quantity` is absent from JSON and binds as default `0`, can the API distinguish that from a client sending `0`?
5. Which values beyond `10.00` must be included in tests?

**Solution approach:** use decimal strings or `BigDecimal` parsed from JSON per contract, validate `quantity > 0`, verify `currency` is in the supported set, and convert via `longValueExact()` after applying the right exponent. Test `0.01`, `19.95`, `19.999`, large numbers, negative values, and absent fields.

### Exercise B — Reconcile the Same Time Meaning

Producer writes:

~~~json
{
  "occurredAt": "2026-02-23T10:00:00Z"
}
~~~

Consumer writes payment log:

~~~json
{
  "occurredAt": "2026-02-23T17:00:00+07:00"
}
~~~

**Question:** the two strings differ. Is this meaning loss?

**Answer:** if the field represents the **Instant of the same event**, they denote the exact same point in time. Parse both to `Instant` for assertions. If the contract requires retaining the **user's original offset** or a **future local time**, checking `Instant` alone is insufficient; also test the corresponding zone/offset info.

### Exercise C — API-to-Consumer Chain

Design tests for an order:

~~~text
quantity = 3
unitPrice = "0.15" USD
customerNote = "Để tại quầy số 2"
requestKey = unique
~~~

Requirements:

1. Compute expected total and minor units **before writing the test**.
2. Identify SQL columns and minimal seed data for `Given`.
3. Write HTTP, database, and outbox assertions (including JSON types + event version).
4. Describe what monetary value the consumer must store, without rounding or dropping accents.
5. Add a case where Kafka delivers the same `eventId` twice.
6. Design owner- and FK-ordered cleanup safe for parallel CI.

**Expected outcome hint:** `3 × 0.15 USD = 0.45 USD = 45 minor units`. Events must preserve currency, request key, order ID, note, and timestamp per contract. The consumer must not treat `45` as `45 USD`; duplicate delivery must create no duplicate business effect when idempotency is contracted.

### Exercise D — Contract Change During a Rolling Upgrade

Consumer currently reads:

~~~json
{"eventVersion": 1, "totalMinorUnits": 3990, "currency": "USD"}
~~~

The producer team wants to switch to:

~~~json
{"eventVersion": 2, "totalAmount": "39.90", "currency": "USD"}
~~~

Propose a rollout plan while old and new consumers coexist during transition. Include at least:

- New contract version and consumer policy on unsupported versions.
- Producer v1/v2 vs. consumer v1/v2 test cases matching the compatibility plan.
- Comparing **39.90 USD ↔ 3990 cents**, not just field names.
- Rules for v1 messages still sitting in the broker from before the upgrade.
- Observing payment projections after the consumer commits, not just after the producer publishes.

## 17. Checklist Before Concluding "Zero Meaning Loss"

- [ ] Mapped all boundaries: JSON → DTO → domain → persistence → outbox/broker → consumer.
- [ ] Defined a semantic dictionary for IDs, currency, quantity, amount, timestamps, statuses, and optional fields.
- [ ] Monetary tests use `BigDecimal` or policy-compliant minor units, never `double`.
- [ ] Conversions use per-currency exponents and reject invalid fractions/overflows.
- [ ] SQL migrations and column types verified in real PostgreSQL, not just mocked repositories.
- [ ] Accented Unicode, missing/null/blank, and boundary values all have tests.
- [ ] Timestamps compared under `Instant`/zone policy without accidentally using the CI runner's time zone.
- [ ] IDs/correlation keys retain their exact meaning across API, DB, events, and consumers.
- [ ] Outbox JSON parsed against schema; JSON types, version, required fields, and contents verified.
- [ ] Consumers use real deserializers/configurations; tested for schema evolution and unknown enums/versions.
- [ ] API tests probe post-commit and pre-cleanup; JUnit rollbacks never mask transaction bugs.
- [ ] When a broker participates, real delivery/consumer side effects are verified, not just outbox rows or producer calls.
- [ ] Fixtures are test-isolated; cleanup follows ownership and FK order, safe for parallel CI.
- [ ] Timeouts, correlation IDs/logs, and diagnosable handling exist for duplicate/corrupted events.

## 18. Summary

Verifying data across multiple transformations does not mean **every layer must keep the same string or data type**. The goal is preserving **contracted business meaning**: `19.95 USD × 2` must remain `39.90 USD` even when events carry `3990` cents; two timestamps with differing offsets can denote the same `Instant`; `null` is not automatically an absent field; and statuses, identifiers, and notes must never be misinterpreted. To prove this, start from clear invariants, test mappers with boundary values, use JUnit/Spring TestContext and PostgreSQL Testcontainers to inspect committed data, parse outbox payloads against schemas, and verify consumers/brokers at dedicated messaging boundaries where needed. Owner-scoped fixtures, atomic transactions, versioned contracts, and clear CI observability enable integration suites to catch **meaning loss even when data still parses cleanly**.
