# Dependencies on Root Packages and Named Interfaces

In Spring Modulith, an Application Module can expose multiple groups of contracts for other modules to use. The default group resides in the module's **root package (base package)**. Subpackages only become inter-module APIs when exposed as a **Named Interface**. On the consuming module's side, **@ApplicationModule(allowedDependencies = …)** specifies which modules may be depended on and which interfaces of those modules may be referenced.

Therefore, a dependency on **orders** and a dependency on **orders :: spi** are two different permissions. This lesson explains how to distinguish them, how to declare the allowlist on the right module, how to read the **\*** and **\*\*** syntax, and how to verify actual dependencies with **ApplicationModules.verify()**.

## 1. The root package is the default API package

Suppose the application has root package **com.acme.shop** and module **orders**:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── OrderId.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── OrderPricingPolicy.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── JpaOrderRepository.java
└── inventory
    └── InventoryService.java
~~~

According to the default rules of a closed module:

- **com.acme.shop.orders** is the root package (base package) of the **orders** module.
- Public types placed directly in the root package belong to the default API package, also called the unnamed interface.
- **orders.spi** and **orders.events** are subpackages. They do not automatically become APIs just because their package names sound meaningful.
- **orders.internal** holds implementation details and cannot be referenced by other modules under the default exposure rules.

For example, the **orders** module exposes a business contract in its root package:

~~~java
package com.acme.shop.orders;

public interface OrderManagement {

    OrderDetails findOrder(String orderId);
}
~~~

The **inventory** module can import **OrderManagement** when it is allowed to depend on the default API of **orders**:

~~~java
import com.acme.shop.orders.OrderManagement;
~~~

The root package is the default interface provided by a module. Consuming modules do not need to declare a Named Interface for this root package.

## 2. Named Interfaces expose a subpackage

If a module wants to expose an additional group of contracts residing in a subpackage, mark that package with **@NamedInterface**.

For example, the **orders** module has an SPI for another module to provide a pricing policy:

~~~java
package com.acme.shop.orders.spi;

import java.math.BigDecimal;

public interface OrderPricingPolicy {

    BigDecimal calculate(String customerId, BigDecimal subtotal);
}
~~~

Create **package-info.java** in **com.acme.shop.orders.spi**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

After this declaration, **orders.spi** becomes a Named Interface named **spi**. Other modules are allowed to reference types belonging to this interface if the consumer's dependency rules permit it.

Another package can be exposed independently:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Then, the **orders** module has two Named Interfaces, **spi** and **events**, alongside its default API package. A Named Interface still belongs to the **orders** module; it does not create a new Application Module.

With Kotlin, you can declare package metadata using a class annotated with **@PackageInfo** and **@NamedInterface**:

~~~kotlin
package com.acme.shop.orders.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
~~~

## 3. allowedDependencies is declared on the consuming module

**allowedDependencies** describes the outgoing dependencies that the current module is permitted to have. Therefore, the annotation must be placed on the root package of the **consuming module**, typically in **package-info.java**.

For example, **inventory** only needs to call the default **OrderManagement** API of **orders**. In **com.acme.shop.inventory/package-info.java**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
~~~

With this configuration, **inventory** is permitted to reference the default API package of **orders**. If **inventory** source code imports a type belonging to **orders.spi** or **orders.events**, that dependency is not in the declared allowlist.

If **inventory** only needs **OrderPricingPolicy** in the **spi** Named Interface, declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.inventory;
~~~

Then, **inventory** is allowed to use types in **orders.spi**, but cannot use **OrderManagement** in the root package solely from this declaration.

Key points to remember:

- **orders** selects the default API package.
- **orders :: spi** selects the Named Interface **spi**.
- **allowedDependencies** is declared on the consumer, not the providing module.
- An allowlist does not itself expose an internal package. The package must be exposed first via root package placement or **@NamedInterface**.

## 4. The module :: interface syntax

The general syntax for selecting a Named Interface is:

~~~text
<logical-module-name> :: <named-interface-name>
~~~

Examples:

| Declaration | Permitted scope |
|---|---|
| **"orders"** | Default API package of the **orders** module |
| **"orders :: spi"** | Named Interface **spi** of **orders** |
| **"orders :: events"** | Named Interface **events** of **orders** |

The part before **::** is the module's logical name as recognized by Spring Modulith. By default, this name is usually the last segment of the base package; for example, **com.acme.shop.orders** has logical name **orders**. The part after **::** is the name declared in **@NamedInterface("…")**.

Do not use arbitrary class names or subpackage names in place of the Named Interface name. For example, **orders :: OrderPricingPolicy** is incorrect if the interface is declared with the name **spi**. Use the exact name **spi** from the metadata.

## 5. Allowing both the root package and a Named Interface

A consumer sometimes needs both the default API and a separately exposed contract group. Each permission can be declared explicitly:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders",
        "orders :: spi"
    }
)
package com.acme.shop.inventory;
~~~

In this example, **inventory** is allowed to import both:

~~~java
import com.acme.shop.orders.OrderManagement;
import com.acme.shop.orders.spi.OrderPricingPolicy;
~~~

