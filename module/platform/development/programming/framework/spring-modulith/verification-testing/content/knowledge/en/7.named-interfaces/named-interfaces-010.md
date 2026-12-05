# Failures when internal types leak into the public API

In Spring Modulith, an application module can expose APIs through its **root package** or **named interfaces**. That boundary loses its value if the external API leaks **internal types** such as JPA entities, repositories, adapters, configuration objects, or exceptions tied to implementation details. Consumers end up coupled to things the owning module wants to evolve independently.

This lesson belongs to the **Named interfaces** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will identify leaking types, distinguish Java errors from architectural errors and runtime errors, fix contracts with clean DTOs/ports, and then verify with `ApplicationModules`, `@ApplicationModuleTest`, event tests, database/integration tests, and a **CI quality gate**.

> **Key point:** `@NamedInterface` exposes a set of types belonging to the architectural API; it **does not automatically prove API signatures are clean**, does not check data security, and does not replace Java visibility. You must design contracts intentionally, verify cross-module dependencies, and add API quality checks.

## 1. Where can "leaking into the public API" happen?

An internal type "leaking out" does not necessarily appear directly in another module's code. Sometimes it appears only in the **public signature** of an interface/facade inside a named interface; other times a developer moves the repository itself into an exposed package to resolve an access error.

Suppose an application has an `order` module owning order data and a `shipping` module that needs to look up status to prepare delivery.

```text
com.acme.shop
├── ShopApplication.java
├── order/
│   ├── tracking/
│   │   ├── package-info.java       ← @NamedInterface("tracking")
│   │   ├── OrderStatusQueries.java ← public contract
│   │   └── OrderStatus.java        ← public DTO
│   └── internal/
│       ├── OrderEntity.java        ← JPA entity
│       ├── OrderRepository.java    ← Spring Data repository
│       └── JpaOrderStatusQueries.java
└── shipping/
    ├── package-info.java           ← allowed to use order::tracking only
    └── ShippingPreparationService.java
```

In a standard **closed application module**, public types in the `order` root package form the **default API**; subpackages such as `order.internal` do not automatically become API. The `tracking` named interface selectively exposes types inside `order.tracking`.

### Two main leak directions

| Leak direction | Example | Risk |
| --- | --- | --- |
| **Placing the internal type itself into an exposed area** | Moving `OrderRepository` into `order.tracking` or the `order` root package | Other modules can depend on persistence details |
| **Letting an internal type appear in an exposed API's signature** | `OrderStatusQueries.findById()` returns `Optional<OrderEntity>` | Other modules must know the entity even though the API interface sits in the right package |

These two directions are related yet **not identical**. Structural verification can catch a consuming module referencing an unexposed type, whereas an internal type sitting in a public signature **not yet referenced by another module** may require additional contract checks.

## 2. Why is Java `public` not a Spring Modulith boundary?

Consider three access levels:

| Level | Mechanism | What is guaranteed |
| --- | --- | --- |
| Java | `public`, package-private, `private` | Whether a type/method can be accessed by other Java code under language rules |
| Providing module | Root package or `@NamedInterface` | Which types count as exposed APIs of the application module |
| Consuming module | `@ApplicationModule(allowedDependencies = ...)` | Which APIs/modules the consumer has permission to depend on |

A `public class OrderEntity` inside `order.internal` can compile when imported by `shipping` if types and classpath permit. Yet because `order` is a closed module, that relationship **is not part of the exposed API**, so `ApplicationModules.verify()` can report a violation.

Conversely, if `OrderEntity` has package-private visibility, Java blocks access from `shipping` **before** the architecture test runs. Do not misinterpret that compilation error as a message emitted by Spring Modulith.

**Opening an API package** with `@NamedInterface` does not automatically make `private` or package-private types `public`; nor does it mean `public` classes in other subpackages become exposed.

## 3. Bad example: public facade returning an internal entity

First, the `order` module exposes the `tracking` named interface. File `src/main/java/com/acme/shop/order/tracking/package-info.java`:

```java
/**
 * Order status lookup API for other business modules.
 */
@org.springframework.modulith.NamedInterface("tracking")
package com.acme.shop.order.tracking;
```

A developer writes the interface:

```java
// DO NOT USE: order/tracking/OrderStatusQueries.java
package com.acme.shop.order.tracking;

import com.acme.shop.order.internal.OrderEntity;
import java.util.Optional;
import java.util.UUID;

public interface OrderStatusQueries {
    Optional<OrderEntity> findById(UUID orderId);
}
```

Assume `OrderEntity` is `public` so this example compiles:

```java
// order/internal/OrderEntity.java — persistence type illustration
package com.acme.shop.order.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;

    private String status;

    protected OrderEntity() {}

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

The `OrderStatusQueries` interface sits in **the right exposed location**, yet `Optional<OrderEntity>` in its signature pulls the contract into `order.internal`. If `shipping` needs to work with the result, it is forced to know about the entity:

```java
// EXAMPLE OF INVALID DEPENDENCY ON shipping'S SIDE
package com.acme.shop.shipping;

import com.acme.shop.order.tracking.OrderStatusQueries;
import com.acme.shop.order.internal.OrderEntity;
import java.util.Optional;
import java.util.UUID;

class BadShippingService {

    private final OrderStatusQueries orders;

    BadShippingService(OrderStatusQueries orders) {
        this.orders = orders;
    }

    Optional<OrderEntity> load(UUID orderId) {
        return orders.findById(orderId);
    }
}
```

Because `shipping` actually references `OrderEntity`, architectural verification has grounds to report that it depends on an internal part of the closed `order` module.

### Potential consequences

1. **Persistence coupling:** changing entities, field names, or JPA mappings forces edits in `shipping`.
2. **Lazy loading and transactions:** consumers accessing JPA associations outside a transaction can hit lazy-loading failures or improper transaction scoping.
3. **Data leakage:** entities often carry more fields than actually needed, such as payment details or personal data.
4. **Bypassed business rules:** if repositories or mutable entities are exposed, other modules can mutate state without going through the responsible domain service.
5. **Cascading regressions:** internal refactoring is no longer independent; consuming module tests can break from changes meant to stay internal to `order`.

Not every consequence above hits every application; they are **risks caused by exposing implementation details** that should be prevented at API design time.

## 4. Proper fix: use a DTO inside the named interface

Instead of returning an entity, create a **minimal public value type** inside the same named interface.

```java
// order/tracking/OrderStatus.java
package com.acme.shop.order.tracking;

import java.util.UUID;

/** Minimal data serving shipping preparation logic. */
public record OrderStatus(
        UUID orderId,
        String state
) {}
```

Update the contract:

```java
// order/tracking/OrderStatusQueries.java
package com.acme.shop.order.tracking;

import java.util.Optional;
import java.util.UUID;

/** Status lookup; does not expose entities or repositories. */
public interface OrderStatusQueries {
    Optional<OrderStatus> findById(UUID orderId);
}
```

**Why must the DTO reside in the same exposed API part?** It appears in the return type of `OrderStatusQueries`, so `shipping` must be able to reference `OrderStatus` without reaching into internal packages.

The `order` module maps the entity to the DTO itself. Example adapter in `order.internal`:

```java
// order/internal/JpaOrderStatusQueries.java
package com.acme.shop.order.internal;

import com.acme.shop.order.tracking.OrderStatus;
import com.acme.shop.order.tracking.OrderStatusQueries;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class JpaOrderStatusQueries implements OrderStatusQueries {

    private final OrderRepository repository;

    JpaOrderStatusQueries(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<OrderStatus> findById(UUID orderId) {
        return repository.findById(orderId)
                .map(entity -> new OrderStatus(
                        entity.getId(),
                        entity.getStatus()
                ));
    }
}
```

The adapter assumes `OrderRepository` has a corresponding `findById(UUID)` method (e.g., a Spring Data repository). Both repository and entity stay owned by `order`, while `shipping` receives only `OrderStatus`. Add repository types, datasource configuration, and real test data to run the full example.

```mermaid
flowchart LR
    subgraph S["shipping"]
        C["ShippingPreparationService"]
    end
    subgraph O["order (closed module)"]
        API["tracking: OrderStatusQueries + OrderStatus"]
        ADAPTER["internal: JpaOrderStatusQueries"]
        DB["internal: OrderRepository + OrderEntity"]
        ADAPTER -->|"implements"| API
        ADAPTER --> DB
    end
    C -->|"order::tracking"| API
    C -.->|"does not depend on"| ADAPTER
    C -.->|"does not depend on"| DB
```

## 5. Restricting the consuming module with `allowedDependencies`

Place `src/main/java/com/acme/shop/shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::tracking"
)
package com.acme.shop.shipping;
```

On `shipping`'s side, use only public types belonging to `order::tracking`:

```java
// shipping/ShippingPreparationService.java
package com.acme.shop.shipping;

