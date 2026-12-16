# Testing Type Conversion Errors, Missing Fields, and Wrong Default Values

In integration testing, an API may accept JSON successfully yet persist wrong data because a string was silently coerced into a number; a message may be processed by a consumer yet drop an important field; or a service may apply a default value that violates business rules. These bugs often do not surface when invoking Java methods with pre-constructed typed objects in unit tests. They arise at **data transformation boundaries**: HTTP → DTO → service → database, or producer → serializer → broker → deserializer → consumer.

This lesson belongs to the **Scenario Design** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Within the scope of integration testing across APIs, services, databases, messaging, and external dependencies, we will build scenario matrices, write JUnit/Spring TestContext examples with PostgreSQL Testcontainers, use controlled fixtures, and verify transactions, isolated data, and stable results in CI.

**Learning objectives:** distinguish data type errors, missing-field errors, and default errors; determine the handling policy at each boundary; create tests that reproduce failures reliably; and prove invalid requests/messages create no side effects while valid data remains intact.

## 1. Three Error Categories and Frequently Missed Variants

### 1.1. Type Conversion / Coercion Errors

Errors occur when data at a boundary has a type or representation different from the expected type:

- JSON sends `"quantity": "2"` (a string) when the contract requires an integer.
- `"quantity": 2.7` gets truncated to `2` or throws an error depending on deserializer configuration.
- `"active": "false"` is misinterpreted as boolean or falls back to a default value.
- `"amount": 0.1` is represented as binary floating-point and corrupts monetary calculations.
- Large IDs lose precision when passing through a JavaScript client using `Number`.
- Timestamp strings without an offset are converted to timestamps in the wrong time zone.
- Misspelled or differently cased enum values get coerced into a default state.

Some frameworks support convenient type coercion for backward compatibility with legacy data. **Not every coercion is a bug**: what must be tested is whether that coercion belongs to the data contract and preserves business meaning.

### 1.2. Missing Field

The following cases are **not equivalent**:

| Input | Meaning in JSON | Behavior to Decide |
|---|---|---|
| Key `quantity` omitted | Field is **absent** | Reject if required; default only if contract permits |
| `"quantity": null` | Field is present, value is **null** | May reject or allow; do not conflate with absent if spec distinguishes them |
| `"quantity": 0` | Integer value 0 present | Check business rule, e.g., quantity must be positive |
| `"quantity": ""` | Empty string present | Validate type first, then value rules |
| `"quantity": " "` | Whitespace-only string present | Do not silently treat as missing; must have explicit normalization policy |
| `"quantity": []` | Array present | Type mismatch if contract requires a scalar |

In Java, a field declared with primitive `int` defaults to `0` when the object is instantiated. Thus a missing `quantity` can accidentally become `0`, erasing the trace of the input error. When you need to distinguish “not provided” from “provided 0,” using `Integer` and boundary validation is clearer.

### 1.3. Incorrect Default Values

“Having a default” does not mean “having the right default.” Errors can happen when:

1. The API applies a default even though the client sent a valid value.
2. The service picks an outdated default after a business rule changes.
3. The database has a `DEFAULT`, yet the ORM inserts `NULL`, so the DB default never runs.
4. A new consumer version treats a missing field from an old event as an incompatible value.
5. Sensitive values like `currency`, `tenantId`, or `paymentStatus` are silently defaulted, leading to wrong money or data attribution.

**Safety rule:** required fields that identify entities, access rights, or monetary values should generally be validated explicitly. Only use defaults for fields defined by the contract as optional with an explicit default value.

## 2. Tracing Data Across the Entire Integration Path

Suppose the system receives an order creation command. The request has customer ID, quantity, order channel, and currency; the service persists the order in PostgreSQL and emits an `OrderCreated` event so the inventory consumer reserves stock.

