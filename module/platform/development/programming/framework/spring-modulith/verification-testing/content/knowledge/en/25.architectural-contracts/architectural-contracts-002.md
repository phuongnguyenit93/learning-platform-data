# Public Package and Internal Package Contracts

## 1. Why Do We Need a "Package Contract" at the Module Level?

In Java, the `public` keyword determines whether a class, interface, or method can be referenced by code in another package. However, in **Spring Modulith**, a Java `public` class is not necessarily an **API allowed to be used by another application module**.

For example, the `catalog` module has an adapter `com.example.shop.catalog.internal.JdbcCatalogLookup` declared `public` to support Spring configuration. The `orders` module can certainly import that class syntactically in Java. However, if `orders` does so, it couples order placement logic with `catalog`'s internal implementation. Switching from JDBC to HTTP, renaming the adapter, or refactoring the repository will force the `orders` module to change as well.

**The public/internal package contract** answers three questions:

1. **Which parts does the module commit to exposing?** The API surface that other modules are allowed to know and use.
2. **Which parts belong to private implementation rights?** Internal services, adapters, repositories, and helpers that can change without affecting other modules.
3. **How do we verify that commitment?** Combine package conventions, `@NamedInterface`, `allowedDependencies`, `ApplicationModules.verify()`, and behavioral tests.

In the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, the goal is not merely "organizing packages neatly." We need to build the skill of verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest` with proper bean scope, testing events/data/integration, and putting these rules into the CI quality gate to prevent bad dependencies and regressions.

**First point to remember:** *Java visibility* and *Spring Modulith API exposure* are two separate rule layers. A codebase can compile successfully while still violating architectural contracts.

## 2. How Does Spring Modulith Determine Public vs. Internal?

In the common default configuration, Spring Modulith recognizes each **direct subpackage** of the root application package as an application module. Most types residing **directly in the module's base package** form the default API surface; **subpackages** underneath are treated as internal, unless intentionally exposed, such as via a **named interface**.

Suppose we have the application:

```text
com.example.shop
├── ShopApplication                         // @SpringBootApplication
├── orders/                                 // orders module
│   ├── PlaceOrder.java                     // default public API
│   ├── OrderPlaced.java                    // public domain event
│   └── internal/
│       ├── PlaceOrderService.java          // internal implementation
│       └── OrderPolicy.java                // internal policy
├── catalog/                                // catalog module
│   ├── CatalogLookup.java                  // default public API
│   ├── internal/
│   │   └── InMemoryCatalogLookup.java      // internal implementation
│   └── persistence/
│       └── CatalogRepository.java          // internal data access mechanism
├── billing/                                // billing module
│   ├── api/
│   │   ├── package-info.java               // @NamedInterface("api")
│   │   └── PaymentAuthorizer.java           // named exposed API
│   └── internal/
│       └── PaymentGatewayAdapter.java      // internal implementation
└── notifications/                          // notifications module
    └── internal/
        └── OrderPlacedListener.java
```

In this example:

| Path | Default/Declared Role | Should Another Module Depend Directly? |
| --- | --- | --- |
| `catalog.CatalogLookup` | Default API of `catalog` | **Yes**, if module relationships allow |
| `catalog.internal.InMemoryCatalogLookup` | Internal implementation of `catalog` | **No** |
| `catalog.persistence.CatalogRepository` | Internal data access component | **No** |
| `orders.PlaceOrder` | API of `orders` | **Yes**, for permitted modules |
| `orders.OrderPlaced` | Public event owned by `orders` | **Yes**, if consumers follow the contract |
| `orders.internal.PlaceOrderService` | Use case implementation of `orders` | **No** |
| `billing.api.PaymentAuthorizer` | Named interface `billing::api` | **Yes**, when permitted |
| `billing.internal.PaymentGatewayAdapter` | Internal adapter of `billing` | **No** |

This table reflects the **assumed module model of this lesson**, not rules automatically enforced by the Java compiler. A project can customize module detection, use special module types, or expose APIs differently. Therefore, you must inspect the **actual model detected by Spring Modulith** when working on a real project.

### 2.1. Boundary Diagram

```mermaid
flowchart LR
    subgraph ORD["orders"]
        OAPI["PlaceOrder · public API"]
        OIMPL["internal.PlaceOrderService"]
        OIMPL --> OAPI
    end
    subgraph CAT["catalog"]
        CAPI["CatalogLookup · public API"]
        CINT["internal.InMemoryCatalogLookup"]
        CINT --> CAPI
    end
    subgraph BILL["billing"]
        BAPI["api.PaymentAuthorizer · named interface"]
        BINT["internal.PaymentGatewayAdapter"]
        BINT --> BAPI
    end
    OIMPL -->|allowed| CAPI
    OIMPL -->|allowed: billing::api| BAPI
    OIMPL -.->|forbidden| CINT
    OIMPL -.->|forbidden| BINT
```

The "forbidden" arrows represent an **architectural contract violation** if source code actually creates a dependency on an internal implementation. Spring does not need to run every bean to detect this type of relationship; we use `ApplicationModules.verify()`.

## 3. Java `public` Does Not Mean Module Public API

Consider an implementation of `catalog`:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean exists(String sku);
}
```

