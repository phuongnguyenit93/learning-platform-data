# Dependencies from Fields, Parameters, and Return Types

This lesson belongs to the **Module dependencies** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application into application modules, identifies public APIs, and checks dependency directions between them. One module can depend on another module as soon as a type from that module appears in a source code declaration.

Three key locations to recognize are **field**, **parameter**, and **return type**. When a class belonging to module A declares a field, parameter, or return type belonging to module B, the architectural model can record a dependency relationship from A to B. This relationship exists at the type level, even when no specific method invocation is observed at runtime.

## 1. Dependencies formed from type references

Suppose an application has two modules:

~~~text
com.acme.shop
├── order
│   └── internal
│       └── PlaceOrderHandler.java
└── inventory
    └── availability
        ├── package-info.java
        └── StockAvailability.java
~~~

The inventory module exposes an inventory availability contract:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

~~~java
package com.acme.shop.inventory.availability;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

A class belonging to the order module uses the `StockAvailability` type:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.availability.StockAvailability;

class PlaceOrderHandler {

    private final StockAvailability stockAvailability;

    PlaceOrderHandler(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    boolean canPlace(String productCode, int quantity) {
        return stockAvailability.hasAvailableStock(productCode, quantity);
    }
}
~~~

From the field and constructor parameter declarations, we see that the order module references a type provided by inventory. The dependency model has the direction:

~~~text
order  ───────>  inventory
                 availability
~~~

The arrow points from the module using the type to the module owning the type. Therefore, order depends on inventory; inventory does not automatically depend back on order.

## 2. Field types create dependencies

A field whose type belongs to another module is a type reference between two modules:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.availability.StockAvailability;

class PlaceOrderHandler {

    private StockAvailability stockAvailability;
}
~~~

Even though the field is `private`, the `StockAvailability` type still appears in the class declaration. Java access modifiers do not remove that type reference from the architectural model.

This is common in Spring when using constructor injection or field injection. Spring may instantiate and wire beans at runtime, but the architectural dependency is already expressed in source code via the declared type.

Some points to remember:

- A field can be `private`, `protected`, or `public`; access visibility does not determine whether a module dependency exists.
- A field with a type from another module creates a dependency relationship from the module containing the field to the module owning the type.
- If that type resides in an internal package of the provider module, the dependency can violate encapsulation rules.
- A field using a type belonging to the same module does not create a dependency between two different application modules.

Do not assume that only Spring-injected fields matter. A regular field is also a type reference in the source code structure.

## 3. Parameter types create dependencies

Constructor or method parameters can also create dependencies. For example:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.availability.StockAvailability;

class PlaceOrderHandler {

    PlaceOrderHandler(StockAvailability stockAvailability) {
        // ...
    }

    void checkAvailability(StockAvailability stockAvailability) {
        // ...
    }
}
~~~

Both the constructor parameter and the method parameter declare that a class in order needs to know the `StockAvailability` type from inventory.

The dependency is formed by the method signature. You do not have to wait until the method is called in a test or a live request for the architectural relationship to exist.

Another example is the order module receiving customer data through a type exposed by the customer module:

~~~java
package com.acme.shop.order;

import com.acme.shop.customer.CustomerProfile;

public interface OrderManagement {

    void placeOrder(CustomerProfile customer);
}
~~~

Here, the signature of `placeOrder` makes the order module depend on the `CustomerProfile` type belonging to the customer module. If this is an intentional contract, that type needs to reside in an appropriate public API of customer.

## 4. Return types create dependencies

A method's return type also represents a dependency. For example, the payment module provides a payment result:

~~~java
package com.acme.shop.payment;

public record PaymentReceipt(String transactionId, String status) {
}
~~~

The order module declares a method returning that type:

~~~java
package com.acme.shop.order;

import com.acme.shop.payment.PaymentReceipt;

public interface OrderPaymentView {

    PaymentReceipt paymentReceipt(String orderId);
}
~~~

This signature creates a dependency from order to payment because `PaymentReceipt` belongs to the payment module.

This matters when designing APIs: a module does not only depend on the types it accepts as inputs, but also on the types it returns. If order's API returns an internal entity or DTO of payment, that detail becomes part of the contract that order must know about.

Consider ownership of the return type. If the data is a business outcome owned by payment, using a public type from payment may make sense. If the data is solely a representation specific to order, the team can define an order-owned result type and convert at the boundary.

## 5. Summary of the three dependency-creating positions

| Declaration position | Example | Dependency direction |
|---|---|---|
| Field type | `private StockAvailability availability;` | Module containing the field → module owning `StockAvailability`. |
| Constructor parameter | `PlaceOrderHandler(StockAvailability availability)` | Module containing the constructor → module owning the parameter type. |
| Method parameter | `placeOrder(CustomerProfile customer)` | Module containing the method → module owning `CustomerProfile`. |
| Return type | `PaymentReceipt paymentReceipt()` | Module containing the method → module owning `PaymentReceipt`. |

A class can reference multiple types from the same module or from different modules. Each type reference is a class-level edge; at the application module level, edges between the same pair of modules represent the corresponding dependency relationship.

For example:

~~~text
             ┌───────────┐
             │ customer  │
             └─────▲─────┘
                   │ CustomerProfile
┌──────────┐       │
│ payment  │◄──────┤
└──────────┘       │ PaymentReceipt
                   │
             ┌─────┴─────┐
             │   order   │
             └───────────┘
                   │
                   │ StockAvailability
                   ▼
             ┌───────────┐
             │ inventory │
             └───────────┘
~~~

The diagram illustrates order using public types from customer, payment, and inventory. It does not mean those other modules depend back on order.

## 6. Dependencies in signatures can exist even without runtime calls

Look at this example:

~~~java
package com.acme.shop.order;

import com.acme.shop.payment.PaymentReceipt;

public interface PaymentLookup {

