# Shared Kernel and Keeping Its Scope Controlled

This lesson belongs to the **Module boundary** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. When multiple application modules need to share a business concept, a team can consider the **shared kernel** pattern — a small part of the domain model mutually agreed upon and shared by the participating parties.

A shared kernel is useful when modules genuinely share the same business meaning and need to keep those rules consistent. However, not every data type used in multiple places automatically belongs in a shared package. If the scope of a shared kernel expands arbitrarily, it can become a coupling point that makes modules difficult to evolve independently.

## 1. What is a shared kernel?

In Domain-Driven Design (DDD), a shared kernel is a small part of the domain model shared by two or more bounded contexts. The parties agree that certain concepts, rules, or data types have the same meaning across those contexts, and share responsibility when the shared part changes.

Example in an e-commerce system:

- The **order** module needs to represent the order amount.
- The **payment** module needs to represent the amount requested for payment.
- Both follow the same rules for monetary amounts and currencies.

If both modules truly share the same semantics for monetary amounts, a small value object like Money can be part of a shared kernel. Both share the same rules for representing and comparing amounts, rather than independently creating two types with differing behavior.

A shared kernel does not mean dumping all classes imported by multiple modules into a single package. It only includes domain concepts that the parties actively agree are identical and must be kept consistent.

## 2. How does a shared kernel differ from a common package?

A package's name does not determine whether it is a shared kernel. What matters is the content and responsibility of what is shared.

| Concept | Purpose |
|---|---|
| **Shared kernel** | Shares a small part of the domain model with the same meaning and rules across bounded contexts. |
| **Common utilities** | Contains reusable technical functions or utilities, such as string processing, date formatting, or general helpers. |
| **Shared DTO** | Shares data exchange structures; DTOs do not necessarily express a domain model or business rules. |
| **Shared persistence model** | Shares entities, schemas, or data access mechanisms; this creates coupling at the storage layer and usually requires separate consideration. |

For example, a function converting a string to lowercase is a technical utility, not a shared kernel. A Money type containing rules for monetary amounts and currencies can be a shared kernel if order and payment truly agree on its semantics.

Similarly, you should not put the entire order JPA entity into the shared kernel just because payment needs to read a few fields. Payment should receive a contract or the required data from the order module, rather than depending on how order persists its data.

## 3. When should a shared kernel be created?

A shared kernel is appropriate when all of the following conditions hold:

- Two or more modules genuinely share a business concept with identical semantics.
- The rules for that concept must stay consistent across modules.
- The parties can coordinate when changing the shared model.
- The shared scope is small enough to understand, test, and maintain.
- Sharing reduces model divergence without forcing modules to depend on each other's internal details.

Verify business meaning before sharing a type. For example, **Customer** in the order module might only be buyer snapshot information at checkout time, whereas **Customer** in the loyalty module might be a membership profile with tier status and reward points. Even with the same name, two concepts can have different lifecycles and rules. Forcing them to share one entity means changes in loyalty could unnecessarily impact order.

When semantics differ, each module should own its own model and translate at the integration boundary. Sharing a name does not prove two concepts are the same.

## 4. Limiting the shared kernel to truly stable concepts

A good shared kernel typically has a small scope and changes less frequently than specific business workflows. Consider sharing:

- Value objects with consistent meaning, such as Money or a measurement type with clear rules.
- Identifier types with shared semantics used consistently across modules.
- Certain foundational domain rules that bounded contexts jointly commit to upholding.

Be cautious about sharing:

- Aggregates or entities with their own lifecycle inside one bounded context.
- Repository interfaces tied to a single module's persistence approach.
- JPA entities, ORM relationships, or internal database tables.
- Workflow orchestration services that only make sense inside one module.
- Overly broad DTOs containing fields specific to multiple capabilities.
- Utility classes without domain semantics placed into the kernel merely because many places call them.

No fixed list of data types automatically fits every system. A type should only be shared when the parties agree on its meaning and responsibility. If sharing forces one module to understand the lifecycle or implementation details of another module, that scope is likely already too broad.

## 5. Representing a shared kernel in Spring Modulith

Spring Modulith does not define a shared kernel as a special kind of application module and does not automatically infer that a package is a shared kernel. A shared kernel is a DDD design decision. In a Spring Modulith application, a team can represent the shared part as an ordinary application module with a clear root package and public API.

For example, with the application root package **com.acme.shop**:

~~~text
com.acme.shop
├── ShopApplication.java
├── sharedkernel
│   └── Money.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── PlaceOrderHandler.java
└── payment
    ├── PaymentUseCases.java
    └── internal
        └── RequestPaymentHandler.java
~~~

Because **sharedkernel**, **order**, and **payment** are direct sub-packages of the application package, they can be discovered by Spring Modulith as application modules according to the default convention.

The root package of sharedkernel provides its default API. The order and payment modules can depend on types exposed there. Sub-packages inside sharedkernel, if any, remain internal unless intentionally exposed via a named interface.

## 6. Example: sharing the Money value object

Suppose order and payment agree on how to represent monetary amounts. The shared kernel provides a small value object:

~~~java
package com.acme.shop.sharedkernel;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {

    public Money {
        Objects.requireNonNull(amount, "amount must not be null");
        Objects.requireNonNull(currency, "currency must not be null");
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                "Cannot add amounts in different currencies"
            );
        }

        return new Money(amount.add(other.amount()), currency);
    }
}
~~~

