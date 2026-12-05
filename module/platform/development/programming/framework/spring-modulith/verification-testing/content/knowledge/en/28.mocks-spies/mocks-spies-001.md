# When to Mock Cross-Module Collaborators

## 1. The Problem: The Module Under Test Depends on a Bean in Another Module

In Spring Modulith, each application module has a relatively independent scope of responsibility. However, valid synchronous relationships still exist: the `orders` module needs to ask the `customers` module whether a customer is eligible to place an order; the `inventory` module needs to look up product information from the public API of `catalog`.

When testing `orders` in isolation with `@ApplicationModuleTest`, Spring Modulith **bootstraps only the `orders` module by default**. The bean implementing the interface from the `customers` module may not be loaded. If `OrderService` has a constructor accepting an external `CustomerEligibility`, the test application context may fail to start due to a missing bean.

This is when you should consider **mocking cross-module collaborators**: replacing a dependency that does not belong to the module under test with a Mockito object whose behavior is controlled by the test, so that the logic of the module under test remains **real code**.

**Mocking at the right boundary does not mean mocking the entire application.** When testing `orders`, we want:

- `OrderService`, domain logic, and repositories belonging to `orders` to execute for real if the goal is a module integration test.
- `CustomerEligibility` — the API of the `customers` module — to be simulated on the other side of the boundary.
- The outputs of `orders` (database state, exceptions, `OrderPlaced` events) to be verified with real assertions.
- Cross-module dependency rules to still be verified separately via `ApplicationModules.verify()`.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course. The course focuses on verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and setting up CI quality gates to detect invalid dependencies, integration bugs, and regressions.

### Learning Objectives

After this lesson, you will be able to:

1. Identify **cross-module collaborators** and distinguish them from internal dependencies, infrastructure ports, or event listeners.
2. Explain why `STANDALONE` can report a missing bean and when `@MockitoBean` is the right choice.
3. Choose appropriately between `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`.
4. Write an `@ApplicationModuleTest` that mocks only the cross-module dependency while keeping real services, repositories, and event publishers.
5. Distinguish between `@MockitoBean`, `@Mock`, `@MockitoSpyBean`, and the legacy `@MockBean`/`@SpyBean` annotations.
6. Avoid having mocks hide architectural violations, transaction bugs, event publication issues, and inter-module contracts.
7. Combine module tests, architecture tests, and integration tests in CI quality gates.

## 2. What Is a Cross-Module Collaborator?

A **collaborator** is an object that the subject under test calls to complete its behavior. "Cross-module" (outside the module) means the implementation or bean is owned by another application module and does not fall within the bootstrap scope of the module test.

Suppose the structure is:

~~~text
com.example.shop
├── ShopApplication.java
├── customers
│   ├── api
│   │   ├── CustomerEligibility.java
│   │   └── package-info.java
│   └── internal
│       └── CustomerEligibilityService.java
└── orders
    ├── OrderService.java
    ├── package-info.java
    ├── events
    │   └── OrderPlaced.java
    └── internal
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

Desired dependency relationships:

~~~mermaid
flowchart LR
    OT["orders.OrderService"] -->|"calls public API"| CA["customers.api.CustomerEligibility"]
    CI["customers.internal.CustomerEligibilityService"] -->|"implements"| CA
    OT --> OR["orders.internal.OrderRepository"]
    OT --> EP["Spring ApplicationEventPublisher"]
    T["orders module test"] --> OT
    T -.->|"@MockitoBean replaces out-of-scope bean"| CA
~~~

`orders` knows the **public interface** `CustomerEligibility`, not the internal `CustomerEligibilityService` of `customers`. In an isolated `orders` test, that interface is still on the classpath for compilation, but the real implementation is excluded from the application context.

| Dependency of `OrderService` | What scope does it belong to? | What should the `orders` module test do? |
| --- | --- | --- |
| `OrderRepository` | Internal to `orders`. | **Keep real** if you want to test persistence/transactions. |
| `OrderEntity` and domain logic | Internal to `orders`. | **Keep real** so assertions reflect business rules. |
| `CustomerEligibility` | API of `customers`. | **Mock** when you need to isolate the synchronous boundary. |
| `ApplicationEventPublisher` | Spring event infrastructure. | Usually **keep real**, and use `PublishedEvents` to observe. |
| Kafka/Rabbit/HTTP client owned by an outbound adapter | Infrastructure or integration module. | Mock the port when testing logic; use a fake server/real broker in integration tests. |

A class living in a different package is **not enough** to conclude it belongs to a different module; Spring Modulith determines application modules based on module detection configuration. It is best to verify the actual model with `ApplicationModules` and place tests in the package of the module you intend to test.

## 3. Which Modules Does @ApplicationModuleTest Bootstrap?

`@ApplicationModuleTest` is a Spring Modulith module integration test. It uses a Spring Boot test context but restricts component/entity scanning to the resolved module scope; JUnit tests usually reside in the module's root package or a subpackage.

The bootstrap modes:

| Bootstrap mode | Scope | When to use? |
| --- | --- | --- |
| `STANDALONE` (**default**) | Only the module containing the test. | Testing a single module in isolation, mocking cross-module collaborators. |
| `DIRECT_DEPENDENCIES` | The current module and the modules it depends on **directly**. | Needing to test real wiring/connections with direct dependency modules. |
| `ALL_DEPENDENCIES` | The current module and its entire dependency tree. | Testing upstream modules more deeply, with higher bootstrap cost. |

~~~java
@ApplicationModuleTest
class OrderModuleTests {
    // Equivalent to selecting the default STANDALONE mode.
}

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithCustomerModuleTests {
    // Loads orders and its direct dependency modules.
}
~~~

