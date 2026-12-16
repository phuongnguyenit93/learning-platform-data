# Fixtures via Lifecycle Callbacks or JUnit Extensions

## 1. Goal: Preparing the Right Data, at the Right Time, in the Right Scope

A good integration test does more than assert the right outcome. It also requires an environment and inputs deterministic enough that when a test fails, you know the bug comes from the system under test rather than leftover data from an earlier test. In JUnit 5 (JUnit Jupiter), the two main mechanisms for building fixtures are **lifecycle callbacks** such as `@BeforeEach` and `@AfterEach`, and **JUnit extensions** via `@ExtendWith`, `@RegisterExtension`, and extension interfaces.

This lesson belongs to the **JUnit and Build** chapter within module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module's goal is designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. We practice with **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to keep CI suites stable.

After this lesson, you can:

- Distinguish **test fixtures**, **test infrastructure**, and **business state**, and select the right lifecycle for each.
- Understand execution timing of `@BeforeAll`, `@BeforeEach`, `@AfterEach`, `@AfterAll`, and JUnit extension callbacks.
- Decide when to keep fixtures inline in a test, extract to a factory/helper, use callbacks, or build a reusable extension.
- Build an extension managing a per-test HTTP stub lifecycle and providing resources via `ParameterResolver`.
- Integrate fixtures with Spring TestContext, PostgreSQL/Kafka Testcontainers, and transactions without distorting commit verification.
- Prevent leftover data, order-dependent tests, socket/container leaks, and CI flakiness.

**Principle:** fixtures should make the **Given** condition explicit, keep the integration boundary under test real, and live only as long as the cases that need them.

## 2. Three Concepts to Separate: Infrastructure, Fixtures, and Assertions

Suppose an Order application receives `POST /orders`, writes an order and outbox record in PostgreSQL, and a publisher sends `order.created` to Kafka; a consumer calls Inventory HTTP and updates the order to `CONFIRMED` or `REJECTED`.

```mermaid
flowchart LR
    TEST["JUnit test"] --> API["Order API / Service"]
    API --> DB[("PostgreSQL")]
    DB --> OUT["Outbox Publisher"]
    OUT --> K[("Kafka")]
    K --> CON["Reservation Consumer"]
    CON --> HTTP["Inventory HTTP stub"]
    CON --> DB
```

In this example, each type of resource serves a distinct purpose:

| Category | Example | Reasonable Lifespan | Evidence |
| --- | --- | --- | --- |
| **Infrastructure** | PostgreSQL Testcontainer, Kafka Testcontainer, HTTP stub server | Per class, suite, or test JVM if isolated | Real dependencies are ready and reachable |
| **Data Fixture** | `PENDING` order, outbox event, Kafka event, HTTP stub mapping | Per test or parameterized invocation | Preconditions are created accurately |
| **Runtime State** | Retry counter, consumer offset, stub request journal, scheduler job | Must be reset/isolated per test | Test does not depend on previous runs |
| **Action (Act)** | Send HTTP request, call service, publish Kafka event | Inside test or clearly named helper | Crosses the right boundary |
| **Assertion (Then)** | HTTP status, committed data, processed message, idempotency | After Act, optionally polling for async | Business behavior matches contract |

Do not call every piece of setup code a "fixture." Starting PostgreSQL is preparing infrastructure; inserting an `orders` row to test a consumer is the business fixture. Separating these keeps you from booting an entire broker just to construct a test order.

A good fixture answers three questions: **what data**, **who owns it**, and **when it is cleaned up**. A helper named `setupEverything()` that silently writes to the database, sends Kafka messages, and starts an HTTP server makes those questions hard to answer.

## 3. The JUnit Jupiter Timeline

JUnit 5 provides lifecycle annotations for test class code:

| Annotation | When Invoked | Common Purpose |
| --- | --- | --- |
| `@BeforeAll` | Once before tests in the corresponding class/container | Create immutable reference data, prepare class-level resources |
| `@BeforeEach` | Before **each** test execution | Create dedicated fixtures, reset stubs, assign per-case IDs/config |
| `@Test` / `@ParameterizedTest` | Runs case body | Act and Assert per contract |
| `@AfterEach` | After **each** test execution | Clean up data outside transactions, check resources closed |
| `@AfterAll` | Once after tests in the corresponding class/container | Clean up class-scoped owned resources |

Simplified path for **one test method**:

```mermaid
flowchart TD
    A["@BeforeAll: once per class"] --> B["Extension BeforeEachCallback"]
    B --> C["@BeforeEach: per-test fixture"]
    C --> D["Extension BeforeTestExecutionCallback"]
    D --> E["@Test / @ParameterizedTest"]
    E --> F["Extension AfterTestExecutionCallback"]
    F --> G["@AfterEach: per-test cleanup"]
    G --> H["Extension AfterEachCallback"]
    H --> I{"More tests?"}
    I -->|Yes| B
    I -->|No| J["@AfterAll: once per class"]
```

