# Managing Sample Payloads, Snapshots, and Reviewed Golden Files

> **Chapter:** Data and Contracts  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Context:** Learn integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sample payloads** (input/output examples), **fixtures**, **snapshots**, **golden files**, and **assertions/oracles** in integration testing.
2. Decide which data belongs in golden files, which should use dedicated assertions, and which must stay out of snapshots.
3. Compare JSON by **contract semantics** without hiding dropped fields, type changes, `null` becoming omitted, or meaningful array reordering.
4. Design snapshots resilient to UUIDs, timestamps, dynamic ports, DB-generated IDs, and asynchronous data without sacrificing regression sensitivity.
5. Create JUnit 5/Spring MVC examples loading golden files from test resources and verifying real data flowing through the API; distinguish web contract tests from PostgreSQL/Kafka integration tests.
6. Establish an **accountable review process** for golden changes: analyzing diffs, cross-checking requirements/contract versions, approving, and retaining audit trails.
7. Prevent mindless "approve all snapshots" behavior that masks bugs from changed schemas/APIs/events or unisolated fixtures.
8. Apply sensitive-data controls, file-size discipline, naming conventions, and CI workflows for long-term suite maintainability.

## 1. Why Do Sample Payloads and Golden Files Easily Create False Confidence?

Suppose an Orders service receives `POST /orders` and returns:

```json
{
  "orderId": "b93b8e7a-0e59-4111-bc49-64dcad1ab303",
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

On the first run, the test author saves the entire response into `order-success.json` and uses it as expected JSON on future runs. On the next run, the API changes `status` from `ACCEPTED` to `CREATED`, adds `discount`, or drops `currency`. The snapshot test reports a diff.

**A diff alone does not answer "is this a bug or a valid change?"** A reviewer must cross-check the contract and business requirements. If the golden file is updated simply by copying the current output to make CI green, the test can lock in a bug as the new baseline.

Conversely, if the snapshot includes a randomly generated `orderId`, real-clock `createdAt`, Testcontainers mapped port, or per-call headers, the test fails constantly even when business behavior is unchanged. Maintainers start ignoring every diff—turning goldens into "decorative screenshots" instead of valuable oracles.

**Core principle:** A golden file is a **reviewed expectation**, not "the latest output that happened to run". Any golden update must carry a reason why the expectation changed.

### Verification Path in the Integration Test Module

```mermaid
flowchart LR
    REQ["Requirement / API-event contract"] --> GOLD["Reviewed golden file"]
    REQ --> CASE["Test scenario + fixture"]
    CASE --> APP["Real API / service / DB / messaging"]
    APP --> OBS["Observed payload + side effects"]
    GOLD --> CMP["Policy-driven comparator"]
    OBS --> CMP
    CMP --> RESULT["PASS or diff requiring triage"]
