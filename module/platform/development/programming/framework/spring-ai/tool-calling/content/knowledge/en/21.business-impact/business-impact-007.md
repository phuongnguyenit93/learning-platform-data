# Checking for Data Changes Between Proposal and Execution

A tool may propose an action that is valid when data is read, yet becomes wrong or dangerous seconds or minutes later when executed. Product prices may change, inventory may be claimed by another order, account limits may be consumed, or an order's status may have already moved to shipping.

The gap between checking data and writing a change is called **time-of-check to time-of-use (TOCTOU)**. In a Spring AI application, this window is often wider because the model generates a proposal, the user reviews and approves it, and only then does the application execute `ToolCallback`. Spring AI's tool call confirmation mechanism pauses to await approval, but it does not lock data, check the latest version, or guarantee the proposal remains valid on resume.

The application must bind the proposal to a versioned snapshot, re-verify data and permissions immediately before commit, and use optimistic locking or conditional updates to prevent concurrent changes from slipping between the final check and the write. If data has changed, stop the action and create a new proposal for the user to review.

After this lesson, you will be able to:

- Recognize TOCTOU in AI-proposed, application-executed workflows.
- Store snapshots, versions, and expiration times for a proposal.
- Bind approval decisions to the exact action and data displayed.
- Use `@Version`, optimistic locking, compare-and-set, and HTTP `If-Match`.
- Re-read, re-authenticate permissions, and recompute preconditions inside a transaction before writing.
- Handle stale proposals, expiration, reservations, and data conflicts.
- Combine idempotency with concurrency control to prevent duplicate execution.
- Test race conditions between proposal, approval, and commit.

## 1. The Problem: Valid Proposal Executed Against Stale Data

Suppose a user asks: "Order 10 keyboard sets if the total does not exceed 5 million VND." The tool reads a price of 450,000 VND per set and 12 sets in stock. The model proposes an order totaling 4.5 million VND. The user reviews and clicks confirm.

While the user is reviewing the proposal, another order purchases 8 sets. Stock drops to 4. The product price may also be updated to 480,000 VND. If the application relies only on the originally read values, it could place an order with an invalid quantity and price.

| Time | Data | Action |
|---|---|---|
| T0 | Price 450,000; stock 12; version 7 | Tool reads data and creates proposal |
| T1 | Proposal for 10 sets, total 4.5 million | Model asks user for confirmation |
| T2 | Price increases; another order takes 8 sets; version 8 | Business data changes |
| T3 | User approves old proposal | Application receives approval decision |
| T4 | Callback executes using T0 data | Risk of recording stale price or overselling inventory |

This is TOCTOU: the check at T0 no longer represents the state at T4.

This problem does not appear only with money or inventory. It can arise when updating profiles, canceling orders, transferring funds, scheduling appointments, allocating resources, granting permissions, issuing coupons, or handling support tickets.

## 2. Safe Proposal and Execution Workflow

Split the workflow into two business phases:

1. **Propose:** read data, check permissions, compute totals, and build an immutable snapshot with versions and an expiration time.
2. **Execute:** accept the approved proposal ID, reload the latest data, check permissions and preconditions, compare against the snapshot, and only then commit.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant AI as Model
    participant T as ToolCallback
    participant P as Proposal Service
    participant DB as Database
    participant C as Confirmation
    participant E as Execution Service

    U->>AI: Request to order 10 items
    AI->>T: createOrderProposal(...)
    T->>P: Create proposal
    P->>DB: Read data + version
    DB-->>P: Price, inventory, version 7
    P-->>T: Proposal ID + snapshot
    T-->>AI: Time-limited proposal
    AI-->>U: Display details and request confirmation
    U->>C: Approve proposal
    C->>E: Resume server-stored tool call
    E->>DB: Reload data and version
    DB-->>E: Updated data, version 8
    E->>E: Compare snapshot + verify permissions
    E-->>U: STALE_PROPOSAL, must create new proposal
