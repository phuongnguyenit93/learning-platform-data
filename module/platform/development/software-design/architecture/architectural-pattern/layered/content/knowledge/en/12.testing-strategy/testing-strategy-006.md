# Choosing Mocks, Stubs, Fakes, or Real Infrastructure Based on What Must Be Proven

When testing a component, we often must decide whether to replace a dependency with a mock, stub, fake, or connect to real infrastructure. Choosing poorly can yield fast tests that prove nothing important, or heavy, slow, flaky tests due to environmental dependencies. The right choice starts with the question: **what does this test need to prove?**

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software with a layered architecture — this lesson focuses on choosing test doubles and infrastructure according to the boundary under test. We distinguish mocks, stubs, fakes, and real implementations; examine what to isolate in presentation, application, business, and data access layers; and choose a test level that is sufficiently trustworthy at a reasonable cost.

## 1. Start from the evidence to obtain

A test is only meaningful when its result provides evidence for a specific property of the system. Before picking a tool, write down the claim to prove in terms of observable behavior.

For example, with an ordering feature:

- When the customer does not exist, the use case rejects order creation and saves no data.
- When the order is valid, the service saves the order and records the outbox entry in the same transaction.
- The JPA repository maps the entity accurately and queries the database properly.
- The controller converts the HTTP request into a command and returns the right status code.
- The payment adapter sends the right URL, headers, payload, and idempotency key.

These claims require different kinds of evidence. Unit tests for business logic can use real objects and a fake repository. Repository tests need a real database to prove SQL, mappings, and constraints. HTTP adapter tests need an HTTP server that can observe requests. A mock asserting that a method was called cannot prove the SQL runs properly on the database.

Avoid vague goals like "test that the service works." Instead, specify the inputs, preconditions, outcomes, and side effects to verify. Once you know what needs to be proven, choosing the test double becomes clear.

## 2. Distinguishing mocks, stubs, fakes, and real implementations

Test double terms are often used interchangeably. In practice, what matters is understanding each type's role in a test.

| Type | How it works | What is it used to prove? | Example |
|---|---|---|---|
| Stub | Returns preconfigured data when called | The component handles a specific response properly | `PaymentGateway` returns `DECLINED` |
| Mock | Records interactions so tests can verify calls, arguments, or order when needed | The component emits an interaction required by the contract | Verify `outboxRepository.save(event)` was called once |
| Fake | Alternative implementation with working behavior simpler than production | Consumer logic works against a stateful implementation | Repository storing data in an in-memory `Map` |
| Spy | Wraps or observes a real object to monitor interactions | A specific interaction with the wrapped object | Spy records method calls while still executing real behavior |
| Real infrastructure | Uses actual implementations like a database, broker, or deployed service | Technical integration, protocol, transaction, SQL, or real wiring | PostgreSQL running via Testcontainers |

A mock can be configured to return data like a stub, so boundaries between library names are not always absolute. Refer to them by the role the test uses: supplying canned answers, checking interactions, or executing substitute behavior.

### Stub: controlling a dependency's response

Suppose the use case needs a payment result. In the test, we want to exercise the declined branch without calling the real provider:

```java
PaymentGateway gateway = request ->
    AuthorizationResult.declined("INSUFFICIENT_FUNDS");

AuthorizeOrderPayment useCase = new AuthorizeOrderPayment(gateway);
AuthorizationResult result = useCase.authorize(samplePaymentRequest());

assertEquals(AuthorizationStatus.DECLINED, result.status());
```

The lambda acts as a stub: it supplies a predefined response so the test can check result-handling logic. The test needs no knowledge of HTTP clients or credentials.

### Mock: verifying meaningful interactions

With Mockito, you can verify an outbox message is created when the use case completes:

```java
@Test
void savesOrderAndRecordsEvent() {
    OrderRepository orders = mock(OrderRepository.class);
    OutboxRepository outbox = mock(OutboxRepository.class);
    PlaceOrderService service = new PlaceOrderService(orders, outbox);

    service.place(validCommand());

    verify(orders).save(any(Order.class));
    verify(outbox).save(argThat(message ->
        message.eventType().equals("OrderPlaced")
    ));
}
```

Mocks help confirm interactions with dependencies. However, this test only proves the two methods were called matching the checked matchers; it does not prove both operations commit together, SQL is valid, or a broker receives the message. Those require separate integration tests.

Only verify interactions when the interaction is an important part of the contract. If a test verifies every getter, setter, or internal call sequence with no external meaning, it will break easily during refactoring even when production behavior has not changed.

### Fake: an alternative implementation with working behavior

A fake repository can store entities in memory to test a use case:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> store = new HashMap<>();

    @Override
    public void save(Order order) {
        store.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id));
    }
}
```

The fake implements part of the repository's behavior and can be reused across tests. It is helpful when saving/reading real state is needed without a database. However, this fake does not simulate PostgreSQL transactions, SQL, locking, constraints, data types, or concurrency behavior. You must not infer that passing with a fake means the JPA adapter works properly.

### Real implementation

When the question is "does the repository work properly against PostgreSQL?", you need to run real PostgreSQL or a sufficiently compatible environment to verify it. When the question is "does the HTTP client send the right headers and handle timeouts?", you need a test HTTP server that can accept real requests. Real infrastructure provides integration evidence, but typically takes longer and requires managing data, network ports, startup, and cleanup.

## 3. Choosing along layered architecture boundaries

Each layer has different responsibilities, so appropriate test doubles also differ. The table below serves as a guideline, not a rigid rule for every project.

| Component under test | What to prove | Commonly suitable choice |
|---|---|---|
| Entity and value object | Invariants, calculations, and state transitions | Real objects; do not mock the object under test |
| Domain service / policy | Business rules for defined inputs | Real objects; stubs/fakes for external collaborators if needed |
| Application service | Use case orchestration and reactions to dependency outcomes | Fakes or stubs for ports; mocks for meaningful interactions |
| Controller | HTTP binding, validation, status codes, and responses | MockMvc/WebTestClient with faked or mocked application dependencies |
| Repository / DAO | SQL, mappings, queries, constraints, and transactions | Compatible real database, typically via Testcontainers |
| HTTP adapter | URLs, headers, serialization, timeouts, and response mapping | Stub HTTP server such as WireMock or MockWebServer |
| Message consumer | Deserialization, duplicate handling, commit, and ack | Unit tests with fake messages; broker integration when proving protocol/ack |
| Composition root / Spring wiring | Beans are created and dependencies are wired properly | Spring context test with matching configuration |

One layer may need multiple test levels. For example, an application service can have unit tests using fakes to cover business branches, alongside a few integration tests verifying real transactions with repositories. You do not need to pick only one type of test double for an entire class.

## 4. Unit testing business logic with real objects

Entities and value objects are usually the objects a test must check directly. Mocking them destroys the very behavior you need to prove.

For example, `Order` enforces the invariant that only draft orders can have lines added:

```java
@Test
void cannotAddLineAfterOrderIsPlaced() {
    Order order = new Order(OrderId.newId());
    order.addLine(validLine());
    order.place();

    assertThrows(IllegalStateException.class,
        () -> order.addLine(anotherValidLine()));
}
```

The test instantiates a real `Order` and invokes real behavior. Do not mock `Order` because the goal is to prove the entity's own invariants. If `Order` depends on an external service, that may be a sign to review the design: entities should generally enforce rules based on state they own, while external calls are orchestrated in the application layer or a suitable domain service.

For a time-dependent policy, inject `Clock` and use a fixed clock:

```java
@Test
void deadlineIsExpiredAtBoundary() {
    Instant deadline = Instant.parse("2026-08-01T12:00:00Z");
    Clock clock = Clock.fixed(deadline, ZoneOffset.UTC);
    PaymentDeadlinePolicy policy = new PaymentDeadlinePolicy(clock);

    assertTrue(policy.isExpired(deadline));
}
```

Here `Clock.fixed` is a real Java dependency configured for the test. There is no need to mock `Clock` because the API already provides a fixed, clear, and predictable implementation.

## 5. Testing application services with fakes or stubs

Application services usually orchestrate repositories, gateways, publishers, or other ports. Unit tests should focus on use case decisions and orchestration flow rather than repeating SQL or HTTP details.

Suppose `CancelOrderService` needs to load an order and persist the cancelled state. You can use a fake repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> orders = new HashMap<>();

    void add(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id));
    }
}

@Test
void cancellationChangesOrderState() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    Order order = placedOrder();
    repository.add(order);

    CancelOrderService service = new CancelOrderService(repository);
    service.cancel(order.id());

    assertEquals(OrderStatus.CANCELLED,
        repository.findById(order.id()).orElseThrow().status());
}
```

