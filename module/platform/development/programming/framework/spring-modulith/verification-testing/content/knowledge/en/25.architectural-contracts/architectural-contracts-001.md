# Which Contracts Need to Be Verified at the Module Level?

## 1. An "Architectural Contract" Is More Than an Interface Signature

When migrating a Spring Boot application to Spring Modulith, we usually start by splitting packages into application modules: `orders`, `catalog`, `payments`, `notifications`. However, having those packages does not guarantee that the system has durable boundaries. The `orders` module can still directly import an internal repository of `catalog`, the `payments` module can call back into `orders` and create a dependency cycle, or renaming an event field can break the consuming module.

A **module-level contract** is the set of commitments a module makes and must uphold while evolving independently from other modules. The key commitments include:

1. **Dependency boundaries:** which module is allowed to call which module, and in what direction?
2. **API surface:** which types, packages, and named interfaces are allowed to be referenced from outside?
3. **Behavioral contract:** when receiving a command or responding through an API, what does the module guarantee regarding outcomes, errors, and business invariants?
4. **Event contract:** which events are published, under what conditions, and which payload and handling rules are stable?
5. **Data and transaction contract:** which module owns the data; which operations must be consistent or participate in a transaction?
6. **Adapter/integration contract:** do HTTP, database, messaging, or external services produce the right observable results?
7. **Test operations contract:** which test suite runs in CI to prevent changes from breaking the commitments above?

The **Architectural contracts** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module focuses on building verifiable contracts. We will use `ApplicationModules` and dependency rules to protect the design; use `@ApplicationModuleTest`, event tests, database tests, and integration tests to protect behavior; and finally assemble them into a CI quality gate.

**Key principle:** every contract needs a **suitable verification mechanism**. `ApplicationModules.verify()` is very strong for inter-module dependencies, but it does not prove that SQL returns the right inventory count. Conversely, a green integration test does not automatically guarantee that production source code does not import another module's internal package.

## 2. Map of Contracts Worth Verifying

| Contract Group | Verification Question | Primary Evidence | Limitations |
| --- | --- | --- | --- |
| **Dependency direction** | Are there dependency cycles or disallowed relationships? | `ApplicationModules.verify()` | Does not execute business logic |
| **API and internal** | Do external modules access hidden implementation parts? | Module model, API/named interface, `verify()` | Does not know if runtime responses are right or wrong |
| **Allowed dependencies** | Is `orders` only allowed to depend on `catalog` and a `payments` API? | `@ApplicationModule(allowedDependencies = ...)` + `verify()` | Does not prevent every dynamic interaction via reflection/network |
| **Behavioral API** | Given valid/invalid data, what does the service return? | `@ApplicationModuleTest`, business assertions | Mocks may skip production adapters |
| **Events** | Which events are published, with what payload, and when? | `PublishedEvents`; listener/integration tests | An event being published differs from it being processed |
| **Data/transactions** | Which module owns which tables; are queries and transactions right? | JPA/repository integration tests, ownership review | `verify()` does not replace SQL tests |
| **HTTP/messaging** | Do requests or messages match the contract? | `MockMvc`, test broker/container, schema tests | Does not automatically guarantee static dependencies |
| **CI** | Does a contract-breaking change block merging? | Mandatory test suite running in the pipeline | Scope and assertions must be properly maintained |

There is no need to turn every row into a single standalone test. One contract may require combining static checks and runtime tests, while a single test may verify several aspects of the same use case.

## 3. Running Example: A Modulith E-Commerce Application

Suppose the application has the following structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java              // dependency constraints
│   ├── OrderApplicationService.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderPolicy.java
├── catalog/
│   ├── CatalogLookup.java             // API in the module base package
│   └── internal/
│       └── JdbcCatalogLookup.java
├── payments/
│   ├── api/
│   │   ├── package-info.java          // named interface "api"
│   │   └── PaymentAuthorizer.java
│   └── internal/
│       └── RemotePaymentAuthorizer.java
└── notifications/
    └── OrderPlacedListener.java
```

With the common organization convention, `orders`, `catalog`, `payments`, and `notifications` are application modules because they reside in direct subpackages of the root package `com.example.shop`. Module detection settings can be customized; in a real project, you must inspect the model detected by Spring Modulith.

We want to establish several contracts:

- `orders` is allowed to use the public API `CatalogLookup` of `catalog`.
- `orders` is allowed to use the `payments::api` named interface, not the remote implementation inside `payments.internal`.
- `orders` must not import `catalog.internal` or `payments.internal`.
- `payments` must not call back into `orders` so as to avoid dependency cycles.
- `orders` publishes `OrderPlaced` when a valid order has been accepted.
- `notifications` can react to the event, but a notification failure must not silently change the meaning of placing an order if the use case is designed around asynchronous processing.
- Repositories and schemas owned by each module are verified in appropriate persistence tests.

```mermaid
flowchart LR
    O["orders"] -->|public API| C["catalog"]
    O -->|payments::api| P["payments"]
    N["notifications"] -->|consume OrderPlaced contract| O
    C -. internal .-> CI["JdbcCatalogLookup"]
    P -. internal .-> PI["RemotePaymentAuthorizer"]
    O -.->|forbidden| CI
    O -.->|forbidden| PI
