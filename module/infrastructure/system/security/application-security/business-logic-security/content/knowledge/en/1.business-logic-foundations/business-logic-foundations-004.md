# Business invariants as guarantees

## 1. From a described rule to a system guarantee

In the **Business Logic Foundations** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), a core question is: does the system uphold business rules when users send unexpected requests?

An application may thoroughly check data types, use parameterized queries, and require login yet still allow:

- An order creator to self-approve their own order.
- Editing order value after approval and reusing the old approval result.
- Sending two concurrent requests to use the same benefit twice.
- Calling the confirmation API directly to skip the approval step.
- Accessing a validly formatted order belonging to another target.

These are scenarios where each individual request looks valid, yet the combined result violates business meaning.

A **business invariant** is a proposition the system must maintain at defined boundaries, such as after every committed transaction of an aggregate. An aggregate is a cluster of data managed as a consistency unit—for example, an order together with the facts determining whether that order can be confirmed.

For example:

> Every confirmed order must have valid approval evidence for the exact content version being confirmed.

Calling an invariant a **guarantee** means moving from a wish to a testable commitment:

1. The right proposition is stated clearly.
2. All data-write paths must uphold that proposition.
3. The enforcement mechanism remains correct under retries, concurrent operations, and mid-flight failures.
4. Tests or observable evidence demonstrate that the mechanism actually keeps the commitment.

A sentence in documentation, a hidden button in the UI, or an `if` branch in a controller is not enough to form a guarantee.

## 2. Learning outcomes

After this lesson, you should be able to:

- State invariants in terms of concrete data, subjects, and scope.
- Distinguish input validation from business conditions that must hold after processing.
- Identify consistency boundaries and where invariants are enforced.
- Explain how state machines, object-level permissions, transactions, and idempotency complement each other.
- Translate an invariant into logic-abuse test scenarios.

This lesson uses a purchase order approval flow throughout. The Java and SQL examples illustrate design mechanisms; field names and policies are explicitly stated assumptions for reasoning, not mandatory rules for every system.

## 3. Stating invariants so they can be verified

### 3.1. Vague propositions do not establish guarantees

Compare the following statements:

| Initial description | Verifiable statement |
| --- | --- |
| Order price must be right | Order total equals the sum of server-accepted line prices at the current content version, plus fees and minus discounts per applied policy. |
| Must have approval | When an order transitions to `CONFIRMED`, approval from an authorized approver must exist for the exact current `contentRevision`. |
| No self-approval | `approvedBy` must differ from `createdBy` for order types subject to creator/approver separation. |
| No duplicate payments | A payment obligation may be linked to at most one active capture intent under the defined state model. |
| Must have proper permissions | The actor must be authorized to act on the exact order, tenant, and state at decision time. |

Words like "right," "valid," and "authorized" need further decomposition. For instance, "authorized approver" may mean same tenant, appropriate department scope, sufficient limit, and distinct from the order creator.

### 3.2. Using expressions to clarify relationships

Suppose order `o` has:

- `tenantId`: organization owning the order.
- `createdBy`: creator.
- `contentRevision`: version of data affecting the approval decision.
- `approval`: approval evidence, including approver and approved version.
- `status`: business state.
- `total`: server-calculated order total.

Several invariants can be stated as:

```text
I1 — Approved content:
o.status ∈ {APPROVED, CONFIRMED}
⇒ o.approval exists
   ∧ o.approval.revision = o.contentRevision

I2 — Separation of creator and approver:
o.approval exists and is valid
⇒ o.approval.actorId ≠ o.createdBy

I3 — Total correctness:
o.total = sum of lines + fees - discounts
          in the same currency and defined rounding rules

I4 — Confirm once in simplified model:
Number of created business confirmation outcomes for the same orderId ≤ 1
```

Operation permission also acts as a **constraint on the action**:

```text
If the confirm-order command is accepted:
actor is authorized to confirm the exact orderId
in the order's tenant at decision time.
```

