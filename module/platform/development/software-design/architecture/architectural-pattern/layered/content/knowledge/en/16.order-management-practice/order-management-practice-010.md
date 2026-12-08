# Testing Integration Flows, Contracts, and Automated Detection of Invalid Dependencies

A layered application can pass all unit tests and still fail when layers are wired together: a controller maps requests incorrectly, Spring injects the wrong adapter, a repository runs a broken query, a transaction fails to wrap all updates, or a response breaks compatibility with clients. Therefore, testing is needed across complementary boundaries: **integration flow tests** verify real components collaborate at runtime; **contract tests** verify communicating parties agree on formats and semantics; and **architecture tests** automatically detect source-code dependencies that violate design rules.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using a layered architecture — this lesson uses an order management system as an example. The goal is to verify the flow from inbound adapters through use cases, domain, and storage adapters; protect HTTP/message contracts; and enforce dependency rules between presentation, application, domain, and infrastructure in CI so violations are caught as soon as changes occur.

## 1. Three test types answer three different questions

These test types may share the same test framework, yet they verify distinct properties:

| Test type | Key question | Typical scope | Bugs caught |
|---|---|---|---|
| Integration flow | Do real components collaborate properly in a use case? | Spring context, controller or message adapter, application service, domain, repository, and storage. | Wrong wiring, broken mapping, misconfigured transactions, incorrect data queries or updates. |
| Contract | Do communicating parties agree on schema, error codes, and data semantics? | REST APIs, message events, HTTP clients, or inter-service integrations. | Incompatible field changes, type mismatches, missing headers, wrong statuses, or changed event semantics. |
| Architecture / dependency | Does source code follow the chosen dependency direction? | Packages, classes, modules, and build rules. | Domain importing Spring/JPA, application depending on concrete adapters, package/module cycles. |

A unit test for `Order` can prove an order is not confirmed without lines. It does not prove an HTTP request maps properly into a command or that the JPA adapter persists state accurately. An integration test can prove the flow runs, yet it does not automatically catch every change breaking an external client. A contract test protects the API, yet it does not prove domain has no infrastructure dependencies. Choose tests according to the risk you want to control.

These protective layers can be visualized as follows:

~~~mermaid
flowchart TB
    Client["Client / integrated systems"]
    Contract["Contract tests<br/>HTTP, event schema"]
    Flow["Integration flow tests<br/>Spring + database"]
    Architecture["Architecture tests<br/>package/module dependencies"]
    Code["Presentation → Application → Domain → Infrastructure"]
    Storage[("Database / message broker")]

    Client --> Contract
    Contract --> Code
    Flow --> Code
    Code --> Storage
    Architecture -.verifies structure.-> Code
~~~

The diagram shows tests observing different aspects of the same system. Not every test needs to boot the entire application or run across a real network.

## 2. Identify the integration flow to protect

For the order creation use case, a typical flow is:

1. The REST controller receives the request and validates structure.
2. The controller converts the request into a command and calls `PlaceOrderUseCase`.
3. The application service loads products, coordinates with domain to create the order, and requests persistence.
4. Domain enforces invariants such as positive quantities and at least one order line.
5. The repository adapter maps the business model to JPA entities and saves to the database.
6. Application returns the result; the controller maps it to an HTTP response.

When testing this flow, define real versus faked boundaries. An integration test can use the real Spring context, controller, service, domain, repository, and PostgreSQL while replacing payment gateways or email services with test doubles. This focuses on the order flow and avoids depending on external services unrelated to the test goal.

Do not label a test using a fake controller, mocked repository, and untouched database as a full-flow integration test. It may be a useful unit test or slice test, but scope must be labeled accurately so readers know what was actually verified.

## 3. Test the Spring flow through HTTP and a real database

In a Spring Boot application, `@SpringBootTest` with `@AutoConfigureMockMvc` boots the application context and sends requests through Spring MVC. Testcontainers provides a database engine close to production to verify repositories and transactions.

