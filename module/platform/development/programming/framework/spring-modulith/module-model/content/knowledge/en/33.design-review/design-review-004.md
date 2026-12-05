# Aligning `allowedDependencies` with Actual Needs

`allowedDependencies` is an architectural commitment stating which modules an application module is permitted to use. A good declaration accurately reflects the dependencies the code genuinely needs while exposing only the exact portion of the API the consumer uses.

During a design review, do not choose dependencies just to make `ApplicationModules.verify()` stop failing. Trace from imports and type references in code to the owning module, determine whether that package is a root API or a named interface, and only then decide the rule. Overly broad declarations diminish the value of boundaries; overly narrow declarations prevent a module from using valid contracts.

This lesson provides a systematic review approach, dependency syntax, wildcard options, before/after examples, and acceptance criteria for an `allowedDependencies` change.

## Objectives

After this lesson, you will be able to:

- Explain what relationships between application modules `allowedDependencies` controls.
- Distinguish actual code dependencies from permitted dependencies in metadata.
- Map imported types back to the exact owning module identifier and API package.
- Choose root API, named interface, or wildcard appropriately based on consumer needs.
- Identify allowlists that are too broad, too narrow, have wrong module identifiers, or wrong interface names.
- Evaluate whether a dependency makes sense in terms of direction, ownership, and business responsibility.
- Use `ApplicationModules.verify()` as evidence for the review.
- Write a verifiable review checklist and decision.

## What Does `allowedDependencies` Control?

Each application module has a base package. The module's root package is the default API; subpackages are internal unless explicitly exposed with `@NamedInterface` or the module is configured as open.

`allowedDependencies` resides on the consumer module's metadata and lists the modules/APIs the consumer is allowed to depend on. For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "inventory :: reservation" }
)
package com.acme.shipping;
```

In this example, the `shipping` module is allowed to use the root API of `orders` and the `reservation` named interface of `inventory`.

Two questions must be reviewed separately:

1. **Does the provider expose that type?** The root package or named interface must form a valid API.
2. **Is the consumer allowed to depend on that API?** `allowedDependencies` must permit the exact module and interface.

An allowlist cannot turn an internal package into a public API. Conversely, an exposed named interface does not automatically mean every consumer is permitted to use it once the consumer enables explicit dependency rules.

If a module does not declare `allowedDependencies`, the module does not set an explicit allowlist; module dependencies are accepted according to Spring Modulith's default API visibility rules. Once a list is declared, actual dependencies must match the allowed entries. Thus, adding this annotation is a decision to tighten dependency policy, not merely a documentation note.

## Distinguish Actual Dependencies from Permitted Dependencies

Actual dependencies are created when a type in one module references a type belonging to another module. References can appear in:

- Imports and parameter types, return types, or fields.
- Constructor injection and Spring bean method signatures.
- Generic types, superclasses, or implemented interfaces.
- Event types consumed or published by the module.
- Annotations or configurations referencing types belonging to another module.

`allowedDependencies` is the set of permissions the team wants to grant. It does not create dependencies by itself, nor does it remove dependencies present in bytecode. Verification compares the actual dependency model against the declared boundaries.

For example, `shipping` imports `OrderLookup` from `orders`'s root package and `ReservationService` from the `inventory::reservation` named interface. The two actual dependencies are:

```text
shipping -> orders
shipping -> inventory :: reservation
```

If the code does not reference the `billing` module, do not add `billing` to the allowlist just because it might be needed in the future. When the need arises, review and add the dependency alongside the concrete code change.

## Syntax of Dependency Expressions

Values in `allowedDependencies` use logical module identifiers. When restricting to a named interface, use the `::` separator between the module and interface name.

| Declaration | Permitted Scope | When to Use |
|---|---|---|
| `"orders"` | Root API of the `orders` module | Consumer only needs main contracts in the base package |
| `"orders :: events"` | Named interface `events` of `orders` | Consumer only listens to or references event contracts |
| `"orders :: spi"` | Named interface `spi` of `orders` | Consumer implements or uses an exposed SPI |
| `"orders :: *"` | All declared named interfaces of `orders`, excluding the root package | Consumer needs multiple named interfaces but not the root API |
| `"orders :: **"` | Root package and all declared named interfaces of `orders` | Consumer genuinely needs the entire exposed API surface |

Multiple dependencies can be declared:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders",
        "inventory :: reservation",
        "customers :: events"
    }
)
package com.acme.shipping;
```

