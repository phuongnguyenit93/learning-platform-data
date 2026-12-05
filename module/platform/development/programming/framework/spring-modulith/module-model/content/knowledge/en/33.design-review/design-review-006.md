# Deciding Whether to Use an Open Module

When introducing Spring Modulith into a legacy application, a team may discover that many modules directly reference classes residing in subpackages of other modules. Closing all those packages immediately can require extensive refactoring and create risk for a working system. Spring Modulith provides the `OPEN` application module type to support a gradual transition.

Deciding to use `OPEN` should be treated as an intentional architectural choice. It makes it possible to model a legacy module whose internal packages are still used by many other modules, while at the same time weakening encapsulation checks and part of dependency cycle verification. For new modules or modules that already have a stable API, the default `CLOSED` type is usually the better choice.

## 1. What Does `OPEN` Change in the Module Model?

Spring Modulith treats an application module as a unit with a provided API, internal implementation, and dependencies required from elsewhere. With a `CLOSED` module, only the root package and exposed named interfaces form the API surface available to other modules. All remaining subpackages are considered internal.

Example `inventory` module:

~~~text
com.example
├── Application.java
├── inventory
│   ├── InventoryManagement.java
│   ├── api
│   │   ├── package-info.java
│   │   └── StockAvailability.java
│   └── internal
│       ├── StockRepository.java
│       └── StockPolicy.java
└── shipping
    └── ShippingService.java
~~~

In a `CLOSED` module, `shipping` can depend on `InventoryManagement` in the root package or `StockAvailability` if the `api` package is annotated with `@NamedInterface`. Importing `StockRepository` or `StockPolicy` from `inventory.internal` is treated by Spring Modulith as a module boundary violation.

With an `OPEN` module, Spring Modulith changes how verification behaves:

- Access to the module's internal types from other modules is generally allowed.
- Types in the root package and subpackages are placed into the unnamed named interface, except those explicitly assigned to a named interface.
- `OPEN` modules are excluded from the dependency cycle detection algorithm.

Thus, `OPEN` relaxes encapsulation at the application module level. It does not change Java visibility rules, does not automatically create Spring beans, and does not alter component scanning.

## 2. Declaring an `OPEN` Module

The default application module type is `CLOSED`. To switch the `inventory` module to `OPEN`, declare the annotation in `package-info.java` in the root package:

~~~java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.inventory;
~~~

If `package-info.java` already has `allowedDependencies` or `displayName`, keep those attributes in the same annotation:

~~~java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN,
        displayName = "Inventory Management",
        allowedDependencies = "orders"
)
package com.example.inventory;
~~~

Use only one `@ApplicationModule` declaration per package. Combine the needed attributes rather than creating multiple competing package annotations.

You can check the module type in the model:

~~~java
var modules = ApplicationModules.of(Application.class);

var inventory = modules.getModuleByName("inventory")
        .orElseThrow();

System.out.println(inventory.isOpen());
~~~

This snippet illustrates checking whether a module is recognized as `OPEN`. Use the API matching the Spring Modulith version managed in your project.

## 3. `OPEN` Is Not a Well-Designed API

When a module is `OPEN`, types in its subpackages are treated as belonging to the unnamed named interface unless already assigned to a specific named interface. This allows consumers to reference public types across multiple packages inside the module.

For example, `shipping` might be injecting an internal class directly:

~~~java
package com.example.shipping;

import com.example.inventory.internal.StockRepository;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final StockRepository stockRepository;

    ShippingService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
~~~

When `inventory` is `CLOSED`, referencing `StockRepository` violates application module encapsulation. If `inventory` is switched to `OPEN`, internal package access verification may accept this reference, provided Java visibility rules allow the type and member access.

That does not mean `StockRepository` has become a good business contract. The consumer still depends on `inventory`'s persistence model, data queries, and implementation. If the repository changes or data is reorganized, `shipping` may have to change as well.

`OPEN` lets a legacy system be modeled during a transition period. It does not solve existing coupling on its own.

## 4. Distinguish `OPEN` from `allowedDependencies`

These two configurations address two different questions:

| Configuration | Question Answered | Impact |
|---|---|---|
| `type = OPEN` | Does the provider module hide internal packages from consumers? | Allows referencing internal types under `OPEN` verification rules |
| `allowedDependencies` | Which modules is the consumer module permitted to depend on? | Restricts the modules the consumer may reference |

For example, `inventory` is declared `OPEN`:

~~~java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.inventory;
~~~

The `shipping` module can still restrict its own dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.shipping;
~~~

In this example, `OPEN` relaxes access to `inventory`'s internal packages. `allowedDependencies` on `shipping` still limits which modules `shipping` is allowed to depend on. If `shipping` declares that it only allows `orders`, depending on `inventory` is still rejected by the allowlist even though `inventory` is `OPEN`.

