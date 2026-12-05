# Pinpointing the Root Cause of an Access Violation

When running **ApplicationModules.verify()**, Spring Modulith may report that a module is accessing a type not exposed by another module. This is an access violation at the Application Module boundary. To fix it properly, trace the **referenced type**, identify the **module owning the type**, check whether the **package containing the type** belongs to the API package or a Named Interface, and only then decide whether to change the import or expose a contract.

Not every verification error is an access violation. A dependency can be rejected because it is not listed in **allowedDependencies**, or the dependency graph may contain a cycle. This lesson explains how to read diagnostics, locate the source of a violation, and distinguish among causes to choose the right fix.

## 1. What Does an Access Violation Mean in Spring Modulith?

A closed Application Module only allows other modules to reference types located in its exposed interfaces:

- **Default API package**: the root package (base package) of the module.
- **Named Interface**: a subpackage explicitly exposed with **@NamedInterface**.

All remaining subpackages belong to the internal implementation. For example:

~~~text
com.acme.shop
├── orders
│   ├── OrderManagement.java
│   ├── OrderId.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── OrderPricingPolicy.java
│   └── internal
│       ├── JpaOrderRepository.java
│       └── OrderEntity.java
└── inventory
    └── internal
        └── InventoryService.java
~~~

In this structure:

- **orders** is the module owning the types in the root package.
- **orders.spi** is an additional API if the package is declared as a Named Interface.
- **orders.internal** contains implementation details of the orders module.
- **inventory** is not allowed to reference **JpaOrderRepository** or **OrderEntity** merely because those classes have the public modifier.

An access violation occurs when source code in one module references a type belonging to an internal package of another module. Spring Modulith detects this when analyzing type relationships and verifying module boundaries.

## 2. Reading the Message to Find the Modules and Type Involved

When verification fails, start from the full violation message. An access violation message typically indicates:

1. The module creating the reference (consumer).
2. The type the consumer is referencing.
3. The module owning that type (provider).
4. Why the type is not exposed under the current model.

Illustrative example:

~~~text
Module 'inventory' depends on non-exposed type
'com.acme.shop.orders.internal.JpaOrderRepository'
within module 'orders'!
~~~

Read the message piece by piece:

| Component | Value in example | What to clarify |
|---|---|---|
| Consumer | inventory | Which package inside inventory creates the reference? |
| Referenced type | JpaOrderRepository | Which type is being used? |
| Type's package | orders.internal | Is this package exposed? |
| Provider | orders | Which module owns the type? |

Actual messages may vary depending on the version or verification rule. Use the module names, type name, and violation description provided by the output to trace the source code; do not rely on a single fixed message string.

## 3. Tracing from the Type Back to Its Owning Package and Module

Suppose the consumer has this import:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.internal.JpaOrderRepository;

class InventoryService {

    private final JpaOrderRepository repository;
}
~~~

Analyze the import in order:

1. Take the fully qualified name of the type: **com.acme.shop.orders.internal.JpaOrderRepository**.
2. Strip the class name to determine the package: **com.acme.shop.orders.internal**.
3. Identify the root package of the module: **com.acme.shop.orders**.
4. Compare the package containing the type with the module's default API package and Named Interfaces.
5. If the package is **internal** and not exposed, this is an access violation.

A type can be referenced via an explicit import, field type, constructor parameter, return type, generic type, superclass, or implemented interface. If the message does not point directly to an import line, search for every place where the consumer uses that type.

Do not search only for the class name in the reported file. An internal type can be referenced indirectly through the public signature of another type; check the API signatures that the consumer is calling as well.

## 4. Using detectViolations() to Inspect All Errors

Instead of stopping at the first exception, you can retrieve the list of violations:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModularityDiagnostics {

    void printViolations() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        Violations violations = modules.detectViolations();

        if (violations.hasViolations()) {
            violations.getMessages().forEach(System.out::println);
        }
    }
}
~~~

**detectViolations()** executes the checks and returns a **Violations** object if issues are found. **getMessages()** lets you print each message to group errors by module or type. **hasViolations()** indicates whether the result set contains any errors.

