# Applying Well-Scoped Test Data Builders and Factories

Tests need input data that is clear enough for readers to understand the scenario, flexible enough to create variations, and independent enough that one run does not alter another. When test data is built through numerous constructors, setters, SQL statements, or repetitive setup snippets, tests become long, hard to read, and prone to depending on unrelated details. Test Data Builders and Factories consolidate data creation into a single place with clear names and rules.

These two techniques are related but not identical. A **Test Data Builder** provides a way to construct an object or group of objects using valid defaults and intentional customizations. A **Test Data Factory** provides functions that create data within a specific scope and purpose, potentially coordinating builders, fixtures, repositories, or services to build a complete scenario. A good factory does not become a dumping ground for all shared data across the entire test suite.

This lesson guides how to choose between a builder and a factory, design readable APIs, create safe defaults, control object graphs and persisted data, limit usage scope, preserve isolation, write tests for builders/factories themselves, and integrate with JUnit/CI. Examples use Java, but the principles apply to other languages and frameworks.

## 1. Why Organize Test Data?

Test data is part of the test scenario. If data is constructed sporadically inside each test, teams commonly face these issues:

- Long setup obscures the behavior under test.
- Multiple tests copy-paste the same data configuration.
- When the domain model changes, many places must be updated.
- Tests accidentally depend on unrelated fields.
- Shared data gets mutated and causes other tests to fail.
- Default values are invalid or missing relationships.
- Creating boundary/negative variations consistently is difficult.
- Tests are hard to understand because data comes from disparate fixtures, helpers, and database seeds.

Example of scattered setup:

~~~java
@Test
void premiumCustomerCanPlaceOrder() {
    Customer customer = new Customer();
    customer.setId(101L);
    customer.setName("Test Customer");
    customer.setEmail("customer@example.test");
    customer.setStatus(CustomerStatus.ACTIVE);
    customer.setTier(CustomerTier.PREMIUM);
    customer.setCreditLimit(new BigDecimal("5000.00"));

    Address address = new Address();
    address.setCountry("VN");
    address.setCity("Ho Chi Minh City");
    customer.setAddress(address);

    // Action and assertions...
}
~~~

If many tests repeat this setup, they are testing the same kind of customer, yet each place might accidentally use different values. A builder can encapsulate defaults and let the test highlight only what matters:

~~~java
Customer customer = aCustomer()
    .withTier(CustomerTier.PREMIUM)
    .withCreditLimit(new BigDecimal("5000.00"))
    .build();
~~~

The test becomes shorter and its intent stands out. However, a builder is only helpful when defaults, mutability, and scope are well designed.

## 2. Distinguishing Fixtures, Builders, Factories, and Object Mothers

| Concept | Role | Example |
|---|---|---|
| Fixture | Set of data/state required to run a test | Account, order, database row, mock server |
| Test Data Builder | Builds objects using defaults and fluent customizations | Building a premium customer with a builder |
| Test Data Factory | Creates objects/scenarios under a specific policy or scope | CheckoutScenarioFactory creating a paid order |
| Object Mother | Provides pre-named common scenarios | CustomerMother creating a premium customer |
| Repository/Fixture loader | Creates or loads data into a persistence store | customerRepository.save(customer) |

Builders fit best when each test needs to customize a few properties on an object with a relatively stable structure. Factories fit best when data creation requires coordinating multiple objects, relationships, persistence, or services. Object Mothers suit a small set of well-named common scenarios, though they easily grow into a library of rigid objects that are hard to customize.

These techniques can be combined. A factory can use builders to create individual objects and then save them via repositories.

## 3. Choosing Between a Builder and a Factory

Use a builder when:

- Tests need to construct an object with many properties.
- Most tests share the same set of valid defaults.
- Each test changes only a few key properties.
- Multiple variations are needed without repeating long constructors.
- The object has a relatively self-contained structure.

Use a factory when:

- A scenario spans multiple related objects.
- Persisted data in a database is needed.
- Repositories, clocks, ID generators, or domain services must be coordinated.
- Data creation rules belong to a specific context.
- Repetitive setup steps of a business flow should be encapsulated.

