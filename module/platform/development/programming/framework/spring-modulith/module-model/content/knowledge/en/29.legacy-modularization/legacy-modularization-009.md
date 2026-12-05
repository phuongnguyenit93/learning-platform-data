# Keeping the System Running at Every Step

Modularizing a legacy system requires improving architectural boundaries while preserving business availability. If you move packages in bulk, change APIs, split data, and alter execution flows all at once, the development team struggles to pinpoint which change caused a failure and cannot easily recover if deployment fails. The safer approach is breaking the process into small steps, where each step can be tested, reviewed, deployed, and rolled back independently.

Spring Modulith supports this approach by modeling application modules directly inside a single Spring Boot application. The team can start from the current codebase, define one business-meaningful boundary, expose the module's API, migrate callers one by one to the new API, and gradually protect dependencies with architecture checks. The application keeps running as a single deployment unit while its internal structure improves step by step.

In SPRING_MODULITH_MODULE_MODEL, the goal is to keep the system operational throughout the transition: maintain contracts currently in use, shift ownership one capability at a time, verify data and behavior at every step, and prepare a fallback path before deploying.

## 1. Principles of incremental migration

A good modularization step produces a clearly scoped change and never leaves the system in a half-finished state after deployment. Each step should answer four questions:

1. **What behavior changes?** Identify the capability or dependency being moved.
2. **Which contract is preserved?** How will legacy callers continue working?
3. **What proves this step is safe?** Select tests, metrics, and acceptance criteria.
4. **How do we revert if something breaks?** Define how to roll back code, configuration, and data.

Key principles:

- Migrate a business slice with clear inputs and outputs instead of moving hundreds of classes across packages.
- Keep legacy APIs operational while callers migrate gradually.
- Have only one writer responsible for persisting data for a business domain at any given time.
- Every step must remain buildable, testable, and deployable.
- Put architecture checks in CI so invalid dependencies do not creep back in.
- Measure actual behavior using logs, metrics, and traces instead of relying solely on green tests.

## 2. Starting with an observable baseline

Before changing structure, understand the current state. Legacy systems often hide dependencies via static utilities, shared tables, internal events, batch jobs, or Spring configuration. Reading the package tree alone is not enough to understand full business flows.

Establish a baseline for the selected capability:

| Area | What to record |
|---|---|
| Business flow | Which request/job triggers it, processing steps, and final outcome |
| Callers | Controllers, services, batch jobs, schedulers, or calling modules |
| Data | Tables read/written, transaction boundaries, and business locks |
| Contracts | Methods, DTOs, exceptions, events, and responses used by callers |
| External side effects | Emails, payments, brokers, files, or partner APIs |
| Operations | Error rates, latency, throughput, and logs to monitor |
| Tests | Existing unit tests, integration tests, contract tests, and sample data |

If the system lacks tests, write characterization tests for current behavior before refactoring. These tests capture the results the system currently produces, including undocumented legacy rules. Afterward, the team can change internal structure while knowing which behaviors must be preserved.

Do not try to document the entire system before starting. Just build enough of a baseline to control the slice being moved and the flows it might affect.

## 3. Picking a small business slice

You do not have to start with the largest module or the one with the most classes. Choose a capability with relatively clear boundaries, few callers, or where a compatibility adapter is straightforward.

For example, an e-commerce system has these areas:

~~~text
legacy application
├── customer
├── inventory
├── order
├── payment
├── reporting
└── shared
~~~

You might choose inventory checks first if:

- Inventory rules can be described independently.
- Callers can use a small contract.
- Tests exist to verify available quantity and stock reservations.
- Ownership of inventory data can be established clearly.
- Migration does not require changing the entire order-placement workflow simultaneously.

Assess the risk of the slice:

| Factor | Lower risk when |
|---|---|
| Caller count | Few callers, or callers can migrate one at a time |
| Contract | Small API with clear inputs and outputs |
| Data | One module can be designated as the write owner |
| External side effects | Few side effects or idempotent operations |
| Rollback | Can revert to the legacy implementation without data loss |
| Observability | Metrics exist to compare before and after |

