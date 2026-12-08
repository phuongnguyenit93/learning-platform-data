# Incremental Refactoring, Explicit Architectural Exceptions, and Transition Paths

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Existing System Refactoring** chapter. The module teaches software organization using layered architecture, where presentation handles external communication, application orchestrates use cases, business/domain enforces rules, and data access/infrastructure interacts with databases or external systems. In a system that has been operating for years, these responsibilities are often not clearly separated or have become mixed through repeated feature additions.

Refactoring an existing system requires a controllable transition path. It is not always possible to halt development to rewrite the entire application. Instead, a team can improve parts incrementally, maintain releasability, and explicitly document remaining architectural exceptions. Each step needs a clear goal, verification evidence, and criteria to proceed or roll back.

## 1. Why is incremental refactoring necessary?

A long-running application may contain controllers querying the database directly, services doing both orchestration and rule calculation, JPA entities returned straight from APIs, or multiple modules depending on a shared package. These structures may already work and serve users; changing everything at once creates new risks.

Incremental refactoring fits when:

- The system must continue shipping features during improvement.
- High-risk areas must be protected first.
- Not all legacy behaviors are fully understood yet.
- Data and external integrations cannot be migrated all at once.
- Multiple teams own different parts of the codebase.
- Compatibility must be maintained with APIs, messages, or workflows currently in use.

The goal of each step does not have to be reaching the target architecture immediately. You can start by establishing a boundary for a single use case, isolating data access, or protecting a duplicated rule. Then the team migrates related flows once sufficient understanding and tests are in place.

Refactoring, strictly speaking, changes internal structure while preserving observable behavior. A change that simultaneously alters business rules or API contracts is a broader functional/design change; it may still be necessary, but it must be evaluated and released as a user-impacting change.

## 2. Assessing the current state before choosing a starting point

Do not pick a refactoring target just because a package has an ugly name. Understand actual flows, consumers, and the consequences of making a wrong change.

### 2.1. Mapping a business flow

For example, an order-viewing flow might currently follow this path:

```text
HTTP Controller
   |
   +--> JPA Repository
   |
   +--> Inline total calculation and status checks
   |
   +--> Return OrderEntity directly as JSON
   |
   v
Database
```

This flow may be mixing several responsibilities:

- The controller knows storage structure and queries.
- Total calculation rules live outside the business model.
- The API depends on ORM entities and relationships.
- It is hard to invoke the same behavior from background tasks or message consumers.
- Testing the controller may require a real database just to verify a simple rule.

Before modifying code, record the call flow, inputs/outputs, side effects, transactions, and dependent systems. Use traces, logs, existing tests, and discussions with operators to uncover behaviors not fully visible in source code.

### 2.2. Identifying risks and value

Each area can be evaluated against criteria such as:

| Criterion | Question to answer |
|---|---|
| Business impact | If broken, does it affect money, data, permissions, or core operations? |
| Change frequency | Does this area frequently receive new requirements? |
| Dependency level | How many modules, APIs, or teams rely on it? |
| Testability | Are there enough tests to detect changed behavior? |
| Isolability | Can an adapter or façade be placed for incremental migration? |
| Migration cost | Does it require data migrations, API changes, or multi-team coordination? |

An area that changes often, has frequent bugs, and can be cleanly isolated is typically a strong candidate. A rarely changing module with critical data and sparse tests may need characterization tests first before refactoring.

You do not need exact numeric scores for every criterion. The purpose is to clarify why a starting point is chosen and avoid modifying an area simply because it is easy to rename.

## 3. Creating a transition path with small boundaries

A common improvement technique is placing a new boundary in front of legacy code, then migrating responsibilities across that boundary gradually. The boundary may be an application service, interface, façade, adapter, or module API depending on the problem being solved.

In an initial example, the controller calls a repository directly and computes the total itself:

```java
@RestController
@RequestMapping("/orders")
class LegacyOrderController {
    private final SpringDataOrderRepository repository;

    LegacyOrderController(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    OrderResponse get(@PathVariable UUID id) {
        OrderJpaEntity entity = repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        BigDecimal total = entity.getLines().stream()
                .map(line -> line.getUnitPrice()
                        .multiply(BigDecimal.valueOf(line.getQuantity())))
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new OrderResponse(entity.getId(), total);
    }
}
```

