# Detecting Missing Modules or Unexpected Dependencies

## 1. Goal: Turning the Module Graph into a Drift Detection Tool

In a Spring Boot application organized with **Spring Modulith**, a *module graph* is a diagram representing **application modules** and the **detected dependencies** between them. It helps the development team answer two key questions after a refactor, feature addition, or system upgrade:

1. **Is there a module that should exist yet is not recognized by Spring Modulith?**
2. **Did a new dependency edge appear, go the wrong way, reach into an internal API, or form a cycle?**

This lesson belongs to the **Module graph** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. The destination is using diagrams generated from source code, structural verification, Actuator metadata, and runtime data (metrics, tracing, events/correlation) to keep module boundaries aligned with design.

Suppose an e-commerce system is expected to have four modules:

```mermaid
flowchart LR
    Checkout[checkout] --> Orders[orders]
    Checkout --> Catalog[catalog]
    Orders --> Catalog
    Notifications[notifications] -->|listens to OrderPlaced| Orders
```

Each arrow in the diagram above represents a **source-code dependency** from the module on the left to the module on the right, not the execution order of a request. For example, `notifications` references the `OrderPlaced` event belonging to `orders`, so the static dependency can point `notifications -> orders` even though runtime events flow from `orders` to the `notifications` listener.

After a change, the newly generated graph shows:

```mermaid
flowchart LR
    Checkout[checkout] --> Orders[orders]
    Orders --> Catalog[catalog]
    Orders --> Checkout
```

Two signals warrant investigation: **the `notifications` module no longer appears in the new diagram**, and **a new `orders -> checkout` edge appeared**, causing `checkout <-> orders` to form a cycle. Inspect the actual module list and how the graph was generated before concluding `notifications` disappeared from the model: a module without edges can still exist as an isolated node, and some diagram types filter out nodes/edges for readability.

## 2. Distinguishing Two Kinds of Drift

| Signal | Definition | Primary verification method |
| --- | --- | --- |
| **Missing module** | A module in the expected architecture is absent from the actual `ApplicationModules` model | Compare expected module set against the list from `ApplicationModules` or Actuator |
| **Module missing only in visual** | Module exists in the model yet is absent from the rendered diagram | Check diagram type, rendering options, and underlying data |
| **Added dependency** | Edge `A -> B` exists in the new model yet was not in the baseline graph | Compare directed edge sets between two snapshots of the same scope |
| **Boundary-violating dependency** | Code from A accesses internal parts of B against module rules | `ApplicationModules.verify()` |
| **Disallowed dependency** | A depends on B even though A's `allowedDependencies` forbids it | `@ApplicationModule(allowedDependencies = …)` and `verify()` |
| **Dependency cycle** | Path `A -> … -> A` exists | Verify graph with `verify()` |
| **Module absent in traces** | Runtime activity of the module has not been observed | Check test scenario, sampling, and instrumentation; insufficient to prove missing module |

**A graph with no anomalous edges is not necessarily complete in modules.** `verify()` checks rules across the **detected set of modules**; it cannot know on its own that the business requires a `billing` module whose package was excluded from the model by configuration. Therefore, verifying module existence and verifying dependency validity must be **two separate check layers**.

## 3. Data Sources Used for Detection

| Source | What does it provide? | When to prioritize? |
| --- | --- | --- |
| `ApplicationModules.of(...)` | Module list and dependency model from code | Tests, CI, verifying whether a module is detected |
| `ApplicationModules.verify()` | Verification results for supported architectural rules | Block merges on cycles or API/dependency violations |
| `Documenter` | Overview diagrams, per-module diagrams, and module canvases | Reviewing architectural changes between commits |
| `GET /actuator/modulith` | Module metadata of the running application build | Reconciling a deployed build against expectations |
| Git/CI baseline | Approved node/edge set for a release | Detecting added, removed, or renamed modules/edges |
| Metrics, traces, event monitoring | Evidence of interactions that actually executed and were instrumented | Prioritizing edges with high operational impact |

In Spring Modulith, `ApplicationModules` is the central model. Other tools view the same architecture from different angles: **Documenter presents structure**, **Actuator exposes runtime metadata**, and **observability shows operations that actually occurred** within instrumented scope.

## 4. Step 1: Build the Module Model and Verify in Tests