You do not need both a builder and a factory for every class. If an object has only two fields and a clear constructor, a simple constructor or static factory method may be the better choice.

## 4. Designing Test Data Builders with Valid Defaults

A builder should have defaults sufficient for the object to be valid according to domain invariants, without assuming every test needs a complex object.

Example:

~~~java
public final class CustomerBuilder {
    private String name = "Test Customer";
    private String email = "customer@example.test";
    private CustomerStatus status = CustomerStatus.ACTIVE;
    private CustomerTier tier = CustomerTier.STANDARD;

    public static CustomerBuilder aCustomer() {
        return new CustomerBuilder();
    }

    public CustomerBuilder withName(String name) {
        this.name = Objects.requireNonNull(name);
        return this;
    }

    public CustomerBuilder withEmail(String email) {
        this.email = Objects.requireNonNull(email);
        return this;
    }

    public CustomerBuilder withStatus(CustomerStatus status) {
        this.status = Objects.requireNonNull(status);
        return this;
    }

    public CustomerBuilder withTier(CustomerTier tier) {
        this.tier = Objects.requireNonNull(tier);
        return this;
    }

    public Customer build() {
        return new Customer(name, email, status, tier);
    }
}
~~~

Defaults should be domain-valid, not just convenient values. If a constructor or domain factory enforces invariants, the builder should go through the valid object creation path instead of bypassing invariants with reflection or uncontrolled setters.

## 5. Defaults Must Clarify Business State

Builder names often convey the default state:

- aCustomer() can represent a valid, active customer.
- anInactiveCustomer() can represent a separately named scenario.
- anExpiredSubscription() creates an expired subscription.
- anOrderAwaitingPayment() creates an order awaiting payment.

Avoid ambiguous defaults like status = null, createdAt = now(), or amount = 1 if those values have unclear business meaning. When a test relies on default state, readers need to know what that state is.

If the domain has several important states, use named factory methods or builder methods to make them explicit. Do not create a default builder with randomized states across runs.

## 6. Builder APIs Should Express Test Intent

Prefer method names that convey meaning:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PENDING_PAYMENT)
    .withCurrency(Currency.getInstance("VND"))
    .withLineItem(aLineItem().withQuantity(2).build())
    .build();
~~~

Names like withStatus and withQuantity are clearer than set1, value, or option. For fields with multiple types or meanings, use distinguishing names: withBillingAddress, withShippingAddress, withRequestedAt.

Builder methods should return the builder to support chaining. build() must have clear semantics: does it create a new object or return a saved one? For pure builders, build() should create a new object and perform no I/O.

## 7. Builders Must Create a New Object on Every Build

A common mistake is caching a template object in the builder and returning the same instance:

~~~java
public Customer build() {
    return template;
}
~~~

If a test mutates the customer, subsequent tests may observe modified state. The right approach is to construct a new object every time:

~~~java
public Customer build() {
    return new Customer(name, email, status, tier);
}
~~~

For nested objects or collections, copy at the appropriate depth. Creating a new outer object while keeping a shared mutable list can still leak state. Consider deep copying or recreating nested values according to the ownership model.

## 8. Avoid Mutable Static Fixtures

Do not use a static mutable object across multiple tests:

~~~java
static final Customer CUSTOMER = aCustomer().build();
~~~

final only prevents reassigning the reference, not mutating the object. One test calling CUSTOMER.setStatus(...) can alter another test's results.

Prefer factory methods returning new objects:

~~~java
static Customer aDefaultCustomer() {
    return aCustomer().build();
}
~~~

If an object is immutable, a shared constant can be safe. However, verify that the entire object graph is also immutable and contains no mutable collections or references.

## 9. Decouple Builder State from Built Objects

After calling build(), modifying the builder should not affect previously built objects.

~~~java
CustomerBuilder builder = aCustomer().withName("First");

Customer first = builder.build();
Customer second = builder.withName("Second").build();
~~~

first must retain the name First and second must have the name Second. This requires build() to copy necessary values into the new object rather than holding references back to the builder.

