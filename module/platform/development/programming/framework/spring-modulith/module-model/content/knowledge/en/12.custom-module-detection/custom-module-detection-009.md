# Evaluating the Maintenance Cost of Custom Detection

In Spring Modulith, the module detection strategy determines which packages are treated as the boundaries of an application module. A custom strategy can align the module model with an existing package structure, but it also introduces an additional architectural rule that the team must understand, test, and maintain across code changes.

Therefore, the key question is not merely *whether custom detection can be written*, but *whether its benefits outweigh its costs over the application's lifecycle*. This lesson provides a grounded way to evaluate that trade-off, compare options, and limit costs once you choose a custom strategy.

## Objectives

After this lesson, you will be able to:

- Identify the types of costs incurred when implementing a custom `ApplicationModuleDetectionStrategy`.
- Compare default detection, annotation-based detection, and custom detection.
- Recognize when custom detection delivers sufficient value.
- Design tests to detect package structure changes that skew discovery results early.
- Plan how to reduce maintenance costs when packages, modules, or Spring Modulith versions change.

## Where does custom detection fit in the module model?

`ApplicationModules` analyzes the application's packages to build a model of application modules. By default, Spring Modulith treats direct subpackages of the package containing the Spring Boot application class as modules. For example, with root package `com.acme`, `com.acme.orders` and `com.acme.inventory` may be detected as two modules.

When you want to mark modules explicitly, you can use `@ApplicationModule` and the `explicitly-annotated` strategy:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

If neither approach captures your package structure, Spring Modulith provides the `ApplicationModuleDetectionStrategy` SPI. The core contract for selecting modules takes the root package as a `JavaPackage` and returns a `Stream<JavaPackage>` of root packages to treat as modules:

```java
Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage);
```

In newer versions, the SPI also provides a separate extension point to customize `NamedInterfaces` detection. Use that extension only when the team genuinely needs to alter how public module APIs are identified; selecting root packages and selecting named interfaces are two distinct architectural decisions.

In current Spring Modulith versions, you can configure the strategy class name with a property:

```properties
spring.modulith.detection-strategy=com.acme.architecture.BoundedContextDetectionStrategy
```

Check the documentation for your exact version before implementing. The registration mechanism has evolved across versions; for example, Spring Modulith 1.1 documentation describes registering the strategy via `META-INF/spring.factories`, whereas current documentation describes the `spring.modulith.detection-strategy` property.

The detection step discussed in this lesson determines which packages become module roots. Afterward, Spring Modulith uses the module model to verify dependency relationships, named interfaces, and related architectural rules. Consequently, a faulty detection strategy can skew every architectural check that follows.

## Costs to factor in

Do not judge custom detection solely by how many lines of Java you need to write. The real cost shows up every time the team changes the application structure or upgrades tooling.

### Implementation and complexity cost

A strategy must express a stable rule for finding modules. The more conditions a rule depends on, the higher the cost of reading, understanding, and modifying it. For instance, a strategy selecting modules under a fixed intermediate package is usually easier to understand than one combining package names, internal annotations, environment configuration, and per-team exceptions.

Ask yourself:

- Can the rule be described in one or two sentences?
- Can a new team member predict which packages will become modules?
- Does the result depend on scan order, runtime environment, or external state?
- When adding a module, does the team only follow a single convention or must they edit multiple conditional branches?

If you cannot explain the rule concisely, that is a sign the strategy embeds too much knowledge about the application's structure.

### Testing cost

A strategy can compile cleanly yet still miss modules, pick up extra modules, or mistakenly treat a technical package as a business module. Thus, the team must test both discovery results and the dependency rules built on top of them.

Cases to test include:

- Every intended module is detected.
- Packages for configuration, adapters, or shared utilities do not accidentally become modules.
- Subpackages deeper than one level are handled strictly according to convention.
- Adding, renaming, or moving packages does not silently alter the set of modules.
- The strategy behaves predictably when no modules are found or when packages collide on a rule.

The baseline architecture check remains helpful:

