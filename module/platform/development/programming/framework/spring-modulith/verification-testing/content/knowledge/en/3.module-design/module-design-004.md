# API Packages and Internal Packages

When designing a **Spring Modulith** application, package names tell you where a class lives, while **architectural contracts** tell you whether other modules are permitted to use it. Two parts must be clearly distinguished: the **API**—the types and behaviors a module intentionally exposes—and **internals**—data models, algorithms, repositories, adapters, and implementation decisions under the module's control.

This lesson belongs to the **Module Design** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. We will organize public and internal packages, design Java contracts that do not leak data, declare dependency rules, and verify them with `ApplicationModules`. The examples also connect to `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates so designed boundaries are not eroded as the application evolves.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish an **application module's root package**, a **package exposed via a named interface**, and an **internal package**.
2. Understand why `public` in Java is not synonymous with Spring Modulith's "public API".
3. Design interfaces, request/response DTOs, errors, and events for cross-module communication.
4. Declare `@NamedInterface` and `allowedDependencies` to bound the API surface and dependency directions.
5. Use `ApplicationModules.verify()` to detect direct imports into internals or dependencies exceeding the contract.
6. Identify the module, database, event, and integration tests needed to protect the behavior behind the API.

## 2. Package Map: What May Be Seen vs. What Must Stay Hidden

Suppose an e-commerce system has three capabilities:

- **`ordering`** accepts orders and manages the order lifecycle.
- **`inventory`** owns available stock quantities, reservation rules, and stock reservations.
- **`billing`** manages payment transactions after a valid order exists.

In the common module detection setup, the package containing the `@SpringBootApplication` class is the application root; its **direct** sub-packages are treated by Spring Modulith as application modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java               # @SpringBootApplication
├── inventory/                         # Application module: inventory
│   ├── package-info.java
│   ├── InventoryHealth.java           # Root-package API, if public
│   ├── api/                            # Intentionally exposed sub-package
│   │   ├── package-info.java          # @NamedInterface("api")
│   │   ├── InventoryOperations.java
│   │   ├── ReserveStock.java
│   │   ├── ReservationReceipt.java
│   │   └── InsufficientStockException.java
│   └── internal/                       # Implementation details
│       ├── StockReservationService.java
│       ├── domain/
│       │   └── Stock.java
│       └── persistence/
│           ├── StockRepository.java
│           └── StockEntity.java
├── ordering/                          # Application module: ordering
│   ├── package-info.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── PlaceOrderService.java
│       └── OrderRepository.java
└── billing/                           # Application module: billing
    ├── package-info.java
    └── internal/
        └── OrderPlacedListener.java
```

These paths express **architectural intent**, not a mandatory naming scheme. For instance, `inventory.internal.domain.Stock` is a domain class; the name `internal` signals to developers that other modules must not use it directly. Spring Modulith adds encapsulation rules to verify that intent.

### 2.1. Default API in the Root Package

For a **`CLOSED`** application module (the default), the module's root package is the default API surface. For example, an accessible Java type at `com.example.shop.inventory.InventoryHealth` can be part of `inventory`'s module interface.

Therefore, do not place every class in the root package just to make imports easy. If the root package contains `StockEntity`, `StockRepository`, and `StockReservationService`, the design can accidentally promote those details into contracts that other modules are allowed to reference.

### 2.2. Ordinary Sub-Packages Are Internal

Sub-packages such as `inventory.internal`, `inventory.internal.persistence`, or `inventory.api` **are not automatically exposed** just because the classes inside them are `public`. Under closed-module encapsulation rules, intentionally publishing a sub-package requires a **named interface**, as shown below.

You do not have to name a package literally `internal` for Spring Modulith to treat it as internal: any **unpublished** sub-package is already internal in the closed-module model. Even so, naming a package `internal` helps human readers. You can subdivide `internal` into `domain`, `application`, `persistence`, and `integration` depending on complexity.

### 2.3. Modulith Rules Differ from Java Rules