```

If data still matches, the execution service proceeds with business rule checks and commits using concurrency control. If any critical data changed, never silently update the proposal to match the new data. Return `STALE_PROPOSAL` and ask the user to review a fresh proposal.

## 3. Distinguishing User Confirmation from Freshness Checks

Spring AI 2.1.0 supports `ToolCallConfirmationPolicy`, `requiresConfirmation`, and `ToolCallDecisions`. When a tool call in a response requires confirmation, `ToolCallingManager` pauses the entire batch of that response before any call in the batch runs. The application saves the paused reply, displays the action to the user, collects decisions, and resumes via `executeToolCalls(prompt, reply, decisions)`.

Confirmation answers: **did an authorized person agree to let this tool call run?** It does not answer:

- Is the record still at the same version as when proposed?
- Are prices, fees, taxes, exchange rates, or limits still the same?
- Is the stock or slot still reserved for this proposal?
- Does the user still hold permission to perform this action right now?
- Did business conditions change after the confirmation screen appeared?

Therefore, the callback must re-verify conditions immediately before writing. An `allow` decision only opens the tool calling manager's confirmation gate; it neither locks data nor replaces authorization.

## 4. What Should a Proposal Snapshot Store?

Do not store only a prose description generated by the model. A proposal must be structured business data created and persisted by the application.

Example snapshot for an order:

```java
public record OrderProposalSnapshot(
    String orderId,
    long orderVersion,
    long priceListVersion,
    long inventoryVersion,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal tax,
    BigDecimal total,
    Instant expiresAt,
    String calculationDigest,
    String digest
) {}
```

A server-side proposal record should include:

| Field | Purpose |
|---|---|
| `proposalId` | Immutable proposal identifier |
| `actorId`, `tenantId` | Subject and permitted data scope |
| `resourceId` | Target business object to modify |
| `expectedVersion` | Resource version when the proposal was created |
| `dependencyVersions` | Versions of pricing, stock, limits, or dependent data |
| `command` | Exact proposed action and arguments |
| `before` / `after` | Prior state and expected outcome |
| `digest` | Fingerprint of the canonicalized command and snapshot |
| `createdAt`, `expiresAt` | Creation timestamp and validity deadline |
| `status` | `PENDING`, `APPROVED`, `EXECUTING`, `EXECUTED`, `STALE`, `EXPIRED`, `REJECTED` |

The snapshot must cover every piece of data that could alter the outcome or the decision to permit execution. If the total depends on price lists, taxes, shipping fees, and exchange rates, storing only the order's version is insufficient.

## 5. Binding Confirmation to the Exact Proposal

Users must confirm a specific action, not a vague "I agree" prompt. The UI should show:

- Target resource and owner.
- Action to be performed.
- Current values and expected values after execution.
- Quantity, unit price, tax, fees, and total if applicable.
- Critical constraints such as stock, limits, or deadlines.
- Creation time and proposal expiration time.

The application stores the proposal server-side and exposes only `proposalId` or an unforgeable reference in tool arguments. When the user approves, record the decision together with `proposalId`, digest, tool call ID, actor, and timestamp.

Never trust `total`, `tenantId`, `expectedVersion`, or `approved=true` sent by the model or browser. The callback fetches the proposal from server-side storage, verifies the approver, and uses the server-created snapshot. If the digest no longer matches what was displayed, reject execution.

## 6. Using `@Version` for Optimistic Locking

For JPA-managed data, `@Version` detects whether a record was updated by another transaction after the application read it.

```java
@Entity
public class PurchaseOrder {

    @Id
    private String id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private int quantity;

    private BigDecimal total;

    public void applyApprovedChange(int quantity, BigDecimal total) {
        this.quantity = quantity;
        this.total = total;
    }

    public long getVersion() {
        return version;
    }
}
```

The persistence provider manages `version`. The application does not increment or assign `version` manually. When writing the entity, the provider compares the read version against the database version. If they differ, it throws `OptimisticLockException` and the transaction must roll back.

Example service validating a proposal:

```java
@Service
public class OrderExecutionService {

    private final PurchaseOrderRepository orders;
    private final AuthorizationService authorization;
    private final PricingService pricing;
    private final EntityManager entityManager;

    public OrderExecutionService(
            PurchaseOrderRepository orders,
            AuthorizationService authorization,
            PricingService pricing,
            EntityManager entityManager) {
        this.orders = orders;
        this.authorization = authorization;
        this.pricing = pricing;
        this.entityManager = entityManager;
    }