The example below assumes Spring Boot 3.1 or later, PostgreSQL as application storage, and the project declares Spring Boot Test, Spring Boot Testcontainers, and Testcontainers JUnit/PostgreSQL dependencies:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class PlaceOrderFlowIntegrationTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    MockMvc mockMvc;

    @Autowired
    InventoryJpaRepository inventory;

    @Autowired
    OrderJpaRepository orders;

    @Test
    void createsOrderAndReservesInventory() throws Exception {
        UUID customerId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        inventory.saveAndFlush(
            InventoryJpaEntity.available(productId, 8));

        String request = """
            {
              "customerId": "%s",
              "items": [
                {
                  "productId": "%s",
                  "quantity": 3
                }
              ]
            }
            """.formatted(customerId, productId);

        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(request))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));

        OrderJpaEntity saved = orders
            .findFirstByCustomerId(customerId)
            .orElseThrow();

        assertEquals(OrderStatus.CONFIRMED, saved.getStatus());
        assertEquals(
            5,
            inventory.findById(productId)
                .orElseThrow()
                .getAvailableQuantity()
        );
    }
}
~~~

This example illustrates the path from the HTTP adapter to the database. Entity, repository, endpoint, and status classes belong to the sample application; adjust method names to match your real project. The test omits `@Transactional` at the test-method level so the request executes and commits through the use case's own transaction. After `MockMvc` receives the response, repository queries read the persisted state back in a fresh persistence context of the repository call.

Points to check:

- Seed data is written and committed before calling the endpoint.
- The request genuinely passes through Spring MVC binding and validation.
- Use case and repository beans are wired by Spring as in real runtime configuration.
- The test database matches the supported engine rather than silently falling back to H2.
- The test reads back persisted data rather than checking only the response.
- Test data uses unique IDs so tests do not depend on execution order.

When testing only controller mapping without a database, use `@WebMvcTest` and mock the use case. When testing repositories, mappings, and SQL, use `@DataJpaTest`. Use the full application context when the goal is verifying layers working together under Spring wiring.

## 4. Verify atomicity and consistency of a use case

An integration flow test should verify not only the happy path, but also mid-flow failures. Suppose placing an order makes two changes in the same PostgreSQL database: reserving inventory and saving the order. If saving the order fails after inventory was reserved, both changes must roll back together when the business requires them to be an atomic unit.

The application layer normally places the transaction boundary on the use case method:

~~~java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final InventoryRepository inventory;
    private final OrderRepository orders;

    PlaceOrderService(
            InventoryRepository inventory,
            OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Override
    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        Order order = Order.place(command.customerId(), command.items());
        inventory.reserve(command.items());
        orders.save(order);
        return order.id();
    }
}
~~~

A local transaction guarantees atomicity when repositories share the same transaction manager and compatible resource manager, such as a single PostgreSQL datasource. If a write operation throws a `RuntimeException`, triggering rollback under Spring's defaults, changes performed inside that transaction roll back together. Checked exceptions do not trigger rollback automatically by default; if a use case must roll back on a specific checked exception, configure `rollbackFor` appropriately. If application catches an error and returns normally, the transaction can commit unless marked rollback-only.

You can test rollback with an integration test that intentionally makes the order-save step fail after inventory reservation succeeds. For example, configure a test adapter to throw at order save while inventory reservation runs against the real database. After the use case call ends with an error, read back in a new transaction and verify inventory returned to its initial quantity and no order was persisted. Crucially, the call must go through the Spring transaction proxy and the test must not wrap the whole scenario in an outer test transaction that obscures commit/rollback timing.

If orders and inventory live in two separate databases/services, a local Spring transaction cannot roll back both systems automatically. That requires a multi-step workflow such as a saga, pending states, retries, and compensating actions. When events must be emitted after saving an order, a transactional outbox writes the order state and outbox record in the same database transaction; a worker publishes messages after commit. Consumers need idempotency because message delivery can repeat. Tests must verify each local transaction and recovery path rather than assuming one ACID transaction across the network.