    PaymentReceipt findReceipt(String orderId);
}
~~~

Even when there is no implementation class yet or nothing calls `findReceipt`, the return type `PaymentReceipt` still appears in the interface signature. This is a type reference that the architectural model must account for.

Similarly, a declared field that has not been read or a method parameter unused in the method body still expresses a dependency at the type level.

Therefore, during an architecture review, do not only look for method call statements. Also check:

- Field types.
- Constructor parameter types.
- Method parameter types.
- Method return types.
- Types used in public contracts of interfaces or classes.

Spring Modulith's dependency analysis is based on the structure of type references in the codebase, not just the execution path of a specific request.

## 7. Is the referenced type in the API or an internal package?

A dependency on another module is not necessarily valid. You must check whether the referenced type lies within the API surface exposed by the provider module.

For example, inventory has the structure:

~~~text
com.acme.shop.inventory
├── availability
│   ├── package-info.java
│   └── StockAvailability.java
└── internal
    └── persistence
        └── StockRepository.java
~~~

The `availability` package is marked as a named interface:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

Order can use `StockAvailability` if the dependency is allowed. However, if order declares a field or parameter of type `StockRepository` from `inventory.internal.persistence`, it is depending on an internal implementation detail.

Both cases create an order → inventory relationship, but only the case using the public contract respects the designed API boundary.

Do not confuse Java's `public` modifier with the public API of an application module. A class can be `public` so Java code can access it, yet still belong to an internal package in the Spring Modulith model.

## 8. Declaring allowed dependencies

If order is permitted to use inventory's `availability` named interface, this can be declared on order's root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::availability"}
)
package com.acme.shop.order;
~~~

The string `inventory::availability` denotes the named interface `availability` of the `inventory` module.

If order also needs the default API of customer, you can declare more:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "customer",
        "payment"
    }
)
package com.acme.shop.order;
~~~

This list should reflect the modules that order genuinely needs to use. You should not add a module to `allowedDependencies` just to make verification pass if that dependency has no architectural justification.

If a dependency arises from an unintended field, parameter, or return type, review the data type and its ownership before expanding the allowlist.

## 9. Avoiding unintended dependencies in API signatures

An API can accidentally leak a dependency through a parameter or return type.

For example, do not expose an internal entity:

~~~java
package com.acme.shop.order;

import com.acme.shop.customer.internal.CustomerEntity;

public interface OrderManagement {

    CustomerEntity customerForOrder(String orderId);
}
~~~

In this example, the order module depends on an internal package of customer. Moreover, customer's persistence entity has become part of order's API signature.

It can be replaced with a stable result type exposed by customer:

~~~java
package com.acme.shop.customer;

public record CustomerProfile(String customerId, String displayName) {
}
~~~

~~~java
package com.acme.shop.order;

import com.acme.shop.customer.CustomerProfile;

public interface OrderManagement {

    CustomerProfile customerForOrder(String orderId);
}
~~~

If the two modules have different semantics or require independent lifecycles, you can define a separate DTO in the consuming module and convert data at the boundary. The key is not letting an internal type become an implicit contract between modules.

## 10. Verifying dependencies with ApplicationModules.verify()

You can use an architecture test to verify the modeled dependencies:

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

During verification, Spring Modulith can detect dependency relationships that violate module rules, such as:

- A module referencing a type in an internal package of another module.
- A module depending on a named interface that has not been allowed.
- Dependencies between modules not included in the allowed dependencies list.
- Dependency relationships forming a cycle when architectural rules require no cycles.

If the test fails, locate the type creating the dependency. Check whether it appears in a field, parameter, return type, or another type reference. Then identify the module owning the type and decide whether to expose the contract, map the data type, or remove the dependency.

## 11. Workflow for reviewing a type-induced dependency

When verification reports that module A depends on module B, follow these steps:

1. **Identify the referenced type.** Find the class or interface belonging to module B that appears in module A's code.
2. **Identify the declaration site.** Check fields, constructor parameters, method parameters, or return types.
3. **Identify the package owning the type.** Is the type in the default API, a named interface, or an internal package?
4. **Evaluate the business need.** Does module A truly need to know this type?
5. **Choose an appropriate contract.** Use the public API, create a DTO at the boundary, or map data if the two modules have different semantics.
6. **Update dependency rules.** Declare an allowed dependency only when the relationship is designed and accepted.
7. **Re-run verification.** Ensure the dependency points in the right direction and creates no further violations.

Do not simply delete a field or change a type just to make the test pass without examining business behavior. The goal is to clarify contracts between modules and preserve ownership of each capability.

## Summary

Field types, constructor/method parameter types, and method return types can all create dependencies between application modules. The dependency direction goes from the module containing the declaration to the module owning the referenced type. A dependency can exist right in the source code signature even before any specific runtime call occurs.

When designing APIs, inspect input types, return types, and injected fields alike. Use types from the default API or exposed named interfaces, declare dependencies intentionally, and run `ApplicationModules.verify()` to protect module boundaries.
