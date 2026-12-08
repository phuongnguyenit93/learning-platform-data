# Business transaction boundary

## 1. What is a business transaction boundary?

A **business transaction boundary** defines which portion of work must be accepted or aborted as a single unit so that business rules remain true.

In the business logic security module, the critical question is not just "has a transaction been added?" but rather:

> When a step fails or concurrent requests occur, what committed state could the system leave behind that violates permissions, approvals, quantities, balances, or execute-once rules?

For example, when transferring points between two wallets: if points are debited from the source wallet without crediting the target wallet, merely returning an error to the client does not restore data correctness. If points are only credited without debiting, the caller can gain extra benefit.

A proper boundary must encompass the changes that need to go together, while also defining how to protect decision data against concurrent changes.

After this lesson, you will be able to:

- Separate long-running business workflows from short database transactions.
- Derive transaction boundaries from invariants and failure states.
- Place transactions at the use case orchestration layer instead of splitting them per write statement.
- Coordinate transactions with object-level authorization, state machines, and idempotency.
- Identify the limits of rollback with messages, caches, and external services.
- Design tests to prove no invalid intermediate state is committed.

## 2. Distinguishing three scopes commonly called "transaction"

| Scope | Example | Characteristics |
|---|---|---|
| Business workflow | Creating a request, waiting for approval, executing, reconciling | Can span across multiple requests and multiple days |
| Atomic business step | Executing an approved point transfer request | Local changes that must succeed or fail together |
| Database transaction | BEGIN to COMMIT or ROLLBACK on participating resources | Technical mechanism to protect part or all of an atomic step |

A workflow can consist of multiple transactions:

~~~text
Transaction A: create a point transfer request in DRAFT state.
Transaction B: approve the exact content and version.
Transaction C: execute the point transfer.
Transaction D: consumer records that the notification has been processed.
~~~

Do not keep transaction A open while waiting for a manager's approval. Time between steps must be represented by persistent state, versions, and approval data.

Also do not assume an HTTP request is a single transaction. A request may only read data, accept an asynchronous job, or orchestrate multiple steps with different boundaries. Conversely, multiple repository calls may need to belong to the same transaction.

