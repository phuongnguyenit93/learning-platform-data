# Spring Bean Dependencies in an Application

In Spring Boot, a **Spring bean dependency** arises when one bean needs another bean to perform its work. The Spring IoC container creates beans, finds matching beans for each dependency, and wires them into an object graph at application startup.

In a modular monolith, beans are typically organized inside application modules. A bean in the `order` module may need a bean that provides inventory checks from the `inventory` module. When designing this relationship, you need to understand two perspectives simultaneously: dependency injection determines which beans are wired at runtime; module boundaries determine which contracts the consuming module's code is allowed to reference.

In `SPRING_MODULITH_MODULE_MODEL`, Spring bean dependencies are the runtime connections between business components. This lesson covers how to declare dependencies, how Spring resolves matching beans, how to organize dependencies across module APIs, and common issues when wiring.

## 1. What Are Spring Beans and Dependencies?

A Spring bean is an object instantiated, configured, and lifecycle-managed by the Spring IoC container. A bean can be declared using stereotypes such as `@Component`, `@Service`, `@Repository`, `@Controller`, or created by a `@Bean` method inside a `@Configuration` class.

A bean has a dependency when it requires another object to fulfill its responsibility. For example, `PlaceOrderService` needs `InventoryAvailability` to check stock quantities before placing an order:

```java
@Service
class PlaceOrderService {

    private final InventoryAvailability inventoryAvailability;

    PlaceOrderService(InventoryAvailability inventoryAvailability) {
        this.inventoryAvailability = inventoryAvailability;
    }
}
```

In this example:

- `PlaceOrderService` is the bean consuming the dependency.
- `InventoryAvailability` is the dependency the bean needs.
- Spring locates a bean of a matching type and passes it to the constructor when creating `PlaceOrderService`.

Bean dependencies form a runtime wiring graph. If bean A needs bean B, we have the relationship `A → B` in the direction where A uses B.

## 2. Dependency Injection Helps Spring Wire Beans

Dependency Injection (DI) is a pattern where an object receives its dependencies from outside rather than creating them itself. In Spring, the IoC container is responsible for providing dependencies to beans.

Without DI, a service might create the required object itself:

```java
class PlaceOrderService {

    private final InventoryAvailability inventoryAvailability =
            new DefaultInventoryAvailability();
}
```

This approach forces the service to decide both the implementation and how it is instantiated. Swapping implementations, configuring it, or replacing it in tests becomes harder.

With DI, the service declares what it needs:

```java
@Service
class PlaceOrderService {

    private final InventoryAvailability inventoryAvailability;

    PlaceOrderService(InventoryAvailability inventoryAvailability) {
        this.inventoryAvailability = inventoryAvailability;
    }
}
```

Spring takes responsibility for locating and supplying the implementation. The service focuses solely on business logic and the contracts it uses.

## 3. Constructor Injection Is the Recommended Default

Spring supports several ways to inject dependencies: constructor, setter, and field. For required dependencies, constructor injection is generally the clearest and safest choice.

```java
@Service
class PlaceOrderService {

    private final InventoryAvailability inventoryAvailability;
    private final PaymentProcessing paymentProcessing;

    PlaceOrderService(
            InventoryAvailability inventoryAvailability,
            PaymentProcessing paymentProcessing) {
        this.inventoryAvailability = inventoryAvailability;
        this.paymentProcessing = paymentProcessing;
    }
}
```

Key benefits:

- Required dependencies are immediately visible in the constructor.
- Fields can be declared `final`, preventing mutation after object creation.
- The object cannot be created in a state missing required dependencies.
- The service can be instantiated in unit tests by passing mocks or fakes directly.
- The dependency graph is explicit, easy to read, and makes cycles easier to spot.

If a bean has only one constructor, Spring automatically uses that constructor for injection; usually there is no need to place `@Autowired` on a single constructor.

### Setter Injection

Setter injection is better suited for truly optional dependencies or ones that need to be configured after initialization:

```java
@Component
class ReportExporter {

    private AuditWriter auditWriter;

    @Autowired(required = false)
    void setAuditWriter(AuditWriter auditWriter) {
        this.auditWriter = auditWriter;
    }
}
```

`required = false` allows the bean to still be created when no `AuditWriter` is available; in that case, consuming code must handle `auditWriter` being `null`. If a dependency is mandatory, constructor injection expresses the contract more clearly. Setter injection allows the object to exist before the dependency is assigned, so that state must be managed carefully.

### Field Injection

Field injection can be written concisely:

```java
@Service
class PlaceOrderService {

    @Autowired
    private InventoryAvailability inventoryAvailability;
}
```

However, field injection hides dependencies inside the class body, does not support `final`, and requires reflection or a Spring context in unit tests. For business services, prefer constructor injection.