| Scenario | Can Java compile? | Valid for a closed module? |
| --- | --- | --- |
| `ordering` imports a `public` interface in `inventory.api` published via a named interface | Yes | Yes, if the dependency direction is also permitted |
| `ordering` imports a `public` class in `inventory.internal` | Potentially yes | No: bypasses the module's published API |
| `ordering` imports a package-private class in `inventory.internal` | No | Also cannot serve as a cross-package API |
| A class in `inventory.internal` uses `StockEntity` from `inventory` itself | Depends on Java access modifier | Yes across application module boundaries |

**`public` is a Java-language access modifier; a module API is an architecturally governed access boundary.** Spring Modulith typically enforces architectural rules via verification such as `ApplicationModules.verify()`, without altering how the Java compiler interprets `public`, `private`, `protected`, or package-private. It is also distinct from JPMS `exports` (`module-info.java`).

## 3. Designing APIs Around Business Needs

Start with a concrete question: **"What does the Ordering module need to ask the Inventory module to do?"** The answer is "reserve a quantity of stock", not "let me edit `StockEntity`".

The contract model should exchange business requests and results:

```mermaid
flowchart LR
    O["ordering.internal<br/>PlaceOrderService"] -->|"reserve(request)"| A["inventory.api<br/>InventoryOperations"]
    A --> S["inventory.internal<br/>StockReservationService"]
    S --> R["inventory.internal.persistence<br/>StockRepository"]
    R --> D[("Database")]
```

The diagram shows the **runtime call flow**. In source code, `ordering` only imports types from `inventory.api`; `inventory.internal` implements that interface and manages storage details on its own. The critical boundary sits between `ordering` and `inventory`, not between two packages inside the same module.

### 3.1. Contracts in `inventory.api`

Place the types callers need to know in the same public package:

```java
// inventory/api/InventoryOperations.java
package com.example.shop.inventory.api;

public interface InventoryOperations {
    ReservationReceipt reserve(ReserveStock command);
}
```

```java
// inventory/api/ReserveStock.java
package com.example.shop.inventory.api;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

```java
// inventory/api/ReservationReceipt.java
package com.example.shop.inventory.api;

import java.util.UUID;

public record ReservationReceipt(
    UUID reservationId,
    String sku,
    int quantity
) {}
```

```java
// inventory/api/InsufficientStockException.java
package com.example.shop.inventory.api;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}
```

These types express the **stock reservation** contract without revealing table names, JPA locks, or repository methods. `ReserveStock` validates input shape, while checking actual available stock must still live inside `inventory`: callers have no authority to decide "enough stock exists" via a simple subtraction.

In a real project, also agree clearly on the semantics of `reservationId`, error codes, reservation statuses, idempotency on retries, and reservation expiration timing. A good API contract has not only valid Java signatures, but also **committed behavior**.

### 3.2. Implementation in `inventory.internal`

The implementing class can be a Spring bean while still being considered **internal** in Spring Modulith:

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.InsufficientStockException;
import com.example.shop.inventory.api.InventoryOperations;
import com.example.shop.inventory.api.ReservationReceipt;
import com.example.shop.inventory.api.ReserveStock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockReservationService implements InventoryOperations {

    private final StockRepository stocks;
    private final ReservationRepository reservations;

    public StockReservationService(
        StockRepository stocks,
        ReservationRepository reservations
    ) {
        this.stocks = stocks;
        this.reservations = reservations;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        boolean reserved = stocks.tryReserve(command.sku(), command.quantity());
        if (!reserved) {
            throw new InsufficientStockException(command.sku());
        }

        ReservationReceipt result = new ReservationReceipt(
            UUID.randomUUID(), command.sku(), command.quantity()
        );
        reservations.save(result);
        return result;
    }
}
```

In this example, `StockRepository` and `ReservationRepository` are **internal** contracts implemented by the `inventory` module; they can live in `inventory.internal` or under `inventory.internal.persistence`. The example only illustrates boundaries and orchestration; the repositories are not implemented here, so this is **not a standalone runnable application**.

