# Detecting Dependencies Outside the Allowed List

When an application module has `allowedDependencies`, that list becomes an architectural boundary for the direct dependencies the module is allowed to create. If code begins using another module that is not in the list, Spring Modulith can detect the violation during structure verification.

This helps the team notice when a change has expanded the dependency scope: a new bean was injected, a type from another module was imported, or a new event listener was registered. When the architecture test fails, the task is to identify which dependency appeared, why it appeared, and which contract truly needs to be used. Only after understanding the cause should you decide whether to fix the code or update the allowlist.

## 1. When Is a Dependency Considered Outside the List?

Suppose the application has application modules `order`, `inventory`, `customer`, and `shipping`. The `order` module is configured to depend only on `customer`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customer"
)
package com.acme.shop.order;
```

Meanwhile, a service in `order` injects `inventory`'s API:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

The code creates a direct dependency `order -> inventory`, yet `order`'s allowlist only includes `customer`. This is a dependency outside the allowed list.

The key point is that dependencies are inferred from the code. `allowedDependencies` neither creates dependencies nor automatically injects beans. It only specifies which modules or Named Interfaces the current module is allowed to depend on.

## 2. How Does `ApplicationModules.verify()` Detect Violations?

Build the module model from the Spring Boot application class and call `verify()`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Spring Modulith analyzes the package structure and recognized dependency relationships, then checks the configured architectural rules. These include three main verification groups:

1. **No cycles at the application module level:** the dependency graph between modules must be a directed acyclic graph.
2. **Access only exposed APIs:** other modules must not reference types in internal packages of a closed module.
3. **Use only allowed dependencies:** if a module declares `allowedDependencies`, dependencies on other application modules must match that list.

If a violation is found, `verify()` throws an exception and the test fails. As a result, a dependency outside the allowlist can be caught immediately in the test suite or CI pipeline.

`verify()` checks architectural structure on compiled code. It does not prevent the Java compiler from compiling imports and is not a runtime security mechanism. If the team does not run this test, the annotation stays in source code, but violations may go undetected during the build process.

## 3. Reading Diagnostics to Find the Exact Violating Dependency

When the test fails, inspect the violation information using the following questions:

| What to identify | Question to answer |
| --- | --- |
| Source module | Which module is creating the dependency? |
| Target module | Which module is the dependency pointing to? |
| Involved type or package | Which type is the code importing, which bean is it injecting, or which event is it listening to? |
| Allowed contracts | Which modules or Named Interfaces does `allowedDependencies` currently declare? |
| Issue category | Is it only a missing allowlist entry, internal package access, or also a dependency cycle? |

A diagnostic can be understood conceptually as follows:

```text
Module: order
Dependency target: inventory
Referenced API: InventoryManagement
Allowed targets: customer
Result: dependency to inventory is not allowed
```

This is an illustrative example of how to read the information, not a fixed framework message string. Actual diagnostic output depends on the modules, types, and Spring Modulith version.

If the test reports that `order` depends on `inventory`, find where `order` references a type from `inventory`, constructor injection, method parameter/return types, or an event listener receiving an event published by `inventory`. Then compare the package containing that type with `inventory`'s API package or Named Interfaces.

Do not stop after finding the first import line. A dependency can also be created indirectly by a bean signature, a type used in an API, or a listener declared elsewhere in the module.

## 4. Distinguishing Three Common Types of Violations

Not every dependency error should be fixed by adding the module to `allowedDependencies`.

| Diagnostic reflects | Cause | How to handle |
| --- | --- | --- |
| Dependency on a module not in the allowlist | The source module uses a module not yet permitted | Review the need; remove the dependency or add the appropriate module/API if the relationship is intentional |
| Access to a type in an internal package | The source module imports implementation details of the target module | Use the root API package or expose a narrow Named Interface; do not merely add the module name to the allowlist |
| Dependency cycle between modules | Modules depend mutually on each other, forming a loop | Refactor dependency direction, extract a contract, or use events when appropriate; expanding the allowlist does not resolve cycles |

For example, if `order` is allowed to depend on `inventory` but imports `inventory.internal.StockRepository`, the dependency on the `inventory` module may be in the allowlist, yet accessing the internal package still violates the API boundary rule. The two rules are verified independently.

Conversely, if `order` imports `inventory.InventoryManagement` in the API package while `inventory` is not in the allowlist, the error lies in the allowed dependency list. In that case, the team needs to decide whether the `order -> inventory` relationship is genuinely part of the design.

## 5. Checking Named Interface Syntax in the Allowlist

A module can expose sub-packages using `@NamedInterface`. For example, the `inventory` module exposes the `api` interface:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

If `order` only needs types in this package, the allowlist can specify that exact Named Interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: api"
)
package com.acme.shop.order;
```

