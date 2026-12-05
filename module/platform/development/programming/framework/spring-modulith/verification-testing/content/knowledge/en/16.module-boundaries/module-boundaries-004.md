# Choosing Module Tests When a Module Has Multiple Dependencies

In Spring Modulith, an application module rarely works in complete isolation. For example, a `checkout` module may need to verify products in `catalog`, compute prices via `pricing`, assess risk via `risk`, and emit an event for `fulfillment`. When writing tests, a common question arises: **how many modules should be loaded into Spring TestContext so checkout tests are accurate, fast, and reliable?**

Using only `@SpringBootTest` to load the whole application can pull in databases, message listeners, and unrelated beans. Conversely, always using `@ApplicationModuleTest` in `STANDALONE` mode and mocking every dependency gives very little evidence about real collaboration. The right approach is to **choose test scope from the contract you need to prove**, rather than choosing mechanically by module count.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will distinguish the three bootstrap modes of `@ApplicationModuleTest`, build an example with multiple direct and transitive dependencies, verify module relationships with `ApplicationModules.verify()`, test events, data, and integration, and organize those test layers in a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you can:

1. Draw and read a **directed dependency graph** when one module depends on several others.
2. Distinguish **direct dependencies**, **transitive dependencies**, **public APIs/named interfaces**, and forbidden internal dependencies.
3. Choose among `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` based on a test's goal and cost.
4. Use `@MockitoBean` or test doubles for multiple external-module collaborators without losing test focus.
5. Write `@ApplicationModuleTest` cases covering happy paths, error paths, and events with `PublishedEvents`.
6. Know when to expand to integration tests with real beans, databases, transactions, consumers, or HTTP APIs.
7. Recognize subtle failures such as **missing beans, transitive dependencies pulling in infrastructure, mocks hiding contract mismatches, and green tests with broken architecture**.
8. Establish an evidence matrix and CI quality gate matching each test level.

## 2. Decision Principle: Choose by Question, Not by Dependency Count

Suppose `checkout` has three direct dependencies. That **does not mean** every `checkout` test must load all three modules.

| Question to Answer | Appropriate Starting Point | Reason |
|---|---|---|
| When catalog reports a missing product, how does checkout handle it? | `STANDALONE` + mock `CatalogApi` | Tests checkout's decision, not catalog's database |
| With valid pricing and risk approval, does the event have the right payload? | `STANDALONE` + mock the three APIs | Runs real use case and observes real event in test context |
| Does checkout wire cleanly to real catalog, pricing, and risk beans? | `DIRECT_DEPENDENCIES` | Loads directly related modules |
| Risk's bean needs customers's bean and the real chain must be verified? | `ALL_DEPENDENCIES` or suitably scoped integration test | Requires transitive dependency chain |
| Need to verify transactions, schemas, or PostgreSQL queries? | Database integration test with matching infrastructure | Mocks do not prove persistence |
| Need to test producer → consumer after commit? | Event/integration test, optionally with `Scenario` | Must observe handling and final state |
| Need to verify no cycles or illegal internal package usage? | `ApplicationModules.verify()` | Architectural contract, not behavioral logic |
| Need to test HTTP endpoints in the full application? | `@SpringBootTest`/`MockMvc` or live HTTP | Observes flow from outside the system |

A solid test suite usually **combines multiple scopes**, with each test serving a clear goal and producing specific evidence. "Loading more modules is always safer" is a misconception: wider scope makes tests slower, harder to isolate on failure, and prone to unrelated infrastructure coupling.

## 3. Running Example: checkout with Three Direct Dependencies and One Transitive Dependency

Let us use a retail Spring Boot application with five business modules:

- `catalog`: confirms product existence.
- `pricing`: calculates total price.
- `risk`: evaluates whether a customer transaction is acceptable.
- `customers`: provides customer profiles to `risk`.
- `checkout`: orchestrates the three checks above and publishes `CheckoutAccepted`.
- `fulfillment`: consumes `CheckoutAccepted` after checkout accepts the request.

`checkout` directly calls only `catalog`, `pricing`, and `risk`; it does not need to call `customers` or `fulfillment`.

### 3.1. Package Layout

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── CatalogApi.java
│   └── internal
│       └── JpaCatalogAdapter.java
├── pricing
│   ├── PricingApi.java
│   └── internal
│       └── PricingService.java
├── customers
│   ├── CustomerProfileLookup.java
│   └── internal
│       └── CustomerRepository.java
├── risk
│   ├── package-info.java
│   ├── RiskApi.java
│   └── internal
│       └── RiskEvaluationService.java
├── checkout
│   ├── package-info.java
│   ├── CheckoutService.java
│   └── events
│       ├── package-info.java
│       └── CheckoutAccepted.java
└── fulfillment
    ├── package-info.java
    └── internal
        └── OnCheckoutAccepted.java
```

With default detection, direct subpackages under `com.acme.shop` are candidate application modules. Projects using custom detection configuration should verify against the model Spring Modulith actually builds.

### 3.2. Dependency Graph

```mermaid
flowchart LR
    Checkout["checkout"] --> Catalog["catalog"]
    Checkout --> Pricing["pricing"]
    Checkout --> Risk["risk"]
    Risk --> Customers["customers"]
    Fulfillment["fulfillment"] --> Event["checkout::events"]
```

Read arrows in the direction **module referencing a type → module owning the type**:

- **Direct from checkout:** `catalog`, `pricing`, `risk`.
- **Transitive from checkout:** `customers` along `checkout → risk → customers`.
- **Not a dependency of checkout:** `fulfillment`. The fulfillment module depends on the event contract published by checkout, not vice versa.

This graph clarifies the exact difference among the three bootstrap modes. If the diagram gained a `risk → checkout` edge, a cycle could form and must be fixed architecturally; changing test modes will never remove a cycle.

### 3.3. Runtime Event Flow

```mermaid
sequenceDiagram
    participant Client
    participant Checkout as checkout
    participant Catalog as catalog
    participant Pricing as pricing
    participant Risk as risk
    participant Events as Event publisher
    participant Fulfillment as fulfillment

    Client->>Checkout: checkout(customer, product, quantity)
    Checkout->>Catalog: exists(product)
    Catalog-->>Checkout: true
    Checkout->>Pricing: total(product, quantity)
    Pricing-->>Checkout: total
    Checkout->>Risk: allows(customer, total)
    Risk-->>Checkout: true
    Checkout->>Events: CheckoutAccepted(...)
    Events-->>Fulfillment: CheckoutAccepted
    Checkout-->>Client: checkoutId