```

The two "forbidden" arrows are what we want to **block via architecture verification**; the event arrow shows that the consuming module depends on the source module's public event type, not that the source module must load the listener when tested in isolation.

## 4. First Contract: Which Module Can See Which API?

### 4.1. Public Packages and Internal Packages

Under the common default application module model, types directly inside the **module base package** form the API surface that other modules may reference; ordinary subpackages are considered internal, unless explicitly exposed via mechanisms such as named interfaces.

For example, `CatalogLookup` in the `catalog` base package:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean exists(String sku);
}
```

Implementation:

```java
// src/main/java/com/example/shop/catalog/internal/JdbcCatalogLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.stereotype.Service;

@Service
public class JdbcCatalogLookup implements CatalogLookup {

    @Override
    public boolean exists(String sku) {
        // Production code needs a repository/JDBC and real error handling.
        // This is only an illustrative value for the contract lesson.
        return "SKU-1".equals(sku);
    }
}
```

The implementation class is declared `public` so that Java allows referencing it at the language level. However, **`public` in Java does not mean public API in Spring Modulith**. If the `orders` module imports `com.example.shop.catalog.internal.JdbcCatalogLookup`, that access can still violate module boundaries checked by `ApplicationModules.verify()`.

The safe choice: `orders` depends on `CatalogLookup` and lets `catalog` manage its own implementation. When switching from JDBC to HTTP, external modules do not need to change just because the adapter class name changed.

### 4.2. Named Interfaces: Intentionally Exposing a Subpackage

Not every API has to live directly in the base package. Spring Modulith allows exposing a subpackage as a **named interface**.

For example, the `com.example.shop.payments.api` package:

```java
// src/main/java/com/example/shop/payments/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.payments.api;
```

And the contract:

```java
// src/main/java/com/example/shop/payments/api/PaymentAuthorizer.java
package com.example.shop.payments.api;

public interface PaymentAuthorizer {
    boolean authorize(String orderId, long amountCents);
}
```

The named interface `api` is a name **chosen by the project**, not a mandatory keyword. Exposing a subpackage via a named interface is a design decision: types belonging to this surface are treated as a contract that external modules can use according to dependency rules.

You should not mark all of `payments.internal` as a named interface just to bypass architecture errors, because doing so exposes adapters that should remain independent.

### 4.3. API Contracts Also Have a Semantic Aspect

Even when the Java interface does not change, behavior can still break the contract:

- `CatalogLookup.exists("SKU-1")` used to return `false` for a nonexistent SKU, but after a refactoring it throws a different exception.
- `PaymentAuthorizer.authorize(...)` changes from returning `false` for a declined transaction to throwing an exception that callers do not handle.
- A method that used to be idempotent now creates two charges on retry.
- A `null`/blank case that used to be accepted no longer works without clear migration or validation rules.

`ApplicationModules.verify()` does not detect every semantic change; dedicated behavioral/contract tests are needed on the API and critical implementations.

## 5. Second Contract: Restricting Allowed Dependencies

Having a public API does not mean every module is allowed to depend on it. Spring Modulith lets you declare `allowedDependencies` in an application module's metadata.

Example `package-info` of the `orders` module:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "payments::api"
    }
)
package com.example.shop.orders;
```

In this example:

- `catalog`: allows depending on the public API surface of the `catalog` module.
- `payments::api`: only allows depending on the `api` named interface of `payments`.
- `notifications` is not in the list: `orders` must not create a direct code dependency on that module.
- A direct import of `payments.internal.RemotePaymentAuthorizer` does not become valid even though `payments::api` is declared.

The names in `allowedDependencies` must match the module names and named interfaces actually recognized by Spring Modulith. Do not infer module names from folder names if the project has customized module detection or renamed modules.

**Distinction note:** `allowedDependencies` is a rule about **architectural dependencies**, not a switch controlling how many Spring beans are bootstrapped. Even when a dependency is allowed, `@ApplicationModuleTest` in `STANDALONE` mode can still lack the real implementation and require a mock/fake or expanding the bootstrap mode.

### Two Violation Examples for Review

**Violation 1 — bypassing the API:**

```java
// Anti-pattern illustration snippet:
import com.example.shop.catalog.internal.JdbcCatalogLookup;

// Even though this class is public in Java, orders should not
// directly depend on catalog's internal adapter.
```

**Violation 2 — calling a disallowed module:**

```java
// Anti-pattern illustration snippet inside orders:
import com.example.shop.notifications.EmailDispatchService;

