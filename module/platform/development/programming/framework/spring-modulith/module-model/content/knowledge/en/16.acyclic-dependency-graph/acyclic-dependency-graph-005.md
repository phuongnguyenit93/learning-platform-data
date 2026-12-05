# Cycles Caused by Shared Interfaces

An interface used by multiple application modules can become a point of coupling if it is placed in the wrong module. The mere fact that two modules use the same interface does not automatically create a cycle. A cycle occurs when the interface's owning location creates one dependency direction, while the owning module depends back on a consumer's service or data types. In that case, the module graph can form a closed path such as `orders → billing → orders`.

Spring Modulith requires dependencies between application modules to form a directed acyclic graph (DAG). Therefore, when `ApplicationModules.verify()` reports a cycle, you should examine both the location of the shared contract and the business dependency direction. A common fix is to place a minimal, stable contract into a neutral module that the modules both depend on; another option is to convert direct calls into events if the business domain allows asynchronous processing.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, this lesson focuses on identifying cycles caused by shared interfaces, determining which module truly owns the contract, and refactoring dependencies to protect API boundaries in a modular monolith.

## 1. A Shared Interface Is Not Automatically a Cycle

An interface can be referenced by multiple modules while keeping the graph acyclic. For example, two modules both depend on a contracts module:

```text
orders ──────────┐
                 ├────> contracts
billing ─────────┘
```

This is a directed acyclic graph if `contracts` does not depend back on `orders` or `billing`. The problem is not how many modules use the interface, but where the interface is placed and what other dependencies surround it.

A shared interface becomes a source of cycles when:

- The interface is placed in the `orders` module because initially only `orders` needed it.
- The `billing` module begins using that interface, creating the dependency `billing → orders`.
- Later, `orders` calls an API or injects a service from `billing`, creating the dependency `orders → billing`.

The two edges form a direct cycle. In larger systems, the cycle can also be indirect across multiple modules, such as `orders → billing → customers → orders`.

## 2. Example: A Cycle Caused by a Misplaced Contract

Suppose both `orders` and `billing` need to know the customer identifier. The team initially places the `CustomerIdentity` interface in the `orders` module:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface CustomerIdentity {

    UUID customerId();
}
```

The `billing` module uses that interface in its charging contract:

```java
package com.acme.shop.billing;

import com.acme.shop.orders.CustomerIdentity;
import java.math.BigDecimal;

public interface BillingService {

    void charge(String orderId, CustomerIdentity customer, BigDecimal amount);
}
```

This creates the dependency `billing → orders`, because code in `billing` references a type belonging to the `orders` module.

Next, `OrderPlacement` in `orders` injects `BillingService` to perform payment:

```java
package com.acme.shop.orders;

import com.acme.shop.billing.BillingService;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final BillingService billingService;

    public OrderPlacement(BillingService billingService) {
        this.billingService = billingService;
    }
}
```

At this point `orders` depends on `billing`. The module graph becomes:

```mermaid
flowchart LR
    O[orders] --> B[billing]
    B --> O
    style O fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
    style B fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
```

`CustomerIdentity` is a shared contract, yet it resides in the `orders` module. The `billing` module has to depend on `orders`, which owns that type. Meanwhile, `orders` needs `billing` to complete its use case. The two dependency directions form a cycle.

A shared interface only creates one edge pointing toward the owning module. For a cycle to exist, there must be an additional reverse dependency path, either direct or indirect. Distinguishing these two facts helps avoid concluding that sharing an interface is inherently wrong.

## 3. Reading Verification Errors to Find the Closed Path

Add structural verification to a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a cycle exists, `verify()` reports an architectural violation. The specific message can list the modules and dependencies forming the loop. Read the entire path rather than looking only at the final edge:

1. Identify the start and end modules of the cycle.
2. Locate the type, interface, Spring bean, or event listener creating each edge.
3. Identify which module currently owns the contract used by multiple parties.
4. Check whether the module owning the contract genuinely needs to depend on a consumer.
5. Consider moving the contract to a neutral module, inverting the dependency, or using events.

You can retrieve violations to inspect or handle separately with `detectViolations()`:

```java
var violations = ApplicationModules.of(ShopApplication.class)
    .detectViolations();

System.out.println(violations);
```

`detectViolations()` lets you observe issues before calling `throwIfPresent()` or before deciding how to proceed. In formal architecture tests, unacceptable violations should still fail the test.

## 4. Common Fix: Extract the Contract into a Neutral Module

If `CustomerIdentity` is a stable concept that multiple modules need to use, move it to a dedicated contract module, such as `contracts`:

```text
com.acme.shop
├── ShopApplication.java
├── contracts
│   └── api
│       ├── package-info.java
│       └── CustomerIdentity.java
├── orders
│   └── OrderPlacement.java
└── billing
    └── BillingService.java
```

The interface is moved to the `contracts` package:

```java
package com.acme.shop.contracts.api;

import java.util.UUID;

public interface CustomerIdentity {

    UUID customerId();
}
```

The `billing` module references the neutral contract:

```java
package com.acme.shop.billing;