If the builder holds lists or maps, copy them on build so subsequent collection edits do not affect already created objects. Also decide whether build() may be called multiple times and document that in the API.

## 10. Controlling Collections and Nested Objects

For collections, a builder can offer clear methods:

~~~java
public OrderBuilder withItem(OrderItem item) {
    this.items.add(Objects.requireNonNull(item));
    return this;
}

public OrderBuilder withItems(Collection<OrderItem> items) {
    this.items.clear();
    this.items.addAll(items);
    return this;
}
~~~

Inside build(), create a new collection or an immutable copy as appropriate for the model:

~~~java
public Order build() {
    return new Order(customer, List.copyOf(items), status);
}
~~~

Understand whether the Order constructor copies the collection. List.copyOf creates an unmodifiable collection, but elements inside may still be mutable. If tests might mutate elements, consider copying elements or using immutable value objects.

## 11. Creating Invalid Data Intentionally

Builder defaults should produce valid data. Negative tests should specify invalid values explicitly:

~~~java
Customer invalidCustomer = aCustomer()
    .withEmail("not-an-email")
    .build();
~~~

Do not make a builder default to an invalid email or missing required field just to test validation. If defaults are invalid, every test must understand and override fields before use, defeating the builder's purpose.

For domain objects that disallow invalid states, use a request DTO builder to test validation boundaries, or a dedicated factory creating invalid input for the adapter layer. Do not break domain invariants solely for test convenience.

## 12. Naming Builders by State and Context

Common conventions include:

- aCustomer() / anOrder() for valid default objects.
- anExpiredSubscription() for an expired scenario.
- aPendingPaymentOrder() for a specific state.
- aCustomerRequest() for a request DTO.
- aPersistedCustomer() if the factory actually saves to the database.

Avoid names that make readers think an object is persisted when it is only in-memory. If a builder name carries business state, keep that state consistent with its defaults.

A name like validCustomer() can be useful, but "valid" must have clear meaning in the domain. A customer valid for registration may not be valid for checkout or billing.

## 13. Well-Scoped Test Data Factories

A factory should reside near the module or test domain that uses it. Example:

~~~text
src/test/java/
  com/example/customer/
    CustomerBuilder.java
    CustomerTestDataFactory.java
  com/example/checkout/
    CheckoutScenarioFactory.java
  com/example/payment/
    PaymentTestDataFactory.java
~~~

A checkout factory should not turn into a global factory creating users, invoices, shipments, notifications, and every object in the system. If a factory grows too many responsibilities, split it by bounded context or test module.

Clear scoping tells readers where defaults, relationships, and persistence behaviors are owned. It also reduces coupling between test packages.

## 14. Pure Factories vs. Persistent Fixture Factories

Distinguish two types:

- **Pure factory:** creates objects in memory only, with no database/network/file access.
- **Persistent fixture factory:** creates and persists data via repositories or test clients in a specific test environment.

Do not mix both semantics under a generic method name like createCustomer(). Use clear names:

~~~java
Customer customer = customerBuilder.aCustomer().build();
Customer saved = customerFixtures.persistedCustomer();
~~~

Persistent factories must expose dependencies, transaction boundaries, and cleanup strategies explicitly. Do not hide network or database side effects inside a pure builder.

## 15. Factories Scoped by Test Class, Module, and Suite

Choose scope based on data lifecycle:

| Scope | When Appropriate | Notes |
|---|---|---|
| Method/test invocation | Data dedicated to a single test | Best isolation, created fresh each time |
| Test class | Immutable data shareable within a class | Avoid shared mutable state |
| Test module/package | Defaults and helpers belonging only to that domain | Do not turn into a system-wide API |
| Test suite/session | Expensive resources that can be shared | Needs clear owner, lifecycle, and isolation |
| Global/static | Only for immutable constants | Never use for mutable fixtures or persisted state |

Do not choose a broad scope just because creating data takes a few lines. Shared persisted data can cause order dependencies, race conditions, and difficult cleanup.

## 16. Creating Scenario Factories for Multiple Related Objects

A scenario factory can build a graph with business meaning:

~~~java
public final class CheckoutScenarioFactory {
    private final CustomerRepository customers;
    private final OrderRepository orders;

    public CheckoutScenarioFactory(
            CustomerRepository customers,
            OrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    public CheckoutScenario aPendingOrderForActiveCustomer() {
        Customer customer = customers.save(aCustomer().build());
        Order order = orders.save(
            anOrder().forCustomer(customer).withStatus(OrderStatus.PENDING_PAYMENT).build()
        );
        return new CheckoutScenario(customer, order);
    }
}
~~~

This factory is scoped to checkout and creates a specific scenario. It should not silently create payments, shipments, or notifications if tests do not need them. The returned scenario should contain the references tests need to proceed with actions and assertions.

## 17. Do Not Let Factories Hide Too Much Business Logic

A factory should not become an invisible workflow. If a test needs to know that an order was created, payment was authorized, and shipment was dispatched, a method aCompletedCheckout() may be too opaque without description.

Compare two approaches:

~~~java
CheckoutScenario scenario = checkoutFixtures.aPendingOrder();
paymentFixtures.authorize(scenario.order());
shipmentFixtures.createFor(scenario.order());
~~~

or:

~~~java
CheckoutScenario scenario = checkoutFixtures.aCompletedCheckout();
~~~

The second approach fits only if the scenario is a common, stable fixture and its name states the resulting state clearly. For tests checking workflow steps, keep the actions inside the test so readers can see what is being verified.

## 18. Do Not Use Factories to Bypass Domain Rules

Test factories should not construct objects via reflection or directly mutate private fields to bypass invariants, unless testing serialization/legacy state with a clear rationale.

Prefer:

- Domain constructors or named constructors.
- Domain factory methods in the production model.
- Test builders calling valid APIs.
- Persistence fixtures creating state according to supported schemas/migrations.

If you need to create data that cannot be produced through normal APIs, mark it explicitly as corrupted/legacy state and restrict it to the relevant tests. Do not let anomalous fixtures become general defaults.

## 19. Managing IDs and Uniqueness

Test data often requires unique IDs to prevent collisions. Options include:

- An ID generator scoped to the test invocation.
- UUIDs.
- Database sequences in a test schema.
- Prefixes based on Run ID or test namespace.
- Deterministic IDs derived from test ID when isolation is guaranteed.

If tests require reproducibility, do not use unseeded randomness. When IDs are random, record the seed/ID in the report for reproduction. Do not rely on a shared hard-coded ID when tests run in parallel or across multiple workers sharing a database.

Factories should accept ID generators via constructor or context so tests can control them. Avoid JVM-wide static counters if tests run in forked processes or non-deterministic order.

## 20. Managing Time and Randomness

Avoid calling Instant.now() directly inside a builder when time is part of expected behavior. Instead:

~~~java
public final class SubscriptionBuilder {
    private Instant startedAt = Instant.parse("2026-01-01T00:00:00Z");
    private Instant expiresAt = Instant.parse("2027-01-01T00:00:00Z");

    public SubscriptionBuilder startingAt(Instant value) {
        this.startedAt = value;
        return this;
    }
}
~~~

Or inject Clock into a factory when relative timestamps are needed:

~~~java
public final class SubscriptionFixtures {
    private final Clock clock;

    public SubscriptionFixtures(Clock clock) {
        this.clock = clock;
    }

    public Subscription anActiveSubscription() {
        Instant now = clock.instant();
        return new Subscription(now.minus(Duration.ofDays(1)), now.plus(Duration.ofDays(30)));
    }
}
~~~

Using a fixed clock in tests keeps results stable. For random data, pass a seed or generator. Do not generate non-reproducible random data without recording the seed and inputs.

## 21. Distinguishing Builders for Domain Objects and Request DTOs

Domain objects and request DTOs serve different goals:

- Domain objects usually must maintain invariants.
- Request DTOs may contain invalid data to test validation.
- Persistence entities may contain database-managed IDs/versions.
- API response DTOs reflect the presentation contract.

Use separate builders where appropriate:

~~~java
RegistrationRequest request = aRegistrationRequest()
    .withEmail("bad-address")
    .build();
~~~

~~~java
Customer customer = aCustomer()
    .withEmail("valid@example.test")
    .build();
~~~

Do not reuse one builder across all representations just because field names match. When domain models and API contracts evolve differently, separate builders keep tests aligned with the true boundaries.

## 22. Factories for Database Fixtures

Factories that persist data must specify:

- Injected repository or test client.
- Transaction boundary.
- Schema/tenant/namespace.
- Cleanup owner.
- Unique constraint handling.
- Foreign key relationships.
- How IDs are retrieved after persistence.
- Behavior when partial persistence fails.

Example:

~~~java
public final class CustomerFixtures {
    private final CustomerRepository repository;

