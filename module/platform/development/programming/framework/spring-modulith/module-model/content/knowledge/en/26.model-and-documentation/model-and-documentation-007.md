# Verifying Documentation After Renaming Packages

Renaming an application module's package can affect more than `package` and `import` statements. Spring Modulith infers the module model from package structure, package metadata, and Java type references. Therefore, after refactoring packages, you need to re-verify which modules are detected, which module identifiers are in use, whether dependencies are still valid, and whether generated architecture documentation reflects the new structure.

Documentation generated prior to refactoring may continue to contain old package names, old module names, or outdated dependency edges. `ApplicationModules.verify()` checks architectural rules against the current model; `Documenter` regenerates documentation from that model. The two steps serve different goals and should be performed together after renaming packages.

Within `SPRING_MODULITH_MODULE_MODEL`, this lesson presents the verification workflow after a package rename: confirming module detection, metadata, identifiers, dependencies, Spring component scanning, regenerating documentation, and reviewing changes before accepting the refactor.

## 1. Why Does Renaming Packages Affect Module Documentation?

Spring Modulith uses package structure to define application module boundaries and classify API or internal packages. For example, an application with root package `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java
│   └── internal
├── order
│   └── internal
└── payment
    └── internal
```

Under default module detection, direct subpackages of the root package can be recognized as application modules. The `inventory` module has base package `com.example.shop.inventory` and its default identifier is typically `inventory`.

Suppose the team renames the package:

```text
com.example.shop.inventory
```

to:

```text
com.example.shop.stock
```

This change can affect:

- `package` declarations and `import` statements in source code.
- The root package Spring Modulith uses to detect the module.
- The default module identifier if the identifier is derived from the package name.
- `allowedDependencies` and named-interface dependencies referencing the old identifier.
- The location and content of `package-info.java` containing `@ApplicationModule` or `@NamedInterface`.
- Component scanning if the new package falls outside the application's scan scope.
- Package names displayed in the module model, diagrams, and module canvases.
- Manual documentation or code examples still mentioning the old package.

Thus, a package rename is only complete when source code, the module model, dependency metadata, and documentation are all consistent.

## 2. Distinguishing Types of Names Before Refactoring

Before renaming packages, record three distinct values:

| Concept | Example before refactor | Role |
|---|---|---|
| Base package | `com.example.shop.inventory` | Java namespace of the module |
| Module identifier | `inventory` | Logical name used in the model and dependency metadata |
| Display name | `Inventory Management` | Human-readable label in documentation |

Without an explicit `id`, the default identifier may be derived from the module/package name. Consequently, renaming the package from `inventory` to `stock` may change the default identifier as well.

Display name is presentation metadata. If `displayName = "Inventory Management"` is declared, that label can stay unchanged when the package changes. However, keeping the display name does not preserve the module identifier. If consumers reference the identifier `inventory`, decide whether declaring `id = "inventory"` is needed to preserve the logical identity.

Example after refactoring:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

Here the base package changed to `com.example.shop.stock`, the identifier remains `inventory`, and the display name remains `Inventory Management`. The `id` attribute requires a Spring Modulith version that supports it; check your project's dependency version before using it.

## 3. Confirming Root Package and Module Detection

`ApplicationModules` creates the model from the passed application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

Before and after renaming packages, confirm that `ShopApplication` remains in an appropriate root package and modules are still detected under the strategy the project uses.

### When only a child module package is renamed

If `ShopApplication` stays in `com.example.shop` and the module moves from `com.example.shop.inventory` to `com.example.shop.stock`, the new module still resides under the root package. With a detection strategy based on direct subpackages, it can still be detected as a module; the default name may change to match the new package.

### When a module is moved outside the root package

If the module is moved to `com.example.stock`, it is no longer a subpackage of `com.example.shop`. With discovery configured around the old root package, the module may no longer be detected in the model.

In that case, revisit the root package design, the location of the `@SpringBootApplication` class, and the detection strategy. Do not merely update documentation to mention the new package while the module has disappeared from the model.

### When using explicit module detection

If the project uses the `explicitly-annotated` strategy, confirm that the new package still carries the required `@ApplicationModule` metadata to be detected. Moving sources while forgetting `package-info.java` can cause the module to stop appearing as expected.

