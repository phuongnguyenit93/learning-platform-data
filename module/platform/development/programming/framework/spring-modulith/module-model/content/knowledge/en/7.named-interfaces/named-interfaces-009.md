# Keeping Named Interfaces Stable When Changing Implementations

A named interface is a contract that an application module exposes for other modules to use. When a module replaces its repository, persistence framework, algorithm, or internal package structure, consumers should continue to work if the public contract does not change. Therefore, to change implementations safely, design named interfaces around business needs and keep implementation types inside the owning module.

Within **SPRING_MODULITH_MODULE_MODEL**, named interfaces help define public APIs and control dependencies between packages in a Spring Boot application. `ApplicationModules.verify()` can protect architectural boundaries, but it does not automatically guarantee business semantics or contract compatibility. The team needs to combine API design, contract testing, and a controlled change process.

## 1. A named interface is a public contract

An application module can contain an API package and multiple implementation packages. For example, `inventory` exposes stock operations through the `api` named interface:

```text
com.acme.shop.inventory
├── api
│   ├── package-info.java
│   ├── InventoryOperations.java
│   └── ReservationResult.java
└── internal
    ├── InventoryOperationsImpl.java
    ├── JpaInventoryRepository.java
    └── InventoryEntity.java
```

In `api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The types in the `api` package form an exposed surface. Other modules can be allowed to depend on this surface. Types in `internal` remain implementation details of `inventory`, even if a class there has the `public` modifier.

A named interface is a group of types exposed by package; it does not have to contain only Java `interface` types. Still, the types placed in the group should be chosen intentionally because any of them can become part of the contract that consumers rely on.

## 2. Design contracts around business intent, not implementation technology

Suppose `orders` needs to ask `inventory` to reserve a quantity of stock. The public contract should describe the business action and result that the caller needs:

```java
package com.acme.shop.inventory.api;

public interface InventoryOperations {

    ReservationResult reserve(String orderId, String sku, int quantity);
}
```

The result can be a simple public data type:

```java
package com.acme.shop.inventory.api;

public record ReservationResult(
    boolean accepted,
    String reservationId,
    String reason
) {}
```

This contract makes it clear that the consumer requests a stock reservation and receives an accepted or rejected outcome. It does not reveal whether the module uses JPA, JDBC, SQL, Redis, or a specific algorithm.

Avoid putting the following types into the API if they only serve the implementation:

- JPA entities or objects mapped directly to database tables.
- Spring Data repositories, `EntityManager`, `JdbcTemplate`, or framework-dependent types.
- Configuration classes, caches, transaction adapters, or internal helpers.
- Data types structured to mirror database schemas rather than business needs.

If the API returns `InventoryEntity`, consumers may come to rely on column names, entity relationships, or lazy-loading behavior. When the persistence model changes, internal changes spill over into modules using the API. Using DTOs or value types dedicated to the contract gives the owning module greater independence to evolve its storage model.

## 3. Keep implementations in the internal package

The implementation can use Spring Data JPA and its own entities without changing the API:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.api.InventoryOperations;
import com.acme.shop.inventory.api.ReservationResult;
import org.springframework.stereotype.Service;

@Service
public class InventoryOperationsImpl implements InventoryOperations {

    private final JpaInventoryRepository repository;

    public InventoryOperationsImpl(JpaInventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public ReservationResult reserve(String orderId, String sku, int quantity) {
        // Check stock and update data using the internal repository.
        // Transaction and persistence details stay inside the inventory module.
        var outcome = repository.reserve(orderId, sku, quantity);
        return new ReservationResult(
            outcome.accepted(),
            outcome.reservationId(),
            outcome.reason()
        );
    }
}
```

`JpaInventoryRepository` and the entity reside in `internal`. Only `inventory`'s implementation uses them. Consumers only know `InventoryOperations` and `ReservationResult`.

The `orders` module declares a dependency on the named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