When using multiple entries, each entry should correspond to a direct dependency with a clear rationale. Do not add wildcards as a substitute for understanding which APIs the code actually uses.

## Review Module Identifiers and Named Interface Names

Dependencies must use the module's logical identifier, not its display name, class name, or a package name guessed from a folder.

For example, a module declares:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order-management",
    displayName = "Order Management"
)
package com.acme.orders;
```

A consumer references it by `order-management`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order-management"
)
package com.acme.shipping;
```

Do not use `Order Management` in `allowedDependencies`. The display name may be translated or changed for documentation readability; the identifier is the logical key for configuring dependencies.

Similarly, a named interface must use the exact declared name:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.orders.events;
```

The valid dependency is `order-management :: events`. Values like `orders :: event`, `order-management :: Events`, or `Order Management :: events` do not point to the declared identifier/interface pair.

## Review Process: From Code to Allowlist

For each new or existing dependency, reviewers should follow a traceable verification chain:

1. Identify the consumer module that owns the code referencing the type.
2. Record the fully qualified name of the referenced type.
3. Identify the base package and logical identifier of the module owning that type.
4. Determine whether the type is in the root package, a named interface, or an internal package.
5. Explain why the consumer needs that type to fulfill its business responsibility.
6. Choose the narrowest `allowedDependencies` entry that meets the need.
7. Check whether the dependency direction aligns with business ownership.
8. Run module verification and inspect any remaining violations.
9. Re-review the allowlist after code changes to remove entries no longer needed.

A dependency inventory table helps reviewers avoid oversights:

| Consumer | Type Used | Owning Module | API Package | Expected Entry | Reason |
|---|---|---|---|---|---|
| `shipping` | `OrderLookup` | `orders` | Root package | `orders` | Look up orders |
| `shipping` | `ReservationService` | `inventory` | `reservation` | `inventory :: reservation` | Request stock reservation |
| `notifications` | `OrderCompleted` | `orders` | `events` | `orders :: events` | Send notification after order completion |

Not every dependency in the inventory should be permitted. If the type being used resides in an internal package, revisit the API boundary before adding an entry.

## Design Review Example: Just-Enough Dependencies

Suppose the application has these modules:

```text
com.acme
├── orders
│   ├── OrderLookup.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderCompleted.java
│   └── internal
│       └── JpaOrderRepository.java
├── inventory
│   ├── reservation
│   │   ├── package-info.java
│   │   └── ReservationService.java
│   └── internal
│       └── JpaStockRepository.java
└── shipping
    ├── package-info.java
    └── internal
        └── ShippingService.java
```

The `shipping` module needs to look up orders and request stock reservations. It does not need repositories, entities, or persistence implementations of the other two modules.

Metadata for `orders.events`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.orders.events;
```

Metadata for `inventory.reservation`:

```java
@org.springframework.modulith.NamedInterface("reservation")
package com.acme.inventory.reservation;
```

Metadata for `shipping`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders",
        "inventory :: reservation"
    }
)
package com.acme.shipping;
```

This review is sound if `shipping` code only imports `OrderLookup` from the root API and `ReservationService` from the `reservation` named interface. `shipping` is not permitted to use `orders.events` under the allowlist above; if it needs the event type later, the team must add the `orders :: events` entry with justification.

## Identify Overly Broad Allowlists

An overly broad allowlist lets a consumer depend on more APIs than it actually needs. Some signs include:

- Using `orders :: **` when the code only imports a single interface in the root package.
- Using `inventory :: *` even though the consumer only needs `inventory :: reservation`.
- Listing a module with zero type references in the code.
- Allowing a module just because a dependency might be needed in the future.
- Allowing multiple named interfaces without an owner or consumer able to explain why.

For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders :: **",
        "inventory :: *",
        "billing",
        "customers"
    }
)
package com.acme.shipping;
```

