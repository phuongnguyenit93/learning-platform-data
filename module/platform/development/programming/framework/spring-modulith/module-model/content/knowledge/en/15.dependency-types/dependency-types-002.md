# How Are Class Dependencies Captured?

This lesson belongs to the **Dependency types** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith builds a model of the application modules in a Spring Boot application to clarify which module uses which types and contracts owned by another module. To do this, the framework first needs to collect dependency relationships at the class level and then map them to relationships between modules.

This collection is based on analyzing the compiled source structure through ArchUnit. Therefore, a dependency is not just a method call at runtime. A class can depend on another class through field types, parameters, return types, inheritance, annotations, or other bytecode references.

## 1. From Class Dependencies to Module Dependencies

Suppose a sales application has two modules:

~~~text
com.acme.shop
├── order
│   └── internal
│       └── PlaceOrderHandler.java
└── inventory
    └── availability
        └── StockAvailability.java
~~~

The inventory module exposes a contract:

~~~java
package com.acme.shop.inventory.availability;

public interface StockAvailability {

    boolean isAvailable(String productCode, int quantity);
}
~~~

A class in the order module uses that contract:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.availability.StockAvailability;

class PlaceOrderHandler {

    private final StockAvailability availability;

    PlaceOrderHandler(StockAvailability availability) {
        this.availability = availability;
    }

    boolean canPlace(String productCode, int quantity) {
        return availability.isAvailable(productCode, quantity);
    }
}
~~~

At the class level, `PlaceOrderHandler` depends on `StockAvailability`. At the module level, Spring Modulith maps that relationship to:

~~~text
order  ─────────>  inventory
        StockAvailability
~~~

The arrow points from the module containing the consuming class to the module owning the referenced class. A module can create multiple class dependencies to different classes; these relationships form the dependency graph between application modules.

## 2. How Does Spring Modulith Collect Dependencies?

When calling:

~~~java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

Spring Modulith uses the application class as the starting point, discovers modules based on the package structure, and analyzes the classes within the application scope. The source analysis part is backed by ArchUnit.

You can visualize the process as follows:

~~~text
Application class and package structure
               |
               v
     Discover application modules
               |
               v
     Import Java class model
          with ArchUnit
               |
               v
      Collect class dependencies
       (source type -> target type)
               |
               v
     Determine module owning each type
               |
               v
      Aggregate module dependencies
               |
               v
     Verify architectural rules
~~~

ArchUnit reads information from the bytecode of the imported classes to build a model of types, members, and relationships between them. Spring Modulith uses that model to determine which class dependencies connect two application modules.

This process is static structural analysis. It does not need to start the entire Spring Boot application to observe individual requests or actual execution flows.

## 3. Which Relationships Create a Class Dependency?

According to ArchUnit's dependency model, a class can depend on another class through many kinds of relationships.

| Reference Kind | Example | Meaning |
|---|---|---|
| Field access | Reading or writing a field of another class. | The consuming class accesses state declared by the other class. |
| Method call | Calling a method of another class. | The consuming class invokes behavior provided by the other class. |
| Constructor call | Creating an instance of another class. | The consuming class instantiates the other type. |
| Inheritance | `extends BaseOrder`. | The class depends on its superclass. |
| Interface implementation | `implements StockAvailability`. | The class depends on the interface contract. |
| Field type | `private StockAvailability availability;`. | The field type references another class or interface. |
| Parameter/return type | A method accepts or returns `CustomerProfile`. | The method signature depends on that type. |
| Generic type | `List<CustomerProfile>`. | The generic signature references the element type. |
| Annotation | `@Transactional` or an annotation with an attribute of another type. | The annotation type or the type used in the annotation attribute is referenced. |
| Throws/catch | `throws PaymentFailedException`. | The class references the exception type. |
| Class literal/instanceof | `PaymentEvent.class`, `value instanceof PaymentEvent`. | The source code directly references that type. |

This list shows that class dependencies are broader than method calls. A class can depend on another type right in a field declaration, method signature, generic signature, or annotation, even without calling any method on that type.

## 4. Field, Parameter, and Return Types Are Recorded

For example, the order module uses three types from different modules:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.customer.CustomerProfile;
import com.acme.shop.inventory.availability.StockAvailability;
import com.acme.shop.payment.PaymentReceipt;

class PlaceOrderHandler {

    private final StockAvailability availability;