```

The runtime diagram shows the producer sending data to consumer fulfillment, yet the **event type** dependency direction is `fulfillment → checkout::events`. If fulfillment is absent from checkout's test Spring context, the producer can still publish the event; the test simply does not prove the consumer handled it.

**Example scope limit:** the Java snippets below do not save orders or deduct inventory. `CheckoutAccepted` only signifies that the request passed the demo checks; it cannot be used to prove a production order transaction committed.

## 4. Architectural Conditions Must Be Valid Before Choosing a Bootstrap Mode

Before deciding whether to mock or load real modules, ensure **production code** dependencies are valid.

Three rule layers:

1. **Java visibility:** is the type accessible under Java rules?
2. **Module API visibility:** does the type belong to a public API or named interface exposed by the target module?
3. **Dependency policy and graph:** is the source module permitted to depend on the target module, and does the new edge create any cycle?

For example, `checkout` should use `catalog.CatalogApi`, not `catalog.internal.JpaCatalogAdapter` or `catalog.internal.ProductRepository`. Even if an internal class is Java `public`, under the default module model it does not automatically become public API.

### 4.1. Declaring checkout's Dependency Direction

File `checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "pricing",
        "risk"
    }
)
package com.acme.shop.checkout;
```

Thus `checkout` is permitted to depend on its three designed direct modules. `customers` **must not become a direct dependency** simply because `risk` uses it; checkout's `allowedDependencies` should still mirror checkout's true responsibilities.

### 4.2. Declaring risk's Dependency Direction

File `risk/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers"
)
package com.acme.shop.risk;
```

`risk` uses `customers`'s API to evaluate transactions. The chain `checkout → risk → customers` creates a transitive graph dependency. That **does not mean** checkout is allowed to directly import `customers.CustomerProfileLookup`.

### 4.3. Exposing the Event Contract

File `checkout/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.checkout.events;
```

File `fulfillment/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "checkout::events"
)
package com.acme.shop.fulfillment;
```

Fulfillment is permitted to use the event contract; it is not permitted to use `checkout.internal` or access checkout's database directly.

### 4.4. Verifying Architecture Independently of Module Tests

Create a JUnit test in the root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` validates the architectural rules supported by Spring Modulith, typically dependency cycles, internal API access, and `allowedDependencies` violations.

An `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` can boot beans even when code references an internal type illegally. **Successful bootstrapping does not replace `verify()`.** Both must be part of the verification strategy.

## 5. Building Public APIs for Multiple Collaborators

To keep module tests focused on checkout, define **narrow, stable contracts**.

### 5.1. CatalogApi

File `catalog/CatalogApi.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface CatalogApi {
    boolean exists(UUID productId);
}
```

### 5.2. PricingApi

File `pricing/PricingApi.java`:

```java
package com.acme.shop.pricing;

import java.math.BigDecimal;
import java.util.UUID;

public interface PricingApi {
    BigDecimal total(UUID productId, int quantity);
}
```

### 5.3. RiskApi

File `risk/RiskApi.java`:

```java
package com.acme.shop.risk;

import java.math.BigDecimal;
import java.util.UUID;

public interface RiskApi {
    boolean allows(UUID customerId, BigDecimal total);
}
```

Because these interfaces sit in their owning module's root package, they belong to the default public API in the Spring Modulith model. Implementations can reside in `internal` and use databases or external services depending on the project.

`RiskApi` can be implemented using `customers.CustomerProfileLookup`. Yet checkout does not need to know how risk evaluates transactions, because it only receives the `allows(...)` result.

### 5.4. Checkout's Outbound Event

File `checkout/events/CheckoutAccepted.java`:

```java
package com.acme.shop.checkout.events;

import java.math.BigDecimal;
import java.util.UUID;

public record CheckoutAccepted(
    UUID checkoutId,
    UUID customerId,
    UUID productId,
    int quantity,
    BigDecimal total
) {}
```

Event meaning in this lesson: checkout accepted the input, and catalog, pricing, and risk returned valid results under the demo rules. There is no database commit or real payment in the example; when implementing real business logic, define the event name, transaction boundaries, and published data explicitly.

## 6. CheckoutService: A Use Case Using Three Dependencies

File `checkout/CheckoutService.java`:

```java
package com.acme.shop.checkout;

import com.acme.shop.catalog.CatalogApi;
import com.acme.shop.pricing.PricingApi;
import com.acme.shop.risk.RiskApi;
import com.acme.shop.checkout.events.CheckoutAccepted;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogApi catalog;
    private final PricingApi pricing;
    private final RiskApi risk;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            CatalogApi catalog,
            PricingApi pricing,
            RiskApi risk,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.pricing = pricing;
        this.risk = risk;
        this.events = events;
    }

    public UUID checkout(
            UUID customerId,
            UUID productId,
            int quantity) {

        if (customerId == null || productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid checkout input");
        }

        if (!catalog.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        BigDecimal total = pricing.total(productId, quantity);

        if (total == null || total.signum() <= 0) {
            throw new IllegalStateException("Invalid price quote");
        }

        if (!risk.allows(customerId, total)) {
            throw new IllegalStateException("Checkout declined");
        }

        UUID checkoutId = UUID.randomUUID();

        events.publishEvent(new CheckoutAccepted(
            checkoutId, customerId, productId, quantity, total
        ));

        return checkoutId;
    }
}
```

