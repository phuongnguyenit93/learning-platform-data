# Inspecting Bean Dependencies with a Practical Example

In a modular monolith, Spring beans are often how one module provides functionality to another. For example, `orders` needs to look up products from `catalog`; `OrderService` can inject a bean implementing the `ProductCatalog` contract. As the number of bean dependencies grows, we need to know which bean creates the relationship, which module is the target, and whether that relationship is pulling too much implementation into the consuming module.

Spring Modulith provides two perspectives for investigation:

- `ApplicationModule.getSpringBeans()` shows the Spring bean types belonging to a module along with metadata such as whether a bean is considered an API bean.
- `ApplicationModule.getDirectDependencies(...)` together with `ApplicationModuleDependency` shows the actual dependency relationships between modules, including source type, target type, and dependency type.

These two perspectives complement each other. The bean list shows which components a module contains; the dependency model shows which components are referencing other modules.

## 1. Example: orders Uses a Bean from catalog

Suppose the shop application has the package tree:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   ├── ProductView.java
│   └── internal
│       ├── DefaultProductCatalog.java
│       └── ProductRepository.java
└── orders
    └── internal
        └── OrderService.java
```

The `catalog` module publishes a product lookup contract:

```java
package com.example.shop.catalog;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductView> findBySku(String sku);
}
```

The return data type also resides in the API package:

```java
package com.example.shop.catalog;

import java.math.BigDecimal;

public record ProductView(String sku, String name, BigDecimal price) {
}
```

The implementation is kept in the internal package:

```java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.ProductCatalog;
import com.example.shop.catalog.ProductView;
import org.springframework.stereotype.Service;

import java.util.Optional;

@Service
class DefaultProductCatalog implements ProductCatalog {

    private final ProductRepository repository;

