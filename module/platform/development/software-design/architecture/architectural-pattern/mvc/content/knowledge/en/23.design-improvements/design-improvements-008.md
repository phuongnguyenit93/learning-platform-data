# Improving Flow by Flow Instead of Reorganizing the Entire Codebase at Once

When an MVC application becomes hard to maintain, a common reaction is to want to reorganize the entire codebase: change package structures, replace Controllers, split Models, swap repositories, and rewrite Views in one batch. This approach creates a massive change built on many unverified assumptions. For a long period, the team must maintain both the old design and the new design; only upon integration do differences in behavior, data, and HTTP contracts surface.

A safer direction is to improve user flow by user flow (or vertical slice). Pick one operation with clear boundaries, trace it from request through Controller, application service, Model, and persistence to View/response; then improve responsibilities along that flow, verify behavior, and ship the change. Once one flow is stable, the team can apply the proven experience and structure to improve the next flow.

With Model–View–Controller, this approach gradually clarifies where interactions are received, where business logic executes, and where results are presented. It also reduces the risk of simultaneously changing every screen, route, form, and client currently in use. The goal of each step is to deliver an improvement that can be observed, tested, and released independently.

## 1. Why Should You Not Reorganize the Entire Codebase at Once?

A large reorganization typically changes many things simultaneously:

- Package structures and inter-module dependencies.
- How Controllers receive requests and map data.
- Where business rules and transactions live.
- Contracts between services, repositories, and Models.
- View Model, DTO, and template structures.
- Error handling, security, and logging.
- Database or API implementations.

Each individual change may make sense, yet when all happen at once, it is very hard to determine which change caused a bug. Failing tests could stem from mapping, transactions, routes, templates, or schema. Without tests covering legacy behavior, the team also struggles to know whether the new version preserves behaviors users rely on.

### 1.1. Risks of a Big-Bang Refactor

| Risk | Consequence | Why Hard to Handle When Changing Everything |
|---|---|---|
| Uncontrolled scope | Work drags on and becomes unpredictable | Multiple layers change together, uncovering unknown dependencies |
| Behavioral regressions | Old forms, routes, or rules work differently | No baseline comparison per flow |
| Late integration | Conflicts across branches and modules | Many independent changes accumulate before merging |
| Two parallel systems | Having to fix bugs and operate both old and new | Transition is incomplete while legacy architecture is half-edited |
| Complex data migration | Cannot roll back simply | New code may rely on new schema while old code still runs |
| Hard to measure benefit | Cannot tell which part improved performance or maintainability | Many factors changed in a single measurement |

Not every large change is wrong. A small system without users or real data can be reorganized quickly. Yet for a live application with active routes, clients, data, and business processes, slice-by-slice improvement reduces blast radius and yields earlier feedback.

### 1.2. What Is Flow-by-Flow Refactoring?

A flow is a user goal describable by an action and outcome, for example:

- Viewing the order list.
- Creating an order from a form.
- Cancelling a pending order.
- Updating a shipping address.
- Looking up payment history.

A flow can span multiple layers while only touching a relevant slice of the system. For example, improving the order cancellation flow may touch a Controller, application service, Model, repository, and a notification View. There is no need to reorganize the entire customer, product, and payment modules if they are outside that flow.

```mermaid
flowchart TD
    U[User: Cancel order] --> R[HTTP route]
    R --> C[OrderController]
    C --> A[Application Service]
    A --> D[Order Model / Policy]
    A --> P[OrderRepository]
    P --> DB[(Database)]
    A --> O[Operation Result]
    O --> V[View Model / API DTO]
    V --> H[HTML or JSON response]
    H --> U
```

The flow is improved across the necessary layers, yet the scope remains one user behavior. This differs from merely renaming packages or moving all Controllers at once.

## 2. Starting from Existing Behavior