In particular, `tryReserve(...)` in the database must guarantee conditional updates and concurrency safety. For example, a SQL implementation might use:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
```

Only when the updated row count is `1` does the reservation succeed. Appropriate transactions and data constraints must be applied so decrementing stock and saving the reservation receipt **either both succeed or both roll back** when sharing one transaction. If a request may be retried, design idempotency explicitly; `UUID.randomUUID()` above does not solve duplicate requests.

### 3.3. Callers Only Invoke the API

In `ordering/internal/PlaceOrderService.java`:

```java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.api.InventoryOperations;
import com.example.shop.inventory.api.ReservationReceipt;
import com.example.shop.inventory.api.ReserveStock;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService {

    private final InventoryOperations inventory;

    public PlaceOrderService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public ReservationReceipt reserveForOrder(String sku, int quantity) {
        return inventory.reserve(new ReserveStock(sku, quantity));
    }
}
```

This is a minimal example of **injecting a public contract**. A real order-placement use case also includes pricing, customer details, saving the order, transaction conditions, and recovery if a step fails. When `inventory` changes its JPA repositories, row-locking strategy, or allocation algorithm, `ordering` needs no changes as long as the `InventoryOperations` API and committed behavior remain intact.

**A useful design rule:** Another module **may request a behavior** through an API, but **must not control the implementation steps** of that behavior.

## 4. Exposing Sub-Packages with `@NamedInterface`

In the example layout, `InventoryOperations` is not in the root `inventory` package, but in `inventory.api`. For `ordering` to validly reference this sub-package while `inventory` is a closed module, annotate the `api` package as a **named interface**.

In `src/main/java/com/example/shop/inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

The `package-info.java` file places the annotation at the **package level**. `"api"` is the interface name registered with Spring Modulith, while `com.example.shop.inventory.api` is the Java package name.

A module can expose multiple contract groups for different needs. For instance, `ordering` can expose `ordering.events` for `billing`'s listener without exposing `ordering.internal`:

```java
// ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

```java
// ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

`billing` only needs to reference the **public event type**. The listener does not need to depend on `PlaceOrderService` or `OrderRepository` inside `ordering`'s internals.

### 4.1. What Does Named Interface Mean Precisely?

| Concept | Example | Meaning |
| --- | --- | --- |
| Application module | `inventory` | Logical business architectural unit |
| Java package | `com.example.shop.inventory.api` | Physical location where types are declared |
| Named interface | `inventory::api` | Group of types published by `inventory` under the name `api` |
| Internal package | `com.example.shop.inventory.internal` | Details not exposed to other modules |
| Default API | `com.example.shop.inventory` | Root-package API surface, requiring no `@NamedInterface` |

`@NamedInterface` does not automatically generate REST endpoints, beans, JSON schemas, RPCs, or version compatibility guarantees. This annotation **exposes an access surface at the architectural level**. Actual runtime behavior is still handled by Spring, Java, and application logic.

Do not attach `@NamedInterface` to `internal` merely because a caller needs a class inside it. Identify the exact behavior that needs to be published, then create a small, business-meaningful API. Deeper nested packages should be evaluated according to how your Spring Modulith version interprets named interface scope; never assume annotating a parent package automatically publishes every descendant package.

## 5. Bounding Dependency Direction with `allowedDependencies`

Having the target module publish an API only answers **"which types are visible?"**. The other question is **"which modules are allowed to depend on that interface?"**.

To restrict `ordering` to only `inventory`'s public API group, declare in `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

For `billing` to receive the event type from `ordering.events`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.billing;
```

The strings `inventory::api` and `ordering::events` combine **application module name** and declared **named interface name**, not Java package FQCNs. If multiple independent contracts are required, list precisely those allowed:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::api", "catalog::queries"}
)
package com.example.shop.ordering;
```

The snippet above assumes a `catalog` module exists with a matching `queries` named interface. Only use such names when the module actually exists and has published that interface.

### 5.1. Access Matrix

Suppose `inventory` and `ordering` are both closed modules, `ordering` only allows `inventory::api`, and `billing` only allows `ordering::events`:

| Source reference | Target type | Verification expectation | Reason |
| --- | --- | --- | --- |
| `ordering` | `inventory.api.InventoryOperations` | **Valid** | API is published; caller permits `inventory::api` |
| `ordering` | `inventory.internal.StockReservationService` | **Invalid** | Internal implementation class, even though `public` |
| `ordering` | `inventory.internal.persistence.StockEntity` | **Invalid** | Leaks an internal entity |
| `billing` | `ordering.events.OrderPlaced` | **Valid** | Named interface `ordering::events` is published and permitted |
| `billing` | `ordering.internal.PlaceOrderService` | **Invalid** | Listener must not call `ordering` internals |
| `inventory.internal` | Other internal classes of `inventory` itself | **Valid across module boundaries** | Dependency stays inside one application module |

