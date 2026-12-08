# Batch command authorization

## 1. A request containing multiple IDs does not create new permissions

In the **Batch Operations** chapter of Business Logic Security, batch command authorization is determining whether a caller is permitted to execute a batch command, and then verifying permissions for that command on each individual object and across the entire set of involved objects.

For example, an API allows a manager to approve multiple purchase orders in a single call:

```http
POST /order-approval-batches
Content-Type: application/json

{
  "items": [
    { "orderId": "O-101", "expectedVersion": 7 },
    { "orderId": "O-102", "expectedVersion": 4 },
    { "orderId": "O-999", "expectedVersion": 2 }
  ]
}
```

The caller is authorized to approve O-101 and O-102, but O-999 belongs to a different unit. The endpoint must not infer that permissions for the first two orders apply to the entire list. An account permitted to use the batch feature is also not implicitly permitted to approve every order in the tenant.

This topic directly protects business rules from approval bypasses, price tampering, object privilege escalation, and duplicate command submissions. The goal is to preserve the security requirements of each individual command while adding conditions that only emerge when multiple commands are combined.

According to [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/), operations using an ID from the client need to verify that the caller has permission to perform the action on the corresponding record. With batch operations, this principle must be applied to all requested objects, including IDs nested deep in the body.

## 2. Three layers of authorization decisions

### 2.1. Permission to invoke the batch feature

This is the question: is the actor allowed to use the `BATCH_APPROVE_ORDER` command?

An application may allow an employee to approve orders individually while only allowing team leads to use batch operations. This distinction is a valid business choice, provided it is clearly defined. Checks at the feature layer must be enforced on the server, regardless of whether the UI shows an "Approve multiple orders" button.

The deny-by-default principle and per-request authorization checks are presented in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). In this lesson's design, batch capability permission is an entry condition, not the entirety of the authorization decision.

### 2.2. Permission on each object and operation

For each item, at minimum the following must be determined:

| Component | Authoritative source | Question to answer |
| --- | --- | --- |
| Actor | Verified session/token and current account state | Who is actually requesting the command? |
| Tenant | Authenticated tenant context and membership | Within which scope is the actor acting? |
| Object | Database, tenant-scoped query | Which order will be affected? |
| Action | Endpoint contract or list of allowed commands | Is this approve, submit for approval, cancel, or edit? |
| Business attributes | Current order data and policy | Do the state, amount, unit, and creator satisfy the conditions? |
| Authorization relationship | Active assignments and delegations | Is the actor permitted to perform the action on this order? |

In the example, `APPROVE` requires the order to be in PENDING_APPROVAL, the actor to be assigned, the actor to be different from the creator, and the order value to be within the approval limit. A `READ_ORDER` permission does not substitute for this permission.

### 2.3. Conditions across the entire batch

There are rules that cannot be checked by examining each item in isolation:

- The total approval value in a batch does not exceed the assigned limit.
- A batch belongs to only one tenant and one command type.
- The same approval evidence cannot be used to satisfy two independent mandatory positions.
- Dependent orders must be in compatible states.
- The same object must not appear multiple times to inflate approval counts or cause repeated reversals.

The contract of an atomic batch can be expressed as follows:

```text
Allow batch when:
  actor has permission to use the batch feature
  AND every item is authorized for the exact action
  AND every item satisfies the state transition conditions
  AND the entire set of items satisfies the shared invariants
```

The "every item" condition must not be replaced by "there exists at least one valid item." If there is a cumulative daily limit, checking the sum of the current request is also insufficient; the consumed quota must be updated consistently against concurrent batches.

## 3. Implementation patterns prone to abuse

### 3.1. Checking only the first element

```java
Order first = repository.findById(command.items().get(0).orderId());
policy.requireApprove(actor, first);
repository.approveAll(command.orderIds());
```

An attacker places an authorized ID at the beginning and mixes out-of-scope IDs into the middle or end of the list. Varying input order is an important test variant because some code accidentally takes the tenant or owner from the first element as the context for all items.