Behavioral analysis:

- `CatalogApi` returns `false` → reject immediately without calling pricing or risk.
- `PricingApi` returns `null`, zero, or negative → reject without calling risk.
- `RiskApi` returns `false` → reject without publishing an event.
- All three collaborators return valid values → publish exactly one `CheckoutAccepted` and return the ID.
- Invalid input → reject before calling any external collaborator.

These decisions are well-suited to verification with an **isolated module test**, without needing databases or real beans for the other four modules.

## 7. STANDALONE: Mocking External-Module Collaborators

### 7.1. Why Is This Usually a Good Starting Point?

In `STANDALONE`, `@ApplicationModuleTest` focuses on Spring beans inside the checkout module. Implementation beans for `catalog`, `pricing`, and `risk` are normally not loaded by module scope.

Without test doubles, Spring cannot construct `CheckoutService` due to missing beans for those three interfaces. The intentional solution is to register **mock beans matching the exact public APIs**.

With Spring Framework versions supporting `@MockitoBean`, for example:

```java
package com.acme.shop.checkout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.CatalogApi;
import com.acme.shop.pricing.PricingApi;
import com.acme.shop.risk.RiskApi;
import com.acme.shop.checkout.events.CheckoutAccepted;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class CheckoutModuleTests {

    @Autowired CheckoutService checkout;

    @MockitoBean CatalogApi catalog;
    @MockitoBean PricingApi pricing;
    @MockitoBean RiskApi risk;

    @Test
    void publishesAcceptedCheckout(PublishedEvents events) {
        UUID customerId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        BigDecimal total = new BigDecimal("250.00");

        when(catalog.exists(productId)).thenReturn(true);
        when(pricing.total(productId, 2)).thenReturn(total);
        when(risk.allows(customerId, total)).thenReturn(true);

        UUID checkoutId = checkout.checkout(customerId, productId, 2);

        assertThat(events.ofType(CheckoutAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.checkoutId()).isEqualTo(checkoutId);
                assertThat(event.customerId()).isEqualTo(customerId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
                assertThat(event.total()).isEqualByComparingTo(total);
            });

        verify(catalog).exists(productId);
        verify(pricing).total(productId, 2);
        verify(risk).allows(customerId, total);
    }

    @Test
    void rejectsUnknownProduct(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        when(catalog.exists(productId)).thenReturn(false);

        assertThatThrownBy(() ->
            checkout.checkout(UUID.randomUUID(), productId, 1)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Unknown product");

        assertThat(events.ofType(CheckoutAccepted.class)).isEmpty();
        verifyNoInteractions(pricing, risk);
    }

    @Test
    void rejectsDeclinedRisk(PublishedEvents events) {
        UUID customerId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        BigDecimal total = new BigDecimal("50.00");

        when(catalog.exists(productId)).thenReturn(true);
        when(pricing.total(productId, 1)).thenReturn(total);
        when(risk.allows(customerId, total)).thenReturn(false);

        assertThatThrownBy(() ->
            checkout.checkout(customerId, productId, 1)
        ).isInstanceOf(IllegalStateException.class)
         .hasMessage("Checkout declined");

        assertThat(events.ofType(CheckoutAccepted.class)).isEmpty();
    }

    @Test
    void invalidQuantityDoesNotCallDependencies(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            checkout.checkout(UUID.randomUUID(), UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog, pricing, risk);
        assertThat(events.ofType(CheckoutAccepted.class)).isEmpty();
    }
}
```

In older Spring Boot projects, Spring Boot Test's `@MockBean` may be the supported mock-bean mechanism. `@MockitoBean` belongs to Spring TestContext from Spring Framework 6.2 onward; choose **one version-compatible mechanism** and never stack both on the same bean.

### 7.2. Evidence Obtained from STANDALONE

- The `CheckoutService` bean runs inside checkout's Spring TestContext.
- Validation, catalog, pricing, and risk branches handle inputs as asserted.
- `CheckoutAccepted` is published with matching ID and payload.
- Rejection paths emit no events and skip unnecessary collaborators.

### 7.3. What STANDALONE + Mocks Does Not Prove

- Whether real beans of catalog/pricing/risk can be constructed.
- Whether prices in the pricing database are computed accurately.
- Whether `RiskApi` integrates cleanly with `CustomerProfileLookup` and customer data.
- Whether consumer fulfillment processed `CheckoutAccepted`.
- Whether events or checkout records committed successfully.
- Whether architectural dependencies are valid (must be checked separately with `verify()`).

**Never turn "the module test is green" into a claim that "all dependent modules are verified."** The evidence applies solely to checkout's behavior when collaborators return the stubbed outcomes.

## 8. Selective Mocking: No Need to Mock Every External Module Uniformly

Having multiple dependencies **does not mean all of them must be mocked identically**.

For example, a test might need to check production pricing logic while simulating catalog and risk. You can choose:

- Test `pricing` independently with real beans (plus a database if pricing needs one).
- Test `checkout` by mocking the three APIs to prove orchestration.
- Test `checkout + pricing` collaboration via an intentionally configured integration test.

Your choice depends on confidence needs and collaborator characteristics:

| Collaborator Type | Preference in Checkout Module Test | Complementary Evidence |
|---|---|---|
| DB-backed Catalog API | Mock per contract | Catalog DB integration test |
| Pure computation Pricing service | Mock when testing orchestration alone; test real algorithm separately | Pricing unit/module test |
| Risk API backed by customer profile & external systems | Mock representative risk outcomes | Risk module/integration/contract test |
| ApplicationEventPublisher | Usually keep real so `PublishedEvents` observes | Consumer event/integration test |
| Checkout internal beans | Prefer keeping real inside module test | Small unit test if algorithm is complex |

The deeper you mock into internal details, the higher the risk that tests merely verify Mockito interacting with Mockito rather than business execution.

## 9. DIRECT_DEPENDENCIES: Loading All Direct Dependency Modules