```mermaid
flowchart LR
    A["HTTP JSON request"] --> B["JSON deserializer + validation"]
    B --> C["CreateOrderRequest DTO"]
    C --> D["Order service + business rules"]
    D --> E[("PostgreSQL schema")]
    D --> F["Outbox / event serializer"]
    F --> G[("Message broker")]
    G --> H["Event deserializer + consumer"]
    H --> I[("Inventory database")]
```

Every arrow is a place where data type, optionality, or defaults can shift. Test design must pinpoint the **failure origin**, **expected response**, and **final state** of affected components.

| Boundary | What to Verify | If Data Is Invalid |
|---|---|---|
| HTTP → DTO | JSON syntax, types, missing/null, validation | Return 4xx per API contract, message exposes no sensitive data |
| DTO → service | Business invariants, enums, approved defaults | Do not invoke write/side-effect steps when invalid |
| Service → PostgreSQL | SQL types, constraints, nullability, defaults, commit | Roll back properly; leave no partial state |
| Service → event | Required field set, enums, version, and serializer | Do not emit contract-violating events |
| Broker → consumer | Schema, missing fields, legacy events, out-of-range values | Handle per retry/quarantine/DLQ policy, do not write bad state |
| External HTTP → service | Response JSON missing fields, wrong types, wrong units | Reject or enter error state, do not guess payment outcomes |

If a test only asserts HTTP status `400` without inspecting the database and side effects, it does not prove the bad input was blocked early enough. If a consumer logs an error yet acknowledges the message without recording it, the system can lose an important message undetected by tests.

## 3. Defining the Contract Before Writing Tests

An illustrative contract example for `POST /api/orders`:

```json
{
  "customerId": "customer-001",
  "quantity": 2,
  "channel": "WEB",
  "currency": "VND"
}
```

Contract of this example:

| Field | Type | Required? | Policy |
|---|---|---|---|
| `customerId` | Non-blank string | Yes | Missing, `null`, or whitespace-only → reject |
| `quantity` | Positive integer within app range | Yes | Missing, `null`, `0`, negative, fractional, out-of-range → reject |
| `channel` | Enum `WEB` or `MOBILE` | No | Absent or `null` → default `WEB` in the **example contract**; other values → reject |
| `currency` | Supported enum | Yes | Do not guess default; missing or out-of-domain → reject |

Defaulting to `WEB` is purely an **assumed rule for this exercise**. In another system, the specification might allow defaulting when absent while rejecting `null`. In that case, you cannot map both to the same `null` in the DTO and decide afterward; you must retain whether the field appeared in JSON.

Example Java DTO using nullable types and Jakarta Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

enum Channel { WEB, MOBILE }
enum Currency { VND, USD }

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotNull @Positive Integer quantity,
    Channel channel,
    @NotNull Currency currency
) {}
```

For these annotations to be enforced at the HTTP boundary, the controller must accept the request with `@Valid @RequestBody` and the application must have a Bean Validation provider (typically the validation starter in Spring Boot). For example:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest input) {
    OrderResponse result = orderService.create(input);
    return ResponseEntity.status(HttpStatus.CREATED).body(result);
}
```

In the service, only default fields permitted by the contract:

```java
Channel effectiveChannel =
        input.channel() == null ? Channel.WEB : input.channel();

// Do not auto-assign currency = VND if currency is missing.
```

Assign a clear single owner for each default. If the service owns business defaults, tests should verify the default is applied before DB persistence/event emission. If the database owns defaults for purely technical columns, tests must verify the ORM actually lets the database apply the default.

### 3.1. Type Conversion Must Have a Transparent Policy

Jackson offers options controlling coercion, and default behavior can differ by version, target type, or configuration. For example, `"quantity": "2"` **may** be converted to an integer in certain setups. Thus a test expecting HTTP `400` is only valid when the contract states “strings are not allowed for numbers” **and** the deserializer is configured to enforce it.

With Spring Boot using Jackson 2, a strict policy against scalar coercion can be configured as follows (an example configuration; verify against your actual framework version):