```

Goldens answer **does the payload still match the contract's format and values?**; other integration assertions answer **did the transaction commit, did the API call its dependency, and did the broker receive the event?** Never replace those assertions with a neat JSON file.

## 2. Terms to Distinguish

| Term | What Is It? | Example | What to Watch Out For |
|---|---|---|---|
| **Sample payload** | Data structure example at a boundary | HTTP JSON request/response, JSON/Avro event | Illustrative only, not yet an oracle |
| **Fixture** | Test preconditions, potentially spanning resources | Product stock, stub response, request ID | Which scenario owns it, how long it lives |
| **Snapshot** | Captured state/output at a point in time or normalized result | JSON response body, tree representation | Overly broad captures cause noisy diffs |
| **Golden file** | Expected output/snapshot file **reviewed and approved** | `orders/v2/created-response.json` | Never auto-update without review |
| **Test oracle** | Criterion deciding pass vs. fail | `201`, right total, exactly one order/outbox | A snapshot is only **part** of an oracle |
| **Contract** | Commitment at a boundary between two systems/layers | OpenAPI, JSON Schema, event schema, HTTP status | Multiple versions may be supported |
| **Baseline** | Approved comparison state for a scenario | Golden v2 at current commit | Not necessarily latest production output |

In some projects, "snapshot" also refers to a **database snapshot** or full database backup. This lesson covers primarily **snapshot testing** (recording expected outputs for tests), not filesystem-level DB backups. For migrations, a legacy DB fixture with explicit schema/version may be used, which demands a separate testing process.

### Three Roles for JSON Files in the Same Scenario

```text
fixtures/http/orders/v2/create-request.json     # Input for request
fixtures/http/inventory/available.json          # Provider stub response
golden/http/orders/v2/created-response.json     # Reviewed expected response
```

These paths are **project organization suggestions**, not a requirement to create extra files during this authoring task. Putting all three into one `snapshots` directory without separating roles makes it dangerously easy to overwrite inputs, stubs, and expected outputs simultaneously.

## 3. Design Oracles Before Picking Snapshots

For a "valid order creation" scenario, a strong test typically combines several oracles:

| Oracle Type | What Must Be Proven | Technique |
|---|---|---|
| HTTP status/headers | API returns `201`, right Content-Type/error contract | Assert status and headers directly |
| Payload shape/content | `status`, `currency`, `total.amount` right; no dropped fields | JSON golden/JSON Schema + assertions |
| Dynamic values | `orderId` is a valid UUID matching the DB row | Parse UUID, verify link |
| Persistence | Exactly one order with accurate business data | JDBC/repository on real PostgreSQL |
| Atomicity | Order and outbox commit or roll back together | Pre-commit failure injection and DB query |
| Messaging | Schema-valid event sent/received via broker | Kafka Testcontainers, serializer, consumer-side observation |
| Idempotency | Duplicate request/event causes no duplicate side effects | Replay same ID in scenario, assert side effects |

**A response snapshot alone does not prove** status, commit, outbox, broker acks, transaction isolation, or consumer logic. A unit test with a mocked service can return the entire golden response accurately without writing a single row to the database.

### Do Not Write Expectations from Bad Output and Compare Against Itself

Test anti-pattern:

```java
String actual = http.getForObject("/orders/123", String.class);
Files.writeString(expectedPath, actual);
assertThat(Files.readString(expectedPath)).isEqualTo(actual);
```

This snippet **always generates expectations from actuals on every test run**, losing all regression-detection value. Tests must never update goldens during normal test execution. If tooling supports an `updateSnapshots` mode, run it only in local workflows preparing reviewed candidate changes, never inside CI gates.

## 4. Scoping Snapshots: Small Enough to Be Stable, Large Enough to Catch Bugs

A sensible golden represents a payload at **a boundary with a clear contract**:

- API JSON response after separating volatile fields to assert independently.
- Versioned producer/consumer event payloads.
- Outbound HTTP request JSON sent to a provider stub when verifying request formation.
- Sorted query results stripped of non-contract fields.

Avoid snapshotting whole Spring application contexts, full stack traces, arbitrary logs, entire database tables, or full response headers without knowing which fields are reliable. Overly broad snapshots cost more to review than the bugs they catch.

### Three Comparison Levels

| Comparison Level | Bugs It Catches | Best Suited When | Risks |
|---|---|---|---|
| **Byte-for-byte** | Whitespace, line breaks, field order, encoding | Digital signatures, canonical wire formats, strict file exports | Noisy diffs if serialization does not guarantee key order |
| **JSON semantic equality** | Missing/extra fields, type/value differences, array order | HTTP JSON responses/events where object key order is irrelevant | Misses formatting shifts if formatting is actually contracted |
| **Partial assertions + schema** | Core fields/constraints, permits optional fields per schema | Very large payloads, controlled evolution | Can miss unexpected or dropped fields if assertions are too loose |

**JSON object key order** normally carries no contract meaning; Jackson's `JsonNode.equals` ignores object field ordering. **JSON array order** remains meaningful when an API returns items sorted by date or priority; do not blindly sort all arrays before comparing.

### Example of a Meaningful Golden

Input fixture:

```json
{
  "requestId": "req-fixture-001",
  "sku": "BOOK-001",
  "quantity": 2
}
```

Expected body (for stabilized fields only):

```json
{
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

If the real response also has `orderId` and `createdAt`, those fields **must not be silently ignored**. Handle them deliberately: (a) assert format/relationships separately, (b) remove them **explicitly** from a copy before golden comparison, and (c) verify the allowed field list to catch unexpected extras/omissions. Never strip `total` simply because it sometimes varies: that is a core business outcome.

## 5. Rules for Selecting Representative Sample Data

A good sample payload set must reflect **requirements and data equivalence classes**:

| Case | Payload/Fixture | Test Question |
|---|---|---|
| Minimal valid | Required fields only | Does the service accept minimal contract requests? |
| Full valid | Includes valid optional fields | Does the server retain and process optional fields properly? |
| Missing field | No `quantity` key | How do validation/error contracts behave? |
| Explicit null | `"quantity": null` | Does it differ from an absent field? |
| Wrong type | `"quantity": "two"` | How do Jackson/conversions react? |
| Unknown enum | `"currency": "XYZ"` | Are unsupported values rejected? |
| Valid boundary | `quantity=1` or confirmed upper bound | Matches limit policies |
| Invalid boundary | `quantity=0` or over upper bound | Rejected with zero side effects? |
| Legacy | Released v1 API/event payload | Does the system still accept v1 as promised? |
| Upstream error | Provider returns `404`/`429`/`503` | Are retries/error mappings right? |
| Unicode | SKUs/names with accents/valid symbols | Encoding and JSON serialization accurate? |

Never invent upper bounds or enums from intuition. Values must follow **contracts and requirement revisions**. A fixture with `quantity=1000` proves nothing about limit enforcement if the system never specified that limit.

### Dynamic Inputs and Static Goldens Need Not Conflict

To prevent request ID collisions across CI jobs, real requests can use `UUID.randomUUID()`. Goldens can still verify stable payload portions after extracting dynamic fields and asserting their relationships separately. Yet **never normalize request IDs in idempotency assertions to the point where wrong returned IDs go undetected**.

## 6. Storage Layout and File Naming So Reviewers Understand Intent

Example structure (no files created during this authoring task):

```text
src/test/resources/
  fixtures/
    http/
      orders/
        v1/create-minimal.json
        v2/create-valid-vnd.json
        v2/create-with-null-currency.json
    provider/
      inventory/available-200.json
      inventory/unavailable-200.json
      inventory/upstream-503.json
    events/
      order-created/v1/valid.json
      order-created/v2/valid.json
  golden/
    http/
      orders/v2/create-accepted-body.json
      orders/v2/invalid-quantity-error.json
    events/
      order-created/v2/serialized-payload.json
    exports/
      orders/v2/daily-summary.csv
```

**Naming rules:**

1. Names reflect `boundary + version + scenario + role`, never `response1.json`.
2. Every golden should have a clear **test owner/requirement** via test name or adjacent docs.
3. Separate `fixture request` from `golden expected response` to avoid updating both unintentionally.
4. Keep legacy payloads separate to test backward compatibility; never overwrite v1 with v2.
5. Commit only **synthetic** or policy-sanitized data; never commit tokens, session cookies, real emails/addresses, or raw production dumps.

### Should Versions Appear in Golden Filenames?

Yes, when contracts have real versions (API v1/v2, event schema v1/v2). Do not bump `golden-v127` for every whitespace or internal assertion edit; expected-file versions do not replace official contract versions. If code and schema keep the same version while requirements shift, record the change ID/revision in PR/traceability so reviewers know why the new baseline is valid.

## 7. Determinism: Sources of Noise and Normalization Policies

In integration tests, several values change without carrying business meaning for **a specific scenario**:

| Value | Why It Changes | Properly Scoped Solution |
|---|---|---|
| New `orderId` UUID | Database/service allocates ID | Assert valid UUID + right relation; normalize copy when comparing stable body |
| `createdAt` | System clock | Inject fixed `Clock`, or assert valid time window |
| `requestId` | Unique fixture per test/CI job | Assert echo/correlation matches input; do not skip comparison |
| PostgreSQL mapped port | Testcontainers allocates dynamically | Never put JDBC URLs/ports in response goldens |
| `traceId`/`spanId` | Observability middleware | Assert format/propagation separately if contracted |
| SQL row order | Missing `ORDER BY` | Query with explicit ordering, or compare as sets if domain specifies unordered |
| Async event order | Schedulers, partitions, consumer concurrency | Correlate by event ID; sort only if contract requires no ordering |
| Prices/exchange rates | Reference data or external service | Lock fixtures per revision/rules; do not drop amount checks |
| Localized messages | Locale/profile | Pin test locale or assert stable contract error code |

### Not Every Dynamic Field May Be Removed

A `createdAt` field might enforce **exact creation timing** or event ordering. Stripping `createdAt` before comparison discards the exact evidence under test. Prefer injecting `Clock.fixed(...)`, asserting the specific instant, or confirming it falls within an allowed window.

**Reviewer rule:** for every field ignored/normalized, tests must explain **why that field is not an oracle for this scenario**, and point to separate tests if it matters elsewhere.

## 8. Choosing a JSON Comparator That Preserves Contracts

Two payloads:

```json
{"status":"ACCEPTED","total":{"amount":250000,"currency":"VND"}}
```

and:

```json
{
  "total": {"currency":"VND","amount":250000},
  "status":"ACCEPTED"
}
```

are usually equivalent **under JSON object semantics**, despite differing key order/whitespace. Yet an overly permissive comparator must **never** overlook changes like:

- `"amount": 250000` turning into `"amount": "250000"` (number to string).
- `"currency": "VND"` turning into `"currency": null`.
- `currency` field deleted.
- Unexpected `debugSecret` or sensitive data leaking out.
- `lineItems` array reordered when the API defines ordering.
- `250000` becoming `250000.01` under an integer-money contract.

### Three Comparator Principles

1. **Strict on fields/types/values** under verification; ignore object key order and formatting only when the contract is indifferent.
2. **Verify critical metadata separately:** HTTP status, Content-Type, business keys, event schema version, correlation IDs.
3. **Auditable canonicalization:** normalize **copies** of observed and expected payloads using the same rules; never modify real data or goldens during test runs.

Exact text comparison suits CSV exports where column order and newlines are contracted, yet proves overly brittle for standard JSON if serializers reorder keys without changing meaning. Conversely, a "contains subset" check can miss wrong or extra fields, requiring an explicit contract rationale.

## 9. JUnit 5: Loading Golden JSON from Classpath and Comparing Deliberately

First, illustrate **read-only** comparison from test resources. Suppose the classpath holds `golden/http/orders/v2/create-accepted-body.json` with reviewed contents:

```json
{
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

The file omits `orderId` because that ID is checked separately. The test removes **only that exact field** from a copy of the response; every other field is compared strictly. Expectations are never written from actuals.

### Helper to Load Goldens and Compare JSON Trees

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import static org.assertj.core.api.Assertions.assertThat;

final class GoldenJson {
    private GoldenJson() {}

    static JsonNode load(ObjectMapper mapper, String resource)
            throws IOException {
        try (InputStream in = Objects.requireNonNull(
                GoldenJson.class.getClassLoader()
                    .getResourceAsStream(resource),
                "Missing golden file: " + resource)) {
            return mapper.readTree(in);
        }
    }

    static void assertBodyWithoutGeneratedOrderId(
            ObjectMapper mapper,
            String responseBody,
            String resource) throws IOException {
        JsonNode parsed = mapper.readTree(responseBody);
        assertThat(parsed.isObject()).isTrue();

        ObjectNode actual = (ObjectNode) parsed;
        JsonNode id = actual.get("orderId");
        assertThat(id).isNotNull();
        assertThat(id.isTextual()).isTrue();
        // Do not ignore ID: check format, and verify DB link in caller.
        java.util.UUID.fromString(id.asText());

        ObjectNode stable = actual.deepCopy();
        stable.remove("orderId");

        JsonNode expected = load(mapper, resource);
        assertThat(stable)
            .as("JSON body must match reviewed golden: " + resource)
            .isEqualTo(expected);
    }
}
```

**Comparator properties:**

- `JsonNode.equals` compares structure and values, ignoring whitespace and JSON object key order; arrays still require matching order.
- The extracted `orderId` must be a string parseable as a UUID; the caller verifies the ID matches the database.
- **Extra fields are caught:** if the body contains `debugSecret`, the copy keeps it and fails golden equality.
- **Missing fields are caught:** if the response loses `total.currency`, comparison fails.
- Nothing creates or edits golden files during test runs.

This is an illustrative helper requiring the project's Jackson/AssertJ/JUnit dependencies. For JSON numbers, numeric equality depends on numeric representation and deserialization settings; if the contract distinguishes integers, decimals, or precision, add explicit type/value assertions rather than assuming a generic comparator enforces all business numeric policies.

### Do Not Over-Normalize

Common mistake:

```java
// Anti-pattern: deleting every varying field until nothing remains to compare.
actual.remove("orderId");
actual.remove("status");
actual.remove("total");
actual.remove("currency");
// Remaining assertion can barely catch any business bugs.
```

If `status` changed due to a requirement, update the expected file after review; if `total.amount` changed due to pricing logic, the test must catch it. Normalization is a **targeted noise-removal tool**, never a way to silence failing tests by dropping requirements.

## 10. HTTP → Spring → PostgreSQL Integration with Golden Checks

The example below starts a **Spring Boot server on a random port**, uses PostgreSQL Testcontainers, and sends requests via `TestRestTemplate`. It checks both the reviewed golden response **and** committed database data, avoiding the "pretty payload, no persistence" trap.

**Hypothetical contract for the example:**

- `POST /orders` accepts `requestId`, `sku`, `quantity`.
- Test SKU has `unit_price=125000`, `currency=VND`.
- With `quantity = 2`, body returns a newly generated `orderId`, `status=ACCEPTED`, `total.amount=250000`, and `total.currency=VND`.
- Migrations create `products(sku,status,unit_price,currency)`, `orders(id,request_id,sku,quantity)`, `outbox_events(aggregate_id,event_type)`.
- External dependencies like the Inventory HTTP API are stubbed per contract or appropriate test config; `OrderService` and repositories are not mocked.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.io.IOException;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiGoldenIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void acceptedOrderMatchesGoldenAndPersists()
            throws IOException {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Given: seed only committed parent/reference data.
        jdbc.update(
            "INSERT INTO products(sku,status,unit_price,currency) " +
            "VALUES (?,?,?,?)",
            sku, "ACTIVE", 125000, "VND");

        // When: execute through real HTTP server and application service.
        ResponseEntity<String> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku,
                   "quantity", 2),
            String.class);

        // Then: HTTP contract + reviewed golden body.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getHeaders().getContentType())
            .isNotNull()
            .satisfies(mediaType ->
                assertThat(mediaType.isCompatibleWith(
                    MediaType.APPLICATION_JSON)).isTrue());

        String body = response.getBody();
        assertThat(body).isNotBlank();
        GoldenJson.assertBodyWithoutGeneratedOrderId(
            mapper, body,
            "golden/http/orders/v2/create-accepted-body.json");

        JsonNode json = mapper.readTree(body);
        UUID orderId = UUID.fromString(
            json.path("orderId").asText());

        // Independent oracle: response ID links to committed row.
        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id=? AND request_id=? AND sku=? AND quantity=?",
            Long.class, orderId, requestId, sku, 2);
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id=? AND event_type=?",
            Long.class, orderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Notes for running for real:** This is illustrative code, not compiled/tested against a specific repository. The project needs Spring Boot Test/JDBC, Jackson, AssertJ, JUnit Jupiter, PostgreSQL JDBC driver, Testcontainers, and a Docker-compatible runtime, plus matching application/controller/service/schema migrations/fixtures. The golden file above must exist in **the project's test resources**, reviewed before the test runs. No sample files were created during this authoring task.

