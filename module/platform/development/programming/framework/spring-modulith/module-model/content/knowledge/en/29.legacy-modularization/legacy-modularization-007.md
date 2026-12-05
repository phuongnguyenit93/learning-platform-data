# Gradually Migrating to allowedDependencies

## Why migrate step by step?

A long-standing Spring Boot application often has many packages depending directly on one another. Business classes may import repositories, entities, or services from other modules' packages. When first introducing Spring Modulith, those relationships may not follow the desired module boundaries yet.

If you enforce a dependency allowlist across the entire application immediately, numerous legacy violations surface at once. The development team struggles to distinguish newly introduced architectural errors from pre-existing relationships, while having to modify far too much code in a single pass.

Spring Modulith allows declaring `allowedDependencies` per module. When a module declares this list, code inside that module may only depend on the listed modules or named interfaces. Modules without this declaration keep the default dependency checks. Therefore, you can migrate one module at a time, clean up one group of dependencies, and gradually expand control.

The goal is to turn existing dependency relationships into explicit contracts, then narrow each contract down to the proper public API.

## Understanding the exact scope of allowedDependencies

`allowedDependencies` is the list of modules that the annotated module is permitted to depend upon. The rule is directional: it constrains outgoing dependencies from the marked module.

For example, if the `orders` package is annotated as follows:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "catalog", "customers" }
)
package com.acme.shop.orders;
~~~

then code inside `orders` may only depend on the allowed APIs of `catalog` and `customers`, plus types outside any application module. Whether another module may depend on `orders` is checked against that consuming module's own metadata.

Distinguish three states:

| Declaration | Meaning |
|---|---|
| `allowedDependencies` not declared | No explicit dependency allowlist is applied to this module |
| `allowedDependencies` with module names or named interfaces | Only the listed dependencies are permitted |
| `allowedDependencies` is an empty array | The module is not permitted to depend on any other application module |

An empty array does not mean "dependencies unknown yet." It is a strict rule: the module cannot depend on any other application module. Therefore, do not add an empty declaration to a legacy module before confirming it is genuinely independent.

Spring Modulith still verifies other architectural rules even when a module has not declared an allowlist. Key rules include having no dependency cycles between modules and accessing only exposed API packages of other modules. `allowedDependencies` adds another layer of control to restrict which modules are permitted as dependencies.

## Assessing the current state before adding an allowlist

Start by building the module model from the application class and running verification:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

If the application has many pre-existing violations, you can collect the list first to plan remediation:

~~~java
var modules = ApplicationModules.of(ShopApplication.class);

modules.detectViolations()
    .forEach(System.out::println);
~~~

Record the following details for each relationship:

- Which target module is the source module importing or calling?
- Does the referenced type live in the root package, a named interface, or an internal package?
- Is that dependency genuinely required by the business domain?
- Can direct calls be replaced by a public API or an application event?
- Can the module owning the accessed type expose a smaller contract?

Do not derive the `allowedDependencies` list solely from package names. Base it on actual dependencies in the source code and decide which relationships make business sense.

An initial inventory table might look like:

| Consuming module | Used module | Referenced type | Remediation |
|---|---|---|---|
| orders | catalog | catalog.api.ProductCatalog | Keep dependency via API |
| orders | customers | customers.internal.CustomerEntity | Replace with public API or DTO |
| billing | payments | payments.api.PaymentResult | Keep named interface |
| notifications | orders | orders.internal.OrderRepository | Switch to event or query API |

This table forms the baseline for writing accurate allowlists and breaking the work into small changes.

## Using OPEN as a temporary bridge for legacy modules

In a legacy system, a module may have multiple other packages accessing types deep inside its subpackages. Migrating all consumers to a public API may take several deployment waves.

Spring Modulith provides the `OPEN` module type to support incremental migration. Place the annotation on the root package of the legacy module:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.catalog;
~~~

An `OPEN` module allows other modules to access its internal types. Types in subpackages are also included in the module's unnamed interface, except for types explicitly assigned to a named interface.

This serves as a compatibility bridge for codebases gradually transitioning to a modular structure. It lets the team begin modeling modules without immediately moving every externally used type.

However, `OPEN` widens the API surface provided by the module. Once a module is well encapsulated, keeping `OPEN` usually signals that boundaries or package organization still need improvement. Track `OPEN` modules as transition work items with an owner and exit criteria.

