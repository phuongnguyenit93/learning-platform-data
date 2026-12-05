# Bean Interfaces in the API Package

An application module can expose a Spring bean through an interface located in an API package, while placing the bean implementation class in an `internal` package. Other modules only need to know the interface to inject the bean via constructor; they do not need to import or depend on the implementation class. This keeps the public contract stable and allows the owning module to change the internal implementation.

Spring Modulith recognizes this pattern in the `SpringBean` model. A bean is considered an API bean if the bean's type is public and resides in an API package, or if the bean implements an interface exposed in an API package. Therefore, the implementation class can reside in an internal package while the bean is still considered to provide an API through the public interface.

Within **SPRING_MODULITH_MODULE_MODEL**, this organization combines three mechanisms: `@NamedInterface` defines the package containing the contract, Spring creates the bean from the internal implementation, and `ApplicationModules.verify()` ensures consumers only reference permitted APIs.

## 1. Distinguishing the API Interface from the Spring Bean Implementation

Suppose the `inventory` module provides inventory checking functionality. We want `orders` to invoke that capability without knowing whether `inventory` uses JPA, JDBC, or an external service.

Package organization:

```text
com.acme.shop.inventory
├── api
│   ├── package-info.java
│   └── InventoryOperations.java
└── internal
    ├── InventoryOperationsImpl.java
    └── InventoryRepository.java
```

The two parts have distinct responsibilities:

- `inventory.api` contains the public contract that other modules are allowed to reference.
- `inventory.internal` contains the implementation class, repository, and details owned solely by the `inventory` module.

An interface does not automatically become a Spring bean just because it resides in an API package. Spring requires an implementation registered as a bean, for example via `@Service`, `@Component`, or a `@Bean` method. Consumers inject the interface; Spring finds the bean whose type implements that interface.

## 2. Marking the API Package with NamedInterface

Because `api` is a sub-package of the `inventory` module, it must be published with `@NamedInterface` in `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

If the interface were placed directly in the root package `com.acme.shop.inventory`, the root package is already the default API and no separate named interface is needed. When placing the contract in a sub-package such as `api`, this annotation tells Spring Modulith that the package is exposed.

Declare the public interface in `InventoryOperations.java`:

```java
package com.acme.shop.inventory.api;

public interface InventoryOperations {

    boolean isAvailable(String sku);
}
```

The interface should only describe the behavior consumers need. It should not expose JPA entities, repositories, `EntityManager`, JDBC templates, or data types meaningful only to the implementation.

## 3. Placing the Implementation Bean in the Internal Package

The implementation class resides in `inventory.internal` and is registered as a Spring bean:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.api.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryOperationsImpl implements InventoryOperations {

    private final InventoryRepository repository;

    public InventoryOperationsImpl(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean isAvailable(String sku) {
        return repository.hasAvailableStock(sku);
    }
}
```

`InventoryRepository` also belongs to the internal package:

```java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Repository;

@Repository
class InventoryRepository {

    boolean hasAvailableStock(String sku) {
        // Query the inventory module's data store.
        return true;
    }
}
```

The implementation class is placed in `internal` even though it may be `public`. Java's `public` keyword does not mean the type has become part of the Spring Modulith API. Module-level access is determined by the API package, named interfaces, and module type `CLOSED`/`OPEN`.

In this example, `InventoryOperationsImpl` is a bean registered by `@Service`. The bean implements the `InventoryOperations` interface, and that interface belongs to the `inventory::api` named interface. Spring Modulith can identify the bean as an API bean via the exposed interface.

## 4. Consumers Inject Only the Public Interface