import com.acme.shop.order.tracking.OrderStatus;
import com.acme.shop.order.tracking.OrderStatusQueries;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ShippingPreparationService {

    private final OrderStatusQueries orders;

    public ShippingPreparationService(OrderStatusQueries orders) {
        this.orders = orders;
    }

    public Optional<OrderStatus> lookupForShipping(UUID orderId) {
        return orders.findById(orderId);
    }
}
```

In this configuration:

| Reference from `shipping` | Expected status | Reason |
| --- | --- | --- |
| `order.tracking.OrderStatusQueries` | **Valid** | Belongs to named interface `order::tracking` |
| `order.tracking.OrderStatus` | **Valid** | DTO belonging to the same named interface |
| `order.internal.OrderEntity` | **Violation** | Type from an unexposed internal subpackage |
| `order.internal.OrderRepository` | **Violation** | Repository is an implementation detail |
| A public type in `order`'s root package | **Invalid under current permissions** | Default API differs from the `tracking` named interface |
| A type in `order::events` (if present) | **Invalid under current permissions** | `shipping` may only use `tracking` |

Without declaring `allowedDependencies`, a consuming module must still obey exposed APIs of closed modules, yet is not bounded by this dedicated allowlist. Declaring `order::tracking` explicitly creates a **narrower** boundary.

## 6. Harder-to-spot leak paths

It is not only direct return types: any spot in a public contract forcing consumers to know an internal type deserves checking.

| Location | Flawed design example | Fix |
| --- | --- | --- |
| **Parameters** | `void confirm(OrderEntity entity)` | Pass `UUID orderId` or a public command DTO |
| **Return type** | `OrderEntity get(UUID id)` | Return `OrderStatus` or a domain DTO |
| **Generics** | `List<OrderEntity>`, `Optional<InternalPrice>`, `Page<OrderEntity>` | Use contract collections/DTOs; avoid coupling consumers to persistence |
| **Checked exceptions** | `throws InternalOrderException` | Use a contract exception or a domain result model |
| **Interface inheritance** | `public interface OrderApi extends InternalRepository` | Expose an independent domain interface |
| **Record components** | `record OrderChanged(OrderEntity order)` | Use identifiers and values actually needed by subscribers |
| **Annotations/public metadata** | Annotation on a public type referencing internal configuration | Assess necessity and remove non-contract dependencies |
| **Default API** | Moving `OrderRepository` up to `order`'s root package | Keep in `order.internal`; keep only public facades at root if truly needed |
| **Named interface package** | Placing `JpaOrderStatusQueries` or `OrderRepository` into `order.tracking` | Separate contract packages from internal implementations |

Generics are still a leak:

```java
// DO NOT USE
public interface OrderHistory {
    java.util.List<com.acme.shop.order.internal.OrderEntity> listRecent();
}
```

Even if callers only use `var` without importing `OrderEntity` directly, the API signature ties the contract to an internal type. The `verify()` test **should not be treated as the sole guarantee** for catching all such cases: if no cross-module dependency has triggered a violation yet, you may need signature checks and architectural review as well.

### Data leaks through event types

If `order` publishes an event:

```java
// DO NOT USE IN THE events API
public record OrderPaid(
        com.acme.shop.order.internal.OrderEntity entity
) {}
```

Event-listening modules become coupled to the persistence model; events also risk serialization issues or schema breakage during asynchronous processing. A better contract is a record carrying `orderId`, timestamp, and essential business values, placed in a named interface like `order::events` if exposed separately.

Do not publish entire JPA entities simply because the system runs in a single JVM. Passing **identifiers and public value objects** reduces refactoring blast radius and avoids accidentally distributing unnecessary data.

## 7. Structural verification with `ApplicationModules.verify()`

Write a JUnit test for the module model:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void dependenciesStayWithinPublishedApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` in `com.acme.shop` is annotated with `@SpringBootApplication`; packages `order` and `shipping` are application modules by default convention. Assume the project includes the necessary Spring Modulith core and JUnit dependencies.

