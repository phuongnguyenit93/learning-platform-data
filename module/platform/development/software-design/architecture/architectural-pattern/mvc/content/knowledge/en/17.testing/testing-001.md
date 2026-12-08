# Component-Responsibility-Based Testing Strategy

An MVC application can have many types of tests: unit tests for business rules, repository tests with a database, Controller tests via simulated HTTP, full-flow integration tests, and UI tests in a browser. Choosing the wrong scope can make tests slow, hard to maintain, or ineffective at detecting the kinds of bugs the team cares about.

A **component-responsibility-based testing strategy** defines at which boundary each part of the application should be verified, with which type of test, and with what level of dependencies. In the **Model–View–Controller (MVC)** pattern, the Model is responsible for state and business rules; the View presents data; and the Controller receives interactions and orchestrates. Real-world web applications typically also have application services, repositories, security filters, and infrastructure adapters. The testing strategy must cover these components without turning every check into a massive end-to-end test.

The goal is not to hit a fixed test ratio at all costs. The goal is to place tests closest to where behavior is decided, while having enough integration tests to confirm that components collaborate properly when running together.

## 1. Start from responsibilities, not from class names

MVC separates responsibilities within an application:

- **Model/Domain:** protects state, invariants, and business rules.
- **Application service:** orchestrates use cases, transactions, and collaborators.
- **Repository:** persists and queries data.
- **Controller:** receives requests, performs binding and input validation, invokes use cases, and selects responses.
- **View:** presents prepared data.
- **Security/filter/interceptor:** enforces access policies and cross-cutting web-layer concerns.

A good test verifies behavior belonging to the component's responsibility. For example, the rule "a shipped order cannot be cancelled" belongs to the Model or business service; testing that rule does not require starting a Servlet container. Conversely, the rule "a POST without a CSRF token is rejected" depends on the web security filter chain and must be tested at the HTTP/security boundary.

| Component | Behavior to verify | Typically suitable test type |
|---|---|---|
| Domain Model | Invariants, state transitions, calculations, rules | Unit test |
| Application service | Use case orchestration, transaction boundary, port invocations | Unit test and integration test |
| Repository/ORM | Mapping, queries, constraints, pagination | Persistence slice or integration test |
| Controller | Route, method, binding, validation, status, redirect | MVC slice test |
| View/template | Data display, errors, escaping, no persistence access | Template/render test and selective browser test |
| Security | Authentication, roles, object-level permissions, CSRF | Security slice/integration test |
| External adapter | Request/response mapping, timeouts, communication errors | Adapter test, contract test |
| Entire application | User flows across multiple layers | Selective end-to-end test |

These boundaries are not rigid. A single component may require multiple types of tests, but each test should have a clear purpose.

## 2. Use the test pyramid as a guide

The test pyramid is a relative distribution model: many fast unit tests at the base, a moderate number of integration/slice tests in the middle, and a few end-to-end tests at the top.

~~~mermaid
flowchart TD
    E[End-to-end tests<br/>Few, verifying critical flows]
    I[Integration and slice tests<br/>Verifying boundaries between components]
    U[Unit tests<br/>Many, fast, focused on behavior]
    E --> I
    I --> U
~~~

This model helps balance speed and confidence:

- Unit tests run fast and pinpoint failures within a small scope.
- Slice tests start only the necessary part of the framework, such as MVC or JPA.
- Integration tests confirm that real components collaborate properly.
- End-to-end tests verify a selection of user journeys from the UI through to the system.

This is a guideline rather than a strict numerical quota. Applications with heavily distributed logic, external integrations, or complex UIs may need a different ratio. What matters is not using hundreds of browser tests to check rules that can be verified with unit tests.

## 3. Select tests by risk and cost of change

Not every line of code needs the same level of testing. Prioritize behaviors that carry high consequences when wrong:

- Calculating totals, taxes, discounts, and refunds.
- Order or account state transitions.
- Authentication, authorization, and tenant isolation.
- Input data binding and error handling.
- Queries with pagination, filtering, or aggregation.
- Payment, email, logistics, or external system integrations.
- Multi-step flows or flows with side effects.

For each risk, ask:

1. Where is the rule decided?
2. What is the smallest scope in which it can be verified?
3. What integration tests are needed to verify the actual configuration or technology?
4. Which user journeys need to be confirmed from end to end?

