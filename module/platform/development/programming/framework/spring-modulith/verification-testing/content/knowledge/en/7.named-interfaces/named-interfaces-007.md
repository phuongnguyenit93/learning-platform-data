# Multiple named interfaces in a single module

An **application module** in Spring Modulith can provide **multiple named interfaces** so different modules can use distinct parts of its API. This organization is especially useful when one module owns multiple interaction styles: accepting state-changing commands, returning read data, and publishing business events. Rather than opening one large API to every consumer, the module provides **multiple named contracts**, each with a clear meaning and scope.

This lesson belongs to the **Named interfaces** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The goal is to design multiple interfaces within the same module, restrict dependencies with `allowedDependencies`, verify them with `ApplicationModules.verify()`, and combine `@ApplicationModuleTest`, event tests, database/integration tests, and CI quality gates to prevent invalid dependencies and regressions.

> A named interface here is **a group of types belonging to an application module's architectural API**, not merely a Java `interface`, not a REST endpoint, and does not automatically create runtime security boundaries.

## 1. Why does a module need multiple named interfaces?

Suppose an e-commerce system has `order`, `shipping`, `billing`, and `support` modules. `order` owns order state, while consuming modules have different needs:

| Consuming module | Need | Appropriate API surface |
| --- | --- | --- |
| `support` | View order status to assist customers | `order::queries` |
| `billing` | Know when an order is placed to start payment processing | `order::events` |
| `shipping` | Receive order events, look up details needed for delivery | `order::events` and `order::queries` |
| An order-intake module, if designed separately | Request creating an order | `order::commands` |

If all of these types were grouped into an `order.api` package and exposed together under the name `api`, a module needing only events could still accidentally depend on order-creation operations or query DTOs. **Splitting named interfaces allows declaring separate restrictions on each consuming module.**

For example, the `billing` module only has permission to use `order::events`. When a developer accidentally imports `order.queries.OrderQueries`, architectural verification can catch the dependency exceeding the selected contract.

The three interfaces carry three distinct meanings:

- **`commands`**: requests the `order` module to perform an operation that can change state.
- **`queries`**: reads curated information from `order` without exposing entities/repositories.
- **`events`**: event types published when a fact has occurred so other modules can react.

This is a **grouping by business responsibility**, not a mandatory list of names enforced by Spring Modulith. Real systems might use `reservations`, `invoicing`, `fulfillment`, or other names suited to their contracts.

## 2. One module, three independent API packages

Suppose the `@SpringBootApplication` class resides at `com.acme.shop.ShopApplication`. Under default module detection conventions, direct subpackages `order`, `shipping`, `billing`, and `support` are recognized by Spring Modulith as application modules.

```text
com.acme.shop
├── ShopApplication.java
├── order/                               ← an application module
│   ├── commands/
│   │   ├── package-info.java           ← @NamedInterface("commands")
│   │   └── OrderCommands.java
│   ├── queries/
│   │   ├── package-info.java           ← @NamedInterface("queries")
│   │   ├── OrderQueries.java
│   │   └── OrderView.java
│   ├── events/
│   │   ├── package-info.java           ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderEntity.java
│       ├── OrderRepository.java
│       └── OrderApplicationService.java
├── shipping/
│   └── package-info.java               ← allowed to use queries + events
├── billing/
│   └── package-info.java               ← allowed to use events only
└── support/
    └── package-info.java               ← allowed to use queries only
```

All three packages—`order.commands`, `order.queries`, and `order.events`—belong to the **same `order` module**. They do not create three new application modules. If `order` is a **closed module**, unexposed subpackages such as `order.internal` remain internal under architectural rules.

### Exposing the `commands` interface

File `src/main/java/com/acme/shop/order/commands/package-info.java`:

```java
/**
 * API for requesting operations that modify orders.
 *
 * <p>Consumers must not manipulate order repositories directly.
 */
@org.springframework.modulith.NamedInterface("commands")
package com.acme.shop.order.commands;
```

Contract type:

```java
// src/main/java/com/acme/shop/order/commands/OrderCommands.java
package com.acme.shop.order.commands;

import java.util.UUID;

public interface OrderCommands {

    /** Request creating an order; returns the identifier of the created order. */
    UUID placeOrder(UUID customerId, String sku, int quantity);
}
```

### Exposing the `queries` interface

File `src/main/java/com/acme/shop/order/queries/package-info.java`:

```java
/**
 * API for looking up order data as a read model.
 *
 * <p>Does not expose JPA entities, repositories, or storage logic.
 */
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order.queries;
```

Contract types:

```java
// src/main/java/com/acme/shop/order/queries/OrderView.java
package com.acme.shop.order.queries;

import java.util.UUID;

public record OrderView(
        UUID orderId,
        String status
) {}
```

```java
// src/main/java/com/acme/shop/order/queries/OrderQueries.java
package com.acme.shop.order.queries;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {

    Optional<OrderView> findById(UUID orderId);
}
```

### Exposing the `events` interface

File `src/main/java/com/acme/shop/order/events/package-info.java`:

```java
/**
 * Business events exposed by order for other modules.
 *
 * <p>Payloads contain only stable information needed by consumers.
 */
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

Event type:

```java
// src/main/java/com/acme/shop/order/events/OrderPlaced.java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}
```

After these three declarations, the `order` module provides **three named interfaces**:

| Architectural name | Java package | Example types | Core commitment |
| --- | --- | --- | --- |
| `order::commands` | `com.acme.shop.order.commands` | `OrderCommands` | Request state-changing operations |
| `order::queries` | `com.acme.shop.order.queries` | `OrderQueries`, `OrderView` | Query standardized read data |
| `order::events` | `com.acme.shop.order.events` | `OrderPlaced` | Announce that a business fact has occurred |

The notation `order::events` consists of **module name + `::` + named interface name**. This is Spring Modulith's dependency syntax; Java code still imports using package names such as `com.acme.shop.order.events.OrderPlaced`.

## 3. Named interfaces are not submodules and do not expose everything

The three exposed packages are **three parts of one module's API**, so business lifecycle and ownership still reside in `order`. The `OrderApplicationService` implementation can implement `OrderCommands`, use repositories, return `OrderView`, and publish `OrderPlaced`, while those details stay in `order.internal`.

```mermaid
flowchart TB
    subgraph order["Application module: order (closed)"]
        CMD["Named interface: commands"]
        QRY["Named interface: queries"]
        EVT["Named interface: events"]
        INT["Internal: application service / repository / entity"]
        INT -.->|"implements / returns result"| CMD
        INT -.->|"implements / returns data"| QRY
        INT -.->|"publishes events"| EVT
    end
    SUPPORT["support module"] -->|"order::queries"| QRY
    BILL["billing module"] -->|"order::events"| EVT
    SHIP["shipping module"] -->|"order::queries"| QRY
    SHIP -->|"order::events"| EVT
```

**Do not infer** that one `@NamedInterface` makes the entire module public. Types in `order.internal` are not exposed merely because `order.commands` or `order.queries` carries the annotation.

Points to distinguish:

1. **Java `public`** is solely a Java accessibility rule. A `public` type in `order.internal` can still be rejected by `ApplicationModules.verify()` when another module depends on it.
2. **Default API** resides in the root package `order` (with eligible public types). It is distinct from the three named interfaces declared above.
3. **Named interfaces** expose the group of types defined by the package declaration. Do not add helpers, adapters, or repositories to an API package just because they are also `public`.
4. **Multiple named interfaces** do not require each group to have its own separate bean. They describe the scope of types other modules may reference; implementations, beans, and transactions are designed independently.

A common mistake is letting `OrderQueries.findById(...)` return `order.internal.OrderEntity`. The query interface then inadvertently drags consuming modules into internal types, even though `OrderQueries` sits inside a valid named interface. The right design is returning `OrderView` from `order::queries`.

## 4. Restricting each consuming module with `allowedDependencies`

A module providing multiple APIs **does not mean every consuming module needs or is allowed to use all of them**. On the consumer side, place `@ApplicationModule(allowedDependencies = ...)` on the root package to express the desired dependency permissions.

### `support` only uses the query API

File `src/main/java/com/acme/shop/support/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::queries"
)
package com.acme.shop.support;
```

The `support` module may reference `OrderQueries` and `OrderView`. It is not automatically permitted to reference `OrderCommands`, `OrderPlaced`, or `OrderRepository`.

### `billing` only uses event types

File `src/main/java/com/acme/shop/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.acme.shop.billing;
```

The `billing` module can declare a listener using `OrderPlaced`. This scope does not allow `billing` to directly import `OrderQueries` or invoke `OrderCommands`.

### `shipping` needs two named interfaces

File `src/main/java/com/acme/shop/shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "order::events",
        "order::queries"
    }
)
package com.acme.shop.shipping;
```

`shipping` can reference `OrderPlaced` as well as use `OrderQueries`. However, `shipping` still has **no** permission to reference `OrderCommands` or `order.internal`.

From each consuming module's perspective:

| Type belonging to `order` | `support` | `billing` | `shipping` |
| --- | :---: | :---: | :---: |
| `queries.OrderQueries` | ✅ | ❌ | ✅ |
| `queries.OrderView` | ✅ | ❌ | ✅ |
| `events.OrderPlaced` | ❌ | ✅ | ✅ |
| `commands.OrderCommands` | ❌ | ❌ | ❌ |
| `internal.OrderRepository` | ❌ | ❌ | ❌ |
| Default API type in `order` | ❌ | ❌ | ❌ |

This table assumes `order` is a closed module and `allowedDependencies` matches the snippets above. **An already-exposed type** can still be **disallowed for a specific consuming module** due to that consuming module's own constraints.

> `@NamedInterface` is not a mechanism on the providing module to list *who may call it*. It describes *what is exposed*. `allowedDependencies` and architectural verification checks determine the accepted dependency scope on each consuming module's side.

## 5. Practical interaction from each consumer group

A service in `support` only needs queries:

```java
// src/main/java/com/acme/shop/support/OrderSupportService.java
package com.acme.shop.support;

