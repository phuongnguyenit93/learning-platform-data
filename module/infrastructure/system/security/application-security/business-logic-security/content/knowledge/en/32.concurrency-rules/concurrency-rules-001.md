# Concurrent command model — Business command model under concurrent processing

## 1. Why is a concurrent command model needed?

A command is a request to execute **a meaningful business action**, such as approving a purchase request, cancelling an order, reserving budget, or modifying a record's content.

Two concurrent commands may each be valid when checked individually, yet produce an incorrect result when writing data together. For example, two approval requests both see sufficient remaining budget and then both reserve funds exceeding the limit. A user may also intentionally send multiple requests to exploit the gap between check and update.

This lesson belongs to the **Concurrency Rules** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The focus is on protecting business invariants, object-level permissions, and workflows when commands compete, are retried, or run across multiple instances.

After this lesson, you can:

- Describe a command by its intent, actor, object, preconditions, and effects.
- Identify which commands conflict, even when they write to two different objects.
- Distinguish between version checking, transactions, and idempotency.
- Choose atomic enforcement points for state, budget, and effect traces.
- Determine valid outcomes under retries, timeouts, deadlocks, or permission revocation.
- Design tests based on post-commit invariants.

The SQL examples use PostgreSQL; the Java examples use a Spring service model with JDBC or an equivalent repository. Characteristics stated specifically for PostgreSQL should not be assumed to apply identically to every database management system.

## 2. Command, request, and transaction attempt are three distinct concepts

### 2.1. A command represents business intent

For example:

> Approve purchase request R-51 at version 8 that the approver viewed.

A DTO can be:

```java
public record ApprovePurchaseRequest(
        UUID requestId,
        long expectedVersion,
        String idempotencyKey
) {}
```

The DTO does not contain `approved=true`, the budget balance observed by the client, the approver role, or the tenant ID for the server to trust and write directly.

Tenant and actor are obtained from the server-side authenticated context. The server reads the amount, currency, and budget account from the exact version of the request being approved.

### 2.2. One command can be delivered across multiple requests

A client sends a command and loses the response. When resent, it may still be the same intent, not a new approval.

It is necessary to distinguish:

| Identifier | Purpose | Cannot replace |
|---|---|---|
| Idempotency key or command identity | Identify a single intent within a defined scope | Sender's permissions |
| Request ID / correlation ID | Track a single transport attempt, call chain, or log | Unique business effect identity |
| Transaction attempt ID | Distinguish execution retries after technical failures | Stable command identity |
| Aggregate ID | Identify the business object | Version the user viewed |
| Expected version | Bind the operation to the observed state | Preventing replay of the same effect after commit |

One command may go through two HTTP requests and three transaction attempts, but must produce only one committed business effect.

### 2.3. What should a command contract define?

For each command type, it should explicitly specify:

- Which actor is permitted to execute it, on which object and scope.
- Which state, version, and evidence must exist prior to execution.
- Which data is fetched from the server, and which data is proposed by the user.
- Which resources are read to decide and written to produce effects.
- Which conditions must still hold true at commit time.
- How to handle duplicate commands, stale versions, business errors, and unknown outcomes.
- Which effects reside in the database, and which reside in external systems.

This can be modeled as:

```text
execute(state, command, authenticatedContext)
    -> REJECTED(reason)
    or
    -> COMMITTED(newState, stableResult, events)

For every COMMITTED result:
    business invariants remain true.
```

This is a decision model; it does not mean the entire system must use a single global lock or process every command sequentially.

## 3. Running scenario: approval and budget reservation

A platform allows submitting and approving purchase requests.

The simplified model in this lesson has four states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit
    SUBMITTED --> DRAFT: Revise
    SUBMITTED --> APPROVED: Approve and reserve budget
    SUBMITTED --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel and release reserved budget
    CANCELLED --> [*]
