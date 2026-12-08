# Pessimistic lock decision

## 1. Locking decisions must start from invariants

Two requests that are each valid in isolation can still produce a business-violating outcome when run concurrently. Users or automated scripts can exploit the window between checking and writing to exceed limits, double-approve, or perform invalid state transitions.

A **pessimistic lock decision** is the decision of whether to use pessimistic locking for an operation—and if so, which resource to lock, inside which transaction, for how long, and how to handle contention. The goal is to force competing operations to follow an ordering sufficient to preserve business invariants.

Pessimistic locking typically acquires conflicting access rights before completing the read–check–write sequence. Unlike version checking that detects conflicts at update time, it may cause other operations to wait or fail immediately upon lock acquisition. This is useful when decisions require a protected state, yet it also introduces waiting costs, deadlock risks, and bottlenecks open to abuse.

Never decide by saying "this is an important feature so add a lock." You must identify:

- Which invariant will break if two operations interleave?
- Which data determines the invariant and which write paths can modify it?
- Can a database constraint or a simpler conditional update be used instead?
- If waiting for locks is required, can the system meet latency targets and resource limits?

In this lesson, the primary example is approving expense requests against a budget. Table, class, and state names are illustrative models for business logic protection; they do not assume a single database or framework across the entire application.

## 2. A race condition that exceeds the budget

Suppose a budget has 1,000 minor currency units remaining. Two requests are pending: A asks for 700 and B asks for 500. Each request may be approved only once; total approved amount must not exceed the limit. Approvers must also hold permission on the project and cannot self-approve their own requests.

An insufficiently safe implementation might do:

```text
read remaining budget
read pending request
check permission, state, and amount
if eligible:
    approve request
    write used budget amount
```

When two transactions run concurrently:

| Step | Transaction T1: approve A | Transaction T2: approve B |
|---|---|---|
| 1 | Read remaining = 1,000 | |
| 2 | | Read remaining = 1,000 |
| 3 | Conclude sufficient for 700 | |
| 4 | | Conclude sufficient for 500 |
| 5 | Write A approved | |
| 6 | | Write B approved |
| 7 | Commit if no additional controls | Commit if no additional controls |

Total commitments become 1,200. Depending on how the counter is updated, the system may also suffer a lost update, making the balance look non-negative while approved requests exceed the budget. A `CHECK (remaining_amount >= 0)` does not verify the aggregate effect if the application overwrites the balance from stale reads.

Locking each request individually does not solve this: A and B are two different rows so both can still be locked independently. The contended resource here is the **shared budget**, alongside each request's state.

If all operations altering spending capacity coordinate on a single budget row, T2 must wait for T1 to resolve. After T1 commits, T2 evaluates against the remaining 300 and rejects B. If T1 rolls back, T2 can evaluate against the unconsumed budget.

Locks do not replace authorization: a user lacking approval permission must be rejected even if they acquire the lock first. Locks also do not legitimize client-modified amounts; the amount evaluated against the budget must come from the server-controlled request version.

## 3. Compare options before using pessimistic locks

### 3.1. Choose by invariant shape

| Need | Option to consider | Still must ensure |
|---|---|---|
| Do not create two records for the same business key | Unique constraint | Key includes proper tenant and business domain; safe conflict handling |
| A row must not go negative | Conditional update and suitable constraints | Check affected row count; all related effects in same transaction |
| Editor must rely on exact viewed version | Optimistic locking or compare-and-set | All related write paths participate in versioning |
| Short decision reading multiple coupled aggregate attributes | Pessimistic lock on appropriate coordination scope | Lock before reading decision data, re-check after waiting |
| Invariant on changing dataset hard to funnel into one point | Redesign aggregate, specialized constraints, or serializable | Analyze full transaction and retry on conflict aborts |
| Long workflow spanning network, users, or external services | Reservation, state machine, and idempotency | Never hold database transactions waiting for the whole workflow |