### Boundaries Proven by the Test

| Component | Included in Flow? | Evidence |
|---|---|---|
| HTTP socket to Spring Boot | Yes | `RANDOM_PORT` and `TestRestTemplate` |
| Jackson/Spring MVC/controller | Yes | Request/response bodies traverse web layer |
| Real OrderService and repository | Yes **if no bean overrides** | Post-request DB rows |
| PostgreSQL | Yes | Testcontainers + migrations + JDBC query |
| Outbox write | Yes on happy path | Row linked via `aggregate_id` |
| Real Inventory provider | Unconfirmed | Must state chosen stub or real endpoint |
| Kafka broker/consumer | **Not proven** | Outbox row does not equal Kafka publish |

A happy path with order and outbox rows does not prove **rollback when outbox insertion fails**. To test atomicity, inject a failure **within the same database transaction before commit** and verify zero partial rows remain. If the application runs a background publisher consuming the outbox immediately after commit, synchronize/adjust the oracle to match the real outbox model rather than assuming rows stay forever.

### Why `@DirtiesContext` in the Example?

Spring TestContext can cache application contexts across test classes, whereas `static @Container` managed by the JUnit Testcontainers extension follows class scope. If a cached context keeps using the JDBC URL of a stopped container, subsequent classes may hit `Connection refused`. `@DirtiesContext(AFTER_CLASS)` is used deliberately to avoid reusing this context after the class ends. In large suites, suite-wide container lifecycles can optimize startup time instead of marking every context dirty unnecessarily.