```

This scope does not yet include disbursement or irreversible procurement execution. If the system adds those actions, corresponding states and cancellation rules must be added; do not continue allowing cancellation of every approved order under the simplified model.

### 3.1. Rules of the illustrative application

- A requester cannot self-approve their own request.
- Only users with permission for the exact tenant and cost center may approve.
- Approval must be bound to the exact content version that was viewed.
- An APPROVED request reserves a budget amount equal to the approved amount.
- Total reserved budget must not exceed the limit.
- Cancelling an approved request releases the reserved amount exactly once.
- Modifying the content of a SUBMITTED request via the Revise command transitions it back to DRAFT.
- Each successful business change increments the version.

In the example, monetary amounts are stored as integers in the minor currency unit defined by the application for each currency. Positivity, value range, currency, and boundary conversions must be validated; do not use `double` for budget decisions.

### 3.2. Two different requests still compete

Budget B has a limit of 100 units, with nothing reserved yet. Two requests R-51 and R-52 both require 80 units.

Each Approve command looks valid on its own. If both commit successfully, the total reserved amount is 160, violating the limit.

Locking R-51 and R-52 individually or checking each request's individual version does not protect the shared budget B. **Conflict scope must be derived from invariants, not solely from URLs or aggregate IDs.**

## 4. Write invariants before choosing locking mechanisms

### 4.1. Purchase request invariants

1. A request belongs to exactly one tenant and one valid budget context.
2. APPROVED can only be reached from SUBMITTED via a valid approval action.
3. The approver differs from the requester.
4. The approved version contains the exact amount, currency, line items, and information affecting the decision.
5. Only one new change may commit based on the same version in a contract using strict expected version.
6. CANCELLED cannot revert to APPROVED merely because an old command arrives late.

The version must increment whenever any data that alters the meaning of the decision is modified. Incrementing the version only on state transitions without incrementing on price changes defeats the "approve exact version" mechanism.

### 4.2. Budget invariants

With a reserve-and-release-only model:

```text
0 <= reservedMinor <= limitMinor

reservedMinor of budget B
    = sum of amountMinor of APPROVED requests currently reserving budget B
```

The second equality is a relationship across multiple records. A simple `CHECK` on the budget row alone does not prove the total reserved amount matches the requests.

Update steps may temporarily be out of sync inside an uncommitted transaction. What must be guaranteed is that related changes commit or roll back together and no other write path breaks that relationship.

### 4.3. Command effect invariants

```text
A committed command identity
    -> one stable result
    -> creates no additional budget reservation or release upon retry.