Example project layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── checkout/
│   ├── CheckoutService.java
│   └── internal/
├── orders/
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal/
├── catalog/
│   ├── CatalogService.java
│   └── internal/
└── notifications/
    ├── OrderNotificationListener.java
    └── internal/
```

Under the default strategy, **direct** subpackages beneath the package containing `ShopApplication` are application module candidates. Package `orders.internal` sits inside `orders` and does not by default become a peer module alongside `orders`. Nested module settings or custom detection strategies can alter this result.

Write an architecture verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void moduleDependenciesMustBeValid() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
    }
}
```

The test above requires Spring Modulith Core on the test classpath. Default verified rules include:

- No **dependency cycles at the application module level**.
- Modules do not reference types in another module's **internal packages** unless permitted by the module model (such as the *open module* option).
- If a module declares **`allowedDependencies`**, its dependencies must stay within the permitted list.

For instance, when `orders -> checkout` introduces an edge opposite to `checkout -> orders`, `verify()` can report a cycle. You do not have to wait for runtime execution to catch this kind of structural error.

### 4.1. Do not rely solely on `verify()` to detect missing modules

Suppose the product must contain `checkout`, `orders`, `catalog`, and `notifications`. Add an explicit check for module names:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ExpectedModulesTests {

    @Test
    void requiredModulesMustBeDetected() {
        var modules = ApplicationModules.of(ShopApplication.class);

        for (var name : new String[] {
                "checkout", "orders", "catalog", "notifications"
        }) {
            assertThat(modules.getModuleByName(name))
                .as("Expected application module: %s", name)
                .isPresent();
        }

        modules.verify();
    }
}
```

`getModuleByName(String)` returns `Optional<ApplicationModule>` in the corresponding Spring Modulith API. This test asserts **every required module exists**, then runs verification. If your project's naming strategy uses different names, the expected list must contain **actual module IDs**; do not rely arbitrarily on display names or Java class names.

Checking only that required modules are present **does not detect extra modules**. If the architecture demands an exact module set, add a check on the full actual module set or compare a snapshot of the module list from generated metadata. That option suits projects with dynamically created modules or nested modules better, as not every module change is a violation.

## 5. Step 2: Generate the Graph and Inspect Changes

Spring Modulith `Documenter` can generate diagrams from the same module model:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleGraphDocumentationTests {

    @Test
    void generateModuleGraph() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml();
    }
}
```

Put `org.springframework.modulith:spring-modulith-docs` on the test classpath with a version compatible with Spring Boot. `writeModulesAsPlantUml()` creates an overall representation; `writeIndividualModulesAsPlantUml()` creates views centered on each module. You can choose `writeDocumentation()` when generating a broader documentation set including module canvases. To view images directly, a corresponding PlantUML renderer is required; **PlantUML source files differ from rendered SVG/PNG files**.

When reviewing the graph, perform two passes:

1. **Check nodes:** do required modules still appear in the module list and overview diagram? Were any new modules added or merged into another package?
2. **Check edges:** do dependency directions, relationship types, and any new edges match approved contracts?

Overview diagrams work well for inspecting the relationship network. Per-module diagrams help zoom in, yet **never use a single-module diagram to conclude the whole system is missing modules**: it may display only the target module and its directly related modules.

### 5.1. What should a model baseline represent?

For stable comparisons, store two logical datasets:

```text
EXPECTED MODULES:
checkout
orders
catalog
notifications

EXPECTED OUTGOING DEPENDENCIES:
checkout -> orders
checkout -> catalog
orders -> catalog
notifications -> orders
```

This is an illustrative baseline template. Depending on the organization, the baseline may live in design docs, a version-controlled file, or test assertions. **Never use module names guessed arbitrarily from documentation folders**; the baseline must be confirmed by the development team against the actual model and architectural policy.

If the new graph adds `orders -> checkout`, that is a new edge worth checking. If `catalog` vanishes from the node list, that is a missing module. If `catalog` remains present with zero edges, it is an **isolated module in the graph** — worth investigating against architectural expectations, though not a missing module.

## 6. Step 3: Determine Why a Module Is Not Recognized

Common causes:

| Scenario | Symptom | How to identify |
| --- | --- | --- |
| Application class in wrong root package | A group of packages is omitted from the model | Check the `@SpringBootApplication` package and module locations |
| Module outside root package tree | Logic exists in code yet is not scanned into default `ApplicationModules` | Check root/additional packages configuration or extension module sources |
| Annotation-based module detection enabled | Package lacks `@ApplicationModule` | Check `spring.modulith.detection-strategy` and package metadata |
| Module moved into another module's `internal` | Old node disappears, code becomes internal | Compare package layout before and after refactoring |
| Inconsistent detection strategy customization | Tests see the module while Actuator does not, or vice versa | Reconcile classpath, config sources, and custom strategy |
| Package/class exclusion configuration | Module or related types excluded from analysis | Check filters/exclusions on `ApplicationModules` construction |
| Nested module not declared as expected | Subpackage treated only as internal package | Check nested module conventions for your framework version |
| Comparing two different builds | Local graph has the new module while runtime endpoint lacks it | Compare commit/build versions and the running artifact |

For example, when wishing to consider only packages annotated as modules, Spring Modulith allows configuring:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

With this strategy, candidate packages must be declared appropriately with `@ApplicationModule` (or a supported module annotation). If the team enables this setting yet forgets to annotate `catalog`, `catalog` may vanish from the model even though its classes still compile and run.

Example declaration for the `catalog` package:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.catalog;
```

The snippet above is the content of `package-info.java`, placed in package `com.example.shop.catalog`. Re-check the graph after updating configuration or annotations. Do not add new annotations solely to “pretty up the diagram” if the team intentionally merged or rescoped that module.

**Note on test vs. runtime:** if a custom module detection strategy lives only in test sources, `Documenter` running in tests may see a different model from Spring Modulith Actuator in production. When you need the same strategy for runtime Actuator/observability, place the configuration and supporting components in production sources per your version's guidance.

## 7. Step 4: Detecting Unexpected Dependencies

An **unexpected dependency edge** is an edge detected in the model that does not belong to the approved design or policy. Do not equate a **new edge** with a **wrong edge**: sometimes adding a dependency is reasonable after a business change.

### 7.1. Read arrow direction accurately

Given the graph:

```mermaid
flowchart LR
    A[checkout] -->|USES_COMPONENT| B[orders]
    B -->|DEFAULT| C[catalog]
    D[notifications] -->|EVENT_LISTENER| B
```

Interpretation:

- `checkout -> orders`: code in `checkout` depends on a component/API of `orders`.
- `orders -> catalog`: code in `orders` references a type of `catalog`.
- `notifications -> orders`: listener in `notifications` depends on an event contract defined by `orders`.

Do not flip the dependency direction merely because `orders` actively *publishes* the event to `notifications` at runtime. Event flow and compile-time dependency describe two different perspectives.

### 7.2. Use `allowedDependencies` rules when clear guardrails are needed

Suppose `inventory` may only reference `orders`'s public API:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.inventory;
```

This is `inventory`'s `package-info.java`. If code in `inventory` later depends on `notifications`, `modules.verify()` can catch it because that relationship falls outside the allowed list. With a named interface such as `orders :: spi`, you can be even more specific when a module may only use a published SPI contract:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.example.shop.inventory;
```

The condition is that `orders` has declared an appropriate `spi` named interface. When changing `allowedDependencies`, examine business communication needs carefully; widening permissions just to make tests pass can mask architectural drift.

### 7.3. Severity levels to watch

| Edge or behavior | Signal | Appropriate action |
| --- | --- | --- |
| New `A -> B` pointing only to exposed API | Potentially valid change | Review rationale and update baseline if approved |
| `A -> B.internal` | Potential encapsulation boundary violation | Move to API/named interface or redesign collaboration |
| `A -> B -> A` | Module-level cycle | Redesign dependency direction or extract an appropriate contract |
| `A -> shared` added for many modules | Risk of bloated shared module | Review shared contents, ownership, and reasons for sharing |
| `A -> B` appears only due to event listener | Likely dependency on event contract | Check relationship type; do not confuse with direct calls |
| No edge yet runtime interaction occurs | Graph and tracing describe different facets | Inspect reflection, dynamic dispatch, event wiring, and instrumentation |

## 8. Step 5: Reading the Graph from Actuator over HTTP

In an application with `spring-modulith-actuator` and Spring Boot Actuator configured to expose the endpoint, you can inspect metadata of the **running build**:

```yaml
# Example for development environment
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

```bash
curl -sS http://localhost:8080/actuator/modulith | jq .
```