    PlaceOrderHandler(StockAvailability availability) {
        this.availability = availability;
    }

    PaymentReceipt placeOrder(CustomerProfile customer) {
        if (!availability.isAvailable("SKU-1", 1)) {
            throw new IllegalStateException("Out of stock");
        }

        return new PaymentReceipt("TX-100", "PENDING");
    }
}
~~~

In the example:

- The `availability` field creates a reference to `StockAvailability`.
- The constructor parameter also references `StockAvailability`.
- The `customer` method parameter references `CustomerProfile`.
- The return type `PaymentReceipt` references a type in the payment module.

These relationships can give rise to dependencies from order to inventory, customer, and payment. If a type appears in multiple places, the model can still record multiple corresponding class dependency details.

Importantly, dependencies are captured from structural declarations and bytecode, regardless of whether a variable is read during a specific runtime execution.

## 5. Method Calls and Field Accesses Are Also Captured

In addition to types in signatures, ArchUnit also analyzes accesses to members of other classes.

Example:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.StockRepository;

class InventoryInspector {

    private final StockRepository repository;

    InventoryInspector(StockRepository repository) {
        this.repository = repository;
    }

    int availableQuantity(String productCode) {
        return repository.findQuantity(productCode);
    }
}
~~~

The code can create references at multiple levels:

- The field type and constructor parameter type are `StockRepository`.
- The method body invokes `findQuantity` on the repository.
- The return type of `findQuantity` can create an additional reference if it belongs to another module.

A dependency does not necessarily correspond to a single import line. A class dependency can be formed from multiple locations within the same class.

## 6. An Import Does Not Equal an Actual Dependency

An `import` statement helps the Java compiler resolve type names. An unused import on its own does not necessarily create a dependency relationship in bytecode.

Example:

~~~java
import com.acme.shop.payment.PaymentReceipt;

class OrderFormatter {

    String format(String orderId) {
        return "Order " + orderId;
    }
}
~~~

If `PaymentReceipt` is not used in any declaration or operation, the import line alone is not enough to conclude that the class depends on that type.

Conversely, a type can be referenced without an explicit import, for instance by using its fully qualified name:

~~~java
class OrderFormatter {

    com.acme.shop.payment.PaymentReceipt receipt;
}
~~~

In this case, the field type creates a type reference even without a separate import line.

Therefore, when investigating dependencies, look for actual type references and operations in the source code or bytecode rather than just counting import statements.

## 7. From Source Type and Target Type to ApplicationModuleDependency

ArchUnit describes a class dependency by a source class and a target class. Spring Modulith uses this information to create relationships between application modules.

In the Spring Modulith API, `ApplicationModuleDependency` provides the primary information:

| Method | Returns |
|---|---|
| `getSourceType()` | The Java type that creates the dependency. |
| `getTargetType()` | The Java type being referenced. |
| `getTargetModule()` | The application module that owns the target type. |
| `getDependencyType()` | The classified dependency type. |

For example, you can iterate over the direct dependencies of the order module:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule order = modules.getModuleByName("order")
        .orElseThrow();

order.getDirectDependencies(modules)
        .stream()
        .forEach(dependency -> System.out.printf(
                "%s -> %s [%s]%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName(),
                dependency.getDependencyType()
        ));
~~~

The output helps trace from a module dependency edge back to the specific pair of classes that created it. This is useful information when verification reports that module A depends on module B and the team needs to locate where the relationship originates.

## 8. DependencyType Classifies Relationships at the Module Level

Spring Modulith does not only record which module depends on which module. It also classifies certain relationships using `DependencyType`.

| Type | Meaning |
|---|---|
| `DEFAULT` | A regular dependency inferred from references between types. |
| `ENTITY` | A module references an entity belonging to another module. |
| `EVENT_LISTENER` | A module declares a listener for an event published by another module. |
| `USES_COMPONENT` | A module depends on a component of another module; the used module needs to be bootstrapped to run the consuming module. |

For example, a listener in the payment module receives an event published by order:

~~~java
package com.acme.shop.payment;

import com.acme.shop.order.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedHandler {

    @EventListener
    void on(OrderConfirmed event) {
        // Trigger payment processing after the order is confirmed.
    }
}
~~~

The listener relationship can be classified as `EVENT_LISTENER`. Unlike a regular component dependency, an event listener does not mean that the event-publishing module must be bootstrapped just for the event-receiving module to run.