`OPEN` and `allowedDependencies` answer two different questions:

- `OPEN` determines which types of this module other modules can access.
- `allowedDependencies` determines which modules or named interfaces the current module is permitted to depend on.

Do not use `OPEN` as a substitute for an allowlist, and do not confuse a consumer's allowlist with a provider's API exposure.

## Phase 1: Document existing dependencies

Suppose the `orders` module uses both `catalog` and `customers`. Some classes in `orders` call public APIs, while another class directly imports an internal entity of `customers`.

~~~java
package com.acme.shop.orders;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.customers.internal.CustomerEntity;
~~~

Before adding `allowedDependencies`, identify which relationships should stay and which need refactoring. If `customers` cannot be closed immediately because many consumers remain, you can temporarily mark `customers` as `OPEN` while planning API exposure.

Do not add a broad list along the lines of "allow all existing modules." Inventory accurately which modules `orders` actually needs. A dependency list is meaningful when it reflects design decisions, not just a copy of every current import.

## Phase 2: Declare initial valid dependencies

After determining that `orders` needs `catalog` and `customers`, declare the allowlist on the root package of `orders`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "customers"
    }
)
package com.acme.shop.orders;
~~~

At this step, the goal is to lock down the module-level dependency scope. If `orders` also directly depends on another unlisted module, verification reports a violation. Treat that as a signal to either add an intentional dependency or refactor the invalid relationship.

Declaring a module name like `catalog` permits using that module's root API package. If the module exposes an API in a subpackage via a named interface, declare that exact interface instead of broadening access unnecessarily.

## Phase 3: Narrow dependencies to named interfaces

Suppose `catalog` has a dedicated API package:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

The `orders` module only needs `ProductCatalog` and `ProductDetails` from this named interface. Update the allowlist:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

If `orders` still needs the root package of `catalog` for another API, list both dependencies according to actual need:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "catalog::api"
    }
)
package com.acme.shop.orders;
~~~

Common declaration forms:

| Value | Permitted scope |
|---|---|
| catalog | Root API package of `catalog` |
| catalog::api | The `api` named interface |
| catalog::* | All declared named interfaces, excluding the root package |
| catalog::** | The root package and all declared named interfaces |

Use `*` or `**` only when the module genuinely needs all corresponding interfaces. During migration, declaring a specific named interface usually defines the contract much more clearly.

## Phase 4: Refactor consumers off internal packages

Once the `customers` module has defined an appropriate API, create a public contract to replace consumer imports of `CustomerEntity`.

Example API:

~~~java
package com.acme.shop.customers.api;

public interface CustomerDirectory {
    CustomerDetails findById(String customerId);
}
~~~

Public data type:

~~~java
package com.acme.shop.customers.api;

public record CustomerDetails(
    String customerId,
    String displayName,
    String email
) {}
~~~

Expose the package:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.customers.api;
~~~

In `orders`, replace the internal entity import with the API:

~~~java
package com.acme.shop.orders;

import com.acme.shop.customers.api.CustomerDirectory;
import com.acme.shop.customers.api.CustomerDetails;
import org.springframework.stereotype.Service;

@Service
class OrderCustomerService {

    private final CustomerDirectory customers;

    OrderCustomerService(CustomerDirectory customers) {
        this.customers = customers;
    }

    CustomerDetails customerFor(String customerId) {
        return customers.findById(customerId);
    }
}
~~~

Then constrain `orders`'s allowlist:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog::api",
        "customers::api"
    }
)
package com.acme.shop.orders;
~~~

Once consumers no longer reference internal types of `customers`, switch `customers` from `OPEN` to `CLOSED` (or remove the `OPEN` declaration since `CLOSED` is the default). Run verification to catch any other consumers still using internal implementation details before closing the module.

## Phase 5: Repeat module by module

You do not need to convert every module at once. Pick a moderately scoped module and complete these steps:

1. Inventory the module's actual dependencies.
2. Identify the root APIs and named interfaces it needs to use.
3. Declare `allowedDependencies` with valid relationships.
4. Refactor internal imports into public APIs or event contracts.
5. Close the providing module if there is no longer a reason to keep it `OPEN`.
6. Run `ApplicationModules.verify()` and update architecture documentation.
7. Mark the module as migrated and pick the next module.

