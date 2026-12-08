# Testing Strategy

## Cross-Layer Integration Testing for Critical Use Cases

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to Organize Software with Layered Architecture** — a critical use case typically traverses multiple boundaries: an HTTP controller accepts the request, an application service orchestrates, a domain model applies rules, a repository persists data, and adapters communicate with external systems. Testing each class in isolation does not prove all these parts work together properly when assembled.

**Cross-layer integration testing** verifies a realistic business flow passing through the application's major components and boundaries. The goal is to catch defects in wiring, mapping, transactions, queries, security, and contracts between layers — defects that may not appear when components are tested individually.

This lesson uses an ordering example in Java/Spring. The right strategy is not starting every dependent system in every test; you must choose an integration scope wide enough to test the use case's risks while keeping data and external services controllable.

## 1. Why is cross-layer testing needed?

A unit test suite might verify that `Order` calculates totals correctly, `PlaceOrderService` calls the repository, and the controller maps responses. Yet those tests can still pass even when:

- Spring fails to create a bean or injects the wrong implementation.
- The controller maps the wrong JSON field into the command.
- A repository query uses the wrong column name, wrong relationship, or is incompatible with the database dialect.
- JPA mapping drops values when saving and reloading.
- A transaction fails to span operations that must commit/roll back together.
- An exception translates into an HTTP status or response body violating the contract.
- An external adapter sends the wrong payload, or timeouts/errors are mishandled.
- Security filters, method security, or serialization settings alter the actual outcome.

Integration tests provide evidence that collaborating components work together along a specific flow. They complement unit tests and isolated adapter tests rather than replacing them.

### Distinguishing test scopes

| Test type | Typical scope | Primary question |
| --- | --- | --- |
| Unit test | A single class or small model; dependencies replaced with fakes/mocks | Are the rules or algorithms correct? |
| Adapter integration test | Repository with database, HTTP client with stub server, serializer with schema | Do two technical components communicate accurately? |
| Cross-layer integration test | Multiple layers of a use case, typically controller to database | Do the layers coordinate properly and uphold contracts? |
| End-to-end test | Application running close to deployment environment, possibly multiple processes/services | Does the complete system fulfill the user journey? |

Boundaries between types vary by organization. A `@SpringBootTest` with MockMvc and a real database is usually called an integration test; it is not necessarily end-to-end if it does not traverse real networks, gateways, or production-like services.

## 2. Selecting use cases to test

Not every method needs a cross-layer integration test. Prioritize use cases with high impact if wrong, many boundaries, or high integration risk:

- Order placement, payment, refunds, cancellations, or booking confirmations.
- Multi-step data updates that must commit or roll back together.
- Flows depending on access permissions, user state, and user data.
- Read/write flows with complex queries, pagination, locking, or concurrency contention.
- Flows calling external systems, emitting events, or updating an outbox.
- Flows with API or message contracts used by multiple consumers.

For each use case, clearly describe:

1. Inputs and entry point of the flow, such as `POST /orders`.
2. Success outcome observable by the caller.
3. Business invariants to preserve after execution.
4. Data that must be written or must not be written upon failure.
5. Participating adapters and external services.
6. Important errors that must map to predictable outcomes.

This description forms the basis for designing fixtures, assertions, and integration scope.

## 3. Choosing the right integration scope

A cross-layer test should generally use real application components across the boundaries it aims to verify. For an order-creation flow, the scope might look like:

```text
HTTP request
    |
    v
OrderController
    |
    v
PlaceOrderService
    |
    +----> Order (domain rules)
    |
    +----> OrderRepository port
                 |
                 v
           JpaOrderRepository
                 |
                 v
             Database

PlaceOrderService ----> Payment adapter ----> Stub payment server
                    \
                     +--> Outbox repository --> Database
```

For tests focused on mapping and transactions, you can use:

- A real Spring application context to verify bean wiring and proxies.
- The real controller via MockMvc or real HTTP.
- Real application service, domain model, and repository.
- A database of the same type or strictly compatible with runtime.
- A stub server for external systems to control responses, timeouts, and errors.

Do not mock `PlaceOrderService` or `OrderRepository` in a test designed to verify the controller → application → database flow itself. Mock at boundaries external to the system under test, such as payment gateways, shipping carriers, or remote identity providers. If the test goal is verifying a single adapter, the scope can be narrower.

## 4. Using Spring Boot Test and a real database

`@SpringBootTest` initializes the application context per Spring Boot configuration. `@AutoConfigureMockMvc` provides MockMvc to send requests through Spring MVC without opening an HTTP port. For the database, Testcontainers can launch an ephemeral instance of the same DBMS the application uses.

Example test setup with PostgreSQL:

```java
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class PlaceOrderIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
}
```

This is an illustrative skeleton; add test dependencies matching your project's Spring Boot, JUnit, Testcontainers, and PostgreSQL driver versions. On Spring Boot versions supporting `@ServiceConnection`, you can configure the container connection that way instead of `@DynamicPropertySource`.