The consumer injects the contract:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.api.InventoryOperations;
import com.acme.shop.inventory.api.ReservationResult;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryOperations inventory;

    public OrderPlacement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void place(String orderId, String sku, int quantity) {
        ReservationResult result = inventory.reserve(orderId, sku, quantity);

        if (!result.accepted()) {
            throw new IllegalStateException(result.reason());
        }
    }
}
```

`orders`'s dependency goes through `inventory::api`. If `inventory` replaces `JpaInventoryRepository` with JDBC or another storage mechanism, the consumer does not need to change as long as the exposed contract and behavior remain compatible.

## 4. What must stay stable in a contract

A stable contract is not just about keeping package names and method names unchanged. Consumers also depend on data types, semantics, preconditions, and result handling.

| Contract element | What to keep stable |
|---|---|
| API package name and location | The named interface continues to be recognized under the same name and exposed package |
| Method names and signatures | Do not arbitrarily rename or remove methods, or change parameter or return types |
| Parameter semantics | Units of measurement, ID formats, nullability rules, and valid ranges must remain clear |
| Result semantics | Consumers consistently interpret success, rejection, and intermediate outcomes |
| Exceptions and business errors | Distinguish expected business errors from infrastructure failures; do not silently change error reporting |
| Transaction semantics | Clarify whether an operation is already committed or only accepted, and what consistency scope is guaranteed |
| Side effects | Do not silently alter behaviors such as emitting events, sending notifications, or updating other data |

For example, the `reserve(sku, quantity)` method must have clear conventions regarding the unit of `quantity`, how zero or negative quantities are handled, and the result when stock is insufficient. If a new implementation interprets `quantity` in a different unit, the Java signature remains identical, yet the contract has been semantically broken.

Keep the API small and express the exact business decisions that consumers need. The more details a contract exposes, the harder it becomes to change without affecting consumers.

## 5. Replacing the implementation without changing the named interface

Suppose `inventory` initially uses JPA:

```text
inventory::api
    InventoryOperations
    ReservationResult

inventory::internal
    InventoryOperationsImpl
    JpaInventoryRepository
    InventoryEntity
```

Later, the team switches to JDBC:

```text
inventory::api
    InventoryOperations       // kept unchanged
    ReservationResult         // kept unchanged

inventory::internal
    InventoryOperationsImpl   // can change
    JdbcInventoryRepository   // replaces the JPA repository
    InventoryRow              // new storage model
```

Consumers still call `InventoryOperations.reserve(...)`. Changing repositories, entities, SQL queries, mappings, or algorithms stays inside `inventory`. This is the primary benefit of separating public contracts from implementations.

A migration workflow can include:

1. Identify the public types currently used by consumers.
2. Create the new implementation inside `internal` while preserving the API signatures.
3. Run unit and integration tests of the owning module to verify the new behavior.
4. Check Spring bean wiring to ensure only the intended implementation is selected.
5. Run consumer tests and architecture checks with `ApplicationModules.verify()`.
6. Switch configuration or swap the implementation bean once results are verified.
7. Remove the old implementation once it is no longer in use.

During transition, avoid registering two beans simultaneously that implement the same contract without a clear selection rule such as `@Primary` or a qualifier. The fact that Spring Modulith validates module dependencies does not guarantee that Spring dependency injection will pick the intended bean when multiple implementations exist.

## 6. Distinguishing compatible changes from contract-breaking changes

Some internal changes normally do not affect consumers:

- Replacing JPA with JDBC or swapping persistence libraries.
- Renaming internal implementation or repository classes.
- Optimizing queries, caches, or internal algorithms.
- Reorganizing the `internal` package.
- Changing table schemas if the implementation preserves the same behavior and data through the API.

The following changes can break a contract:

- Removing or renaming a public method.
- Changing parameter or return types used by consumers.
- Moving a type out of the named interface so it is no longer exposed.
- Changing parameter semantics, units of measurement, nullability rules, or returned statuses.
- Replacing a business exception with a different exception that consumers do not handle.
- Changing transaction boundaries or effective timing in a way that causes consumers to misinterpret results.

A change can be compile-time compatible while still breaking behavioral compatibility. For instance, a method might still return `true`, but now mean "request received" whereas consumers interpret it as "stock successfully reserved". Therefore, tests should verify both signatures and business semantics.

## 7. When an API change is unavoidable

Not every contract can stay unchanged forever. When business needs require a breaking change, clarify existing consumers and provide a migration path.

One approach is to add a new contract in parallel in a new package, for example:

```text
inventory
├── api
│   ├── package-info.java               // Named Interface "api"
│   ├── InventoryOperations.java       // old contract
│   └── ReservationResult.java
├── v2
│   ├── package-info.java               // Named Interface "v2"
│   ├── InventoryReservation.java
│   └── ReservationOutcome.java
└── internal
    └── InventoryOperationsImpl.java