```java
// src/main/java/com/example/shop/catalog/internal/InMemoryCatalogLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogLookup;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class InMemoryCatalogLookup implements CatalogLookup {

    private static final Set<String> KNOWN =
        Set.of("SKU-1", "SKU-2");

    @Override
    public boolean exists(String sku) {
        return KNOWN.contains(sku);
    }
}
```

`InMemoryCatalogLookup` is a `public class` because in some situations Spring configuration, proxies, or components within the same module need to reference it. That **does not turn `catalog.internal` into part of `catalog`'s public contract**.

Another module should only know the contract:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.CatalogLookup;

class CheckProduct {
    private final CatalogLookup catalog;

    CheckProduct(CatalogLookup catalog) {
        this.catalog = catalog;
    }

    boolean accepts(String sku) {
        return catalog.exists(sku);
    }
}
```

This is an example of a plain Java class; in a real product, it could be a bean registered in `orders` or a component invoked by a use case. What matters is that **the dependency points to the public interface**, not the adapter.

### 3.1. Anti-Pattern Example: Depending on the Implementation

```java
// CODE SNIPPET INTENTIONALLY VIOLATING MODULE CONTRACT.
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.InMemoryCatalogLookup;

class CoupledToCatalogImplementation {

    private final InMemoryCatalogLookup catalog;

    CoupledToCatalogImplementation(
            InMemoryCatalogLookup catalog) {
        this.catalog = catalog;
    }
}
```

This snippet can **compile** because the implementation is declared `public`. However, because `orders` referenced an internal subpackage of `catalog`, Spring Modulith architecture verification must detect the forbidden relationship under the lesson's default model.

Do not "fix" this by renaming the `internal` package to `api` and exposing every adapter. Doing so legitimizes coupling to implementation details instead of reducing coupling.

### 3.2. What If the Implementation Is Package-Private?

If `InMemoryCatalogLookup` omits the `public` keyword, the Java compiler will also prevent another module from importing that class from a different package. This is **an additional layer of protection**, but it is not enough to replace Spring Modulith boundaries:

- Some implementations require `public` due to configuration or framework usage.
- A module could use a public class inside an internal subpackage without Java forbidding it.
- Dependency cycles can still form even when every reference targets Java-public APIs.

Therefore, combining **Java visibility design** and **architecture verification** is usually better than relying on either one alone.

## 4. Minimal API Design: Facade in Base Package, Implementation in `internal`

A useful approach is keeping the module's base package relatively small: public interfaces/ports, necessary DTOs, and stable event types. Logic/adapters can stay in internal subpackages.

For example, `orders` exposes a contract:

```java
// src/main/java/com/example/shop/orders/PlaceOrder.java
package com.example.shop.orders;

public interface PlaceOrder {

    String place(
        String orderId, String sku,
        int quantity, long amountCents);
}
```

And an event allowed to be used by other modules:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId,
    String sku,
    int quantity,
    long amountCents) {
}
```

The use case implementing the contract lives inside `orders.internal`:

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(
            String orderId, String sku,
            int quantity, long amountCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU is required");
        }
        if (quantity <= 0 || amountCents <= 0) {
            throw new IllegalArgumentException(
                "Quantity and amount must be positive");
        }
    }
}
```

Later, `PlaceOrderService` will implement `PlaceOrder`. Another module or controller **only injects `PlaceOrder`**, creating no dependency on `orders.internal.PlaceOrderService`.

This provides two benefits:

1. Internal implementations can change without changing the external contract type.
2. Tests can inject the public API while still exercising real internal module logic instead of only mocking a facade.

**Not every class in the base package necessarily has to be used by other modules.** It is the surface that the default model treats as exposed. Therefore, every type placed there should be an intentional decision.

## 5. Public APIs Can Be Events, Not Just Service Interfaces

In a modulith system, a source module often wants to publish events so receiving modules react **without a reverse dependency** on the receiving module's implementation.

`orders.OrderPlaced` is an event API owned by the `orders` module. The `notifications` module can reference this type:

```java
// src/main/java/com/example/shop/notifications/internal/OrderPlacedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // In a real project: call NotificationPort,
        // record status, or emit the appropriate notification.
    }
}
```

This listener snippet illustrates how **the consuming module depends on the source module's public event type**. It does not yet include assertions, notification delivery mechanisms, or complete transaction infrastructure. In a real integration test, you must verify the listener is present, its dependencies are provided, and handling outcomes are asserted.

Note the relationship:

- `notifications → orders`: the receiving module knows the `OrderPlaced` contract.
- `orders` **does not need** to import `notifications.internal.OrderPlacedListener` or directly call `EmailSender` from `notifications`.

Placing `OrderPlaced` inside `orders.internal` would force consumers to depend on an unexposed package. If an event is used across modules, it should sit in the module's API or a named interface designed for events.

### 5.1. Event Contracts Also Carry Semantics

Exposing a record is not enough. Consumers also need to know:

- When is the event published: before or after the order is accepted?
- What unit does `amountCents` represent, and can it be negative?
- Can the event be redelivered on retries?
- When is the listener invoked: in the same transaction, after commit, or asynchronously?
- If the schema evolves, can older consumers continue reading it?

`ApplicationModules.verify()` protects **Java type reference paths** between modules; `PublishedEvents` and integration tests protect the **actual behavior** of events.

## 6. Named Interfaces: Intentionally Exposing a Subpackage

Some modules need multiple distinct API groups. For example, `billing` exposes an API group for authorization while keeping other subpackages internal.

Spring Modulith supports `@NamedInterface` to **expose a subpackage under a specific name**.

Create `package-info.java`:

```java
// src/main/java/com/example/shop/billing/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.billing.api;
```

Then define the contract in that package:

```java
// src/main/java/com/example/shop/billing/api/PaymentAuthorizer.java
package com.example.shop.billing.api;