Illustrative JSON output:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": [
      { "target": "catalog", "types": ["USES_COMPONENT"] }
    ]
  },
  "catalog": {
    "basePackage": "com.example.shop.catalog",
    "displayName": "Catalog",
    "dependencies": []
  },
  "checkout": {
    "basePackage": "com.example.shop.checkout",
    "displayName": "Checkout",
    "dependencies": [
      { "target": "orders", "types": ["USES_COMPONENT"] },
      { "target": "catalog", "types": ["DEFAULT"] }
    ]
  },
  "notifications": {
    "basePackage": "com.example.shop.notifications",
    "displayName": "Notifications",
    "dependencies": [
      { "target": "orders", "types": ["EVENT_LISTENER"] }
    ]
  }
}
```

This is **illustrative data**, not a response from a real system. In this schema:

- Each root key such as `orders`, `catalog` is a **module ID**.
- `basePackage` is the module's root package.
- `dependencies[]` describes **outgoing dependencies** from the current module to `target`.
- `types` can contain `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`, and may include multiple values for the same target module.
- `parent` and `nested` fields can appear when using nested modules in supported versions.

**Do not assume** the endpoint supports `/actuator/modulith/{moduleName}` to query individual modules. With an HTTP endpoint returning the overall model, filtering JSON on the client is simple and easy to control.

### 8.1. Listing modules and dependency edges with `jq`

```bash
# Module list, independent of JSON key ordering
curl -sS http://localhost:8080/actuator/modulith | jq -r 'keys[]'