This is not merely a relationship among columns in a row. To verify after the fact, you also need to store decision context such as actor, action, target object, timestamp, and policy version where appropriate.

### 3.3. Distinguishing state invariants from transition invariants

A **state invariant** describes a valid state:

```text
availableStock >= 0
approvedRevision = contentRevision when status = APPROVED
```

A **transition constraint** describes which action is allowed to move the system from a prior state to a next state:

```text
CONFIRM is only accepted from APPROVED.
Approver must not be the creator.
Any change to order value must invalidate the current approval.
```

A row with `status = CONFIRMED` and seemingly valid approval fields does not prove the API caller had permission to confirm. Therefore, you must control both stored state and the path producing that state.

### 3.4. Template for describing a guarantee

For every critical rule, specify:

| Component | Question to answer |
| --- | --- |
| Proposition | What must always be true? |
| Scope | Across one order, one account, one tenant, or the entire system? |
| Boundary | After commit, before returning success, or after completing an async flow? |
| Breaking vectors | Which APIs, jobs, or concurrent operations could break it? |
| Mechanism | Which domain methods, constraints, locks, version checks, or coordination uphold the rule? |
| On violation | Reject, roll back, move to pending, or compensate? |
| Evidence | Which tests and observable data show the rule holds? |

Without defining the boundary, two people may interpret the same sentence as two different levels of guarantee.

## 4. Distinguishing validation, preconditions, and invariants

These three check types are related yet solve different problems.

| Type | Example | What is protected |
| --- | --- | --- |
| Input validation | `quantity` is a positive integer within input bounds | Shape and value range of the request |
| Command precondition | Order is `APPROVED` when receiving confirm command | Validity of the action at execution time |
| Postcondition | After successful command, order status is `CONFIRMED` | Outcome of a single operation |
| Invariant | `CONFIRMED` order always references approval for matching content version | Correctness of state across all related operations |

A request with `quantity = 2` may be valid in data terms yet still rejected because the order is already confirmed or only one unit remains in stock.

Similarly, an amount of `1000` may be within the allowed numeric range yet not be a price the customer has authority to set. The server must retrieve prices or validate quotes from a trusted source and recalculate totals per business rules.

**Practical rule:** API-level validation returns errors early; checks at the point of state mutation determine whether the guarantee holds. The database further guards relationships expressible via constraints.

## 5. Building the example model: purchase order with approval

### 5.1. Choosing explicit policies

To avoid ambiguity, this example uses these policies:

1. Every order in the flow must be approved prior to confirmation.
2. The creator may not self-approve.
3. Editing content affecting approval decisions increments `contentRevision` and invalidates current approval.
4. Line prices are locked from a server-accepted quote. Later catalog price changes do not automatically alter already-quoted orders.
5. An order may be confirmed only once; post-confirmation order amendments are outside this model.
6. The actor must have permission on the specific order in the corresponding tenant.

Policy 4 is especially important: the "correct price" invariant does not equate to "always equals the latest catalog price." The guarantee must match the actual price-locking policy.

### 5.2. Depicting valid paths

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Authorized user approves
    APPROVED --> CONFIRMED: Authorized user confirms
    APPROVED --> PENDING_APPROVAL: Edit content, increment revision
    PENDING_APPROVAL --> PENDING_APPROVAL: Edit content, increment revision
    DRAFT --> CANCELLED: Cancel
    PENDING_APPROVAL --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

The diagram shows valid edges, yet conditions on each edge still must be implemented. The `PENDING_APPROVAL → APPROVED` edge must simultaneously check order-level permission, creator/approver separation, and the content version being approved.

If direct `status` updates from JSON requests are allowed, callers can bypass the entire meaning of state-transition edges. APIs should express intents such as `submit`, `approve`, and `confirm`, leaving the server to decide the new state.

### 5.3. Binding approval evidence to content

An `approved = true` field does not answer "what was approved?".

Suppose this sequence occurs:

```text
1. Order version 7 has total 2,000,000 VND.
2. Approver approves version 7.
3. Creator changes content making total 20,000,000 VND, creating version 8.
4. Confirm request reuses the approved = true flag.
```

If the system keeps only a boolean flag, approval has lost its link to the actual decision.

A tighter design:

```text
approval.approvedRevision = 7
order.contentRevision = 8

approvedRevision ≠ contentRevision
⇒ confirmation not allowed
```

Revision must cover every field influencing the decision: line items, quantities, prices, discounts, payout account, or shipping address if approval policy considers those details. If one update path forgets to increment revision, this mechanism fails.

You can store an approved content snapshot or a fingerprint of a canonical representation for reconciliation. However, a client-supplied hash does not prove content was approved; the server must still generate and bind evidence to valid decisions.

## 6. Placing defenses in the right places

### 6.1. UI and APIs are entry doors

The UI can hide the "Confirm" button to guide users. The API can validate request shape, logged-in identity, and required fields. Those layers are necessary but not the only places responsible for protecting rules.

The same order may be modified by REST APIs, background tasks, data imports, admin tools, or event consumers. If each path sets status directly and reinterprets rules independently, guarantees rely on everyone remembering everything identically.

Business operations should be funneled through meaningful commands or domain methods, while restricting direct data writes. Operational tools must go through equivalent mechanisms or have explicit invariant-restoration procedures.

### 6.2. Java example: blocking rule-violating state transitions

The code below focuses on part of the order aggregate. `AuthorizedApproval` represents the permission-check result produced by the trusted application layer, not a DTO that clients may submit directly. The confirm command must also undergo object-level permission checks before invoking `confirm`.

```java
import java.util.Objects;

final class PurchaseOrder {
    enum Status {
        DRAFT, PENDING_APPROVAL, APPROVED, CONFIRMED, CANCELLED
    }

    record Approval(String actorId, long approvedRevision) {}

    // Illustrates permission-checked context.
    // In the application, only a trusted component may instantiate this value.
    record AuthorizedApproval(
            String tenantId,
            String orderId,
            String actorId) {
        AuthorizedApproval {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(actorId);
        }
    }

    private final String id;
    private final String tenantId;
    private final String createdBy;

    private Status status = Status.DRAFT;
    private long contentRevision = 1;
    private long totalMinor;
    private Approval approval;

    PurchaseOrder(
            String id,
            String tenantId,
            String createdBy,
            long serverCalculatedTotalMinor) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.createdBy = Objects.requireNonNull(createdBy);
        if (serverCalculatedTotalMinor < 0) {
            throw new IllegalArgumentException("NEGATIVE_TOTAL");
        }
        this.totalMinor = serverCalculatedTotalMinor;
    }

    void submit() {
        requireStatus(Status.DRAFT);
        status = Status.PENDING_APPROVAL;
    }

    void replaceTotalFromTrustedCalculation(long newTotalMinor) {
        if (status != Status.DRAFT
                && status != Status.PENDING_APPROVAL
                && status != Status.APPROVED) {
            throw new IllegalStateException("CONTENT_NOT_EDITABLE");
        }
        if (newTotalMinor < 0) {
            throw new IllegalArgumentException("NEGATIVE_TOTAL");
        }

        // Compute upfront so overflow leaves no partial mutation.
        long nextRevision = Math.incrementExact(contentRevision);

        totalMinor = newTotalMinor;
        contentRevision = nextRevision;
        approval = null;
        if (status == Status.APPROVED) {
            status = Status.PENDING_APPROVAL;
        }
    }

    void approve(
            AuthorizedApproval authorization,
            long expectedContentRevision) {
        requireStatus(Status.PENDING_APPROVAL);
        Objects.requireNonNull(authorization);

        if (!tenantId.equals(authorization.tenantId())
                || !id.equals(authorization.orderId())) {
            throw new IllegalArgumentException("WRONG_APPROVAL_SCOPE");
        }
        if (createdBy.equals(authorization.actorId())) {
            throw new IllegalStateException("SELF_APPROVAL_FORBIDDEN");
        }
        if (contentRevision != expectedContentRevision) {
            throw new IllegalStateException("CONTENT_CHANGED");
        }

        approval = new Approval(
                authorization.actorId(), contentRevision);
        status = Status.APPROVED;
    }

    void confirm() {
        requireStatus(Status.APPROVED);
        if (approval == null
                || approval.approvedRevision() != contentRevision
                || createdBy.equals(approval.actorId())) {
            throw new IllegalStateException("INVALID_APPROVAL");
        }
        status = Status.CONFIRMED;
    }

    private void requireStatus(Status required) {
        if (status != required) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
    }
}
```