```java
class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`verify()` checks architectural rules on the constructed module model. However, calling `verify()` alone does not prove that the detected set of modules matches business intent. Add explicit assertions for the expected module list, or inspect generated model documentation in CI. That prevents a newly added package from silently shifting module boundaries unnoticed.

### Package restructuring cost

Packages are part of the discovery contract. When the team renames packages, moves a module to another namespace, or splits a bounded context, the strategy may need updating at the same time. A name-based rule like `*.domain.*` could accidentally pick up a future subpackage; a static allowlist requires updates whenever a new module is added.

Document the assumptions the strategy relies on, such as:

- Modules always reside under `com.acme.contexts`.
- Each bounded context has exactly one root package.
- The `shared` package is not treated as a business module.
- Package names are technical identifiers, not module display names.

Treat these assumptions as an architectural contract. When changing package structure, update the strategy, tests, and documentation in the same change.

### Upgrade and compatibility cost

A custom strategy depends on Spring Modulith's SPI. When upgrading Spring Modulith, the team needs to check for API changes, strategy configuration changes, and discovery behavior changes. If the strategy uses only public APIs and has tests covering the expected module set, upgrades are usually easier to assess.

Avoid relying on internal classes or undocumented package-scanning behavior. If a new version changes the registration mechanism, update configuration per that version's documentation and rerun discovery tests in CI.

### Operational and knowledge-transfer cost

Developers need to know where the strategy is enabled, which packages it selects, and why. If the configuration lives in an easily overlooked file, new team members may mistakenly assume Spring Modulith's default convention is in effect.

Place configuration in an easy-to-find location, name the class after its architectural purpose, and include an example of valid packages in architecture documentation. When a strategy accumulates many exceptions, ask whether those exceptions are masking a package structure that ought to be simplified.

## Comparing the options

| Option | Maintenance cost | When appropriate | Watch-outs |
|---|---|---|---|
| Default detection (`direct-subpackages`) | Low | Modules are direct subpackages of the application package | Must keep package layout consistent |
| Explicit detection (`explicitly-annotated`) | Low to medium | Want to clearly mark module packages with annotations | Must maintain annotations on every module |
| Custom `ApplicationModuleDetectionStrategy` | Medium to high | Have a stable package convention that the two options above cannot express | Must own the logic, tests, documentation, and version compatibility |

Cost also depends on the number of rules and the rate of structural change in the application. A very short, pure, stable custom strategy may be cheaper than forcing a large codebase to relocate packages. Conversely, a strategy full of exceptions may cost more than standardizing packages once.

## How to estimate total cost

When making the decision, estimate costs over a sufficiently long horizon, such as one year or a major release cycle. You can use the following qualitative model:

\[
C_{total} = C_{implementation} + C_{tests} + C_{documentation} + C_{change} + C_{upgrade} + C_{debugging}
\]

Where:

- `C_implementation`: time spent designing, writing, and reviewing the strategy.
- `C_tests`: time spent creating and updating discovery tests.
- `C_documentation`: time spent explaining the rule to the team.
- `C_change`: time spent updating the strategy when packages or modules change.
- `C_upgrade`: time spent verifying compatibility when upgrading Spring Modulith.
- `C_debugging`: time spent diagnosing why a module was missed or misdetected.

Compare this total against the cost of alternatives, such as standardizing packages or adding `@ApplicationModule`. Also factor in the initial migration cost and risks of each option. You do not need exact numbers; the goal is to surface cost items that are often overlooked.

A short evaluation matrix can help the team align on a decision:

| Criterion | Evaluation question | Positive indicator |
|---|---|---|
| Value | What concrete obstacle does custom detection solve? | A clear structural issue that default detection cannot handle |
| Stability | Does the package convention change frequently? | Convention rarely changes and is agreed upon by the team |
| Simplicity | Is the logic easy to read and predict? | A short rule free of environment dependencies |
| Testability | Can the expected set of modules be asserted? | Automated checks exist for missing and extra modules |
| Ownership | Does someone understand and own the rule? | Clear owner and documentation exist |
| Compatibility | Can it be verified after every upgrade? | Uses public APIs and has tests running in CI |

## Example: modules placed under a bounded-context package

Suppose an application has this structure:

```text
com.acme
└── contexts
    ├── orders
    │   ├── api
    │   └── internal
    ├── inventory
    │   ├── api
    │   └── internal
    └── billing
        ├── api
        └── internal
