# Dependencies on Beans, Event Listeners, and Configuration Properties

An application module does not only have the code it owns. It also has contracts it provides to other modules and contracts it needs to consume. In Spring Modulith, these relationships typically appear in three forms: a module calling a Spring bean of another module, a module registering a listener for an application event published by another module, and a module exposing or consuming configuration through configuration properties.

All three forms affect how module boundaries are understood, yet they do not share the same mechanism. A bean dependency is a direct component invocation relationship; an event listener is a reactive relationship to an event; a configuration property is a configuration contract. Understanding the difference helps you read the dependency graph accurately and avoid creating hidden coupling through property names or shared configuration.

## 1. Provided interface and required interface

Spring Modulith describes an application module in three parts:

1. **Provided interface:** the API that a module offers to other modules. This API can include exposed Spring beans and application events that the module publishes.
2. **Internal implementation:** implementation components serving only the inside of the module.
3. **Required interface:** the contracts a module needs from other modules, including Spring bean dependencies, application events the module listens to, and exposed configuration properties.

For example, the `inventory` module provides the `InventoryManagement` bean to check stock and publishes a `StockReserved` event after reserving inventory. The `order` module can call `InventoryManagement` during order creation. The `shipping` module can listen to `OrderPlaced` to prepare shipment. Each module can also expose its own configurations such as stock alert thresholds.

Suppose the application's root package is `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderService.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       ├── InventoryService.java
│       └── config
│           └── InventoryProperties.java
└── shipping
    └── ShippingOrderEvents.java
```

Under the default detection rules, `order`, `inventory`, and `shipping` are application modules. Each module's root package is its default API; sub-packages such as `internal` are internal parts unless exposed via a Named Interface or appropriate configuration.

## 2. Dependencies on Spring beans

A bean dependency arises when a Spring bean in module A requires a Spring bean provided by module B. This is a direct invocation relationship: module A knows an abstraction or type of module B and asks Spring to inject the corresponding implementation.

For example, the `inventory` module exposes a stock-checking API in its root package:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean hasAvailableStock(Sku sku, int quantity);
}
```

The implementation resides inside the `inventory` module:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryManagement;
import com.acme.shop.inventory.Sku;
import org.springframework.stereotype.Service;

@Service
class InventoryService implements InventoryManagement {

    @Override
    public boolean hasAvailableStock(Sku sku, int quantity) {
        // Check available stock quantity.
        return true;
    }
}
```

The `order` module consumes that API via constructor injection:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import com.acme.shop.inventory.Sku;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    boolean canPlaceOrder(Sku sku, int quantity) {
        return inventory.hasAvailableStock(sku, quantity);
    }
}
```

The architectural relationship has direction `order -> inventory`: code in `order` depends on the bean/API of `inventory`. Spring Modulith classifies this component relationship as `USES_COMPONENT`. This indicates that the source module requires the target module to be bootstrapped in order to run the source module, because Spring must supply the component that the source module uses.

Several points to keep in mind:

- Consuming modules should only inject types belonging to the providing module's API package or exposed Named Interfaces.
- Do not inject repositories, internal services, or adapters of another module merely because the class is declared `public`.
- Constructor injection makes dependencies immediately visible in the constructor signature and convenient for testing.
- A dependency created by bean wiring is a structural relationship. It differs from two modules both reading a value in `application.yml`.

If you want to restrict the `order` module to depend only on `inventory`, declare it on `order`'s package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

`allowedDependencies` clarifies which modules are permitted to be used. During architectural verification, a dependency on a module not in the list is treated as a violation.

## 3. Dependencies on event listeners

An event listener creates a different kind of relationship. The publishing module announces a business fact; another module registers a listener to react to that fact. The publisher does not need to call the listener directly or know the list of consumers.

Suppose `order` publishes the `OrderPlaced` event:

```java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

Because the event is in the sub-package `order.events`, the `order` module must expose this package if it wants other modules to use it. Create `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