    @Transactional
    public void execute(OrderProposal proposal, CallerContext caller) {
        PurchaseOrder order = orders.findById(proposal.orderId())
            .orElseThrow(() -> new OrderNotFoundException(proposal.orderId()));

        authorization.requireCanUpdateOrder(caller, order);

        if (order.getVersion() != proposal.snapshot().orderVersion()) {
            throw new StaleProposalException("Order has changed.");
        }

        // This example assumes pricing reads versioned data in the same database.
        // For external pricing services, use a dedicated quote token/conditional commit.
        PriceQuote currentQuote = pricing.quote(order, proposal.snapshot().quantity());
        if (!currentQuote.digest().equals(proposal.snapshot().calculationDigest())) {
            throw new StaleProposalException("Price or billing terms have changed.");
        }

        order.applyApprovedChange(
            proposal.snapshot().quantity(),
            currentQuote.total()
        );

        // Force optimistic version check before returning result to the caller.
        entityManager.flush();
    }
}
```

This code illustrates dependent data residing inside the same transaction boundary. `calculationDigest` represents the computed breakdown (quantity, price, tax, fees, and applied rules); `digest` summarizes the entire proposal and command to bind it to what was displayed and approved. Do not interchange these two purposes.

`flush()` can surface optimistic lock failures early, yet a transaction can still fail at commit. Translate transaction-boundary failures into `STALE_PROPOSAL` or a conflict result for the caller. Never catch `OptimisticLockException` inside the transaction and keep writing as if the transaction were still healthy.

When a version mismatch is detected before writing, the application can transition the proposal to `STALE` and return a normal business result inside the transaction so that status commits. If the optimistic conflict occurs only at `flush` or commit, the execution transaction rolls back; a facade outside the transaction boundary must catch the error and update the proposal status in a separate transaction (e.g., `REQUIRES_NEW`) before returning `STALE_PROPOSAL`.

`@Version` on `PurchaseOrder` protects only state governed by that entity's version. If price lists or limits are separate entities in the same database, load them as versioned entities and require optimistic checks on those dependencies (e.g., `LockModeType.OPTIMISTIC`) or update conditionally by version. Simply reading a version number without checking it at commit still leaves a race condition.

## 7. Comparing Versions and Revalidating Within the Same Transaction

Execution flow should follow this order:

1. Load the proposal from server-side storage by `proposalId`.
2. Verify the proposal belongs to the right user/tenant and has not expired.
3. Verify the proposal status is neither already executed nor rejected.
4. Load the latest business data.
5. Re-authenticate permissions against the latest resource.
6. Compare entity version and dependency versions against the snapshot.
7. Recompute critical business values.
8. Perform a conditional update or persist `@Version` entities.
9. Record proposal status and execution outcome idempotently.

Never hold a database transaction open while the model reasons or while waiting for user confirmation. Wait times can be long, holding locks and connections unnecessarily. Open a short transaction during execution, reload state, validate, and commit in one unit of work.

## 8. Using Compare-and-Set for Direct Updates

For direct SQL updates, embed the version condition directly in the update statement:

```sql
UPDATE purchase_order
SET quantity = :quantity,
    total = :total,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion
  AND status = 'PENDING';
```

The application checks the affected row count:

- `1`: preconditions still held and the update applied.
- `0`: the resource does not exist in this tenant, the version changed, or status no longer permits the action. Distinguish details with an authorized read or return a generic conflict per security policy.

This is compare-and-set: condition and mutation occur in the same database statement. It closes the gap between separate `SELECT` and `UPDATE` statements. When using this statement, the application must ensure `version` increments properly and all other write paths follow the same convention.

## 9. Using ETag and `If-Match` at API Boundaries

If the tool callback calls another REST service, that API may expose versions via `ETag`. When reading the resource, the client receives:

```http
HTTP/1.1 200 OK
ETag: "order-v7"
```

When updating, send the previously read version condition:

```http
PUT /orders/ORD-104
If-Match: "order-v7"
Content-Type: application/json