### 3.2. Checking read permission instead of write permission

An API finds all orders that are "viewable" and then approves all of them. A report viewer may be able to read orders across multiple departments while only being allowed to approve within a narrow scope. Using the result of a read query as the set of objects to write strips the action of its meaning.

### 3.3. Checking correctly, then writing to a broader set

The check flow uses `allowedIds`, while the update statement uses `request.ids`. Another variant is a worker re-running a filter a few minutes later and picking up additional orders that were never checked. The issue lies in the authorized set differing from the set actually affected.

### 3.4. Aggregating permissions across items

Permission on O-101 cannot be used to approve O-102, nor can a `manager=true` attribute on one item serve as the decision for the entire batch. Similarly, two accounts sending requests together do not automatically form two independent approvers if they represent the same principal under separation-of-duties rules.

## 4. Design the request contract before optimizing

### 4.1. Accept only data necessary for the client's intent

For a dedicated approval endpoint, each item typically only needs an ID, expected version, and permitted business data such as an approval reason. Do not treat the following fields as authoritative values:

```text
actorId, approvedBy, tenantId, ownerId,
authorizationPassed, currentStatus, committedPrice
```

A tenant selected in the UI must still be verified against current membership. If the API allows administrators to act across tenants, it needs a separate policy, clear scope limits, and a recorded reason; do not use a `crossTenant=true` field to enable that capability.

If a batch accepts multiple action types, each `(actor, action, resource)` tuple and allowed action combinations must be checked. Designing a dedicated endpoint for a single command usually makes authorization evaluation and testing easier to understand.

### 4.2. Define rules for duplicate IDs

In the illustrative contract, duplicate IDs are rejected right at the structural validation step. Do not silently count the same ID twice to inflate decision counts or miscalculate quotas.

You may choose to normalize into a set if the business allows it, but the impact on order, results, and idempotency fingerprinting must be clearly documented. Two items with the same ID but different versions or contents should be treated as a conflict rather than arbitrarily picking the first or last element.

### 4.3. Limit inputs and referenced objects

Set limits on item count, body size, and the number of related objects that need to be read. An item can reference multiple resources such as orders, warehouses, cost accounts, and recipients. Do not check only `orderId` and assume the client-sent `warehouseId` or `budgetAccountId` also belongs to the right scope.

Batch limits help control authorization check costs, lock hold durations, and result payload sizes. Rate limiting purely by request count can allow a single request to carry far more work than many individual requests.

## 5. Explicitly choose atomic or partial success

### 5.1. Atomic batch

In the **all-or-nothing** model, if one item lacks permission or fails business conditions, no item is applied. With the O-101, O-102, O-999 example, the first two orders must remain unchanged when O-999 causes the batch to fail.

A database transaction is part of the implementation, but it does not cover external calls such as sending emails or payment requests. If an external command has already been issued before discovering an unauthorized item, rolling back internal data does not revoke that external command. You can write to an outbox inside the transaction and let a consumer execute it after commit, along with deduplication mechanisms.

### 5.2. Partial success batch

In the **best-effort** model, each item can succeed or be rejected independently according to the contract. Unauthorized items still must not be executed. The response needs to map results to a stable item reference rather than returning a single "batch succeeded" line.

Do not silently turn an atomic API into best-effort by filtering out forbidden IDs and processing the rest. The client needs to know clearly which model applies in order to decide on retries, reconciliation, and status display.

### 5.3. Invariants determine the transaction unit

If multiple items consume a shared quota together or jointly produce a single approval outcome, they may not be independent. Splitting them into separate transactions does not automatically protect the invariant of the whole group.

Define the business unit that must be accepted or rejected together. If only small atomic batches are supported, reject oversized batches and require splitting according to published rules; do not silently commit chunk by chunk while still claiming the whole request is atomic.

## 6. Place authorization decisions close to execution time

Recommended flow for a small atomic batch:

```text
Authenticate actor and tenant
  → check batch feature capability
  → validate structure, count, duplicate IDs
  → begin business transaction
  → read/lock tenant-scoped object set
  → verify all requested items were retrieved
  → check permissions, state, and version of every item
  → check shared invariants
  → apply state transitions + decisions + outbox
  → commit
  → return batch receipt
```

### 6.1. Do not ignore items that disappear after querying

A query `WHERE tenant_id = :tenant AND id IN (:ids)` may return fewer rows than the input. Do not treat that as a reason to skip the missing IDs in an atomic batch. Compare the set of unique requested IDs with the set actually retrieved, and reject according to the API's information disclosure policy if they do not match.

However, counting enough rows only proves the dataset was fetched; it does not prove `APPROVE` permission. Assignment, creator, state, and quota checks must still run.

### 6.2. Prevent time-of-check to time-of-use gaps

An order can change owner, state, or value after being checked. Row locks, version checks in the write statement, or other concurrency mechanisms must protect the attributes that affect the decision.

Locking order rows does not automatically lock the approval assignment table or permission policies. If permission revocation must take effect immediately before commit, coordinate with the revocation operation: for example, lock the relevant permission records or check the policy version with an atomic condition at the point of write. If the system chooses a different decision point, it must be clearly defined in the contract and tested against that point.

With shared quotas, two batches both reading "100 remaining" and each using 80 could both pass the check. Quota updates must have a mechanism to prevent exceeding the total, such as conditional updates or locking the quota record within the same transaction.

## 7. Java illustration: authorizing the full set before applying

The following code illustrates a small synchronous atomic batch. The repository, policy, and domain types are application components to be implemented; the example does not include the full API, idempotency mechanism, or IAM system.

```java
public record ApproveItem(UUID orderId, long expectedVersion) {}
public record ApproveBatch(List<ApproveItem> items) {}

@Service
public class BatchApprovalService {
    private final CurrentActor currentActor;
    private final BatchInputValidator inputValidator;
    private final OrderRepository orders;
    private final ApprovalPolicy policy;
    private final ApprovalDecisionRepository decisions;
    private final OutboxRepository outbox;

    // Constructor injection omitted.

    @Transactional(rollbackFor = Exception.class)
    public BatchReceipt approve(ApproveBatch command) {
        Actor actor = currentActor.requireAuthenticatedActor();
        policy.requireBatchApprovalCapability(actor);

        List<ApproveItem> requested = inputValidator.validate(command.items());
        // Validates non-empty, size limit, nulls and duplicate order IDs.
        List<UUID> ids = requested.stream()
            .map(ApproveItem::orderId)
            .sorted()
            .toList();

        List<Order> locked = orders.lockAllInTenant(actor.tenantId(), ids);
        Map<UUID, Order> byId = locked.stream().collect(
            Collectors.toMap(Order::id, Function.identity()));

        if (!byId.keySet().equals(new HashSet<>(ids))) {
            throw new BatchNotProcessableException();
        }

        ApprovalPolicyScope scope = policy.acquireStableScope(actor, locked);
        for (ApproveItem item : requested) {
            Order order = byId.get(item.orderId());
            policy.requireApprove(scope, actor, order);
            order.requirePendingApproval();
            order.requireVersion(item.expectedVersion());
        }
        policy.requireBatchInvariants(scope, actor, locked);

        UUID batchId = UUID.randomUUID();
        for (Order order : locked) {
            ApprovalDecision decision = order.approveBy(actor.id(), batchId);
            decisions.append(decision);
            outbox.append(OrderApproved.from(order, decision));
        }
        orders.flush();
        return BatchReceipt.approved(batchId, ids);
    }
}
```

Meaning of the key components:

- `CurrentActor` obtains the identity from the server-side authentication context, not by reading actor from the body.
- `lockAllInTenant` scopes by tenant and locks in a stable order enforced by the repository. Simply passing a sorted list does not guarantee the database acquires locks in that order.
- `acquireStableScope` represents the mechanism for keeping permission/quota decisions consistent with the application's revocation and concurrency policies. This is an application-implemented component, not a built-in Spring API.
- The check loop completes across all items before the apply loop. This avoids premature effects and makes authorization errors easier to understand.
- The transaction must still roll back if an error occurs during the apply loop or during flush/commit. Pre-checks do not replace database constraints.
- Decisions, order updates, and the outbox must participate in the same appropriate transaction/resource. `append` here does not immediately call an external service.

With Spring, the default rollback configuration does not treat all checked exceptions as rollback triggers. The example declares `rollbackFor = Exception.class` to explicitly express the illustrative flow's requirement; check the actual configuration. See [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/rolling-back.html).

The method must also be invoked through the configured transaction mechanism. In proxy mode, an internal call `this.approve(...)` does not trigger the transaction through the proxy. Details are in [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 8. Bulk SQL must not widen the authorized set

This is a common mistake after a performance optimization pass:

```sql
UPDATE purchase_order
SET status = 'APPROVED'
WHERE id IN (:request_ids);
```

The statement does not express tenant, state, version, or assignment. If the preceding check only covered a subset, the statement will write more broadly than the authorized set.

A design using bulk updates must preserve guarantees equivalent to the domain flow:

1. The set of IDs being written is the exact validated set, not re-fetched from a mutable filter.
2. The tenant comes from a trusted context and is bound in the query.
3. Version and state are protected at write time.
4. Authorization conditions are not lost when translating from Java to SQL.
5. The row count and identities of affected rows are verified against expectations; a single missing row rolls back an atomic batch.
6. Decision records, quotas, and the outbox remain consistent with the modified rows.

Use bound parameters for values and lists; never concatenate client-provided IDs or filter expressions directly into SQL. With JPA bulk updates, also manage persistence context consistency according to the ORM API in use; do not re-read stale entities in the same context and conclude the state is right.

If row-level security is additionally deployed, treat it as a defense-in-depth layer and verify the database permissions of the application connection. It does not automatically implement separation of duties or domain approval limits. PostgreSQL describes cases where an owner, superuser, or role can bypass row security in [Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

## 9. Asynchronous jobs and "select all" operations

### 9.1. Job submission permission differs from item execution permission

A job may run after the original session has expired, permissions have been revoked, or an order has changed state. Store the actor, tenant, action, and requested scope in the server-managed job record. The worker must not replace the actor with a full-privilege service account and approve all IDs.

Explicitly choose one of the models:

| Model | What must be defined |
| --- | --- |
| Evaluate current permissions at execution time | Worker loads and checks appropriate permissions before applying each unit of work |
| Time-bounded delegation | Scope, action, expiration, revocation mechanism, and delegation usage are verified |
| Permission snapshot at a published decision point | Explicitly accept the risk of permission changes after that point and bound the approved scope |

Do not merely store `authorized=true` without principal, scope, timestamp, and verification mechanism. Business state, version, and invariants still need to be checked at apply time even when a valid delegation exists.

Permissions to view progress, download results, retry, and cancel a job must also be checked against the specific job. An unguessable `jobId` does not replace authorization controls.

### 9.2. "All search results" is a scoped command

The client can send a filter for "all pending orders," but cannot self-determine that the filter covers all tenants or all departments. The server must intersect the filter scope with the permitted action scope.

To prevent the set from changing between preview and execution, a server-managed selection manifest can be created: actor, tenant, action, list of IDs/versions, expiration, and selection identifier. The manifest fixes the intent; it does not replace checking current permissions at execution time under the chosen policy.

If using dynamic selection instead of a snapshot, explicitly document that newly matching objects may be included and still check each object individually. Do not allow a filter originally meant for report export to be reused directly as batch approval authorization.

## 10. Retries, error results, and audit trails

### 10.1. Idempotency does not replace authorization

For an atomic batch with an idempotency key, the result storage scope must bind tenant, actor, action, and a stably defined payload fingerprint. Reusing the same key with a different set of IDs or versions must be handled as a conflict under the contract.

When returning an old receipt, still verify that the caller is permitted to retrieve that result under current policy. Actor A's key must not allow actor B to read A's order list or approval results.

A new key also does not permit re-approving an already completed order. State machines, unique decision constraints, and consumer deduplication continue to protect the domain.

### 10.2. Errors must not become an object enumeration API

A batch containing unauthorized IDs can leak orders from another tenant if the response returns owner, price, or state details. Design error codes according to the level of information the actor is allowed to know.

For example, for non-existent or out-of-scope IDs, the application can return the same "cannot process object" result. For an order that the actor can read but cannot approve, an appropriate level of business reason can be given. This is a contract choice, not a requirement to return the exact same code for every error.

Server-side audit should record actor, tenant, action, batch ID, item count, and authorization decisions needed for investigation. Do not log raw tokens or full sensitive data of rejected orders. Rejection audits may be retained even when the business transaction rolls back; do not confuse such a record with a successful approval decision.

## 11. Testing logic attack scenarios

Each group of negative cases needs a positive control with a valid actor, data, and format on dedicated fixtures. Snapshot data before the request and re-read it in a new transaction afterward; do not only compare HTTP status or use managed JPA entities as both snapshots.

| Scenario | Variants to try | Oracle to prove |
| --- | --- | --- |
| Mixing forbidden IDs | Place ID at start, middle, end | Atomic batch changes no orders |
| Cross-tenant | A tenant B ID in tenant A's batch | No modification or leakage of B's data |
| Wrong action | Actor has read permission but not approve permission | No approval decision created |
| Self-approval | One item created by the actor among other items | Separation-of-duties rule still applies |
| Duplicate IDs | Repeat same ID, or different expectedVersion | Handled per contract; decision count does not increase |
| Total exceeded | Individual orders below limit but sum exceeds | Does not bypass batch-wide invariant |
| Quota race | Two batches consuming part of the same quota | Post-commit total does not exceed ceiling |
| State change | An item processed by another request after precheck | Does not write based on stale state |
| Permission revocation | Revoke between submit and worker | Behavior matches published permission model |
| Failure writing last item | Inject persistence error after earlier changes | Atomic batch leaves no partial data or outbox |
| Replay | Same key/same payload, same key/different payload | Does not create duplicate decisions or mis-scoped receipts |
| External writes | Fake consumer processing related outbox | No effects generated from rejected batch |

For race tests, use barriers/latches at controlled contention points rather than relying on a sleep interval. For asynchronous flows, inspect both enqueued commands and post-consumer effects; a single read right after the response is insufficient to prove no delayed effects occurred.

If tests use session cookies with CSRF enabled, provide a valid token when testing authorization. A missing CSRF token can cause the request to be blocked before reaching the authorization flaw being tested. Similarly, the body must be valid so a parse error does not produce a false negative test.

## 12. Design exercise

A team lead is allowed to approve orders for department A, except orders they created themselves. The per-batch limit is 100 million VND and the remaining daily limit is 150 million VND. These numbers are solely for the technical test model.

Batch X contains three orders: 40 million allowed, 30 million self-created by the team lead, and 20 million belonging to department B. Batches Y and Z run concurrently, each containing valid orders totaling 90 million.

Determine:

1. Where do feature permission, per-object permission, and batch-wide invariants live?
2. Under the atomic model, what data must remain unchanged after X?
3. How should the quota record be protected so that Y and Z do not jointly exceed the remaining daily limit?
4. If moved to an asynchronous job, what trusted information does the worker need and what must it re-verify?
5. What response and audit allow investigation without leaking department B's information?
6. Which test cases prove that bulk SQL optimization still writes only to the authorized set?

Batch command authorization is done properly when a multi-item request still satisfies all permissions and conditions of each single command while preserving group-wide invariants at execution time.