Picking a small slice does not mean picking a random class. The unit of migration should be a business capability complete enough to verify end-to-end behavior.

## 4. Creating module boundaries without moving all callers yet

Once a capability is chosen, create the module's root package and define the minimal API callers need. In Spring Modulith, the root package of an application module is the default API package; unexposed subpackages remain internal when the module is closed.

For example:

~~~text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryAvailability.java
│   ├── InventoryManagement.java
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
└── legacy
    └── LegacyStockService.java
~~~

The module API:

~~~java
package com.example.shop.inventory;

public interface InventoryAvailability {

    int availableQuantity(String sku);
}
~~~

The implementation:

~~~java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryAvailability implements InventoryAvailability {

    private final InventoryRepository repository;

    DefaultInventoryAvailability(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public int availableQuantity(String sku) {
        return repository.availableQuantity(sku);
    }
}
~~~

The implementation can reside in the `internal` package. Callers only see the `InventoryAvailability` interface. The repository and data querying strategy remain under the `inventory` module's control.

You do not need to move every related class in the first step. You can place facades and interfaces at the new boundary, then migrate implementations or callers piece by piece in subsequent steps.

## 5. Preserving legacy APIs with a compatibility facade

One way to keep the system running continuously is keeping old entry points alive during the transition. The legacy facade receives requests as before but delegates to the new module API.

Example of a legacy service used by many callers:

~~~java
package com.example.shop.legacy;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
public class LegacyStockService {

    private final InventoryAvailability inventory;

    public LegacyStockService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    public int getAvailableQuantity(String sku) {
        return inventory.availableQuantity(sku);
    }
}
~~~

Existing callers continue calling `LegacyStockService`. New callers can depend directly on `InventoryAvailability`. This lets the team migrate callers incrementally without changing the entire system in a single release.

A compatibility facade must preserve the characteristics callers rely on:

- Method signatures and return data types.
- Validation rules and input normalization behavior.
- Exceptions or error codes meaningful to callers.
- Transaction semantics if callers depend on the active transaction.
- Security and authorization rules.
- Published side effects and execution order.

If the legacy API returns a legacy type, the facade can convert between the legacy type and the new API. Keep that mapping inside the adapter/facade rather than pulling legacy types into the new module if those types do not belong to the stable business contract.

## 6. Migrating callers in small batches

Once the facade and module API are running, migrate callers group by group:

~~~mermaid
flowchart TD
    A["Caller A"] --> L["Legacy facade"]
    B["Caller B"] --> L
    C["Caller C"] --> L
    L --> I["Inventory API"]
    D["New caller"] --> I
    A2["Caller A after migration"] --> I
~~~

A practical sequence to follow:

1. Keep all existing callers routing through the legacy facade.
2. Migrate one low-risk caller to the new module API.
3. Run tests and observe that caller's results.
4. Migrate the next caller once the previous step stabilizes.
5. Monitor metrics to confirm legacy and new flows yield identical outcomes.
6. Once no callers use the facade, mark it deprecated and schedule removal.

Do not delete the facade right after migrating the first caller. Confirm no hidden callers—such as scheduled jobs, batches, integration adapters, or test fixtures—still depend on the legacy API.

If using feature flags to shift traffic, the flag should choose a single implementation per request. Avoid calling both implementations and persisting the same business operation twice just to compare results.

## 7. Shifting data ownership under the single-writer principle

Legacy monoliths often allow multiple services to access the same table. When modularizing, decide which module owns the data and is responsible for protecting invariants.

Example before refactoring:

~~~text
OrderService       ─┐
ReportingService   ├──> INVENTORY_STOCK table
LegacyStockService ─┘
~~~

After designating `inventory` as the owner:

~~~text
Order module      ──> Inventory API ──> Inventory repository ──> STOCK
Reporting module  ──> Exposed Read API/projection
~~~

Other modules should stop updating tables owned by `inventory` directly. For read needs, provide an appropriate read API or projection. For state changes, invoke the owning module's capability or send a command following the agreed contract.

### Avoiding dual writes

Do not let legacy and new implementations both write the same business operation to two places without explicit synchronization. Dual writes easily cause state drift when one write succeeds and the other fails.

When schema or data migration is required, use the expand-and-contract pattern:

1. Expand the schema in a backward-compatible way.
2. Deploy code capable of reading both old and new schemas during the transition if needed.
3. Backfill data using an idempotent, safely re-runnable job.
4. Switch read paths to the new source and compare results.
5. Transfer write ownership to the new module at a controlled cutover point.
6. Monitor discrepancies and preserve a rollback path during the validation window.
7. Remove old columns, tables, or legacy code only after no consumers need them.

Expand-and-contract example:

~~~mermaid
flowchart LR
    A["Legacy schema"] --> B["Expand: add new structure"]
    B --> C["Backfill and verify data"]
    C --> D["Switch readers/writers"]
    D --> E["Monitor and validate"]
    E --> F["Contract: remove legacy structure"]
~~~

Do not drop the legacy schema in the same release that switches the writer. Keep a compatibility window so you can revert if data or behavioral anomalies surface.

## 8. Keeping transaction boundaries clear

Modularization can inadvertently alter transaction semantics. For example, previously `OrderService` and `InventoryRepository` participated in the same transaction; after refactoring, one module calls another API or handles an event asynchronously. Rollback behavior may change as a result.

Before migrating, answer:

- Which operations must commit or roll back together?
- Are there invariants that must be protected within the same transaction?
- Do callers rely on data just written within the active transaction?
- Does switching to events turn the response into eventual consistency?
- If a downstream step fails, how is business state recovered or compensated?

If two operations need a synchronous result to decide the current business step, a direct API call inside the same application may be more appropriate. Do not use events merely to hide a visible dependency arrow in a diagram.

If side effects can happen after commit, application events and `@ApplicationModuleListener` can decouple consumers from the publisher. In that case, consumers must handle duplicate deliveries safely, and the team needs publication monitoring if recovery is a business requirement.

## 9. Using events for independent reactions, not to replace commands

Events are useful when a module wants to announce a fact that happened without needing to know specific consumers. For example, after an order is recorded, `notification` can send an email and `analytics` can update metrics.

~~~java
public record OrderSubmitted(
        UUID orderId,
        UUID customerId,
        Instant submittedAt) {
}
~~~

Publisher:

~~~java
events.publishEvent(new OrderSubmitted(
        order.getId(),
        order.getCustomerId(),
        Instant.now()));
~~~

Consumer:

~~~java
@Component
class OrderNotificationListener {

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        // Send notification after the publisher transaction commits.
    }
}
~~~

