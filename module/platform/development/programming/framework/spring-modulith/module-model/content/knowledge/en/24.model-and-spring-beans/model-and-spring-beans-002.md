# SpringBean Dependencies and Component Scan

In a Spring Modulith application, packages define application module boundaries, while the Spring container manages objects registered as beans. These two mechanisms work together to form a modular monolith: Spring discovers and instantiates beans, while the module model helps the team understand and control dependencies between components.

When a Spring bean in the `order` module injects a bean belonging to the `inventory` module, that relationship creates a dependency between the two modules. The dependency needs to go through the published API of `inventory` and adhere to the declared dependency rules. Component scanning helps Spring find beans, but scanning itself does not decide which module is allowed to call which module.

## 1. Two Model Layers to Distinguish

A Spring Modulith application has two related mechanisms:

| Mechanism | Responsibility |
| --- | --- |
| Spring component scanning and bean registration | Discover components, create bean definitions, instantiate beans, and wire dependencies |
| Spring Modulith application module model | Identify modules from packages, describe APIs and internal packages, analyze dependencies, and verify boundaries |

Example shop application:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── PlaceOrderService.java
└── inventory
    ├── InventoryManagement.java
    └── internal
        └── InventoryManagementImpl.java
~~~

Spring Boot can scan sub-packages of `com.acme.shop` to find beans. Spring Modulith identifies `order` and `inventory` as application modules according to the default package structure.

If `PlaceOrderService` injects `InventoryManagement`, the application has a dependency from `order` to the API of `inventory`. If it directly injects `InventoryManagementImpl` located in `inventory.internal`, the dependency reaches into an internal package and can violate architectural rules.

## 2. How Does Component Scan Find Spring Beans?

`@SpringBootApplication` includes the component scanning mechanism. By default, Spring Boot starts scanning from the package containing the application class and descends into sub-packages.

Place the application class in the root package:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

With this location, the default component scan can find components in:

- `com.acme.shop.order`
- `com.acme.shop.order.internal`
- `com.acme.shop.inventory`
- `com.acme.shop.inventory.internal`

Classes annotated with an appropriate stereotype such as `@Component`, `@Service`, `@Repository`, or `@Controller` can become beans if they lie within the scan scope and satisfy registration conditions.

Example:

~~~java
package com.acme.shop.order.internal;

import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {
    // Handle the place-order use case.
}
~~~

Spring finds `PlaceOrderService` and registers the bean in the application context. This class still belongs to the `order.internal` package; being managed by Spring does not make it part of the public API of the `order` module.

## 3. Component Scan Does Not Create Module Boundaries

Component scanning answers the question: **Does Spring discover and register this component?**

The module model answers the question: **Which module does the component belong to, and which parts of it are other modules allowed to depend on?**

These two questions are independent:

| Scenario | Result |
| --- | --- |
| Bean resides in a scanned package and in the module's base package | The bean is registered; the type can belong to the default API if appropriately exposed |
| Bean resides in a scanned package but in the `internal` sub-package | The bean can still be registered; the package remains internal per module conventions |
| Class resides in a module but is excluded from component scan | The module can still exist in the model; the bean is not created by component scanning |
| Bean is registered via `@Bean` or `@Import` | The bean can exist even without being discovered via component scanning |

Therefore, do not use `@ComponentScan` as a substitute for `allowedDependencies`, `@NamedInterface`, or `ApplicationModules.verify()`. Scanning controls bean discovery; Modulith rules control structure and architectural dependencies.

## 4. Bean Dependencies Formed via Constructor Injection

Constructor injection exposes a Spring bean's dependencies directly in the constructor signature. This is a readable and testable way to declare the collaborators a bean requires.

The `inventory` module publishes the contract:

~~~java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean reserve(String sku, int quantity);
}
~~~

The implementation is placed in an internal package:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryManagementImpl implements InventoryManagement {

    @Override
    public boolean reserve(String sku, int quantity) {
        // Check and reserve inventory stock.
        return true;
    }
}
~~~

