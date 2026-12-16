# Parameterized Tests for Verifying Variants of the Same Integration

> **Chapter:** JUnit and Build  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

## Learning Objectives

After this lesson, you can:

1. Identify **multiple variants of the same integration flow** and distinguish them from behaviors that belong in separate tests.
2. Use JUnit Jupiter's `@ParameterizedTest` with `@ValueSource`, `@CsvSource`, `@MethodSource`, and other appropriate argument sources.
3. Build a matrix covering inputs, preconditions, and expected outcomes across **HTTP, services, PostgreSQL, and messaging**.
4. Use Spring TestContext and Testcontainers to keep real dependencies while creating **isolated fixtures/cleanup per parameterized invocation**.
5. Design per-invocation names, limit combinatorial explosion, report failures clearly, and configure Gradle/CI so every variant is traceable.

## 1. The Problem: One Integration, Many Input Datasets

Consider an order creation API:

```text
POST /orders
  -> Spring MVC validation
  -> OrderService
  -> InventoryService
  -> JPA/JDBC
  -> PostgreSQL
```

Business rules specify: a customer orders with `quantity > 0`; if sufficient stock exists, the system reserves stock and returns `201 Created`. If `quantity <= 0`, the request is rejected for invalid input. If the request exceeds available stock, the system rejects it for insufficient inventory. With a fixture holding 3 items, we want to verify at least these variants: quantities `1`, `3`, `4`, `0`, and `-1`.

You could write five nearly identical `@Test` methods, but that duplicates database setup, API calls, and state queries. **Parameterized tests** let JUnit run **the same test method multiple times**, passing a different argument set on each run and reporting every run as a separate invocation.

The goal is not merely fewer lines of Java. More importantly, it forces every variant of **the same integration contract** through the same real flow and the same consistent set of assertions.

### What Counts as "The Same Integration"?

Scenarios suitable for parameterization typically share:

- **Same entry point:** e.g., all call `POST /orders`.
- **Same real boundary:** controller → service → repository → PostgreSQL.
- **Same fixture shape:** only values such as quantity, balance, status, or input category vary.
- **Same evidence type:** HTTP status, created row counts, inventory changes, event contents.
- **Same cleanup rules:** each run can prepare and clean up data independently.

Conversely, "successful order placement," "Kafka consumer handling duplicate events," and "payment provider timeout" may belong to one business journey yet differ in **entry points, dependencies, and observation mechanisms**. Split them into separate tests instead of stuffing a massive matrix into one method.

## 2. From Business Requirements to a Variant Table

Before choosing annotations, write out the outcome table to prove. Assume the business rules under test are:

- Each run uses a dedicated SKU with `available = 3` and `reserved = 0`.
- Success returns `HTTP 201`, creates exactly one order and one reservation, and decreases available stock by the ordered quantity.
- `quantity <= 0` returns `HTTP 400`; `quantity > available` returns `HTTP 409`.
- Rejections create no order or reservation and leave inventory unchanged.
- HTTP requests process synchronously until the database transaction commits. Messaging is outside the scope of this first example.

| Variant Name | `quantity` | Expected HTTP | New Orders | Final `available` | Final `reserved` |
| --- | ---: | --- | ---: | ---: | ---: |
| Order 1, in stock | 1 | `201 Created` | 1 | 2 | 1 |
| Order full stock | 3 | `201 Created` | 1 | 0 | 3 |
| Exceed stock by one | 4 | `409 Conflict` | 0 | 3 | 0 |
| Zero quantity | 0 | `400 Bad Request` | 0 | 3 | 0 |
| Negative quantity | -1 | `400 Bad Request` | 0 | 3 | 0 |

This table represents an **example hypothetical contract**, not a mandatory rule for all APIs. A project may use `422 Unprocessable Entity` or a different error payload. When implementing, derive expected values from the real contract rather than altering production code to match an example.