This matrix applies to the **architectural model**. Java access modifiers, dependency injection, bean scopes, and business rules may impose additional constraints.

### 5.2. Do Not Infer Dependencies from Event Flow Alone

When `ordering` publishes `OrderPlaced` and `billing` subscribes to it, the event **travels from `ordering` to `billing`**. However, the listener in `billing` imports `ordering.events.OrderPlaced`, so the **source-code dependency is `billing → ordering`**. Therefore `billing` needs permission to use `ordering::events`; there is no reason for `ordering` to import `billing`'s internal listener class.

```mermaid
flowchart LR
    B["billing<br/>OrderPlacedListener"] -->|"imports OrderPlaced"| O["ordering::events<br/>OrderPlaced"]
    B -.->|"does not import from ordering"| X["ordering.internal"]
```

Arrows in the diagram depict **type references** for evaluating dependencies; runtime message direction was explained separately above. Avoid building a cycle `ordering → billing → ordering` just so two sides can call back and forth while handling events.

## 6. Designing API Boundaries: How Much Exposure Is Enough?

There is no rule saying "fewer public classes is always better" regardless of requirements. The goal is **minimal and sufficient**: every public type should justify the use case, data, and semantics callers are allowed to rely on.

| Should expose when needed | Should usually stay internal | Reason |
| --- | --- | --- |
| Business command interfaces like `InventoryOperations` | `StockReservationService` | Callers need to request *reserving stock*, not control implementation |
| DTOs/records like `ReserveStock`, `ReservationReceipt` | `StockEntity` | Avoids coupling to ORM, database relationships, and lazy loading |
| Stable business exceptions or error codes | Driver/JDBC-specific exceptions | Callers handle errors in business terms |
| Events like `OrderPlaced` | Event-publishing entities, publisher implementation | Other modules learn what happened, not how it is persisted |
| Owned shared values, e.g., `OrderId` | Arbitrary enums, helpers, utils | Reduces coupling and avoids a catch-all "common" package |
| SPIs with clear extension contracts | Internal service hooks without contracts | Only expose extension points the module actively supports |

### 6.1. Do Not Use Persistence Entities as Cross-Module DTOs

The following design risks leaking internals:

```java
// Architecturally invalid intent: API signature exposes a persistence class.
package com.example.shop.inventory.api;

import com.example.shop.inventory.internal.persistence.StockEntity;

public interface StockQueries {
    StockEntity findStock(String sku);
}
```

Even if Java compiles it, callers must know `StockEntity`, creating a direct dependency on internals of a closed module. `ApplicationModules.verify()` can detect references from other modules to an internal type when that type is used. Replace it with an independent DTO:

```java
// inventory/api/StockAvailability.java
package com.example.shop.inventory.api;

public record StockAvailability(String sku, int availableQuantity) {}
```

```java
// inventory/api/StockQueries.java
package com.example.shop.inventory.api;

import java.util.Optional;

public interface StockQueries {
    Optional<StockAvailability> findAvailability(String sku);
}
```

`StockAvailability` is a snapshot for querying; it does not grant callers authority to "deduct stock themselves". If the business requirement is to reserve stock, a command such as `reserve(...)` must be used so invariants are protected inside `inventory`.

### 6.2. Clear Result and Error Conventions

API documentation must answer:

- When an SKU does not exist, does `findAvailability` return `Optional.empty()` or an error code?
- Does `reserve` reject insufficient stock via an exception, a `sealed interface` result, or a status code?
- Does repeating the same request create a second reservation? Is a `requestId` needed as an idempotency key?
- When an order is canceled, who may request releasing stock and how are duplicate releases prevented?
- Which transaction wraps the operation, and which events are emitted only after changes commit?

These are **contract semantics** that directly impact other modules. Meanwhile, whether you use JPA locking, conditional SQL, Redis, or caching is an implementation choice that stays internal.

### 6.3. Compatibility Considerations When Changing APIs

Different changes have different blast radii:

| Change inside `inventory` | Does `ordering` need edits? | Verification suggestion |
| --- | --- | --- |
| Refactor `StockReservationService` class | No, if API and behavior stay unchanged | Module tests, database tests |
| Replace JPA with JDBC in `internal.persistence` | No, if API and semantics stay unchanged | Integration and transaction tests |
| Change `ReserveStock.quantity` from `int` to another type | Possibly yes | Compile, consumer contract tests |
| Remove `reservationId` field from `ReservationReceipt` | Possibly yes | Compile and caller tests |
| Change insufficient-stock handling from exception to `null` | Risk of regression | Contract and use-case tests |
| Move a public DTO into `internal` | Yes: breaks API surface | `ApplicationModules.verify()` |

APIs carry maintenance cost. Do not expose every entity and helper "just in case another module needs it"; add a purposeful contract only when needed.

## 7. Placing Code in the Right Package and Keeping Dependencies Unidirectional

Decision workflow when adding a new class:

1. **Who owns the behavior/data?** If the class enforces stock reservation rules, `inventory` owns it.
2. **Do other modules need to import this type?** If not, put it in an internal sub-package.
3. **If yes, what kind of contract is it?** Command interface, query, event, DTO, or SPI?
4. **Root package or named interface?** Choose a stable location grouped by consumer needs.
5. **Which callers may use it?** Declare `allowedDependencies` accordingly.
6. **Which invariants must be tested?** Choose matching architectural and behavioral tests.

Common examples:

| New component | Where to place it | Why |
| --- | --- | --- |
| `InventoryOperations` | `inventory.api` | Other modules need to invoke reservation commands |
| `ReserveStock` | `inventory.api` | Request type appears in public signatures |
| `StockReservationService` | `inventory.internal` | Implementation detail, not a contract |
| `StockRepository` | `inventory.internal.persistence` | Inventory's data-access detail |
| `OrderPlaced` | `ordering.events` if exposed as named interface | Other modules' listeners need to reference the event type |
| `OrderRepository` | `ordering.internal.persistence` | Only ordering may manage order persistence |

Placing a class in `internal` **does not require** putting the word `internal` in the class name. Avoid building a "shared package" containing classes from many capabilities where nobody owns the rules or data lifecycle. If two modules genuinely need to share a type, identify the owning module and expose it via a sensible API; do not hastily dump every shared type into `shared`.

## 8. Verifying with `ApplicationModules`

Architecture testing is where the "no importing internals" rule becomes a **repeatable quality gate**.

Create a JUnit 5 test with the appropriate Spring Modulith dependencies:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesFollowApiBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(...)` builds the application module model from the root application class. With the setup above, `verify()` checks the architectural rules supported by Spring Modulith, typically including:

- **Encapsulation:** external modules must not use types belonging solely to a closed module's internals.
- **Allowed dependencies:** callers do not reference modules or named interfaces outside `allowedDependencies`.
- **Dependency cycles:** the dependency graph among application modules contains no cycles.

To observe a failure yourself, you can **intentionally** add an import in `ordering`:

```java
// INVALID: references a public class that belongs to inventory's internals.
import com.example.shop.inventory.internal.StockReservationService;
```

The illustrative implementation class above is `public`, so the import statement can pass the Java compiler. Nevertheless, it lives inside `inventory`'s internals, and `ordering` is only allowed to use `inventory::api`; once an actual type dependency exists in source code, `verify()` reports an architectural violation. **An unused import alone may be stripped by the compiler from bytecode without creating a type dependency for the checker to detect**. When practicing, actually use the internal type in a parameter, field, or call to verify detection reliably.

Clear violation example:

```java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.internal.StockReservationService;

class WrongOrderingDependency {
    private final StockReservationService implementation;

