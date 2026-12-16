# Naming Tests to Express Conditions, Interactions, and Expected Behavior

## 1. Lesson Objectives

In integration testing, a test name must answer a practical question: **“Under what condition, across which boundary, and with what behavior must the system respond?”** A name like `testCreateOrder()` may be syntactically valid, yet fails to tell whether the test calls the service directly or goes over HTTP, writes to real PostgreSQL or a mocked repository, and whether the verified outcome is a response, a transaction, or a Kafka event.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn integration test design to verify real interactions across **APIs, services, databases, messaging, and external dependencies**. Practical tooling includes **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation mechanisms** to build CI-stable test suites. For the **Test Code Architecture** chapter, naming is part of design: good names let tests read like specifications, select the right scope when running, diagnose failures in reports, and avoid mistaking mock-based tests for real integration tests.

After this lesson, you will be able to:

- Choose class, method, `@DisplayName`, fixture, and helper names with clear responsibilities.
- Express **initial condition**, **boundary action or interaction**, and **expected behavior** in test names.
- Distinguish names for repository, service–transaction, HTTP, Kafka, HTTP dependency, and multi-component flow tests.
- Write meaningful names for negative cases, timeouts, retries, idempotency, and asynchronous scenarios.
- Apply JUnit Jupiter `@Nested`, `@ParameterizedTest`, and test case display names while keeping CI reports readable.
- Improve legacy test names without altering business contracts or obscuring verified scope.

**Core principle:** a name is a **promise about what is proven**. Assertions and test setup must genuinely fulfill that promise.

## 2. Why Do Integration Test Names Need More Information?

In unit tests, a name like `calculateTotal_withDiscount_returnsReducedTotal` is usually clear enough because the boundary under test is a single method or class. In integration tests, the very same “create order” capability can have completely different goals:

| Test | What Is Actually Verified |
| --- | --- |
| Repository → PostgreSQL | JPA mappings, SQL, unique constraints |
| Service → transaction → DB/outbox | Both writes commit or roll back together |
| HTTP → controller → DB | Routing, JSON validation, response codes, persisted data |
| Outbox → Kafka | Serialization, topic, key, real publishing capability |
| Kafka → consumer → DB | Deserialization, listener, event reprocessing, committed outcomes |
| Consumer → Inventory HTTP | Method/path/body/headers, timeouts, provider errors, retry policy |
| Full flow | HTTP request leading to final business state across multiple components |

If all seven tests were named `shouldCreateOrder()`, CI reports would only indicate they failed without revealing **which boundary** needs investigation. By contrast, `givenOutboxInsertFails_whenCreatingOrder_thenOrderIsRolledBack()` clearly communicates the situation and key invariant.

Diagram of an informative test name:

```mermaid
flowchart LR
    A["Given: conditions and data"] --> B["When: real action / interaction"]
    B --> C["Then: observable outcome"]
    C --> D["Evidence: DB / HTTP / Kafka / logs"]
```

Do not cram every tool, SQL table, broker name, and assertion into the method name. Class-level constants belong in the class name or test group; the method name should focus on the **condition distinguishing that case from neighboring ones**.

## 3. Naming Formula: Condition → Interaction → Behavior

A practical convention in Java is:

```text
given<Condition>_when<Interaction>_then<ExpectedBehavior>
```

Examples:

```java
@Test
void givenDuplicateExternalId_whenSavingOrder_thenUniqueConstraintRejectsInsert() {
    // Arrange → Act → Assert
}

@Test
void givenOutboxWriteFails_whenCreatingOrder_thenTransactionRollsBack() {
    // Arrange → Act → Assert
}

@Test
void givenInventoryReturns503_whenHandlingOrderCreated_thenRetryIsScheduled() {
    // Arrange → Act → Assert
}
```

In the name:

- **Condition** clarifies state, failure trigger, boundary value, or contract version: `DuplicateExternalId`, `InventoryReturns503`, `LegacyEventWithoutMode`.
- **Interaction** is the real action traversing the boundary under test: `SavingOrder`, `PostingOrder`, `ConsumingOrderCreated`, `CallingInventory`.
- **ExpectedBehavior** is a measurable state or invariant: `UniqueConstraintRejectsInsert`, `TransactionRollsBack`, `OrderRemainsPending`, `RetryIsScheduled`.

Names do not always require all three clauses. When `@Nested` already expresses the condition, methods can be shorter:

```java
@Nested
@DisplayName("When Inventory returns 503")
class InventoryUnavailable {

    @Test
    @DisplayName("schedules retry and preserves idempotency key")
    void schedulesRetryWithOriginalKey() {
        // ...
    }
}
```

In reports, combining parent class and method names produces a full sentence. The more important convention is that **each level adds new information**, avoiding repeating the same context three times.

### 3.1. Choosing Verbs That Describe Observable Outcomes