Options can be combined. Locking the budget does not replace a unique constraint on approval decisions; a unique constraint also does not hold total budget across different requests.

### 3.2. When a conditional update is already sufficient

If the core invariant is purely deducting a positive amount from available balance, a statement like this can be used:

```sql
UPDATE budget
SET remaining_amount = remaining_amount - :amount
WHERE tenant_id = :tenant_id
  AND id = :budget_id
  AND remaining_amount >= :amount;
```

These are illustrative placeholders; actual implementations use prepared statements or equivalent parameter binding. `amount` must be positive, in the proper unit, within data-type bounds, and taken from server-validated business intent. Never accept negative amounts to turn subtraction into addition.

The application must verify the updated row count. Failing to update must not allow proceeding to approve the request. Conversely, updating one row does not authorize committing if request state or approval permission is invalid; changes must share a transaction so they can roll back.

An `UPDATE` statement may still acquire locks and wait in the database. The choice here is whether an explicit read-then-lock step is needed for a complex decision, not "having locks" versus "no locks at all."

### 3.3. When optimistic locking fits better

If conflicts are rare and users edit independent objects, `version` checks usually allow multiple readers without waiting on each other. When version changes, the system returns a conflict for the user or service to re-evaluate.

However, placing versions separately on requests A and B does not detect both exceeding the budget together. If using optimistic locking for this example, a shared version check point on the budget or another mechanism protecting the aggregate invariant is required. Version must bind to the decision data, not merely sit on an arbitrary entity.

Do not infinitely auto-retry a user command based on stale data. After a conflict, the intent "approve the exact amount and version I viewed" may no longer hold; preserve the version condition or require re-evaluation.

## 4. When is pessimistic locking a justified choice?

Pessimistic locking is worth considering when all of the following hold:

1. A small set of coordinating resources can be identified, such as budget by project and period.
2. Decisions depend on current state that multiple operations can change concurrently.
3. Work inside the protected region is brief, without waiting on users or external services with unpredictable latency.
4. Competing write paths can follow the same locking protocol or be blocked by an equivalent mechanism.
5. The system has wait limits, error handling, and contention observability.

High contention alone does not prove more locks are needed. It may reveal a hot spot where queuing merely exposes throughput limits. Sometimes budgets must be partitioned, limits pre-allocated, or processing redesigned rather than lining up requests on a single row.

Do not hold locks while:

- Calling a payment gateway or sending emails.
- Uploading files, scanning viruses, or generating large reports.
- Waiting for an approver to confirm in the UI.
- Sleeping/backing off for a retry.
- Running expensive computations that do not need the protected data.

If double-spending must be prevented across a long workflow, commit a reservation or confirmed command first and proceed via a state machine. Reservation expiration, release, and end-effect idempotency are rules that must be designed separately; holding a long database lock cannot replace them.

## 5. Define locked resources and a shared protocol

### 5.1. Lock the smallest contention domain sufficient to hold the invariant

In the expense approval example, locking budget by `(tenant, project, period)` is usually better than a system-wide lock. Independent projects can still process in parallel, while all requests competing for the same limit meet at the same coordination point.

The budget row acts as a **guard row**: a stably existing resource representing the invariant of a set of records. Locking it coordinates only if other operations obey the protocol. Child rows with a foreign key to the budget do not automatically force every insert or business change to acquire the needed lock type.

Paths to audit into the same protocol include approving requests, cancelling approvals, adjusting limits, transferring budgets, imports, workers, and admin tools. One endpoint using locks while a background job updates the ledger directly can still violate the invariant.

### 5.2. Read and check strictly inside the protected region

The basic order is:

```text
begin transaction
  acquire required locks in shared order
  read or refresh protected state
  check tenant, permissions, version, and state machine
  check business invariants
  write changes, deduplication result, and required outbox
commit
return success result
```

Reading the balance outside the transaction and only locking right before the write statement does not make the previously read balance fresh. Similarly, an entity already cached in a persistence context may need to be loaded/refreshed per framework contract; never assume adding a lock somewhere magically updates values already held in code.