import com.acme.shop.order.queries.OrderQueries;
import com.acme.shop.order.queries.OrderView;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderSupportService {

    private final OrderQueries orders;

    public OrderSupportService(OrderQueries orders) {
        this.orders = orders;
    }

    public Optional<OrderView> lookup(UUID orderId) {
        return orders.findById(orderId);
    }
}
```

An implementation of `OrderQueries` must be provided as a bean by the `order` module for Spring injection to succeed. The `@NamedInterface` annotation **does not create beans** and does not automatically implement the contract.

The `billing` module can declare a listener for the exposed event:

```java
// src/main/java/com/acme/shop/billing/OrderBillingListener.java
package com.acme.shop.billing;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderBillingListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Trigger billing workflow for event.orderId().
        // Real business code must handle errors and retries.
    }
}
```

In a real application, `order` must actually publish `OrderPlaced` (e.g., via `ApplicationEventPublisher`) when the business transaction reaches the corresponding state. Having the `events` named interface only **permits the event type to be referenced**; it does not automatically publish events, guarantee timely delivery, or make listeners idempotent.

The `shipping` module can use both:

```java
// src/main/java/com/acme/shop/shipping/ShippingOrderListener.java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import com.acme.shop.order.queries.OrderQueries;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderListener {

    private final OrderQueries orders;

    ShippingOrderListener(OrderQueries orders) {
        this.orders = orders;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        orders.findById(event.orderId())
                .ifPresent(order -> {
                    // Start shipping workflow based on read data.
                });
    }
}
```

The example illustrates valid dependency relationships; running it in practice requires beans, appropriate Spring Modulith dependencies, transaction/test data, and real implementations. With asynchronous event processing, account for data consistency lag: listeners should not assume read state is immediately up to date if the system uses eventual consistency.

## 6. When should you split into multiple named interfaces?

Simply having many classes does not force splitting into many APIs. The primary goal is **separating responsibilities and dependency permissions according to real needs**.

| Situation | Decision to consider | Why |
| --- | --- | --- |
| API users only need to read data | Expose `queries` | Avoids forcing consumers to see write APIs |
| Modules react to events without calling services | Expose `events` | Depend on event types, not synchronous operations |
| Only certain modules may request state changes | Expose `commands` separately | Makes higher-risk dependency permissions visible and bounded |
| Two groups of types are always consumed and evolved together | Consider one shared named interface | Avoids fragmenting the API into too many hard-to-maintain pieces |
| A module has too many APIs with different business owners | Re-evaluate application module boundaries | The module may carry too many responsibilities and need redesign |

The names `commands`, `queries`, and `events` are **not an automatic CQRS feature**. Naming interfaces this way does not split read/write databases, configure an event broker, or enforce a consistency model; it is solely a way of structuring contracts on module boundaries.

### What should a good API catalog describe?

For each named interface, specify:

1. **Business purpose:** e.g., `events` announces occurred facts; `commands` requests changes.
2. **Exposed types:** which interfaces, records, enums, exceptions, or event types form the official contract.
3. **Intended consumers:** `support`, `billing`, `shipping`, and why they need that API.
4. **Behavior and limits:** side effects, consistency, error reporting, meaning of data fields.
5. **Change policy:** when adding/removing/renaming types, who checks impact on consuming modules.

Place JavaDoc in `package-info.java` and on each public type, and avoid leaking `order.internal` types through parameters, return values, generic types, or event payloads.

## 7. Verifying named interfaces with `ApplicationModules.verify()`

To ensure these rules hold true as code evolves, create a JUnit architecture test:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesFollowNamedInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` builds the module model from `ShopApplication` and verifies boundaries for **the entire application**: dependencies on internal types of closed modules, relationships exceeding `allowedDependencies`, or invalid module dependency cycles can fail the test.

