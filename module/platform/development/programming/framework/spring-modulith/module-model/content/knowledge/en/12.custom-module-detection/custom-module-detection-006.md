# Synchronizing the Strategy Between Verification and Documentation

When using a custom `ApplicationModuleDetectionStrategy`, Spring Modulith must recognize the exact same set of modules everywhere the architectural model is used. If verification uses one strategy while documentation is generated from a different configuration, the verification results may not match the C4/UML diagrams or Module Canvas that the team publishes. The safe approach is to register the strategy consistently for both testing and documentation environments, create a single `ApplicationModules` instance as the sole model source, and pass that exact instance to both `verify()` and `Documenter`.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, `ApplicationModules` is the model representing business boundaries, public APIs, and package dependencies in a Spring Boot application. `ApplicationModules.verify()` validates architectural rules against the model; `Documenter` generates diagrams and documentation from that model. Therefore, the accuracy of both outputs depends on constructing them from the same root package, the same detection strategy, and the same related customizations.

## 1. Why must verification and documentation stay synchronized?

Suppose an application has the following packages:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
├── customers
├── config
└── shared
```

The team defines a custom strategy to treat only `orders`, `inventory`, `customers`, and `shared` as application modules; the `config` package is shared infrastructure and not a standalone module.

If verification uses the custom strategy while documentation constructs the model using default detection, the two outputs can diverge:

| Verification | Documentation | Consequence |
|---|---|---|
| Uses custom strategy | Uses default strategy | Tests may exclude `config`, yet the diagram shows `config` as a module |
| Uses default strategy | Uses custom strategy | Tests may report dependencies on `config`, while documentation omits this module |
| Uses two different strategy versions | Each side produces a different module list | Boundaries and dependencies in the documentation no longer reflect the verified model |
| Uses the same strategy and customizations | Uses the same `ApplicationModules` | Verification and documentation reflect the exact same structure |

A mismatch affects more than just the module count. It can alter package module ownership, named interfaces, the dependency graph, and cycle detection results. A clean diagram generated from a different model is not evidence that the structure shown in the diagram passed verification.

## 2. The custom strategy as the source of module detection rules

`ApplicationModuleDetectionStrategy` lets you choose which packages become module base packages. The strategy receives the application's root package and returns a stream of module packages:

```java
package com.acme.shop.architecture;

import java.util.Set;
import java.util.stream.Stream;

import com.tngtech.archunit.core.domain.JavaPackage;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;

public final class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> TECHNICAL_PACKAGES =
        Set.of("config", "mapper", "persistence");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage basePackage) {
        return ApplicationModuleDetectionStrategy.directSubPackage()
            .getModuleBasePackages(basePackage)
            .filter(candidate -> !TECHNICAL_PACKAGES.contains(
                candidate.getRelativeName()
            ));
    }
}
```

This example starts from the default strategy and then excludes technical packages whose names appear in `TECHNICAL_PACKAGES`. In a real project, you can use an allowlist of business capabilities, a package naming convention, or metadata. Choose a rule that is explainable and testable; a blocklist must be updated whenever a new technical package is introduced.

If the strategy also customizes named interfaces, handle that inside the same implementation. For example, exposing every `api` subpackage as a named interface:

```java
import org.springframework.modulith.core.ApplicationModuleInformation;
import org.springframework.modulith.core.NamedInterfaces;

@Override
public NamedInterfaces detectNamedInterfaces(
        JavaPackage basePackage,
        ApplicationModuleInformation information) {

    return NamedInterfaces.builder()
        .recursive()
        .matching("api")
        .build();
}
```

That way, both module base package selection and named interface detection live in the same strategy. Verification and documentation will use the exact same discovery results when sharing the `ApplicationModules` model.

## 3. Registering the strategy for testing and documentation environments

Spring Modulith picks up the strategy through the `spring.modulith.detection-strategy` property. Its value can be one of the built-in strategies such as `direct-sub-packages`, `explicitly-annotated`, or the fully qualified class name of a custom strategy.

For example, when the custom strategy only serves verification and documentation in tests, place the class and configuration in test sources:

```text
src
├── main
│   └── java
│       └── com/acme/shop/ShopApplication.java
└── test
    ├── java
    │   └── com/acme/shop/architecture/
    │       └── BusinessModuleDetectionStrategy.java
    └── resources
        └── application.properties
