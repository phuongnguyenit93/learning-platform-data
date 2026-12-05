# Allowed Dependencies Are Enforced

`allowedDependencies` lets an application module explicitly declare which modules or named interfaces it is permitted to depend on. When running `ApplicationModules.verify()`, Spring Modulith checks actual dependencies in code against the declared list. If a module uses another module's API without corresponding permission, verification reports an architectural violation.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, this rule turns dependency policy into something automatically verifiable. A team can define which modules may call which modules, restrict consumers to the right public APIs, and catch unexpected dependencies introduced during development.

## 1. allowedDependencies Is the Consumer Module's Allowlist

Suppose an application has three business modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
└── customers
```

The `orders` module needs to call inventory APIs and read some customer information. The team can declare allowed dependencies directly in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::api",
        "customers::api"
    }
)
package com.acme.shop.orders;
```

This list is declared on the consumer module (`orders`) side, because it describes the modules that `orders` is allowed to depend on. The target module does not need to list its consumers in `allowedDependencies`.

If `orders` starts depending directly on `billing::api` without adding that dependency to the allowlist, `ApplicationModules.verify()` detects the disallowed dependency. This helps the team notice when a code change introduces unintended coupling.

When a module does not declare `allowedDependencies`, there is no explicit allowlist restricting the modules it uses. Other rules remain in effect, such as `CLOSED` module API access rules and dependency cycle checks.

## 2. Declaring Dependencies to Modules or Named Interfaces

Each entry in `allowedDependencies` uses the logical identifier of the target module. You can specify either a module or a specific named interface using the `::` separator.

For example, the `inventory` module has a root package and a named interface:

```text
com.acme.shop.inventory
├── InventoryFacade.java              // Default API in the root package
├── api
│   ├── package-info.java              // Named Interface "api"
│   └── InventoryOperations.java
└── internal
    └── InventoryRepository.java
```

Annotate the `api` package in `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The interface exposed in that package:

```java
package com.acme.shop.inventory.api;

public interface InventoryOperations {

    boolean isAvailable(String sku);
}
```

Dependency declaration forms:

| Value | Meaning |
|---|---|
| `"inventory"` | Allows depending on the default API (unnamed interface) of module `inventory` |
| `"inventory::api"` | Allows depending on the named interface `api` of module `inventory` |
| `"customers::api"` | Allows depending on the named interface `api` of module `customers` |

The module identifier must match the identifier recognized by Spring Modulith. If the target module declares `@ApplicationModule(id = "stock")`, dependencies need to use `stock` rather than the old package name `inventory`.

## 3. The Target Module Must Expose the Right API

`allowedDependencies` only permits a dependency within the scope of the API exposed by the target module. It does not expose internal packages by itself.

For example, `orders` is only allowed to use `inventory::api`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

Code in `orders` uses the API contract:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.api.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
class OrderPlacement {

    private final InventoryOperations inventory;

    OrderPlacement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    void place(String sku) {
        if (!inventory.isAvailable(sku)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
```

If `orders` changes the import to `com.acme.shop.inventory.internal.InventoryRepository`, that dependency still violates the boundary of the `inventory` module if it is `CLOSED`. Adding `"inventory::api"` to the allowlist does not grant access to `inventory.internal`.

Distinguish between two questions:

- `@NamedInterface` defines which packages are public APIs of the target module.
- `allowedDependencies` defines which APIs the consumer module is permitted to use.

The two declarations complement each other to protect both API surface and dependency direction.

## 4. Verification Detects Dependencies Outside the Allowlist

Suppose `orders` only allows `inventory::api`, but a new change causes code to reference `customers.api.CustomerProfile`:

```java
package com.acme.shop.orders;

import com.acme.shop.customers.api.CustomerProfile;

class OrderCustomerView {

    CustomerProfile customerProfile;
}
```

The new dependency is:

```text
orders ───────> customers::api
```

Meanwhile, `orders`'s allowlist only contains `inventory::api`, so `customers::api` is outside the permitted list. When running the architectural check, Spring Modulith reports an invalid dependency.

Place the check in a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the dependencies detected from code structure and the module model, including `allowedDependencies` rules. When a violation exists, the test fails so the team can address it before the change is accepted.

## 5. Direct Dependencies vs. Transitive Dependencies

The allowlist must reflect a module's direct dependencies. If `orders` depends on `inventory`, and `inventory` depends on `catalog`, that does not automatically allow `orders` to use `catalog`'s API directly.

```text
orders ─────> inventory ─────> catalog
```

If code in `orders` directly imports a type belonging to `catalog`, it adds a new edge:

```text
orders ──────────────────────> catalog
```

This new direct dependency must be evaluated and explicitly permitted in `orders` if the architecture truly requires it. The fact that `inventory` is allowed to use `catalog` does not transfer that permission to `orders`.

This is an important principle for avoiding hidden coupling. If `orders` needs data or behavior owned by `catalog`, decide clearly whether it should call `catalog`'s API or receive that information through a contract provided by `inventory`.

## 6. allowedDependencies Does Not Replace Dependency Cycle Detection

A dependency can be in the allowlist and still contribute to a cycle. For example:

```text
orders ─────> inventory
   ▲             │
   └─────────────┘
```

If `orders` allows depending on `inventory` and `inventory` also allows depending on `orders`, both dependencies may pass their individual allowlists. However, the module graph still contains a cycle and violates Spring Modulith's DAG requirement.

Therefore, `ApplicationModules.verify()` checks multiple distinct rules:

- Whether a dependency is in `allowedDependencies` when the module declares an allowlist.
- Whether the dependency goes through a public API exposed by the target module or accesses a disallowed internal package.
- Whether the module graph has any dependency cycles.