### Never Treat One Golden as the Entire Assertion

Even when the full response matches a golden file, JUnit still must verify status and database state. Conversely, querying only the DB without checking response shape can let breaking JSON contract changes slip through. Oracles **complement** each other.

## 11. Web Slice and Goldens: Valuable Yet Not Full Integration

If you only need to check response mapping, `@WebMvcTest` with a mocked service and sample payloads is cheaper. Example `OrderController` returning `OrderService`'s response:

```java
@WebMvcTest(OrderController.class)
class OrderControllerGoldenTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @MockitoBean OrderService service;

    @Test
    void mapsServiceResultToReviewedJson() throws Exception {
        UUID fixedId = UUID.fromString(
            "11111111-1111-4111-8111-111111111111");
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new CreateOrderResult(
                fixedId, "ACCEPTED", 250000, "VND"));

        String actual = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"fixture-001",
                     "sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andReturn().getResponse().getContentAsString();

        JsonNode parsed = mapper.readTree(actual);
        assertThat(parsed.path("orderId").asText())
            .isEqualTo(fixedId.toString());

        GoldenJson.assertBodyWithoutGeneratedOrderId(
            mapper, actual,
            "golden/http/orders/v2/create-accepted-body.json");
    }
}
```

This snippet illustrates test structure and requires Spring MVC/Mockito imports and the real `CreateOrderResult` type. `@MockitoBean` is available in Spring Framework 6.2+; older Spring Boot projects commonly use `@MockBean`. If the application has security, configure test authentication/CSRF properly rather than disabling security and claiming authorization was verified.

**Valid conclusion for the web slice:** controller/JSON serialization returns the right payload when the mocked service returns a programmed result. **Disallowed conclusion:** the order was written to PostgreSQL or an event reached Kafka. In reports, clearly note the mocked service and excluded database.

## 12. Error Response Snapshots: Stable Without Masking Validation

A golden error response can be helpful when an API guarantees one consistent JSON error schema across endpoints:

```json
{
  "code": "ORDER_INVALID_QUANTITY",
  "message": "Quantity must be at least 1",
  "details": {
    "field": "quantity",
    "rejectedValue": 0
  }
}
```

Distinguish clearly:

- **HTTP status** (e.g., `400`) must be asserted separately; a JSON body golden does not carry HTTP transport status.
- **Error codes** are usually more stable than localized messages. If the message is part of the contract, pin test locale; otherwise focus on code, field, and schema.
- **Correlation IDs** may be dynamic UUIDs: assert format and propagation, normalizing deliberately if included in the body.
- **Stack traces, exception class names, raw SQL** must never leak in public error responses; a new golden showing such fields is a **red flag requiring investigation**, not a detail to accept by default.
- If a bad request is rejected by a security filter before validation, the response may be `401/403` instead of `400`; configure proper principal/CSRF when targeting validation.

An error golden never replaces **no-side-effect tests**: when the API rejects an invalid request, still verify no order/outbox committed if that is a system invariant.

## 13. Event Goldens and Messaging Compatibility

A Kafka payload is unlike an ordinary HTTP response: contract meaning can reside in **topic, key, headers, schema ID, serializer, and payload bytes**. A golden storing only a JSON body can still miss events sent to the wrong topic or with the wrong Kafka key.

Suppose `OrderCreated` v1 and v2 per illustrative contract:

**Golden v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "event-fixture-001",
  "orderId": "order-fixture-001",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

**Golden v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "event-fixture-002",
  "orderId": "order-fixture-002",
  "currency": "VND",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

These two files are intentionally distinct. When the producer upgrades to v2, **never automatically overwrite v1 with v2** while consumers must still accept v1 during the compatibility window.

### Which Layer Should Goldens Live At?

| Test Layer | Golden/Fixture | What It Proves | What It Does Not Prove |
|---|---|---|---|
| Serialization unit/JSON slice | Java event → JSON bytes/tree v2 | Mapper emits hypothetical schema | Kafka key, topic, broker, consumer |
| Producer adapter | Topic/key/headers + serialized value | Adapter builds right record | Broker ack if only mocking producer |
| Kafka Testcontainers producer | Real record read by test consumer | Producer/serializer/broker operate | Downstream consumer business logic if untriggered |
| Kafka Testcontainers consumer | Raw v1/v2 event → real listener | Deserializer/consumer and fixture side effects | API/outbox producer wired end-to-end |
| HTTP → DB → outbox → Kafka → consumer | Request-generated message processed end-to-end | Integrated path observed in test env | Production providers, high load, unexercised failures |