```java
import com.fasterxml.jackson.databind.MapperFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StrictJsonConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer rejectScalarCoercion() {
        return builder -> builder.featuresToDisable(
                MapperFeature.ALLOW_COERCION_OF_SCALARS);
    }
}
```

Global settings can affect legacy clients and other endpoints; enable only after confirming the contract and compatibility. Certain specialized coercions require finer-grained configuration via Jackson's coercion config APIs. Tests protect the chosen policy rather than assuming all Jackson versions behave identically by default.

### 3.2. Absent vs. `null` Differ in Partial Updates

For `PATCH`, an “omitted field” usually means **keep unchanged**, whereas `null` may mean **clear value** per contract (such as JSON Merge Patch), or be rejected. If you map both directly to a nullable Java DTO field, that distinction is lost.

```json
{}
```

```json
{"deliveryNote": null}
```

The two payloads above may require different behavior. When designing PATCH, use a model that tracks **present / absent / explicit null** (such as `JsonNode`, a three-state wrapper, or a JSON Patch library) and write tests for each case. Do not implicitly apply PATCH semantics to POST/PUT unless the contract specifies it.

## 4. Building a Test Matrix Using Equivalence Partitions

To cover errors while keeping the suite compact, group inputs into **equivalence partitions** and pick risky boundary points:

1. **Presence:** field present, field missing, `null`.
2. **JSON types:** integer, decimal, string, boolean, array, object.
3. **Value domains:** valid, 0, negative, overly large, unknown enum, special characters.
4. **Defaults:** absent, `null`, explicitly supplied value, stale legacy default.
5. **Contract versions:** old message missing new field, message with unknown fields, unsupported version.
6. **Dependency state:** DB constraints, inconsistent external API, consumer retries/duplicates.

A concrete matrix for the order creation endpoint:

| ID | Input Variation | Contract Outcome | State / Side-Effect Check |
|---|---|---|---|
| A01 | Complete data, valid types | `201`, order created | Saved quantity, channel, currency match |
| A02 | Missing `customerId` | `400` | No new order/event |
| A03 | `customerId: null` or blank string | `400` | No new order/event |
| A04 | Missing `quantity` | `400` | No record created |
| A05 | `quantity: null` | `400` | No record created |
| A06 | `quantity: "2"` | `400` per example's strict policy | No record created |
| A07 | `quantity: 2.5` | `400`, no silent rounding/truncation | No record created |
| A08 | `quantity: 0` or negative | `400` | No record created |
| A09 | `quantity` exceeds `Integer` range | `400`; no overflow | No record created |
| A10 | Missing `channel` | `201` | Channel saved as `WEB` |
| A11 | `channel: null` | `201` per chosen policy | Channel saved as `WEB` |
| A12 | `channel: "MOBILE"` | `201` | Keeps `MOBILE`, not overwritten with `WEB` |
| A13 | `channel: "UNKNOWN"` | `400` | Does not silently default channel |
| A14 | Missing `currency` | `400` | Does not auto-infer `VND` |
| A15 | Unsupported `currency: "EUR"` | `400` | No record created |
| A16 | Malformed JSON syntax or array `quantity` | `400` | Business logic does not execute |

Status `400` here is an illustrative contract. An API may choose `422` for semantic errors after successful parsing, but it must be consistent and tested against the published convention. For a failing request, beyond the response, also verify **no side effects** such as DB writes, emitted messages, or payment calls.

### 4.1. No Need to Multiply Every Field into Full Combinations

With 15 fields and 6 variants each, testing all combinations explodes in size. Dedicate tests to critical invariants and pair risky interacting scenarios. For example:

- Wrong-type `quantity` combined with omitted `channel`: must prioritize rejecting the request, never creating an order just because a default channel applied.
- Missing `currency` when the payment adapter runs: must not guess a value to dispatch a transaction.
- Legacy event missing an **optional** field while the new consumer has an approved fallback: should succeed.
- New event missing an **identifier** field with retries enabled: must be identified as a data error unfixable by retries.

What matters is proving **observable behavior**, rather than simply multiplying JSON fixtures.