```

In `src/test/resources/application.properties`:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

Spring Modulith requires the custom strategy and its registration to be present in test sources if the strategy is used for verification and documentation generation. This ensures model-building tests load the intended implementation rather than silently falling back to default detection.

If the custom strategy is also used by runtime components such as `ApplicationModuleInitializer`, actuator, or observability, the strategy must be on the runtime classpath. In that case, place the implementation and configuration in main sources, and declare `spring-modulith-core` as a compile-time dependency as required by Spring Modulith documentation. Do not place the strategy solely in test sources if runtime components also depend on it.

For projects still using the older `META-INF/spring.properties` registration mechanism, check the guide for your Spring Modulith version; that mechanism has been deprecated in current APIs. Prefer the `spring.modulith.detection-strategy` property supported by your project's version documentation.

## 4. Creating a single shared `ApplicationModules` instance

Once the strategy is registered, build the model once from the application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules.of(ShopApplication.class)` reads the root package and related Modulith customizations to build the in-memory model. The detected set of modules depends on the package arrangement and the active detection strategy.

Use that same `modules` instance for both verification and documentation. Avoid creating two separate instances in two different test classes with different configurations or classpaths and assuming they match.

## 5. Verification and `Documenter` sharing the same model

A test class can verify the structure and generate documentation from the same instance:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureDocumentationTests {

    private final ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesApplicationModuleStructure() {
        modules.verify();
    }

    @Test
    void writesModuleDocumentation() {
        new Documenter(modules)
            .writeDocumentation();
    }
}
```

`modules.verify()` checks architectural constraints such as dependency cycles, access to internal packages, and dependencies restricted by `allowedDependencies`. `new Documenter(modules)` receives the exact constructed model, and `writeDocumentation()` generates documentation for the entire module arrangement.

Generated documentation includes:

- An overview component diagram of all modules.
- Individual component diagrams for each module along with its related dependent modules.
- An Application Module Canvas for each module, describing the base package, exposed Spring beans, aggregate roots, published/listened events, and configuration properties with matching metadata.
- An aggregated AsciiDoc document when invoking the aggregating document generation method.

By default, output is written to the `spring-modulith-docs` directory under the build directory. Treat the generated documentation as an artifact of the `ApplicationModules` model itself, not as an independent package scan.

## 6. Why pass `ApplicationModules` directly to `Documenter`?

Spring Modulith provides two ways to instantiate `Documenter`:

```java
new Documenter(ShopApplication.class);
```

or:

```java
new Documenter(modules);
```

The constructor taking the application class is convenient because `Documenter` builds an `ApplicationModules` instance for that class internally. However, when you need to guarantee that documentation uses the exact model that was just verified, passing the `modules` instance directly is the clearer choice.

This is especially important when verification includes customizations such as:

- A custom `ApplicationModuleDetectionStrategy`.
- A predicate excluding specific classes or packages.
- Root package or additional packages configuration.
- Module metadata and rules applied within a specific test context.

If you create `Documenter` from the application class elsewhere, you must ensure it is initialized with the same configuration, strategy, classpath, and customizations. Sharing a single instance eliminates reliance on that assumption.

## 7. Checking the model before generating documentation

In addition to `verify()`, check the list of modules and base packages that the strategy actually returns. For example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionConsistencyTests {

    private final ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void detectsExpectedBusinessModules() {
        Set<String> identifiers = modules.stream()
            .map(module -> module.getIdentifier().toString())
            .collect(Collectors.toSet());

        assertThat(identifiers)
            .containsExactlyInAnyOrder("orders", "inventory", "customers", "shared");
    }

    @Test
    void verifiesTheSameModelUsedForDocumentation() {
        modules.verify();
    }
}
```

The first test guards the list of modules the custom strategy is expected to produce. The second test verifies that exact model. Documentation tests should also use the `modules` field in the same fixture or identical initialization to preserve a single source of truth.

If the strategy defines custom named interface rules, verify the named interfaces of key modules as well. A module appearing with the right name but exposing the wrong package can still yield documentation that misrepresents the contracts consumers are permitted to use.

## 8. Synchronizing when documentation runs in a separate task

Not every project generates documentation in the same test class as verification. There may be a separate test task, build task, or CI pipeline step dedicated to generating diagrams. In that situation, keep the following conditions identical:

| Component | Verification | Documentation |
|---|---|---|
| Root application class/package | Same root class or package | Same root class or package |
| Detection strategy | Same class and same version | Same class and same version |
| Strategy registration | Present on the corresponding test/runtime classpath | Present on the documentation generation classpath |
| Ignore predicate | Same excluded class/package scope | Same excluded class/package scope |
| Modulith metadata | Same `@Modulithic`, additional packages, and module metadata | Same `@Modulithic`, additional packages, and module metadata |
| Dependency configuration | Same `allowedDependencies` and named interfaces | Same `allowedDependencies` and named interfaces |

If the documentation task runs in a separate JVM, configure the same properties and ensure the custom strategy is on that task's classpath. Do not pass the class name in the property while forgetting to add the artifact containing the strategy class to the task's runtime classpath.

Whenever possible, centralize model creation in a shared helper or fixture in test sources. Both verification and documentation tests call that helper so two places do not declare strategies or root packages differently.