import com.acme.shop.contracts.api.CustomerIdentity;
import java.math.BigDecimal;

public interface BillingService {

    void charge(String orderId, CustomerIdentity customer, BigDecimal amount);
}
```

The `orders` module also uses the same contract and calls `billing`'s API:

```java
package com.acme.shop.orders;

import com.acme.shop.billing.BillingService;
import com.acme.shop.contracts.api.CustomerIdentity;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final BillingService billingService;

    public OrderPlacement(BillingService billingService) {
        this.billingService = billingService;
    }

    public void charge(String orderId, CustomerIdentity customer, BigDecimal total) {
        billingService.charge(orderId, customer, total);
    }
}
```

After moving the contract, `billing` no longer references the `orders` package. The graph becomes:

```mermaid
flowchart TD
    O[orders] --> B[billing]
    O --> C[contracts]
    B --> C
```

This graph is acyclic: `orders` depends on `billing` and `contracts`; `billing` depends on `contracts`; `contracts` depends on neither of the other two modules.

## 5. Declaring APIs and allowedDependencies After Extraction

If `contracts` only exposes interfaces in its root package, consumer modules can depend on that module. If you want to create a dedicated named interface, annotate the API package:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.contracts.api;
```

Then, declare dependencies explicitly in the package metadata of `orders`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "billing",
        "contracts::api"
    }
)
package com.acme.shop.orders;
```

And in `billing`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "contracts::api"
)
package com.acme.shop.billing;
```

The example assumes `BillingService` is exposed via a `billing` API (or root package), while `CustomerIdentity` resides in `contracts.api`. Replace module and interface names to match your actual structure. `allowedDependencies` restricts valid dependencies; it does not fix a cycle on its own. The graph must be refactored before the allowlist rule can validate it.

## 6. Choosing the Right Owner for a Shared Interface

Do not move every interface into a `common` package or `shared` module just to make verification pass. Identify the meaning of the contract and choose an appropriate owner:

| Contract kind | Where to consider placing it | Reason |
|---|---|---|
| Value type or identifier used by multiple modules | Small-scoped `contracts`/`shared-kernel` module | Avoids depending on a specific consumer module |
| Query or operation API of a business capability | The module owning that capability | Protects ownership of rules and data |
| Interface that is purely an implementation detail of one module | Internal package of that module | Avoids creating an unintended public contract |
| Port describing a capability needed by the calling module | On the consumer side or in a neutral contract module | Enables inverting dependencies toward an abstraction |
| Event describing something that happened in a module | The event-publishing module owns the event type | Consumers depend on the producer's event contract |

A `contracts` module should contain small, stable, infrequently changing contracts. Avoid placing service implementations, repositories, persistence entities, or general utility helpers inside it. If `contracts` begins depending on `orders` or `billing`, cycles can reappear.

## 7. Another Option: Invert the Dependency with a Port

In some designs, the calling module does not need to know the concrete implementing module. It only needs a port describing the required capability. The interface can live in a contract module or on the caller's side, while the providing module's adapter implements that interface.

For example, an `orders` module needs to send a payment request without depending directly on `billing`:

```java
package com.acme.shop.contracts;

import java.math.BigDecimal;

public interface PaymentPort {

    PaymentResult charge(PaymentRequest request);
}
```

Place the two exchanged data types in separate files in the same `contracts` package:

```java
public record PaymentRequest(String orderId, BigDecimal amount) {}
```

```java
public record PaymentResult(boolean accepted) {}
```

The `billing` module implements the port:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.contracts.PaymentPort;
import com.acme.shop.contracts.PaymentRequest;
import com.acme.shop.contracts.PaymentResult;
import org.springframework.stereotype.Component;

@Component
class BillingPaymentAdapter implements PaymentPort {

    @Override
    public PaymentResult charge(PaymentRequest request) {
        // Execute the billing module's payment workflow.
        return new PaymentResult(true);
    }
}
```

The `orders` module only depends on `PaymentPort` in `contracts`. The `billing` module also depends on `contracts` to implement the port. The architectural graph shows source-code dependencies pointing toward the shared abstraction:

```mermaid
flowchart TD
    O[orders] --> C[contracts]
    B[billing] --> C
```

Spring dependency injection can wire `PaymentPort` to the implementation bean at runtime. That does not require `orders`'s source code to directly reference the `BillingPaymentAdapter` class. Keep the implementation in an internal package and verify the resulting graph with Spring Modulith after configuring the beans.

In `orders`, the consumer only injects the port:

```java
package com.acme.shop.orders;

import com.acme.shop.contracts.PaymentPort;
import com.acme.shop.contracts.PaymentRequest;
import com.acme.shop.contracts.PaymentResult;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class OrderPayment {

    private final PaymentPort paymentPort;

    OrderPayment(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }

    PaymentResult pay(String orderId, BigDecimal amount) {
        return paymentPort.charge(new PaymentRequest(orderId, amount));
    }
}
```

A port is appropriate when the calling module needs an abstract capability and wants to avoid knowing the implementing module. If the consumer needs many specific functions of `billing`, a one-way dependency on `billing`'s public API may be simpler and easier to understand. There is no need to create an abstraction for every call.

## 8. Another Option: Use Application Events to Remove Direct Call Dependencies

If the publishing module does not need a synchronous result from the receiving module, events can reduce direct dependencies. For example, `orders` emits `OrderPlaced`; `billing` listens to the event to start invoicing or payment processing.

The event type belongs to the publishing module:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
    UUID orderId,
    UUID customerId,
    BigDecimal total
) {}
```

