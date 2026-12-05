# Avoiding Component Scans That Break Encapsulation Intent

In Spring Boot, component scanning searches for classes annotated with `@Component`, `@Service`, `@Repository`, `@Controller`, and related stereotypes to register them as Spring beans. In Spring Modulith, packages express the boundaries of application modules: the root package contains the exposed API, while subpackages typically contain internal implementation.

These two mechanisms serve two different purposes. Component scanning determines which beans are registered in the `ApplicationContext`; Spring Modulith's module model determines which code is allowed to be referenced from another module. If scan configuration is overly broad or bean lookup is used to directly invoke internal components, the application may still run while creating runtime relationships that contradict encapsulation intent.

In `SPRING_MODULITH_MODULE_MODEL`, business-oriented package organization only pays off when Spring configuration also respects those boundaries. This lesson guides you on placing component scanning in the right location, distinguishing bean discovery from module encapsulation, and keeping inter-module communication going through exposed APIs.

## 1. Component scan and application modules solve two different problems

`@SpringBootApplication` encompasses three main capabilities: Spring Boot configuration, enabling auto-configuration, and activating component scanning. By default, component scanning starts from the package containing the application class and descends into subpackages.

Spring Modulith also uses the application class's package as the starting point for building the module model. Under the default convention, each direct subpackage of the root package is an application module. The module's root package is the default API surface; subpackages such as `internal` are treated as internal.

Example:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryAvailability.java
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
└── order
    └── internal
        └── PlaceOrderService.java
```

In this structure:

- Component scanning starting at `com.example.shop` can discover beans belonging to both `inventory` and `order`, including beans located in `internal` packages.
- Spring Modulith identifies `inventory` and `order` as two separate modules.
- The `order` module may only reference the exposed API of `inventory`; types in `inventory.internal` remain internal according to the module model.

The fact that an internal class is registered as a Spring bean does not automatically turn that class into the module's public API. However, if another module accesses an internal bean by bean name, via `ApplicationContext`, or through an internal implementation type, architectural boundaries can be broken at runtime.

## 2. Placing the application class in the root package

A simple and easy-to-control way of organizing is placing the launcher class in the application's common root package:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

With this placement, default component scanning covers child modules inside `com.example.shop`. Modules can place their beans in the root package or appropriate subpackages without needing to declare a separate `@ComponentScan` for each module.

Avoid placing the application class too deep, for example `com.example.shop.bootstrap`, while `inventory` and `order` are peer packages outside `bootstrap`. Default component scanning from `bootstrap` will not walk upward to find sibling packages. A common hasty fix is widening the scan to `com.example`; that can pull in packages not belonging to the application or components that should not be registered in the context.

If the existing structure forces placing the application class in another package, explicitly identify the packages to scan and verify they actually belong to the application's scope.

## 3. What can an overly broad scan configuration cause?

Suppose the application's root package is `com.example.shop`, but the application class declares:

```java
@SpringBootApplication(scanBasePackages = "com.example")
public class ShopApplication {
}
```

This setting widens component scanning up to `com.example`, including every subpackage underneath, not just the shop's modules. Components in supporting packages, other applications, or internal libraries sharing the namespace can also be registered unexpectedly.

A scan configuration placed inside a module can also inadvertently pull another module's components into its own configuration scope:

```java
package com.example.shop.order;

import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@ComponentScan("com.example.shop.inventory.internal")
class OrderConfiguration {
}
```

`order` now actively scans `inventory`'s internal implementation package. This configuration makes `order` depend on how `inventory` organizes components internally, and can create duplicate beans or multiple beans satisfying the same injection point. When `inventory` changes its structure or switches implementation, `order`'s configuration may also have to change.

Do not use component scanning to pull another module's implementation into the current module. If you need a capability from another module, depend on that module's API and let the owning module register its implementation beans itself.

## 4. Keeping implementations internal, exposing business interfaces

A common organizational pattern is placing the exposed interface in the module's root package and placing the implementation class in the `internal` subpackage.

Public interface of the `inventory` module:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasAvailableStock(String sku, int quantity);
}
```

Implementation class belonging to the module's internals:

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