This diagram is simplified to show **primary extension points**. Extension `BeforeAllCallback` runs before `@BeforeAll`; `AfterAllCallback` runs after `@AfterAll`. `TestInstanceFactory`, `TestInstancePostProcessor`, interceptors, interface/superclass callbacks, multi-extension ordering rules, and error handling can add steps. With Spring, **SpringExtension** also coordinates with Spring TestContext `TestExecutionListener` instances.

### 3.1. How `PER_METHOD` Differs from `PER_CLASS`

By default, JUnit Jupiter uses `TestInstance.Lifecycle.PER_METHOD`: each test method gets **a fresh test class instance**. That keeps instance fields from accidentally retaining state from another test.

```java
class OrderRepositoryIT {
    private String externalId;

    @BeforeEach
    void setUp() {
        externalId = "it-order-" + UUID.randomUUID();
    }
}
```

With `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, one test instance is shared across methods. `@BeforeAll` and `@AfterAll` can then be **instance methods**; however, shared mutable fields easily cause order-dependent tests or races under parallel runs.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PerClassExample {
    @BeforeAll
    void initializeOnce() {
        // Only create class-scoped resources when genuinely needed.
    }
}
```

**Do not enable `PER_CLASS` just to avoid writing `static`.** Choose based on resource lifecycles and the safety of shared state. An instance field should only hold per-test fixtures if `@BeforeEach` fully reassigns it and tests do not mutate it concurrently in parallel mode.

### 3.2. `@ParameterizedTest` Also Runs Lifecycle Callbacks per Invocation

Each argument set of `@ParameterizedTest` is a separate test execution with its own before/after callbacks. If a DB fixture runs in `@BeforeEach`, it is created **per invocation**. That is helpful when cases need independent data, but expensive if `@BeforeEach` re-runs migrations or starts a whole container.

`@Nested` groups conditions; nested classes have their own lifecycle callbacks in addition to parent callbacks under the JUnit model. When sharing a precondition across several methods, place fixtures in the narrowest useful scope.

## 4. When Should Fixtures Be Created Directly Inside the Test?

For one-off data, the clearest place is usually right inside the test:

```java
@Test
void givenDuplicateExternalId_whenSavingOrder_thenDatabaseRejectsInsert() {
    String externalId = "it-" + UUID.randomUUID();
    orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));

    assertThatThrownBy(() ->
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId))
    ).isInstanceOf(DataIntegrityViolationException.class);
}
```

This sample assumes a real unique constraint on `external_order_id`, matching repositories, entity fixtures, and Spring exception translation. Because the goal is **testing duplicate keys**, placing both order saves right next to the assertion helps readers immediately see why the error occurs.

Do not push specialized setup into `@BeforeEach` just because the team wants every test class to have a `setUp()` method. If a class has a test for "no orders" or "empty DB," a default setup creating an order breaks its meaning.

When many tests need the same structure with varying data, extract a **builder/factory**:

```java
final class OrderFixtures {
    static Order pendingOrder(String externalId) {
        return new Order(
            UUID.randomUUID(),
            externalId,
            "BOOK-1",
            2,
            OrderStatus.PENDING
        );
    }
}
```

Here `OrderFixtures` creates an **unpersisted** object. The name `pendingOrder()` describes data state; a separate helper like `persistPendingOrder()` should explicitly indicate DB writes. Separating object creation from side effects lets each test decide when to open a transaction and whether to flush/commit.

## 5. Using `@BeforeEach` for Repository-Level Data Fixtures

This is a common pattern when an entire class shares the same Given condition: every test starts with one order written into test PostgreSQL.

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
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    String externalId;

    @BeforeEach
    void givenExistingPendingOrder() {
        externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
        entityManager.clear();
    }

    @Test
    void whenFindingByExternalId_thenReloadedOrderIsPending() {
        Order reloaded = orders.findByExternalOrderId(externalId)
            .orElseThrow();
        assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PENDING);
    }

    @Test
    void whenFindingUnknownExternalId_thenReturnsEmpty() {
        assertThat(orders.findByExternalOrderId("unknown-" + UUID.randomUUID()))
            .isEmpty();
    }
}
```

Entity/repository names, constructors, schemas, and imports belong to an example system; add JUnit Jupiter, Spring Data JPA, Testcontainers, PostgreSQL driver, AssertJ, and real migrations/schemas for your project.

**What this proves:** `saveAndFlush()` and re-querying against real PostgreSQL verifies SQL, mappings, constraints, and repository behavior inside **the test transaction**.

**What this does not prove:** that data is committed after a successful HTTP request. With `@DataJpaTest`, Spring wraps tests in a transaction by default and rolls it back on completion. `entityManager.clear()` only clears the persistence context; it does not create an independent commit.

Keep `@BeforeEach` short and focused on one clear job. If a class mixes tests needing an empty DB and tests needing an existing order, split with `@Nested` or place fixtures in the relevant tests instead of always seeding an order.

## 6. `@AfterEach`: Clean Up Only What You Own

`@AfterEach` fits cleaning up resources **opened per test**: temporary files, HTTP stub request journals, database rows committed from another thread, fake server state, or closeable resources.

Structural example:

```java
class TemporaryFileIT {
    Path workDir;