Prefer verbs tied to test evidence:

| Vague | Clearer | What Must Be Asserted |
| --- | --- | --- |
| `works` | `persistsPendingOrder` | Row with expected status exists in database |
| `handlesError` | `returns400WithoutPersistingOrder` | HTTP 400 and no unintended records |
| `sendsMessage` | `publishesOrderCreatedWithOrderIdAsKey` | Topic, payload, and Kafka key |
| `usesTransaction` | `rollsBackOrderWhenOutboxWriteFails` | No committed order/outbox rows |
| `retries` | `retries503WithinBudgetAndConfirmsOrder` | Retry count within budget, final outcome |
| `doesNotDuplicate` | `keepsOneReservationEffectOnRedelivery` | Single reservation effect for the same operation key |
| `isValid` | `rejectsMissingSkuWith400` | HTTP response per contract |

Both `Should` and `Then` are valid phrasing choices; a project should standardize on one style rather than debating which single keyword is uniquely right. What matters is **concrete, verifiable outcomes**.

### 3.2. Avoid Naming After Non-Contract Implementation Details

For instance, `callsRepositorySaveThreeTimes()` is brittle when refactoring services: business behavior may still be right even if repository call counts change. If the goal is verifying transactions, `persistsOrderAndOutboxAtomically()` is much more resilient. However, if call count is a specific contract requirement (such as capping provider retries at three attempts), a count-based name is appropriate.

Include `WithPostgres` or `WithKafka` in method names only when **distinguishing execution variants**; normally, infrastructure belongs in class names or suite configuration. Never mislead readers with `publishesEventToKafka` when the test only runs `verify(mockPublisher).publish(...)`.

## 4. Distributing Naming Responsibility Across Multiple Levels

Names exist beyond method level. A consistent structure creates clear fault-finding paths:

```text
src/test/java/com/example/orders/
  persistence/
    OrderRepositoryIT.java
  service/
    OrderCreationTransactionIT.java
  api/
    CreateOrderHttpIT.java
  messaging/
    OrderCreatedPublisherIT.java
    OrderCreatedConsumerIT.java
  external/
    InventoryHttpClientIT.java
  flow/
    CreateOrderReservationFlowIT.java
  support/
    OrderFixtures.java
    TestInfrastructure.java
    DatabaseAssertions.java
```

| Level | Naming Role | Example |
| --- | --- | --- |
| **Package** | Categorizes boundary or responsibility | `persistence`, `api`, `messaging`, `external`, `flow` |
| **Class** | States main component/stage under verification | `OrderCreationTransactionIT` |
| **`@Nested`** | Groups shared conditions | `WhenInventoryUnavailable` |
| **Method** | States distinguishing condition, action, and outcome | `givenOutboxInsertFails_whenCreatingOrder_thenRollsBackBothWrites` |
| **`@DisplayName`** | Displays readable sentence in reports | “When outbox write fails, transaction persists no order” |
| **Fixture/builder** | States business data and variants | `pendingOrderWithExternalId(...)` |
| **Helper** | States specific action or evidence | `loadCommittedOrderStatus(...)` |

The `IT` suffix is only a **naming convention** and does not by itself guarantee execution. Maven Surefire/Failsafe, Gradle test tasks, and CI must be configured to match actual conventions. For example, many Maven Failsafe setups pick up `*IT` in the integration test phase, whereas a Gradle project without a dedicated task will not automatically separate integration tests simply by renaming classes.

Do not categorize mechanically by infrastructure. For example, an `OrderCreatedConsumerIT` class may use both Kafka and PostgreSQL; the class name still centers on the **primary behavior under test**. A name like `KafkaPostgresWiremockSpringTest.java` lists tools without stating any objective.

## 5. Running Example: Order → Outbox → Kafka → Inventory

Suppose the application follows this flow:

1. `POST /orders` creates an order with `externalOrderId`.
2. `OrderService` writes `orders` and `outbox_events` within the same PostgreSQL transaction.
3. The outbox publisher sends `order.created` to Kafka.
4. `ReservationConsumer` receives the event and calls `POST /reservations` on Inventory.
5. On valid responses, the order transitions to `CONFIRMED`. On transient errors, the workflow may retry; on business rejections, the order transitions to `REJECTED`.

```mermaid
flowchart LR
    C[HTTP Client] --> A[Order API]
    A --> S[Order Service]
    S -->|transaction| D[(PostgreSQL orders/outbox)]
    D --> P[Outbox Publisher]
    P --> K[(Kafka)]
    K --> R[Reservation Consumer]
    R --> I[Inventory HTTP]
    R --> D
```

This is an **illustrative domain**. Table names, events, statuses, endpoints, retry policies, and idempotency semantics must be adapted to the system under development. All names below follow this same domain so learners can see differences across boundaries.