### Integration flow scenario matrix

| Scenario | Expected state | What to verify |
|---|---|---|
| Order placed successfully | Order saved, inventory properly reserved/deducted | HTTP response, domain state, and DB data are consistent. |
| Invalid quantity | Request rejected before creating order | Proper validation error; no data writes occur. |
| Product does not exist | Use case creates no order | Proper business/resource error code; no inventory changes. |
| Insufficient inventory | Order is not confirmed | Inventory check is atomic or properly locked. |
| Order save fails after reserving stock | No partial updates | Transaction rolls back both reservation and order save if sharing a resource manager. |
| Database unavailable | Use case never reports false success | Infrastructure error is translated properly; no success state without persisted data. |
| Post-commit message publish fails | Order and emit intent remain saved | Outbox stays pending and worker can retry safely. |

## 5. REST API contract testing

An API contract specifies what clients may send and what the server commits to returning. A contract should document at least:

- HTTP method, path, and query/path parameters.
- Required headers such as `Content-Type`, `Authorization`, `If-Match`, or idempotency keys if applicable.
- Request and response schemas, required fields, types, bounds, and enums.
- HTTP status codes for success, validation errors, conflicts, business rejections, and server errors.
- Field semantics, currency units, timezones, pagination, and version compatibility rules.

For example, the order creation API might publish:

| Case | Request/condition | Contract outcome |
|---|---|---|
| Success | Valid request, eligible to place order | `201 Created`; response includes `orderId` and `status`. |
| Syntax/validation failure | Malformed JSON, missing `items`, or invalid `quantity` | `400 Bad Request`; stable error code and `fieldErrors`. |
| Unauthorized | Caller lacks permission to place order for that customer | `403 Forbidden` per security policy. |
| State conflict | Idempotency/version or current state conflict | `409 Conflict` when fitting API semantics. |
| Business rejection | Does not meet ordering policy | Documented API status code, e.g., `422 Unprocessable Content`. |
| Dependency failure | Database or upstream unavailable | Appropriate `5xx`; never leak stack traces or internal details. |

A controller test can verify the response against the contract:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerContractTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PlaceOrderUseCase placeOrder;

    @Test
    void returnsDocumentedCreateOrderResponse() throws Exception {
        given(placeOrder.handle(any()))
            .willReturn(new PlaceOrderResult(
                UUID.fromString("4b6c2c60-0d91-4e0b-9e14-71b9e2c1d210"),
                OrderStatus.CONFIRMED
            ));

        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "f8e7d3b0-3f9b-4a25-a7e7-2f2c5e9d8c10",
                      "items": [
                        {
                          "productId": "1b2e8f4d-7a3c-4b5d-9e6f-0a1b2c3d4e5f",
                          "quantity": 2
                        }
                      ]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").exists())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }
}
~~~

The example uses `@MockitoBean` in newer Spring Framework versions; older versions may use `@MockBean`. This test verifies the controller and response contract, not the database or real ordering logic because the use case is mocked. That is intentional: adapter contract tests should be fast and verify HTTP translation only. Broader end-to-end flows are tested separately via integration flow tests.

For APIs shared across many clients, manage contracts with OpenAPI and validate actual requests/responses against the schema. When one service provides an API to another service, consumer-driven contract testing with Pact or Spring Cloud Contract verifies that the provider still satisfies interactions relied upon by consumers. Provider tests must run against real endpoint implementations; consumer tests capture the requests clients actually send. Contracts are verified in CI before release to catch breaking changes.

## 6. Message and event contract testing

In an order system, an `OrderPlaced` event may be sent to delivery, analytics, or notification services. The event schema is the contract between producer and consumer. Verify:

- Event name and published version/schema.
- Required fields, data types, ID formats, and timestamps.
- Field semantics: whether `amount` is pre-tax or post-tax, currency codes, and whether `occurredAt` is UTC or an offset timestamp.
- Rules for adding optional fields and deprecating old fields.
- How consumers handle duplicate or out-of-order events.
- How consumers process older event versions during rolling deployments.

