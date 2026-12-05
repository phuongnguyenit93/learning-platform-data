# Reviewing Refactorings Without Breaking Contracts

A good refactoring improves internal structure while preserving the commitments callers rely on. In a modular monolith, those commitments can be a Java API between two application modules, a Named Interface, an event contract, transaction behavior, operational configuration, or a data structure used by multiple components. Therefore, reviewing a refactoring cannot stop at looking at a diff and confirming the new code looks cleaner.

A design review must determine who uses the contract, what the contract comprises, what changes are observable from the consumer's perspective, and how to transition without breaking existing consumers. With Spring Modulith, module boundaries clarify where contracts are exposed and where implementation must stay hidden. However, annotations or package structure do not automatically guarantee behavioral compatibility; the team still must evaluate APIs, events, data, configuration, and rollout.

In `SPRING_MODULITH_MODULE_MODEL`, this lesson presents a process for reviewing a refactoring that changes module boundaries: mapping consumers, classifying compatibility, reviewing public APIs/Named Interfaces, evaluating migration and testing, and making an evidence-based decision to approve or request changes.

## 1. Design Review Objectives

A thorough design review must answer:

1. Which architectural problem does the refactoring solve?
2. Which consumers depend on the part being changed?
3. Which contracts are actually exposed or used in practice?
4. Is the change compatible with running consumers?
5. If incompatible, does the migration plan support a transition period?
6. Which tests prove the old contract still works or the new contract is enforced?
7. Can it be deployed and rolled back incrementally?
8. What criteria permit removing legacy adapters or APIs?

A review evaluates not just post-refactoring code quality, but the entire transition from current state to target state.

## 2. Scope the Refactoring Before Reading the Diff

First, describe the change in one concrete sentence:

> Move inventory availability check ownership from a shared service to the `inventory` application module, keeping existing callers working via a compatible API during migration.

Then define the scope:

| Question | Example to Record |
|---|---|
| Changed module | `inventory` |
| Affected consumers | `order`, `checkout`, `fulfillment`, `reporting` |
| Changed APIs | `StockService`, `InventoryAvailability` |
| Changed packages | `inventory.internal`, `inventory` |
| Related events | `StockReserved`, `StockReleased` |
| Related data | `INVENTORY_STOCK`, `STOCK_RESERVATION` |
| Related configuration | `inventory.reservation.enabled` |
| Deployment approach | Compatibility adapter, migrate callers in phases |

Do not review a massive diff before understanding its goal. If a refactoring changes packages, APIs, schemas, and event payloads simultaneously, separate those decisions so their risks can be evaluated independently.

## 3. Map Consumers and Dependencies Before Making Changes

A contract only makes sense when you know who uses it. Consumers may reside in another application module, the same module, batch jobs, schedulers, integration adapters, or external applications.

Compile the consumer list from multiple sources:

- Java imports and constructor injection.
- `allowedDependencies` in `@ApplicationModule`.
- Named Interface references.
- Event listeners and publishers.
- REST clients, message consumers, and integration adapters.
- Scheduled jobs, batch jobs, and command-line tasks.
- SQL queries or views accessing shared tables.
- Configurations, deployment manifests, and operational scripts.
- Test fixtures, contract tests, and user guides.

For example:

~~~text
inventory.StockService
├── order.PlaceOrderService
├── checkout.CheckoutFacade
├── fulfillment.AllocateShipment
├── reporting.StockReportJob
└── legacy.ReconciliationJob
~~~

Do not stop at source code search results. Scheduled consumers or broker-triggered handlers might not show up in the main request path. Ask module owners and operations teams about active integrations.

A dependency absent from the Spring Modulith diagram can still be a real contract at the database, HTTP, or messaging level.

## 4. Classify Contracts Before Evaluating Compatibility

There is no single type of compatibility. The same change can be compatible at one layer while breaking another.

| Contract Type | Example | Review Question |
|---|---|---|
| Source/API contract | Public class, interface, method, constructor | Do consumers still compile? |
| Binary contract | Method descriptor, class/package, constructor | Can previously compiled artifacts still link? |
| Behavioral contract | Results, validation, exceptions, side effects | Do consumers observe the same behavior? |
| Module contract | Public package, Named Interface, allowed dependency | Do consumers access only exposed APIs? |
| Event/message contract | Event type, fields, schema, routing key | Can publishers and consumers on different versions understand the payload? |
| HTTP contract | Path, method, status, headers, JSON shape | Can older clients keep communicating? |
| Data contract | Table, column, constraint, view, stored procedure | Can old and new code read/write data during transition? |
| Configuration contract | Property, environment variable, secret name | Can old deployments still configure the application? |
| Operational contract | Latency, ordering, retry, availability | Do operational flows maintain SLAs and semantics? |