A transition step can move reading and calculation into an application service while keeping the endpoint and response unchanged:

```java
@Service
class GetOrderService {
    private final OrderRepository orders;

    GetOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderSummary get(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        return new OrderSummary(order.id(), order.total());
    }
}
```

After the change, the controller only translates HTTP and invokes the use case:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final GetOrderService getOrder;

    OrderController(GetOrderService getOrder) {
        this.getOrder = getOrder;
    }

    @GetMapping("/{id}")
    OrderResponse get(@PathVariable UUID id) {
        OrderSummary summary = getOrder.get(new OrderId(id));
        return new OrderResponse(summary.id().value(), summary.total());
    }
}
```

This example illustrates the transitional structure; `OrderRepository` and `Order` types can be introduced gradually. In the first step, the repository adapter may still wrap the legacy entity internally. Once tests and boundaries stabilize, the team can decide whether separating persistence entities from domain models brings enough value.

Crucially, the HTTP contract does not have to change in the same refactoring. Internal organization can evolve first while keeping paths, status codes, and responses intact to minimize impact on external parties.

## 4. Choosing the right transition technique

No single technique fits every system. Pick a transition mechanism suited to the existing dependency structure.

### 4.1. Façade or application service

A façade provides a stable entry point for a group of legacy operations. An application service expresses a use case and orchestrates the required steps. Placing a new layer in front of a legacy subsystem shields new callers from internal structure.

This technique helps when many controllers or modules call multiple legacy components directly. Instead of modifying all callers at once, migrate callers one by one to the façade and gradually narrow the old API.

Do not let the façade become a permanent pass-through class holding everything. Once responsibilities finish moving, either keep the façade as a meaningful contract or remove it if it no longer adds value.

### 4.2. Adapter

An adapter translates between a new contract and an old API. For example, an application service requires `OrderRepository`, while the existing system only provides `LegacyOrderDao`. An adapter implements the new contract by delegating to the old DAO and transforming data.

```java
class LegacyOrderRepositoryAdapter implements OrderRepository {
    private final LegacyOrderDao legacyDao;
    private final LegacyOrderMapper mapper;

    LegacyOrderRepositoryAdapter(
            LegacyOrderDao legacyDao,
            LegacyOrderMapper mapper) {
        this.legacyDao = legacyDao;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return legacyDao.find(id.value())
                .map(mapper::toDomain);
    }
}
```

Adapters let new code depend on the contract it needs while isolating legacy details. When replacing the old DAO with a new implementation, Application does not necessarily have to change.

### 4.3. Strangler pattern

The Strangler pattern gradually shifts functionality from an old system to a new one. A routing layer, gateway, or façade decides which requests go to the legacy path and which go to the new path.

Example:

```text
Client
  |
  v
API Gateway / Routing Facade
  |
  +----> Legacy path: unmigrated functionality
  |
  +----> New path: replaced use cases
                  |
                  v
             Application
                  |
             Domain / Ports
                  |
             Adapters