The `order` module injects the API:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryManagement inventory;

    PlaceOrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        boolean reserved = inventory.reserve(sku, 1);

        if (!reserved) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
~~~

The Spring container finds a bean matching the `InventoryManagement` type and injects it into the constructor. The `order` source code only depends on the interface in the base package of `inventory`. The implementation remains encapsulated inside the owning module.

This is a good collaboration between dependency injection and module encapsulation: Spring handles wiring objects at runtime, while the consuming module's code only references the public contract.

## 5. How Does Spring Modulith View Bean Dependencies?

The module model is built from the types and dependency relationships that Spring Modulith analyzes in the codebase. When a bean declares a type belonging to another module in a constructor or injection point, the source code references that type and the model can record a dependency between the two modules. The analysis relies on type relationships in the codebase; it does not need to boot the Spring context to find the actual bean implementation selected at runtime.

Example:

~~~text
order.internal.PlaceOrderService
          |
          | constructor injection
          v
inventory.InventoryManagement
          ^
          | implements
inventory.internal.InventoryManagementImpl
~~~

The architectural dependency of `order` points to `InventoryManagement`, because that is the type referenced by the `PlaceOrderService` source code. Spring selecting `InventoryManagementImpl` to instantiate the bean does not require `order` to import the implementation.

When a bean depends on a type belonging to another module, examine:

- Does the injected type reside in the base package or a published named interface?
- Is the consuming module allowed to depend on the providing module?
- Does the dependency create a dependency cycle between modules?
- Is the bean registered in the application context under the current scan and bean registration configuration?

Spring Modulith helps verify architectural rules from the module model. Spring context tests help confirm that beans can actually be created and wired. Both types of verification complement each other.

## 6. What Happens If You Inject an Internal Implementation?

Suppose `order` directly references the implementation:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.InventoryManagementImpl;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryManagementImpl inventory;

    PlaceOrderService(InventoryManagementImpl inventory) {
        this.inventory = inventory;
    }
}
~~~

If the implementation is accessible from another module, Spring can find and inject that bean. However, the dependency reaches into the `inventory.internal` package, which is an implementation detail of the providing module.

This causes several issues:

- The `order` module becomes coupled to a concrete implementation class.
- The `inventory` module finds it difficult to change its implementation without affecting callers.
- The dependency can violate Spring Modulith's default API package conventions.
- Testing and swapping implementations become harder.

Inject `InventoryManagement` from the base package instead. Spring can still use the internal implementation to fulfill that interface.

## 7. Default Component Scan and Application Class Location

A common mistake is placing the `@SpringBootApplication` class too deep in the package tree:

~~~text
com.acme.shop
├── order
├── inventory
└── bootstrap
    └── ShopApplication.java
~~~

If the application class is at `com.acme.shop.bootstrap`, the default component scan starts from that package and its sub-packages. Sibling packages `order` and `inventory` are not under `bootstrap`, so they may not be scanned.

The common solution is to place the application class in the root package:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
└── bootstrap
~~~

If the application class cannot be moved, you can explicitly declare the scan scope:

~~~java
package com.acme.shop.bootstrap;

@SpringBootApplication(scanBasePackages = "com.acme.shop")
public class ShopApplication {
}
~~~

Specifying a well-scoped root package helps component scanning cover the intended modules. Avoid configuring an overly broad scan across the entire classpath, as it may accidentally register components that do not belong to the application.

## 8. Using Selective @ComponentScan

Spring allows using include filters and exclude filters to customize component scanning. For example, you can exclude a group of classes from scanning:

~~~java
@Configuration(proxyBeanMethods = false)
@ComponentScan(
    basePackages = "com.acme.shop",
    excludeFilters = @ComponentScan.Filter(
        type = FilterType.REGEX,
        pattern = "com\\.acme\\.shop\\.legacy\\..*"
    )
)
class ApplicationComponentConfiguration {
}
~~~