Several limitations must be understood accurately:

- `totalMinor` uses the agreed smallest unit for the order's currency; e.g., VND can use dong. A full model must also store currency and control addition, multiplication, and rounding.
- `replaceTotalFromTrustedCalculation` only illustrates the effect on revision. A real application must recalculate from line items and server-side policies, updating them alongside the total in one transaction.
- `expectedContentRevision` keeps approvers from inadvertently approving content different from what they reviewed. It must be compared against current state.
- A Java object can uphold rules within a single execution, yet cannot by itself prevent two processes from loading the same record and overwriting each other.
- A record named `AuthorizedApproval` does not create security by itself. If clients can construct or populate this context arbitrarily via binding, the trust boundary is broken.

This is an example of **placing rules on the state-mutation path**. System-level guarantees still require transactions and concurrency control.

### 6.3. Division of responsibilities across layers

| Layer | Typical responsibility |
| --- | --- |
| API | Authenticate identity, shape validation, build commands from permitted data |
| Application service | Open transaction, load object in right tenant, check permissions, coordinate domain, persist outcome |
| Domain model | Validate state transitions, bind content to approvals, uphold business relationships |
| Database | `NOT NULL`, `CHECK`, foreign keys, uniqueness, and suitable concurrency mechanisms |
| External integration | Deduplication, reconciliation, unknown-outcome management, compensation when needed |

There is no requirement that a rule appear in only one layer. For instance, the domain rejects negative totals to return meaningful errors, while `CHECK` continues preventing bad data from other write paths.

## 7. Guarantees must withstand concurrent operations

### 7.1. Check-then-update can create a gap

Consider two transactions:

| Time | Transaction A: confirm | Transaction B: edit order |
| --- | --- | --- |
| 1 | Reads `APPROVED` order, revision 7 | |
| 2 | Checks approval for revision 7, passes | |
| 3 | | Edits content to revision 8 |
| 4 | | Invalidates approval, moves to pending approval, commits |
| 5 | Writes `status = CONFIRMED` from stale check result | |

If A merely updates status without controlling concurrent changes, the order can become `CONFIRMED` on unapproved content.

This is the gap between **time of check** and **time of use**, commonly called TOCTOU. Putting both statements in one transaction does not automatically eliminate the issue; effectiveness still depends on isolation level and how reads, locks, and updates are performed.

### 7.2. Option 1: lock the root record inside the transaction

Illustrative flow:

```text
BEGIN

1. Load order by (tenantId, orderId) and lock order record.
2. Evaluate operation permissions on the exact loaded order.
3. Verify state and approval for the current contentRevision.
4. Execute confirm command.
5. Persist state and outbox record if event publication is needed.

COMMIT
```

If supported by the database, step 1 can be `SELECT ... FOR UPDATE`. The condition for this reasoning to hold is that **every path altering order content or approval must obey the same locking protocol**.

Locking only the order record does not stop another transaction from directly editing line items while bypassing the order lock. Similarly, if an approval limit lives in another table and must be immediately consistent, include that data in an appropriate coordination mechanism.

When acting on multiple objects, choose a consistent lock ordering and handle deadlock errors with bounded retry policies.

