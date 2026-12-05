# Do Not Use Exclusion Instead of Fixing Boundaries

Spring Modulith allows excluding certain classes or packages from module model verification. This feature is useful when the scan scope contains technical code that genuinely lies outside the architectural scope to verify. However, exclusion only causes matching types to be ignored in that inspection. It does not fix package ownership, does not rebuild module boundaries, and does not turn an invalid dependency into a valid one.

If a package belongs to the application but sits in the wrong module, or if one module directly accesses the internals of another module, adding an exclusion can make reports show fewer errors while the design problem remains intact. This lesson helps you distinguish cases that should be omitted from inspection from cases where the module structure needs to be fixed.

## Objectives

After this lesson, you can:

- Explain which part of verification is affected by package exclusion in `ApplicationModules`.
- Write predicates to exclude classes or packages using `JavaClass.Predicates.resideInAPackage(…)`.
- Understand the difference between a pattern matching a single package and a pattern matching an entire subpackage tree.
- Recognize signs that an exclusion is hiding a broken boundary.
- Choose the appropriate fix by moving packages, establishing module ownership, exposing a named interface, or adjusting dependencies.
- Limit exclusion scope and add tests to prevent unintended expansion.

## What Does Exclusion in Spring Modulith Do?

`ApplicationModules` builds a module model from the types in the codebase. This model is used to verify module structure, dependency relationships, and related architectural rules. When you need to skip certain types or packages during inspection, you can pass a `DescribedPredicate` to an overload of `ApplicationModules.of(…)`:

```java
ApplicationModules modules = ApplicationModules.of(
    Application.class,
    JavaClass.Predicates.resideInAPackage("com.example.db")
);

modules.verify();
```

The second parameter is a predicate describing the `JavaClass` instances to ignore. The parameter name in the API is `ignored`, so whichever classes match the predicate are excluded from the inspection model.

Keep in mind that exclusion is scoped to the analysis model of `ApplicationModules`. It does not move classes in source code, change a class's package, alter how Spring component scanning finds beans, change runtime APIs, or alter how modules call each other. If an excluded class is still used by the application at runtime, that usage relationship still exists in the program.

Consequently, exclusion can reduce the number of types and dependencies that Spring Modulith examines. It cannot prove that the skipped code complies with the architecture. A passing check after excluding a package only proves that the remaining part of the model passes the rules being applied.

## Writing a Package Pattern with the Right Scope

Spring Modulith uses ArchUnit's package matcher for patterns in `resideInAPackage(…)`. Several common patterns:

| Pattern | Matching scope | Example |
|---|---|---|
| `com.example.db` | Only the `com.example.db` package | `com.example.db.DatabaseConfig` |
| `com.example.db..` | The `com.example.db` package and all subpackages | `com.example.db.DatabaseConfig`, `com.example.db.internal.ConnectionFactory` |
| `..example..` | Packages with an `example` segment at any position in the package name | `a.example`, `a.example.b`, `a.b.example.c.d` |

The pattern `com.example.db` does not automatically include `com.example.db.internal`. If the intent is to exclude the entire package tree, you must use `com.example.db..`. Conversely, a broad pattern like `..db..` can exclude `db` packages across multiple unrelated branches. Choose the narrowest pattern that meets the goal and check neighboring packages with similar names.

For example, if only auto-generated code in `com.acme.generated` falls outside module verification scope, you can configure:

```java
ApplicationModules modules = ApplicationModules.of(
    Application.class,
    JavaClass.Predicates.resideInAPackage("com.acme.generated..")
);

modules.verify();
```

In this example, both `com.acme.generated` and its subpackages are skipped. Packages such as `com.acme.orders` or `com.acme.generatedSupport` do not match the pattern above.

## Why Can't Exclusion Fix a Boundary?

Boundaries describe which code belongs to a module, which APIs a module exposes, and which dependencies other modules are allowed to create. Exclusion only adjusts the set of types included in one analysis run. These two concepts serve different purposes.

Suppose the application has the structure:

```text
com.acme
├── orders
│   ├── api
│   │   └── OrderLookup.java
│   └── internal
│       └── OrderRepositoryAdapter.java
└── shipping
    └── ShippingService.java
```

