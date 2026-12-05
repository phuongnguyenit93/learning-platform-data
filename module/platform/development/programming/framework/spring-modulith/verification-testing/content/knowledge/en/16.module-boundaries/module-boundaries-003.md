# Mocking Collaborators Outside the Module

In a modular monolith built with Spring Boot and Spring Modulith, the `orders` module may need to call the `catalog` module's API to verify that a product exists before accepting an order. When testing `orders` in isolation, we do not necessarily want to boot all of `catalog`, its database, or its adapters. Instead, **mocking collaborators outside the module** provides a controlled input so the test stays focused on `orders`'s business decisions.

However, a mock never makes an invalid dependency valid. If `orders` is not supposed to use `catalog.internal.ProductRepository`, declaring a mock for that repository may let the behavioral test pass while **still violating architectural boundaries**. Therefore we must combine two layers of evidence: `ApplicationModules.verify()` verifies **dependency permissions**, while `@ApplicationModuleTest` with mocks verifies **the behavior of the module under test**.

This lesson belongs to the **Module boundaries** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. The learning goals are to verify boundaries with `ApplicationModules` and dependency rules; practice `@ApplicationModuleTest`, event testing, database and integration testing; and finally place key checks into a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what a **collaborator outside the module** is and why isolated tests replace certain collaborators with mocks.
2. Distinguish **mock beans in Spring TestContext** from **mock objects in plain Mockito unit tests**.
3. Use `@ApplicationModuleTest` in `STANDALONE` mode with `@MockitoBean` or a replacement mechanism compatible with your Spring Boot version.
4. Identify which types are **allowed to be mocked** while respecting public APIs, named interfaces, and `allowedDependencies`.
5. Use Mockito to stub valid outcomes, rejections, and exceptions while asserting outputs, events, and key interactions.
6. Compare mock-based tests against `DIRECT_DEPENDENCIES`, test fakes, database integration tests, and system tests.
7. Spot "false green" tests caused by over-mocking, mocking the wrong bean, unrealistic stubbing, or order dependence across tests.
8. Organize architecture tests and module tests as independent evidence in CI.

## 2. First: What Is a Collaborator?

A **collaborator** is an object or bean that a use case needs in order to carry out its responsibility. For example:

- `orders.PlaceOrder` calls `catalog.ProductLookup` to verify a product ID.
- `orders.PlaceOrder` uses `ApplicationEventPublisher` to emit an `OrderSubmitted` event.
- `shipping.ShippingListener` calls an internal repository to record a shipment request.

Among these, `catalog.ProductLookup` is a collaborator **belonging to another application module**. `ApplicationEventPublisher` is a Spring Framework infrastructure API, not one of our business application modules. A repository inside `shipping.internal` is an **internal collaborator of shipping itself**.

These three categories often require different testing strategies:

| Collaborator Type | Example | Typically Suitable Test Strategy |
|---|---|---|
| Public API of another module | `catalog.ProductLookup` called by `orders` | Mock bean in `orders` STANDALONE or load `catalog` via `DIRECT_DEPENDENCIES` |
| Internal bean of module under test | `orders.internal.OrderPolicy` | Prefer testing with the real bean when it fits the module test goal |
| Spring API / infrastructure | `ApplicationEventPublisher` | Keep real so `PublishedEvents` can observe events |
| Adapter to external service | `PaymentGateway`, HTTP client, broker adapter | Mock/fake at the right abstraction for module tests; use integration/contract tests for real adapters |
| Database/repository of module under test | `orders.internal.OrderRepository` | Use an appropriate test database, or replace with a test double if testing pure logic |

**"Outside the module" does not mean "outside the JVM."** An external-module collaborator may be a bean in the same `ApplicationContext` when the app runs in production, or an HTTP client calling a remote service. Know which boundary the test is isolating.

## 3. Two Different Questions: Allowed to Depend vs. Bean Loaded

Suppose module A needs module B's API:

1. **Architectural question:** Is A's code allowed to reference B's type?
2. **Testing question:** When bootstrapping `@ApplicationModuleTest` for A, is an implementation bean of B present?

Both questions must be answered independently.

- `ApplicationModules.verify()` checks architectural rules supported by Spring Modulith, including public/internal API boundaries, dependency policies, and module cycles.
- `@ApplicationModuleTest` controls **which application modules are loaded into Spring TestContext**. The default `STANDALONE` focuses on the module under test.
- `@MockitoBean` can supply a Spring mock bean for a collaborator type lacking an implementation bean in the active context.
- Making A's test pass by mocking B **cannot** legitimize an otherwise forbidden A → B dependency.

