# Defining Internal APIs to Prevent Modules from Directly Accessing Each Other's Data

## 1. Each module must own its data and rules

In a system divided into multiple modules, sharing a database does not mean modules are allowed to read and write each other's tables directly. If the Orders module queries the **inventory_stock** table, it depends on Inventory's schema, column names, update rules, and internal storage layout. A change inside Inventory can force Orders to change too, even when the business capability has not changed.

The solution is for the data-owning module to expose an **internal API aligned with business capabilities**. Other modules send requests through the published contract and receive defined outcomes. The owning module decides on its own how to read, validate, update, and persist the data.

```mermaid
flowchart LR
    ORD["Orders module"]
    API["Inventory internal API"]
    UC["Inventory use case"]
    REPO["Inventory repository"]
    DB[("Inventory-owned tables")]
    ORD -->|"ReserveStockCommand"| API
    API --> UC --> REPO --> DB
    DB -. "Disallow direct access from Orders" .-> ORD
```

This lesson belongs to the **Extension and Evolution** chapter of the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE module. The module focuses on separating business policies from UI, databases, and frameworks according to the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests to keep systems easy to change.

After this lesson, you will be able to design stable internal contracts, keep entities/repositories/schemas inside the owning module, invoke capabilities through APIs, and write architecture tests to catch unauthorized cross-module dependencies.

## 2. Internal data is different from internal APIs

An internal API is a contract between modules within the same application or modular monolith. It does not have to be a REST endpoint or network service. It can be a Java interface injected via the composition root, an application service, or a message contract depending on the architecture.

| Component | Used by other modules? | Reason |
| --- | --- | --- |
| API command/result or interface | Yes | It is the published capability contract |
| Internal entities and aggregates | No | The owning module must control invariants |
| Repositories and ORM entities | No | They are storage details |
| Tables, views, and internal SQL | No | The schema is owned by the module |
| Database adapters or SDKs | No | Implementations can change |

For example, Orders needs to reserve inventory stock. It only needs to ask Inventory: "Can this quantity be reserved for this SKU?" Orders does not need to know which table Inventory stores `available_quantity` in, whether it uses JPA or Redis, or what the stock entity is named.

Contracts should express business intent, use clear data types, and avoid exposing storage structure. Avoid returning `Map`, `Object`, ORM entities, or directly mutable collections.

## 3. Designing APIs by capability

Suppose Inventory provides the ability to reserve stock. The public API lives in package `com.acme.inventory.api`.

### 3.1. Commands, results, and ports

```java
// inventory/api/ReserveStockCommand.java
package com.acme.inventory.api;

public record ReserveStockCommand(String sku, int quantity) {
    public ReserveStockCommand {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}
```

```java
// inventory/api/ReservationStatus.java
package com.acme.inventory.api;

public enum ReservationStatus {
    RESERVED,
    INSUFFICIENT_STOCK,
    SKU_NOT_FOUND
}
```

```java
// inventory/api/ReservationResult.java
package com.acme.inventory.api;

import java.util.Objects;

public record ReservationResult(ReservationStatus status) {
    public ReservationResult {
        Objects.requireNonNull(status, "status");
    }
}
```

```java
// inventory/api/InventoryUnavailable.java
package com.acme.inventory.api;

public final class InventoryUnavailable extends RuntimeException {
    public InventoryUnavailable() {
        super("Inventory service is currently unavailable");
    }
}
```

```java
// inventory/api/StockReservation.java
package com.acme.inventory.api;

/** Internal API: capability to reserve inventory stock for other modules. */
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);
}
```

The API publishes three meaningful outcomes for callers. **INSUFFICIENT_STOCK** and **SKU_NOT_FOUND** are expected business outcomes; database connectivity failures or unexpected faults must follow an agreed-upon technical error mechanism. The contract contains no `StockItem`, `InventoryRepository`, table names, or ORM types.

### 3.2. Package structure

A straightforward organization:

```text
com.acme.inventory
├── api
│   ├── ReserveStockCommand
│   ├── ReservationResult
│   ├── ReservationStatus
│   ├── InventoryUnavailable
│   └── StockReservation
└── internal
    ├── StockItem
    ├── InventoryRepository
    ├── InventoryAccessException
    ├── InventoryModuleConfiguration
    └── StockReservationService

com.acme.orders
└── application
    └── PlaceOrderInteractor
```

Only package `inventory.api` is the contract used by other modules. Classes in `inventory.internal` belong to Inventory; do not turn them into APIs simply because they happen to be declared `public`.

## 4. Keep entities and repositories inside the owning module

Inventory manages the stock model and persistence. Minimal domain model example:

```java
// inventory/internal/StockItem.java
package com.acme.inventory.internal;

record StockItem(String sku, int availableQuantity) {
    StockItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
    }

    StockItem reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (quantity > availableQuantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        return new StockItem(sku, availableQuantity - quantity);
    }
}
```

```java
// inventory/internal/InventoryRepository.java
package com.acme.inventory.internal;

import java.util.Optional;

interface InventoryRepository {
    Optional<StockItem> findBySku(String sku);
    void save(StockItem item);
}
```

The repository is package-private because only the internal service needs it. A JPA/SQL adapter implements the repository inside the Inventory module; Orders must not inject it.

The persistence adapter translates framework/database errors into a stable internal exception of Inventory, preventing external callers from seeing `SQLException` or ORM exceptions:

```java
// inventory/internal/InventoryAccessException.java
package com.acme.inventory.internal;

final class InventoryAccessException extends RuntimeException {
    InventoryAccessException(Throwable cause) {
        super(cause);
    }
}
```

### 4.1. Implementing the API with an internal use case

```java
// inventory/internal/StockReservationService.java
package com.acme.inventory.internal;

import com.acme.inventory.api.ReservationResult;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.InventoryUnavailable;
import com.acme.inventory.api.StockReservation;
import java.util.Objects;

final class StockReservationService implements StockReservation {
    private final InventoryRepository inventory;

    StockReservationService(InventoryRepository inventory) {
        this.inventory = Objects.requireNonNull(inventory);
    }

    @Override
    public ReservationResult reserve(ReserveStockCommand command) {
        Objects.requireNonNull(command, "command");

        try {
            var item = inventory.findBySku(command.sku());
            if (item.isEmpty()) {
                return new ReservationResult(ReservationStatus.SKU_NOT_FOUND);
            }

            StockItem current = item.orElseThrow();
            if (command.quantity() > current.availableQuantity()) {
                return new ReservationResult(
                        ReservationStatus.INSUFFICIENT_STOCK);
            }

            inventory.save(current.reserve(command.quantity()));
            return new ReservationResult(ReservationStatus.RESERVED);
        } catch (InventoryAccessException ex) {
            // Log root cause inside Inventory; do not leak internal exception types.
            throw new InventoryUnavailable();
        }
    }
}
```

The service translates the API command into domain behavior and saves via the internal repository. Callers receive only published outcomes. The root cause should be logged within Inventory with appropriate context; the API exception does not carry the database exception type so callers cannot depend on internal details. In production, reading and deducting stock must be protected by a transaction and an appropriate concurrency mechanism (optimistic locking, row lock, or conditional update statement); the example above focuses on module boundaries and does not model concurrency handling.

### 4.2. The module wires its own implementation

Inventory's composition root instantiates the internal service and registers only the API type. The application can component-scan the root package to load module configurations:

```java
// inventory/internal/InventoryModuleConfiguration.java
package com.acme.inventory.internal;

import com.acme.inventory.api.StockReservation;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InventoryModuleConfiguration {
    @Bean
    StockReservation stockReservation(InventoryRepository inventory) {
        return new StockReservationService(inventory);
    }
}
```

The public bean has return type `StockReservation`. Consumers only need to inject the API interface; they do not need to import the configuration, internal service, or repository. Inventory's production configuration also registers the persistence adapter for `InventoryRepository` in the same module.

