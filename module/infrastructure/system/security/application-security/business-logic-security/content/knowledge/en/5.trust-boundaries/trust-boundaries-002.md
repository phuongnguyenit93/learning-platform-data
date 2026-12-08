# Application to database boundary

## 1. Why is this a business trust boundary?

When a request enters the backend, the application can use its database access privileges to perform changes that the caller is not allowed to perform directly: approving requests, changing prices, reserving budgets, or creating purchase orders.

The database typically sees the application's connection account. It does not inherently know which HTTP user is calling, which tenant they belong to, or which objects they are permitted to approve. The application is translating a caller's intent into operations using its own privileges.

That is why the application–database boundary must be protected:

> Every read/write operation must translate the exact identity, scope, and business rules into conditions enforced consistently on the data.

A parameterized query can be safe against SQL syntax injection while still performing an unauthorized business action. For example, updating `approved = true` on a request belonging to another tenant is still wrong even if all parameters are properly bound.

This lesson belongs to the **Trust Boundaries** chapter and focuses on object-level authorization, authoritative data, constraints, transactions, concurrency control, and idempotency where the application acts on data.

## 2. Two identities that must not be conflated

| Identity | Where is it used? | What does it prove? |
| --- | --- | --- |
| Business actor | Request, job, or message context. | Which user/service requested the action and what permissions they hold. |
| Database principal | Connection from application to database. | Which data operations the connection is permitted to run under granted privileges. |

If every request uses the same database role, that role cannot distinguish between an employee, a manager, or a tenant. Differences must be checked by the application and expressed through queries, managed context, or appropriate data policies.

For example:

```text
Tenant A employee
    → Application API
    → connects as app_runtime_role
    → multi-tenant purchase_request table
```

If the API accepts `requestId` and runs an update without checking scope, the database may happily allow it because the application role has write access to the table. The system has used its broad privileges to execute an out-of-scope request for the caller.

In jobs or consumers, the actor still must be defined in business terms: executing service, command source, and authorization basis. Background processing does not turn every request into a valid administrator command.

## 3. Running example and invariants to preserve

Consider a purchase request workflow with an illustrative policy:

- Each request belongs to one tenant and one department.
- The creator must not self-approve.
- The approver must have authority over the department and sufficient approval limit.
- Only submitted content may be approved.
- Modifying material content increments the business version and invalidates prior approvals.
- Dispatching an order is accepted only for the exact approved version.
- A request version must not generate two active dispatch operations.
- If budget is reserved, total reserved must not exceed permitted budget.

Key invariants:

```text
I1. Every read/write belongs to the actor's exact tenant and object scope.

I2. An approval decision belongs to an authorized actor,
    different from the creator, and bound to the exact businessVersion.

I3. State transitions follow only permitted edges.

I4. Check-then-write cannot be invalidated by a concurrent update
    while the system still accepts the outcome as before.

I5. Business operation records are not duplicated by retries.

I6. Local changes forming a decision
    commit or roll back within the same transaction boundary.

I7. External effects are tied to a committed intent
    and have mechanisms for handling duplicates/uncertain outcomes.
```

Not every invariant can live inside a `CHECK` constraint. Properly dividing responsibility between the application and the database protects them across all write paths.

## 4. Data residing in the database still needs clear provenance

Some fields may originate from the client:

- Notes, delivery address, or user-supplied details.
- Item codes and desired quantities.
- Quote ID intended to be applied.
- Version the user viewed.

Other fields must be established by the system according to policy:

- Tenant and ownership relationship after verifying context.
- Approver identity.
- Effective price and total amount.
- Decision state.
- Approved content version.
- Dispatch operation ID and budget reservation basis.

If an endpoint previously stored a client-sent `approvedBy` directly, reading that field back from the database does not make it valid proof of approval.

Distinguish between:

| Property | Meaning |
| --- | --- |
| Persisted | Data exists in storage. |
| Well-formed | Data meets type, domain, or schema rules. |
| Authoritative provenance | Data was created through an authoritative write path. |
| Currently valid | Data still aligns with version, state, and decision time. |

A piece of data may satisfy the first property without satisfying the remaining ones.

## 5. From request to scoped command

### 5.1. Do not update entities using every field in the body

A body like the following must not be bound wholesale into an entity and saved:

```json
{
  "tenantId": "tenant-other",
  "status": "APPROVED",
  "approvedBy": "director-01",
  "approvedBusinessVersion": 9,
  "totalMinor": 1
}
```

The caller may be requesting approval for a purchase request, but has no authority to choose the facts above.

A minimal command might be:

```java
record ApproveRequestCommand(
    UUID requestId,
    long expectedBusinessVersion,
    String comment
) {}
```

The actor comes from authentication. Tenant must be matched against membership and the object. Approval authority, amount, and current version are obtained from authoritative server sources.

`expectedBusinessVersion` only says "this is the version I viewed"; it does not prove that version currently exists or is eligible for approval.

### 5.2. Parameterization solves syntax; authorization solves semantics

A parameterized query:

```sql
SELECT id, tenant_id, state, business_version
FROM purchase_request
WHERE tenant_id = :tenant_id
  AND id = :request_id;
```

helps express tenant and object conditions. `:tenant_id` must still come from a verified context; turning a client field into a SQL parameter does not make it trustworthy.

Data values should be bound using driver/ORM mechanisms. Structural parts that cannot be bound, such as sort column names, must be selected from an application-defined allowlist rather than concatenating caller strings directly.

Both layers are necessary: protecting statement structure and checking the action the statement performs.

## 6. Database constraints: a shared data defense layer

Constraints are valuable because every write path faces the same conditions, including APIs, batch jobs, and internal tools using the corresponding role. They should protect properties that can be reliably expressed at the data layer.

| Rule | Application | Database |
| --- | --- | --- |
| Actor is authorized to approve this department | Check identity and policy. | Can be supported with permission models/data policies. |
| Quantities and amounts in allowed domain | Validate input and business rules. | Appropriate types, `NOT NULL`, `CHECK`. |
| Child belongs to same tenant as parent | Check scope and report errors. | Foreign key including tenant and identifier. |
| No two duplicate business operations | Coordinate idempotency and state. | Unique constraint on the right key. |
| Check and update in the same decision | Organize transactions. | Atomic update, locking, isolation. |
| Price accepted per contract | Use authoritative source and policy. | Structural constraints; does not know all pricing policies itself. |

### 6.1. Constraint example and NULL semantics

The SQL below uses PostgreSQL syntax to illustrate part of the model:

```sql
CREATE TABLE purchase_request (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    created_by UUID NOT NULL,
    state TEXT NOT NULL,
    business_version BIGINT NOT NULL CHECK (business_version > 0),
    row_version BIGINT NOT NULL CHECK (row_version >= 0),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    currency TEXT NOT NULL,
    approved_by UUID,
    approved_business_version BIGINT,

    PRIMARY KEY (tenant_id, id),

    CHECK (state IN (
        'DRAFT', 'SUBMITTED', 'APPROVED',
        'DISPATCH_PENDING', 'ORDERED', 'CANCELLED'
    )),

    CHECK (
        approved_by IS NULL OR approved_by <> created_by
    ),

    CHECK (
        state NOT IN ('APPROVED', 'DISPATCH_PENDING', 'ORDERED')
        OR (
            approved_by IS NOT NULL
            AND approved_business_version IS NOT NULL
            AND approved_business_version = business_version
        )
    )
);
```

These constraints enforce several structural conditions:

- The recorded approver differs from the creator.
- States requiring approval must have full version references.
- Amounts are non-negative and states belong to the defined set.

They do not yet prove that the approver is actually the current actor, has department authority, or has sufficient approval limit. An application role with write access could still insert another approver ID if the write path is unprotected.

In SQL, a `CHECK` expression may not reject a row when it evaluates to `UNKNOWN` due to NULL. Therefore, writing only `approved_business_version = business_version` does not replace `IS NOT NULL` conditions when business rules require a value.

`total_minor >= 0` also only checks the numeric domain, not that the price is right. Minor currency units, currency codes, and calculation rules must be defined per business logic.

### 6.2. Foreign keys must express tenant

Child table example:

```sql
CREATE TABLE purchase_request_line (
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    line_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),

    PRIMARY KEY (tenant_id, request_id, line_id),

    FOREIGN KEY (tenant_id, request_id)
        REFERENCES purchase_request (tenant_id, id)
);
```