### 5.1. Repository and Database Constraints

| Under-Informative Name | Name Expressing Condition / Interaction / Outcome |
| --- | --- |
| `testSave()` | `givenValidOrder_whenPersistingAndReloading_thenFieldsArePreserved()` |
| `testDuplicate()` | `givenExistingExternalOrderId_whenInsertingAnotherOrder_thenUniqueConstraintRejectsIt()` |
| `testMapping()` | `givenNullOptionalField_whenReloadingEntity_thenDefaultIsAppliedByDomainMapper()` |

If testing a real PostgreSQL unique constraint, call it `UniqueConstraint`, not merely `ValidationError`. Ensure the test actually flushes SQL to the DB so constraints are evaluated. If a test only checks validation before calling the repository, its name must not claim database constraint verification.

JUnit 5 example with Spring Data JPA and Testcontainers:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Autowired
    EntityManager entityManager;

    @Test
    @DisplayName("Saving and reloading order on PostgreSQL preserves fields")
    void givenValidOrder_whenPersistingAndReloading_thenFieldsArePreserved() {
        String externalId = "it-" + UUID.randomUUID();
        Order order = OrderFixtures.pendingOrder(externalId, "BOOK-1", 2);

        orders.saveAndFlush(order);
        entityManager.clear();
        Order reloaded = orders.findByExternalOrderId(externalId)
            .orElseThrow();

        assertThat(reloaded.getSku()).isEqualTo("BOOK-1");
        assertThat(reloaded.getQuantity()).isEqualTo(2);
        assertThat(reloaded.getStatus())
            .isEqualTo(OrderStatus.PENDING_RESERVATION);
    }
}
```

Imports, entities, repositories, fixtures, and schemas are omitted as project-dependent. `@DataJpaTest` typically rolls back test transactions afterward; `saveAndFlush()` **does not by itself prove commit**. Hence, the name only promises “persisting and reloading mappings,” not “committed after HTTP response returns.”

### 5.2. Service, Transaction, and Outbox

```java
@Test
@DisplayName("When outbox write fails, both order and outbox roll back")
void givenOutboxWriteFails_whenCreatingOrder_thenBothWritesRollBack() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxInsertFailureFor(externalId);

    assertThatThrownBy(() -> orderService.createOrder(
        new CreateOrderCommand(externalId, "BOOK-1", 2)
    )).isInstanceOf(OutboxWriteException.class);

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutboxEvents(externalId)).isZero();
}
```

This is an illustrative test: `arrangeOutboxInsertFailureFor`, the `countCommitted...` helpers, and exceptions must be implemented per application. If the test opens an outer transaction, avoid using JUnit-managed rollback as proof of service rollback. When verifying service atomicity, ensure the service owns the transaction and assertions read results **after the transaction finishes** from an independent connection.

The name states the **verified invariant**, not merely “throws exception”. A test named `whenOutboxFails_thenThrowsException` that never checks for leftover records has not proven transaction integrity.

### 5.3. HTTP API and JSON Validation

```java
@Test
@DisplayName("POST /orders missing sku returns 400 and persists nothing")
void givenMissingSku_whenPostingOrder_thenReturns400WithoutPersistence() {
    String externalId = "it-" + UUID.randomUUID();

    ResponseEntity<String> response = restClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .body(Map.of(
            "externalOrderId", externalId,
            "quantity", 2
        ))
        .retrieve()
        .onStatus(
            status -> status.value() == 400,
            (request, result) -> { /* allow inspecting error body */ }
        )
        .toEntity(String.class);

    assertThat(response.getStatusCode().value()).isEqualTo(400);
    assertThat(countCommittedOrders(externalId)).isZero();
}
```

This snippet is an illustrative template for `RestClient`: `restClient` must point to the real server of `@SpringBootTest(webEnvironment = RANDOM_PORT)` and handle error statuses properly. Another option is `TestRestTemplate` with `exchange`. The word **“POST”** is accurate when requests actually traverse an HTTP server; calling a controller method directly tests a narrower boundary.

Name it `Returns400WithoutPersistence` only when the test verifies **both parts**. If it only asserts the status code, a truer name is `givenMissingSku_whenPostingOrder_thenReturns400()`.

### 5.4. Kafka, Consumers, and Asynchronous Outcomes

| Scope | Appropriate Test Name | Evidence |
| --- | --- | --- |
| Producer → broker | `givenCommittedOutboxEvent_whenPublishing_thenKafkaMessageContainsOrderId()` | Test consumer reads real payload from broker |
| Consumer → database | `givenLegacyOrderEvent_whenConsuming_thenOrderStatusIsUpdated()` | DB eventually holds status per contract |
| Reprocessing | `givenSameEventTwice_whenConsuming_thenReservationEffectIsNotDuplicated()` | Idempotency evidence from provider/effect ledger |
| Retry | `givenInventory503Then200_whenConsuming_thenOrderEventuallyConfirms()` | Final state, matching retry count/key |

For asynchronous flows, use Awaitility to wait for an observable condition:

```java
@Test
@DisplayName("Inventory recovers after 503: order eventually becomes CONFIRMED")
void givenInventory503Then200_whenConsuming_thenOrderEventuallyConfirms() {
    String key = "it-" + UUID.randomUUID();
    UUID orderId = createPendingOrder(key);
    arrangeInventoryResponds503Then200();

    publishOrderCreatedEvent(orderId);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(loadCommittedOrderStatus(orderId))
                .isEqualTo(OrderStatus.CONFIRMED)
        );
}
```

This illustrative code requires real test helpers and consumer/broker; timeouts depend on CI. **Never name a test `ExactlyOnce` just because one test received an event once.** Kafka can redeliver and external APIs can execute side effects before returning a response to the client. If a name promises `ReservationEffectIsNotDuplicated`, the test must inspect the **business effect**, not merely count HTTP requests.

## 6. Naming Rules Table by Boundary

The following examples apply the same formula across multiple levels:

| Boundary | Given | When | Then | Suggested Name |
| --- | --- | --- | --- | --- |
| JPA → DB | External ID exists | Save duplicate order | Unique constraint rejects | `givenExistingExternalId_whenSavingDuplicateOrder_thenDatabaseRejectsInsert` |
| Service → DB/outbox | Outbox write fails | Create order | Entire transaction rolls back | `givenOutboxFailure_whenCreatingOrder_thenTransactionRollsBack` |
| API → DB | Missing SKU | POST order | Returns 400, does not save | `givenMissingSku_whenPostingOrder_thenReturns400WithoutSaving` |
| Kafka producer | Committed outbox | Publish event | Correct topic/key | `givenCommittedOutbox_whenPublishing_thenMessageUsesOrderIdKey` |
| Kafka consumer | Legacy event | Consume event | Applies right default | `givenLegacyEvent_whenConsuming_thenAppliesDefaultMode` |
| HTTP client | Inventory 503 | Reserve inventory | Schedules retry | `givenInventory503_whenReserving_thenSchedulesRetry` |
| HTTP client | 200 + invalid body | Parse reservation | Does not record success | `givenMalformedSuccessBody_whenReserving_thenDoesNotConfirmOrder` |
| Full flow | Inventory returns reserved | POST order | Order eventually confirmed | `givenInventoryAcceptsReservation_whenPostingOrder_thenEventuallyConfirmsOrder` |

The critical difference lies in the **observation point**. An `OrderRepositoryIT` test only sees the `orders` table; it should not be named “`EventIsPublishedToKafka`” if no broker was started. Conversely, a full-flow test may claim a broad outcome like `EventuallyConfirmsOrder` if it genuinely traverses the participating components.

## 7. Using JUnit 5 for Readable Display Names and Maintainable Code

### 7.1. `@DisplayName`: Readable Reports with Consistent Java Names

Java method names serve developers, IDEs, and test-selection tools; `@DisplayName` is the label displayed in JUnit test trees and compatible reports.

```java
@Test
@DisplayName("When event is redelivered, no extra reservation is created")
void givenDuplicateOrderCreated_whenConsuming_thenReservationIsIdempotent() {
    // ...
}
```

A practical approach for multilingual teams: keep Java identifiers in English `lowerCamelCase`, and use `@DisplayName` in the team's natural report language so learners and CI readers understand immediately. If a team standardizes on English everywhere, apply English throughout. Consistency and searchability matter more than language choice.

Never leave `@DisplayName("should work")` alongside a highly specific method name. Both labels should describe the same behavior rather than creating conflicting specifications.

### 7.2. `@Nested`: Grouping by Condition to Reduce Repetition

```java
@DisplayName("ReservationConsumer with Inventory HTTP")
class ReservationConsumerIT {