    WrongOrderingDependency(StockReservationService implementation) {
        this.implementation = implementation;
    }
}
```

Fix it by replacing the `StockReservationService` field with `InventoryOperations`. Do not expose `inventory.internal` as a named interface and do not broaden `allowedDependencies` merely to make the error disappear.

### 8.1. A Green `verify()` Alone Is Not Enough

Verifying **dependency paths** differs from verifying **behavior**. `verify()` does not prove:

- Whether two concurrent requests over-reserve remaining stock.
- Whether the transaction updating stock and saving the reservation rolls back consistently.
- Whether the API returns the right error when an SKU is missing or quantity is invalid.
- Whether events are processed multiple times, delayed, or lost when a listener fails.
- Whether database connections, mappings, and bean wiring fit the real environment.

Therefore, public boundaries need both architecture tests and tests describing the module's contracts.

## 9. Testing Modules, Data, and Events Across API Boundaries

### 9.1. `@ApplicationModuleTest` Verifies Behavior at the Owning Module

Place tests in `inventory`'s package so Spring Modulith identifies the module under test:

```java
// src/test/java/com/example/shop/inventory/InventoryModuleTests.java
package com.example.shop.inventory;

import com.example.shop.inventory.api.InventoryOperations;
import com.example.shop.inventory.api.ReservationReceipt;
import com.example.shop.inventory.api.ReserveStock;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired InventoryOperations inventory;

    @Test
    void reservesAvailableStockThroughPublicContract() {
        // Arrange: seed initial stock data using a test fixture.
        ReservationReceipt receipt = inventory.reserve(
            new ReserveStock("SKU-42", 2)
        );
        assertThat(receipt.sku()).isEqualTo("SKU-42");
        assertThat(receipt.quantity()).isEqualTo(2);
    }
}
```

This is a **test skeleton with assertions**; to run successfully, repository implementations and a fixture seeding `SKU-42` are required. When testing a module independently, `@ApplicationModuleTest` can bootstrap the module with its default scope; when direct or transitive dependencies are needed, use `BootstrapMode.DIRECT_DEPENDENCIES` or `BootstrapMode.ALL_DEPENDENCIES` according to test goals and environment setup.

For `ordering`, which calls `InventoryOperations`, use test doubles when isolating or bootstrap real dependencies when testing integration. Never alter production APIs just so a test can easily grab internal beans from another module.

### 9.2. Database and Concurrency Tests

`inventory` owns the invariant **never reserve more than available stock**. Alongside happy-path API tests, test:

1. Available stock equals `1`, two concurrent `reserve(..., 1)` requests run: **at most one request succeeds**.
2. Available stock equals `0`: reservation is rejected and stock never becomes negative.
3. After decrementing stock, saving the reservation receipt fails: the transaction rolls back properly.
4. Repeating the same request multiple times: idempotency behavior conforms to the defined contract.

These tests cannot be replaced by `ApplicationModules.verify()`. They should run against storage and concurrency mechanisms realistic enough to match production and prove invariants truly hold.

### 9.3. Event Tests Between `ordering` and `billing`

Suppose `ordering` publishes `OrderPlaced` after accepting an order. `billing` is allowed to import the event type from `ordering::events`, without needing to call `ordering`'s internal services.

Tests must prove that event payloads are accurate, handlers execute only authorized actions, and duplicate deliveries do not charge twice. You can use Spring Modulith's event-testing utilities combined with integration tests for persistence and post-commit processing under your actual mechanism. **Exposing `events` only governs type-reference permissions**; it does not automatically guarantee ordering, exactly-once delivery, or cross-module transactions.

### 9.4. Integrating into CI

The minimum pre-merge test suite should include:

| Quality gate | Pass condition | Failures to block |
| --- | --- | --- |
| `ApplicationModules.verify()` | No cross-boundary violations | `ordering` imports `inventory.internal` |
| `@ApplicationModuleTest` | Use cases execute properly via public contracts | Reservation returns wrong result |
| Database / transaction tests | Invariants and rollbacks hold | Over-reservation or lost updates |
| Event / integration tests | Payloads and side effects are accurate | Duplicate billing due to event replay |

For example, if the project uses Maven and architecture tests live in the standard JUnit suite, a CI stage can run `./mvnw -B test`. If the project uses Gradle, run the corresponding test task. Ensure `ModularityTests` itself actually runs and fails the quality gate on violation; exact stage names and build tools are project-specific details.

## 10. Signs API and Internals Are Mixing

| Sign | Design problem | Direction to address |
| --- | --- | --- |
| Root package contains many entities/repositories | Exposes too many details | Move implementations into internal sub-packages |
| Public interface returns a JPA entity | Callers become tied to persistence | Create independent DTOs or value objects |
| External module calls an `internal` class because it is `public` | Confuses Java access with architectural permission | Access through an interface / named interface |
| Dozens of `@NamedInterface`s with no clear consumers | Fragmented, hard-to-maintain API | Group by meaningful use cases / contracts |
| Two modules write to the same table | Rules and ownership are split | Assign one owning module and expose appropriate commands |
| Moving everything into `shared` | Nobody owns business rules anymore | Keep clear ownership; share through APIs |
| `verify()` fails, then `allowedDependencies` is broadened arbitrarily | Accepts invalid dependencies to turn tests green | Revisit caller, API, and dependency direction |
| Tests only check context load | Lacks guarantees on invariants and business errors | Add meaningful assertions, concurrency/transaction tests |

**Special consideration:** Not every module needs to expose synchronous commands. A module that only reacts to events may have very little API for other modules to call. Expose **only types that external modules genuinely need to reference**, rather than forcing an interface just to make all modules look uniform.

## 11. Practice Exercise: Fixing a Leaked API

You are asked to review the design of the `inventory` module. The team created:

```text
inventory/
├── StockEntity.java
├── StockRepository.java
├── InventoryService.java
└── internal/
    └── ReservationCalculator.java