## 5. Integration Tests for API, Service, and PostgreSQL with JUnit

This example assumes a Spring Boot app with `POST /api/orders` returning `201` and JSON `{"id":"..."}`, an `OrderEntity` with `UUID id` and `Channel channel`, and `OrderRepository` as a Spring Data repository. The app uses migrations to create the PostgreSQL schema. The example is illustrative; adapt it to your domain, authentication, and actual project configuration.

A common Gradle dependency set for Spring Boot 3.x:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // App needs the PostgreSQL JDBC driver on the test runtime classpath.
    // App needs a Bean Validation provider for @Valid to execute.
}
```

The test boots Spring TestContext, using `MockMvc` to traverse the real controller/serializer/validation/service and PostgreSQL in a container:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderInputContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_contract_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @BeforeEach
    void clean() {
        // Use only when schema is simple and test class is isolated.
        // Tables with foreign keys need dependency-ordered cleanup.
        orders.deleteAll();
    }

    @Test
    void missingRequiredQuantity_isRejectedWithoutPersisting() throws Exception {
        String json = """
            {"customerId":"it-missing","currency":"VND"}
            """;

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isBadRequest());

        assertThat(orders.count()).isZero();
    }

    @Test
    void wrongQuantityType_isRejectedUnderStrictJsonPolicy() throws Exception {
        // This test requires the strict Jackson config from section 3.1.
        String json = """
            {"customerId":"it-wrong-type","quantity":"2","currency":"VND"}
            """;

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isBadRequest());

        assertThat(orders.count()).isZero();
    }

    @Test
    void missingOptionalChannel_usesDocumentedDefault() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String json = """
            {"customerId":"%s","quantity":2,"currency":"VND"}
            """.formatted(customerId);

        var result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").isNotEmpty())
            .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        OrderEntity saved =
                orders.findById(UUID.fromString(id)).orElseThrow();

        assertThat(saved.getChannel()).isEqualTo(Channel.WEB);
        assertThat(saved.getQuantity()).isEqualTo(2);
    }

    @Test
    void explicitlyChosenChannel_isNotOverwrittenByDefault() throws Exception {
        String json = """
            {"customerId":"it-mobile","quantity":1,
             "channel":"MOBILE","currency":"VND"}
            """;

        var result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated())
            .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        OrderEntity saved =
                orders.findById(UUID.fromString(id)).orElseThrow();

        assertThat(saved.getChannel()).isEqualTo(Channel.MOBILE);
    }
}
```

**What the test actually verifies:**

- Requests traverse real JSON deserialization, validation, controller, service, and repository, fitting integration test goals.
- PostgreSQL Testcontainers catches SQL data type, constraint, and migration discrepancies that H2 may fail to emulate accurately.
- For invalid requests, the test verifies database state remains unchanged within the isolated fixture scope.
- For valid requests, the test reads the persisted record to verify defaults and explicit values are preserved.

**Limitations:** `MockMvc` does not open the application's TCP port, so it does not test TLS, reverse proxies, or network-level HTTP server behavior. The assertions above also do not prove the broker received no events; if the service publishes for real, add a probe/assertion or inspect the transaction's outbox.

For projects with security, tests must send credentials per design; never disable security just to make tests pass. When upgrading Spring Boot/Jackson, re-verify strict settings and coercion expectations.

### 5.1. Separating Parser Tests and Business Tests

For missing or wrong-type fields, responsibilities can be split:

- **Controller/HTTP contract test:** verifies early rejection, status codes, and response error bodies.
- **Service/DB integration test:** verifies defaults and invariants are applied before commit and records persist accurately.
- **Messaging integration test:** verifies serializer/consumer handle schema versions and unrecoverable errors.
- **Critical end-to-end test:** proves one key business route traversing components does not corrupt values across transformations.

There is no need to start a broker in every test checking JSON `quantity`. If the risk is field loss when the producer emits an event, testing at the message boundary is worth dozens of controller tests.