A fake fits well because the test checks the persisted state after running the use case. If you only want to control `findById` results and verify `save` was called, stubs and mocks can be shorter. Choose the option that expresses intent most clearly, avoiding building a fake framework more complex than the logic under test.

For dependency failures, a stub can return `Optional.empty()` or throw an exception per contract. The test then verifies the service throws the right business error and skips subsequent steps. These tests should check observable results such as order status, dispatched commands, or return values.

## 6. When to use mocks and when to avoid them?

Mocks are especially useful when you want to verify a mandatory side effect or an interaction that is hard to observe through final state. For example:

- The service must call the payment gateway with an idempotency key tied to the payment attempt.
- The application service must write an event to the outbox port.
- When an access check fails, the repository must not be called to avoid data access.
- An adapter must pass the right parameters to an underlying client.

Mocks are generally unsuitable when:

- Mocking the entity/value object whose behavior the test needs to verify.
- Mocking every collaborator and checking only internal call sequences.
- Using a mocked repository to conclude SQL or mappings are correct.
- Using a mocked transaction manager to conclude rollback actually works.
- Mocking a complex library so heavily that the test validates mock assumptions rather than the application.

A sign of over-mocking is when minor implementation changes break many tests even though outputs and product behavior remain identical. In that case, consider fakes, real objects, or asserting output state rather than interaction details.

## 7. When does a repository need a real database?

A repository is the boundary between the application model and storage mechanisms. Unit tests with mocks can verify the application service calls the repository, but do not prove the repository implementation works.

With Spring Data JPA/JDBC, a real database or compatible test database is required when verifying:

- Entities and relationships map properly.
- JPQL, native SQL, query methods, and projections return accurate data.
- `NULL`, collation, precision/scale, timezones, and data types behave as expected.
- Unique constraints, foreign keys, check constraints, and indexes take effect.
- Transaction commit/rollback and isolation behave appropriately.
- Queries work under the production database dialect.

Example of testing a repository with PostgreSQL via Testcontainers:

```java
@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class JpaOrderRepositoryTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderJpaRepository repository;

    @Test
    void persistsAndLoadsOrder() {
        OrderJpaEntity entity = sampleOrderEntity();

        repository.saveAndFlush(entity);

        OrderJpaEntity loaded = repository.findById(entity.getId()).orElseThrow();
        assertEquals(entity.getCustomerId(), loaded.getCustomerId());
    }
}
```

This illustrative snippet requires compatible Spring Boot test, Spring Data JPA, and Testcontainers PostgreSQL dependencies. `@DataJpaTest` configures the JPA test slice; `@Testcontainers` starts the database container. If the project uses migrations like Flyway or Liquibase, add tests verifying the schema built by production migrations rather than relying solely on entity-generated schemas.

Some test slices automatically roll back test transactions after each method. That helps isolate data but does not fully prove transaction boundaries for an externally invoked use case. For application service rollback tests, manage test transactions explicitly to observe actual commit/rollback, or use integration tests where an outer test transaction does not mask the outcome.