Therefore, do not use `OPEN` as a way to bypass all dependency rules. Evaluate provider encapsulation and consumer allowlists separately.

## 5. Assess the Impact on Architecture Verification

Spring Modulith verification checks multiple rules, including cyclic dependencies, module API access, and `allowedDependencies`. `OPEN` directly impacts several of these checks.

| Rule | `CLOSED` Module | `OPEN` Module |
|---|---|---|
| Accessing internal packages from other modules | Rejected | Generally allowed |
| Exposed types in subpackages | Requires an appropriate named interface | Included in the unnamed named interface unless already in another named interface |
| Consumer dependency allowlist checks | Still enforced if consumer declares one | Still enforced if consumer declares one |
| Participation in dependency cycle detection | Yes | Excluded from the algorithm |

An important consideration is excluding `OPEN` modules from the cycle detection algorithm. If an `OPEN` module sits in the middle of a dependency chain, the team no longer receives the same level of cycle-detection protection as with `CLOSED` modules. Enabling `OPEN` can therefore make certain dependency relationships harder to control.

Do not conclude that all dependency cycles in the application are ignored just because one module is `OPEN`. Inspect the verification output and the project's actual dependency model; the key point is that `OPEN` modules do not participate in cycle detection like `CLOSED` modules do.

## 6. When Can `OPEN` Be Acceptable?

`OPEN` can be a reasonable transitional decision when several of the following conditions hold together:

- A legacy application already has many consumers depending on the module's subpackages.
- Internal types are widely referenced and migrating all consumers at once carries high risk.
- The team is introducing Spring Modulith to map dependencies before restructuring.
- A stable API cannot be defined immediately because actual consumer use cases still need to be surveyed.
- The team has a clear plan to migrate internal references to APIs or named interfaces in phases.

In this case, `OPEN` lets you start governing modules while preserving compatibility with existing code. The team can record dependencies, enforce module limits on consumers, and migrate contracts incrementally without rewriting the entire application at once.

A fitting example is when `inventory` has been identified as a business module, yet `shipping`, `orders`, and `reporting` directly call multiple types in `inventory.internal`. The team can temporarily leave `inventory` `OPEN` while building `StockAvailability`, `StockReservation`, and other business APIs.

## 7. When Should You Keep `CLOSED`?

`CLOSED` should be preferred when:

- The module is newly designed and does not yet have many legacy consumers.
- The root package and named interfaces already reflect the contracts the module intends to provide.
- Consumers can be migrated to public APIs with an acceptable scope of change.
- The team wants Spring Modulith to catch every reference to internal packages early.
- The module is a core business area with rules and data that must be protected from direct access.
- The team needs to retain full dependency cycle checks for the module.

In a modular monolith with well-established boundaries, leaving a module `OPEN` is usually a sign to revisit its package structure. It is better to expose the exact contracts needed and keep implementations, repositories, and entities inside internal packages.

## 8. Decision Matrix

You can use the following matrix during a design review:

| Question | If Yes | Decision Direction |
|---|---|---|
| Is this a new module or one being redesigned? | APIs can be defined before legacy consumers exist | Prefer `CLOSED` |
| Are many consumers referencing internal packages? | Closing immediately could force a massive refactoring wave | Consider temporary `OPEN` |
| Are the use cases consumers need already well known? | Small, stable contracts can be designed | Prefer `CLOSED` and named interfaces |
| Are not all consumers or used internal types known yet? | Dependencies need to be surveyed first | Time-boxed `OPEN`, paired with a measurement plan |
| Is module-level dependency cycle protection needed? | `OPEN` reduces detection of cycles involving the module | Prefer `CLOSED` |
| Is there no owner or milestone to close `OPEN`? | No mechanism to end the transitional state | Do not enable `OPEN` |

An `OPEN` decision should only be approved when the team can answer three questions: why opening is needed, who is responsible for narrowing it, and what criteria permit switching back to `CLOSED`.

## 9. Roadmap to Transition from `OPEN` Back to `CLOSED`

Treat `OPEN` as an observable transitional state with exit criteria. A practical roadmap includes these steps:

1. **Map consumers.** Use IDE Find Usages, import searches, and the `ApplicationModules` model to record which modules reference the provider's subpackages.
2. **Classify references.** Separate business needs from technical references such as repositories, entities, mappers, or implementation services.
3. **Design APIs.** Create interfaces in the root package or named interfaces for each contract group such as `api` or `spi`.
4. **Create adapters inside the provider.** Keep business logic and persistence inside the owning module, translating results to stable API types.
5. **Migrate consumers one by one.** Replace internal dependencies with constructor injection via public contracts, or use application events if communication semantics fit.
6. **Restrict dependencies.** Add `allowedDependencies` on consumers to explicitly declare permitted modules or named interfaces.
7. **Re-measure internal references.** Confirm no external consumer still uses the provider's internal packages.
8. **Close the module.** Remove `type = OPEN`; the module returns to the default `CLOSED`. Re-run architecture tests and resolve any remaining violations.