Before changing structure, understand the current flow and identify behaviors that must be preserved. In legacy systems, actual behavior may differ from documentation or original intent. Rules not captured in tests may still be depended upon by users, clients, or operational processes.

### 2.1. Mapping a Flow

Record the components a request passes through:

| Point in Flow | Question to Answer | Example |
|---|---|---|
| Route / request | Which URL, method, input, and clients use it? | `POST /orders/{id}/cancel` |
| Controller | Where do binding, validation, and authorization happen? | `OrderController.cancel()` |
| Service | What orchestration steps exist and where do transactions begin? | `CancelOrderService` |
| Model | Where are invariants and state transitions protected? | Delivered order cannot be cancelled |
| Repository | Which data is read/written? | Update order and release inventory |
| Side effect | Are there emails, events, or external calls? | Emit `OrderCancelled` after commit |
| View / response | How are success and errors displayed? | Redirect, flash message, or JSON |
| Observability | Can logs, metrics, and traces for the operation be found? | Request ID and error code |

This map reveals the true scope. An operation appearing to touch only a Controller may be updating multiple tables, sending emails, or being invoked from another API.

### 2.2. Recording Observable Behavior

Behaviors to record may include:

- Status codes, redirect URLs, and response headers.
- View names, notices, and field errors.
- JSON structure, error codes, and public data fields.
- Business rules when data is in various states.
- Database changes after success and after failure.
- Permissions for different user roles.
- Side effects such as emails, messages, or audit events.

Do not document every implementation detail. Only record what can affect clients, data, or operational workflows.

### 2.3. Characterization Tests for Legacy Code

When behavior is not yet fully understood, write characterization tests (tests recording current behavior). These tests do not assert that legacy implementation is good design; they establish a comparison point before refactoring.

Example with an HTML Controller:

```java
@WebMvcTest(OrderController.class)
class CancelOrderCharacterizationTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void successfulCancellationRedirectsToOrderDetail() throws Exception {
        mockMvc.perform(post("/orders/42/cancel"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/orders/42"));

        then(orderService).should().cancel(42L);
    }
}
```

The example only illustrates a legacy contract: a successful POST redirects to the detail page and calls the service. Real tests must handle CSRF/authentication if Spring Security is enabled and match the current service signature.

For persistence or transaction behavior, integration tests with a test database are required. Mocking repositories does not prove rollbacks or constraints actually work.

## 3. Choosing a First Flow with the Right Scope

You do not need to pick the largest or most prominent flow. The first flow should be important enough to prove value, yet narrow enough for the team to understand and control.

### 3.1. Selection Criteria

| Criterion | Prefer | Be Cautious With |
|---|---|---|
| Scope | One user goal, few cross-dependencies | A process spanning multiple bounded contexts |
| Frequency | Enough requests to measure and get feedback | Rarely used, hard to evaluate |
| Business risk | Clearly testable with bounded impact | Major financial/legal impact lacking tests and audit |
| Dependencies | Relatively clear repository/service boundaries | Tightly coupled to many modules and side effects |
| Releasability | Can toggle by route, role, or feature flag | Must switch all clients simultaneously |
| Rollbackability | Can revert to old code without data loss | New schema or events incompatible with old code |

For example, improving the order list page is usually less risky than the payment flow. It lets the team try out View Models, query projections, pagination, and templates without altering many write rules.

### 3.2. Defining Success Criteria Before Starting

An improvement should have concrete expected outcomes, such as:

- Controller no longer contains state-transition rules.
- An application service owns the use case transaction.
- View receives a clearly structured View Model.
- API responses no longer serialize ORM entities directly.
- Query count on the list page drops from N+1 to a bounded number.
- Tests prove server-side permissions and invariants.
- p95 latency or error rate does not degrade after release.

Avoid vague goals like "make code cleaner" without naming reviewable or measurable indicators.

## 4. Designing the Target Slice Before Moving Code

Before editing, sketch the improved flow. For MVC, a common structure is:

```mermaid
flowchart TD
    W[Web Controller] --> C[Command / Query]
    C --> A[Application Service]
    A --> D[Domain Model]
    A --> P[Repository Port]
    P --> I[Persistence Adapter]
    I --> DB[(Database)]
    A --> R[Use Case Result]
    R --> M[View Model / Response DTO Mapper]
    M --> V[HTML View or JSON response]
```

Not every project needs all the classes or interfaces above. The diagram's purpose is to show who owns responsibilities and where dependencies point, not to create extra classes merely to match a diagram.

### 4.1. Preserving Contracts at Boundaries

Before changing implementations, identify contracts to preserve:

- Routes and HTTP methods.
- Request fields and validation behavior.
- Authentication/authorization.
- Status codes, redirects, response bodies, and headers.
- View names, notices, and key contents.
- Transaction outcomes and side effects.

If a contract must change, separate it into an intentional product change with versioning or a compatibility plan. Do not let a refactor silently break existing clients.

### 4.2. Placing Transaction Boundaries Around Use Cases

If the flow must update multiple related records, the application service should coordinate them within one transaction. Repositories participate in the current transaction. Do not split a transaction into multiple independent commits merely because code is being moved between classes.

Side effects outside the database, such as emails or message brokers, must be handled separately. If an event must be emitted reliably after commit, a Transactional Outbox can be used. Never assume database rollback can undo already-sent emails or HTTP requests.

### 4.3. Do Not Create Abstractions Before There Is a Need

A flow may need only one service and one mapper. Do not force creating an interface for every class, an adapter for every method, or a new module per table. Add abstractions only when they protect a meaningful boundary, enable swapping dependencies, or make contracts easier to test.

## 5. Improving Step by Step Using an Order Cancellation Flow Example

Suppose the legacy Controller does everything:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderRepository orders;
    private final InventoryRepository inventory;
    private final EmailSender emailSender;

    @PostMapping("/{id}/cancel")
    public String cancel(@PathVariable long id,
                         Principal principal,
                         RedirectAttributes redirect) {
        Order order = orders.findById(id).orElseThrow();

        if (!order.getCustomerEmail().equals(principal.getName())) {
            throw new AccessDeniedException("Forbidden");
        }
        if (!"PENDING".equals(order.getStatus())) {
            redirect.addFlashAttribute("error", "Cannot cancel order.");
            return "redirect:/orders/" + id;
        }

        order.setStatus("CANCELLED");
        inventory.release(order.getItems());
        orders.save(order);
        emailSender.sendCancellation(order);

        redirect.addFlashAttribute("notice", "Order cancelled.");
        return "redirect:/orders/" + id;
    }
}
```

This snippet illustrates a Controller with too many responsibilities: querying, authorization, status checking, updating the Model, releasing inventory, sending emails, and navigation. It also has unclear transaction risk: if sending the email succeeds while writing to the database fails, the system may send a notification inconsistent with committed state.

### 5.1. Step 1: Record Current Behavior

Create tests for the cases:

- Owner cancels a pending order: status becomes cancelled and redirects.
- Another user requests cancellation: rejected.
- Delivered order: cannot be cancelled.
- Repository or persistence error: leaves no partial updates.
- Email or event is emitted only per policy after business completion.

If the legacy code has unclear behavior, verify with the current contract and business owner before altering semantics.

### 5.2. Step 2: Move Orchestration to an Application Service

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final InventoryService inventory;

    public CancelOrderService(OrderRepository orders,
                              InventoryService inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public CancelOrderResult execute(long orderId, Actor actor) {
        Order order = orders.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

        order.ensureCanBeCancelledBy(actor);
        order.cancel();
        inventory.release(order.getItems());
        orders.save(order);

        return new CancelOrderResult(order.getId(), order.getStatus());
    }
}
```