### Is H2 or a substitute database enough?

In-memory databases like H2 start fast and can work for simple queries. However, dialects, data types, locks, isolation, JSON, sequences, or SQL functions may differ from the production database. If the application depends on PostgreSQL, MySQL, or SQL Server for those features, use the matching engine for critical integration tests. Only use a substitute database when you have confirmed the test does not depend on production-specific behavior.

## 8. HTTP adapters need an observable test server

If an adapter calls an external API, mocking `PaymentHttpClient` only proves the adapter invoked the client with expected arguments. It does not prove the URL is constructed properly, headers are sent, JSON serializes correctly, or responses parse accurately.

An HTTP stub server like WireMock or MockWebServer lets the adapter send real HTTP requests to a local server while the test controls responses:

```java
@Test
void sendsIdempotencyKeyAndMapsApprovedResponse() {
    wireMockServer.stubFor(post(urlEqualTo("/payments/authorize"))
        .withHeader("Authorization", equalTo("Bearer test-token"))
        .withHeader("Idempotency-Key", equalTo("payment-123"))
        .willReturn(okJson("""
            {"status":"APPROVED","reference":"pay-789"}
            """)));

    AuthorizationResult result = gateway.authorize(samplePaymentRequest());

    assertEquals(AuthorizationStatus.APPROVED, result.status());
    assertEquals("pay-789", result.reference());
    wireMockServer.verify(postRequestedFor(urlEqualTo("/payments/authorize")));
}
```

The example assumes `wireMockServer` is started on a dynamic port and `gateway` is configured with its base URL pointing to that server. Manage the server lifecycle in tests and shut it down afterward. Use dummy tokens, never production credentials. Tests can also cover error responses, timeouts, malformed bodies, and missing headers.

An HTTP stub server is a controlled mock server, not the production provider. It gives stronger evidence of HTTP protocol and serialization handling than a client mock, but does not prove the real external service is up or shares the same auth policy. For provider contracts, supplement with contract tests or controlled sandbox checks.

## 9. Message brokers and asynchronous dependencies

For message consumers or publishers, the test choice depends on the question:

- To test event-processing logic: call the handler with event objects or fake messages.
- To test serialization/deserialization and headers: use the real serializer and sample messages.
- To test consumer acks, retries, partitions, or broker transactions: use a compatible test broker, typically in a container.
- To test database coordination with an outbox: use a real database; the broker can be stubbed in relay tests, complemented by integration tests with a real broker if protocol verification is needed.

Do not use a mocked broker to conclude that the broker guarantees ordering, durability, or ack semantics. Those properties belong to the real broker and actual configuration.

## 10. Testing Spring wiring and the composition root

Unit tests can instantiate services via constructors and pass fakes directly. However, they do not prove Spring creates the right beans, activates profiles, or injects the right implementations.

When Spring configuration needs verification, use context tests with just enough scope:

- `@WebMvcTest` to verify controllers, binding, and validation; substitute application services with test beans.
- `@DataJpaTest` to verify JPA repositories and mappings against a suitable database.
- `@SpringBootTest` when verifying multiple configurations and beans working together; avoid using it for every unit test due to startup cost.
- `ApplicationContextRunner` or suitable context slices to verify auto-configurations or conditional beans.

For example, if two adapters implement `PaymentGateway`, configuration tests are needed to verify qualifiers/profiles select the intended implementation. A unit test constructing the service directly will not catch missing-bean or bean-ambiguity errors in Spring.

## 11. Isolating data and keeping tests stable

Real infrastructure gives stronger integration evidence but increases cleanup responsibilities. Good tests require isolated data and repeatable results.