## 6. PostgreSQL Defaults and the ORM Trap

Database defaults are typically used for purely technical metadata such as retry counts. Example migration:

```sql
CREATE TABLE event_checkpoint (
    event_id UUID PRIMARY KEY,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NULL
);
```

These two INSERT statements are **not the same**:

```sql
-- Omit retry_count column: PostgreSQL uses DEFAULT 0.
INSERT INTO event_checkpoint (event_id)
VALUES ('00000000-0000-0000-0000-000000000001');

-- Explicitly pass NULL: violates NOT NULL.
INSERT INTO event_checkpoint (event_id, retry_count)
VALUES ('00000000-0000-0000-0000-000000000002', NULL);
```

An ORM may generate SQL containing every column including `retry_count = NULL`, preventing the DB default from triggering. Inspect the actual SQL or read back persisted rows on PostgreSQL to know whether DB defaults apply. Defaults in Java, ORM mappings, and the DB should have consistent ownership and semantics.

You can write a `JdbcTemplate` test inside Spring TestContext against the same PostgreSQL Testcontainers instance to verify DDL after migrations:

```java
@Test
void omittedRetryCount_getsDatabaseDefault() {
    UUID eventId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO event_checkpoint (event_id) VALUES (?)",
        eventId
    );

    Integer actual = jdbc.queryForObject(
        "SELECT retry_count FROM event_checkpoint WHERE event_id = ?",
        Integer.class,
        eventId
    );

    assertThat(actual).isZero();
}
```

This test assumes an injected `JdbcTemplate` bean `jdbc` and a migration creating the corresponding table. Add a test through the ORM write path if production code uses an ORM; plain SQL tests do not prove whether the ORM omits the column.

### 6.1. Constraints and Transactions Are the Last Line of Defense

HTTP validation reports errors early, yet the database must still guard critical invariants because data can also arrive from batch jobs, consumers, or migrations. For example:

```sql
ALTER TABLE orders
    ADD CONSTRAINT quantity_positive CHECK (quantity > 0);
```

If an operation inserts an order and then inserts `order_item` where the second step violates a constraint, the service must define transaction boundaries and tests must ensure no orphaned order remains when the business requirement is atomic.

**Do not overuse `@Transactional` on tests** to prove real transaction commits. Automatic test rollbacks can hide commit-time errors; for HTTP running on a server in another thread or async consumers, the test's transaction does not cover those side effects anyway. When proving atomicity, let the application transaction genuinely commit/roll back, then read from another transaction and verify no partial state exists.

## 7. Missing Fields and Defaults When Producer/Consumer Exchange Events

Suppose the producer emits an event:

```json
{
  "schemaVersion": 2,
  "eventId": "4ebd8f80-4db7-4f77-a059-8c1cd4f51bc7",
  "orderId": "9c4e6bf1-99da-4e0d-8ba0-8f1cde82cc5f",
  "quantity": 2,
  "channel": "WEB"
}
```

The consumer uses `orderId` as a business idempotency key and `quantity` to reserve stock. If `orderId` is missing, you cannot safely apply a default order ID. Conversely, if in version 1 events the `channel` field did not yet exist and the contract specifies a compatibility rule “absent channel means WEB,” a version 2 consumer can intentionally apply that fallback.

| Test Event | Expectation |
|---|---|
| Complete fields, valid schema version | Processed, creates matching reservation |
| Missing `orderId` | Writes no reservation; routes to invalid-event handling per policy |
| `quantity: "2"` when schema requires integer | No silent coercion; observable deserialization/validation error |
| `quantity: 0` | Rejected due to business invariant; never reserves 0 or negative |
| Missing `channel` in v1 event | Falls back to `WEB` only if v1 → v2 compatibility rule is published |
| `channel: "UNKNOWN"` | Must not silently assign `WEB` if that corrupts business meaning |
| Missing `schemaVersion` | Rejected or handled per clearly defined compatibility convention |
| Same `eventId` received twice | Does not produce duplicate side effects; tests idempotency |
| New field unknown to old consumer | Outcome matches compatibility policy, guarded by anti-breakage contract tests |