    @Nested
    @DisplayName("When Inventory responds successfully")
    class InventorySuccess {

        @Test
        @DisplayName("persists CONFIRMED status after valid response")
        void confirmsOrderAfterValidResponse() {
            // ...
        }
    }

    @Nested
    @DisplayName("When Inventory is temporarily unavailable")
    class InventoryUnavailable {

        @Test
        @DisplayName("schedules retry after HTTP 503")
        void schedulesRetryAfter503() {
            // ...
        }

        @Test
        @DisplayName("preserves idempotency key across attempts")
        void preservesIdempotencyKeyAcrossAttempts() {
            // ...
        }
    }
}
```

When using `@Nested`, inner classes must match what JUnit Jupiter supports (typically non-static inner classes). In the example, **two separate retry tests** verify two distinct behaviors. If they require the same complex setup, extract a helper like `arrangeInventoryUnavailable()`, avoiding a global fixture block with unclear side effects.

Spring/Testcontainers annotations should sit at the level matching the project's context and container lifecycles. The `@Nested` snippet above illustrates name organization only and lacks full runnable infrastructure.

### 7.3. `@ParameterizedTest`: Names Must Include Case Data

```java
@ParameterizedTest(
    name = "[{index}] quantity={0} -> HTTP {1}, no order persisted"
)
@CsvSource({
    "0, 400",
    "-1, 400",
    "-100, 400"
})
void givenNonPositiveQuantity_whenPostingOrder_thenRejectsWithoutPersistence(
    int quantity,
    int expectedStatus
) {
    String key = "it-" + UUID.randomUUID();
    ResponseEntity<String> response = postOrder(key, "BOOK-1", quantity);

    assertThat(response.getStatusCode().value())
        .isEqualTo(expectedStatus);
    assertThat(countCommittedOrders(key)).isZero();
}
```

The method name states the **general rule**; `name` in `@ParameterizedTest` surfaces each case's `quantity` in reports. When using `@MethodSource` with complex objects, include a `caseName` field or `Named.of(...)`/argument labels supported by your JUnit version so reports do not just print `Payload@3f05`. Never merge cases with completely different expectations into one parameterized test solely to reduce method count.

Example with multiple statuses:

```java
@ParameterizedTest(name = "[{index}] {0}: expected {2}")
@MethodSource("inventoryErrorCases")
void givenInventoryError_whenHandlingEvent_thenAppliesPolicy(
    String caseName,
    int httpStatus,
    String expectedPolicy
) {
    // Merge cases only when setup and assertion structures match.
}

