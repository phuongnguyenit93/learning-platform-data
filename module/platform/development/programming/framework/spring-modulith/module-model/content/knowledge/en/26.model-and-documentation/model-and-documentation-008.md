# Keeping Display Names Stable

In Spring Modulith, each application module has a logical name for identification in the model and can have a `displayName` for human presentation. The display name appears in architecture documentation, module canvases, or model reports; it helps readers understand the module's business responsibility without having to deduce it from Java packages.

If `displayName` is not declared, presentation usually relies on the module name discovered from package structure. This is convenient when packages are stable, but the label can shift when the team renames packages or reorganizes modules. Declaring `displayName` explicitly keeps documentation labels stable across technical refactorings.

`displayName` is a label for human readers. It does not replace the module identifier, change the base package, expose APIs, or govern dependencies. To keep both logical identity and display name stable, manage `id` and `displayName` as two separate pieces of metadata.

Within `SPRING_MODULITH_MODULE_MODEL`, clear naming helps architecture documentation reflect the long-term business responsibility of a module while package structure can evolve independently.

## 1. Distinguishing Base Package, Module Identifier, and Display Name

These three values are related but serve different purposes:

| Concept | Example | Role |
|---|---|---|
| Base package | `com.example.shop.inventory` | Java namespace containing the module's types |
| Module identifier (`id`) | `inventory` | Logical identifier used in the model and dependency metadata |
| Display name | `Inventory Management` | Human-readable label used in documentation and presentation |

The base package serves the Java compiler and package rules. The identifier identifies the module, such as in `allowedDependencies = "inventory"`. The display name helps readers understand which domain area the module owns.

Do not use the display name in place of the identifier in dependency configuration. For example, `allowedDependencies` references `inventory`, not the string `Inventory Management`.

## 2. Declaring `displayName` on the Root Package

`@ApplicationModule` is placed in `package-info.java` of the application module's root package. An explicit display name can be declared as follows:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

The file resides at:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

In this example:

- The module keeps the base package `com.example.shop.inventory`.
- The identifier continues to be determined by current module detection rules if no explicit `id` is declared.
- `Inventory Management` is the label used to present the module.

If the module also has an explicit `id`, both can be declared:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

Here the package moved to `com.example.shop.stock`, yet the identifier remains `inventory` and the display name remains `Inventory Management`. Examples using explicit `id` require a Spring Modulith version that supports the `id` attribute.

## 3. Why Declare Display Names Explicitly?

Package names often serve technical structure. Over time, teams may rename packages to clarify namespaces, group modules into a bounded context, or retire legacy names. If documentation derives labels directly from the default module name, renaming a package can change titles in diagrams and reports even though business responsibilities stayed the same.

Initial example:

```text
com.example.shop.inventory
```

The presented label might be based on the module name `inventory`. After a refactoring pass, the package is renamed to:

```text
com.example.shop.stock
```

Without `displayName` declared, the name in documentation might switch to a label based on `stock`. If the business name readers already know is still “Inventory Management”, preserve that label with metadata:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

As a result, documentation continues using the same label while Java packages are reorganized. This is stability at the presentation layer; Java imports and references must still be updated to match the new package.

## 4. Display Name Is Not a Technical Identifier

Do not use `displayName` to represent values that code or dependency metadata need to reference reliably.

| Task | Metadata to use |
|---|---|
| Import a Java type | Fully qualified class name in the actual base package |
| Declare dependency on a module | Module identifier in `allowedDependencies` |
| Declare dependency on a named interface | `module-id::interface-name` |
| Display module name in documentation | `displayName` |
| Classify internal vs. API packages | Package structure, `@NamedInterface`, and module type |

Example:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

Consumers still reference the identifier:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

Do not write `allowedDependencies = "Inventory Management"`. A display name can contain spaces, uppercase letters, or reader-friendly phrasing; that is not the identifier syntax for dependencies.

## 5. Display Name Does Not Change Module Boundaries

Changing `displayName` only alters the presentation label declared in module metadata. It does not:

- Turn an internal package into a public API.
- Create or remove an application module.
- Change `allowedDependencies`.
- Change package names or Java imports.
- Register, rename, or inject Spring beans.
- Break or introduce a dependency cycle.

For example, a module can change its label from `Inventory` to `Inventory Management` without changing its API packages or the `order → inventory` relationship. Conversely, moving packages or changing `id` can affect module detection and dependency metadata even if the display name stays unchanged.

Therefore, when reviewing a `displayName` change, treat it as a change to how documentation refers to the module. If the same commit also alters packages, `id`, named interfaces, or whitelists, review those changes as separate architectural decisions.

