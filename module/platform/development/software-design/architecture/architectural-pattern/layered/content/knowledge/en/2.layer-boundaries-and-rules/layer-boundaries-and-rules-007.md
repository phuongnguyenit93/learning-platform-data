# Limiting APIs and Preventing Upper Layers from Accessing Lower-Layer Implementation Details

> Chapter: **Layer Boundaries and Rules**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. This lesson focuses on a specific design rule: each layer exposes only the operations callers need to know, while implementation details must remain inside the layer that owns them. As a result, an upper layer can use a capability without having to understand how the lower layer stores data, which libraries it uses, or how it organizes internals.

## 1. What Is a Layer's API?

Upon hearing "API," many people immediately think of HTTP endpoints such as `GET /orders`. In layered architecture, API has a broader meaning: it is **the programmatic contract a layer provides for other layers to use**. That contract can consist of interfaces, classes, methods, input/output data types, and error conventions.

For example, the Application layer can provide order-creation capability via `CreateOrderUseCase`. Presentation calls that contract without needing to know which class implements the use case. Similarly, Application may need the ability to persist an order via an `OrderStore` interface; the Infrastructure layer supplies an adapter implementing that interface with JPA.

A layer's API should answer these questions:

- Which operations are callers allowed to request?
- What data must be passed in, and what result is returned?
- Which preconditions must be satisfied?
- How are errors or failure outcomes represented?
- Do callers need to know details about frameworks, protocols, or storage technology?

The API is the contract that callers are permitted to depend on. Helper classes, queries, table schemas, internal algorithms, and implementation libraries do not automatically become part of the API merely because they exist in the source code.

## 2. Why Limit the API?

Suppose a controller calls a Spring Data repository directly, receives a JPA entity, and converts it into an HTTP response itself. The controller then knows the endpoint, the entity type, the query mechanism, and part of the storage structure. If column names, entity relationships, pagination style, or persistence technology change, those changes can ripple up into the controller and other layers.

Another problem is that an upper layer may use an internal detail in a way the owning layer never intended. For example, a controller calls `saveAndFlush()` simply because that method is available on `JpaRepository`, even though the use case should not decide flush timing. Once multiple places depend on that detail, changing the implementation becomes difficult.

Limiting APIs brings three main benefits:

1. **Reduced coupling:** callers know only a stable contract and do not need to import internal classes.
2. **Preserved control:** the owning layer can change internal algorithms, data structures, or libraries as long as it continues to satisfy the contract.
3. **Clarified responsibility:** the API shows what capabilities a layer intends to offer; operations outside the contract are considered off-limits to consuming layers.

## 3. Distinguishing Contracts from Implementation Details

Consider saving an order. The contract Application needs might simply be:

```java
package com.example.shop.application.port.out;

import com.example.shop.domain.Order;

public interface OrderStore {
    Order save(Order order);
}
```

This interface describes the capability to save an order using application concepts. It does not say that data must reside in PostgreSQL, use JPA, or sit in a table named `orders`.

Infrastructure can implement the contract using Spring Data JPA:

```java
package com.example.shop.infrastructure.persistence;

import com.example.shop.application.port.out.OrderStore;
import com.example.shop.domain.Order;
import org.springframework.stereotype.Repository;

@Repository
public class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    public JpaOrderStore(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Order save(Order order) {
        OrderEntity entity = OrderEntity.fromDomain(order);
        OrderEntity saved = repository.save(entity);
        return saved.toDomain();
    }
}
```

`SpringDataOrderRepository`, `OrderEntity`, and entity conversion logic are implementation details. They belong to Infrastructure's persistence area. When Application calls `OrderStore`, it does not need to know those classes exist.

In this organization, the interface is placed on the side needing storage capability (Application), while the implementing adapter sits on the technical side (Infrastructure). This is a common application of Dependency Inversion. In other projects, interface placement may differ depending on conventions and architectural style; what matters is that the contract the consuming layer relies on is not forced to depend on a specific storage library's API.

## 4. Preventing Upper Layers from Reaching Into Lower-Layer Details

Consider the following poor example:

```java
@RestController
class OrderController {
    private final SpringDataOrderRepository repository;

    OrderController(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @PostMapping("/orders")
    OrderEntity create(@RequestBody OrderEntity request) {
        return repository.save(request);
    }
}
```