- Create separate data per test, using random IDs or dedicated namespaces where appropriate.
- Clean up after tests via transaction rollback, controlled truncation, or isolated databases/containers.
- Never let tests depend on execution order or leftover data from previous tests.
- Use fixed time via `Clock` when testing deadlines, expirations, or schedules.
- Never call production APIs or send real emails in automated tests.
- Configure timeouts and resource limits for containers, brokers, and test servers.
- If tests share a container, ensure data is isolated by schema/database or explicit cleanup.

Flaky integration tests usually indicate shared state, uncontrolled wait times, port conflicts, or external network dependencies. Do not ignore flaky tests because they undermine confidence in the entire test suite.

## 12. An example of deciding based on the test question

Suppose the team is building an ordering feature and needs to choose how to test each question:

| Question to answer | Appropriate test approach | Why |
|---|---|---|
| Are empty orders rejected? | Unit test with real `Order` | Must prove entity invariant |
| Does a missing customer stop the use case before saving? | Application service unit test with stub/mock repository | Need to control lookup result and verify use case behavior |
| Does the repository save order line relationships properly? | Integration test with PostgreSQL | Must prove real mapping and persistence |
| Does the API return 400 when required fields are missing? | MVC slice test with MockMvc | Must prove Spring MVC binding and validation |
| Does the adapter send the right idempotency key to the payment gateway? | Adapter test with HTTP stub server | Must observe actual HTTP request |
| Do order and outbox operations roll back together? | Integration test with real database and transaction manager | Must prove transaction atomicity |
| Does Spring select the right adapter for the production profile? | Context test with matching profile and configuration | Must prove composition root and bean wiring |

You do not need to run all of these tests on every single change. Pick tests closest to the risk of the change and maintain an integration suite covering key boundaries.

## 13. Signs of choosing the wrong test double

- **Over-mocking:** tests verify many internal calls, break easily on refactoring, and say little about behavior.
- **Overly simple fake used to draw conclusions about the database:** fakes lack SQL, transactions, locks, or constraints of a real database.
- **Stubs that omit error contracts:** tests only supply success responses, missing timeouts, auth failures, or rejections.
- **Using real infrastructure for every test:** suites become slow, hard to run locally, and burdensome for daily development.
- **Using fake infrastructure for the property under proof:** a mocked broker does not prove acks; a mocked repository does not prove mappings.
- **Mocking the object under test itself:** tests do not execute the logic being verified.
- **Unisolated data:** outcomes depend on execution order or environment.
- **Unverified real configuration:** unit tests pass while the Spring context fails to start due to missing or duplicate beans.

## 14. Process for choosing mocks, stubs, fakes, or real infrastructure

Before writing a test, answer in order:

1. **Which property must be proven?** Business behavior, interaction, mapping, transaction, protocol, or wiring?
2. **Which boundary holds that property?** Entity, application service, repository, HTTP adapter, broker, or Spring container?
3. **Can real objects be used without pulling in infrastructure?** If yes, prefer real objects for the logic under test.
4. **Do you need to control a response or verify an interaction?** Use stubs for responses; mocks when interactions are part of the contract.
5. **Do you need stateful substitute behavior?** Use a fake if it stays simple and meaningful.
6. **Does the property depend on real technology?** Use a compatible database, broker, HTTP server, or Spring context for evidence.
7. **Can it be isolated and cleaned up?** Plan data, timeouts, lifecycle, and cleanup before adding infrastructure tests.
8. **Does the test check behavior or implementation details?** If non-behavioral refactoring breaks tests en masse, review your mocking and assertions.

There is no fixed mock/fake/integration ratio right for every project. A domain-heavy system may have many unit tests with real objects; an integration-heavy system may need more contract and integration tests. What matters is that each test provides evidence matching its goal.

When choosing mocks, stubs, fakes, or real infrastructure based on what must be proven, the test suite gains clear boundaries: small tests verify logic quickly, integration tests verify real technology and connections, and configuration tests verify the application is wired properly. As a result, a layered architecture remains easy to test per responsibility while providing evidence that layers work accurately together at runtime.