`verify()` checks essential structural rules, including **access to internal parts of closed modules**, `allowedDependencies` constraints, and **dependency cycles between modules**. This checks the dependency model without executing database queries or booting the entire `ApplicationContext` just to evaluate boundaries.

### Controlled PASS/FAIL experiments

| Experiment | Change | Expectation |
| --- | --- | --- |
| **A — Baseline** | `shipping` references only `OrderStatusQueries` and `OrderStatus` | PASS if the whole application is valid |
| **B — Accessing entity** | `shipping` declares a field/signature of type `order.internal.OrderEntity` when made `public` | FAIL due to depending on unexposed internals |
| **C — Accessing repository** | `shipping` uses a simulated `public` `order.internal.OrderRepository` | FAIL due to internal dependency |
| **D — Exceeding permissions** | `shipping` references a type in `order::events` while only `order::tracking` is allowed | FAIL due to exceeding `allowedDependencies` |
| **E — Revoking exposure** | Temporarily remove `@NamedInterface("tracking")` while still using `OrderStatusQueries` | FAIL because the package is no longer an exposed API |
| **F — Unconsumed signature leak** | Add `OrderEntity` to an API signature with no external module using it yet | Must not be assumed to FAIL automatically; requires extra API signature checks |
| **G — Restore** | Return the DTO to the API, remove invalid references, restore `allowedDependencies` | PASS if the model is valid |

Results are **practice expectations**, not execution outputs run on this repository. In B and C, if the internal type is package-private, Java reports a compile error before the architecture test runs. Use a simulated `public` class for the experiment, then remove it or return the code to its valid state.

**Do not just add an unused `import` line** to test: the actual dependency may not survive in bytecode. Reference the type via a field, parameter, return type, or call to test unambiguously.

### Critical warning about detection limits

`ApplicationModules.verify()` answers: *"do cross-module dependencies obey declared boundaries?"* It is **not a complete check for every public API design flaw**. If a repository is moved into a package already annotated with `@NamedInterface`, the tool may treat it as an API **valid by declaration**, unaware that the architecture team **did not intend** to expose a repository.

Likewise, an API signature containing an internal type is a design flaw even before any consuming module creates a flagged dependency. Thus, **PASS does not equate to "the public API never leaks internal types"**.

## 8. Adding a dedicated API signature check

To prevent a specific method from accidentally returning a type under `.internal.`, you can add a small reflection test:

```java
// src/test/java/com/acme/shop/order/OrderTrackingContractTest.java
package com.acme.shop.order;

import com.acme.shop.order.tracking.OrderStatusQueries;
import java.lang.reflect.Method;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderTrackingContractTest {

    @Test
    void trackingResultMustNotExposeInternalTypes() throws Exception {
        Method method = OrderStatusQueries.class.getMethod(
                "findById", UUID.class
        );

        String signature = method.getGenericReturnType().getTypeName();

        assertThat(signature).doesNotContain(".internal.");
    }
}
```

With `Optional<OrderStatus>`, this test passes. With `Optional<com.acme.shop.order.internal.OrderEntity>`, it fails **even before `shipping` directly references the entity**.

This is an **illustration checking one specific signature**, not a universal solution: it does not yet inspect all methods, parameters, inheritance, exceptions, deeply nested generics, annotations, or newly added public types. To govern a large API, use reflection/ArchUnit or dedicated contract checks implemented per project rules and an allowlist of exposed API types.

A practical code review policy is: **every public type in an API package and every custom type appearing in an API signature must be reviewed**. External JDK types like `String`, `UUID`, or `Optional` are not internal details; custom business types must belong to the appropriate contract or be intentionally accepted shared dependencies.

## 9. Testing behavior after removing leaked types

Refactoring from `OrderEntity` to `OrderStatus` changes more than signatures. Verify that returned data and module functions remain accurate.