public interface PaymentAuthorizer {
    boolean authorize(String orderId, long amountCents);
}
```

The name `api` forms the named interface `billing::api` in the module model. It is meaningful for modules that want to restrict precisely which part of the API they are permitted to use.

The implementation can reside at:

```java
// src/main/java/com/example/shop/billing/internal/FixedPaymentAuthorizer.java
package com.example.shop.billing.internal;

import com.example.shop.billing.api.PaymentAuthorizer;
import org.springframework.stereotype.Service;

@Service
public class FixedPaymentAuthorizer implements PaymentAuthorizer {

    @Override
    public boolean authorize(
            String orderId, long amountCents) {
        // Illustrative implementation only; does not call real payment.
        return amountCents > 0;
    }
}
```

**Do not assume a folder named `api` automatically becomes a named interface by architectural intent in every project.** With the declaration above, the annotation in `package-info.java` is the explicit exposure marker.

### 6.1. When Should You Use a Named Interface?

- A module has multiple APIs exposed to different consumer groups.
- You want to separate event APIs (e.g. `billing.events`) from command APIs (e.g. `billing.api`).
- You need `allowedDependencies` to grant access to **a specific slice** of a module.
- You want to avoid crowding too many types into the base package.

### 6.2. When Should You Avoid It?

- Renaming `internal` to `api` just so `verify()` stops failing.
- Exposing repositories, ORM entities, and internal HTTP clients for every module to use directly.
- Creating too many named interfaces without clear consumers or responsibilities.
- Using a named interface to hide a dependency cycle that should be redesigned.

Named interfaces make **contracts clearer**; they do not automatically guarantee runtime communication succeeds.

## 7. Locking Dependency Direction with `allowedDependencies`

Even when `catalog` has a public API, that does not mean every module should always be allowed to call `catalog`. When tighter architecture is needed, Spring Modulith allows declaring constraints on permitted module dependencies.

Example in the `orders` base package:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "billing::api"
    }
)
package com.example.shop.orders;
```

Meaning:

- `orders` may depend on the API surface of `catalog` under the default model.
- `orders` may depend on the `api` named interface of `billing`.
- `orders` cannot freely call `billing`'s internals.
- A new dependency from `orders` to `notifications` not in this list must be reviewed.

Note: the module names `catalog`, `billing`, and the named interface `api` must match the actual module model; do not rely solely on folder spellings in documentation.

**`allowedDependencies` is a source-level/architectural rule, not Spring DI configuration.** It does not create `CatalogLookup`, does not enable `billing` in a `STANDALONE` test, and does not supply a payment provider.

### 7.1. Distinguishing Two Error Types

| Situation | Error Type | Appropriate Fix |
| --- | --- | --- |
| `orders` calls `billing.api.PaymentAuthorizer` but the module test lacks an implementation bean | **Runtime wiring / bootstrap scope** | Mock/fake the port or run the real dependency per test goal |
| `orders` directly calls `billing.internal.FixedPaymentAuthorizer` | **Package contract violation** | Switch to `PaymentAuthorizer` in the named interface |
| `orders` calls `notifications.internal.EmailSender` | **Internal API violation and possible allowed dependencies violation** | Change interaction direction or use an appropriate event/contract |
| `orders` and `billing` depend on each other | **Cyclic architecture** | Redesign dependency direction |
| `PaymentAuthorizer` bean exists but the remote service fails | **Runtime/integration** | Inspect adapter, properties, network/test server |

Do not alter `allowedDependencies` to "fix" a `NoSuchBeanDefinitionException` when the allowed module dependencies are already right. Conversely, do not add `@MockitoBean` to "fix" a direct import into an internal package.

## 8. A Real Use Case Example Complying with Both Contracts

We already have `PlaceOrder` and `OrderPlaced` in `orders`'s public API, `CatalogLookup` in `catalog`'s public API, and `PaymentAuthorizer` in the `billing::api` named interface.

Implementation `PlaceOrderService`:

```java
// src/main/java/com/example/shop/orders/internal/PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.catalog.CatalogLookup;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService implements PlaceOrder {

    private final OrderPolicy policy;
    private final CatalogLookup catalog;
    private final PaymentAuthorizer billing;
    private final ApplicationEventPublisher events;

    public PlaceOrderService(
            OrderPolicy policy,
            CatalogLookup catalog,
            PaymentAuthorizer billing,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.catalog = catalog;
        this.billing = billing;
        this.events = events;
    }

    @Override
    public String place(
            String orderId, String sku,
            int quantity, long amountCents) {

        policy.validate(
            orderId, sku, quantity, amountCents);

        if (!catalog.exists(sku)) {
            throw new IllegalArgumentException(
                "Unknown SKU: " + sku);
        }

        if (!billing.authorize(orderId, amountCents)) {
            throw new IllegalStateException(
                "Payment not authorized");
        }

        events.publishEvent(new OrderPlaced(
            orderId, sku, quantity, amountCents));

        return "PLACED:" + orderId;
    }
}
```

