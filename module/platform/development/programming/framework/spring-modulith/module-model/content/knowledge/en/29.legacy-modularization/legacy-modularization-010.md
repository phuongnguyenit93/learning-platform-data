# Defining When Migration Is Done

Migrating a legacy codebase to a modular monolith can be considered complete when module boundaries are defined and protected by verifiable rules, necessary dependencies have clear owners and explicit APIs, critical business flows still work, and the team can prevent architectural regression through daily development workflows. The finish line is not defined by the number of renamed packages or added annotations.

With Spring Modulith, a key technical milestone is having `ApplicationModules.verify()` run reliably in CI with zero unresolved architectural violations. However, a passing verification run alone is not enough to declare migration complete: the team must also confirm module ownership, integration behavior, event handling, documentation, operational responsibilities, and any remaining accepted legacy exceptions.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, the goal is to bring an existing Spring Boot application to a modular monolith structure that can be understood, verified, and evolved over the long term. Completing migration means the team has achieved the agreed level of architectural control; it does not require splitting the application into microservices or eliminating every piece of legacy code in one pass.

## 1. Defining the finish line before starting

There is no universal metric that applies to every codebase. Before migrating, write down exit criteria based on your system's risks and goals. For a Spring Modulith application, criteria typically fall into six groups:

| Category | Question to answer at completion |
|---|---|
| Module discovery | Are business modules reliably detected and assigned owners? |
| APIs and ownership | Do consumers use only contracts explicitly exposed by owning modules? |
| Dependency graph | Are direct dependencies intentional and free of cycles? |
| Behavior | Do critical use cases, transactions, and event flows remain accurate? |
| Verification and delivery | Do architecture checks run automatically on every relevant change? |
| Documentation and ownership | Can the team explain, operate, and maintain these boundaries? |

Defining the finish line avoids two traps: stopping too early with only a module model in place without protecting it; or dragging migration out indefinitely because there is always another refactor that could be cleaner.

## 2. Module discovery is stable

Migration requires a module list reflecting the business capabilities the application actually owns. Each module should have:

- A clear base package and a unique logical identifier.
- A business responsibility explainable in product terms.
- A team accountable for the module's code and changes.
- Subpackages organized into API, internal implementation, events, or a structure suited to the domain.
- A stable module detection rule that does not shift unexpectedly when adding ordinary packages.

Example after decomposing an e-commerce application:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── api
│   ├── events
│   └── internal
├── inventory
│   ├── package-info.java
│   ├── api
│   ├── events
│   └── internal
└── billing
    ├── package-info.java
    ├── api
    └── internal
```

The module list does not have to match the exact count of teams or organizational bounded contexts. What matters is that boundaries are meaningful, explainable, and not created merely to split packages for neatness.

If using `@ApplicationModule(id = "...")`, the identifier must be used consistently across `allowedDependencies`, `sharedModules`, module tests, and documentation. If using default naming conventions, the team must know which packages will be detected as modules whenever new subpackages are added.

**Acceptance condition:** the team can list every module, base package, identifier, and owner; adding an ordinary package does not accidentally create a new business module.

## 3. APIs and module ownership are clear

A module truly has boundaries only when the team knows which contracts other modules are allowed to use. For each module, define:

1. The default API in the root package or exposed named interfaces.
2. Internal packages containing implementations, repositories, entities, mappers, and helpers.
3. Which event contracts the module publishes for consumers to react to.
4. Which configuration properties or bean types genuinely need to be shared.
5. Which data types must never leak across the API, such as persistence entities or internal repositories.

For example, the `inventory` module exposes `InventoryOperations` via the `api` named interface:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

Consumers declare their dependency on that exact contract:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

Implementations and repositories stay inside `inventory.internal`. Consumers inject the exposed interface instead of importing the concrete implementation. When a module needs to announce an event that happened, event types reside in an exposed API/events package, and listeners in other modules reference that event contract.

**Acceptance condition:** every cross-module dependency has a business reason and goes through an exposed API; no consumer depends on an internal type simply because the class happens to be `public` or injectable by Spring.

## 4. The dependency graph is explainable

Once module ownership and APIs are clear, inspect the entire dependency graph. For every direct edge, the team should know:

- Which module is the source and which is the target.
- Whether the dependency comes from a type reference, Spring bean injection, event listener, or entity reference.
- Whether the dependency is permitted by `allowedDependencies`.
- Whether the dependency goes through the target module's API or touches an internal package.
- Whether the dependency forms a closed loop with other modules.

An example valid graph might look like:

```mermaid
flowchart TD
    O[orders] --> I[inventory API]
    O --> C[customers API]
    B[billing] --> O[orders events]
    B --> C[customers API]