When configuring selective scanning, understand its impact on bean registration:

- Excluded components will not be registered through that scan.
- Excluding a bean does not automatically remove the application module from the package model.
- An excluded bean can still be registered via `@Bean`, `@Import`, or another mechanism.
- If a required bean is excluded from the context, beans depending on it may fail to initialize.

Do not exclude an implementation solely to hide an architectural dependency. If another module needs the behavior, design a public API and configure the bean appropriately.

## 9. Beans Declared with @Bean

Not every Spring bean is discovered via a stereotype annotation. A `@Configuration` class can declare beans through `@Bean` methods:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class InventoryBeanConfiguration {

    @Bean
    InventoryManagement inventoryManagement(
            StockRepository repository) {
        return new InventoryManagementImpl(repository);
    }
}
~~~

Spring registers the return value of a `@Bean` method as a bean. Method parameters can also be dependencies injected by Spring when creating the bean.

`@Bean` is useful when:

- You need to create beans from an external library that lacks stereotype annotations.
- You want explicit control over how a bean is instantiated or configured.
- You need to provide an implementation for a public interface.

Place configuration classes close to the module that owns the bean. If another module needs that bean, the consuming module should depend on the published API type rather than importing the provider's internal configuration.

## 10. @Import and Bean Registration Outside Component Scan

Spring can also register configurations or components via `@Import`:

~~~java
@Configuration(proxyBeanMethods = false)
@Import(InventoryBeanConfiguration.class)
class ShopConfiguration {
}
~~~

`@Import` makes the specified configuration participate in Spring's configuration processing. Thus, a bean can exist in the context even if the package containing the class is outside normal component scanning.

This reinforces the difference between the two models:

- Component scanning is one mechanism for discovering and registering components.
- Bean registration also includes other mechanisms such as `@Bean`, `@Import`, auto-configuration, and registrars.
- Spring Modulith verifies module boundaries based on the package and dependency model; registering a bean outside scanning does not automatically open an internal package into an API.

When encountering a missing bean, inspect both component scanning and explicit bean registration mechanisms.

## 11. Keeping Component Scan Aligned with Module Boundaries

A clear package structure keeps both scanning and architecture easy to understand:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── internal
│   │   └── PlaceOrderService.java
│   └── web
│       └── OrderController.java
├── inventory
│   ├── InventoryManagement.java
│   ├── internal
│   │   ├── InventoryManagementImpl.java
│   │   └── StockRepository.java
│   └── persistence
│       └── JpaStockRepository.java
└── payment
    ├── PaymentManagement.java
    └── internal
        └── PaymentManagementImpl.java
~~~

Modules sit together under the root package so default component scanning can find beans in sub-packages. Within each module:

- APIs are placed in the base package.
- Implementation services, repositories, and adapters are placed in sub-packages.
- Internal beans can still be managed by Spring.
- Other modules only reference published API types.

There is no need to split each module into a separate Spring application context to have Modulith boundaries. A modular monolith typically uses a single application context, while Spring Modulith helps manage logical dependencies between modules.

## 12. Verifying Dependencies and Bean Registration

You can use `ApplicationModules.verify()` to check module dependency rules:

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

This check focuses on module structure and dependencies. It helps detect references reaching into internal packages or disallowed dependencies.

To confirm that Spring actually creates the beans, you can write a context test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.inventory.InventoryManagement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class InventoryBeanRegistrationTests {

    @Autowired
    InventoryManagement inventoryManagement;

    @Test
    void registersInventoryManagementBean() {
        assertThat(inventoryManagement).isNotNull();
    }
}
~~~

The first test checks architecture. The second test checks the context and bean registration. An application can pass architectural verification yet still miss a bean due to misconfigured component scanning; conversely, the context can start up successfully while dependencies between modules still violate conventions.

## 13. Diagnosing When Spring Cannot Inject a Bean