When using **Avro, Protobuf, or JSON Schema**, a pretty-printed JSON file does not replace schema registry subjects/versions, wire framing, or real binary serialization. Test in the actual wire format or verify compatibility with the corresponding schema tooling/policy.

### Event Goldens Differ from Post-Consumer Data Snapshots

A consumer can deserialize an event cleanly yet fail to write projections/notifications due to transaction rollback or idempotency bugs. Therefore, after publishing v1/v2 fixtures via Kafka Testcontainers, **poll side effects by event ID** with a timeout:

```java
// Example assertion after real event was sent through Kafka test broker.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

This snippet uses Awaitility; it requires a real repository/fixture. When testing redelivery, verify **the second delivery was actually processed** before asserting the side-effect count did not increase. A DB snapshot showing one row immediately after the first send **does not** prove the consumer handled the second delivery.

### Dynamic Fields in Events

Event IDs, order IDs, and `occurredAt` may be auto-generated. Two strategies:

1. **Deterministic event factory** with `Clock.fixed(...)` and dedicated test IDs in serialization tests for exact goldens.
2. **Real integration** generating dynamic events while validating ID formats/relationships, cross-checking `orderId` in the event against DB rows, and comparing stable payloads or dedicated schemas.

Never copy a fixed old `eventId` into Kafka integration tests that run repeatedly and accidentally trigger consumer deduplication; reuse the same event ID only **in intentional idempotency scenarios**.

## 14. Golden Files and Contract Versions: Never Update Without Clarifying Requirements

Payload changes fall into distinct groups:

| Change Category | Example | How to Handle Expected |
|---|---|---|
| Valid compatible change | Add optional `discountCode` per v2 contract | Review old consumer acceptance; update golden v2 or schema/optional assertions |
| Breaking change with new version | Change `total.amount` from number to string in API v3 | Create golden v3; retain v2 if still supported |
| Bug fix | Previously miscalculated tax, now right | Cross-check rules; update expected with test proving right value |
| Unintended regression | `currency` field dropped from JSON | **Do not update golden**; fix implementation |
| Non-contract change | JSON key order shifts | No golden update needed if comparator is semantic |
| Noisy dynamic data | `traceId` varies per run | Assert separately, normalize within bounds |
| External provider changed response | Inventory changed staging field | Cross-check contract and manage compatibility; do not immediately "approve" new output |
| DB schema migration | `orders.currency` adds `NOT NULL` | Update fixtures and migration tests; API goldens do not change automatically |

### Four Version Axes Can Differ

A scenario might run PostgreSQL migrations up to V12, HTTP API v2, `OrderCreated` event v1, and requirement revision B. That is completely valid if contracts and deployment plans define it that way.

```text
REQ-ORDER-01 revision B
        |
        +-- API v2 expected golden
        +-- DB migrations through V12
        +-- event schema v1/v2 compatibility fixtures
        +-- Order API integration test + Kafka consumer tests
```

Never name an API golden `v12` simply because DB migrations reached V12. **API, event, database, and requirement versions do not have to move in lockstep.** When a golden changes, the PR must state which axis actually changed.

### Compatibility Is a Requirement, Not an Assumption

Before letting v1 goldens break after v2 launches, confirm:

- Are old clients/consumers still within their support window?
- Can providers deploy before consumers or vice versa?
- Are new fields optional, nullable, or required?
- Do serializers ignore unknown fields or reject them?
- Are there version negotiation mechanisms, separate endpoints, or schema registry compatibility modes?

Updating a v1 event JSON golden to v2 cannot be passed off as proving backward compatibility. Tests must **send raw v1 payloads intact** through the real consumer whenever that requirement exists.

## 15. Reviewed Golden Update Workflow

This is the essence of **"reviewed"**: pipelines must never promote new output to be the new standard merely because an update command succeeded.

```mermaid
flowchart TD
    A["Test detects diff"] --> B{"Payload changed for a valid requirement?"}
    B -->|"No / unclear"| C["Investigate implementation, fixture, comparator"]
    C --> D["Fix bug or confirm requirement"]
    B -->|"Yes"| E["Link requirement + contract version"]
    D --> E
    E --> F["Generate candidate golden locally, no auto-approve"]
    F --> G["Review diff + affected consumers + sensitive data"]
    G --> H{"Reviewer approves new expectation?"}
    H -->|"No"| C
    H -->|"Yes"| I["Commit expected + tests + related schemas/docs"]
    I --> J["CI runs read-only tests and reports PASS"]
```

### Step-by-Step Practice

1. **Capture the failure:** test ID, expected path, actual payload, diff details, and environment (commit, API schema, DB image, profile).
2. **Classify the change:** bug, new requirement, schema evolution, dynamic data, fixture mistake, or comparator mistake.
3. **Consult the authoritative source:** OpenAPI/event schema, acceptance criteria, migration plan, client/consumer compatibility policy; never treat one environment's output as the sole "source of truth".
4. **Fix code or fixtures first:** if caused by a bug, do not touch the golden. If expected output genuinely must change, record the decision.
5. **Generate candidate expected** via tooling locally (never inside CI gates); keep diffs focused.
6. **Review in PR:** someone familiar with the contract/domain must inspect changed fields, types/values/meanings, and affected clients.
7. **Re-run tests:** goldens are read as immutable expectations; verify negative cases and critical data/side effects as well.
8. **Preserve traceability:** PR or commit notes requirement ID, contract version, list of updated goldens, and rationale.

### Diff Explanation Template for Pull Requests

```text
Requirement: REQ-ORDER-04 revision C
Boundary: POST /orders API v2
Golden: golden/http/orders/v2/create-accepted-body.json
Change:
  - total.amount: 250000 -> 240000
  - total.currency: unchanged VND
Reason: approved 4% promotional discount rule
Fixture: BOOK-001 / quantity 2 / promotion P4
Compatibility: response schema types unchanged; old clients still read number
Evidence:
  - API integration test PASS on PostgreSQL
  - negative amount/discount tests PASS