The composite foreign key prevents a line item declaring tenant A from pointing to a request that exists only under tenant B. It does not verify that the caller has permission to modify request A; that permission must still be enforced.

## 7. State transitions and versions must be protected on write

An error-prone pattern:

```text
Read request.
Check state == SUBMITTED.
Check content and approval permission.
Another request edits content.
Write state = APPROVED based on earlier check result.
```

The gap between checking and using the result is a TOCTOU issue. Protection must tie the decision to the exact data that was checked.

An illustrative optimistic update:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_by = :authenticated_actor_id,
    approved_business_version = business_version,
    row_version = row_version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :request_id
  AND state = 'SUBMITTED'
  AND business_version = :expected_business_version
  AND row_version = :expected_row_version
  AND created_by <> :authenticated_actor_id;
```

The application must verify that the number of updated rows equals exactly one. If zero, it must not proceed to produce an approval result as if the command succeeded.

This SQL assumes department permissions and limits were checked under an appropriate consistency strategy. The condition `created_by <> actor` does not replace full authorization.

### 7.1. Business version and row version

- `businessVersion` increments when decision-relevant content changes.
- `rowVersion` detects any update on the record, including state changes.

An approval may increment the row version without incrementing the business version. Changing quantity or supplier must increment the content version and invalidate previous approvals per policy.

If content resides in a line-items table, every path modifying line items must coordinate with the parent record's version. Locking the parent row only protects this protocol when related modification paths also follow it.

Do not protect only the primary "edit" method. Imports, bulk updates, and manual edits can also alter content while forgetting to increment the version.

## 8. Transactions do not automatically preserve every multi-row invariant

Transactions protect a group of changes under database guarantees. They do not inherently know rules like "the sum of budget reservations must not exceed the limit."

Example of two transactions reading concurrently:

```text
Remaining budget: 10 million.

T1 sees 10 million remaining → intends to reserve 7 million.
T2 sees 10 million remaining → intends to reserve 7 million.

If both insert a separate reservation:
  new total = 14 million > 10 million.
```

Each transaction can commit cleanly, yet the aggregate outcome is wrong if isolation/locking does not protect the invariant.

### 8.1. A single coordination point for shared budget

The remaining reservable amount can be represented in an authoritative budget row:

```sql
UPDATE department_budget
SET available_minor = available_minor - :amount_minor,
    reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND department_id = :department_id
  AND budget_period_id = :budget_period_id
  AND currency = :currency
  AND :amount_minor > 0
  AND available_minor >= :amount_minor;