The review must identify which contract types are impacted and provide corresponding evidence. Code that still compiles does not prove event schemas, transactions, or data remain compatible.

## 5. Distinguish Internal Implementation from Module API

In Spring Modulith, an application module's root package is the default API package. Subpackages are kept internal when a module is closed, unless exposed via a Named Interface or configured otherwise.

For example:

~~~text
com.example.shop.inventory
├── InventoryAvailability.java
├── InventoryReservation.java
├── events
│   ├── StockReserved.java
│   └── package-info.java
└── internal
    ├── InventoryRepository.java
    └── DefaultInventoryAvailability.java
~~~

Consumers in other modules should depend on `InventoryAvailability` or an exposed Named Interface. They should not import `InventoryRepository` or `DefaultInventoryAvailability`.

During review, check:

- Do consumers only use the root package or exposed Named Interfaces?
- Were implementations moved out of `internal` packages just to make tests pass?
- Are any internal classes being used directly by multiple modules?
- Do Named Interfaces contain only the stable contracts meant to be exposed?
- Does `allowedDependencies` reflect the dependencies permitted by the design?

Java's `public` modifier does not automatically turn a package into the application module's public API. Conversely, if many consumers already depend on a `public` type in the root package, changing that type may be a contract change even if the team considers it merely an internal refactor.

## 6. Evaluate Package and Module Identity Changes

Changing packages can alter imports, module detection, or default identifiers. Do not evaluate a package rename as a simple file rename.

Compare before and after refactoring:

| Attribute | Before | After | Needs Review |
|---|---|---|---|
| Base package | `com.example.shop.inventory` | `com.example.shop.stock` | Java imports and module detection |
| Module identifier | `inventory` | `inventory` or `stock` | Consumer dependency metadata |
| Display name | Inventory Management | May remain unchanged | Docs and business naming |
| Named Interface | `inventory::events` | New identifier/interface? | Consumer references |
| Public API package | `inventory` | `stock` | Source/binary compatibility |

If you need to preserve logical identity across a package rename, consider an explicit `id` on Spring Modulith versions that support it. `displayName` is only a presentation label; it does not preserve the module identifier and does not replace Java packages.

Metadata example:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.stock;
~~~

Consumers continue referencing the module identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
~~~

If the module identifier changes, review every `allowedDependencies`, Named Interface reference, test, and internal tool referencing the old name.

## 7. Evaluate Source and Binary Compatibility of Java APIs

A source-compatible change is not necessarily binary-compatible, and vice versa. Reviews must consider how consumers use the API and how artifacts are deployed.

Changes that commonly cause breaking changes:

- Deleting or changing the package of a public type.
- Renaming a public class/interface.
- Removing a method or constructor called by consumers.
- Changing parameter types, return types, or checked exceptions.
- Narrowing visibility.
- Turning an interface into a class or vice versa.
- Adding an abstract method to an interface that consumers implement themselves.
- Changing generic contracts in ways that break consumer compilation or alter semantics.

Example old API:

~~~java
public interface StockService {

    int getAvailableQuantity(String sku);
}
~~~

New API:

~~~java
public interface InventoryAvailability {

    Availability availabilityOf(Sku sku);
}
~~~

The new API may express the domain better, but deleting `StockService` immediately breaks consumers still calling `getAvailableQuantity(String)`. If consumers are compiled and deployed independently, this can also cause binary incompatibility.

An internal refactoring should only be considered non-breaking when all public signatures relied upon by consumers remain intact or have a compatible transition plan.

## 8. Preserve the Old API with a Compatibility Facade

A safe transition approach is keeping the old entry point and delegating to the new module API. For example:

~~~java
package com.example.shop.inventory;

public interface StockService {

    int getAvailableQuantity(String sku);
}
~~~

New API:

~~~java
package com.example.shop.inventory;

public interface InventoryAvailability {

    Availability availabilityOf(Sku sku);
}
~~~

Compatibility facade:

~~~java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.Availability;
import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.inventory.StockService;
import com.example.shop.inventory.Sku;
import org.springframework.stereotype.Component;