**Key point:** a valid variant test must verify **both the HTTP response and PostgreSQL state**. Asserting only HTTP status codes can miss bugs that double-deduct stock or persist orders despite rejecting the request.

## 3. How JUnit Jupiter Executes Parameterized Tests

JUnit Jupiter provides `@ParameterizedTest` in the `junit-jupiter-params` module. Each argument tuple provided by a source generates **one invocation** of the same method.

```mermaid
flowchart LR
    Sources["Argument source<br/>ValueSource / CsvSource<br/>MethodSource"] --> Runner["JUnit Jupiter"]
    Runner --> A["Invocation #1<br/>isolated fixture"]
    Runner --> B["Invocation #2<br/>isolated fixture"]
    Runner --> C["Invocation #3<br/>isolated fixture"]
    A --> Boundary["Same HTTP → service → DB flow"]
    B --> Boundary
    C --> Boundary
    Boundary --> Evidence["Assert outcomes against<br/>each case's expected values"]
```

Under JUnit Jupiter's default `PER_METHOD` lifecycle:

1. JUnit creates a new test instance per invocation.
2. `@BeforeEach` runs before **each** invocation.
3. The test method receives the corresponding arguments.
4. `@AfterEach` runs after **each** invocation, even when assertions fail, following standard teardown behavior.
5. `@BeforeAll`/`@AfterAll` run at class scope, not per case.

Spring TestContext normally **reuses the Spring application context** within the same test class. Distinguish two lifecycles: **test invocations and data fixtures** can be created fresh each time, whereas **Spring contexts and containers** usually live across multiple invocations. Parameterized tests do not automatically reset databases, Kafka topics, HTTP stubs, or caches.

### What Is Shared vs. What Must Be Refreshed

| Component | Typical Lifespan | How to Handle |
| --- | --- | --- |
| JUnit test instance | Fresh per invocation under default `PER_METHOD` | Holds per-case request keys/SKUs; avoid case-dependent static state |
| `@BeforeEach`/`@AfterEach` | Runs per invocation | Seed/clean fixtures using unique keys |
| Spring application context | Cached per class / compatible classes | Do not assume properties/beans are recreated per parameter |
| Testcontainers `static @Container` | Typically class-scoped with JUnit extension | Share DB engine; per-case fixtures must still be isolated |
| HTTP stub server | May live across the class | Reset stub mappings and request journals per case |
| Kafka consumer/topic | May outlive a single invocation | Use unique `eventId`/correlation IDs or separate topics/groups when needed |

When parallel execution is enabled, per-invocation test instances and fixtures alone are not enough if global tables/state are shared. Tests mutating the same resource need partitioning, proper locks, or intentional sequential execution.

## 4. Choosing the Right Argument Source

| Source | When Appropriate | Example | Limitations |
| --- | --- | --- | --- |
| `@ValueSource` | One simple parameter type, short fixed set | Invalid quantities: `0`, `-1` | Cannot directly express multiple expected columns |
| `@CsvSource` | A few scalar parameters, one row per case | `quantity,expectedStatus` | Hard to read with many columns or strings with commas/quotes |
| `@CsvFileSource` | Relatively large data matrix maintained in test resources | Many error codes/boundary values | Requires real file on classpath, encoding and fixture versioning |
| `@MethodSource` | Cases with objects, enums, complex expected structures | `OrderCase` holding quantity, status, and DB state | Requires managing data types and case names manually |
| `@EnumSource` | All or a subset of enum constants | Order statuses/payment event types | Avoid asserting one assumed rule across semantically different states |
| `@NullSource`, `@EmptySource`, `@NullAndEmptySource` | Missing or empty names, headers, strings/collections | `customerId = null`/`""` | Cannot apply `@NullSource` directly to primitive parameters like `int` |
| `@ArgumentsSource`/`ArgumentsProvider` | Complex case sources reused across multiple classes | Cases read from a fixture generator | Can over-abstract for just a handful of cases |

Small example checking only invalid inputs, with HTTP/fixtures prepared in the same test class:

```java
@ParameterizedTest(name = "quantity={0} must be rejected")
@ValueSource(ints = {0, -1})
void rejectsNonPositiveQuantity(int quantity) {
    // Call real HTTP with an isolated fixture.
    // Assert HTTP 400 and unchanged database.
}
```

Two-column example:

```java
@ParameterizedTest(name = "quantity={0} → HTTP {1}")
@CsvSource({
    "0, 400",
    "-1, 400",
    "4, 409"
})
void rejectsInvalidOrUnavailableQuantity(
        int quantity, int expectedStatus) {
    // Fixture has 3 available items.
    // Assert status.value() == expectedStatus and DB unchanged.
}
```

Use `@CsvSource` only while expressions stay readable. A ten-column CSV row like `true,false,0,1,null,...` is hard to review and easy to misalign. For multi-assertion scenarios, use a named data type.

### Watch Out for `null` and Empty Strings

In JUnit Jupiter, `@CsvSource` has specific parsing rules for omitted values, quoted empty strings, and null tokens; configure `nullValues`/`emptyValue` as appropriate and verify actual parsed results. For primitive integers, `null` is invalid. When testing missing fields in request bodies, constructing a `Map`/DTO in `@MethodSource` makes **missing field**, **null field**, **empty string**, and **numeric zero** unambiguous.

## 5. Complete Scoped Example: HTTP → Service → PostgreSQL

### 5.1. Example Scope and Preconditions

Assume a Spring Boot application has:

- Endpoint `POST /orders` accepting JSON with `requestKey`, `sku`, `quantity`.
- `orders(id, request_key, sku, quantity, ...)` storing orders on success.
- `inventory(sku, available, reserved)` tracking available and reserved quantities.
- `reservations(order_id, sku, quantity)` storing per-order reservations.
- The application service updates these tables in one PostgreSQL transaction and commits before returning `201`.
- Out-of-scope background workers are configured appropriately in the test profile; schemas/migrations are ready before cases execute.

Under these assumptions, a test class using `@MethodSource` expresses named cases and explicit expected state:

```java
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderQuantityVariantsIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    private String sku;
    private String requestKey;

    // Java 17 record: each case carries both inputs and expected outcomes.
    record OrderCase(
            int quantity,
            HttpStatus expectedStatus,
            int expectedOrders,
            int expectedAvailable,
            int expectedReserved) {}

    static Stream<Arguments> orderCases() {
        return Stream.of(
                Arguments.of("order 1 item",
                        new OrderCase(1, HttpStatus.CREATED, 1, 2, 1)),
                Arguments.of("order all 3 items",
                        new OrderCase(3, HttpStatus.CREATED, 1, 0, 3)),
                Arguments.of("exceed available stock",
                        new OrderCase(4, HttpStatus.CONFLICT, 0, 3, 0)),
                Arguments.of("zero quantity",
                        new OrderCase(0, HttpStatus.BAD_REQUEST, 0, 3, 0)),
                Arguments.of("negative quantity",
                        new OrderCase(-1, HttpStatus.BAD_REQUEST, 0, 3, 0))
        );
    }

    @BeforeEach
    void prepareFreshFixture() {
        sku = "IT-" + UUID.randomUUID();
        requestKey = UUID.randomUUID().toString();

        jdbc.update("""
                insert into inventory (sku, available, reserved)
                values (?, 3, 0)
                """, sku);
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("orderCases")
    void handlesOrderQuantityVariants(
            String displayName, OrderCase scenario) {

        var response = http.postForEntity(
                "/orders",
                Map.of("requestKey", requestKey,
                       "sku", sku,
                       "quantity", scenario.quantity()),
                Map.class);

        // Evidence at the HTTP boundary.
        assertThat(response.getStatusCode())
                .isEqualTo(scenario.expectedStatus());

        // Post-commit evidence in real PostgreSQL.
        Integer orderCount = jdbc.queryForObject("""
                select count(*) from orders where request_key = ?
                """, Integer.class, requestKey);
        assertThat(orderCount).isEqualTo(scenario.expectedOrders());

        Map<String, Object> stock = jdbc.queryForMap("""
                select available, reserved from inventory where sku = ?
                """, sku);
        int available = ((Number) stock.get("available")).intValue();
        int reserved = ((Number) stock.get("reserved")).intValue();

        assertThat(available).isEqualTo(scenario.expectedAvailable());
        assertThat(reserved).isEqualTo(scenario.expectedReserved());
        assertThat(available).isGreaterThanOrEqualTo(0);
        assertThat(reserved).isGreaterThanOrEqualTo(0);
        assertThat(available + reserved).isEqualTo(3);

        Number quantityHeld = jdbc.queryForObject("""
                select coalesce(sum(quantity), 0)
                from reservations where sku = ?
                """, Number.class, sku);
        assertThat(quantityHeld).isNotNull();
        assertThat(quantityHeld.intValue())
                .isEqualTo(scenario.expectedReserved());
    }

    @AfterEach
    void cleanupFixture() {
        // Delete only this invocation's data, respecting FK order.
        if (requestKey != null) {
            jdbc.update("""
                    delete from reservations where order_id in
                    (select id from orders where request_key = ?)
                    """, requestKey);
            jdbc.update(
                    "delete from orders where request_key = ?", requestKey);
        }
        if (sku != null) {
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
```