For example, the team can migrate `orders` first, followed by `billing` and `notifications`. Each completed module ends up with an explicit dependency list, making subsequent changes easier to evaluate.

## Integrating verification into CI

An architecture test should run in the CI pipeline to prevent new dependencies from bypassing allowlists:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When a pull request adds an import from a new module or accesses an internal package, verification fails if that relationship violates current rules.

Handle violation reports in order:

- Identify the module containing the code creating the dependency.
- Identify the target module and the referenced package/type.
- If the relationship is valid, expose an appropriate API and add the specific dependency.
- If the relationship is invalid, refactor to remove the dependency or switch the interaction to an event.
- Re-run verification and confirm the allowlist still reflects the intended design.

Do not edit the allowlist just to turn CI green. Every new dependency needs a business reason and a properly exposed API.

## Tracking migration progress

A team can track each module's status with a simple migration table:

| Module | Status | Next step |
|---|---|---|
| catalog | Temporarily OPEN | Migrate consumers off internal, then close module |
| customers | Temporarily OPEN | Expose API and move entity to internal |
| orders | Has allowedDependencies | Narrow dependencies to named interfaces |
| billing | No allowlist yet | Inventory current dependencies |
| notifications | Closed | Keep verification running in CI |

Set clear exit criteria for each module:

- Consumers use only root packages or exposed named interfaces.
- `allowedDependencies` lists only the necessary modules.
- No unlisted dependencies remain.
- The module no longer needs `OPEN` once internals are protected.
- Verification passes in CI.

If a module must stay `OPEN` because a consumer cannot be refactored yet, document the reason, owner, and next step. Do not treat `OPEN` as the finished state of modularization.

## Common mistakes during migration

**Adding an empty allowlist to a module that still has dependencies.** An empty array forbids all dependencies on other application modules. Inventory dependencies before choosing this configuration.

**Declaring dependencies on the provider module instead of the consumer.** `allowedDependencies` controls which modules the annotated module can use. Place the annotation on the root package of the module containing the code calling external APIs.

**Adding only module names without exposing proper APIs.** An allowlist does not automatically turn an internal package into an API. The provider must still expose the needed package or remain temporarily `OPEN` during transition.

**Using catalog::** or a non-existent named interface. Module names and named interface names must match the detected model. Use the `module::interface` syntax and verify that the interface is declared.

**Using overly broad wildcards.** `catalog::*` permits all named interfaces, while `catalog::**` includes the root package too. Choose these scopes only when the consumer genuinely needs them.

**Leaving OPEN enabled after refactoring finishes.** Once no consumers need internal access, close the module to restore boundary protection.

**Assuming allowedDependencies eliminates all cycles.** An allowlist governs permitted dependencies; the no-cycles rule is still verified separately. A valid allowlist does not make a cyclic dependency graph valid.

## Practice exercise

A legacy application has three modules: `orders`, `customers`, and `payments`. Currently `orders` imports `CustomerEntity` from `customers.internal` and `PaymentRepository` from `payments.internal`. The `payments` module also accesses some types in `orders.internal`.

Plan the migration:

1. Run `ApplicationModules.verify()` and record existing dependencies.
2. Temporarily mark `customers` and `payments` as `OPEN` if compatibility is needed while refactoring.
3. Expose `CustomerDirectory` in `customers.api` and `PaymentOperations` in `payments.api`.
4. Migrate `orders` to the public APIs, while converting two-way interactions that do not need immediate results into domain events where appropriate.
5. Declare `allowedDependencies` for `orders` and `payments` matching the exact APIs each module needs.
6. Refactor remaining consumers off internal packages, then close completed modules.
7. Keep verification tests in CI to prevent new dependencies from bypassing allowlists.

Expected outcome: every module has an intentional dependency list; consumers use public APIs or named interfaces; internal packages are used only inside their owning modules; completed modules no longer need `OPEN`.

## Completion criteria

You have mastered this topic when you can explain which dependency direction `allowedDependencies` controls, distinguish allowlists from `OPEN` modules, inventory a legacy codebase's dependencies, expose named interfaces, refactor consumers off internal packages, and migrate each module to an explicit dependency list while keeping verification running in CI.

References:

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Fundamentals: Open Application Modules and Explicit Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