The second snippet requires importing `org.springframework.modulith.test.ApplicationModuleTest`. Do **not** switch every test to `ALL_DEPENDENCIES` just to get rid of missing-bean errors: tests become slower, pull in additional databases, clients, and cross-module side effects, and make boundary failures harder to pinpoint.

### 3.1. Why Does the Context Miss a Bean?

When `OrderService` has a constructor:

~~~java
OrderService(OrderRepository orders,
             CustomerEligibility customers,
             ApplicationEventPublisher events) {
    // ...
}
~~~

a `STANDALONE` test instantiates the real `OrderService` without `CustomerEligibilityService` from the `customers` module, so Spring finds no candidate for the `CustomerEligibility` dependency.

This is **not automatically a design flaw**. It may be the normal result of intentionally loading only one module. If the `CustomerEligibility` interface is a valid public API, create a mock in the test context. However, if `OrderService` directly injects `customers.internal.CustomerRepository`, mocking that repository **does not fix the dependency violation**.

### 3.2. Selection Strategy

~~~mermaid
flowchart TD
    A["Module test missing collaborator bean"] --> B{"Is the module dependency valid?"}
    B -->|"No"| C["Fix boundary: public API or event"]
    B -->|"Yes"| D{"Does the test goal need real external module logic?"}
    D -->|"No"| E["STANDALONE + @MockitoBean public collaborator"]
    D -->|"Yes"| F["DIRECT_DEPENDENCIES or integration test"]
    E --> G["Assert real business logic + verify interactions"]
    F --> H["Assert contract/real effects of both modules"]
    G --> I["ApplicationModules.verify + complementary tests"]
    H --> I
~~~

There is no "always mock" or "never mock" answer. The right choice depends on the **test objective** and the **contract between modules**.

## 4. Building an Example with Valid Boundaries

### 4.1. Public API of the customers Module

File `customers/api/CustomerEligibility.java`:

~~~java
package com.example.shop.customers.api;

import java.util.UUID;

public interface CustomerEligibility {

    boolean canPlaceOrder(UUID customerId);
}
~~~