This is a directional example. `Actor` must be built from the authenticated identity at the application boundary; `ensureCanBeCancelledBy()` and `cancel()` are Model behaviors; repositories must participate in the same transaction manager. If releasing inventory updates data in the same database, it belongs in the same transaction. If calling an external inventory service, design a distributed workflow instead of assuming `@Transactional` covers that service.

### 5.3. Step 3: Make the Controller Thin

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final CancelOrderService cancelOrder;

    public OrderController(CancelOrderService cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/{id}/cancel")
    public String cancel(@PathVariable long id,
                         Principal principal,
                         RedirectAttributes redirect) {
        Actor actor = Actor.from(principal);
        cancelOrder.execute(id, actor);
        redirect.addFlashAttribute("notice", "Order cancelled.");
        return "redirect:/orders/" + id;
    }
}
```

The Controller retains HTTP responsibilities: reading path variables, obtaining the principal, constructing appropriate context, and deciding redirects. It does not directly update entities or release inventory.

### 5.4. Step 4: Handle Side Effects According to Policy

Do not send emails before the transaction commits. For notifications requiring durable delivery, the service can write an outbox event in the same transaction; a publisher sends emails or messages afterward. If using after-commit callbacks, understand that in-memory callbacks can be lost if the process crashes after commit.

### 5.5. Step 5: Preserve the HTTP Contract

After extracting the service, the route remains `POST /orders/{id}/cancel`, success still redirects to the detail page, and errors still map per current policy. Internal refactoring should not unintentionally alter URLs or messages.

### 5.6. Step 6: Verify with Tests

- Model unit tests verify delivered orders cannot be cancelled.
- Unit/application tests verify the service orchestrates properly and checks permissions.
- Integration tests verify transactions roll back if releasing inventory or saving the order fails.
- MVC slice tests verify routes, redirects, and error mapping.
- E2E tests for critical flows if browser experience needs verification.

## 6. Transition Strategies Without Disrupting Clients

When a flow has multiple callers, switching all of them at once is not always possible. Incremental transition techniques can help.

### 6.1. Branch by Abstraction

Branch by Abstraction introduces a stable interface or seam first, then gradually switches implementations behind the seam. Callers continue using the same contract while implementations are swapped.

```mermaid
flowchart TD
    C[Existing Controller / Caller] --> P[OrderCancellation Port]
    P --> O[Legacy implementation]
    P -. switch after verification .-> N[New application service]
```

Typical sequence:

1. Create an abstraction right at the change point to isolate.
2. Wrap the legacy implementation in a compatible adapter.
3. Write contract tests for the abstraction.
4. Build the new implementation and run the same tests.
5. Switch callers to the new implementation via configuration or a small change.
6. Monitor behavior, then delete the old implementation once no callers remain.

Do not create abstractions just to add interfaces. Seams should protect real points of variation, such as fee calculations, legacy system access, or a use case shared by multiple adapters.

### 6.2. Strangler Fig by Route or Feature

When part of a feature is replaced gradually, a group of routes or features can be routed to the new implementation while the rest still runs on the legacy path.

```mermaid
flowchart TD
    B[Incoming requests] --> G[Routing / feature boundary]
    G -->|Legacy routes| L[Legacy MVC flow]
    G -->|Migrated flow| N[New MVC flow]
    L --> DB[(Shared or compatible data)]
    N --> DB