### 7.3. Option 2: conditional update or version control

An update statement can fold core conditions directly into the write operation:

```sql
UPDATE purchase_order
SET status = 'CONFIRMED',
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND row_version = :expected_row_version
  AND status = 'APPROVED'
  AND approved_revision = content_revision
  AND approved_by IS NOT NULL
  AND approved_by <> created_by;
```

The application treats the operation as successful only when affected rows equal 1. A 0 result means conditions no longer hold or the object didn't match; handle conflict per the API contract.

This example still requires:

- Object-level permissions evaluated under a suitable consistency policy.
- All related updates increment `row_version` or participate in the chosen concurrency mechanism.
- Data outside the order record affecting the decision is accounted for in the same consistency reasoning.
- The application never ignores the updated row-count check.

In ORMs, a version column can support optimistic locking, yet simply enabling it is not enough. You must know which child relationships bump the root record's version and which queries bypass that mechanism.

### 7.4. Do not confuse the two version types

`contentRevision` and `rowVersion` serve two distinct purposes:

| Field | Question answered |
| --- | --- |
| `contentRevision` | Which business content was approved? |
| `rowVersion` | Has this record been modified by another transaction since I read it? |

Updating an operational note might need to increment `rowVersion` without invalidating approval. Changing a payout account might need to increment both. Separating them keeps policy clear; a simpler system may share one version if it accepts that any edit invalidates approval.

### 7.5. Multi-record invariants need a shared coordination point

Suppose a tenant may use at most a total limit of 100 million, while each order has its own record. Locking individual orders does not stop two transactions from both reading a remaining balance of 80 million and each spending another 15 million.

Common options include:

- Maintain a shared budget record and conditionally update it when reserving quota.
- Lock a shared coordination point before creating new commitments.
- Use an isolation level capable of detecting non-serializable schedules, paired with retry handling.
- Partition quota into independent allocations if the business model permits.

Correctness must be reasoned over **the dataset the invariant depends on**. Adding a lock to a record unrelated to the shared portion does not establish the desired guarantee.

## 8. Using constraints for what the database can uphold

The example below illustrates table-creation constraints. Types and syntax use PostgreSQL style.

```sql
CREATE TABLE purchase_order (
    tenant_id          VARCHAR(64) NOT NULL,
    id                 VARCHAR(64) NOT NULL,
    created_by         VARCHAR(64) NOT NULL,
    status             VARCHAR(32) NOT NULL,
    content_revision   BIGINT NOT NULL,
    approved_revision  BIGINT,
    approved_by        VARCHAR(64),
    total_minor        BIGINT NOT NULL,
    row_version        BIGINT NOT NULL,

    PRIMARY KEY (tenant_id, id),

    CHECK (status IN (
        'DRAFT', 'PENDING_APPROVAL', 'APPROVED',
        'CONFIRMED', 'CANCELLED'
    )),
    CHECK (content_revision > 0),
    CHECK (row_version >= 0),
    CHECK (total_minor >= 0),

    CHECK (
        (approved_revision IS NULL AND approved_by IS NULL)
        OR
        (
            approved_revision IS NOT NULL
            AND approved_by IS NOT NULL
            AND approved_revision = content_revision
            AND approved_by <> created_by
        )
    ),

    CHECK (
        status NOT IN ('APPROVED', 'CONFIRMED')
        OR
        (
            approved_revision IS NOT NULL
            AND approved_by IS NOT NULL
            AND approved_revision = content_revision
            AND approved_by <> created_by
        )
    )
);
```

The `IS NOT NULL` checks in the expressions are intentional. In SQL, a `CHECK` constraint does not necessarily reject an expression evaluating to `UNKNOWN`; therefore, writing comparisons between nullable columns alone might fail to block missing data.

This table protects relationships among columns of the same row. It does not yet guarantee that:

- The approver actually had permission on the order.
- Order total matches all line items.
- The user did not invoke an unauthorized command.
- The same event was not processed multiple times.
- A state transition actually followed the proper workflow.