```

Idempotency constraints do not replace budget limits. An attacker can send many different command identities; each new command must still be subject to the current state, permissions, and limits.

## 5. Conflict model between commands

### 5.1. Consider business-meaningful read sets and write sets

Two commands can conflict if:

- They modify the same state or version.
- One command modifies data that the other command uses as a permission or eligibility condition.
- They share a finite resource.
- They compete for a unique key or a once-only effect.
- One command revokes a permission that the other command relies on to produce an effect.

The read set does not consist only of rows queried directly. A condition like "total number of approved requests is less than N" depends on an entire set of records as well as records that might be inserted.

### 5.2. Illustrative conflict matrix

| Command pair | Why do they conflict? | How it is handled in the model |
|---|---|---|
| Approve R / Approve R | Same version, state, and reservation | Lock or CAS on R, plus ledger |
| Approve R / Revise R | Approval decision might rely on stale content | Expected version and controlled state transition |
| Approve R / Cancel R | Same source state and budget effect | Serialize on R, check version |
| Approve R1 / Approve R2 sharing B | Same budget capacity | Conditional update on B |
| Cancel R1 / Approve R2 sharing B | One releases, the other reserves | Changes to B are subject to the same atomic mechanism |
| Approve R / RevokeGrant G | Permission may be revoked before writing | Shared ordering mechanism if strict revocation is required |
| Two requests with same idempotency key | Same identity, possibly different payload | Unique constraint and payload verification |
| Two commands in independent tenants and budgets | No shared invariant in the example | Can execute in parallel |

There is no need to serialize independent commands. Conversely, splitting them across two endpoints, two services, or two partitions does not eliminate a business conflict.

### 5.3. Fix the semantics of expected version

In the example, Approve, Revise, and Cancel all bind to the observed version.

If Approve and Cancel both send `expectedVersion=8`:

- Cancel commits first: request becomes CANCELLED, version increments; Approve is rejected.
- Approve commits first: request becomes APPROVED, version increments; Cancel with version 8 is rejected.
- Afterwards, an authorized user can issue **a new Cancel command**, based on the new version, to cancel according to allowed rules.

A product might choose the semantics "cancel the current state if still cancellable," without binding to the observed version as above. In that case, Approve followed by Cancel could both succeed in a valid order. That is a decision about command semantics, not a bug for a locking mechanism to decide on behalf of the product.

## 6. Execution schedules that expose bugs

### 6.1. Check first, update later

Suppose the application reads the budget and computes in Java:

```java
// Bug illustration: condition and update are not protected together.
Budget budget = budgetRepository.find(budgetId);
if (budget.available() >= amount) {
    budgetRepository.saveReserved(budgetId, budget.reserved() + amount);
    requestRepository.markApproved(requestId);
}
```

A possible execution schedule is:

| Step | Command A | Command B |
|---|---|---|
| 1 | Read reserved = 0, limit = 100 | |
| 2 | | Read reserved = 0, limit = 100 |
| 3 | Check 80 <= 100: pass | |
| 4 | | Check 80 <= 100: pass |
| 5 | Write reserved = 80, approve R-51 | |
| 6 | | Write reserved = 80, approve R-52 |

Result: two APPROVED requests totaling 160, while the budget counter only records 80. This is both a lost update and a violation of the relationship between request states and budget.

Changing to an addition `reserved = reserved + 80` may avoid losing the update, but without attaching the limit condition to the atomic operation, `reserved` can become 160. Fixing one symptom does not necessarily protect the entire invariant.

### 6.2. Write skew when checking a sum and writing two different rows

Another approach is to compute `SUM(amount)` of approved requests, check that enough remains, and then approve a new request.

Two transactions can both read the old sum and write two different requests. They do not necessarily contend on the same row for row locking to block them automatically.

The aggregate condition must be protected, for instance using a shared budget row updated atomically, a complete locking protocol, or appropriate SERIALIZABLE isolation. Simply adding `@Version` to each individual request does not cover that aggregate condition.

## 7. Choose atomic enforcement points for each invariant

### 7.1. Transactions protect a group of changes together

For the Approve command in the example, changes that must commit together include:

```text
reserve budget
+ create reservation record
+ transition request to APPROVED and increment version
+ record command result
+ write business audit in the database
+ write outbox
```

If one step fails, preceding steps must not commit separately.

However, wrapping everything in a transaction does not automatically make all concurrent checks correct. Isolation and locking statements or conditional updates must still cover the data on which the invariant depends.

### 7.2. Different tools have different scopes

| Mechanism | What does it protect well? | Limitations to remember |
|---|---|---|
| Conditional UPDATE | Condition and mutation on the updated resource | Must check row count; does not automatically cover multi-row relationships |
| Optimistic locking / CAS | Write only if version is still valid | Version of one object does not protect a shared budget |
| SELECT FOR UPDATE | Decide and modify on locked rows | Does not lock non-existent rows or records that might be inserted |
| Unique constraint | Only one record per business key | Key must have the right scope; errors must roll back appropriately |
| SERIALIZABLE | Detects non-serializable execution within DB scope | Requires retrying the entire transaction; sequential logic must still be right |
| Application-level resource locks | Assists coordination under a proper protocol | All writers must obey; local locks do not cover other instances |
| Idempotency ledger | Identifies commands that already produced an effect | Does not grant permissions and does not replace resource limits |

Not every tool is needed for every command. Specify the exact mechanism protecting each invariant and how they coordinate.

### 7.3. Conditional budget update

A partial PostgreSQL schema can be:

```sql
CREATE TABLE budget_account (
    tenant_id       uuid   NOT NULL,
    id              uuid   NOT NULL,
    currency        text   NOT NULL,
    status          text   NOT NULL,
    limit_minor     bigint NOT NULL CHECK (limit_minor >= 0),
    reserved_minor  bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id),
    CHECK (reserved_minor >= 0 AND reserved_minor <= limit_minor)
);
```

The budget reservation statement, using named parameter notation of the data access layer:

```sql
UPDATE budget_account
SET reserved_minor = reserved_minor + :amount
WHERE tenant_id = :tenantId
  AND id = :budgetId
  AND currency = :currency
  AND status = 'OPEN'
  AND :amount > 0
  AND :amount <= limit_minor - reserved_minor;
```

The server takes `:amount`, `:currency`, and `:budgetId` from the locked and validated request, not from a client-supplied balance.

- One row updated: the budget reservation step succeeded within the current transaction.
- Zero rows updated: must not proceed to mark the request APPROVED.
- Success of the UPDATE statement is not success of the entire command until commit.

The condition uses the difference `limit_minor - reserved_minor` over a constrained non-negative domain, instead of precomputing a sum that risks overflow. Input range validation and all other monetary calculations must still be checked in the application.

In PostgreSQL READ COMMITTED, an UPDATE encountering a row currently being updated may wait, then re-evaluate the condition on the updated version. This is the basis for this single-row budget condition pattern; it is not a guarantee for arbitrary aggregate queries. See [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

### 7.4. Version protects the exact observed decision

A CAS pattern for request state:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_by = :actorId,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :requestId
  AND state = 'SUBMITTED'
  AND version = :expectedVersion;
```

