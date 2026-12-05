# Keeping Module Identifiers Stable When Refactoring Packages

> **Chapter:** Multiple Modules  
> **Scope:** Spring Modulith — architectural documentation, Actuator, and observing module interactions  
> **Scenario:** Changing Java package structure while preserving the logical identifier of an application module.

## 1. Why Must Module Identifiers Remain Stable?

In a modular Spring Boot application, Spring Modulith discovers **application modules** from packages and builds a dependency model among them. When left unspecified, a module's identifier is typically inferred from its package position beneath the application root. While convenient at first, this causes unintended shifts during refactoring.

Suppose a team renames package `com.acme.store.orders` to `com.acme.store.sales` to describe the business domain more accurately. If the module uses a package-derived default name, its identifier may change from `orders` to `sales` even though its business responsibility has not changed. The impact can ripple through every place referencing that identifier:

- `allowedDependencies` declarations in other modules.
- Generated dependency diagrams and module documentation.
- Module key names and `dependencies.target` references in Spring Boot Actuator.
- `module.identifier` tags in traces/metrics and module-scoped metric names.
- Tests or internal tools using module names to identify architectural boundaries.

**Solution:** define an explicit `id` for the module and treat it as a long-lived logical identifier. When only reorganizing source code layout, keep `id` unchanged and move the module metadata to the new package.

This lesson uses Spring Modulith's `@ApplicationModule(id = "...")` capability, available in versions supporting custom module identifiers (such as 1.3.x and later). Use a compatible Spring Boot/Spring Modulith dependency set and keep artifact versions aligned. Examples focus on the module model and do not require microservices.

### Distinguishing Four Concepts

| Concept | Before refactoring | After refactoring | Policy |
|---|---|---|---|
| **Module identifier (ID)** | `orders` | `orders` | Keep unchanged if business responsibility stays the same |
| Java base package | `com.acme.store.orders` | `com.acme.store.sales` | Can change when restructuring code |
| Display name | `Order Management` | `Order Management` | Can adjust wording, managed as a display label |
| Java class/API names | `OrderManagement` | `OrderManagement` or new name | Depends on compatibility with real callers |

`id` is neither `displayName` nor automatically the package name. The ID is for referencing the module; the display name serves human readers; the package determines where the module is discovered and which Java types it owns.

## 2. Example Before Refactoring

Suppose the application has root package `com.acme.store` and two modules:

~~~text
src/main/java/com/acme/store/
├── StoreApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderRepository.java
└── billing/
    ├── package-info.java
    ├── BillingService.java
    └── internal/
        └── InvoiceRepository.java
~~~

Module-level diagram:

~~~mermaid
flowchart LR
    B["Module ID: billing\nPackage: com.acme.store.billing"]
    O["Module ID: orders\nPackage: com.acme.store.orders"]
    B -->|calls API or listens to events| O
~~~

Under the default detection strategy, direct subpackages of the root can become modules. However, **never rely on folder names as permanent identifiers** if source code is refactored regularly.

Place metadata in `orders/package-info.java` before moving packages:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.store.orders;
~~~

For the `billing` module, configure `billing/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "billing",
    displayName = "Invoicing",
    allowedDependencies = "orders"
)
package com.acme.store.billing;
~~~

Meaning:

1. `id = "orders"` and `id = "billing"` are logical identifiers. When a module has an explicit ID, its package name does not have to match the ID.
2. `displayName` serves documentation or UI display; do not use it as a lookup key in automation.
3. `allowedDependencies = "orders"` references the module by logical name and permits `billing` to depend on `orders`'s public API. The declaration only restricts permitted dependencies; it does not create dependencies in source code.
4. Every ID must be unique within the discovered module set, non-empty, and must not contain `::`, since `::` separates a module from a named interface.

**Note:** the default root-package API is the surface exposed to other modules; classes inside `internal` do not become publicly accessible just because a fixed ID is set. If another module needs access to an additional internal slice, consider `@NamedInterface` and explicit access constraints.

## 3. Refactoring the Package While Preserving the ID

Requirement: move the `orders` module to `sales` while continuing to serve the same order-processing business domain. Structure after the move:

~~~text
src/main/java/com/acme/store/
├── StoreApplication.java
├── sales/
│   ├── package-info.java            # ID remains "orders"
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderRepository.java
└── billing/
    ├── package-info.java            # allowedDependencies remains "orders"
    └── BillingService.java
~~~

Contents of `sales/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.store.sales;
~~~