`DIRECT_DEPENDENCIES` widens the context to include checkout and the modules **checkout directly depends on**.

In the example graph:

```text
Module under test: checkout

DIRECT_DEPENDENCIES:
  checkout
  catalog
  pricing
  risk

Does not automatically expand transitively just because risk needs customers:
  customers (via risk)
```

Syntax:

```java
package com.acme.shop.checkout;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutDirectDependenciesTests {
    // Configure data, beans, and assertions per collaboration contract.
}
```

### 9.1. Evidence Provided by DIRECT_DEPENDENCIES

When dependency modules load with **real implementation beans**, the test can verify:

- Checkout gets wired with the right `CatalogApi`, `PricingApi`, and `RiskApi` from owning modules.
- A collaborative path between checkout and direct modules works under the test configuration.
- Respective interfaces and bean configurations construct a valid context.
- Asserted integration behaviors actually pass in that environment.

However, **booting the context does not prove all use cases work**. You must trigger actions and assert outcomes; if real adapters require DBs, external API contracts, or containers, the test must provision that infrastructure.

### 9.2. Errors That Commonly Surface

- `catalog.internal.JpaCatalogAdapter` needs a `DataSource` not configured in the test.
- `pricing` has a bean requiring a property missing from the test profile.
- `risk.internal.RiskEvaluationService` injects `customers.CustomerProfileLookup`; because customers is a transitive module outside direct scope, the test may miss that bean.
- Multiple bean implementations of the same interface cause ambiguous injection.
- A listener gets loaded without the test anticipating its side effects or async events.

These may be **bootstrap/test configuration issues**, not automatically architectural errors. Identify which module owns the bean, whether the dependency direction is sound, and then decide whether to widen scope, use a fake, or mock at the right boundary.

### 9.3. Never Widen Scope to Mask Invalid Dependencies

If `checkout` imports `customers.internal.CustomerRepository` in violation of `allowedDependencies`, switching to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` does not make that edge valid. Run `ApplicationModules.verify()` first to check.

## 10. ALL_DEPENDENCIES: When Transitive Dependencies Are Needed

`ALL_DEPENDENCIES` includes the module under test and modules in its **transitive dependency closure** according to the detected model.

In the example:

```text
Module under test: checkout

ALL_DEPENDENCIES:
  checkout
  catalog
  pricing
  risk
  customers    # because risk -> customers

Not automatically included:
  fulfillment  # it depends on checkout, not checkout on it
```

Syntax:

```java
package com.acme.shop.checkout;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.ALL_DEPENDENCIES
)
class CheckoutAllDependenciesTests {
    // Test when the checkout -> risk -> customers chain is needed.
}
```

### 10.1. Crucial Distinction: Transitive Inclusion Does Not Grant Direct Import Rights

Just because `customers` can be loaded in an `ALL_DEPENDENCIES` test **does not mean** checkout is allowed to add a field of type `customers.CustomerProfileLookup` in production code. Checkout remains constrained by its own `allowedDependencies`.

Context scope and architectural permission are two distinct concepts:

```mermaid
flowchart TB
    Root["checkout test"]
    Root --> Direct["DIRECT_DEPENDENCIES:<br/>catalog, pricing, risk"]
    Direct --> Transitive["ALL_DEPENDENCIES adds:<br/>customers"]
    Root --> Rules["Checkout architecture policy:<br/>only catalog, pricing, risk"]
