# Never Disable Verification Just to Make the Build Green

## Why Keep the Architecture Verification Step

In a Spring Boot application organized as a modular monolith, business modules have clear boundaries and communicate through exposed APIs. Spring Modulith helps model those boundaries while checking dependency relationships between packages. The architecture verification command is therefore a guardrail protecting the application's design.

When ApplicationModules.verify() detects a violation, failing the build is the intended behavior. That result signals that the current source code has crossed a module boundary, created a dependency cycle, or used an unexposed internal part. Removing the verification call, marking the test as skipped, or catching and ignoring the error can turn the build green again, but it also eliminates the signal showing that the architecture is drifting from the chosen rules.

A passing build is only meaningful when the required checks actually run and succeed. If the architecture test does not run, a green status does not prove that modules remain independent and safe to change.

## What Does Verification Check?

A structure test typically builds the model from the Spring Boot application class and calls verify():

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModularStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

Application.class should be the application class in the root package so Spring Modulith can discover the application's modules. This test does not need to start the full Spring Application Context; it checks the module structure inferred from the source code.

Depending on the application's structure and metadata, the verification step can detect issues such as:

- Two modules have a circular dependency, making boundaries and change ordering between them hard to control.
- A module accesses a type located in an internal package of another module.
- A module depends on a module or named interface that has not been declared in its list of allowed dependencies.

This is a static architecture check. It does not replace unit tests, integration tests, or runtime behavior checks. An application still needs those tests to confirm business logic, Spring configuration, transactions, and event handling work properly.

## Handling Violations by Root Cause

Before changing configuration, read the full violation message and identify the source module, target module, and the package or type being accessed. Choose a fix based on the business meaning of the dependency relationship.

### 1. The Dependency Is Valid and Needs to Be Declared

For example, the orders module needs to call the public API of the catalog module. If this is an intentional business relationship, declare it in package-info.java of the orders module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.orders;
~~~

This declaration expresses the allowed dependency direction from orders to catalog. The list should contain only the modules that orders truly needs. Do not add modules in bulk just to make the error message disappear, because doing so renders dependency rules ineffective.

### 2. A Module Is Accessing an Internal Package

A module may be allowed to depend on catalog yet still not be permitted to arbitrarily access every package inside that module. By default, Spring Modulith distinguishes a module's public API from its internal packages. If a sub-package needs to become an intentional part of the API, expose it as a named interface.

For example, the package com.acme.catalog.api can be marked as follows:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.catalog.api;
~~~

The orders module can restrict its dependency to this named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::api"
)
package com.acme.orders;
~~~

A named interface creates a clearly exposed entry point. Implementation packages such as com.acme.catalog.internal can remain hidden so their owning module can change them freely.

### 3. The Violation Comes from a Circular Dependency

Suppose orders calls shipping, while shipping also calls orders directly. Allowing both directions only hides the symptom and tightly couples the two modules.

Consider one of the following design directions:

- Move the business rule to the module that truly owns it, leaving only a single dependency direction.
- Define an abstraction on the consuming side and let the other module provide the appropriate implementation.
- Use domain events when a module needs to announce that an event occurred without directly calling the module reacting to the event.
- Extract a shared concept into a module with clear responsibilities and API, if it truly has an independent lifecycle.

After making changes, re-run verification to confirm the cycle has been eliminated from the dependency graph.

### 4. Module Boundaries Do Not Yet Reflect Business Reality

If several packages constantly need to access each other to complete a business capability, they may belong to the same module or the current boundaries may not be sensible. Inspect the root packages, placement of orchestration classes, and data/business ownership. Only change boundaries when the new model accurately reflects the system's responsibilities; do not move packages arbitrarily to dodge a verification error.

## Practices That Make Builds Green While Losing Protection

The following practices prevent architecture errors from failing the pipeline:

~~~java
@Test
@Disabled("Temporarily skipped to make build pass")
void verifiesModularStructure() {
    ApplicationModules.of(Application.class).verify();
}
~~~

Similar variants are equally problematic:

- Removing the verify() call while keeping a test whose name suggests architecture is being checked.
- Catching the exception from verify() and not rethrowing it, causing the test to always pass.
- Placing the test in a group excluded from the CI pipeline or enabling options to skip all tests during build.
- Adding conditions so the test skips itself on CI, integration environments, or release branches.
- Broadly loosening dependency rules without confirming whether the relationship makes business sense.

These changes reduce pipeline trustworthiness. Someone reading the logs may see a passing build without knowing the architectural guardrail has been disabled.

## When Is Changing the Rules Permitted?

Verification rules can change when the architecture itself truly changes. For example, a new module is created, an API is exposed to other modules, or a valid dependency relationship is added. In those cases, update the metadata on the exact module owning the rule and keep the declaration scope narrow.

If a module is intentionally designed to be open for other modules to access, you can model that property with the appropriate Spring Modulith module type, such as @ApplicationModule(type = ApplicationModule.Type.OPEN) on its root package. This is a decision about the architectural contract: the module accepts a broader access scope. Only use it when that is the design intent and the development team understands the consequences; do not use it as a shortcut for a single violation.

For legacy systems with many violations, handle them in small batches: record violations, assign owners, fix a group sharing the same root cause, and re-run verification. If remaining work needs tracking, manage it as technical work items with an owner and clear completion criteria. Do not turn skipping tests into the project's default state.

## Keeping Verification in the Development Workflow

Place the test calling ApplicationModules.verify() in the regular test source set so the project's default test command executes it. The CI pipeline needs to run the same test group before allowing changes to be merged. When a change causes the test to fail, verification logs must be treated as design feedback to be addressed.

A practical workflow can follow this order:

1. Run the architecture test alongside regular tests after changing packages or dependencies.
2. Read the message to identify the source module, target module, and offending type/package.
3. Determine whether it is a design flaw, an unexposed API, missing metadata, or a module boundary needing review.
4. Fix the source code or declare the architectural rule accurately with the smallest possible scope.
5. Re-run tests and confirm verify() is actually executed in CI.

If you need to temporarily hold a blocked change, record the reason, owner, and resolution timeline; at the same time keep the verification status honest so the team knows the risk exists. Do not report that the architecture is compliant when the test is disabled.

## Hands-on Scenario

A development team adds an ordering feature. The orders module directly calls com.acme.catalog.internal.ProductRepository to fetch product information. The ModularityTests test fails because orders is using catalog's internal package.

Work through the following questions:

1. Does orders truly need to access catalog's repository, or does it only need a product lookup API?
2. Which type or operation should the catalog module expose to satisfy that need?
3. Does the package containing the public API need to be marked with @NamedInterface?
4. Which dependency does the orders module need to declare in @ApplicationModule?
5. After fixing it, does the architecture test continue to run in the default CI command?

A usually suitable solution is for catalog to provide a product lookup API, expose that API in the root package or a named interface, and then allow orders to depend specifically on the exposed API. The verify() test continues running to prevent future changes from reaching back into internal implementation details.

## Completion Criteria

A change addressing a verification error is considered complete when the new dependency relationship reflects the business design, the public API is clearly defined, internal packages remain protected, and the architecture test still executes in the pipeline. A green build is then evidence that the source code meets the agreed rules, rather than the result of bypassing those very rules.