These types help describe the nature of module relationships, but they do not replace source type and target type information. When investigating a specific dependency, look at both aspects: which class creates the relationship and how the relationship is classified.

## 9. Class Dependencies Within a Module and Between Modules

Not every class dependency becomes a module dependency.

| Case | Result at the Module Level |
|---|---|
| Class A references class B in the same application module. | Internal class dependency; does not create an edge between two different application modules. |
| Class A in the order module references a type in the inventory module. | Creates the relationship order → inventory. |
| Class A references a type in the JDK or an external library. | Creates a class dependency to the external type, but does not create an edge to an application module if that type does not belong to a modeled module. |
| Class A references a type in an internal package of module B. | Still counts as a dependency on module B; verification may report an encapsulation violation. |

This is very important when reading the module graph. The graph is not a list of every import across the entire project; it represents the relationships between application modules recognized by Spring Modulith.

## 10. Dependencies Are Captured Statically, Not by Runtime Flow

Spring Modulith and ArchUnit analyze the relationships expressed in compiled code. Consequently:

- A method that has never been called can still create a dependency through its parameter or return type.
- A field that is never read still represents a dependency through its field type.
- A method call inside a rarely executed conditional branch is still recorded from bytecode.
- Dependencies do not tell you the frequency, ordering, or conditions under which a call happens in production.
- Reflection, class names constructed from strings, or dynamic wiring may not appear as completely as regular static type references.

Therefore, class dependencies answer the question **“What reference relationships exist in the source code?”**, rather than **“In production, which module called which module and how many times?”**. To observe runtime interactions, appropriate observability and tracing mechanisms are needed.

## 11. Using Dependencies to Find Architectural Violations

Once a dependency is captured, Spring Modulith can check it against module rules:

- Is the consumer module allowed to depend on the provider module?
- Is the target type in the default API or an exposed named interface?
- Does the dependency create a cycle between application modules?
- Is the consumer module directly referencing an entity or an internal package?

For example, order depends on an internal package of inventory:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.StockRepository;

class PlaceOrderHandler {

    private final StockRepository repository;

    PlaceOrderHandler(StockRepository repository) {
        this.repository = repository;
    }
}
~~~

The relationship order → inventory is still captured. However, because the target type resides in inventory's internal package, it can violate the module's API access rules.

The resolution should start from the business need:

1. Identify the behavior or data that order actually needs.
2. Ask inventory to provide an appropriate public contract.
3. Place the contract in the root package or a named interface.
4. Switch the consumer to use that contract.
5. Re-run verification to confirm the boundary is respected.

## 12. Verifying the Dependency Model

You can create an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks rules such as having no module dependency cycles, accessing other modules through exposed APIs, and complying with the allowed dependencies list if declared.

When a test fails, read the message to find the source type, target type, and modules involved. Then trace the field declaration, method signature, inheritance, annotation, or member access that created the class dependency.

## 13. Workflow for Investigating a Class Dependency

1. **Identify the source module.** Find the package and application module containing the class that creates the reference.
2. **Identify the target type.** Find the referenced type and the package that owns it.
3. **Locate where the reference is created.** Check fields, parameters, return types, generics, annotations, inheritance, and method/constructor accesses.
4. **Identify the target module.** Use the package structure to see which module owns the target type.
5. **Inspect the dependency type.** Distinguish between a regular dependency, entity, event listener, or component dependency.
6. **Check the API boundary.** Determine whether the target type is in an exposed API or in an internal package.
7. **Check allowedDependencies.** Verify whether the consumer is allowed to depend on that module or named interface.
8. **Fix the contract or dependency direction.** Adjust the design according to business ownership.
9. **Re-run verification.** Confirm that the dependency complies with architectural rules.

## Key Takeaways

Spring Modulith captures class dependencies through the source code model analyzed by ArchUnit. Relationships can originate from fields, parameters, return types, generics, annotations, inheritance, method/constructor calls, field accesses, and many other type references.

From the source type and target type, Spring Modulith determines the source module, target module, and dependency type to build the module graph. Understanding how this collection works enables the team to trace an architectural edge back to the exact class and declaration that created it, and then use `ApplicationModules.verify()` to protect modular monolith boundaries.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModuleDependency API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [Spring Modulith — DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [ArchUnit — Dependency API](https://www.javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/Dependency.html)
- [ArchUnit — User Guide](https://www.archunit.org/userguide/html/000_Index.html)