## 4. Registering Beans with Stereotypes

Spring Boot typically scans components starting from the package containing the `@SpringBootApplication` class and its subpackages. Therefore, placing the application class in the root package allows Spring to discover beans across modules.

Example application entry class:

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

The `inventory` module provides an implementation:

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

`@Service` marks the class as a bean candidate. Component scanning discovers the class and registers the bean. Package-private visibility can still be used for the implementation as long as Spring can instantiate the bean; other modules do not need to import this implementation class.

Common stereotypes:

| Annotation | Typical Role |
|---|---|
| `@Component` | General-purpose bean, not belonging to a more specialized stereotype |
| `@Service` | Business logic or application orchestration component |
| `@Repository` | Data access component, which can participate in Spring's exception translation mechanism |
| `@Controller` / `@RestController` | Web request handling component |
| `@Configuration` | Configuration class declaring `@Bean` methods |

## 5. Registering Beans with `@Bean`

When you need control over how an object is created, you can declare a `@Bean` method inside a `@Configuration` class:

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

Spring calls the factory method to create the bean. The parameters of the `@Bean` method are also dependency injection points; the container locates the `InventoryRepository` bean and passes it in when invoking the method.

The method returns the `InventoryAvailability` interface, so consumers can depend on the contract rather than the implementation. Choose one registration approach for a given implementation: either a stereotype on the class or creating the bean via `@Bean`. Registering both can create multiple beans providing the same type and cause ambiguity during injection.

## 6. How Does Spring Find a Matching Bean?

When creating a bean whose constructor accepts a dependency, Spring searches for a bean candidate compatible with the required type. For example:

```java
PlaceOrderService(InventoryAvailability inventoryAvailability) {
    this.inventoryAvailability = inventoryAvailability;
}
```

Spring looks for a bean capable of providing the `InventoryAvailability` type. If there is exactly one matching candidate, the container injects that candidate.

If no candidate is found for a required dependency, context creation fails with a missing bean error, commonly manifested as `NoSuchBeanDefinitionException` or a bean creation error wrapping it.

If multiple candidates match, Spring cannot reliably pick one on its own and may report `NoUniqueBeanDefinitionException`. In that case, you need to designate a default candidate with `@Primary` or specify the candidate with `@Qualifier`.

### Using `@Primary`

```java
@Service
@Primary
class StandardPaymentProcessing implements PaymentProcessing {
    // Default implementation.
}

@Service
class SandboxPaymentProcessing implements PaymentProcessing {
    // Implementation for sandbox.
}
```

When another bean requests `PaymentProcessing` without a qualifier, Spring prefers the candidate annotated with `@Primary`.

### Using `@Qualifier`

```java
@Service
class PaymentAuditService {

    private final PaymentProcessing paymentProcessing;

    PaymentAuditService(
            @Qualifier("sandboxPaymentProcessing")
            PaymentProcessing paymentProcessing) {
        this.paymentProcessing = paymentProcessing;
    }
}
```

`@Qualifier` lets you select a specific bean among multiple candidates. Use qualifiers when the application genuinely needs multiple implementations; if there is only one implementation, avoid adding bean names just to complicate the configuration.

## 7. Bean Dependencies Across Application Module Boundaries

In a modular monolith, a bean in a consuming module should depend on the API published by the providing module. For example, the `inventory` module has an interface in its root package:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasAvailableStock(String sku, int quantity);
}
```

The implementation lives in the internal package `inventory.internal`. The `order` module only imports the interface:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryAvailability inventoryAvailability;

    PlaceOrderService(InventoryAvailability inventoryAvailability) {
        this.inventoryAvailability = inventoryAvailability;
    }
}
```

Spring can inject the bean registered in the `inventory` module, while `order`'s source code depends only on the public contract. The `inventory` module can change its implementation without forcing `order` to import a new internal class.

If the `order` module uses a dependency whitelist, declare it on its root package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

If the contract is placed in the named interface `inventory::spi`, the consumer needs to declare that exact named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

`@NamedInterface` and `allowedDependencies` describe architectural boundaries. They do not register beans on their own. Component scanning or `@Bean` configuration remains responsible for providing the actual beans for dependency injection.

## 8. Bean Dependencies and Module Dependencies Are Not the Same

The two kinds of relationships are related, yet they answer different questions:

| Aspect | Spring bean dependency | Application module dependency |
|---|---|---|
| Scope | Objects managed by Spring | Packages/modules in the application |
| Question | Which bean needs which bean to run? | Which module is allowed to reference which module? |
| How it forms | Constructor, setter, field, or `@Bean` parameter | Type references between packages belonging to modules |
| When observed | When Spring creates and wires beans in the context | When Spring Modulith analyzes the code model |
| Related tools | Spring IoC container, ApplicationContext | `ApplicationModules`, `ApplicationModule`, `verify()` |