A real database verifies dialects, constraints, data types, locking, transactions, and query behavior closer to production. H2 can help for quick tests, but do not assume H2 matches PostgreSQL or MySQL in SQL, isolation, sequences, indexes, constraints, and locking.

### Preparing schema and baseline data

Integration tests should use schemas built by the same migration tool the application deploys, such as Flyway or Liquibase. This catches migration errors, mismatched column names, and differences between test and production schemas.

Fixtures should be small, explicit, and independent across tests. Create products, customers, and inventory using clearly named builders or helpers; avoid relying on leftover data from another test. Use deterministic IDs or capture IDs returned by setup steps so assertions do not rely on record ordering.

## 5. Testing the happy path from HTTP to database

A successful order-placement test should verify both the external response and persisted state:

```java
@Test
void createsOrderAndPersistsItsItems() throws Exception {
    UUID productId = insertProduct("Keyboard", new BigDecimal("80.00"));
    UUID customerId = insertCustomer("buyer-" + UUID.randomUUID() + "@example.test");
    insertInventory(productId, 5);

    MvcResult result = mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerId": "%s",
                  "items": [{"productId": "%s", "quantity": 2}]
                }
                """.formatted(customerId, productId)))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.id").isNotEmpty())
        .andExpect(jsonPath("$.status").value("PLACED"))
        .andReturn();

    String orderIdValue = JsonPath.read(
        result.getResponse().getContentAsString(), "$.id");
    UUID orderId = UUID.fromString(orderIdValue);

    assertThat(jdbc.queryForObject(
        "select count(*) from orders where customer_id = ?",
        Integer.class, customerId)).isEqualTo(1);

    assertThat(jdbc.queryForObject(
        "select available from inventory where product_id = ?",
        Integer.class, productId)).isEqualTo(3);

    assertThat(jdbc.queryForObject(
        "select count(*) from order_items where order_id = ?",
        Integer.class, orderId)).isEqualTo(1);
}
```

Helpers `insertProduct`, `insertCustomer`, and `insertInventory` represent fixture setup; real projects can use repository test helpers or SQL scripts. JSON structure, table names, and responses are examples and must match the actual API.

This test flows through controller, application service, domain, and persistence adapter. Database assertions prove data was actually written, rather than merely checking that a mock repository received a call. If the use case also creates an outbox record or calls a payment adapter, verify those side effects at their proper boundaries.

### What should assertions check?

- HTTP status, content type, and public response fields.
- Identifiers or correlations needed to query results.
- Aggregate data and related rows persisted properly.
- Monetary values, quantities, statuses, and timestamps preserving their meaning.
- Inventory or balances adjusted according to invariants.
- Event/outbox records created accurately if required by the use case.
- No extra rows or unintended side effects.

Do not check only HTTP 201. A success response missing order items or failing to update inventory is still an integration bug.

## 6. Testing errors and cross-layer rollbacks

A critical use case must verify data is never left half-written when a step fails. For example, if creating an order must write the order, order items, and reservation in the same database transaction, a failure writing items must roll back all changes belonging to that transaction.

Cases to consider:

| Scenario | Outcome to verify |
| --- | --- |
| Malformed request | HTTP 400; no order created or inventory changed |
| Product does not exist | Business error mapped accurately; no partial order |
| Invalid quantity or insufficient stock | No order persisted as successful; inventory non-negative |
| Repository constraint error | Transaction rolls back per policy; response does not report success |
| External adapter rejects payment | Order and reservation statuses follow the designed workflow |
| Caller lacks permission | Appropriate HTTP 401/403; no data mutated |

Example testing an insufficient-stock request:

```java
@Test
void rejectsOrderWhenInventoryIsInsufficient() throws Exception {
    UUID productId = insertProduct("Keyboard", new BigDecimal("80.00"));
    UUID customerId = insertCustomer("buyer-" + UUID.randomUUID() + "@example.test");
    insertInventory(productId, 1);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content(orderRequest(customerId, productId, 2)))
        .andExpect(status().isConflict());

    assertThat(countOrdersFor(customerId)).isZero();
    assertThat(availableFor(productId)).isEqualTo(1);
}
```

HTTP 409 is only an illustrative choice; the API contract may use another status. What matters is that assertions match the defined policy and no invalid data is persisted.

### Note on test transactions

Spring Test can open a transaction for a test and roll it back when the test finishes. This is convenient when requests execute synchronously in the same thread, such as standard MockMvc, and services join the current transaction. However, never assume all HTTP tests run inside the test transaction:

- When running a real server with `RANDOM_PORT`, requests execute on a separate thread and the test transaction does not wrap the server-side transaction.
- `REQUIRES_NEW`, async tasks, message listeners, or independent transactions can commit outside the test transaction.
- Bulk SQL operations or data written by separate processes do not necessarily roll back with the test transaction either.