Conditions spanning multiple rows or tables usually require appropriate transactions, locks, triggers, or schema designs. Do not assume a `CHECK` on the orders table automatically controls changes in the line-items table.

If approval history is stored separately, multiple historical approvals can be kept for auditing. In that case, distinguish history from the active approval; the rules above describe only the active evidence attached to the order.

## 9. Object-level permissions are part of the guarantee

Checking `hasRole("APPROVER")` is insufficient if the role only indicates a general capability. Someone may be allowed to approve orders for department A but not department B, or have a limit of only 10 million.

An authorization decision typically depends on:

```text
canApprove(actor, order, context)
= same tenant
  ∧ has approval capability
  ∧ within assigned object scope
  ∧ sufficient limit for current content
  ∧ not the creator
  ∧ state permits approval
```

The `tenantId` used to load data must come from verified identity context or a permission-checked tenant selection. You cannot trust an arbitrary tenant field in a request simply because it is well-formed.

Example processing path:

```text
actor = verified identity
tenant = verified tenant scope

order = repository.loadForUpdate(tenant.id, orderId)
authorization = policy.authorizeApproval(actor, order)
order.approve(authorization, expectedContentRevision)
repository.save(order)
```

Permission checks must use the content participating in the decision. Checking the limit against an old total and then approving a new total leaves the system flawed despite having both a policy service and a domain model.

You must also define policy when an approver's permissions change later:

- Does an approval that was valid at approval time remain valid?
- Or before confirmation must the system re-evaluate the approver's current permissions?
- Does revoking permissions cancel unused approvals?

There is no single answer for every business. Guarantees must make time factors explicit. In this lesson's simplified model, permissions are checked at approval time; confirmation checks the confirmer's permissions and evidence validity under the chosen policy. If immediate revocation is needed, supporting data and coordination must be added for that policy.

## 10. Idempotency preserves guarantees under retries

### 10.1. Retries do not mean the user intentionally acted twice

A client can send a confirm request, the server commits successfully, yet the response is lost. The client does not know the outcome and resends.

If every submission creates a new effect, normal network behavior is enough to cause a business violation. Thus we must specify:

> For the same logical command identified by an idempotency key within a defined scope, resends must not create additional business side effects.

A key should not be treated as a globally unique string devoid of context. For example, the storage scope can be:

```text
(tenantId, actorId, operation, idempotencyKey)
```

The command content fingerprint must include the object identifier and meaningful parameters, such as `orderId`, expected version, and mutation data. Same key with different content must be rejected per the API contract.

### 10.2. A processing flow within the same database

For commands modifying only internal data, one design can be:

1. Authenticate identity and determine object scope.
2. Open a transaction; try to claim key processing ownership via a unique constraint in the idempotency table.
3. If the key exists, coordinate with the in-progress attempt; once committed results exist, compare fingerprints and verify permission to view results before returning them.
4. If this is a new attempt, load the object and verify permissions, state, and version under the proper concurrency mechanism.
5. Apply business changes, persist idempotency result and required outbox records in the same transaction.
6. Commit and return the result.

Coordination details in step 3 depend on the database and implementation. You cannot read "key absent" and then insert without handling two concurrent requests arriving together. Unique constraints and waiting, re-reading, or returning in-progress status must be explicitly designed.

If a transaction rolls back, key ownership and business changes must also be handled consistently so retries can proceed properly. A separately committed `PROCESSING` record requires expiration, recovery, and determining who still has authority to finish; it is not safe merely by having a status column.

### 10.3. Idempotency does not replace business invariants

An abuser can generate a new key for every request. Therefore:

- The state machine must still prevent re-confirming a `CONFIRMED` order.
- Business uniqueness constraints are still required if each order may have at most one confirmation record.
- Creating a capture intent must rely on the proper business obligation identifier, not just a client-generated random key.
- Permission checks must still run; knowing a key does not grant permission to read someone else's result.