`ShippingService` needs order information, yet directly calls `OrderRepositoryAdapter`, an internal type of the `orders` module. Spring Modulith detects the dependency entering internal code and reports a violation.

If `com.acme.orders.internal..` is excluded from inspection, part of the types involved in the violation may disappear from the model. Yet `ShippingService` still calls `OrderRepositoryAdapter`; the package stays in the old structure; and the `orders` module still has not exposed the contract `shipping` needs. In subsequent checks, the team may no longer see the full dependency that needs fixing.

A proper boundary should be designed around business needs. For example, the `orders` module can expose `OrderLookup` in an `api` named interface, implement it inside the module, and have `shipping` depend on that contract. The dependency then goes through the public API instead of reaching into an internal adapter.

## When Should You Fix Structure Instead of Adding an Exclusion?

Fix the boundary when the flagged package is part of the application and carries a clear architectural responsibility.

**A business package resides in the wrong module.** If an order-processing class sits in `com.acme.shared` merely because multiple modules use it, determine which module truly owns that behavior. Move the behavior to the owning module and expose the necessary API. If it is a shared capability with an independent lifecycle, consider a shared module with a well-defined named interface.

**A module accesses another module's implementation.** If a module calls classes in `internal`, `persistence`, `adapter`, or a similar package of another module, expose an appropriate named interface or redesign the call through a business API. Excluding the implementation package only hides traces of the dependency.

**A `common`, `util`, or `shared` package holds too many responsibilities.** A generic package name does not by itself establish a meaningful boundary. Separate types by responsibility and ownership. A pure utility may belong in a shared module; business logic must live in the module that owns it.

**The root package or module detection strategy is wrong.** If Spring Modulith treats a technical grouping package as a module, review the application class's package, package layout, `@Modulithic`, `additionalPackages`, or the detection strategy. Excluding types is not the way to fix an incorrect discovery rule.

**Dependency rules do not express intent accurately.** If a valid dependency is rejected, review named interfaces, allowed dependencies, and how modules are modeled. Do not exclude the API provider's package just to make the test pass.

## When Is Exclusion a Reasonable Choice?

Exclusion is appropriate when there is clear evidence that a group of types does not belong to the architectural scope `ApplicationModules` is responsible for verifying, and skipping them does not drop checks on business dependencies that must be governed.

Some cases worth considering:

- Code auto-generated from external schemas or tools, placed under a dedicated package, and not representing a business module.
- A legacy library or integration block sitting inside the root package due to historical constraints, while the team has clearly defined the architectural transition scope.
- A technical set of types serving only test infrastructure or internal tooling and not subject to the application module model.

Even in those cases, verify whether the excluded types serve as an API used by other modules. If an auto-generated type becomes a communication contract between modules, excluding it can mask compatibility changes or unwanted dependencies. In that case, establish a dedicated way to check the contract rather than skipping the entire package.

If exclusion is only used during a transition period, document the rationale, owner, package scope, and criteria for removing the exclusion. A temporary exclusion with no deadline or completion criteria easily becomes a permanent blind spot.

## Test Example with Intentional Exclusion