For structurally invalid messages that retries cannot self-heal, **do not retry infinitely**. Depending on architecture, the consumer can send them to a dead-letter queue (DLQ), quarantine topic, or error store with reason, event ID, and schema version. Transient failures such as database unavailability normally require policy-defined retries. Tests must distinguish between these two error classes.

### 7.1. Condition Waiting, Never Hard Sleeps

When testing messaging over a real broker with Testcontainers, producer and consumer run asynchronously. Awaitility can wait for outcomes:

```java
// Conceptual example: event fixture has a test-specific eventId.
publishMalformedEvent(eventId, payloadMissingOrderId);

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(deadLetterProbe.contains(eventId)).isTrue();
        assertThat(reservationRepository.findByEventId(eventId))
                .isEmpty();
    });
```

Here `publishMalformedEvent` and `deadLetterProbe` are **hypothetical test helpers** to be implemented according to your broker/consumer; the snippet illustrates how to write assertions, not a standalone runnable program. Timeouts must be measured and tuned for CI. Crucially, verify both **that the error was recorded** and **that no bad data mutation occurred**, rather than merely seeing an exception in logs.

If events are stored in an outbox in the same transaction as order creation, add tests proving the outbox payload holds all required fields after commit. Producer and consumer should be tested against a shared contract/version; standalone serializer unit tests remain useful but do not replace real broker interaction tests.

## 8. Wrong-Typed Responses from External Services Are Also Input Errors

An HTTP dependency may return status `200` with a malformed body:

```json
{
  "paymentId": "pay-1001",
  "amount": "125000",
  "currency": null,
  "approved": "true"
}
```

If the contract requires `amount` as an integer in minor units, `currency` as a required currency code, and `approved` as a boolean, this response is invalid despite HTTP 200. In particular, **never auto-replace `currency: null` with `VND`** if the system supports multiple currencies.

Integration tests using an HTTP stub (WireMock or MockWebServer) should verify:

1. The application sends the exact URL, method, headers, and request body per contract.
2. The stub returns bodies missing `currency`, with wrong-typed `approved`, or out-of-bounds `amount`.
3. The HTTP client/deserializer/service detects the data error as specified.
4. The order is not marked `PAID`, and no false payment confirmation event is emitted.
5. Logs/metrics capture contract errors and apply appropriate retry policy (schema-invalid payloads normally do not self-heal on identical response retries).

A test that merely mocks `PaymentClient.pay()` to throw an exception skips HTTP response parsing and fails to prove type conversion errors at the network boundary. An in-process or containerized real HTTP stub is far more valuable here. Pair it with scheduled contract or sandbox tests to catch drift between stubs and the real provider.

### 8.1. Do Not Use Binary Floating-Point for Money When Precision Matters

To represent money, consider storing integers in minor units or `BigDecimal` with an explicit scale/rounding policy; avoid treating `double` as safe for exact monetary math. When checking schemas:

- Are `amount: 125000` as a JSON number and `amount: "125000"` as a string compatible or not?
- Are negative or excessively large numbers blocked before calling the payment gateway?
- Are currency and amount units agreed consistently across API, DB, events, and provider?
- Will multi-digit IDs be rounded by JavaScript clients if passed as JSON numbers?

These discrepancies often slip past unit tests if fixtures only use small, well-typed values.

## 9. Fixture Design, Isolation, and Side-Effect Verification

An effective counterexample test needs minimal fixtures, explicit starting state, and assertions that distinguish right from wrong behavior.

```text
Given
  test database has no order with correlationId = X
  message channel is observed filtered by correlationId = X

When
  POST /api/orders with quantity as string "2"
  (contract requires integer and strict coercion is enabled)

Then
  HTTP 400
  no order exists with correlationId = X
  no valid OrderCreated exists with correlationId = X
  payment gateway was not called for request X
```