Do not use an `OrderSubmitted` event to ask `inventory` to reserve stock if the publisher needs immediate confirmation that stock was reserved before confirming the order. In that scenario, invoke an API/command and receive the result; only after stock reservation succeeds should `StockReserved` be published.

Keep event contracts in the API package or an exposed Named Interface. Consumers must not import events from the publisher's internal package.

## 10. Adding architecture checks after each step

Once a module boundary is modeled, add an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Run this test in CI to catch:

- Dependency cycles between modules.
- Consumers accessing unexposed internal packages.
- Direct dependencies outside `allowedDependencies`.
- Misreferenced Named Interfaces or module identifiers.

Do not wait until the entire system is migrated before adding verification. Once a boundary is established, protect it immediately so subsequent changes do not erode it.

If legacy code cannot yet satisfy every rule, choose a verifiable migration scope and record explicit time-bound exceptions. Avoid excluding huge packages just to turn tests green while leaving the newly modularized portion unprotected.

## 11. Testing across layers

A migration step should be considered complete only when the right layers of tests confirm behavior.

| Test layer | What to verify |
|---|---|
| Unit tests | Business rules inside the new module |
| Characterization tests | Behavioral compatibility with the legacy implementation |
| Contract/API tests | Signatures, responses, exceptions, and validations did not change unintentionally |
| Repository/integration tests | Queries, transactions, and persisted data are accurate |
| Architecture tests | Dependencies, encapsulation, and module boundaries are valid |
| Spring context tests | Beans are registered and injected properly after package moves |
| End-to-end tests | Complete user journeys or business workflows |
| Migration/data tests | Backfills, reconciliation, and schema transitions are accurate |