# Directed edges: source -> target, with dependency types
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] as $module
    | ($module.value.dependencies // [])[]
    | "\($module.key) -> \(.target): \((.types // []) | join(","))"'
```

To record snapshots, capture responses from a **specific build**, store them in an organization-approved location, and apply the same node/edge normalization across versions. A `404`, `401`, `403`, or error JSON response must not be treated as an empty graph; resolve the endpoint error first.

### 8.2. Comparing two validated JSON snapshots

Suppose the team saved `baseline.json` (approved build) and `candidate.json` (new build) using the same module detection configuration. The commands below **only illustrate client-side diffing**, not a built-in Actuator diff feature:

```bash
# Sort node sets
jq -r 'keys[]' baseline.json | sort -u > baseline.modules.txt
jq -r 'keys[]' candidate.json | sort -u > candidate.modules.txt

# Modules missing in the new build
comm -23 baseline.modules.txt candidate.modules.txt

# Modules added in the new build
comm -13 baseline.modules.txt candidate.modules.txt
```

Extract normalized edge sets to detect added and removed edges:

```bash
jq -r 'to_entries[] as $module
  | ($module.value.dependencies // [])[]
  | "\($module.key) -> \(.target)"' baseline.json \
  | sort -u > baseline.edges.txt

jq -r 'to_entries[] as $module
  | ($module.value.dependencies // [])[]
  | "\($module.key) -> \(.target)"' candidate.json \
  | sort -u > candidate.edges.txt

# New edges: present in candidate but absent in baseline
comm -13 baseline.edges.txt candidate.edges.txt

# Removed edges: present in baseline but absent in candidate
comm -23 baseline.edges.txt candidate.edges.txt
```

This compares **source–target pairs**, without yet comparing the `types` field. To detect changes like switching from `EVENT_LISTENER` to `USES_COMPONENT`, normalize the **type set** as well; the same node pair can remain while the nature of the dependency changed. For intentional changes, update the baseline in a reviewed PR rather than treating every diff as an automatic error.

## 9. Step 6: Finding the Real Cause of an Unexpected Dependency

After spotting an `orders -> checkout` edge, inspect the source code producing it:

1. **Identify source and target modules:** `orders` is the dependency source; `checkout` is the target. Never reverse them.
2. **Check dependency type:** type reference, bean reference, or event listener can produce the same edge with different meanings.
3. **Locate references in code:** class imports, constructor injection, field types, method signatures, annotations, or event listeners.
4. **Compare against exposed APIs:** does the class sit in the root package, a named interface, or the target module's `internal` package?
5. **Evaluate policy:** is the edge permitted by `allowedDependencies` and the approved diagram?
6. **Propose the smallest change satisfying business needs:** invert orchestration, place the contract in the right owning API, use events where fitting, or update the baseline with review if intentional.
7. **Re-run verification and regenerate the graph:** ensure you did not accidentally introduce a new cycle or drop another module from the model.

Example before fixing:

```java
// Boundary error example: orders references checkout internals.
package com.example.shop.orders;

import com.example.shop.checkout.internal.CheckoutSessionRepository;

class OrderService {
    private final CheckoutSessionRepository sessions;

    OrderService(CheckoutSessionRepository sessions) {
        this.sessions = sessions;
    }
}
```

If `checkout` is a normal closed module, the code above directly references `checkout`'s internals; `verify()` can detect the violation. One fix is to let `checkout` orchestrate and call `orders`'s public API, or expose a public contract aligned with data ownership. Which option to pick depends on business and transaction requirements; do not blindly turn every call into an event.

### 9.1. Why not fix it by making every module “open”?

Spring Modulith supports *open application modules* for migration scenarios. Opening a module allows certain accesses to internal details. Doing so merely to silence graph warnings weakens boundary enforcement; in an already modularized system, prefer fixing the relationship or exposing a needed named interface.

### 9.2. When the graph has a cycle

Suppose `checkout -> orders` already exists. Adding `orders -> checkout` creates a two-way loop:

```mermaid
flowchart LR
    A[checkout] --> B[orders]
    B --> A
```

Do not solve this by hiding edges from the diagram. Examine which module owns orchestration, which owns data contracts, and which step should use an API or an event. Sometimes extracting a contract module with clear responsibilities makes sense, yet avoid creating an overly broad `common` module merely to erase a cycle visually.

## 10. Reconciling the Graph with Event Metrics, Tracing, and Context Propagation

The module graph only expresses structure analyzed by the framework. **Tracing** records instrumented executions that occurred; **metrics** report usage, errors, and latency over time; **event observability** provides evidence of listeners and publications. These sources help assess the **impact** of an unexpected edge, without replacing rule verification.

For example, you observe `notifications -> orders` with type `EVENT_LISTENER`:

```mermaid
sequenceDiagram
    participant O as orders
    participant E as Event publication
    participant N as notifications
    O->>E: publish OrderPlaced
    E-->>N: deliver OrderPlaced
    N->>N: send notification
```

In the graph, `notifications -> orders` can be completely normal because the listener references `OrderPlaced` from `orders`. In traces, execution proceeds sequentially from `orders` publishing to `notifications` receiving. Avoid misflagging a relationship simply because the two diagram styles have opposing arrow directions.

With asynchronous listeners, `traceId` or correlation IDs may need propagation across executors/brokers; the **executing module ID** must be identified at the target listener. Without context propagation configured, the two trace segments can split, making runtime behavior look like a dropped edge. Not seeing a span does not prove the graph missed a module.

When using Actuator in production, module structural metadata should be protected behind management network/port controls with authentication and authorization. This is internal information, not a public customer API.

## 11. Integrating Drift Detection into CI and Architectural Reviews

An effective pipeline can look like:

```mermaid
flowchart TD
    Change[Code change] --> Detect[ApplicationModules model]
    Detect --> Required{All required modules present?}
    Required -->|No| Diagnose[Check packages / detection]
    Required -->|Yes| Verify{modules.verify passes?}
    Verify -->|No| Fix[Investigate edges, cycles, internal APIs]
    Verify -->|Yes| Document[Generate graph and module canvases]
    Document --> Compare{Matches baseline?}
    Compare -->|No| Review[Review intentional drift vs. bug]
    Compare -->|Yes| Accept[Accept change]
    Review -->|Approved| Accept
    Diagnose --> Change
    Fix --> Change
```

Key principles:

- **Fail the build on clear technical violations:** e.g., `verify()` detects a cycle or boundary violation, or the required-modules test fails.
- **Require review whenever the graph changes:** a new edge may be valid, yet module owners should know because it affects replaceability and independent testing.
- **Attach artifacts from the exact version:** export PlantUML and baseline/diff from the same commit as the code under review.
- **Do not treat every diff as an error automatically:** renaming, splitting/merging modules, and adding public contracts can be approved architectural changes.
- **Do not rely solely on runtime observation:** tests must cover static dependencies, while tracing only provides evidence for flows that executed.

Example of a concrete review comment:

> The new graph adds edge `orders -> checkout` and forms a cycle with `checkout -> orders`. Investigation shows `OrderService` references `CheckoutSessionRepository` in `checkout.internal`. Move orchestration responsibility to `checkout` or expose an appropriate API before merging; then re-run `modules.verify()` and update the graph.

## 12. Common Diagnostic Cases

| Symptom | Hypothesis to check | Valid conclusion |
| --- | --- | --- |
| `billing` vanishes after config change | `explicitly-annotated` enabled while package lacks module declaration | Module missing from analyzed model; check before concluding code doesn't exist |
| `orders` has no edges in `notifications` diagram | Viewing an individual diagram or applying a filter | Insufficient to conclude `orders` is missing globally |
| `verify()` passes despite missing `billing` | `billing` was not detected so rules did not evaluate it | Add mandatory module-set assertions |
| Added `A -> B` yet `verify()` still passes | New edge obeys structural rules, not necessarily design | Compare against baseline and review business rationale |
| `A -> B.internal` | Module A references an internal type of B | Check API/closed-module rules and fix contract |
| `A -> B -> A` | Two modules depend on each other | Locate cycle-causing reference and fix ownership |
| Actuator differs from build docs | Different commit, metadata, or detection config between test/runtime | Compare same build and config first |
| Graph has edge yet tracing misses it | Flow did not run, sampling, instrumentation, or lost context | Do not treat empty traces as proof to remove an edge |
| Traces show interaction yet graph lacks edge | Interaction via event/broker/reflection or hard-to-analyze static mechanism | Check communication style and instrumentation; do not automatically assume drift |

## 13. Practice Exercise: Intentionally Introduce Drift and Recover

Practice on an experimental branch of a Spring Boot application containing `checkout`, `orders`, `catalog`, and `notifications`.

### Scenario A — Missing module

1. Run tests confirming all four modules are detected.
2. Switch detection mode to `explicitly-annotated` on an experimental branch and remove `catalog`'s annotation (if present). Re-verify the model under the project's configuration.
3. Observe the mandatory test `modules.getModuleByName("catalog")` failing when `catalog` is no longer recognized.
4. Check whether `verify()` can still pass when the model no longer includes `catalog`; understand why both check layers are needed.
5. Restore configuration or detection metadata to match design; re-run tests and regenerate the graph.

### Scenario B — Unexpected dependency

1. Save the baseline graph before making changes.
2. Add a dependency from `orders` to `checkout`'s API (assuming `checkout` already depends on `orders`).
3. Run `modules.verify()` and observe cycle warnings if triggered.
4. With a new edge that neither creates a cycle nor violates `allowedDependencies`, verify that `verify()` can pass while the graph diff still highlights the new edge.
5. Remove or redesign the dependency on the experimental branch, then confirm the graph matches approved policy.

### Scenario C — Reconciling a deployed build

1. Run the application with Spring Modulith Actuator and `modulith` exposed in the dev environment.
2. Fetch JSON via `GET /actuator/modulith` and list nodes/edges.
3. Compare against graph documentation of the **exact same build version**.
4. Trigger a checkout flow and inspect runtime traces. Explain why event traces can run in the opposite direction from static dependencies.
5. Document practice findings: where missing modules are identified, whether new edges are valid or violations, and which evidence type answers each question.

## 14. Completion Criteria and Takeaways

You have mastered this lesson when you can:

- State the difference between a **module not recognized by the model**, a **module with no edges**, and a **module omitted from a sub-diagram**.
- Build `ApplicationModules`, check mandatory modules with `getModuleByName(...)`, and run `verify()` for structural rules.
- Generate module graphs with `Documenter` and compare directed node/edge sets across two versions.
- Explain causes of a vanishing module: root package, detection strategy, annotations, exclusions, nested modules, or differing builds.
- Locate and fix internal API dependencies, disallowed dependencies, or cycles.
- Use Actuator plus metrics/tracing/event data to verify deployments and operational impact without drawing architectural conclusions from a single incomplete trace.

**The reliable workflow is: module model → mandatory module check → `verify()` → generate graph → compare baseline → review changes → reconcile at runtime.** Combining these steps catches both silent drift (modules disappearing from the model) and unapproved new dependencies, keeping Spring Modulith architecture understandable and verifiable in production.

### References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module detection, custom detection, named interfaces, and explicit dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `verify()` rules checking cycles, internal packages, and `allowedDependencies`.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating module graphs and module canvases with `Documenter`.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module metadata via Actuator and observability.
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): `getModuleByName`, `verify`, and module model operations.