The `shipping` module registers a listener:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderEvents {

    private final ShippingService shipping;

    ShippingOrderEvents(ShippingService shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        shipping.prepareShipment(event.orderId());
    }
}
```

The relationship is represented in the direction `shipping -> order`: the `shipping` module needs the event contract exposed by `order`. Spring Modulith classifies it as `EVENT_LISTENER`. This is a dependency in the module model, yet it has different semantics from `USES_COMPONENT`: the target module does not need to be bootstrapped just to run the source module, because the source module is registering a reaction to an event rather than calling a component of the target module.

`@ApplicationModuleListener` is the standard way to declare a listener for communication between application modules. This annotation combines asynchronous handling, a transactional event listener, and a dedicated transaction for the listener. Spring Modulith also recognizes listeners declared with Spring's `@EventListener`, `@TransactionalEventListener`, or beans implementing `ApplicationListener` when building module metadata.

To restrict `shipping`'s dependency to the `events` Named Interface of `order`, declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

The `module :: interface` syntax specifies the exact portion of the API allowed for use. If `shipping` also needs another API in `order`'s root package, the corresponding dependency must be added to the declaration.

## 4. Comparing bean dependencies and event listener dependencies

Two modules can exchange information, yet the degree of coupling differs:

| Characteristic | Bean dependency (`USES_COMPONENT`) | Event listener (`EVENT_LISTENER`) |
| --- | --- | --- |
| Interaction style | Module invokes a method on another module's bean | Module receives an event and performs a reaction |
| Dependency direction | Calling module depends on bean-providing module | Listening module depends on event-publishing module |
| Coupling surface | Consumer knows the bean abstraction or type | Consumer knows the event contract |
| Timing | Typically follows the direct call flow | Follows listener mechanism; can be after commit and asynchronous |
| Bootstrap | Target module must be bootstrapped to supply the component to the source module | Target module does not need bootstrapping solely because the source module registers a listener |
| Suitable scenario | Needs an immediate result to continue a business decision | Announces a fact so one or more modules can react independently |

For example, in an order placement flow: `order` can call `inventory.hasAvailableStock()` because it needs to know whether stock is available before confirming the order. After the order is saved successfully, `order` publishes `OrderPlaced` so `shipping` and `notification` handle their follow-up work independently.

Do not replace a call that needs an immediate result with an event and assume the listener will answer right away. Likewise, there is no need to create a bean dependency merely to announce a fact that multiple modules may care about.

## 5. Configuration properties as a module's configuration contract

A configuration property expresses how a module allows the external environment to tune its behavior. For example, `inventory` can expose a stock threshold to decide when an alert should be raised.

Declare a configuration class with its own prefix:

```java
package com.acme.shop.inventory.internal.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "acme.shop.inventory")
public record InventoryProperties(int restockThreshold) {
}
```

Register configuration properties in the module:

```java
package com.acme.shop.inventory.internal.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryConfiguration {
}
```

The `inventory` module uses its own configuration:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.internal.config.InventoryProperties;
import org.springframework.stereotype.Service;

@Service
class InventoryService {

    private final InventoryProperties properties;

    InventoryService(InventoryProperties properties) {
        this.properties = properties;
    }

    boolean shouldRestock(int currentQuantity) {
        return currentQuantity < properties.restockThreshold();
    }
}
```

Values can be set in Spring Boot configuration:

```yaml
acme:
  shop:
    inventory:
      restock-threshold: 20
```

The prefix `acme.shop.inventory` indicates that the configuration belongs to the `inventory` module. The module owning that prefix must manage its property names, data types, default values, semantics, and changes. As a result, operators can configure the module without modifying business code.

### How do configuration properties differ from bean dependencies?

In the example above, `InventoryService` injects `InventoryProperties`, but this is a bean belonging to the same `inventory` module. It does not create a dependency between two application modules. Properties are bound from the `Environment` or the application's configuration files.

Spring Modulith treats configuration properties as part of the configuration contract exposed by a module and can include them in the Application Module Canvas. However, a property key is not a separate `DependencyType` equivalent to `USES_COMPONENT` or `EVENT_LISTENER`. Another module reading a string like `acme.shop.inventory.restock-threshold` via `Environment.getProperty()` can create hidden coupling that bean or event listener relationships do not make visible in the dependency graph.

Therefore:

- Each module should own its own configuration prefix, such as `acme.shop.order`, `acme.shop.inventory`, and `acme.shop.shipping`.
- Do not use another module's internal property as an API to drive your own business logic.
- If another module needs data or behavior from `inventory`, expose an appropriate bean API or event.
- Only use a shared property when it is genuinely an application-wide configuration with unified ownership and semantics.

## 6. Documenting configuration properties in the Application Module Canvas

Spring Modulith can generate an Application Module Canvas describing modules, Spring beans, published events, listened events, and configuration properties. To extract property metadata, add the Spring Boot configuration processor to the build.

For example, with Gradle:

```kotlin
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
```

With Maven, declare `spring-boot-configuration-processor` as an annotation processor according to the project's build configuration. The processor generates metadata for `@ConfigurationProperties` classes; `Documenter` uses that metadata to list property keys, data types, and descriptions in the Canvas.