Metadata in `billing/package-info.java` stays unchanged:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "billing",
    displayName = "Invoicing",
    allowedDependencies = "orders"
)
package com.acme.store.billing;
~~~

Thus:

~~~text
Before: module ID = orders  ↔  base package = com.acme.store.orders
After:  module ID = orders  ↔  base package = com.acme.store.sales

Billing -> orders remains a valid logical module relationship.
~~~

Diagram after refactoring:

~~~mermaid
flowchart LR
    B["Module ID: billing\nPackage: com.acme.store.billing"]
    O["Module ID: orders\nPackage: com.acme.store.sales"]
    B -->|still references "orders"| O
~~~

**Standard Java refactoring steps are still required:** move classes, update `package` declarations, fix `import` statements in calling modules, and update component-scan configs, mappings, reflection, or serialization referencing old class names. `@ApplicationModule(id = "orders")` only stabilizes Modulith's logical identifier; it does not create aliases for old Java classes or automatically rewrite other paths/configurations.

### Safe Refactoring Sequence

1. **Capture baseline.** Export module IDs, base packages, dependency relationships, the module graph, and dashboard metrics currently in use.
2. **Assign explicit IDs before moving.** If the system currently relies on the default ID `orders`, explicitly declare `id = "orders"` and verify the model before refactoring.
3. **Move the package and metadata together.** Update `package-info.java` to `package com.acme.store.sales;`. Avoid leaving an old `package-info.java` behind where tooling could mistake it for another module.
4. **Update Java references.** Refactor symbols/imports, component scanning settings, reflection-referenced class names, and related test fixtures.
5. **Run structural verification.** The model must still recognize two modules; `orders` keeps ID `orders` with the new `basePackage`.
6. **Compare documentation and runtime signals.** The module graph should not sprout unexpected modules, Actuator keeps the `orders` key, and traces/metrics use `module.identifier = orders`.
7. **Evaluate special cases.** When genuinely splitting one module into two new business boundaries, design new IDs and a dedicated migration plan; do not use an old ID to mask architectural changes.

If moving a module into a deeper nested package such as `com.acme.store.commerce.sales`, check the module detection strategy: by default Spring Modulith typically treats direct subpackages of the root as modules, so adding a package level can change detected boundaries. You can choose `spring.modulith.detection-strategy=explicitly-annotated` with annotations on the intended module packages, or another detection strategy matching your architecture. Re-run structural tests after changing strategies.

## 4. Verification with ApplicationModules and Tests

Build the module model from the application bootstrap class:

~~~java
package com.acme.store;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
}
~~~

In test code (e.g., `src/test/java/com/acme/store/ModuleIdentityTest.java`):

~~~java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentityTest {

    @Test
    void idsRemainStableWhenOrderPackageIsMoved() {
        ApplicationModules modules = ApplicationModules.of(StoreApplication.class);

        // Checks dependency cycles, internal API access, and
        // declared allowedDependencies constraints.
        modules.verify();

        Map<String, String> modulePackages = modules.stream()
            .collect(Collectors.toMap(
                module -> module.getIdentifier().toString(),
                module -> module.getBasePackage().getName()
            ));

        assertTrue(modulePackages.keySet().containsAll(
            Set.of("orders", "billing")
        ));

        // Logical ID is unchanged, even though the module's package changed.
        assertEquals("com.acme.store.sales", modulePackages.get("orders"));
        assertEquals("com.acme.store.billing", modulePackages.get("billing"));
    }
}
~~~

This test verifies three distinct things:

- `ApplicationModules.of(...)` discovers the module model from packages/metadata.
- `modules.verify()` checks architectural violations supported by Spring Modulith: inter-module cycles, access to another module's internal classes, and declared dependency constraints.
- `module.getIdentifier()` and `module.getBasePackage()` confirm that **the ID remains `orders` while the base package is now `sales`**.

To catch regressions in multi-module systems, keep an expected list of pre-refactor IDs (a reviewed snapshot in test code) and compare against the post-refactor ID set. Adding or removing elements should only pass when done as an intentional architectural decision.

### Distinguishing ID Stability Checks from Java Compatibility Checks

The test above **does not prove** the Java API remained unchanged. A module with a stable ID can still alter public methods, data types, or event behavior. Therefore, add caller unit/integration tests, event contract tests, and configuration migration checks if those contracts fall within refactoring scope.