At the PostgreSQL implementation level, row locks can block writers and conflicting lock requests, though they do not block ordinary read queries. Lock retention is tied to the transaction, with specific rules for rollbacks to savepoints. [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)

Therefore, a `SELECT FOR UPDATE` executed in a short transaction that finishes before the service checks and writes is insufficient. Decision data and effects must live inside the same effective transaction boundary.

### 5.3. One unified locking order

If multiple budgets or requests are involved, establish a clear lock order, such as by resource type and then normalized identifier order. Transfer/reallocation paths must use the exact same order even when transfer direction is reversed.

Do not rely on the order of client-supplied elements in `IN (...)` to assume the database acquires locks in that order. For small known sets, lock identifiers sorted in the prescribed order; for set-based queries, understand the execution plan and database locking semantics to preserve the contract.

Explicit ordering reduces wait cycles but does not permit claiming zero deadlocks: unique indexes, foreign keys, triggers, ORM flushes, and other implicit updates can participate too. The protocol must account for both explicit locks and related implicit effects.

## 6. SQL illustration: lock then evaluate state

The following example uses PostgreSQL syntax with placeholders for illustration. It assumes each request belongs to an existing budget, amounts use integers in minor currency units, and each request has at most one final approval decision in this illustrative lifecycle.

### 6.1. Lock budget first, request second

Both queries run in the same service transaction:

```sql
SELECT id, tenant_id, remaining_amount, state
FROM budget
WHERE tenant_id = :tenant_id
  AND id = :budget_id
FOR UPDATE;

SELECT id, tenant_id, budget_id, amount, state, version, requested_by
FROM expense_request
WHERE tenant_id = :tenant_id
  AND id = :request_id
FOR UPDATE;
```

`budget_id` must be determined from the request's trusted relationship, not an arbitrary budget sent by the client to misdirect locking. If a pre-read is needed to find which budget to lock, the pre-read data is only a routing hint; after acquiring locks, verify the request still belongs to that budget and matches the required version.

If the business allows moving requests between budgets, the move path must share the locking protocol. When the relationship changed compared to the initial hint, never continue using the wrong budget lock. Roll back and perform a bounded retry using the new relationship, or return a conflict for the caller to re-evaluate.

Once protected data is obtained, the service checks tenant, approval permission, approver separation, `PENDING` state, expected version, positive amount, open budget state, and sufficient balance. These conditions must come from the verified data, not stale client copies.

### 6.2. Write changes with defensive checks

Even when locked, conditions can remain inside the write statements to make commitments explicit:

```sql
UPDATE budget
SET remaining_amount = remaining_amount - :approved_amount
WHERE tenant_id = :tenant_id
  AND id = :budget_id
  AND state = 'OPEN'
  AND remaining_amount >= :approved_amount;

UPDATE expense_request
SET state = 'APPROVED',
    approved_by = :approver_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND budget_id = :budget_id
  AND state = 'PENDING'
  AND version = :expected_version;
```

Each statement must update the exact row count required by contract. If updating the budget succeeds while updating the request does not match one row, roll back the entire transaction; never retain the deduction and return an error as if nothing took effect.

Decision ledger, idempotency result, and mandatory outbox events must be written in the same transaction. A unique constraint on `(tenant_id, request_id)` can be added for the approval decision in this single-approval-per-request model. If the business supports multiple approval rounds, the key must include the corresponding decision round/version rather than using a mismatched constraint.

Locks protect state during evaluation, while predicates and constraints defend against write-path bugs or invalid assumptions. They complement each other but do not excuse skipping concurrent path analysis.

### 6.3. After waiting, accept outcomes that differ from expectations