The `orders` module uses the interface without importing the implementation:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.api.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryOperations inventory;

    public OrderPlacement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void place(String sku) {
        if (!inventory.isAvailable(sku)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Continue processing the order placement use case.
    }
}
```

`orders` only knows `InventoryOperations`. Spring dependency injection finds the matching `InventoryOperationsImpl` bean when creating the application context. The consumer does not need to know the class name, repository, or storage technology of `inventory`.

If `orders` directly imports `com.acme.shop.inventory.internal.InventoryOperationsImpl`, the consumer depends on the implementation. When `inventory` is a `CLOSED` module, that dependency violates the boundary even if the implementation class has the `public` modifier.

## 5. Restricting Dependencies with allowedDependencies

To explicitly state that `orders` may only use the `api` named interface of `inventory`, declare in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

The expression `inventory::api` consists of the target module's logical identifier and the named interface name. It allows code in `orders` to reference types belonging to `inventory.api`.

The two declarations have distinct roles:

- `@NamedInterface("api")` publishes the API package of the `inventory` module.
- `allowedDependencies = "inventory::api"` restricts outbound dependencies of the `orders` module to that exact interface.

If `orders` needs another API from `inventory`, the team should publish the appropriate interface and update the allowlist deliberately. Do not add the entire module or open the module merely to keep an old implementation import.

## 6. Why Is an Implementation Bean in Internal Still an API Bean?

Spring Modulith provides the `SpringBean` model to represent beans it discovers in an application module. The `SpringBean.isApiBean()` method returns `true` in two cases:

1. The bean's type is a public type exposed in an API package of the module.
2. The bean implements an interface exposed in an API package of the module.

The second case is precisely the public-interface-and-internal-implementation pattern. `InventoryOperationsImpl` resides in `inventory.internal`, yet it implements `InventoryOperations` belonging to `inventory.api`; therefore, the bean can be recognized as an API bean.

This does not mean the implementation class is placed into the API package or that consumers are allowed to import that class. The contract used by consumers remains `InventoryOperations`; `isApiBean()` describes a bean that provides an API through a public type.

An interface residing in an API package without a registered implementation bean is still an exposed type, but Spring cannot inject a bean that does not exist. Both architectural metadata and application context wiring must be checked.

## 7. Component Scanning and Bean Registration

With a package structure under the application's root package, `@SpringBootApplication` typically activates component scanning for both API and internal packages:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Spring can discover `@Service` and `@Repository` in `com.acme.shop.inventory.internal` and register the corresponding beans. Spring Modulith still treats that package as internal to the `inventory` module; component scanning does not turn a package into an API.

You can register the bean using `@Bean` in an internal configuration class instead of `@Service`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.api.InventoryOperations;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class InventoryBeanConfiguration {

    @Bean
    InventoryOperations inventoryOperations(InventoryRepository repository) {
        return new InventoryOperationsImpl(repository);
    }
}
```

In both approaches, what matters is having a bean implementing the interface and creating that bean within the owning module. The `@NamedInterface` annotation only describes the API package to Spring Modulith; it does not register beans with Spring.

## 8. Inspecting API Beans with ApplicationModule and SpringBean

Spring Modulith lets you list beans in a module and filter beans assignable to a type:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.SpringBean;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule inventory = modules.getModuleByName("inventory")
    .orElseThrow();

var beans = inventory.getSpringBeans(InventoryOperations.class);

beans.forEach(bean -> System.out.println(
    bean.getFullyQualifiedTypeName() + " -> API bean: " + bean.isApiBean()
));
```

`ApplicationModule.getSpringBeans()` returns the Spring beans contained in the module. The `getSpringBeans(InventoryOperations.class)` overload filters beans assignable to the passed-in interface; this overload has been available since Spring Modulith 1.4. `SpringBean.isApiBean()` indicates whether the bean is considered to provide part of the module's API.

You can write tests to guard this pattern:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

import com.acme.shop.ShopApplication;
import com.acme.shop.inventory.api.InventoryOperations;

class InventoryApiBeanTests {

    @Test
    void exposesInventoryOperationsAsAnApiBean() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule inventory = modules.getModuleByName("inventory")
            .orElseThrow();

        var beans = inventory.getSpringBeans(InventoryOperations.class);

        assertThat(beans).hasSize(1);
        assertThat(beans.get(0).isApiBean()).isTrue();
    }

    @Test
    void verifiesModuleBoundaries() {
        modules().verify();
    }

    private ApplicationModules modules() {
        return ApplicationModules.of(ShopApplication.class);
    }
}
```