Reviewer: domain/API owner confirmed formula and effective date
Not proven: production Inventory provider / Kafka consumer
```

All IDs/values above are illustrative. The goal is for reviewers to **read diffs in terms of business meaning**, not just "two lines of JSON changed".

### Rules Blocking "Accept All"

- Never run golden update modes inside CI main/PR gates.
- Never automatically commit failing test output as expected.
- Never accept script-driven edits across hundreds of goldens without classifying root causes by group.
- Never delete assertions on critical fields solely to stabilize a snapshot.
- Never update v1 when requirements changed only v2.
- If actuals expose secrets/PII/stack traces, treat that as a **bug to fix**, never add them to goldens.

### What Should Reviewers Inspect?

| Review Area | Specific Question |
|---|---|
| **Requirement/contract** | Was the new value approved? |
| **JSON diff** | Which fields were added/removed/retyped/changed nullability/value? |
| **Behavioral oracle** | Are DB/event/HTTP status and side effects still independently asserted? |
| **Compatibility** | Are v1 consumers, old mobile clients, or partners impacted? |
| **Sensitive data** | Did tokens, cookies, real emails, traces, or credentials leak into the file? |
| **Stability** | Are there random timestamps/UUIDs/ports? Is normalization properly scoped? |
| **Maintainability** | Is the snapshot oversized, noisy, or unclearly named/versioned? |
| **Negative tests** | Were error cases dropped because the new snapshot covers only the happy path? |

Changing a golden edits **test expectations**, so it demands review rigor matching production code changes. For public contracts, API/consumer owners should review whenever changes could be breaking.

## 16. Structuring Readable Diffs Without Hiding Critical Bugs

### Compare JSON Objects Structurally

When expected and actual are both JSON, failure reports should pinpoint paths:

```text
Expected: $.total.currency = "VND"
Actual:   $.total.currency = null
Failure:  type/value mismatch at $.total.currency
```

Libraries such as JSONassert, JsonUnit, AssertJ JSON support, or Jackson tree comparisons help compare and format diffs. **Library options do not replace policy:** decide whether extra fields are allowed, whether array ordering matters, and which dynamic fields may be normalized.

Specifically, "lenient" comparison modes in some libraries ignore extra fields or differing array orders. If the API contract demands **no out-of-schema fields**, choose strict behavior or add assertions/schema validation to catch extras.

### Sort Result Sets Under Right Conditions

A `SELECT * FROM orders` query without `ORDER BY` has **no guaranteed order**. If a snapshot captures a chronologically ordered list of orders, SQL should specify `ORDER BY created_at, id` and tests should verify that exact order. If the contract genuinely defines an unordered set, compare as sets by unique key or sort **a copy** by a stable key before snapshotting.

**Never unconditionally sort `lineItems` arrays:** item ordering may be part of display or payment-processing contracts.

### Pin Time and Formatting

If a response contains `occurredAt` and time zones, inject a real `Clock.fixed(...)` or assert ISO-8601/UTC per contract. A snapshot defaulting to a laptop's local time zone and breaking in CI is a test-setup bug, not a reason to drop time assertions.

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC);
// Inject into components using Clock; never mutate JVM-wide system clock.
```

If data is generated by PostgreSQL `CURRENT_TIMESTAMP` rather than the application's `Clock`, injecting a Java `Clock` **does not control database time**. In that case, choose an appropriate strategy: fixed fixture timestamps, tolerance windows, or adjusting the time source at the right layer; never assume every timestamp comes from the same clock.

## 17. Sensitive Data, File Sizes, and Retention Lifecycles

Snapshots can accidentally preserve PII, secrets, or internal data from live environments—posing both security and stability risks.

### Never Commit

- `Authorization` tokens, API keys, cookies/session IDs, client secrets.
- Real customer emails, phone numbers, addresses, payment details.
- Production database dumps or full real-user responses.
- Stack traces exposing sensitive SQL/bindings or personal filesystem paths.
- Massive blobs unrelated to the oracle that render diffs useless.

### What to Use Instead?

- **Synthetic fixtures**: customer `customer-fixture-001`, meaningful test SKUs, fake accounts inside test namespaces.
- **Redaction before writing candidates** if forced to capture data from test environments holding sensitive values; confirm redaction does not obscure tested fields.
- **Structured assertions** on tokens/IDs instead of recording real values: assert expected header shape, validity, or correlation where in scope.
- **Version-controlled test resources** for small, purposeful goldens; CI artifacts store actuals/diffs under controlled retention/permissions per policy.

When a sensitive field appears unexpectedly in a public response, the test must **fail**—never "normalize and forget" just to keep the golden tidy. Stripping fields from artifacts and verifying zero data leaks are two separate concerns: enforce assertions or contract validation to block leaks at the boundary.

### When to Avoid Large Goldens?

If payloads span megabytes, contain many independent fields, or evolve schemas frequently, a full-payload golden makes reviews painful. Consider:

1. JSON Schema with constraints plus assertions on core business fields.
2. Goldens for a stable projection: e.g., the public response slice rather than the entire internal entity.
3. Several small goldens for meaningful scenario variants rather than one monolithic snapshot.
4. Contract tests at provider/consumer boundaries plus integration tests for side effects.

Never fall back to checking only `response != null`. The goal is reducing **noise**, not reducing regression detection.

## 18. CI: Goldens Are Immutable Inputs, Actuals Are Evidence to Triage

In normal CI gates, tests read committed goldens from the repository, run real application/dependencies per scope, capture actual payloads, and compare. CI **never** updates goldens to turn builds green.

```mermaid
flowchart TD
    PR["Pull request + reviewed golden"] --> BUILD["Compile / start test environment"]
    BUILD --> RUN["JUnit / Spring / Testcontainers"]
    RUN --> COMPARE["Compare actual vs read-only expected"]
    COMPARE -->|"Equal"| PASS["PASS + test report"]
    COMPARE -->|"Different"| FAIL["FAIL + structured diff"]
    FAIL --> TRIAGE["Triage: bug, requirement, fixture, dynamic noise"]
    TRIAGE --> FIX["Code fix or proposed golden change"]
    FIX --> REVIEW["Human review in PR"]
    REVIEW --> PR
```

### Essentials in the Pipeline

| Aspect | Control |
|---|---|
| **Commit/code version** | Tests and goldens come from the same checked-out revision |
| **Java/build tool** | Matching JDK/toolchain and Maven/Gradle wrapper |
| **DB/broker** | Testcontainers with intentional image versions and available container runtime |
| **Schema** | Real migrations applied before fixtures, except in schema-upgrade tests |
| **Fixtures** | Synthetic data, test-owned IDs, independent of other test ordering |
| **Goldens** | Read-only; missing files must fail loudly, never auto-generate |
| **Comparator** | Strict/semantic/normalization policies defined inside tests |
| **Report** | Class/method, expected path, semantic diff, status, and DB/event oracles |
| **Sensitive data** | Actuals/diffs redacted; artifact access and retention controlled |
| **Parallelism** | Isolated namespaces, topics/groups, request IDs, temp files |