## 6. Choosing a Display Name That Reflects Business Responsibility

A good display name helps readers understand what the module does. Choose labels that are short, clear, and durable:

- Use the domain or capability name owned by the module.
- Prefer business terminology familiar to the development team.
- Avoid names tied to a specific class, framework, or storage technology.
- Avoid putting team names, owner names, or sprint names into the label.
- Do not use temporary states such as `New`, `Legacy2`, or `Temporary` unless they are domain concepts.
- Apply consistent capitalization and phrasing conventions across modules.

Examples:

| Less stable name | Name that expresses responsibility more clearly |
|---|---|
| `InventoryJpaModule` | `Inventory Management` |
| `OrderTeamModule` | `Order Management` |
| `PaymentV2` | `Payment Processing` |
| `CustomerNew` | `Customer Management` |
| `StockRepositoryModule` | `Inventory Management` if the module owns the full inventory domain |

The display name does not need to repeat the word `Module` at the end. It is a documentation label, not a class name.

## 7. Keeping Labels Stable When Packages Are Renamed

Consider a refactoring from `inventory` to `stock`. There are three cases:

| Pre-refactor metadata | Post-refactor metadata | Outcome |
|---|---|---|
| No `id`, no `displayName` | Package renamed from `inventory` to `stock` | Default module name and module-name-based label may change |
| Has `displayName = "Inventory Management"`, no `id` | Package renamed to `stock`, display name kept | Documentation label stays stable; default identifier may change with the package |
| Has explicit `id = "inventory"` and display name | Package renamed to `stock`, both metadata kept | Both identifier and documentation label stay stable; Java package still changes |

If you only care about documentation headings, an explicit `displayName` may suffice. If consumers or architectural metadata must keep the same identifier, you must also manage an explicit `id`.

Pre-refactor configuration example:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

After refactoring:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

Keep both metadata attributes intact while updating `package` declarations and Java imports to the new namespace. Without setting `id`, do not assume a stable display name also preserves the identifier.

## 8. Keeping Display Names Stable When Module Responsibilities Change

Stability does not mean holding onto an outdated label regardless of how the module's responsibilities evolve. When the business scope genuinely changes, re-evaluate the display name.

Example:

- The `inventory` module initially managed only stock quantities.
- Later, the module also took ownership of reservation policies and stock allocation.
- `Inventory Management` may still describe the expanded scope accurately.
- If the module evolves into a broader capability such as supply chain management, the old name may no longer be accurate.

Distinguish two kinds of change:

1. **Technical refactoring:** packages, classes, or internal organization change while business responsibility stays the same. Keep the display name.
2. **Business boundary change:** the module gains, drops, or transfers responsibilities. You may need to update the display name to reflect the new scope.

When renaming a label, update auto-generated documentation as well as manually maintained architecture docs using the old name. Do not change `id` merely to match the phrasing of a display name if the module's logical identity has not changed.

## 9. Display Names and Auto-Generated Architecture Documentation

Spring Modulith provides `Documenter` to generate documentation from `ApplicationModules`, such as Application Module Canvases and module diagrams. Module metadata allows documentation to present modules using readable names instead of only listing technical packages.

Example creating the model and generating module canvases:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

new Documenter(modules).writeModuleCanvases();
```

When `displayName` is declared explicitly, documentation can use that label wherever the module name is presented. Consequently, renaming a package does not necessarily alter module headings in documentation.

After changing a display name, regenerate architecture documentation per project workflow and review the output files:

- Does the module title accurately reflect business responsibility?
- Does the same module appear under multiple different labels?
- Do dependency diagrams preserve the right edges and module identifiers?
- Do committed documents still contain the old name?

Display names make documentation easier to read, but they do not replace reviewing diagram content and scope. If module boundaries changed, evaluate both dependency edges and exposed APIs.

## 10. Naming Conventions Across All Modules

A project should define clear conventions so metadata authors do not arbitrarily mix package names, identifiers, and display names.

Example convention:

| Metadata | Recommended convention | Example |
|---|---|---|
| Base package | Lowercase Java package name following application namespace | `com.example.shop.inventory` |
| Module identifier | Short, lowercase, stable token | `inventory` |
| Named interface | Short token indicating contract group | `spi`, `events`, `reporting` |
| Display name | Readable phrase expressing business capability | `Inventory Management` |

Do not derive display names by concatenating or capitalizing identifiers in every case. Identifier `crm` may need the label `Customer Relationship Management`; identifier `stock` may need `Inventory Management` if that is the domain term internal users recognize.

For new modules, choose the identifier and display name together while documenting each value's role. For existing modules, prefer keeping labels already used stably in documentation if business responsibilities have not changed.

## 11. Verifying a Module's Display Metadata

After declaring `displayName`, build the model to inspect the modules:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

The model output helps verify logical names, base packages, and recognized Spring beans. When you need to confirm which label appears in documentation, generate module canvases or corresponding documents with `Documenter` and inspect the output.

`ApplicationModules.verify()` remains the architecture check:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules.of(ShopApplication.class).verify();
```