**Application notes:** This is an **illustrative template tied to assumed contracts/schemas**, not a snippet to paste into any repository and expect to run unchanged. Adapt request DTOs, error mappings, migrations, security, table/column names, background worker toggles, and cleanup for your real project. The class keeps the default `PER_METHOD` lifecycle—without `@TestInstance(PER_CLASS)`—to avoid sharing per-invocation fields.

### 5.2. Explaining the Technical Decisions

1. **Use `@MethodSource` for multi-dimensional expectations.** `OrderCase` names every field, helping reviewers tell inputs apart from expected outcomes. A `static` method source aligns with the default lifecycle.
2. **Each invocation owns its fixture.** `@BeforeEach` generates unique `sku` and `requestKey`; even though Spring context/PostgreSQL container are shared, data is never implicitly shared.
3. **Preserve the real integration boundary.** `@SpringBootTest(RANDOM_PORT)` starts the HTTP server; `TestRestTemplate` goes over HTTP; `@ServiceConnection` connects to the real PostgreSQL container.
4. **Verify side effects beyond the response.** The test cross-checks order count, available stock, reserved stock, and total reservation sum. These assertions catch bugs like "returns 201 without reserving stock" or "returns 409 while still deducting inventory."
5. **Scoped cleanup.** `@AfterEach` deletes by created keys in foreign-key order for the assumed schema. Expand cleanup if the app also writes outbox, audit, or related tables.
6. **Separate lifecycles.** `@DirtiesContext(AFTER_CLASS)` evicts the Spring context from cache after the class to prevent reusing a datasource pointing to a stopped class-scoped container; this can slow large suites, where an aligned shared-container lifecycle may be preferable.

### 5.3. Why Not Put `@Transactional` on the HTTP Test Method?

With `RANDOM_PORT`, HTTP requests are handled in a separate server thread/transaction. A transaction on the JUnit method, if any, **does not roll back data committed by the server**. Moreover, an uncommitted test transaction holding locks on seeded fixtures can block the real request.

The example uses `JdbcTemplate` in standard auto-commit mode to seed fixtures before the HTTP call, then reads committed state and cleans up separately. For complex multi-table fixtures, use an explicit setup transaction that **commits before issuing the HTTP request**. When testing transaction/rollback boundaries, write dedicated scenarios instead of hiding behavior behind `@Transactional`.

## 6. Test Data Represents Variants of *Behavior*, Not Just Inputs

A solid matrix should cover at least these groups when relevant to business requirements:

| Category | Example | Integration Risk |
| --- | --- | --- |
| **Nominal value** | `quantity=1` | JSON → service → DB mapping |
| **Valid lower bound** | `quantity=1` when min=1 | Off-by-one `>`/`>=` bugs |
| **Valid upper bound** | `quantity=available` | Stock checking and transaction logic |
| **Out of bounds** | `quantity=available+1` | Improper rollback or overselling |
| **Invalid input** | `0`, `-1` | Validation layer and zero side effects |
| **Missing/mismatched types** | Missing field, null field, string instead of number | JSON binding/validation and error payload |
| **Dependency state** | DB unique constraint, HTTP 503, broker unavailable | Error mapping, retries, compensation |
| **Replay/idempotency** | Re-sending same key/same payload | Preventing duplicate side effects |

You do not need to cram everything into one method. For instance, a replay scenario needs **two requests** in one invocation; it belongs in its own parameterized test for replay variants, or a standalone test if there is only one case. DB failure scenarios needing fault injection or dedicated setups can also have their own tests.

### Example: Parameterizing Replay While Respecting the Contract

Suppose the API distinguishes replays via `idempotencyKey`:

| Second Call | Expected | Evidence to Verify |
| --- | --- | --- |
| Same key, same payload | Returns prior result per contract | Same order ID, single order/reservation |
| Same key, different payload | Rejected per contract | No new side effects |
| Different key, same payload | New business request (if stock permits) | Corresponding order and reservation counts |

These three cases follow a **two-step action sequence** unlike single-request tests. They can use a separate `@MethodSource` with a `ReplayCase` type and tailored assertions; do not shoehorn a `boolean shouldReplay` column into the initial `quantity` test.

## 7. Parameterized Tests with HTTP Clients, Messaging, and External Dependencies

### 7.1. Real HTTP Client + Parameterized WireMock Responses

To verify how `PaymentHttpClient` handles various provider responses, use an HTTP stub server whose mappings reset **per invocation** while running the application's real HTTP client:

| Stub Returns | Client/Service Expectation | Evidence |
| --- | --- | --- |
| `200` with `AUTHORIZED` | Saves approved status | Verify request + committed DB state |
| `402`/`422` with contracted business error | Declined status | No successful payment state saved |
| `429` with retry policy | Bounded retries | Verify actual HTTP request count at stub |
| `503` | Proper error mapping/compensation | No duplicate charge attempts or corrupted orders |
| Response slower than timeout | Proper timeout/fallback | Test finishes before appropriate deadline, no hang |

```java
// Snippet inside a test class already holding WireMockServer paymentStub:
@ParameterizedTest(name = "payment HTTP {0}")
@ValueSource(ints = {429, 500, 503})
void handlesRetryableResponses(int providerStatus) {
    paymentStub.resetAll(); // Critical for each invocation.
    paymentStub.stubFor(post(urlEqualTo("/charges"))
            .willReturn(aResponse().withStatus(providerStatus)));

    // Call real HTTP/client to the stub; verify outcome and retry policy
    // per the app's real contract without assuming 429/500/503
    // all retry the exact same number of times.
}
```

If each HTTP status requires different handling, `@MethodSource` should provide `providerStatus`, `expectedRetryCount`, and `expectedDomainState`. Belonging to the HTTP error family does not imply identical retry rules.

### 7.2. Kafka/Consumers: Vary the Messages, Not the Real Broker

For message consumer testing, an argument source might provide:

- Valid event at the current schema version.
- Event missing a required field.
- Outdated/incompatible schema version event.
- Duplicate `eventId` event.
- Valid event arriving late or out of version order.

Each invocation prepares its own `eventId` and `correlationId`, sends a record via a real Kafka broker (e.g., Testcontainers), and awaits downstream side effects with bounded polling. Avoid fixed `Thread.sleep` or asserting "handler called exactly once" when the system guarantees at-least-once delivery.

Example wait condition:

```java
// orderId and expectedVersion are provisioned uniquely per invocation.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
        assertThat(
                readModelRepository.findVersionByOrderId(orderId))
                .isGreaterThanOrEqualTo(expectedVersion));
```

This is an **illustrative snippet**: configure Awaitility, repositories, publishers, and consumer readiness in real tests. When an event is rejected per contract, assertions should inspect the dead-letter queue or corresponding error state rather than applying the same convergence check to every variant.

### 7.3. Separate Failure Variants That Risk Corrupting the Environment

Do not parameterize **stopping a PostgreSQL container** and restarting it mid-invocation inside the same Spring context if later invocations reuse the old connection pool. Variants altering dependency topology/lifecycle belong in **separate test classes/contexts** or require strong isolation around setup/teardown. Parameterized tests shine when boundary infrastructure stays stable and case state resets cleanly within the same environment.

## 8. Build and JUnit Jupiter Configuration

### 8.1. Gradle Kotlin DSL (Example)

A Spring Boot Gradle project can declare test dependencies as follows, with versions managed by an appropriate Spring Boot dependency management/BOM:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

`spring-boot-starter-test` normally brings in JUnit Jupiter, including `@ParameterizedTest` support; without the starter, declare `org.junit.jupiter:junit-jupiter-params` aligned with your JUnit Jupiter engine version. Do not mix incompatible JUnit API/engine/params versions.

Example run:

```powershell
./gradlew test --tests "*OrderQuantityVariantsIT"
```

This command only shows class filtering **once the class is discovered by the Gradle test task**. Many projects place integration tests in a separate source set/task such as `integrationTest`; in that case run the project's real task and place dependencies/lifecycles on the right source set. Do not assume every class ending in `IT` is automatically included if the build filters patterns.

### 8.2. Maven

In Spring Boot Maven projects, `spring-boot-starter-test` (`test` scope), `spring-boot-testcontainers`, and Testcontainers test dependencies provide the equivalent stack. Maven Surefire or Failsafe must run on JUnit Platform with discovery patterns matching test classes. When class names end in `IT`, many setups use Failsafe in the `integration-test` phase; verify the test executes in the right phase rather than merely compiling.

**Practical verification:** when running the build, CI must record **five invocations** for the example (not just one method name) and report exactly which variant failed. If expected invocations do not appear in reports, inspect annotations, argument sources, naming rules, source sets, and test filters before concluding tests "ran."

### 8.3. Invocation Names Make CI Results Readable

`@ParameterizedTest(name = "[{index}] {0}")` with the case name as the first parameter yields names like:

```text
OrderQuantityVariantsIT
  [1] order 1 item                PASSED
  [2] order all 3 items           PASSED
  [3] exceed available stock      PASSED
  [4] zero quantity               PASSED
  [5] negative quantity           FAILED
```

When the last variant fails, readers can immediately trace the input, expectation, and related DB queries. Using stable case codes like `QTY_NEGATIVE` in display names also makes historical comparisons across builds easier.

## 9. Common Mistakes

| Mistake | Why It Causes Errors or Misleading Signals | Better Practice |
| --- | --- | --- |
| Stuffing everything into a 12-column `@CsvSource` | Hard to read, easy to swap expected columns | Use a `record`/`@MethodSource` with named fields |
| Sharing the same `requestKey`/SKU across invocations | Later cases depend on earlier cases' data | Generate unique fixtures/keys in `@BeforeEach` |
| Assuming `@ParameterizedTest` resets Spring context/DB | JUnit creates fresh invocations, but dependencies are shared | Scoped cleanup, reset HTTP stubs/broker state |
| Asserting only HTTP status | DB can mutate incorrectly even with the right HTTP code | Assert post-commit business state |
| Using `@Transactional` on HTTP tests for cleanup | Server thread requests may already commit | Explicit cleanup or dedicated database/schema |
| Reusing a static `Map` request mutated per case | Parallel runs or other tests see stale data | Create a fresh DTO/Map per invocation |
| Sharing one expected outcome across all `4xx/5xx` | Errors have distinct semantics and retry policies | Include expected status/retry/state per case |
| Stopping/restarting containers inside one parameterized method | Spring context holds old connections/clients | Separate classes/contexts or manage lifecycles independently |
| Using fixed sleeps to wait for Kafka | Flaky under heavy CI load, slow on fast machines | Bounded polling by event/correlation ID |
| Running huge unjustified combinations | Slow suites, hard diagnostics, redundant cases | Use equivalence classes, boundary analysis, pairwise where appropriate |
| Treating "green test method" as "all cases green" | Argument source might fail discovery or be filtered | Check invocation counts in JUnit/CI reports |
| Using `@TestInstance(PER_CLASS)` with uncontrolled mutable fields | Data leaks across invocations, especially in parallel | Keep `PER_METHOD` or isolate state carefully |

