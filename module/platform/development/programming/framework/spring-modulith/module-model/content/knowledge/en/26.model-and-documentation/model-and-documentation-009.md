# Reconciling Documentation with the Package Tree

In Spring Modulith, the package tree is the actual source code structure the framework uses to identify application modules. Architecture documentation such as the Application Module Canvas or dependency diagrams interprets that structure for readers. When packages move, modules split, APIs change, or new dependencies emerge, documentation may no longer reflect the codebase accurately unless the team regenerates and reconciles it.

Reconciling documentation with the package tree helps answer three questions: which modules currently exist, which packages each module owns, and which contracts modules use to depend on one another. Spring Modulith can build a model from the application class, verify boundaries, and generate documentation from that model. Teams should use this output to detect outdated manual documentation and revise descriptions as needed.

## 1. What Do the Package Tree and Architecture Documentation Show?

The package tree shows where packages and classes reside in the source code. For example:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderCompleted.java
│   ├── internal
│   │   └── CompleteOrderService.java
│   └── web
│       └── OrderController.java
├── inventory
│   ├── InventoryManagement.java
│   ├── internal
│   │   └── InventoryManagementImpl.java
│   └── persistence
│       └── JpaStockRepository.java
└── shipping
    ├── ShippingManagement.java
    └── internal
        └── OrderCompletedListener.java
~~~

Architecture documentation interprets those packages from a module perspective:

~~~text
Dependency graph:
shipping ─────> order ─────> inventory

Event flow:
order ── OrderCompleted ──> shipping
~~~

The two representations serve different purposes:

| Package tree | Module documentation |
| --- | --- |
| Shows where packages and classes live | Shows module boundaries and responsibilities |
| Shows subpackages like `internal`, `web`, `persistence` | Shows what is default API, named interface, or internal |
| Represents the current source code structure | Represents the model's interpretation of modules and dependencies |
| Changes when files or packages are moved | Must be regenerated or updated when the model changes |

The package tree is evidence of source code placement. Documentation is the explanation of that structure. If documentation claims `shipping` does not depend on `order` while a listener in the `shipping` package imports `order`'s `OrderCompleted`, the two representations conflict and must be investigated.

## 2. Identifying the Correct Root Package of the Application

Spring Modulith needs an application class or root package to construct the module model. With Spring Boot, the class annotated with `@SpringBootApplication` is typically used:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Under the default module detection convention, direct subpackages of the application package can be recognized as application modules. In the example above, `com.acme.shop.order`, `com.acme.shop.inventory`, and `com.acme.shop.shipping` are the expected modules.

When reconciling, verify:

- The application class resides in the root package described in documentation.
- Modules in documentation correspond to actual module packages.
- Additional packages declared via `@Modulithic(additionalPackages = ...)`, if any, also appear within the documented scope.
- Technical packages like `config`, `common`, or `bootstrap` are not mistaken for business modules unless intentionally modeled as modules.

If the application class moves to another package or module detection scope changes, rebuild the model and regenerate documentation before concluding that the package tree and diagrams disagree.

## 3. Reconciling Each Module with Its Base Package

For every module displayed in documentation, locate the corresponding root package in the source tree. For example, module `inventory` has base package `com.acme.shop.inventory`:

~~~text
com.acme.shop.inventory
├── InventoryManagement.java
├── internal
│   └── InventoryManagementImpl.java
└── persistence
    └── JpaStockRepository.java
~~~

The root package is where the default API is exposed. Subpackages such as `internal` and `persistence` belong to internal implementation under default encapsulation conventions.

When reading the Application Module Canvas, verify whether the module name, root package, exposed API types, and described dependencies match the current structure.

| Item to reconcile | Signal in source tree | Question for documentation |
| --- | --- | --- |
| Module name | Root package `inventory` | Does documentation name the module properly? |
| Public API | Public types in base package | Does the canvas describe the exposed contract accurately? |
| Internal packages | `inventory.internal`, `inventory.persistence` | Does documentation accidentally describe internal details as API? |
| Module responsibility | Use cases and domain types in module | Does the responsibility description still hold after refactoring? |
| Dependencies | Imports and types referenced from other modules | Do diagram edges match actual dependencies? |

Do not compare folder names alone. Inspect `package` declarations in Java sources because the package declaration is a class's authoritative package identity. Directory layout normally mirrors packages, but custom build layouts or source sets can make physical paths differ from package names.

## 4. Checking Default APIs and Internal Packages

Module documentation must distinguish APIs the module commits to provide from implementation details. For example:

~~~java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean reserve(String sku, int quantity);
}
~~~