```

Declare the new named interface in `v2/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("v2")
package com.acme.shop.inventory.v2;
```

Consumers permitted to use the new contract can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::v2"
)
package com.acme.shop.orders;
```

This is a way to organize two coexisting API surfaces during a transition period; Spring Modulith does not manage contract versioning or migration on its own. The team must determine which consumer uses which version, how long the old contract is supported, and the criteria for removing it. Only create a new named interface when you genuinely need to maintain two distinct contracts, not for every implementation change.

A safe migration path typically looks like:

1. Publish the new contract while keeping the old contract working.
2. Migrate consumers one by one to the new contract.
3. Verify no consumers remain on the old contract.
4. Remove the old contract and update dependency rules once migration is complete.

## 8. Tests to protect named interfaces

Architecture tests confirm that dependencies between modules still obey boundaries:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

You can add a contract test to confirm the API still provides the key types:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.NamedInterface;

class InventoryApiTests {

    @Test
    void keepsInventoryApiVisible() {
        var modules = ApplicationModules.of(ShopApplication.class);
        var inventory = modules.getModuleByName("inventory").orElseThrow();
        NamedInterface api = inventory.getNamedInterfaces()
            .getByName("api")
            .orElseThrow();

        assertThat(api.contains(InventoryOperations.class)).isTrue();
        assertThat(api.contains(ReservationResult.class)).isTrue();
    }
}
```

This test protects the fact that both types remain inside the `api` named interface. It does not prove that the contract remains semantically compatible. Therefore, add unit tests for the implementation's business rules and consumer-level tests for how consumers interpret results.

| Test | What is protected |
|---|---|
| `ApplicationModules.verify()` | Dependencies and module boundaries according to Spring Modulith rules |
| Named interface model test | Key types remain part of the exposed API |
| Contract/consumer test | Consumers still understand signatures, results, and errors accurately |
| Module integration test | The new implementation performs the expected behavior through the API |

Do not treat a single test as complete proof of API stability. Each kind of test protects a different aspect of the contract.

## 9. Misconceptions to avoid

- **"Keeping the named interface name unchanged is enough."** Consumers also depend on signatures, data types, and contract semantics.
- **"Named interfaces manage versioning automatically."** This is a mechanism for exposing groups of types by package; compatibility and migration paths remain the team's design responsibility.
- **"Implementation classes must be public for Spring Modulith to recognize the API."** APIs should be exposed intentionally; implementations reside in internal packages and do not need to become contracts for other modules.
- **"Returning entities is fine because consumers only read them."** Entities still expose the persistence model and can pull in lazy loading, relationships, and schema changes.
- **"`verify()` proves there are no API breaking changes."** `verify()` checks modeled architectural rules, not full business semantics or behavioral compatibility.
- **"Every change requires creating a new named interface."** Changing internal implementations usually does not require changing the contract or interface name.

## Conclusion

To replace implementations without impacting consumers, keep named interfaces small, stable, and expressive of business contracts. Expose DTOs or value types dedicated to the API, keep entities, repositories, and framework adapters in the `internal` package, and restrict dependencies with `allowedDependencies`. When a breaking change is unavoidable, provide a clear migration path for consumers. Combine architecture tests, contract tests, and behavioral tests to protect both package boundaries and API meaning.
