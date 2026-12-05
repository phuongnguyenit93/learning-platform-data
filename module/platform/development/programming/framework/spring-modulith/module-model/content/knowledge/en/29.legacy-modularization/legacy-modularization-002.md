# When to Use an Open Module to Start Migration?

When introducing Spring Modulith into a long-standing Spring Boot application, the source code often lacks clear package boundaries. A business module may contain multiple subpackages, and other modules may directly reference services, repositories, entities, or helpers buried deep inside those packages. If you apply Spring Modulith's closed module rules right away, too many legacy dependencies may be flagged as violations all at once.

In the early stages of migration, you can mark an existing module as `OPEN`. This allows other modules to continue accessing the internal types of that module while the team incrementally designs public APIs and migrates consumers. An open module is a transitional mechanism to bring a legacy architecture into a verifiable model; it is not the end goal of a mature modular monolith.

## 1. When does a legacy module need to be opened?

Suppose the `com.acme.shop` application already has a `legacy` package containing several features developed over many years:

```text
com.acme.shop
├── ShopApplication.java
├── legacy
│   ├── billing
│   │   ├── BillingService.java
│   │   └── internal
│   │       └── LegacyTaxCalculator.java
│   ├── customer
│   │   └── CustomerRepository.java
│   └── persistence
│       └── LegacyEntityManager.java
├── orders
│   └── OrderService.java
└── inventory
    └── InventoryService.java
```

The `orders` and `inventory` modules may be directly using classes located in `legacy.billing.internal`, `legacy.customer`, or `legacy.persistence`. The team cannot migrate all consumers at once because those types are used across multiple business flows.

An open module is suitable when all of the following conditions hold:

- The legacy package can already be recognized as a distinct module in the module model.
- Multiple existing consumers depend on subpackages of that module.
- Designing and migrating all contracts to public APIs requires multiple steps or coordination across multiple teams.
- The team wants to begin verifying module structure and migrating other parts while keeping the legacy area working.
- There is a clear plan to reduce internal accesses and close the module after migration.

If there are only one or two unexposed dependencies, consider placing the needed contract in the root package or creating a Named Interface. Opening the entire module for such a small case makes the access scope broader than actually needed.

## 2. What does an open module change?

By default, an application module has type `CLOSED`. A closed module only allows other modules to access the default API package and subpackages exposed via Named Interfaces. All remaining subpackages are considered internal.

When `type = Type.OPEN` is declared, Spring Modulith changes how access is verified:

1. Other modules are allowed to access internal types of the open module.
2. Types in the root package and subpackages are placed in the unnamed named interface, except types/packages explicitly assigned to a Named Interface.
3. The open module is still recognized in the application module model, but under the current API, it is excluded from the dependency cycle detection algorithm.

This third point is critical when assessing risk. If a dependency cycle passes through an open module, Spring Modulith's cycle check may not detect that cycle. Therefore, passing `ApplicationModules.verify()` while an open module exists must not be taken as proof that the entire dependency graph is cycle-free.

| Property | `CLOSED` Module | `OPEN` Module |
|---|---|---|
| Cross-module access to internal packages | Checked and disallowed by default | Permitted under open module rules |
| Types in subpackages | Internal unless explicitly exposed | Included in the unnamed interface unless assigned to a Named Interface |
| Dependency cycle check | Participates | Excluded from the cycle detection algorithm |
| Appropriate role | Target state once boundaries are clear | Controlled legacy transition phase |

An open module does not change Java modifiers, does not turn package-private classes into `public`, does not move packages, and does not alter Spring component scanning. It adjusts how Spring Modulith models and verifies access between modules.

## 3. Marking a legacy package as OPEN

Place `package-info.java` in the root package of the module to be opened. For example, the file `src/main/java/com/acme/shop/legacy/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.legacy;
```

After this declaration, `legacy` becomes an open application module. Subpackages such as `legacy.billing`, `legacy.billing.internal`, `legacy.customer`, and `legacy.persistence` are treated as part of the `legacy` module, unless a package is declared as a separate nested application module.

Do not place this annotation on the application-wide root package `com.acme.shop`, because that would open the scope of the entire application rather than just the legacy module being migrated. Place the annotation on the exact module base package.

If the project uses Kotlin and does not have `package-info.java`, you can declare `@ApplicationModule(type = ApplicationModule.Type.OPEN)` on a metadata type in the root package and annotate that type with `@PackageInfo` as supported by Spring Modulith.

## 4. Consumers can continue using internal types

Suppose `LegacyTaxCalculator` resides in an internal package:

```java
package com.acme.shop.legacy.billing.internal;

import java.math.BigDecimal;

public class LegacyTaxCalculator {

    public BigDecimal calculate(BigDecimal netAmount) {
        return netAmount.multiply(new BigDecimal("0.10"));
    }
}
```