If a consumer needs all exposed interfaces of a module, Spring Modulith supports wildcards:

| Declaration | Scope |
|---|---|
| **"orders :: \*"** | All explicitly declared Named Interfaces; excludes the root package |
| **"orders :: \*\*"** | Default root package and all explicitly declared Named Interfaces |

**orders :: \*\*** is equivalent to allowing the root package and every Named Interface of the **orders** module. If only two specific interfaces are needed, listing each entry explicitly usually makes the dependency intent easier for readers to understand.

## 6. Distinguishing undeclared, allowlist, and empty list

The following three cases have different meanings:

| Configuration on consuming module | Meaning |
|---|---|
| **allowedDependencies** not declared | Allowlist restriction is not enabled; the module can reference exposed APIs of other modules according to default rules |
| **allowedDependencies = "orders"** | Only allows dependencies on the default API package of **orders** in the declared list |
| **allowedDependencies = {}** | Allows no dependencies on any other Application Module |

Do not confuse the annotation's default value with an explicit empty array. Omitting the **allowedDependencies** attribute means not restricting dependencies via an allowlist; setting **{}** means permitting no module dependencies at all.

When an allowlist is declared, every outgoing inter-module dependency must appear in the list. The code may still compile if types are declared **public**, but Spring Modulith will detect disallowed dependencies when running verification.

## 7. An example with multiple consumers and multiple interfaces

Suppose **orders** exposes three contracts:

~~~text
orders
├── OrderManagement.java       <- root package
├── spi
│   ├── package-info.java       <- @NamedInterface("spi")
│   └── OrderPricingPolicy.java
├── events
│   ├── package-info.java       <- @NamedInterface("events")
│   └── OrderPlaced.java
└── internal
    └── JpaOrderRepository.java
~~~

Consuming modules require different permissions:

~~~java
// checkout only calls the default business API.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.checkout;
~~~

~~~java
// promotions implements the SPI owned by orders.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.promotions;
~~~

~~~java
// shipping only listens to published events.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.shipping;
~~~

The dependency graph clearly depicts each contract:

~~~text
checkout ─────────> orders (root API)

promotions ───────> orders :: spi

shipping ─────────> orders :: events
~~~

By separating permissions via Named Interfaces, **checkout** does not need to know the SPI, **promotions** does not need permission to call the full business API, and **shipping** only depends on the event contract. The **orders** module can maintain each contract group according to its intended purpose.

## 8. allowedDependencies does not replace Java visibility

**allowedDependencies** is a Spring Modulith architectural rule, not a Java language access control mechanism.

A **public** class in the **orders.internal** package may be allowed to be imported by the Java compiler. However:

- If **orders** is a closed module, the **internal** package is not exposed by default.
- Adding **"orders"** to the allowlist does not make **orders.internal** an API.
- Adding **"orders :: spi"** only grants access to the **spi** Named Interface, not to **internal**.
- To expose a subpackage, annotate it with **@NamedInterface** and grant access only to consumers that need it.

For example, the following import is still a boundary violation if **JpaOrderRepository** resides in an internal package:

~~~java
import com.acme.shop.orders.internal.JpaOrderRepository;
~~~

The solution is for the data-owning module to provide an appropriate API or Named Interface. Consumers should depend on stable business contracts rather than internal repositories or entities.

## 9. Verifying actual dependencies

Create an architecture test so Spring Modulith analyzes all Application Modules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**verify()** checks actual dependencies in the source code against module rules, including:

1. Whether consumers reference types belonging to exposed API packages or Named Interfaces.
2. Whether consumers have dependencies outside the **allowedDependencies** list.
3. Whether the dependency graph contains cycles at the Application Module level.

When the test fails, inspect the consuming module, the providing module, and the package of the referenced type. Then decide on one of the fixes:

- Move the type to the root package if it is part of the module's default API.
- Expose the subpackage with **@NamedInterface** if it is a separate contract group.
- Add the exact module or Named Interface to the consumer's allowlist if the dependency is intentional.
- Remove imports to internal packages if the consumer is depending on implementation details.

## 10. Workflow for choosing the right dependency

When a module needs to use a type from another module, follow these steps:

1. Identify the module owning the type and that module's base package.
2. Check whether the type resides directly in the root package or in a subpackage.
3. If it is in a subpackage, verify that the package has been exposed with a Named Interface.
4. Determine whether the consumer needs the default API, a single Named Interface, or multiple interfaces.
5. Declare **allowedDependencies** on the consumer's root package.
6. Use **\*** or **\*\*** only when broad access across Named Interfaces is genuinely needed.
7. Run **ApplicationModules.of(ShopApplication.class).verify()** to confirm actual imports obey boundaries.

A dependency on the root package indicates the consumer is using the module's primary API. A dependency on a Named Interface indicates the consumer only needs a separately exposed contract group. When declared at the right granularity, the dependency graph becomes easy to read, dependency permissions are explicit, and the providing module can evolve its internal implementation with less impact on consumers.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): default API package, Named Interfaces, and **allowedDependencies** syntax.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): **allowedDependencies** attribute, module names, and referencing Named Interfaces with **::**.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying actual dependencies and architectural rules.