```

Ensure both flows understand the same data contract and do not overwrite one another. When sharing a database, schema and transactions must stay compatible during transition. Once the new feature stabilizes, additional routes can be migrated and the legacy path eventually removed.

### 6.3. Feature Flags and Canaries

Feature flags can enable the new implementation for a group of users, tenants, or a small traffic percentage. Canary releases allow observing errors and latency before widening rollout.

A flag needs:

- A clear owner and purpose.
- Defined enable/disable conditions.
- Metrics to evaluate outcomes.
- A way to revert to the legacy implementation.
- An expiration time or removal condition.

Do not leave transition flags around indefinitely. Two code branches increase test matrices and can create inconsistent behavior across users.

### 6.4. Shadow Reads and Result Comparison

For queries where running both implementations is safe, the same input can be sent to the new path in shadow mode to compare results while returning only the primary serving path's result. This helps detect discrepancies when migrating queries or mappings.

Do not perform shadow writes casually. Executing the same command twice can create duplicate orders, send duplicate emails, or emit duplicate events. To verify write paths, use test data environments, controlled simulations, or explicitly designed idempotent mechanisms.

## 7. Changing the Database in a Backward-Compatible Way

Code refactoring often entails schema changes. If old and new code may run concurrently for a period, database migrations must support both.

A commonly used strategy is expand-and-contract:

1. **Expand:** add new columns/tables or structures in a way that old code keeps working.
2. Deploy code capable of reading old and new data, or writing under compatible contracts.
3. Backfill old data to the new structure via an observable, safely re-runnable job.
4. Switch the read path to the new structure and verify data.
5. Switch the write path once all callers are compatible.
6. **Contract:** drop old columns/tables only after confirming no code or reports still use them.

```mermaid
flowchart LR
    A[Legacy schema] --> B[Expand: add new schema]
    B --> C[Code compatible with both]
    C --> D[Backfill and verify parity]
    D --> E[Switch read/write paths]
    E --> F[Contract: drop legacy schema]