For example, `PlaceOrderService` injects `InventoryAvailability`. This is a bean dependency if a matching bean is registered. Because the `InventoryAvailability` interface resides in the `inventory` module, `order`'s code also creates the module dependency `order → inventory`.

If a bean is looked up by string name via `ApplicationContext.getBean("...")`, the runtime relationship may not show up clearly through type imports. This is one reason to prefer constructor injection with interfaces: dependencies are both explicit to Spring and easy to read in the architectural model.

## 9. Optional Dependencies

Not every dependency is mandatory. If a capability is genuinely optional, you can use `Optional<T>` or `ObjectProvider<T>` to express that explicitly.

Example with `Optional`:

```java
@Component
class OrderNotificationService {

    private final Optional<OrderNotifier> notifier;

    OrderNotificationService(Optional<OrderNotifier> notifier) {
        this.notifier = notifier;
    }

    void notifyOrder(String orderId) {
        notifier.ifPresent(bean -> bean.notifyOrder(orderId));
    }
}
```

Example with `ObjectProvider`:

```java
@Component
class OrderNotificationService {

    private final ObjectProvider<OrderNotifier> notifierProvider;

    OrderNotificationService(ObjectProvider<OrderNotifier> notifierProvider) {
        this.notifierProvider = notifierProvider;
    }

    void notifyOrder(String orderId) {
        OrderNotifier notifier = notifierProvider.getIfAvailable();
        if (notifier != null) {
            notifier.notifyOrder(orderId);
        }
    }
}
```

`ObjectProvider` also supports on-demand bean queries and operations such as `getIfAvailable()` or `getIfUnique()`. Use them only when the dependency can genuinely be absent or needs on-demand lookup. If a bean is required, direct constructor injection helps catch missing configuration immediately at startup.

## 10. Lazy Dependencies and Initialization Timing

By default, singleton beans are usually initialized when Spring creates the application context. `@Lazy` can defer bean initialization or dependency resolution until it is actually used:

```java
@Service
class ReportService {

    private final ExpensiveReportGenerator generator;

    ReportService(@Lazy ExpensiveReportGenerator generator) {
        this.generator = generator;
    }
}
```

In this case, Spring can inject a proxy and initialize the target only when the dependency is used. `@Lazy` is useful when initialization is expensive or not always needed.

However, lazy injection does not eliminate the dependency between two beans and does not fix invalid module boundaries. Nor is it an architectural solution for a dependency cycle. Use it for deferring initialization, not for hiding confusing dependency relationships.

## 11. Circular Bean Dependencies

A circular dependency occurs when bean A needs bean B and bean B in turn needs bean A:

```mermaid
flowchart LR
    A["OrderService"] --> B["InventoryService"]
    B --> A
```

Example:

```java
@Service
class OrderService {
    OrderService(InventoryService inventoryService) { }
}

@Service
class InventoryService {
    InventoryService(OrderService orderService) { }
}
```

With constructor injection, Spring cannot create the first bean because its constructor requires the other bean, while the other bean requires the first bean. Startup will fail due to a circular dependency.

You should not rely on circular reference resolution mechanisms to preserve this design. Consider:

- Extracting a shared responsibility into a service or abstraction with clear ownership.
- Inverting the dependency with an appropriate interface if one module only needs to invoke a provided capability.
- Using domain events or application events if one side only needs to react after the other side completes its business operation.
- Moving workflow orchestration into a third application service instead of having two services call back into each other.

Circular bean dependencies are usually a sign to revisit bean responsibilities and may reflect a dependency cycle at the module level.

## 12. Avoid Service Locator and Looking Up Beans by Name

A bean can retrieve a dependency directly from `ApplicationContext`:

```java
@Service
class PlaceOrderService {

    private final ApplicationContext context;

    PlaceOrderService(ApplicationContext context) {
        this.context = context;
    }

    void place(String sku) {
        InventoryAvailability inventory =
                context.getBean("inventoryAvailability", InventoryAvailability.class);
        // Use inventory.
    }
}
```

This turns the dependency into a dynamic lookup by name. Someone reading the constructor cannot see that `PlaceOrderService` needs `InventoryAvailability`; a typo in the bean name only surfaces when that code path executes; and the relationship to the providing module becomes harder to identify.

Prefer declaring dependencies directly:

```java
PlaceOrderService(InventoryAvailability inventory) {
    this.inventory = inventory;
}
```

When selecting among implementations is necessary, use `@Qualifier`, `@Primary`, or an abstraction/registry with a clear contract. `ApplicationContext` should be reserved for infrastructure that genuinely needs container access, rather than being the default way for beans to obtain business collaborators.

## 13. Testing Bean Dependencies