## 10. Designing Deep Matrices Without Combinatorial Explosion

Suppose `POST /checkout` depends on four factors:

```text
paymentResult = {APPROVED, DECLINED, TIMEOUT}
quantity      = {1, 3, 4}
idempotency   = {NEW, REPLAY}
databaseState = {AVAILABLE, CONSTRAINT_CONFLICT}
```

The Cartesian product creates `3 × 3 × 2 × 2 = 36` combinations. Not all combinations are meaningful; e.g., payment timeouts can happen before/after commit, and replays require **an earlier request** to establish state. Generating matrices via nested loops without clear preconditions yields complex tests with weak evidence.

A sensible selection strategy:

1. **Use equivalence partitioning** for inputs: nominal valid, valid boundaries, out-of-bounds, invalid.
2. **Prioritize high-risk paths**: duplicate charges, transaction rollbacks, Kafka duplicates, and concurrency.
3. **Separate scenarios with distinct sequences**: replay/retry or compensation needs separate steps/fixtures.
4. **Put cases into `@MethodSource`** with descriptive names and expected state rather than brute-forcing every combination without reason.
5. **Check boundary coverage**: does every case cross the real dependencies under verification and observe post-boundary state?

Depending on the domain, pairwise testing can help reduce combinations across independent variables. However, pairwise **does not replace** special edge cases such as race conditions or two combined faults violating an invariant.

## 11. Practice Exercise: Multi-State Enrollment Updates

**Context:** API `POST /enrollments` writes an enrollment to PostgreSQL; on success, it creates an `EnrollmentCreated` outbox row so a relay can publish to Kafka. A learner cannot enroll twice in the same course; closed or full courses do not create enrollments.

**Requirement:** design a `@MethodSource` for variants of **the same HTTP → service → PostgreSQL flow**, with a fresh fixture per invocation.

Assume these rules:

- Course open with 2 seats left: new request returns `201`, creates enrollment and outbox row.
- Course closed: returns `409`, creates no enrollment/outbox.
- Course full: returns `409`, creates no enrollment/outbox.
- Missing `learnerId`: returns `400`, creates no enrollment/outbox.

### Sample Answer Matrix

| Case | Course Open? | Seats Left | `learnerId` | HTTP | New Enrollments | New Outbox |
| --- | --- | ---: | --- | --- | ---: | ---: |
| `ENROLL_OK` | Yes | 2 | Valid | `201` | 1 | 1 |
| `ENROLL_CLOSED` | No | 2 | Valid | `409` | 0 | 0 |
| `ENROLL_FULL` | Yes | 0 | Valid | `409` | 0 | 0 |
| `ENROLL_MISSING_LEARNER` | Yes | 2 | Missing | `400` | 0 | 0 |

Example case-source structure (excluding application beans/test fixtures):