In this code:

1. `orders.internal.PlaceOrderService` implements the **public interface `orders.PlaceOrder`**.
2. The `orders` module itself is allowed to use its own internal implementation classes.
3. Cross-module dependencies go through **`catalog.CatalogLookup`** and **`billing.api.PaymentAuthorizer`**.
4. There are no direct imports of `catalog.internal`, `billing.internal`, or `notifications`.
5. `OrderPlaced` is a public event; consuming modules may import the event type following valid dependency direction.

Intentional architectural relationships:

```mermaid
flowchart TD
    F["orders.PlaceOrder · public API"] --> S["orders.internal.PlaceOrderService"]
    S --> C["catalog.CatalogLookup · public API"]
    S --> B["billing.api.PaymentAuthorizer · named interface"]
    S --> E["orders.OrderPlaced · public event"]
    L["notifications.internal.OrderPlacedListener"] --> E
    C -.-> IC["catalog.internal.InMemoryCatalogLookup"]
    B -.-> IB["billing.internal.FixedPaymentAuthorizer"]
```

The diagram depicts interaction direction and contract relationships; it does not imply every implementation is automatically loaded in `@ApplicationModuleTest`.

## 9. Verifying Package Contracts with `ApplicationModules.verify()`

The most important safeguard is an architecture test independent of a Spring Boot `ApplicationContext`.

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesPublicAndInternalContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Spring Modulith analyzes the application module model of `ShopApplication` and checks the modeled architectural rules, including dependencies crossing internal boundaries or violating declared `allowedDependencies`. The verification also helps detect cyclic relationships between modules.

**There is no need to start PostgreSQL, Kafka, or send HTTP requests** to run this architecture check. It analyzes dependencies in code, not the behavior of external-to-JVM adapters.

### 9.1. Example of a Regression That Must Be Blocked

Initially, `PlaceOrderService` uses:

```java
import com.example.shop.catalog.CatalogLookup;
```

After a refactor, a developer switches it to:

```java
// INTENTIONALLY WRONG: Java code may compile,
// but violates the internal package boundary.
import com.example.shop.catalog.internal.InMemoryCatalogLookup;
```

If the internal class is declared Java-public, the compiler may allow it. The architecture check must serve as a **quality gate blocking this change**.

Do not let it slide by making `catalog.internal` public. Restore the dependency on `CatalogLookup` and let the `catalog` module own its implementation.

### 9.2. What `verify()` Does Not Prove

| What Static Verification Can Protect | What Still Needs Runtime/Integration Tests |
| --- | --- |
| Dependency relationship from `orders` to permitted APIs | Bean `CatalogLookup` is actually registered |
| No dependency on `catalog.internal` implementation | `InMemoryCatalogLookup` or JDBC adapter works properly |
| No module cycles per rules | Transactions and listeners do not deadlock/fail |
| `allowedDependencies` constraints | HTTP provider or database is available |
| Proper use of named interfaces | DTO/event serialization and semantic compatibility |

Stating "`ApplicationModules.verify()` is green so every contract is right" is inaccurate; architecture is only **one layer of evidence**.

## 10. `@ApplicationModuleTest` Verifies Behavioral APIs, Not Architecture Rules

An architecture test checks that `orders` has valid dependencies. However, it does not know whether `PlaceOrderService` validates quantities properly, calls payment accurately, or publishes events with the expected payload.

We need a module behavior test that keeps `PlaceOrderService` and `OrderPolicy` real, replacing only implementations of other modules with mocks:

```java
// src/test/java/com/example/shop/orders/PlaceOrderContractTest.java
package com.example.shop.orders;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class PlaceOrderContractTest {

    @Autowired
    PlaceOrder orders; // Public API type, real implementation.

    @MockitoBean
    CatalogLookup catalog;

    @MockitoBean
    PaymentAuthorizer billing;

    @Test
    void placesOrderAndPublishesEvent(
            PublishedEvents events) {

        given(catalog.exists("SKU-1")).willReturn(true);
        given(billing.authorize("ORD-1", 12000))
            .willReturn(true);

        String result = orders.place(
            "ORD-1", "SKU-1", 2, 12000);

        assertThat(result).isEqualTo("PLACED:ORD-1");

        assertThat(events.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.quantity())
                    .isEqualTo(2);
                assertThat(event.totalCents())
                    .isEqualTo(12000);
            });
    }

    @Test
    void refusesInvalidInputBeforeCallingOtherModules(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("ORD-2", "SKU-1", 0, 12000))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog, billing);
        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }

    @Test
    void doesNotPublishEventWhenPaymentFails(
            PublishedEvents events) {

        given(catalog.exists("SKU-1")).willReturn(true);
        given(billing.authorize("ORD-3", 12000))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-1", 2, 12000))
            .isInstanceOf(IllegalStateException.class);

        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }
}
```

Explanation:

- `@ApplicationModuleTest` in the `orders` package defaults to `STANDALONE`.
- Services and policies **in `orders`'s own internal subpackages** are still bootstrapped as business beans of the target module.
- Mockito beans override `CatalogLookup` and `PaymentAuthorizer` from external modules; there is no need to load real adapters of `catalog`/`billing`.
- The test injects **`PlaceOrder`**, i.e., the API that consumers of the module actually see.
- `PublishedEvents` confirms events were or were not published; it does not automatically confirm the `notifications` listener finished processing.

**Version note:** `@MockitoBean` is available from Spring Framework 6.2 onward; on older Spring Boot stacks you may need `@MockBean`. Spring Boot's `@MockBean` annotation was deprecated as of Boot 3.4. Choose the API matching your project's Spring Boot/Spring Modulith version.

Mocking cross-module APIs does not make package rules meaningless. It simply isolates **the behavior of the `orders` module** from other implementations when testing at the unit/module level.

## 11. Internal Packages Are Still Bootstrapped in That Module's Own Module Test

This is a very common misconception: "`internal` means Spring skips that bean."

In practice, in this design:

```text
orders/
├── PlaceOrder.java                   // API contract
├── OrderPlaced.java                  // public event
└── internal/
    ├── PlaceOrderService.java        // @Service, real bean
    └── OrderPolicy.java              // @Component, real bean
```

`PlaceOrderService` and `OrderPolicy` belong to **application module `orders`**. An `@ApplicationModuleTest` testing `orders` typically needs those very beans created to execute the use case. "Internal" only describes **permitted accessibility from other modules**, not an `@Profile` mechanism or exclude filter.

Conversely, `catalog.internal.InMemoryCatalogLookup` is internal to the `catalog` module. In an `orders` test under `STANDALONE`, that implementation is generally **outside the bootstrapped business module scope**, even though its Java type is `public`.

| Component in `orders` Test | Expectation |
| --- | --- |
| `orders.PlaceOrder` | Injected API, implementation belongs to `orders` |
| `orders.internal.PlaceOrderService` | Real bean of the target module |
| `orders.internal.OrderPolicy` | Real bean of the target module |
| `catalog.CatalogLookup` | Can be supplied via mock/test fake |
| `catalog.internal.InMemoryCatalogLookup` | Not automatically loaded in `STANDALONE` |
| `billing.internal.FixedPaymentAuthorizer` | Not automatically loaded in `STANDALONE` |
| `ApplicationEventPublisher` | Spring Framework infrastructure present in context |
| `notifications.internal.OrderPlacedListener` | Not automatically loaded when `notifications` is out of scope |

Factors such as `@Import`, `@TestConfiguration`, custom component scanning, bean overrides, and auto-configuration can alter actual beans. The table describes **a normal test setup**, not an absolute guarantee across all applications.

## 12. Package Contracts and Dependency Contracts Are Two Different Checks

A module might only use public APIs yet still depend on **the wrong module**.