    public CustomerFixtures(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer persistedActiveCustomer() {
        return repository.save(aCustomer().build());
    }
}
~~~

The name persistedActiveCustomer() signals side effects. If the repository returns managed entities, tests must understand transaction/session lifecycles. Do not persist data inside a builder's build() method.

## 23. Cleanup and Transaction Ownership

Persistent factories must clarify who handles cleanup:

- Transaction rollback after each test.
- Deleting records by namespace/Run ID.
- Using per-worker schemas/databases.
- Ephemeral containers or databases.
- Fixture lifecycle managed by an extension/rule.

Do not let a factory delete shared data without knowing the owner. Nor should you assume rollback always removes side effects in external services, message brokers, or the file system.

If a test produces messages/events, clean up queues/topics or use separate namespaces. Cleanup should be idempotent and run even when assertions fail.

## 24. Isolating Data in Parallel Execution

When multiple tests run concurrently, factories should create isolated data:

- Namespaced by test invocation or Run ID.
- Unique keys for records.
- Dedicated queues/topics or correlation keys.
- Dedicated temporary directories.
- Dedicated accounts/tenants if needed.
- Cleanup deleting only resources belonging to that invocation.

Do not share a mutable customer or order record across tests that modify it. If sharing a read-only reference, ensure it is immutable and cannot be cleaned up before other tests finish.

Parallel safety must be verified in the actual test suite, not merely inferred from a factory being stateless.

## 25. Designing Factories Independent of Test Order

A good factory never assumes test A runs before test B to create data for test B. Every test must declare and own its preconditions.

Avoid:

~~~text
Test A creates customer 101
Test B expects customer 101
Test C updates customer 101
~~~

Prefer:

~~~java
@Test
void customerCanUpdateOwnProfile() {
    Customer customer = customerFixtures.persistedActiveCustomer();
    // Action and assertions for this test.
}
~~~

If shared immutable seed data is required, manage it as a versioned test environment fixture with its own lifecycle, rather than relying on side effects from another test.

## 26. Combining Builders with JUnit 5

Builders can be placed in test sources and called directly in tests:

~~~java
class CustomerServiceTest {
    @Test
    void rejectsInactiveCustomer() {
        Customer customer = aCustomer()
            .withStatus(CustomerStatus.INACTIVE)
            .build();

        assertThrows(
            CustomerNotEligibleException.class,
            () -> service.placeOrder(customer)
        );
    }
}
~~~

For data reused within a class, @BeforeEach can create fresh instances per test:

~~~java
@BeforeEach
void setUp() {
    customer = aCustomer().build();
}
~~~

Use @BeforeAll only when the resource is genuinely immutable or isolated with clear lifecycle management. Never use it to create a mutable entity shared across test methods.

## 27. Using ParameterizedTest with Builders

Builders are helpful when the same test runs across many variations:

~~~java
static Stream<Arguments> invalidEmails() {
    return Stream.of(
        Arguments.of("missing-at"),
        Arguments.of("missing-domain@"),
        Arguments.of("@missing-local.test")
    );
}

@ParameterizedTest
@MethodSource("invalidEmails")
void rejectsInvalidEmail(String email) {
    RegistrationRequest request = aRegistrationRequest()
        .withEmail(email)
        .build();

    assertThrows(
        ValidationException.class,
        () -> registrationService.register(request)
    );
}
~~~

Parameterize only when the cases test the same rule and share similar assertions. If each case has significantly different preconditions or expected behaviors, split them into separate tests so reports remain clear.

## 28. Named Factory Methods for Common Scenarios

Factory methods should be named after states or business scenarios:

~~~java
public final class OrderFixtures {
    public Order aPendingPaymentOrder(Customer customer) {
        return anOrder()
            .forCustomer(customer)
            .withStatus(OrderStatus.PENDING_PAYMENT)
            .build();
    }

