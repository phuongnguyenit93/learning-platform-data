# Checking Whether a Type Is Exposed by a Module

When reading the source code of a Spring Boot application, you might see a class declared **public** and assume that other modules are allowed to use it. In Spring Modulith, Java visibility and the API exposed by an Application Module are two separate concepts. A type can belong to a module yet remain an internal detail.

Spring Modulith provides a model API to check this directly: find the module owning the type with **ApplicationModules.getModuleByType(…)**, then call **ApplicationModule.isExposed(…)**. This lesson explains how to use both APIs, how to distinguish **contains()** from **isExposed()**, and how to verify the result with an architecture test.

## 1. Understanding the Question "Is a Type Exposed?"

An Application Module contains types that serve as its API and types intended only for internal implementation. For a closed module, the default rules are:

- Public types located directly in the module's base package belong to the default API package.
- Types in subpackages are internal, unless the subpackage is exposed via a Named Interface.
- An internal type can still be declared public so that other packages within the same module can use it.

For example:

~~~text
example
├── Application.java
├── order
│   ├── OrderManagement.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── PaymentGateway.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    └── InventoryService.java
~~~

In this example:

| Type | Location | Status |
|---|---|---|
| **OrderManagement** | **example.order** | Default API package |
| **PaymentGateway** | **example.order.spi** | API belonging to Named Interface **spi** |
| **OrderRepository** | **example.order.internal** | Internal to the **order** module |

**OrderRepository** may be a public class, yet the **inventory** module is still not permitted to depend on it. Therefore, when asking whether a type is exposed, you must inspect Spring Modulith's module model rather than only looking at the **public** modifier.

## 2. Using ApplicationModules to Find the Type's Owning Module

**ApplicationModules** analyzes the application's package structure and builds an in-memory model of the Application Modules. You initialize the model from the Spring Boot application class:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(Application.class);
~~~

Then, use **getModuleByType(Class<?>)** to find the module containing the type:

~~~java
var owner = modules.getModuleByType(OrderManagement.class);
~~~

The result is an **Optional<ApplicationModule>**:

- Present: the type is recognized within an Application Module of the model.
- Empty: the type does not belong to any module discovered in the current model. Check the root package, module detection configuration, classpath, and whether the type falls within the scanned scope.

You can retrieve a module by its logical name if you already know the name:

~~~java
var orderModule = modules.getModuleByName("order")
    .orElseThrow(() -> new IllegalStateException("Module order not found"));
~~~

The name **order** in the example is the logical name of the module with the base package **example.order**. In a real project, use the exact module name discovered by Spring Modulith.

## 3. Calling isExposed() to Check the API

After finding the module that owns the type, call **ApplicationModule.isExposed(Class<?>)**:

~~~java
ApplicationModules modules = ApplicationModules.of(Application.class);

boolean exposed = modules.getModuleByType(OrderManagement.class)
    .map(module -> module.isExposed(OrderManagement.class))
    .orElse(false);
~~~

The **isExposed()** method returns **true** if the type belongs to one of the interfaces exposed by the module. These interfaces include the default API package (unnamed interface) and any explicitly declared Named Interfaces.

If you want to check a specific type in an already known module, you can call it directly:

~~~java
var orderModule = modules.getModuleByName("order").orElseThrow();

boolean apiType = orderModule.isExposed(OrderManagement.class);
boolean spiType = orderModule.isExposed(PaymentGateway.class);
boolean internalType = orderModule.isExposed(OrderRepository.class);
~~~

With the structure from the previous section, the expected results are:

| Expression | Result | Reason |
|---|---:|---|
| **isExposed(OrderManagement.class)** | **true** | The type resides in the base package **example.order** |
| **isExposed(PaymentGateway.class)** | **true** | The package **example.order.spi** is exposed |
| **isExposed(OrderRepository.class)** | **false** | The type resides in an internal subpackage |

**isExposed(Class<?>)** has been available since Spring Modulith 1.2.8 and 1.3.2 on their respective release branches. If your project uses an older version, check the Javadoc for that exact version before using this overload.

## 4. Distinguishing contains() and isExposed()

These two methods answer two different questions:

- **contains(Class<?>)**: does the type belong to this module?
- **isExposed(Class<?>)**: is that type part of the API exposed by the module?

For example:

~~~java
var orderModule = modules.getModuleByName("order").orElseThrow();

assertTrue(orderModule.contains(OrderRepository.class));
assertFalse(orderModule.isExposed(OrderRepository.class));
~~~

Both assertions are true: **OrderRepository** belongs to the **order** module, but the module does not expose this type. Using **contains()** alone to conclude that a type is exposed leads to incorrect results.

When you need to check both conditions, make the meaning explicit in variable names or assertions:

~~~java
boolean belongsToOrder = orderModule.contains(OrderRepository.class);
boolean isPublicApi = orderModule.isExposed(OrderRepository.class);
~~~