```

### 10.2. When to Choose ALL?

Consider `ALL_DEPENDENCIES` when:

- The test must execute a **real flow** across multiple dependency layers.
- The behavior to prove lies in the transitive interaction itself (such as risk using customer profiles).
- The team can supply data, infrastructure, and fixtures for all involved modules.
- Bootstrap cost and stability are acceptable for that test category.

**Do not** use `ALL_DEPENDENCIES` merely to "make missing-bean errors go away," as it can pull in more modules, listeners, and databases than needed.

### 10.3. Alternatives to ALL

If you only want to test real checkout and risk while customers is an infrastructure-heavy adapter, you can:

- Test risk independently, mocking `CustomerProfileLookup` from the customers module.
- Supply an intentional test double for customer profiles in collaboration tests.
- Create a small integration test with real risk and customers rather than promoting every checkout test to `ALL_DEPENDENCIES`.

The optimal choice is driven by **the contract under verification**, not short-term test configuration convenience.

## 11. Comparison Table of the Three Bootstrap Modes for the Same Graph

| Criterion | STANDALONE | DIRECT_DEPENDENCIES | ALL_DEPENDENCIES |
|---|---|---|---|
| Checkout module | Yes | Yes | Yes |
| Catalog/pricing/risk | No by default module scope | Yes | Yes |
| Customers via risk | No | Not automatically included | Yes |
| Fulfillment (reverse-direction consumer) | Not automatically included | Not automatically included | Not automatically included |
| Needs collaborator mocks | Usually yes for external checkout APIs | Depends on beans and transitive deps | Fewer if all real beans load |
| Context cost | Usually low | Medium or higher | Potentially highest |
| Multi-module wiring bug detection | Low for mocked dependencies | Good for direct dependencies | Good for loaded transitive chain |
| SQL/transaction verification | Only if properly set up | Only if properly set up | Only if properly set up |
| Enforces module boundaries? | Still requires `verify()` | Still requires `verify()` | Still requires `verify()` |
| Typical target | Checkout internal rules | Checkout collaborating with three direct modules | Checkout–risk–customers flow |

**No mode is "best" by default.** To protect a large application, we typically combine many `STANDALONE` tests covering specific decisions, selected wider tests for critical collaborations, and integration/system tests with appropriate infrastructure.

## 12. Selection Matrix by Risk and Cost

You can use this matrix during code review before writing tests:

| Contract / Risk | Pick First | Reason |
|---|---|---|
| Quantity = 0 must reject before calling other modules | STANDALONE | No other beans needed; mocks assert zero interactions |
| Catalog returns "unknown product" | STANDALONE | Checkout decision, catalog output is simulated input |
| Price quote <= 0 must reject | STANDALONE | Stub price and assert risk is not called |
| Risk declines checkout | STANDALONE | Tests orchestration and no event emission |
| Checkout publishes event with right payload | STANDALONE + `PublishedEvents` | Producer belongs to checkout; consumer need not run |
| Checkout wires cleanly to real pricing bean | DIRECT_DEPENDENCIES | Verifies wiring/collaboration |
| Real risk successfully looks up customer profile | Risk module/integration test or scoped ALL | Verifies transitive dependency |
| Catalog JPA queries the right table | Catalog DB integration test | Must run real adapter/DB |
| Fulfillment handles `CheckoutAccepted` | Fulfillment module test | Consumer sits outside checkout's dependency graph |
| Duplicate events do not create duplicate fulfillments | DB/event integration test | Requires idempotency, constraints, and transactions |
| No imports into `risk.internal` | `ApplicationModules.verify()` | Architectural verification |
| HTTP checkout returns valid response | System/API test | End-to-end from controller to observable outcome |

This matrix is a **test-design framework**, not a report of an executed suite. For each project, record actual test names, commit, environment, assertions, and uncovered scope.

## 13. Designing Multi-Dependency Tests Without a "Mock Jungle"

When a module needs five, seven, or ten collaborators, tests easily accumulate dozens of `when(...)` calls. That is a cue to re-evaluate responsibilities and fixture setup.

### 13.1. Stub Only Scenario-Relevant Conditions

In `rejectsUnknownProduct`, **do not** stub pricing and risk because the code rejects before calling them. This makes the test self-document the business order being protected.

Likewise, an invalid-input test should use `verifyNoInteractions(...)` when "do not invoke external systems on bad input" is a meaningful requirement.

### 13.2. Use a Fixture Helper When Repeating Setup

You can create a helper inside **the test class itself** to prepare a valid scenario:

```java
private void allowCheckout(
        UUID customerId,
        UUID productId,
        int quantity,
        BigDecimal total) {

    when(catalog.exists(productId)).thenReturn(true);
    when(pricing.total(productId, quantity)).thenReturn(total);
    when(risk.allows(customerId, total)).thenReturn(true);
}
```

This helper reduces repetition across happy-path tests. Still, avoid hiding distinct test conditions behind an overly broad `setupEverything()`; readers must see which responses a test relies on.

### 13.3. Assert Call Counts Only When Truly Important

`verify(catalog).exists(productId)` is valuable when checking the right product is part of the contract. However, forcing every collaborator to be called an exact number of times in an unnecessary internal order makes tests brittle under valid refactorings.

Prioritize:

1. External business outcomes.
2. Observable events and state.
3. Interactions carrying side effects or performance impact.
4. Ordering details only when the contract truly requires them.

### 13.4. Too Many Collaborators Is a Design Signal

If one use case orchestrates too many other modules, ask:

- Is checkout carrying too many responsibilities?
- Should some logic live in pricing or risk instead of checkout?
- Are public APIs narrow enough, or are repositories/implementations leaking?
- Should this coordination occur in an orchestration layer or via events?
- Are there dependency cycles needing redesign?

**Do not just add more mocks to normalize overly broad coupling.**

## 14. Why a Wider Mode Does Not Prove Database Correctness

If `DIRECT_DEPENDENCIES` loads `catalog.internal.JpaCatalogAdapter`, yet the test replaces the DataSource with H2 or a fake repository, results reflect **only that test infrastructure**.

To prove:

- migrations work against PostgreSQL;
- real unique constraints prevent duplicates;
- transactions roll back when a step fails;
- concurrent checkouts do not oversell inventory;

you need **database integration tests** with the matching engine/schema and transaction boundaries. Testcontainers can supply a matching DB, yet spinning up a container is insufficient if tests do not assert the target behavior.

### 14.1. Transaction Tests Have Distinct Boundaries

In Spring Test, `@Transactional` on a test method typically wraps the test in a transaction that rolls back at the end. A `@TransactionalEventListener` handling `AFTER_COMMIT` or `@ApplicationModuleListener` may not fire as expected if events are published inside an uncommitted test transaction.

Therefore when testing the chain:

```text
checkout transaction commits
    -> event publication
        -> fulfillment listener
            -> fulfillment transaction commits
```

observe real commit boundaries rather than asserting inside an unflushed/uncommitted persistence context. Switching bootstrap modes does not solve transaction lifecycle issues.

### 14.2. A Tricky Idempotency Case

Suppose `fulfillment` receives the same `CheckoutAccepted` twice. In-memory storage can use a `Set<UUID>` to deduplicate within one JVM, yet across service restarts or multiple processes that guarantee does not hold.

If the business requires never creating two durable shipments:

- define an idempotency key such as `checkoutId`;
- enforce a unique constraint or equivalent mechanism in persistence;
- handle races between two consumers;
- assert final data state after repeated deliveries.

This evidence belongs to **consumer/database integration**, not checkout's STANDALONE producer test.

## 15. Events: Consumers Are Not Automatically Included in ALL_DEPENDENCIES

A common misconception with multi-dependency modules is: "`ALL_DEPENDENCIES` loads every module connected by events."

In the example graph, `fulfillment` **depends on** `checkout::events`; checkout **does not depend on** fulfillment. Hence never assume checkout's `ALL_DEPENDENCIES` loads fulfillment.

```mermaid
flowchart LR
    Fulfillment["fulfillment"] --> Contract["checkout::events"]
    Checkout["checkout"] --> Risk["risk"]
    Risk --> Customers["customers"]
```

To test the producer, use `PublishedEvents` in checkout's module test. To test the consumer, write tests **in the fulfillment module**, publish the input event, and assert handling results.

### 15.1. Verifying the Publisher

`CheckoutModuleTests` already used:

```java
assertThat(events.ofType(CheckoutAccepted.class))
    .singleElement()
    .satisfies(event -> {
        assertThat(event.checkoutId()).isEqualTo(checkoutId);
        assertThat(event.total()).isEqualByComparingTo(total);
    });