## 4. Moving `package-info.java` Along with the Package

Package metadata is part of the architectural model. When renaming packages, move and update every corresponding `package-info.java` file.

Example before refactoring:

```text
src/main/java/com/example/shop/inventory/package-info.java
src/main/java/com/example/shop/inventory/spi/package-info.java
```

Module metadata:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

Named interface metadata:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

After moving to `com.example.shop.stock`, the metadata files must declare the new package:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
```

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.stock.spi;
```

Check both the root package and subpackages. If `package-info.java` still declares the old name, the metadata may not attach to the package the team intends to expose.

## 5. Checking Named Interfaces After Renaming Packages

A named interface name and the package containing it are two different values. For example, package `com.example.shop.inventory.spi` is exposed under the name `spi`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

After renaming the package to `com.example.shop.stock.spi`, the named interface name can still remain `spi`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.stock.spi;
```

If the module identifier is kept as `inventory`, consumers continue to use:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

If the default identifier changes to `stock`, consumers must reference the new identifier:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "stock::spi"
)
package com.example.shop.order;
```

During review, confirm that three elements match:

1. The provider has `@NamedInterface("spi")` on the new package.
2. Consumers reference the correct module identifier.
3. The name after `::` matches the exposed named interface name exactly.

Do not rename a named interface solely because the Java package was renamed if the logical contract of that API group has not changed.

## 6. Checking `allowedDependencies` and Module References

`allowedDependencies` uses module identifiers, not fully qualified package names. When a package rename changes the default identifier, consumers must be updated.

Example before refactoring:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "payment::processing" }
)
package com.example.shop.order;
```

If the provider changes its identifier from `inventory` to `stock`, the consumer needs to update to:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "stock", "payment::processing" }
)
package com.example.shop.order;
```

If the provider declares `id = "inventory"` to keep the identifier, the consumer continues to use `inventory`.

Search for references not only in `allowedDependencies`, but also in:

- `module::interface` strings.
- Tests or helpers calling `getModuleByName(...)`.
- Scripts, configurations, or internal tools referencing module identifiers.
- Architecture documentation, diagrams, and code examples.

Do not blindly replace every occurrence of `inventory` with `stock` without classifying them. Some occurrences are package paths, some are module identifiers, and some are display names or domain terms. They may require different values after refactoring.

## 7. Checking Java References and Package Imports

IDE refactoring or the compiler can help update Java type references. After renaming packages, check:

- `package` declarations of all moved classes.
- `import` statements in consumers.
- Fully qualified class names used directly in annotations or configurations.
- Generic types, method parameters, return types, and inheritance.
- Test fixtures, test slices, and test configurations referencing the old package.
- Resource paths or package-aligned configuration files if used by the project.

Example old import:

```java
import com.example.shop.inventory.InventoryAvailability;
```

After moving the interface to the new package:

```java
import com.example.shop.stock.InventoryAvailability;
```

If the identifier remains `inventory`, Java imports still use the `stock` package, while `allowedDependencies` still uses the `inventory` identifier. This is a classic illustration of why package names and module identifiers are not interchangeable.

## 8. Checking Spring Component Scanning

Spring Boot typically scans components starting from the package containing the `@SpringBootApplication` class and its subpackages. If the module is only moved among subpackages of the existing root, default component scanning usually still covers the new module.

However, if the module is moved outside the root package, beans may no longer be scanned. In that case, the Spring context may miss services, repositories, or listeners even if the Spring Modulith module model has been reconfigured.

Example application class:

```java
package com.example.shop;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

If the module stays at `com.example.shop.stock`, it remains a subpackage of `com.example.shop`. If moved to `com.example.stock`, re-evaluate component scanning and the root application class location. Do not add a broad `@ComponentScan` mechanically; choose a root package that reflects the application's scope.

After refactoring, use a context test to confirm beans are registered and injected:

```java
@SpringBootTest
class ApplicationContextTests {