You do not need to run an entire heavy test suite after every tiny edit if the pipeline has well-tiered test stages. However, before releasing a slice affecting data or contracts, run all tests protecting the affected flows.

## 12. Observing the system during transition

Tests verify expected scenarios. Production telemetry uncovers differences under real load and real data.

Monitor:

- Request counts through the legacy facade and the new module API.
- Error rates broken down by caller and by implementation.
- p50/p95/p99 latency of the migrated capability.
- Retry counts or listener errors when events are used.
- Counts of processed, reserved, or updated records.
- Discrepancies between legacy and new read results during reconciliation.
- Database locks, deadlocks, and transaction durations.
- Logs carrying correlation IDs to trace a business flow across modules.

Set acceptance thresholds before shifting traffic. For example, do not exceed the agreed error rate threshold or breach the endpoint's latency budget. Do not look only at aggregate error rates; a low-traffic caller could be failing 100% while being masked by high traffic from another caller.

## 13. Preparing rollback before deploying

Rollback must be designed before starting the migration, not invented after a deployment fails.

A step is rollback-ready when:

- The legacy API still works or has a compatibility adapter.
- The new schema remains compatible with legacy code during the rollback window.
- Data needed by the legacy implementation has not been deleted.
- There are no two competing writers.
- Event consumers are idempotent and can process remaining publications.
- Feature flags can route traffic back to a known-working path.

### Distinguishing code rollback from data rollback

Code can usually revert to a previous artifact. Data written under a new schema may not be trivially reversible. Therefore:

- Prefer backward-compatible migrations.
- Do not drop legacy columns/tables right when switching readers.
- When irreversible data transformations exist, prepare forward-fix or compensating actions instead of assuming database rollback is safe.
- Record schema versions and application versions in deployment records.

A feature flag only switches execution paths. It does not automatically repair corrupted data or undo external side effects already dispatched.

## 14. Example roadmap for the inventory module

Suppose inventory is handled by legacy services and multiple modules access the `STOCK` table directly.

| Step | Change | Completion criteria |
|---|---|---|
| 1. Baseline | Document callers, queries, invariants, and metrics | Characterization tests and pre-migration metrics exist |
| 2. API | Create `InventoryAvailability` in the root package | Small contract, covered by tests |
| 3. Adapter | `LegacyStockService` delegates to the new API | Legacy callers keep running |
| 4. Implementation | Place implementation and repository in `inventory.internal` | New module owns logic |
| 5. Caller migration | Migrate callers one by one to `InventoryAvailability` | Caller tests and metrics meet thresholds |
| 6. Data ownership | Stop writing `STOCK` from modules outside `inventory` | `inventory` is the sole writer |
| 7. Verification | Add `ApplicationModules.verify()` to CI | Zero violations within migrated scope |
| 8. Cleanup | Remove legacy facade once no callers remain | Search, telemetry, and tests confirm zero usage |

Each step can span one or more pull requests, yet every release must keep the system in a consistent state. If a step requires multiple deployments, define which intermediate state remains compatible with both prior and subsequent versions.

## 15. Migration approaches that easily disrupt the system

| Practice | Risk | Alternative |
|---|---|---|
| Moving all packages and changing APIs in one release | Hard to isolate failures, breaks legacy callers | Build APIs and compatibility facades first |
| Deleting the facade right after migrating one caller | Hidden callers or batch jobs may still use the old API | Migrate callers one by one, observe, then delete |
| Letting both legacy and new implementations write | Data drift or duplicate side effects | Designate a single writer and cut over ownership deliberately |
| Dropping legacy schema right after backfill | Code rollback may no longer be compatible | Use expand-and-contract and preserve a compatibility window |
| Using events for commands needing immediate results | Business flow unintentionally becomes eventual consistency | Call an API/command and receive the result |
| Skipping characterization tests | Refactoring alters legacy behavior unnoticed | Capture existing behavior before restructuring |
| Checking only startup | Fails to catch business or data discrepancies | Combine architecture, integration, and end-to-end tests |
| Opening all modules as `OPEN` to silence errors | Internal packages become widely exposed | Selectively expose API packages or Named Interfaces |
| Rolling back code without considering data | Old code cannot read new schema/data | Design backward compatibility and a data recovery plan |