```mermaid
flowchart TB
    Source["Production code: orders"] -->|"type dependency"| Contract["catalog.ProductLookup"]
    Contract --> Rule["ApplicationModules.verify():<br/>Are API and policy valid?"]
    Test["Orders module test: STANDALONE"] --> Mock["Mockito mock of ProductLookup"]
    Mock --> UseCase["PlaceOrder is injected<br/>and executed"]
    Rule --> Verdict["Architectural evidence"]
    UseCase --> Behavior["Behavioral evidence"]
```

Teams need to keep **both architectural evidence and behavioral evidence**, since each protects against a different class of risk.

## 4. Example Application: orders Calls catalog API

Let us use a simple Spring Boot layout:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── JpaProductLookup.java
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
└── shipping
    ├── package-info.java
    └── internal
        └── OnOrderSubmitted.java
```

To avoid requiring a database for every example, `JpaProductLookup` in the tree merely represents a **hypothetical production adapter**, omitted from the runnable code snippets below.

Design rules:

- `catalog` owns determining whether a product exists.
- `orders` uses only the **public API** `catalog.ProductLookup`, never catalog's internal repository.
- `orders` publishes an `OrderSubmitted` event when the request is valid and the product exists.
- `shipping` may receive `OrderSubmitted` via named interface `orders::events`, yet the consumer is outside the scope of the producer module test.
- The example does not persist orders or manage transactions; the event only represents **an accepted request**.

### 4.1. Dependency Graph and Runtime Flow

```mermaid
flowchart LR
    Orders["orders"] -->|"calls interface"| Catalog["catalog public API"]
    Shipping["shipping"] -->|"references event type"| Events["orders::events"]