## 5. Other modules only call the API

Orders needs to reserve stock when placing an order. The use case depends on `StockReservation`, not on internal Inventory classes:

```java
// orders/application/PlaceOrderOutcome.java
package com.acme.orders.application;

public enum PlaceOrderOutcome {
    ACCEPTED,
    OUT_OF_STOCK,
    UNKNOWN_SKU
}
```

```java
// orders/application/PlaceOrderInteractor.java
package com.acme.orders.application;

import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.StockReservation;
import java.util.Objects;

public final class PlaceOrderInteractor {
    private final StockReservation stock;

    public PlaceOrderInteractor(StockReservation stock) {
        this.stock = Objects.requireNonNull(stock);
    }

    public PlaceOrderOutcome reserveForOrder(String sku, int quantity) {
        var result = stock.reserve(new ReserveStockCommand(sku, quantity));
        return switch (result.status()) {
            case RESERVED -> PlaceOrderOutcome.ACCEPTED;
            case INSUFFICIENT_STOCK -> PlaceOrderOutcome.OUT_OF_STOCK;
            case SKU_NOT_FOUND -> PlaceOrderOutcome.UNKNOWN_SKU;
        };
    }
}
```

Orders translates Inventory's outcomes into its own language. If Inventory replaces JPA with another store or reorganizes its tables, `PlaceOrderInteractor` does not need to know. If the API contract changes, that is an intentional change managed for compatibility.

## 6. Testing API consumers with fakes

Orders tests do not need to set up an Inventory database or boot the Inventory implementation. A fake only needs to implement the public contract:

```java
// orders/test/PlaceOrderInteractorTest.java
package com.acme.orders.application;

import com.acme.inventory.api.ReservationResult;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.StockReservation;
import org.junit.jupiter.api.Test;
import java.util.concurrent.atomic.AtomicReference;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderInteractorTest {
    @Test
    void acceptsOrderWhenStockWasReserved() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.RESERVED);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-1", 2);

        assertEquals(PlaceOrderOutcome.ACCEPTED, outcome);
    }

    @Test
    void sendsTypedCommandThroughThePublishedApi() {
        var received = new AtomicReference<ReserveStockCommand>();
        StockReservation fake = command -> {
            received.set(command);
            return new ReservationResult(ReservationStatus.RESERVED);
        };
        var useCase = new PlaceOrderInteractor(fake);

        useCase.reserveForOrder("SKU-9", 4);

        assertEquals(new ReserveStockCommand("SKU-9", 4), received.get());
    }

    @Test
    void reportsOutOfStockWithoutKnowingInventoryModel() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.INSUFFICIENT_STOCK);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-1", 20);

        assertEquals(PlaceOrderOutcome.OUT_OF_STOCK, outcome);
    }

    @Test
    void mapsUnknownSkuToOrdersOutcome() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.SKU_NOT_FOUND);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-X", 1);

        assertEquals(PlaceOrderOutcome.UNKNOWN_SKU, outcome);
    }

    @Test
    void rejectsInvalidCommandBeforeCallingTheApi() {
        StockReservation fake = command -> {
            fail("API must not be called with an invalid quantity");
            return new ReservationResult(ReservationStatus.RESERVED);
        };
        var useCase = new PlaceOrderInteractor(fake);

        assertThrows(
                IllegalArgumentException.class,
                () -> useCase.reserveForOrder("SKU-1", 0));
    }
}
```

This test proves Orders uses the contract properly. It does not test the stock deduction algorithm; that responsibility belongs to Inventory's internal tests.

## 7. Testing the owning module's implementation

Inventory tests its internal logic with a fake repository. Tests reside in the same package as the implementation so they can access package-private classes:

```java
// inventory/test/StockReservationServiceTest.java
package com.acme.inventory.internal;

import com.acme.inventory.api.InventoryUnavailable;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StockReservationServiceTest {
    static final class FakeInventoryRepository
            implements InventoryRepository {
        private final Map<String, StockItem> items = new HashMap<>();
        private int saveCalls;

        void add(StockItem item) {
            items.put(item.sku(), item);
        }

        @Override
        public Optional<StockItem> findBySku(String sku) {
            return Optional.ofNullable(items.get(sku));
        }

        @Override
        public void save(StockItem item) {
            saveCalls++;
            items.put(item.sku(), item);
        }

        StockItem stored(String sku) {
            return items.get(sku);
        }

        int saveCalls() {
            return saveCalls;
        }
    }

    @Test
    void reservesStockAndPersistsNewQuantity() {
        var repository = new FakeInventoryRepository();
        repository.add(new StockItem("SKU-1", 10));
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-1", 3));

        assertEquals(ReservationStatus.RESERVED, result.status());
        assertEquals(7, repository.stored("SKU-1").availableQuantity());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        var repository = new FakeInventoryRepository();
        repository.add(new StockItem("SKU-1", 2));
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-1", 3));

        assertEquals(ReservationStatus.INSUFFICIENT_STOCK, result.status());
        assertEquals(2, repository.stored("SKU-1").availableQuantity());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsUnknownSkuWithoutSaving() {
        var repository = new FakeInventoryRepository();
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-X", 1));

        assertEquals(ReservationStatus.SKU_NOT_FOUND, result.status());
        assertNull(repository.stored("SKU-X"));
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void translatesPersistenceFailureToPublishedApiException() {
        InventoryRepository brokenRepository = new InventoryRepository() {
            @Override
            public Optional<StockItem> findBySku(String sku) {
                throw new InventoryAccessException(
                        new RuntimeException("database unavailable"));
            }

            @Override
            public void save(StockItem item) {
                fail("Must not write when the read operation already failed");
            }
        };
        var service = new StockReservationService(brokenRepository);

        assertThrows(
                InventoryUnavailable.class,
                () -> service.reserve(new ReserveStockCommand("SKU-1", 1)));
    }
}
```

The two test suites have different objectives: Orders verifies API usage; Inventory verifies internal rules and side effects. Because of this separation, a change in Inventory's persistence does not force Orders tests to change.

## 8. Using architecture tests to prevent cross-module access

Code review might miss a direct import to `inventory.internal`. An architecture test turns the module rule into an automated check.

Add ArchUnit to test dependencies (for example, Gradle):

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

```java
// architecture/test/ModuleBoundaryTest.java
package com.acme.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModuleBoundaryTest {
    @Test
    void ordersMustNotDependOnInventoryInternals() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.acme");

        ArchRule rule = noClasses()
                .that().resideInAPackage("com.acme.orders..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.inventory.internal..");

        rule.check(classes);
    }
}
```

The test fails if code in Orders imports or calls a class in Inventory's internal package. Orders can still depend on `com.acme.inventory.api`. Similar rules can be extended to persistence packages, ORM entities, or adapters if a module organizes those packages separately.

An architecture test does not replace contract reviews. It verifies package dependency direction; reviewers still need to check whether the API leaks internal data through DTOs, mutable objects, or persistence types.

ArchUnit protects dependencies in source code, but it cannot stop a module from using JDBC to write raw SQL targeting another module's tables if both share the same database credentials. For systems requiring stronger boundaries, use separate schemas/databases or database permissions restricting each module to reading/writing only its own data. Persistence adapters can also be placed under `inventory.internal` so the rule above covers the storage implementation as well.

## 9. Managing changes to internal APIs

Internal APIs also need controlled evolution. When a contract is used by multiple modules, changing fields or semantics can impact multiple callers.

- Prefer adding optional fields or new methods with clear default semantics; do not add data just because it "might be needed."
- Do not change the meaning of existing enums/results without evaluating callers.
- When a breaking change is necessary, locate all consumers, migrate incrementally, and delete the old contract only once no callers remain.
- Keep DTOs immutable, small, and validated at the boundary.
- Do not return entities or internal collections that callers could mutate.
- Document error, transaction, and idempotency semantics explicitly in the contract.