Exactly one row modified must be verified. Otherwise, the command must not proceed as if approved.

This SQL statement only illustrates state and version control; it does not replace requester validation, object-level permissions, and budget checks. Related steps must be within the same transaction.

Even if the request row is already locked, keeping the version condition clarifies the contract and catches improper write paths. With an ORM, understand which operations actually participate in the version mechanism; do not assume every bulk update or manual SQL is automatically protected.

## 8. Command identity and stable results

### 8.1. Idempotency key scope

One API design choice is:

```text
(tenantId, authenticatedActorId, commandType, idempotencyKey)
```

The key must bind to a fingerprint of the intent, including at least the target object, expected version, command type, and business parameters that affect the outcome.

Tenant and actor in the key scope are obtained from the server. The fingerprint must not include request ID or transaction attempt ID because they change across retries.

Do not use ambiguous string concatenation to build the fingerprint. A canonical, versioned representation that distinguishes fields, types, and values is required. Hashing assists content comparison; it does not authenticate the sender and does not grant permissions.

### 8.2. Receipt record in the same transaction

Simplified schema:

```sql
CREATE TABLE command_receipt (
    tenant_id         uuid NOT NULL,
    actor_id          uuid NOT NULL,
    command_type      text NOT NULL,
    idempotency_key   text NOT NULL,
    intent_digest     text NOT NULL,
    command_id        uuid NOT NULL,
    status            text NOT NULL,
    result_id         uuid,
    PRIMARY KEY (
        tenant_id, actor_id, command_type, idempotency_key
    ),
    CHECK (status IN ('IN_PROGRESS', 'COMPLETED')),
    CHECK (status <> 'COMPLETED' OR result_id IS NOT NULL)
);
```

The example stores only successful receipts in the same transaction as the effect. The `IN_PROGRESS` row is created inside the transaction and must be completed before commit. A crash before commit rolls back both the receipt and the effect.

The `CHECK` constraint above only validates per-row shape; the application must still ensure it never commits an `IN_PROGRESS` receipt in this model.

One way to claim the key is:

```sql
INSERT INTO command_receipt (
    tenant_id, actor_id, command_type, idempotency_key,
    intent_digest, command_id, status
)
VALUES (
    :tenantId, :actorId, 'APPROVE_PURCHASE_REQUEST', :key,
    :digest, :commandId, 'IN_PROGRESS'
)
ON CONFLICT (
    tenant_id, actor_id, command_type, idempotency_key
) DO NOTHING;
```

If the insert does not create a new row, the data access layer reads the existing receipt with a subsequent statement in the READ COMMITTED transaction, then compares the fingerprint and result.

