# Mock Boundaries or Mock Implementation Details?

## 1. The Question to Answer Before Using Mockito

When writing tests for a Spring Modulith application, seeing `@Autowired` or a constructor with many dependencies makes it tempting to react automatically: **mock everything so the test runs fast**. However, that approach can end up testing a fake version of the program instead of the behavior you need to protect. Conversely, mocking no dependencies at all can force a small test to spin up a database, HTTP clients, message brokers, and many unrelated application modules.

A better question is:

> **Which objects sit at the boundary of the behavior under verification, and which objects are part of that behavior itself?**

- **Mocking a boundary**: replacing a collaborator on the *other side of the test boundary* with a test double, then verifying that the system under test reacts properly to the collaborator's results/contract.
- **Mocking an implementation detail**: replacing the very components that enforce business rules or internal coordination that the test is responsible for protecting. This can mask bugs, couple tests to code structure, and create false-green results.

In the **SPRING_MODULITH_VERIFICATION_TESTING** course, the key boundary is the **application module**: verifying dependencies via `ApplicationModules`, using `@ApplicationModuleTest` to run modules within scope, testing events and databases with appropriate infrastructure, and combining everything into CI quality gates.

**Core principle:** No class is "always to be mocked" or "never to be mocked." Suitability depends on the **test's goal and scope**. A repository can be a boundary in a **unit test** for a service, yet a component that must run for real in a **module integration test** protecting data persistence.

### After This Lesson, You Will Be Able To

1. Distinguish module boundaries, I/O boundaries, unit boundaries, and implementation details.
2. Choose which dependencies should be faked/mocked in `@ApplicationModuleTest(STANDALONE)`.
3. Keep domain logic, transactions, repositories, and event publishers real when proving module outcomes.
4. Write tests for the same example in two ways—**mocking a cross-module public API** and **mocking an internal implementation**—and explain the difference.
5. Apply `@MockitoBean`, `@Mock`, and `@MockitoSpyBean` appropriately for the Spring context and version.
6. Recognize brittle tests caused by verifying call chains, over-stubbing, or hiding `allowedDependencies` violations.
7. Design architecture, contract, persistence, and integration tests to complement mocked tests.

## 2. Which Boundary Is Being Tested?

There are at least four kinds of boundaries, and they should not be conflated:

| Boundary | Example | When to mock? |
| --- | --- | --- |
| **Unit boundary** | `OrderService` receives `OrderRepository` and `PricingPolicy`. | In a unit test checking only service orchestration, mocking repositories or collaborators can make sense. |
| **Application module boundary** | `orders` calls `pricing.api.PriceQuoteService`. | In `@ApplicationModuleTest(STANDALONE)` for `orders`, you usually mock the public API of `pricing`. |
| **I/O / side-effect boundary** | HTTP client to payment provider, SMTP sender, filesystem, broker adapter. | Mock/fake the port when testing business logic; test the real adapter with a fake server, Testcontainers, or an integration environment. |
| **Deployment/integration boundary** | Application calls another service over HTTP/Kafka. | Isolated tests use doubles, but contract/wire integration tests are needed at another testing layer. |

Do not judge solely by class count or package names:

- `orders.internal.OrderPricingPolicy` is a separate bean, but it holds the **pricing rules** of `orders`. When testing the `orders` module as a whole, this logic should run for real.
- `pricing.api.PriceQuoteService` is an API of **another module**. When testing `orders` in isolation, replacing it with a mock isolates `orders`'s responsibilities.
- `orders.internal.OrderRepository` is also a separate bean. If the goal is to prove an order is **actually written to the database** in a module test, mocking the repository destroys the value of that assertion.
- `orders.infrastructure.PaymentHttpClient` may live in the **same module** yet represent an I/O boundary. Mocking a port around the HTTP client in a module test can still be reasonable even though its package is not outside the module.

### 2.1. Short Decision Tree

~~~mermaid
flowchart TD
    A["Identify the behavior to protect"] --> B{"Does the dependency execute that exact behavior?"}
    B -->|"Yes"| C["Keep real implementation; assert state/outcome"]
    B -->|"No"| D{"Does it sit behind a module/I-O boundary?"}
    D -->|"Yes"| E["Mock/fake at the boundary, define contract"]
    D -->|"No"| F["Prefer keeping real; reconsider test scope"]
    E --> G["Write separate contract/integration tests for the replaced implementation"]
    C --> H["Architecture + behavior tests"]
    F --> H
    G --> H
~~~

Mocking at a boundary helps **control inputs or failures of a dependency**. Keeping implementation details real helps **ensure internal transformations** remain correct as code structure evolves.

## 3. Running Example: The orders Module Depends on Quotes from pricing

Suppose a Spring Boot application has root package `com.example.shop`. Under Spring Modulith's default module detection, `orders` and `pricing` are two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── pricing
│   ├── api
│   │   ├── PriceQuote.java
│   │   ├── PriceQuoteService.java
│   │   └── package-info.java
│   └── internal
│       ├── PriceQuoteServiceImpl.java
│       └── PriceTableRepository.java
└── orders
    ├── OrderService.java
    ├── package-info.java
    ├── events
    │   ├── OrderPlaced.java
    │   └── package-info.java
    └── internal
        ├── OrderPricingPolicy.java
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

Business flow:

1. `OrderService` asks `pricing` for the list price of a SKU.
2. Within the `orders` module, `OrderPricingPolicy` applies a **10% discount** for VIP customers and no discount for regular customers.
3. `orders` saves the order with the final total.
4. Once the data to persist is determined, `orders` publishes `OrderPlaced`.

~~~mermaid
flowchart LR
    T["orders module test"] --> S["orders.OrderService (REAL)"]
    S --> P["pricing.api.PriceQuoteService (MOCK)"]
    S --> C["orders.internal.OrderPricingPolicy (REAL)"]
    S --> R["orders.internal.OrderRepository (REAL)"]
    S --> E["ApplicationEventPublisher (REAL)"]
    R --> DB[("Test database")]
    E --> PE["PublishedEvents"]
