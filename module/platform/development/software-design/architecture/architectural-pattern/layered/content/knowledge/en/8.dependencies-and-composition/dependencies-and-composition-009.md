# Limiting Shared Code, Overly Broad Libraries, and Unnecessary Interfaces

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software with layered architecture. In the **Dependency Organization and Application Composition** chapter, we examine how to limit shared code, choose libraries tailored to actual needs, and decide when an interface is necessary. These choices directly affect cohesion, change scope, and testability across layers.

## 1. Code Sharing Is Not a Goal in Itself

When two places have similar code snippets, the common reflex is extracting them into a `CommonUtils` class or `shared` module. That approach can reduce duplication, yet also introduces a dependency that multiple components must carry together. If two similar snippets happen to share a few lines by coincidence while serving two different concepts, forcing them to share can cause changes on one side to break the other.

For example, two modules both need to normalize an identifier code. Initially both call `trim()` and convert to uppercase. Later, customer codes must preserve lowercase because they are case-sensitive, while warehouse codes still need uppercase normalization. If both rules were merged into `StringUtils.normalizeCode(...)`, changing it for one module can break the other module.

Before creating shared code, ask:

- Are both places solving the same business or technical concept?
- Do their rules share the same meaning and the same reason to change?
- Can a stable contract be described that both sides genuinely need?
- Does the benefit of reducing duplication outweigh dependency, version coordination, and maintenance costs?

If the answer is unclear, keeping two separate implementations can be a reasonable choice. A little controlled duplication is often cheaper than the wrong abstraction, especially when two business flows may still evolve in different directions.

## 2. Sharing by Concept and Ownership Scope

Shared code should have a small scope, clear owner, and specific purpose. You can share a value object such as `Money`, an agreed time-formatting rule, or an event contract consumed by multiple modules. Such components have defined semantics and consumers know what they are depending on.

Conversely, a `common` module containing everything from string handling and dates to database access and email sending often becomes a dependency hub. Modules needing just one tiny function end up referencing a huge package; changes in common can trigger building, testing, and releasing many unrelated components.

A clearly scoped structure might look like:

```text
orders/
  domain/
  application/
  infrastructure/
inventory/
  domain/
  application/
  infrastructure/
shared-kernel/
  money/
  identifiers/
```

`shared-kernel` should contain only concepts genuinely co-owned by modules with coordinated change rules. It is not a dumping ground for any class whose module is unclear. If two modules merely need to exchange information, sometimes a small DTO or event contract at the integration boundary is more appropriate than sharing an entire domain model.

### When Should You Extract?

Suppose `Order` and `Shipment` both have an identifier. Do not immediately create a `BaseEntity` superclass just so both classes share an `id` field. If the two identifiers have different lifecycles, generation rules, or formats, they are not necessarily the same concept. If they genuinely share a specific `OrderId` or `ShipmentId` type with concrete behavior, share that type rather than a generic superclass.

Extract when a stable concept exists, multiple places share the same need, and an abstraction expresses rules better. Avoid extracting solely because two code snippets currently look alike.

## 3. Limiting Library Dependency Surface Area

Libraries enable reusing battle-tested code, yet every dependency brings along APIs, versions, transitive dependency trees, and operational requirements. An overly broad library can make a module depend on many capabilities it does not use.

For example, a module only needs a simple data type to represent paginated results. If the application contract exposes Spring Data's `Pageable` and `Page` directly, every caller of that contract must know Spring Data. When needing to swap persistence adapters or run a use case from a non-Spring process, framework types have spread beyond the storage layer.

Instead, small types owned by the application contract can be defined:

```java
package com.example.orders.application;

public record PageRequestData(int page, int size) {
    public PageRequestData {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be between 1 and 100");
        }
    }
}

public record PageResult<T>(
    java.util.List<T> items,
    int page,
    int size,
    long totalElements
) {}
```

The Spring Data adapter converts `PageRequestData` into `PageRequest` when calling the repository and converts `Page` into `PageResult` before returning. Application depends only on a right-sized contract.

That does not mean every library must be wrapped. If a small application knowingly accepts Spring Data in the application layer, using `Pageable` directly can reduce mapping code. This simply needs to be recognized as a framework-coupling decision and kept within an appropriate scope.

### Choosing Dependencies Based on Actual Capabilities Needed

When adding a library, verify:

- Which APIs of the library does the module need, and can a smaller artifact be used?
- Is the dependency compile/runtime/test, or needed only inside one adapter?
- Are transitive dependencies brought in even though the module does not use them?
- Are the library's APIs exposed in public methods, DTOs, or interfaces of the module?
- Will version upgrades affect compatibility, security, or operations?