The controller directly depends on a Spring Data repository and a JPA entity. It can inadvertently expose persistence fields, lazy relationships, property names, or technical state over HTTP. It also bypasses use case orchestration and business rule checks.

A clearer design has Presentation call an Application API:

```java
package com.example.shop.application.api;

public interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}
```

```java
package com.example.shop.presentation;

@RestController
class OrderController {
    private final CreateOrderUseCase createOrder;

    OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping("/orders")
    OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        var command = new CreateOrderCommand(
            request.productId(), request.quantity());
        var result = createOrder.execute(command);
        return OrderResponse.from(result);
    }
}
```

Application provides a use-case-oriented contract. The controller converts HTTP data into a command and maps the result into a response. Fetching data, invoking domain rules, and saving the order are coordinated inside Application. The controller does not need to call repositories or know how entities are persisted.

In this example, `CreateOrderCommand` and `CreateOrderResult` belong to the Application contract. `CreateOrderRequest` and `OrderResponse` belong to Presentation because they reflect HTTP communication formats. Converting between data types prevents external API changes from automatically propagating into the domain model.

## 5. Choosing API Contents for Stability

A good API does not necessarily have many interfaces. It needs to be small enough for callers to understand, yet clear enough for the owning layer to control behavior.

### Expose Only the Operations Callers Need

If a use case only needs to save an order, the contract can provide `save(Order)`. Do not expose all methods of `JpaRepository` outward just because the framework already defines them. A general CRUD API may make sense for certain data modules, yet it is usually too broad when used as a contract for a business use case.

### Use Data Types Belonging to the Contract

Avoid having Application APIs return `OrderEntity`, `EntityManager`, `JpaRepository`, `HttpServletRequest`, or database-vendor-specific types. Those types drag technology details onto callers.

Use commands, results, DTOs, or domain models matched to the boundary being designed. For example, Presentation can receive `OrderResponse`, Application returns `CreateOrderResult`, and the persistence adapter converts between `Order` and `OrderEntity`. Not every layer needs a separate DTO for every method; create conversion types only when they protect a contract or accurately represent a responsibility.

### Specify Results and Errors Explicitly

A contract should define how cases such as product not found, invalid quantity, or inability to create an order are represented. You can use business exceptions, result types, or another convention consistent with the project. Presentation can map application errors to appropriate HTTP codes, while Application should not throw servlet-specific or database-driver exceptions directly across the boundary.

Do not let API behavior rely on implicit details such as a method returning `null` when not found, or an arbitrary persistence exception bubbling up from deep inside. Callers need to know what can happen and how to handle it.

### Place Transactions Where the Use Case Is Owned

In Spring applications, transaction boundaries are usually placed on the Application service because it coordinates a use case that may involve multiple operations. Controllers should not decide when to flush or commit through a repository API. Infrastructure executes persistence operations within the transaction scope established by the design. Some systems have different transaction requirements; exact placement should reflect the data consistency boundary of the use case.

## 6. Hiding Details with Java Package and Module Structure

In Java, the `public` keyword makes a class or method accessible from elsewhere if the package is visible; members without an access modifier have package-private visibility, accessible only within the same package. You can leverage this to keep helpers and implementation classes narrowly scoped.

For example, within the `application.internal` package, helper classes can be package-private:

```java
package com.example.shop.application.internal;

final class OrderPricingPolicy {
    // Pricing detail used only within this package.
}
```

Meanwhile, the contract Presentation needs to use can reside in a separate API package and be declared `public`:

```java
package com.example.shop.application.api;

public interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}
```

Note that subpackages are not child packages with respect to Java access control. `application.api` and `application.internal` are two distinct packages; a package-private type in `application.internal` cannot be accessed from `application.api` just because the directory names share a prefix.

In systems divided into Java modules (JPMS), `module-info.java` can `exports` only the public API packages while leaving implementation packages unexported:

```java
module com.example.shop.application {
    exports com.example.shop.application.api;
}
```

Other modules can use exported types, whereas unexported internal packages do not become part of the module's public API. JPMS is a mechanism that reinforces boundaries at the module level; projects not using JPMS can still organize packages and enforce access rules through conventions and architecture checks.

Renaming a package to `internal` or `impl` is only a signal to readers; it does not automatically block access. To give rules teeth, combine Java visibility modifiers, module boundaries where appropriate, and dependency checks.

## 7. Keeping Dependency Direction Aligned with API Boundaries