{
  "quantity": 10,
  "total": 4500000
}
```

If the resource changed and the ETag no longer matches, the server can return `412 Precondition Failed`. The application must build a new proposal from fresh data and ask the user to confirm again.

Spring MVC supports ETags and conditional requests. For `POST`, `PUT`, or `DELETE`, failed preconditions can return `412`. Do not confuse `304 Not Modified` from conditional GETs with write conflict responses.

An ETag must reflect the version of all data relevant to the action. If it hashes only the response body while ignoring stock, price, or access permissions, it does not protect those dependencies.

## 10. Multi-Source Dependencies: Version Vectors

A proposal may depend on multiple aggregates or services. For instance, an order total depends on:

- `orderVersion`: order quantities and status.
- `priceListVersion`: selling prices.
- `inventoryVersion`: available stock.
- `taxRuleVersion`: tax rules.
- `accountLimitVersion`: payment limits.
- `exchangeRateVersion`: exchange rate if paying in another currency.

The snapshot must capture versions of all sources that can affect the decision. At execution, validate each dependency or use a snapshot/quote issued by the business service that guarantees its consistency.

If sources live across separate systems without a shared transaction, you cannot simply read individual versions and assume the whole snapshot is consistent. Use one of these patterns:

- Use a time-limited quote/reservation owned by the service.
- Call a conditional commit API using that service's version/ETag.
- Use a saga with explicit reserve and compensation steps.
- Accept a business-approved level of eventual consistency while surfacing that limitation to the user.

## 11. Reservations and Proposal Expiration

For scarce resources such as tickets, rooms, calendar slots, or inventory, checking versions alone may not suffice. Another user can claim the resource immediately after the proposal is created.

You can create a short-lived reservation/hold:

1. Proposal service asks inventory service to hold the quantity or slot for a brief window.
2. The service returns `reservationId`, expiration timestamp, and relevant version.
3. The UI displays the remaining validity window for the user to decide.
4. When the user confirms, execution service commits the reservation using that token/ID.
5. On expiration, the reservation releases; the proposal transitions to `EXPIRED` and must be recreated.

Do not hold resources too long just waiting for the model or user. Long holds degrade availability for other users. If resources cannot be held, treat the proposal as a time-limited quote and accept that execution may report stale.

## 12. `requiresConfirmation` in Spring AI 2.1.0

Annotate sensitive execution tools with `requiresConfirmation = true`:

```java
public class OrderTools {

    @Tool(description = "Create a proposal to modify an order")
    public OrderProposalView proposeChange(
            String orderId, int quantity, ToolContext toolContext) {
        CallerContext caller = (CallerContext) toolContext.getContext().get("caller");
        return proposalService.create(orderId, quantity, caller);
    }

    @Tool(
        description = "Execute a proposal already confirmed by the user",
        requiresConfirmation = true
    )
    public ExecutionResult executeApprovedProposal(
            String proposalId, ToolContext toolContext) {
        CallerContext caller = (CallerContext) toolContext.getContext().get("caller");
        return proposalFacade.execute(proposalId, caller);
    }
}
```

`executeApprovedProposal` accepts only `proposalId`; quantity, price, and version come from the server-stored proposal. The callback must still verify actor, tenant, status, expiry, and freshness.

You can configure a confirmation policy per tool or based on argument conditions:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .toolCallConfirmationPolicy(
        ToolCallConfirmationPolicy.fromToolMetadata()
            .or(ToolCallConfirmationPolicy.forTools("executeApprovedProposal"))
    )
    .build();
```

When a reply pauses, use `ToolCallDecisions.awaitingDecision(reply)` to see which calls need approval. Every tool call in the reply still needs a decision; each decision must match the call's key. On resume, use the same manager, original prompt, and server-stored reply.

Confirmation does not hold a transaction or lock records while waiting. `executeApprovedProposal` must revalidate data and perform a conditional commit. If the proposal is stale, the callback returns a clear business outcome like `STALE_PROPOSAL`; the model can inform the user that a new proposal is needed, without silently applying updated values without confirmation.

## 13. Binding Approval to the Exact Content Displayed

An approval record can have this structure:

```java
public record ProposalApproval(
    String proposalId,
    String proposalDigest,
    String toolCallKey,
    String approvedBy,
    Instant approvedAt,
    String decision
) {}
```

Before invoking manager resume or the execution callback, the application verifies:

- `proposalId` exists and belongs to the current actor/tenant.
- `proposalDigest` matches the displayed snapshot.
- `toolCallKey` belongs to the server-stored paused reply.
- The approver holds permission to approve this action.
- The decision has not already been consumed.
- The proposal has neither expired nor been revoked.

Spring AI does not authenticate the approver or prevent replay automatically. The application must perform these checks. Never accept a paused `ChatResponse` or arguments from the browser as execution inputs; a client could tamper with them to swap tools or arguments.

## 14. Idempotency and Optimistic Locking Solve Two Different Problems

These two mechanisms usually belong together:

| Mechanism | Which Problem Does It Prevent? | Example |
|---|---|---|
| Optimistic locking / version check | Acting on stale data or overwriting newer updates | Proposal created at version 7 while resource moved to version 8 |
| Idempotency key | Executing the same action multiple times due to retry, timeout, or duplicate resume | User clicks confirm twice or worker retries after lost response |
| Proposal status transition | Two workers executing the same proposal concurrently | Only one worker transitions `APPROVED` to `EXECUTING` |
| Expiry | Executing a proposal past its business validity window | Expired quote or reservation |

