# Understanding the impact of Type.OPEN on verification

In Spring Modulith, a closed Application Module only exposes its base package and declared Named Interfaces. The remaining subpackages are internal. When marking a module with **Type.OPEN**, access rules change significantly: types in subpackages are also included in the unnamed interface, except for types explicitly assigned to a Named Interface. As a result, other modules can reference most internal types that architecture verification would reject in a closed module.

This change directly affects the outcome of **ApplicationModules.verify()**. This lesson explains precisely which rules are relaxed, which checks remain active, how to read the dependency graph, and how to use open modules as a transitional step when restructuring legacy systems.

## 1. By default, Application Modules are closed

Suppose the application has the root package **com.acme.shop** and the **catalog** module:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   ├── ProductId.java
│   ├── internal
│   │   ├── JpaProductRepository.java
│   │   └── ProductEntity.java
│   └── pricing
│       └── PriceCalculator.java
└── checkout
    └── CheckoutService.java
~~~

By default rules:

- **com.acme.shop.catalog** is the base package of the **catalog** module and serves as the default API package.
- **com.acme.shop.catalog.internal** and **com.acme.shop.catalog.pricing** are internal subpackages.
- The **checkout** module can reference types exposed in the default API package.
- The **checkout** module must not directly reference **JpaProductRepository**, **ProductEntity**, or **PriceCalculator** if those types reside solely in internal subpackages.

A class in a subpackage might need a **public** modifier so packages within the same module can call it. That modifier allows Java to compile the call, but does not make the class a cross-module API. Spring Modulith enforces architectural boundary checks on top of Java's access rules.

## 2. Declaring an open module with Type.OPEN

To mark **catalog** as an Open Application Module, add the annotation to **package-info.java** in the root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.catalog;
~~~

In Kotlin, use a metadata class annotated with **@PackageInfo**:

~~~kotlin
package com.acme.shop.catalog

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(type = ApplicationModule.Type.OPEN)
@PackageInfo
class ModuleMetadata
~~~

**Type.OPEN** is metadata describing the Application Module type for Spring Modulith. It is not a component scan configuration, does not change class modifiers, and does not turn package-private types into public under Java rules.

## 3. What does Type.OPEN change in the exposure model?

When a module is open, Spring Modulith changes how interfaces are built and how access is verified:

1. Types located in the module's subpackages are placed into the unnamed interface, alongside types in the base package.
2. Types explicitly assigned to a Named Interface still belong to that Named Interface.
3. Other modules are generally permitted to reference internal types of an Open Application Module.

With the structure in the previous section, **ProductCatalog**, **JpaProductRepository**, **ProductEntity**, and **PriceCalculator** all belong to the unnamed interface unless a separate Named Interface is declared. Therefore, references to those types are no longer considered unauthorized internal access solely because they reside in subpackages.

| Component | Closed module | Open module |
|---|---|---|
| Types in base package | Belong to default API | Belong to unnamed interface |
| Types in subpackages without Named Interface | Internal | Placed in unnamed interface |
| Types assigned an explicit Named Interface | Belong to that Named Interface | Still belong to that Named Interface |
| Other modules referencing internal types | Violates exposure rules | Generally allowed |

The key point is that **Type.OPEN does not merely suppress a warning**. It changes the set of types the module exposes in the Spring Modulith model. Uncategorized subpackages are treated as part of the unnamed interface.

## 4. Direct impact on ApplicationModules.verify()

Application structure is typically verified using:

~~~java
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @org.junit.jupiter.api.Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

With a closed module, a reference from **checkout** to **catalog.internal.JpaProductRepository** is flagged as accessing an internal package.

When **catalog** switches to **Type.OPEN**, that reference generally no longer violates the API package access rule. The reason is that the internal type has been placed into the open module's unnamed interface.

This can cause **verify()** to flip from failing to passing even though consumer source code still directly imports an internal repository or entity. Therefore, if a violation disappears after switching a module to OPEN, treat it as a consequence of relaxing boundaries, not as proof that the dependency design has improved.

## 5. Checks that remain in effect

**Type.OPEN does not disable all verification.** Independent rules still need to be understood and checked:

- The **allowedDependencies** list on the consuming module still restricts which modules it is allowed to depend on.
- An exposed type does not mean every module is allowed to reference it when the consumer has declared an allowlist.
- Other architectural rules configured for the application may still be enforced.

For example, **checkout** is only permitted to depend on **catalog**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.checkout;
~~~

Because **catalog** is open, types in its subpackages not assigned an explicit Named Interface belong to the unnamed interface. The **catalog** dependency permits the consumer to use that unnamed interface.

If a subpackage is assigned an explicit Named Interface, it remains distinct from the unnamed interface. When a consumer is only allowed to use the **spi** Named Interface, declare it explicitly:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog :: spi"
)
package com.acme.shop.integration;
~~~

If the consumer needs both the unnamed interface and the **spi** Named Interface, declare both:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "catalog", "catalog :: spi" }
)
package com.acme.shop.integration;
~~~

Therefore, interpret the two mechanisms separately:

1. **Type.OPEN** determines which types the providing module exposes via its unnamed interface.
2. **allowedDependencies** determines which modules and interfaces the consuming module is allowed to depend on.

## 6. Impact on dependency cycle checks

Another important difference is that Open Application Modules are excluded from the cycle detection algorithm, as described by **ApplicationModule.Type.OPEN**.