With Gradle, the `implementation` configuration typically keeps a dependency within the module's implementation scope, whereas `api` intentionally puts the dependency on consumers' compile classpaths. Do not use `api` out of habit if the dependency's types are not part of the public contract. With Maven, also inspect dependency scopes and published transitive dependencies.

For example, a persistence module may depend on Spring Data JPA, while the domain module uses only standard Java. If domain imports `JpaRepository` or ORM annotations, technical dependencies have crossed the intended boundary.

## 4. Adapters Help Isolate External Libraries

When an external library or service needs to be swappable, testable, or configured independently, an adapter can translate its API into a small contract owned by application or domain.

For example, a use case needs to send a payment request. The application contract may describe only the required capability:

```java
package com.example.orders.application;

public interface PaymentGateway {
    PaymentResult charge(ChargeRequest request);
}
```

The use case uses the contract:

```java
public class PayOrderService {
    private final PaymentGateway payments;

    public PayOrderService(PaymentGateway payments) {
        this.payments = payments;
    }

    public PaymentResult handle(PayOrderCommand command) {
        ChargeRequest request = new ChargeRequest(
            command.orderId(), command.amount(), command.currency());
        return payments.charge(request);
    }
}
```

The adapter in infrastructure translates that contract to the provider's SDK:

```java
@Component
class AcmePaymentGateway implements PaymentGateway {
    private final AcmePaymentsClient client;

    AcmePaymentGateway(AcmePaymentsClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        AcmeChargeResponse response = client.createCharge(
            request.orderId().value(),
            request.amount().minorUnits(),
            request.currency().getCurrencyCode());

        return mapResult(response);
    }
}
```

`AcmePaymentsClient` and `AcmeChargeResponse` are types from the external SDK, appearing only inside the adapter. If switching providers, the adapter can be replaced while the use case continues working with `PaymentGateway`, provided contract semantics remain suitable.

Not every dependency needs a separate adapter. Create a boundary when a library is a volatile detail, has a proprietary protocol, is hard to test, or should not appear in inner-layer APIs. For a small, stable library accepted within the module scope, an extra wrapper may add no value.

## 5. Interfaces Are Not Something to Create for Every Class

An interface is useful when it expresses a meaningful contract independent of one concrete implementation. Common reasons include:

- Multiple valid implementations exist, such as local file storage and object storage.
- External systems need to be decoupled to test use cases with fakes or stubs.
- Dependency direction needs inverting: the application layer owns the port, the infrastructure layer implements the port.
- An intentional extension point is needed, such as multiple pricing strategies by contract type.
- You want to define the small API callers need, while the implementation contains many more details.

Interfaces do not automatically make code easy to change. If an interface merely mirrors every method of a class, always has only one implementation, and provides no test boundary or real substitutability, it may only increase file count and navigation steps when reading code.

Example of an unnecessary abstraction:

```java
public interface OrderNumberFormatter {
    String format(OrderId id);
}

public class DefaultOrderNumberFormatter implements OrderNumberFormatter {
    @Override
    public String format(OrderId id) {
        return "ORD-" + id.value();
    }
}
```

If formatting is a fixed rule of one module with no need for substitution, a concrete class or a method on a value object can be used. An interface is only worth keeping when it creates a boundary callers need.

### Do Not Create Interfaces Just to Mock

Some teams create interfaces for every service in order to mock them in unit tests. However, a service can be tested by injecting a lightweight real collaborator, using fakes at controlled boundaries, or testing behavior directly without mocking every internal class.

If a class is pure logic, has few dependencies, and has no side effects, testing it directly is usually simpler than creating an interface just to replace it with a mock. Over-mocking can also cause tests to verify current implementation details rather than preserved behavior.

## 6. Interfaces Should Describe the Caller's Needs

A good contract does not need to mirror the full API of its implementation. It should provide only the operations the caller genuinely needs.

For example, a use case only needs to find and save an order:

```java
public interface OrderRepository {
    java.util.Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Do not force a use case to depend on a giant repository interface containing dozens of queries, batch operations, reporting queries, and admin APIs if it only needs two operations. Ports can be split by role or use case, as long as boundaries reflect real needs and do not spawn dozens of fragmented, hard-to-manage interfaces.

An interface should also avoid leaking implementation details. For instance, `OrderRepository` should not accept `EntityManager`, `JpaSpecificationExecutor`, `HttpServletRequest`, or a payment SDK type. If such types appear in the contract, technical details have leaked to the caller.

## 7. Composition Root: Where Implementations Are Wired

When using interfaces and adapters, the application needs a place to select concrete implementations and wire dependencies. That place is typically called the **composition root**. In a Spring Boot application, bean configuration and dependency injection usually fulfill this role.

```java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(AcmePaymentsClient client) {
        return new AcmePaymentGateway(client);
    }
}
```

`PayOrderService` accepts only `PaymentGateway`. The composition root decides to supply `AcmePaymentGateway`. When running integration tests, configuration can supply a different implementation. Centralizing implementation selection at the wiring point keeps business classes from instantiating SDKs themselves or deciding the running environment themselves.

Do not call `new AcmePaymentsClient(...)` inside domain entities or application services. Doing so makes business classes create dependencies themselves, hindering lifecycle control, configuration, and test substitution.

## 8. Avoiding Shared Modules Becoming Dependency Hubs

A module used by many other modules needs a small and stable public API. If a `common` module depends backward on `orders`, `inventory`, or Spring Web to support a utility, the dependency graph becomes hard to understand and can form dependency cycles.

Prefer a clearly directed dependency graph:

```mermaid
flowchart TD
    O[Orders] --> S[Small Shared Kernel]
    I[Inventory] --> S
    A[Application Composition] --> O
    A --> I
    A --> P[Infrastructure Adapters]
```

Shared Kernel does not know the business modules using it. The composition module can depend on concrete modules to wire the application, whereas Domain does not need to depend backward on the composition root.

When a shared module changes frequently or requires synchronized releases with every caller, that signals the sharing scope may be too broad. Consider moving components back to the module owning that concept, creating a small integration contract, or separating stable APIs from implementations.

## 9. How to Evaluate an Abstraction Before Keeping It

An interface, base class, or shared module should be able to answer these questions:

1. Which concept or contract does it represent?
2. Who are the callers, and which methods do callers genuinely need?
3. Are there multiple implementations or a boundary needing control?
4. Which modules will changes to this abstraction impact?
5. Does it pull in unnecessary framework or library dependencies?
6. Could it be replaced with simpler code while keeping required testability and flexibility?

If callers, meaning, or reasons to change cannot be identified, the abstraction may have been created prematurely. Start from real needs, then extract when a stable contract emerges.

## 10. Checking Dependencies and Maintenance

Dependency rules should be reflected in module structure and checked automatically when the system is large enough. Gradle/Maven module boundaries, the Java Platform Module System, or ArchUnit can be used to detect:

- Domain importing Spring Web, Spring Data, or external SDK packages.
- A business module depending on another module's implementation module instead of its published API.
- Shared modules depending backward on calling modules.
- Dependency cycles between packages or modules.
- Implementation library types unexpectedly exposed through public APIs.

Beyond static checks, inspect the dependency tree when adding libraries, check artifact size, and monitor versions with vulnerabilities or end-of-support status. No complex checking pipeline is needed for a small application; governance should be proportionate to module count, maintainer count, and the cost of a dependency change.

## 11. Quick Decision Examples

| Situation | Usually Reasonable Decision | Rationale |
|---|---|---|
| Two modules have two different code-normalization rules | Keep separate implementations | Similar lines of code yet different semantics |
| Multiple modules use the same `Money` type with unified currency rules | Consider sharing value object | Shared concept and invariants |
| Use case needs to call a payment provider | Create port and adapter | Isolates external protocol and supports swapping/testing |
| Pure Java class with one stable formatting rule | Use concrete class or method | An interface may not create a useful boundary |
| Application module exposes `Pageable` despite wanting Spring Data independence | Use dedicated pagination type | Limits framework bleeding across contracts |
| Common module holds email, SQL, strings, and order business logic | Split by concept and owner | Reduces unrelated dependencies and prevents dependency cycles |

## 12. Key Takeaways

Share code only when places genuinely share a stable concept and rule; avoid turning `common` into a catch-all. Choose libraries based on needed APIs, confine dependencies to appropriate modules, and keep framework types out of contracts if wanting independent boundaries. Interfaces are valuable when expressing caller needs, creating substitution points, enabling testing, or inverting dependencies; there is no need to create an interface for every class just to add abstractions. The composition root is where implementations are chosen and wired. Evaluate every abstraction by its callers, reasons to change, blast radius, and maintenance cost, then keep the dependency graph small, clearly directed, and easy to verify.
