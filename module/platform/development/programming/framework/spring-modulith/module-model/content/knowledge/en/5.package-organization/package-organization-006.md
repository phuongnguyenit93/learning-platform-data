# internal, spi, and Packages with Different Meanings

Package names are part of architectural design. When reading a Spring Modulith module, names like **internal**, **spi**, **events**, **persistence**, or **web** help readers understand the role of the classes and the intended dependency direction. However, package names are only source-code organization conventions. Spring Modulith determines the public API based on module structure and Named Interface declarations, and does not automatically turn a package into an API merely because of its name.

This lesson presents how packages are organized inside an Application Module, the common meanings of package names, how to intentionally expose packages with **@NamedInterface**, and how to verify boundaries with **ApplicationModules.verify()**.

## 1. Starting from module boundaries

Suppose an application has the root package **com.acme.shop**. Direct sub-packages of the root package represent Application Modules under the default convention:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
└── customers
~~~

Here **orders**, **inventory**, and **customers** are independent business areas. Inside each module, we continue organizing packages by responsibility:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── internal
│   │   ├── DefaultOrderManagement.java
│   │   ├── Order.java
│   │   └── OrderRepository.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── OrderPricingPolicy.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── web
│       └── OrderController.java
├── inventory
│   ├── InventoryReservation.java
│   └── internal
│       └── StockRepository.java
└── customers
    ├── CustomerDirectory.java
    └── internal
        └── CustomerRepository.java
~~~

Points to remember:

- **orders**, **inventory**, and **customers** are business modules.
- **orders.internal**, **orders.spi**, **orders.events**, and **orders.web** are packages inside the **orders** module.
- By default, the module's root package is the unnamed API package (unnamed interface); subpackages are internal until explicitly exposed.
- Naming a package **internal** or **spi** does not by itself alter architectural access permissions.

Because Spring Modulith recognizes direct sub-packages of the application package as modules, you should not create shared layer packages right at that level such as **com.acme.shop.controllers**, **com.acme.shop.services**, and **com.acme.shop.repositories**. That organization easily causes technical layers to be identified as separate modules. Place packages by business capability at the module level, then organize technical roles inside each module.

## 2. The internal package: where implementation details live

**internal** is a common convention for grouping types that serve only the module's implementation. Components commonly placed here include:

- Services implementing public contracts.
- Repositories, DAOs, and database access adapters.
- Aggregates, entities, and business rules used only within the module.
- Mappers, helpers, and internal orchestration classes.
- Technical configuration serving only the module.

For example, the **orders** module exposes a contract in its root package:

~~~java
package com.acme.shop.orders;

public interface OrderManagement {

    void placeOrder(String customerId);
}
~~~

The implementation class resides in the **internal** package:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderManagement implements OrderManagement {

    @Override
    public void placeOrder(String customerId) {
        // Validate the order, persist data, and execute business logic.
    }
}
~~~

Other modules depend only on **OrderManagement**. They do not need to import **DefaultOrderManagement**, repositories, or internal entities. Through constructor injection, Spring can still instantiate the implementation bean and provide it to consumers of the contract.

### Is internal protected automatically?

No. The name **internal** itself is neither an annotation nor a Java keyword. Spring Modulith treats subpackages as internal under the default closed-module rule. If a class in this package is declared **public**, Java may still allow other source code to import it and compile.

Architectural boundaries are checked by Spring Modulith. If another module references an internal type, the architecture test can detect the violation when running **ApplicationModules.verify()**. Therefore, use the **internal** name consistently to communicate intent to readers, while using architecture verification to protect that intent.

Do not expose an **internal** package via a Named Interface just to work around a blocked import. If another module needs functionality, design a stable business contract in the API package or a Named Interface with a clear purpose.

## 3. The spi package: contracts for extension points

**SPI** typically stands for *Service Provider Interface*. This name is commonly used for interfaces that a module provides so another component can implement, replace, or extend behavior.

For example, the **orders** module allows another module to supply a pricing policy:

~~~java
package com.acme.shop.orders.spi;

public interface OrderPricingPolicy {

    java.math.BigDecimal calculate(
        String orderId,
        java.math.BigDecimal subtotal
    );
}
~~~

To make the **spi** package a Named Interface named **spi**, declare it in **package-info.java**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

After the declaration, other modules can reference types exposed in this Named Interface if dependency rules allow it. For example, the **promotions** module declares dependency permission in its root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.promotions;
~~~

Then, a bean in **promotions** can implement the contract:

~~~java
package com.acme.shop.promotions;

import com.acme.shop.orders.spi.OrderPricingPolicy;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
class PromotionalPricingPolicy implements OrderPricingPolicy {

    @Override
    public BigDecimal calculate(String orderId, BigDecimal subtotal) {
        // Apply the promotional campaign pricing policy.
        return subtotal.multiply(new BigDecimal("0.90"));
    }
}
~~~

This example demonstrates an intentional dependency direction: **orders** defines the extension contract; **promotions** provides an implementation. The **orders** module can receive implementation beans via Spring injection and apply them during pricing. The module owning the contract does not need to depend on the implementing module.

### SPI does not mean an automatic plugin-loading mechanism

In Spring Modulith, **@NamedInterface("spi")** exposes the package under the interface name **spi**. This annotation does not automatically discover implementations, register beans, or activate Java's **ServiceLoader** mechanism. Bean creation, implementation selection, and lifecycle coordination remain the responsibility of Spring or the plugin mechanism designed by the application.

Use the name **spi** only when the package actually contains contracts for extension points or implementation providers. If the package only contains regular business APIs for other modules to call, the default API package or a Named Interface with a more fitting name may be clearer.

## 4. The api, events, and integration packages

These packages typically express different kinds of contracts. They are not automatically exposed by Spring Modulith; to expose a subpackage, declare a Named Interface.

| Package name | Common role | When should it be exposed? |
|---|---|---|
| **api** | Separately grouped public contracts | When separating APIs from the root package and needing a clearly named Named Interface |
| **events** | Business events published by the module | When other modules need to listen to these events |
| **integration** | Contracts for integrating with other modules or systems | When external modules need stable integration types |
| **spi** | Extension points or contracts implemented by other components | When the module genuinely allows replacing or adding behavior |
| **internal** | Implementation details | Typically not exposed |

Example of exposing an event:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

~~~java
package com.acme.shop.orders.events;

import java.time.Instant;

public record OrderPlaced(String orderId, Instant occurredAt) {}
~~~

The **orders** module can publish an **OrderPlaced** event after an order is created. Other modules register listeners for the published event type. The receiver depends only on the event contract; it does not need access to aggregates or repositories of **orders**.

Not every internal event needs to be exposed. If an event is used only to coordinate components inside the same module, keep it in an internal package. When exposing cross-module events, treat the event's name, fields, and business semantics as part of the contract that the publishing module must maintain.

Similarly, **integration** should contain DTOs, interfaces, or events needed for integration. Avoid putting persistence entities or concrete implementation classes here, as doing so makes the integration contract depend on internal structure.

## 5. The domain, application, and persistence packages

These names usually describe technical responsibilities or layers in the domain model. They are useful for organizing source code, though they are not necessarily inter-module APIs.

**domain** may contain aggregates, entities, value objects, and domain services. If these types serve only one module's business logic, keep them internal. Sharing entities across modules often creates tight coupling to the owning module's lifecycle, invariants, and storage layout. It is usually better to expose a contract or read model tailored to the consumer's needs.

**application** may contain use cases, command handlers, and application services orchestrating business flows. These classes are usually implementation details of the module. Other modules should call a facade or public interface intentionally designed by the module rather than importing every application service directly.

**persistence** typically contains Spring Data repositories, JPA mappings, data access configuration, and module-specific queries. A repository should not become a shared API merely because it has public methods. Let the module owning the data decide how reads and writes occur.

Example of an internal package division:

~~~text
orders
├── OrderManagement.java
├── internal
│   ├── application
│   │   └── PlaceOrderService.java
│   ├── domain
│   │   ├── Order.java
│   │   └── OrderLine.java
│   └── persistence
│       ├── OrderEntity.java
│       └── JpaOrderRepository.java
~~~

This division keeps technical layers inside the module. When the number of classes is still small, you can place them directly in **internal** instead of creating many empty subpackages. Add layers when they help group responsibilities more clearly, not merely to create deep nesting.

## 6. The web, messaging, config, and adapter packages

The following packages are usually adapters or configurations serving a specific communication channel:

- **web** or **rest**: controllers, request/response DTOs, and HTTP handling.
- **messaging**: listeners, message mappers, and publishers for a broker.
- **config**: Spring bean configurations, clients, and technical integrations.
- **adapter**: components translating between the internal model and external systems.
- **client**: HTTP clients or SDK wrappers for calling other services.