The unique constraint coordinates concurrent inserts; do not replace it with "SELECT finds none, then INSERT" without a constraint. Do not use upsert to overwrite the digest of an earlier command. Conflict syntax and behavior are described in [PostgreSQL — INSERT](https://www.postgresql.org/docs/18/sql-insert.html).

### 8.3. The result of an execution is not the current state

Suppose an approval committed at version 9. Later, a valid cancellation command transitions the request to CANCELLED at version 10.

Retrying the old approval command may return:

```text
Command already applied:
    approvedAtVersion = 9
    originalResultId = result-51
```

That does not mean the current state is still APPROVED. The API should distinguish the historical result of a command from a current-state query.

Before returning a receipt or historical result, permission to read the result and access the object must still be checked according to policy. Holding an idempotency key does not equate to holding permanent access rights.

## 9. Structuring the Approve service in Java

### 9.1. Scope of guarantees in the example

The code uses a PostgreSQL READ COMMITTED transaction. Purchase requests, budgets, approval grants, receipts, reservations, audit logs, and outbox all reside in the same database and the same transaction manager.

The repositories and types represent contracts to implement. This is not a standalone program that can be copied and run immediately.

To also illustrate permission revocation, the approver's grant is read and locked in the database. Revocation operations must modify the exact grant using a compatible locking protocol. If the authoritative permissions reside in an external system or are only taken from a stale token, the same guarantee cannot be claimed.

### 9.2. Execution service

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public ApprovalResult approve(
        ApprovePurchaseRequest command,
        AuthenticatedActor actor
) {
    commandValidation.requireValid(command);

    PurchaseRequest request = requests.lockByTenantAndId(
            actor.tenantId(), command.requestId())
            .orElseThrow(RequestNotAccessibleException::new);

    ApprovalGrant grant = grants.lockCurrent(
            actor.tenantId(), actor.id(), request.costCenterId());

    grant.requireApprovePermission(actor, request);

    CommandScope scope = new CommandScope(
            actor.tenantId(),
            actor.id(),
            "APPROVE_PURCHASE_REQUEST");

    String digest = fingerprints.forApproval(scope, command);

    ReceiptClaim claim = receipts.claimOrLoad(
            scope, command.idempotencyKey(), digest);

    if (claim.isReplay()) {
        claim.requireSameIntent(digest);
        access.requireReadCommandResult(actor, request, claim.resultId());
        return results.loadApprovalResult(claim.resultId());
    }

    request.requireState(RequestState.SUBMITTED);
    request.requireVersion(command.expectedVersion());
    request.requireApproverDifferentFromRequester(actor.id());
    request.requireValidAmountAndCurrency();

    int reserved = budgets.reserveIfAvailable(
            request.tenantId(),
            request.budgetId(),
            request.currency(),
            request.amountMinor());

    if (reserved != 1) {
        throw new BudgetUnavailableException();
    }

    reservations.insertHeldUnique(
            request.tenantId(),
            request.id(),
            request.budgetId(),
            request.currency(),
            request.amountMinor());

    int approved = requests.markApprovedIfVersionMatches(
            request.tenantId(),
            request.id(),
            command.expectedVersion(),
            actor.id());

    if (approved != 1) {
        throw new CommandConflictException();
    }

    ApprovalResult result = results.createApprovalResult(
            claim.commandId(),
            request.id(),
            command.expectedVersion() + 1);

    receipts.complete(claim, result.id());
    audit.appendApproved(request, actor, claim.commandId(), result);
    outbox.appendApprovalCommitted(
            claim.commandId(), request.id(), result.appliedVersion());

    return result;
}
```

### 9.3. What the code must actually guarantee

- `lockByTenantAndId` uses a tenant-scoped query with a row lock, not an object read from a stale cache.
- Actor identity is produced by the authentication layer; do not bind permissions or tenant from the command JSON.
- `lockCurrent` holds the matching grant until the end of the transaction; revocation paths use the same protocol.
- `claimOrLoad` uses a unique constraint and conflict handling; it only returns replay when a committed result exists and the fingerprint matches.
- `reserveIfAvailable` executes the conditional UPDATE described earlier, rather than reading the balance and writing separately.
- `insertHeldUnique` has a unique business key `(tenantId, requestId)` in a model that does not reopen cancelled requests. Reservation records are not deleted merely to allow retries.
- Any exception breaking a precondition must roll back the entire transaction.
- Success results may only be emitted after commit; publishers must not dispatch events from an uncommitted outbox.

If the transaction fails after updating the budget but before completing the receipt, all reservations, state changes, and the new receipt must roll back.

A variant that also stores business errors in the receipt can be valid, but requires dedicated design: which errors count as stable results, which allow retries, and when the receipt commits. Never infer that an existing receipt means the command succeeded.

### 9.4. Transaction configuration is part of implementation

In Spring proxy mode, self-invocation does not pass through the transaction interceptor. Rollback rules must also be configured properly for exception types: default settings do not treat every checked exception as a rollback trigger. See [Spring — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

Repository statements must use the same open transaction. A repository opening an independent transaction, misusing `REQUIRES_NEW`, or a background task on a different connection can break the "commit together" guarantee.

## 10. Cancellation commands must coordinate with approval commands

### 10.1. Cancelling before approval

Cancel on SUBMITTED, with a matching expected version:

- Check object-level cancellation permission.
- Transition to CANCELLED and increment version.
- Do not release budget because no reservation exists yet.
- Write receipt, audit, and outbox in the same transaction.

A subsequent Approve command must not revive the request from CANCELLED.

### 10.2. Cancelling after approval

Cancel on APPROVED uses the recorded reservation, not a refund amount taken from the client request.

The flow can be:

```text
lock request
-> check permission and receipt
-> check state, expected version
-> read HELD reservation of the request
-> release that exact amount on the budget
-> transition reservation to RELEASED
-> transition request to CANCELLED, increment version
-> write result, audit, outbox
-> commit
```

Updates must follow the same synchronization mechanism as Approve. If the reservation or balance is inconsistent, do not mark cancellation successful and ignore the error.

Two Cancel calls must not release budget twice. The receipt handles retries with the same identity; request state, reservation state, and business constraints block even cases where the client changes identity.

### 10.3. Do not alter version to bypass conflicts automatically

When Cancel or Approve is rejected due to a stale expected version, do not fetch the new version and re-execute automatically as the same user decision.

The user may have viewed a different amount or a different state. The client must re-read and form a new intent if the business rules require re-confirmation. Retrying a technical transaction failure and creating a new command after a business conflict are two different things.

## 11. Errors, retries, and unknown outcomes

### 11.1. Do not lump all errors into "retry"

| Result or error | Expected handling |
|---|---|
| Invalid command input | Fix input; do not blindly retry |
| No permission on object | Reject; do not switch actor or tenant to work around it |
| Expected version mismatch | Read new state, consider new intent |
| Insufficient budget | Report business result; do not auto-approve after altering amount |
| Rolled-back deadlock or serialization failure | May retry the entire transaction with a cap |
| Lock timeout | Abort/roll back attempt properly, then consider a bounded retry |
| Connection lost when COMMIT completion is unknown | Keep command identity, reconcile receipt and authoritative state |
| External effect with unknown outcome | Reconcile or retry using the receiver's idempotency mechanism |

A transaction retry reuses the original intent and idempotency key, but re-reads required data in a new transaction. Do not reuse entities read from an old attempt to skip current checks.

Under the success-receipt model in this lesson, a budget error rolls back the transaction so no success result is stored. If the user deliberately resubmits later, conditions are re-evaluated. If the product wants business errors to be a stable command outcome, design explicit rejection storage and publish those semantics.

### 11.2. Retries must wrap outside the transaction

Once a transaction has been marked for rollback or has failed, do not continue running remaining steps inside that same transaction.

Conceptual structure:

```text
bounded retry policy
    -> open a new transaction attempt
    -> re-read and re-validate
    -> execute
    -> commit or roll back
```

Backoff and jitter can reduce multiple clients contending simultaneously. Cap the attempt count, total duration, and rate per actor or resource.

Do not retry every unique violation as a normal contention error. A receipt key violation may be a valid duplicate or an intent conflict; another business key violation may indicate flawed logic. Classify by constraint and context.

### 11.3. Timeout does not prove rollback

An important scenario:

```text
DB has COMMITTED.
Response was lost.
Client sees a timeout.
Client resends the same command.
```

The retry needs to locate the committed receipt, verify permissions, and return the previous result. Generating a new key can break correlation with the original intent, even though domain constraints must still prevent duplicate effects.

Reconciliation must use a read source with appropriate guarantees, such as the primary database of that transaction. A lagging replica or cache might report "receipt not found" even though the previous attempt committed.

Not finding a receipt is also not always enough to conclude the old transaction finished: it might still be running. Claiming via a unique key or a reconciliation mechanism must coordinate with an in-flight attempt, rather than starting an unprotected external effect.

## 12. Isolation, lock ordering, and scope of guarantees

### 12.1. SERIALIZABLE does not substitute for business rules

A transaction running serially that still allows a requester to self-approve remains wrong even at the highest isolation level. SERIALIZABLE only resolves concurrency anomalies within the database's guarantee scope.

PostgreSQL may abort a transaction when it detects a serialization anomaly; the application must retry the entire decision and update in a new transaction. Details are described in [PostgreSQL — Serializable Isolation](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-SERIALIZABLE).

If choosing this isolation level to protect an aggregate condition, all related write paths must participate in a compatible protocol. Do not mix unprotected write paths and expect a single SERIALIZABLE endpoint to protect the entire system.

### 12.2. Consistent lock ordering

The Approve example has the order:

```text
purchase request
-> approval grant
-> receipt lock
-> budget account
-> dependent records
```

Other commands must design a compatible order. When a command affects multiple requests or multiple budgets, it may be necessary to sort locks by a stable identifier order within each resource group.

Do not lock the budget first and then wait for a request in one write path, while another path holds the request and waits for the same budget without assessing deadlocks.

PostgreSQL holds relevant row locks until the end of the transaction and has deadlock detection. The documentation recommends acquiring locks in a consistent order to reduce deadlocks. See [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Even with a good locking protocol, remaining contention errors still need handling. Never hold a transaction open while waiting for user confirmation, calling slow services, or performing long file processing.

### 12.3. Permission revocation is a race that must be defined

In the example, Approve and RevokeGrant contend on a grant row:

- If RevokeGrant commits first, Approve reads the revoked grant and is rejected.
- If Approve already holds the grant lock, RevokeGrant waits; Approve may commit first and then revocation completes.

Thus, the system establishes an ordering rather than having an unchecked stale permission in cache.

This is not a mechanism to "undo every approval that just happened." If policy requires cancelling prior approvals, a separate business command is needed.

For time-bounded permissions, specify the exact point at which validity is evaluated. Row locks do not stop the clock. If permissions and decision data live in another system, design versioning, delegation, or a separate protocol; a local transaction cannot lock arbitrary external sources.

### 12.4. Write paths that must all participate

Invariants must be protected even when changes come from:

- User-facing APIs.
- Background jobs and retry tasks.
- Imports, synchronization, and message processors.
- Admin tools.
- Budget limit update commands.
- Operational data-fix scripts that are authorized.

For example, a limit-reduction command must verify the new limit is not below the reserved amount, and contend properly with budget reservation commands. You cannot protect only the Approve endpoint while letting an admin tool write arbitrarily to the same data.

## 13. Multiple instances, queues, and distributed locks

### 13.1. JVM locks are strictly local

`synchronized`, `ReentrantLock`, or an in-memory lock map only coordinates threads sharing that mechanism within the respective process.

Two independent instances, a background worker, and an admin script do not automatically see the same lock. Local locks may be useful for performance or internal resources, but do not replace shared authoritative data protection.

In the lesson's database model, conditional UPDATEs, row locks, unique constraints, and transactions are the ultimate enforcement point for invariants.

### 13.2. Per-object sequential queues do not cover shared resources

Partitioning by `requestId` can preserve command order for a single request. R-51 and R-52 on two partitions still compete for budget B.

Partitioning by budget can coordinate a broader conflict group, yet still must account for:

- Retries and redelivered messages.
- Current permissions and expected version.
- Other API paths or tools writing directly.
- Commands spanning multiple budgets.
- An old worker continuing to run after being replaced.

A queue is a transport and coordination medium. It does not by itself guarantee a single business effect.

### 13.3. Leases and fencing for long-running tasks

If a worker claims a job via a lease, the lease can expire while the old worker is still running. A new worker picks up the job, leading to two concurrent active attempts.

A protocol can use an increasing generation number, called a fencing token. However, the token only works when the destination receiving the write or producing the effect actually rejects stale attempts.

Merely logging the token or storing it in Redis without checking it at the write point does not block an old worker. For data in a database, conditional updates checking the generation and claim state, along with domain constraints, can be used.

Do not add a distributed lock just because there are multiple instances if the database already provides the required atomic enforcement points. If you do add one, define precisely what additional guarantee it provides.

## 14. External effects and post-commit events

### 14.1. Local transactions do not cover network calls

Suppose Approve also sends a request to an external purchasing system. If the external call succeeds and then the local transaction rolls back, the two systems can diverge.

In the example, the outbox is written within the same transaction:

```mermaid
flowchart LR
    C[Authenticated command] --> H[Handler]
    H --> T[Transaction: request, budget, receipt, audit, outbox]
    T --> P[Publisher reads committed outbox]
    P --> X[Consumer or external system]
    X --> D[Check identity and prevent duplicate effects]
```

The publisher may resend after an error. The consumer needs to store processing markers or use an idempotency mechanism tied to a stable effect identity.

Sending an event once in one attempt does not mean the receiver executes only once across the full lifecycle of errors and retries.

### 14.2. Event ordering matters

Approve and Cancel can produce two events. If Cancel arrives before Approve at the receiver, a late-arriving Approve event must not restore an invalid state.

Handling depends on event type:

- Events representing a state snapshot can use version to reject stale snapshots.
- Events representing deltas must be applied via a proper ordering protocol; do not skip a delta just because a higher version is seen before missing parts are processed.
- Event IDs prevent redelivery of the same event; they do not resolve ordering between two different events.

Store source version and processing results at the receiver. For irreversible effects, a business reconciliation or compensation workflow is needed; do not assume deleting a receipt undoes an action.

### 14.3. Scope of the "once" promise

This lesson protects a single approval and budget reservation effect within the same database using transactions, identity, and domain constraints.

To extend externally, explicitly define the receiver, effect key, trace retention window, reconciliation method, and recovery flow. Do not use an "exactly once" label to hide those boundaries.

## 15. Testing the model using post-commit invariants

### 15.1. Testing two commands sharing a budget

Setup:

```text
budget.limit = 100
budget.reserved = 0
R1 = SUBMITTED, amount = 80
R2 = SUBMITTED, amount = 80
two valid approvers, distinct from requester
two distinct idempotency keys
```

Start two threads concurrently, each invoking the service through the real transaction mechanism. Use the same database type as deployment and two separate connections.

In the absence of technical errors outside the test scenario, expected outcomes:

```text
succeeded approval commands = 1
APPROVED requests = 1
budget.reserved = 80
total HELD reservations = 80
succeeded receipts = 1
no approval outbox for the rejected request
```

Use a barrier or latch before invoking the handler to synchronize start points. Placing a barrier after one transaction has acquired a row lock that the other transaction is waiting on can cause the test itself to hang due to barrier design, not a business bug.

The connection pool must be large enough to serve concurrent transactions. Read verification results in a fresh transaction after the attempts finish.

### 15.2. Logic attack and concurrency error test matrix

| Scenario | Expected outcome |
|---|---|
| Two Approves on same request and same expected version, different keys | Only one state transition and budget reservation |
| Two requests with same command identity and payload | Same original result; no extra reservation |
| Same key but changed request ID or expected version | Intent conflict; new payload not executed |
| Two different requests exceeding total limit if both succeed | Limit invariant prevents invalid outcome |
| Requester sends multiple concurrent Approves for own request | All rejected; no reservation |
| Actor from another tenant uses valid request ID | Cannot access or modify the object |
| Revise and Approve at same version | Only one change based on that version commits |
| Cancel and Approve at same version under strict contract | One change commits; the other command receives conflict |
| Retry committed Cancel | Budget not released an additional time |
| Change key and Cancel an already CANCELLED request | State and reservation still prevent second release |
| Failure after budget reservation, before request update | All changes of the attempt roll back |
| Worker crashes before commit | No effects or succeeded receipt remain from the attempt |
| Response lost after commit | Retry finds the committed result |
| Grant revocation commits before Approve checks permission | No new approval created using revoked grant |
| Two instances process the same command | Unique constraints and domain still prevent duplicate effects |
| Consumer redelivers event | No extra effect created at receiver |
| Old event arrives after cancellation event | Does not restore invalid state |
| Deadlock or serialization failure | Failed attempt rolls back completely; bounded retry |
| Background job or admin tool uses same data | No path bypasses invariants |

The table describes criteria for a future implementation and does not claim the examples in this lesson have already been tested.

### 15.3. Verify history and actual state, not just HTTP status

An API might return an error after a repository has committed separately. Therefore, check:

- Request state and version.
- Reserved amount and corresponding ledger sum.
- Stored receipt and result.
- Successful business audit and outbox.
- External effects if the scenario involves network calls.

Testing post-commit lost responses must simulate that exact boundary; throwing an exception before commit does not substitute for "committed but response not received."

For rejected outcomes, a transaction rollback also rolls back audit records written in the same transaction. If rejections need to be recorded, a suitably designed separate logging/audit mechanism is needed, clearly distinguishing failed attempts from committed effects.

## 16. Lock down the contract before implementation

For every command that can contend, the development team must be able to answer:

- Which intent is recognized as the same command?
- Where are actor and tenant established from?
- Which version does the decision bind to and which changes increment the version?
- Does the invariant belong to a single object, a shared resource, or an entire set of records?
- Which conditions are checked alongside the atomic write?
- Which changes must commit together?
- In what order does permission revocation contend with commands?
- Which errors retry the same intent, and which require the user to review the state?
- How to reconcile when commit completion is unknown?
- Do all write paths and effect receivers participate in the same protocol?

For the purchase example, an Approve command only succeeds when an authorized user approves the exact version, the budget is reserved within the limit, and all results commit consistently. Concurrent or retried requests must continue to uphold those conditions, even when running across multiple instances.