## 5. Checking Named Interfaces

A subpackage only becomes an API when declared as a Named Interface. In Java, you can place the annotation in **package-info.java**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package example.order.spi;
~~~

Types in that package are exposed under the interface name **spi**:

~~~java
package example.order.spi;

public interface PaymentGateway {
    void authorize(String orderId);
}
~~~

**isExposed(PaymentGateway.class)** checks whether the type belongs to an exposed interface. If you need to see which interfaces the module exposes, use **getNamedInterfaces()**:

~~~java
orderModule.getNamedInterfaces().forEach(namedInterface -> {
    String name = namedInterface.isUnnamed()
        ? "(default API package)"
        : namedInterface.getName();

    System.out.println(name);
});
~~~

**isUnnamed()** identifies the default API package; **getName()** returns the name of an explicit Named Interface. This listing is useful when you need to verify whether the module has properly recognized the **spi** package.

In Kotlin, declare package metadata using a class annotated with **@PackageInfo** and **@NamedInterface("spi")**, following the syntax in the Spring Modulith documentation. The exposure mechanism is then modeled the same way as in Java.

## 6. Writing Tests to Guard Public Contracts

You should verify exposure status in tests so that package or annotation changes do not accidentally break a module's API.

The example below uses JUnit Jupiter:

~~~java
package example;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import example.order.OrderManagement;
import example.order.internal.OrderRepository;
import example.order.spi.PaymentGateway;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleApiTests {

    private final ApplicationModules modules =
        ApplicationModules.of(Application.class);

    @Test
    void exposesOnlyDeclaredTypes() {
        ApplicationModule order = modules.getModuleByName("order")
            .orElseThrow();

        assertTrue(order.isExposed(OrderManagement.class));
        assertTrue(order.isExposed(PaymentGateway.class));
        assertFalse(order.isExposed(OrderRepository.class));
    }

    @Test
    void findsTheOwningModuleAndChecksExposure() {
        var owner = modules.getModuleByType(PaymentGateway.class)
            .orElseThrow();

        assertTrue(owner.isExposed(PaymentGateway.class));
    }
}
~~~

This test verifies three specific contracts: the default API is exposed, the Named Interface is exposed, and the internal repository is not exposed. The classes in the example must exist in the source set analyzed by **ApplicationModules.of(Application.class)**.

When the test fails, check in order: which package the type is in, whether that package is annotated with **@NamedInterface**, whether the module is discovered under the current configuration, and whether the module is using open mode.

## 7. Understanding Results in Special Cases

**Open Application Module.** When a module is configured with **@ApplicationModule(type = Type.OPEN)**, Spring Modulith allows broader access: types in subpackages are also included in the unnamed interface, except for types explicitly assigned to a Named Interface. Therefore, a type in the **internal** package may return **true** in an open module. If you want strict boundaries, use a closed module and explicitly expose each Named Interface.

**Type not found.** If **getModuleByType()** returns **Optional.empty()**, you cannot conclude the type is internal. The type might lie outside the package region scanned by the model, outside the analyzed source set, or the module might be configured with a different detection strategy. First determine whether the type belongs to the model at all.

**Type is exposed, but the consumer is not allowed to depend on it.** **isExposed()** checks the API on the provider module's side. It does not check whether the consuming module has permission to depend on that API. If the consumer declares **allowedDependencies**, that permission must also allow the specific module or Named Interface. Use **ApplicationModules.verify()** to check actual references and dependency rules across the entire application.

**Type is public but not exposed.** This is normal for implementations residing in subpackages. Do not change a class to package-private just to make **isExposed()** return **false**; keep the type public if internal packages need to call it, while enforcing architectural rules through Spring Modulith verification.

## 8. Verification Workflow in a Project

When reviewing an import or designing an inter-module API, follow this sequence:

1. Identify the Spring Boot application class used as input for **ApplicationModules.of(…)**.
2. Call **getModuleByType(TypeToCheck.class)** to find the module owning the type.
3. If no module is found, check the scan scope and module detection configuration.
4. If a module is found, call **isExposed(TypeToCheck.class)** to confirm the type belongs to the public API.
5. If the type is not exposed, move the contract to the API package or expose the package with **@NamedInterface** when there is a business reason.
6. Check the consuming module's permissions via **allowedDependencies** and run **ApplicationModules.verify()** in an architecture test.

This workflow separates three distinct questions: which module owns the type, whether that module exposes the type, and whether the consuming module is allowed to depend on that contract. As a result, architecture reviews can rely on the model analyzed by Spring Modulith rather than guessing from package names or Java modifiers.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): how to create ApplicationModules, default API packages, Named Interfaces, and Open Application Modules.
- [Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): contains(), isExposed(), getNamedInterfaces(), and getBasePackage().
- [Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): of(), getModuleByType(), and getModuleByName().
- [Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html): how to identify Named Interfaces and the default interface.