According to [PostgreSQL's Transactions documentation](https://www.postgresql.org/docs/current/tutorial-transactions.html), a transaction bundles steps into an all-or-nothing operation; BEGIN, COMMIT, and ROLLBACK control that block. This property is only useful when the steps that need to go together actually participate in the right transaction.

## 3. Starting from invariants: transferring 30 points between two wallets

### 3.1. Data and contract

Suppose all core data resides in the same database that supports transactions:

| Data | Before execution |
|---|---|
| Tenant | T-1 |
| Transfer request | TI-42 |
| Request state | APPROVED |
| Approved version | 7 |
| Source wallet A | 100 points |
| Target wallet B | 20 points |
| Approved point amount | 30 points |
| Executor | Authorized on source wallet and request TI-42 |

To keep the example simple, the system charges no fees, performs no unit conversions, and has no other transactions modifying the two wallets in the result illustration.

After execution:

~~~text
A = 70
B = 50
A + B = 120
~~~

Invariants to maintain:

1. The transfer amount is a positive integer, taken from the approved content.
2. Both wallets belong to the valid tenant scope and point unit.
3. The source wallet is non-negative.
4. One approved request creates at most one successful point transfer operation.
5. Both sides of an operation are recorded consistently.
6. The COMPLETED state only appears together with completed point transfer data.
7. A retry does not debit or credit points again.
8. The caller cannot use the ID of another wallet or request to bypass authorization.

For a single operation, you can verify:

~~~text
delta_source = -30
delta_target = +30
delta_source + delta_target = 0
~~~

The conservation formula only applies within the stated scope. For systems with fees or point issuance operations, fee accounts or issuance sources must be included in the model; do not use a simplified formula to conclude the data is wrong.

### 3.2. Which changes must commit together?

In the illustrative design, a successful execution includes:

- Binding the command to a stable operation to recognize retries.
- Debiting the source points.
- Crediting the target points.
- Recording both sides of the point transfer history.
- Transitioning TI-42 from APPROVED to COMPLETED.
- Saving the command result.
- Writing an outbox event if sending a notification is a durable obligation of the operation.

If recording the transfer history or finalizing the state fails, the partial debit/credit already performed must not be kept.

An email can be sent later. However, if the system requires guaranteeing an email job for every successful operation, the intent to send the email must be durably persisted in the same transaction; delivering the email can happen in another transaction.

## 4. How overly small boundaries create vulnerabilities

### 4.1. Each repository call commits on its own

~~~java
// Illustrates an incorrect boundary split.
walletRepository.debitAndCommit(sourceId, amount);
walletRepository.creditAndCommit(targetId, amount);
transferRepository.markCompletedAndCommit(intentId);
~~~

If the second step fails, the source wallet points have already been debited and are no longer within a transaction that can be rolled back.

If you try to "fix" it by issuing a credit back outside the transaction, the compensating command can also fail or be run multiple times. That has become a recovery workflow requiring its own design, no longer a rollback of the original transaction.

### 4.2. Completion state recorded independently

~~~text
Transaction A: mark COMPLETED.
Transaction B: debit and credit points.
~~~

If transaction B fails, the history says completed while the points have not been transferred.

Reversing the order is also insufficient:

~~~text
Transaction A: transfer points.
Transaction B: mark COMPLETED.
~~~

If B fails, the request still looks unexecuted. A retry could transfer points again if it only checks that state.

### 4.3. Deduplication marker outside the business transaction

Two symmetric failure modes:

~~~text
Record "processed" first -> crash before transferring points -> valid operation lost.

Transfer points first -> crash before recording "processed" -> retry may transfer again.
~~~

Deduplication data and business outcomes must be coordinated by an appropriate atomic boundary. A marker in cache does not replace a durable link between the command and the operation.

## 5. Overly large boundaries also cause problems

A transaction wrapping an entire request can hold connections and locks while:

- Waiting for an HTTP response from another system.
- Uploading files or running long CPU processing.
- Waiting for user confirmation.
- Sending email.
- Sleeping to wait for an asynchronous job.

Consequences can include long lock retention, pool exhaustion, timeouts, and starving progress for operations on the same resources. Callers can worsen this situation with multiple valid but slow-processing requests.

The practical principle is to keep the transaction **wide enough to protect invariants, short enough not to wait on work that does not need to be atomic**.

Do not achieve that by moving mandatory steps outside. Instead, turn deferrable work into durable jobs or split workflows into steps with explicit states.

One way to partition:

| Before transaction | Inside transaction | After commit |
|---|---|---|
| Authenticate input identity | Read authoritative business data | Return committed result |
| Validate request structure | Check dynamic conditions and policy-based permissions | Worker processes jobs from outbox |
| Enforce size and format limits | Protect against contention, update related data | Query progress or reconcile |
| Normalize command | Persist result, deduplication marker, and event emission intent | Perform integrations per their own protocol |

Structural checks can happen early. Checks like "does the wallet still have enough points", "is the request still approved", or "does the caller still own the wallet" need to be bound to the data and coordination mechanism at the decision point.

## 6. Draw the boundary before writing annotations

An execution step for TI-42 can be modeled as follows:

~~~mermaid
flowchart TD
    A[Receive authenticated command] --> B[Normalize and validate structure]
    B --> C
    subgraph TX[Point transfer execution transaction]
        C[Claim or look up command key] --> D{Result already exists?}
        D -->|Yes| E[Verify content and read permission]
        D -->|No| F[Read and lock approved request]
        F --> G[Lock wallets and check permissions, points, unit]
        G --> H[Debit source and credit target]
        H --> I[Record operation and both history entries]
        I --> J[Complete request, receipt, and outbox]
    end
    E --> K[Commit or end read branch]
    J --> K
    K --> L[Return result]
    K --> M[Worker processes outbox after commit]
~~~

Write operations inside the block must participate together in a single transaction on the intended resource. If an error occurs before commit, no part of the point transfer is retained.

Points to specify clearly in the design:

~~~text
Boundary owner: ExecuteApprovedPointTransfer use case.

Input preconditions:
- Caller is authenticated.
- Command has valid structure.

Data to protect:
- Command receipt.
- Request and approved snapshot.
- Both wallets.
- Operation, history, and outbox.

Effective point:
- Successful commit of the transaction owning the boundary.

Failure outcome:
- No changes to points, execution state, or success data.

Work outside the boundary:
- Notification delivery and independent integrations.
~~~

If the use case joins an existing outer transaction, the commit point lies at that outer boundary. An inner method returning does not mean all work has committed.

## 7. Atomicity alone does not prevent all concurrent operations

### 7.1. Having a transaction while still deciding on stale data

Suppose wallet A has 50 points. Two transactions each want to transfer 40 points:

~~~text
T1 reads A = 50.
T2 reads A = 50.
T1 concludes sufficient points.
T2 concludes sufficient points.
T1 debits 40.
T2 also debits 40 based on the stale decision.
~~~

Grouping each request's debit, credit, and history into a transaction only solves keeping the steps of one request together. You must also protect the rule that A is non-negative against two requests.

A conditional update can protect consumption on the source wallet row:

~~~sql
UPDATE point_wallet
SET balance = balance - :amount
WHERE tenant_id = :tenant_id
  AND id = :source_wallet_id
  AND owner_id = :actor_id
  AND unit = :unit
  AND balance >= :amount
  AND :amount > 0;
~~~

Only proceed when the updated row count equals 1. If it equals 0, do not credit the target wallet and treat the transfer as successful.

In PostgreSQL under Read Committed, a contending UPDATE on a single row may wait for the earlier transaction, then re-evaluate the WHERE condition against the updated row version. The documentation also notes that two SELECTs in the same transaction can see different snapshots. See [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Do not generalize a condition on a wallet row into a guarantee for all related data. For example, it does not automatically protect an aggregate limit spanning multiple other rows.

### 7.2. Choosing mechanisms by invariant

| Mechanism | Typical use | What to watch out for |
|---|---|---|
| Conditional UPDATE | Debit points if sufficient; transition state if version matches | Must check the updated row count |
| Pessimistic locking | Read and decide based on locked rows | Adequate lock scope, lock order, and lock duration |
| Optimistic version | Detect that an object changed since last read | All related write paths must participate in the version rule |
| Unique or check constraint | One operation per intent; non-negative balance | Needs exact tenant scope and accurate business rules |
| Serializable | Protect execution schedules against certain complex invariants | May require retrying the entire transaction per database contract |
| Shared quota/reservation row | Multiple operations consuming the same budget | All consumption and release paths must coordinate |

An example of an aggregate invariant: a group's quota is 50 points; two transactions both read total reserved as 0 and each inserts a 40-point reservation into two separate rows. Both individual rows are valid, yet the total is 80.

Locking an arbitrary reservation row or using a version solely on each individual reservation does not enforce the aggregate quota. A shared mechanism for the group scope or appropriate isolation, along with conflict-handling logic, is required.

### 7.3. Locking two wallets in a consistent order

If T1 locks A and waits for B, while T2 locks B and waits for A, a deadlock can occur.

For flows that lock wallets, a convention can be to sort the wallet IDs in ascending order and lock each wallet sequentially in that order. Apply this consistently across all flows touching the related resources, not just one method.

Good lock ordering reduces avoidable wait cycles, but timeouts and deadlock handling are still needed. Do not promise that sorting two IDs eliminates every deadlock in a system with many other lock types.

## 8. Java/Spring example placing the boundary at the use case

The code snippet below is **skeleton code** to illustrate responsibilities and boundaries. The repositories, data types, and authorization service are illustrative contracts, not a standalone runnable project.

Assumptions:

- All core repositories share the same database and pointsTransactionManager.
- Calls from the controller go through the Spring bean proxy.
- `caller` is constructed from a trusted authentication context.
- The approved request stores source, target, point amount, unit, and version.
- Source wallet authorization in this example relies on `owner_id` on the locked wallet row itself.
- Business rejection exceptions in this example roll back the execution.

~~~java
@Service
public class PointTransferService {
    private final ReceiptRepository receipts;
    private final TransferIntentRepository intents;
    private final WalletRepository wallets;
    private final TransferRepository transfers;
    private final LedgerRepository ledger;
    private final OutboxRepository outbox;
    private final AuthorizationService authorization;

    // Constructor injection omitted to focus on the boundary.

    @Transactional(
        transactionManager = "pointsTransactionManager",
        rollbackFor = Exception.class
    )
    public TransferReceipt execute(
        AuthenticatedCaller caller,
        ExecuteTransferCommand command
    ) {
        command.validateShape();

        CommandScope scope = CommandScope.of(
            caller.tenantId(),
            caller.principalId(),
            "EXECUTE_POINT_TRANSFER"
        );

        CommandFingerprint fingerprint =
            CommandFingerprint.from(scope, command);

        // Must be an atomic claim backed by a unique constraint,
        // not an unprotected exists() followed by insert().
        ReceiptClaim claim = receipts.claimOrLoad(
            scope, command.idempotencyKey(), fingerprint
        );

        if (claim.isExisting()) {
            authorization.requireMayRead(
                caller, claim.operationReference()
            );
            claim.requireSameFingerprint(fingerprint);
            return claim.completedReceipt();
        }

        TransferIntent intent = intents.findForUpdate(
            caller.tenantId(), command.intentId()
        );

        intent.requireApprovedVersion(command.expectedVersion());
        intent.requirePositiveAmount();
        intent.requireDistinctWallets();

        WalletPair pair = wallets.lockPairInIdOrder(
            caller.tenantId(),
            intent.sourceWalletId(),
            intent.targetWalletId()
        );

        authorization.requireMayExecute(caller, intent, pair);
        pair.requireSameUnit(intent.unit());

        UUID operationId = UUID.randomUUID();

        transfers.insertOperation(
            operationId, caller.tenantId(), intent
        );

        int debited = wallets.debitIfEnough(
            caller.tenantId(),
            intent.sourceWalletId(),
            caller.principalId(),
            intent.amount(),
            intent.unit()
        );

        if (debited != 1) {
            throw new TransferRejectedException(
                "Source wallet does not meet transfer conditions"
            );
        }

        int credited = wallets.credit(
            caller.tenantId(),
            intent.targetWalletId(),
            intent.amount(),
            intent.unit()
        );

        if (credited != 1) {
            throw new TransferRejectedException(
                "Target wallet does not meet credit conditions"
            );
        }

        ledger.appendPair(operationId, caller.tenantId(), intent);

        int completed = intents.completeIfApprovedVersion(
            caller.tenantId(),
            intent.id(),
            command.expectedVersion(),
            operationId
        );

        if (completed != 1) {
            throw new TransferConflictException(
                "Request is no longer at an executable approved version"
            );
        }

        outbox.appendTransferCompleted(
            operationId, caller.tenantId(), intent
        );

        return receipts.complete(claim, operationId);
    }
}
~~~

Repository contracts that must be genuinely implemented:

- `claimOrLoad` arbitrates the key using an atomic operation and a unique constraint. If another transaction is claiming it, it must wait with a bound or return an appropriate conflict, never returning an incomplete receipt as success.
- `findForUpdate` reads within the exact tenant and holds the lock until the end of the transaction.
- `lockPairInIdOrder` locks both wallets in a consistent order, verifies both exist within the tenant, and maps source/target roles accurately.
- `debit`, `credit`, and `complete` return the actual number of modified rows.
- `insertOperation` has a unique constraint scoped by tenant and intent.
- `appendPair` writes both sides within the current transaction.
- `complete` stores the fingerprint, operation link, and result so retries receive the same operation.
- No repository opens a connection outside the transaction participation mechanism or commits independently.

The state transition can use:

~~~sql
UPDATE transfer_intent
SET state = 'COMPLETED',
    operation_id = :operation_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :intent_id
  AND state = 'APPROVED'
  AND version = :expected_version
  AND approved_version = :expected_version;
~~~

In this model, modifying related content must increment the version and invalidate approval or require re-approval. The UPDATE statement cannot protect itself if other write paths silently change the point amount without participating in the version rule.

The value returned from the method body only reaches the controller after the transaction interceptor finishes its work, assuming this is the outermost transaction. Commit can still fail after the `return` statement inside the method body. Never turn a commit failure into a success response.

## 9. Where do authorization and approval fit within the boundary?

### 9.1. Early checks for fast rejection, authoritative checks for decisions

Token authentication, format validation, and certain request limits can happen before opening a transaction.

However, conditions that vary with data need to be evaluated at the decision point:

- Does the caller have permission on the exact wallet and exact request?
- Is TI-42 still APPROVED?
- Does the current content match the approved snapshot?
- Does the wallet still have enough points?
- Does the intent already have a successful operation?

Having these checks "inside a transaction" is not enough if they read data that can be changed without a coordination mechanism.

### 9.2. Permission data in another row or another system

For instance, `owner_id` sits on the locked wallet row, so an ownership change operation following the same data mechanism must contend with that lock.

If permissions live in an ACL table, cache, or an external policy service, locking the wallet does not automatically lock the permissions. You must define at what point the policy takes effect and the appropriate protection mechanism: locking the relevant permission row, checking a coordinated revision, or using an immutable delegation with clear scope and expiration.

The contract must state clearly what happens if permission is revoked concurrently with execution. Tests must construct the chosen effective ordering, rather than assuming a stale permission read remains valid until commit.

### 9.3. Never let the client supply approved data

The client can send `intentId` and `expectedVersion`, but the authoritative source, target, point amount, and unit must come from server-managed approved content.

A transaction spanning multiple SQL statements can still execute an unauthorized or wrongly priced command in full if input data is improperly trusted.

## 10. Spring details that can make the actual boundary differ from design

### 10.1. Annotations must actually be applied by the transaction infrastructure

In proxy mode, calls must pass through the proxy. One method on the same object directly calling another method on itself does not trigger the transaction interceptor for the inner call just because that method has an annotation. See [Spring's Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

Therefore, seeing `@Transactional` in source code does not prove the boundary works. Testing rollback through the real call path is what reveals cases where the annotation is bypassed.

You also need to select the right transaction manager. Two repositories pointing to two independent datasources do not automatically join the same local transaction just because they are called from one service.

### 10.2. Rollback depends on how errors cross the boundary

Under typical default configuration, Spring rolls back when a `RuntimeException` or `Error` escapes, while checked exceptions require corresponding rollback rules. An application may be configured differently; inspect the actual configuration. See [Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

The skeleton code uses `rollbackFor = Exception.class` to state that checked exceptions also abort the execution step per the chosen contract.

A common mistake is swallowing exceptions:

~~~java
@Transactional
public Result transfer(Command command) {
    debit(command);

    try {
        verifyBusinessCondition(command);
        credit(command);
    } catch (BusinessRuleException e) {
        return Result.rejected();
    }

    return Result.completed();
}
~~~

If the exception is caught before the interceptor sees it, and nothing has marked rollback-only, the transaction can commit the debit portion. Returning a rejected object does not automatically request a rollback.

If an inner call has marked rollback-only or the resource entered an error state, catching the exception also does not make the transaction safe to commit. Preserve the root cause and handle the boundary properly.

### 10.3. Propagation can preserve or split the boundary

| Mode | Basic meaning |
|---|---|
| REQUIRED | Joins an existing transaction or opens one if none exists |
| REQUIRES_NEW | Uses an independent physical transaction |
| NESTED | Uses a savepoint when supported by the transaction manager and resource |

These differences are explained in [Spring's Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

If `debit` runs in `REQUIRES_NEW` and the outer transaction fails, the separately committed debit is not rolled back by the outer transaction. Never use that split for two halves that must be atomic.

An audit record of a rejected attempt may be designed to persist independently. However, it must accurately describe "attempted" or "rejected", not "point transfer succeeded".

Savepoints are not a license to skip mandatory steps. You must not roll back just the credit and commit the debit if the contract requires both sides to go together.

### 10.4. Flush is not commit

In an ORM, flushing may send SQL to the database before the transaction ends. The data can still be rolled back afterward.

A `save` call returning or an entity having an ID does not prove that commit succeeded. Constraint or connection errors can also surface at a later point.

Do not emit a "completed" notification externally based solely on a repository call not throwing an exception yet.

### 10.5. Tasks on another thread need their own boundary

In a thread-bound imperative transaction model, spawning a task in an executor does not automatically enroll that task in the calling thread's transaction.

If you offload debit and credit to two workers and return early, there is no longer any basis to treat them as the same local transaction.

If asynchronous processing is needed, first accept a durable operation, then let the worker execute the business step within the worker's explicit boundary. The async task must carry the operation identity and authorized context, rather than relying on an implicit context from the old request.

## 11. Transactions and idempotency answer two different questions

A transaction answers:

> Are the steps of this execution retained together or aborted together?

Idempotency answers:

> When the same intent is resent or reprocessed, is an additional effect applied?

A transaction can transfer points completely consistently yet execute a second time because the response was lost. Conversely, an idempotency key cached in memory does not make two separately committed updates atomic.

In the example:

~~~text
Unique on (tenant, caller scope, command type, key)
    -> one command identity within the API scope.

Unique on (tenant, intent)
    -> one operation for the approved request.

Execution transaction
    -> receipt, operation, both wallets, history, state, and outbox go together.
~~~

The same key with a different fingerprint must be handled as a conflict per contract, without replacing the old command's content.

A new key for an already completed TI-42 must not create a second operation. The intent-level constraint protects against callers trying to evade the API deduplication layer by changing keys.

When a retryable deadlock or concurrency error occurs, retry the entire unit of work in a new transaction while keeping the command identity stable. Do not re-run just the credit statement or an arbitrary fragment of the algorithm.

If the connection drops during commit, the client may not know whether the commit happened. That is an unknown outcome, not proof of rollback. Query or resend the same command through deduplication and contention arbitration, rather than creating a new intent.

## 12. When a business step goes beyond one database

### 12.1. A local transaction does not arbitrarily cover all resources

The following example is not atomic merely because of the annotation:

~~~java
@Transactional
public void completeOrder(Order order) {
    repository.markCompleted(order);
    remotePaymentClient.capture(order.paymentReference());
    emailClient.sendConfirmation(order);
}
~~~

If the payment service captures funds but the database transaction rolls back, the database does not automatically recall the external call.

If the database commits and then sending the email fails, an already completed commit cannot be rolled back by an exception in the subsequent email step.

Similarly, a local transaction does not automatically roll back changes sent to an independent cache or message broker. Having multiple resources participate in a shared transaction protocol requires actual support and configuration; do not infer it from an annotation.

### 12.2. Outbox creates a boundary between decision and delivery

A common design:

~~~text
Business transaction:
  - Update authoritative data.
  - Persist operation and state.
  - Write outbox event.
  - Commit.

Worker:
  - Read committed work.
  - Deliver to recipient.
  - Retry or reconcile by operation ID.
  - Record progress in its own boundary.
~~~

If the business transaction rolls back, there is no corresponding success event for the worker to send.

If the worker crashes after sending but before recording delivery, the message may be redelivered. The consumer needs to guard against duplicate effects using the operation or appropriate business identity.

A post-commit callback can help trigger work quickly, but it does not guarantee durable delivery on its own: the process can still crash between commit and the callback/send. When an obligation must not be lost, there must be a durable work source for recovery.

### 12.3. Multi-step workflows need explicit states and compensation

If completing an order requires capturing payment and reserving resources across independent systems, the workflow may look like:

~~~text
PENDING -> RESOURCE_RESERVED -> PAYMENT_PENDING -> COMPLETED
                                  |
                                  v
                         RECONCILIATION_REQUIRED
~~~

Each step has its own boundary. On failure, a compensating step such as releasing a reservation or issuing a refund is a new business operation, which may need retries and may not complete immediately.

Compensation does not mean turning time back to before the transaction. A history of "captured then refunded" differs from "never captured", and the system must represent that truthfully.

Do not mark COMPLETED early when only recording the intent to call a provider. Distinguish between accepted, in-progress, and final outcome states.

## 13. Process for determining the boundary for a use case

Six steps can be applied:

1. **Write the invariants.** For example: non-negative balance, exact approved content, one operation per intent, matching history sides.
2. **List decision data and mutated data.** Include permissions, versions, quotas, and deduplication markers.
3. **Inject failures between every pair of steps.** Ask what remains if the process crashes or a write fails.
4. **Select the mandatory atomic group.** Put them in the same transaction if resources allow.
5. **Add concurrency coordination mechanisms.** Locks, conditional updates, versions, and constraints must correspond to each invariant.
6. **Extract out-of-scope parts into a workflow.** With an operation ID, states, durable work source, and recovery path.

Then verify the actual boundary at runtime: proxy call path, transaction manager, datasource, propagation, and rollback policy.

Do not use class size, repository count, or HTTP boundaries as the sole criterion. A small use case may need multiple tables in one transaction; a large workflow may need multiple short transactions.

## 14. Testing transaction boundaries

### 14.1. Fault injection at each checkpoint

With initial data A = 100, B = 20, TI-42 = APPROVED, actively inject errors at the following points:

| Fault injection point before commit | Post-rollback result to verify |
|---|---|
| After claiming command key | No committed success receipt or abandoned operation |
| After debiting A | A = 100, B = 20 |
| After crediting B | Both wallets return to initial values |
| When writing second history side | First side is not retained and wallets are unchanged |
| After updating state | TI-42 remains APPROVED at original version |
| When writing outbox or finalizing receipt | No successful point transfer detached from required data |

In the example, all success data lives in the same transaction, so none of it may exist halfway. A log of a failed attempt may still exist if that is a separate audit design.

After each failure, submit a subsequent valid request to verify resources were not permanently consumed or stuck in an invalid "processing" state.

### 14.2. Concurrency and authorization testing

Add tests for:

- Two requests with the same key: same operation, not transferred twice.
- Two different keys for the same TI-42: at most one execution.
- Two intents consuming from a wallet insufficient for both: non-negative, no phantom history.
- Content modified after approval: cannot execute using a stale, out-of-scope approval.
- Permission revocation or ownership change: handled according to the effective ordering defined by the contract.
- Target wallet belongs to another tenant: no points transferred even if the caller knows the ID.
- Two different wallets, two valid operations: not globally serialized by an overly broad lock.

For contention, use synchronization points or execution schedules with evidence. Do not treat two tasks submitted close together as proof that a race was properly constructed.

### 14.3. Reading state from outside the finished transaction

Verify data through a new connection or persistence context after the transaction has truly committed or rolled back. Do not inspect only entities cached in the test's session.

If a test framework wraps the test case in a transaction itself, it can cause the invoked method to simply join the outer transaction and never commit at the point you expect. Separate committed fixtures, the use case invocation, and the verification step to observe the real boundary.

Mock repositories are useful for control flow branches, but they do not prove real rollbacks, unique conflicts, row locks, or database isolation.

### 14.4. Testing post-commit work separately

After commit, intentionally stop the worker, redeliver events, and make recipients respond slowly. Verify:

- Work requiring delivery is not lost.
- Retries preserve the operation identity.
- Duplicate business effects are not applied.
- Unknown outcomes are not recorded as unsubstantiated final success or failure.

Do not conflate "the database transaction is right" with "the entire workflow is complete". Those are two different layers of evidence.

## 15. Practice exercises

### Exercise 1: Selecting the atomic group

An order confirmation command includes checking approval, reserving inventory, saving the confirmed order, writing an outbox record, sending an email, and updating a search index.

Suppose orders, inventory, and outbox share a database. Identify which parts belong in the same transaction, which are processed post-commit, and which data ensures post-commit work is not forgotten.

### Exercise 2: Finding propagation bugs

An outer service calls `debit` with `REQUIRES_NEW`, then calls `credit` inside the outer transaction. `credit` throws an error.

Describe the committed state and explain why rolling back the outer transaction is insufficient. Redesign the boundary based on the point transfer invariants.

### Exercise 3: Checking changing permissions

Execution permission lives in a separate ACL table, while the service only locks the wallet row.

Design a schedule where A reads the permission, B revokes the permission and commits, and A proceeds. Choose a contract for when permissions take effect and state the protection mechanisms to add.

### Exercise 4: Recovering when commit is unknown

The client loses connection right at commit. It does not know whether TI-42 was executed.

Design a lookup or retry approach that does not create another operation, while still allowing a genuinely rolled-back transaction to be validly re-executed.

## 16. Key takeaways

Business transaction boundaries are derived from what must always remain true and which failure states must never exist.

In the point transfer example, debit, credit, history, state, command outcome, and event emission obligation must be coordinated within the same atomic step. Locks, versions, permissions, and constraints protect decisions against contention; idempotency protects against resending; stateful workflows protect parts extending outside the database.

An annotation is merely a declaration. Proof of a proper boundary is that after errors, retries, and concurrent operations, committed data still upholds the business contract.