The implementation resides in a subpackage:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryManagementImpl implements InventoryManagement {

    @Override
    public boolean reserve(String sku, int quantity) {
        // Check and reserve inventory.
        return true;
    }
}
~~~

When reconciling documentation:

- `InventoryManagement` can be documented as the default API of `inventory`.
- `InventoryManagementImpl` is an internal implementation.
- `JpaStockRepository` should not appear as a contract other modules are allowed to call.
- If documentation lists internal implementations under the public API list, correct the description.

Java's `public` modifier and Spring Modulith API visibility are not synonymous. A `public` class in a subpackage can still be an internal detail under the module model.

## 5. Reconciling Named Interfaces with the Package Tree

A module can expose additional subpackages using `@NamedInterface`. For example:

~~~text
com.acme.shop.inventory
├── InventoryManagement.java
├── internal
│   └── InventoryManagementImpl.java
└── events
    ├── package-info.java
    └── StockReserved.java
~~~

File `events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
~~~

In documentation, `inventory::events` is a named interface of module `inventory`. When reconciling, confirm:

1. The package declared in `package-info.java` matches the current package path.
2. The `@NamedInterface` annotation is still present and uses the expected name.
3. Types documented under the named interface actually reside in the exposed package.
4. Consuming modules reference the exact interface name in `allowedDependencies`.

For example, module `shipping` may declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.acme.shop.shipping;
~~~

If documentation states `inventory::events` while package `com.acme.shop.inventory.integration` changed its annotation from `@NamedInterface("events")` to `@NamedInterface("integration")`, diagrams and source metadata no longer match. Determine whether that was an intentional contract change or a missed update.

## 6. Comparing Documented Dependencies Against Imports and Event Listeners

A dependency between two modules can arise from direct API calls, constructor injection, referenced types, or event listeners. When checking diagrams, trace the consuming module's source code to confirm each edge.

Example of module `order` using `inventory`'s API:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryManagement inventory;

    PlaceOrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
~~~

The dependency graph must show `order` depending on `inventory`.

With an event listener:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Create shipping request.
    }
}
~~~

`shipping` requires the `OrderCompleted` event type, so the module depends on `order`. Event flow runs from publisher `order` to subscriber `shipping`, whereas dependency direction points from the subscriber to the module owning the event contract.

Inspect both representations carefully so you do not misread arrows. One diagram may illustrate event flow, while a dependency diagram depicts the opposite dependency direction.

## 7. Regenerating Documentation from the Spring Modulith Model

Spring Modulith provides `Documenter` to generate documentation from `ApplicationModules`. Example generating Application Module Canvases:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentation {

    void generate() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeModuleCanvases();
    }
}
~~~

The model is constructed from `ShopApplication.class`, so documentation reflects the packages and metadata Spring Modulith detects at generation time.

After renaming packages, adding modules, exposing named interfaces, or changing dependencies, re-run documentation generation. Do not keep using an old canvas as evidence of the new structure.

You can combine documentation generation with architecture verification:

~~~java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.verify();
new Documenter(modules).writeModuleCanvases();
~~~

`verify()` validates architectural rules. `Documenter` creates documentation so readers can inspect the model. Successful documentation generation does not substitute for verification, and passing verification does not guarantee business descriptions in the canvas are semantically accurate.

## 8. Using a Reconciliation Table to Spot Discrepancies

When reviewing a module, you can build a short table with these columns:

| Item | Actual package tree | Current documentation | Result |
| --- | --- | --- | --- |
| Module name | `inventory` | `inventory` | Match |
| Base package | `com.acme.shop.inventory` | `com.acme.shop.inventory` | Match |
| Public API | `InventoryManagement` | `InventoryManagement` | Match |
| Named interface | `inventory::events` | `inventory::events` | Match |
| Internal packages | `internal`, `persistence` | `internal`, `persistence` | Match |
| Dependency | `order -> inventory` | `order -> inventory` | Match |

If the result does not match, note the type of discrepancy:

- **Package mismatch:** documentation references a package that was renamed or moved.
- **Module mismatch:** the package tree has a new module that documentation has not updated yet.
- **API mismatch:** documentation exposes a type that moved into an internal package or no longer exists.
- **Named interface mismatch:** the exposed name or package has changed.
- **Dependency mismatch:** source has a new edge missing from the diagram, or the diagram keeps an edge already removed.
- **Responsibility mismatch:** packages are unchanged, yet the module's business function has shifted.

Do not blindly edit documentation to match every difference. First determine whether the source code or the documentation reflects the latest architectural decision. If the package tree changed intentionally, update documentation. If the package tree changed unexpectedly, inspect the refactoring or metadata.

## 9. Reconciliation Workflow After a Refactoring

Follow this sequence:

1. Identify the application class and root package used to build the model.
2. Inspect the new package tree and list module base packages.
3. Open `package-info.java` to verify `@ApplicationModule` and `@NamedInterface`.
4. Reconcile public APIs, internal packages, and named interfaces for each module.
5. Check imports, constructor injection, and event listeners to confirm dependencies.
6. Check `allowedDependencies` and module identifiers if module names changed.
7. Run `ApplicationModules.verify()` to detect invalid dependencies and cycles.
8. Regenerate Application Module Canvases with `Documenter`.
9. Compare new documentation with existing docs and update business descriptions if needed.
10. Integrate verification and documentation generation into a CI workflow suited to the project.

This workflow lets teams verify both code structure and the architectural narrative others rely on.

## 10. Integrating Checks into CI

An architecture test keeps module rules continuously verified:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The test should run in the regular test pipeline to catch violating dependencies as soon as changes arrive. If the project generates documentation automatically, add the canvas generation step after architecture verification succeeds.

When reviewing CI results, distinguish:

- Verification test failed: the model has an architectural violation that needs to be resolved.
- Generated documentation changed: packages, modules, APIs, or dependencies may have changed.
- Manual documentation changed while the model did not: check whether prose descriptions accurately reflect the code.

Do not compare only rendered diagram images. Store or review source documentation artifacts appropriate to the project workflow so reviewers can clearly identify which modules and dependencies changed.

## 11. Limitations of Reconciliation

The package tree and Spring Modulith documentation help clarify module structure, but they do not capture every runtime aspect:

- Component scanning can register beans from multiple packages; that does not automatically turn internal packages into APIs.
- Beans can be registered via `@Bean`, `@Import`, or auto-configuration outside regular component scanning.
- Dependency diagrams do not prove that event listeners execute successfully.
- The Application Module Canvas does not replace detailed business specs or HTTP API contracts.
- `ApplicationModules.verify()` checks architectural rules supported by the model; it does not confirm every design decision is sound.
- A package can keep its name while business responsibilities shift; this case requires content review and manual description updates.

Therefore, combine package tree reconciliation, generated documentation, architecture tests, and reviews by module-owning teams.

## 12. Common Misconceptions

**Assuming diagrams are a direct mirror of the directory tree.** Diagrams depict modules and dependencies; the package tree shows package and class locations. One module can contain multiple subpackages.

**Assuming that because `internal` does not appear in documentation, it does not exist.** Documentation may focus on module-level APIs and dependencies. Check the source tree when confirming internal details.

**Assuming every `public` class is public API.** Spring Modulith treats subpackages as internal by default, even when classes have the `public` modifier.

**Assuming a named interface is a separate module.** A named interface extends the API surface of its parent module; it does not create a new application module.

**Assuming event flow and the dependency graph share the same arrow direction.** Subscribers depend on the module providing the event type, while events flow from publisher to subscriber.

**Assuming regenerating canvases is enough to verify architecture.** Canvases aid observation; `ApplicationModules.verify()` is what verifies dependency rules supported by the model.

**Assuming auto-generated documentation always describes business responsibility accurately.** Tools can derive structure and dependencies from code, yet teams still must review semantic content and update explanations.

## 13. Checklist for Reconciling Documentation with the Package Tree

- [ ] Identified the correct application class and root package.
- [ ] Each documented module has a corresponding root package in the source tree.
- [ ] Module identifiers and display names are clearly distinguished.
- [ ] Public APIs reside in base packages or exposed named interfaces.
- [ ] Internal subpackages are not misdocumented as APIs.
- [ ] Every documented named interface has the corresponding `package-info.java` and annotation.
- [ ] Dependencies in diagrams match imports, injection points, and event listeners.
- [ ] `allowedDependencies` accurately reflects contracts used by consuming modules.
- [ ] Event flow is not confused with dependency direction.
- [ ] Ran `ApplicationModules.verify()` after changes.
- [ ] Regenerated Application Module Canvases from the new model.
- [ ] Updated responsibility descriptions if module functionality changed.
- [ ] Kept architecture tests active in CI.

## 14. Conclusion

Reconciling documentation with the package tree is how you ensure architecture documentation still reflects the module structure in the codebase. Start from the application's root package, verify each base package, public API, named interface, and dependencies formed by imports, injection, or event listeners.

After refactoring, regenerate Application Module Canvases from `ApplicationModules` and use `ApplicationModules.verify()` to check boundaries. When discrepancies appear, determine which changes are intentional architectural updates and update documentation or source metadata accordingly. Combine this step with module-owner reviews to keep both code structure and architectural explanations consistent.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `Documenter` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