    public Order aPaidOrder(Customer customer) {
        return anOrder()
            .forCustomer(customer)
            .withStatus(OrderStatus.PAID)
            .withPaidAt(FIXED_PAID_AT)
            .build();
    }
}
~~~

Do not create too many methods differing by only a tiny value. If variations grow rapidly, a builder is a better fit. Named factory methods should represent meaningful scenarios used across many tests.

## 29. Avoiding Object Mothers Growing into Massive Libraries

Object Mothers often begin with methods like aPremiumCustomer() or anExpiredSubscription(). As each test needs a new variant, the class can bloat to hundreds of nearly identical methods.

Signs you should switch to a builder:

- Many methods differ by only one field.
- Tests need arbitrary combinations of customizations.
- Changing defaults affects too many scenarios.
- Method names can no longer express all state combinations.
- Deeply nested object graphs exist.

You can keep a few stable named scenarios in a factory and use a builder for small customizations. You do not need to eliminate Object Mother entirely if it makes tests easier to read.

## 30. Avoiding Overly Flexible, Hard-to-Control Builders

A builder should not expose setters for every private/internal field just so tests can construct arbitrary states.

Excessive flexibility can:

- Allow objects to violate invariants.
- Create invalid combinations.
- Hide dependencies between fields.
- Make defaults unreliable.
- Increase maintenance cost whenever the domain model changes.

Expose only customizations needed by tests. For special states, create clearly named methods with explicit semantics or a specialized builder for that scenario.

## 31. Testing Builders and Factories Themselves

Test helpers are code and can contain bugs. Write unit tests for important behaviors:

- Defaults create a valid object.
- withX actually updates the intended field.
- build() creates a new instance.
- Nested collections are not unintentionally shared mutably.
- Builders can be built multiple times with independent results.
- Factories establish the right relationships and states.
- Persistent factories save to the right schema/tenant and clean up within the right scope.
- ID/time/randomness are controllable in tests.

You do not need to test trivial getters/setters if constructors/models are already tested. Focus on behaviors that risk producing bad fixtures or cross-test contamination.

## 32. Example Test Ensuring a Builder Does Not Share State

~~~java
@Test
void buildReturnsIndependentCustomers() {
    CustomerBuilder builder = aCustomer();

    Customer first = builder.build();
    Customer second = builder.build();

    assertNotSame(first, second);

    first.setName("Changed");
    assertEquals("Test Customer", second.getName());
}
~~~

If Customer is immutable, mutation checks may be unnecessary; instead, verify that nested collections or objects are created independently. Tests should reflect the model's actual mutability rather than forcing mutability just to make builder tests easy to write.

## 33. Choosing Appropriate Packages and Visibility

Helpers serving a single test class can be nested or package-private. Helpers shared across a test module can live in that module's src/test/java. Move helpers into a shared test library only when multiple modules genuinely need the same semantics.

Principles:

- Keep helpers close to the tests that use them.
- Do not place test-only classes in production artifacts.
- Do not expose a broad public API if only one package uses it.
- Avoid circular dependencies between test modules.
- Version shared test libraries if consumed across multiple repos/modules.
- Document owners for helpers containing persistence logic or external dependencies.

Code scope and data scope should align. A module-wide factory should not silently create data for another module without a clear contract.

## 34. Migrating from Scattered Setup to Builders/Factories

You do not need to convert the entire test suite at once. Migrate area by area:

1. Find repeated setup snippets.
2. Identify genuinely valid defaults.
3. Select appropriate objects for builders.
4. Migrate a few representative tests.
5. Compare behavior and assertions before/after refactoring.
6. Create separate factories if graph/persistence setup repeats.
7. Delete old helpers once no callers remain.
8. Run related tests and check isolation.
9. Review method names and package scopes.
10. Expand gradually as needed.

Refactoring test data must not change tested behavior. Keep assertions and expected results stable so you can spot any accidental fixture changes during migration.

## 35. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| Static mutable object | Tests become order-dependent | Create a new object per invocation |
| Builder build() returns a template | State is shared | Create a new instance and copy collections |
| Invalid defaults | Tests must override too many fields | Align defaults with domain invariants |
| Global factory | Coupling and unclear scope | Scope factories by module/scenario |
| Builder with persistence side effects | Unclear when data is persisted | Separate pure builders from persistent factories |
| Unseeded randomness | Hard to reproduce | Inject generator and record seed |
| Using now() directly | Time-dependent/flaky | Inject Clock or fixed instant |
| Tests depending on other tests | Order dependency | Each test creates its own preconditions |
| Factory creates oversized graphs | Hidden and slow setup | Create only the objects the test needs |
| Object Mother with too many methods | Bloated API | Move variations to a builder |
| Bypassing invariants with reflection | Fixture misrepresents the domain | Use domain APIs or explicitly mark corrupted-state tests |

## 36. Integrating Builders/Factories into CI

To keep test data stable in CI:

- Default data must be deterministic.
- Random seeds and generated IDs must be stored when needed for reproduction.
- Persistent factories must isolate per worker/run.
- Cleanup must run when tests fail or are canceled.
- Never share mutable fixtures across parallel tests.
- Test data version/schema must match the build.
- Never use production data containing sensitive information.
- Reports should log fixture ID, seed, namespace, and factory version when helpful.
- Changes to shared builders/factories must run tests in dependent modules.

CI should distinguish fixture setup errors from product assertion failures. If a factory fails to create data, the test should be reported appropriately as setup/blocked rather than producing a misleading business failure.

## 37. Test Data Builder and Factory Review Checklist

~~~markdown
# Test data builder and factory checklist

## Builder design
- [ ] Defaults are valid per domain invariants
- [ ] Method names express intent
- [ ] build() creates a new object
- [ ] Nested collections/references are not unintentionally shared mutably
- [ ] Can be built multiple times with independent results
- [ ] Invalid data is created intentionally

## Factory scope
- [ ] Factory belongs to the right test module/domain
- [ ] Pure creation is separated from persistence side effects
- [ ] Named scenarios reflect clear business states
- [ ] Does not construct object graphs larger than the test requires
- [ ] Clear owner and dependencies

## Isolation and lifecycle
- [ ] No shared mutable static fixtures
- [ ] ID, time, and randomness are controllable
- [ ] Each test owns its preconditions
- [ ] Parallel runs have dedicated namespaces/resources
- [ ] Clear cleanup and transaction ownership

## Maintainability and CI
- [ ] Helpers reside in appropriate test sources
- [ ] Shared helpers have real callers and owners
- [ ] Critical builder/factory behaviors have tests
- [ ] Fixtures contain no production secrets/PII
- [ ] CI reports include sufficient metadata for reproduction
~~~

Adapt the checklist to your domain model, persistence technology, and framework. Document reasons for any non-applicable items.

## 38. Concluding Principles

Test Data Builders help construct single objects clearly using valid defaults and intentional customizations. Test Data Factories organize scenario or data creation within a specific scope, potentially coordinating multiple builders and persistence dependencies. Both techniques should complement each other: builders handle object structure; factories handle context, relationships, and fixture lifecycles.

Good design ensures every test has independent data, deterministic defaults, controllable ID/time/randomness, no mutable state leaks from collections, explicit persistence side effects, and owned cleanup. Keep builders close to models/test domains and factories close to consuming modules; create shared test libraries only when genuinely needed.

Maintain the design chain from **test intent → required state → valid defaults → builder customization → scoped factory/scenario → isolated fixture lifecycle → assertion/evidence → cleanup**. With clear scope and ownership, tests stay shorter yet transparent, stable under parallel runs, and easy to refactor alongside the domain model.