## 5. Module Graph Documentation After Moving Packages

Spring Modulith provides `Documenter` to generate module relationship diagrams and Module Canvases. With `spring-modulith-docs` in test scope (or `spring-modulith-starter-test` if bundled in your version), you can write a documentation test:

~~~java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void generateArchitectureDocumentation() {
        var modules = ApplicationModules.of(StoreApplication.class);
        modules.verify();

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml()
            .writeModuleCanvases();
    }
}
~~~

The output helps verify post-refactor status:

| Documentation property | Expected result |
|---|---|
| Module set | Still consists of `orders` and `billing` |
| Logical relationship | `billing → orders` still matches source dependencies |
| Package location | Module `orders` is shown under `com.acme.store.sales` |
| API / internal | Exposed and internal elements reflect the new structure |
| Display name | Can remain `Order Management` so readers recognize the domain |

When diffing PlantUML or Module Canvases across versions, distinguish **intentional technical changes** (package paths, class names) from **unintended logical identity shifts** (an `orders` node vanishing and a `sales` node appearing). Do not demand every character of generated docs remain identical: diagrams can reflect Java structural details that are legitimately allowed to evolve.

## 6. Checking Actuator: Stable ID, Changed basePackage

Spring Modulith can expose module structure via the `modulith` Actuator endpoint. In an application with `spring-modulith-starter-insight` enabled, or compatible Actuator and Modulith dependencies declared, an example development config is:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
~~~

Query:

~~~http
GET /actuator/modulith HTTP/1.1
Host: localhost:8080
~~~

Illustrative payload before refactoring (abbreviated):