| Check | Scope | Question |
| --- | --- | --- |
| **Java compile** | Providing and consuming modules | Do imports, method return types, and the new DTO align? |
| **`ApplicationModules.verify()`** | Module structure | Does `shipping` still depend on `order.internal`? |
| **Contract signature test** | Public API | Does `OrderStatusQueries`'s signature contain `.internal.` types? |
| **`@ApplicationModuleTest`** | `order` module wiring and logic | Is the `OrderStatusQueries` bean available, and is DTO mapping accurate? |
| **Database/integration** | Entities, repositories, transactions | Does persisted state convert accurately to `OrderStatus`? |
| **Event tests** | Exposed events | Do event payloads omit entities; do listeners handle them properly? |
| **Cross-module integration** | `order` and `shipping` | Does `shipping` prepare delivery via the exposed API properly? |

Example module bootstrapping test:

```java
// src/test/java/com/acme/shop/order/OrderModuleTest.java
package com.acme.shop.order;

import com.acme.shop.order.tracking.OrderStatusQueries;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderModuleTest {

    @Autowired
    OrderStatusQueries queries;

    @Test
    void exposesOrderStatusQueryBean() {
        assertThat(queries).isNotNull();
    }
}
```

The example assumes the adapter is Spring-managed and the test environment provides a suitable repository/datasource or test double so the module can boot. **A bean existing** does not prove mapping is right. Add tests with a persisted order, a missing ID, and changing data cases to confirm `OrderStatus` fulfills the contract accurately.

If events are published, tests must verify the public record payload, emission conditions, transactions, and replay handling per system requirements. A structurally clean DTO can still expose **sensitive data** via its fields, so review the meaning and permission of every field.

## 10. CI quality gate blocking leaks before merge

Include architecture tests, API contract tests, and mandatory behavioral tests in the pipeline.

With Gradle:

```bash
./gradlew test
```

Or Maven:

```bash
mvn test
```

Quality steps should guarantee:

1. **Compile PASS:** all modules consume the new public code and DTOs without referencing old types.
2. **Architecture PASS:** `ApplicationModules.verify()` detects no dependencies on `order.internal`, `allowedDependencies` restrictions hold, and no dependency cycles exist.
3. **API contract PASS:** dedicated signature and exposed-type checks find no internal types in the API surface.
4. **Behavior PASS:** `@ApplicationModuleTest`, repository, event, and integration tests prove the new API behaves properly.
5. **Review PASS:** reviewers confirm no entities, repositories, or adapters were placed in named interfaces or the root package just to eliminate compile/architecture errors.

A failing test job must cause the **CI quality gate to fail**. Never downgrade structural failures into ignored warnings, and do not switch modules to open or widen `allowedDependencies` unconditionally just to turn CI green.

### Why must you review the root package too?

In a closed module, public types in the **root package** generally belong to the default API. Therefore, moving `OrderRepository` from `order.internal` up to `order` can also **accidentally expose** that type without `@NamedInterface`. When auditing APIs, always inspect **both named interfaces and the unnamed interface**.

## 11. Remediation workflow when a leak is discovered

A repair workflow suitable for a pull request:

1. **Locate the leak:** does the internal type sit directly in an exposed package or travel through a signature, generic, or event payload?
2. **List consumers:** which modules import that type, call which methods, and rely on which fields?
3. **Identify truly needed data:** e.g., `shipping` only needs `orderId` and `state`, not `OrderEntity`.
4. **Design the contract type:** create `OrderStatus` in `order.tracking`, define reasonable statuses and error codes, and strip persistence details.
5. **Map inside the owning module:** `JpaOrderStatusQueries` converts entities to DTOs; never force consumers to read repositories themselves.
6. **Sync consuming modules:** update imports, signatures, and code in `shipping` to use only `order::tracking`.
7. **Verify across three layers:** compile, `ApplicationModules.verify()`, contract signature tests, and relevant behavioral tests.
8. **Enforce a quality gate:** maintain CI checks so internal types cannot sneak back into the API in future refactorings.

If the internal type was previously used widely, removing it may be a breaking API change. Coordinate updates across all consuming modules and evaluate versioning policies if the module is also distributed as a standalone library.

## 12. Common mistakes and how to avoid them

