# Designing a Testing Strategy Around Layer Boundaries and Risks

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Testing Strategy** chapter. The module focuses on organizing software using a layered architecture, where presentation handles external communication, application orchestrates use cases, business/domain protects rules, and data access/infrastructure works with databases or other systems. A testing strategy must reflect these boundaries: verifying the right responsibilities in the right places, choosing test levels based on risk, and keeping feedback fast enough for the team to catch defects frequently.

There is no mandatory ratio of unit tests, integration tests, or end-to-end tests for every project. A small CRUD system and a financial system with complex rules, integrations, and transactions have different risk profiles. The goal is to produce reliable evidence that critical behaviors work correctly, contracts between layers are not broken, and changes in one layer do not silently break another.

## 1. Start from risks and behaviors to protect

Testing is valuable when it answers a specific question: what could go wrong, what is the consequence, and which test detects that failure at a reasonable cost?

In an ordering system, some risks might include:

- The API accepts negative quantities or returns the wrong HTTP status code.
- The application service saves the order but forgets to reserve inventory.
- The domain allows transitioning an order from delivered back to draft.
- The mapper drops the currency or maps the wrong product code.
- The repository queries the wrong data or creates N+1 queries.
- Two concurrent requests together place orders exceeding available stock.
- A package change makes the domain layer depend directly on Spring MVC or JPA.
- The system emits a success notification even though the transaction rolled back.

Test prioritization depends on the likelihood and impact of a failure. A label rendering glitch on an admin screen may have low impact; miscalculating amounts, bypassing access control, or recording a payment twice can have very high impact.

You can build a simple risk matrix:

| Risk | Consequence | Evidence needed |
|---|---|---|
| Incorrect business rule | Invalid data or business decisions | Domain unit tests covering valid, invalid, and boundary cases |
| Missing orchestration step | Use case completes partially or calls steps in wrong order | Application unit tests and transaction integration tests |
| Incorrect HTTP contract | Client cannot use the API or receives wrong data | Web-layer/contract tests |
| Incorrect data mapping | Missing fields, altered meaning of money or status | Mapper tests and persistence integration tests |
| Incorrect/slow query | Missing data, N+1, poor performance | Repository tests with an appropriate database and query inspection |
| Concurrency race condition | Lost updates, overselling inventory | Concurrency tests and locking verification |
| Inverted architectural dependency | Technical changes leak into business logic | Architecture tests or dependency rules |
| External integration failure | Out-of-sync transactions, duplicate side effects | Contract tests, outbox/consumer tests, and recovery testing |

The matrix is not a heavyweight document to maintain for every change. For a small feature, a few lines noting risks in a pull request may be enough. For critical flows, clearly identify the risks, the protective tests, and how to observe behavior in production.

## 2. Map layer responsibilities to test types

A layered strategy typically combines multiple types of tests. Each type has a different scope and cost.

| Component under test | What to verify | Commonly suitable test type |
|---|---|---|
| Presentation | HTTP contract, validation, status codes, serialization | Web slice or contract test |
| Application | Use case orchestration, step ordering, error handling, transaction boundaries | Unit tests with test doubles; integration tests for infrastructure behavior |
| Business/domain | Rules, invariants, state transitions, and calculations | Pure Java unit tests |
| Data access | SQL, ORM mapping, transactions, locking, and migrations | Repository/persistence integration tests |
| Integration adapter | Requests/responses to external services, message schemas, network errors | Contract tests, adapter tests with stubs or test environments |
| Entire system | Critical flows across multiple layers | A few selective end-to-end tests |
| Architectural structure | Dependency direction and package/module boundaries | Architecture tests or static analysis |

You do not need a separate test type for every class. Test meaningful behaviors and contracts. For example, a simple DTO holding plain fields can be verified through web tests; you do not necessarily need a suite of unit tests for every getter.

## 3. Unit tests for business/domain

Unit tests are well suited for rules that can be verified without Spring, a database, the filesystem, or the network. This is usually the fastest and most stable test level for the domain model.

For example, an order can only be confirmed when it is in draft status and has at least one valid line:

```java
class OrderTest {
    @Test
    void confirmsDraftOrder() {
        Order order = Order.draft(
                new CustomerId("C-100"),
                List.of(new OrderLine(new ProductId("P-10"), 2)));

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }

    @Test
    void rejectsConfirmationWhenOrderHasNoLines() {
        assertThrows(
                InvalidOrderException.class,
                () -> Order.draft(new CustomerId("C-100"), List.of()));
    }

    @Test
    void cannotConfirmAnAlreadyCancelledOrder() {
        Order order = Order.draft(
                new CustomerId("C-100"),
                List.of(new OrderLine(new ProductId("P-10"), 2)));
        order.cancel();

        assertThrows(InvalidOrderStateException.class, order::confirm);
    }
}
```