`DefaultInventoryAvailability` is detected by Spring and registered as a bean via component scanning from the root package. The `order` module only needs to reference the public interface:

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

    void place(String sku, int quantity) {
        if (!inventory.hasAvailableStock(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Continue processing the order.
    }
}
```

Spring injects the matching implementation for the `InventoryAvailability` interface. In source code, `order` depends only on the public API. It does not need to import `DefaultInventoryAvailability` or `InventoryRepository`.

In the example, `InventoryRepository` is assumed to be an internal bean registered by the `inventory` module, such as a Spring Data repository or a custom repository implementation.

In a structure with multiple subpackages, some internal types may require the `public` modifier so other classes inside the same module can use them. Spring Modulith checks access rules between modules, so `public` at the Java level does not mean the type is permitted to be used from another module.

## 5. Placing bean configuration in the module that owns the bean

Not every bean needs to be registered with a stereotype. A module can use `@Configuration` and `@Bean` to instantiate the implementation of an API that the module itself owns:

This is an alternative registration approach to putting `@Service` directly on `DefaultInventoryAvailability` in the previous example. Choose one approach for the same implementation to avoid registering two beans providing `InventoryAvailability`.

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryAvailability;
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

`InventoryConfiguration` lives in the `inventory` module and is responsible for creating the bean for the module's API. Other modules do not need to import this internal configuration. Component scanning from the application package will discover the configuration and register the bean.

If `@Import` is needed, import an intentional configuration within the application scope or a published configuration contract. Avoid directly importing an internal configuration class of another module, because doing so forces the consuming module to know the internal organizational details of the providing module.

## 6. Avoiding service locators and internal bean lookups

Another practice that can blur boundaries is using `ApplicationContext` to retrieve beans by name:

```java
@Service
class PlaceOrderService {

    private final ApplicationContext context;

    PlaceOrderService(ApplicationContext context) {
        this.context = context;
    }

    void place(String sku) {
        Object service = context.getBean("defaultInventoryAvailability");
        // Invoke the service retrieved via dynamic lookup.
    }
}
```

This approach creates a hidden runtime dependency inside a bean-name string. The compiler does not clearly reflect which contract the `order` module needs, and renaming the bean or swapping the implementation can break the execution flow. Dynamic lookup also makes reading and verifying module relationships harder.

Use constructor injection with the public interface:

```java
PlaceOrderService(InventoryAvailability inventory) {
    this.inventory = inventory;
}
```

If choosing an implementation at runtime is truly required, express that selection through an abstraction or registry with an explicit contract placed in the module that owns the corresponding functionality. Do not use `ApplicationContext` as a shortcut to access another module's internal package.

## 7. Distinguishing component scan from module detection

Component scanning and module detection may start from the same root package, yet they are not the same mechanism:

| Mechanism | Responsibility | Typical configuration |
|---|---|---|
| Component scan | Discover Spring stereotype classes and register beans | `@ComponentScan`, `@SpringBootApplication(scanBasePackages = ...)` |
| Module detection | Determine which packages form application modules | Default package convention, `@ApplicationModule`, `spring.modulith.detection-strategy`, `@Modulithic` |

For example, `@Modulithic(additionalPackages = "...")` instructs Spring Modulith to treat additional packages as root packages for module detection. This attribute does not replace `@ComponentScan` and does not automatically register components as Spring beans.

Conversely, adding a package to `scanBasePackages` only expands where Spring searches for components. Doing so does not automatically turn a package into an application module in the Spring Modulith model.

Therefore, when a bean is not created, check component scanning and bean configuration. When a module is not recognized, check the root package, module detection strategy, and package structure. Do not alter one mechanism to try solving an issue belonging to the other mechanism.

## 8. Verifying encapsulation boundaries

You should combine module structure verification with Spring context tests.

### Verifying module structure

Spring Modulith can analyze modules and check references that violate declared boundaries:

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

This check is useful for detecting modules referencing internal types of other modules or violating dependency rules. However, packages in scan configuration strings can be declared as `String` names; therefore, do not assume static dependency verification will catch every case of overly broad bean scanning.

### Verifying wiring via public APIs

A context test can confirm that the API bean is created and injected successfully:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import com.example.shop.inventory.InventoryAvailability;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ModuleWiringTests {

    @Autowired
    InventoryAvailability inventoryAvailability;

    @Test
    void exposesInventoryCapabilityThroughItsApi() {
        assertThat(inventoryAvailability).isNotNull();
    }
}
```

In addition, review all declarations of `@ComponentScan`, `scanBasePackages`, `@Import`, and `ApplicationContext.getBean(...)` calls. Confirm that each scan has only the necessary scope and each consuming module calls through exposed contracts.

## 9. Component scan configuration checklist

- [ ] The `@SpringBootApplication` class resides in the application's common root package.
- [ ] Default component scanning covers the modules belonging to the application.
- [ ] Scanning is not widened to a broader parent namespace without a specific reason.
- [ ] Component scanning is not placed inside one module to scan another module's internal package.
- [ ] Implementation beans are registered in the module that owns them.
- [ ] Consuming modules inject public interfaces or contracts via constructors.
- [ ] Bean names or `ApplicationContext` are not used to access internal implementations.
- [ ] Component scan configuration is distinguished from module detection configuration.
- [ ] `ApplicationModules.verify()` and Spring context tests are executed.

## 10. Conclusion

Component scanning is the mechanism for registering Spring beans; it neither replaces nor automatically alters the module boundaries defined by Spring Modulith. Placing the application class in the root package typically allows scanning modules within the application's scope. Internal beans can still be registered for use by the owning module or to implement public APIs.

Encapsulation intent is preserved when other modules reference only public contracts, while implementations and bean configurations are managed inside the owning module. Avoid overly broad scans, scanning internal packages from consuming modules, and looking up beans by name. Combine `ApplicationModules.verify()` with context tests to verify both architectural structure and runtime wiring.

## References

- [Spring Boot — Using the `@SpringBootApplication` Annotation](https://docs.spring.io/spring-boot/reference/using/using-the-springbootapplication-annotation.html)
- [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
- [Spring Framework — Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