    @Test
    void applicationContextStarts() {
        // Spring must be able to create the context with the beans after refactoring.
    }
}
```

`ApplicationModules.verify()` and a Spring context test verify two different aspects: one checks module boundaries, while the other verifies runtime bean instantiation.

## 9. Re-checking the Module Model Before Generating Documentation

After updating sources and metadata, rebuild the model:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

Compare the output against the expected structure:

| Item to verify | Expected result |
|---|---|
| Detected module | The module appears exactly once in the model |
| Base package | Displays the new package |
| Logical name/identifier | Kept or changed per the refactoring decision |
| Display name | Keeps the business label if module responsibility did not change |
| Named Interface | Retains the right name and exposed package |
| Spring beans | Components belonging to the new module are recognized |
| Dependencies | Consumers reference the right providers and interfaces |

If a module does not appear, inspect the root package, detection strategy, and metadata before generating documentation. If a module appears with an unexpected new identifier, review `id` and dependency references.

## 10. Running `ApplicationModules.verify()` After Renaming Packages

Put architecture checks into a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructureAfterPackageRefactoring() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check helps catch:

- Dependency cycles introduced by package or reference changes.
- Consumers accessing unexposed internal packages.
- Direct dependencies not listed in `allowedDependencies`.
- Misreferenced named interfaces or module identifiers.

`verify()` does not judge whether documentation titles are readable, nor does it bootstrap the entire Spring context. After verification passes, you still need to check component scanning and generated documentation.

## 11. Regenerating Documentation from the New Module Model

Documentation generated before the package rename reflects the model at the earlier point in time. After confirming the new model, use `Documenter` to regenerate the needed documents.

Example:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

new Documenter(modules)
        .writeModulesAsPlantUml()
        .writeIndividualModulesAsPlantUml()
        .writeModuleCanvases();
```

Outputs can include the overview module diagram, individual module diagrams, and Application Module Canvases. Because they are generated from the current module model, packages and dependency relationships displayed in the documentation will reflect the post-refactor structure.

Only invoke documentation generation methods after the module model has been checked. If the model is still missing modules or has invalid dependencies, generating documentation can produce diagrams that are consistent with that broken model.

## 12. Reviewing Generated Documentation and Spotting Stale Content

After regenerating documentation, review the outputs rather than assuming running `Documenter` cleaned up all old traces.

Check:

- Do old packages still appear in PlantUML diagrams or module canvases?
- Does a module appear twice under both old and new names?
- Do dependency arrows point in the right consumer → provider direction?
- Do Named Interfaces have the correct names and sit under the right module?
- Are beans still classified accurately as API/internal after moving packages?
- Do display names still reflect business responsibilities?
- Do paths and links in documentation point to the new source/packages?

Old documentation may remain in the output directory or in committed documentation folders, depending on project workflow. Clearly distinguish which files are created by `Documenter` and which are hand-edited, then update or remove stale generated files according to the repository's documentation management workflow. Do not manually delete files whose origin is unknown.

## 13. Comparing Diffs Before and After Refactoring

Git diff helps spot unexpected documentation changes:

```bash
git diff --stat
git diff -- path/to/generated/module-documentation
```

When reviewing diffs, classify each change:

| Change type | Likely valid after package rename? | What to confirm |
|---|---|---|
| Base package changed | Yes | New package is in the right place and module is still detected |
| Module identifier changed | Possibly | Consumer metadata and referencing tools were updated |
| Display name unchanged | Usually keep if responsibility unchanged | Label remains semantically accurate for the business |
| Dependency edges changed | Possibly | Change reflects actual references and intended new design |
| Named Interface disappeared | Investigate | Package metadata was forgotten or renamed |
| Spring bean vanished from canvas | Investigate | Component scan, stereotype, and module scope changed |
| Old diagram still present | Investigate | Stale output was not replaced or cleaned per workflow |

Do not approve a diff solely because few files changed. A module disappearing from a diagram can signal a broken root package or detection strategy.

## 14. Updating Manual Documentation and Code Examples

`Documenter` cannot know about every manual document in the repository. After renaming packages, search and review content that might contain old names:

- Onboarding guides and architecture documentation.
- Module READMEs or code examples in internal docs.
- Hand-drawn diagrams.
- Configurations, scripts, or test helpers referencing old packages.
- Links to source code in wikis or documentation portals.
- Sample component scan and test package configurations.

When updating docs, distinguish package paths from module identifiers. For example, the new package may be `com.example.shop.stock`, while the identifier remains `inventory` and the display name remains `Inventory Management`. Documentation must use the right value for each context.

## 15. Complete Post-Package-Rename Verification Workflow

