# `type = OPEN` and the Open Module Model

`@ApplicationModule` allows declaring an application module as `CLOSED` or `OPEN` via the `type` attribute. By default, a module is `CLOSED`: other modules may only access the API that the module explicitly exposes. When `type = ApplicationModule.Type.OPEN` is set, Spring Modulith treats the module's internal types as accessible to other modules in the architectural model. This enables incremental migration of legacy codebases, though it reduces the degree of encapsulation that Spring Modulith can enforce.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, `type OPEN` should be understood as a choice regarding module boundaries and how dependencies are verified. It does not change Java access modifiers, does not automatically register Spring beans, and does not grant security permissions. For new applications, modules should remain `CLOSED` and expose explicit contracts via the root package or `NamedInterface`; only use `OPEN` when there is a clear migration reason.

## 1. `ApplicationModule.Type` Has Two Values

`ApplicationModule.Type` is an enum nested inside the `@ApplicationModule` annotation. The current API has two values:

| Value | Meaning | Architectural Behavior |
|---|---|---|
| `CLOSED` | Closed module | Only exposes selected APIs; internal packages are protected from dependencies by other modules |
| `OPEN` | Open module | Allows other modules to access internal types in the Spring Modulith model; types in the module are included in the unnamed interface, except types already assigned to a dedicated named interface |

If the `type` attribute is omitted, the default value is `CLOSED`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
```

The declaration above is equivalent to:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.inventory;
```

`ApplicationModule.Type` was introduced in Spring Modulith 1.2. When reading code or Javadoc for the version in use, verify the exact project dependency version, as APIs and rules may expand across versions.

## 2. Declaring an Open Module with `package-info.java`

In Java, the common approach is to place the annotation on `package-info.java` of the module's root package. For example, marking the `inventory` module as open:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

You can import the annotation and enum for cleaner code:

```java
@ApplicationModule(type = ApplicationModule.Type.OPEN)
package com.acme.shop.inventory;

import org.springframework.modulith.ApplicationModule;
```

`@ApplicationModule` can also carry other metadata such as `id`, `displayName`, and `allowedDependencies`. Those attributes solve separate concerns:

- `type` determines whether the module is closed or open.
- `id` defines the logical identifier of the module.
- `displayName` provides a human-readable name for documentation.
- `allowedDependencies` restricts which modules the current module is allowed to depend on.

Example combining metadata:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management",
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

Marking a module as `OPEN` does not replace package organization. The module still needs a clear root package and sub-packages organized by responsibility.

## 3. How Do `CLOSED` and `OPEN` Differ?

Suppose the `inventory` module has the following structure:

```text
com.acme.shop.inventory
├── InventoryOperations.java          // API in the root package
├── api
│   ├── package-info.java              // Named Interface "api"
│   └── ReservationResult.java
└── internal
    ├── InventoryRepository.java
    ├── InventoryPolicy.java
    └── InventoryEntity.java
```

With `CLOSED`, other modules are allowed to use the API in the root package and the exposed `api` named interface. Types in `internal` are implementation details; references from other modules to those types are treated as boundary violations.

With `OPEN`, Spring Modulith includes types in sub-packages in the unnamed interface, except types already assigned to a dedicated named interface. Therefore, `InventoryRepository`, `InventoryPolicy`, and `InventoryEntity` can be referenced by other modules in the architectural model.

| Aspect | `CLOSED` | `OPEN` |
|---|---|---|
| Default API | Module's root package | Unnamed interface containing types in the module, including sub-packages |
| Named interface | Only explicitly exposed packages | Preserved; types belonging to a dedicated named interface are not merged into the unnamed interface |
| Access to internal packages from other modules | Rejected during verification | Allowed in the module model |
| Dependency cycle detection | Module participates in cycle checks | Open modules are excluded from the cycle detection algorithm |
| Typical purpose | Protecting boundaries of a well-organized module | Supporting incremental migration of legacy codebases |

## 4. In Which Direction Does an Open Module Change Accessibility?