// If orders is only allowed to depend on catalog and payments::api,
// this relationship violates allowedDependencies.
```

The two examples above only illustrate import lines to highlight violations, not complete Java files. Remediation should begin by **adjusting the interaction direction**, for example publishing `OrderPlaced` instead of directly calling `EmailDispatchService` in the `notifications` module.

## 6. Third Contract: No Dependency Cycles

Suppose `orders` calls `payments` to authorize a payment. If `payments` then imports `orders.OrderApplicationService` to update the order, we create a cycle:

```mermaid
flowchart LR
    O["orders"] -->|authorize payment| P["payments"]
    P -->|callback direct to OrderService| O
```

Circular dependencies make modules difficult to develop and test independently:

- Changing one module's API easily forces changes in the other module.
- The dependency graph loses clear directionality.
- Transaction boundaries, bean lifecycles, and business responsibilities become harder to understand.
- Module tests may have to bootstrap many unrelated dependencies without clear intent.

`ApplicationModules.verify()` checks the dependency rules of the module model, including detecting invalid dependency cycles between application modules.

**Do not resolve a cycle merely by switching to `@Lazy` or using `ObjectProvider` just to let Spring start up.** Those techniques change injection timing; they do not turn a two-way code dependency into a good modulith design.

Design directions to consider:

1. One module orchestrates the business flow while the other module only exposes the necessary API.
2. Publish an event from the source module and let the consuming module react, if latency/eventual consistency fits.
3. Intentionally extract an independent contract if both modules need a shared concept with clear ownership.
4. Adjust dependency direction so one module does not need to know the internal implementation or service of the other.

Events are not a "workaround" to sneak in new coupling: payload, idempotency, transactions, and ownership remain contracts that must be verified.

## 7. Writing Automated Architecture Verification

With a Spring Boot class in the root package:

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

Create a JUnit test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesArchitecturalContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test analyzes the application module model and verifies the rules supported by Spring Modulith, such as valid dependency relationships, avoiding internal API access, and declared `allowedDependencies` constraints. It **does not need to start a full Spring Boot `ApplicationContext`** to run services or connect to PostgreSQL or Kafka.

### What Happens When Someone Refactors Incorrectly?

If a developer edits `OrderApplicationService` to directly import `payments.internal.RemotePaymentAuthorizer`, the architecture test must catch the boundary violation against the module model. If a new `marketing` module appears and `orders` imports its service while `allowedDependencies` does not permit it, the check must also block that change.

However, **do not rely solely on architecture tests to prove contracts are sufficient**. They cannot tell whether calling `PaymentAuthorizer` actually charges once or twice, whether an event is sent before or after commit, or whether a JPA mapping is missing a column.

## 8. Writing a Use Case to Test Module Behavior Through Its API

We define the public event of `orders`:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId,
    String sku,
    int quantity,
    long totalCents
) {}
```

Internal policy:

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(
            String orderId, String sku,
            int quantity, long totalCents) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        if (totalCents <= 0) {
            throw new IllegalArgumentException(
                "Total must be positive");
        }
    }
}
```

The `orders` service uses the public API of `catalog` and the `payments::api` named interface:

```java
// src/main/java/com/example/shop/orders/OrderApplicationService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import com.example.shop.orders.internal.OrderPolicy;
import com.example.shop.payments.api.PaymentAuthorizer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderPolicy policy;
    private final CatalogLookup catalog;
    private final PaymentAuthorizer payments;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            OrderPolicy policy,
            CatalogLookup catalog,
            PaymentAuthorizer payments,
            ApplicationEventPublisher events) {

        this.policy = policy;
        this.catalog = catalog;
        this.payments = payments;
        this.events = events;
    }

    public String place(
            String orderId, String sku,
            int quantity, long totalCents) {

        policy.validate(orderId, sku, quantity, totalCents);

        if (!catalog.exists(sku)) {
            throw new IllegalArgumentException(
                "Unknown SKU: " + sku);
        }

        if (!payments.authorize(orderId, totalCents)) {
            throw new IllegalStateException(
                "Payment authorization declined");
        }

        events.publishEvent(new OrderPlaced(
            orderId, sku, quantity, totalCents));

        return "PLACED:" + orderId;
    }
}
```

The behavioral contract of this use case is:

- Invalid order ID, SKU, quantity, or total → throw `IllegalArgumentException` **before calling external collaborators**.
- SKU not in catalog → reject order placement; do not invoke payment.
- Payment declined → do not publish `OrderPlaced`.
- Payment authorized → return confirmation code and publish the exact `OrderPlaced`.

This is the contract **at the API boundary of `orders`**. It can be verified with a small module test without accessing `catalog`'s real database or the production payment gateway.

## 9. Testing Behavioral Contracts with `@ApplicationModuleTest`

A test in package `com.example.shop.orders`:

```java
// src/test/java/com/example/shop/orders/OrdersContractTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import com.example.shop.payments.api.PaymentAuthorizer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verify;

@ApplicationModuleTest
class OrdersContractTest {

    @Autowired
    OrderApplicationService orders;

    @MockitoBean
    CatalogLookup catalog;

    @MockitoBean
    PaymentAuthorizer payments;