In a typical layered flow, Presentation uses Application APIs; Application uses Domain and the contracts it needs; Infrastructure implements those data-access or external-integration contracts. Execution flow may travel from Application to an adapter to read/write data, while source-code dependency direction continues to point toward stable interfaces.

The diagram below illustrates the difference between where a contract is called and where it is implemented:

```mermaid
flowchart TD
    P[Presentation<br/>OrderController] -->|calls| A[Application API<br/>CreateOrderUseCase]
    A --> S[Application service<br/>orchestrates use case]
    S -->|depends on| R[OrderStore<br/>port / contract]
    I[Infrastructure adapter<br/>JpaOrderStore] -.->|implements| R
    I --> J[Spring Data JPA]
    J --> DB[(Database)]
```

Solid arrows show runtime calls or high-level coordination; the dashed arrow shows the adapter implementing the contract. The diagram does not require every project to put interfaces in the exact packages shown in the example, yet it highlights a key point: Application knows `OrderStore`, while `OrderStore` does not need to know `JpaOrderStore`.

Rules to avoid violating:

- Presentation importing `infrastructure.persistence` to call repositories directly.
- Domain importing HTTP annotations or classes such as `@RestController` or `HttpServletRequest`.
- Application returning JPA entities outward for the controller to serialize itself.
- Infrastructure calling back into controllers or depending on HTTP response DTOs.
- One layer directly accessing internal classes of another layer instead of calling the published API.

If a case needs a shortcut for performance or a specialized read query, design a dedicated read API with a clear purpose and document that rule. Do not turn exceptions into unrestricted access.

## 8. Verifying and Maintaining API Boundaries

API boundaries need regular verification because one convenient import can undermine the original design. Multiple approaches can be combined:

| Verification Method | What Can It Detect? | When Appropriate |
|---|---|---|
| Package and import review | Upper layers calling implementation classes or internal packages | Routine change reviews |
| Java visibility check | Helpers or implementations exposed more broadly than needed | When designing packages and classes |
| JPMS `exports` | Other modules accessing unexported packages | Applications split into Java modules |
| ArchUnit | Packages violating dependency rules, e.g., presentation depending on infrastructure | Projects wanting automated architectural checks |
| Contract/integration tests | Adapters failing to fulfill behavior specified by an interface | When one or more adapters exist for a contract |

Example of a simple ArchUnit rule forbidding Presentation from depending on Infrastructure:

```java
@Test
void presentationMustNotDependOnInfrastructure() {
    noClasses()
        .that().resideInAPackage("..presentation..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..")
        .check(new ClassFileImporter().importPackages("com.example.shop"));
}
```

This snippet illustrates the idea of package checking; when applying it, configure the root package and ArchUnit version properly for the project. Additional rules can enforce that Domain does not depend on Presentation/Infrastructure and Application does not depend on concrete adapters.

When multiple adapters implement the same port, contract tests verify that they satisfy the same observable behavior. For instance, a JPA adapter and a fake in-memory test adapter must both save orders and return results according to `OrderStore`'s conventions.

## 9. Signs an API Is Leaking

When reviewing a change, watch for these signs:

- One layer has to import multiple classes from another layer's implementation package.
- Renaming a database column or changing persistence annotations forces edits to a controller.
- A controller must check lazy-loading state or manually initialize JPA relationships before returning a response.
- A public method accepts or returns framework-specific types outside that layer's responsibility.
- An API exposes too many internal methods with no legitimate callers.
- One layer can call any class in a lower layer directly, making it impossible to know which contract is actually supported.

When encountering these signs, trace the callers and why they need the data. Then identify the operation that genuinely needs to be public, choose data types suited to the contract, move conversion or orchestration back to the owning layer, and add verification rules to keep the unwanted dependency from returning.

## Key Takeaways

- A layer's API is the programmatic contract between layers, covering operations, data types, and behavioral conventions.
- Upper layers should depend only on published APIs; implementations, persistence entities, queries, and helpers are internal details.
- Use interfaces, contract-aligned data types, Java access modifiers, and package/module boundaries to restrict visibility.
- In Spring, controllers should call Application APIs; Application works through required contracts; Infrastructure adapters implement those contracts with concrete technologies.
- A naming convention like `internal` is not enough to enforce boundaries. Use JPMS, ArchUnit, and contract tests to uphold rules.
- Expose only what callers need, and keep error behavior, inputs/outputs, and transaction responsibilities explicit.
