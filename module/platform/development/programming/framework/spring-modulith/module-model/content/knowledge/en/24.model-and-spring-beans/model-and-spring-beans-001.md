# How Are Beans Provided by a Module Identified?

In Spring Modulith, an application module can provide an API to other modules through Spring beans and application events published by the module. When building the model, Spring Modulith analyzes the package structure and Java types to identify the Spring components belonging to each module, then determines which beans sit on the published API surface and which beans serve only internal implementation.

A bean does not become part of the API merely because it has the `@Service` annotation or the `public` modifier. Its package location and exposed interfaces determine whether a bean is considered an API bean. According to the Spring Modulith API, a `SpringBean` is considered an API bean if the bean type is a `public` type in an API package of the module or if the bean implements an exposed API interface. Therefore, an implementation can reside in an `internal` package while still providing a public contract through an interface exposed by the module.

In `SPRING_MODULITH_MODULE_MODEL`, this identification distinguishes the provided interface (the API the module provides) from the internal implementation and the required interface (the APIs the module uses from other modules). This lesson explains how Spring Modulith builds the bean model, how to read the output, and how to organize beans to keep module boundaries clear.

## 1. What Does an Application Module Provide?

An application module in Spring Boot has three interrelated parts:

1. **Provided interface:** the API the module provides to other modules. This API can be realized by Spring bean instances and application events published by the module.
2. **Internal implementation:** implementation components that serve only inside the module and must not be accessed directly by other modules.
3. **Required interface:** the APIs the module uses from other modules, typically expressed through Spring bean dependencies, application events the module listens to, and exposed configuration properties.

Example in a shop application:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryAvailability.java       // API provided by inventory
│   ├── InventoryManagement.java         // Spring bean providing API
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
└── order
    └── internal
        └── PlaceOrderService.java       // uses inventory API
```

The `inventory` module provides inventory checking capabilities. The `order` module uses that capability through the `InventoryAvailability` contract. `InventoryRepository` and how stock quantities are calculated are internal implementation details within `inventory`.

## 2. Spring Modulith Builds the Model from the Codebase

`ApplicationModules` analyzes the codebase to create an in-memory application module model. You can start from the Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Modules are identified based on the package structure and the configured detection strategy. By default, each direct sub-package of the package containing `@SpringBootApplication` is considered an application module. Options such as `explicitly-annotated`, nested modules, named interfaces, and open modules change how packages are classified or the scope of the exposed API.

The model can be printed for inspection:

```java
modules.forEach(System.out::println);
```

Example abbreviated output:

```text
## com.example.shop.inventory ##
> Logical name: inventory
> Base package: com.example.shop.inventory
> Spring beans:
  + ...InventoryManagement
  + ...DefaultInventoryAvailability
  o ...InventoryRepository

## com.example.shop.order ##
> Logical name: order
> Base package: com.example.shop.order
> Spring beans:
  + ...PlaceOrderService
  o ...OrderAuditListener
```

The list shows the Spring components identified by the model in each module and their corresponding visibility status. The `+` sign denotes a bean belonging to the exposed API; the `o` sign denotes an internal component. Treat this as a representation of the module model, not a list of bean instances created in a running Spring `ApplicationContext`.

## 3. Beans Are Identified from Spring Component Stereotypes

Spring Modulith identifies Spring components through Spring stereotypes and component stereotypes provided by jMolecules when the corresponding library is present.

Common Spring stereotypes:

| Annotation | Typical role |
|---|---|
| `@Component` | General-purpose Spring-managed component |
| `@Service` | Business logic processing component or application service |
| `@Repository` | Data access component |
| `@Controller` | Web request handling component |
| `@RestController` | Controller returning data via the HTTP response body |

Example of a service in the module's root package:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public boolean hasAvailableStock(String sku, int quantity) {
        // Business logic for checking stock availability.
        return true;
    }
}
```

`@Service` helps Spring identify the class as a component candidate. Because the class is in the default API package of the `inventory` module and is a `public` type, Spring Modulith can treat this bean as an API bean provided by the module.

A component in an internal package:

```java
package com.example.shop.inventory.internal;

import org.springframework.stereotype.Component;

@Component
class StockReservationPolicy {

    boolean canReserve(int available, int requested) {
        return available >= requested;
    }
}
```

This component belongs to the `inventory` module, but the `internal` package is not exposed. Therefore, it is an internal implementation component, not an API bean for other modules to reference directly.

## 4. Package Location Determines Whether a Bean Belongs to the API

In a simple application module with no sub-packages, `public` types in the module package form the module's API. When a module has sub-packages, the root package is treated as the default API package, while sub-packages are treated as internal unless explicitly exposed.

Example:

```text
com.example.shop.inventory
├── InventoryManagement.java       // API package
├── InventoryAvailability.java     // API package
├── application
│   └── RecalculateStockService.java
├── domain
│   └── StockItem.java
└── internal
    └── InventoryRepository.java
```

The `application`, `domain`, and `internal` packages are all sub-packages. Unless published, the types inside them remain internal to the `inventory` module.

This applies even if a class in a sub-package has the `public` modifier. Java `public` only allows code in other packages to access it under language rules; it does not automatically turn a sub-package into a module API in Spring Modulith.

## 5. Classifying API Beans and Internal Beans

Spring Modulith represents an identified component with the `SpringBean` type. A bean is considered an API bean when it satisfies one of two main conditions:

- The bean type is `public` and resides in an exposed API package of the module.
- The bean implements an API interface exposed by the module.

Common cases:

| Bean type | Location/relationship | Classification |
|---|---|---|
| `InventoryManagement` | `public` type in root package `inventory` | API bean |
| `DefaultInventoryAvailability` | Resides in `inventory.internal`, does not implement an exposed API interface | Internal bean |
| `DefaultInventoryAvailability` | Resides in `inventory.internal`, implements `InventoryAvailability` exposed in the root package | API bean via implemented interface |
| `InventoryRepository` | Resides in `inventory.internal`, serves only implementation | Internal bean |
| `StockReservationAdapter` | Resides in package `inventory.spi` exposed with `@NamedInterface` | Bean belonging to an exposed named interface if the component type is recognized |

Notably, the implementation's package does not have to be the API package. A module can keep the implementation in an internal package while exposing a stable interface for consumers to use. Spring Modulith recognizes the bean implementing that API interface as an API bean.

## 6. Expose the Interface, Keep the Implementation in an Internal Package

This organization style is usually a good fit for a modular monolith. Place the interface in the provider's root package:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasAvailableStock(String sku, int quantity);
}
```

Place the implementation in an internal package:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryAvailability implements InventoryAvailability {

    private final InventoryRepository repository;

    DefaultInventoryAvailability(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean hasAvailableStock(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
```

Here:

- `InventoryAvailability` is the public contract in the API package.
- `DefaultInventoryAvailability` is the Spring component implementing the contract.
- `InventoryRepository` is an internal data access detail.
- The implementation bean can be classified as an API bean because it implements the exposed API interface.

The `order` module only needs to reference the interface:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }
}
```

The Spring IoC container finds a bean compatible with `InventoryAvailability` and injects it into the constructor. Code in `order` does not need to import `DefaultInventoryAvailability` or `InventoryRepository`.

## 7. Named Interfaces Can Also Contain Module-Provided Beans

Besides the root package, a module can expose an additional sub-package using `@NamedInterface`. Spring components located in this exposed package can become part of the module's API.

Example `spi` package of the `inventory` module:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

A component providing an SPI:

```java
package com.example.shop.inventory.spi;

import org.springframework.stereotype.Service;

@Service
public class StockReservationService {

    public boolean reserve(String sku, int quantity) {
        // Integrate the stock reservation workflow.
        return true;
    }
}
```

Another module can reference this bean type via the named interface `inventory::spi`, provided the consumer declares the corresponding whitelist:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

A named interface still belongs to the `inventory` module, not an independent application module. Unmarked sub-packages such as `inventory.internal` remain internal.

## 8. A Bean Inside a Module Does Not Mean It Is Exposed Externally

A module can contain many Spring components to perform internal work. Only beans sitting on the exposed API surface are considered API beans of the module.

Example:

```text
com.example.shop.inventory
├── InventoryAvailability.java           // API interface
├── InventoryManagement.java              // API service
├── spi
│   ├── package-info.java                 // @NamedInterface("spi")
│   └── StockReservationService.java      // API component
└── internal
    ├── DefaultInventoryAvailability.java // implementation
    ├── InventoryRepository.java          // internal component
    └── StockReservationPolicy.java       // internal component
```

The components can be understood as follows:

| Component | Belongs to module? | Referenced by other modules? |
|---|---:|---:|
| `InventoryAvailability` | Yes | Yes, via API package |
| `InventoryManagement` | Yes | Yes, if it is an exposed API type |
| `StockReservationService` | Yes | Yes, via named interface `spi` |
| `DefaultInventoryAvailability` | Yes | No direct reference needed; consumers use the interface |
| `InventoryRepository` | Yes | No, remains internal |
| `StockReservationPolicy` | Yes | No, remains internal |

Therefore, you should not read a module's list of Spring beans and conclude that all beans are part of the API. You must inspect the exposure status of each bean.

## 9. Inspecting Identified Beans with `ApplicationModules`

You can retrieve a module by its logical name and read its list of `SpringBean`s:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.SpringBean;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

for (SpringBean bean : inventory.getSpringBeans()) {
    System.out.printf(
            "%s | API bean: %s%n",
            bean.getFullyQualifiedTypeName(),
            bean.isApiBean()
    );
}
```