    DefaultProductCatalog(ProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<ProductView> findBySku(String sku) {
        return repository.findBySku(sku)
                .map(product -> new ProductView(
                        product.getSku(), product.getName(), product.getPrice()));
    }
}
```

The `orders` module injects the `ProductCatalog` contract:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ProductCatalog productCatalog;

    OrderService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }

    void validateProduct(String sku) {
        var product = productCatalog.findBySku(sku)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        // Continue processing the order using public data.
    }
}
```

Here, `OrderService` is the source bean in the `orders` module; `DefaultProductCatalog` is the implementation bean in the `catalog` module; `ProductCatalog` is the contract type that `orders` references.

## 2. Building the Application Module Model

First, build the model from the Spring Boot application class:

```java
package com.example.shop;

import com.example.shop.catalog.ProductCatalog;
import com.example.shop.orders.internal.OrderService;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Find the modules owning the types to inspect:

```java
var orders = modules.getModuleByType(OrderService.class)
        .orElseThrow(() -> new IllegalStateException("orders module not found"));

var catalog = modules.getModuleByType(ProductCatalog.class)
        .orElseThrow(() -> new IllegalStateException("catalog module not found"));
```

`getModuleByType(Class<?>)` returns the module containing the passed-in type. We use it to identify the source and target modules before inspecting beans or dependencies.

## 3. Listing Spring Beans in Each Module

`ApplicationModule.getSpringBeans()` returns the list of `SpringBean`s belonging to the module. `SpringBean` is a model of a **bean type**, not a running instance in `ApplicationContext`.

```java
import org.springframework.modulith.core.SpringBean;

System.out.println("Beans in orders:");
for (SpringBean bean : orders.getSpringBeans()) {
    System.out.printf("%s, apiBean=%s%n",
            bean.getFullyQualifiedTypeName(),
            bean.isApiBean());
}

System.out.println("Beans in catalog:");
for (SpringBean bean : catalog.getSpringBeans()) {
    System.out.printf("%s, apiBean=%s%n",
            bean.getFullyQualifiedTypeName(),
            bean.isApiBean());
}
```

Notable methods on `SpringBean`:

| Method | Meaning |
|---|---|
| `getFullyQualifiedTypeName()` | Fully qualified name of the bean type |
| `getType()` | `JavaClass` representing the bean type in the ArchUnit model |
| `isApiBean()` | Bean is considered an API bean if its public type belongs to an API package or the implementation fulfills an exposed API interface |
| `isAssignableTo(Class<?>)` | Checks whether the bean is assignable to the passed-in type |
| `getInterfacesWithinModule()` | Interfaces implemented by the bean that reside in the same application module |

In the example, `DefaultProductCatalog` resides in `catalog.internal`, yet it implements the public interface `ProductCatalog`. Therefore, `SpringBean.isApiBean()` can treat this implementation as an API bean via the interface it implements. That does not mean consumers should directly import the implementation class.

## 4. Finding Beans Implementing a Specific API

The `getSpringBeans(Class<?>)` overload returns beans whose type is assignable to the passed-in type. This is a useful way to find implementations of an interface:

```java
var productCatalogBeans = catalog.getSpringBeans(ProductCatalog.class);

for (SpringBean bean : productCatalogBeans) {
    System.out.printf("Provider: %s, apiBean=%s%n",
            bean.getFullyQualifiedTypeName(),
            bean.isApiBean());
}
```

With the example above, the list can contain `DefaultProductCatalog`, because this class implements `ProductCatalog`.

This method helps answer the question: which bean types in the `catalog` module can provide the `ProductCatalog` contract? It does not return Spring bean names, qualifiers, active profiles, or the actual instance selected when the application runs.

## 5. Querying Bean Dependencies Between Modules

The bean list does not show injection relationships. To find dependencies between modules, use `getDirectDependencies(...)` and filter by `DependencyType.USES_COMPONENT`:

```java
import org.springframework.modulith.core.ApplicationModuleDependency;
import org.springframework.modulith.core.DependencyType;

var beanDependencies = orders.getDirectDependencies(
        modules, DependencyType.USES_COMPONENT);

for (ApplicationModuleDependency dependency : beanDependencies.stream().toList()) {
    System.out.printf(
            "%s --[%s]--> %s (module: %s)%n",
            dependency.getSourceType().getName(),
            dependency.getDependencyType(),
            dependency.getTargetType().getName(),
            dependency.getTargetModule().getDisplayName());
}
```

For the example of `OrderService` injecting `ProductCatalog`, the illustrative output looks like:

```text
com.example.shop.orders.internal.OrderService
  --[USES_COMPONENT]-->
com.example.shop.catalog.ProductCatalog
  (module: Catalog)
```

`ApplicationModuleDependency` provides the following information:

- `getSourceType()`: the type creating the dependency, in this example `OrderService`.
- `getTargetType()`: the referenced type, in this example `ProductCatalog`.
- `getTargetModule()`: the module owning the target type, in this example `catalog`.
- `getDependencyType()`: the dependency kind, in this example `USES_COMPONENT`.

A module can have multiple bean dependencies on the same target module. Therefore, iterate through each dependency if you need to find the specific source bean and target type; `uniqueModules()` is only appropriate when you want a deduplicated list of target modules.

## 6. Distinguishing USES_COMPONENT from Other Dependencies

Spring Modulith classifies module relationships using `DependencyType`:

| Type | Meaning | Is it a bean dependency? |
|---|---|---|
| `USES_COMPONENT` | Source module depends on a component of the target module; the target module needs to be bootstrapped to run the source module | Yes |
| `EVENT_LISTENER` | Source module declares a listener for an event published by the target module | Not component injection |
| `ENTITY` | Source module references an entity of the target module | Not necessarily |
| `DEFAULT` | General dependency type not belonging to the specialized groups above | Should not be assumed to be bean injection |

When the goal is inspecting bean dependencies, filtering by `USES_COMPONENT` focuses on component relationships. If you want to see all direct dependency types of a module, call `getDirectDependencies(modules)` without passing a filter.

An important distinction is that `EVENT_LISTENER` does not require the event-publishing module to be bootstrapped just to run the listener module. Conversely, `USES_COMPONENT` indicates a component dependency requiring the target module to be present when bootstrapping the source module.

## 7. Combining Bean Inventory and Dependencies to Find Coupling

We can combine the two APIs to inspect relationships more thoroughly:

```java
var dependencies = orders.getDirectDependencies(
        modules, DependencyType.USES_COMPONENT);

for (var dependency : dependencies.stream().toList()) {
    String sourceName = dependency.getSourceType().getName();
    String targetName = dependency.getTargetType().getName();

    var targetModule = dependency.getTargetModule();
    var targetBeans = targetModule.getSpringBeans();

    System.out.printf("Source bean type: %s%n", sourceName);
    System.out.printf("Target contract/type: %s%n", targetName);
    System.out.printf("Target module: %s%n", targetModule.getDisplayName());

    targetBeans.stream()
            .filter(bean -> bean.getFullyQualifiedTypeName().equals(targetName))
            .forEach(bean -> System.out.printf(
                    "Matching bean type: %s, apiBean=%s%n",
                    bean.getFullyQualifiedTypeName(),
                    bean.isApiBean()));
}
```

In some cases, the dependency's target type is an interface, while the bean implementing the interface has a different class name. In that case, use `targetModule.getSpringBeans(ProductCatalog.class)` or `SpringBean.isAssignableTo(ProductCatalog.class)` to find implementations assignable to the contract, rather than comparing exact type names.

Example:

```java
catalog.getSpringBeans(ProductCatalog.class).forEach(bean ->
        System.out.printf("Implementation: %s%n",
                bean.getFullyQualifiedTypeName()));
```

This lets us trace the path from the source bean, through the contract it injects, to the bean types in the target module capable of providing that contract.

## 8. Using the Dependency Model to Evaluate Coupling

A dependency on a public API bean is normally a valid integration pattern. However, the count and breadth of bean dependencies can indicate how tightly coupled two modules are.

For example, if `orders` injects many different components from `inventory`:

```text
orders
 ├── StockAvailability
 ├── StockReservation
 ├── WarehouseConfiguration
 ├── InventoryAdminService
 └── StockRepository
```

Ask these questions:

1. Does `orders` truly need all of these capabilities?
2. Are any of the types in an internal package or persistence details?
3. Are multiple beans expressing a single use case that could be consolidated behind a more cohesive business API?
4. Would some interactions fit a one-way business event better than synchronous component calls?
5. Are the dependencies creating cycles or making the allow-list overly broad?

Do not evaluate coupling solely by bean count. A module may need several specialized components because they represent distinct use cases. What matters is whether the consumer depends on stable, meaningful contracts owned by the target module.

Spring Modulith also notes that if a module needs too many beans from another module, it is often a sign of high coupling. Teams should review which dependencies can be replaced by domain events when business semantics allow.

## 9. Verifying Actual Wiring with ApplicationModuleTest

`ApplicationModules` and `SpringBean` describe the static model derived from code. They do not boot a Spring `ApplicationContext` and do not confirm which bean instance is selected when `@Primary`, `@Qualifier`, profiles, or conditional configurations apply.

To verify actual wiring, use `@ApplicationModuleTest`. For example, testing the `orders` module in the default `STANDALONE` mode bootstraps only the current module. If `OrderService` requires `ProductCatalog` from `catalog`, the test can mock the external contract:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderIntegrationTests {

    @MockitoBean
    ProductCatalog productCatalog;

    @Autowired
    OrderService orderService;

    @Test
    void startsOrdersModuleWithCatalogContractMocked() {
        // Test the orders use case with the catalog contract replaced by a mock.
    }
}
```

Spring Boot creates a mock bean for `ProductCatalog` in the application context bootstrapped for the test. This keeps the test focused on the `orders` module while external contracts are explicitly controlled.

## 10. Choosing the Right Bootstrap Mode

If you want to use real beans from dependent modules, you can choose another bootstrap mode:

| Mode | Bootstrap scope |
|---|---|
| `STANDALONE` | Only the module under test; this is the default |
| `DIRECT_DEPENDENCIES` | The module under test and modules it directly depends on |
| `ALL_DEPENDENCIES` | The module under test and the entire transitive dependency tree |

For example, if you want to test `orders` together with the modules it directly depends on:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderIntegrationTests {

    // Real beans of orders and direct dependencies are bootstrapped.
}
```

Choose the mode according to the test's goal. If testing `orders` behavior in isolation, mocking external target beans usually keeps tests more independent. If the goal is testing real integration between `orders` and `catalog`, you can bootstrap the necessary dependencies.

If a module has so many cross-module bean references that tests only run when expanding bootstrap very broadly, revisit the dependency design. Do not automatically pick `ALL_DEPENDENCIES` merely to mask high coupling.

## 11. Distinguishing Verification Operations

| Operation | Which question does it answer? | Does it boot the Spring context? |
|---|---|---|
| `module.getSpringBeans()` | Which Spring bean types does the module contain? | No |
| `module.getSpringBeans(SomeType.class)` | Which bean types in the module are assignable to this contract? | No |
| `module.getDirectDependencies(modules, USES_COMPONENT)` | Which direct component dependencies does the module have? | No |
| `ApplicationModules.verify()` | Do dependencies adhere to module architecture rules? | No |
| `@ApplicationModuleTest` | Can beans in the module instantiate and wire within the chosen bootstrap scope? | Yes |

Distinguishing these steps prevents overreaching conclusions. A dependency detected in the model does not prove the runtime bean was instantiated successfully; conversely, an application context starting up successfully does not prove all dependencies go through appropriate architectural APIs.

## 12. Workflow for Inspecting Bean Dependencies

When reviewing a module's bean dependencies, follow this sequence:

1. Build `ApplicationModules` from the Spring Boot application class.
2. Find the source and target modules using `getModuleByType()`.
3. Iterate `getSpringBeans()` to see the bean types in each module.
4. Use `isApiBean()` to see which beans are recognized as API beans.
5. Call `getDirectDependencies(modules, DependencyType.USES_COMPONENT)` to retrieve direct component dependencies.
6. Read the source type, target type, and target module of each dependency.
7. Use `getSpringBeans(TargetContract.class)` to find beans in the target module that can implement the contract.
8. Run `ApplicationModules.verify()` to check boundaries, allow-lists, and module cycles.
9. Use `@ApplicationModuleTest` to confirm actual wiring; mock out-of-module dependencies or choose an appropriate bootstrap mode.
10. If a module depends on too many external beans, review the API, use case ownership, and possibilities for communicating via domain events.

References: [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html), [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html), [ApplicationModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html), [SpringBean Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/SpringBean.html), [ApplicationModuleDependency Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html), [DependencyType Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html).