When encountering `NoSuchBeanDefinitionException` or `UnsatisfiedDependencyException`, check in sequence:

1. **Check the application class package.** Does default component scanning start from the common parent package of the modules?
2. **Check the stereotype or registration method.** Does the class have an appropriate `@Component`, `@Service`, or `@Repository`? Or is the bean declared via `@Bean`/`@Import`?
3. **Check the scan scope.** Do `basePackages`, `scanBasePackages`, include filters, and exclude filters cover the component?
4. **Check the injected type.** Does any bean provide the exact type or a compatible implementation?
5. **Check for multiple candidates.** If multiple beans share the same type, disambiguate the candidate using `@Primary`, `@Qualifier`, or redesign the configuration.
6. **Check registration conditions.** Is the bean excluded from the context by a profile, property, or conditional annotation?
7. **Check module boundaries.** If the bean already exists, does the consuming module's dependency go through a published and allowed API?

Bean registration errors and module verification errors are two distinct categories. Identify the category first to choose the right verification tool.

## 14. Common Misconceptions

**Assuming component scan creates application modules.** Modules are identified from package structure and Modulith metadata. Component scanning only discovers components to register beans.

**Assuming beans in the `internal` package are not managed by Spring.** Internal packages can still be scanned and produce beans. The internal convention restricts architectural dependencies from other modules.

**Assuming an injected bean guarantees a valid dependency.** Spring can wire beans successfully even when a dependency reaches into an internal package. Run architectural verification to detect violations.

**Assuming another module must scan the implementation package to inject an interface.** The Spring container needs the implementation bean registered in the context; the consuming module only needs to reference the API interface. Application-level component scanning can find the implementation without requiring the consuming module to import that class.

**Placing the `@SpringBootApplication` class in a deeply nested sub-package.** Default scanning may miss sibling modules. Place the application class in the root package or explicitly declare `scanBasePackages`.

**Assuming every bean comes from component scan.** `@Bean`, `@Import`, auto-configuration, and registrars can also register beans.

**Using `@ComponentScan` to allow cross-module dependencies.** Dependency permissions are managed via module APIs, named interfaces, and dependency configuration; scanning does not replace those rules.

## 15. Checklist for Designing Spring Beans in a Modular Monolith

- [ ] Place the `@SpringBootApplication` class in the application's common root package if possible.
- [ ] Confirm component scanning covers the modules that need to run.
- [ ] Add stereotype annotations or `@Bean` declarations for components that need to be registered.
- [ ] Keep bean implementations and repositories in the owning module's internal packages.
- [ ] Publish interfaces or contracts to be consumed in the base package or a named interface.
- [ ] Use constructor injection to express dependencies clearly.
- [ ] Avoid injecting internal implementations from other modules.
- [ ] Review `@ComponentScan`, `scanBasePackages`, filters, and `@Import` when a bean cannot be found.
- [ ] Run `ApplicationModules.verify()` to check architectural dependencies.
- [ ] Use Spring context tests to confirm beans are registered and injected successfully.

## 16. Conclusion

Spring component scanning and the Spring Modulith application module model work together but have distinct responsibilities. Component scanning along with mechanisms like `@Bean` and `@Import` determine which beans are registered in the Spring context. The Modulith model identifies modules from packages, analyzes dependencies between components, and checks API access.

Place the application class in the root package so default component scanning covers the modules. Use constructor injection to express dependencies and have consuming modules reference the public interfaces of providing modules. Implementation beans can still reside in internal packages and be managed by Spring. Finally, combine `ApplicationModules.verify()` with Spring context tests to verify both architectural boundaries and actual bean instantiation.

## References

- [Spring Boot — Using the `@SpringBootApplication` Annotation](https://docs.spring.io/spring-boot/reference/using/using-the-springbootapplication-annotation.html)
- [Spring Framework — Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
- [Spring Framework — Java-based Container Configuration](https://docs.spring.io/spring-framework/reference/core/beans/java.html)
- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