If `shipping` only needs `OrderLookup` and `ReservationService`, the declaration above grants excessive permission. It can be narrowed to:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders",
        "inventory :: reservation"
    }
)
package com.acme.shipping;
```

Narrowing the allowlist makes API changes in the provider module less likely to accidentally break consumers. It also makes code reviews clearly show the contracts a module actually relies on.

## Identify Overly Narrow or Missing Allowlists

Overly narrow allowlists often happen when:

- The consumer imports a named interface but declares only the module name incorrectly.
- The module name in the entry does not match `id`.
- The named interface name is misspelled or has wrong casing.
- The consumer needs both the root API and a named interface but allows only one of them.
- New code adds a dependency without updating metadata.

For example, a consumer uses both `OrderLookup` at the root and `OrderCompleted` in `orders::events`, but only declares:

```java
@org.springframework.modulith.ApplicationModule(allowedDependencies = "orders :: events")
package com.acme.notifications;
```

If the consumer truly needs the root API as well, declare both:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "orders :: events" }
)
package com.acme.notifications;
```

Do not use `orders :: **` just to avoid listing two entries if the team wants to keep dependencies explicit and reviewable per API.

## `allowedDependencies` Does Not Expose Internal Packages

This is a common design mistake: a consumer imports a type from an internal package, verification fails, and the reviewer adds that module to `allowedDependencies` hoping to allow access.

For example:

```java
import com.acme.orders.internal.JpaOrderRepository;
```

Adding `orders` or `orders :: **` is not the right fix for an internal package. The `**` wildcard covers the root API and exposed named interfaces; it does not turn every internal package into a named interface.

Choose one of these approaches instead:

- Move the required business interface and DTO to the root package.
- Annotate an additional API package with `@NamedInterface`.
- Move the responsibility to the module that owns the data or logic.
- Use an application event if the consumer only needs to react to a fact that occurred.

Do not expose repositories, JPA entities, or implementations just to pass verification. That strips boundaries of meaning and locks consumers into implementation details.

## Check Dependency Direction and Ownership

An entry may be syntactically valid yet architecturally unsound. Reviewers should ask:

- Does the consumer module truly own the use case making the call?
- Is the provider module offering the capability through a stable API?
- Is there a reverse dependency forcing the provider to know about the consumer?
- Are two modules sharing entities or repositories instead of communicating through contracts?
- Does the dependency create a cycle in the module graph?
- Would an application event be more appropriate than a direct service call?

For example, if `orders` imports `shipping.ShippingService` solely to calculate shipping fees, responsibilities may be inverted. `orders` could define an SPI for a provider to implement, or invoke an appropriate public capability aligned with the agreed dependency direction. Do not resolve this by adding `orders` to `shipping`'s allowlist if the actual code dependency runs in the opposite direction.

`allowedDependencies` does not fix cycles. If `orders` depends on `shipping` and `shipping` also depends on `orders`, review ownership, split contracts, or use events to eliminate one edge. Then run verification to confirm the graph is cycle-free.

## Distinguish Direct Dependencies from Transitive Dependencies

A module's allowlist should reflect the modules its own code directly references. If `shipping` uses `orders`'s API, and `orders` internally uses `customers`, that does not automatically mean `shipping` needs `customers` in its allowlist.

Add `customers` only if code inside `shipping` actually references types belonging to that module. Avoid expanding dependencies based on the reasoning that module A depends on B, B depends on C, so A must also need permission to use C.

If a public API leaks another module's type in its signature, consumers can form a direct dependency on that type. This is why you must review generic types, return types, superclasses, and annotations—not just the `import` statements visible at the top of the file.