If you need to filter a group of messages for analysis:

~~~java
var internalAccessViolations = violations
    .filter(violation ->
        violation.hasMessageContaining("non-exposed type"));

internalAccessViolations.getMessages()
    .forEach(System.out::println);
~~~

This is an investigative aid. Once the cause is identified, the test protecting the architecture should still call **ApplicationModules.of(ShopApplication.class).verify()** so the build fails whenever a new violation is introduced.

## 5. Identifying the Owning Module with ApplicationModule

You can check which module contains a class and whether that class is exposed using the model API:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule owner = modules.stream()
    .filter(module -> module.contains(JpaOrderRepository.class))
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException("Could not find the module owning the type"));

System.out.println("Module: " + owner.getBasePackage().getName());
System.out.println("Exposed: " + owner.isExposed(JpaOrderRepository.class));
~~~

This snippet performs three tasks:

- **modules.stream()** iterates over the detected Application Modules.
- **module.contains(Class)** finds the module containing the type under investigation.
- **module.isExposed(Class)** checks whether the type belongs to one of the module's exposed interfaces.

If **isExposed(…)** returns false, inspect the package and exposure metadata of the owning module. If no module containing the type is found, check module detection, the application root package, and whether the type actually falls within the inspection scope.

## 6. Distinguishing Access Violations from Disallowed Dependencies

These two errors can appear close together, yet their causes differ.

**Access violation**: the consumer references a type belonging to an internal package of the provider. The fix is to move the consumer to an exposed API or expose a Named Interface if the type is genuinely a cross-module contract.

**Disallowed dependency**: the type may belong to a valid API package or Named Interface, but the consumer is not yet permitted to depend on that module/interface according to its allowlist.

Example:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
~~~

The declaration above allows **inventory** to depend on the default API package of **orders**. If inventory imports a type in **orders.spi**, the allowlist must grant access to the corresponding Named Interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.inventory;
~~~

If the consumer needs both the root API and the SPI, declare both:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "orders :: spi" }
)
package com.acme.shop.inventory;
~~~

Do not add to the allowlist to fix an access violation into an internal package. The allowlist restricts which modules and interfaces may be used; it does not automatically expose **orders.internal** as an API.

## 7. Checking Whether the Named Interface Is Declared Correctly

If the type resides in a subpackage meant for cross-module use, check the metadata of that specific package.

For example, the file **com.acme.shop.orders.spi/package-info.java**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

Common mistakes:

- The annotation is placed in a different package from the one containing the type.
- The declared Named Interface name differs from the name used in **allowedDependencies**.
- The package was simply renamed to **api** or **spi**, forgetting to declare **@NamedInterface**.
- The consumer uses a type in an unexposed subpackage.
- The consumer declares an allowlist entry for the root API yet imports a type in a Named Interface, or vice versa.

A package name does not automatically create a Named Interface. Inspect the actual package annotations or metadata before modifying the allowlist.

## 8. Checking Java Visibility Separately from Module Exposure

Java visibility and Spring Modulith exposure are two separate layers of rules.

| Case | Java compiler | Spring Modulith |
|---|---|---|
| Public type in API package | Accessible if the module is on the classpath | Exposed as part of the default API package |
| Public type in internal subpackage | Can be imported and compiled | Rejected if the module is closed and the package is not exposed |
| Package-private type in another package | Cannot be accessed directly | Cannot become a cross-module API merely through a Named Interface |
| Public type in Named Interface | Accessible | Exposed via the Named Interface |

Therefore, changing a modifier from package-private to public only resolves Java compilation errors. It does not by itself resolve a Spring Modulith access violation.

Conversely, adding **@NamedInterface** cannot make a package-private class public to other packages. Cross-module contracts usually require both a public type and an appropriately exposed package.

## 9. Checking for Open Module Exceptions

A module marked **Type.OPEN** allows other modules to access internal types under Spring Modulith's verification rules. Types in subpackages are typically included in the unnamed interface, except for types already assigned to a dedicated Named Interface.