static Stream<Arguments> inventoryErrorCases() {
    return Stream.of(
        Arguments.of("Inventory 503", 503, "RETRY_SCHEDULED"),
        Arguments.of("Inventory 409 out of stock", 409, "REJECTED")
    );
}
```

The second snippet is **structural**: passing `caseName` without using `httpStatus` to stub and `expectedPolicy` to assert does not yet make a complete test. Avoid turning a parameterized test into unreadable `if(status == ...)` branches.

### 7.4. `@DisplayNameGeneration` Is Only a Presentation Aid

JUnit Jupiter provides generators such as `DisplayNameGenerator.ReplaceUnderscores`. For example, `given_inventory_503_when_reserving_then_retries` displays spaces instead of underscores. This is purely a formatting option; it **does not replace writing behavior-clear names** and cannot supply missing conditions or expected outcomes.

## 8. Naming for Errors, Retries, and Uncertain States

Integration tests often fail along error paths. Names should therefore separate **input error**, **recovery behavior**, and **evidence**.

| Condition | Preferred Name | Why |
| --- | --- | --- |
| Inventory 503 then 200 | `given503Then200_whenReserving_thenEventuallyConfirmsOrder` | Describes final outcome after retry |
| Continuous 503 exceeding budget | `givenPersistent503_whenReserving_thenStopsRetryingAtConfiguredLimit` | Guarantees no infinite retries |
| Timeout after side effect | `givenResponseLostAfterReservation_whenRetrying_thenReusesIdempotencyKey` | Promises key verification only; never claims exactly-once without measuring effects |
| Malformed JSON body | `givenMalformedInventoryBody_whenParsing_thenRejectsResponseWithoutConfirmingOrder` | Protocol result and state invariant |
| Duplicate Kafka event | `givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect` | Verifies business idempotency |
| Incompatible event | `givenUnknownEventVersion_whenConsuming_thenRoutesToDeadLetter` | Accurate only if contract specifies DLQ |
| DB outbox insert error | `givenOutboxConstraintViolation_whenCreatingOrder_thenRollsBackOrder` | Proves atomicity |
| Consumer lag | `givenConsumerPaused_whenPublishing_thenOrderRemainsPendingUntilConsumed` | Does not assume instant message processing |

**Especially with timeouts:** when a client times out, the provider may already have completed the operation. Naming a test `givenTimeout_whenReserving_thenNoReservationExists` can be **contractually false**. Without a status-query or idempotency protocol, promise only what the application genuinely observes: pending/retry status, consistent key, no false confirmation.

**Especially with Kafka:** consumer tests may see events multiple times, and ordering is guaranteed only under specific conditions such as same partition. A name like `messagesAreProcessedInGlobalOrder` is invalid unless a global ordering mechanism is actually designed and verified. State conditions like `sameAggregateKey`, partition, and criteria explicitly whenever ordering is a contract.

## 9. Test Names Must Match Fixtures, Actions, and Assertions

Good naming acts as an **Arrange–Act–Assert** design check:

```java
@Test
void givenInventoryReturns503_whenConsuming_thenRetryIsScheduled() {
    // Arrange: must stub 503 and create independent event/order.
    // Act: must traverse the real consume path in test scope.
    // Assert: must verify evidence that retry was scheduled/committed.
}
```

If `Arrange` uses `new InventoryClientMock()`, the test may fit a unit test of retry policy, but **does not prove** the real HTTP client handles 503. If `Act` only calls the repository directly, the test does not prove the consumer read from Kafka. If `Assert` only confirms a mock was invoked, `RetryIsScheduled` remains unproven.

Short checklist for auditing names:

1. **Given:** are input data and fault conditions explicitly set up in fixtures/stubs?
2. **When:** does the test truly trigger the exact boundary named?
3. **Then:** is there an assertion checking the stated outcome from an appropriate observation source?
4. **Scope:** if the name mentions real database/Kafka/HTTP, does the test actually run that infrastructure?
5. **Timing:** for async behavior, does the test wait on a condition before asserting or rely on sleep?

Multiple assertions in one test remain reasonable when they collectively prove **one business invariant**. For example, “creating an order writes both order and outbox” requires inspecting two tables. However, if a single test checks HTTP validation, schema migrations, and consumer retries together, consider splitting into sharper-focused tests.

## 10. Naming Fixtures and Helpers Without Hiding Conditions

Test code becomes opaque when fixtures are named `createDefaultData()`, `setupEverything()`, or `validRequest()` while silently inserting many records and publishing events inside.

Better examples:

```java
Order pendingOrderWithExternalId(String externalId);
CreateOrderRequest validCreateOrderRequest(String externalId);
OrderCreatedEvent legacyOrderCreatedEvent(UUID orderId);
OrderCreatedEvent orderCreatedEventWithMode(UUID orderId, String mode);
void inventoryResponds503Then200For(String orderKey);
void publishOrderCreatedAndAwaitConsumerReady(UUID orderId);
OrderStatus loadCommittedOrderStatus(UUID orderId);
long countOutboxEventsForOrder(UUID orderId);
```

These signatures are **naming examples**, not standard library APIs. They help because:

- `pendingOrderWithExternalId` specifies state and key data instead of vague “valid data”.
- `inventoryResponds503Then200For` reveals per-attempt stub behavior.
- `loadCommittedOrderStatus` reminds readers the test is not merely reading a cached entity in the current transaction.
- `legacyOrderCreatedEvent` distinguishes legacy payloads from current payloads when testing backward compatibility.

Prefer fixtures that **create data**, helpers that **act**, and assertion helpers that **observe**. Avoid `createAndVerifyOrder()` helpers that prepare, execute, and assert all at once, blurring Given–When–Then and eroding trust in the test name.

### 10.1. Per-Run Unique Data Identifiers

In parallel integration tests, generate unique external IDs:

```java
String externalOrderId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalOrderId;
```

Distinguish clearly:

- **Test case name**: stable logical label, e.g., `givenInventory503Then200...`.
- **Business key**: unique data identifier per run, e.g., `it-order-...`.
- **Correlation ID/event ID**: key used to trace requests, outbox, Kafka, and retries.

Never generate a new class/method name with a UUID on every run: IDEs, CI, and flaky-test history cannot group tests sharing the same goal. Conversely, never use a fixed `order-1` key if tests can execute concurrently against the same DB/broker.

## 11. Naming for Actionable CI Failure Reports

A report like the following is nearly useless:

```text
FAILED: OrderTest.test1
FAILED: OrderTest.test2
```

A much better report:

```text
FAILED: OrderCreationTransactionIT
  When outbox write fails, both order and outbox roll back