```

This proves the event was published within the test scope and its payload matches assertions; **it does not prove fulfillment handled it**.

### 15.2. Verifying the Consumer

Assuming fulfillment has a `FulfillmentStatus` API and a synchronous `@EventListener`, a test under `com.acme.shop.fulfillment` can look like:

```java
package com.acme.shop.fulfillment;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.checkout.events.CheckoutAccepted;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class FulfillmentModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired FulfillmentStatus status;

    @Test
    void receivesCheckoutAccepted() {
        UUID checkoutId = UUID.randomUUID();

        publisher.publishEvent(new CheckoutAccepted(
            checkoutId,
            UUID.randomUUID(),
            UUID.randomUUID(),
            2,
            new BigDecimal("250.00")
        ));

        assertThat(status.received(checkoutId)).isTrue();
    }
}
```

This example is **conditional**: `FulfillmentStatus`, the listener, and fulfillment's storage must be implemented; the test fits only when the listener is loaded and runs synchronously as assumed.

If the listener is async/after-commit, wait on an observable state or resulting event condition (for instance via Spring Modulith Test's `Scenario`) and verify transactions against real configuration. Never replace this with a fixed `Thread.sleep(...)`.

### 15.3. Three Levels of Event Evidence

| Level | Question | Appropriate Test |
|---|---|---|
| **Published** | Did checkout emit the right event? | `PublishedEvents` in checkout module test |
| **Handled** | Did fulfillment execute handling on the input event? | Fulfillment module test |
| **Committed** | Was the shipment result durably saved? | Event/database integration test |

Choosing `ALL_DEPENDENCIES` for checkout **does not remove** the need for these three levels of evidence.

## 16. Difference Between the Spring Bean Graph and the Module Graph

A module may have three valid dependencies yet Spring still reports missing beans in `STANDALONE`. Conversely, under `@SpringBootTest`, the application can inject every bean cleanly even when there is an architecturally illegal dependency into an `internal` package.

| Aspect | Module Graph | Spring Bean Graph |
|---|---|---|
| Unit | Application module/type dependency | Bean/constructor injection |
| Formed from | Packages, type references, Modulith metadata | Bean definitions, component scanning, configuration |
| Typical verification | `ApplicationModules.verify()` | Spring TestContext bootstrap, bean assertions |
| Characteristic error | Module cycles, internal access, policy violations | NoSuchBeanDefinition, ambiguous bean, missing property |
| What does "green test" prove? | Structure obeys analyzed rules | Beans in test scope initialized |
| Does not prove on its own | Business correctness, transactions | Valid module boundaries |

When hitting a bootstrap error, diagnose in order:

1. Is the production dependency valid under module API/policy?
2. Which module owns the bean—is it a direct or transitive dependency?
3. Does the selected test mode include that module?
4. If not included, should we mock/fake or widen the mode per the goal?
5. If included, which config, profile, database, or external service does the bean need?
6. Does the test assert the target behavior, or merely boot the context?

This diagnostic order avoids treating `ALL_DEPENDENCIES` as the default cure-all for every error.

## 17. Common Mistakes When Selecting Module Test Scope

### 17.1. Always Picking ALL_DEPENDENCIES

Downsides: unrelated beans/infrastructure, slower runs, complex fixtures, and breakages whenever transitive modules change. Choose it only when **transitive behavior** is genuinely part of the test goal.

### 17.2. Always Picking STANDALONE and Mocking Everything

Downsides: scant evidence for real wiring, persistence, transactions, and consumers. For overall confidence, pair with selected integration tests using real beans.

### 17.3. Mocking Another Module's Internal Implementation

If checkout mocks `catalog.internal.JpaCatalogAdapter` instead of `catalog.CatalogApi`, tests may bootstrap while production code crosses module boundaries illegally. Fix the API and run `verify()` independently.

### 17.4. Forgetting Transitive Dependencies

Checkout's `DIRECT_DEPENDENCIES` includes `risk` without necessarily including `customers`, so risk's bean may fail to initialize. Understand the topology before changing configuration or writing test doubles.

### 17.5. Confusing Reverse Dependencies with Test Module Dependencies

Fulfillment consuming `CheckoutAccepted` does not make fulfillment a dependency of checkout. Do not expect consumers to appear in `ALL_DEPENDENCIES`.

### 17.6. Relying on Mockito Default Values

Without stubbing `CatalogApi.exists(...)`, Mockito returns `false` and causes checkout to reject. A passing rejection test does not prove the tester intentionally simulated catalog's response.

Stub meaningful conditions explicitly for each scenario; use `verifyNoInteractions` when protecting business ordering.

### 17.7. Using @Mock Instead of Spring Mock Beans

`@Mock` creates a Mockito object without registering it into Spring TestContext. In `@ApplicationModuleTest`, use a mock-bean mechanism (`@MockitoBean` or version-compatible API), or import a test configuration providing a fake bean.

### 17.8. Green Context Startup Without Business Assertions

A test merely asserting `@Autowired CheckoutService` is non-null proves only minimal wiring. Assert outputs, events, state, or specific error cases.

### 17.9. Letting Tests Share State

In-memory state, singleton beans, or database fixtures persisting across tests cause flakiness, especially when widening scope across modules. Use unique IDs per case, proper cleanup/isolation, and avoid execution-order dependence.

## 18. Sound Architecture Remains the First Quality Gate

An `@ApplicationModuleTest` packed with mocks and assertions can pass while checkout directly uses `customers.internal.CustomerRepository` in a class untouched by that test.

Therefore an independent architecture gate is required:

```java
@Test
void moduleDependenciesAreAllowed() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

A **negative check** when configuring the gate:

- Add a real type reference from checkout to `customers.internal.CustomerRepository` (the type must exist and compile in Java).
- Expect `verify()` to report a public API or `allowedDependencies` violation.
- Remove the invalid reference and restore the valid API.
- Re-run the architecture test to confirm the gate turns green.

Do not just add an unused import: unused imports may not produce a meaningful dependency in compiled bytecode. Never commit intentional violations to the main branch.

## 19. Building a Multi-Layered Testing Strategy for checkout

A verification suite can be organized into layers with distinct goals:

| Layer | Example Test | Purpose | Typical Cost |
|---|---|---|---|
| 1. Architecture | `ModuleArchitectureTests` | Guard public APIs, policies, graph | Fast, run on every PR |
| 2. Unit | `CheckoutPolicyUnitTests` | Validation logic and decision branches | Fast, many edge cases |
| 3. Isolated module | `CheckoutModuleTests` + mocks | Orchestration and event producer | Fast/medium |
| 4. Direct collaboration | `CheckoutDirectDependenciesTests` | Checkout + real catalog/pricing/risk beans | Medium, depends on infra |
| 5. Transitive integration | Checkout–risk–customers | Path across dependency chain | Can be slow |
| 6. Consumer event | `FulfillmentModuleTests` | Listener contract handling | Depends on sync/DB |
| 7. Database/transaction | JPA/constraint/idempotency tests | Post-commit state and failures | Depends on container/DB |
| 8. System/API | HTTP checkout flow | End-to-end integration from entry point | Typically select key flows |

You do not need all eight layers for every feature. Choose based on **risk**, verification value, and change frequency.

### 19.1. What Evidence Fits a Pull Request?

Suppose a PR modifies the pricing algorithm:

- `pricing` unit/module tests protect the calculation.
- Checkout STANDALONE tests verify responses to valid/invalid price quotes.
- A collaboration/integration test if real pricing output must align with checkout events.
- Architecture test confirms no backward dependencies were added.
- Relevant regression tests run against **the PR's commit**, not stale branch results.

If a PR merely renames an internal class without altering APIs, architecture and module tests remain essential without requiring a brand-new end-to-end test for every refactor.

## 20. CI Quality Gate for Modes and Dependencies

```mermaid
flowchart TD
    PR["Pull request / revision"] --> ARCH["Architecture:<br/>ApplicationModules.verify()"]
    PR --> FAST["Unit + STANDALONE tests"]
    FAST --> DIRECT["Selected DIRECT_DEPENDENCIES tests"]
    DIRECT --> DEEP["Selected ALL / DB / event tests"]
    ARCH --> GATE{"Required checks PASS?<br/>No unplanned skips?"}
    DEEP --> GATE
    GATE -->|Yes| REVIEW["Eligible for review/merge"]
    GATE -->|No| FIX["Block merge and investigate"]
```

Independent jobs can run in parallel; the diagram depicts **increasing scope**, not a mandatory linear pipeline.

### 20.1. Operational Rules

1. **Architecture verification must run as a required check** on the revision to be merged.
2. **Critical module tests must run** with concrete assertions, not just context startup.
3. **Selected collaboration/integration tests** must use the proper mode and infrastructure matching the risk.
4. **Test reports** must record executed, failed, skipped counts, and environment details.
5. **Branch protection/merge rules** must block merge when required checks fail.

Example commands when the project has build wrappers:

```bash
# Maven: runs tests configured in the test phase
./mvnw test

# Gradle: runs the configured test task
./gradlew test
```

These two commands do not automatically prove the entire integration suite ran: Maven may separate integration tests via plugins/phases, and Gradle may have an `integrationTest` task. CI must invoke **all configured phases/tasks**.

### 20.2. Guarding Against Missed Tests

A pipeline can look green because:

- The architecture test was excluded.
- Integration tests using Testcontainers were skipped because CI lacked container runtime support.
- A long-standing `@Disabled` test was never revisited.
- Tests only booted the context without assertions.
- A job passed on an older revision while the current PR modified dependencies.

Link **requirement → test → execution report → commit**, rather than merely screenshotting a `BUILD SUCCESS` line.

## 21. Mode-Selection Review Checklist for Multi-Dependency Modules

Before approving a test, reviewers can ask:

- **Goal:** does the test prove isolated logic, direct bean wiring, a transitive flow, or post-commit persistence?
- **Graph:** how many direct and transitive dependencies does the module have; are dependency directions valid?
- **API:** do collaborators use public APIs/named interfaces or internal types?
- **Policy:** does `allowedDependencies` capture needed edges? Are there any cycles?
- **Mode:** why was `STANDALONE`/`DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` chosen?
- **Mocks:** which collaborators are mocked, which responses are stubbed, and could they mask important contracts?
- **Context:** which real beans load, and are profiles, DBs, transactions, brokers, or HTTP stubs required?
- **Assertions:** how does the test observe outcomes, events, final state, and negative cases?
- **Async:** producer publishing differs from consumer handling/commit; if async, are proper wait conditions used?
- **CI:** does the test run as a required check on the target commit, with no unplanned skips or flakiness?

If a question has no answer yet, document **the limit of the evidence** rather than automatically choosing the widest mode for a false sense of coverage.

## 22. Hands-On Exercise: Choosing Modes for Multiple Dependencies

**Context:** build `com.acme.shop` with `checkout`, `catalog`, `pricing`, `risk`, `customers`, and `fulfillment`. Start solely from the interfaces and demo code in this lesson; implement real adapters/databases as you extend it.

### Part A — Module Discovery and Graph

1. Place `ShopApplication` in the application's root package.
2. Define direct dependencies `checkout → catalog/pricing/risk`.
3. Add dependency `risk → customers` without adding a direct edge from checkout to customers.
4. Expose `checkout::events`; have `fulfillment` consume `CheckoutAccepted`.
5. Draw both graphs: type dependencies and runtime event flow.
6. Write the architecture test `ApplicationModules.of(ShopApplication.class).verify()`.

### Part B — STANDALONE with Three Mocks