**"The entity is declared `public`, so it can be returned from the API."** Java visibility does not prove it is a sound architectural contract. Entities are tied to databases and transaction scopes; convert them to DTOs instead.

**"If `OrderStatusQueries` belongs to `order::tracking`, any return type on it is allowed."** No. A named interface does not automatically expose `order.internal.OrderEntity` just because a valid interface references it.

**"`verify()` PASSING proves there are zero API leaks."** No. It primarily checks dependency relationships per the model; blocking internal types in unconsumed signatures requires separate signature checks and reviews.

**"Just move the repository to `order.tracking` to eliminate the violation."** Doing so turns the repository into an exposed API; the architecture test cannot know the team intended to keep repositories internal. Design a replacement business contract instead.

**"Checking `import` statements in source is enough."** No. Internal types can appear in generics, inheritance, event payloads, or direct calls. An unused import might also leave no dependency in bytecode.

**"DTOs are completely safe."** No. DTOs can carry too much data, hold mutable collections, or misrepresent semantics. Select necessary fields carefully and add corresponding security/behavioral tests.

**"Adding a wildcard to `allowedDependencies` is a valid fix."** Broader permissions do not fix exposing the wrong kind of type, and can mask violations. Keep permissions minimal and fix the API in the owning module.

## 13. Practice exercise: detecting and removing an entity from a contract

### Prompt

The `order` module exposes `order::tracking`. The initial version of `OrderStatusQueries` returns `Optional<OrderEntity>`, causing `shipping` to depend on `order.internal`. Your task is to move the API to a stable contract and prevent regressions.

### Steps

1. **Create initial boundaries:** `order/tracking/package-info.java` declares `@NamedInterface("tracking")`; `shipping/package-info.java` permits `order::tracking`.
2. **Introduce the flaw:** make `OrderStatusQueries.findById` return `Optional<OrderEntity>` using a public entity in `order.internal`; write code in `shipping` that actually references `OrderEntity`.
3. **Verify the failure:** run `ApplicationModules.of(ShopApplication.class).verify()` and explain why `shipping`'s dependency violates boundaries.
4. **Fix the contract type:** create the `OrderStatus` record with `orderId` and `state` in `order.tracking`; change the interface to return `Optional<OrderStatus>`.
5. **Fix the implementation:** an internal adapter maps entity to DTO without exposing repositories through public signatures.
6. **Fix the consumer:** `shipping` imports only `OrderStatusQueries` and `OrderStatus`; re-run the architecture test.
7. **Add a dedicated API check:** write a test confirming the generic return type of `findById` does not contain `.internal.`; generalize as the project grows more APIs.
8. **Test another regression:** temporarily place a public repository into `order.tracking`. Discuss why `verify()` may still PASS and why code review/API catalog checks must block it.
9. **Lock in CI:** run compilation, architecture tests, contract tests, and appropriate module/database/event/integration tests; ensure mandatory failures fail the job.

### Self-assessment

**1. Does a `public` type in `order.internal` automatically become a module API?** No. Closed modules still treat unexposed subpackages as internal.

**2. Why is `Optional<OrderEntity>` a leak even though `OrderStatusQueries` is in the right named interface?** Because the public signature forces consumers to depend on an implementation type outside the exposed contract.

**3. Why must `OrderStatus` live in `order.tracking`?** Because consumers must be able to reference the return type without entering `order.internal`.

**4. Why must API signatures be checked separately?** Because a flaw can sit in a contract before any cross-module dependency is detected by `verify()`; architecture tests do not replace an API surface review policy.

**5. Which tests verify that entity-to-DTO mapping is correct?** Module, database, and integration tests with representative data; `verify()` checks dependency structure only.

## 14. Takeaways

**A clean named interface must expose strictly the types external modules need, while avoiding leaking entities, repositories, adapters, and internal types through signatures, generics, exceptions, or event payloads.** Keep implementations in `internal`, use DTOs/ports inside the exposed API, and restrict consumer permissions with **`allowedDependencies`**. Run **`ApplicationModules.verify()`** to verify dependency relationships; complement it with **API signature checks**, **`@ApplicationModuleTest`**, event, database, and integration tests to protect both structure and behavior in the **CI quality gate**.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