```

This is the **type dependency** direction. When `orders` publishes an event, runtime data can reach `shipping` if its listener is loaded in the context. However, `orders` does not need to reference `shipping`'s implementation.

Precisely because `orders` does not depend on `shipping`, **testing the publisher in STANDALONE does not need to load shipping**. To prove shipping handles the event properly, write a separate consumer test or integration test.

## 5. Step One: Declare a Valid Public API for Module catalog

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

Because the interface sits in the root package of application module `catalog`, under the default model it belongs to the base public API.

In a real application, a class `catalog.internal.JpaProductLookup` might implement this interface using a JPA repository. `orders` does not need to know how catalog queries data—only the `exists(productId)` contract.

### 5.1. Dependency Permission in orders

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

The rule `allowedDependencies = "catalog"` permits `orders` to depend on application module `catalog`. It does **not** turn `catalog.internal` into public API.

If `orders` had a field of type `catalog.internal.JpaProductLookup` or `catalog.internal.ProductRepository`, mocking that internal type in a test would not fix the architectural error. Production code must be updated to use a proper public API.

### 5.2. Event Contract Owned by orders

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

`@NamedInterface("events")` enables another module like shipping to consume the event contract if permitted. `orders` uses **its own** event, so instantiating `OrderSubmitted` introduces no new cross-module dependency.

## 6. Step Two: A Use Case That Truly Needs an External-Module Collaborator

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    public PlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

Here `PlaceOrder` has two collaborators:

- `ProductLookup`: a **public API outside the orders module**. We must decide whether to mock it or use a real bean from catalog.
- `ApplicationEventPublisher`: a Spring component. For module tests verifying events, keeping real publishing and observing with `PublishedEvents` is usually better than mocking the publisher.

Our desired tests focus on three rules of `orders`:

1. With a valid `productId`, `quantity > 0`, and catalog returning "product exists," generate a request ID and publish `OrderSubmitted` with matching data.
2. When catalog says "product does not exist," reject and **do not publish an event**.
3. When input is invalid, reject **before calling catalog**, and publish no event.

To test these decisions alone, we do not need to instantiate `JpaProductLookup` or catalog's database.

## 7. Step Three: Mock ProductLookup in @ApplicationModuleTest STANDALONE

### 7.1. When Is @MockitoBean Suitable?

In Spring Framework versions supporting `@MockitoBean` (such as Spring Framework 6.2 and later), this annotation instructs Spring TestContext to **replace or supply a mock bean** by type/name so other beans can inject it.

Test example in package `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired PlaceOrder orders;

    // Provides a Spring mock bean for the catalog module's API.
    @MockitoBean ProductLookup products;

    @Test
    void acceptsExistingProductAndPublishesEvent(
            PublishedEvents events) {

        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });

        verify(products).exists(productId);
    }

    @Test
    void rejectsMissingProductWithoutEvent(
            PublishedEvents events) {

        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(false);

        org.assertj.core.api.Assertions.assertThatThrownBy(
            () -> orders.place(productId, 2)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        verify(products).exists(productId);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingCatalog(
            PublishedEvents events) {

        org.assertj.core.api.Assertions.assertThatThrownBy(
            () -> orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        verifyNoInteractions(products);
    }
}
```

`@ApplicationModuleTest` here uses the default `STANDALONE` mode. The catalog module does not need to be bootstrapped as an application module in the test context; `@MockitoBean ProductLookup` provides the Spring bean dependency required by `PlaceOrder`.

**Version note:** importing `org.springframework.test.context.bean.override.mockito.MockitoBean` requires a Spring Framework version that provides this API. In some older Spring Boot 3.x projects, the common annotation was `org.springframework.boot.test.mock.mockito.MockBean`. When upgrading to newer versions, check which mock-bean mechanism is supported and its migration path; **do not mix both annotations** by copying from guides targeting two different Spring generations.

### 7.2. Why Doesn't the Test Use Plain @Mock?

Mockito's `@Mock` annotation in unit tests creates a **mock object** managed by Mockito. Placing a `@Mock ProductLookup products` field in a Spring module test does **not automatically register it as a Spring bean** for `PlaceOrder` to inject.

`@MockitoBean` integrates with Spring TestContext's bean creation/override lifecycle, making it right when tests actually bootstrap Spring. Conversely, in plain Java unit tests with no Spring context, `@Mock` with the Mockito extension or `Mockito.mock(...)` is sufficient.

### 7.3. Why Not Mock ApplicationEventPublisher in This Test?

If you replace `ApplicationEventPublisher` with a Mockito mock and merely call `verify(publisher).publishEvent(...)`, you test **a call to a mock** instead of Spring's real publishing mechanism.

Here the goal of `@ApplicationModuleTest` is to verify events published in Spring TestContext, so we use `PublishedEvents` to observe them. Mocking `ProductLookup` while **keeping the real publisher** makes the test boundary clearer:

- Outside: catalog's decision is simulated in a controlled way.
- Inside: orders's use case and Spring event publishing run for real within the test scope.
- Output: assertions cover payload, event count, and rejection paths.

### 7.4. What Has Been Verified?

| Property | Does the Test Prove It? | Why |
|---|---|---|
| Invalid inputs are rejected | Yes | Exception and no-publish assertions |
| Orders queries catalog only when needed | Yes for tested cases | `verifyNoInteractions` and `verify` |
| Exactly one event with right payload | Yes | `PublishedEvents` + `singleElement()` |
| Catalog queries the database properly | **No** | `ProductLookup` is mocked |
| Shipping handles the event successfully | **No** | Consumer is outside STANDALONE scope |
| Order transaction commits | **No** | Demo code has no persistence/transaction |
| Dependency `orders → catalog` is valid | **Not by this test** | Requires independent `ApplicationModules.verify()` |

A passing test **has no broader scope than its actual assertions**.

## 8. Option for Spring Boot Projects Using @MockBean

For projects on a Spring Boot version before Spring Framework's `@MockitoBean`, you may encounter:

```java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTests {

    @MockBean ProductLookup products;

    // @Autowired PlaceOrder orders;
    // Tests use Mockito.when(...) similarly to the previous example.
}
```

This is solely an **annotation alternative across library generations**, not a requirement to declare `@MockBean` and `@MockitoBean` together. `@MockBean` was marked deprecated in newer Spring Boot 3.x releases in favor of `@MockitoBean`. Pick the annotation based on your project's **actual Spring Boot/Spring Framework version**.

Do not edit your build just because an import from an example does not exist. First check your active dependency version, then choose the API supported by that version.

## 9. Mockito Stubbing: Setting Minimal, Meaningful Responses

A mock for an external-module collaborator is useful when you want to control **the responses that drive the use case's decisions**.

Example with `ProductLookup.exists(...)`:

| Scenario | Mock Stub | Expectation from orders |
|---|---|---|
| Product exists | `when(products.exists(id)).thenReturn(true)` | Publish event once |
| Product does not exist | `when(products.exists(id)).thenReturn(false)` | Reject, publish nothing |
| Invalid quantity input | No stub needed | Reject before calling catalog |
| Catalog fails unexpectedly | `when(products.exists(id)).thenThrow(...)` | Error reaction per application contract |

To test dependency failures, define a clear **error-handling contract**. For example, assuming `PlaceOrder` currently does not catch catalog exceptions, an exception from the mock propagates to the caller:

```java
@Test
void propagatesCatalogFailure(PublishedEvents events) {
    UUID productId = UUID.randomUUID();

    when(products.exists(productId))
        .thenThrow(new IllegalStateException("Catalog unavailable"));

    assertThatThrownBy(
        () -> orders.place(productId, 1)
    ).isInstanceOf(IllegalStateException.class)
     .hasMessage("Catalog unavailable");

    assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
}
```

This is a **test fragment** meant to sit inside a class that already imports `when`, `assertThatThrownBy`, `products`, and `orders`; the code demonstrates one current behavior, not a claim that propagating `IllegalStateException` is always a good production HTTP API contract. A real application may need error classification, timeouts, retries, or distinct business errors.

### 9.1. Do Not Over-Stub Unrelated Behavior

Mocks should return only the data needed by the use case. If a test configures dozens of chained calls across catalog, payment, and shipping, you may be testing an overly broad integration flow entirely out of mocks.

In that case, split into:

- Unit/module tests for decisions inside orders.
- Collaboration tests with real beans from direct modules.
- Integration/system tests for cross-module coordination with infrastructure.

### 9.2. Prefer Outcome Assertions Over Mere Call Counting

`verify(products).exists(productId)` verifies a meaningful interaction, yet a test using only `verify(...)` can miss orders publishing an event with the wrong payload or returning the wrong value.

Priority order when testing:

1. **Public outcomes:** return values, exceptions, events, or state.
2. **Critical interactions:** was the collaborator called with the right inputs?
3. **Exact invocation counts:** only when call count is part of the contract or affects cost/side effects.

Avoid coupling tests to unnecessary internal details, or valid refactorings will break tests even though business behavior has not changed.

## 10. How Mockito Mocks and Spring Mock Beans Differ

| Approach | Has Spring Context? | What Is It For? | Limits |
|---|---|---|---|
| `Mockito.mock(ProductLookup.class)` | Not required | Creating a plain Java mock object | Does not auto-register a Spring bean |
| `@Mock` with `MockitoExtension` | No | JUnit unit tests for a class | Does not verify wiring or real Spring events |
| `@InjectMocks` with `@Mock` | No | Instantiating class under test via Mockito | Mockito injection rules, not Spring wiring |
| `@MockitoBean` | Yes, Spring TestContext | Replacing/providing a mock bean for injection | Requires supporting Spring version |
| `@MockBean` | Yes, Spring Boot TestContext | Common mock bean mechanism in Boot 3.x era | May be deprecated/absent in other versions |
| `@TestConfiguration` + fake bean | Yes | Building a deterministic fake adapter | Requires managing state and bean ambiguity |
| `DIRECT_DEPENDENCIES` | Yes, loads real modules | Testing collaboration across valid modules | Pulls in B's configuration and dependencies |

**Quick rule of thumb:** if you only need to verify quantity rules and event publishing given a simulated catalog response, `@ApplicationModuleTest(STANDALONE)` + `@MockitoBean` is a solid fit. If you want to verify Spring creates the real `JpaProductLookup` or that its SQL lookup works, this mock is **the wrong tool for that goal**.

## 11. Comparison with Plain Mockito Unit Tests

The same `PlaceOrder` use case can be tested without a Spring context:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

@ExtendWith(MockitoExtension.class)
class PlaceOrderUnitTests {

    @Mock ProductLookup products;
    @Mock ApplicationEventPublisher publisher;
    @InjectMocks PlaceOrder orders;

    @Captor ArgumentCaptor<OrderSubmitted> eventCaptor;

    @Test
    void sendsEventWhenCatalogSaysProductExists() {
        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        verify(publisher).publishEvent(eventCaptor.capture());

        OrderSubmitted event = eventCaptor.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.productId()).isEqualTo(productId);
        assertThat(event.quantity()).isEqualTo(2);
    }
}
```

In this test, `publisher` is also mocked; `ArgumentCaptor` captures the event passed to `publishEvent(...)`. It checks that the producer called the publisher with the right object, yet **does not test Spring event dispatch**.

Comparison:

- **Unit test:** fast, easy to cover many logic cases; does not prove Spring bean wiring.
- **Module test:** creates a Spring TestContext scoped to the module; can mock an external collaborator while still running Spring beans and event mechanisms.
- **Integration test:** uses real beans, databases, or external systems as needed; proves broader coordination.

All three have a place. There is no need to turn every simple logic check into a `@SpringBootTest` just to feel "production-like."

## 12. When Should You Use a Test Fake Instead of a Mockito Mock?

A **fake** is a simple implementation with predictable behavior, often ideal when multiple test cases need a stateful, easy-to-understand collaborator.

Example implementation for `ProductLookup`:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.ProductLookup;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class FakeProductLookup implements ProductLookup {

    private final Set<UUID> knownProducts =
        ConcurrentHashMap.newKeySet();

    void add(UUID productId) {
        knownProducts.add(productId);
    }

    @Override
    public boolean exists(UUID productId) {
        return knownProducts.contains(productId);
    }
}
```

This fake keeps test data controlled and readable: `add(id)` simulates catalog knowing about a product. In a **plain Java unit test**, you can pass the fake directly to `PlaceOrder`'s constructor without Spring.

To use a fake in `@ApplicationModuleTest`, register it in the Spring context via test configuration such as `@TestConfiguration` and `@Bean`. Do not register both a fake and `@MockitoBean` for the same dependency without clear reason, as one may override or shadow the other.

Illustrative configuration pattern:

```java
import com.acme.shop.catalog.ProductLookup;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class CatalogFakeConfiguration {

    @Bean
    ProductLookup productLookup() {
        return new FakeProductLookup();
    }
}
```

To use this configuration, import it into the test with a suitable Spring Test mechanism such as `@Import(CatalogFakeConfiguration.class)`. This is an **alternative to mock beans**; ensure the context does not contain multiple `ProductLookup` beans causing ambiguity.

### 12.1. When to Use a Mock vs. a Fake?

| Purpose | Prefer |
|---|---|
| One case needs catalog to return a specific true/false | Mockito mock |
| Need to simulate a collaborator throwing an exact exception | Mockito mock |
| Multiple cases share a stateful set of test products | Fake |
| Need to verify real wiring between orders and catalog | Real bean, `DIRECT_DEPENDENCIES` |
| Need to verify catalog's database | Catalog integration test with real DB |
| Need to verify catalog's HTTP client to external service | Dedicated adapter contract/integration test |

Fakes also need a reset strategy between tests. A singleton fake holding state from an earlier test can make the suite order-dependent.

## 13. When to Drop Mocks and Use DIRECT_DEPENDENCIES?

Suppose you want to verify that `orders` invokes a **real bean** from module `catalog`, not just a mock. Then `@ApplicationModuleTest` can load both the module under test and its direct dependency modules:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersCatalogCollaborationTests {
    // Can @Autowired PlaceOrder and real catalog beans.
    // Supply appropriate data/infrastructure and assert results.
}
```

Core modes:

| Mode | Module Scope in Test | Suitable When |
|---|---|---|
| `STANDALONE` (default) | Module under test | Isolating use cases, mocking external-module collaborators |
| `DIRECT_DEPENDENCIES` | Module under test and direct dependency modules | Testing collaboration with real beans |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | Needing a multi-tier valid module chain |

In `orders → catalog`, `DIRECT_DEPENDENCIES` can bring catalog into the context. However, if catalog's real bean requires a JPA `DataSource`, schema, and migrations, the test must provide those resources. **Widening the bootstrap mode does not provision infrastructure automatically.**

`ALL_DEPENDENCIES` does not mean "every module in the application." It follows the **dependency graph of the module under test**. Do not switch every test to the widest mode just to avoid writing test doubles; that makes failures harder to isolate and increases runtime.

### 13.1. Decide Based on the Test Question

- "What will orders do **if** catalog says the product exists?" → Mock collaborator.
- "Does orders wire cleanly to **the real catalog bean**?" → `DIRECT_DEPENDENCIES`.
- "Does catalog's repository query products accurately?" → Catalog database integration test.
- "Does the flow from HTTP order creation through shipping completion work?" → System/integration test with required modules.

Do not expect a single test to answer every question simultaneously.

## 14. Never Use Mocks to Mask Forbidden Dependencies

A common pitfall:

```java
// INVALID example regarding module boundaries.
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.ProductRepository;

class BadOrderService {

    private final ProductRepository repository;

    BadOrderService(ProductRepository repository) {
        this.repository = repository;
    }
}
```

If `ProductRepository` is Java `public` yet sits inside `catalog.internal`, the code may compile. A test using `@MockitoBean ProductRepository` can also supply a mock so Spring instantiates `BadOrderService`.

Yet that **does not prove the dependency is valid**. It only proves the test context can build the bean using a mock.

The right check is:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesStayValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks structural rules according to the Spring Modulith model, including internal API access restrictions, allowed dependency lists, and module cycles. With the violating example, the architecture test must fail once modules/types are properly detected.

**Fix:** change the production dependency to the public API `catalog.ProductLookup` with the proper semantics, then mock that interface in module tests; never simply add `@MockitoBean` to silence a missing bean.

### 14.1. Mocks Cannot Fix Dependency Cycles

If `orders` depends on `catalog` and `catalog` in turn holds a type reference to `orders`, an `orders → catalog → orders` cycle can form. Mocking catalog's bean inside an orders test **does not make the production edge disappear**.

```mermaid
flowchart LR
    Orders["orders"] --> Catalog["catalog"]
    Catalog --> Orders
```

You must fix coordination direction, module responsibilities, or contract placement. Neither mock count nor bootstrap mode fixes graph structure issues.

## 15. Common Mistakes with @MockitoBean

### 15.1. Mocking the Wrong Type or Bean Name

If the constructor expects `ProductLookup` yet the test declares a mock for a wrong or unused implementation, Spring may still report missing beans, ambiguous beans, or wire an unintended implementation.

Guidelines:

- Prefer mocking **the exact abstraction injected** in the constructor.
- If multiple beans share a type, match `@Qualifier` or bean name to production config.
- Never mock an internal implementation just to bypass public API requirements.
- Check Spring TestContext logs to confirm the mock bean is actually being used.

### 15.2. Forgetting to Stub and Misreading Default Values

Mockito returns default values for unstubbed methods, such as `false` for `boolean`. Thus an unstubbed `ProductLookup.exists(id)` can trigger the rejection branch while the tester assumes catalog "was mocked so the product exists."

For readable tests, stub **explicitly for contract-relevant inputs**. A test hitting a rejection branch due to an accidental default value can be a false signal rather than intentional evidence.

### 15.3. Over-Mocking Internal Module Collaborators

If every internal bean of `orders` is mocked, an `@ApplicationModuleTest` may end up checking a few mock-to-mock calls rather than a real use case. At that point the biggest value of a module test—verifying Spring wiring and intra-module collaboration—is lost.

Mock primarily at the **outbound module boundary**; let beans belonging to the module under test run for real when verifying their collaborative behavior.

### 15.4. Confusing Mock Resets with Database State

Mock beans are typically managed/reset between tests by Spring Test according to configuration, yet that does not mean databases or singleton fakes reset automatically.

If tests share fixtures, event listeners, or global state, establish a clear data-isolation strategy. Never rely on test execution order, and do not equate `Mockito.reset(...)` with transaction rollback.

### 15.5. Mocking an API That Actually Needs Real Testing

Mocking `ProductLookup` is right for testing orders's decisions, yet pointless if your goal is to prove:

- catalog's JPA adapter maps tables correctly;
- constraints reject invalid data;
- client HTTP timeouts are handled;
- catalog's real beans initialize cleanly;
- transactions commit and roll back properly.

Each property belongs in the appropriate test layer.

### 15.6. Beware Context Caching and Parallel Test Execution

Spring TestContext caches contexts to reduce bootstrap time. When multiple tests mutate singleton state or declare differing mock configurations, behavior can become unpredictable without fixture isolation.

Give each test isolated data, avoid storing business results in shared static fields, and avoid relying on test execution order. Use `@DirtiesContext` only when refreshing the context is genuinely required, as it increases cost and can mask poor test design.

## 16. Mocking Collaborators and Event Testing: Published Is Not Handled

The `OrdersModuleTests` example in Section 7 verifies that `OrderSubmitted` **was published**. It cannot prove shipping received it, because shipping lies outside the scope of `orders` in `STANDALONE`.

```mermaid
flowchart LR
    Producer["orders: publish event"] --> Bus["Spring event mechanism"]
    Bus --> Consumer["shipping: handle"]
    Consumer --> DB["State is committed"]
```

Three groups of evidence are needed:

1. **Producer test:** published event has the expected type, count, and payload.
2. **Consumer test:** upon receiving a matching event, shipping produces the right business outcome.
3. **Database/transaction integration test:** state is durably stored, and errors/duplicates follow the contract.

### 16.1. Consumers Can Be Tested Independently

Suppose shipping has a listener:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ShipmentRecorder recorder;

    OnOrderSubmitted(ShipmentRecorder recorder) {
        this.recorder = recorder;
    }

    @EventListener
    void on(OrderSubmitted event) {
        recorder.record(event.orderId(), event.productId());
    }
}
```

`ShipmentRecorder` here is a **hypothetical internal collaborator** whose implementation is omitted from the lesson. A shipping test can directly publish `OrderSubmitted` and observe shipping's API or state. There is no need to run producer `PlaceOrder` to verify the receiving contract.

### 16.2. Asynchronous or After-Commit Listeners

If the consumer uses `@ApplicationModuleListener` or `@TransactionalEventListener` in a transactional model, execution timing differs from a standard synchronous `@EventListener`.

A test needs:

- A producer transaction matching `AFTER_COMMIT` semantics when using after-commit listeners.
- Consumer beans loaded in the necessary test scope.
- Waiting for **an observable event or state**, rather than assuming publishing completes consumer execution.
- Post-commit data assertions if the business contract requires persistence.

Spring Modulith Test's `Scenario` can support conditional trigger-and-wait tests. Never use `Thread.sleep(...)` with guessed durations when events may process slowly on CI.

### 16.3. Mocks Do Not Replace Data Testing

If shipping writes shipments to PostgreSQL, testing with a mocked repository only proves the code called that interface. It **does not** verify constraints, rollbacks, or idempotency.

Testcontainers can provide an appropriate database engine for integration tests. Depending on requirements, test duplicate events, unique constraints, and concurrent updates to protect durable state.

## 17. Risk-Based Test Selection Matrix

| Risk / Contract | Preferred Test | Mock Collaborator Outside Module? |
|---|---|---|
| Orders uses catalog's internal package | `ApplicationModules.verify()` | **Cannot be solved with mocks** |
| Orders may only depend on catalog | Architecture test + `allowedDependencies` | Mocks do not alter policy |
| Invalid quantity must be rejected | Unit or orders module test | May mock catalog or avoid calling it |
| Catalog returns "not found" | Orders module test | **Yes**, stub `false` |
| Orders publishes `OrderSubmitted` with right payload | `@ApplicationModuleTest` + `PublishedEvents` | **Yes**, stub catalog API |
| Orders connects to real catalog implementation | `DIRECT_DEPENDENCIES` | Usually **no**, use real bean |
| Catalog reads the database properly | Catalog DB integration test | **No**, requires real DB/adapter |
| Shipping handles the event | Shipping module test | May mock collaborators **outside shipping** if needed |
| Shipping saves shipment after commit | DB/transaction integration test | Do not mock the persistence being verified |
| Cross-module HTTP ordering flow | System/API test | Mock selectively by scope, keeping essential real components |

A single requirement may need **multiple layers of evidence**. Mock-based tests are not inferior when the true goal is isolating a decision; the problem is interpreting results beyond their scope.

## 18. CI Quality Gate: Mock Tests and Architecture Tests Must Coexist

A source change can let unit/module tests stay green via Mockito while introducing a forbidden dependency. Therefore CI must never run only mock-based tests.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> MOD["Module test<br/>@ApplicationModuleTest + @MockitoBean"]
    MOD --> INT["DB/event integration tests"]
    ARCH --> GATE{"All required checks pass?"}
    INT --> GATE
    GATE -->|Yes| OK["Eligible for merge review"]
    GATE -->|No| FIX["Block merge and fix root cause"]
```

Checks to include:

1. **Module architecture verification:** ensure expected modules are detected, and public/internal APIs and `allowedDependencies` remain intact.
2. **Module tests:** verify happy paths, negative paths, event payloads, and key collaborator interactions.
3. **Integration tests:** verify real bean wiring, databases, transactions, async consumers, or external services where risk warrants protection.
4. **System/API tests:** verify key end-to-end user flows from application entry points.
5. **CI reporting:** tie results to the commit, including executed and skipped counts; failing required checks must block merge.

Example commands when the project provides wrappers:

```bash
# Maven Wrapper: runs tests in the configured phase
./mvnw test

# Gradle Wrapper: runs the configured test task
./gradlew test
```

If integration tests live in another phase or task, CI must invoke them explicitly. Do not assume the commands above ran every test just because the build reported green.

### 18.1. Deliberately Breaking Contracts to Test the Gate

On a practice branch:

- Add a real type reference from orders to `catalog.internal.ProductRepository`. **Expectation:** architecture test turns red, even if module tests stay green by mocking the repository.
- Change the producer to publish `quantity + 1`. **Expectation:** `PublishedEvents` assertion turns red.
- Disable handling of an event on the shipping side. **Expectation:** consumer/integration test turns red.
- Restore valid code and re-run required checks.

This check confirms the test suite actually catches the regressions it promises to guard against.

## 19. Four-Round Hands-On Exercise

### Round A — Build a Valid Dependency

1. Create `ShopApplication` at `com.acme.shop`.
2. Create module `catalog` with public interface `ProductLookup`.
3. Create module `orders` with `PlaceOrder` constructor-injecting `ProductLookup`.
4. Declare `orders/package-info.java` with `allowedDependencies = "catalog"`.
5. Create `OrderSubmitted` in `orders.events` and expose `@NamedInterface("events")`.
6. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.

### Round B — Module Test with External Mock

1. Write `OrdersModuleTests` under package `orders` with `@ApplicationModuleTest` (default `STANDALONE`).
2. Use `@MockitoBean ProductLookup products` if supported by your Spring version; otherwise pick the compatible annotation.
3. Stub `products.exists(productId)` to return `true` and assert `OrderSubmitted` payload via `PublishedEvents`.
4. Stub `false` and assert orders rejects and publishes nothing.
5. Pass `quantity = 0` and verify `ProductLookup` is not called.
6. Explain why `ApplicationEventPublisher` is not mocked when the goal is observing events via `PublishedEvents`.

### Round C — Compare Against Real Beans

1. Provide a real `ProductLookup` bean (or a fake registered via test configuration) in the catalog module.
2. Create another test using `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` to verify collaboration.
3. Compare bootstrap time, loaded components, and assertion scope against the `@MockitoBean` test.
4. If the real bean requires a database, provision a suitable test DB; do not switch back to a mock and conclude SQL works.
5. Introduce a dependency into `catalog.internal`; verify `verify()` fails even though mock tests can still run.

### Round D — Complete CI Evidence

1. Add the architecture test and module tests to a required CI job.
2. Add consumer/integration tests for shipping when the use case emits downstream events.
3. If using persistence, add transaction/idempotency tests with an appropriate database.
4. Verify no tests are unintentionally excluded or skipped.
5. Introduce two intentional regressions: an invalid internal dependency and a wrong event payload. Confirm each corresponding test group fails, then revert.

**Completion criteria:** the `orders` module test runs independently of catalog's implementation while still verifying orders's decisions; the architecture test protects dependencies; integration tests have matching scope; and CI catches violations that mocks could hide.

## 20. Review Questions

**1. What problem does mocking collaborators outside a module solve?**

It lets you test the behavior of the module under test in isolation without bootstrapping beans, databases, or external systems solely to return a controlled response.

**2. Does module A mocking an internal type from module B make the A → B dependency valid?**

No. Mocks only replace or supply beans during testing; production dependencies must still obey public APIs, `allowedDependencies`, and cycle-prevention rules.

**3. Why use `@MockitoBean` instead of `@Mock` in an `@ApplicationModuleTest`?**

Because `@MockitoBean` integrates with Spring TestContext and supplies a mock bean for dependency injection. Plain Mockito `@Mock` does not automatically register a Spring bean.

**4. Can `@MockBean` be used?**

Yes, in Spring Boot versions that support that annotation. In newer Spring Framework generations, `@MockitoBean` is typically preferred. Check your actual version rather than mixing both arbitrarily.

**5. Why shouldn't you mock `ApplicationEventPublisher` when testing with `PublishedEvents`?**

Because mocking the publisher only records calls to the mock and does not automatically emit events through Spring's event mechanism. `PublishedEvents` is designed to observe real event publishing in TestContext.

**6. Does `STANDALONE` missing the `ProductLookup` bean prove the orders → catalog dependency violates architecture?**

No. It may simply mean catalog was not bootstrapped into the test context. Supply a mock/test fake or change the test scope if you want real catalog beans.

**7. When should you pick `DIRECT_DEPENDENCIES` instead of mocks?**

When the goal is to verify collaboration with the catalog module and its real beans, rather than only orders's decisions given a simulated response.

**8. Does a passing test that mocks catalog prove catalog queries PostgreSQL accurately?**

No. Catalog's database never ran in that test. You must add integration tests for the real adapter/repository.

**9. Why are both `verify()` and `@ApplicationModuleTest` needed?**

`verify()` protects module structure; module tests protect asserted behavior. They prevent different kinds of errors.

**10. What causes mock-based tests to become "false green"?**

Examples include asserting only mock invocations without checking outputs, leaving unstubbed mocks returning unintended default values, over-mocking internal logic, or treating mock test results as proof that databases or consumers completed work.

## Conclusion

**Mocking collaborators outside the module** is a practical way to keep `@ApplicationModuleTest` focused on a single application module's responsibilities. In the `orders → catalog` example, `@MockitoBean ProductLookup` lets you test orders's decisions and verify `OrderSubmitted` via `PublishedEvents` without starting a database or catalog's real implementation.

The prerequisite is that **the production dependency must be valid**: going through a public module API or published named interface, obeying `allowedDependencies`, and forming no forbidden cycles. `ApplicationModules.verify()` guards this architectural prerequisite; module tests guard behavior; consumer, database, transaction, and system tests guard runtime coordination. When enforced as required checks in a **CI quality gate**, this combination prevents mocks from hiding invalid dependencies and catches regressions as the Spring Boot application evolves.