    @BeforeEach
    void createDirectory() throws IOException {
        workDir = Files.createTempDirectory("order-it-");
    }

    @AfterEach
    void deleteDirectory() throws IOException {
        if (workDir != null) {
            try (Stream<Path> files = Files.walk(workDir)) {
                for (Path path : files.sorted(
                        Comparator.reverseOrder()
                ).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

The example uses `Stream.toList()` (Java 16+) to list files; on older Java versions, use an equivalent traversal. For typical temporary directory needs, **JUnit Jupiter's `@TempDir`** is easier and safer because JUnit manages creation and cleanup:

```java
@Test
void writesReportToTemporaryDirectory(@TempDir Path workDir)
        throws IOException {
    Path report = workDir.resolve("report.txt");
    Files.writeString(report, "ok");
    assertThat(Files.readString(report)).isEqualTo("ok");
}
```

Do not write `@AfterEach` just to clean up data that `@DataJpaTest` already rolls back by default. Conversely, with `@SpringBootTest(webEnvironment = RANDOM_PORT)` or Kafka listeners, requests/events may run in **another thread and transaction**. Rolling back the JUnit transaction **does not undo** changes committed on that thread; cleanup needs an explicit mechanism.

### 6.1. Preventing Teardown from Harming Other Tests

If a suite runs in parallel against the same database, avoid `TRUNCATE orders` in `@AfterEach`: it can delete orders actively used by another test. Use unique `externalOrderId` values or dedicated databases/schemas per suite. When deleting by `orderId`, account for foreign keys, outbox/retry tables, and **wait for async workers to finish**.

`@AfterEach` is not a place to hide errors: if cleanup fails, let JUnit report it with sufficient diagnostic detail. However, avoid letting a cleanup exception obscure the original business failure; keep teardown simple and limited to resources actually owned by the test.

## 7. `@BeforeAll` and `@AfterAll`: Only for Safely Shared Items

Sharing a database or Kafka broker across an entire test class is beneficial when startup is expensive. In the Testcontainers JUnit Jupiter extension, `@Container` on a **static** field is managed per class; on an instance field it is typically managed per method.

```java
@Testcontainers
class SharedKafkaIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @BeforeAll
    static void explainLifecycle() {
        // The Kafka container is managed by the JUnit Testcontainers extension.
        // Do not call kafka.start()/kafka.stop() manually here.
    }

    @Test
    void publishesEvent() {
        // Use kafka.getBootstrapServers() for clients in the host JVM.
    }
}
```

The exact Kafka container API depends on your Testcontainers version and artifact; newer versions may use `ConfluentKafkaContainer`. The example uses a common form to illustrate lifecycle; align classes and images with your project's library version.

Use `@BeforeAll` for **immutable** fixtures such as reference data definitions or creating shared topics; do not place a mutable `PENDING` order in shared data if multiple tests update it. A fixture mutated by two tests introduces order dependency.

For a self-managed class-scoped server, starting in `@BeforeAll` and stopping in `@AfterAll` can make sense. But for resources already managed by an extension (Testcontainers, WireMock JUnit extension, `@TempDir`), do not manage the lifecycle **a second time**: that easily causes double starts/stops or closes sockets at the wrong time.

## 8. When Callbacks Become Overloaded

Direct `@BeforeEach` works well when fixtures are small and serve a single class. Complexity grows when multiple test classes all need:

- An HTTP stub started on a dynamic port, with mappings reset after each test, and automatically stopped.
- Fixtures injected into test methods without static variables.
- Resources opened/closed per test with guaranteed cleanup.
- Multi-step setup that can fail and must scope and close partially started resources.
- Expressing a **shared suite rule** without duplicating callbacks in every class.

These are good candidates for a **JUnit extension**. An extension is not inherently better than callbacks; it is a tool for packaging a **cross-class** concern with an explicit lifecycle.

| Criterion | Lifecycle Callbacks in Test Class | JUnit Extension |
| --- | --- | --- |
| Appropriate scope | One class or nested test group | Reused across many classes |
| Specific business data | Easy to read right beside the test | Risks hiding Given if the extension creates too much |
| Port/resource management | Possible, but duplicates code | Reusable Callback, Store, ParameterResolver |
| Passing resources | Instance fields or `@BeforeEach` | ParameterResolver/fields via defined contract |
| Extensibility | Simple, minimal abstraction | Good when a cohesive responsibility exists |
| Spring interaction | Beans `@Autowired` into test | Must consider SpringExtension, context, and transaction listeners |
| Diagnosability | Setup steps directly visible | Needs clear extension names, logs, and errors |

**Selection rule:** specific business data should **stay visible near the test**; repetitive resource startup/teardown across many tests is worth packaging into an extension.

## 9. Key JUnit Jupiter Extension Interfaces

JUnit Jupiter lets extensions hook into lifecycle points:

| Interface | Execution Point or Capability | Example Usage |
| --- | --- | --- |
| `BeforeAllCallback` | Before `@BeforeAll` for the test container | Start class-scoped resources |
| `AfterAllCallback` | After `@AfterAll` | Stop class-scoped resources |
| `BeforeEachCallback` | Before `@BeforeEach` | Create per-test HTTP stub |
| `AfterEachCallback` | After `@AfterEach` | Close per-test HTTP stub |
| `BeforeTestExecutionCallback` | Right before test method execution | Measure Act/Assert duration specifically |
| `AfterTestExecutionCallback` | Right after test method execution | Collect outcome/timing |
| `ParameterResolver` | Supports injecting JUnit-resolved parameters | Provide HTTP stub, custom test data |
| `TestInstancePostProcessor` | Processes newly created test instances | Inject resources by custom convention |
| `TestWatcher` | Receives test outcome notifications | Log failure info/metrics, not a sole cleanup mechanism |
| `InvocationInterceptor` | Wraps execution points | Use only when truly altering invocation behavior |

`ExtensionContext` provides information about the running test and a `Store` for scoped state instead of global mutable static maps. Avoid stuffing DB, Kafka, HTTP, business fixtures, and assertions into one giant extension; split into components with single responsibilities.

### 9.1. Registering Extensions

Two common registration styles:

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryClientIT {
    // Extension is instantiated from its class by JUnit.
}
```

Or:

```java
class InventoryClientIT {
    @RegisterExtension
    static final SomeConfiguredExtension extension =
        new SomeConfiguredExtension(/* configuration for this class */);
}
```

`@ExtendWith` fits declarative class-based extensions; `@RegisterExtension` fits pre-configured instances. Choosing a static vs. instance field for `@RegisterExtension` affects which class-level callbacks can run: instance extensions are registered after the test instance exists and cannot handle all class-level callbacks the same way static extensions do.

## 10. Complete Example: Extension Managing WireMock per Test

**Goal:** each test gets its own HTTP stub using real HTTP sockets without affecting other tests. The extension provides `WireMockServer` as a test method parameter. This is an **HTTP adapter integration test**, meaning Order's HTTP client runs for real while Inventory is a stub server.

### 10.1. Writing the Extension

```java
public final class InventoryStubExtension
        implements BeforeEachCallback, AfterEachCallback, ParameterResolver {

    private static final ExtensionContext.Namespace NAMESPACE =
        ExtensionContext.Namespace.create(InventoryStubExtension.class);
    private static final String SERVER = "inventory-server";

    private ExtensionContext.Store store(ExtensionContext context) {
        return context.getStore(NAMESPACE);
    }

    @Override
    public void beforeEach(ExtensionContext context) {
        WireMockServer server =
            new WireMockServer(wireMockConfig().dynamicPort());
        server.start();
        store(context).put(SERVER, server);
    }

    @Override
    public boolean supportsParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return parameterContext.getParameter().getType()
            .equals(WireMockServer.class);
    }

    @Override
    public Object resolveParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        WireMockServer server =
            store(extensionContext).get(SERVER, WireMockServer.class);
        if (server == null) {
            throw new ParameterResolutionException(
                "Inventory HTTP stub has not started"
            );
        }
        return server;
    }

    @Override
    public void afterEach(ExtensionContext context) {
        WireMockServer server =
            store(context).remove(SERVER, WireMockServer.class);
        if (server != null) {
            server.stop();
        }
    }
}
```

This Java snippet omits imports; it uses JUnit Jupiter `BeforeEachCallback`, `AfterEachCallback`, `ParameterResolver`, `ParameterContext`, `ExtensionContext`, `ParameterResolutionException`, and WireMock 3.x. `Store` here belongs to the **method invocation context**, so each test execution's resource is isolated from other methods. In newer JUnit versions with auto-closing Store resource APIs, you can use those; the code closes explicitly in `afterEach` to show ownership clearly.

**Watch out:** the extension resolves `WireMockServer` for any matching parameter type within its registered scope. If the class has another extension claiming `supportsParameter` for the same type, JUnit will report a resolver conflict; narrow types/annotations or avoid overlapping resolvers.

### 10.2. Using the Extension with a Real HTTP Client

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryHttpClientIT {

    @Test
    void givenInventory503_whenReserving_thenClientClassifiesRetryableError(
            WireMockServer inventory) {

        inventory.stubFor(post(urlEqualTo("/reservations"))
            .willReturn(aResponse().withStatus(503)));

        RestClient restClient = RestClient.builder()
            .baseUrl(inventory.baseUrl())
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        assertThatThrownBy(() ->
            client.reserve("order-1", "BOOK-1", 2)
        ).isInstanceOf(InventoryTemporarilyUnavailable.class);

        inventory.verify(
            1, postRequestedFor(urlEqualTo("/reservations"))
        );
    }
}
```

`InventoryHttpClient`, `reserve(...)`, normalized exceptions, and payloads here are **illustrative APIs**. If real code performs automatic retries, the call count will not necessarily be one; adapt assertions to your project's retry contract. Do not configure the client differently from production if testing timeouts/proxies/TLS; use the real HTTP client factory or adapter.

This extension works very well for **client adapter tests** because the client can be constructed **after** the stub starts, using `inventory.baseUrl()`.

### 10.3. Limitation: Do Not Use a Per-Test Stub for Pre-Created Spring Beans

With `@SpringBootTest`, the Spring context and singleton HTTP clients are usually initialized **before test methods run**. If an extension only starts WireMock in `BeforeEachCallback`, a bean that bound `inventory.base-url` during context creation will not automatically switch URLs per test.

For full Spring integration tests, choose an option with matching lifecycles:

- Run the HTTP stub **per class/context**, ready before Spring beans read the base URL; inject dynamic endpoints into the Spring context via an appropriate mechanism.
- Use Spring test configuration / dependency injection providing per-test configured clients if the architecture allows.
- Separate HTTP adapter tests using per-method extensions from full-flow tests using a longer-lived stub properly reset between cases.

Do not try to fix a lifecycle mismatch by letting a singleton HTTP client hold a stale port and increasing timeouts.

## 11. How Far Should a JUnit Extension Go in Creating Data Fixtures?

An extension managing resources makes sense; an extension that secretly creates business data for every test hides the Given conditions.

Example to avoid:

```java
@ExtendWith(AllDependenciesAndBusinessDataExtension.class)
class OrderIT {
    @Test
    void returns400WhenSkuMissing() {
        // Unknown how many orders the extension pre-created
        // or which Kafka events it emitted.
    }
}
```

A better design:

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryClientIT {
    @Test
    void rejectsMissingReservationId(WireMockServer inventory) {
        inventory.stubFor(post(urlEqualTo("/reservations"))
            .willReturn(okJson("""
                {"reservationId":null,"status":"RESERVED"}
                """)));

        // Act/Assert on the invalid response right in the test.
    }
}
```

**Encapsulate the mechanism, keep the scenario near the test:** the extension starts/stops the HTTP stub; the test decides which response to simulate. With PostgreSQL, a factory builds the order object; the test decides whether to persist it and in which transaction.

## 12. Combining Spring TestContext and Testcontainers with Aligned Lifecycles

An HTTP/service/database integration test can combine `@SpringBootTest`, Testcontainers, and `@DynamicPropertySource`:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CreateOrderHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dynamicDatabaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    JdbcTemplate jdbc;

    String externalId;

    @BeforeEach
    void chooseUniqueBusinessKey() {
        externalId = "it-" + UUID.randomUUID();
    }

    @Test
    void givenValidRequest_whenPostingOrder_thenOrderIsCommitted() {
        RestClient http = RestClient.builder()
            .baseUrl("http://localhost:" + port)
            .build();

        ResponseEntity<String> response = http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "externalOrderId", externalId,
                "sku", "BOOK-1",
                "quantity", 2
            ))
            .retrieve()
            .toEntity(String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

This is an **illustrative skeleton** assuming `POST /orders` returns 202, table `orders` has column `external_order_id`, migrations have run, and all required dependencies are configured appropriately. If the application automatically runs outbox publishers/consumers, the test must isolate or control those beans to avoid races during fixture cleanup.

Here `@BeforeEach` only generates a **unique ID**; the HTTP request runs in a server thread and service transaction. Results must be checked **after commit**. Do not rely on `@Transactional` on the test method to roll back rows committed by the server thread.

### 12.1. `SpringExtension` Does Not Replace Business Fixtures

`@SpringBootTest` uses Spring TestContext integrated with JUnit Jupiter via `SpringExtension`. Spring handles context loading, dependency injection, test execution listeners, and test transactions when configured; JUnit handles method lifecycles and extension callbacks.

These mechanisms **can interact** but are not synonymous:

- `@Autowired` injects Spring beans into the test; `ParameterResolver` supplies extension parameters under JUnit's contract.
- `@DynamicPropertySource` registers dynamic endpoints for Spring when building the context; `@BeforeEach` only runs right before executing each test.
- `@Transactional` in Spring tests may wrap certain fixture/test operations in a test-managed transaction; services invoked via HTTP server/consumers normally run in separate transactions.
- Spring contexts may be **cached across test classes**. If class A's container stops while a cached datasource still points to port A, class B can fail even though container B started.

Choose containers whose lifecycles match or exceed the context's lifespan, or separate contexts for classes owning private containers. Never create shared static resources assuming parallel tests can mutate them safely.

### 12.2. `@Sql` and Spring-Native Mechanisms

When fixtures are static SQL data, `@Sql` can be easier to read than writing a custom JUnit extension:

```java
@DataJpaTest
@Sql("/fixtures/reference-products.sql")
class ProductRepositoryIT {

    @Test
    void findsReferenceProduct() {
        // Reference data is loaded per Spring test configuration.
    }
}
```

The script path here is an **example path** that must exist in the project; do not assume it is generated automatically. `@Sql` follows Spring TestContext transaction semantics: scripts running in the test transaction can roll back, whereas `@SqlConfig(transactionMode = ISOLATED)` uses a separate transaction and commits data, requiring proper cleanup. Do not choose `ISOLATED` just to "make data visible" without understanding its commit lifecycle.

When complex business data builders or parameterized states are needed, Java factories are usually easier to control than long SQL scripts.

## 13. Transactions, Asynchronous Work, and Cleanup Are Three Separate Stories

In repository slices, `@DataJpaTest` typically rolls back data after each test. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP requests run on another thread. With Kafka listeners, consumers also have their own processing/transaction lifecycles.

```mermaid
sequenceDiagram
    participant J as JUnit test
    participant H as HTTP Server thread
    participant D as PostgreSQL
    participant K as Kafka Consumer
    J->>J: @BeforeEach generates externalId
    J->>H: POST /orders
    H->>D: BEGIN / INSERT order + outbox / COMMIT
    H-->>J: HTTP 202
    K->>D: Update status / COMMIT
    J->>D: Read committed result
    J->>J: @AfterEach scoped cleanup
```

**Consequence:** `@AfterEach` cleanup must not run before consumers/publishers finish the work the test verifies. Deleting an order before a retry worker executes can cause the worker to create new data or emit spurious errors after the test finishes.

For HTTP/Kafka integration:

1. Use dedicated `externalId`, `orderId`, `eventId` per test.
2. Trigger the right workflow and wait on business conditions with a bound (`Awaitility`).
3. Query results from an independent transaction/connection after commit.
4. If the suite shares a database/broker, clean up **only test-owned data** or use isolated schemas/databases.
5. Wait for background tasks to quiesce or isolate schedulers before teardown.

Do not use `Thread.sleep(5000)` to "ensure" the consumer ran. Use polling:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` is an illustrative helper and must query the real committed source. Timeout thresholds depend on actual CI speed and policy; never use wait durations to mask connection or fixture bugs.

## 14. Fixtures for Kafka, HTTP Stubs, and Stateful Dependencies

When testing messaging or HTTP dependencies, fixtures can live outside the database:

| Component | Input Fixture | Easily Leaked State | Isolation Strategy |
| --- | --- | --- | --- |
| PostgreSQL | Order/outbox/reference data | Rows, FKs, migrations, locks | Proper transaction rollback, unique keys, dedicated schema/container |
| Kafka | Topic, `order.created` event, consumer group | Old messages, offsets, retry/DLQ | Dedicated group/topic/event IDs, wait for subscription |
| WireMock | Stub `POST /reservations` 200/503 | Mappings, scenarios, request journal | Per-test server or controlled reset |
| Redis/cache | Locks, cache keys, TTL | Keys/locks from previous cases | Dedicated key prefix, scoped reset |
| Scheduler | Retry job, next retry time | Jobs pending execution after test | Fake clock/controlled scheduler or scoped job |
| Spring singleton | Circuit breaker, map cache, HTTP client | Old state/cache or stale base URL | Aligned context/resource lifecycles |

### 14.1. Kafka Tests Need Readiness and Independent IDs

A good fixture might generate:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String groupId = "order-it-" + suiteId;
String eventId = UUID.randomUUID().toString();
```

Generating a `groupId` alone is not enough: the app consumer must **actually use that value**, topics and partitions/offsets must be configured, and consumer assignment must be ready before publishing. If multiple tests share a Kafka broker, an older consumer might pick up another test's messages; consider separate brokers/topics when verifying side effects.

Place topic creation/broker startup in class- or suite-level infrastructure. Place `eventId`, payloads, and processing expectations in per-test fixtures. Never pre-send all events in `@BeforeAll` and make subsequent tests depend on processing order.

### 14.2. Stateful HTTP Stubs

A WireMock test returning `503` twice then `200` mutates scenario state. If the stub server is shared, a later test can start in the `recovered` state and pass green without exercising retries.

Fix: use a dedicated server per test like the extension in section 10, or perform controlled resets of mappings, scenarios, and the request journal in `@BeforeEach`. If tests run in parallel against **one** server, `resetAll()` from test A can wipe test B's stubs; at that point you need separate servers, separate ports, or limited parallelism.

### 14.3. Do Not Assume Transaction Rollback Cleans Up Everything

Even if the database rolls back, events already published to Kafka or HTTP calls already sent to external dependencies **do not automatically roll back**. Those side effects require idempotency keys, infrastructure isolation, reconciliation capability, and an explicit fixture/cleanup policy. A test named `givenDuplicateEvent_thenSingleReservationEffect` must verify the business effect, not just HTTP call counts.

## 15. Ordering of Multiple Extensions and Lifecycle Coordination Bugs

When registering multiple extensions, do not assume every callback runs in your preferred order without checking JUnit's rules. For extensions that "wrap" an operation, before/after callbacks typically follow **wrapping order**: before-callbacks run in one order and after-callbacks run in reverse order to close resources stack-style.

Risks include:

- Extension A needs a resource created by B, but A runs before B.
- Both a `ParameterResolver` and Spring's resolver claim the same parameter.
- One extension creates a `per-test` server while a Spring bean cached an older URL.
- An `@AfterEach` manually stops a container also managed by `@Container`.
- An extension creates a global fixture in `BeforeAll` while parallel tests mutate that data.

If dependencies exist between extensions, **declare them explicitly and register using JUnit-supported ordering mechanisms**, or consolidate into one cohesive infrastructure extension. Do not rely unconsciously on field/class reflection order; upgrading JUnit or Spring can shift implicit ordering.

### 15.1. Failures During Setup and Cleanup

When fixture setup fails, a test must **fail clearly with the setup cause**, rather than pretending a business assertion failed. Extensions should:

- Log resource startup failures with helpful names and ports/context.
- Close partially started resources if setup aborts midway.
- Store state in a properly scoped `ExtensionContext.Store`; avoid uncleaned static maps.
- Never swallow cleanup exceptions if they indicate serious resource leaks.

`TestWatcher` can add diagnostic details, but it is not a sole cleanup mechanism. Cleanup must bind to `AfterEachCallback`, `AfterAllCallback`, `CloseableResource`, or the resource management API appropriate for your JUnit version.

## 16. Naming Fixtures and Callbacks So Tests Read Like Specifications

A test suite is easier to read when fixture names express data and behavior:

| Avoid | Prefer |
| --- | --- |
| `setUpEverything()` | `givenPendingOrder()`, `startInventoryStub()` |
| `createData()` | `pendingOrderWithExternalId(...)` |
| `mockResponse()` | `inventoryReturns503Then200()` |
| `cleanupDatabase()` (unconditional delete) | `deleteOrdersOwnedByTest(...)` |
| `getStatus()` | `loadCommittedOrderStatus(...)` |
| `testRetry()` | `givenInventory503_whenConsuming_thenSchedulesRetry()` |

Not every `@BeforeEach` must be named `setUp` or every `@AfterEach` named `tearDown`. Lifecycle methods can have descriptive names showing **who creates** fixtures and **who cleans** resources. If data serves only one test, keep it close to that test even if a few lines repeat.

Test data builders/factories should limit arbitrary randomness. UUIDs for isolating IDs are sensible; however, statuses, quantities, timestamps, and retry counts should be deterministic for reproducing failures. When testing expiry, inject a `Clock` to control business time rather than letting tests produce different outcomes on different calendar days.

## 17. Configuring Builds and CI So Lifecycles Work Correctly

In-code configurations only take effect if the build runs the right test engine and provisions the right environment.

**Baseline conditions:**

- JUnit Jupiter API and runtime/engine are declared; in Gradle, `Test` tasks run JUnit Platform (e.g., `useJUnitPlatform()`).
- Testcontainers Java/JUnit Jupiter modules and PostgreSQL/Kafka modules are compatible with the active version.
- Spring Boot test dependencies align with Spring TestContext, JUnit, and database drivers.
- A Docker-compatible runtime is provided by the runner with proper permissions, image caches/pulls, and compute resources.
- Test reports and container logs are retained when jobs fail.

Example suite tagging:

```java
@Tag("integration")
@Testcontainers
@SpringBootTest
class OrderReservationFlowIT {
    // ...
}
```

`@Tag("integration")` only filters tests if the build/CI actually configures a tag filter. The `*IT` suffix is a convention: Maven Failsafe can be configured to run these in `integration-test`/`verify`, while Gradle needs an integration test task/source set to separate them. Do not assume `./gradlew integrationTest` always exists; it only works when the project defines that task.

### 17.1. Do Not Unthinkingly Put Heavy Startup Costs in `@BeforeEach`

Restarting Kafka and PostgreSQL for every method drags out the suite. If tests can isolate data per method while sharing dependencies, create containers per class or suite; use `@BeforeEach` only to seed small data, reset stub state, and choose unique business keys.

However, migration tests proving an upgrade path from a clean database may require an isolated container/schema. Do not optimize those away by reusing a schema migrated in a previous run.

### 17.2. Passing Standalone Is Not Enough

After changing fixture lifecycles, run appropriate verification checks:

1. Standalone test: confirms basic setup/cleanup.
2. Tests within the class: uncovers state leaks across methods.
3. Classes across the suite: catches Spring context caching or stopped shared containers.
4. Reordered/repeated runs when order coupling is suspected.
5. Clean CI runner execution: ensures no reliance on leftover data/containers on a developer laptop.

You do not need unit tests just to verify a simple callback calls a helper; use real integration tests verifying outcomes and check lifecycles at failure-prone boundaries.

## 18. Decision Table: Callback, Factory, Extension, or Framework?

| Practical Need | Approach to Consider | Why? |
| --- | --- | --- |
| One test needs an unusual order | Arrange directly inside the method | Given stays close to assertions, no hidden side effects |
| Many tests use the same Order shape | Fixture factory/builder | Reuses object construction while letting each test control persistence |
| Every test in a class needs an initial order | `@BeforeEach` | Shared precondition, per-method scope |
| Need to clean up files/sockets per method | `@AfterEach`, `@TempDir`, or dedicated extension | Cleanup tied to owning lifecycle |
| Heavy resource shared across one class | Static `@Container` or `@BeforeAll`/`@AfterAll` | Avoids repeated restarts, clear ownership |
| Many classes need the same HTTP stub mechanism | JUnit extension with Store/ParameterResolver | Reusable lifecycle code with per-test isolation |
| Spring beans need dynamic endpoints before context init | `@DynamicPropertySource`, `@ServiceConnection` where supported | Supplies endpoints at bean creation time |
| Static SQL reference data in Spring tests | `@Sql` or explicit migration seeds | Easy to audit SQL and transaction boundaries |
| App performs real HTTP/Kafka commits outside test tx | Per-test fixtures + independent namespaces/cleanup | JUnit rollback cannot undo external side effects |
| Parallel suite has global state | Separate containers/schemas/stubs or serialize affected group | Prevents tests from wiping/resetting each other's resources |

**There is no single "fixture framework" ideal for every test.** Extract repetitive infrastructure into extensions or support code, while keeping business data and expectations visible in the tests.

## 19. Three-Step Practice Exercise

### Step A — Lifecycle Callbacks for a Repository

Create `OrderRepositoryIT` using PostgreSQL Testcontainers; use `@BeforeEach` to create a `PENDING` order with a unique ID. Write two tests: reloading the order and verifying the unique constraint on `externalOrderId`. Demonstrate that `@DataJpaTest` rolls back fixture data, **without claiming that as commit proof**.

### Step B — Extension for an HTTP Stub

Create `InventoryStubExtension` implementing `BeforeEachCallback`, `AfterEachCallback`, and `ParameterResolver`. Write three cases using a real HTTP client:

| Scenario | Stub | Expectation |
| --- | --- | --- |
| Success | 200 + valid reservation | Response parsed properly |
| Transient error | 503 | Client classifies retryable error per contract |
| Malformed data | 200 + `reservationId=null` | Does not falsely confirm success |

Run cases in different orders and in parallel where suitable; verify each method gets its own stub, port, and request journal. If using `@SpringBootTest`, explain why a per-method extension cannot dynamically swap the base URL of a pre-initialized Spring singleton.

### Step C — Full Flow with Transactions and Consumers

Run an Order API → PostgreSQL/outbox → Kafka → Inventory stub → PostgreSQL test. Fixtures generate unique `externalOrderId` and `eventId`. Use Awaitility to wait for `CONFIRMED`, checking the outbox and idempotency key. If sharing the broker/database with other tests, document namespace/topic/group isolation or post-worker cleanup.

### Self-Check Questions

1. How does `@BeforeEach` differ from an extension's `BeforeEachCallback` in timing and responsibility?
2. Why can creating a shared `PENDING` order in `@BeforeAll` cause parallel tests to interfere with each other?
3. Why can `@DataJpaTest` roll back an order created in `@BeforeEach` yet fail to roll back an order created by an HTTP server thread?
4. When should fixtures stay in the test method rather than an extension?
5. Why can an extension starting an HTTP stub in `BeforeEachCallback` clash with a Spring HTTP client singleton?
6. How does `ExtensionContext.Store` improve over a `static Map` for holding resources?
7. When both JUnit and Spring provide a `ParameterResolver`, what can happen?
8. What bugs can calling `TRUNCATE` on an entire table in `@AfterEach` cause in a parallel suite?
9. If a Kafka listener keeps retrying after test teardown, which fixtures or data might change unexpectedly?
10. Why does separating infrastructure fixtures from business fixtures make CI flakiness easier to diagnose?

## 20. Pre-Merge Fixture Checklist

- [ ] Infrastructure, Given data, runtime state, and assertions are clearly separated.
- [ ] `@BeforeEach` only creates fixtures needed by tests in scope without emitting unrelated events.
- [ ] `@BeforeAll` only prepares safely shared resources/data.
- [ ] `@AfterEach` / `@AfterAll` clean up only resources owned by the test/class without breaking other tests.
- [ ] Extensions have single responsibilities and use `ExtensionContext.Store` or scoped resource APIs.
- [ ] No `ParameterResolver` conflicts or hidden callback ordering assumptions.
- [ ] Spring contexts never retain endpoints of stopped containers/stubs.
- [ ] All HTTP, Kafka, and database dependencies run for real when the test claims to verify them.
- [ ] Fixtures have unique IDs and do not depend on earlier tests' data.
- [ ] `@Transactional`, rollback, and commit behavior between test threads and HTTP/Kafka worker threads is well understood.
- [ ] Topics/groups, stub scenarios, caches, and scheduled jobs are isolated as needed.
- [ ] Asynchronous tests wait on bounded conditions rather than fixed `Thread.sleep`.
- [ ] Build runs JUnit Jupiter/Testcontainers cleanly and saves reports/logs on failure.
- [ ] Suite passes standalone, together, and on clean CI runners.
- [ ] Fixture code keeps Given conditions readable instead of burying business context under heavy abstractions.

## 21. Summary

`@BeforeEach`, `@AfterEach`, `@BeforeAll`, and `@AfterAll` work well for expressing **single-class** fixtures and clearly scoped resources. **JUnit extensions** are useful when reusing resource startup/shutdown mechanics, injecting parameters, or applying uniform rules across multiple classes. Both must coordinate properly with Spring TestContext and Testcontainers: infrastructure has an appropriate lifecycle; business data stays independent per test; and transactions plus non-database side effects are verified and cleaned up explicitly. Choosing fixtures by **ownership, lifecycle, and observability** makes integration tests faster, easier to read, and stable in CI.