Suppose `orders` needs to use `InventoryRepository` located in the internal package of `inventory`. When `inventory` is an open module, a dependency from `orders` on that internal type is accepted by Spring Modulith's encapsulation rules:

```java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Repository;

@Repository
public class InventoryRepository {

    public boolean hasAvailableStock(String sku) {
        // Inventory data access details.
        return true;
    }
}
```

The `orders` module can reference this class:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.InventoryRepository;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryRepository inventoryRepository;

    public OrderPlacement(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }

    public boolean canPlaceOrder(String sku) {
        return inventoryRepository.hasAvailableStock(sku);
    }
}
```

The module relationship is:

```mermaid
flowchart LR
    O[orders] -->|uses internal type| I[inventory OPEN]
```

With `inventory` in the `CLOSED` state, references into `inventory.internal` are rejected by verification. With `OPEN`, this boundary is relaxed and the dependency is accepted by the Spring Modulith model.

The key point is dependency direction. `OPEN` allows other modules to access the internals of the module marked as open. It does not mean `inventory` is free to access the internals of every other module. If `inventory` references an internal package of a `CLOSED` module, the target module's protection rules still apply.

## 5. `OPEN` Does Not Change Java Access Modifiers

Spring Modulith checks structure and dependencies at the architectural level. The Java compiler still enforces the language's access rules.

For example:

- A `public` class in the `inventory.internal` package can be imported by Java code in another package if the module and architectural configuration allow it.
- A package-private class in `inventory.internal` still cannot be referenced directly from `orders`, because Java does not allow access from another package.
- A `private` member remains accessible only within the class containing it.

Thus, `OPEN` does not turn a package-private class into `public`, does not bypass compile checks, and does not change bytecode visibility. It only changes how Spring Modulith evaluates package boundaries in the module model.

## 6. `OPEN` Affects the Unnamed Interface and `NamedInterface`

In a closed module, the root package is the default API; sub-packages are only exposed when marked with `@NamedInterface`. In an open module, all types in the module, including types in sub-packages, are added to the unnamed interface, except types already assigned to a dedicated named interface.

For example, `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

If `inventory` is `OPEN`, types in `inventory.internal` are considered accessible via the unnamed interface; types in `inventory.api` still belong to the `api` named interface. This preserves existing named interface groupings while making the rest of the module more open.

Do not assume that `OPEN` automatically creates a named interface named `internal`. The unnamed interface is the default surface without a specific name. When declaring dependencies by named interface, the qualified dependency syntax still uses the actual interface name marked on the package.

## 7. `allowedDependencies` Remains a Separate Rule

`type = OPEN` and `allowedDependencies` address two different directions:

- `type = OPEN` determines whether other modules can access the internals of the marked module.
- `allowedDependencies` on a consumer module restricts which modules that consumer is allowed to depend on.

For example, `orders` only allows dependencies on the `inventory` module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

This declaration controls outgoing dependencies from `orders`. If `inventory` is an open module, the internal types of `inventory` are opened in the model, but that does not automatically allow `orders` to depend on every other module in the application. If `orders` has `allowedDependencies`, its outgoing dependencies must still follow that list.

Remember that `allowedDependencies` does not fix dependency cycles and does not alter Java access modifiers. It is a separate architectural allow-list independent of the `type` attribute.

## 8. Impact on `ApplicationModules.verify()`

`ApplicationModules.verify()` checks the architectural rules of the model, including dependency cycles, module API access, and allowed dependencies when `allowedDependencies` is configured.

When a module is `OPEN`:

1. Dependencies from other modules into internal packages of that module are accepted under open module rules.
2. Types in sub-packages are included in the unnamed interface, except types assigned to a dedicated named interface.
3. Open modules are excluded from the dependency cycle detection algorithm.

The third point deserves special attention. When an open module participates in a closed dependency path, the cycle detection algorithm does not treat that module like a normal closed module. Therefore, a passing `verify()` result does not prove that every cycle involving an open module has been detected.