Even though the method name only mentions named interfaces, calling `verify()` does not limit scope to a single module. If `billing`, `shipping`, or another module has an invalid dependency, the test will still fail.

### Positive and negative experiments

Add only **one dependency** at a time and re-run the test, observing the result before restoring the code:

| Experiment | Change | Expected outcome |
| --- | --- | --- |
| **A. Baseline** | `support` uses `OrderQueries`; `billing` uses `OrderPlaced`; `shipping` uses both | PASS if no other violations exist |
| **B. Wrong named interface** | `billing` depends on `OrderQueries` | FAIL because `billing` only permits `order::events` |
| **C. Out-of-scope write access** | `shipping` depends on `OrderCommands` | FAIL because `order::commands` is not permitted |
| **D. Touching implementation** | `support` depends on a `public` class in `order.internal` | FAIL because the type is unexposed |
| **E. Mistaking default API** | `support` depends on a public type in `order`'s root package | FAIL under `allowedDependencies = "order::queries"` |
| **F. Removing `events` declaration** | Temporarily remove `@NamedInterface("events")` | FAIL if another module still references a type in this package |
| **G. Restore** | Remove all invalid dependencies and restore annotation | PASS if the entire architecture is valid |

For D, use a `public` internal type **solely for testing** so Java compiles and you observe the architectural failure; if the type is package-private, Java blocks it first. Likewise, an **unused** import might not create a clear dependency in bytecode. Place the type into a field, signature, or call temporarily during the experiment.

Distinguish two kinds of errors:

- **Not exposed:** a type in `order.internal` does not belong to closed module `order`'s API; adding its name to `allowedDependencies` does not make it an API.
- **Exposed but not permitted:** `OrderCommands` belongs to `order::commands`, yet `shipping` has not declared permission to depend on that part.

The outcomes in the table are **verification expectations for the practice exercise**, not test execution reports from a specific repository. Violation messages and details can vary across Spring Modulith versions.

## 8. Combining architecture tests with module, event, and database tests

Running `ApplicationModules.verify()` is necessary, but insufficient to know that the three named interfaces work properly.

| Test type | Primary question | Example |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do dependencies flow through exposed and permitted APIs? | `billing` does not reference `order::commands` |
| `@ApplicationModuleTest` | Does the module bootstrap properly and do internal beans provide the expected contract? | `OrderQueries` has a Spring-managed implementation |
| Command behavior tests | Do commands execute mutation and rollback rules properly? | `placeOrder(...)` creates valid orders and rejects bad data |
| Read-model/database tests | Does exposed data reflect stored state? | `OrderView` returns accurate info without leaking entities |
| Event tests | Is `OrderPlaced` published and processed properly without unintended duplicate handling? | `billing` receives events by `orderId` |
| Cross-module integration tests | Do modules using the contracts coordinate properly? | `shipping` reads the order after receiving the event |
| CI quality gate | Does a change introduce invalid dependencies or behavioral regressions? | Mandatory test failures block merging the change |

Example testing query bean provisioning inside the `order` module:

```java
// src/test/java/com/acme/shop/order/OrderModuleTest.java
package com.acme.shop.order;

import com.acme.shop.order.queries.OrderQueries;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderModuleTest {

    @Autowired
    OrderQueries orderQueries;

    @Test
    void providesQueryContract() {
        assertThat(orderQueries).isNotNull();
    }
}
```

The test above assumes `order` has a bean implementing `OrderQueries`, required dependencies, and suitable database/test context configuration. It demonstrates **module and bean loading**; the `verify()` test must still run separately to verify boundaries.

For `order::events`, test that order creation actually publishes `OrderPlaced`, that the payload is accurate, and that listeners handle duplicate events safely. For `queries`, test lookups for existing/non-existing orders, DTO mapping, and transaction state. For `commands`, test success, rejection, and rollback cases.

## 9. CI quality gate for systems with multiple interfaces

Include `ModulithArchitectureTest` in the standard JUnit test suite so every pull request verifies the module model. Illustrative command:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

In a quality pipeline, you can enforce these gates:

1. **Compilation:** contract types and consuming code compile successfully.
2. **Architecture:** `ApplicationModules.verify()` PASSES, including dependencies targeting different named interfaces in the same providing module.
3. **Behavior:** relevant `@ApplicationModuleTest`, event, database, and integration tests PASS.
4. **API review:** when adding public types to `order.commands`, `order.queries`, or `order.events`, confirm they genuinely belong to the exposed contract.
5. **Permission review:** when a module adds an entry to `allowedDependencies`, check the business rationale and whether a narrower API could be used.

A failing architecture test must fail the CI job. Merely printing warnings and skipping causes API boundaries to lose their regression-protection value.

When changing the name `events` to something else, update `@NamedInterface`, every `allowedDependencies` referencing `order::events`, and documentation. Do not rename solely to silence a warning; the name is part of the **architectural contract** for consuming modules.

## 10. Common mistakes with multiple named interfaces

**"Three named interfaces means three submodules."** No. `commands`, `queries`, and `events` are three parts of the API of **the same application module** `order`. A relationship from `shipping` to `order::events` is still a dependency on the `order` module.

**"Declaring `order::events` automatically lets you use `order::queries`."** No. Each named interface is a separate API surface. When you need both, declare both entries in `allowedDependencies`.

**"Because a package is public, every module can use it."** Exposing a package defines types belonging to the owning module's API. A consuming module with narrow `allowedDependencies` will still be blocked when referencing an unpermitted part of the API.

**"Put every class into `order.events` for convenience."** Inappropriate. Adding repositories, admin DTOs, or service implementations to an exposed package widens the API surface. Internal types belong in separate subpackages.

**"The more interfaces, the better."** Not necessarily. Split only when responsibilities or consumption needs differ; too many tiny groups make the API hard to understand and raise change management overhead.

**"Switch to an open module or wildcard so tests pass."** That relaxes dependency constraints and hides the root cause of violations. Identify which API part the consuming module needs and grant specific permission.

**"Passing `verify()` means listeners and databases are all correct."** No. `verify()` analyzes structure; it does not check database state, transaction correctness, or runtime event publishing/receiving.

## 11. Practice exercise: three contracts, three consumer groups

Keep the `order` module with three named interfaces and perform these steps in order:

1. **Design the API:** create packages `order.commands`, `order.queries`, and `order.events`. Place `package-info.java` with names `commands`, `queries`, and `events` respectively.
2. **Define contract types:** add `OrderCommands`, `OrderQueries`, `OrderView`, and `OrderPlaced`. Keep JPA entities and repositories out of API signatures.
3. **Restrict consumers:** allow `support` only `order::queries`, `billing` only `order::events`, and `shipping` both. Leave `order::commands` unpermitted for all three modules.
4. **Write code using the right APIs:** `support` looks up via `OrderQueries`; `billing` handles `OrderPlaced`; `shipping` listens to events and reads orders via `OrderQueries`.
5. **Create the architecture test:** run `ApplicationModules.of(ShopApplication.class).verify()` and record the valid baseline.
6. **Create three controlled violations:** have `billing` use `OrderQueries`, `shipping` use `OrderCommands`, and `support` reference a simulated public type in `order.internal`. Explain the cause of each failure.
7. **Restore and test behavior:** remove invalid dependencies, re-run `verify()`, and add module, event, and repository tests matching the application scope.
8. **Lock against regression in CI:** confirm an invalid import to an unpermitted API fails the CI job while valid cases continue to PASS.

### Self-assessment

- **Why is `shipping` allowed two named interfaces while `billing` is only allowed one?** Because each consuming module declares its own list of dependency permissions.
- **If `billing` also needs `OrderQueries`, what must you do?** Confirm the business need, then add `order::queries` to `billing`'s `allowedDependencies` and re-run verification.
- **If `support` wants to use `OrderRepository`, should you expose `internal`?** No. Add an appropriate read operation to `order::queries` instead.
- **Is an event in `order.events` sent automatically just by having `@NamedInterface`?** No. It is just an exposed type; publishing and handling events require runtime code and behavioral tests.
- **When adding an `order::exports` interface, what needs checking?** Whether the types genuinely need exposure, which modules need permission to use them, whether signatures leak internals, and whether architecture/CI tests protect the boundaries properly.

## 12. Takeaways

An application module can **expose multiple named interfaces** to partition its API by responsibility, such as `order::commands`, `order::queries`, and `order::events`. Each interface is declared on its contract package with `@NamedInterface`; implementations remain inside the owning module. Each consuming module grants narrow permissions with **`allowedDependencies`**, listing one or multiple named interfaces as needed. **`ApplicationModules.verify()`** verifies those boundaries in CI, while `@ApplicationModuleTest`, event, database, and integration tests verify the behavior of each contract.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