```

Necessary conditions:

- The budget row is uniquely identified by the exact scope.
- Amount columns are non-NULL, non-negative, and typed large enough to avoid overflow.
- Verify exactly one row was updated.
- Create the budget reservation record and update the request in the same transaction.
- If a later step fails, roll back the reduction in available balance too.
- Cancelling or converting a reservation to consumed must be a valid transition to avoid double refunds.

If summing reservations and then inserting a new row, appropriate locking/isolation over that dataset is required. Locking an individual reservation does not protect the shared total budget.

### 8.2. Choosing mechanisms per invariant

| Mechanism | Role | Limitations to understand |
| --- | --- | --- |
| Pessimistic locking | Forces related operations to coordinate on locked data. | Must lock the right scope and use a consistent protocol across write paths. |
| Conditional update | Checks conditions and writes in the same statement. | Does not automatically cover permissions or data in other sources. |
| Version control | Detects data changed before accepting a write. | All related changes must update the appropriate version. |
| Stronger isolation levels | Prevents or detects additional invalid interleavings. | May raise transaction errors requiring full decision retry. |
| Constraints | Preserves data conditions across write paths. | Cannot inherently express entire workflows or dynamic policies. |

Deadlocks or serialization failures may require retries. When retrying, re-evaluate checks against current data; do not merely replay the write using the stale decision.

## 9. Retries and unique keys for business operations

A client may fail to receive a response even though the transaction committed. If a retry creates a new dispatch order, the invariant is broken.

An illustrative business key:

```sql
ALTER TABLE dispatch_operation
ADD CONSTRAINT uq_dispatch_business_operation
UNIQUE (
    tenant_id,
    request_id,
    business_version,
    operation_type
);
```

Key columns must be non-NULL and accurately reflect policy. This model assumes one operation per action type per request version. If the business allows multiple shipments or supplemental orders, add a valid distinguishing identifier rather than dropping uniqueness guarantees.

### 9.1. Idempotency keys and business keys complement each other

- An idempotency key identifies submissions considered to be the same request.
- A business key prevents two requests with different keys from creating the same prohibited effect.
- State constraints prevent effects at invalid times.
- Authorization prevents one party from retrieving results or executing operations outside its scope.

Same key with different payload must be handled per an explicit contract. Before returning an old result, check appropriate permissions.

Doing a `SELECT` showing the operation does not exist and then an `INSERT` does not replace a unique constraint. Two transactions can both see "does not exist."

### 9.2. Do not swallow constraint errors and continue with side effects

If inserting an operation hits a duplicate, do not treat it as a valid new operation and proceed to call the partner. Read/reconcile the existing operation within permission scope and return the appropriate status per database transaction semantics.

Similarly, zero updated rows is not silent success. It may indicate a conflict, exhausted quota, or an invalid state.

## 10. Transaction boundaries in application code

A single approval may simultaneously need to:

1. Create the decision record.
2. Update request state and version.
3. Write local audit.
4. Write outbox to notify post-commit.

If only part commits, the data can become self-contradictory.

```java
// Architectural illustration; abstractions must be properly implemented in the application.
ApprovalResult approve(
        Actor actor, UUID tenantId, ApproveRequestCommand command) {

    return transaction.required(() -> {
        PurchaseRequest request = requests.loadForUpdate(
            tenantId, command.requestId()
        ).orElseThrow(NotFound::new);

        access.requireCanApprove(actor, request);
        request.requireSubmitted();
        request.requireBusinessVersion(command.expectedBusinessVersion());

        ApprovalPolicy policy = policies.applicableTo(request);
        policy.requireDifferentCreator(actor, request);
        policy.requireWithinLimit(actor, request.total(), request.currency());

        Approval approval = approvals.issueFor(
            request, actor, policy, clock.instant()
        );
        request.approve(approval);

        approvals.insert(approval);
        requests.save(request);
        audit.appendApproved(actor, request, approval);
        outbox.appendApprovalCreated(approval);

        return ApprovalResult.from(approval);
    });
}
```

This example assumes local operations truly participate in the same transaction. Opening another connection, running asynchronous tasks, or calling another service does not automatically inherit this guarantee.

If permissions, policies, or limits change concurrently, decide how to synchronize or when changes take effect. Locking the request does not automatically lock the membership table or state in an authorization service.

When an operation fails, exceptions must not be handled in a way that lets earlier data commit unintentionally. Verify the actual transaction behavior of the framework/driver in use.

## 11. Database transactions do not span HTTP side effects

An error-prone sequence:

```text
Call partner to create order successfully.
Write operation to database fails.
Client retries.
Call partner to create a second order.
```

Reversing the order also carries risk: the database commits, then the process crashes before calling the partner.

### 11.1. Outbox connects state with dispatch intent

Inside the same local transaction:

```text
Transition APPROVED → DISPATCH_PENDING.
Create dispatch_operation with a stable identifier.
Write outbox referencing the operation.
Commit.
```

A worker then sends the request per that operation. The outbox prevents losing dispatch intent after commit; it does not by itself guarantee exactly-once message delivery.

The worker and partner need appropriate idempotency or reconciliation. On timeout, the outcome may be uncertain, not definitely without effect.

### 11.2. Do not use a new command to mask an uncertain outcome

If the partner already created the order but the response was lost, retrying with a new operation ID can create a second order.

Keep the operation ID stable, query the outcome per contract, and provide a path for handling undetermined states. A local database rollback cannot delete an order already created in another system.

## 12. Database privileges, connection pools, and ORMs

### 12.1. Connection privileges should match the role

A request-handling application typically does not need privileges to alter schemas or grant database permissions to others. Separating runtime, migration, and administrative privileges limits the blast radius of bugs.

Database privileges complement business authorization. Having `UPDATE` permission on a table does not mean an actor can approve every request; lacking schema privileges also does not stop a cross-tenant `UPDATE`.

If using stored procedures to centralize operations, inspect both execute privileges and direct write privileges. A procedure cannot preserve system-wide invariants if another path still modifies the table while bypassing the rules.

### 12.2. Tenant context and connection pools

Some systems pass actor/tenant context into the database session or use row-level filtering policies.

Ensure:

- Context originates from application-verified context.
- It is set in a clear scope and does not leak to subsequent requests.
- Behavior when context is missing is explicitly defined.
- Connections returned to the pool do not carry stale context to another tenant.
- Background jobs and special query paths also set context properly.
- Roles and execution paths capable of bypassing policies are controlled.

If using row-level security, test with the actual runtime role and deployment configuration. A policy existing in the schema does not prove all actual queries are subject to it.

The database does not verify membership merely because the application sets a tenant variable in the session. The trustworthiness of the context still depends on the setup path and who has privileges to change it.

### 12.3. ORMs do not replace business rules

ORMs help map and access data, yet:

- A repository `findById` may omit tenant scope.
- An entity bound from a body may have sensitive fields assigned.
- Bulk/native updates may bypass entity-layer validation or versioning.
- Flushes may occur at different times than when the developer assumes the statement runs.
- Data already loaded into memory may no longer be fresh.
- Reading from a replica or cache may miss a recently committed decision.

Critical decision points must use data and consistency mechanisms that satisfy invariants, rather than assuming every repository read is current truth.

## 13. Tests required at the boundary

| Scenario | Outcome to prove |
| --- | --- |
| Tenant A actor uses tenant B request ID | No out-of-scope data read or written. |
| Modify tenant, approver, or price in body | Server-managed fields cannot be controlled. |
| Employee self-approves | Blocked per policy; no new approval decision. |
| Approve stale viewed version | Does not approve unintended newer content. |
| Edit line items concurrently with approval | Unapproved content never holds approved state. |
| Two commands reserve budget concurrently | Total reserved does not exceed permitted amount. |
| Two requests with different keys both dispatch order | Does not create two operations violating the invariant. |
| Retry after commit when response was lost | Receives status of the same operation per contract. |
| Failure after writing decision before updating state | All local changes roll back appropriately. |
| Failure after update before writing outbox | Does not commit decision missing required outbound intent. |
| Worker delivers duplicate | Does not multiply sensitive effects. |
| Duplicate cancellation or refund | Does not create phantom available budget/inventory. |
| Switch tenant on reused connection | Does not inherit stale context. |
| Bulk update or internal tools | Still subject to invariants or explicit exception authority. |
| Runtime role calls alternative data path | Does not accidentally bypass relied-upon policies. |

Tests for unique constraints, locking, isolation, and rollback should run at the integration level against an appropriate database. Mock repositories cannot prove real contention behavior.

To test race conditions, actively synchronize threads at relevant read/write points. Post-commit, inspect data and effects, not just HTTP status codes.

Constraint tests should also include NULL values and cross-tenant relationships. These cases are easily missed if only happy paths are tested.

## 14. Applied exercise

A request approval endpoint performs:

```text
1. Accept entire entity from body.
2. Check user has role MANAGER.
3. SELECT request by id.
4. If not approved yet, call partner to create order.
5. UPDATE state = ORDERED.
```

Redesign it:

1. Identify which fields the caller may send and which fields the server must establish.
2. Add authorization by tenant, department, object, and approval limit.
3. Bind the approval record to the content version.
4. Choose constraints and concurrency mechanisms for each invariant.
5. Identify changes that must belong to the same transaction.
6. Move external effects to an operation/outbox with a stable identifier.
7. Write one cross-tenant test, one concurrent content-edit test, and one post-commit lost-response test.

A clear design must explain not only "it was checked," but also "by what mechanism the condition remains protected until commit."

## 15. Key takeaways

The application–database boundary is where a caller's privileges are translated into operations using the system's data privileges. The application must establish the right actor, scope, and decision; the database must help enforce structure, relationships, uniqueness, and update conditions.

Protecting business logic here requires coordinating **scoped commands, object-level authorization, constraints, transactions, and concurrency control**. For external effects, add stable operations, outbox, and appropriate idempotency/reconciliation.

Persisted data, parameterized queries, or transactional methods are each components of assurance. Invariants hold only when those components together protect the exact same rule across every relevant read/write path.