In PostgreSQL `READ COMMITTED`, a locking operation can wait and return the version updated by the preceding transaction. Under other isolation levels, the same situation may trigger an error requiring retry. [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

The service must examine the data actually received or handle isolation errors; never proceed with a pre-wait conclusion of "enough funds." If the request was already approved or cancelled during the wait, the proper outcome is controlled replay or a conflict/invalid state error, not approving a second time.

## 7. Java pseudocode and ORM considerations

### 7.1. Transaction must encompass the decision

The following is Java pseudocode illustrating the contract, not a complete service. `tx.required` only returns results externally after the transaction commits successfully.

```java
public ApprovalReply approve(
        VerifiedContext context,
        ApproveCommand command) {

    ValidatedApproval input = commands.validate(command);
    RoutingHint hint = requests.findTrustedRoutingHint(
            context.tenantId(), input.requestId());

    return tx.required(() -> {
        Budget budget = budgets.lockInTenant(
                context.tenantId(), hint.budgetId());
        ExpenseRequest request = requests.lockInTenant(
                context.tenantId(), input.requestId());

        if (!request.belongsTo(budget)) {
            return ApprovalReply.routingConflict();
        }

        authorization.requireCanUseApprovalCommand(
                context, budget, request);

        IdempotencySlot slot = idempotency.reserveOrLock(
                context.tenantId(), context.subjectId(),
                "APPROVE_EXPENSE", input.idempotencyKey());
        String fingerprint = fingerprints.ofApprovalIntent(input);

        if (slot.hasResult()) {
            slot.requireSameFingerprint(fingerprint);
            return slot.authorizedResultFor(context);
        }

        ApprovalDecision decision = rules.evaluate(
                context, budget, request,
                input.expectedVersion(), clock.instant());

        if (!decision.allowed()) {
            ApprovalReply denied = ApprovalReply.denied(
                    decision.publicReason());
            slot.complete(fingerprint, denied);
            outbox.append(events.approvalDenied(
                    context, request, decision));
            return denied;
        }

        budget.reserveApprovedAmount(request.amount());
        request.approve(context.subjectId());
        approvals.insertConfirmedDecision(request, decision);

        ApprovalReply approved = ApprovalReply.approved(
                request.id(), request.version());
        slot.complete(fingerprint, approved);
        outbox.append(events.expenseApproved(context, request));

        return approved;
    });
}
```

Key contracts of the example:

- Context holds verified identity and tenant; requests must not self-declare permissions or authoritative approvers.
- `lockInTenant` acquires a real database lock inside the current transaction and returns refreshed required state. Never implement it as an unlocked read query.
- `RoutingHint` does not replace post-lock relationship verification. Never call an API leaking out-of-scope details merely to look up the budget.
- Approval, cancellation, and budget adjustment paths obey the same order: budget, request, then idempotency record in this model. Another design is permissible if consistent across competing paths.
- `rules.evaluate` checks amount, state, version, object-level permissions, and non-self-approval. Mutable authorization conditions need a dedicated coordination mechanism as discussed below.
- The idempotency record has a properly scoped unique constraint and handles concurrency when absent. Fingerprint includes action, request ID, expected version, and meaningful choices.
- The example stores confirmed business denials as well. Retries with the same key return that decision; to submit a new evaluation intent after editing data, the caller must follow the contract for creating a new command rather than altering payload under the old key.
- Entity changes, ledger, idempotency, and outbox must commit on the same transaction resource. If commit fails, never return `approved` simply because the result object was built in memory.

An authorization exception that rolls back the transaction cannot simultaneously be assumed to have saved a denial audit inside that same transaction. The example retains the business denial branch as a returned result; exception branches and earlier failures require their own appropriate audit mechanism.

### 7.2. Using Jakarta Persistence does not exempt verifying actual SQL

Inside an active transaction, a tenant-scoped locking query can be expressed as:

```java
Budget budget = entityManager.createQuery(
        "select b from Budget b " +
        "where b.tenantId = :tenantId and b.id = :id",
        Budget.class)
    .setParameter("tenantId", tenantId)
    .setParameter("id", budgetId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();
```

This is an illustrative repository fragment requiring suitable entity mapping and transactions. Never assume locking the budget entity locks every related entity loaded by the ORM. Identify which rows must be protected and verify SQL and behavior on the actual provider/database used.

Jakarta Persistence provides pessimistic lock modes, but timeouts configured via `jakarta.persistence.lock.timeout` are hints, not portable guarantees across all providers and databases. [Jakarta EE Tutorial: Locking](https://jakarta.ee/learn/jakartaee-tutorial/current/persist/persistence-locking/persistence-locking.html)

An annotation or method named `findForUpdate` is not proof that the transaction genuinely spans checks and writes. Verify service boundaries, connections, flush behavior, and persistence context lifecycle; especially avoid returning entities outside the locked region before making decisions.

## 8. Invariants not protected solely by locking found rows

### 8.1. Absence of a row does not lock absence

Suppose the application checks that no approval decision exists yet, then inserts a new decision. A row-lock query finding no rows does not turn a non-existent business key into an exclusively held resource. In PostgreSQL, an empty `SELECT ... FOR UPDATE` cannot be relied upon to block another transaction from inserting a matching row.

If the requirement is no duplicate decisions, a domain-scoped unique constraint is the direct protection layer. If multiple facts must coordinate before inserting, lock an existing guard row or choose another appropriate isolation/design mechanism. If guard rows are created on demand, initializing them must itself be safe via constraints and contention handling.

### 8.2. Locking individual rows differs from locking an aggregate condition

Invariants such as "a group always retains at least one user with approval rights" or "at most N active reservations" depend on the entire dataset. Two transactions locking two different rows can both pass checks on their snapshots and violate the invariant after commit.

Never assume adding `FOR UPDATE` to a `COUNT` or `SUM` query creates a lock representing the aggregate condition. Identify the true coordinating resource, redesign counters/reservations, or use an isolation level with suitable guarantees and handle its errors.

A guard row is merely an application protocol. A writer bypassing the guard can still break rules unless additional database protections or write permissions exist. Even when locking all existing rows in a set, analyze new inserts, state transitions, and items moving into/out of the set.

### 8.3. A repeatable snapshot does not automatically make invariants valid

Repeatedly reading identical values helps reason about a single snapshot, but does not automatically make multi-row decisions safe. Isolation and locking choices must be evaluated together; never cite the name `REPEATABLE READ` as proof that competing transactions are serialized per business requirements.

If choosing `SERIALIZABLE`, understand what the database guarantees, ensure related transactions follow a compatible protocol, and be ready to retry entire aborted transactions. It still does not bring an external payment call inside the transaction, nor bypass authorization or user version intent checks.

## 9. Locks, permissions, idempotency, and off-database effects

### 9.1. Holding data steady does not hold permissions steady

Locking the budget does not lock project membership tables, policy versions, or external authorization service data. A user may have sufficient permissions when entering the queue yet be revoked before their turn arrives.

Re-check permissions at the decision point. If policy requires permission revocation to coordinate tightly with commit, permission changes must also participate in an appropriate mechanism: guards on delegation scope, effective version checks in the same protocol, or an explicit business mandate. Simply calling the permission service once right before the write does not eliminate the entire race window with a subsequent revocation.

Before acquiring expensive locks, verify authentication, functional permissions, and tenant context to block obviously invalid requests early. Once protected data is held, still verify object-level permissions and current conditions. Two-step checks reduce resource abuse without relying on stale data for final decisions.

### 9.2. Lock serialization does not automatically prevent duplicate effects

If two identical requests acquire the lock one after another, both can still produce effects if the state machine permits repeated actions and no deduplication key exists. Idempotency protects retries of the same intent; locks protect concurrent data access within a time window.

In the example, `PENDING -> APPROVED`, unique decision, and idempotency outcome jointly prevent duplicate approvals across different layers. Do not merge all requests from one user into one command merely because they share a tenant or budget.

Replay must never skip current read permissions on the result. Same idempotency key with a different payload must return a conflict, not apply the new payload after waiting on the lock.

### 9.3. Never hold database locks waiting for remote effects

After approval, the application can write a disbursement command to an outbox in the same transaction and let a worker execute it. Thus, "approved" and "paid" are two distinct states. Never report paid merely because budget was reserved and an event recorded.

Target-side workers require idempotency or an equivalent double-spend prevention protocol. If an ACK is lost after commit or after a remote call, reconcile using the original identifier; timeout does not prove the effect failed to happen.

`synchronized` or a JVM mutex only coordinates threads sharing that mutex. It does not protect requests running on another JVM, another worker, or an admin script. Distributed locks also require analyzing leases, disconnects, and fencing; switching to another locking tool does not remove questions about protection scope.

## 10. Deciding behavior when lock acquisition fails

### 10.1. Waiting, failing fast, and skipping are three distinct contracts

| Option | Meaning to caller | Suitable cases and limitations |
|---|---|---|
| Bounded wait | May reach turn and evaluate against new state | Short interactive actions with sufficient time budget |
| Fail fast without waiting for row lock | Returns busy/conflict status for caller to handle | When fast response matters more than database queuing |
| Skip locked rows | Picks other available work | Multi-worker queues, if business allows temporary skipping |

In PostgreSQL, `NOWAIT` raises an error when a row lock cannot be acquired immediately, while `SKIP LOCKED` skips rows whose locks cannot be obtained. They do not guarantee every related lock type is non-blocking; `SKIP LOCKED` also does not provide a complete view of the dataset. [PostgreSQL: SELECT locking clause](https://www.postgresql.org/docs/current/sql-select.html)

Therefore, never use `SKIP LOCKED` to conclude "no requests left to approve," "no budget," or "user lacks permission" when the row is merely busy. For a command targeting a specific request, skipping that request corrupts response semantics. For workers picking any job, it can fit if a mechanism exists to revisit skipped items and control starvation of a target.

If using wait mode, distinguish connection acquisition time, lock wait time, statement execution time, and total request time. Configuring a single lock timeout does not automatically bound all stages. Retry budgets must fit inside the total allowed duration, rather than granting an unbounded wait per retry.

### 10.2. Deadlocks must be anticipated at design time

A simple wait cycle:

```text
T1 holds lock on budget X, waits for budget Y.
T2 holds lock on budget Y, waits for budget X.
```

In PostgreSQL, the system detects deadlocks and aborts one participating transaction; the application should not rely on which specific transaction gets chosen. [PostgreSQL: Deadlocks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-DEADLOCKS)

The application must translate the error into a safe outcome or controlled retry. Never treat a deadlock as a business denial like insufficient budget. Also never record "approved" simply because an update statement ran before the transaction aborted.

Consistent lock ordering, requesting the exact needed lock mode upfront, and shortening lock duration reduce risk. A path reading first and upgrading locks while another path does the same can cause upgrade contention; inspect actual lock modes and ORM-generated SQL rather than merely counting queries.

### 10.3. Lock failures do not always have the same transaction consequence

Jakarta Persistence distinguishes `PessimisticLockException` for lock errors triggering transaction rollback from `LockTimeoutException` when the error only rolls back the statement. Specific mappings still require verification on the provider/database and application transaction boundaries. [Jakarta Persistence: EntityManager](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/persistence/EntityManager.html)

Never catch any lock error and keep writing as if the transaction were always healthy. A transaction may already be marked rollback-only, or the framework may have additional rollback policies. Conversely, never rely on the word "timeout" to assert no effect occurred at a remote service called earlier.

For a short business decision, the easiest-to-reason policy is typically ending the failed transaction attempt and, if classified retryable, starting a fresh transaction for the whole decision. If statement/savepoint recovery is desired, a verified contract is required; never improvise inside a catch block.

### 10.4. Retry the full decision while preserving original intent

A proper retry loop must:

1. Retry only classified contention/infrastructure errors, never auto-retrying permission failures or invalid states.
2. End the transaction first, release resources, and then back off; never sleep while holding locks.
3. Start a new transaction, re-acquire locks, and re-read decision data.
4. Keep the same idempotency key and original intent conditions, including expected version when required by the business.
5. Cap retry count, total time, and rate; add appropriate jitter to prevent synchronized bursts.

If the previous transaction definitely rolled back due to deadlock, a new attempt can re-evaluate. If connectivity dropped at commit time and the outcome is unknown, reconcile by original identifier using an authoritative read source. Never swap keys just to "retry cleanly."

Reading outcomes from a lagging replica might return not-found even though the primary committed. When undetermined, reflect verification in progress or use a suitably protected idempotent workflow, instead of concluding failure and creating duplicate effects.

## 11. Evaluating waiting cost and abuse potential

### 11.1. A hot row remains a serialization point

Suppose holding a lock on one budget averages 20 ms. Looking solely at this serialized region, the theoretical ceiling is roughly 50 operations per second on that budget, excluding overhead and variance. Adding more API instances does not let two transactions hold conflicting locks on one row simultaneously.

This example is a bottleneck-estimation calculation, not a benchmark forecast. Measure lock hold time, wait time, and load distribution per contention domain. A system with high aggregate throughput can still stall if most requests target a single budget.

Choosing a tenant-wide guard may be simple yet forces all projects in the tenant to contend. Choosing per-request is too narrow to hold a shared limit. The right scope derives from invariants and resource allocation, not purely from minimizing lock count.

If the business allows partitioning a budget into independent sub-budgets, smaller contention domains can be created. However, allocating and reclaiming among sub-budgets must still preserve the total limit; never split counters arbitrarily and hope the sum stays bounded.

### 11.2. Lock queues are resources requiring protection

A user can flood requests against the same object to exhaust connections or prolong wait times for others. Holding permission to send one command does not entitle unlimited resource consumption.

Practical design defenses include per-actor/tenant concurrency limits, batch size limits, early rejection of invalid requests, deadlines, and retry caps. Never let clients pick a "system-wide lock" via an arbitrary parameter.

Acquiring locks before running unnecessary queries increases bottleneck risk. Request normalization, structural validation, and pure calculations can run before the transaction; anything depending on mutable state must be re-checked inside the protected region rather than moved outside just to improve metrics.

### 11.3. Metrics to evaluate the decision

| Metric | What to investigate |
|---|---|
| Lock wait time and lock hold time | Is contention caused by many waiters or one long-running transaction? |
| Timeout, deadlock, and retry-exhaustion rates | Does contention design fit the response contract? |
| Concurrent requests per lock domain | Is there a hot object or an abusive source? |
| Open transaction age | Are there remote calls, user waits, or resource-release bugs? |
| Busy connection pool and application queues | Is lock waiting cascading into service-wide resource exhaustion? |
| Decision counts and budget/ledger deltas | Any signs of duplicate approval, missing effects, or broken invariants? |

Diagnostic logs should include correlation ID, operation code, lock domain reference, and classified outcome. Avoid logging full SQL containing sensitive literals or financial payloads just to measure wait times. High-cardinality object identifiers should also be evaluated before using as metric labels to avoid unbounded label series.

## 12. Testing lock decisions with interleaved scenarios

The scenarios below describe tests needed during implementation; this lesson does not claim they have already been run.

### 12.1. Two requests sharing a budget scenario

Set balance to 1,000, request A to 700 and B to 500, both pending approval. Run two independent transactions on at least two connections.

Expected after both resolve:

- Only one request is approved, and the other is rejected for insufficient balance, assuming no other budget changes.
- Final balance equals 1,000 minus the approved request's amount.
- Each committed decision has a matching ledger and outbox; no success results exist for the rolled-back branch.
- Do not assume A always wins unless lock acquisition order is actively controlled.

To observe waiting behavior explicitly, let T1 acquire the lock and pause on a test latch; start T2 and observe it waiting or failing per policy; only then release T1. Never place a barrier requiring both to enter a region the lock specifically prevents them from entering concurrently, as the test will deadlock itself.

### 12.2. Additional scenarios

| Scenario | Guarantee to verify |
|---|---|
| Two requests approving the same request | One logical decision, one budget reservation; replay does not deduct again |
| Approval racing with cancellation | Only one valid transition order; no disbursement on cancelled request |
| Approval racing with limit reduction | Both operations together cannot violate aggregate invariant |
| Two independent projects | Do not contend on an overly broad guard outside design |
| Budget relationship changes after reading routing hint | Does not use old budget lock to approve under new budget |
| Row lock finds no business record | Unique constraint or guard still prevents duplicate inserts per contract |
| An import/worker writer bypassing API | Must still obey protocol or be blocked by constraints |
| Acquires lock then lacks permission | No business effect; response and audit do not leak out-of-scope object |
| Permission revoked while waiting | Decision obeys published effective point and coordination mechanism |
| Same key with different payload | Returns conflict, does not become a new intent |
| Database timeout or deadlock | Does not return false success, does not continue on broken transaction |
| Retry after contention error | New transaction re-reads data while preserving intent and deduplication conditions |
| ACK lost after commit | Reconciles by original key, does not re-approve or re-disburse |
| Mandatory outbox write fails | Request, budget, and idempotency result roll back together |
| `SKIP LOCKED` omits busy request | Not interpreted as non-existent, out of work, or unauthorized |
| Client sends many commands to one budget | Deadlines and resource limits enforce bounds, no infinite retry |

Never use random `Thread.sleep` as the sole evidence that a race was reproduced. Control deliberate interleaving points, set test timeouts, and ensure connections roll back/close on failure.

Lock testing requires the actual target database, isolation, and ORM/driver. An in-memory database with different lock semantics, a mock repository, or tests using a single connection cannot verify the protocol in real environments.

After execution, check invariants on committed data, not just count HTTP successes. If using repeated runs or randomized load to increase bug detection, they complement controlled scenarios rather than replacing reasoning about which resource protects which invariant.

## 13. Document the decision so others can verify it

A decision record for the example can be presented as:

| Item | Illustrative decision |
|---|---|
| Invariant | Total approved commitments never exceed budget; a request is approved at most once in this lifecycle |
| Contention domain | Budget of a single tenant, project, and period |
| Protection method | Lock budget row then request row in a short transaction, combined with predicates and constraints |
| Paths that must coordinate | Approve, cancel decision, limit change, budget transfer, imports, and admin tools |
| Authorization | Check tenant, object, state, version, and non-self-approval; coordinate permission changes under separate contract |
| Deduplication | Request idempotency with fingerprint plus unique ledger per decision domain |
| Remote effects | Outbox after committed decision; worker and receiver apply corresponding duplicate controls |
| Waiting and errors | Bounded wait within time budget; classify timeouts/deadlocks; finite retries in new transaction |
| Limitations | One hot budget still serializes; locks do not protect storage or external services outside the protocol |
| Evidence | Interleaved tests, committed-data verification, and lock wait/hold metrics on deployment infrastructure |

Before finalizing the choice, answer:

1. Can the read–check–write sequence be replaced by constraints or a sufficiently clear conditional update?
2. Does the locked resource cover the shared invariant, or only each request's individual object?
3. Do all competing writers follow the same protocol, including workers and admin paths?
4. Is decision data read/refreshed after acquiring locks, inside the same transaction as the effects?
5. Does locking scope protect non-existent records or set membership changes if the invariant requires it?
6. Are lock ordering, wait timeouts, error handling, and retries concrete and verifiable?
7. Do authorization, idempotency, and external effects have their own properly scoped mechanisms?
8. Are hot spots measured with mitigation plans if load exceeds capacity?

Pessimistic locking is a justified choice when it establishes a brief, properly scoped decision region respected by every competing operation. Its security value lies in preserving invariants under adverse execution schedules, not in adding an annotation or a `FOR UPDATE` clause to code.