The Money type expresses a shared rule: two monetary amounts can only be added when they have the same currency. This example is intentionally kept small in scope; a real-world system may need additional rules for rounding, precision, taxes, or currency conversion according to its own policies.

The order module uses the shared type to represent the order total:

~~~java
package com.acme.shop.order;

import com.acme.shop.sharedkernel.Money;

public record OrderTotal(Money value) {
}
~~~

The payment module also uses Money to represent the amount to collect:

~~~java
package com.acme.shop.payment;

import com.acme.shop.sharedkernel.Money;

public record PaymentRequest(Money amount) {
}
~~~

Both modules depend on the Money contract. The shared kernel does not need to know what statuses order has or which payment gateway payment calls. That keeps the dependency direction pointing from capabilities toward a small, stable shared model.

The example above only illustrates data type structure. In a real application, modules still need to decide who creates Money, who is responsible for validating specific business rules, and how to handle differing policies across each bounded context.

## 7. Controlling dependency direction

A shared kernel is only useful if modules depend on it in a clear direction. For example:

~~~text
order ───────┐
             ├──────> sharedkernel
payment ─────┘
~~~

Order and payment can depend on sharedkernel. Sharedkernel should not depend back on order or payment, because doing so pulls the shared part into details of specific capabilities and risks creating dependency cycles.

Allowed dependencies can be declared on the consuming module's root package using the **@ApplicationModule** annotation in the package-info.java file.

For example, order is allowed to depend on sharedkernel and inventory:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"sharedkernel", "inventory"}
)
package com.acme.shop.order;
~~~

Payment can declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"sharedkernel"}
)
package com.acme.shop.payment;
~~~

The names in allowedDependencies must match the actual module names discovered from packages. This is an illustrative example; when applying it to an application, list all modules that each module is permitted to depend on according to the design.

If you only want to expose a named part of sharedkernel's API, you can place that part in a sub-package and mark it with **@NamedInterface**. Consuming modules can then restrict their dependency to that named interface instead of the entire default API. Only create a named interface when there is a real contract boundary that needs distinction.

## 8. Controlling changes to the shared kernel

Because multiple modules depend on the shared kernel, a change there can affect multiple capabilities. Therefore, the team needs a clear way to govern changes.

Several helpful practices:

1. **Assign an owner or owning team.** Designate someone responsible for reviewing the semantics, quality, and scope of the shared part.
2. **Align before changing contracts.** Consuming modules must review the impact before renaming, deleting, or altering behavior of a shared type.
3. **Preserve compatibility when possible.** Prefer additive changes that do not break consumers; if breaking changes are necessary, plan coordinated updates.
4. **Test domain behavior.** Test the invariants and rules of value objects, not just that the source code compiles.
5. **Monitor dependency scope.** When a new module wants to use the kernel, ask whether it genuinely needs the same concept and rules or only a few data fields.
6. **Review contents periodically.** Remove components that are no longer shared or whose meanings have diverged between bounded contexts.

In a modular monolith, modules are usually built and deployed together, but that does not eliminate the need for API governance. Changing a shared value object can still affect multiple business flows and multiple development teams.

## 9. When to choose another approach?

A shared kernel is not the default choice for every interaction between modules.

| Situation | Design direction to consider |
|---|---|
| Two modules use the same domain concept, same rules, and can coordinate changes. | A small shared kernel with a clear owner. |
| Two modules use the same term but with different meanings or lifecycles. | Each module owns its own model; translate at the boundary. |
| One module simply needs a behavior from another module. | Call the public API of the module owning that behavior. |
| One module needs to react to a business event without sharing internal models. | Publish and consume application events or appropriate event contracts. |
| Multiple modules need a purely technical utility. | An appropriate library or utility package; do not call it a shared kernel if there is no shared domain model. |

For example, payment needs to know that an order has been confirmed. That does not necessarily require payment and order to share an Order entity. Order can publish a business event such as OrderConfirmed, while payment reacts to the event and uses its own model.

Choose the integration approach based on the type of dependency needed: share a model only when semantics are genuinely shared; call an API when requesting a behavior; use events when announcing something that has happened.

## 10. Verifying architecture with Spring Modulith

After organizing sharedkernel as an application module and declaring allowed dependencies, you can verify the structure using **ApplicationModules.verify()**:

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

Include this test in your regular test suite and CI to detect modules depending on internal packages or creating dependencies that violate architectural rules.

Architectural verification helps protect package boundaries and declared dependency rules. It cannot automatically confirm that Money has the right semantics for every bounded context, that the shared kernel's scope is sufficiently small, or that teams have agreed on a change process. Those decisions still require business judgment and governance during development.

## Key Takeaways

A shared kernel is a small part of the domain model intentionally shared by multiple bounded contexts because they share the same semantics and rules. In Spring Modulith, a team can represent it as an ordinary application module, expose a small API, and have business modules depend on it unidirectionally.

Keep the shared kernel small, stable, clearly owned, and governed by a change-control process. If a concept has different meanings across modules, let each module own its own model. The goal is to share only what is truly common while preserving the autonomy and boundaries of each capability.