For example, `orders` calls `marketing.NewsletterSender` (assumed to sit directly in `marketing`'s public base package). Both Java visibility and Spring Modulith API exposure for that type may be valid under default conventions. Yet if `orders` is only permitted to depend on `catalog` and `billing::api`, the new relationship still violates `allowedDependencies`.

We need to check both:

1. **Accessed surface:** public/base package, named interface, or internal?
2. **Permitted target:** is the source module allowed to depend on that target module/named interface?

```mermaid
flowchart TD
    A["orders imports a type"] --> B{"Is type in an exposed API?"}
    B -->|No| C["Violates public/internal contract"]
    B -->|Yes| D{"Permitted by allowedDependencies?"}
    D -->|No| E["Violates module dependency contract"]
    D -->|Yes| F["Valid at the modeled architectural level"]
    F --> G["Still must test runtime behavior"]
```

"Type in public API" is a necessary condition, **not a sufficient one** when an allowed dependency list is enforced.

## 13. Package Contracts Also Cover Types in Method Signatures

Some APIs look public on the outside yet **leak implementation types** in method signatures:

```java
// ANTI-PATTERN: interface in catalog's API package
// but return type resides in internal.
package com.example.shop.catalog;

import com.example.shop.catalog.internal.CatalogRowEntity;

public interface CatalogService {
    CatalogRowEntity findOne(String sku);
}
```

This snippet is an **anti-pattern example** and assumes `CatalogRowEntity` is a public Java class inside `catalog.internal`. If a consuming module wants to use the result, it has to know the internal ORM entity. That creates coupling even though the outer interface lives in the public base package.

Replace it with a JPA-independent contract DTO:

```java
// src/main/java/com/example/shop/catalog/ProductSummary.java
package com.example.shop.catalog;

public record ProductSummary(
    String sku,
    String displayName,
    boolean available) {
}
```

```java
// src/main/java/com/example/shop/catalog/ProductReader.java
package com.example.shop.catalog;

import java.util.Optional;

public interface ProductReader {
    Optional<ProductSummary> findOne(String sku);
}
```

**Distinction:** `ProductSummary` belongs to the `catalog` module but is an API type; the JPA entity can remain inside `catalog.persistence`. Mapping from entity to DTO is `catalog`'s internal responsibility.

### Other Places That Can Leak Internals

- Parameter types and return types of public methods.
- Generic types such as `List<InternalEntity>`.
- Exception types that consumers must catch or interpret.
- Annotations or constants forcing consumers to import internals.
- Event payloads using an internal type.
- Callback APIs accepting or returning infrastructure implementations.

`ApplicationModules.verify()` can detect many cross-boundary Java type dependencies, yet **evaluating the semantic stability** of DTOs, exceptions, and events still requires review alongside behavioral tests.

## 14. Data Ownership: The `internal` Package Is Not Just Naming

Suppose `catalog.persistence.CatalogRepository` and `catalog.persistence.CatalogRowEntity` sit under an internal subpackage. If the `orders` module directly imports `CatalogRepository` to update inventory, it is:

1. Depending on `catalog`'s schema and implementation.
2. Bypassing validation/invariants owned by `catalog`.
3. Easily creating transaction coupling between two modules.
4. Turning an internal schema change into a cross-module breaking change.

`catalog`'s public API can offer a use case such as `InventoryReservation`, or publish events and coordinate by design. There is no need to expose the repository.

### 14.1. Architecture Checks Do Not Replace SQL Checks

For example, `orders` uses `JdbcTemplate` with a SQL string to update the `catalog_products` table without importing any `catalog` class. Java type-based dependency analysis may **not recognize that data ownership was violated**:

```java
// Anti-pattern example inside the orders module:
jdbcTemplate.update(
    "UPDATE catalog_products SET stock = stock - 1 WHERE sku = ?",
    sku);
```

To protect data contracts, beyond `ApplicationModules.verify()`, you may also need:

- Repository/schema ownership reviews.
- Integration tests with a real database and transaction constraints.
- Database permissions, schema separation, or additional rules where applicable.
- Checks for migrations, SQL, JPA mappings, and data consistency.

Merely mocking `CatalogRepository` with Mockito proves none of these rules.

## 15. Event APIs: Public in Source Yet Potentially Breaking at Runtime

With `orders.OrderPlaced`, the `notifications` consumer can compile when sharing the same source version. However, if the event is externalized over a broker, out-of-JVM consumers may run a different version.

Changes that must be treated as contract changes:

| Change | Risk |
| --- | --- |
| Renaming the event or public package | Java consumers can no longer reference it |
| Renaming/removing a field in the record | Consumer deserialization/logic breaks |
| Changing `amountCents` semantics to another unit | Wrong monetary amounts even though code compiles |
| Publishing the event before payment is accepted | Listeners notify for unaccepted orders |
| Non-idempotent consumer | Retries/duplicate events can send emails twice |

`@ApplicationModuleTest` with `PublishedEvents` verifies publication conditions and payloads. A separate integration test must verify the actual listener, transactions/async behavior, and deserialization when needed. When using a broker, serialization and versioning contracts must be tested against the real transport format.

**Do not assume that because an event was published, the listener finished processing.** Spring Modulith Test can use `Scenario` to check completion conditions with timeouts in corresponding listener tests.

## 16. Migration: Moving from "Every Class Public" to Clear Module APIs

A legacy codebase might contain the following package:

```text
com.example.shop.catalog
├── CatalogService.java
├── CatalogRepository.java
├── CatalogEntity.java
├── CatalogRestClient.java
├── CatalogDTO.java
└── CatalogScheduler.java
```

If everything sits directly in the base package, the default model may treat too many types as the **API surface**. A sustainable approach is classifying by responsibility rather than bulk-renaming packages:

| Type | Suggested Location |
| --- | --- |
| Use case interface needed by other modules | `catalog.CatalogLookup` |
| Contract DTO/record | `catalog.ProductSummary` |
| Domain event used by other modules | `catalog.ProductChanged` or a named interface for events |
| Service implementation | `catalog.internal.CatalogLookupService` |
| JPA entities and repositories | `catalog.persistence` (internal) |
| HTTP clients, Kafka adapters | `catalog.integration` or `catalog.internal.adapter` |
| Scheduled jobs running only inside the module | `catalog.internal.job` |

Safe migration workflow:

1. **Inventory actual dependencies:** which modules are importing types in `catalog`?
2. **Identify contracts that must remain stable:** use cases, DTOs, and events.
3. **Move implementations into internal** or narrow visibility where appropriate.
4. **Update consumers** to depend on interfaces/DTOs instead of entities/adapters.
5. **Declare named interfaces** for sub-APIs that genuinely need to be exposed.
6. **Add `allowedDependencies`** once dependency directions are agreed upon.
7. **Run `ApplicationModules.verify()`** to surface remaining violations.
8. **Run module behavior/integration tests** to catch runtime regressions caused by bean scanning/configuration changes.
9. **Perform compatible multi-step migrations** if public APIs, events, or schemas require phased changes.

One pitfall to avoid: moving classes out of the base package into `internal` while forgetting that Spring Data entity/repository scanning, `@Import`, or test configurations rely on package paths. The architecture test may pass while application/test contexts fail because beans are no longer registered properly. Both static and runtime checks are required.

## 17. Boundaries of the Java Compiler, Spring Modulith, and Runtime

| Check | Can Catch | Cannot Automatically Catch |
| --- | --- | --- |
| Java compiler/package-private | Importing non-public classes from another package; type signature mismatches | Java-public implementations accessed from another module |
| `ApplicationModules.verify()` | Module boundary violations, internal package access, allowed dependency violations, modeled cycles | Wrong business logic, string SQL queries, or lost broker connections |
| `@ApplicationModuleTest` | Bean wiring in scope and behavior matching assertions | All static architectural dependencies without `verify()` |
| `@DataJpaTest`/JPA integration | Mappings, repositories, queries, transactions per test | System-wide package architecture |
| Event/adapter integration tests | Listeners, serialization, messaging per scenario | All internal import paths in source code |

Do not expect a single tool to guard the entire contract. **Combining them properly** is the core of verification & testing.

## 18. CI Quality Gates: Preventing Public/Internal Contract Drift

A pipeline can separate three verification layers:

1. **Architecture:** run `ModuleArchitectureTest` with `ApplicationModules.verify()` on every relevant code change.
2. **Module behavior:** run `@ApplicationModuleTest` on critical modules; real services/policies, proper mocks/fakes for external module APIs.
3. **Integration contracts:** run repository/JPA, event listener, web, messaging, and selected cross-module use cases with appropriate test infrastructure.

```text
Pull request
  ├── Compile + unit tests
  ├── ModuleArchitectureTest
  │     └── ApplicationModules.verify()
  ├── PlaceOrderContractTest
  │     └── @ApplicationModuleTest, PublishedEvents
  └── Critical adapter contracts

Integration / pre-release
  ├── JPA + migration + database tests
  ├── Event consumer / messaging tests
  └── High-risk cross-module flows
```

Not every project needs the same integration test cadence, but the architecture gate and core behavior tests should belong to the **mandatory verification path** rather than only manual runs.

### 18.1. What Should Code Review Look For?

- A new `import ...internal...` from another module.
- Public interfaces returning internal DTOs/entities.
- Adding `@NamedInterface` solely to make a violation disappear.
- Adding module names to `allowedDependencies` without explaining the use case.
- A public event type moved into an unexposed subpackage.
- Another module's repository injected directly into a service.
- Changing base packages or module detection rules.
- Tests raising `BootstrapMode` or importing broad production configurations just to avoid missing beans.
- Architecture tests removed from the pipeline or disabled.

A good outcome is not "banning" every package, but ensuring every public access path has a reason, a contract, and matching tests.

## 19. Diagnosing Common Errors

| Symptom | Root Cause to Check | Appropriate Action |
| --- | --- | --- |
| `verify()` reports dependency on `catalog.internal` | Consumer imports internal implementation/DTO | Switch to proper public API or named interface |
| `verify()` reports disallowed dependency | `allowedDependencies` forbids that dependency direction | Redesign interaction direction or intentionally update contract |
| Java compiler reports class is not public | Package-private class referenced from another package | Use public API; do not simply widen internal visibility |
| `@ApplicationModuleTest` lacks `CatalogLookup` | `STANDALONE` does not load other modules' implementations | `@MockitoBean`/fake, or appropriate integration mode |
| `orders` test cannot find `PlaceOrderService` | Component scan/profile/bean conditions of target module | Check stereotype annotations, package location, and config |
| `PaymentAuthorizer` is mocked yet test logic fails | Mock only simulates collaborator; service/policy has a bug | Keep target module implementation real; add assertions |
| JPA integration test fails after moving packages | Entity/repository scan or mapping broken | Check Spring Data/JPA config and migrations |
| `PublishedEvents` has event but listener does not run | Consumer outside module scope, transaction/async | Test real listener with completion conditions |
| CI passes yet out-of-JVM consumer fails deserialization | Only Java-level event checks exist | Add schema/serialization compatibility tests |

### 19.1. A Short Debugging Workflow

1. **Where does the failure originate?** Compile, architecture verify, bean bootstrap, or runtime assertion?
2. **Which module owns the used type?** Public base, named interface, or internal?
3. **Is the dependency direction allowed?** Read `allowedDependencies` or the module model.
4. **Does the runtime bean need to be real?** Choose mock/fake for behavior; real adapter for integration.
5. **What is the ripple effect?** Events/DTOs/schemas, listeners, persistence, and CI.
6. **Is there a counterexample test?** Boundary violations must turn architecture tests red; logic changes must turn behavior tests red.

## 20. Case Study Exercise: Redesigning a Leaky Boundary

### Problem Statement

The `orders` module currently has this code:

```java
// Current code idea, intentionally violating module boundaries.
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.InMemoryCatalogLookup;

class CheckoutFacade {

    private final InMemoryCatalogLookup catalog;

    CheckoutFacade(InMemoryCatalogLookup catalog) {
        this.catalog = catalog;
    }

    boolean canCheckout(String sku) {
        return catalog.exists(sku);
    }
}
```

After a `catalog` refactor switches the implementation from in-memory to JDBC, `orders` tests start failing. The development team proposes:

- Exposing `catalog.internal` as a named interface.
- Using `@Import` on the old implementation in `orders` tests.
- Switching all `@ApplicationModuleTest` suites to `ALL_DEPENDENCIES`.

### Analysis

None of the three proposals addresses the root cause when `orders` only needs to **know whether a SKU exists**.

Better approach:

1. Use the already exposed `catalog.CatalogLookup` contract.
2. Update `CheckoutFacade`'s constructor to accept `CatalogLookup`.
3. In `STANDALONE` module tests, use `@MockitoBean CatalogLookup` or an intentional fake.
4. Test the real JDBC adapter inside the `catalog` module with a test database.
5. Run `ApplicationModules.verify()` in CI to forbid regressions importing `catalog.internal`.
6. Expand bootstrap scope only when an actual integration scenario requires both modules.

A module should not need to know whether an implementation uses JDBC, HTTP, or in-memory storage. That is the **benefit of public/internal package contracts**.

## 21. Self-Check Exercises

The `shop` application has modules `orders`, `catalog`, `billing`, and `notifications`. `orders` is permitted to depend on `catalog` and `billing::api`; `billing.api` is declared with `@NamedInterface("api")`.

1. Is a class declared Java `public` inside `catalog.internal` automatically a public API of the `catalog` module?
2. Why should `orders` inject `CatalogLookup` instead of `InMemoryCatalogLookup`?
3. Can a class inside `orders.internal` be a real Spring bean in an `@ApplicationModuleTest` of `orders`?
4. Is package `billing.api` automatically a named interface merely because the folder is named `api`?
5. Why is it necessary to check both API exposure and `allowedDependencies`?
6. What is wrong with `orders` returning `catalog.internal.CatalogRowEntity` from a public method?
7. Does `@ApplicationModuleTest(STANDALONE)` missing `PaymentAuthorizer` prove an architectural violation?
8. Which test should detect `orders` directly importing `billing.internal.PaymentGatewayAdapter`?
9. Does `PublishedEvents` prove that the `notifications` listener processed the event?
10. When does using `DIRECT_DEPENDENCIES` make more sense than mocking `CatalogLookup`?
11. Why might `JdbcTemplate` containing SQL that updates another module's table slip past Java-type-based dependency analysis?
12. If `PlaceOrderService` is moved from the base package to `orders.internal`, what might impact DI, tests, and consumers?
13. Should `@NamedInterface` expose a JPA repository just so another module can call it faster?
14. If two modules call each other through public APIs, what problem can Spring Modulith still report?
15. When migrating a base package that contains entities, DTOs, and service implementations together, what is the first step?
16. Is a green architecture test enough to prove event schemas are compatible with an older Kafka consumer?
17. Why does mocking `PlaceOrderService` make the `orders` contract test lose its value?
18. In CI, why must both `ApplicationModules.verify()` and module/integration tests run?

**Suggested answers:** (1) No, Java visibility differs from Modulith API exposure; (2) reduces coupling to implementations; (3) yes, because internals of the target module itself remain in scope; (4) no, an explicit exposure mechanism is required; (5) a public API is not enough if that module is not in the allowed dependency list; (6) leaks entity/implementation types; (7) no, it may simply be a missing bean in the bootstrap scope; (8) `ApplicationModules.verify()`; (9) no, event publication differs from listener completion; (10) when you need to run real implementations of directly depended-upon modules; (11) SQL strings do not necessarily create Java type dependencies on that module; (12) component registration, type import sites, and test configs must be checked; (13) generally no, expose appropriate use-case/query APIs/DTOs instead; (14) dependency cycles or allowed-dependencies violations; (15) inventory consumers and identify contracts that must stay stable; (16) no, serialization/schema/consumer tests are needed; (17) it only exercises a mock stub rather than running the real service; (18) static and runtime checks guard against different failure classes.

## 22. Checklist Before Accepting a Package Change

- [ ] Each application module's base package has an intentional public API surface.
- [ ] Implementations, JPA repositories/entities, HTTP clients, and helpers that need no exposure live in internal subpackages.
- [ ] Java `public` on an internal class is not mistaken for permission to use it from another module.
- [ ] When subpackage exposure is needed, an explicit named interface is created via `package-info.java` or a compatible mechanism.
- [ ] `allowedDependencies` accurately reflects permitted module/named interface dependencies.
- [ ] No cross-module imports reach into internal packages.
- [ ] Public interfaces do not leak internal types in parameters, return types, generics, or event payloads.
- [ ] No unjustified dependency cycles exist between application modules.
- [ ] An architecture test calls `ApplicationModules.verify()` and serves as a mandatory quality gate.
- [ ] `@ApplicationModuleTest` keeps the target module's implementation real; external module APIs are mocked/faked as needed.
- [ ] When moving packages, component scanning, JPA entity/repository scanning, test configuration, and profile annotations have been checked.
- [ ] Public event types, DTOs, and schemas are compatibility-tested when modified.
- [ ] Database/HTTP/messaging integration tests cover the adapters that need protection.
- [ ] APIs are not widened and dependencies are not added just to make tests green without an architectural decision.

**Remember:** a **public package** is a stability promise to other modules; an **internal package** is the right to change implementations without dragging consumers along. In Spring Modulith, `ApplicationModules.verify()` protects that promise at the code dependency level, `@ApplicationModuleTest` protects module logic through its API within an intentional bootstrap scope, and data/event/integration tests protect runtime semantics. When all three verification layers stand in the CI quality gate, module boundaries truly become an enforceable contract.