Idempotency keys should be generated by the application and bound to the proposal and action, e.g., `proposalId + actionType`. Never let the model pick arbitrary keys. The service stores outcomes by key and returns the saved outcome if the same action is submitted again.

Idempotency does not replace version checks: a command can be delivered exactly once yet still operate on stale data. Nor do version checks replace idempotency: a valid command can be submitted twice and trigger two side effects.

## 15. Preventing Two Concurrent Confirmations

A proposal needs a small state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: user approves
    PENDING --> REJECTED: user rejects
    PENDING --> EXPIRED: deadline passed
    APPROVED --> EXECUTING: atomic claim
    EXECUTING --> EXECUTED: commit success
    EXECUTING --> STALE: version mismatch
    EXECUTING --> FAILED: execution error
    APPROVED --> STALE: revalidation fails
    EXECUTED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    STALE --> [*]
    FAILED --> [*]
```

Transition from `APPROVED` to `EXECUTING` using compare-and-set or `@Version`. Example claim statement:

```sql
UPDATE order_proposal
SET status = 'EXECUTING', version = version + 1
WHERE proposal_id = :proposalId
  AND tenant_id = :tenantId
  AND status = 'APPROVED'
  AND expires_at > CURRENT_TIMESTAMP;
```

Proceed only if exactly one row was updated. If two requests confirm concurrently, only one wins execution ownership. The other reads the current state and returns the processed result or `ALREADY_EXECUTING`. When the proposal and order reside in the same database, claiming the proposal and updating the order should share the same transaction so both commit or roll back together.

Do not rely solely on disabling a UI button. Two requests can originate from network retries, another browser tab, or two application instances.

## 16. When Multiple Systems or Non-Database Side Effects Are Involved

`@Transactional` only guarantees transactions for resource managers enlisted in that transaction. It cannot roll back a sent email, a bank transfer already processed, or a reservation committed in another service.

For multi-system workflows:

- Pass idempotency keys across all downstream APIs.
- Record an execution record or outbox event in the same transaction as local changes.
- Use a saga to coordinate reservations, commits, and compensations.
- When downstream times out, query status by operation ID before resending commands.
- If a dependency changes version after a reserve step, run compensation or require a new proposal per business policy.

Never hold database locks across network calls to external systems. Keep steps short, persist progress state, and handle uncertain outcomes via reconciliation.

## 17. Handling Stale Proposals

When data changes are detected, return a structured outcome:

```java
public record ExecutionResult(
    String status,
    String code,
    String message,
    String proposalId,
    String replacementProposalId
) {
    public static ExecutionResult stale(String proposalId) {
        return new ExecutionResult(
            "NOT_EXECUTED",
            "STALE_PROPOSAL",
            "Data has changed since the proposal was created. Review and confirm a new proposal.",
            proposalId,
            null
        );
    }
}
```

The application may automatically generate a fresh proposal to save clicks, but it must display the updated values and wait for the user to confirm again. Never silently swap versions, update totals, or adjust quantities and commit under the old approval.

The stale message should explain what changed at the level the user needs to know—for example, "price increased from 450,000 to 480,000" or "only 4 items remain in stock." Do not expose another user's data or unrelated internal details.

## 18. Retrying on Conflict

An optimistic lock conflict is not like a network timeout. It indicates that assumptions about data state no longer hold.

- **Do not auto-retry the old commit:** approval is bound to the old snapshot, so re-running the same command could execute an action the user never approved.
- **Recreate the proposal:** read fresh data, recompute, and request re-confirmation.
- **Conditional technical retry:** if a failure occurred before any side effect and data remains at the same version, bounded retries with an idempotency key may be appropriate.
- **Do not retry authorization failures:** revoked permissions must take effect immediately.
- **Do not retry blindly after timeouts:** look up the operation/idempotency key to check whether the side effect completed.

If business logic allows an intent-based change independent of prior state, you can design commands by intent rather than sending full old state. Even then, every field affecting value or permissions must be recomputed and re-checked inside the service.

## 19. Testing TOCTOU and Optimistic Locking

The most important test introduces a controlled pause between propose and execute:

| Scenario | Expected Outcome |
|---|---|
| Proposal at version 7, data unchanged, user approves | Action commits once |
| Proposal at version 7, resource moves to version 8 before approval | `STALE_PROPOSAL`, zero side effects |
| Resource changes after final read but before flush | `OptimisticLockException`, transaction rolls back |
| Price changes while order version stays unchanged | Price-list version or digest detects stale |
| Inventory claimed while awaiting approval | Reservation/conditional update rejects commit |
| Proposal expired | Does not execute; requires new proposal |
| User from another tenant submits proposal ID | Authorization rejects |
| Two requests resume the same proposal | Only one claims `EXECUTING` |
| Duplicate resume after execution | Idempotency returns prior result with no duplicate side effect |
| User approved, but command/digest changed | Rejects mismatched approval |
| Downstream times out after committing | Queries idempotency key before retrying |
| External dependency changes version | Revalidates or compensates per policy |

Example test using two transactions:

```java
@Test
void rejectsProposalWhenOrderChangesBeforeExecution() {
    OrderProposal proposal = proposalService.create("ORD-104", 10);

    // Another transaction updates the order and increments its version.
    anotherTransaction.updateQuantity("ORD-104", 8);

    ExecutionResult result = executionFacade.execute(
        proposal.id(), authenticatedCaller
    );

    assertThat(result.code()).isEqualTo("STALE_PROPOSAL");
    verify(paymentGateway, never()).charge(any());
}
```

The `anotherTransaction` fixture must genuinely commit so the test sees the new version. For a race between read and flush, use a latch or barrier: transaction A reads the entity, transaction B updates and commits, then A flushes. Verify A rolls back with zero external side effects.

## 20. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| User approved, yet old price still applied | Approval not bound to version or quote snapshot | Store snapshot/digest and recompute before commit |
| `requiresConfirmation` set, yet data is still stale | Confirmation is only an approval gate | Re-read, re-authorize, and conditionally commit inside callback |
| Checked version yet lost updates still occur | Gap between `SELECT` and `UPDATE` | Use `@Version`, CAS, or `If-Match` |
| Retry creates two transactions | Missing idempotency key | Persist action outcome by proposal/action key |
| Locks held while waiting for user | Transaction wraps model/human wait time | Split propose and execute into short transactions |
| Order version misses price change | Price belongs to another aggregate/service | Store price-list version or quote token |
| Two workers process the same proposal | State claim is not atomic | CAS `APPROVED -> EXECUTING` |
| User sees new total yet old approval still runs | UI and server not bound to same digest | Bind approval to the displayed proposal digest |

## 21. Implementation Checklist

- Proposals are stored server-side with immutable ID, actor, tenant, resource, and command.
- Snapshots capture versions of all data affecting the outcome.
- `createdAt` and `expiresAt` match business validity windows.
- UI shows accurate before/after values and impacts for user approval.
- Approvals bind to server-stored proposal ID, digest, and tool call.
- Callbacks extract identity from `ToolContext` or an authenticated security principal.
- Re-read and re-authorize immediately before execution.
- Recalculate prices, taxes, limits, and relevant preconditions.
- Use `@Version`, CAS, or ETag/`If-Match` to close races between check and write.
- Treat `OptimisticLockException` as conflict/stale rather than blindly retrying the old command.
- Use idempotency keys and atomic state transitions to block replays.
- For scarce resources, consider short-lived reservations.
- For external systems, use idempotency, outbox/saga, and reconciliation.
- Test changes before approval, mid-execution races, expiry, and concurrent requests.

## 22. Key Takeaways

- Data valid at proposal time may be invalid at execution time; this is TOCTOU.
- Spring AI's tool call confirmation provides a pause/decision point for the application, but does not authenticate approvers or guarantee data freshness.
- Proposals need server-stored snapshots, versions, digests, actor/tenant, and expiry.
- Callbacks must reload data, check permissions, and recompute preconditions before commit.
- `@Version` detects modified entities; compare-and-set and `If-Match` enforce preconditions at write time.
- When dependencies live outside the entity or database, use version vectors, quote tokens, or reservations.
- Idempotency prevents duplicate side effects; optimistic locking prevents writing over stale data. Both mechanisms complement each other.
- When a proposal goes stale, build a new proposal and ask for confirmation again; never silently reuse old approval for new data.

In a Spring AI workflow with business impact, treat a proposal as a commitment to specific data and a specific action at a point in time. Execute only when the snapshot remains valid, the caller remains authorized, and commit preconditions are atomically guarded. If state changed, halt the stale action and present a fresh proposal so the user decides on current data.

## References

- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)
- [Jakarta Persistence — `@Version`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Version.html)
- [Spring Framework — HTTP Caching, ETag and Conditional Requests](https://docs.spring.io/spring/reference/web/webmvc/mvc-caching.html)