The first test confirms that the module has a bean implementing the interface and that the bean is recognized as an API bean. The second test runs dependency and module boundary verification. The two checks complement each other: one verifies how Spring Modulith classifies the bean, and the other verifies overall dependencies.

## 9. What Happens When a Consumer Injects the Implementation Directly?

Suppose `orders` changes its constructor to:

```java
public OrderPlacement(InventoryOperationsImpl inventory) {
    this.inventory = inventory;
}
```

The consumer must import the class from `inventory.internal`. If `inventory` is a `CLOSED` module, `ApplicationModules.verify()` detects the internal package access and reports a violation. `allowedDependencies = "inventory::api"` does not grant permission to reference `inventory.internal` either.

Beyond the architectural violation, the consumer becomes coupled to the implementation class. When `inventory` replaces `InventoryOperationsImpl` with another adapter, changes storage, or splits the implementation, `orders` may need to change as well.

If the public interface is kept stable, the implementation can be swapped without the consumer knowing:

```text
orders
  └── injects InventoryOperations
          ▲
          │ implements
inventory.internal.InventoryOperationsImpl
          │
          └── can be replaced with another implementation
```

## 10. Common Pitfalls

- **Placing the interface in an internal package.** Consumers cannot reference it across a closed module's API boundary. Move the contract to the root package or a named interface.
- **Marking an API package without a bean implementation.** Spring may fail to find a bean to inject. Check `@Service`, `@Component`, `@Bean`, and component scanning scope.
- **Placing the implementation in the API package just so consumers can inject it.** This exposes the implementation class and encourages consumers to depend on the concrete type. Keep the implementation in internal and inject the interface.
- **Assuming a public class is always part of the API.** The `public` modifier is only a Java rule. Spring Modulith also considers whether the package is exposed.
- **Assuming `@NamedInterface` creates a Spring bean.** This annotation only exposes the package in the module model; the bean must be registered separately.
- **Injecting the concrete implementation from the consumer.** This creates a dependency on an internal package and can be rejected by `verify()`.
- **Having the interface return internal entity or repository types.** Even if the interface is in an API package, the signature still leaks implementation details. Use DTOs or value types dedicated to the contract.
- **Having multiple beans implement the same interface without clear selection.** Spring may throw `NoUniqueBeanDefinitionException`; use `@Primary`, `@Qualifier`, or expose only one appropriate implementation.
- **Forgetting the allowlist.** If a consumer declares `allowedDependencies`, you must add the exact `module::namedInterface` it uses.

## 11. Workflow for Designing Bean Interfaces in the API Package

When a module needs to provide a Spring bean to other modules, follow these steps:

1. **Identify the public behavior.** Describe the business operation that consumers actually need.
2. **Create the API interface.** Place the interface in the root package or a sub-package annotated with `@NamedInterface`.
3. **Keep signatures stable.** Use only data types belonging to the public contract; do not return internal entities or repositories.
4. **Create the internal implementation.** Place the implementation class in `internal` or an infrastructure package of the owning module.
5. **Register the Spring bean.** Use `@Service`, `@Component`, or `@Bean` so Spring instantiates the implementation.
6. **Inject the interface in the consumer.** The consumer imports and receives the API interface via constructor.
7. **Declare dependencies.** If using an allowlist, add the exact `module::namedInterface` to the consumer's `allowedDependencies`.
8. **Verify the API bean.** Use `getSpringBeans(Interface.class)` and `SpringBean.isApiBean()` to confirm the bean is identified properly.
9. **Run verification and integration tests.** Use `ApplicationModules.verify()` to protect module boundaries and Spring context tests to confirm bean wiring.

## Conclusion

A Spring bean can provide an API through an interface residing in an exposed package, even when its implementation class sits in an `internal` package. Spring Modulith recognizes a bean as an API bean if the bean's type is in an API package or if the bean implements an exposed interface. Publish contracts via the root package or `@NamedInterface`, register the internal implementation as a Spring bean, and have consumers inject the interface via constructor. Use `allowedDependencies` to restrict consumers to the right API, `SpringBean.isApiBean()` to check how beans are classified, and `ApplicationModules.verify()` to guard dependencies between modules.

## References

- [Spring Modulith — Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — SpringBean API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/SpringBean.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