Example payload:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "e52d54c0-3b7e-4c56-8a9b-12b4d2d3f456",
  "orderId": "4b6c2c60-0d91-4e0b-9e14-71b9e2c1d210",
  "occurredAt": "2026-11-25T09:30:00Z"
}
~~~

Producer tests should verify events are produced with the right schema and meaning. Consumer contract tests should supply sample payloads for supported versions and verify consumers parse and act on them properly. When schemas use Avro, Protobuf, or JSON Schema, use the corresponding registry/tooling to check compatibility per organizational policy.

Never change existing field names or meanings without a versioning plan. Adding a required field can break older consumers; changing currency units or timezones can break the contract even while the schema remains valid. With message brokers, delivery is often at-least-once; consumers should be idempotent based on `eventId` or an appropriate business key. A broker acknowledging a message does not prove the consumer's side effects committed if the consumer manages database and offsets across separate resource managers.

## 7. Automated detection of invalid dependencies with ArchUnit

An architecture diagram is only valuable if source code obeys it. ArchUnit lets you write tests verifying Java package and class dependencies. For instance, domain must not depend on presentation or infrastructure; application must not import concrete infrastructure adapters:

~~~java
@AnalyzeClasses(packages = "com.example.orders")
class LayerArchitectureTest {

    @ArchTest
    static final ArchRule domainDoesNotDependOnOuterLayers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..presentation..",
                "..infrastructure.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule packagesAreFreeOfCycles =
        slices()
            .matching("com.example.orders.(*)..")
            .should().beFreeOfCycles();
}
~~~

This snippet assumes real packages match the stated layout and test sources include the ArchUnit JUnit 5 dependency. Common static imports include `ArchRuleDefinition.noClasses`, `ArchRuleDefinition.slices`, and ArchUnit runner annotations `AnalyzeClasses` and `ArchTest`. Adjust package patterns to match your project; overly broad or mismatched patterns can miss classes or inspect the wrong packages.

You can add rules enforcing that presentation depends only on application, or that application/domain never import Spring Web, Spring Data, or Hibernate types. However, tailor rules to the architecture the team genuinely commits to. A small CRUD application may allow a simple read path to call a read repository directly; if that is an intentional exception, scope and document it rather than enforcing an overly rigid rule that tempts the team to disable the whole suite.

ArchUnit inspects static bytecode references within its supported scope. It does not fully detect dependencies via reflection, profile-selected beans, dynamic SQL, network config, or runtime HTTP calls. Complement it with configuration tests, integration tests, contract tests, and runtime observability for those dependency types.

## 8. Enforce module boundaries in the build

When an application uses multiple Gradle/Maven modules, enforce the dependency graph at the build level. For example, a structure could be:

~~~text
orders
├── orders-domain
├── orders-application
├── orders-infrastructure
└── orders-bootstrap
~~~

A set of conventions might be:

- `orders-domain` does not depend on Spring Boot, JPA, or infrastructure modules.
- `orders-application` depends on `orders-domain` and defines use cases/ports.
- `orders-infrastructure` depends on application/domain to implement ports.
- `orders-bootstrap` wires modules together and provides startup configuration.
- Presentation adapters may live in `bootstrap` or a separate module, depending on packaging.

Build scripts must declare dependencies in that direction. If `application` declares `implementation project(":orders-infrastructure")`, the build graph reveals a reversed dependency requiring review. Inspect the dependency tree during reviews and use convention plugins or build rules to restrict allowed dependencies. Splitting Gradle modules does not imply deploying each module as a separate service; multiple modules can still be packaged into a single application.

## 9. Put these tests into the CI pipeline

A practical pipeline runs fast checks first, followed by tests requiring integration environments:

~~~mermaid
flowchart TD
    Commit["Commit / Pull request"] --> Compile["Compile and static checks"]
    Compile --> Unit["Unit tests"]
    Unit --> Arch["Architecture dependency tests"]
    Arch --> Contract["API / message contract tests"]
    Contract --> Integration["Integration flow tests + real storage"]
    Integration --> Report["Test report and coverage"]
    Report --> Ready["Ready for review/release"]
~~~

Ordering can vary based on runtime and environment management. Architecture tests are typically fast and can run alongside unit tests. Contract tests can run separately for providers and consumers. Integration tests using Testcontainers require runners supporting Docker or a managed test database.

Do not rely solely on overall coverage percentages. A test can execute many lines of code without verifying contracts or checking database state after commit. Track which tests protect each boundary and critical failure scenario.

### Test matrix for the order management system

| Risk | Suitable test | Evidence required |
|---|---|---|
| Controller converts requests wrongly | MVC/contract test | Command constructed accurately; response matches schema/status. |
| Use case orchestrates incorrectly | Application unit test and integration flow | Business steps and repositories called properly; final state accurate. |
| Broken ORM mapping or query | Repository integration test | Data flushed, cleared, and read back from a real database. |
| Transaction produces partial updates | Integration test with fault injection | All changes in the same transaction roll back together. |
| Clients broken by API changes | OpenAPI/Pact/Spring Cloud Contract | Provider honors contracts used by consumers. |
| Consumer fails to read new events | Message schema/consumer contract test | Supported-version payloads parse and process properly. |
| Domain imports frameworks or adapters | ArchUnit test | Dependency rules pass in CI. |
| Gradle module depends in wrong direction | Build dependency rule/review | Module graph obeys agreed direction. |
| External service call times out or retries wrongly | Adapter integration/contract test | Timeouts, retries, idempotency, and errors are handled properly. |

## 10. Common mistakes when designing a test suite

- **Mocking everything:** tests run fast yet verify neither wiring, database, transactions, nor real schema.
- **Calling controller tests end-to-end:** if both use cases and repositories are mocked, the test only verifies the HTTP adapter.
- **Checking only HTTP status:** a response may return `201` while the database lacks the order or inventory updated wrongly.
- **Wrapping tests in an outer transaction inadvertently:** can mask real commit behavior of the use case transaction.
- **Assuming every exception triggers rollback:** Spring rolls back by default on `RuntimeException` and `Error`; checked exceptions require configuration if rollback is needed.
- **Assuming one transaction covers brokers or external services:** local transactions do not provide atomicity across independent resource managers.
- **Not versioning contracts:** changing event fields or semantics can break deployed consumers.
- **Overly strict or inaccurate architecture rules:** teams easily ignore or disable rules that fail to reflect the real architecture.
- **Checking only static dependencies:** runtime wiring and network dependencies can still break even when ArchUnit passes.
- **Not isolating test data:** tests become order-dependent or corrupt each other's data.

## 11. Process to apply for a change in the order system

When adding or modifying a use case, follow these steps:

1. Trace the flow from inbound adapter to database or message adapter; mark real versus faked components in each test.
2. Identify invariants and changes that must commit together. Within the same database, test transaction boundaries and rollbacks; across services, design workflows and recovery.
3. Write integration flow tests for the happy path and at least one failure case capable of causing partial updates.
4. Update contract tests whenever requests, responses, statuses, headers, or event schemas change.
5. Run ArchUnit and inspect module dependencies to ensure new code introduces no reversed dependencies or cycles.
6. Run tests in CI with the matching database engine/schema and retain test reports.
7. If an architectural exception is needed, document its rationale, scope, risks, and review conditions.

An effective testing strategy does not rely on a single test type. Integration flows prove layers collaborate properly under real wiring and storage; contract tests protect agreements between the system and clients or consumers; architecture tests keep the dependency graph aligned with chosen boundaries. When all three test categories live in the pipeline and map to concrete business scenarios, the team catches integration bugs, contract-breaking changes, and invalid dependencies before they become deployment incidents.