```

The application package is `com.acme`. Default detection looks at its direct subpackages, so it would treat `contexts` as a single module. Yet the team's architectural intent is three modules: `orders`, `inventory`, and `billing`.

Before writing a custom strategy, evaluate in order:

1. **Can we standardize packages?** If moving the three modules to `com.acme.orders`, `com.acme.inventory`, and `com.acme.billing` causes minimal disruption, default detection is usually the easiest option to maintain.
2. **Can we use annotations?** If the team wants to preserve the `contexts` layout, consider annotating the module root packages directly with `@ApplicationModule` and using `explicitly-annotated`.
3. **Is there a stable shared rule?** If bounded contexts are added frequently but always sit directly beneath `com.acme.contexts`, a custom strategy can select the subpackages of that namespace. The rule must exclude technical packages and have tests for both new modules and non-module packages.

In the third option, discovery logic should do only one thing: translate the agreed package convention into a set of `JavaPackage` instances representing modules. Avoid having the strategy read business configuration, boot a Spring context, or call external services. Discovery must be deterministic so the same source code yields the same module model on developer machines and in CI.

Suppose in the future the team adds `com.acme.contexts.reporting`. If it is a new bounded context, tests should confirm it is detected. If the team adds `com.acme.contexts.shared-kernel` just to group shared code, tests should confirm that package is not mistakenly picked up as a module if the architecture did not intend it. Both scenarios highlight the value of testing the expected module set.

If the real requirement is contributing modules from multiple independent root packages, consider `ApplicationModuleSourceFactory` (supported since Spring Modulith 1.3) instead of forcing a single strategy to know about every namespace. Choosing the extension point that matches the problem reduces the number of rules you have to maintain.

## Ways to limit costs after choosing custom detection

**Keep the strategy pure and deterministic.** Rely solely on the input `JavaPackage` and the published package convention. Avoid environment state, execution timing, network calls, or mutable external data.

**Prefer general rules and minimize exceptions.** A rule like "direct subpackages of `contexts` are modules" is easier to communicate than a list of per-module special cases. If too many exceptions are needed, revisit the package layout or module boundaries.

**Test both positive and negative cases.** Verify that intended modules are detected, non-module packages are excluded, and new packages conform to the convention. Checking only that `verify()` throws no errors is insufficient to confirm the module set is right.

**Include configuration in the same test pipeline.** Tests must run with the exact strategy configuration used by the project. If production uses Spring Modulith runtime components based on the module model, verify the required dependencies and runtime configuration per your version's documentation.

**Document the architectural contract.** Documentation should record the root package, module selection rule, excluded packages, valid examples, and how to run tests. Update documentation in the same commit that changes the strategy or package structure.

**Re-evaluate periodically.** Once the package layout has been standardized or Spring Modulith offers a better built-in option, consider removing the custom strategy. Custom code only holds value as long as it solves a real need.

## Decision-making workflow

You can follow this process during architectural reviews:

1. Describe precisely which modules must be detected and why the current structure does not fit.
2. Try expressing the same outcome using default detection or `explicitly-annotated`.
3. If custom detection is still required, state the discovery rule in one sentence and list packages that must be included or excluded.
4. Estimate implementation, testing, documentation, change, and upgrade costs.
5. Write tests for the expected module set before rolling out the strategy widely.
6. Specify the owner and the conditions for revisiting the decision.

## Self-assessment exercise

A team has 18 bounded contexts under `com.example.business`. Modules are created and split relatively often. Inside this namespace are also `shared`, `configuration`, and `support`, which are technical packages not meant to be business modules. The team proposes a custom strategy that selects all direct subpackages and then excludes those three technical package names.

Answer the following:

1. Is this rule easy to maintain when a new bounded context is added?
2. What happens if a team creates a new technical package and forgets to update the exclusion list?
3. What tests would you write to catch extra modules and missing modules?
4. In this scenario, what benefits does explicit annotation provide and what extra work does it introduce?
5. Under what conditions should the team standardize packages or change the discovery strategy?

A solid answer should point out both benefits and costs. Having 18 bounded contexts with frequent module additions makes an automatic rule appealing. However, the exclusion list is part of the architectural contract: without tests covering new technical packages, the strategy can silently turn that package into a module. The team must weigh that risk against the effort of maintaining annotations on every bounded context.

## Conclusion

Custom detection is worth using when it expresses a stable package convention that default detection and annotation-based detection cannot reasonably capture. Its costs include discovery logic, module-set tests, documentation, handling package changes, and compatibility during Spring Modulith upgrades. Keeping the strategy small, deterministic, and tested for both included and excluded cases helps the team keep those costs under control.

## References

- [Spring Modulith Reference — Fundamentals, Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith API — `ApplicationModuleSourceFactory`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