These packages typically belong to the module's implementation. A REST controller does not automatically become a Java API for another module; the HTTP API and Spring Modulith's API package are two distinct boundaries. Likewise, a message listener is an implementation detail for receiving messages; an event or message contract should be exposed only when consumers outside the module need to reference that type.

Example:

~~~text
inventory
├── InventoryReservation.java
└── internal
    ├── web
    │   └── InventoryController.java
    ├── messaging
    │   └── StockUpdatedListener.java
    ├── persistence
    │   └── JpaStockRepository.java
    └── config
        └── InventoryClientConfiguration.java
~~~

Placing adapters under **internal** emphasizes that they are mechanisms for carrying out the module's business logic. If the application needs to expose an HTTP contract or message contract to other modules, create a dedicated contract type and expose it explicitly.

## 7. Naming packages does not replace exposure rules

Naming conventions help teams understand architecture faster, yet three layers must be distinguished:

1. **Package name** conveys meaning and responsibility to readers.
2. **Application Module structure** determines which package belongs to which module.
3. **API package and Named Interface** determine which types are exposed by the module; **allowedDependencies** restricts which interfaces a consuming module may use.

For example, merely renaming **orders.private** to **orders.spi** does not turn the package into an API. Similarly, creating an **orders.api** package without declaring a Named Interface leaves that package as an internal subpackage by default.

To expose **orders.api**, add:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
~~~

The consumer can allow that exact interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: api"
)
package com.acme.shop.inventory;
~~~

If the consumer needs both the default API package and the Named Interface **api**, declare both in **allowedDependencies**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "orders :: api" }
)
package com.acme.shop.inventory;
~~~

Exposing a package is an architectural commitment. Before adding a Named Interface, identify who will use it, which contracts must remain stable, and whether the owning module is prepared to maintain that contract.

## 8. Organizational practices to avoid

**Putting all classes into an application-wide shared package.** For instance, **com.acme.shop.services** containing services for orders, inventory, and customers blurs business ownership. Place classes inside their respective modules so dependencies go through contracts with clear owners.

**Using internal as an implicit API.** If multiple modules directly import **orders.internal**, the architecture depends on implementation details. Find an appropriate business contract and expose it intentionally.

**Putting everything into spi.** The **spi** package should contain only extension points or provider contracts. Controllers, repositories, internal DTOs, and helpers are not SPIs simply because they need to be used from another package.

**Exposing the entire domain model.** Exposing entities and aggregates makes consumers depend on internal data structures, relationships, and lifecycles. Choose APIs, read models, or events that accurately represent communication needs.

**Creating too many Named Interfaces.** Each exposed interface increases the number of contracts to manage. Split out **api**, **spi**, **events**, or **integration** only when those groups have distinct consumers and purposes.

**Confusing the HTTP API with the API package.** A controller may be the public HTTP entry point of the application, but the controller type does not thereby become a Java contract between Application Modules.

## 9. Verifying the package structure

Spring Modulith can verify actual dependencies between modules. Create an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test detects dependencies reaching into another module's internal packages, dependency cycles, and violations related to **allowedDependencies**. Run the test in CI so package or import changes do not silently weaken boundaries.

When the test fails, check which package the referenced type resides in. If it is **internal**, check whether the consumer truly needs this contract. If it is **spi**, **events**, or **api**, confirm that the package declares a Named Interface and the consumer is permitted to depend on that exact interface. Do not fix failures by exposing the whole module when only a small contract needs to be shared.

## 10. Process for choosing package names and locations

When adding a new type, ask yourself:

1. Which business capability does this type belong to? Place it inside the Application Module that owns that capability.
2. Is the type a contract for other modules? If not, keep it in the internal section.
3. If it is a contract, does it belong to the main business API, an SPI extension point, an event, or an integration contract? Pick a name that accurately reflects its role.
4. If the contract resides in a subpackage, declare the corresponding Named Interface.
5. Update **allowedDependencies** on the consuming module if the project restricts dependencies.
6. Run **ApplicationModules.verify()** to check all boundaries.

Good package names help readers tell who owns a business capability, what purpose a class serves, and which contracts are permitted for external use. When naming conventions are combined with API packages, Named Interfaces, and architecture verification, the package structure becomes an enforceable part of modular monolith design.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): Application Modules, API packages, Named Interfaces, and Open Application Modules.
- [Spring Modulith Reference — Application Module Structure Verification](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module dependencies and architectural structure.
- [Spring Modulith Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html): declaring a module's exposed interface.