This example assumes the domain provides the corresponding factory and exceptions. What matters is that the tests express rules through the domain's public behavior, rather than inspecting private fields or counting getter calls.

You should cover:

- Common valid cases.
- Cases violating each important invariant.
- Boundary values such as quantity equal to 0, maximum limits, and total amounts at thresholds.
- Valid and invalid state transitions.
- Rounding rules, currencies, date/time handling, and nulls if they belong to the business logic.

You do not need to mechanically test every combination of inputs. Choose cases that distinguish behaviors and are likely to catch bugs. For multi-branch calculation algorithms, property-based tests or data-table tests can add extra value.

## 4. Unit tests for application services

Application services orchestrate the steps of a use case. Tests at this level can use mocks or fakes for repositories, gateways, and publishers to focus on control flow.

For example, when placing an order, the application service must load the product, check inventory, create the order, and persist the result. A unit test can verify that when inventory is insufficient, the order is not saved:

```java
@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock InventoryRepository inventoryRepository;
    @Mock OrderRepository orderRepository;

    @InjectMocks PlaceOrderService service;

    @Test
    void doesNotSaveOrderWhenInventoryIsInsufficient() {
        when(inventoryRepository.findAvailable(
                new ProductId("P-10")))
                .thenReturn(Optional.of(new Inventory(1)));

        var command = new PlaceOrderCommand(
                new CustomerId("C-100"),
                new ProductId("P-10"),
                2);

        assertThrows(
                InsufficientInventoryException.class,
                () -> service.place(command));

        verify(orderRepository, never()).save(any());
    }
}
```

This test verifies the orchestration decision when inventory is insufficient. It does not prove that SQL, transactions, or locking work correctly; those require integration tests with real infrastructure.

When using mocks, verify only interactions that are meaningful to the use case contract. If tests verify every internal call, getter order, or every implementation detail, minor refactorings can break tests even when behavior has not changed. Simple fake repositories can be useful when testing multi-step business flows without creating excessive mock setup.

Application services are also typically where transaction boundaries live. Unit tests with mocks cannot prove that multiple repositories commit or roll back together. Integration tests are needed for transactions, propagation, and commit failures when those represent significant risks.

## 5. Web-layer tests for presentation

Presentation is responsible for translating HTTP protocol requests into application calls and converting results into responses. Web-layer tests should verify:

- Endpoints match the expected HTTP method and path.
- Request JSON deserializes properly.
- Boundary validation works.
- Status codes, headers, and response bodies match the contract.
- Business errors are translated into appropriate HTTP responses.
- Internal fields are not leaked in responses.

With Spring Boot, `@WebMvcTest` can load an MVC slice and mock the application service. For example:

```java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mvc;

    @MockitoBean PlaceOrderUseCase placeOrder;

    @Test
    void createsOrderAndReturnsCreatedResponse() throws Exception {
        when(placeOrder.handle(any()))
                .thenReturn(new PlaceOrderResult(
                        UUID.fromString("11111111-1111-1111-1111-111111111111"),
                        "CREATED"));

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-100",
                      "lines": [{"productCode": "P-10", "quantity": 2}]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$.status").value("CREATED"));
    }
}
```

The example uses `@MockitoBean` in supported Spring Framework/Spring Boot versions; projects on older versions can use the corresponding mock bean annotation. Tests should focus on the HTTP contract and do not need to start the entire system without reason.

You should also test invalid requests, such as a missing customer ID or a non-positive quantity. Validation annotations can catch structural errors at the boundary; business invariants still need protection in domain/application because use cases may be invoked from elsewhere.

## 6. Integration tests for repositories and data access

Repository tests verify that the real adapter works with the database as expected. Mocking a Spring Data repository does not test SQL, JPA mapping, constraints, transactions, or database behavior.

With Spring Data JPA, `@DataJpaTest` is typically suitable for testing repositories in the persistence slice. However, choose a database suited to the risks. Embedded databases like H2 can be fast, but they differ from PostgreSQL/MySQL/SQL Server in data types, SQL syntax, locking, collation, and transaction behavior. If the application depends on specific characteristics of the production database, run integration tests against the same database type, typically via Testcontainers or an equivalent CI environment.

For example:

```java
@DataJpaTest
class OrderRepositoryTest {
    @Autowired TestEntityManager entityManager;
    @Autowired SpringDataOrderRepository repository;

    @Test
    void findsOrdersByCustomer() {
        OrderJpaEntity order = OrderJpaEntity.create(
                UUID.randomUUID(), "C-100");
        entityManager.persistAndFlush(order);

        List<OrderJpaEntity> found =
                repository.findByCustomerCode("C-100");

        assertEquals(1, found.size());
        assertEquals("C-100", found.get(0).getCustomerCode());
    }
}
```