    @Test
    void placesValidOrderAndPublishesItsEvent(
            PublishedEvents events) {

        given(catalog.exists("SKU-1")).willReturn(true);
        given(payments.authorize("ORD-1", 12000))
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

        verify(catalog).exists("SKU-1");
        verify(payments).authorize("ORD-1", 12000);
    }

    @Test
    void doesNotCallOtherModulesWhenQuantityIsInvalid(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("ORD-2", "SKU-1", 0, 12000))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog, payments);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void neverPublishesOrderWhenPaymentDeclines(
            PublishedEvents events) {

        given(catalog.exists("SKU-1")).willReturn(true);
        given(payments.authorize("ORD-3", 12000))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-1", 2, 12000))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("declined");

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

**Notable design points:**

1. `@ApplicationModuleTest` defaults to `STANDALONE` bootstrap for `orders`; the test class package must belong to the target module.
2. `OrderApplicationService` and `OrderPolicy` are **real beans** of the module under verification.
3. `@MockitoBean` provides mocked beans for the APIs of `catalog` and `payments`; there is no need to load their JDBC/HTTP implementations.
4. Assertions focus on return values, exceptions, *not* publishing invalid events, and the payload of valid events.
5. `verify(...)`/`verifyNoInteractions(...)` only supplement interaction verification; they do not replace business assertions.

`@MockitoBean` belongs to Spring Framework 6.2+ and is used with compatible Spring Boot/Spring Modulith stacks. Older projects may need Spring Boot's `@MockBean` instead; that annotation was deprecated in Boot 3.4. Choose the API appropriate for your version.

This test proves the **behavioral contract of `orders` when collaborators return simulated results**. It does not yet test `catalog`'s queries, real charges from `payments`, or the `notifications` listener.

## 10. Four Verification Levels to Place Side by Side

```mermaid
flowchart TD
    A["Static architecture verification"] --> B["Module behavior test"]
    B --> C["Adapter/consumer integration tests"]
    C --> D["Selected cross-module scenarios"]
    A -.-> E["CI quality gate"]
    B -.-> E
    C -.-> E
    D -.-> E
```

### Level 1 — Structural Verification

`ApplicationModules.verify()` answers whether the dependency graph and API boundaries conform to modulith rules. It runs fast and should always be in CI.

### Level 2 — Module Behavioral Contract Testing

`@ApplicationModuleTest` keeps real business beans and mocks/fakes external modules that do not need to be exercised. Tests verify:

- validation rules and errors;
- return values;
- calls to required APIs;
- published or non-published events;
- how the module behaves when collaborators decline or fail.

### Level 3 — Adapter and Consumer Testing

Tests the parts that Level 2 mocks intentionally skipped:

- SQL/JPA repositories/transactions and migrations;
- HTTP mappers/serializers;
- event listeners and transaction synchronization;
- message broker producers/consumers;
- remote gateways against test servers.

### Level 4 — Selected Cross-Module Flow Testing

Select critical scenarios where multiple modules must collaborate for real. For example, placing an order successfully leads to consistent payment records and notification events per business requirements. A broader context needs databases, brokers, or service stubs with intentional fixtures.

**You do not need to turn every module test into an end-to-end test.** Each level protects one category of contract and avoids unnecessary duplicate cost.

## 11. What Does an Event Contract Include?

In Spring Modulith, events are often the coordination mechanism so that the publishing module does not have to know the consuming module's implementation. However, moving from direct calls to events **does not make the contract disappear**; it shifts the contract to the message and handling timing.

For `OrderPlaced`, at least the following should be defined:

| Contract Component | Question to Decide | How to Verify |
| --- | --- | --- |
| **Publication condition** | Published only after the order is accepted? | Module tests for success/failure branches |
| **Payload** | Are `orderId`, `sku`, `quantity`, and `totalCents` complete and in the right units? | `PublishedEvents` and serialization tests if externalized |
| **Stability** | Can fields be renamed/removed without breaking consumers? | Schema/consumer contract tests or versioning policy |
| **Handling timing** | Does the listener run synchronously, after commit, or asynchronously? | Integration tests matching the designed transaction semantics |
| **Errors and retries** | When a consumer fails, how is the publication retained/retried? | Event publication/consumer integration tests |
| **Idempotency** | Does redelivery send two emails or charge twice? | Consumer tests with duplicate events |
| **Ownership** | Who owns the `OrderPlaced` definition? | The source module owns the event; review API dependencies |

`PublishedEvents` in `orders` tests can prove **the event was published**. It does not automatically prove:

- the `notifications` listener ran;
- a Kafka message was sent;
- the database event publication registry committed;
- consumers can deserialize a new payload version.

### 11.1. Dedicated Consumer Contract

A listener inside the `notifications` module can use the appropriate Spring Modulith annotation:

```java
// Illustrative example: NotificationPort is an API
// owned by the notifications module.
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final NotificationPort notifications;

    OrderPlacedListener(NotificationPort notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.notifyOrderPlaced(
            event.orderId(), event.sku());
    }
}
```

`@ApplicationModuleListener` integrates with event handling that carries transaction/async semantics in Spring Modulith. An integration test for the `notifications` module must ensure the listener **is present in the context**, provide its dependencies, and wait for processing completion in a bounded manner, for example using the version-compatible `Scenario` utility.

Do not test consumers using a fixed `Thread.sleep(...)` and conclude "the listener works." Assert on state or output ports with a timeout, especially under asynchronous processing.

### 11.2. Event Dependency Direction

If `notifications` imports `orders.OrderPlaced` to register a listener, the `notifications` module depends on the event API of `orders`. This does not mean `orders` must depend on `notifications`.

If `orders` directly calls `NotificationPort` inside `notifications` just to send an email, it can violate `allowedDependencies` and invert responsibilities. Events keep `orders` unaware of which consumers exist, though separate tests are needed to ensure consumers still process them properly.

## 12. Data Contracts: Modules Own State, Not Every Table in the System

In a modulith, the database may share a single server/schema, yet **data ownership** remains a contract that must be explicit.

For example:

- `orders` owns the entities and repositories storing orders.
- `catalog` owns the entities and repositories storing products.
- `payments` owns authorization/charge state.
- `notifications` owns notification delivery state, if any.

Another module should not arbitrarily access an internal repository to write to a table it does not own just because a JPA connection is available. Instead, it should call the corresponding module API or receive data via events/read models by design.

**What `ApplicationModules.verify()` can help with:** detecting direct imports/access to a type like `catalog.internal.CatalogJpaRepository` if it is internal to the application module.

**What `ApplicationModules.verify()` does not automatically know:** a `JdbcTemplate` containing a SQL string `UPDATE catalog_products ...` in the `orders` module modifying a table with the wrong ownership. Controlling this requires query reviews, integration tests, data access rules, or additional project architecture tools.

### 12.1. Data Contracts Must Have Real Assertions

A persistence test can verify:

1. Entities map to the correct tables and columns.
2. Repositories write/read properly after flushing and clearing the persistence context.
3. Important unique constraints or foreign-key constraints are enforced.
4. Transactions commit, roll back, or handle `REQUIRES_NEW` as required.
5. Migrations can upgrade the schema from the previous version.

Short code example for a real repository `OrderJpaRepository` of `orders` (assuming the `OrderRow` entity and schema already exist):

```java
// Placed inside an @ApplicationModuleTest with a JPA test database,
// @Autowired repository and EntityManager, and @Transactional.
@Test
void persistsAnOrder() {
    repository.saveAndFlush(
        new OrderRow("ORD-101", "SKU-1", 2));

    entityManager.clear();

    OrderRow restored =
        repository.findById("ORD-101").orElseThrow();

    assertThat(restored.getSku()).isEqualTo("SKU-1");
    assertThat(restored.getQuantity()).isEqualTo(2);
}
```

This is an **illustrative snippet**, not a complete standalone Java file. A runnable test must provide `OrderRow`, `OrderJpaRepository`, `EntityManager`, JPA dependencies, schema/migrations, and appropriate test database configuration. You cannot replace the repository with a mock and claim SQL was tested.

### 12.2. Transactions Do Not Automatically Cover Every Side Effect

A use case may write to a database while also publishing events or calling a remote payment provider. Define the transaction contract:

- Is order data committed before listeners process it?
- When payment is declined, in what state must the order be saved?
- Does retrying a message cause duplicate effects?
- If the external payment succeeds while the order persistence transaction rolls back, is there a compensation or state synchronization strategy?

These questions are not answered merely by putting `@Transactional` on a test method. Async tasks, new transactions, brokers, and out-of-JVM HTTP services can retain side effects differently from Spring Test rollbacks.

## 13. HTTP and Messaging Contracts: Same API Principles, Added Compatibility Layer

If `orders` exposes a REST API, the external contract also includes:

- Method, path, and status codes;
- DTOs, required fields, date/currency formats;
- Validation and error shapes;
- Authentication/authorization;
- Pagination, ordering, idempotency, or versioning if applicable.

You can use `@ApplicationModuleTest` with `@AutoConfigureMockMvc` when you want the real controller and module logic to run together in a scoped context. Or use `@WebMvcTest` to focus on the MVC slice if the goal is solely web mapping. `MockMvc` does not open a real HTTP port; a server integration test requires an appropriate web environment.

With Kafka/RabbitMQ, the contract also includes topics/queues, keys, serializers/schemas, headers, retries, and consumer idempotency. Mocking a messaging port is suitable for module behavior; however, a test broker/container and observable assertions are needed to verify real integration.

| Contract | Module-level test | Complementary integration test |
| --- | --- | --- |
| `placeOrder` command | Validation, return value, event | Real payment adapter and persistence |
| REST `POST /orders` | Controller/`MockMvc`, response body/status | Full server/socket/security when needed |
| `OrderPlaced` domain event | `PublishedEvents`, payload | Listener handling, transactions, and retries |
| Kafka event externalization | Payload via mocked port | Real topic/key/serialization/broker |
| Database schema | Cannot be proven with mocks | JPA/JDBC, migrations, and fixtures |

## 14. Testing Adapter Promises Without Breaking Module Isolation

When testing `orders` in `STANDALONE` mode, real implementations of `catalog` and `payments` are usually absent from the test context. You can provide `@MockitoBean` or fakes for both APIs to test internal logic.

When you want to prove the contract **"the payments implementation returns the right result when the remote provider declines"**, place the integration test inside the `payments` module or a dedicated adapter test:

1. Keep the real production `RemotePaymentAuthorizer` code.
2. Replace the remote network with an HTTP stub/test server when connecting to the live provider is unnecessary.
3. Assert the mapping from HTTP status/error body to `PaymentAuthorizer.authorize(...)`.
4. Test timeouts, retries, and idempotency if required by the contract.
5. Separate provider outages from business payment declines; the two cases may require different outcomes.

This split keeps `orders` module tests fast without losing adapter coverage. "Every collaborator is mocked" is only the contract of **one test level**, not a complete system assurance strategy.

### When Should You Expand `BootstrapMode`?

`@ApplicationModuleTest` has commonly used modes:

| Mode | Scope | Meaning for Contracts |
| --- | --- | --- |
| `STANDALONE` | Target module | Tests internal behavior and consumed APIs as test doubles |
| `DIRECT_DEPENDENCIES` | Target module + direct dependencies | Tests wiring and collaboration with immediate dependencies |
| `ALL_DEPENDENCIES` | Target module + direct/transitive dependencies | Tests collaboration paths across the selected dependency chain |

None of the modes automatically starts Kafka, creates SQL tables, or launches an HTTP server. And `ALL_DEPENDENCIES` **does not mean loading every independent module**. When changing modes, prepare the corresponding infrastructure and fixtures, and avoid keeping mocks of the very adapter you want to verify.

## 15. Writing a "Contract Card" So Others Know What to Protect

Before implementing an API or event, you can jot down a short contract table directly in the design doc or pull request:

| Field | Example contract for `orders.place(...)` |
| --- | --- |
| **Owner** | `orders` module |
| **Consumers** | Web adapter, appropriate orchestrating modules |
| **Input** | orderId, SKU, quantity, totalCents |
| **Invariants** | ID/SKU non-blank, quantity and totalCents positive |
| **Allowed dependencies** | `catalog`, `payments::api` |
| **Success result** | `"PLACED:<orderId>"` and `OrderPlaced` |
| **Business errors** | Unknown SKU; payment authorization declined |
| **Side effects** | Publishes one domain event when accepted in the example model |
| **Static check** | `ApplicationModules.verify()` |
| **Behavior check** | `OrdersContractTest` |
| **Integration check** | Dedicated catalog/payment adapters and consumers |
| **Limitations** | Does not yet describe exactly-once delivery or production charge flow |

The last point is crucial: **do not promise "exactly once" just because a test proves publishing once inside a method**. Real systems have retries, transactions, concurrent requests, and duplicate deliveries; contracts must stay realistic about what the infrastructure provides.

### A Good Contract Needs "Negative Contracts"

Do not only test what *is allowed to happen*, but also what *must not happen*:

- When quantity is invalid, `payments.authorize(...)` must not be called.
- When payment is declined, `OrderPlaced` must not be published.
- `orders` must not import `catalog.internal`.
- `notifications` must not write to the order table via an internal repository.
- The `payments` module must not call back into `orders`'s implementation API to avoid cycles.

Negative tests often catch subtle violations that happy-path tests miss.

## 16. Contracts and Compatibility When Changing Code

A module can have multiple consumers, even when all of them live in the same application. When changing an API/event/data model, evaluate compatibility:

### 16.1. API Surface Changes

- Moving a public package to `internal` can revoke another module's reference rights.
- Removing methods or changing parameters can cause compile errors.
- Changing exception types or return semantics can cause behavioral regressions even when code still compiles.
- Adding a new direct dependency must be reviewed in `allowedDependencies` and the dependency graph.

### 16.2. Event Changes

- Renaming `OrderPlaced` or changing the record structure is a contract change for listeners.
- For messages leaving the JVM, consumers may run different versions; stronger schema/version compatibility is needed beyond Java compile time.
- Adding a required field without a default or migration strategy can prevent older consumers from deserializing.
- Shifting publication timing from "after accept" to "before authorize" can cause listeners to send notifications for invalid orders.

### 16.3. Persistence Changes

- A module changing the schema of a table it owns may require a migration.
- Consumers reading data through an API must be tested against the new contract.
- Never rely on two modules sharing a database to modify the other module's tables without a formal contract.

A practical review habit is labeling the change type: **source-level**, **behavioral**, **event/schema**, **database**, or **operational**; then running the test types addressing those exact risks.

## 17. CI Quality Gates: Every Important Contract Must Have a Place

A pipeline should protect in layers:

1. **Compile/unit tests:** catch syntax errors, type mismatches, and pure algorithmic rules.
2. **Architecture gate:** run `ApplicationModules.of(ShopApplication.class).verify()`, failing on dependency graph/API/module constraint violations.
3. **Module behavior gate:** run `@ApplicationModuleTest` checking service contracts; mock/fake external module APIs cleanly.
4. **Event contract gate:** verify published/non-published events and payloads; listener integration tests have assertions matching transaction/async semantics.
5. **Persistence/adapter gate:** test critical JPA/SQL, REST, or messaging behavior in controlled test environments.
6. **Selected cross-module gate:** a few high-risk cross-module flows using real implementations and test databases/brokers according to project capacity.
7. **Review gate:** inspect changes to named interfaces, allowed dependencies, event schemas, and data ownership.

It is not necessary to run every resource-intensive integration suite on every commit if the organization uses tiered pipelines. However, **every critical contract must have a mandatory check at an appropriate quality gate before release**.

Example task layout (illustrative, not execution output):

```text
CI / pull request
  ├── compile + unit tests
  ├── ModuleArchitectureTest
  ├── OrdersContractTest and other @ApplicationModuleTest suites
  └── critical adapter contract tests

CI / integration or pre-release
  ├── database migration + repository tests
  ├── listener, event publication, and broker tests
  └── key cross-module use cases
```

Actual steps depend on the build tool, test naming, tags, and organizational policies. If the architecture test is excluded from the standard test task, a boundary-breaking change can slip past the pipeline even though the test was written.

### Interpreting Failures by Layer

| Failure Signal | Where to Investigate First |
| --- | --- |
| `ApplicationModules.verify()` fails | Internal package imports, cycles, `allowedDependencies`, or module model |
| `@ApplicationModuleTest` fails to bootstrap | Missing beans due to scope, profile, test configuration, or auto-configuration |
| Module behavior assertion fails | Internal rules, collaborator responses, event payloads |
| Listener test times out | Is the listener bean registered, transactions, async executor, eventual consistency |
| Repository test fails | Entity scanning, queries, schema/migrations, transactions, fixtures |
| Kafka/HTTP test fails | Serializers, topic/key, status mapping, test broker/server |
| Passes locally, fails in CI | Profiles, properties, Testcontainers lifecycle, leaked data or state |

Do not fix a `verify()` failure by `@Import`-ing a bean or increasing `BootstrapMode`. Conversely, do not fix a missing datasource error by loosening `allowedDependencies` when there is no structural issue.

## 18. Verification Matrix for an "Order Placed Successfully" Requirement

A business requirement "An order is accepted when the SKU exists, payment is authorized, and a notification is sent" actually contains multiple contracts.

| Contract | Owner | Minimum Verification | Complementary Verification |
| --- | --- | --- | --- |
| Validate SKU/quantity/total | `orders` | Module behavior test with invalid inputs | HTTP validation if an API exists |
| Check SKU via API | `orders` and `catalog` | `orders` mocks `CatalogLookup` to test branches | `catalog` real SQL adapter test |
| Authorize payment | `payments` | `orders` stubs `PaymentAuthorizer` | `payments` adapter integration and retry tests |
| `OrderPlaced` event | `orders` | `PublishedEvents` + payload/negative tests | Publication registry if present |
| Send notification | `notifications` | Listener test with mocked email port | Broker/email adapter test |
| Acyclic dependencies | Whole system | `ApplicationModules.verify()` | Module design review when adding dependencies |
| Consistent order data | `orders` | JPA/repository integration test | Selected end-to-end flow |

The result is a **responsibility-aligned verification suite**, not a single `@SpringBootTest` starting everything only to assert "returns 200".

## 19. Common Contract Design Mistakes

### 19.1. "A Public Interface Is Enough"

A `public` interface can still live in an internal subpackage. If it is genuinely public, place it in the module API or use a named interface; then verify with `verify()`.

### 19.2. "Module Tests Pass Means the Architecture Is Sound"

Tests might bootstrap thanks to mocks or imported configuration while production code still imports internal packages. An independent architecture test is required.

### 19.3. "One Event Type Means the Listener Processed It"

`PublishedEvents` observes published events. Listeners, transaction commits, retries, and broker delivery are separate contracts.

### 19.4. "Mocking the Repository Means Data Is Tested"

Mocks only control API responses. To test SQL, JPA mappings, and schemas, keep the real repository and a real test database.

### 19.5. "Add Every Dependency to `allowedDependencies` to Stop Errors"

Doing so defeats the purpose of constraints. Only add dependencies when backed by an architectural decision and corresponding API. If a dependency looks unusual, revisit responsibility boundaries.

### 19.6. "One Happy Path Covers the Entire Contract"

A single happy path does not test missing SKUs, declined payments, suppressed events, duplicate messages, or failed migrations. Write negative tests based on critical commitments.

### 19.7. "Just Raising `BootstrapMode` Completes Integration Testing"

Expanding selected modules does not automatically create databases, proper transactions, Kafka topics, test data, or external services. Real infrastructure, fixtures, and assertions are needed.

## 20. Checklist for Building Contracts for a New Module

Before merging a new module or changing an API:

- [ ] Module owner, root package, and business responsibilities are defined.
- [ ] Public APIs are placed in the base package or intentional named interfaces.
- [ ] Internal implementations, repositories, and adapters are not exposed merely due to Java `public`.
- [ ] `allowedDependencies` accurately reflects permitted modules/named interfaces if the project enforces this constraint.
- [ ] No dependency cycles or unintended reverse relationships exist.
- [ ] API behavior has clear input validation, error semantics, and output contracts.
- [ ] Events have appropriate publication conditions, payloads, ownership, and compatibility policies.
- [ ] Data/schema ownership and transaction boundaries are defined.
- [ ] Module behavior tests exist with real business beans and proper boundary mocks/fakes.
- [ ] Adapter/consumer integration tests exist for parts skipped by mocks.
- [ ] Negative tests exist for things that **must not happen**.
- [ ] `ApplicationModules.verify()` runs in CI and can fail the pipeline.
- [ ] Breaking changes to APIs/events/schemas are reviewed before release.
- [ ] Dependencies are not loosened and internal config is not imported just to make tests pass.

## 21. Exercises and Self-Check Questions

Given four modules `orders`, `catalog`, `payments`, and `notifications`. `orders` declares `allowedDependencies = {"catalog", "payments::api"}`. The `payments` module exposes `@NamedInterface("api")` on package `payments.api`; `orders` has `OrderApplicationService` publishing `OrderPlaced` after payment is authorized.

1. If `orders` imports `catalog.internal.JdbcCatalogLookup` instead of `catalog.CatalogLookup`, which contract is violated? Which test should block it?
2. How does `@NamedInterface("api")` differ from an ordinary `public interface`?
3. If `orders` wants to call `notifications.EmailDispatchService`, why shouldn't you simply add `notifications` to `allowedDependencies`?
4. Does `ApplicationModules.verify()` prove the payment provider actually charges exactly once?
5. Why can an `@ApplicationModuleTest` in `STANDALONE` mode lack a `PaymentAuthorizer` implementation even though `payments::api` is an allowed dependency?
6. For the contract "when payment is declined, do not publish `OrderPlaced`", what must be asserted?
7. If `payments` imports `orders.OrderApplicationService` while `orders` already depends on `payments`, what architectural risk emerges?
8. How does `PublishedEvents` differ from verifying that `OrderPlacedListener` finished processing?
9. If a module uses `JdbcTemplate` with SQL modifying another module's table, is `ApplicationModules.verify()` guaranteed to detect it?
10. When should you use a real repository and PostgreSQL Testcontainers instead of a Mockito mock?
11. An API still compiles, yet `PaymentAuthorizer`'s exception semantics changed; which contract type needs testing?
12. Why does switching `BootstrapMode` to `ALL_DEPENDENCIES` not replace the architecture gate?
13. How can changing an event payload to add a required field impact out-of-JVM consumers?
14. In CI, by what criteria should architecture tests, module behavior tests, and adapter integration tests be separated?
15. Is "a context with fewer beans" enough to conclude contracts are protected?

**Suggested answers:** (1) violates API/internal boundary; `ApplicationModules.verify()`; (2) a named interface is an exposed module surface under the Modulith model, not just Java visibility; (3) responsibility direction should be reconsidered, typically publishing an event and letting consumers handle it rather than creating direct coupling; (4) no, adapter/integration and idempotency tests are required; (5) architectural permission does not mean the implementation is loaded in `STANDALONE`; (6) the appropriate exception/result and absence of `OrderPlaced`; (7) a dependency cycle; (8) one observes publication while the other verifies processing; (9) not guaranteed, as SQL strings are not always Java type dependencies; (10) when verifying mappings, queries, schemas, and transactions; (11) behavioral/consumer contract; (12) mode controls bootstrapping, not static constraint checks; (13) older consumers may fail to deserialize/validate; (14) by risk and the behavior being proven, rather than one giant test; (15) no, assertions and architecture verification are still needed.

## 22. Summary: Minimum Contract Set for Every Application Module

A good module has **clear public/internal boundaries**, **controlled dependency direction**, **semantically stable APIs and events**, **owned data**, and **a test suite protecting those commitments**.

You can remember this through four questions:

1. **Who can it depend on?** — `ApplicationModules.verify()`, `allowedDependencies`, and named interfaces.
2. **Which parts can be used?** — API packages, internal internals, and Java contracts.
3. **How must it behave?** — `@ApplicationModuleTest`, business assertions, `PublishedEvents`, and negative tests.
4. **How must it integrate with the real world?** — integration tests for JPA, HTTP, messaging, listeners, transactions, and infrastructure.

**Remember:** module-level contracts must be protected **simultaneously at the architectural, behavioral, and integration levels**. `ApplicationModules.verify()` prevents bad dependency relationships; `@ApplicationModuleTest` tests module logic within an intentional scope; adapter, event, and database tests protect the remaining runtime behavior. When all three layers of evidence stand together in the CI quality gate, a small change has little chance of silently breaking boundaries or business contracts.