File `customers/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.customers.api;
~~~

The real implementation in `customers/internal/CustomerEligibilityService.java` can use the `customers` module's repository, for example:

~~~java
package com.example.shop.customers.internal;

import com.example.shop.customers.api.CustomerEligibility;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class CustomerEligibilityService implements CustomerEligibility {

    private final CustomerRepository customers;

    CustomerEligibilityService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Override
    public boolean canPlaceOrder(UUID customerId) {
        return customers.isActive(customerId);
    }
}
~~~

`CustomerRepository` is an internal repository that must be implemented. What matters is that the `orders` module **only imports `CustomerEligibility`**, not this implementation or repository.

### 4.2. Allowing Dependency on the Right Named Interface

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "customers :: api")
package com.example.shop.orders;
~~~

This rule allows `orders` to depend on the `api` named interface of `customers`. It does **not** allow arbitrary references into `customers.internal` packages.

If a module has multiple valid dependencies, `allowedDependencies` must list the exact dependencies; do not replace `"customers :: api"` with `"customers"` just to allow all public types through when the contract only needs one named interface.

### 4.3. Entity, Repository, and Event of the orders Module

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private UUID customerId;

    protected OrderEntity() {} // For JPA.

    public OrderEntity(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
~~~

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

This is a minimal model. A real application needs additional validation, unique constraints, order status, idempotency, and proper schema management. Do not put `OrderEntity` or internal repositories into the public payload just to make it convenient for listeners to fetch data.

### 4.4. Real Code of the Module Under Test

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final CustomerEligibility customers;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        CustomerEligibility customers,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.customers = customers;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId) {
        if (!customers.canPlaceOrder(customerId)) {
            throw new IllegalStateException("Customer not eligible");
        }

        orders.save(new OrderEntity(orderId, customerId));
        events.publishEvent(
                new OrderPlaced(orderId, customerId, Instant.now()));
    }
}
~~~

This is a **synchronous collaborator**: `orders` needs the `boolean` answer from `customers` before executing the use case. It is a reasonable case to mock in a module test when the goal is the behavior of `orders`.

If business requirements change so that `orders` no longer needs to ask synchronously, consider event-driven integration or a local projection. Mocking is only a testing technique, **not a solution for unnecessary business coupling**.

## 5. Mocking a Cross-Module Collaborator with @MockitoBean

In Spring Boot stacks using a Spring Framework version with `@MockitoBean` (Spring Framework 6.2+, such as Spring Boot 3.4+), declare:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
CustomerEligibility customers;
~~~

Spring Test places the mock into the test's `ApplicationContext`. With `STANDALONE` bootstrap, the real bean from `customers` is absent; `@MockitoBean`'s default `REPLACE_OR_CREATE` strategy will **create a new mock bean** for that interface. Spring then injects the mock into the real `OrderService`.

### 5.1. Complete Module Test: Eligible Customer

Place the test class in `com.example.shop.orders`, under the application root `com.example.shop` containing `ShopApplication`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderPlacementModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    // Outside the orders module: do not load the real customers implementation.
    @MockitoBean CustomerEligibility customers;

    @Test
    void acceptedCustomerCreatesOrderAndPublishesEvent(
            PublishedEvents publishedEvents) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(customers.canPlaceOrder(customerId)).thenReturn(true);

        orders.place(orderId, customerId);

        // Control the collaborator and confirm the call across the boundary.
        verify(customers).canPlaceOrder(customerId);

        // Business logic + persistence of orders still run for REAL.
        assertThat(repository.existsById(orderId)).isTrue();

        // The event publisher is not mocked, so real events can be verified.
        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event ->
                        assertThat(event.customerId())
                                .isEqualTo(customerId));
    }
}
~~~

**Key point:** `@MockitoBean` applies only to `CustomerEligibility`. It does not replace `OrderService`, `OrderRepository`, or `ApplicationEventPublisher`.

The test uses a real JPA repository; therefore it needs a test datasource, transaction manager, schema, and appropriate Spring Boot/Spring Modulith test dependencies. `@ApplicationModuleTest` restricts module scanning; it **does not automatically eliminate the need for database configuration**.

### 5.2. Testing Rejection and Failure Paths

In the same test class, you can add:

~~~java
@Test
void rejectedCustomerDoesNotCreateOrderOrPublishEvent(
        PublishedEvents publishedEvents) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.canPlaceOrder(customerId)).thenReturn(false);

    assertThatThrownBy(() -> orders.place(orderId, customerId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Customer not eligible");

    verify(customers).canPlaceOrder(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(publishedEvents.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}

@Test
void collaboratorFailureDoesNotSaveOrder(
        PublishedEvents publishedEvents) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.canPlaceOrder(customerId))
            .thenThrow(new IllegalStateException(
                    "Customer service unavailable"));

    assertThatThrownBy(() -> orders.place(orderId, customerId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Customer service unavailable");

    verify(customers).canPlaceOrder(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(publishedEvents.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

These snippets belong to the **same `OrderPlacementModuleTests` class** and require adding:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

In both cases, the exception occurs **before** calling `publishEvent`, so the observer does not see `OrderPlaced`. If an exception occurs **after** calling the publisher but before commit, `PublishedEvents` may still observe the event; to verify post-commit side effects, you must use transactional listeners and dedicated transaction tests.

### 5.3. Why Use Both Mockito.verify and Business Assertions?

`verify(customers).canPlaceOrder(customerId)` proves the module **asked the collaborator for the right customer**, but does not prove the final outcome is correct. Conversely, checking only `repository.existsById(orderId)` fails to catch a change that causes the service to bypass the eligibility policy if the test happens to set up loose data.

Combine both types of assertions:

| Type | What does it assert? |
| --- | --- |
| **Interaction assertion** | The service calls the cross-module API with the right arguments/number of times required. |
| **State assertion** | The data of the module under test changes or remains unchanged according to business rules. |
| **Event assertion** | The module publishes the expected event/payload through the real Spring publisher. |

Do not overuse `verifyNoMoreInteractions(...)` in every test: it can make tests brittle when a valid, unrelated call is added that does not violate the contract. Use it only when "no additional calls are allowed" is an **explicit business rule**.

## 6. Legacy MockBean, New MockitoBean, and Compatibility

Current Spring Modulith documentation uses `@MockitoBean`, while older projects may still use Spring Boot's annotations:

~~~java
// Syntax in older Spring Boot projects:
import org.springframework.boot.test.mock.mockito.MockBean;

@MockBean CustomerEligibility customers;
~~~

`@MockBean` and `@SpyBean` in `org.springframework.boot.test.mock.mockito` have been **deprecated since Spring Boot 3.4** in favor of Spring Framework's `@MockitoBean` and `@MockitoSpyBean`; the old APIs are marked for removal in the next major version.

| Scenario | Recommended annotation/object | Where to use |
| --- | --- | --- |
| Mock a bean in a Spring context. | `@MockitoBean` | `@ApplicationModuleTest`, `@SpringBootTest`, supported slice tests. |
| Spy on a real bean in a Spring context. | `@MockitoSpyBean` | A context that has **an exact real bean** to wrap. |
| Mock in a unit test **without starting a Spring context**. | Mockito `@Mock` or `mock(...)` | JUnit + `MockitoExtension`. |
| Spy on a plain object outside Spring. | Mockito `@Spy` or `spy(...)` | Unit tests, using real logic only intentionally. |
| Project on older Boot without Framework `@MockitoBean`. | Version-appropriate `@MockBean`/`@SpyBean`. | Cannot swap imports without upgrading dependencies. |

Do not swap annotations simply by renaming if you have not verified the **Spring Framework/Spring Boot version**. For example, `@MockitoBean` resides in:

~~~java
org.springframework.test.context.bean.override.mockito.MockitoBean
~~~

rather than the old Spring Boot package.

### 6.1. `@MockitoBean` Is Not Identical to `@Mock`

~~~java
@Mock
CustomerEligibility customers;
~~~

Only creates a mock managed by Mockito (for example via `MockitoExtension`). It **does not automatically register a bean** in the Spring `ApplicationContext`. If `OrderService` is a real bean created by `@ApplicationModuleTest`, the service's constructor can still fail for a missing `CustomerEligibility` bean.

In unit tests without Spring, `@Mock` is completely appropriate; in module integration tests, you need a **bean override** such as `@MockitoBean`.

## 7. The enforceOverride=true Trap When the Bean Lives Outside the Module

`@MockitoBean` defaults to the **replace-or-create** strategy. If the target bean is present, it is replaced with a mock; if it is absent, a new mock is created.

~~~java
@MockitoBean
CustomerEligibility customers;
~~~

This is a sensible choice in `STANDALONE`, because the bean from the `customers` module is genuinely not bootstrapped.

Conversely:

~~~java
@MockitoBean(enforceOverride = true)
CustomerEligibility customers;
~~~

requires a matching bean to **already exist in the context** to be replaced. In `STANDALONE`, there is usually no real bean from `customers`, so the test may **fail to start**. This attribute is useful when you want to ensure you are replacing a bean that was actually loaded, such as in `DIRECT_DEPENDENCIES` or `@SpringBootTest` with real beans; it is **not a "stricter" mocking practice to apply indiscriminately** to all module tests.

### 7.1. Replace-or-Create Also Risks Masking Production Configuration Issues

If an interface no longer has a production implementation, `@MockitoBean` can still create a mock and let the test pass. Therefore, a module test that mocks a dependency **does not prove** the full application has all real beans wired at deployment time.

You need an **integration smoke test** with `DIRECT_DEPENDENCIES` or `@SpringBootTest` without overriding that API, verifying that Spring can wire the real implementation. This is a necessary complement, not a reason to abandon mocks in isolated tests.

### 7.2. Multiple Beans Implementing the Same Interface

Suppose the `customers` module has two `CustomerEligibility` implementations for two sales channels. When the context contains both beans, overriding by type alone can be **ambiguous**. Use `@Qualifier` or a bean name:

~~~java
@MockitoBean(name = "onlineCustomerEligibility")
CustomerEligibility customers;
~~~

In cases where a bean is excluded by `STANDALONE`, specifying the exact name only helps create a mock with the right identity; you still need to ensure that name matches the injection point in `OrderService`. If there are already two production beans, treat the bean name/qualifier contract as part of the test configuration and have a real wiring test.

**Performance note:** the field name and qualifier of `@MockitoBean` can participate in determining the Spring test context cache key. Use consistent naming across similar tests to avoid creating unnecessary contexts.

## 8. When to Spy, and Why Cross-Module Spies Rarely Fit STANDALONE

A **Mock** is a simulated object: calls have no real implementation unless explicitly stubbed by the test. A **Spy** wraps a real object and typically **calls real methods** unless stubbed.

Spring Framework's `@MockitoSpyBean` requires **an exact real bean** to wrap. It **does not create a new bean** when the target is absent.

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

@MockitoSpyBean
CustomerEligibility customers;
~~~

In the default `STANDALONE` `@ApplicationModuleTest`, `CustomerEligibilityService` from `customers` is excluded from bootstrap, so this spy **cannot be used to stand in for the missing collaborator**. To spy on a real bean from another module, the test must bootstrap that module, such as with `DIRECT_DEPENDENCIES`, and ensure only one matching bean exists:

~~~java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealCustomersTests {

    @Autowired OrderService orders;

    // Valid only when the customers module has one real
    // CustomerEligibility bean initialized in the context.
    @MockitoSpyBean CustomerEligibility customers;

    @Test
    void usesRealCustomerPolicy() {
        // Prepare real customers and orders data...
        // Call the service, assert behavior, and verify the collaborator if needed.
    }
}
~~~

**This is an illustrative snippet** that requires `CustomerRepository` fixtures, a datasource, and imports. If the goal is merely to control the eligibility result to test `orders`, `@MockitoBean` in `STANDALONE` is simpler and more stable.

### 8.1. Be Careful When Stubbing a Spy

Mockito's:

~~~java
when(spy.someMethod()).thenReturn(value);
~~~

can **invoke the real method while configuring the stubbing**, causing unintended database writes, HTTP calls, or exceptions. With spies, typically use:

~~~java
doReturn(value).when(spy).someMethod();
doThrow(new IllegalStateException("Simulated")).when(spy).someMethod();
~~~

This is illustrative syntax for a suitable spy and method, not complete runnable code. In Spring, AOP proxies from `@Transactional`, `@Cacheable`, or `@Retryable` can affect stubbing. With `@MockitoSpyBean`, to stub accurately when proxy advice is present, Spring documentation notes you can unwrap the spy with `AopTestUtils.getUltimateTargetObject(...)`.

**A spy still runs real code**, so if you want to eliminate side effects from the `customers` module, do not use a spy instead of a mock just to get `verify(...)`.

## 9. Unit Tests with @Mock Differ from Module Integration Tests

When the goal is purely to check conditional branches inside `OrderService`, a unit test does not need to spin up a Spring context:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTests {

    @Mock OrderRepository repository;
    @Mock CustomerEligibility customers;
    @Mock ApplicationEventPublisher events;

    @InjectMocks OrderService orders;

    @Test
    void eligibleCustomerCausesSaveAndPublish() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(customers.canPlaceOrder(customerId)).thenReturn(true);

        orders.place(orderId, customerId);

        verify(customers).canPlaceOrder(customerId);
        verify(repository).save(any());
        verify(events).publishEvent(any(OrderPlaced.class));
    }
}
~~~

This test is fast, but:

- `@Transactional` is **not activated** because calls do not pass through a Spring proxy.
- `OrderRepository` is a mock, which does not prove real data was committed.
- `ApplicationEventPublisher` is a mock, so `PublishedEvents` cannot be used with Spring Modulith semantics.
- There is no module scanning, so dependency configuration or listeners are not verified.

Therefore, unit tests using `@Mock` and module tests using `@MockitoBean` **complement each other**. When a test needs real transactions, events, and databases, choose a module integration test with real internal beans and mock only cross-module collaborators.

## 10. Do Not Mock ApplicationEventPublisher in Event Tests

Because events reduce coupling between modules, some use cases only need to publish a domain event:

~~~java
@Transactional
public void place(UUID id) {
    repository.save(new OrderEntity(id));
    events.publishEvent(new OrderPlaced(id));
}
~~~

If a test uses:

~~~java
@MockitoBean
ApplicationEventPublisher events;
~~~

then `publishEvent` calls go into a Mockito mock instead of Spring's real dispatcher. The test can `verify(events).publishEvent(...)`, but it **no longer verifies the real event mechanism** and usually cannot use `PublishedEvents` as intended.

In `@ApplicationModuleTest`, prefer:

~~~java
@Test
void publishesExpectedEvent(PublishedEvents events) {
    service.performBusinessAction();

    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, expectedId))
            .hasSize(1);
}
~~~

This is a snippet placed inside a test with the corresponding fixtures/beans. If the needed collaborator is an **event-consuming module**, `orders` usually **does not inject an external listener bean**: it only publishes `OrderPlaced`. Therefore, you **do not need to mock the consumer module's listener** to test the publishing module. Testing the real listener flow belongs in an `@ApplicationModuleTest` of the consuming module or an integration test with both modules and the registry.

### 10.1. When a Module Directly Calls Another Service Instead of Publishing Events

A synchronous port like `CustomerEligibility` may need an immediate result to make a business decision. If the producer only needs to **notify** that something happened and does not need a response, directly referencing `EmailNotificationService` in another module may be unnecessary coupling.

When the number of cross-module `@MockitoBean` fields grows, review:

- Are modules directly calling each other's services just to trigger side effects?
- Could those be replaced with domain events and `@ApplicationModuleListener`?
- Is one module taking on too many responsibilities and needing its boundaries split?
- Is another module's public API too broad?

Spring Modulith also recommends considering publishing domain events when a module depends on too many beans from other modules.

## 11. When Not to Mock: Needing to Verify the Real Contract Between Two Modules

Mocks only answer "How does `orders` behave **if** `CustomerEligibility` returns the stubbed data?". They **do not verify** whether the real `customers` service actually returns that result, is schema-compatible, or is wired properly by Spring.

Use `DIRECT_DEPENDENCIES` or a dedicated integration test when the goal is to:

1. Confirm the real `customers` bean is loaded and injected successfully.
2. Verify queries and eligibility rules against real data.
3. Check transactions/isolation when two modules share a database/transaction.
4. Detect semantic changes in the `CustomerEligibility` public API.
5. Run actual callbacks/event listeners in the consuming module.

Skeleton example:

~~~java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersAndCustomersIntegrationTests {

    @Autowired OrderService orders;
    @Autowired CustomerRepositoryFixture customersFixture;
    @Autowired OrderRepository ordersRepository;

    @Test
    void realCustomerPolicyAllowsAnActiveCustomer() {
        UUID customerId = customersFixture.createActiveCustomer();
        UUID orderId = UUID.randomUUID();

        orders.place(orderId, customerId);

        assertThat(ordersRepository.existsById(orderId)).isTrue();
    }
}
~~~

This is a **scenario template**, not a copy-paste runnable class: `CustomerRepositoryFixture` is a test fixture that must be defined and exposed properly, and schemas/datasources must match. The focus is **not overriding `CustomerEligibility`**, because you want to execute the actual implementation of the `customers` module.

If `customers` depends on external infrastructure such as an HTTP profile provider, you can mock **an infrastructure port deep inside the `customers` module** or use WireMock/Testcontainers to test the adapter; you do not have to mock the very public API being verified.

### 11.1. Difference Between Contract Testing and Implementation Testing

A `CustomerEligibility` interface has the contract:

> Return `false` for blocked customers and `true` for active customers.

The `orders` test with a mock only verifies the reaction when receiving `true/false`. The `customers` test must prove the real implementation obeys that contract using appropriate data. Integration tests between the two modules must prove wiring and data across the boundary are compatible.

Do not let mock tests define an **imaginary contract** that the real implementation does not satisfy. If the real method can throw an exception for a nonexistent customer, that must be reflected in the contract and in the tests.

## 12. Mocks Do Not Replace Transaction and Database Verification

Compare these three cases:

| Test | Mocked dependencies | Evidence obtained |
| --- | --- | --- |
| `OrderService` unit test. | Repository, publisher, and `CustomerEligibility`. | Code branches, method call counts. |
| `@ApplicationModuleTest(STANDALONE)`. | Only `CustomerEligibility`. | Real logic, database, transactions, and events **within `orders`**. |
| Direct integration test with `customers`. | Do not mock the `CustomerEligibility` public API. | Contract and Spring wiring between the two modules. |

### 12.1. Transaction Bugs Can Be Masked by Mocks

Suppose `CustomerEligibility` executes database queries and has complex isolation requirements. When mocked, the `orders` test **does not observe**:

- Locks or transaction propagation of the real service.
- Exceptions from the `customers` module's datasource/transaction manager.
- Lazy loading or schema issues in the external module.
- Contention effects when two requests run concurrently.

Therefore, an application with 100% passing mocked module tests can still fail when the full app boots or when two modules interact for real. This is why multiple testing layers are needed.

### 12.2. Tests Should Not Have an Outer Transaction When Real Commits Are Needed

If a test has `@Transactional` at the class level and lets Spring Test roll back at the end of the test, `OrderService.place(...)` usually joins the test transaction, preventing `AFTER_COMMIT` listeners from **running during the test**.

When you need to verify commit/event side effects:

- Use a test without an outer `@Transactional`, so the service creates and commits its own transaction.
- Or control it explicitly via `TransactionTemplate` / `TestTransaction`.
- For async `@ApplicationModuleListener`, wait conditionally via `Scenario` or Awaitility.

Mocking a collaborator does not change the commit/rollback semantics of the source transaction; **never interpret `verify(mock)` as proof that the database committed**.

## 13. Mocks Can Let Tests Pass While Boundaries Are Already Violated

An anti-pattern:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.internal.CustomerRepository;

@Service
class OrderService {
    OrderService(CustomerRepository customerRepository) {
        // ...
    }
}
~~~

This accesses an **internal implementation** of the `customers` module. Writing:

~~~java
@MockitoBean
CustomerRepository customerRepository;
~~~

may let the `orders` test Spring context start, but it **does not legitimize the invalid dependency**. It also encourages the source module to know about another module's persistence.

The right approach:

1. Place the truly needed contract in a public API such as `customers.api.CustomerEligibility`.
2. Implement the contract inside the `customers` module.
3. Import only the public API from `orders`.
4. Mock that API in the module test, never an internal repository reached illicitly.
5. Run `ApplicationModules.verify()` as a mandatory quality gate.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks Spring Modulith's dependency rules and module APIs, whereas Mockito only swaps bean behavior in tests. **They do not replace each other**.

### 13.1. Mocks Can Hide a Missing Real Bean

Even when importing the right public API, if the project does not yet have a real `CustomerEligibility` implementation, `@MockitoBean` still creates a bean so the test passes. Add a smoke/integration test **without mocking** the public API, loading the required modules and verifying real wiring.

### 13.2. Mocks Can Hide Excessive Calls to External Modules

If an `orders` test has to declare:

~~~java
@MockitoBean CustomerEligibility customers;
@MockitoBean LoyaltyPointsService loyalty;
@MockitoBean EmailNotificationService email;
@MockitoBean ShippingScheduleService shipping;
@MockitoBean InvoiceIssuingService invoices;
~~~

the module may have become **over-coupled** to too many external collaborators. The names other than `CustomerEligibility` here are purely illustrative. Before adding a sixth mock, examine whether part of the flow can move to **domain events** or whether module boundaries should be redefined.

## 14. How to Design Stable and Maintainable Mocks

### 14.1. Stub Just Enough for the Behavior Under Verification

Prefer stubbing for specific inputs:

~~~java
when(customers.canPlaceOrder(customerId)).thenReturn(true);
~~~

Avoid using:

~~~java
when(customers.canPlaceOrder(any())).thenReturn(true);
~~~

if passing the **exact customer ID** is part of the contract. Overly broad stubbing allows bugs that pass the wrong ID to still pass. When you genuinely need to match a group of inputs, use `argThat`, `eq`, or `ArgumentCaptor` intentionally.

### 14.2. Mockito Has Default Return Values

If a method returning `boolean` is not stubbed, Mockito typically returns `false`. Thus, a happy-path test can fail with `IllegalStateException` if you forget:

~~~java
when(customers.canPlaceOrder(customerId)).thenReturn(true);
~~~

Do not fix this by removing the eligibility guard from the service; complete the test setup for the intended behavior.

### 14.3. Resetting Between Tests

`@MockitoBean` supports mock resets and defaults to `MockReset.AFTER`: mock invocations/stubbings are reset after each test method by Spring Test's mechanism. This helps prevent leftover interactions between tests sharing an application context.

However, **mock reset does not clean the database**. JPA fixtures, event publications, broker messages, static flags, and async tasks may remain. Use unique IDs per test, clean up data appropriately, and await async tasks when needed. Avoid manual `Mockito.reset(...)` in the middle of a test without a clear reason, as it may wipe out stubs/interactions you still need to verify.

### 14.4. Data and Parallel Test Execution

Test contexts can be cached. If a test kicks off an async job using a mock and then the test ends/resets, the unfinished job may call into a mock whose state has changed, causing flakiness.

Do not run tests in parallel if they share mocks/fixtures not designed to be thread-safe. When async listeners are involved, use `Scenario`/Awaitility and isolate test data; do not treat `verify(mock, timeout(...))` as proof that a transaction/broker finished without checking the final data.

### 14.5. Do Not Stub Methods of the SUT Itself

If you mock `OrderService` in an `OrderService` test, the test only checks fake values you created yourself:

~~~java
@MockitoBean
OrderService orders;
~~~

You are no longer exercising the logic you need to protect. Only mock boundaries **outside** the module; keep the bean under test and its domain rules real. If you need to override an internal component due to hard-to-isolate side effects, re-evaluate the test type and port design so mocking has a clear rationale.

## 15. Testing Event-Driven Boundaries Without Mocking External Listeners

One way to reduce coupling in Spring Modulith is to have the `orders` module publish an event when an order is created:

~~~java
events.publishEvent(new OrderPlaced(
        orderId, customerId, Instant.now()));
~~~

The `notifications` module listens:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Send notification after commit.
}
~~~

In an `@ApplicationModuleTest(STANDALONE)` for `orders`, the external module's listener is usually **not bootstrapped**, because it is not a dependency injected into `OrderService`. Therefore, you **do not need** a `@MockitoBean NotificationListener` just to test the producer.

Check the event using:

~~~java
@Test
void publishesOrderPlaced(PublishedEvents events) {
    UUID id = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    when(customers.canPlaceOrder(customerId)).thenReturn(true);

    orders.place(id, customerId);

    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, id)).hasSize(1);
}
~~~

This is a snippet from the module test class in Section 5.

For the real listener, write tests in the `notifications` module or an integration test with both modules and a persistent Event Publication Registry. The source test does not prove the listener ran, the publication completed, or the email side effect happened.

### 15.1. When Testing the Receiving Module's @ApplicationModuleListener

An `@ApplicationModuleListener` has post-commit, async, and new-transaction semantics. A test verifying the real callback needs to:

- Load the listener module in the Spring context.
- Publish the event inside a transaction that actually **commits**.
- Use `Scenario` or Awaitility to wait for results instead of a fixed `Thread.sleep`.
- Verify DB side effects or publication status after processing.
- Test retry/idempotency when the listener receives the event again.

Mocking an external listener **cannot** replace this test, because Mockito only responds according to stub/verify calls.

## 16. Decision Matrix: What to Mock, Where to Test?

| Test goal | Scope | Suitable mock/spy | Primary assertions |
| --- | --- | --- | --- |
| Business branches of a single class. | JUnit + Mockito, no Spring. | `@Mock` for all dependencies. | Method calls and class outputs. |
| Logic + JPA + events of the `orders` module. | `@ApplicationModuleTest(STANDALONE)`. | `@MockitoBean` for external `customers.api.CustomerEligibility`. | DB state + `PublishedEvents`. |
| Verify real `customers` contract. | `customers` module test. | Can fake unrelated infrastructure. | Eligibility matches real data. |
| Real `orders` → `customers` wiring. | `DIRECT_DEPENDENCIES` or `@SpringBootTest`. | Do not mock the public API under verification. | End-to-end across both modules. |
| Observe a real method while keeping behavior. | Context with real bean. | `@MockitoSpyBean` with care. | Real side effects + verify. |
| Verify `OrderPlaced` is published. | `orders` module test. | Do not mock `ApplicationEventPublisher`. | `PublishedEvents` filtered by event ID. |
| Verify cross-module listener after commit. | Receiver module/integration. | Fake external gateway if needed. | Listener side effects + transactions. |
| Verify external API over HTTP. | Adapter/integration. | WireMock/fake HTTP server instead of port mocks when appropriate. | Request/response, retry/serialization. |
| Verify dependency structure. | Architecture test. | **No Mockito needed**. | `ApplicationModules.verify()`. |

Read the table from **verification goal** to **tool**, rather than starting with "which mock should I add to turn the context green?".

## 17. CI Quality Gates: Two Boundaries Must Be Protected

In the **SPRING_MODULITH_VERIFICATION_TESTING** course, CI must simultaneously protect:

1. **Architectural boundaries:** modules only use allowed APIs of other modules.
2. **Behavioral contracts:** when a collaborator returns results per the contract, the module under test handles them properly, persists properly, and publishes events properly.

Suggested matrix:

| Quality gate | Scenario | What it catches |
| --- | --- | --- |
| Architecture test | `ApplicationModules.of(ShopApplication.class).verify()`. | Imports of `customers.internal`, cycles, or invalid allowed dependencies. |
| Module happy-path test | Eligibility mock returns `true`. | `orders` fails to save order or publish `OrderPlaced`. |
| Module rejection test | Eligibility mock returns `false`. | `orders` still saves/publishes even when rejected. |
| Module failure test | Eligibility mock throws exception. | Service publishes event or leaves bad data after error. |
| Contract test for customers | Real bean returns correct true/false by customer state. | Stubs in consumer tests drift from real implementation. |
| Wiring test | Loads `orders` with `customers` without overriding the API. | Missing beans, wrong qualifiers, broken environment config. |
| Transaction test | Errors/rollbacks; after-commit listeners. | Tests pass via mocks while real transactions are broken. |
| Event test | `PublishedEvents` observes `OrderPlaced`. | Mocked publisher accidentally drops events or alters payloads. |
| Database integration | Real data saved/rolled back properly. | Mocked repositories hiding JPA/schema bugs. |
| CI compatibility check | Uses `@MockitoBean` matching Spring Framework version. | Importing nonexistent APIs or migrating annotations incorrectly. |

Fast tests (architecture, unit, module tests) should run on every pull request. Integration tests with real databases and modules can live in a separate stage, yet remain a quality gate for changes to contracts, wiring, or transactions. Do not treat a low mock count as an end in itself; a rising mock count is a **signal to review coupling**, not automatically a defect.

### 17.1. If a Module Test Fails Due to a Missing Bean

Debugging checklist in order:

1. Identify **which module the test belongs to** (test/class package and how Spring Modulith detects modules).
2. Identify which mode `@ApplicationModuleTest` is using.
3. Identify which module owns the real dependency injected via constructor.
4. Check whether it is a valid public API or an illicit internal implementation import.
5. If it is a public cross-module collaborator and the test does not need real logic, use `@MockitoBean` with the right type/qualifier.
6. If real logic is needed, switch to `DIRECT_DEPENDENCIES` or an integration test.
7. Run `ApplicationModules.verify()` so you never patch over boundary violations with mocks.
8. Have at least one full wiring test to prevent mocks from hiding missing production beans.

## 18. Typical Anti-Patterns

### 18.1. Mocking Everything Just to Make Tests Fast

~~~java
@MockitoBean OrderService orders;
@MockitoBean OrderRepository repository;
@MockitoBean ApplicationEventPublisher publisher;
@MockitoBean CustomerEligibility customers;
~~~

This mostly ends up testing Mockito stubbing and **does not actually verify the `orders` module**. For module integration tests, keep the core parts along with appropriate database/event infrastructure real.

### 18.2. Mocking an Illicitly Imported Internal Bean from Another Module

~~~java
@MockitoBean
CustomerRepository customerRepository; // customers.internal
~~~

Prevents the context from failing, but hides a disallowed dependency. The fix is a public API or event, plus architecture tests.

### 18.3. Using a Spy as a Mock for a Nonexistent Bean

~~~java
@ApplicationModuleTest
class BadSpyTest {
    @MockitoSpyBean CustomerEligibility customers;
}
~~~

In `STANDALONE`, if no real `CustomerEligibility` bean exists in the context, the spy cannot wrap anything and will fail. `@MockitoBean` creates a mock by default; a spy requires an existing bean.

### 18.4. Using @Mock in a Module Integration Test Expecting Spring Injection

~~~java
@ApplicationModuleTest
class BadContextTest {
    @Mock CustomerEligibility customers;
}
~~~

`@Mock` by itself does not create a Spring bean. `OrderService` managed by Spring can still report a missing collaborator.

### 18.5. Verifying Interactions Without Asserting Outcomes

~~~java
verify(customers).canPlaceOrder(customerId);
~~~

The service might call the right method yet ignore the return value, fail to save the order, or publish the wrong event. You must check **state and events** alongside interactions.

### 18.6. Switching Every Test to ALL_DEPENDENCIES

`ALL_DEPENDENCIES` often expands scope, leading to slow tests, hard-to-isolate behavior, and unrelated resources. Use it only when you want to verify the entire dependency tree.

### 18.7. Stubbing a Spy with `when` and Triggering Real Methods

With a spy whose methods send HTTP requests or write to a DB, `when(spy.call()).thenReturn(...)` can execute the real call while stubbing. Use `doReturn(...).when(spy)...` when you want to avoid real invocations during stubbing, while keeping AOP proxies in mind.

### 18.8. Using a Consumer Module Mock to Prove Event Processing

A mock listener can satisfy `verify(mock)`, yet does not prove `@ApplicationModuleListener` ran after commit, nor does it prove Registry completion or database side effects. Test real event flows in receiver/integration tests.

## 19. Case Study Exercise

A Spring Modulith system has the following modules:

- `checkout`: performs order checkout, containing `CheckoutService`.
- `pricing`: provides public API `PriceQuoteService.quote(cartId)`.
- `loyalty`: provides `LoyaltyAwardService.awardPoints(orderId)`.
- `notifications`: listens to `CheckoutCompleted` via `@ApplicationModuleListener`.

`CheckoutService` currently calls both `PriceQuoteService` and `LoyaltyAwardService` synchronously, then saves the checkout and publishes the event.

### Questions

1. When testing `checkout` with the default `@ApplicationModuleTest`, why might two external beans be missing?
2. When the goal is to verify quote acceptance logic and checkout persistence, which collaborator should be mocked?
3. `LoyaltyAwardService` only awards points after checkout succeeds: must it necessarily be called synchronously from `CheckoutService`?
4. If `PriceQuoteService` is mocked to return a valid quote, does that test prove the real `pricing` implementation returns accurate quotes?
5. Will `@MockitoSpyBean PriceQuoteService` work in `STANDALONE` if no real bean exists?
6. Why shouldn't `ApplicationEventPublisher` be mocked when the goal is to check `CheckoutCompleted` with `PublishedEvents`?
7. Why must `ApplicationModules.verify()` be a quality gate even if all Mockito tests pass?
8. When moving `LoyaltyAwardService` to an event listener, what new types of tests are needed?

### Suggested Answers

1. Because `STANDALONE` only initializes the `checkout` module and does not automatically load implementation beans from `pricing` and `loyalty`.
2. Mock the **public API** `PriceQuoteService` with `@MockitoBean`; if synchronous loyalty is an existing contract and needs isolation, `LoyaltyAwardService` can be mocked temporarily, though coupling should be evaluated.
3. Not necessarily. If awarding points is a post-commit side effect and does not require a synchronous response, it can listen to `CheckoutCompleted` via `@ApplicationModuleListener`.
4. No. You need `pricing` module tests and integration/wiring tests using the real bean.
5. No. `@MockitoSpyBean` wraps an existing bean; it does not create an absent bean.
6. Because a mock publisher does not dispatch events through real Spring infrastructure; `PublishedEvents` is used to observe event publication.
7. Because mocks can hide illicit dependencies on `pricing.internal` implementations or dependency cycles; architecture tests check static boundaries.
8. Listener tests in the `loyalty` module/integration with real commits, async waiting, DB side effects, retry/idempotency, and event publication completion.

## 20. Checklist Before Mocking a Cross-Module Collaborator

- [ ] Know the exact **module under test** and the bootstrap mode of `@ApplicationModuleTest`.
- [ ] Confirm the collaborator belongs to **another module**, not the core component under test.
- [ ] The source module only uses the public API/named interface of the external module; no internal implementation/repository imports.
- [ ] Choose `STANDALONE` + `@MockitoBean` when real logic of the external module is not needed.
- [ ] Choose `DIRECT_DEPENDENCIES`/integration tests if real contracts and bean wiring need verification.
- [ ] Do not use `@MockitoSpyBean` when no real bean exists in the context.
- [ ] Match versions: `@MockitoBean` for Spring Framework 6.2+; older projects may need `@MockBean`.
- [ ] Do not set `enforceOverride = true` when the goal is specifically to create a mock for a bean excluded by `STANDALONE`.
- [ ] Provide explicit qualifiers or bean names if multiple candidates share the same interface.
- [ ] Stub the exact relevant inputs; avoid overly broad `any()` that hides parameter bugs.
- [ ] Mock reset and test isolation are properly understood; database/async fixtures must be cleaned separately.
- [ ] Do not mock the SUT, domain logic, repositories, or `ApplicationEventPublisher` when the test needs them to run for real.
- [ ] Assert **business outcomes**, **events**, and cross-module API interactions where truly relevant.
- [ ] Module tests do not wrap themselves in unintended `@Transactional` when testing `AFTER_COMMIT`.
- [ ] Have tests for the collaborator's real implementation and at least one wiring/integration test without overriding the public API.
- [ ] Treat numerous cross-module mocks as a signal to review coupling/event-driven design.
- [ ] Include `ApplicationModules.verify()`, `@ApplicationModuleTest`, and integration tests in CI.

**Conclusion:** Mock cross-module collaborators **when you need to verify the behavior of the current module without starting implementations of other modules**. In `@ApplicationModuleTest(STANDALONE)`, `@MockitoBean` creates the right substitute bean so the current module's services run for real against a cross-module API whose outputs are test-controlled. However, mocks do not confirm real contracts, do not fix module boundary violations, and do not replace integration tests; combine them with `ApplicationModules.verify()`, database/event tests, and real wiring tests to achieve both architectural and behavioral quality.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and mocking efferent dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `PublishedEvents`, transactional listeners, and `Scenario`.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): replace/create, spy, qualifiers, and AOP caveats.
- [Spring Framework — MockitoBean API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html): `enforceOverride`, reset, and bean-override semantics.
- [Spring Boot 3.4 — MockBean API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): deprecation and migration to Framework `@MockitoBean`.

> Compatibility note: the illustrative code uses Spring Boot/Spring Framework with `@MockitoBean`, Spring Modulith, and appropriate Spring Data JPA. Entities, fixtures, and database test configurations must be further implemented in your specific project. Per the STEP_4 authoring workflow, this lesson has not yet undergone specialist Content QA or Gradle test execution.