1. Create `CheckoutService` as in Section 6.
2. Create `CheckoutModuleTests` inside checkout with default `@ApplicationModuleTest`.
3. Use `@MockitoBean` for `CatalogApi`, `PricingApi`, and `RiskApi` (or the version-compatible mock-bean API).
4. Write a happy-path test asserting `CheckoutAccepted` has matching ID, quantity, and total.
5. Write unknown-product and risk-declined cases; confirm **no event is published**.
6. Write an invalid-input case; confirm no external-module collaborators are called.

### Part C — DIRECT_DEPENDENCIES

1. Create real implementation beans or suitable test fakes for catalog, pricing, and risk.
2. Select `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`.
3. Observe which beans load, which dependency is missing, and `customers`'s role as a transitive dependency.
4. Write an assertion on a real collaborative outcome rather than just context startup.
5. Explain why this mode does not automatically guarantee SQL/transaction correctness.

### Part D — ALL_DEPENDENCIES or Targeted Integration Test

1. Create a `RiskApi` implementation requiring `customers.CustomerProfileLookup`.
2. Choose `ALL_DEPENDENCIES` if you want to verify the entire `checkout–risk–customers` chain.
3. Provision corresponding data/fixtures and infrastructure; note which beans/infrastructure the test actually exercises.
4. Compare cost and stability against testing `risk` separately and mocking customers in other collaboration tests.
5. Explain why fulfillment is not automatically included in checkout's `ALL_DEPENDENCIES`.

### Part E — Events, Database, and CI Regression

1. Write `FulfillmentModuleTests` directly publishing `CheckoutAccepted` and asserting handling results.
2. If the consumer uses a DB, verify unique constraints/idempotency for duplicate events.
3. If the listener runs after commit, design tests that wait on observable events/state and verify transaction boundaries.
4. Put architecture, STANDALONE, selected collaboration, and integration tests into CI.
5. Intentionally add a type reference from checkout to `customers.internal.CustomerRepository`; the architecture test must fail. Revert the code and confirm the gate passes.
6. Document the report: revision, test groups, bootstrap modes, environment, results, and untested scope.

**Completion criteria:** you can explain **why each mode was chosen** for every test, which tests mock vs. use real beans, which direct/transitive modules load, while `verify()` guards boundaries and CI catches at least one intentional invalid dependency.

## 23. Review Questions

**1. If a module has many dependencies, should you always pick `ALL_DEPENDENCIES`?**

No. Choose based on the verification question. `STANDALONE` with mocks fits isolated logic/orchestration, `DIRECT_DEPENDENCIES` fits direct collaboration, and `ALL_DEPENDENCIES` fits flows truly needing transitive chains.

**2. Does `STANDALONE` missing the `CatalogApi` bean prove checkout has an invalid dependency on catalog?**

No. Catalog may simply not be loaded under that test scope. Use a test double or widen the mode per your goal, and verify architectural permission separately with `verify()`.

**3. Does `DIRECT_DEPENDENCIES` for checkout include customers?**

Not automatically under the example graph. Customers is a transitive dependency of checkout via risk. `ALL_DEPENDENCIES` is what expands to transitive dependencies.

**4. Why doesn't fulfillment automatically appear in checkout's `ALL_DEPENDENCIES`?**

Because `fulfillment → checkout::events`, not checkout depending on fulfillment. Bootstrap mode follows **dependencies of the module under test**, not every event consumer.

**5. May checkout directly import `customers.CustomerProfileLookup` because ALL loaded customers?**

No. Checkout's production dependency policy only allows catalog/pricing/risk; loading beans in tests grants no extra architectural permission.

**6. How do `@MockitoBean` and `@Mock` differ?**

`@MockitoBean` is a Spring TestContext mechanism for supplying/replacing mock beans; Mockito's `@Mock` does not automatically register a bean in the Spring context.

**7. Does a passing test using three mocks prove real pricing or risk logic works?**

No. It tests checkout's reactions to stubbed values. Separate module/integration tests are needed for pricing and risk.

**8. What should you use to verify that an event was published with the right payload?**

`PublishedEvents` inside `@ApplicationModuleTest` is suitable for observing producer events and asserting type, count, and payload.

**9. Is `PublishedEvents` enough to prove fulfillment committed a shipment?**

No. You need consumer and database/transaction integration tests verifying post-commit state as required.

**10. Can architecture tests and collaboration tests replace each other?**

No. Architecture tests verify APIs/policies/cycles; collaboration tests verify bean wiring and concrete behavior. One passing does not prove the other is sound.

**11. If risk's bean needs CustomerProfileLookup and DIRECT lacks it, what are sensible options?**

Inspect the graph and test goal: use a test double for the transitive dependency if real customers is unnecessary, or use `ALL_DEPENDENCIES`/an integration test when the real chain is needed.

**12. Why must CI run both architecture tests and module tests?**

A change can break dependencies while mocked behavioral tests stay green, or preserve dependencies while breaking event/business logic. The two groups guard different risks and must execute on the exact revision.

## Conclusion

**Choosing module tests when a module has multiple dependencies** is about selecting the right **scope of evidence**, not picking the mode that loads the most modules. `STANDALONE` with mocks keeps isolated module decision tests fast and controlled; `DIRECT_DEPENDENCIES` tests collaboration with direct dependencies; `ALL_DEPENDENCIES` expands to transitive chains when the contract truly requires it. Reverse-direction consumers are not automatically loaded just because events exist.

In **SPRING_MODULITH_VERIFICATION_TESTING**, every bootstrap choice must be paired with boundary verification via `ApplicationModules.verify()`, behavioral checks with `@ApplicationModuleTest`, producer/consumer, database, and transaction tests where warranted, and a **CI quality gate** to automatically catch invalid dependencies and regressions. Trustworthy conclusions always state explicitly **which modules loaded, which collaborators were mocked, which behaviors were asserted, which infrastructure ran, and which limits remain unverified**.