```

This suits cases where functionality can be partitioned by endpoint, use case, tenant, or user segment. Define clear routing criteria, monitor traffic, and establish criteria for retiring the legacy path.

Do not randomly route write operations across two implementations updating the same data without consistency guarantees. Parallel execution to compare results should be limited to read paths or environments where side effects are controlled.

### 4.4. Branch by abstraction

When multiple callers depend directly on a concrete implementation, introduce an abstraction in between first, migrate callers to the abstraction step by step, and then swap the old implementation behind the abstraction for the new one.

For example, many classes directly call `LegacyPricingClient`. The team creates a `PricingGateway` interface, writes an adapter using the legacy client, migrates callers to the interface, and finally replaces the adapter with the new client once verified.

This technique reduces simultaneous edits and enables swapping implementations without changing all callers in one shot. However, the abstraction must express a genuinely stable contract; do not introduce interfaces purely to add another naming indirection.

## 5. Making architectural exceptions explicit

During a transition, cases that do not yet conform to the target architecture will exist. For example:

- A legacy controller still queries a repository directly.
- A new module temporarily calls a legacy adapter because data migration is incomplete.
- A shared module is still referenced by several areas while the team splits APIs.
- A legacy flow must keep JPA entities for compatibility with current schemas or batch jobs.

An exception is not automatically a bug that must be fixed immediately. Problems arise when exceptions are invisible, lack an owner, or have no exit condition—causing "temporary" setups to become the permanent default.

### 5.1. What an exception record should contain

An architectural exception entry should document:

| Field | Content |
|---|---|
| ID | Unique reference ID or link to an issue/ADR |
| Scope | Specific module, package, class, or dependency |
| Rule excepted | Which architectural rule is currently not satisfied |
| Reason | Technical constraint, compatibility need, or business priority |
| Risk | Potential impact and blast radius |
| Controls | Tests, adapters, logging, access restrictions, or usage limits |
| Owner / owning team | Who is responsible for tracking it |
| Exit condition | What must finish to remove the exception |
| Review date | Date or release milestone for re-evaluation |

Example:

```text
ID: ARCH-EX-014
Scope: legacy-order.web.OrderController
Rule: Presentation must not access Spring Data repositories directly
Reason: Endpoint serves legacy clients; reliable contract tests not yet in place
Risk: Controller depends on schema and may trigger unintended queries
Controls: Preserve current response; add characterization tests for the endpoint
Owner: Order Team
Exit condition: Endpoint calls GetOrderUseCase and repositories are accessed only via adapters
Review by: Upon completing migration of the Order read flow
```

This is an illustrative example. Review milestones should tie to verifiable events rather than vague notes like "fix later."

### 5.2. Exceptions must be narrow and bounded

A good exception opens only the minimum necessary scope. Allowing one specific controller to access one repository during an explicit transition is far easier to manage than allowing the entire web package to access every persistence package.

Do not use exceptions to bypass entire architectural rules. If many similar exceptions accumulate, consider updating the target architecture or creating an official adapter/contract. The original target architecture may not fit reality and may need deliberate adjustment.

### 5.3. Time-bound exceptions and removal criteria

Every exception needs an owner and a review checkpoint. A checkpoint can be a specific date, a release, or a condition such as "once all callers move to the new interface." At that milestone, the team must make one of three decisions:

- Remove the exception because the transition is complete.
- Renew it with updated rationale and controls.
- Accept the exception as a long-term architectural decision and revise the corresponding rule.

Do not let expired exceptions break the build automatically if the team lacks a process to handle them—but also do not ignore expiration warnings forever. Verification tools can report overdue exceptions for review.

## 6. Turning exceptions into verifiable rules

Documenting exceptions helps humans understand why; architecture tests prevent exception scopes from spreading.

For example, with ArchUnit, you can forbid the web package from accessing persistence while temporarily exempting one specific class:

```java
@AnalyzeClasses(packages = "com.example")
class LayerRulesTest {
    @ArchTest
    static final ArchRule webMustNotDependOnPersistence =
            noClasses()
                .that().resideInAPackage("..web..")
                .and().doNotHaveFullyQualifiedName(
                        "com.example.legacy.web.LegacyOrderController")
                .should().dependOnClassesThat()
                .resideInAPackage("..persistence..");
}
```

This example only illustrates narrowing an exception in tests. Package names must match your project. Link the exception in code reviews or ADRs so readers know why the class is exempted and what the removal condition is.

When the transition finishes, remove the exception from tests alongside removing the old dependency. Deleting the exemption or editing tests without removing the dependency edge eliminates protection without reaching the target architecture.

Another option is maintaining an exception allowlist in a test or centralized configuration. This makes it easier to report scope and review dates, though the allowlist must not become a long, unowned list. Every entry needs a link to a decision and its current status.

## 7. Planning a transition path in small steps

A useful refactoring plan describes the current state, the target state, and intermediate states that can be safely deployed.

Example migration of an order-reading flow:

| Stage | State | Required evidence |
|---|---|---|
| 0. Baseline | Controller queries JPA and maps responses inline | Document behavior, sample responses, queries, and existing tests |
| 1. Protect behavior | Add characterization tests for the endpoint | Tests verify status codes, bodies, and error cases |
| 2. Introduce boundary | Controller calls application use case; use case uses legacy adapter | Web tests and application tests run reliably |
| 3. Isolate storage | Adapter converts entities to read models/domain views | Repository integration tests and mapper tests |
| 4. Narrow exception | Remove direct persistence access from controller | Architecture tests no longer list an allowlist entry for the class |
| 5. Clean up | Delete unused DAOs or legacy call paths | Build, tests, and runtime observation confirm zero remaining callers |

Each stage should be independently reviewable and releasable when appropriate. If one step is too large, break it down further by endpoint, use case, or data group. You do not have to move every class in one pull request just to achieve the final package diagram.

### 7.1. Characterization tests before changing structure

Legacy systems often exhibit undocumented behaviors—including quirks that clients depend on. Characterization tests record what the system actually does before changes are made.

These tests can capture sample responses, status codes, side-effect ordering, or query results in key scenarios. Not every existing behavior is desirable, yet known bugs must be distinguished from active contracts.

When the team wants to fix incorrect behavior, write a new test for the target behavior and explicitly record it as a functional change. Do not silently alter outputs in a commit described purely as refactoring.

### 7.2. Migrating callers incrementally

Once the new abstraction exists, migrate callers in batches and monitor usage of the old API. During transition, old and new adapters may coexist.

Avoid having two implementations share data ownership without clear rules. If both perform writes, define the source of truth, update ordering, error handling, and reconciliation mechanisms. If consistency cannot be guaranteed, migrate one caller group or one data scope at a time.

### 7.3. Cleaning up old paths after migration

Once callers have moved, locate and remove unused legacy APIs, adapters, packages, or dependencies. Adding new paths while leaving every old path intact causes the system to accumulate multiple ways of doing the same thing.

Cleanup should rely on evidence: zero remaining callers, metrics showing zero legacy traffic over a suitable window, passing contract tests on migrated clients, and no background jobs depending on the legacy path.

## 8. Safe data and contract transitions

Refactoring often touches schemas or data structures. Code changes and database migrations must be coordinated so old and new application versions can coexist during deployment.

A common strategy is expand-and-contract:

1. **Expand:** add new columns, tables, or API fields compatibly with the running version.
2. **Migrate:** migrate or backfill data in batches with validation and resumability.
3. **Switch:** switch the application to read/write the new structure once data is verified.
4. **Contract:** remove old columns or APIs only when no running version or caller still needs them.

For example, renaming `customer_name` to `display_name` in a database can roll out across multiple releases: first add the new column, then sync/backfill data, switch reads to the new column, switch writes and verify discrepancies, and finally drop the old column once all related applications have migrated.

Do not maintain dual writes longer than necessary. Two writes to two structures can drift apart if one succeeds while the other fails. If temporary dual writes are unavoidable, use an appropriate transaction when sharing a resource, or an outbox/reconciliation process across resources; set up discrepancy metrics and a concrete end date.

For API or message contracts, add optional fields first, update consumers, and only then stop emitting old fields. Breaking changes require versioning or a clearly communicated transition period.

## 9. Controlling releases and rollback capability

Refactorings can be rolled out gradually via feature flags, user-group routing, or gateway routing. These mechanisms are useful when limiting blast radius and observing real behavior.

A release plan should specify:

- Which version or flow is enabled first.
- Success criteria: error rates, latency, mismatch rates, or record discrepancies.
- Stop or rollback criteria back to the legacy flow.
- Who has permission to toggle flags/routing.
- How data already written under the new structure is handled.
- When flags and legacy paths will be removed.

Rolling back code does not always roll back data. If migrations changed schemas or wrote new formats, the old version may fail to read them. Design backward compatibility before releasing and decide how data will be handled if rollback becomes necessary.

Feature flags should not live forever. Once the new flow is stable and all callers have migrated, delete flags, legacy code, and routing rules to reduce the number of states to maintain.

## 10. Recording architectural decisions and tracking progress

When a transition step affects multiple teams or introduces exceptions, record a concise Architecture Decision Record (ADR). An ADR can cover:

- Context and problem faced.
- Options considered.
- Chosen decision and rationale.
- Consequences, risks, and trade-offs.
- Approved exceptions, scope, and exit conditions.
- Decision status: proposed, accepted, superseded, or completed.

ADRs do not need to be lengthy documents for minor edits. Their purpose is to help future readers understand why two implementations currently coexist or why a temporary dependency is allowed.

Transition progress can be tracked in a compact table:

| Area | Current state | Next target | Owner | Completion criteria |
|---|---|---|---|---|
| Order read API | Controller calls JPA directly | Call application use case | Order Team | Web tests and architecture rules pass |
| Pricing client | Callers depend on legacy client | Use `PricingGateway` | Pricing Team | All callers migrated; legacy client unreferenced |
| Customer schema | Both columns coexist | Use `display_name` only | Data Team | Backfill and data verification complete |

Status should reflect real evidence, such as passing tests, met metrics, or migrated callers—never mark work complete merely because new code was merged.

## 11. Common mistakes when refactoring legacy systems

| Mistake | Consequence | Fix |
|---|---|---|
| Rewriting everything before understanding behavior | Huge scope, hard to compare and roll back | Pick one clearly bounded flow and migrate step by step |
| Creating new packages while keeping old dependencies | Structure looks different, yet coupling stays the same | Verify actual dependencies with tests and reviews |
| Allowing exceptions without owners or exit conditions | Exceptions become default architecture | Record scope, risk, owner, and review milestone |
| Keeping both old and new paths indefinitely | Increases code paths and maintenance cost | Monitor callers and delete old paths once safe |
| Dual writes without reconciliation | Data diverges between two stores | Define source of truth, transactions or outbox, and discrepancy checks |
| Changing contracts inside the same refactoring step | Hard to tell structural bugs from new-behavior bugs | Separate structural changes from functional changes when possible |
| Relying on unit tests to deem migrations safe | Misses SQL errors, transactions, or legacy data quirks | Add integration tests and test migrations |
| No data rollback plan | Old code may be incompatible with new schema | Use expand-and-contract and define a rollback path |

An exception is acceptable when it enables a safe transition. Yet every exception must have visible cost and an explicit decision to continue or eliminate. If multiple exceptions recur for the same reason, the target architecture itself may need revision.

## 12. Checklist for reviewing a refactoring change

Before merging a transition step, check:

1. Are the scope and goal of the change small enough to review?
2. Are existing behaviors and preserved contracts documented via tests or specs?
3. Have responsibilities moved to the right layer: presentation, application, domain, or data access?
4. Do new dependencies establish clear dependency direction?
5. Were any architectural exceptions added, modified, or removed? Does each have an owner and exit condition?
6. Are APIs, messages, and schemas compatible with running versions?
7. Can migrations run safely, resume after failure, and be verified?
8. Are transactions, dual writes, and side effects handled explicitly?
9. Do metrics or logs confirm the new flow behaves properly?
10. Are stop conditions, rollback criteria, and handling of already-written data defined?
11. After migration completes, which legacy paths and feature flags must be deleted?
12. Which unit, integration, contract, and architecture tests prove this step is safe?

## 13. Key takeaways

- Refactoring a running system should begin with a single controllable flow and boundary, backed by knowledge of current behavior.
- Keep external contracts stable whenever possible; separate structural refactoring from functional changes for easier evaluation.
- Façades, adapters, branch by abstraction, and the strangler pattern create transition paths when legacy callers or implementations cannot be swapped immediately.
- Architectural exceptions require narrow scope, rationale, risks, controls, an owner, and an exit condition.
- Architecture tests can permit specific transitional exceptions while preventing unwanted dependencies from spreading.
- Migrate callers incrementally, verify each step, and delete legacy paths once usage drops to zero with evidence.
- Use expand-and-contract for schemas and contracts so old and new versions can coexist during deployment.
- Dual writes require consistency guarantees, reconciliation, and a clear end point.
- Release plans must specify success, stop, and rollback conditions; rolling back code does not automatically restore data.
- ADRs and tracking tables help teams understand transition rationale, remaining exceptions, and completion evidence.