Do not interpret adding a dependency to an allowlist as confirmation that the overall architecture is valid. It only confirms one policy type; the other rules must still be satisfied.

## 7. allowedDependencies and OPEN/CLOSED Solve Different Problems

`allowedDependencies` is a rule about which modules a consumer is permitted to depend on. `ApplicationModule.Type` is a rule about the encapsulation level of the target module.

| Mechanism | Controls |
|---|---|
| `allowedDependencies` | Modules/APIs the current module is allowed to depend on |
| `type = CLOSED` | Exposes only the root package and named interfaces; internal packages stay hidden |
| `type = OPEN` | Relaxes access to internals of a module marked open in the Spring Modulith model |

For example, if `orders` has `allowedDependencies = "inventory::api"`, it is only allowed to use that named interface. If `inventory` is `CLOSED`, the `inventory.internal` package remains protected. If `inventory` is `OPEN`, access to internal types is relaxed according to open-module semantics, yet the outgoing allowlist on `orders` remains a separate rule.

For new applications, prefer `CLOSED` and declare specific dependencies with `allowedDependencies`. Use `OPEN` only when there is a legacy migration reason and you understand the verification limitations of open modules.

## 8. Organizing the Allowlist Around Business Needs

Do not add every module to `allowedDependencies` just to make tests pass. Each dependency should have a concrete business reason.

For example, `orders` needs:

- `inventory::api` to request stock checks or reservations.
- `customers::api` to query exposed customer information.

It does not need to depend on `billing.internal`, `inventory.persistence`, or `customers.repository`. Those packages are implementation details of their owning modules.

A concise allowlist helps reviewers answer the question: "Which business capabilities is this module allowed to collaborate with?" If the list grows rapidly, review whether module responsibilities are clear, whether APIs expose too many details, or whether a single use case is orchestrating too many modules.

## 9. Inspecting a Module's Actual Dependencies

You can query direct dependencies from the `ApplicationModules` model to compare them against the allowlist:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders").orElseThrow();

orders.getDirectDependencies(modules)
    .uniqueModules()
    .forEach(module -> System.out.println(module.getIdentifier()));
```

This snippet lists the target modules of the direct dependencies detected by the model. It helps the team see which modules the code currently depends on before deciding whether to add a dependency to the allowlist or refactor the code.

You can combine this with `verify()` to enforce the full policy:

```java
modules.verify();
```

If you want to assert a specific dependency in a test, you can retrieve the target `ApplicationModule` and assert on `uniqueModules()` or on the corresponding dependencies. Prefer module-wide architecture tests, because an individual assertion does not replace verifying the entire graph.

## 10. Workflow When verify Reports a Disallowed Dependency

When a test reports that a module depends outside its allowlist, proceed in this order:

1. **Identify the consumer module.** Read the name of the module creating the dependency in the verification message.
2. **Identify the target module and referenced type.** Check the package of the class, interface, or bean creating the dependency.
3. **Inspect the target module's API.** Determine whether the type lives in the root package, a named interface, or an internal package.
4. **Confirm the business need.** Does the consumer genuinely need to use the target module's capability?
5. **Choose an action.** If the dependency makes sense, add the exact module/interface to the allowlist; otherwise, route logic through an existing API, port, or appropriate event.
6. **Avoid over-broadening permissions.** Only add the required `module::namedInterface` when the consumer does not need the entire default API or other interfaces.
7. **Re-run verification.** Confirm the new dependency is permitted and does not introduce a cycle or other package boundary violation.
8. **Test behavior.** Run tests for the affected modules to ensure the change does not break business rules.

For example, if `orders` truly needs `CustomerProfile` in `customers::api`, add that dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::api",
        "customers::api"
    }
)
package com.acme.shop.orders;
```

If `orders` only needs to know whether a customer is valid, perhaps `customers`'s API should expose a business operation like `CustomerValidation` rather than letting `orders` access multiple data types from that module.

## 11. Common Misconceptions

- **"allowedDependencies is declared on the provider module."** It is declared on the consumer module to describe the outgoing dependencies the consumer is allowed to have.
- **"Adding the module name opens every internal package."** An allowlist does not replace API visibility; a `CLOSED` module still keeps internal packages hidden.
- **"If module A is allowed to use B, then B is also allowed to use A."** Dependencies are directed; A's allowlist does not grant reverse permission to B.
- **"A is allowed to use B, so A can use all transitive dependencies of B."** Incorrect; direct dependencies of A must be evaluated separately.
- **"Allowlisted dependencies cannot form a cycle."** Allowlist checking and cycle detection are two independent checks.
- **"Omitting allowedDependencies means the module cannot depend on anything."** Without an explicit allowlist, there is no restriction on outgoing dependencies from this list; API and cycle rules still apply.
- **"allowedDependencies is a runtime security mechanism."** It is an architectural policy verified by Spring Modulith, not authorization or database access control.
- **"Adding all modules to the allowlist is the way to fix errors."** Doing so defeats the value of the policy; identify which dependencies are truly needed.

## Conclusion

`allowedDependencies` turns an application module's intended dependencies into a verifiable allowlist. Declare it on the consumer module, use the target module's logical identifier, and append `::namedInterface` when restricting to a specific API. `ApplicationModules.verify()` detects dependencies outside the list, yet an allowlist does not open internal packages, does not propagate permissions through transitive dependencies, and does not replace cycle detection. Add dependencies strictly according to business needs, keep target modules closed with intentionally exposed APIs, and run verification along with relevant tests to protect the module graph.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