The following workflow can be applied to a refactoring:

1. **Record the pre-refactor state.** Save base packages, identifiers, display names, named interfaces, and the dependency graph.
2. **Rename packages using a refactoring tool.** Move sources, tests, and related resources.
3. **Update package metadata.** Move `package-info.java` and update `@ApplicationModule` and `@NamedInterface` to match the new packages.
4. **Decide on identifiers.** Keep `id` if logical identity stability is needed; if using default naming, update consumer references when identifiers change.
5. **Keep or update display names.** Keep labels if business responsibilities stay the same; change them when module scope genuinely changes.
6. **Update dependency metadata.** Check `allowedDependencies` and `module::interface` in consumers.
7. **Check module detection.** Confirm root packages and detection strategy still cover the new module.
8. **Check component scanning.** Confirm Spring still finds components, repositories, and listeners after the move.
9. **Build the new module model.** Use `ApplicationModules.of(...)` and inspect modules, packages, beans, and dependencies.
10. **Run verification.** Call `ApplicationModules.verify()` to check cycles, encapsulation, and whitelists.
11. **Regenerate documentation.** Use `Documenter` to produce PlantUML diagrams and module canvases from the new model.
12. **Review generated diffs.** Look for old packages, duplicate modules, wrong edges, and stale generated files.
13. **Update manual documentation.** Fix examples, links, and guides still referencing old packages.
14. **Verify Spring context and business behavior.** Confirm bean wiring and module flows still work.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Renaming a package only requires fixing imports | You must check module detection, package metadata, identifiers, dependencies, component scanning, and documentation. |
| Module identifiers always stay the same when packages change | Default identifiers can change with the module/package name; use an explicit `id` if it must stay fixed. |
| Keeping `displayName` preserves module identity | Display name is only a presentation label; identifiers must be managed separately. |
| `@NamedInterface` does not need to move with the package | The named interface's `package-info.java` must follow the new package and declare the right package name. |
| `allowedDependencies` uses full package names | It uses module identifiers or `module::interface`. |
| `verify()` automatically generates new documentation | `verify()` checks rules; `Documenter` is what generates documentation. |
| Old documentation vanishes automatically when generating new docs | You must inspect the output directory and handle stale generated files per project workflow. |
| Seeing the module in a diagram is enough | Confirm base package, identifier, display name, APIs, beans, and dependencies are all accurate. |
| `ApplicationModules.verify()` verifies component scanning | A Spring context test is needed to confirm beans are registered and injected at runtime. |
| Packages outside the root are still auto-detected | Detection depends on the root package and active detection strategy. |

## 17. Post-Package-Rename Review Checklist

- [ ] The root application class still defines the application scope properly.
- [ ] The new module is detected exactly once.
- [ ] The base package in the module model is the new package.
- [ ] The module's `package-info.java` has been moved and updated.
- [ ] `@NamedInterface` remains attached to the right subpackage.
- [ ] The module identifier is kept or changed per an explicit decision.
- [ ] `displayName` accurately reflects business responsibilities.
- [ ] `allowedDependencies` and named-interface references use the right identifiers.
- [ ] Java imports and test references no longer contain unintended old packages.
- [ ] Component scanning still discovers Spring components.
- [ ] `ApplicationModules.verify()` succeeds.
- [ ] The Spring context test starts the application.
- [ ] PlantUML diagrams and module canvases have been regenerated from the new module model.
- [ ] Generated diffs contain no unintended old packages or duplicate modules.
- [ ] Manual documentation and code examples have been updated.

## 18. Conclusion

After renaming packages, both the module model and architecture documentation must be re-verified. A package rename can affect module detection, default identifiers, package metadata, named interfaces, dependency references, and component scan scope. Display names can be kept stable so documentation continues to use the same business labels; if logical identity must stay unchanged, manage `id` separately.

A safe workflow is to update sources and `package-info.java`, confirm the module model with `ApplicationModules`, run `verify()`, verify the Spring context, and regenerate documentation with `Documenter`. Finally, review PlantUML diagrams, module canvases, diffs, and manual docs for old packages, duplicate modules, or invalid dependencies. `verify()` protects architectural rules; `Documenter` reflects the current model; documentation review confirms readers see the accurate post-refactor structure.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `Documenter` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