```java
record EnrollmentCase(
        boolean courseOpen,
        int availableSeats,
        boolean includeLearnerId,
        int expectedStatus,
        int expectedEnrollmentRows,
        int expectedOutboxRows) {}

static Stream<Arguments> enrollmentCases() {
    return Stream.of(
            Arguments.of("ENROLL_OK",
                    new EnrollmentCase(true, 2, true, 201, 1, 1)),
            Arguments.of("ENROLL_CLOSED",
                    new EnrollmentCase(false, 2, true, 409, 0, 0)),
            Arguments.of("ENROLL_FULL",
                    new EnrollmentCase(true, 0, true, 409, 0, 0)),
            Arguments.of("ENROLL_MISSING_LEARNER",
                    new EnrollmentCase(true, 2, false, 400, 0, 0))
    );
}
```

**How to verify:**

1. For each case, generate distinct `courseId`, `requestKey`, and `learnerId` (when applicable).
2. Seed the course in real PostgreSQL with the stated status and seats; commit the fixture before the HTTP request.
3. Call the real API via `TestRestTemplate` or another HTTP client; do not mock the repository when testing persistence.
4. Assert HTTP status and query `enrollments` + `outbox_events` by `requestKey`/`courseId`. For rejected cases, verify seats remain unchanged.
5. Clean up using only the case's keys; do not wipe entire shared tables.

This exercise only proves **outbox writes alongside business data**. To prove real Kafka receives the event, add a producer/relay/broker test with its own observation mechanism; never infer delivery from an outbox row alone.

### Self-Assessment Questions

- **When should you use `@CsvSource` instead of `@MethodSource`?** When you only have a few scalar inputs and simple expectations; when multi-dimensional DTOs/fixtures/expected states are needed, `@MethodSource` is clearer.
- **Why must `@BeforeEach` run per invocation?** Because prior data state can alter outcomes; each case needs a deterministic starting point.
- **Why not use one static SKU and rely on `@AfterEach`?** Parallel runs, crashes, or cleanup failures can cause cases to collide on the same row; unique identifiers isolate them.
- **Why are JUnit per-invocation names important?** They pinpoint exactly which variant failed in CI and help reproduce failing cases.
- **Should you parameterize toggling Docker containers on/off per case?** Only with an explicit context/lifecycle design; infrastructure variations usually belong outside a single-flow data matrix.

## 12. Checklist Before Promoting Parameterized Integration Tests to CI

- [ ] Cases genuinely traverse the same entry point and integration boundary under verification.
- [ ] Every row has a clear identifier, inputs, preconditions, and expected outcomes.
- [ ] Nominal, valid boundary, and key contracted failure values are covered.
- [ ] Appropriate argument source selected: `@ValueSource`/`@CsvSource` for simple cases, `@MethodSource` for multi-dimensional cases.
- [ ] Spring context/container lifecycles are managed properly; tests do not assume context resets between invocations.
- [ ] `@BeforeEach` provisions per-case fixtures; `@AfterEach` cleans up owned data.
- [ ] HTTP tests do not rely on JUnit `@Transactional` to roll back server-side transactions.
- [ ] Assertions verify both HTTP responses and real DB/broker/consumer state per scope.
- [ ] For HTTP stubs, request journals/mappings reset between invocations; for Kafka, unique correlation IDs and bounded polling are used.
- [ ] Tests do not accidentally use mutable static shared state under parallel runs.
- [ ] Combination count is justified rather than generating huge matrices blindly.
- [ ] Build/JUnit Platform discovers the test class; CI reports display every invocation.
- [ ] Failure messages and case names include enough context to identify inputs and broken boundaries without exposing secrets.

## Key Takeaway

`@ParameterizedTest` delivers maximum value when variants verify **the same contract across the same integration boundary**. Choose a readable argument source, specify each case's expected state clearly, prepare and clean up isolated fixtures in `@BeforeEach`/`@AfterEach`, and verify observable post-HTTP, post-commit, or post-messaging results. Combined with JUnit Jupiter, Spring TestContext, and Testcontainers, this approach covers vital API/service/database edges while keeping suites stable, diagnosable, and easy to operate in CI.