If `order`'s code references `inventory.InventoryManagement` in the root package, that dependency does not match `inventory :: api`. When both the root API package and the `api` Named Interface are needed, declare both:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "inventory :: api"
    }
)
package com.acme.shop.order;
```

Do not expand permissions to all packages just because a type has not been placed in the right Named Interface. Determine which contract is actually used by the source module and choose the corresponding exposed scope.

## 6. Understanding `*`, `**`, and Empty Lists

Spring Modulith supports wildcard syntax for controlling Named Interfaces. The two wildcards have different scopes:

| Declaration | Allowed Scope |
| --- | --- |
| `inventory :: api` | Only the `api` Named Interface of the `inventory` module |
| `inventory :: *` | All declared Named Interfaces of `inventory`, excluding the root package |
| `inventory :: **` | The root package and all declared Named Interfaces of `inventory` |

For example, `inventory :: *` does not allow `order` to reference `InventoryManagement` in the root package. If you want to allow both the default API and all Named Interfaces, use `inventory :: **`.

There is an important difference between omitting the attribute and declaring an empty array:

```java
// No explicit allowlist: does not restrict dependencies with this attribute.
@org.springframework.modulith.ApplicationModule
package com.acme.shop.reporting;
```

```java
// Explicit empty allowlist: does not allow dependencies on other application modules.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {}
)
package com.acme.shop.reporting;
```

The attribute's default is a sentinel value distinguishing the unconfigured state. Therefore, `allowedDependencies = {}` means no dependencies on other application modules are allowed; omitting the attribute completely means no explicit allowlist limit is placed. This allowlist applies to application modules in the model; code not assigned to an application module, such as certain shared libraries, is not a target module to list here. Other architectural rules such as internal packages and dependency cycles are still verified.

## 7. Disallowed Dependencies Do Not Disappear Through Intermediate Modules

Suppose the current graph is:

```text
order -> inventory -> catalog
```

If code in `order` directly references a type from `catalog`, the direct dependency `order -> catalog` still needs to be evaluated. The fact that `inventory` already depends on `catalog` does not automatically grant `order` permission to use that API.

This ensures the dependency graph accurately reflects which module actually uses which module's contract. If `order` needs data from `catalog`, consider calling the API of the module that owns the data or having `inventory` provide a contract matching its own responsibilities.

## 8. Resolving Violations Based on Root Cause

When a dependency outside the allowlist is detected, there are four common ways to handle it:

1. **Remove unnecessary dependencies:** delete the call or type reference if code is depending on another module without a business reason.
2. **Use the owning module's proper contract:** replace imports of internal repositories or services with the root API package or an exposed Named Interface.
3. **Expose an intentional Named Interface:** if a sub-package is genuinely an integration contract, mark it with `@NamedInterface` and allow that exact interface.
4. **Update the allowlist:** if the direct dependency is justified, stable, and agreed upon in the design, add the corresponding module or Named Interface to `allowedDependencies`.

For example, if `order` needs to call `inventory`'s stock-checking API, you can update it to:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "customer",
        "inventory"
    }
)
package com.acme.shop.order;
```

If `order` only needs events from `inventory`, a narrow allowlist like `inventory :: events` may be more appropriate. The choice depends on the contract that the code actually uses.

Do not add a module to the allowlist just to make tests pass. If the relationship is unjustified, fix the code so the dependency graph reflects proper ownership and business flow. If the relationship is justified, update the allowlist alongside the code change so the architectural contract is reviewed as part of that change.

## 9. Collecting and Intentionally Handling Violations

In normal tests, `verify()` is the concise way to fail the build when violations exist:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

If you need to inspect or process the set of violations before deciding to throw an exception, the `detectViolations()` API returns a `Violations` object:

```java
var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations();

violations.throwIfPresent();
```

`detectViolations()` runs the checks and returns the collection of violations for further handling. This API is useful when an intentional handling policy is needed; violations should not be ignored merely to make the pipeline succeed. `verify()` can be used in standard architecture tests, while `detectViolations()` fits cases requiring more detailed access and processing of results.

## 10. Integrating Out-of-Allowlist Detection into CI

An architecture test should run alongside other automated tests:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModulesRespectTheirContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a pull request adds a new dependency, CI runs the test and reports an error if the dependency violates the allowlist or other module rules. Reviewers can examine the code change and the `package-info.java` change together to evaluate whether the new dependency is justified.

This workflow catches changes that widen the dependency graph early. It also establishes a shared standard for teams to discuss which module owns an API and which modules are permitted to use it.

## 11. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| If a test fails due to a missing module in the allowlist, just add that module. | First determine whether the dependency is justified and uses the right API. |
| Allowing a module means allowing all of its packages. | Internal packages remain closed; allowlists and API visibility are two separate rules. |
| `module :: *` also allows the root package. | `*` includes only Named Interfaces; `**` includes the root package and all Named Interfaces. |
| `allowedDependencies = {}` is the same as omitting the attribute. | An explicit empty array forbids dependencies on other application modules; omitting the attribute uses the default without allowlist restrictions. |
| Transitive dependencies are inherited. | A module must be permitted the direct dependencies its code actually uses. |
| `verify()` only checks `allowedDependencies`. | It also checks module cycles and internal package access; depending on the classpath, additional checks may run. |
| `verify()` prevents invalid compiler or runtime access. | It is an architectural check that must be run in tests/CI. |

## 12. Takeaways

An out-of-allowlist dependency occurs when code in an application module directly depends on a module or Named Interface not listed in `allowedDependencies`. `ApplicationModules.verify()` detects the violation and fails the test. Results should be read alongside the source module, target module, and involved type/package to determine the cause.

Distinguish out-of-allowlist dependencies from internal package access and dependency cycles; each category requires a different resolution. Use the module name for the default API package, `module :: interface` for a specific Named Interface, `*` for all Named Interfaces, and `**` for the entire exposed API surface. Remember that an explicit empty array forbids module dependencies, whereas omitting the attribute sets no explicit allowlist. Finally, run `ApplicationModules.verify()` in CI to preserve architectural contracts across every change.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Fundamentals and Explicit Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