The `orders` module currently depends directly on that class:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;

import com.acme.shop.legacy.billing.internal.LegacyTaxCalculator;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final LegacyTaxCalculator taxCalculator;

    public OrderService(LegacyTaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public BigDecimal calculateTax(BigDecimal netAmount) {
        return taxCalculator.calculate(netAmount);
    }
}
```

In a closed module, the dependency on `legacy.billing.internal` would violate module boundaries. When `legacy` is opened, Spring Modulith allows access to that internal type during the migration.

If `orders` declares an allow-list via `allowedDependencies`, the dependency on the `legacy` module must still be permitted. An open module widens the accessible types inside the target module; it does not remove the allow-list rules declared by the source module.

For example, `src/main/java/com/acme/shop/orders/package-info.java` may contain:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "legacy"
)
package com.acme.shop.orders;
```

In this example, `orders` is allowed to depend on `legacy`; because `legacy` is an open module, the consumer can continue referencing types in its subpackages. Restrict the allow-list to only the necessary modules rather than adding every module to the list.

## 5. An open module is a stepping stone for splitting

A practical roadmap can start by identifying a large legacy area, then gradually extracting contracts and consumers:

```mermaid
flowchart TD
    A[Legacy packages without clear boundaries] --> B[Identify legacy as an application module]
    B --> C[Mark legacy as OPEN]
    C --> D[Add new business modules]
    D --> E[Migrate consumers to API or Named Interface]
    E --> F[Reduce access to internal packages]
    F --> G[Close the legacy module]
    G --> H[Re-verify boundaries and dependency graph]
```

**Phase 1 — Bring legacy into the module model.** Pick a base package with reasonably clear responsibilities, declare it as an application module, and record which consumers depend on its subpackages. There is no need to move every class right away.

**Phase 2 — Open the module deliberately.** Use `type = Type.OPEN` so existing dependencies that cannot be moved yet do not block setting up the module model. Document the source modules using `legacy` and the internal packages being referenced.

**Phase 3 — Create stable APIs.** For each group of behaviors that must be shared, design a facade, interface, DTO, or event contract in the root package or a Named Interface. The API should reflect the business capability consumers need, not expose internal repositories, entities, or helpers merely because they already exist.

**Phase 4 — Migrate consumers one by one.** Replace internal imports with the new API. Migrate by business flow or consumer group so each change can be reviewed and tested independently. Keep adapters or facades inside `legacy` for compatibility during the transition if needed.

**Phase 5 — Narrow down access.** Once an internal package is no longer used by other modules, keep it within the implementation of `legacy`. If a contract must be shared long-term, expose that exact package with `@NamedInterface`.

**Phase 6 — Close the module.** Once consumers have moved to exposed contracts, remove `type = Type.OPEN` or set the module type to `CLOSED`. Re-run verification to locate any remaining internal accesses and resolve them before finishing.

## 6. Separating contracts from implementation while the module is OPEN

Suppose multiple consumers are using `LegacyTaxCalculator`. The team decides to create a stable contract in the Named Interface `legacy::api`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.legacy.api;
```

```java
package com.acme.shop.legacy.api;

import java.math.BigDecimal;

public interface TaxCalculator {

    BigDecimal calculate(BigDecimal netAmount);
}
```

The legacy implementation can be adjusted to implement the interface:

```java
package com.acme.shop.legacy.billing.internal;

import java.math.BigDecimal;

import com.acme.shop.legacy.api.TaxCalculator;
import org.springframework.stereotype.Component;

@Component
class LegacyTaxCalculator implements TaxCalculator {

    @Override
    public BigDecimal calculate(BigDecimal netAmount) {
        return netAmount.multiply(new BigDecimal("0.10"));
    }
}
```

The consumer switches to depending on the interface:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;

import com.acme.shop.legacy.api.TaxCalculator;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final TaxCalculator taxCalculator;

    public OrderService(TaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public BigDecimal calculateTax(BigDecimal netAmount) {
        return taxCalculator.calculate(netAmount);
    }
}
```

