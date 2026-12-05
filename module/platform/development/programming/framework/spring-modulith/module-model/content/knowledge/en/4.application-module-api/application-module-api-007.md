# Distinguishing Module Metadata from Bean Instances

In a Spring Boot application using Spring Modulith, the terms "module" and "bean" refer to two different aspects. An **application module** is an architectural boundary used to group source code by business responsibility. A **Spring bean** is an object created and managed by the Spring IoC container at runtime.

Spring Modulith describes a module using metadata such as its root package, display name, public API, and dependency relationships. The Spring container manages object instances such as `OrderService`, `ProductCatalog`, or `StockRepository`. Metadata describes the application structure; bean instances perform the work when the application runs.

## 1. An Application Module Is an Architectural Model

Suppose a sales application has the modules `catalog`, `orders`, and `inventory`:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductCatalogService.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderService.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockService.java
```

Spring Modulith analyzes the package structure to identify application modules. Each module represents a part of the application, with its own base package and API boundary. The `orders` module, for example, owns source code under `com.example.shop.orders` and can expose `OrderManagement` for other modules to use.

You can declare module metadata in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = {"catalog", "inventory"}
)
package com.example.shop.orders;
```

`@ApplicationModule` supplies information and rules to the architectural model. This annotation is not `@Component` or `@Service`, so it does not instruct Spring to create a bean object representing the `orders` module.

Similarly, `@NamedInterface` can mark a package as an exposed API. That annotation defines an access boundary at the architectural level; it does not create a bean or a proxy object representing the API.

## 2. A Bean Instance Is a Runtime Object Managed by Spring

A Spring bean is an object managed by the Spring IoC container. Beans are typically registered via stereotypes such as `@Component`, `@Service`, `@Repository`, `@Controller`, or via `@Bean` methods in a `@Configuration` class.

For example, the `orders` module has a service:

```java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    // Order processing operations
}
```

When Spring initializes the application context and discovers this bean definition, the container creates or provides a bean instance of `OrderService`, while injecting the `OrderRepository` dependency as configured. By default, beans have singleton scope, so the container typically manages one instance per bean definition within an application context. If a different scope is declared, the lifecycle and instance count may differ.

Beans can also be registered using a `@Bean` method:

```java
@Configuration
class OrderConfiguration {

    @Bean
    OrderPolicy orderPolicy() {
        return new OrderPolicy();
    }
}
```

In this example, `OrderPolicy` is the type of the created object; `orderPolicy` is the default bean name derived from the method name; the object returned from the method is the bean instance managed by Spring.

## 3. A Module Can Contain Many Beans and Many Class Types

An application module boundary does not correspond one-to-one with a bean instance. A business module typically contains multiple collaborating beans alongside non-bean data types.

For example, the `orders` module might contain:

| Component | Role | Must It Be a Spring Bean? |
|---|---|---|
| `OrderService` | Orchestrates order business logic | Usually yes, if registered with Spring |
| `OrderRepository` | Accesses order data | Can be a bean, e.g., a repository created by Spring Data |
| `Order` | Data model or entity | Not necessarily |
| `CreateOrderCommand` | Input data for a use case | Usually no |
| `OrderStatus` | Enum for order status | No |
| `OrderConfiguration` | Configures the module's beans | The configuration class itself is typically a bean if registered by Spring; `@Bean` methods create additional beans |

Classes such as entities, DTOs, enums, and value objects still belong to the module's source code even though Spring does not manage them as beans. Therefore, counting beans does not tell you how many source components a module has or where the module's business boundaries lie.

Conversely, a module might have only a few beans and still be a complete application module if it has clear business responsibilities and boundaries. Module boundaries are designed around responsibilities and dependencies, not around the number of runtime objects.

## 4. Module Metadata Is Not a Bean Representing the Module

When creating the model with Spring Modulith:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules` is the model containing the discovered application modules. Each `ApplicationModule` describes a module in the application structure. These are model objects from the Spring Modulith library, not business beans automatically registered by Spring in the application context.

You can visualize the difference as follows:

```text
Architecture analysis                       Running application
---------------------                       -------------------
ApplicationModules                          Spring ApplicationContext
       |                                               |
       v                                               v
ApplicationModule                              Bean instances
       |                                      +---------+---------+
       v                                      |         |         |
Base package, API, dependencies            OrderService  Repository  OrderPolicy
```

The left side answers which modules exist and the architectural relationships between them. The right side consists of runtime objects managed by the Spring container. The model on the left can be constructed to verify structure without starting the entire application context or instantiating the business beans on the right.

## 5. Verifying Metadata and Verifying Beans Are Two Different Tasks

You can verify module structure with an architecture test:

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

This test analyzes the source code structure starting from the root package and checks the module rules enforced by Spring Modulith, such as inter-module dependencies or access to internal packages. It is not a test of whether `OrderService` has been instantiated as a bean by Spring.

If you need to verify that a bean is registered in the Spring context, use an appropriate Spring test, such as `@SpringBootTest` or a narrow context test:

```java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class OrderServiceContextTests {

    @Autowired
    ApplicationContext context;

    @Test
    void registersOrderServiceBean() {
        assertNotNull(context.getBean(OrderService.class));
    }
}
```

The second test starts the Spring context to retrieve the bean from the container. It answers questions about configuration and runtime lifecycle, whereas `ApplicationModules.verify()` answers questions about module architecture. One test can pass while the other fails, because the two tests verify different conditions.

## 6. Relationship Between Module Dependencies and Bean Dependencies

When `OrderService` uses `ProductCatalog`, the runtime object graph may contain an `OrderService` bean referencing the bean that provides catalog functionality. At the architectural level, `orders` source code referencing the `catalog` API creates a dependency relationship between the two application modules.

```text
Application module:
orders  -------------------->  catalog

Runtime bean graph:
OrderService instance  ----->  ProductCatalog bean instance
```

The two relationships are related but not identical. A module relationship describes the allowed direction of dependency in the design. A bean relationship describes objects wired together in the Spring context via dependency injection or another mechanism.

For example, `allowedDependencies` in `@ApplicationModule` is a metadata rule restricting which modules `orders` is allowed to depend on. It does not perform dependency injection itself, instantiate `ProductCatalog`, or replace bean configuration. Injection still requires valid Spring bean definitions and wiring mechanisms.

If a module has multiple beans, beans within the same module can call one another without introducing another module dependency. When a bean uses a type belonging to another module, that relationship must adhere to the public API and dependency rules declared by the architecture.

## 7. Applying Both Concepts Properly in Practice

When designing a Spring Modulith application, start from business modules: define the root package, public API, internal implementation, and allowed target modules. Use metadata such as `@ApplicationModule` and `@NamedInterface` to describe boundaries, then use `ApplicationModules.verify()` to check the structure.

Next, within each module, determine which components need to be managed by Spring. Register services, repositories, adapters, and appropriate configurations as beans; keep entities, DTOs, enums, and plain Java data types as ordinary objects when they do not require container-managed lifecycles.

| Question | Concept to Examine |
|---|---|
| Which package and boundary does this business area belong to? | Application module metadata |
| Which module is allowed to depend on which module? | Module dependencies and architectural rules |
| Which objects are created and injected by Spring? | Bean definitions and bean instances |
| Is the service registered in the application context? | Spring context tests |
| Are package boundaries being violated? | `ApplicationModules.verify()` |

Keeping these two perspectives separate prevents looking for a dedicated bean representing every module or assuming every class in a module is a bean. Spring Modulith describes the structure and rules of the application; the Spring IoC container manages the objects required for the application to execute business logic.