Module documentation can be generated as follows:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writesModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

The component diagram shows which module depends on which module. The Canvas supplements this with configuration information exposed by modules, for example:

| Module | Property | Meaning |
| --- | --- | --- |
| `inventory` | `acme.shop.inventory.restock-threshold` | Quantity threshold for deciding when restocking is needed |
| `shipping` | `acme.shop.shipping.default-carrier` | Default shipping carrier |
| `order` | `acme.shop.order.maximum-items` | Maximum number of items in a single order |

The rows above illustrate how to structure prefixes. The Canvas helps developers and operators see which module owns which configuration, while also spotting shared keys with unclear ownership.

## 7. Verifying dependencies and boundaries

After defining beans, events, and configuration contracts, verify the dependency graph with `ApplicationModules.verify()`:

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

Verification covers rules such as:

- No dependency cycles exist between application modules.
- Modules only access API packages or exposed Named Interfaces of other modules.
- If `allowedDependencies` is declared, actual dependencies must be within the allowed list.

Dependencies created by component wiring and event listeners can be distinguished in the model. In corresponding runtime or actuator features, module arrangements can also display target modules and dependency types, such as `USES_COMPONENT` or `EVENT_LISTENER`.

Configuration properties need to be checked complementarily: verify whether prefixes have clear owners, whether they are read directly by other modules, whether metadata is generated, and whether the Canvas lists them accurately. `verify()` does not replace reviewing property strings accessed through `Environment` or YAML configuration; such references may not produce an explicit type dependency.

## 8. A business flow combining all three forms

Suppose a customer places an order:

1. `order` calls `inventory`'s `InventoryManagement` bean to check stock quantity. This is a bean dependency `order -> inventory`.
2. `inventory` uses its own `InventoryProperties` to apply the stock threshold. The property prefix belongs to the `inventory` module.
3. After the order is created successfully, `order` publishes `OrderPlaced`.
4. `shipping` listens to `OrderPlaced` via `@ApplicationModuleListener`. This is an event listener dependency `shipping -> order`.
5. `shipping` uses `ShippingProperties` owned by itself to select the default carrier.

The module relationships can be represented as follows:

```text
order -------- USES_COMPONENT --------> inventory
shipping ----- EVENT_LISTENER --------> order
```

The diagram highlights the two dependency edges between modules. Configuration contracts stay inside their owning modules: `inventory` manages the `acme.shop.inventory` prefix, while `shipping` manages the `acme.shop.shipping` prefix. A property prefix is not an independent module or dependency edge; it is part of a module's configuration contract.

## 9. Common misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| Injecting any bean from another module is the same as listening to an event. | A bean dependency is `USES_COMPONENT`; an event listener is `EVENT_LISTENER` with different bootstrap semantics. |
| The event-publishing module depends on every listener. | The relationship is recorded from the listening module to the event-exposing module; the publisher does not need to know its consumers. |
| Every `@ConfigurationProperties` class is a dependency between two modules. | It is a configuration contract owned by a module and can be documented; it is not a separate `DependencyType`. |
| Putting a property in `application.yml` is enough for Spring Modulith to understand ownership. | A `@ConfigurationProperties` class, a clear prefix, and the metadata processor are needed for the Canvas to extract configuration. |
| Another module can read this module's property prefix because all modules share the `Environment`. | Readability does not equal a designed dependency; reading another module's keys creates hidden coupling. |
| `allowedDependencies` automatically detects all shared property strings. | The allowlist checks dependencies recognized by the model; property keys accessed via strings still require manual review. |
| Moving all configuration into a single `CommonProperties` reduces coupling. | Configuration should be grouped by owning module, using a shared prefix only for genuinely unified application-level policies. |

## 10. Key takeaways

Dependencies on beans, event listeners, and configuration properties represent three ways a module connects to contracts of other modules or the environment. A bean dependency (`USES_COMPONENT`) is a direct call to a component; an event listener (`EVENT_LISTENER`) is a reaction to a published event; configuration properties are configuration contracts that a module owns and can expose for operational environments.

Expose beans and events through appropriate APIs or Named Interfaces, declare `allowedDependencies` to restrict allowed modules, and run `ApplicationModules.verify()` to check the structure. For configuration properties, prefix them per module, add `spring-boot-configuration-processor` to generate metadata, and use the Application Module Canvas to document them. Avoid reading internal property keys of other modules as a form of implicit communication.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith API — `DependencyType`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