```

Inside `ordering`, a developer calls `StockRepository.findBySku(...)` directly, retrieves `StockEntity`, subtracts the quantity manually, and calls `save(...)`. The code passes locally in development, yet caused over-reservation bugs when multiple orders arrived concurrently.

**Your task:**

1. Identify **who owns the invariant** "never reserve more than available stock" and why `ordering` must not modify `StockEntity` directly.
2. Propose an appropriate structure for the root package, `api`, `internal`, and `internal.persistence`.
3. Create a public interface for `ordering` to request stock reservation; specify the required request, response, and error types.
4. State where `@NamedInterface("api")` goes and the `allowedDependencies` syntax for `ordering`.
5. Write an `ApplicationModules.verify()` test and name at least three behavioral tests that are needed.

### Reference Solution

`inventory` owns available stock quantities, reservation rules, and database update mechanics. The API should provide `InventoryOperations.reserve(ReserveStock)` returning `ReservationReceipt` or throwing business exception `InsufficientStockException`. Place these contracts in `inventory.api` and annotate `@NamedInterface("api")` in `inventory/api/package-info.java`. Move `StockEntity`, `StockRepository`, and business implementation classes into appropriate `inventory.internal` sub-packages. In `ordering/package-info.java`, declare `allowedDependencies = "inventory::api"`.

After migrating the caller, `ordering` only imports API types, while `inventory` handles safe stock updates inside a transaction. Verify with `ApplicationModules.of(ShopApplication.class).verify()` to block internal dependencies, plus `@ApplicationModuleTest` for reservation behavior, a database/concurrency test for two simultaneous requests on the same SKU, and a rollback test when saving the reservation receipt fails. If the order workflow emits events, add tests checking payloads, listeners, and replay side effects.

This solution addresses **business ownership**, **API surface**, and **invalid-dependency detection** together. Moving classes out of the root package is only half the fix; invariants still require live execution tests.

## 12. Checklist Before Locking Package Boundaries

- [ ] Each module has clearly stated responsibilities and owned data.
- [ ] Root-package APIs or named interfaces are exposed intentionally.
- [ ] Repositories, entities, adapters, and implementation algorithms reside in internal packages.
- [ ] API signatures use only types that callers are permitted to reference.
- [ ] DTOs, events, and business exceptions have clear semantics and commitments.
- [ ] No other module directly imports classes from `internal`.
- [ ] `allowedDependencies` constrains only the required directions and named interfaces.
- [ ] No dependency cycles or public packages widened solely to make tests pass.
- [ ] `ApplicationModules.verify()` runs in CI.
- [ ] Module, data, concurrency, event, and integration tests cover critical business commitments.

**Key takeaway:** In Spring Modulith, packages express a contract between capability groups. Put **what needs to be shared** in the API, keep **how it is implemented** internal, and verify dependencies and behavior with the right tests. That way, internal implementation changes do not force the entire application to change along with them.