A real-world stock reservation API might need a `reservationId` to prevent deducting stock twice when requests are retried. Add that field only once its semantics are defined: repeating the same ID returns the previous result, while reusing the same ID with a different payload must be rejected. Do not just add a generic metadata `Map` to postpone contract decisions.

## 10. Transactions and data ownership

An internal API does not automatically solve distributed problems. If Orders and Inventory share a single database, transaction boundaries must still be defined by the architecture. If each module has its own store, do not open cross-module transactions as if the two modules were a single repository.

For stock reservation operations, Inventory must ensure checking and updating quantities are atomic. A conditional update statement or appropriate locking may be necessary so two concurrent requests cannot reserve the last remaining items simultaneously.

If the order placement workflow requires coordinating multiple modules and cannot use one atomic transaction, consider a workflow/saga, pending states, and compensating actions. Do not let Orders update Inventory tables directly to "simplify" coordination; doing so breaks data ownership and makes invariants hard to protect.

## 11. Common pitfalls

| Anti-pattern | Consequence | How to improve |
| --- | --- | --- |
| Orders queries Inventory tables directly | Depends on another module's schema and invariants | Call a capability API |
| Returning JPA entities over the API | Leaks lazy loading, mapping, and mutable state | Return DTO/record contracts |
| Exposing repositories for convenient reuse | Callers bypass use cases and domain rules | Keep repositories inside the owning module |
| Using a generic `getData` API returning `Map` | Vague contract, hard to test and evolve | Typed commands/results with clear semantics |
| Letting modules call internal classes | Depends on implementation | Depend only on the API package |
| Sharing tables to avoid APIs | Modules write concurrently and contend over invariants | One module owns each dataset |
| Adding versions/abstractions too early | Increases maintenance cost | Version only when consumers and compatibility needs exist |

## 12. Module API design checklist

1. Does every dataset have a clear owning module?
2. Do callers express needs via business capabilities?
3. Does the API expose only the necessary commands, results, and interfaces?
4. Do entities, repositories, ORM models, and schemas stay inside the owning module?
5. Are DTOs immutable, strongly typed, and free of references to internal objects?
6. Are business outcomes distinguished from technical errors?
7. Do consumer tests require only a fake of the API contract?
8. Does the owning module separately test its domain logic and persistence adapter?
9. Do architecture tests prevent dependencies on internal packages?
10. Do transactions, concurrency, and idempotency have appropriate semantics?

## 13. Self-assessment exercises

**Exercise A — Ownership.** Orders needs to know stock availability. Why is querying the `inventory_stock` table directly risky?

*Hint:* Orders becomes coupled to the schema and may read data that does not reflect reservation rules. Inventory should expose an appropriate capability.

**Exercise B — Contract design.** Should the reservation API return `StockItem` or `ReservationResult`?

*Hint:* Return a result describing the business outcome. `StockItem` is an internal model, not data the caller needs to own.

**Exercise C — Testing.** An Orders test needs to verify mapping `INSUFFICIENT_STOCK` to `OUT_OF_STOCK`. Does it need to spin up the Inventory database?

*Hint:* No. Use a fake `StockReservation`; Inventory tests the database separately in its own integration tests.

**Exercise D — Preventing violations.** How do you detect a developer importing `com.acme.inventory.internal.StockItem` into Orders?

*Hint:* Use an ArchUnit rule forbidding Orders packages from depending on Inventory's internal package, combined with contract code reviews.

## 14. Takeaways

**The module that owns the data must also own the rules for changing that data.** Other modules communicate through internal APIs describing capabilities, commands, and results; entities, repositories, ORMs, and schemas remain inside the owning module.

Test consumers using contract fakes, test implementations inside the owning module, and use architecture tests to block cross-module dependencies. When coordinating transactions or retries is required, define explicit semantics instead of letting callers write directly into each other's data. This keeps modules independently evolvable and preserves the Dependency Rule.