## Enforce Decisions with `ApplicationModules.verify()`

An architecture test checks actual dependencies against module metadata:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

If you need to inspect detailed messages before the test fails:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations();

violations.getMessages().forEach(System.err::println);
violations.throwIfPresent();
```

Verification detects unpermitted dependencies, internal package accesses, and dependency cycles. It cannot evaluate the business rationale behind an allowlist entry. Reviewers must still confirm that the dependency is necessary and points in the right direction.

Even when the model test passes, re-read the allowlist to spot redundant permissions. A passing test only proves current dependencies do not violate rules; it does not prove the rules are as narrow as possible or that the module design is optimal.

## Review Per Pull Request Change

When a pull request adds or modifies `allowedDependencies`, reviewers should ask for evidence:

| Review Item | Expected Evidence |
|---|---|
| Consumer module | Exact root package and logical identifier |
| Types used | Concrete imports, signatures, or event contracts |
| Provider module | Base package and owner of the type |
| API surface | Exact root package or named interface name |
| Dependency rationale | Use case the consumer needs to fulfill |
| Rule breadth | Narrowest entry meeting the need; justification if wildcard is used |
| Dependency direction | Does not introduce undesired reverse edges or cycles |
| Verification | Output of `ApplicationModules.verify()` |
| Necessity | Unused entries removed or scheduled for removal |

If a new entry is justified only with "to make the test pass," require architectural justification before approving.

## Design Review Checklist

- [ ] Every entry corresponds to a direct dependency that the code genuinely needs.
- [ ] Module identifiers come from `id` or detected module names, not from display names.
- [ ] Named interface names match `@NamedInterface` exactly.
- [ ] Types used by the consumer reside in the root API or an exposed named interface.
- [ ] `allowedDependencies` is not used to open internal packages.
- [ ] `*` or `**` is not used when a narrower API suffices.
- [ ] Transitive dependencies are not added if the consumer does not directly reference that module.
- [ ] No reverse dependencies or cycles are created between modules.
- [ ] Every dependency has a business rationale and an explainable owner.
- [ ] Unused entries have been removed.
- [ ] `ApplicationModules.verify()` passes in CI.
- [ ] API and dependency changes are reflected in module documentation.

## Self-Assessment Exercise

An application has three modules: `orders`, `inventory`, and `shipping`.

- `shipping` imports `OrderLookup` from `orders`'s root package.
- `shipping` imports `ReservationService` from the `inventory::reservation` named interface.
- `shipping` does not use `orders`'s events.
- `shipping` does not import any types from `billing`.

Current metadata of `shipping`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders :: **",
        "inventory :: *",
        "billing"
    }
)
package com.acme.shipping;
```

Perform a design review:

1. Which entries grant broader permission than needed?
2. Why is `orders :: **` broader than necessary?
3. Why does `inventory :: *` fail to reflect the exact contract the consumer uses?
4. Why should `billing` be removed?
5. What minimal allowlist accurately reflects actual dependencies?
6. What should you check if verification still reports `ReservationService` as internal?

An appropriate outcome is:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders",
        "inventory :: reservation"
    }
)
package com.acme.shipping;
```

If verification still reports `ReservationService` as internal, check whether the `com.acme.inventory.reservation` package is annotated with `@NamedInterface("reservation")`. An allowlist only permits an already exposed API; it does not expose a package on its own.

## Conclusion

A good `allowedDependencies` declaration accurately reflects direct dependencies and grants the narrowest permission sufficient for the consumer. Reviews must trace from actual types to module identifiers, root APIs, or named interfaces, then inspect dependency direction and business rationale. Avoid wildcards and speculative dependencies without a clear need; do not use allowlists to open internal packages or mask dependency cycles. `ApplicationModules.verify()` provides technical evidence, while reviewers remain responsible for assessing the necessity and quality of every edge in the module graph.

## References

- [Spring Modulith Reference — Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