**Word of caution:** “no event exists” is an absence assertion in an asynchronous system; one immediate read does not prove an event will not arrive later. Define a finite observation window, synchronize consumers/probes appropriately, and attach correlation IDs to avoid confusing events from other tests. Do not run full async side-effect checks on every trivial parsing test if it slows the suite needlessly; target side-effect checks at critical flows.

### 9.1. Isolating Data to Prevent Flaky Passes or Failures

| Risk | Protection Technique |
|---|---|
| Key collisions across tests | Generate unique `UUID`/correlation IDs; avoid hardcoded `id=1` |
| Leftover data from previous runs | Dependency-ordered cleanup or dedicated schema/database; seed minimal fixtures |
| Consumer receives stale messages | Dedicated topics/consumer groups as appropriate, filter by event ID, manage offsets |
| Test rollback fails to clean HTTP/broker | Clean side effects separately; test real application commits/rollbacks |
| Variable processing times in CI | Condition waiting with finite timeouts; log final state |
| Different time zones or locales | Pin clocks/time zones/locales as required by the contract |
| Database version differs from production | Pin compatible images, run real migrations in Testcontainers |
| Parallel tests contend for resources | Explicit resource scopes; partition schemas/topics or limit parallelism |

Do not assert `orders.count() == 0` in a shared environment. The example in section 5 is only valid when the test's database/class is isolated and cleaned. In large suites, querying by test-owned keys/correlation IDs is much safer.

### 9.2. Error Reporting and System Observability

When testing conversion failures, provide enough detail to identify **which field** and **which boundary**:

- API error responses carry stable error codes such as `VALIDATION_ERROR`, field path, and clear description.
- Logs contain request/correlation IDs; never log sensitive data like tokens or card numbers.
- Consumers log event ID, schema version, offending field name, and DLQ routing reason.
- Metrics distinguish JSON parse errors, validation errors, provider contract violations, and database constraint violations.
- Test reports display redacted payloads, expected values, and actual values.

Never return raw PostgreSQL exception details or stack traces to API callers; detailed diagnostics belong in controlled internal logs/traces.

## 10. Testing Schema and Default Errors in CI

A useful suite must be fast enough to run frequently and faithful enough to catch boundary regressions:

| Layer | When It Runs | Suitable Tests |
|---|---|---|
| Unit / validation | Every commit | Pure default rules, range/enum validation, small mappers |
| HTTP contract | Every PR | Wrong-typed JSON, missing/null, error response schema, service not called |
| API + database | Every PR for key modules | Constraints, mapping, persisted defaults, transaction rollback with PostgreSQL Testcontainers |
| Messaging integration | Every PR or key pipeline stages | Serializers, schema versions, missing fields, DLQ, idempotency with broker container |
| External contract / sandbox | Scheduled, pre-release, or on contract change | Missing response fields, wrong types, provider compatibility |
| Post-deploy smoke | After release | A few real valid flows and config connectivity signals |

When schemas change, re-run relevant tests for **both old and new versions** if the system must support them concurrently. For example, a v2 consumer accepts a v1 event missing `channel` yet must reject any event missing `orderId`, regardless of version.

Track p95 CI duration, flaky test rate, and diagnosis time. Leverage Spring TestContext caching, start only needed containers, keep fixtures small, and avoid redundant full-stack tests. Never “speed up” by swapping PostgreSQL for H2 in tests targeting PostgreSQL SQL defaults or constraints.