## 9. Aligning hand-written documentation with the verified model

`Documenter` generates diagrams and Module Canvases from `ApplicationModules`, yet teams may still author architectural documentation in Markdown or AsciiDoc. Hand-written documentation should derive module lists, identifiers, base packages, APIs, and dependencies from the same verified model.

You can print model details to cross-check against documentation:

```java
modules.forEach(System.out::println);
```

When updating hand-written documentation, reconcile module names, packages, and dependency arrows against the current output. If the team decides to add a business perspective not represented in the model, state clearly that it is supplemental business context rather than presenting it as a dependency verified by Spring Modulith.

Avoid maintaining manual module lists in multiple places without cross-checks. Stale lists linger easily after modules are renamed, merged, split, or migrated to different named interfaces.

## 10. Common synchronization pitfalls

### Strategy exists only in main sources

The runtime application knows about the custom strategy, but tests lack the corresponding class or registration. Verification may fall back to the default strategy and report results that differ from runtime.

### Strategy exists only in test sources even though runtime needs it

Verification and documentation succeed, yet runtime components such as actuator or observability cannot use the strategy because the class is absent from the runtime classpath. Move the implementation to main sources and declare the required dependency if runtime genuinely uses it.

### `Documenter` builds a separate model with different configuration

Verification uses a customized `ApplicationModules`, while `Documenter(ShopApplication.class)` builds a model from a different configuration. Pass the verified `ApplicationModules` instance into `Documenter` to eliminate this divergence.

### Two strategies share the same name but have different logic

If a strategy is copied between main and test sources, the two copies can drift apart over time. Share a single implementation or guarantee the exact same artifact/version is present on both classpaths.

### Documentation is not regenerated after boundary changes

Verification tests may pass after modules are added, renamed, or have dependencies changed, while diagrams in the documentation remain stale artifacts. Wire documentation generation into the appropriate validation pipeline and update published artifacts when the model changes.

### Confusing verification with documentation quality

`verify()` checks structural and dependency rules supported by Spring Modulith. It does not confirm that business descriptions, display names, explanatory text, or hand-drawn diagrams are complete and clear. Documentation content still needs separate review after generation from a sound model.

## 11. Synchronized implementation workflow

When introducing custom detection to a project, follow this order:

1. **Finalize detection rules.** Clearly specify which packages are module base packages, which are internal, and which named interfaces are exposed.
2. **Write a single custom strategy.** Place detection logic and named interface rules (if customized) in one reusable implementation.
3. **Register the strategy.** Configure `spring.modulith.detection-strategy` and ensure both the implementation and registration exist in test sources; add to runtime sources if runtime components require it.
4. **Create a shared model.** Initialize `ApplicationModules.of(ShopApplication.class)` in a shared fixture or helper.
5. **Check the module list.** Assert module identifiers, base packages, and critical named interfaces.
6. **Verify the model.** Call `modules.verify()` on that exact instance.
7. **Generate documentation.** Pass the same `modules` to `new Documenter(modules)` and invoke `writeDocumentation()` or the needed diagram/canvas generation methods.
8. **Reconcile hand-written docs.** Update module lists and dependencies according to the verified model.
9. **Integrate into CI.** Run verification and documentation generation with identical classpaths, properties, and strategy versions; check generated artifacts whenever structure changes.

## 12. Checklist before publishing architecture diagrams

- [ ] Verification and documentation use the same root application class/package.
- [ ] The custom `ApplicationModuleDetectionStrategy` has the same implementation and version.
- [ ] Strategy registration is present in test sources and on the documentation generation classpath.
- [ ] Runtime components have the strategy on the runtime classpath if they require it.
- [ ] The same ignore predicate, additional packages, and Modulith metadata are applied.
- [ ] The list of modules and named interfaces is asserted in tests.
- [ ] `ApplicationModules.verify()` runs on the exact model used to generate documentation.
- [ ] `Documenter` receives that `ApplicationModules` instance directly.
- [ ] Diagrams and Module Canvases are regenerated after package or dependency changes.
- [ ] Hand-written documentation is reconciled against the current module list and dependencies.

## Conclusion

Verification and documentation must reflect the same module arrangement. With custom detection, register the strategy in the test environment used for both verification and documentation, build a single `ApplicationModules` instance as the single source of truth, invoke `verify()` on it, and pass that exact instance to `Documenter`. When documentation runs in a separate task, keep the root package, strategy, classpath, ignore rules, and metadata identical. Doing so ensures C4/UML diagrams, Module Canvases, and architectural documentation accurately describe the structure verified by Spring Modulith.

## References

- [Spring Modulith — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.customizing-detection)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Javadoc: ApplicationModuleDetectionStrategy](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Javadoc: ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Javadoc: Documenter](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
