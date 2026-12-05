# Handling Open Modules and API Packages

## 1. The Challenge When an Application Has Multiple Application Modules

In a modular monolith, business capabilities share a Spring Boot process while being organized into **application modules** with explicit boundaries. Spring Modulith helps detect modules from package structure, verify dependencies, and generate module graph documentation. As the system grows, a difficult question arises: **which types belong in the API for other modules to use, and which types must stay behind the boundary?**

Consider an e-commerce system:

- `inventory` manages stock and exposes availability queries.
- `checkout` handles order checkout and needs to check stock availability.
- `notification` listens to business events.
- `legacybilling` holds old billing code currently called directly from many places.

If `checkout` imports `inventory.internal.StockRepository`, Java may still compile when the class is `public`, yet that design couples the ordering module directly to the inventory module's persistence details. Conversely, using a public business interface lets the implementation evolve without forcing consumers to change.

This lesson explains three core Spring Modulith tools:

1. **Closed modules**: by default, only explicitly exposed API parts may be referenced by other modules.
2. **API packages / named interfaces**: intentionally exposing types inside a subpackage with `@NamedInterface`.
3. **Open modules**: relaxing access constraints into an application module's internals when justified, especially during legacy application migration.

Within `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, the goal goes beyond organizing code. We also need module graphs, documentation, Actuator, event metrics, tracing, and context propagation to verify the intended structure against actual runtime behavior.

## 2. Packages and Module Boundaries

In the standard module detection model, the package containing the `@SpringBootApplication` class is the root, while its direct subpackages represent application modules.

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory                          [module]
│   ├── AvailabilityQuery.java        [default API]
│   ├── package-info.java
│   ├── events
│   │   ├── package-info.java         [named interface]
│   │   └── StockLow.java
│   └── internal
│       ├── InventoryService.java
│       └── StockRepository.java
├── checkout                           [module]
│   ├── CheckoutService.java
│   └── package-info.java
├── notification                       [module]
│   └── StockLowListener.java
└── legacybilling                      [module]
    ├── package-info.java
    └── internal
        └── LegacyChargeService.java
~~~

`inventory`, `checkout`, `notification`, and `legacybilling` are peer modules. `events` and `internal` are subpackages **inside** the `inventory` module; under default detection, they do not automatically become independent application modules.

Module detection can be customized at the application level. Therefore, before designing APIs, confirm which modules Spring Modulith actually detects—especially in projects with deep package hierarchies, multiple source sets, or custom detection strategies.

**Spring Modulith application modules differ from JPMS.** They are an application architecture model and do not require `module-info.java`. Nor do Spring Modulith's API rules equate to visibility enforcement by the Java compiler.

## 3. Default API of a Closed Module

For an ordinary module, Spring Modulith treats types in the **module's root package** as the default API. Unexposed subpackages are treated as internal when verifying inter-module dependencies.

Example:

~~~text
com.acme.shop.inventory
├── AvailabilityQuery.java       exposed via default API
├── events
│   └── StockLow.java            not exposed without @NamedInterface
└── internal
    ├── InventoryService.java    internal implementation
    └── StockRepository.java     internal implementation
~~~

A query API can look like this:

~~~java
// com/acme/shop/inventory/AvailabilityQuery.java
package com.acme.shop.inventory;

public interface AvailabilityQuery {
    boolean isAvailable(String sku, int quantity);
}
~~~

The implementation resides inside:

~~~java
// com/acme/shop/inventory/internal/InventoryService.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.AvailabilityQuery;
import org.springframework.stereotype.Service;

@Service
class InventoryService implements AvailabilityQuery {

    private final StockRepository repository;

    InventoryService(StockRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean isAvailable(String sku, int quantity) {
        return quantity > 0 && repository.availableUnits(sku) >= quantity;
    }
}
~~~

This is an illustrative example; `StockRepository` is an internal data abstraction to be defined by the project. The consumer receives the interface via Spring DI:

~~~java
// com/acme/shop/checkout/CheckoutService.java
package com.acme.shop.checkout;

import com.acme.shop.inventory.AvailabilityQuery;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final AvailabilityQuery stock;

    public CheckoutService(AvailabilityQuery stock) {
        this.stock = stock;
    }

    public void validate(String sku, int quantity) {
        if (!stock.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
~~~

The dependency path `checkout → inventory.AvailabilityQuery` uses the public contract. The consumer knows nothing about `StockRepository`, transactions, SQL, JPA, or how stock quantities are computed. Thus, the implementation can change without rippling changes into `checkout`.

### Three Easily Confused Concepts

| Concept | Governed by | Meaning |
| --- | --- | --- |
| Java `public` | Java language and accessibility rules | A type can be referenced under Java rules |
| Modulith API | Root package, named interfaces, and module type | Types permitted to become dependencies across application modules |
| Runtime endpoint / Bean | Spring MVC, messaging, Spring DI, etc. | How a component is invoked or injected at runtime |

A `public` class in `inventory.internal` **does not automatically become a Modulith API**. Conversely, a proper API interface must still be legally usable at the Java language level.

## 4. Organizing API Packages with Named Interfaces

As a module grows, its root package can accumulate too many interfaces, DTOs, and events. Spring Modulith lets you expose a **named interface**, typically placed on a meaningful subpackage such as `events`, `spi`, or `api`.

Suppose `inventory.events` holds an event type that `notification` and `checkout` need to reference. In `inventory/events/package-info.java`:

~~~java
@NamedInterface("events")
package com.acme.shop.inventory.events;

import org.springframework.modulith.NamedInterface;
~~~

Event payload definition:

~~~java
// com/acme/shop/inventory/events/StockLow.java
package com.acme.shop.inventory.events;

public record StockLow(String sku, long availableUnits) {
}
~~~

Spring Modulith interprets `inventory::events` as an exposed interface named `events` belonging to the `inventory` module. Consumers allowed to use that interface can depend on `StockLow` without gaining blanket permission to use types in `inventory.internal`.

**A folder name is not enough to expose an API.** Simply placing types in `inventory.api` or `inventory.events` without `@NamedInterface` leaves that subpackage internal in a closed module. The annotation on the right `package-info.java` documents the architectural intent.

Multiple named interfaces can be used for one module:

~~~text
inventory
├── AvailabilityQuery.java    default API
├── events
│   └── package-info.java     @NamedInterface("events")
├── spi
│   └── package-info.java     @NamedInterface("spi")
└── internal
    └── ...                   internal
~~~

In this case, `inventory::events` and `inventory::spi` serve different purposes. Create named interfaces around **concrete capabilities meant for consumers**, avoiding exposing a package of dozens of types merely because the package is named `api`.

### Which Types Should Be Exposed?

| Expose when necessary | Keep internal |
| --- | --- |
| Business-semantic query/command interfaces | Repositories and persistence adapters |
| Stable DTOs and value objects for consumers | JPA entities, lazy proxies, and DB-schema-coupled types |
| Domain events meant for other modules to consume | Event handlers and internal retry mechanics |
| Explicit SPIs for integration or extension | Implementation-only helpers, mappers, and utilities |
| Exceptions/results with stable contracts | Infrastructure exceptions and framework-specific details |

Even when Spring Modulith accepts an API package, the design can still be flawed if an interface signature leaks internal types:

~~~java
// Design anti-pattern example
package com.acme.shop.inventory;

public interface AvailabilityQuery {
    com.acme.shop.inventory.internal.StockEntity findEntity(String sku);
}
~~~

Here, the consumer still has to know `StockEntity`. Return public business data such as an `Availability` view or suitable primitives instead, keeping database entities hidden inside the module.

## 5. Restricting Dependencies with `allowedDependencies`

Exposing an API answers **what the provider opens up**. `allowedDependencies` answers **which modules or named interfaces a consumer is declared to depend on**.

Example `checkout/package-info.java`:

~~~java
@ApplicationModule(
    allowedDependencies = {
        "inventory",
        "inventory::events"
    }
)
package com.acme.shop.checkout;

import org.springframework.modulith.ApplicationModule;
~~~

In this example:

- `inventory` refers to the inventory module's default API, containing `AvailabilityQuery`.
- `inventory::events` refers to the named interface exposing `StockLow`.
- `checkout` is not granted arbitrary access to `inventory.internal`.

Logical module names in this configuration must match the names detected by Spring Modulith. If a project renames modules or changes module detection settings, cross-check against actual metadata.

### Why Use Both APIs and a Dependency Allowlist?

| Scenario | Expected architecture check outcome |
| --- | --- |
| `checkout` calls `inventory.AvailabilityQuery` and is allowed to depend on `inventory` | Valid |
| `checkout` references `inventory.events.StockLow` when the interface is declared and the consumer allows `inventory::events` | Valid |
| `checkout` calls `inventory.internal.StockRepository` while `inventory` is closed | API boundary violation |
| `checkout` calls the `payment` module, which is not listed in its allowlist | Declared dependency constraint violation |

`allowedDependencies` **does not turn a provider's subpackage into an API**. Nor is it a runtime access control check: Spring DI and the Java compiler do not stop a bean from existing merely because of architectural metadata. Put `ApplicationModules.verify()` in tests/CI so the rules take real effect.

## 6. What Is an Open Module (`Type.OPEN`)?

Long-lived systems often contain dependencies that cannot be fixed overnight. For instance, `reporting` and `settlement` may import many classes in `legacybilling.internal`. Closing the module immediately would trigger dozens of architecture failures, while rewriting everything at once carries high risk.

Spring Modulith lets you mark a module as **OPEN** in `legacybilling/package-info.java`:

~~~java
@ApplicationModule(type = Type.OPEN)
package com.acme.shop.legacybilling;

import org.springframework.modulith.ApplicationModule;
import org.springframework.modulith.ApplicationModule.Type;
~~~

An open module is still recognized as an application module, yet external API access rules are **relaxed**: internal types can be referenced by consumers without incurring the same restrictions as a closed module. This expresses a transitional state; it does not mean every type automatically becomes Java `public`.

| Criterion | Closed module | Open module |
| --- | --- | --- |
| Default API in root package | Yes | Still worth maintaining |
| Named interfaces | Used to expose subpackages | Still useful as target contracts |
| Access to internal subpackages from other modules | Flagged as a violation unless exposed | API access rules relaxed for that module |
| Module graph | Still detects module and dependencies | Still detects module and dependencies |
| Java visibility and Spring DI | Unchanged | Unchanged |
| Coupling control | Stricter | Looser; needs a phased reduction roadmap |

Do not conclude that `Type.OPEN` disables all of `verify()` or all other dependency constraints. Opening focuses on **access to the module's interface**, while other application model constraints must still be evaluated under your actual configuration.

### When Should a Module Be Open?

- Gradually carving out a legacy area with many direct dependencies before all consumers can be migrated.
- Registering the module in the graph before redesigning its contracts.
- When there is a plan to close it, clear ownership, and an inventory of dependencies to eliminate.

### When Should a Module Not Be Open?

- Merely to make a failing architecture test pass after adding a bad import.
- To avoid designing an explicit facade or event.
- Under the misconception that an open module performs better or improves tracing.
- To let all consumers use internal repositories/entities indefinitely.

### OPEN Differs from Java's `open module`

The `open module` syntax in JPMS governs JVM-level reflection. `@ApplicationModule(type = Type.OPEN)` is Spring Modulith architectural metadata. The two concepts are not interchangeable; this annotation grants no extra JPMS reflective access.

## 7. Visualizing Dependencies Before and After API Design

State found in the legacy application:

~~~mermaid
flowchart LR
    C["checkout"] --> IR["inventory.internal.StockRepository"]
    R["reporting"] --> BL["legacybilling.internal.LegacyChargeService"]
~~~

The first edge breaches a closed module's internals; the second is a legacy dependency temporarily tolerated while `legacybilling` is open. Both create heavy coupling.

Target after refactoring:

~~~mermaid
flowchart LR
    C["checkout"] --> IQ["inventory.AvailabilityQuery"]
    R["reporting"] --> BF["legacybilling.BillingFacade"]
    IQ --> IS["inventory.internal.InventoryService"]
    BF --> BL["legacybilling.internal.LegacyChargeService"]
~~~

External callers only know the business contract; implementations remain inside the module. When swapping databases or payment gateways, changes stay mostly confined to the owning module.

In real projects, distinguish three kinds of edges:

1. **Static dependencies:** class references, method types, annotations, imports, or structure detected from code.
2. **Runtime interactions:** method calls, event publications, HTTP requests, messages, listeners.
3. **Intended allowed dependencies:** satisfying module APIs and allowlists.

A call appearing in a trace can be evidence that one module is calling into an internal part of another, yet the trace itself does not tell you whether that edge is architecturally valid or invalid.

## 8. Refactoring an Open Legacy Module

Suppose `reporting.ReportService` currently calls `legacybilling.internal.LegacyChargeService`. You can migrate incrementally while tracking progress.

### Step 1 — Hold the Current State Under Control

Mark `legacybilling` as `Type.OPEN`; inventory the consumers and internal types being called directly. Save the module graph as a baseline. Example tracking ledger:

| Consumer | Internal type currently used | Planned replacement contract |
| --- | --- | --- |
| `reporting` | `LegacyChargeService` | `BillingQuery` |
| `settlement` | `LegacyChargeService` | `BillingFacade` |
| `notification` | `BillingEntity` | `BillingCompleted` event |

Avoid assuming one interface fits everyone; separate queries, state-changing commands, and events.

### Step 2 — Expose a Facade in the Root Package

~~~java
// com/acme/shop/legacybilling/BillingFacade.java
package com.acme.shop.legacybilling;

public interface BillingFacade {
    ChargeResult charge(String orderId, long amountInCents);
}
~~~

`ChargeResult` is an illustrative contract type that must be defined in the module's API or an appropriate named interface. Never return `legacybilling.internal.BillingEntity` directly.

An implementation in `legacybilling.internal` can implement `BillingFacade` and delegate to the legacy billing system. Consumers inject only the interface. Tests should verify outcomes, transactions, idempotency, and business errors.

### Step 3 — Migrate Consumers in Batches

Update each consumer to use the appropriate facade/query/event, update `allowedDependencies` in allowlisted modules, and re-run business tests. If replacing a method call with an event, check latency, eventual consistency, retries, and transaction boundaries; events are not drop-in equivalents for synchronous calls.

### Step 4 — Close the Module

Once no consumer imports internal types against the rules, update `legacybilling/package-info.java`:

~~~java
@ApplicationModule
package com.acme.shop.legacybilling;

import org.springframework.modulith.ApplicationModule;
~~~

Or remove the annotation if no extra metadata is needed and default detection suffices. Re-run architecture verification and integration tests. If violations remain, locate the unmigrated dependencies rather than reopening the whole module permanently.

### Step 5 — Monitor After Deployment

Compare traces and event metrics against the baseline to catch behavioral shifts: processing duration, listener failures, retries, transactions, and correlation context propagation. A structurally closed module can still experience runtime bugs, so both verification layers complement each other.

## 9. Automated Verification with `ApplicationModules.verify()`

Create an architecture test:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleDependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test uses the module model detected by Spring Modulith to check framework-supported architectural rules, including dependencies through closed module APIs and configured `allowedDependencies`.

Example failure to fix:

~~~text
checkout.CheckoutService
  └─ references inventory.internal.StockRepository
       └─ inventory is a closed application module
~~~

The proper fix is usually moving logic into `inventory`, adding a business method to `AvailabilityQuery`, or adding a named interface **if you genuinely intend to expose that API group**. Never fix it by moving the repository into the root package just to make the test pass.

**Limitations:** `verify()` does not verify business outcomes, transactions, SQL correctness, security, or context propagation. With open modules, add direct dependency reviews and measurements because some internal access is relaxed.

## 10. Generating Module Graph Documentation

Spring Modulith's documentation module turns the module model into documentation and diagrams to help teams evaluate dependencies. Example documentation test with the compatible Spring Modulith docs module on the test classpath:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocsTest {

    @Test
    void documentsModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeDocumentation();
    }
}
~~~

Generated paths and formats depend on your Spring Modulith version and configuration. When reviewing the output, answer:

- Which module has too many consumers?
- Which module's internals are being referenced?
- Does `inventory::events` reflect the intended scope of public events?
- Are there any dependency cycles to resolve?
- Did marking `legacybilling` as OPEN reveal additional dependencies that need cleanup?
- After each refactoring, have edges from consumers to stable APIs replaced direct edges to implementations?

Use the graph as a design-discussion map and `verify()` as the automated CI gate. Generating a diagram alone does not prove a module has a well-designed API.

## 11. Connecting Actuator, Event Metrics, and Tracing

The purpose of Spring Modulith Documentation & Observability is to bridge the **static model** with **runtime interactions**.

### 11.1. Actuator and Module Metadata

When the project includes Spring Modulith's Actuator component and configures exposure properly, module structure metadata can be served via the Modulith management endpoint. This lets you compare the architecture recognized by the deployed app against build-time docs.

The endpoint can expose internal structure; restrict access according to security policy. Dependencies, endpoint paths, exposure settings, and response payloads must be checked against your Spring Boot/Modulith versions; `@NamedInterface` does not expose any network endpoint by itself.

### 11.2. Event Metrics

Suppose `inventory` publishes `StockLow` and `notification` receives it. `@NamedInterface("events")` defines the **event type contract** consumers may reference. Whether events are published, received, completed, or retried is governed by event publication/listener mechanics and runtime observability.

Signals worth watching include events published, processing duration, error rates, retries, publication status, and business outcome. Do not assume metrics appear merely because you added a named interface; instrumentation and metric names depend on configuration, version, and observability libraries.

### 11.3. Traces and Context Propagation

A request may flow like this:

~~~text
POST /checkout
  checkout.CheckoutService
    inventory.AvailabilityQuery
    publish StockLow
      notification.StockLowListener (possibly asynchronous)
~~~

When a listener switches to another executor/thread, trace or observation context may need propagation configured for your Spring Boot, Micrometer, and integration libraries. A trace losing correlation may stem from propagation configuration rather than the event failing to run.

Being an open or closed module does not control whether context carries across to a new thread. Test that behavior separately with integration tests and live telemetry.

### 11.4. Different Tools Answer Different Questions

| Tool | Question it answers well | What it cannot conclude alone |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do static dependencies obey boundaries and allowlists? | That every business flow runs correctly |
| Module graph / `Documenter` | How do modules depend on one another? | Actual call frequency and latency |
| Metadata via Actuator | How does the deployed app recognize module structure? | That events were processed successfully |
| Event metrics, publication state | How were events published/received/processed and with what outcome? | That API packages are well designed |
| Tracing | Which components did a request/event traverse? | That static dependencies not seen in the trace are valid |

Cross-checking these sources reveals gaps between the **intended architecture** and **how modules actually interact**.

## 12. Common Design Mistakes

### Naming a Package `api` Alone

~~~text
inventory/api/AvailabilityQuery.java
~~~

The name `api` alone does not expose an interface. Place contracts in the module's root package or expose a subpackage via `@NamedInterface`.

### Turning Every Module into `Type.OPEN`

Architecture checks lose much of their ability to catch consumers touching implementation details. If only one API is missing, design that API and keep the module closed. For legacy code, document the reason for opening and a roadmap to close it.

### Thinking `allowedDependencies` Exposes Provider APIs

Allowlists belong to the consumer side; they do not turn `inventory.internal` into a public API in Spring Modulith. Provider exposure rules and consumer allowlists must both be satisfied.

### Putting DTOs Outside While Keeping Internal Entities in Signatures

Return types, parameters, generic types, exceptions, and annotations can accidentally leak internal objects into other modules. Audit full Java contracts, not just file locations.

### Confusing OPEN with JVM/Spring Runtime Mechanisms

`OPEN` does not enable extra bean injection, open JPMS reflection, create REST endpoints, generate metrics, or break business dependency cycles.

### Assuming a Successful Trace Means Valid Boundaries

Traces show the actual runtime path. To verify whether that path respects architecture, cross-check module APIs, named interfaces, allowlists, and `verify()` results.

### Exposing an Event and Assuming Delivery Is Guaranteed

A named interface only clarifies which event type is shared. Transactions, listeners, replays/retries, idempotency, security, and async context propagation must all be addressed separately.

## 13. Two-Module Practice Exercise

**Assignment:** an application `com.example.store` has `catalog` and `ordering`.

1. In `catalog`, declare `ProductLookup` in the root package and `JpaProductRepository` in `catalog.internal`.
2. Create `catalog.events.ProductDiscontinued` and `catalog/events/package-info.java` with `@NamedInterface("events")`.
3. In `ordering/package-info.java`, declare `allowedDependencies = {"catalog", "catalog::events"}`.
4. Implement `OrderingService` calling `ProductLookup` and a listener consuming `ProductDiscontinued`. Define listener behavior under errors or async execution.
5. Intentionally make `OrderingService` reference `catalog.internal.JpaProductRepository`, run `ApplicationModules.verify()`, and observe the failure. Replace it with the proper API reference.
6. On a practice branch, mark `catalog` as `Type.OPEN`, observe the verification difference, then return it to a closed module.
7. Generate a module graph with `Documenter` and compare it against code imports.
8. If observability is integrated, trigger a request that publishes the event, inspect metrics/traces, and verify whether context propagates into the listener.

**Self-check questions:**

- Why is a `public` class in `catalog.internal` not automatically part of a closed module's API?
- When should an API live in the root package vs. a `@NamedInterface` subpackage?
- What do the two strings `catalog` and `catalog::events` in the allowlist mean?
- What does `Type.OPEN` relax, and what does it leave unchanged?
- Why must module graphs and traces be cross-checked rather than used as substitutes for each other?

## 14. Review Checklist for a Multi-Module Application

| Item to verify | Evidence |
| --- | --- |
| Modules are detected accurately per packages and config | `ApplicationModules` listing |
| Each module has a small, focused default API | Interfaces/DTOs in the root package |
| Subpackage APIs are exposed intentionally | `package-info.java` with `@NamedInterface` |
| Consumers depend only on necessary interfaces | Code imports and `allowedDependencies` |
| Open modules have clear purpose | List of legacy dependencies, owners, and closing criteria |
| No unresolved boundary violations | `ApplicationModules.verify()` test in CI |
| Graph reflects the intended structure | Reviewed `Documenter` documentation |
| Key runtime interactions are verified | Actuator, event metrics, tracing, and context propagation tests |
| Moving an OPEN module to closed causes no regression | Architecture, module, and integration tests pass |

**Rule of thumb:** prefer **closed modules** with explicit contracts. Use the **root package** for the default API, **`@NamedInterface`** to expose purpose-specific subpackages, and **`Type.OPEN`** for controlled management of legacy dependencies. The module graph shows structure; Actuator, event metrics, and traces show runtime behavior; architecture tests keep both views aligned with the design.