```

Do not add a new column, rename an old column, and deploy code that only understands the new schema in a single step if deployments can run multiple versions concurrently. If a migration cannot be rolled back, define a clear roll-forward and data-recovery plan.

### 7.1. Avoid Uncontrolled Dual-Writes

Writing the same data to two tables or two systems in one request can cause data drift if one write succeeds and the other fails. Database transactions only help when both operations belong to the same transaction manager and supporting resources.

When syncing to another system, use outbox/events, idempotent workflows, and reconciliation. Logging twice is no substitute for a consistency mechanism.

### 7.2. Backfills Must Be Re-Runnable

Backfill jobs should:

- Process in batches and throttle system load.
- Have checkpoints or a way to resume after failures.
- Not create duplicate records when re-run.
- Log counts of succeeded, skipped, and failed records.
- Provide a way to compare source/target data.
- Have a plan for handling records modified during the backfill.

Do not delete legacy data merely because the job finished. Verify parity and confirm callers have migrated to the new path.

## 8. Preserving HTML, API, and Security Contracts

An MVC flow may be consumed by browsers, SPAs, or other clients. Refactoring must preserve relevant contracts:

- Routes, HTTP methods, and media types.
- Form fields, request DTOs, and validation.
- View names, redirects, flash messages, and key notices.
- API fields, status codes, error codes, and pagination.
- Authentication, authorization, and CSRF.
- Output escaping and caching policies.

If a contract needs to change, version it or roll out compatibility per a separate plan. Never assume "we only edited the backend" means clients are unaffected.

### 8.1. Keep Authorization on the Server

When moving logic from Controllers to services, do not accidentally drop permission checks. Identify which checks belong to web security and which are business permissions on resources. Every adapter invoking the same use case must enforce equivalent policies.

### 8.2. Keep Validation at the Right Layer

Request structural validation can sit at the Controller boundary. Invariants and business rules must be protected in Models/application services. Do not remove legacy checks before determining what condition they guard and confirming the new check replaces them accurately.

### 8.3. Keep Error Handling Compatible

When migrating exception handling, re-check statuses, Views, response bodies, and messages. A business error may be rendered as a field error in HTML yet become `409 Conflict` in an API. The same internal error code can be mapped to different representations.

## 9. Reducing Risk with Incremental Testing

You do not need to wait until the end of a refactor to run tests. Every small change should have appropriate evidence.

| Timing | Check | Purpose |
|---|---|---|
| Before refactoring | Characterization tests | Record current behavior |
| When splitting Model/service | Unit tests | Verify invariants and orchestration |
| When replacing Controller | MVC slice tests | Preserve routes, binding, status, and View contracts |
| When changing templates/View Model | Template integration tests | Verify HTML content and error states |
| When changing repository/schema | Database integration tests | Verify queries, constraints, transactions, and migrations |
| Before widening traffic | Contract/E2E tests | Verify clients and critical flows |
| After release | Smoke tests and monitoring | Confirm real-world behavior |

### 9.1. Tests Should Be Independent of Internal Structure

Tests should describe flow behavior rather than forcing code to have a specific number of classes or method names. If a refactor renames a service while the contract stays unchanged, tests should not fail solely because a class name changed.

### 9.2. Use Real Tests for Transactions and Databases

Mocking repositories suits testing orchestration, but does not prove rollbacks, locking, or constraints. For persistence changes, use the same type of test database or an environment equivalent to production.

### 9.3. Test Both Paths During Transition

If a feature flag or routing allows both legacy and new paths to coexist, tests must verify:

- Both branches return the same contract for the same input.
- No duplicate side effects are created.
- Both branches respect permissions and invariants.
- Turning off the flag genuinely reverts to the legacy path.
- After removing the legacy path, tests no longer depend on removed implementations.

## 10. Measuring Before and After Improvement

Refactoring usually targets maintainability, yet can affect performance, errors, and operations. Establish a baseline before shifting traffic.

Metrics to track:

- Request rate and error rate by route template.
- p50, p95, and p99 latency.
- Query count and database time.
- Rollback, deadlock, and optimistic lock conflict rates.
- Validation error and business error rates.
- HTML/JSON response sizes.
- Retry counts and dependency error rates.
- Use case success rates by outcome.

Do not use user ID, order ID, or trace ID as metric labels due to high cardinality. Use structured traces/logs to investigate individual requests; use metrics to compare before-and-after trends.

### 10.1. Setting Stop or Rollback Thresholds

Before enabling the new implementation, define which signals force halting the rollout, for example:

- Error rate exceeds the agreed threshold.
- p95 latency rises significantly for a sustained period.
- Abnormal business outcome rates increase.
- Data discrepancies or duplicate side effects appear.
- Rollback/timeout rates rise.

Thresholds must be grounded in system SLOs and baselines, not chosen arbitrarily after an incident occurs.

### 10.2. Code Rollback and Data Rollback Are Two Different Things

A feature flag can route traffic back to old code, but it does not automatically revert schema migrations or data written in a new format. Before releasing, determine:

- Can old code read the new schema?
- Can new code read data written by old code?
- Are there irreversible migrations?
- Are backups, reverse backfills, or roll-forward plans needed?
- Can already-emitted side effects be compensated?

For committed data, a compensating business operation or a roll-forward plan is usually needed instead of attempting recovery by reverting code to an older version.

## 11. Organizing Work into Small Changes

A flow-improvement plan can be split into small pull requests:

| Change | Reviewable Outcome |
|---|---|
| PR 1: add characterization tests | Current behavior recorded |
| PR 2: create command/result or View Model | Clearer internal contracts, behavior unchanged |
| PR 3: extract application service | Use case has its own boundary and is testable |
| PR 4: switch Controller to call service | Thinner Controller, HTTP contract preserved |
| PR 5: separate persistence or query projections if needed | Queries and writes have clear responsibilities |
| PR 6: handle side effects and observability | Outcomes and errors are observable |
| PR 7: roll out by traffic segment and clean up legacy path | New flow verified, legacy implementation removed |

Not every flow needs seven PRs. Small steps can be combined when simple and well-tested, but avoid a single PR changing architecture, schema, UI, and business logic without checkpoints.

### 11.1. Keeping Changes Easy to Review

Each PR should include:

- The specific problem and related user flow.
- Before/after behavior.
- Contracts preserved or changed.
- Added tests and test results.
- Migration or rollout risks, if any.
- How to monitor and revert if issues arise.

Avoid mixing repository-wide reformatting or renaming hundreds of files in the same PR unless needed for the flow being improved. Noisy changes make it hard for reviewers to spot actual logic changes.

## 12. Common Mistakes When Improving Flow by Flow

**Choosing too large a flow.** A process spanning many modules defeats the benefit of a small slice. Start with a user goal whose boundaries and dependencies are manageable.

**Moving files without changing responsibilities.** Moving methods from a Controller into a `Helper` class does not improve architecture if logic remains mixed. Clarify who owns rules and transactions.

**Refactoring concurrently with business changes.** When tests fail, it is hard to tell whether failures come from behavior changes or structural changes. Separate the two when possible; if combining is unavoidable, document clearly and test each requirement separately.

**Failing to record legacy behavior.** The team can accidentally drop active validations, redirects, or permissions. Add characterization tests and verify contracts before moving code.

**Creating abstractions prematurely.** Interfaces and adapters without clear purpose increase class count and obscure flow tracing. Create seams at real points of variation.

**Keeping two implementations too long.** Two processing paths enlarge the test matrix and risk behavioral drift. Set conditions and deadlines for removing the legacy path.

**Dual-writing without reconciliation.** Two systems can drift out of sync when one write fails. Use outbox, idempotency, and reconciliation when syncing is needed.

**Using shadow writes on real data.** Commands can duplicate orders, emails, or charges. Only shadow safe read operations, or use test environments/data.

**Believing feature flags solve data rollbacks.** Flags only switch code execution paths; committed schema changes and side effects remain. Design compatible migrations and separate recovery plans.

**Measuring performance only after full rollout.** Without a baseline, it is hard to tell whether improvements hurt latency or error rates. Measure beforehand and roll out incrementally.

**Deleting legacy code too early.** Routes, jobs, clients, or message consumers may still call the legacy implementation. Check callers and traffic before deleting.

## 13. Checklist for Improving an MVC Flow

Before starting:

1. Which user flow has problems and why does it need improvement?
2. Which routes, clients, and callers use this flow?
3. Which Controllers, services, Models, repositories, Views, and side effects participate?
4. Which existing behaviors must be preserved?
5. Are characterization tests and baseline metrics in place?
6. Are success criteria testable or measurable?

During execution:

7. Do new boundaries clarify responsibilities rather than merely moving files?
8. Does the application service own transactions and use case orchestration properly?
9. Does the Model hold invariants and business rules?
10. Do Controllers/Presenters stay in their adapter roles?
11. Are DTOs, View Models, and entities separated by purpose?
12. Are HTML/API contracts, validation, error handling, and authorization preserved?
13. Are side effects and data migrations compatible with the legacy path?

Before releasing and cleaning up the legacy path:

14. Have appropriate unit, MVC slice, integration, and E2E tests passed?
15. Is there a way to enable by traffic segment or feature flag if needed?
16. Are metrics, logs, and traces available to compare outcomes?
17. Are rollout stop thresholds and recovery plans clear?
18. Has it been verified that no callers remain before deleting the legacy implementation?
19. Do feature flags and transition adapters have removal conditions?
20. Have operational documentation and ownership been updated?

## Conclusion

Improving flow by flow reduces blast radius because each change targets a specific user behavior with clear contracts and verifiable outcomes. Start by mapping requests, recording current behavior, and choosing a flow with an appropriate scope. Then define target boundaries, separate Controller, application service, Model, repository, and View responsibilities according to real needs; maintain route, data, permission, and side-effect compatibility; and test and measure before expanding. Branch by Abstraction, Strangler Fig, feature flags, and expand-and-contract can support transitions when needed, provided they are paired with plans for removing legacy paths and handling data. Once one slice stabilizes, apply lessons learned to the next flow. This yields steady progress without forcing the entire application to wait for a massive reorganization to gain value.