Example verification test:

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

The test remains useful for checking the rules that still apply, but when interpreting results you must keep the limitations of open modules in mind. Do not use `OPEN` as a way to make tests pass when there are unresolved internal dependencies or cycles.

## 9. When Should `OPEN` Be Used?

Spring Modulith primarily targets this feature at legacy codebases that are being migrated gradually toward the recommended module organization. A legacy system may already have many cross-package references; closing every module immediately might require a large refactoring effort.

`OPEN` can serve as a transitional step when:

- The team has just started introducing Spring Modulith into an existing codebase.
- Many sub-packages are already referenced directly by other modules.
- All APIs cannot yet be identified and exposed in a single change.
- The team plans to inventory dependencies and close modules in phases.

For new applications or modules with already clear boundaries, keep `CLOSED`. If consumers only need certain types in a sub-package, expose that exact package with `NamedInterface` rather than opening the entire module.

## 10. Process for Transitioning an Open Module Back to Closed

If you are using `OPEN` for a legacy migration, establish a roadmap to close it again:

1. **Inventory internal accesses.** Find which modules are referencing sub-packages of the open module.
2. **Classify the used types.** Identify which types are genuine business contracts and which are internal repositories, entities, mappers, or helpers.
3. **Create stable APIs.** Move contracts that need to be shared into the root package or an appropriate named interface.
4. **Migrate consumers.** Replace references to internal types with the public API; keep implementations inside the owning module.
5. **Declare `allowedDependencies`.** Restrict consumer modules to the modules/interfaces they need.
6. **Remove `type = OPEN`.** Return the module to the default `CLOSED` or explicitly declare `type = CLOSED`.
7. **Run verification.** Use `ApplicationModules.verify()` to detect any remaining internal references.
8. **Review dependency cycles.** Confirm that the module graph has no cycles after the open module is closed.
9. **Record the result.** Update module diagrams and architecture documentation to reflect the new structure.

After the module is closed, if verification reports a consumer accessing an internal package, determine whether the consumer genuinely needs that type or should call a different business API. Do not reopen the entire module just to preserve one or two old imports.

## 11. Common Misconceptions

- **"OPEN is the default."** Incorrect. `CLOSED` is the default value of the `type` attribute.
- **"OPEN makes all classes public."** Java access modifiers still apply; Spring Modulith only relaxes the architectural boundary.
- **"OPEN only opens the root package."** Types in sub-packages are also included in the unnamed interface, except types already belonging to a dedicated named interface.
- **"OPEN lets this module access every other module."** It only changes the accessibility of the marked module's internals; that module is still subject to rules when accessing other modules.
- **"OPEN replaces allowedDependencies."** The two attributes solve separate problems: encapsulating inbound access and restricting outgoing dependencies.
- **"verify() still detects all cycles when OPEN is present."** Open modules are excluded from the cycle detection algorithm; keep this limitation in mind when reading results.
- **"OPEN is a security or JPMS reflection mechanism."** This is Spring Modulith architectural metadata; it grants no runtime, database, or reflection permissions.
- **"New applications should open modules for flexibility."** Exposing internals increases coupling and makes implementation changes harder to control.

## Conclusion

`@ApplicationModule(type = ApplicationModule.Type.OPEN)` marks an application module as not hiding its internal types in the Spring Modulith model. Types in sub-packages are included in the unnamed interface unless already assigned to a dedicated named interface; dependencies from other modules into internals are accepted; and open modules are excluded from the dependency cycle detection algorithm. `CLOSED` remains the default and is the appropriate choice when you want clear API protection. Use `OPEN` as a time-boxed legacy migration tool, then migrate consumers to public APIs and close the module again.

## References

- [Spring Modulith — Fundamentals: Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModule.Type API](https://docs.spring.io/spring-modulith/docs/2.1.1/api/org/springframework/modulith/ApplicationModule.Type.html)
- [Spring Modulith — ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/2.1.1/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