The `orders` module publishes the event after the order is created:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void publishOrderPlaced(OrderPlaced event) {
        events.publishEvent(event);
    }
}
```

The `billing` module listens to the event:

```java
package com.acme.shop.billing;

import com.acme.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedHandler {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Create a payment request or invoice.
    }
}
```

The dependency graph is:

```text
billing ───────> orders
```

The `billing` module depends on the event contract emitted by `orders`. The `orders` module does not need to depend on `billing` just to announce that an order was created. There is no longer an `orders → billing` edge, so the cycle is broken.

Events are not a substitute for every call. If `orders` must receive a payment result immediately to decide whether to confirm the order, design a synchronous API/port or a suitable orchestrating workflow. With asynchronous events, you must clarify error handling, retries, idempotency, transactions, and intermediate business states.

## 9. Verifying the Graph After Refactoring

After moving interfaces, changing APIs, or switching to events, rebuild the model and run verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAcyclicModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Beyond letting `verify()` pass, log or inspect the direct dependencies of the involved modules to confirm the direction is right:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders").orElseThrow();

orders.getDirectDependencies(modules)
    .uniqueModules()
    .forEach(module -> System.out.println(module.getIdentifier()));
```

`getDirectDependencies(modules)` returns the direct dependencies as `ApplicationModuleDependencies`; `uniqueModules()` converts them into a stream of unique target modules. The goal of this check is to confirm `orders` no longer depends back on a module merely because of a misplaced shared contract.

Add assertions for the relocated contracts as well, for example:

```java
assertThat(modules.getModuleByName("contracts")).isPresent();
assertThat(modules.getModuleByName("orders")).isPresent();
assertThat(modules.getModuleByName("billing")).isPresent();
```

These assertions only confirm that the modules exist. `verify()` is what checks the dependency graph, API access rules, and enabled architectural constraints.

## 10. Process for Resolving Cycles Caused by Shared Interfaces

When a cycle is detected, proceed in order:

1. **Read the entire cycle.** Record the modules and dependencies forming the loop, including indirect dependencies.
2. **Find the shared interface.** Identify which type is used by multiple modules and which module currently owns it.
3. **Determine the contract's responsibility.** Distinguish between value types, ports, business APIs, persistence types, and event contracts.
4. **Choose the dependency direction.** Move stable contracts to a neutral module, invert via a port, or use events if appropriate for the domain.
5. **Keep the contract module independent.** Do not allow the neutral module to reference back to consumers or implementations.
6. **Update packages and APIs.** Move types, fix imports, named interfaces, and `allowedDependencies`.
7. **Migrate consumers.** Replace references to old types with the new contract; remove reverse dependencies that are no longer needed.
8. **Test behavior.** Verify that Spring bean wiring, transactions, and event flows still work.
9. **Run `ApplicationModules.verify()`.** Confirm the new graph is a DAG and has no unauthorized internal package access.
10. **Review the neutral module.** Ensure `contracts` or `shared-kernel` contains only stable abstractions and does not become a dumping ground for every shared class.

## 11. Common Misconceptions

- **"An interface used by two modules automatically creates a cycle."** Incorrect. A cycle only exists when there is a closed dependency path; two modules both depending on a third module still form a DAG.
- **"Moving an interface to shared is always right."** Only move genuinely neutral and stable contracts; do not move implementations or domain objects just to bypass verification.
- **"Adding `allowedDependencies` will remove the cycle."** An allowlist only restricts permitted dependencies; it does not change existing dependency directions.
- **"Renaming the package is enough."** If module ownership and dependencies do not change, the cycle remains.
- **"Events are always better than interfaces."** Events reduce direct call dependencies but add requirements for consistency, retries, and asynchronous handling.
- **"Cycle errors can be ignored if the application still runs."** Code may run thanks to Spring wiring, but the module structure is no longer a DAG and becomes harder to reason about for changes or dependency-ordered initialization.
- **"The contracts module can depend on business modules."** Once the contract module depends back, it can create new cycles and loses its neutral role.

## Conclusion

Cycles caused by shared interfaces typically appear when a contract is placed inside one consumer module, forcing another module to depend on it while the original module calls back into the consumer's services. Identify the rightful owner of the abstraction, extract stable contracts into a neutral module or invert the dependency using a port, and use events when the domain allows asynchronous communication. After refactoring, update APIs and `allowedDependencies`, test wiring and behavior, and run `ApplicationModules.verify()` to ensure the dependency graph is a DAG again.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Javadoc: ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Javadoc: ApplicationModuleDependencies](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html)