Suppose `com.acme.generated` contains classes auto-generated from an external schema. The team decides to exclude that exact package from the module model while ensuring business modules continue to be verified as normal.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    private final ApplicationModules modules = ApplicationModules.of(
        Application.class,
        JavaClass.Predicates.resideInAPackage("com.acme.generated..")
    );

    @Test
    void verifiesModuleStructure() {
        modules.verify();
    }

    @Test
    void excludesOnlyGeneratedTypesFromTheModuleModel() {
        assertFalse(modules.contains(GeneratedSchema.class));
        assertTrue(modules.contains(OrderService.class));
    }
}
```

`GeneratedSchema` represents a class inside the excluded package; `OrderService` represents a business class that must remain in the model. Replace them with actual types from your application. Checking both sides helps catch cases where a predicate is too broad or a configuration accidentally excludes business code.

The test above confirms the scope of the model after exclusion. It does not verify that excluded classes comply with dependency rules. If those classes still call or are called by business modules, the team needs another appropriate check for those contracts or dependencies.

## Process for Handling a Violation Before Deciding on Exclusion

When `ApplicationModules.verify()` reports an unexpected dependency or type, follow this sequence:

1. **Identify the specific type and package.** Inspect its source location, business responsibility, and the modules using that type.
2. **Determine whether the package belongs to the application.** If it belongs to a business capability, it needs an owning module and clear exposure rules.
3. **Classify the root cause.** The package may sit in the wrong module, a caller may be accessing an implementation, the root package may be wrong, or the type truly lies outside the architectural scope.
4. **Choose a boundary fix.** Move the type, split a module, expose a named interface, declare an allowed dependency, or adjust discovery when the current model is inaccurate.
5. **Use exclusion only when justified by inspection scope.** Write a narrow predicate, document its impact, and verify critical types remain in the model.
6. **Bring the decision to review.** Reviewers need to know which package is ignored, why it is outside verification scope, and how the team controls related dependencies.

This process ensures every violation leads to an explainable architectural decision. If, after review, the team cannot answer why a package lies outside inspection scope, an exclusion should not be added yet.

## Common Mistakes

| Practice | Risk | Solution |
|---|---|---|
| Excluding all of `com.acme..` to make the test pass quickly | Nearly the entire application model may be skipped | Narrow the predicate to the package genuinely out of scope |
| Using `com.acme.db` while thinking `db.internal` is also excluded | Subpackages can still appear in inspection | Use `com.acme.db..` if you genuinely want to include subpackages |
| Excluding `shared` because multiple modules depend on it | Hides ownership and shared-dependency problems | Establish an owning module or create a shared module with a clear API |
| Excluding a module's `internal` package to silence an implementation-access error | Loses signals about dependencies reaching into module internals | Route dependencies through a named interface or public API |
| Adding an exclusion without recording rationale and removal criteria | The skipped area persists indefinitely | Record the owner, scope, and exit criteria |
| Running only `verify()` after adding an exclusion | Unclear whether the predicate accidentally excluded business types | Check both excluded types and types that must remain in the model |

## Review Checklist

Before accepting an exclusion, confirm:

- [ ] You can clearly state why the package or class lies outside the inspection scope.
- [ ] The predicate matches only the intended package to skip.
- [ ] Pattern semantics have been checked against subpackages and similarly named packages.
- [ ] Critical business dependencies are still verified.
- [ ] Expected business types still exist in `ApplicationModules`.
- [ ] If the exclusion is temporary, the owner and removal criteria are recorded.
- [ ] The decision is documented in the review or architecture documentation.

## Self-Assessment Exercise

An application has two modules `orders` and `shipping`. `ShippingService` directly calls `orders.internal.OrderRepositoryAdapter`. Architectural verification reports an error. The team proposes excluding all of `com.acme.orders.internal..` from `ApplicationModules` so the pipeline turns green again.

Answer the following:

1. What does exclusion change in the inspection model, and what remains unchanged in source code?
2. Why could this approach cause the team to lose signals about an invalid dependency?
3. Which contract should `orders` expose for `shipping` to retrieve order information?
4. If the `com.acme.generated` package truly lies outside verification scope, which pattern is appropriate to exclude both the package and its subpackages?
5. Which assertions would you write to ensure the exclusion does not accidentally omit business classes?

An appropriate resolution is to keep `OrderRepositoryAdapter` inside `orders`, expose a business abstraction such as `OrderLookup` via a named interface, and have `ShippingService` depend on that abstraction. If `com.acme.generated` is code outside inspection scope, you can use `resideInAPackage("com.acme.generated..")` and assert that a generated type is excluded while business types are retained.

## Conclusion

Exclusion is a filter for the inspection model of `ApplicationModules`. It is useful when you need to skip a set of types that genuinely lie outside the architectural scope being checked. For packages belonging to the application with business responsibilities, fix ownership, module boundaries, named interfaces, or dependency rules. An architectural test has value only when it continues to observe the relationships the team needs to govern.

## References

- [Spring Modulith Reference — Fundamentals, Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit API — `JavaClass.Predicates`](https://www.javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/JavaClass.Predicates.html)