With closed modules, Spring Modulith checks the dependency graph to detect cycles at the Application Module level. When a module is OPEN, you should not rely on that cycle detection rule to catch every cycle involving the open module.

For example:

~~~text
orders ─────> catalog (OPEN)
   ^              |
   └──────────────┘
~~~

If an open module lies on a cycle, cycle verification may fail to report the issue the same way it would with closed modules. Thus, switching a module to OPEN can weaken dependency graph verification in addition to allowing broad access to internal types.

When you need to evaluate how an open module is wired, inspect the actual dependency graph and review bidirectional imports. The goal of migration is to gradually narrow dependencies, then return the module to the closed state to restore full boundary and cycle checking.

## 7. Before and after switching to OPEN

Suppose **checkout** is importing **catalog**'s repository:

~~~java
package com.acme.shop.checkout;

import com.acme.shop.catalog.internal.JpaProductRepository;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final JpaProductRepository repository;

    CheckoutService(JpaProductRepository repository) {
        this.repository = repository;
    }
}
~~~

When **catalog** is closed, this reference violates module boundaries because the consumer accesses an internal package. When **catalog** is OPEN, the reference can pass exposure checks because the repository belongs to the open module's unnamed interface.

However, **CheckoutService** directly depends on how **catalog** stores data. If the repository switches to JDBC, renames an entity, or changes query strategies, the **checkout** module may have to change too. Verification accepting the import does not eliminate that coupling risk.

A better design is for **catalog** to expose a business contract:

~~~java
package com.acme.shop.catalog;

public interface ProductCatalog {

    ProductDetails findProduct(String productId);
}
~~~

The **checkout** module only references **ProductCatalog**. The implementation and repository reside in **catalog.internal**. Once consumers have migrated to the public contract, the module can be closed again and **verify()** can confirm no imports into internals remain.

## 8. When is Type.OPEN useful?

Spring Modulith targets Open Application Modules primarily at legacy codebases migrating gradually toward tighter module organization. In a legacy system, subpackages may already be used directly by many other parts of the application. Switching immediately to closed modules could surface a flood of violations all at once.

OPEN can be used as a transitional step:

1. Begin modeling existing modules and mark OPEN to record module boundaries while legacy dependencies still exist.
2. Review modules referencing internal subpackages.
3. Group types that need sharing into business APIs or Named Interfaces with clear responsibilities.
4. Migrate consumers to the exposed contracts.
5. Narrow **allowedDependencies** so each consumer only uses the interfaces it needs.
6. Remove **Type.OPEN** or switch the module back to CLOSED.
7. Re-run **ApplicationModules.verify()** to detect any remaining internal references and cycles.

In a fully modularized application, keeping many modules OPEN is usually a sign that package structure or business boundaries have not been partitioned properly. Do not use OPEN as a default workaround to make every import valid.

## 9. What Type.OPEN does not do

To avoid misunderstandings, distinguish clearly:

| What Type.OPEN does | What Type.OPEN does not do |
|---|---|
| Places types in subpackages without a Named Interface into the unnamed interface | Does not turn package-private classes into public in Java |
| Allows other modules to reference internal types under exposure rules | Does not automatically create Spring beans or alter component scan |
| Changes internal access verification outcomes | Does not replace the consumer's dependency allowlist |
| Excludes the open module from the cycle detection algorithm | Does not guarantee the dependency graph is cycle-free |
| Useful for legacy codebase migration | Does not automatically refactor packages or redesign APIs |

**Type.OPEN** is an architectural boundary decision in the Spring Modulith model. It is not a compile-error fixer or an automated source-code modularization tool.

## 10. Workflow for interpreting verification results

When **ApplicationModules.verify()** changes its result after a module is switched to OPEN, analyze it in sequence:

1. Identify whether the original violation was internal package access, an out-of-allowlist dependency, or a cycle.
2. Check whether the referenced type resides in the base package, an ordinary subpackage, or an explicit Named Interface.
3. Determine whether the providing module is currently OPEN.
4. Check whether the consumer declares **allowedDependencies** and is permitted to use the right interface.
5. If an internal access violation disappeared, note that OPEN placed the type into the unnamed interface.
6. If a cycle is suspected, inspect edges passing through OPEN modules separately because those modules are excluded from cycle detection.
7. Decide whether consumers can already be migrated to an API/Named Interface so the module can be closed again.

Do not just look at a final PASS result. Compare the module model before and after changing the module type to understand exactly which rules were relaxed.

## 11. Testing the process of closing a module again

Once consumers have been moved off internal packages, remove the OPEN declaration so the module returns to closed. Then run the architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesClosedModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

If the test fails, inspect each violation and address it at the proper contract:

- Move shared types to the API package if they belong to the module's primary API.
- Expose a subpackage with **@NamedInterface** if it forms a dedicated contract group.
- Update **allowedDependencies** on the consumer to grant the exact dependency permission.
- Remove imports to internal repositories, entities, or adapters if the consumer should not know those details.

Only close the module once consumers use the proper contracts. Then verification can protect tighter boundaries, and changes to the module's implementation cause less cascading impact.

## References

- [Spring Modulith Reference — Fundamentals, Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html): how to declare open modules, impact on exposure, and recommendations for legacy codebases.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): rules checked by **ApplicationModules.verify()** and exceptions for accessing internals of open modules.
- [Spring Modulith Javadoc — ApplicationModule.Type](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html): meaning of **OPEN**, **CLOSED**, and impact on cycle detection.