## 11. Common Test Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only valid inputs | Misses bad coercions, missing fields, and wrong defaults | Positive + negative + boundary matrix |
| Using `int` for required fields that may be absent | Missing turns into `0` | Nullable types + `@NotNull`, verify HTTP validation |
| Treating missing, `null`, and empty identically | Wrong semantics, especially for PATCH | Specify contract and preserve presence info when needed |
| Assuming Jackson always rejects `"2"` for integers | Tests disagree with actual runtime configuration | Pick strict/permissive policy, configure explicitly, test via HTTP path |
| Testing defaults only on Java objects | Unaware what DB/events actually receive | Assert persisted DB data and serialized messages |
| Expecting SQL defaults to run when ORM inserts `NULL` | Default bypassed; may violate NOT NULL | Test real ORM SQL after migrations |
| Consumer defaults missing `orderId`/`amount` | Corrupt data passes pipeline silently | Reject critical fields and monitor DLQ |
| Mocking HTTP client to return valid DTOs | Fails to catch malformed provider JSON | Use an HTTP stub returning schema-invalid bodies |
| Negative tests assert only `400` | DB writes or events may happen before error | Assert side effects and final state |
| Sharing data in CI | Order-dependent, flaky tests | Isolated fixtures, controlled cleanup/schema/topic partitioning |

## 12. Practice Exercise: Catching Silent Bugs

**Context:** an order creation request traverses three components: Spring API, PostgreSQL, and Kafka. The API has required `quantity`, optional `channel` defaulting to `WEB`, and required `currency`. The inventory consumer requires `orderId` and `quantity`.

### Tasks

Design at least six integration tests:

1. Request missing `quantity` must be rejected, with DB and broker unchanged.
2. Request with `quantity` as a string must be rejected if the system uses a strict contract.
3. Request missing `channel` must create an order with channel `WEB`.
4. Request with `channel: "MOBILE"` must preserve `MOBILE` across DB and event.
5. `OrderCreated` event missing `orderId` must enter the invalid-message handling flow without creating a reservation.
6. Payment API returns `200` missing `currency`: order must not be marked `PAID`.

**Extension:** add cases for `quantity = 2147483648` (exceeding `Integer` range), a v1 event missing a new field, duplicate event IDs, transaction rollback right before outbox commit, and a migration changing a DB default.

### Sample Specification for One Test

```text
Name: Missing quantity does not create order
Fixture: Isolated DB, valid customer, correlationId = X
Input: {"customerId":"c-1","currency":"VND"}
Boundary: HTTP JSON -> DTO -> service -> PostgreSQL
Expected response: 400 + quantity field error
Expected persistence: no order with correlationId X
Expected messaging: no OrderCreated with correlationId X
Cleanup: delete test data if any, never touch other tests' data
```

After designing, deliberately inject three bugs into the code: change `Integer quantity` to `int` and remove validation, change default channel from `WEB` to `MOBILE`, and have the consumer default a missing `orderId`. **The corresponding tests must turn red for clear business reasons.** If they stay green, assertions or integration boundaries are insufficient.

## 13. Checklist Before Finalizing Test Scenarios

- [ ] Each field has a contract: type, required/optional, value domain, and default.
- [ ] Absent, `null`, empty, wrong type, and out-of-range are clearly distinguished.
- [ ] Framework default coercion behavior is known; active configuration is guarded by tests.
- [ ] Tests exist ensuring defaults **do not overwrite** explicitly supplied valid values.
- [ ] Tests verify applied defaults after DB persistence or event emission, not merely on DTOs.
- [ ] Type and schema errors are tested on external dependency messages/HTTP responses.
- [ ] Critical identifiers, monetary values, and statuses cannot silently fall back to defaults.
- [ ] Negative tests verify no invalid state or unintended side effects occur.
- [ ] Transaction commit/rollback is tested at real boundaries, never inferred from test rollbacks.
- [ ] Independent fixtures, unique keys, finite timeouts, and logs/correlation IDs support CI diagnosis.
- [ ] Schema version compatibility tests exist when producer and consumer upgrade independently.

## Conclusion

Testing type conversion errors, missing fields, and wrong defaults means testing **data semantic integrity across integration boundaries**. Good tests define the contract, probe invalid cases and valid defaults, and verify actual outcomes at the API, service, database, message broker, or HTTP dependency. Pairing these assertions with isolated fixtures, explicit transactions, and Testcontainers in CI enables teams to catch silent data bugs early before they turn into corrupted orders, payments, or events.