FAILED: ReservationConsumerIT
  When Inventory returns 503 > schedules retry and preserves idempotency key
```

From the name alone, the on-call CI engineer knows whether to investigate database transactions or consumer retries. Still, names do not replace detailed failure diagnostics. On failure, include:

- `externalOrderId`, `eventId`, and `orderId` needed for tracing.
- Failing path details: sanitized HTTP status/body, topic, partition/offset if applicable.
- Committed DB state, retry count, next retry timestamp, and final outcome.
- Profile/config name used in the integration test and configured timeouts.

Never print secrets, authorization headers, database passwords, or real customer data into reports. Test names stay stable, while runtime data belongs in assertion messages, diagnostic logs, and test artifacts.

### 11.1. Names and Tags Should Reflect Test Execution Filters

Example:

```java
@Tag("integration")
@Tag("messaging")
class OrderCreatedConsumerIT {
    // ...
}
```

`@Tag` helps builds/CI filter test groups, provided runners actually configure filters. `*IT` naming and `integration` tags are complementary conventions. **Do not overload method names with tags**: `testIntegrationKafkaRetry503Slow` is far less clear than `givenInventory503_whenConsuming_thenSchedulesRetry`.

A slow test can document **why it is slow** in its scope or report if needed, but never name tests after how many seconds CI usually takes. Timing varies with environment; business outcomes are the durable part.

## 12. Naming Parameterized and Boundary Tests

When only one input property changes while behavior stays uniform, parameterized tests shine:

| Group | Method Name | Case Name |
| --- | --- | --- |
| Invalid quantity | `givenNonPositiveQuantity_whenPostingOrder_thenReturns400` | `quantity=0`, `quantity=-1` |
| Legacy/new events | `givenSupportedEventVersion_whenConsuming_thenDeserializesSuccessfully` | `version=v1`, `version=v2` |
| Transient HTTP errors | `givenRetryableStatus_whenReserving_thenSchedulesRetry` | `502`, `503`, `504` (if same policy) |
| Invalid JSON | `givenInvalidInventoryResponse_whenParsing_thenRejectsPayload` | `empty body`, `missing reservationId`, `invalid enum` |

If outcomes differ—for example, 409 → `REJECTED` and 503 → `RETRY_SCHEDULED`—use a parameterized test only if case names and per-policy assertions remain crystal clear; otherwise, split into two methods to avoid overly vague names.

### Common Mistakes in Parameterized Tests

```text
Wrong or hard to read:
  testErrors(0)
  testErrors(1)
  testErrors(2)