Therefore, tests using a real server or async execution need an explicit data cleanup strategy: dedicated schemas/databases per test suite, dependency-ordered table truncation, suitable cleanup transactions, or deleting fixtures by ID. Never let a test pass merely because it rolled back a different transaction from the request's actual transaction.

## 7. Testing external adapters while keeping the cross-layer flow

A use case may call a payment gateway, shipping provider, or identity service. For repeatable tests, replace external endpoints with a controllable stub server. For example, WireMock can return approved payments, declines, timeouts, or malformed payloads.

```java
stubFor(post(urlEqualTo("/payments/authorizations"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"authorizationId":"auth-test-123","status":"APPROVED"}
            """)));
```

After sending the request through the controller, verify the stub received the expected payload and the system saved the appropriate state. For timeouts or 5xx responses, verify bounded retries, idempotency, and final state. Stubs verify HTTP contract handling, not that the real external service is operational; contract tests or provider sandbox checks can add evidence at an appropriate stage.

If the use case uses a transactional outbox, the test should verify the outbox record is written in the same transaction as the order. Whether a worker successfully dispatches the message is a separate flow, testable via publisher/consumer integration tests. Do not force order-placement tests to wait for real emails to be delivered.

## 8. Testing security and contracts between layers

Cross-layer tests should also verify non-database boundaries:

- Request DTOs are validated before the application service runs.
- Unauthenticated callers are rejected; authenticated callers lacking permissions are rejected per policy.
- Users cannot access another user's data simply by swapping an ID in the URL.
- Domain exceptions translate into consistent HTTP responses without leaking stack traces or SQL details.
- Response DTOs do not expose persistence entities, internal fields, or sensitive data.
- Command/result and persistence mappings preserve currency units, identifiers, statuses, and timezones.

For security tests, use the application's real Spring Security configuration and supply principals/authorities via appropriate test support. Disabling filters or mocking the entire security chain prevents the test from proving real security configuration works properly.

## 9. Testing concurrency and data consistency

If a use case reads, checks, and updates data that may be invoked concurrently, include at least one test with multiple independent transactions/connections. For instance, with only 3 units left and multiple requests ordering quantity 1 simultaneously, total successful requests must not exceed 3 and final inventory must never go negative.

Tests must control timing to reproduce contention using barriers/latches or concurrent requests. Verify both final data and how the application handles conflicts: conditional updates, optimistic locking, pessimistic locking, or serialization failures. Never rely on a sequential test to conclude a concurrent flow is safe.

Run these tests on the same database type as production because MVCC, locks, isolation, and constraint semantics vary across engines. If concurrency tests are slow or sensitive, keep their count small, synchronize cleanly, and avoid using `Thread.sleep` as the sole ordering mechanism.

## 10. Keeping tests fast, stable, and diagnosable

Integration tests consume more resources than unit tests. Several principles help control cost:

- Boot only the beans and external services needed for the use case; avoid pulling in the whole system unnecessarily.
- Share one database container across a test suite when safe, while isolating data between tests.
- Use business-named fixture builders, avoiding repetitive hard-to-read SQL setup.
- Never depend on test order, shared mutable data, or wall-clock time.
- Use fixed clocks, stub servers, and deterministic IDs when repeatable results are required.
- Failure assertions should indicate which layer or contract broke rather than only asserting a generic message.
- Run critical tests in CI with migrations and configuration compatible with deployment.

When a test fails, capture the request, response, fixture IDs, and relevant database state for reproduction. Avoid logging tokens, personal data, or sensitive information in test output.

## 11. Checklist for designing a cross-layer test

Before writing a test for a use case, confirm:

1. Are the business goal and invariants to preserve clearly described?
2. Does the test start at the right boundary — controller, message handler, or application service?
3. Which layers and adapters must use real implementations to verify the flow?
4. Does the database match the target engine/dialect and run production migrations?
5. Is fixture data isolated and cleaned up properly?
6. Does the test check both responses and persisted state as well as important side effects?
7. Do error paths confirm proper rollback or compensating state?
8. Are external services stubbed at a controlled boundary?
9. Does the test actually pass through the security, transactions, and proxies used by the application?
10. For concurrent flows, does the test use independent transactions/connections and verify final invariants?

A good cross-layer test suite does not need to simulate every possible combination. It covers the most critical paths, validates contracts between layers, and protects invariants that users and downstream systems depend on.

## Self-check

1. Why should a cross-layer order placement test use a real repository and database instead of mocking `OrderRepository`?
2. When is MockMvc sufficient to test controller flows, and when is running a real server needed?
3. Why does `@Transactional` on a test not guarantee rollback of data modified by a request running on a separate server thread?
4. Where should the payment gateway be stubbed, and what should be verified after the request?
5. How can you verify that a failure in the final step leaves no partial order or reservation behind?
6. Why do concurrency tests require a production-like database engine and multiple independent transactions?