```

The graph does not need to be so simple that every module has only one dependency. It needs clear direction, no cycles outside explicitly understood exceptions, and no `common` module depending back on every business module.

Dependencies via events are architectural dependencies too. For example, a listener module depends on the module publishing the event contract. Replacing a direct bean call with an event can reduce component coupling, but it does not erase every edge in the graph.

**Acceptance condition:** the dependency graph has no unresolved cycles; every direct dependency is explainable; no module was added to an allowlist solely to make verification pass without a genuine reason for use.

## 5. Open modules and legacy exceptions have a roadmap

`ApplicationModule.Type.OPEN` helps bring Spring Modulith into legacy codebases when other modules access multiple internal packages. However, if a module stays open indefinitely, the team will struggle to prove API boundaries have been restored.

Maintain a register for every open module:

| Field | Details to record |
|---|---|
| Module | Identifier and base package |
| Reason opened | Which legacy consumers still use internal types and why |
| Scope to close | Packages or types needing conversion to APIs, ports, or event contracts |
| Owner | Person/team responsible for migration |
| Exit condition | Concrete criteria to switch the module back to `CLOSED` |
| Review point | Checkpoint to revisit the exception |

Not every system must close every module immediately. Some legacy modules can stay open during a transition period if the team explicitly accepts the risk and assigns an owner. However, migration should not be considered finished if an open module lacks a reason, owner, or review criteria.

**Acceptance condition:** no unexplained open modules remain; every remaining exception has an owner, scope, reason, and review checkpoint. Ready modules have switched to `CLOSED` and verification confirms no consumers access internal packages.

## 6. ApplicationModules.verify() runs automatically

Spring Modulith provides `ApplicationModules.verify()` to check application module structure. Put this check in an architecture test:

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

Verification can detect dependency cycles, invalid API accesses, and dependencies outside `allowedDependencies`. If the project adds jMolecules rules or `VerificationOptions`, document clearly which rules run so the team does not confuse module checks with Hexagonal/DDD checks.

A good finish line is not just tests passing on one developer's machine. Verification must run automatically on pull requests or equivalent pipelines, with the same classpath and configuration as the main build environment. Whenever a new dependency, module, or API change is introduced, the pipeline must catch regressions before merging.

**Acceptance condition:** architecture tests run reliably in CI; verification failures fail the pipeline; no manual step needs to be remembered to run checks after module changes.

## 7. Behavior of critical modules is tested

`ApplicationModules.verify()` verifies structure; it does not prove all business behavior is correct. Before concluding migration, confirm critical flows with appropriate tests:

- Unit tests for domain logic and application services.
- Module integration tests for bean wiring and behavior within module scope.
- Integration tests for cross-module collaboration via APIs or events.
- Transaction and persistence tests for use cases with critical data boundaries.
- Event listener, retry, or publication registry tests if the application relies on asynchronous processing.

Example of a module integration test:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTests {

    @Test
    void loadsTheOrdersModule() {
        // Verify behavior within the scope of the orders module.
    }
}
```

You do not need to duplicate the entire test suite into a brand-new set of module tests. Prioritize high-risk use cases, newly decoupled dependencies, and event flows affecting business state.

**Acceptance condition:** critical use cases are protected by tests; bean wiring and module integration tests do not needlessly depend on booting the whole application; critical event flows are tested under appropriate transaction semantics.

## 8. Architecture documentation is sufficient for others to continue

Migration is not complete if only the people who did the work understand why packages are divided the way they are. Documentation should help a new developer answer:

- Which modules exist and which capabilities does each own?
- Where are each module's public APIs and named interfaces?
- Which modules are permitted to depend on which modules?
- Which events are published and which modules listen?
- Which modules remain open or carry architectural exceptions?
- How do you run module verification and regenerate documentation?

Spring Modulith `Documenter` can generate component diagrams and Module Canvases from the same `ApplicationModules` model:

```java
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(ShopApplication.class);

modules.verify();

new org.springframework.modulith.docs.Documenter(modules)
    .writeDocumentation();
```

Component diagrams show dependencies across modules; the Module Canvas lists detected base packages, Spring components, aggregate roots, published events, listeners, and configuration properties. Auto-generated documentation should accompany business descriptions and architectural decisions written by the team.

**Acceptance condition:** diagrams and canvases reflect the current model; instructions to run verification are available; exceptions and key decisions have owners; new developers can locate APIs and dependencies without tracing the entire codebase.

## 9. New development workflows preserve boundaries

A migration is truly sustainable only when the new rules are embedded into team workflows. Before declaring completion, confirm the team knows how to handle these changes:

| Change | Required control |
|---|---|
| Adding a new module or package | Module discovery and ownership are reviewed |
| Adding a cross-module dependency | APIs, `allowedDependencies`, and verification are intentionally updated |
| Adding an event or listener | Event contract, listener behavior, and dependency graph are reviewed |
| Renaming an identifier or named interface | Related references and documentation are updated |
| Transitioning a module from OPEN to CLOSED | Consumer internal accesses are removed and verification passes |
| Adding a Spring bean or configuration properties | Determine whether the bean/type belongs to the public API |

Code reviews should ask about ownership and dependency direction, not merely check whether code compiles. Architecture tests are the automated guardrail; review is where the team judges whether a new dependency makes business sense.

## 10. Migration acceptance checklist

Use the checklist below during the final review. Mark items complete only when backed by concrete evidence:

- [ ] List of application modules, base packages, identifiers, and owners is agreed upon.
- [ ] Module detection is stable and creates no unintended modules.
- [ ] API packages and named interfaces for every module are documented.
- [ ] Consumers use public APIs with no unauthorized imports of internal implementations.
- [ ] `allowedDependencies` accurately reflects accepted direct dependencies.
- [ ] Dependency graph contains no unresolved cycles.
- [ ] Every open module or legacy exception has a reason, owner, and review checkpoint.
- [ ] `ApplicationModules.verify()` passes in CI.
- [ ] Critical use cases have appropriate unit/module/integration tests.
- [ ] Critical event contracts, listeners, transactions, and retry behavior are tested.
- [ ] Component diagrams and Module Canvases are up to date.
- [ ] Development guidelines and instructions for handling architectural violations are ready.
- [ ] Owning teams know how to maintain module boundaries after migration ends.

Not every item needs a separate artifact type. But every item must have a way to verify it: tests, configuration, documentation, review records, or decisions accepted by owners.

## 11. When to stop and when to keep going?

Some tasks can continue after migration without undermining the finish line:

| Remaining work | Can finish migration? | Condition |
|---|---|---|
| Refactoring internal algorithms inside a module | Yes | Does not leak implementations or break tests |
| Minor package naming refinements | Yes | Ownership and module detection remain clear |
| Closing one more open module that has a roadmap | Potentially | Remaining exception is accepted and has an owner/review checkpoint |
| Unexplained dependency cycle | No | Must be resolved or covered by an explicit architectural decision per project policy |
| Unintended consumer access to internal packages | No | Must migrate to an API or accept as a controlled exception |
| Verification not yet running in CI | No | No guardrail exists against regressions |
| Missing tests for a newly changed high-risk business flow | No | No post-migration behavioral evidence |
| Not yet splitting the modular monolith into microservices | Yes | Splitting deployments is not a mandatory goal of module modeling |

Do not drag migration out simply because further refactoring is possible. Stop once agreed criteria are satisfied and turn remaining improvements into backlog items with clear owners, priorities, and rationales.

## 12. Common misconceptions

- **"Adding `@ApplicationModule` to every package means migration is done."** Annotations are only metadata; APIs, ownership, dependency graphs, tests, and CI prove boundaries are protected.
- **"Passing `ApplicationModules.verify()` means the entire system is correct."** It verifies configured architectural rules; it does not replace business tests, performance testing, or operational checks.
- **"100% of legacy code must be eliminated before finishing."** Legacy implementations can continue living inside a module once ownership and APIs are clear.
- **"Every module must be closed immediately."** Open modules can serve as a transitional step, provided exceptions have a reason and a closing roadmap.
- **"No direct imports means no coupling left."** Event contracts, configuration properties, shared types, and transitive dependencies still need management.
- **"Switching to events eliminates all dependencies."** Listener modules still depend on the publisher's event contract, and event edges still appear in the dependency graph.
- **"We must split into microservices to complete modularization."** A modular monolith is a valid target architecture; deployment boundaries are a separate decision.
- **"Auto-generated documentation is enough for handover."** Canvases and diagrams must be supplemented with business meaning, owners, and decisions that cannot be inferred from code.
- **"After migration, architecture checks are no longer needed."** Verification in CI and code reviews are what keep the finish line from slipping backward.

## Conclusion

Legacy migration to Spring Modulith ends when module discovery and ownership are stable, APIs are intentionally exposed, the dependency graph is explainable with zero unresolved violations, critical business flows are tested, verification runs automatically in CI, and documentation suffices for the team to continue maintaining the architecture. Remaining legacy exceptions must have reasons, owners, and review criteria. `ApplicationModules.verify()` is an essential technical guardrail, yet the finish line also requires behavioral evidence, development workflows, and handover readiness. Once agreed criteria are met, conclude the migration and manage remaining improvements as normal architectural backlog.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Application Module Integration Tests](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