There are two useful levels of testing: unit tests to verify service logic and Spring context tests to verify wiring.

### Unit Tests with Fake Dependencies

With constructor injection, you can instantiate the service directly and pass a fake or mock:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

interface InventoryAvailability {
    boolean hasAvailableStock(String sku, int quantity);
}

class StockAwareOrderService {

    private final InventoryAvailability inventoryAvailability;

    StockAwareOrderService(InventoryAvailability inventoryAvailability) {
        this.inventoryAvailability = inventoryAvailability;
    }

    void place(String sku, int quantity) {
        if (!inventoryAvailability.hasAvailableStock(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}

class PlaceOrderServiceTests {

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        InventoryAvailability inventory = (sku, quantity) -> false;
        StockAwareOrderService service = new StockAwareOrderService(inventory);

        assertThrows(
                IllegalStateException.class,
                () -> service.place("SKU-001", 2)
        );
    }
}
```

This example illustrates replacing a dependency with a fake implementation. In real projects, use interfaces and business logic matching the contract of the service under test.

### Spring Context Tests

To verify that beans are registered and injected successfully:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class InventoryWiringTests {

    @Autowired
    InventoryAvailability inventoryAvailability;

    @Test
    void providesInventoryAvailabilityBean() {
        assertThat(inventoryAvailability).isNotNull();
    }
}
```

This test confirms that the Spring context can provide a bean of type `InventoryAvailability`. It verifies actual bean registration and dependency resolution.

### Checking Module Boundaries

`ApplicationModules.verify()` checks architectural rules between application modules:

```java
@Test
void verifiesModuleDependencies() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

This check complements context tests. `verify()` verifies module dependencies and encapsulation against the model; context tests verify that Spring can create beans and wire dependencies at runtime.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Spring bean dependencies are the same as application module dependencies | Bean dependencies are runtime relationships between objects; module dependencies are architectural relationships between packages/modules. |
| `@Service` automatically creates any dependency required by a constructor | The bean must exist in the context with a matching candidate for Spring to inject. |
| Field injection is always equivalent to constructor injection | Both can inject beans, but constructors express required dependencies more clearly and support `final`. |
| When multiple beans share the same type, Spring always picks the first one | A single candidate or a selection rule such as `@Primary`/`@Qualifier` is required. |
| `@NamedInterface` registers beans | It exposes a package in the module model; beans still require stereotypes or `@Bean`. |
| `@Lazy` removes a dependency | It defers initialization or target resolution, while the dependency relationship still exists. |
| `ObjectProvider` should be used for every dependency | Use it only when the dependency is truly optional or requires on-demand lookup. |
| `ApplicationModules.verify()` validates Spring context wiring | It validates module architecture; context tests are needed to confirm bean registration and injection. |
| `ApplicationContext.getBean()` can replace constructor injection for services | Dynamic lookups hide dependencies and make coupling harder to read and test. |

## 15. Spring Bean Dependency Design Checklist

- [ ] Identify which bean owns the business responsibility and which beans are collaborators.
- [ ] Declare required dependencies via constructors.
- [ ] Use business interfaces instead of depending on concrete implementations when appropriate.
- [ ] Register beans via stereotypes or `@Bean` in the owning module.
- [ ] Place component scanning at the appropriate root package of the application.
- [ ] Use `@Primary` or `@Qualifier` when multiple beans share the same type.
- [ ] Use `Optional` or `ObjectProvider` only for genuinely optional dependencies.
- [ ] Use `@Lazy` to defer initialization, not to mask dependency cycles.
- [ ] Avoid circular dependencies and service locators in business services.
- [ ] Keep cross-module dependencies going through exposed API packages or named interfaces.
- [ ] Declare `allowedDependencies` when the project requires a module dependency whitelist.
- [ ] Combine unit tests, Spring context tests, and `ApplicationModules.verify()`.

## 16. Conclusion

Spring bean dependencies describe how one bean needs another bean to do its work. The Spring IoC container manages bean creation and Dependency Injection wires them together. Constructor injection makes required dependencies explicit, easy to test, and easy to analyze; `@Qualifier`, `@Primary`, `Optional`, and `ObjectProvider` support bean selection or optional dependency cases.

In a modular monolith, bean dependencies should respect module boundaries. Beans in a consuming module should depend on APIs or named interfaces published by the providing module, while implementations and bean registration remain the responsibility of the owning module. Distinguish module checks via `ApplicationModules.verify()` from wiring checks via Spring context tests to safeguard both architecture and runtime behavior.

## References

- [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html)
- [Spring Framework — Annotation-based Container Configuration](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config.html)
- [Spring Framework — Java-based Container Configuration](https://docs.spring.io/spring-framework/reference/core/beans/java.html)
- [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