Clearer:
  quantity=0 -> HTTP 400, no order persisted
  quantity=-1 -> HTTP 400, no order persisted
  quantity=-100 -> HTTP 400, no order persisted
```

Never let positional `index=2` be the sole clue to which case failed. Meaningful parameter values should appear in `@ParameterizedTest(name = ...)` or named `Arguments`.

## 13. Naming Patterns That Mislead Readers

| Original Name | Problem | Possible Improvement |
| --- | --- | --- |
| `test1`, `test2` | Describes no behavior | Use Given–When–Then |
| `shouldWork` | Does not define success | `thenOrderIsPersistedAndOutboxIsWritten` |
| `integrationTest` | Does not specify boundary | `CreateOrderHttpIT` + concrete outcome |
| `testRepository` | Does not specify constraint/mapping | `givenDuplicateKey_whenSaving_thenConstraintRejects` |
| `testApiSuccess` | Skips conditions | `givenValidPayload_whenPostingOrder_thenReturns202` |
| `testErrorHandling` | Does not specify error type/behavior | `givenInventory503_whenReserving_thenSchedulesRetry` |
| `thenEverythingIsCorrect` | Unverifiable | Separate specific invariants |
| `whenPostingOrder_thenKafkaConsumedExactlyOnce` | Over-promises without delivery/side-effect proof | `thenOrderEventuallyConfirms` or a dedicated idempotency test |
| `givenMockKafka_whenPublishing_thenKafkaWorks` | Mocks do not prove broker behavior | Narrow scope or run real Kafka |
| `shouldNotThrow` | Guarantees no outcome | `thenPersistsReservationAndAcknowledgesEvent` with assertions |

**The “right name, wrong test” trap:** never simply rename `test1()` to `givenOutboxFails_whenSaving_thenRollsBack()` if the test still only calls a mocked repository. The new name changed the promise to something the test has not proven. Update setup/Act/Assert to match, or narrow the name to the actual scope.

**The “very long, low-signal name” trap:** `givenSpringContextStartedAndPostgresContainerIsRunningAndKafkaIsReady_when...` merely repeats suite-wide infrastructure conditions. Keep those in the class/setup and choose method names reflecting the **business variables** of the test case.

**The “implementation-coupled name” trap:** `callsRetryServiceMethodAndSetsFlag` couples to internal details. When the goal is external behavior, prefer `schedulesRetryWithinBudget`.

## 14. Process for Improving Legacy Test Names

Suppose a repository currently contains:

```java
class OrderIT {
    @Test void testA() { /* ... */ }
    @Test void testB() { /* ... */ }
    @Test void testC() { /* ... */ }
}
```

Instead of guessing new names, proceed systematically:

1. **Read setup and assertions:** which conditions are created? Which real interactions occur? What is asserted? What is mocked?
2. **Identify the boundary:** JPA/PostgreSQL, service/transaction, HTTP/API, Kafka/consumer, or HTTP provider.
3. **Draft one Given–When–Then sentence** sticking strictly to current behavior. If uncertain, inspect underlying helpers/fixtures.
4. **Choose class names by scope** and method names by distinguishing behavior. Use `@Nested` for shared condition groups.
5. **Cross-check promises against assertions:** if a name wants to say “rollback” or “idempotent” yet lacks proof, add proper evidence or narrow the name.
6. **Run affected tests** and inspect the JUnit report to ensure labels are distinct. Pure renames must preserve existing test behavior.

Example transformation:

```text
Before:
  OrderIT.testB

After reading the test:
  Condition: externalOrderId already exists in PostgreSQL
  Interaction: insert a second order with the same externalOrderId
  Outcome: unique constraint rejects the insert