## 16. When is a modularization step considered done?

A step is not done just because code was moved to a new package. Define concrete acceptance criteria:

- Business behavior remains faithful to the agreed contract.
- Legacy callers remain supported or have all migrated with evidence.
- The new module owns logic and data within the chosen scope.
- No unintended direct dependencies remain in the migrated slice.
- Architecture tests protect the new boundary.
- Context and integration tests confirm beans, transactions, and persistence work.
- Metrics stay within agreed error and latency budgets.
- Code/config can be rolled back without losing data or causing duplicate side effects.
- Module documentation and dependency diagrams reflect the current structure.

If callers still use the legacy facade, the module-creation step can still be complete; removing the facade is a separate step with its own completion criteria.

## 17. Repeatable workflow for each slice

You can apply the following loop for each capability:

1. **Survey:** identify owners, callers, data, contracts, and side effects.
2. **Measure baseline:** add tests and metrics for current behavior.
3. **Establish boundary:** place the API in the root package or a Named Interface.
4. **Adapter:** keep legacy entry points and delegate to the new module.
5. **Move implementation:** move logic, repositories, and policies incrementally.
6. **Migrate callers:** update each consumer and confirm with tests.
7. **Transfer data ownership:** enforce single-writer and compatible schemas.
8. **Protect dependencies:** add `allowedDependencies` and `ApplicationModules.verify()`.
9. **Deploy/observe:** roll out incrementally, monitoring metrics and logs.
10. **Clean up legacy:** remove legacy facades, code, and schemas only after zero callers remain and the rollback window has closed.

Repeat this loop for the next module. After each slice, update the dependency map so the team sees remaining coupling and picks the next step based on real evidence.

## 18. Checklist for keeping the system running during modularization

- [ ] Baseline exists for behavior, callers, data, and metrics of the selected capability.
- [ ] Slice has a clear business boundary and is small enough to review.
- [ ] New module API expresses capability rather than exposing implementation.
- [ ] Facade/adapter preserves legacy contracts while callers are still migrating.
- [ ] Callers migrate in groups with verification after each transition.
- [ ] A single module owns data writes for the capability at any given time.
- [ ] No uncontrolled dual writes exist.
- [ ] Schema migrations are backward-compatible.
- [ ] Transaction boundaries and consistency semantics are clearly defined.
- [ ] Events are used only for facts that happened and independent consumers.
- [ ] Architecture tests protect dependencies and encapsulation.
- [ ] Integration/context tests confirm runtime data and bean wiring.
- [ ] Metrics, logs, and correlation IDs are sufficient to detect faults.
- [ ] Rollback plan exists for code, configuration, and data.
- [ ] Legacy facades/schemas are removed only after evidence of zero usage.

## 19. Conclusion

Keeping the system running at every step is a core requirement when modularizing legacy applications. Start with an observable baseline, pick one business capability, create a clear module API, and keep a compatibility facade so legacy callers keep working. Then shift implementations, callers, and data ownership in independently testable and deployable increments.

Do not let two modules write the same business domain, do not alter transaction semantics unintentionally, and do not use events to replace commands requiring immediate results. Every step needs architecture tests, integration tests, metrics, and a rollback plan. Once a boundary stabilizes, use `ApplicationModules.verify()` to protect it in CI; delete legacy adapters and schemas only after confirming zero remaining callers. This transition approach keeps the application serving users while its internals gradually evolve into a modular monolith with clear boundaries.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Martin Fowler — Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html)
- [Martin Fowler — Branch By Abstraction](https://martinfowler.com/bliki/BranchByAbstraction.html)