Key retention duration is also part of the contract. If keys are deleted after a period, key-based deduplication guarantees hold only within that period. Longer-lived invariants need states or business uniqueness to uphold them.

### 10.4. Distinguishing duplicate requests from conflicting requests

| Scenario | Expected behavior |
| --- | --- |
| Same scope, same key, same already-succeeded command | Return recorded result after appropriate permission check |
| Same scope, same key, different command content | Reject for inconsistent key usage |
| Different key, re-confirming an already-confirmed order | State machine or business uniqueness blocks second effect |
| Retry after version conflict | Re-read and re-evaluate; never reuse approval decision based on old content |
| Another user's key | Cannot be used to fetch responses or bypass object-level permissions |

## 11. When guarantees extend beyond a single transaction

### 11.1. Calling external services adds failure boundaries

Suppose after order confirmation, the app needs to send a capture command to another service. An internal database transaction cannot automatically roll back a succeeded HTTP call.

The following sequence can create an unknown outcome:

```text
1. External service receives command and executes effect.
2. Connection drops before application receives response.
3. Application does not know whether effect occurred.
4. Retrying without a stable identifier creates an additional effect.
```

Therefore, "received no response" is not equivalent to "not executed." Do not automatically retry with a new business identifier.

### 11.2. Separating local guarantees from cross-service progress

You can design:

- In one transaction, persist the order state change and an **outbox** record containing the intent to emit an event.
- A worker reads the outbox and sends using a stable event or intent identifier.
- Consumers use an **inbox**, unique key, or equivalent deduplication mechanism; recording processed status and applying local effects must be consistent.
- When calling externally, use the partner's idempotency and outcome-query capabilities per the integration contract.
- Provide retry, reconciliation, or manual handling workflows for unknown outcomes.

An outbox closes the gap between committing local data and recording intent to send. It does not by itself make delivery "exactly once," nor guarantee an external service will not produce duplicate effects.

If the workflow needs compensation, model states such as `PAYMENT_PENDING`, `PAYMENT_UNKNOWN`, `PAID`, or `COMPENSATION_REQUIRED` as needed. A compensating operation is a new business action that can fail and requires tracking, not an instant system-wide undo button.

### 11.3. Do not equate safety with liveness

Two types of commitments should be distinguished:

| Type | Example |
| --- | --- |
| Safety: bad things do not happen | Never confirm an order using an approval from an old revision. |
| Liveness: work that must happen eventually gets processed | Outbox events are eventually delivered or routed to incident handling. |

An unsent outbox entry does not necessarily violate the order's safety invariant, though it may violate processing-time SLAs. To claim "eventually," you must state assumptions such as workers continuing to run, transient errors resolving, and permanent-failure handling existing.

A useful guarantee must accurately reflect the limits of the current mechanism.

## 12. Turning invariants into abuse-case tests

Testing does not merely confirm the happy path. Take each proposition and actively try to falsify it.

| Invariant or constraint | Scenario to test | Observable outcome required |
| --- | --- | --- |
| No skipping approval | Call `confirm` while order is `DRAFT` or `PENDING_APPROVAL` | No confirmed order or confirmation event produced |
| Content-bound approval | Approve revision 7, edit to 8, then confirm | Order not confirmed; old approval no longer valid |
| Approver sees right version | Change content after approver opens screen but before submission | Command using old revision is rejected |
| No self-approval | Creator holding approver role calls approve API | No valid approval evidence created |
| Object-level permission | Tenant A approver sends orderId belonging to Tenant B | Object unchanged and out-of-scope data undisclosed |
| Server-determined pricing | Modify price, total, or discount in request | Unauthorized values ignored or rejected; total computed from trusted source |
| Withstands concurrency | Run content edit and confirmation concurrently | Every committed outcome preserves link between content and approval |
| Command deduplication | Send same key and same content, including concurrently | Only one business effect committed |
| Prevent key abuse | Reuse key with different orderId or payload | New command not executed under old command's result |
| Independent of client keys | Send two different keys to confirm same order | Does not create two confirmation outcomes |
| Consistency on failure | Inject error after state write but before commit | Leaves no partial business mutation or dangling outbox |
| Integration recovery | Simulate timeout after external system received command | System uses stable identifier and reconciliation process per design |