~~~

**Boundary to replace in the module test:** `PriceQuoteService`.  
**Behavior to prove:** the discount calculation, persistence, and `OrderPlaced` are all real code belonging to `orders`.

### 3.1. Creating the Public API for the pricing Module

File `pricing/api/PriceQuote.java`:

~~~java
package com.example.shop.pricing.api;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceQuote(BigDecimal subtotal, String currency) {
    public PriceQuote {
        Objects.requireNonNull(subtotal);
        Objects.requireNonNull(currency);
    }
}
~~~

File `pricing/api/PriceQuoteService.java`:

~~~java
package com.example.shop.pricing.api;

import java.util.UUID;

public interface PriceQuoteService {
    PriceQuote quoteFor(UUID skuId);
}
~~~

File `pricing/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.pricing.api;
~~~

The `pricing` module can implement the API using services/repositories in `pricing.internal`. The `orders` module **only needs the contract** `PriceQuoteService` and `PriceQuote`, without accessing internal price tables.

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "pricing :: api"
)
package com.example.shop.orders;
~~~

The `allowedDependencies` rule makes clear that `orders` may know only the `pricing :: api` named interface. This is an **architectural** concern and cannot be solved with Mockito.

## 4. Implementation Details Containing Business Rules: Must Be Tested for Real

Inside `orders.internal`, create the pricing policy class:

~~~java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.math.RoundingMode;

@Component
public class OrderPricingPolicy {

    private static final BigDecimal VIP_FACTOR =
            new BigDecimal("0.90");

    public BigDecimal totalFor(
            BigDecimal subtotal, boolean vipCustomer) {

        if (subtotal.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be positive");
        }

        BigDecimal amount = vipCustomer
                ? subtotal.multiply(VIP_FACTOR)
                : subtotal;

        return amount.setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

`OrderPricingPolicy` is a standalone class and can be constructor-injected. In terms of responsibility, however, it **enforces the final pricing rule of the orders module**. If you mock the policy and stub it to return `90000.00`, a bug changing the factor from 10% to 20% in production **will never execute in that test**.

### 4.1. Pure Unit Test for the Policy — No Mockito Needed

~~~java
package com.example.shop.orders.internal;

import org.junit.jupiter.api.Test;
import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class OrderPricingPolicyTests {

    private final OrderPricingPolicy policy =
            new OrderPricingPolicy();

    @Test
    void appliesTenPercentDiscountToVip() {
        assertThat(policy.totalFor(
                    new BigDecimal("100000"), true))
                .isEqualByComparingTo("90000.00");
    }

    @Test
    void keepsFullPriceForNonVip() {
        assertThat(policy.totalFor(
                    new BigDecimal("100000"), false))
                .isEqualByComparingTo("100000.00");
    }

    @Test
    void rejectsNonPositiveSubtotal() {
        assertThatThrownBy(() -> policy.totalFor(
                    BigDecimal.ZERO, true))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

This is a unit test of a **business rule**, requiring no Spring context, database, or mocks. It has strong regression resistance because assertions tie to **monetary outcomes** rather than internal call counts.

### 4.2. Why Not Verify Computation Steps?

Compare:

~~~java
verify(policy).totalFor(new BigDecimal("100000"), true);
~~~

and:

~~~java
assertThat(savedOrder.getTotal())
        .isEqualByComparingTo("90000.00");
~~~

The first assertion only proves the service **called the method**. It does not prove the method returned the right amount or that the result was persisted. The second assertion checks the **behavior users care about**, and is far less coupled to future internal method renames, extractions, or merges.

Mockito `verify(...)` is useful when the call **itself is part of an external contract** (for instance, calling the public pricing API with the right SKU), not when you merely want to trace every internal implementation step.

## 5. Entity, Repository, and Event Belonging to the orders Module

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import java.math.BigDecimal;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private UUID skuId;
    private UUID customerId;

    @Column(precision = 19, scale = 2, nullable = false)
    private BigDecimal total;

    private String currency;

    protected OrderEntity() {}

    public OrderEntity(UUID id,
                       UUID skuId,
                       UUID customerId,
                       BigDecimal total,
                       String currency) {
        this.id = id;
        this.skuId = skuId;
        this.customerId = customerId;
        this.total = total;
        this.currency = currency;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

These types form a minimal model for this lesson. Production code needs additional constraints, validation, idempotency, order update policies, and migrations. `BigDecimal` with explicit scale is used intentionally to illustrate exact assertions for monetary business logic.

### 5.1. Orchestration Service: Querying Only the Public Pricing API

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderPricingPolicy;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.pricing.api.PriceQuoteService;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final PriceQuoteService quotes;
    private final OrderPricingPolicy pricingPolicy;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(PriceQuoteService quotes,
                        OrderPricingPolicy pricingPolicy,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.quotes = quotes;
        this.pricingPolicy = pricingPolicy;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId,
                      UUID skuId,
                      UUID customerId,
                      boolean vipCustomer) {

        var quote = quotes.quoteFor(skuId);
        var total = pricingPolicy.totalFor(
                quote.subtotal(), vipCustomer);

        orders.save(new OrderEntity(
                orderId, skuId, customerId, total, quote.currency()));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, total,
                quote.currency(), Instant.now()));
    }
}
~~~

`OrderService` has four collaborators, yet only `PriceQuoteService` is a **call across to the `pricing` module**. In a `STANDALONE` module test, replacing that public API with `@MockitoBean` is a controllable choice. The remaining dependencies belong to the behavior of `orders` that we want to verify via database and event assertions.

## 6. Proper Module Test: Mock the Boundary, Keep the Implementation Real

`@ApplicationModuleTest` initializes only the module containing the test when using `STANDALONE` (the default). Because `PriceQuoteService` is implemented in the `pricing` module, the real bean is usually not loaded. Use `@MockitoBean` in Spring Framework 6.2+ to create a mock bean in the test `ApplicationContext`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.pricing.api.PriceQuote;
import com.example.shop.pricing.api.PriceQuoteService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderModuleBehaviorTests {

    @Autowired OrderService service;           // Real bean.
    @Autowired OrderRepository repository;     // Real repository.

    // Module boundary: pricing API is replaced with a mock.
    @MockitoBean PriceQuoteService quotes;

    @Test
    void vipOrderUsesRealDiscountAndPersistsResult(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(quotes.quoteFor(skuId))
                .thenReturn(new PriceQuote(
                        new BigDecimal("100000"), "VND"));

        service.place(orderId, skuId, customerId, true);

        // Verify the call across the boundary.
        verify(quotes).quoteFor(skuId);

        // Internal business policy + JPA repository run for real.
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order ->
                        assertThat(order.getTotal())
                                .isEqualByComparingTo("90000.00"));

        // Real Spring publisher: verify the published event.
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event ->
                        assertThat(event.total())
                                .isEqualByComparingTo("90000.00"));
    }
}
~~~

**Value of this test:** if a developer accidentally changes `VIP_FACTOR` to `0.80`, or `OrderService` saves `subtotal` instead of `total`, the database and event assertions will fail. Mocking `PriceQuoteService` does not hide those bugs, because they belong to the **orders module behavior** running for real.

Execution requirements: the project needs Spring Boot, the Spring Modulith test starter, JPA, an appropriate datasource/transaction manager, and matching schema. Do not place an outer `@Transactional` on the test if you want the service to open and commit its own transaction. Do not place the test in a shared root package where `@ApplicationModuleTest` resolves the wrong module.

### 6.1. Testing Regular Customers, Invalid Inputs, and Boundary Failures

In the same test class, add:

~~~java
@Test
void regularOrderKeepsFullPrice(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID skuId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(quotes.quoteFor(skuId))
            .thenReturn(new PriceQuote(
                    new BigDecimal("100000"), "VND"));

    service.place(orderId, skuId, customerId, false);

    assertThat(repository.findById(orderId))
            .get()
            .satisfies(order ->
                    assertThat(order.getTotal())
                            .isEqualByComparingTo("100000.00"));
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
}

@Test
void invalidQuoteDoesNotCreateOrderOrEvent(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID skuId = UUID.randomUUID();

    when(quotes.quoteFor(skuId))
            .thenReturn(new PriceQuote(BigDecimal.ZERO, "VND"));

    assertThatThrownBy(() -> service.place(
                orderId, skuId, UUID.randomUUID(), true))
            .isInstanceOf(IllegalArgumentException.class);

    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}

@Test
void quoteProviderFailureDoesNotCreateOrder(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID skuId = UUID.randomUUID();

    when(quotes.quoteFor(skuId))
            .thenThrow(new IllegalStateException(
                    "Pricing temporarily unavailable"));

    assertThatThrownBy(() -> service.place(
                orderId, skuId, UUID.randomUUID(), false))
            .isInstanceOf(IllegalStateException.class);

    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

These snippets belong to the same `OrderModuleBehaviorTests` class and require adding the import:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

**Why is asserting empty `PublishedEvents` valid on these error paths?** In the `OrderService` example, the exception happens **before** the `publisher.publishEvent` call executes. If code publishes an event and then throws an exception/rolls back, `PublishedEvents` may still observe the published event; you must separately test `AFTER_COMMIT` and the database/registry.

### 6.2. Interaction Assertions Should Focus Only on the External Contract

~~~java
verify(quotes).quoteFor(skuId);
~~~

This call expresses the synchronous contract: `orders` must fetch the quote for the right SKU. However, `verify(...)` **does not replace** assertions on monetary amounts, database records, and events.

There is no need to verify each individual call:

~~~java
verify(pricingPolicy).totalFor(...);
verify(repository).save(...);
verify(publisher).publishEvent(...);
~~~

in a module test that uses real implementations, because such granular verifications break easily during refactoring and do not prove the final data is right. Use them only when **the interaction itself is what must be protected**, such as ensuring an external API is not called when an order is rejected.

## 7. A Deceptively Good Test: Mocking Implementation Details and Proving Your Own Stubs

Consider an anti-pattern test version:

~~~java
@ApplicationModuleTest
class FragileOrderTests {

    @Autowired OrderService service;

    @MockitoBean PriceQuoteService quotes;

    // Wrong target: orders' own business pricing policy is replaced.
    @MockitoBean OrderPricingPolicy policy;

    @Test
    void vipOrderHasDiscount() {
        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();

        when(quotes.quoteFor(skuId))
                .thenReturn(new PriceQuote(
                        new BigDecimal("100000"), "VND"));
        when(policy.totalFor(
                new BigDecimal("100000"), true))
                .thenReturn(new BigDecimal("90000.00"));

        service.place(orderId, skuId, UUID.randomUUID(), true);

        verify(policy).totalFor(new BigDecimal("100000"), true);
    }
}
~~~

This test can pass even if the real `OrderPricingPolicy` code has been changed to the wrong discount factor. It only confirms that `OrderService` **called the mock policy**, not that the real pricing policy is right or that data was saved.

### 7.1. Demonstrating an Escaped Mutation

Suppose the real implementation introduces a bug:

~~~java
private static final BigDecimal VIP_FACTOR =
        new BigDecimal("0.80"); // BUG: 20% discount instead of 10%.
~~~

| Test design | Is the bug caught? | Why? |
| --- | --- | --- |
| Stub `policy.totalFor(...)` to return `90000`, then only verify the method call. | **No**. | The real policy method never runs. |
| Run the real `OrderPricingPolicy`, assert DB total = `90000`. | **Yes**. | The amount is computed by the modified real code. |
| Pure unit test of the policy, asserting a 10% discount. | **Yes**. | Directly verifies the business invariant. |
| Mock `OrderRepository` and only verify `save(any())`. | Not necessarily. | Fails to protect schema/transactions and the final stored row value. |

**Mocking implementation details can inflate coverage while offering low protection.** Calling a mocked method still increases line coverage of the orchestration code, without exercising the collaborator's real logic.

### 7.2. Harmless Refactorings Also Break Brittle Tests

Suppose the team folds `OrderPricingPolicy` into another service or changes how the calculation is structured while still producing the **same total**. A test verifying `policy.totalFor(...)` will break even though user-facing behavior is intact. That is a sign the test is guarding **how it is done** rather than the **public outcome**.

Quick signs of overly detailed tests:

- Many `verify` calls for internal methods, with few outcome assertions.
- Splitting or merging methods forces rewriting a batch of tests.
- Stubs return the exact value the test later asserts, forming a "self-proving circle."
- Every dependency of a service is mocked, including domain rules and the publisher when the test claims to verify events.

## 8. Yet Repositories Do Not Always Have to Stay Real

Avoid the opposite extreme: "never mock a repository" is **false**.

### 8.1. Pure Unit Test of OrderService

If a test only checks that orchestration calls its ports without needing a Spring context or database, mocking the repository too can be reasonable:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrderPricingPolicy;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.pricing.api.PriceQuote;
import com.example.shop.pricing.api.PriceQuoteService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import java.math.BigDecimal;
import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTests {

    @Mock PriceQuoteService quotes;
    @Mock OrderRepository repository;
    @Mock ApplicationEventPublisher publisher;

    // Keep the policy real even when the unit test mocks the repository.
    private final OrderPricingPolicy policy =
            new OrderPricingPolicy();

    @Test
    void sendsExpectedWorkToPorts() {
        UUID skuId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        when(quotes.quoteFor(skuId))
                .thenReturn(new PriceQuote(
                        new BigDecimal("100000"), "VND"));

        OrderService service = new OrderService(
                quotes, policy, repository, publisher);

        service.place(orderId, skuId, UUID.randomUUID(), true);

        verify(quotes).quoteFor(skuId);
        verify(repository).save(any());
        verify(publisher).publishEvent(any(Object.class));
    }
}
~~~

This is a **Spring-less unit test**, so `@Transactional` is not applied via a Spring proxy; both `repository` and `publisher` are mocks. The test only reflects calls between objects and **does not prove DB commits or application event delivery**.

To inspect the `OrderEntity` passed to the repository in a unit test, you can use `ArgumentCaptor<OrderEntity>`. Still, module integration tests with a real repository and post-commit state queries remain essential when protecting JPA mappings and durable data.

### 8.2. Boundaries Are Relative to Test Scope

| Same dependency | Service unit test | Module integration test |
| --- | --- | --- |
| Cross-module `PriceQuoteService` | Mock to control inputs. | Mock at the public module boundary. |
| Internal `OrderPricingPolicy` | Usually keep real; policy can also be tested separately. | **Keep real** to protect the module's discount rules. |
| Internal `OrderRepository` | Can be mocked if persistence is not under test. | Keep real when testing JPA/transactions/data. |
| `ApplicationEventPublisher` | Can be mocked, verifying publish calls. | Keep real to use `PublishedEvents`/listeners. |
| HTTP adapter implemented inside `orders` | Mock the port around I/O. | Fake server/dedicated adapter test if real HTTP contracts are needed. |

"Mock boundaries or implementation details?" cannot therefore be answered purely by `package-name.startsWith(...)`; start from the **assertions and behavior that must be protected**.

## 9. @ApplicationModuleTest: Bootstrap Scope Determines Needed Mocks

Spring Modulith has three primary `BootstrapMode` options:

| Mode | Loaded context | Role of mocks |
| --- | --- | --- |
| `STANDALONE` (default) | Module containing the test. | `@MockitoBean` creates replacements for cross-module APIs excluded from scope. |
| `DIRECT_DEPENDENCIES` | Module containing the test and direct dependencies. | Can run real `pricing`; do not mock the API if wiring/contracts are the goal. |
| `ALL_DEPENDENCIES` | Module containing the test and the entire dependency tree. | Broader tests, higher side-effect risk and bootstrap cost. |

Example:

~~~java
@ApplicationModuleTest
class IsolatedOrderModuleTests {
    @MockitoBean PriceQuoteService quotes;
}

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealPricingTests {
    @Autowired PriceQuoteService quotes;
}
~~~

`@ApplicationModuleTest` by default **does not load `pricing`'s implementation**, so mocking completes `orders`'s context. However, if the test aims to check that `pricing` returns accurate results from the price table, mocking it defeats the test's purpose — load the real dependency instead.

### 9.1. Mocks Do Not Make an Illegal Dependency Valid

Suppose `OrderService` wrongly does:

~~~java
import com.example.shop.pricing.internal.PriceTableRepository;

@Service
class OrderService {
    private final PriceTableRepository prices;
}
~~~

`@MockitoBean PriceTableRepository prices` might let the context start, but it **does not erase the module boundary violation**. The right fix is to inject `pricing.api.PriceQuoteService`, let `pricing`'s implementation manage its own repository, and use `ApplicationModules.verify()` as an architecture gate.

## 10. @MockitoBean, @Mock, @MockitoSpyBean: Three Different Tools

### 10.1. @MockitoBean Replaces a Spring Bean in the Context

In Spring Framework 6.2+ (such as Spring Boot 3.4+):

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
PriceQuoteService quotes;
~~~

`@MockitoBean` defaults to the `REPLACE_OR_CREATE` strategy: if a matching bean exists, replace it with a mock; if absent, create a mock bean. This fits `@ApplicationModuleTest(STANDALONE)` especially well when the cross-module implementation **is not in the context**.

### 10.2. @Mock Does Not Automatically Create a Spring Bean

~~~java
import org.mockito.Mock;

@Mock
PriceQuoteService quotes;
~~~

`@Mock` belongs to Mockito; in unit tests with `MockitoExtension`, it creates a mock for classes instantiated manually via constructor or `@InjectMocks`. It **does not automatically register a bean in the `ApplicationContext`** started by `@ApplicationModuleTest`. If `OrderService`'s constructor is missing a bean, `@Mock` alone will not resolve it.

### 10.3. @MockitoSpyBean Requires a Real Bean

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

@MockitoSpyBean
OrderPricingPolicy pricingPolicy;
~~~

`@MockitoSpyBean` uses the `WRAP` strategy, requiring **an exact real bean** to wrap. It differs from a mock in that real methods are normally called when unstubbed. Spying on the policy in `STANDALONE` can work because the policy belongs to the `orders` module itself; however, using a spy to verify every internal call still risks coupling tests to implementation details.

Do not use `@MockitoSpyBean PriceQuoteService` in `STANDALONE` when the cross-module implementation is not loaded — **there is no target object to wrap**.

### 10.4. Do Not Apply Enforce Override Indiscriminately

~~~java
@MockitoBean(enforceOverride = true)
PriceQuoteService quotes;
~~~

Setting `enforceOverride = true` requires the bean to **already be present** before the mock replaces it. In `STANDALONE`, where there is no real `pricing` bean, this configuration typically fails the context. It is appropriate when a test intentionally requires an existing bean to be replaced, not when creating a stand-in collaborator excluded from scope.

### 10.5. Version and Legacy Annotation Notes

`@MockBean` and `@SpyBean` in Spring Boot test were deprecated starting in Spring Boot 3.4 in favor of Framework's `@MockitoBean`/`@MockitoSpyBean`. Projects on older Boot versions may not have the new annotations yet. Do not change imports mechanically before confirming dependencies.

### 10.6. Qualifiers and Multiple Beans

If multiple beans implement the same interface, selection by type alone can be ambiguous. Use an explicit bean name/qualifier:

~~~java
@MockitoBean(name = "retailPriceQuoteService")
PriceQuoteService retailQuotes;
~~~

The test must also ensure `OrderService`'s injection point selects the right bean. Mock field names sometimes participate in test context cache keys; keep qualifiers consistent to avoid creating unnecessary Spring contexts.

## 11. When Is a Spy Valuable, and When Does It Break Tests?

A spy is a tool for observing **a real bean**, usually when you must confirm a callback was actually invoked while keeping real side effects/logic. In a Spring context:

~~~java
@ApplicationModuleTest
class OrderPolicyObservationTests {

    @Autowired OrderService service;
    @MockitoBean PriceQuoteService quotes;
    @MockitoSpyBean OrderPricingPolicy policy;

    @Test
    void appliesPolicyAndPersistsRealTotal() {
        // Prepare quote, call service ...
        // Assert real database total.
        // Can verify(policy).totalFor(...) if this is a contract to observe.
    }
}
~~~

This is an **illustrative test skeleton**; it will not run as-is without fixtures, repositories, and imports. `@MockitoSpyBean` ensures the real policy is called, but a good test must still assert the total from the database or events.

### 11.1. Avoid when(spy.call()) If the Real Method Has Side Effects

A Mockito spy normally calls the real method inside:

~~~java
when(policy.totalFor(new BigDecimal("100000"), true))
        .thenReturn(new BigDecimal("90000.00"));
~~~

This stubbing style can invoke the real method **during setup**, causing exceptions or side effects if the method accesses a database/HTTP endpoint. When intentionally stubbing a spy without running the real method during stubbing, use:

~~~java
doReturn(new BigDecimal("90000.00"))
        .when(policy)
        .totalFor(new BigDecimal("100000"), true);
~~~

However, in a test **protecting the policy**, even `doReturn` can defeat the test because the real policy stops running that logic. Stub a spy only when the test is verifying **a different behavior**, and clearly document why intercepting the real method is safe.

### 11.2. Spring AOP Proxies Require Care

`@MockitoBean` replaces the bean with a bare mock, without preserving AOP advice from the original bean such as `@Transactional`, `@Cacheable`, or `@Retryable`. `@MockitoSpyBean` wraps the real bean and proxy advice may still operate; stubbing through a proxy requires caution. Do not treat the result of a mock replacing an `@Transactional` bean as proof of real transaction propagation.

**A spy is not inherently safer than a mock.** Spies can still execute HTTP calls and write to real databases. If your goal is to prevent external side effects in a module test, faking a port may be more appropriate.

## 12. Protecting Event Publication: Do Not Mock the Publisher When Observing Real Events

In the `OrderService.place(...)` example, `ApplicationEventPublisher` is a dependency, yet also the **real Spring event mechanism** the module test aims to verify.

In a unit test, you might write:

~~~java
@Mock ApplicationEventPublisher publisher;
verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

That only shows the publish method was called. With `@ApplicationModuleTest`, replacing the publisher with `@MockitoBean` usually prevents `PublishedEvents` from observing events through the real infrastructure.

Instead:

~~~java
@Test
void publishesExactlyOneEvent(PublishedEvents events) {
    // setup quote mock, unique orderId
    service.place(orderId, skuId, customerId, true);

    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
}
~~~

This snippet belongs to the module test class and requires fixtures/stubbing prior to the call. When a consumer in another module uses `@ApplicationModuleListener`, `PublishedEvents` **does not by itself prove the listener was invoked or completed**.

### 12.1. The Receiver Is Another Module: Usually No Mock Needed in the Producer Test

If `notifications` listens for `OrderPlaced`:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    emailSender.sendConfirmation(event.orderId());
}
~~~

The `orders` module does not inject `notifications.EmailListener` directly; it only publishes `OrderPlaced`. In `@ApplicationModuleTest(STANDALONE)` for `orders`, external listeners are typically not bootstrapped — **no mock listener is needed** just to start the producer.

When you want to verify the real listener, write tests in `notifications` or an integration test including the receiving module, real transaction commits, and async wait conditions. You may mock the `notifications` module's **external EmailSender port** when testing the handler in isolation, provided you also have contract/integration tests for the mail-sending adapter.

### 12.2. Rollbacks and PublishedEvents

If a transaction publishes an event and then rolls back **after the `publishEvent` call**, `PublishedEvents` may still see the publish call, while an `AFTER_COMMIT` listener will not execute. Mocking the publisher/`verify` cannot distinguish those states. Tests need:

- Assertions that source data was rolled back.
- Tests that `AFTER_COMMIT` listeners do not run on rollback and **do run on the commit path**.
- When durability is required, integration tests of the Event Publication Registry and real storage.

## 13. Mocking a Boundary Does Not Replace Contract Tests of the Mocked Module

Suppose `PriceQuoteService.quoteFor(skuId)` has the contract:

> For an active SKU, return a positive subtotal and valid currency. For a blocked SKU, throw `SkuUnavailableException`. Never return a quote for a different SKU.

In the `orders` module test, we stub manually:

~~~java
when(quotes.quoteFor(skuId))
        .thenReturn(new PriceQuote(
                new BigDecimal("100000"), "VND"));
~~~

This **does not prove** the real `pricing` implementation returns a valid quote. If the implementation returns the wrong currency, null, or queries the wrong product's price, the `orders` test still passes.

The suite needs three distinct verification layers:

1. **Consumer-facing module tests:** `orders` handles the results and errors allowed by the `PriceQuoteService` contract.
2. **Provider module tests:** `pricing` actually returns accurate results for real price table data, blocked SKUs, and currencies.
3. **Wiring/integration tests:** `orders` uses the real `pricing` implementation without mocking the API being verified.

### 13.1. Example Integration Test with Real Dependencies

~~~java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersPricingIntegrationTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;
    @Autowired PricingFixture pricingFixture;

    @Test
    void createsOrderUsingRealPriceQuote() {
        UUID skuId = pricingFixture.createSku(
                new BigDecimal("100000"), "VND");
        UUID orderId = UUID.randomUUID();

        service.place(
                orderId, skuId, UUID.randomUUID(), true);

        assertThat(orders.findById(orderId))
                .get()
                .satisfies(order ->
                        assertThat(order.getTotal())
                                .isEqualByComparingTo("90000.00"));
    }
}
~~~

`PricingFixture` is a **hypothetical fixture** that must be provided by appropriate test configuration; the snippet is not a drop-in runnable class for every project. The key point is that the test **does not declare `@MockitoBean PriceQuoteService`**, because it needs to verify the real API, implementation, and Spring injection.

### 13.2. Contract Tests Catch Overly Optimistic Stubs

When the quote provider can:

- return quotes in different currencies,
- throw an exception if a SKU is discontinued,
- return a zero quote due to bad data,
- return time-varying prices,
- experience transactions/locks and concurrency,

consumer module tests should cover those cases, yet provider tests remain necessary to confirm the real implementation complies with all documented outcomes. Do not let stubs build an "imaginary API" that differs from production.

## 14. Test Doubles: Mock, Stub, Fake, Spy, and Test Harness

| Type | Nature | Suitable use case |
| --- | --- | --- |
| **Stub** | Returns fixed or input-configured data. | Making `PriceQuoteService` return a specific quote. |
| **Mock** | Test double that can assert interactions. | Verifying `quoteFor(skuId)` was called with the exact SKU. |
| **Fake** | Simple working implementation, e.g., in-memory repository. | Fast business logic tests without a real database, **not for proving JPA**. |
| **Spy** | Wraps a real implementation, able to observe/stub certain calls. | Tracking real callbacks when needed, while managing side effects. |
| **Test harness** | Test infrastructure such as embedded broker/Testcontainers/WireMock. | Testing realistic HTTP/protocol/serialization/transaction behavior. |

Mockito provides APIs for mocks/stubs/spies; `@MockitoBean` integrates bean replacement into the Spring Test context.

**Do not pick a tool out of habit.** If you only need to return a fixed `PriceQuote`, a fake or stub may suffice. If you need to verify HTTP request serializers/headers, mocking a public Java interface will not test the wire layer; use a fake HTTP server or adapter integration test.

## 15. Signs of Over-Mocking and Excessive Coupling

A `CheckoutService` that must inject ten public APIs from ten other modules is not automatically wrong, yet it can signal that a module has accumulated too many responsibilities.

For example, a test having:

~~~java
@MockitoBean PriceQuoteService pricing;
@MockitoBean CustomerEligibility customers;
@MockitoBean LoyaltyService loyalty;
@MockitoBean EmailNotificationService email;
@MockitoBean ShippingScheduleService shipping;
@MockitoBean InvoiceIssuingService invoice;
~~~

The types other than `PriceQuoteService` here are **purely illustrative**. Instead of adding more mocks until the context turns green:

- Ask whether the service needs a **synchronous** result from an external module to make a business decision or merely wants to notify after commit.
- If only side effects like email or loyalty points are needed, consider publishing domain events and using `@ApplicationModuleListener`.
- If an API exposes too much data, consider publishing a narrower named interface.
- If a business policy is scattered across multiple modules and every step must be stubbed to test it, review aggregate and application-module boundaries.
- Maintain integration/contract tests with real modules so mocks do not mask mismatches.

Spring Modulith recommends reviewing excessive cross-module dependencies and seeing whether coupling can be reduced via domain events. **Many mocks are a signal to investigate, not an automatic error.**

## 16. Quality Gate: Architecture Must Be Verified Independently of Mockito

Even a flawless module test using `@MockitoBean` will not catch all `pricing.internal` imports or dependency cycles. You need an architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks rules such as no module-level cycles, no access to internal APIs of other modules, and compliance with `allowedDependencies` when declared. It does **not** prove the 10% business policy is right, that transactions commit, or that the quote provider returns accurate data.

### 16.1. Layering Tests by Goal

| Gate in CI | Real code executed | Appropriate mocks/fakes | What bugs does it catch? |
| --- | --- | --- | --- |
| **Unit policy test** | `OrderPricingPolicy`. | None needed. | Pricing formulas, rounding, validation. |
| **Unit orchestration test** | `OrderService`. | Quote service, repository, publisher by scope. | Branches and expected interactions. |
| **`orders` module test** | Real service, policy, JPA, event publisher. | Cross-module `PriceQuoteService`. | Final totals, DB state, `PublishedEvents`, module transaction. |
| **`pricing` provider module test** | Quote implementation + pricing repository. | External system APIs if any. | Prices/SKU state/currency per contract. |
| **Direct dependencies test** | Real `orders` + `pricing`. | Only non-target I/O boundaries. | Wiring, semantic mismatches, cross-module persistence. |
| **Architecture test** | Static dependency model. | No Mockito. | Illicit internal imports, cycles, allowed dependencies. |
| **Event listener test** | Receiver module listener, transaction. | External gateway by test scope. | AFTER_COMMIT, registry, idempotency, side effects. |
| **Broker/HTTP integration** | Real adapter and protocol. | Testcontainers/fake server. | Serialization, headers, routing, timeouts. |

Run unit/architecture/module tests frequently in CI. Integration tests backed by databases/brokers can run in a dedicated stage while still serving as quality gates for contract and persistence changes.

### 16.2. Do Not Pretend Mocked Tests Have Tested the Adapter

If the real `PriceQuoteService` makes HTTP calls:

~~~text
orders → pricing.api.PriceQuoteService
       → pricing.internal.HttpPricingClient
       → external Pricing API
~~~

Testing `orders` by mocking public `PriceQuoteService` is sound. However, you cannot conclude from it that the HTTP client sends the right `Authorization` header, parses currency units accurately, or retries 503s properly. Those properties require **`pricing` adapter contract/integration tests**.

## 17. Impact of Mocks on Transactions, Async Execution, and Test State

### 17.1. Mocks Do Not Preserve Transaction Advice of the Replaced Bean

When Spring Framework `@MockitoBean` replaces a bean, the new mock is not wrapped by the original bean's Spring AOP proxy. If the original bean had `@Transactional` or `@Retryable`, calls to the mock do not prove those mechanisms work. To verify transactions/retries on the real collaborator, run the real bean or write a dedicated integration test.

### 17.2. @Transactional on Tests Can Mask AFTER_COMMIT

If an `@ApplicationModuleTest` class is annotated with `@Transactional`, Spring Test typically opens an outer transaction and rolls it back after each test. `OrderService.place` may join that transaction, preventing `AFTER_COMMIT` listeners from running because the test never commits for real.

For tests asserting listeners:

- Do not blindly wrap the test in an outer `@Transactional`.
- Use `TransactionTemplate` or `TestTransaction` when explicitly controlling commit/rollback.
- Use `Scenario` or Awaitility to await async listeners conditionally.

A `verify(mock)` passing right after `service.place` does not prove a post-commit listener ran.

### 17.3. Resetting Mocks Does Not Reset the Database or Event Registry

`@MockitoBean` supports resets between test methods via Spring Test's mechanism; however:

- Database records in the test datasource may remain if not rolled back or cleaned by fixtures.
- The Event Publication Registry may still hold publications from earlier tests.
- Async callbacks may still be executing when the next test starts.
- Broker offsets/messages, fake HTTP server state, and static caches are not cleared by Mockito resets.

Use unique IDs, isolated fixtures, appropriate cleanup, async completion waits, and controlled test parallelism. Do not overuse manual `Mockito.reset`, which can erase needed stubbing.

### 17.4. Stub Important Data Accurately

At the `PriceQuoteService` boundary, stub:

~~~java
when(quotes.quoteFor(skuId))
        .thenReturn(new PriceQuote(
                new BigDecimal("100000"), "VND"));
~~~

Instead of:

~~~java
when(quotes.quoteFor(any()))
        .thenReturn(new PriceQuote(
                new BigDecimal("100000"), "VND"));
~~~

when passing the **right SKU** is part of the contract. Overly broad stubs allow bugs passing the wrong SKU to slip through. Combine with `verify(quotes).quoteFor(skuId)` when protecting that interaction.

## 18. Anti-Patterns and How to Fix Them

| Anti-pattern | Why is it dangerous? | How to improve |
| --- | --- | --- |
| Mocking `OrderPricingPolicy` while testing discounts. | Hides pricing policy bugs. | Run the real policy, assert final amounts. |
| Mocking the JPA repository in tests claiming to verify persistence. | Fails to catch broken schemas/transactions/queries. | Real repository and datasource in module/integration tests. |
| Mocking `ApplicationEventPublisher` and claiming `PublishedEvents` is accurate. | Skips the real event pipeline. | Keep the publisher real in module tests. |
| Mocking `pricing.internal` classes to fix context bootstrap failures. | Masks cross-module dependency violations. | Public API + `ApplicationModules.verify()`. |
| Using `@Mock` expecting Spring to inject it. | Mockito mocks are not Spring beans. | `@MockitoBean` for context integration. |
| Using `@MockitoSpyBean` when no real bean is present. | Spies need a real object to wrap. | `@MockitoBean` or bootstrap the real dependency. |
| `@MockitoBean(enforceOverride=true)` in `STANDALONE` when cross-module beans are excluded. | Forces a bean to exist, so context startup fails. | Use the default replace-or-create strategy. |
| Verifying every internal method without asserting outcomes. | Couples tests to implementation details. | Protect state/events and contract-facing interactions. |
| Stubbing the exact value the test asserts. | Proves only the test's own assumptions. | Let the real implementation compute the outcome. |
| Mocking the public API in **every** test with no real provider tests. | Loses contract/wiring verification. | Provider module and direct-dependency integration tests. |
| Increasing bootstrap scope everywhere "to stop missing beans." | Heavy tests, hard to isolate. | Choose scope by test goal, mock public boundaries intentionally. |

## 19. Classification Exercise: Boundary or Implementation Detail?

Suppose the `checkout` module has `CheckoutService` with the following collaborators:

- `cart.internal.CartTotalCalculator`: computes cart totals **inside the checkout module** (in this example, assume `cart.internal` belongs to the same configured application module).
- `payments.api.PaymentAuthorization`: public API of the `payments` module, returning approve/decline results.
- `checkout.internal.CheckoutRepository`: saves checkouts in the DB.
- `ApplicationEventPublisher`: publishes `CheckoutCompleted`.
- `checkout.infrastructure.FraudHttpClient`: calls an external fraud service over HTTP.
- `checkout.internal.OrderNumberFormatter`: formats display codes per business rules.

**Questions:**

1. When writing `@ApplicationModuleTest(STANDALONE)` for `checkout` to protect amount calculations and database persistence, which collaborator should be mocked?
2. Why shouldn't `CartTotalCalculator` and `CheckoutRepository` be mocked in that test?
3. Why might `FraudHttpClient` still need faking/mocking behind a port despite living in the same module?
4. If you only want a Spring-less unit test of `CheckoutService`, is mocking the repository always wrong?
5. If the real `PaymentAuthorization` changes semantics from `approved=true` to a new enum, will the existing mocked test automatically detect the mismatch?
6. If `PaymentAuthorization` were a type in `payments.internal`, would mocking it resolve the boundary violation?
7. When you need to verify `CheckoutCompleted` is actually published, should `ApplicationEventPublisher` be mocked?
8. What happens if you use `@MockitoSpyBean PaymentAuthorization` when a `STANDALONE` test does not load the `payments` module implementation?

**Reference Answers:**

1. Mock the **public API** `payments.api.PaymentAuthorization` when testing `checkout` in isolation. For HTTP fraud checks, abstract behind an explicit port and fake/mock at the I/O boundary if network isolation is needed.
2. They are logic/persistence **belonging to the module behavior** that must be proved. Mocking them masks calculation bugs and JPA/transaction errors.
3. I/O boundaries do not depend on package structure: real HTTP calls make tests flaky and fault injection hard; keep policies real while swapping the network adapter/port appropriately.
4. No. In a **unit test**, the repository sits at a small unit boundary and can be mocked; just do not infer database correctness from that test.
5. No. Stubs only encode test assumptions, so provider contract and wiring/integration tests are needed.
6. No. The illicit internal package access still exists; fix it with a public API or event, and run `ApplicationModules.verify()`.
7. Not in a module test using `PublishedEvents`; keep the publisher real to observe events.
8. The spy cannot wrap an absent bean and the test context fails; mock the public boundary or bootstrap the real dependency depending on the goal.

## 20. Checklist Before Adding a Mock

- [ ] Have a clear statement of the **behavior being protected** and expected observable outcomes.
- [ ] Identified the scope: unit, module integration, multi-module, adapter, or end-to-end.
- [ ] Classified each dependency as a **module boundary**, **I/O boundary**, or **implementation detail**.
- [ ] If mocking a cross-module API, it belongs to a public/named interface permitted by `allowedDependencies`.
- [ ] Never use mocks to legitimize imports into another module's internal packages.
- [ ] Business rules belonging to the module under test execute for real and are verified by outcomes.
- [ ] When proving persistence/transactions, repositories and datasources are not mocked.
- [ ] When proving event publication, `ApplicationEventPublisher` is not mocked.
- [ ] Include negative/error cases from the boundary, not only happy paths with ideal stubs.
- [ ] Stubs match exact inputs when parameters are part of the contract.
- [ ] Do not `verify` every internal call when state/outcomes are already meaningful.
- [ ] Use `@MockitoBean` for supported Spring contexts; `@Mock` for pure unit tests.
- [ ] Never use `@MockitoSpyBean` when no real bean exists in the context.
- [ ] Never set `enforceOverride=true` when you need to create a mock for a dependency excluded from `STANDALONE`.
- [ ] Have module tests for the provider of the mocked API and integration/wiring tests with the real implementation.
- [ ] Have an `ApplicationModules.verify()` quality gate independent of Mockito tests.
- [ ] Verify async execution, transactions, DB fixtures, and event publications with appropriate tools rather than inferring them from `verify(mock)`.
- [ ] CI covers unit/domain rules, module behavior, contracts/wiring, and architecture.

**Conclusion:** In Spring Modulith, **mocking a boundary** means replacing a collaborator outside the scope of the behavior under test — typically another module's public API or an I/O port — to focus on verifying the current module. **Mocking implementation details** means replacing the classes that actually enforce the behavior the test needs to protect; that easily produces false-green tests and refactoring fragility. Keep business rules, databases, and event infrastructure real at the right module test level, complement mocked boundaries with contract tests, and always run `ApplicationModules.verify()` so architectural boundaries are never obscured by Mockito.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and intentionally mocking efferent dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module APIs, dependency cycles, and `allowedDependencies`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners, publication registry, and transaction behavior.
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): replace-or-create, enforce override, wrap, AOP, and qualifiers.

> Note: Examples are written for Spring Framework 6.2+ and Spring Modulith with `@ApplicationModuleTest`; projects on older Spring Boot versions may need the corresponding `@MockBean` annotation. This material was authored at STEP_4 and has not yet undergone Gradle execution or specialist Content QA per the authoring workflow.