Name:
  OrderRepositoryIT
    givenExistingExternalId_whenSavingDuplicateOrder_thenConstraintRejectsInsert
```

Splitting classes/files may require adjusting Spring context, Testcontainers, and cleanup lifecycles to avoid subtle behavior changes. Do not refactor infrastructure just to rename a method unless needed.

## 15. Practice Exercise: Naming an Integration Test Suite

**Context:** an order creation system flows through API → service → PostgreSQL/outbox → Kafka → Inventory HTTP. Name the class and method for each case before writing code.

| Test Requirement | Suggested Class Name | Suggested Method Name |
| --- | --- | --- |
| POST missing SKU returns 400 and writes nothing to DB | `CreateOrderHttpIT` | `givenMissingSku_whenPostingOrder_thenReturns400WithoutSaving` |
| Duplicate external ID blocked by DB | `OrderRepositoryIT` | `givenExistingExternalId_whenSavingOrder_thenConstraintRejectsDuplicate` |
| Outbox write failure rolls back order too | `OrderCreationTransactionIT` | `givenOutboxWriteFailure_whenCreatingOrder_thenRollsBackBothWrites` |
| Publisher sends event with right key | `OrderCreatedPublisherIT` | `givenCommittedOutbox_whenPublishing_thenUsesOrderIdAsKafkaKey` |
| Consumer reads legacy event version | `OrderCreatedConsumerIT` | `givenLegacyEvent_whenConsuming_thenAppliesStandardMode` |
| Inventory 503 then 200, order confirmed | `ReservationConsumerIT` | `given503Then200_whenReserving_thenEventuallyConfirmsOrder` |
| Inventory returns 200 with JSON missing ID | `InventoryHttpClientIT` | `givenMissingReservationId_whenParsingResponse_thenRejectsResult` |
| Same event redelivered, does not reserve twice | `ReservationConsumerIT` | `givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect` |
| Full API flow across components completes | `CreateOrderReservationFlowIT` | `givenInventoryAvailable_whenPostingOrder_thenEventuallyConfirmsOrder` |

**Additional requirement:** for each case, write one line describing the **fixture**, one line for **Act**, and at least one assertion capable of proving the **Then** clause. A name like `KeepsSingleReservationEffect` is acceptable only with evidence from the state/effect ledger or provider idempotency, not merely Kafka consumer count.

### Exercise: Fix Poor Names

Propose better names for these cases:

1. `testRetry()` — Inventory returns 503 twice, then 200; the system keeps the same key and updates order to `CONFIRMED`.
2. `testDb()` — a written order rolls back when outbox write fails.
3. `testApi()` — POST body with `quantity=0` returns 400 and writes no order.
4. `testEvent()` — consumer receives legacy event missing `reservationMode` and defaults to `STANDARD`.
5. `testDuplicate()` — reprocesses the same `eventId` without causing two reservation effects.

Reference answers:

```text
1. givenInventory503Then200_whenReserving_thenEventuallyConfirmsOrder
2. givenOutboxInsertFails_whenCreatingOrder_thenTransactionRollsBack
3. givenZeroQuantity_whenPostingOrder_thenReturns400WithoutPersistence
4. givenLegacyEventWithoutMode_whenConsuming_thenDefaultsToStandard
5. givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect
```

## 16. Pre-Merge Name Review Checklist

- [ ] Class name indicates the primary component or integration boundary.
- [ ] Method name states distinguishing condition, action/interaction, and outcome.
- [ ] Outcome carries business meaning or observable evidence; avoids `works`, `isOk`, `test1`.
- [ ] Name does not claim real DB, Kafka, or HTTP verification when mocks were used.
- [ ] Assertions genuinely prove the `Then` clause in the name.
- [ ] For transactions, names distinguish flush/mapping from real commit/rollback.
- [ ] For async behavior, names distinguish sent, received, and completed processing.
- [ ] For retries and idempotency, names never promise “exactly-once” without business-effect proof.
- [ ] `@DisplayName`, `@Nested`, and parameterized case names render clearly in JUnit/CI.
- [ ] Fixture/helper names clarify data or operations without hiding multiple side effects.
- [ ] Business keys/correlation IDs are isolated enough for repeated or parallel runs.
- [ ] `*IT` conventions and `@Tag` match build/CI settings; names and labels remain consistently searchable.

## 17. Summary

Naming integration tests records the **verified contract** right where readers look first. A suite with boundary-accurate class names, **condition → interaction → expected behavior** method names, and readable `@DisplayName`s helps developers pinpoint bugs quickly in JUnit and CI. Pairing naming conventions with Spring TestContext, Testcontainers, clear fixtures, commit-verified transactions, and evidence-backed async assertions yields tests that are both maintainable and trustworthy across real multi-component systems.