~~~json
{
  "orders": {
    "displayName": "Order Management",
    "basePackage": "com.acme.store.orders",
    "dependencies": []
  },
  "billing": {
    "displayName": "Invoicing",
    "basePackage": "com.acme.store.billing",
    "dependencies": [
      {
        "target": "orders",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
~~~

Expected payload after refactoring:

~~~json
{
  "orders": {
    "displayName": "Order Management",
    "basePackage": "com.acme.store.sales",
    "dependencies": []
  },
  "billing": {
    "displayName": "Invoicing",
    "basePackage": "com.acme.store.billing",
    "dependencies": [
      {
        "target": "orders",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
~~~

`orders` remains the module key in JSON while `basePackage` changes. `billing.dependencies[].target` still points to `orders` because the logical module is unchanged. `types` in the example is illustrative; actual values reflect dependency kinds detected by Spring Modulith (such as using a bean, listening to events, or type dependencies).

**Deployment note:** Actuator does not automatically expose every endpoint over HTTP; matching dependencies, exposure config, and access controls are required. Architectural metadata can disclose system structure, so restrict this endpoint according to your environment's access control policies.

## 7. Cross-Checking Metrics, Tracing, and Context Propagation

Spring Modulith observability helps trace calls entering module APIs and published events. With Micrometer/Tracing and an appropriate exporter, spans can carry tags such as:

| Tag or metric | Meaning during refactoring |
|---|---|
| `module.identifier` | Module identifier; expected to remain `orders` |
| `module.name` | Module name for observation; check if display name changes |
| `module.invocation-type` | Distinguishes bean calls from event listeners |
| `module.method` | Reflects the method; may change if classes/methods are renamed |
| `module.events.published` | Counter of published domain events |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Per-module-ID and simple-event-type metric |

Without an explicit ID, module-scoped metric series can split into two groups—`orders` and `sales`—after moving the package. Dashboards and alerts referencing `module.identifier` or metric names can lose continuity per module. With a fixed ID, module identification stays continuous; even so, event-name metrics or `module.method` traces still change if classes, events, or methods themselves are renamed.

### Asynchronous Event Processing Case

Suppose `orders` publishes `OrderPlaced`, and `billing` handles the event on a separate executor:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant E as Event / Executor
    participant B as billing
    O->>E: publish(OrderPlaced)
    E-->>B: handle event asynchronously
    Note over O,B: Trace needs context propagation across execution flow
~~~

There are **two independent properties** to verify:

1. **Module identity:** the publishing module is still recorded as `orders`, and the receiving module remains `billing`. This depends on the module model and declared IDs.
2. **Trace continuity:** whether the listener span belongs to the same trace as the publish step. This depends on propagating trace context across thread or message boundaries; a stable ID **does not automatically ensure context propagation**.

When using `@ApplicationModuleListener`, `@Async`, or custom executors, check Spring Boot's Micrometer Context Propagation/Tracing config and the actual executor. With message brokers, check trace header propagation and extraction. Observe a sample transaction and compare `traceId`, `parentSpanId`, and `module.identifier` at every step. Avoid concluding context propagation works simply because the right module name appears on a dashboard.

### Pre- and Post-Refactor Monitoring Scenario

| Check | Before | Expected after |
|---|---|---|
| Order module API span | `module.identifier=orders` | Unchanged |
| Module-scoped event metrics | Contains `orders` | Still contains `orders` |
| Class/method tags or names | Old code locations | Allowed to change with code |
| Module graph | `billing → orders` | Logical relationship preserved |
| Base package | `com.acme.store.orders` | `com.acme.store.sales` |
| Trace across async listener | Context linked when configured | Still linked; verify separately |

## 8. Common Mistakes

| Issue | Cause | How to fix |
|---|---|---|
| After refactoring, `sales` appears instead of `orders` | Did not declare `id` or forgot to move the annotation | Declare `id = "orders"` on the new module package and verify the ID set |
| `allowedDependencies` no longer matches | Callers used the new package name instead of logical ID or referenced a vanished ID | Use the real identifier from the module model; run `modules.verify()` |
| Module gets merged into `commerce` | Moved package deeper while still using direct-subpackage detection | Configure matching discovery and verify the module model |
| Same ID used for two modules | Copied metadata when splitting packages without assigning a new ID | Every module boundary must have a unique ID; fix configuration error |
| Diagram differs from before despite right ID | Packages/classes or APIs legitimately changed | Compare logical nodes/edges separately from code details |
| Dashboard data splits | Metric uses renamed event/method/display name | Inspect actual tags; plan dashboard query migration if needed |
| Trace breaks at event listener | Missing context propagation across executor/broker | Test trace context and configure the proper propagator |
| Build passes but runtime interaction fails | Refactor renamed a class used by reflection, serialization, or scanning | Run integration tests and audit string-based config references |

Never use `displayName` to try to "keep the old name" when the ID changed. Those two metadata fields play different roles. Setting `displayName = "orders"` on a module whose ID is `sales` still does not make its module ID `orders`.

## 9. Practice Exercise and Completion Criteria

**Exercise:** An application has three modules: `catalog`, `orders`, and `billing`. The `billing` module is only allowed to call `orders`'s public API. Move package `com.acme.store.orders` to `com.acme.store.sales` without changing the `orders` module identifier.

Completion requirements:

1. Assign explicit IDs to all potentially affected modules. The `orders` ID does not change before/after.
2. Move `@ApplicationModule` metadata alongside source code; update Java imports without introducing dependencies on `internal`.
3. Keep `allowedDependencies = "orders"` on `billing`; fix it if it previously referenced a package name misaligned with the ID.
4. Run `ApplicationModules.of(StoreApplication.class).verify()` and an ID/base-package snapshot test.
5. Regenerate the module graph. Docs must recognize the same `orders` module at the new package; dependency edges remain intact if architecture did not change.
6. Check `/actuator/modulith` in an authorized environment. The `orders` key and `dependencies.target` remain intact while `basePackage` updates.
7. Trigger an interaction with an event and inspect metrics/spans: `module.identifier` stays stable; trace context still propagates across async boundaries when tracing is enabled.

**Reasoning questions:**

- When changing `com.acme.store.orders` to `com.acme.store.sales` while keeping ID `orders`, what must change in source code and what can stay untouched in the monitoring layer?
- If you also changed `id` to `sales`, which APIs/metadata must be updated accordingly, and why can time-series dashboards split their series?
- If `orders` were truly split into two modules `order-entry` and `order-fulfillment`, why must both not be assigned the same ID `orders`?
- Why can you see the exact tag `module.identifier=orders` in two spans while they still sit in two separate traces?

## 10. References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module detection, package boundaries, `@ApplicationModule`, `allowedDependencies`, and named interfaces.
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): semantics of `id` and `displayName`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): rules for verifying module structure.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): module model, PlantUML, and Module Canvas.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, metrics, spans, and observability metadata keys.

> **Remember:** Package names describe **implementation location**; `@ApplicationModule(id = "...")` represents **logical identity**. Refactorings that only relocate code should keep the ID stable, then verify both static architecture and runtime observability.