If using Maven Failsafe for integration tests, example command filtering one class in a project **with Failsafe configured**:

```bash
./mvnw "-Dit.test=OrderApiGoldenIT" verify
```

If the project defines a Gradle `integrationTest` task:

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiGoldenIT"
```

These are reference commands only, **not executed during this documentation pass**. Actual package paths/tasks/plugins belong to project configuration. With Maven `verify`, Surefire and earlier lifecycle goals still run; a Failsafe filter does not mean the command executes only one test. Always check test reports to verify selected classes/methods actually ran, not `0 tests` or skipped.

### What Evidence to Save on Failure?

Should include:

```text
Test: OrderApiGoldenIT.acceptedOrderMatchesGoldenAndPersists
Boundary: POST /orders API v2
Golden: golden/http/orders/v2/create-accepted-body.json
Comparator: JSON semantic equality after explicitly removing orderId
Mismatch:
  $.total.currency expected "VND", observed null
Request correlation: it-... (test-generated; truncate/redact if needed)
DB state: 1 order committed, 1 outbox committed
Runtime: PostgreSQL test container + Spring profile test
Action: failure requires triage, not automatic golden update
```

This description is a **report template**, not real test output. If actuals hold tokens or PII, keep only necessary details and redact sensitive values per policy. Never dump full `Authorization` headers or production payloads just to debug a JSON diff.

### Is a Diff Artifact the New Golden?

No. An `actual.json` or structured diff attached by CI is purely **observed evidence**. It must never be treated as approved expected output until requirements/contracts are confirmed, the golden candidate is reviewed, and it is committed via the change process.

## 19. Verified Matrix and Remaining Residual Risks

Snapshot/golden techniques cover only the **shape and values of compared data**. Clearly state what else was or was not verified to avoid misstating coverage.

| Test | Real Dependencies | Golden/Fixture | Evidence | Not Yet Verified |
|---|---|---|---|---|
| `@JsonTest` event v2 | Jackson mapper | Event v2 golden | JSON serialization per slice config | Kafka wire format/broker/consumer |
| `@WebMvcTest` with mocked service | MVC/controller | HTTP response golden | Routing and response mapping when mocked service returns results | Business logic, DB, providers |
| `@DataJpaTest` + PostgreSQL | Repository/JPA/PG | SQL/reference fixture | Mapping/queries/constraints inside test transaction | HTTP/service orchestration, server commit |
| `@RestClientTest` + mock server | HTTP client adapter | Provider response fixture | Adapter request/response mapping | Real external provider and real network |
| `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | HTTP, service, repository, DB | Reviewed response golden | HTTP + payload + committed DB rows | Kafka/Inventory if stubbed/absent |
| Kafka Testcontainers + real consumer | Broker/listener/DB side effects | Raw v1/v2 event fixtures | Deserialization and processing by event ID | API/outbox producer if event sent manually |
| HTTP → DB → Kafka → consumer | All involved test components real | Payload goldens and event oracle | Observed end-to-end business flow | Production providers, heavy load, untested failures |

### Why Can Two Passing Golden Tests Still Fail to Connect API and Database?

For instance, `@WebMvcTest` mocks the service to return expected JSON, while `@DataJpaTest` checks repository queries. Even when both pass, the real `OrderService` might:

- Call the wrong repository or forget to write the outbox.
- Skip idempotency checks.
- Use wrong transaction propagation causing partial commits.
- Map currency wrongly between HTTP DTOs and entities.

An integration test through the **public HTTP entry point** with real service/repository/DB and post-commit data oracles is the missing link. HTTP goldens in that test verify only the response; DB assertions confirm persistence.

### When Are Full Goldens Inappropriate?

A report table with thousands of rows and no guaranteed order is often better verified using SQL aggregates/invariants, representative rows, and schema assertions. When summation accuracy matters, a golden capturing every record makes it easy for reviewers to miss numeric errors. Pick oracles so **critical failures stand out clearly**.

## 20. Anti-Patterns to Catch in Code Review

| Anti-Pattern | Why Dangerous | Alternative |
|---|---|---|
| `write(actual)` before `assertEquals(expected, actual)` | Expected matches actual automatically; catches zero bugs | Read-only goldens in tests |
| Snapshot update command running automatically in CI | Regressions can be machine-approved | Local candidate + human PR review |
| Using production dumps as goldens | PII/secrets, unstable data, unclear oracle | Synthetic fixtures and contract-focused goldens |
| Adding every field to ignore lists after failures | Test loses regression sensitivity | Normalize only volatile fields with rationale |
| Ignoring unknown fields in public responses | Can leak debug/secret fields or breaking changes | Strict JSON/schema and negative tests |
| Sorting all JSON arrays | Masks business ordering bugs | Sort only arrays contracted as unordered |
| Comparing raw JSON strings when key order is irrelevant | Noisy diffs from serialization | Semantic JSON tree equality |
| Replacing v1 goldens with v2 | Loses regression checks for old clients/consumers | Retain per-version goldens during compatibility window |
| Reusing one fixed event ID across all CI runs | Consumer deduplication causes false passes or skipped work | Unique event IDs; reuse only in replay scenarios |
| Snapshotting response and claiming DB committed | HTTP body does not prove persistence | Query DB by correlation/order ID post-request |
| Event JSON golden used to claim Kafka works | Serializer/broker/listener untested | Kafka Testcontainers test with side effects |
| Not asserting status/headers | Body matches while `200` replaces `201` still passes | Assert transport contract separately |
| Oversized goldens changing thousands of lines | Reviewers struggle to spot wrong diffs | Split by contract/scenario and use projections |
| Goldens keeping only "easy-to-stabilize" fields | Drops critical business fields from oracle | Assert business values via golden or dedicated checks |
| Testing serialization only of DTO v2 | Does not prove consumer supports raw v1 | Retain raw v1 payloads and consumer integration tests |

### Are Golden Changes Accompanying Production Code Changes Suspicious?

Not by default. When requirements legitimately change, both implementation and expectations must change. Still, reviewers must distinguish:

- **New code right, new golden right:** backed by approved requirements and evidence.
- **New code wrong, golden "chasing" code:** tests lose value.
- **Old code wrong, old golden wrong:** fixing both needs regression tests reflecting the new rule.
- **Golden changed due to noise:** fix fixture/comparator rather than casually altering the contract.

Thus, a golden diff is **a signal requiring inspection**, never a routine rubber-stamp Approval.

## 21. Hands-On Exercise: Reviewing Goldens for the Orders System

**Context:** Orders API v2 receives `POST /orders`, checks Inventory, writes `orders` and `outbox_events` on PostgreSQL. Event `OrderCreated` v2 is sent over Kafka. The API guarantees:

- `status = ACCEPTED` when an order is validly created.
- `quantity=2`, unit price 125,000 VND ⇒ total 250,000 VND.
- `orderId` is a fresh UUID, returned in the response and matching the DB row.
- On invalid quantity, return HTTP `400`, commit no order/outbox.
- Event carries matching `eventId` and `orderId`; consumers emit no duplicate notifications on redelivery.

### Task A — Classify Three Files

Given three JSON files:

```text
create-request.json:
  {"requestId":"req-demo","sku":"BOOK-001","quantity":2}

inventory-available.json:
  {"available":true}

create-response.json:
  {"status":"ACCEPTED","total":{"amount":250000,"currency":"VND"}}
```

Identify which file is the input fixture, which is the HTTP stub response, and which is the golden expected output. Rename/organize their paths by boundary, version, and purpose.

**Hint:** the first two are precondition/provider-substitution data; the last qualifies as a golden only after review against the API v2 contract.

### Task B — Golden with Dynamic Fields

Actual response:

```json
{
  "orderId": "84b6c3a2-e57c-4a08-b7e9-09e3b6fcb643",
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

Write assertions verifying:

1. HTTP status is `201` with contract Content-Type.
2. `orderId` is a valid UUID.
3. Body after extracting only `orderId` matches golden stable fields without ignoring extra fields.
4. `orderId` links accurately to committed `orders.id` and `outbox_events.aggregate_id`.

**Prohibited:** removing `status`/`total` from comparison or auto-updating expected from actual.

### Task C — Review Two Diffs

**Diff 1:**

```text
$.total.amount
  expected: 250000
  actual:   240000
```

**Diff 2:**

```text
$.total.currency
  expected: "VND"
  actual:   null
```

Suppose a new requirement revision introduces a 4% discount for BOOK-001, yet **never changes currency**.

Conclude: Diff 1 can be a valid change **only after** confirming discount preconditions/fixtures and the 4% math; Diff 2 is a regression requiring a fix and must not be approved. Document the rationale on the PR and add a negative test for null currency if required by contract.

### Task D — Event Compatibility

Producer v2 adds `currency` to `OrderCreated`. A v1 client remains inside the compatibility window.

1. May `events/order-created/v1/valid.json` be overwritten with v2?
2. Which test proves the new consumer accepts raw v1 payloads?
3. Does a JSON v2 golden prove Kafka topic/key/headers are right?
4. When events have dynamic `occurredAt`, should you inject `Clock` or assert separately? Answer per time contract.

**Hint:** keep the v1 fixture; send raw v1 through consumer tests with Kafka Testcontainers; event JSON alone does not verify topic/key/broker; pick clock/assertions per actual requirements.

### Task E — Design the PR Workflow

Write a short PR description covering:

```text
Requirement/contract version:
Golden paths affected:
Changed fields and old -> new values:
Fixture scenarios:
Reason and compatibility impact:
Test evidence (HTTP, DB, Kafka if relevant):
Fields normalized/ignored and why:
Sensitive-data check:
Reviewer responsible for sign-off:
Residual risk:
```

**Passing criteria:** a reviewer can understand **why expectations changed** without running code, distinguish bugs from legitimate changes, and see which residual risks remain unproven.

## 22. Review Checklist for Sample Payloads, Snapshots, and Golden Files

- [ ] Input fixtures, provider stubs, actual snapshots, and expected goldens separated clearly.
- [ ] Goldens trace back to clear contracts/requirements and scenarios, not merely latest output.
- [ ] Filenames and paths reflect boundary, version, behavior, and role.
- [ ] Separate goldens exist for API/event versions still under compatibility support.
- [ ] Every normalized/ignored field has a documented reason and dedicated assertion where needed.
- [ ] Dynamic UUIDs/correlation IDs, timestamps, and ports neither cause flakiness nor go unchecked wrongly.
- [ ] JSON comparators stay strict on meaningful fields/types/values and array ordering.
- [ ] **Absent** fields, `null`, and wrong-type values distinguished per contract.
- [ ] HTTP statuses, headers, and validation asserted separately where needed.
- [ ] Raw pretty-print diffs avoided when object key order is not part of the contract.
- [ ] Goldens never auto-generated/updated in normal test runs or CI gates.
- [ ] PRs carry focused diffs, requirement IDs, rationale, and authorized reviewers.
- [ ] Breaking changes checked for backward/forward compatibility.
- [ ] Event goldens never treated as proof of Kafka publish/consume.
- [ ] Response goldens never treated as proof of committed transactions.
- [ ] PostgreSQL/JPA tests use the real database engine when SQL, constraints, or transactions are in scope.
- [ ] HTTP integration uses public entry points, isolated fixtures, and post-commit DB queries.
- [ ] Async consumer tests use dedicated event IDs, bounded polling, and side-effect oracles.
- [ ] Snapshots contain zero secrets/PII, production dumps, or sensitive stack traces.
- [ ] CI actual/diff artifacts have proper access controls, redaction, and retention.
- [ ] CI actually executes intended tests (not 0 tests/skipped) and never auto-approves snapshots.
- [ ] Reviews explicitly document verified scope and remaining out-of-scope risks.

## 23. Summary

Managing sample payloads, snapshots, and reviewed golden files is **managing what counts as right expectations**, not merely saving JSON from a single test run. Sample payloads supply representative data, fixtures set up preconditions, snapshots capture output shapes, and reviewed goldens serve as part of the oracle. **A golden is trustworthy only when independent of the output under test and updated via contract analysis, never via an "accept all" button.**

In integration testing, pair goldens with assertions at the right boundaries: Spring MVC/Jackson for HTTP payloads, PostgreSQL Testcontainers for persistence and transactions, Kafka Testcontainers for event producers/consumers, plus isolated fixtures and IDs for stable CI repeatability. Final results must answer two questions: **"Which values were verified right?"** and **"Which interactions remain unproven?"**.