Two important pieces of information:

- `getSpringBeans()` returns the Spring bean types recognized by the model in the module.
- `isApiBean()` indicates whether the bean is considered an API bean.

`SpringBean` also provides `getType()` to retrieve the corresponding `JavaClass` type and `getFullyQualifiedTypeName()` to retrieve the fully qualified name of the bean type. These APIs are useful when writing reporting tools or verifying module structure.

### Checking Whether a Type Belongs to a Module

```java
boolean contained = inventory.contains(InventoryAvailability.class);
boolean exposed = inventory.isExposed(InventoryAvailability.class);

System.out.println("Contained: " + contained);
System.out.println("Exposed: " + exposed);
```

`contains(...)` checks whether a type belongs to the module. `isExposed(...)` checks whether a type resides in a named interface exposed by the module. These two questions are different: a type can belong to a module yet remain internal.

## 10. Reading `modules.forEach(System.out::println)` Output

When printing the entire model:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

Spring Modulith displays the logical name, base package, and recognized Spring beans. The beans section indicates component visibility:

- `+`: component considered an API bean of the module.
- `o`: internal component of the module.

Example:

```text
## com.example.shop.inventory ##
> Logical name: inventory
> Base package: com.example.shop.inventory
> Spring beans:
  + ...InventoryManagement
  + ...DefaultInventoryAvailability
  o ...InventoryRepository
```

`DefaultInventoryAvailability` can be displayed as an API bean even though its implementation resides in an internal package, if it implements an exposed API interface. `InventoryRepository` remains internal because it is not on the API surface.

This output helps you inspect the module model without reading every individual file. When a bean appears with unexpected visibility, check the bean type's package and the interfaces it implements.

## 11. Distinguishing Bean Discovery from Spring Bean Registration

Spring Modulith builds the module model from the codebase and package metadata. The Spring IoC container is responsible for creating bean instances and managing dependency injection at application runtime. The two mechanisms are related but answer different questions.

| Aspect | Spring Modulith module model | Spring IoC container |
|---|---|---|
| Goal | Determine which module a bean type belongs to and which beans are exposed | Create, configure, and manage bean instances |
| Information source | Packages, Java types, stereotypes, and module metadata | Component scan, `@Bean`, imports/configuration, and runtime conditions |
| Result | Module model and API/internal visibility | Bean instances in `ApplicationContext` |
| Question | Does the module expose this bean type through its API? | Is the bean registered and injected successfully at runtime? |

For example, a `@Service` class can be recognized in the module model yet still not be created in a specific Spring context if configuration conditions, profiles, or component scanning exclude it from that context. Conversely, a bean created via a `@Bean` method may exist in the context while component classification in the module model needs to be examined according to the types and metadata recognized by Spring Modulith.

Therefore, do not use the `SpringBean` list in the module model as proof that every bean has been instantiated successfully. Use Spring context tests to confirm actual registration and injection.

## 12. Role of `@Bean` and Factory Methods

Spring allows creating beans via `@Bean` methods in `@Configuration`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class InventoryConfiguration {

    @Bean
    InventoryAvailability inventoryAvailability(InventoryRepository repository) {
        return new DefaultInventoryAvailability(repository);
    }
}
```

A `@Bean` method registers a bean with the Spring container. However, `@Bean` is an annotation on a factory method, whereas Spring Modulith model APIs describe Spring beans by bean type and component stereotype. When using factory methods, design the return type and API package clearly, then inspect the module model using `ApplicationModules` on the exact library version of your project.

If the goal is to represent a stable provided interface, the clearest observable approach is usually to place the contract in the API package or a named interface and have the implementation bean implement that contract. Whether a bean is created via a stereotype or a factory method, consumers should still depend on the exposed API type rather than the internal implementation.

## 13. Bean Dependencies Form the Required Interface

When a bean in the `order` module injects an API bean from `inventory`, that relationship represents the required interface of `order`.

Example:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }
}
```

`order` requires the `InventoryAvailability` capability from the `inventory` module. Spring injects the implementation bean when creating the context; Spring Modulith analyzes type references to identify dependencies at the module level.

The dependency direction is read from consumer to provider:

```mermaid
flowchart LR
    Order["order\nPlaceOrderService"] -->|requires InventoryAvailability| Inventory["inventory\nprovided API bean"]
```

If `PlaceOrderService` directly imports `inventory.internal.InventoryRepository`, the dependency still points from `order` to `inventory`, but the reference violates encapsulation because the provider has not exposed the `internal` package.

## 14. Other Factors That Do Not Determine API Visibility

Several Spring annotations and mechanisms are often mistaken for publishing a module API:

| Mechanism | Effect | Automatically exposes bean across module boundary? |
|---|---|---:|
| `@Service` | Marks a Spring component candidate | No; package/type still determines exposure |
| `@Component` | Marks a general component | No; package/type still determines exposure |
| Java `public` | Allows type access per Java visibility | No; sub-packages can still be internal |
| `@Primary` | Selects preferred bean when multiple candidates exist | No |
| `@Qualifier` | Specifies which bean candidate to inject | No |
| `@Bean` | Registers a bean via a factory method | Does not automatically replace module API metadata |
| `@NamedInterface` | Publishes a sub-package as a named API group | Yes, for types within the exposed package |
| `@ApplicationModule(type = OPEN)` | Expands the module's exposure scope | Yes, per open module rules |

`@Service` helps identify a component, whereas `@NamedInterface` or API package placement defines the module's provided surface. These two roles must be kept distinct.

## 15. Testing Both the Module Model and the Spring Context

To verify the module architecture, use:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks for dependency cycles, internal package accesses, and disallowed dependencies when a module declares a whitelist. It verifies the structural model without booting the full Spring context.

To confirm that an API bean is actually registered and injectable, use a context test:

```java
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class InventoryBeanTests {

    @Autowired
    InventoryAvailability inventoryAvailability;

    @Test
    void exposesInventoryAvailabilityBean() {
        assertThat(inventoryAvailability).isNotNull();
    }
}
```

The first test protects module boundaries. The second test confirms that the Spring context can provide a bean compatible with the API interface. Both checks complement each other.

## 16. Generating Application Module Canvases to Inspect Beans

Spring Modulith can generate Application Module Canvas documentation, where Spring beans are grouped by stereotype and those exposed by the module are highlighted.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writesModuleCanvases() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeModuleCanvases();
    }
}
```

The canvas helps teams review each module's base package, exposed Spring components by stereotype, aggregate roots, published or listened events, and exposed configuration properties. This is a useful way to review each module's provided interface alongside its related implementation components.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every Spring bean in a module is an API bean | Beans in internal packages remain internal unless they implement an exposed API interface. |
| `@Service` automatically publishes a bean to other modules | Stereotypes identify components; packages and exposed interfaces determine API visibility. |
| A `public` class in `internal` automatically becomes part of the API | Java visibility does not replace module encapsulation. |
| Implementations must live in the root package to be API beans | Internal implementations can be considered API beans if they implement an exposed API interface. |
| `@NamedInterface` creates a new module | It publishes a sub-package as a named API of the current module. |
| `@Primary` or `@Qualifier` grants module access | They only affect bean resolution within the Spring context. |
| `ApplicationModules` is a list of runtime bean instances | It is a model inferred from the codebase; the Spring context creates and manages instances. |
| `verify()` confirms beans were injected successfully | A Spring context test is needed to verify runtime bean registration and injection. |
| An API bean cannot use an internal repository | API implementations can depend on internal components within the same module; consumers only use the published API. |

## 18. Checklist for Identifying Module-Provided Beans

- [ ] Identify the root package of the Spring Boot application.
- [ ] Confirm that the detection strategy identifies the application modules accurately.
- [ ] Find the component stereotypes recognized by Spring Modulith within the module.
- [ ] Identify the module's root package and exposed named interfaces.
- [ ] Distinguish beans in API packages from beans in internal sub-packages.
- [ ] Check whether internal beans implement an exposed API interface.
- [ ] Use `ApplicationModules.of(...)` to build the model.
- [ ] Use `ApplicationModule.getSpringBeans()` to inspect bean types belonging to the module.
- [ ] Use `SpringBean.isApiBean()` to distinguish API beans from internal beans.
- [ ] Use `ApplicationModule.isExposed(...)` to check whether a type belongs to the API surface.
- [ ] Do not confuse the module model with the list of bean instances in the Spring context.
- [ ] Run `ApplicationModules.verify()` to check dependencies and encapsulation.
- [ ] Run Spring context tests to confirm beans are actually registered and injected.

## 19. Conclusion

Spring Modulith identifies Spring components in the codebase and associates them with application modules based on package structure. The model then distinguishes beans provided by the module from internal components. A bean is considered an API bean if its type is `public` in an exposed API package or if it implements an exposed API interface. Unpublished sub-packages remain internal, even when types within them have the `public` modifier.

Therefore, a clean approach is to place contracts in the root package or a named interface, keep implementations and repositories in internal packages, and have implementation beans implement the published contracts. Use `ApplicationModules` and `SpringBean.isApiBean()` to observe classification; use `verify()` to check module boundaries; and use Spring context tests to confirm that bean instances are actually created and injected. Combining these keeps each module's provided interface, internal implementation, and required interface clearly identified.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — `SpringBean` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/SpringBean.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