@Component
class LegacyStockServiceAdapter implements StockService {

    private final InventoryAvailability inventory;

    LegacyStockServiceAdapter(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    @Override
    public int getAvailableQuantity(String sku) {
        Availability result = inventory.availabilityOf(new Sku(sku));
        return result.availableQuantity();
    }
}
~~~

This is an illustrative example; types like `Sku` and `Availability` must be defined in the API package. Before relying on an adapter, review whether the mapping preserves the old contract:

- How are `null` or blank SKUs handled?
- Does a nonexistent SKU return `0`, `null`, or throw an exception?
- Can negative quantities appear?
- Does it distinguish available stock, reserved stock, and incoming stock?
- Are authorization and tenant context preserved?
- Did the old method guarantee any transaction or locking behavior?

A facade does not merely forward calls. It must preserve the exact observable behavior callers rely on. If an old semantic cannot be preserved, explicitly document it as a behavior change and include it in the migration plan.

## 9. Prevent Adapters from Becoming a Permanent Second API

Compatibility facades are useful during transitions, but they increase the number of entry paths. Without exit criteria, new consumers may continue using the old API.

An adapter plan needs:

| Item | Requirement |
|---|---|
| Reason for existence | Which callers cannot migrate yet? |
| Consumer owner | Which team owns migration? |
| Deprecation | When is the old API marked deprecated? |
| Telemetry | Can remaining callers still be observed? |
| Deadline | When is the exception reviewed again? |
| Exit criteria | What conditions allow deleting the facade? |

If the old API is called by multiple modules, migrate callers in batches and confirm via source search, tests, logs, or appropriate metrics. Delete the adapter only when no consumers need it and the rollback window has closed.

## 10. Evaluate Named Interfaces as Contracts

Named Interfaces allow exposing a group of subpackages intentionally. When consumers depend on this API group, the interface name becomes part of the module contract.

Example provider exposing an event API:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
~~~

Consumer declares dependency:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.order;
~~~

During review, check:

- Is the Named Interface name stable and reflective of the contract group?
- Does the exposed package contain unnecessary internal implementation?
- Do any consumers depend on subpackages outside the Named Interface?
- Would renaming the interface require updating all consumers at once?
- Can the old name be retained while introducing a new interface during transition?

Do not expose an entire package just to avoid a violation. Expose the minimal contract required for consumers.

## 11. Evaluate Event Contracts and Legacy Consumers

Cross-module events are contracts if consumers in other modules listen to them. Review events like APIs: name, payload, semantics, publication timing, ordering, and idempotency all matter.

Example current event:

~~~java
public record StockReserved(
        UUID orderId,
        String sku,
        int quantity) {
}
~~~

Refactoring wants to add `reservationId`:

~~~java
public record StockReserved(
        UUID orderId,
        String sku,
        int quantity,
        UUID reservationId) {
}
~~~

Adding a component to a record can break compilation of older consumer sources because the canonical constructor changed. With external serializers or schemas, a new required field can also prevent older consumers from deserializing the payload.

Review the options:

- Keep the old event and create a new event version if many consumers already use the contract.
- Add an optional field with a suitable default if serializers and consumers support additive evolution.
- Provide a compatible overloaded constructor for Java callers when appropriate, though do not treat that as an automatic solution for all serializers.
- Maintain consumers able to read both old and new payloads during transition.
- Stop publishing the old event only after confirming legacy consumers are no longer active.

Beyond payloads, confirm semantics:

- Does the event represent a fact that occurred or a command requesting action?
- Is the event published before or after commit?
- Can consumers receive duplicates?
- Is ordering by `orderId` or `reservationId` required?
- Do consumers have an idempotency key?
- Does changing the event alter retry or failure handling?

Renaming a field while keeping the Java type can still break JSON contracts. Changing publication timing can break behavior even when the payload is unchanged.

## 12. Evaluate HTTP and Integration Contracts

If a module provides REST endpoints or integration adapters, contracts may be used by clients outside the application.

Check:

- HTTP methods and paths.
- Request/response fields, types, nullability, and defaults.
- Status codes and error bodies.
- Authentication, authorization, and tenant context.
- Headers, pagination, sorting, and filtering.
- Idempotency keys and retry semantics.
- Timeouts, rate limits, and version negotiation.
- Published OpenAPI or schemas.

For example, changing `availableQuantity` from an integer to an object `{ "value": 10, "unit": "ITEM" }` may fit the domain better, but old clients can no longer parse it. Version the endpoint or preserve the old response via an adapter during transition.

Do not assume an internal HTTP API is not a contract. If another consumer or script calls it, it has become a real dependency that must be reviewed.

## 13. Evaluate Data Contracts and Schema Migrations

In a modular monolith, multiple modules may access the same database. Changing data ownership or schemas can break old code even when Java APIs stay unchanged.

For example:

~~~sql
-- Before refactoring
CREATE TABLE INVENTORY_STOCK (
    SKU VARCHAR(80) PRIMARY KEY,
    AVAILABLE_QUANTITY INTEGER NOT NULL
);
~~~

Refactoring wants to replace `AVAILABLE_QUANTITY` with `ON_HAND` and add `RESERVED`:

~~~sql
ALTER TABLE INVENTORY_STOCK ADD COLUMN ON_HAND INTEGER;
ALTER TABLE INVENTORY_STOCK ADD COLUMN RESERVED INTEGER;
~~~

Do not drop old columns immediately when new code deploys. During a rollout, old and new instances may temporarily run side by side.

Use expand-and-contract:

1. Expand: add new columns or tables in a way that does not break old code.
2. Backfill: copy and verify old data into the new structure.
3. Compatibility: deploy code capable of reading data during the transition.
4. Switch: migrate writers/readers on a clear schedule, ensuring one authoritative write source.
5. Reconcile: cross-check data and monitor discrepancies.
6. Contract: remove old structures only when no old code or consumer needs them.

Reviews must determine:

- Are two writers updating the same business data concurrently?
- Have transactions and locking changed?
- Is the backfill safe to re-run?
- Can the application roll back and still read the schema?
- Can migrated data be reversed, or does it require a forward-fix?
- Are any unknown consumers querying the table directly?

## 14. Evaluate Configuration Contracts

Configuration is also a contract between the application, deployment platform, and operators. A refactoring that renames properties can cause the application to silently fall back to default values without obvious errors.

Example old property:

~~~yaml
inventory:
  reservation:
    enabled: true
~~~

New property:

~~~yaml
spring:
  modulith:
    inventory:
      reservation-enabled: true
~~~

If deployment manifests still supply the old key, the new application may fail to pick up the value. Reviews must confirm:

- Is the old property still bound during the transition period?
- Are there aliases or migration warnings?
- Have default values changed?
- Are profiles, environment variables, and command-line overrides updated?
- Are secrets/config maps and deployment automation updated in sync?
- Are there logs or health indicators to detect unrecognized configuration?

Do not remove old properties in the same release if operators cannot update configs simultaneously. If keeping aliases, set a deadline and clear deprecation notices.

## 15. Evaluate Behavioral Compatibility

Many breaking changes do not show up in method signatures. A method can keep the same name and types while changing its output or side effects.

Review these factors:

| Behavior | Question to Ask |
|---|---|
| Validation | Are `null`, blank, and malformed inputs handled the same as before? |
| Return value | What is returned when data is not found? |
| Exceptions | Have exception types, error codes, or throw conditions changed? |
| Transactions | Do commit/rollback boundaries remain the same? |
| Consistency | Did results shift from synchronous to eventual consistency? |
| Ordering | Did the order of events or side effects change? |
| Idempotency | Do retries create duplicates? |
| Authorization | Are access permissions and tenant isolation preserved? |
| Side effects | Are emails, payments, or reservations triggered extra times or skipped? |
| Performance | Have latency, query counts, or lock contention changed significantly? |

For example, before refactoring `getAvailableQuantity()` returned quantity minus active reservations. After refactoring, the new implementation returns physical warehouse quantity. The signature is still `int`, yet semantics changed and could allow orders to accept more items than can be fulfilled.

This is a behavioral breaking change and must be reviewed as a business logic change.

## 16. Analyze Transactions and Consistency

When moving logic between modules, teams can unintentionally alter transaction boundaries.

Before refactoring:

~~~text
PlaceOrder transaction
  ├── save order
  ├── reserve stock
  └── commit both
~~~

After refactoring:

~~~text
PlaceOrder transaction
  ├── save order
  └── publish OrderSubmitted

Inventory listener
  └── reserve stock later
~~~

The two flows are not equivalent. If reserving stock fails after the order commits, the system needs explicit business states and a compensation process.

Review:

- Which invariants must be protected synchronously?
- Can the module API be called directly in-process to keep synchronous outcomes?
- If using events, what intermediate status is exposed to callers?
- How are consumer retries and duplicates handled?
- Is an Event Publication Registry or corresponding recovery mechanism needed?
- Are there compensating actions when later steps fail?

Do not turn a synchronous command into an asynchronous event just to reduce coupling on a diagram. Prove that the new semantics fit the business and are accepted by consumers.

## 17. Review Migration and Deprecation Plans

If a refactoring breaks an existing contract, it needs an explicit migration plan rather than just writing "update consumers."

A typical plan has these phases:

| Phase | Provider | Consumer | Criteria |
|---|---|---|---|
| 1. Compatibility | Provides new API and keeps old API | Still uses old API | Both APIs operate correctly |
| 2. Migration | Keeps adapter and tracks usage | Migrates consumers incrementally | Tests/telemetry confirm new consumers |
| 3. Deprecation | Warns on old API | No new consumers created | Owner and deadline assigned |
| 4. Removal | Deletes old API after compatibility window | All consumers migrated | Zero usage and rollback window closed |

Deprecation notices must specify:

- Which API/event/property is deprecated.
- What the replacement API is.
- How consumers need to change.
- Expected version or deployment milestone for removal.
- Who owns the migration.

Do not mark something deprecated without a replacement path. Likewise, do not delete an old API merely because source search finds no references if out-of-process clients or older artifacts may still be running.

## 18. Choose Appropriate Tests to Prove Contracts

Each contract type requires a different form of evidence.

| Test / Evidence | What It Proves |
|---|---|
| Consumer compile tests | Source API remains usable |
| Binary compatibility check | Pre-compiled consumers can link against new artifacts |
| Contract tests | Request/response or message schemas remain compatible |
| Characterization tests | Legacy behavior is preserved |
| Unit tests | Business rules inside the new module are correct |
| Integration tests | Persistence, transactions, and events work properly |
| Architecture tests | Module boundaries and dependencies are valid |
| Spring context tests | Beans and auto-configuration initialize cleanly |
| Migration tests | Schema/backfill works with both old and new code |
| End-to-end tests | Complete business flows still operate |

With Spring Modulith, architecture tests can use:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test protects module structure, but it does not prove APIs return identical results, event schemas are compatible, or database migrations are safe. Pair it with corresponding contract and behavioral tests.

## 19. Read the Diff from the Consumer's Perspective

When reviewing a pull request, do not read only modified files. Trace from consumer into provider:

1. Pick a consumer using the API.
2. Follow the consumer's imports, injections, or event subscriptions.
3. Identify the types and semantics the consumer expects.
4. Compare the old API and new API.
5. Verify whether adapters or mappings preserve the contract.
6. Check consumer and provider tests.
7. Check migration, configuration, and rollout.

For example:

~~~text
PlaceOrderService
  -> StockService.getAvailableQuantity(sku)
  -> InventoryAvailability.availabilityOf(Sku)
  -> InventoryRepository
~~~

The review must confirm that the consumer only sees exposed contracts, the adapter preserves old semantics, and the repository remains an internal detail of `inventory`.

A refactoring can make the provider cleaner while increasing coupling for consumers. Evaluate both sides of the dependency.

## 20. Evaluate Incremental Deployment Capability

A design may be valid when the entire system upgrades simultaneously yet unsafe during a rolling deployment. During rollout, old and new versions can coexist.

Review these states:

| Deployment State | Question |
|---|---|
| Old version only | Do old contracts and schemas still work? |
| Partially deployed new version | Can old and new versions interoperate? |
| All on new version | Is it safe to turn off legacy adapters? |
| Rollback to old version | Can the old version read data written by the new version? |
| After schema contraction | Are any old artifacts or jobs still needing removed structures? |

If versions are incompatible during rollout, use expand-and-contract, versioned endpoints/events, adapters, or another deployment strategy. Never assume all instances switch versions at the exact same instant.

## 21. Prepare for Rollback and Recovery

Rolling back code does not mean rolling back data or side effects.

Reviews must distinguish:

- Code rollback: Can the previous artifact be redeployed?
- Configuration rollback: Are old properties and secrets still valid?
- Schema rollback: Do old data structures still exist?
- Data rollback: Can transformed values be restored accurately?
- Event recovery: Can published events be reprocessed or compensated?
- External side effects: Can sent payments, emails, or shipments be reversed?

If an action is irreversible, a forward-fix or compensating action is needed. Do not write "roll back by redeploying the previous release" if the previous release cannot read the new schema.

## 22. Use a Compatibility Table to Review Changes

For every impacted contract, build a before/after table:

| Contract | Before Refactoring | After Refactoring | Compatible? | Action |
|---|---|---|---|---|
| Java API | `StockService.getAvailableQuantity(String)` | Keep facade, delegate to new API | Yes if behavior preserved | Keep during migration |
| Module API | `inventory` root package | `inventory` root package | Yes | No consumer changes |
| Event | `StockReserved` with 3 fields | New field added | Needs verification | Additive schema/version strategy |
| Database | `AVAILABLE_QUANTITY` | `ON_HAND`, `RESERVED` | Not automatically | Expand/backfill/switch/contract |
| Config | `inventory.reservation.enabled` | New property | No if old key dropped immediately | Alias and deprecation |
| Behavior | Quantity minus reservations | Physical quantity | No | Restore semantics or get business approval |

Do not mark anything compatible without evidence. Use statuses such as `PASS`, `CONDITIONAL`, `BREAKING`, or `UNKNOWN`, along with an owner and action.

## 23. Example Review of an Inventory Refactoring

### Proposed Change

The team wants to convert a shared `StockService` into `InventoryAvailability`, move the repository into an `internal` package, update the `StockReserved` event, and change the schema to track on-hand and reserved quantities separately.

### Initial Assessment

The proposal improves ownership: `inventory` owns logic and repositories, while `order` depends on a business API. However, the proposal simultaneously impacts Java APIs, event contracts, and database schemas.

### Review Comments

| Item | Comment | Decision |
|---|---|---|
| `InventoryAvailability` | New contract clarifies responsibility | Conditional approval on mapping semantics |
| `StockService` | Multiple consumers currently use it | Keep facade and deprecate on schedule |
| `InventoryRepository` | Moving to `internal` is the right direction | Verify no consumer imports it directly |
| `StockReserved` | Adding a field may affect record constructor and serializers | Needs compatibility tests or versioning |
| Inventory schema | Renaming columns at once could break old instances | Require expand-and-contract |
| Reservation behavior | May alter available quantity calculation | Needs characterization and business approval |
| `allowedDependencies` | Consumers must depend on module API | Check architecture tests |

### Conditions Before Approval

1. Inventory of consumers for `StockService` and `StockReserved` exists.
2. Facade preserves old methods and old semantics.
3. Legacy event consumers can read payloads during transition.
4. Old schema remains intact until old versions stop running.
5. Tests cover available quantity, reservations, and rollbacks.
6. `ApplicationModules.verify()` confirms new dependencies respect module boundaries.
7. Telemetry or other evidence confirms no callers still use the facade.

A review can approve creating the module API while requesting revisions on the event/schema changes before rollout. You do not have to approve or reject the entire refactoring as an indivisible block.

## 24. Signs Requiring Changes

| Sign in Proposal | Why Review Must Pause |
|---|---|
| Deleting public API without listing consumers | Unknown who will break |
| Moving class to `internal` while consumers still import it | Module boundary not actually migrated |
| Changing record/event fields without checking consumers | May break source or wire contracts |
| Switching transaction to async without documenting intermediate states | Business behavior may shift |
| Dropping columns before all old versions stop running | Rolling deployment may fail |
| Renaming properties without updating deployment config | Application may run with unintended defaults |
| Adapter lacks exit criteria | Old API may survive forever |
| Unit tests only, no contract/integration tests | Insufficient evidence of compatibility |
| Rollback plan just says deploy previous version | Does not prove schema and data compatibility |
| Setting module to `OPEN` to silence violations | May hide exposing implementation unnecessarily |

## 25. Design Review Comment Templates

A good comment states location, impact, required evidence, and acceptance criteria.

Example:

~~~text
Finding: Breaking change in event contract

Current state:
StockReserved is currently consumed by order and reporting.
Refactoring adds reservationId to the record and changes the canonical constructor.

Impact:
Consumers compiled from old sources may fail to recompile.
Consumers running older serializers/schemas may fail to read new payloads.

Required action:
Keep the old contract during transition or publish a new event version.
Add contract tests proving old and new consumers can read payloads during rollout.

Closure criteria:
All consumers migrated, no active subscribers using the old event,
and a plan exists to stop publishing the old event.
~~~

Another example:

~~~text
Finding: Internal package not yet encapsulated

Current state:
order.internal.PlaceOrderService imports inventory.internal.InventoryRepository.

Impact:
order depends directly on inventory's persistence implementation.

Required action:
Consumer calls InventoryAvailability in the API package or exposed Named Interface.
Repository stays inside inventory.internal.

Closure criteria:
Architecture tests pass and zero imports to inventory.internal
remain from the order module.
~~~

Avoid generic comments like "ensure backward compatibility." Specify which contract, which consumers, which kind of incompatibility, and which tests will prove resolution.

## 26. Reaching a Review Decision

Four statuses can be used:

| Decision | When to Use |
|---|---|
| Approve | No breaking changes outside accepted scope; sufficient evidence |
| Approve with conditions | Design is sound but explicit conditions remain before rollout or removal |
| Request changes | Unresolved risks or missing critical evidence |
| Reject | Approach breaks contracts/invariants with no viable migration path |

When approving with conditions, state which conditions must finish before merge, before deploy, or before removing the old API. Never leave a critical operational condition buried in a comment without an owner.

## 27. Design Review Checklist

### Scope and Consumers

- [ ] Refactoring goal is specifically described.
- [ ] Direct and indirect consumers are listed.
- [ ] Batch jobs, schedulers, integrations, and external clients are considered.
- [ ] Current contracts are documented prior to change.

### Module Boundaries and APIs

- [ ] Public APIs and internal implementations are distinguished.
- [ ] Consumers only access exposed API packages or Named Interfaces.
- [ ] `allowedDependencies` accurately reflects dependencies.
- [ ] Module identifiers and package renames are evaluated separately.
- [ ] Modules are not opened or packages widened solely to make tests pass.

### Compatibility

- [ ] Source and binary compatibility have been evaluated.
- [ ] Behavioral contracts are compared before/after.
- [ ] Event, HTTP, and message schemas are checked.
- [ ] Database and configuration contracts are checked.
- [ ] Transactions, consistency, ordering, and idempotency are not altered unintentionally.

### Migration and Operations

- [ ] Adapters/facades exist when needed to preserve old consumers.
- [ ] Deprecation, owner, deadline, and exit criteria are defined.
- [ ] Schema migrations support old and new versions coexisting.
- [ ] Rollout and rollback plans exist for code, config, and data.
- [ ] Metrics/logs exist to confirm consumers have migrated.

### Evidence

- [ ] Appropriate compile/consumer compatibility tests exist.
- [ ] Appropriate contract and characterization tests exist.
- [ ] Appropriate integration/context tests exist.
- [ ] `ApplicationModules.verify()` protects module structure.
- [ ] Generated docs and dependency graphs reflect the new design.

## 28. Reusable Review Report Template

~~~markdown
# Design Review: <Refactoring Name>

## Objective
<Architectural problem and desired outcome>

## Scope
- Provider/module:
- Consumers:
- Affected APIs/packages/events/data/config:

## Before and After Contracts
| Contract | Before | After | Compatibility | Evidence |
|---|---|---|---|---|

## Findings
| Severity | Finding | Impact | Required action | Owner |
|---|---|---|---|---|

## Migration plan
1. Compatibility phase:
2. Consumer migration:
3. Deprecation:
4. Removal:

## Verification
- Compile/consumer tests:
- Contract/behavior tests:
- Architecture tests:
- Integration/data tests:
- Rollout/rollback:

## Decision
<Approve / Approve with conditions / Request changes / Reject>

## Conditions and exit criteria
<Conditions, owner, deadline, and closure evidence>
~~~

## 29. Conclusion

Reviewing a refactoring without breaking contracts starts with consumers and the commitments those consumers depend on. Classify source/binary API, behavioral, module boundary, event, HTTP, data, configuration, and operational contracts; then evaluate each change by real impact rather than merely whether code compiles.

Spring Modulith clarifies API packages, Named Interfaces, and inter-module dependencies, but architecture verification only proves structural rules. Protecting contracts requires adding characterization, consumer/contract, integration, and migration tests. When breaking changes exist, maintain adapters or versioned contracts during transition, migrate consumers in phases, and remove legacy APIs only with evidence of zero remaining usage. A good design review concludes with a clear decision, actionable findings, owners, rollout conditions, and exit criteria.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Martin Fowler — Branch By Abstraction](https://martinfowler.com/bliki/BranchByAbstraction.html)
- [Martin Fowler — Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html)
- [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html)