Once the consumer uses the new API, you can narrow the dependency in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "legacy::api"
)
package com.acme.shop.orders;
```

Exposing `legacy::api` does not require closing all of `legacy` immediately. The team can migrate consumers one by one, track remaining internal accesses, and close the module when ready. While `legacy` remains an open module, other types not assigned to a Named Interface are still placed in the unnamed interface; therefore, the allow-list should be maintained accurately according to the contracts consumers use.

## 7. Limitations and risks to manage

An open module reduces architectural enforcement for that module itself. Key risks include:

**Internal dependencies may keep growing.** Because consumers can access subpackages, new code may introduce additional imports of internal repositories, entities, or helpers. Without monitoring, temporary openness becomes permanent.

**Implementation details easily get treated as APIs.** When multiple consumers use the same internal class, the team can find it hard to change signatures or class structure. Creating stable facades and DTOs should be prioritized during migration.

**Cycle detection has blind spots.** Open modules are excluded from the dependency cycle detection algorithm under the current API. Cycles involving an open module may not be reported by Spring Modulith's cycle check. Monitor dependencies using additional rules or appropriate analysis tools while the module remains open.

**Passing verification does not mean boundaries are closed.** When an open module allows internal access, `ApplicationModules.verify()` may not report accesses the team still intends to eliminate long-term. Establish separate migration criteria, such as reducing external consumer references to internal packages down to zero before closing the module.

**Too many open modules undermine verification value.** If most of the application is marked open, Spring Modulith can barely protect the boundaries the team is trying to establish. Only open specific legacy modules with a genuine transition need.

An open module also does not automatically allow every dependency regardless of configuration. If a consumer module declares `allowedDependencies`, the dependency on the target module must still appear in the allow-list. Treat these as two separate questions: is the source module allowed to depend on the target module, and does the referenced type belong to the API exposed by the target module?

## 8. Measuring progress before closing a module

Do not rely solely on a passing build to decide whether an open module can switch back to closed. Track concrete metrics:

| Metric | Target before closing |
|---|---|
| Consumers importing legacy `internal` packages | Zero external consumers remaining |
| Dependencies on the legacy module | Only approved consumers remain |
| Contracts needed long-term | Moved to the root package or an explicit Named Interface |
| APIs returning entities or persistence projections | Replaced with DTOs or appropriate business contracts |
| Dependency cycles involving legacy | Checked separately since open modules are excluded from cycle detection |
| Architecture test | Passes after legacy is closed |

You can use code search or a custom ArchUnit rule in the project to count consumers referencing packages such as `..legacy..internal..`. Keep tracking these counts throughout the migration to see how many internal dependencies each change eliminates.

Once no external internal accesses remain, switch `legacy` to closed and re-run `ApplicationModules.of(ShopApplication.class).verify()`. Any remaining errors provide a concrete list of dependencies that violate boundaries or contracts that have not been exposed properly.

## 9. Example of verifying a module after closing

The architecture test can still use the same verification call:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Once `legacy` is closed, an access from `orders` to `legacy.billing.internal.LegacyTaxCalculator` is checked as an internal package access. The consumer must use the exposed `legacy.api.TaxCalculator`. If another consumer needs a different contract, add a corresponding Named Interface rather than reopening the entire module.

If the test still passes after closing the module, verify dependency cycles and any additional project rules as well. This ensures the migration not only eliminates package access errors but also maintains an understandable dependency graph.

## 10. Self-check exercise

In the `com.acme.shop` application, the `legacy` module contains packages `billing`, `customer`, and `persistence`; `orders` is importing `legacy.billing.internal.LegacyTaxCalculator`.

| Scenario | Appropriate action | Reason |
|---|---|---|
| Multiple modules use several legacy subpackages and cannot migrate immediately | Mark only `legacy` as `OPEN` | Brings the legacy area into the module model without modifying all consumers at once |
| Only one consumer needs one interface from a subpackage | Create a Named Interface and declare the corresponding dependency | Smaller exposure scope than opening the entire module |
| `orders` has switched to `legacy::api` | Narrow `orders`'s `allowedDependencies` to `legacy::api` | The consumer only needs the exposed contract |
| No consumers access internal packages anymore | Switch `legacy` to `CLOSED` and run verification | Restores boundary and cycle checks for the module |
| Verification passes while `legacy` is still `OPEN` | Continue checking internal access lists and cycles separately | An open module weakens part of verification's protection |

Try executing a small roadmap in a trial branch:

1. Mark `legacy` as open using `@ApplicationModule(type = ApplicationModule.Type.OPEN)`.
2. Create an API or Named Interface for a capability that `orders` uses.
3. Switch `OrderService` from the internal class to the public contract.
4. Narrow `orders`'s `allowedDependencies` if the module uses an allow-list.
5. Verify that consumers no longer reference `legacy`'s internal packages.
6. Close `legacy`, run `ApplicationModules.verify()`, and resolve any remaining violations.

After the exercise, you should be able to explain why an open module is useful when starting to modularize a legacy codebase, which rules are relaxed, why cycle detection has blind spots, and what conditions must be met before switching a module back to closed.

## References

- [Spring Modulith — Fundamentals: Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [API — ApplicationModule.Type](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