`verify()` checks dependency cycles, encapsulation, and declared dependency rules. It is not a spellcheck or prose-quality check for `displayName`. Choosing a sound label still requires team review.

## 12. Which Changes Need Review When Updating a Display Name?

When changing `displayName`, check artifacts that depend on presentation:

- Regenerated module canvases and architecture diagrams.
- Onboarding guides or design docs using the old label.
- Internal reports or doc pages referencing the display name.
- Naming conventions of sibling modules to ensure consistency.

If packages or identifiers change at the same time, also review:

- Java `package` declarations and `import` statements.
- `allowedDependencies` in consumers if the identifier changed.
- Named interface dependencies in `module::interface` form.
- Configurations or internal scripts referencing module identifiers.
- Detection strategy and architecture tests after refactoring.

Do not use a display name change to mask a module identity change. State clearly which metadata changed and why.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `displayName` is the module identifier | The identifier identifies the module; display name is for presentation. |
| Changing `displayName` changes `allowedDependencies` | Dependencies reference identifiers, not display names. |
| Declaring `displayName` preserves the package | Java packages still change when refactored; display name only preserves the doc label. |
| Keeping `displayName` means keeping the module ID | Declare `id` explicitly if the identifier must stay stable across package renames. |
| Display name decides which packages are exposed | API exposure depends on package structure, Named Interfaces, and module type. |
| `@Service` or bean names change to match `displayName` | A module's display name is not a Spring bean name. |
| Team names belong in the display name | Team names can change; labels should reflect business responsibilities. |
| Always keep the old display name even if responsibilities change | If business boundaries genuinely shift, evaluate and update the label appropriately. |
| `verify()` validates that the display name is appropriate | `verify()` checks architectural rules, not display name wording quality. |

## 14. Workflow for Keeping Display Names Stable

When creating a module or refactoring packages, follow this sequence:

1. **Identify business responsibility.** Briefly state which capability the module owns.
2. **Choose the display name.** Use a readable phrase independent of packages or technologies.
3. **Declare explicitly.** Set `displayName` inside `@ApplicationModule` in the root package's `package-info.java`.
4. **Assess identifier stability needs.** If consumers must retain the same logical name across package renames, declare explicit `id` on a supported version.
5. **Separate metadata from packages.** Never use display names as package names or dependency values.
6. **Refactor packages if needed.** Update Java namespaces, imports, and related configurations.
7. **Regenerate documentation.** Verify module canvases and diagrams display the expected labels.
8. **Review dependencies.** If `id` changed, update consumers referencing the identifier or named interfaces.
9. **Run architecture checks.** Use `ApplicationModules.verify()` to confirm dependencies and encapsulation.
10. **Review terminology.** Ensure the display name aligns with terminology across other modules.

## 15. Checklist for Stable Display Names

- [ ] The display name describes the module's business responsibility.
- [ ] `displayName` is declared explicitly if labels must survive package refactorings.
- [ ] The display name is not mistakenly used as a module identifier.
- [ ] `id` is managed separately if logical identity must be preserved.
- [ ] The name does not depend on teams, owners, sprints, or implementation technologies.
- [ ] Capitalization and terminology are consistent with peer modules.
- [ ] Package declarations and imports are updated independently during refactoring.
- [ ] `allowedDependencies` uses identifiers, not display names.
- [ ] Named interfaces continue to be referenced as `module-id::interface-name`.
- [ ] Auto-generated documentation is regenerated and reviewed after changes.
- [ ] `ApplicationModules.verify()` is run whenever module metadata or dependencies change.
- [ ] Labels are updated when business responsibilities genuinely change.

## 16. Conclusion

`@ApplicationModule`'s `displayName` is a human-readable label that helps documentation and architecture diagrams present modules by business responsibility. Declaring `displayName` explicitly keeps labels stable when Java packages are renamed or reorganized. However, a display name is not a module identifier and does not affect packages, API exposure, or dependency rules.

When logical identity must survive refactoring, manage `id` separately alongside `displayName`. Consumers continue referencing identifiers in `allowedDependencies`, while documentation uses display names for presentation. Choose names based on business capabilities, regenerate documentation after changes, and review labels alongside diagrams so readers still recognize each module's true responsibility.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