Therefore, when an internal import stops reporting an error, check whether the provider is an Open Module. Absence of an access violation in that case does not prove that the internal package has been designed as a stable API.

**Type.OPEN** is primarily useful when migrating a legacy codebase. For clearly modularized modules, prefer deliberate API packages and Named Interfaces to keep boundaries easy to understand.

## 10. Checking Module Detection and Inspection Scope

Sometimes the reported type belongs to a different module than you expect. In that case, check:

- The package of the **@SpringBootApplication** class and the application root.
- Which packages are being detected as module base packages.
- Whether a custom **ApplicationModuleDetectionStrategy** picked the wrong package or missed a module.
- Whether an exclusion predicate omits the class from the inspection model.

If a package is recognized as a separate module, the type may belong to an unexpected provider. If a class is excluded, certain dependencies or access violations may disappear from verification output.

Verify which module owns the type before editing **@NamedInterface** or **allowedDependencies**. If you misidentify the module, changing metadata on a module that does not own the type will not fix the root cause.

## 11. Choosing a Fix Based on the Root Cause

Once you trace the provider and package, choose the appropriate fix:

| Cause | Resolution |
|---|---|
| Consumer uses an internal repository, entity, or service | Switch the consumer to a public business API |
| Type needs to be shared across modules but resides in a subpackage | Expose the subpackage with **@NamedInterface** |
| Named Interface is correct, but consumer lacks permission | Add the exact **module :: interface** entry to the consumer's allowlist |
| Two modules call each other directly | Revisit use case ownership; consider events, SPIs, or an orchestrating module |
| Package is unintentionally detected as a module | Fix the package layout or detection strategy |
| Legacy module is opened too broadly | Gradually migrate consumers to APIs/Named Interfaces, then close the module |

For example, if **inventory** only needs to look up orders, expose a business contract:

~~~java
package com.acme.shop.orders;

public interface OrderLookup {

    boolean exists(String orderId);
}
~~~

The implementation and repository remain in **orders.internal**:

~~~java
package com.acme.shop.orders.internal;

public class JpaOrderRepository {
    // Data access details belonging only to the orders module.
}
~~~

The consumer uses the contract:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.OrderLookup;

class InventoryService {

    private final OrderLookup orderLookup;

    InventoryService(OrderLookup orderLookup) {
        this.orderLookup = orderLookup;
    }
}
~~~

After the change, the consumer no longer knows about the provider's repository or storage layout. The **orders** module can change its persistence implementation without coupling inventory to those details.

## 12. Process for Investigating an Access Violation

When architecture tests report an access violation, proceed step by step:

1. Run **detectViolations()** and read all messages.
2. Record the consumer, provider, and fully qualified name of the referenced type.
3. Locate where the consumer uses that type in imports, fields, constructors, method signatures, or generic types.
4. Use the **ApplicationModules** model to identify the module owning the type and check **isExposed(…)**.
5. Check whether the type resides in the root package, a Named Interface, or an internal package.
6. Distinguish access violations from disallowed dependencies and cycles.
7. Check **allowedDependencies**, **@NamedInterface**, **Type.OPEN**, module detection, and exclusions if the result does not match the source code.
8. Choose whether to update the API, Named Interface, consumer dependency, or package ownership based on the root cause.
9. Re-run **ApplicationModules.verify()** and test the behavior of the affected consumer.

Pinpointing the root cause helps avoid editing the wrong metadata layer. An access violation is usually a signal that the consumer knows too much about how the provider is implemented. When the consumer moves to a properly exposed contract, the providing module retains control over its implementation and architectural boundaries become clearer.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verification rules and how to retrieve the violation list via **detectViolations()**.
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): default API package, Named Interfaces, Open Modules, and **allowedDependencies**.
- [Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): **detectViolations()**, **stream()**, and model APIs.
- [Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **contains()**, **isExposed()**, base package, and allowed dependencies.
- [Javadoc — Violations](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html): **getMessages()**, **hasViolations()**, **filter()**, and **throwIfPresent()**.
- [Javadoc — Violation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violation.html): **getMessage()** and **hasMessageContaining()**.