### 12.1. Inspect state, not just HTTP status codes

An error response does not prove the transaction rolled back. A request can return an error after the effect already committed.

Every meaningful test should also inspect:

- Order state and current revision.
- Active approval evidence.
- Count of confirmation or capture-intent records.
- Idempotency records.
- Outbox events or observable external effects.

For two concurrent requests, it is not mandatory to dictate which specific request wins. What must be proven is that **every committed outcome satisfies the invariant**, and the losing side receives a contract-compliant outcome, such as a version conflict or stored idempotency result.

### 12.2. Choosing the right test levels

**Domain unit tests** fit state-transition edges, self-approval, invalidated approvals, and content-revision handling.

**Integration tests with the real database used** are essential for constraints, transactions, locks, optimistic locking, and idempotency-key contention. Mock repositories cannot simulate these properties.

**API tests** verify that identity, tenant, client inputs, and errors wire correctly into business mechanisms.

For concurrency tests, use a barrier or latch to deliberately force transactions into the interleaving under test; inserting `sleep` yields flaky results and does not prove the scenario occurred.

You can add model-based tests: generate many sequences of `submit → approve → edit → confirm → retry`, including invalid orderings, and check invariants after every committed step. This is particularly effective when multiple commands act on one state.

## 13. Common misconceptions that weaken guarantees

| Misconception | Why it is insufficient | How to strengthen |
| --- | --- | --- |
| Already validated in frontend | APIs can be called directly or old requests replayed | Enforce rules in server-side commands |
| Logged in means allowed to act | Identity does not establish object-level permissions | Verify tenant, object scope, action, and state |
| `@Transactional` eliminates race conditions | Transactions can still read stale state or pass a check together | Pick isolation level, locks, or conditional updates matching the invariant |
| Having versions means approval is always right | Version might omit decision-critical data | Explicitly define content revision and all paths modifying it |
| Idempotency key prevents duplicates | Callers can change keys or send the same key concurrently | Combine business uniqueness with key-contention handling |
| Outbox means external effect happens once | Redelivery can still occur | Consumers and integrations need deduplication, lookup, and reconciliation |
| Audit log means the rule is protected | Logs mainly provide post-event evidence | Use pre-commit rejection or coordination alongside audit for investigation |

## 14. Guarantee profile for the order confirmation flow

A good way to conclude design is writing a brief profile for the most critical invariant:

> **Guarantee:** after every successful confirmation transaction, an order in `CONFIRMED` state has approval evidence for the exact current content, complying with creator/approver separation.

**Scope and assumptions:** data governing approval decisions resides within the chosen consistency boundary; every path modifying content increments `contentRevision`, invalidates approval, and participates in the same concurrency mechanism. Direct write paths must not bypass this convention.

**Enforcement mechanisms:** object-level permission checks; domain methods controlling state transitions; transactions using locks or version checks; constraints protecting column relationships. If confirmation creates records in a separate table, add a per-order unique constraint matching the model.

**Behavior under conflict:** reject or reload and re-evaluate the command. Never carry old check results onto new content, and never fabricate an approval on the user's behalf.

**Behavior on retry:** use idempotency to return results for the same command; state machine and business uniqueness continue blocking duplicate effects when callers supply different keys.

**Required evidence:** tests for step skipping, post-approval edits, self-approval, wrong tenant, two concurrent requests, pre-commit failures, and responses lost post-commit.

From this profile, the statement "the order is approved" carries concrete meaning: who approved it, which content was approved, at what time, under what authority, and which mechanisms keep that decision valid when the system is invoked in adverse sequences.