For example, after migrating consumers to `StockAvailability`, the `inventory` module can be narrowed to:

~~~text
com.example.inventory
├── package-info.java
├── StockAvailability.java
├── api
│   └── StockReservation.java
└── internal
    ├── StockRepository.java
    └── StockPolicy.java
~~~

The root package and `api` named interface become the exposed surface. Consumers no longer reference `StockRepository` or `StockPolicy`.

Once migration is complete, `package-info.java` can use the default `CLOSED` type or declare it explicitly:

~~~java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.example.inventory;
~~~

Omitting the `type` attribute also returns the module to `CLOSED` because that is the annotation's default value.

## 10. Verify the Decision with Architecture Tests

Create a test to verify the module model:

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

While `inventory` is still `OPEN`, the test may accept references to `inventory`'s internal packages. Once `inventory` is switched back to `CLOSED`, those references must be replaced by APIs or named interfaces; if any remain, `verify()` will report violations.

You can print the model to see which modules are `OPEN` and which types are detected as exposed:

~~~java
var modules = ApplicationModules.of(Application.class);

modules.forEach(System.out::println);
~~~

The model output helps review module arrangement and Spring bean visibility. Use this output to cross-check against design decisions, rather than replacing a thorough review of consumer dependencies and use cases.

## 11. Document the Architectural Decision

When a design review approves `OPEN`, record the decision in an ADR or the project's architecture documentation. A decision can use the following template:

~~~text
Decision: inventory is temporarily OPEN

Context:
- shipping, orders and reporting currently reference inventory sub-packages.
- Immediate encapsulation would require a broad coordinated refactor.

Reason:
- Introduce Spring Modulith verification incrementally.
- Preserve existing behavior while consumers migrate.

Risks:
- Internal package access is generally allowed.
- inventory is excluded from module cycle detection.
- Consumers may become more coupled to persistence details.

Mitigations:
- Record all external references to inventory internals.
- Introduce StockAvailability and StockReservation APIs.
- Move one consumer at a time.
- Add allowedDependencies to consumer modules where appropriate.

Owner:
- Inventory team

Exit criteria:
- No external module references inventory.internal.
- Consumers use the published API or named interfaces.
- ApplicationModules.verify() passes with inventory CLOSED.
Target review date:
- A date agreed by the owning team
~~~

Do not leave an `OPEN` decision solely in an annotation. The rationale, risks, and exit criteria should be shared and understood by both reviewers and the module-owning team.

## 12. Design Review Checklist

- [ ] Identify the module proposed to be switched to `OPEN`.
- [ ] Confirm the module has multiple legacy consumers accessing internal packages.
- [ ] List all consumers and internal types currently referenced.
- [ ] Explain why all consumers cannot be migrated to APIs immediately.
- [ ] Assess impacts on encapsulation and cycle detection.
- [ ] Confirm `allowedDependencies` still accurately represents module relationships on the consumer side.
- [ ] Identify the owner responsible for migration.
- [ ] Record review milestones and criteria for returning to `CLOSED`.
- [ ] Maintain architecture tests to observe changes in dependencies.
- [ ] After migration, remove `OPEN` and confirm `verify()` succeeds.

If you cannot identify the consumers, owner, or criteria for closing `OPEN`, the decision lacks enough information to be approved as a transitional state.

## 13. Design Review Exercise

Evaluate the following scenario:

An application has `inventory`, `orders`, `shipping`, and `reporting` modules. The `inventory` module contains `StockRepository`, `StockPolicy`, and `StockReservationService` in its `internal` package. Currently, both `shipping` and `reporting` import `StockRepository`; `orders` calls `StockReservationService` directly. The team wants to introduce Spring Modulith in this sprint but cannot refactor all three consumers yet.

Carry out these tasks:

1. Record dependencies from `shipping`, `reporting`, and `orders` to `inventory.internal`.
2. Identify the actual use case of each consumer: checking stock, reading quantities, or reserving stock.
3. Propose appropriate public contracts, such as `StockAvailability` and `StockReservation`.
4. Evaluate setting `inventory` to `OPEN` temporarily during mapping and migration.
5. State the impact on internal package verification and dependency cycles.
6. Identify required `allowedDependencies` on each consumer.
7. Propose an order for migrating consumers so each change can be reviewed and tested independently.
8. Write exit criteria for returning `inventory` to `CLOSED`.
9. Make a final decision: temporary `OPEN` or keep `CLOSED` and refactor immediately, with rationale and accepted risks.

A good review must specify who is permitted to access which contracts, why `OPEN` is needed in this specific context, which risks are accepted during the transition, and what evidence proves the module is ready to be closed.

## References

- [Open Application Modules – Spring Modulith Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModule.Type API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [ApplicationModule Annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