For example, a total-price calculation should have unit tests covering various edge cases. An integration test confirms that order data is persisted accurately. An E2E test can verify that a user successfully creates an order. There is no need to repeat every calculation combination in E2E tests.

## 4. Unit tests for the Domain Model

The Domain Model is the right place to verify pure business rules. Unit tests should instantiate objects, invoke behaviors, and assert the resulting state or outcome.

For example, an order can only be cancelled before it is shipped:

~~~java
class OrderTest {

    @Test
    void confirmedOrderCanBeCancelled() {
        Order order = Order.confirmed();

        order.cancel();

        assertThat(order.getStatus()).isEqualTo(OrderStatus.CANCELLED);
    }

    @Test
    void shippedOrderCannotBeCancelled() {
        Order order = Order.shipped();

        assertThatThrownBy(order::cancel)
                .isInstanceOf(OrderCannotBeCancelled.class);

        assertThat(order.getStatus()).isEqualTo(OrderStatus.SHIPPED);
    }
}
~~~

The tests verify both the successful outcome and the rejected case. For failed behaviors, verify that state was not modified unintentionally.

### 4.1. What to test in the Domain

- Initial state and valid state transitions.
- Invalid state transitions.
- Invariants such as positive quantities or non-negative totals.
- Calculations with boundary values, decimals, and rounding.
- Time-based rules, expiration dates, and time zones.
- Rules combining multiple conditions.
- Value objects and equality if they are part of the contract.

### 4.2. Keep unit tests framework-independent

If the domain does not need Spring, JPA, or Servlets, do not start those frameworks just to verify rules. Standalone tests are usually faster, easier to read, and pinpoint failures more accurately.

If a domain object needs the current time, pass in a `Clock` or a time abstraction so tests do not depend on the real system clock:

~~~java
class SubscriptionTest {
    @Test
    void expiresAtTheConfiguredInstant() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-10T00:00:00Z"),
                ZoneOffset.UTC
        );
        Subscription subscription = new Subscription(
                Instant.parse("2026-01-09T00:00:00Z")
        );

        assertThat(subscription.isExpired(clock)).isTrue();
    }
}
~~~

## 5. Unit tests for the Application Service

An application service orchestrates a use case. It typically loads data via a repository port, invokes domain behavior, and requests persistence of the result or publishes events.

Service tests can use mocks or fakes for external dependencies to verify:

- The right repository or gateway is called.
- The right data is passed in.
- The use case does not persist changes when business validation fails.
- Results are transformed accurately.
- Errors from dependencies are mapped or propagated according to contract.

Example:

~~~java
@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {

    @Mock
    OrderRepository orderRepository;

    @InjectMocks
    CancelOrderService service;

    @Test
    void savesOrderAfterSuccessfulCancellation() {
        Order order = Order.confirmed();
        given(orderRepository.findById(42L)).willReturn(Optional.of(order));

        service.cancel(42L);

        assertThat(order.getStatus()).isEqualTo(OrderStatus.CANCELLED);
        then(orderRepository).should().save(order);
    }

    @Test
    void doesNotSaveWhenOrderCannotBeCancelled() {
        Order order = Order.shipped();
        given(orderRepository.findById(42L)).willReturn(Optional.of(order));

        assertThatThrownBy(() -> service.cancel(42L))
                .isInstanceOf(OrderCannotBeCancelled.class);

        then(orderRepository).should(never()).save(any());
    }
}
~~~

The example assumes the service calls `save` after changing state. If the repository relies on dirty checking and does not require an explicit `save` call, tests should verify the use case's actual contract rather than mimicking implementation details.

### 5.1. Do not mock everything

Mocks are useful when testing interactions with external ports. However, if every object is mocked, tests may only verify that mocks were invoked in the scripted order while the real logic remains broken.

Keep domain objects real when testing domain rules. Use simple fake repositories when in-memory data is needed. Only mock a dependency when its behavior is outside the test's target.

### 5.2. Transactions require integration tests

Unit tests can verify that a service calls a repository, but they do not prove that transaction rollback, isolation, or database constraints work properly. Those behaviors require tests with a real transaction manager and an appropriate database.

## 6. Persistence tests for Repositories and ORMs

A repository is responsible for translating query contracts into persistence operations. Tests must verify behavior against a real or compatible test database rather than mocking the repository and concluding the query is right.

With Spring Boot, `@DataJpaTest` is commonly used to create a persistence test slice:

~~~java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    TestEntityManager entityManager;

    @Test
    void findsOrdersOnlyForTheRequestedOwner() {
        Order orderA = persistOrderFor(10L);
        persistOrderFor(20L);
        entityManager.flush();
        entityManager.clear();

        List<Order> result = orderRepository.findByOwnerId(10L);

        assertThat(result)
                .extracting(Order::getId)
                .containsExactly(orderA.getId());
    }
}
~~~

This test verifies the filtering condition in the database instead of just checking an in-memory simulated list.

### 6.1. Cases to verify

- Queries filter accurately by owner, tenant, and status.
- Deterministic ordering when multiple records share the same sort value.
- Pagination and total record counts.
- Projection/DTO queries return the exact fields expected.
- Relationship mappings and cascades.
- Unique constraints, foreign keys, and nullability.
- Transaction rollback on errors.
- Optimistic locking or concurrent update handling, if present.
- Fetch plans do not trigger unexpected N+1 queries.

### 6.2. Why flush and clear?

The persistence context can hold entities in memory. If a test simply reads back an already-managed entity, it may not actually verify that data was written to and read from the database.

- `flush()` pushes pending changes down to the database.
- `clear()` detaches entities from the current persistence context.
- Subsequent queries force the ORM to fetch data through the persistence layer.

Not every test needs both operations, but they are valuable when verifying actual mappings, queries, and constraints.

### 6.3. Choose an appropriate test database

In-memory databases run fast but can differ from production databases in SQL dialect, collation, data types, constraints, or locking. For database-specific queries and behaviors, using Testcontainers or a compatible database environment yields more trustworthy results.

## 7. MVC slice tests for Controllers

The Controller is responsible for translating HTTP requests into use case calls and selecting responses. Controller tests should verify:

- URLs and HTTP methods are mapped accurately.
- Path variables, query parameters, and form/body payloads bind properly.
- Validation errors return the expected View or error response.
- Status codes, redirect locations, and model attributes are accurate.
- The Controller invokes the use case with the appropriate data.
- Business errors are translated into responses according to contract.

With Spring MVC, `@WebMvcTest` loads only the necessary web layer and is typically combined with `MockMvc`:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService orderQueryService;

    @MockBean
    OrderCommandService orderCommandService;

    @Test
    void detailReturnsViewWithTheRequestedOrder() throws Exception {
        given(orderQueryService.getDetail(42L))
                .willReturn(new OrderDetailView("ORD-42", "An", List.of()));

        mockMvc.perform(get("/orders/42"))
                .andExpect(status().isOk())
                .andExpect(view().name("orders/detail"))
                .andExpect(model().attributeExists("order"));

        then(orderQueryService).should().getDetail(42L);
    }
}
~~~

The test focuses on the Controller's HTTP contract. It does not need to start a database when services are replaced by mocks and the database is not the test target.

### 7.1. Testing validation and binding

An invalid form submission must return the View along with errors:

~~~java
@Test
void invalidFormReturnsTheFormView() throws Exception {
    mockMvc.perform(post("/orders")
                    .param("quantity", "-2")
                    .param("productId", "P-10"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/new"))
            .andExpect(model().attributeHasFieldErrors(
                    "form",
                    "quantity"
            ));

    then(orderCommandService).shouldHaveNoInteractions();
}
~~~

This test verifies that the Controller does not invoke the use case when the form is invalid. Model attribute names and status codes must match how the application renders forms.

### 7.2. Testing redirect after POST

For successful operations, tests can verify the PRG pattern:

~~~java
mockMvc.perform(post("/orders")
                .param("productId", "P-10")
                .param("quantity", "2"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/orders/created"));
~~~

If the application exposes a JSON API instead of HTML redirects, verify the status code and response body according to the corresponding API contract.

## 8. Testing Views and templates

The View is responsible for presenting data prepared by the Controller. View tests should focus on:

- Important fields are displayed.
- Empty states, error states, and success states.
- Previously entered input data is retained in the appropriate fields.
- Dynamic content is escaped.
- Secret or internal fields are not rendered.
- Repositories or services are not invoked during rendering.

Templates can be verified using the framework's rendering mechanism or web integration tests. A straightforward approach is passing a plain DTO to the View and rendering it after the transaction has closed. If a View requires an entity proxy or an open persistence context to work, that is a sign that presentation and persistence boundaries are leaking into each other.

Avoid writing numerous tests that only verify HTML contains a specific CSS class if that class is not part of the user contract. Reserve browser tests for genuinely interactive behaviors such as submitting forms, displaying errors, navigation, and accessibility.

## 9. Testing Security at the right boundaries

Security spans multiple layers: authentication, URL authorization, method authorization, object-level permissions, and CSRF. Each type needs appropriate testing.

| Policy | Suitable test scope |
|---|---|
| Unauthenticated users cannot access private endpoints | Security/MVC test |
| Only ADMIN can access admin routes | Security/MVC test |
| Customers can only view their own orders | Service/repository test and MVC integration test |
| Tenant A cannot read tenant B's data | Repository/service integration test |
| POST without a CSRF token is blocked | Security filter test |
| Response does not contain password hashes | Controller/serialization test |

Security tests must cover both allowed and denied cases. Writing only negative tests could allow a deny-all configuration to pass all tests even though the application is unusable.

In particular, object-level permission tests should set up two actors and two resources. Testing only with the `CUSTOMER` role will not catch a bug where Customer A can read Customer B's data.

## 10. Integration tests for cross-layer flows

Unit testing each layer individually does not guarantee that layers collaborate accurately when running together. Integration tests verify a group of real components:

- Controller + application service + repository + database.
- Security filter + Controller + service.
- Service + transaction manager + database.
- HTTP adapter + stub server for external services.

Example order creation flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as OrderController
    participant A as OrderApplicationService
    participant D as Domain Model
    participant R as OrderRepository
    participant DB as Database

    User->>C: POST /orders
    C->>C: Bind and validate form
    C->>A: createOrder(command)
    A->>D: Create and validate order
    A->>R: save(order)
    R->>DB: INSERT
    DB-->>R: Save result
    R-->>A: Order
    A-->>C: Order ID
    C-->>User: Redirect /orders/{id}
~~~

Integration tests should verify cross-cutting properties:

- Valid requests persist the right data in the database.
- Invalid requests do not create records.
- Access permissions are enforced before sensitive data is returned.
- Persistence errors are mapped to safe responses.
- Transactions roll back when a critical step fails.

There is no need to repeat every input combination already covered by unit tests. Integration tests focus on configuration and real interactions between layers.

## 11. Contract tests for external integrations

If an application service calls a payment gateway, email provider, or shipping API, tests should not depend on live external services on every run.

You can use:

- A stub server to return success, error, timeout, or malformed responses.
- Contract tests to verify that requests and responses adhere to the agreed schema.
- Adapter tests to verify mapping between internal types and external protocols.

Example cases to verify for a payment adapter:

| Scenario | Behavior to verify |
|---|---|
| Gateway approves payment | Transaction code and status mapped accurately |
| Gateway declines | Mapped to an appropriate business error |
| Gateway times out | Does not assume failure; supports status inquiry |
| Response missing required field | Adapter rejects invalid data |
| Gateway returns 5xx | Retries per policy without creating duplicate transactions |

Do not let unit tests make real network calls. Tests tied to external services are typically slow, flaky, and hard to reproduce when the external system changes.

## 12. End-to-end tests for user journeys

End-to-end (E2E) tests run the application close to how a user operates it: opening a browser, navigating pages, entering data, and verifying outcomes. They confirm aspects that lower-level tests cannot fully cover:

- Routes, templates, and static resources are wired properly.
- Forms work in a real browser.
- Cookies, sessions, and redirects interact accurately.
- JavaScript and HTML work together seamlessly.
- Critical user flows complete from start to finish.

Select a small set of high-value journeys, for example:

1. Logging in and viewing one's profile.
2. Creating a valid order.
3. Submitting an invalid form and fixing errors.
4. An unauthorized user being denied when accessing someone else's resource.
5. Logging out invalidates access to the session.

E2E tests are time-consuming and sensitive to data, timing, and environment state. Do not use them to verify hundreds of variations of a pure calculation.

## 13. Test doubles: Dummy, Stub, Fake, Mock, and Spy

A test double replaces a dependency during a test. Choosing the right kind clarifies the test's intent.

| Type | Role | Example |
|---|---|---|
| Dummy | Passed in but never used | An object required only to satisfy a constructor |
| Stub | Returns canned results | A repository returning a sample `Order` |
| Fake | Simple working implementation | In-memory repository |
| Mock | Verifies expected interactions | Verifying the payment gateway is called once |
| Spy | Wraps a real object and records interactions | Tracking calls to a specific method |

Avoid verifying excessive internal details with mocks. When refactoring implementation details without changing external behavior, tests should continue passing. Prioritize asserting outcomes and meaningful side effects; verify interactions when they are part of the contract, such as not sending a payment request twice.

## 14. Test data and test independence

Reliable tests must run independently, deterministically, and without order dependencies.

Key principles:

- Each test creates the data it needs.
- Use isolated IDs or dedicated records, avoiding reliance on pre-existing data.
- Clean up data or roll back transactions using an appropriate mechanism.
- Do not share mutable static state across tests.
- Use a fixed clock for time-dependent rules.
- Do not depend on public networks or unstable external services.
- Avoid `sleep` for waiting; prefer synchronization or conditional waits with explicit timeouts.

Fixtures should convey business intent. For instance, `confirmedOrder()` is easier to understand than a ten-parameter constructor with unexplained arguments. However, test builders must still maintain valid data; never construct an object in an impossible system state just to make a test pass.

## 15. Testing asynchronous flows and events

Some MVC use cases publish events after persisting data, sending emails, or triggering background jobs. Clarify what the test is verifying:

- Does the service emit the right event after the use case succeeds?
- Is the event published only when the transaction commits?
- Does the consumer process the event accurately and idempotently?
- Are transient errors retried or routed to a dead-letter queue per policy?

Unit tests can verify that an event was created. Integration tests must check actual transaction/event listeners or message brokers. Do not rely on a synchronous service test to conclude that an asynchronous messaging flow works properly.

For background tasks, include a correlation ID or business ID to link logs and tests. Tests must wait for a completion condition rather than sleeping for a fixed duration and assuming the job ran.

## 16. Distinguishing behavior tests from implementation tests

Behavior tests verify what a user or external component can observe. Implementation tests depend on internal details such as private method names, helper call counts, or temporary variable structures.

Examples:

- Good: "When an order is already shipped, cancellation is rejected and status remains `SHIPPED`."
- Brittle: "Private method `validateStatus` is called exactly once."
- Good: "A valid POST redirects to the confirmation page."
- Brittle: "Controller invokes helper `buildRedirectUrl`."

Tests must protect contracts and important behaviors. When tests couple too tightly to implementation, a safe refactor can break tests even though the product still works accurately.

## 17. Coverage does not equal quality

Code coverage reports which parts of the code executed during tests, but it does not prove that assertions are meaningful. A test can traverse 100% of lines without verifying any critical outcome.

Review coverage alongside:

- Which business branches have been verified.
- Edge cases and invalid data.
- Negative tests for access control.
- Assertions on state after failed operations.
- Mutation testing when a project needs to evaluate a test suite's fault-detection strength.
- Readability and reproducibility when a test fails.

Never write tests solely to inflate coverage percentages. Use coverage to identify untested code regions, then assess the risks and behaviors that need protection.

## 18. Organizing tests in a Spring MVC project

A simple layout might look like:

~~~text
src/
├── main/
│   ├── java/com/example/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── infrastructure/
│   │   └── web/
│   └── resources/templates/
└── test/
    ├── java/com/example/
    │   ├── domain/
    │   ├── application/
    │   ├── infrastructure/
    │   └── web/
    └── resources/
~~~

Test directory structures can mirror production packages for discoverability, though strict equality is not mandatory. You can distinguish test types further:

- `*Test`: fast unit tests.
- `*RepositoryTest`: persistence tests.
- `*ControllerTest`: MVC slice tests.
- `*IntegrationTest`: multi-layer integration tests.
- `*E2ETest`: browser journeys.

Test names should state the expected behavior clearly, such as `shippedOrderCannotBeCancelled`, instead of generic names like `testCancel`.

## 19. Running tiered tests in CI

Pipelines can run test suites staged by speed and cost:

~~~mermaid
flowchart TD
    C[Commit / Pull Request] --> U[Unit tests]
    U -->|Pass| S[Slice tests]
    S -->|Pass| I[Integration tests]
    I -->|Pass| E[Selected E2E / contract tests]
    E -->|Pass| R[Review result]
    U -->|Fail| F[Feedback]
    S -->|Fail| F
    I -->|Fail| F
    E -->|Fail| F
~~~

A common strategy:

1. Run fast unit tests on every change.
2. Run MVC, JPA, and security slice tests on pull requests.
3. Run integration tests with an appropriate database or container.
4. Run contract tests when adapters or integration APIs change.
5. Run a curated set of critical E2E tests in an integration environment or before release.

Avoid letting flaky E2E tests block all changes without diagnostics. When a test fails, reports should clearly indicate the test type, test data, and relevant logs.

## 20. Common pitfalls when building a test strategy

### Testing only the Controller

Mock services returning canned data can make Controller tests pass while domain rules or real queries are broken. Test Models, services, and repositories separately.

### Using E2E for every rule

E2E tests are slow and hard to diagnose. Calculation or state-transition rules belong in unit tests; E2E tests verify representative user journeys.

### Mocking the repository in every test

Mocks do not verify queries, mappings, constraints, or transactions. Persistence tests against a real database are required.

### Asserting only status codes

An HTTP 200 does not prove the response holds accurate data; a 403 does not prove no state changed. Assert bodies, Views, headers, and post-operation state as appropriate.

### Writing only negative tests

Access-denial tests are essential, but positive tests for authorized actors are also needed to prove features still work.

### Order-dependent test data

Tests that pass in isolation but fail in the full suite usually suffer from shared state, leftover data, or inter-test dependencies. Each test must set up its own data and clean up explicitly.

### Overly strict assertions on unstable details

Do not compare entire HTML or JSON payloads if field ordering, whitespace, or metadata are not part of the contract. Assert meaningful fields and behaviors.

### Not testing the real security configuration

If tests disable security filters or mock the entire principal, they do not prove authorization configurations work. Include security integration tests running through the real filter chain.

## 21. Example test matrix for an MVC use case

Consider an order viewing and cancellation feature. Tests can be allocated as follows:

| Behavior | Where decided | Primary test | Key assertions |
|---|---|---|---|
| `CONFIRMED` order transitions to `CANCELLED` | Domain | Unit | New status is `CANCELLED` |
| `SHIPPED` order cannot be cancelled | Domain | Unit | Exception thrown and status unchanged |
| Service loads order and saves after cancellation | Application | Unit | Repository called according to contract |
| Only owner or authorized actor can view order | Application/query | Service + repository integration | Others cannot load the data |
| `GET /orders/{id}` returns the right View | Controller | MVC slice | Status, View name, and model |
| Invalid or nonexistent ID | Controller/service | MVC slice | 404 or error per contract |
| Customer A cannot view Customer B's order | Security + application | MVC integration | Denied, no data leak |
| Template renders name and line items | View | Render test | Required fields are displayed |
| User creates and cancels an order via UI | Full flow | E2E | Journey completes accurately |

This matrix avoids piling every test onto the Controller. Each responsibility is verified at its appropriate scope, while integration tests confirm that critical boundaries connect properly.

## 22. Checklist for building an MVC testing strategy

- [ ] Responsibilities of Domain, Application, Repository, Controller, View, and Security are listed.
- [ ] Every critical business rule has unit tests.
- [ ] Application services have tests for success, failure, and side effects.
- [ ] Repositories have database tests for key queries, mappings, and constraints.
- [ ] Controllers have MVC slice tests for routing, binding, validation, status, and redirects.
- [ ] Views are verified for rendering, escaping, and persistence independence.
- [ ] Security tests cover authentication, roles, object-level permissions, and CSRF per policy.
- [ ] Integration tests cover critical cross-layer boundaries.
- [ ] External adapters have stub/contract tests for success, errors, and timeouts.
- [ ] E2E tests cover only high-value user journeys.
- [ ] Tests have isolated data, run independently, and are repeatable.
- [ ] Failed requests are verified to produce no unintended side effects.
- [ ] Assertions focus on stable behaviors and contracts.
- [ ] Coverage is used to find gaps, not as the sole goal.
- [ ] CI stages test suites appropriately by speed and criticality.

## Conclusion

An effective MVC testing strategy starts from the responsibilities of each component. The Domain is verified with unit tests for rules and state; application services are verified for orchestration; repositories require persistence tests against a database; Controllers need MVC slice tests for HTTP, binding, and responses; Views must be tested as a presentation layer; and security requires tests at both endpoint and object-permission levels. Integration, contract, and E2E tests verify that key boundaries collaborate properly. When each test type has a clear purpose, the team receives fast feedback on small changes and strong confidence across critical web application flows.