Depending on project configuration, `@DataJpaTest` typically runs inside a test transaction and rolls back after each test. This is convenient for data isolation, but it does not by itself prove commit/rollback behavior of an outer application service. For transaction tests, actively control the test transaction and re-read data in a new transaction when verifying post-commit state.

You should check:

- Query conditions and pagination.
- Entity, enum, money, date/time, and relationship mappings.
- Unique constraints, foreign keys, and nullability.
- Lazy/eager loading and N+1 query risks.
- Optimistic/pessimistic locking if required by the business logic.
- Schema migrations and compatibility with existing data.

## 7. Contract tests between layers and systems

Every boundary has a contract. A contract can be Java types, method signatures, JSON schemas, message payloads, repository interfaces, or error rules. Contract tests help detect when one side changes while the other has not been updated.

For example:

- Presentation and application agree on command/result types, validation, and error semantics.
- Application and repository agree on querying, saving, and handling missing data.
- Producer and consumer agree on message schema, versioning, and event semantics.
- Calling service and called service agree on HTTP status codes, timeouts, authentication, and error bodies.

For public APIs or cross-team integrations, contract tests can run independently of end-to-end tests. Consumer-driven contract testing is an option when consumers need to describe the portion of the contract they actually rely on. However, not every internal application needs a dedicated contract-testing framework; serialization tests, schema compatibility checks, or adapter tests may be sufficient.

In particular, contract tests should include error and boundary cases, not just success responses. For instance, HTTP 404, 409, 429, timeouts, older message versions, and missing optional fields can significantly affect how the calling layer behaves.

## 8. End-to-end tests: few in number, protecting critical flows

End-to-end (E2E) tests run across multiple layers with more realistic infrastructure, usually from the HTTP endpoint down to the database and sometimes dependent services. They can catch integration issues that unit or slice tests miss.

For example, an E2E ordering flow might verify:

1. The client sends a valid request.
2. The API returns a created status code and order ID.
3. The order is saved with the correct lines.
4. Inventory is updated.
5. An outbox record is created if the workflow uses an outbox.
6. Re-sending the request with the same idempotency key does not create a second order.

E2E tests are more expensive: they start more components, set up data, clean up state, are sensitive to environment issues, and are harder to diagnose on failure. Therefore, keep only a selective number for critical or high-risk business journeys. Do not use E2E tests to verify every logic combination that can be tested much faster in domain or application tests.

A failing E2E test could be caused by the API, database, configuration, external services, or test data. Tests need sufficient logs, correlation IDs, and diagnostic details to pinpoint the cause.

## 9. Testing architectural boundaries

Beyond behavior, a layered architecture also has dependency rules. For example, the domain should not depend on controllers or JPA entities; presentation should call application contracts rather than querying the database directly; persistence adapters should implement abstractions consistent with the chosen dependency direction.

You can use architecture tests or static analysis to verify these rules. An example with ArchUnit:

```java
@AnalyzeClasses(packages = "com.example.orders")
class LayerDependencyTest {
    @ArchTest
    static final ArchRule domainDoesNotDependOnWeb =
            noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..controller..", "..web..");

    @ArchTest
    static final ArchRule domainDoesNotDependOnPersistence =
            noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..persistence..", "jakarta.persistence..");
}
```

The package names and structure here are only examples. A project may use different packages, modules, or dependency rules. Do not force a rigid layer diagram if the actual architecture has different adapters or modules. What needs to be checked are the dependency rules the team has decided to protect.

Architecture tests can catch an accidental import pulling a framework into the domain before the change spreads. They do not prove the entire architecture is good; they only prove the rules written in the tests are being followed.

## 10. The test pyramid as a cost guideline, not a mandatory ratio

A commonly used model is the test pyramid:

```text
            /\
           /E2E\        Few, slow, verifying critical flows
          /------\
         /Contract\     Some, verifying contracts
        /Integration\   Selective, verifying adapters and infrastructure
       /--------------\
      /   Unit tests   \ Many, fast, verifying rules and logic
     /__________________\
```

The core idea is that broader tests are generally slower and harder to diagnose, so small rules should be tested at a narrower level when possible. However, you do not need to hit a fixed ratio like 70/20/10. An application integrating many protocols or relying heavily on the database may need more integration tests than a pure Java calculation library.

Some projects use the test trophy or other models that emphasize integration tests. Choose a structure that reflects where the real risks lie. What matters is leaving no critical boundary uncovered and not writing expensive tests just to inflate numbers.

## 11. Test data and stability

A reliable test requires clear input data and predictable outcomes. You should:

- Create minimal data per scenario and avoid depending on test execution order.
- Use factories or builders to create valid objects with expressive names.
- Isolate database data per test or per suite.
- Use a fake clock or pass time in when testing date/time-dependent logic.
- Use a stub server or fake for external services instead of calling real services in unit tests.
- Avoid relying on hard-to-reproduce random data; if randomness is needed, fix a seed during testing.
- Clean up resources and state after tests, especially for message brokers, filesystems, and caches.

Avoid using a giant shared fixture for all tests. When an unrelated field changes, many tests can break in a cascade. Factories should provide valid defaults and allow each test to specify only the fields relevant to the behavior under test.

Flaky tests erode trust in the pipeline. Common causes include fixed sleeps to wait for async work, execution-order dependencies, race conditions in tests, real clocks, real network calls, and shared data. Wait on conditions with timeouts, isolate state, and investigate root causes instead of endlessly retrying failing tests.

## 12. Organizing tests in CI

A pipeline can split tests by timing and purpose:

| Stage | Tests typically run | Goal |
|---|---|---|
| During development/commit | Compile, unit tests, static checks, architecture rules | Fast feedback |
| Pull request | Unit, web slice, repository integration, key contract tests | Catch defects before merging |
| Main build or pre-release | Broad integration tests, migrations, selective E2E tests | Verify realistic interactions |
| Staging environment | Smoke tests, critical business flows, configuration checks | Verify the deployment |
| Post-release | Health checks, synthetic checks, and operational observability | Detect issues in production |

Not every team needs all the stages above. You can run all tests on PRs if execution time is reasonable, or split suites when infrastructure integration takes time. Establish clear rules on mandatory tests, slow tests, and how to handle test environment failures.

Coverage measures the code executed during tests, but it does not directly measure assertion quality or risk protection. A test that runs through every line without verifying results can yield high coverage with low value. Use coverage to find untested logic regions, not as the sole target or a reason to write superficial tests.

When a bug is discovered, add a test reproducing the defect at the appropriate level before or alongside fixing it. Regression tests help ensure the same bug does not return when modifying related layers.

## 13. Choosing test levels by scenario

A few examples to help choose quickly:

| Change | Priority tests | Additions for high risk |
|---|---|---|
| Modifying discount formula | Domain unit tests with boundary values | Property-based tests, regression tests |
| Adding a field to REST response | Web-layer/contract tests and mapper tests if logic exists | E2E for critical client flows |
| Modifying a repository query | Repository integration tests | Check query count, execution plan in an appropriate environment |
| Changing a multi-repository transaction | Application tests and rollback integration tests | Concurrency tests, failure injection |
| Changing schema or migration | Migration tests and repository integration tests | Upgrade tests from previous version data |
| Adding a message consumer | Message-handling unit tests and contract tests | Broker integration tests, redelivery/idempotency |
| Moving packages or modules | Architecture tests, compilation, and related tests | Full module boundary verification |
| Adding retry/timeout | Policy unit tests and adapter tests | Integration tests for timeout, idempotency, load behavior |

Choose the narrowest test that can reliably detect the failure. If the risk lies in the interaction between two layers, test across that boundary. If the risk lies in a pure rule, do not start the entire application to test it.

## 14. Testing strategy checklist

Before completing a feature, ask yourself:

1. Which business rules have severe consequences if wrong? Are there unit tests for valid, invalid, and boundary cases?
2. Does the application service involve multiple steps or multiple repositories? Have orchestration and transactions been tested at the right levels?
3. Did HTTP/message contracts change? Have serialization, validation, status codes, and errors been tested?
4. Could mappers drop or alter data meaning? Have nulls, enums, money, time, and collections been tested as needed?
5. Does the repository have specific queries, locking, or migrations? Has it been tested against an appropriate database?
6. Are there architectural boundaries that should be protected by dependency rules?
7. Which end-to-end flows are most critical to users or the business? Are there selective E2E tests?
8. Are the tests independent, stable, repeatable, and diagnosable when they fail?
9. Does CI run critical tests early enough to give feedback before release?
10. When a bug is fixed, is there a regression test preserving the intended behavior?

## 15. Takeaways

- Build your testing strategy from risks and behaviors to protect, not from a fixed test ratio.
- Domain unit tests fit rules and invariants; application tests verify orchestration; web tests verify the HTTP contract.
- Repository integration tests need a database matching the features the application relies on; mocks do not prove SQL, transactions, or locking are correct.
- Contract tests protect communication between layers and services; E2E tests should be selective for critical journeys.
- Architecture tests can prevent dependency direction and module boundaries from being broken.
- The test pyramid is a guideline for cost and scope, not a mandatory numerical formula.
- Test data should be independent, readable, and reproducible; avoid order dependencies, fixed sleeps, and real network services in unit tests.
- Coverage is only a signal; assertion quality and defect-detection capability determine a test's value.
- Run tests across CI stages and add regression tests when fixing bugs.
