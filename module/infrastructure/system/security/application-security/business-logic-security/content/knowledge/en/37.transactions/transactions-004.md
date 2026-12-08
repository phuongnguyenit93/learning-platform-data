# Rollback semantics

## 1. What does rollback mean for business security?

Rollback is the cancellation of uncommitted changes within the scope of a transaction, or the cancellation of a portion of changes back to a savepoint if supported by the DBMS. For transactional data within that scope, the goal is to prevent a failed operation from leaving behind partial changes that violate the business contract.

For example, confirming a refund may include updating the total refunded amount, creating a refund transaction, consuming confirmation evidence, and storing an idempotency result. If creating the transaction fails, the system must not retain the incremented total refunded amount or return a success response without a corresponding transaction.

In business logic security, rollback helps protect invariants such as:

- No debit-only transaction without a credit when both changes must be atomic.
- No reporting a refund succeeded if required financial data was not persisted completely.
- No consuming execution authorization under one model while accidentally leaving an effect alive elsewhere.
- No allowing error branches to bypass approvals, object-level permissions, or amount limits.
- No turning post-error retries into uncontrolled new executions.

However, rollback only takes effect within the boundary that the transaction genuinely manages. It is not an undo button for every action a Java method has performed.

## 2. Defining the exact scope that gets undone

A database transaction typically manages changes executed through the connection or transaction context participating in it, on transactional objects supported by that DBMS.

```text
BEGIN
  UPDATE data A
  INSERT data B
  DELETE data C
ROLLBACK
```

If all three changes belong to the same transaction and have not committed, rollback cancels them per the database's guarantees. If operation B ran on a different connection that auto-committed, rolling back connection A cannot undo B.

| Change or effect | Does database rollback undo it automatically? |
|---|---|
| Updates to transactional tables in the same uncommitted transaction | Yes, per DBMS guarantees |
| Changes committed in a previous transaction | No |
| Changes from an independent transaction on another connection | No |
| External payment API calls | No |
| Emails or messages sent over a non-transactional channel | No |
| Files or objects written to an external store | No |
| Java variables, local caches, or mutated objects | Not automatically restored |
| Numbers allocated from a sequence or ID generator | Not reverted by default; depends on specific mechanism |
| DDL and specialized resources | Must check DBMS semantics, do not generalize from DML |

A gap in an ID sequence does not prove lost data. For instance, a PostgreSQL sequence may allocate a number and the transaction using it then rolls back. Do not treat "IDs must be contiguous" as a financial invariant or proof that a transaction committed.

SQL examples in this lesson illustrate transactional data. Across multiple databases, multiple services, or heterogeneous resources, a dedicated coordination design is needed; do not assume they share the same transaction simply because they are called from one method.

## 3. Rollback differs from isolation and authorization checks

Rollback protects the cancellation of changes inside a failed transaction. It does not guarantee that a transaction allowed to commit made a valid decision under concurrency.

For example, two requests both read "0 refunded out of 150,000 total", each decides to refund 100,000, and both commit. No exception occurs to trigger rollback, yet total refunded funds can exceed the limit if concurrency control is wrong.

You must coordinate with locks, conditional updates, data constraints, or suitable isolation. Likewise, a transaction can be atomic yet still perform an unauthorized action if object-level authorization is omitted.

```text
Atomicity:     do changes in a unit commit together or abort together?
Isolation:     how do concurrent transactions observe and affect each other?
Authorization: is the caller permitted to perform that change?
Invariants:    does the resulting state satisfy business rules?
```

A secure design must answer all four questions. Never use "having a transaction" as a substitute for checking prices, approvals, object ownership, or valid states.

## 4. Transaction lifecycle and the meaning of each failure point

```mermaid
flowchart TD
    A[Start transaction] --> B[Verify and modify data]
    B --> C{Need to abort?}
    C -->|Yes| D[Rollback]
    C -->|No| E[Send COMMIT]
    E --> F{Acknowledgment received?}
    F -->|Commit succeeded| G[Result is durable]
    F -->|Database confirms abort| D
    F -->|Connection lost, unknown| H[Look up and reconcile]
```

### 4.1. Before sending commit

If the transaction is aborted and all relevant effects lie inside it, those changes do not become a committed outcome. Retrying after the old transaction finishes may be considered, but the new attempt must re-check current permissions, approvals, states, and business limits.

If a process crashes while a transaction is open, the database handles the unfinished transaction upon detecting the lost connection per its mechanism. Do not assume locks are released instantaneously just because the client timed out; the transaction may still linger for a while.

### 4.2. After a successful commit

Rollback does not retroactively undo committed changes. Calling `rollback()` afterward may do nothing to the old transaction or affect another transaction depending on connection state, yet it is never proof the earlier transaction was undone.

If a committed result needs changing, a new business operation with its own conditions and audit trail is required, such as canceling an order or creating a compensating transaction.

### 4.3. When the commit outcome is uncertain

The application sends `COMMIT`, the database may have committed, yet the confirmation is lost in transit. An application-side exception is insufficient to conclude data was unchanged.

In this case, look up by a stable operation identifier or idempotency key on an authoritative source. If committed versus uncommitted cannot yet be distinguished, keep the state uncertain and reconcile; never issue a new command with a different key.

Even a subsequent `rollback()` call returning without error does not prove the prior commit never happened. You must distinguish the original transaction's outcome from the current state of the connection.

## 5. Refund example: which unit must commit together?

Suppose a refund intent is approved and has a valid amount. The confirmation operation needs to:

1. Claim handling rights for the same intent or request.
2. Check object-level permissions, intent version, and approval.
3. Consume confirmation evidence per policy.
4. Increment the refunded total without exceeding the allowed total.
5. Create a refund transaction with a stable identifier.
6. Transition the intent state and save the result for retry lookups.

If these data items reside in one database and the contract requires atomicity, they belong in the same transaction. When step 5 fails, steps 3 or 4 must not remain committed in another transaction while still describing the operation as atomic.

Example conditional update:

```sql
UPDATE order_refund_totals
SET refunded_minor = refunded_minor + :amount_minor
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND :amount_minor > 0
  AND refunded_minor <= paid_minor - :amount_minor;
```

The example assumes monetary values are within a valid integer range and columns have non-negative constraints. The application must require exactly one updated row. Zero updated rows means it must not proceed to create a successful transaction in this flow.

In PostgreSQL under `READ COMMITTED`, concurrent updates on the same row are serialized and the condition is re-evaluated against the appropriate row version after waiting. However, multi-row or multi-object rules still need separate analysis; do not infer that this single update statement protects every invariant in the system.

After the update, if inserting the transaction or saving state fails, rolling back the shared transaction cancels the total change. If the same operation already exists, handle the unique constraint and idempotency flow properly; do not treat every duplicate error as success.

## 6. An exception in Java does not equal rollback

An exception is a control-flow event in the program. It only leads to rollback if the transaction manager or application code actually requests aborting the transaction per configured rules.

### 6.1. JDBC and autocommit

JDBC connections often default to autocommit mode when newly created. Connection pools may reset or configure this differently; verify actual state rather than assuming.

If autocommit is enabled, each statement can complete as a separate transaction per JDBC and driver semantics. A method executing three SQL statements and throwing an exception on the third does not mean the first two roll back together.

```text
autocommit = true
UPDATE totals        -> may have committed independently
INSERT transaction   -> fails
throw exception      -> does not undo the committed UPDATE
```

For application-managed transactions, turn off autocommit before starting the business unit, use the same connection for participating statements, and manage commit/rollback explicitly.

### 6.2. Pattern separating pre-commit errors and commit errors

The Java pseudocode below highlights two different outcome types:

```java
RefundResult executeRefund(OperationId operationId, Command command) {
    Connection connection = acquireConnection();
    try {
        connection.setAutoCommit(false);

        RefundResult result;
        try {
            result = applyAllDatabaseChanges(
                connection, operationId, command
            );
        } catch (Exception failureBeforeCommit) {
            rollbackWithoutMaskingOriginalFailure(
                connection, failureBeforeCommit
            );
            throw translateBeforeCommitFailure(failureBeforeCommit);
        }

        try {
            connection.commit();
        } catch (SQLException commitFailure) {
            throw new CommitOutcomeNeedsResolution(
                operationId, commitFailure
            );
        }

        return result;
    } finally {
        releaseConnectionWithOutcomeAwareHandling(connection);
    }
}
```

This is pseudocode, not a complete transaction utility. Acquiring connections, handling setup errors, classifying database errors, closing/returning connections, and cleanup exceptions must be implemented according to the driver, pool, and framework in use.

Points to preserve:

- Business errors before commit must abort the entire unit requiring atomicity.
- If rollback also errors, do not mask the original cause; preserve the secondary cause and record that cleanup was unconfirmed.
- Commit errors must be classified by evidence; this example routes into an outcome-resolution branch rather than asserting rollback.
- If a connection-release error occurs after a confirmed commit, never infer business failure and blindly re-run.
- Do not emit a success response before commit is confirmed.

When commit fails due to a database reason confirming the transaction was aborted, a stronger conclusion can be drawn than in a connection-loss case. Not every exception from `commit()` carries the same level of uncertainty.

## 7. Rollback rules in Spring must be clearly understood

In common declarative Spring transaction models, default rollback typically applies to `RuntimeException` and `Error`, whereas checked exceptions do not carry the same default rule. Application configuration, annotations, and transaction managers can alter this behavior.

Therefore, if a business error is represented by a checked exception that needs to cancel all changes, configure it appropriately and verify real behavior. Example illustrating an intentional rule:

```java
@Transactional(rollbackFor = RefundValidationException.class)
public RefundResult confirmRefund(RefundCommand command)
        throws RefundValidationException {
    return applyRefundWithAllRequiredChecks(command);
}
```

Do not add or exclude rollback rules just to silence errors without determining what data will remain committed. A `noRollbackFor` does not make a business change safe; it allows the transaction to proceed according to actual configuration and conditions.

### 7.1. Catching errors and returning normally

Dangerous pattern:

```java
@Transactional
public ApiResponse confirmRefund(Command command) {
    increaseRefundedTotal(command);
    try {
        createRefundRecord(command);
    } catch (BusinessException failure) {
        return ApiResponse.error("Cannot create refund");
    }
    return ApiResponse.success();
}
```

If the exception is caught before the transaction interceptor sees it and the transaction has not been marked rollback-only, the method can return normally and commit the earlier change. The client receives an error response while data was partially mutated.

If the error originated from the database or an inner interceptor already marked rollback-only, the result may instead roll back at completion. Do not rely on either possibility by guesswork. Design explicitly: throw an appropriate error across the transaction boundary, mark rollback-only via the framework mechanism when needed, or express business rejections before making changes that must be undone.

### 7.2. Annotations must genuinely take effect

In proxy-based configurations, an internal call from one method to another on the same object usually does not pass through the proxy like an external call. If the design relies on an annotation on the internally called method, the transaction may not be created or propagation may not apply as expected.

Determine the actual call path and effective transaction boundary. Having `@Transactional` on a method in source code is not sufficient proof that database operations run in the right transaction.

Transactions also do not follow an asynchronous task just because the task was spawned inside a transactional method. A new thread or task needs its own boundary and context-passing mechanism; never share connections arbitrarily across threads.

## 8. Rollback-only and participating in a shared transaction

With propagation modes that join an existing transaction, multiple methods can share a single physical transaction. An inner method marking rollback-only can cause the entire transaction to abort when the outer method completes.

```text
Outer starts transaction
  Inner joins the same transaction
  Inner encounters error and marks rollback-only
  Outer catches exception and continues
Outer requests commit
  -> transaction is no longer allowed to commit
```

Catching the exception does not clear the rollback-only status. In some Spring flows, the outer method may hit an `UnexpectedRollbackException` upon completion. The key takeaway is that an outer method returning normally does not automatically mean data committed.

Do not cache a success response in memory or emit external events after knowing the shared transaction was marked for abort. If an incident needs logging, separate operational observability logs from business data and never declare success before the transaction finishes.

Never assume every `@Transactional` method is an independent transaction. You must check propagation, transaction manager, and actual connection behavior.

## 9. Savepoint: conditional partial undo

A savepoint marks a position inside a transaction. When rolling back to a savepoint, the database discards supported changes made after that position, while the outer transaction can continue if the error and DBMS allow it.

```sql
BEGIN;

INSERT INTO import_batches (batch_id, state)
VALUES (:batch_id, 'PROCESSING');

SAVEPOINT before_optional_note;

-- Perform a piece of work allowed to fail independently.
INSERT INTO optional_import_notes (batch_id, note)
VALUES (:batch_id, :note);

-- Branch handling when that piece fails:
ROLLBACK TO SAVEPOINT before_optional_note;

-- Other valid changes in the transaction can still proceed.
UPDATE import_batches
SET state = 'READY'
WHERE batch_id = :batch_id;

COMMIT;
```

This illustrates a control branch: the application only rolls back to the savepoint when needed. It is not a script mandating that note insertion always be discarded.

Savepoints are only appropriate when the business contract allows omitting that portion while still committing the rest. Never use a savepoint to bypass failed approval checks, mandatory financial ledger writes, or permission checks and still commit monetary effects.

### 9.1. A savepoint is not an intermediate commit

Changes before the savepoint are still not independently durable if the outer transaction has not committed. Rolling back the entire transaction discards them as well.

In JDBC, savepoints require proper transaction state and driver/database support. With an ORM, rolling back to a savepoint does not automatically revert every object in the persistence context to the exact matching state; verify actual integration capabilities.

An SQL error can also prevent a transaction from continuing normally. For instance, in PostgreSQL, after many types of statement errors, you must roll back the transaction or roll back to a valid savepoint created before the error in order to continue. Catching `SQLException` and executing the next statement without handling transaction state can fail again.

Do not assume every error is recoverable via savepoints. Connection failures or incidents terminating the transaction require a different workflow.

## 10. Nested transactions and independent transactions

Two organizational approaches often confused are a nested scope using savepoints and an independent transaction.

| Organization | Relationship with outer transaction | When outer rolls back |
|---|---|---|
| Join existing transaction, e.g., `REQUIRED` in appropriate context | Same physical transaction | Participating changes are aborted together |
| Nested scope via savepoint, e.g., `NESTED` when supported | Part of the outer transaction | Inner changes are still aborted along with outer |
| Independent transaction, e.g., `REQUIRES_NEW` when effective | Has its own commit/rollback | Already-committed inner changes can remain |

Propagation names do not replace checking whether the transaction manager supports those semantics. In particular, JDBC savepoint support does not mean every transaction manager or ORM operation shares identical nested behavior.

### 10.1. When do independent transactions cause discrepancies?

```text
Outer: check and process refund
  Independent inner: record "refund succeeded" and commit
Outer: ledger write fails -> rollback
```

The result is a record claiming success without corresponding business data. If a client or worker treats that record as authoritative, the system can return false outcomes or lose recoverability.

Conversely, if an independent inner transaction actually produces a financial effect and the outer rolls back the deduplication data, a retry can produce the effect a second time.

Do not move changes requiring atomicity into an independent transaction just so they "still save on error". Failed-attempt audits may need independent storage, but their content must state "request received" or "error recorded" per evidence, not uncommitted business success.

Independent transactions can also require an extra connection and block on locks held by the outer transaction. If outer waits for inner to finish while inner waits on data locked by outer, the design can deadlock itself or time out. Do not treat propagation as an automatic fix for locking issues.

## 11. Flush, memory, and cache do not share commit semantics

### 11.1. Flush is not commit

In an ORM, flushing can push pending changes out as SQL and surface constraint errors early. As long as the transaction has not committed, those transactional changes can still roll back.

```text
Mutate entity
  -> flush: SQL sent to database
  -> transaction still open
  -> rollback: transactional data discarded
```

Conversely, not calling flush explicitly does not mean the database hasn't received SQL; the framework may auto-flush before queries or at commit per its mechanism.

### 11.2. Java objects do not automatically revert to old state

```java
order.setState(OrderState.REFUNDED);
entityManager.flush();
// A subsequent mandatory step fails and the transaction rolls back.
```

The database may return to pre-transaction state, yet a retained Java reference should not be assumed to have automatically reverted to that exact state. Never use an entity touched by a failed transaction as the decision source for a retry.

Per the lifecycle and mechanism of the ORM in use, end the failed context, clear or create a new persistence context, and re-read necessary data. Never reuse a failed session/transaction as if merely catching an exception were enough.

### 11.3. Caches and success events

If a cache is updated to "refunded" before commit and the transaction rolls back, the cache can hold stale false state. If the cache is evicted before commit, another request can reload old data and leave the cache stale after commit.

A consistent strategy between commit and cache is required, such as post-commit invalidation accompanied by proper recovery mechanisms. Post-commit callbacks help avoid sending success notifications before commit, yet the process can still crash after commit and before the callback. When guaranteed eventual delivery of notifications is required, a transactional outbox is a design option.

Never use stale cache data as the sole basis for object-level permissions or financial limits if doing so could break invariants.

## 12. Off-database effects do not roll back with the method

The following pattern does not create an atomic unit across two systems:

```text
BEGIN database transaction
  update internal state
  call refund provider -> succeeds
  insert internal ledger -> fails
ROLLBACK database
```

Funds may already have been refunded at the provider while the database reverts to its old state. If the request is resent as a new intent, money can be refunded a second time.

Keeping a database transaction open during an HTTP call does not make an external API participate in rollback. It also prolongs lock retention and connection usage.

### 12.1. Intent acceptance and transactional outbox

One way to organize this:

1. Inside the internal transaction, verify permissions, approvals, and intent.
2. Persist the operation along with an outbox event and necessary acceptance state.
3. Commit and return the operation identifier.
4. A worker dispatches the external command with a stable deduplication identifier.
5. Save the result or reconcile when responses are lost.

Outbox bridges the gap between committing internal data and having a durable message-emission intent. It does not stop a worker from sending duplicates if it crashed after sending but before marking sent. The receiver or consumer still needs appropriate deduplication mechanisms.

If an external effect's outcome is unknown, do not perform a logical rollback by deleting the operation and sending a new command. Keep the audit trail and query by stable identifier.

### 12.2. Compensation is a new business operation, not database rollback

Once a transaction has committed or created an off-database effect, reversing it requires a compensating operation with its own permissions, conditions, and history.

For instance, canceling a successful charge may require creating a refund transaction. The original charge remains in the history; never delete it to pretend it never occurred.

Compensating commands can also time out, be rejected, or require approval. They need their own idempotency and reconciliation. In a saga, each step and each compensating command must have explicit states; never assume prior steps vanish when a later step fails.

## 13. Rollback, nonces, and idempotency

### 13.1. Rolling back together when effects share a transaction

If a nonce is consumed to confirm an internal change and policy permits retrying when the transaction did not commit, nonce consumption, business mutation, and idempotency result can be placed in the same transaction.

If rollback is confirmed, the nonce has not been durably consumed, the internal effect was not committed, and the authorization record in that transaction no longer exists. Subsequent attempts must still verify the nonce has not expired, the intent has not changed, and permissions remain valid.

A protocol that intentionally burns a nonce per attempt has a different policy. In that case, design re-issuance and recovery rather than committing nonce consumption separately while claiming everything reverts if the business transaction rolls back.

### 13.2. Never store success separately from business data

```text
Transaction A: save idempotency = SUCCESS and commit
Transaction B: update business data and roll back
```

A retry can receive a non-existent success. Conversely, committing business data and failing before saving idempotency in another transaction can leave retries unable to recognize the effect already occurred.

Whenever possible, persist deduplication results and business data in the same transaction. When impossible, maintain stable business identifiers, data constraints, and an intentional recovery workflow.

### 13.3. Distinguishing final business errors from retryable errors

A business rejection does not necessarily have to throw an exception and erase all traces. The system may intentionally store a rejection outcome per the idempotency contract, provided no invariant-violating changes are committed.

For example, a command rejected due to insufficient approvals can store a final outcome for that intent if the API specifies so. When approvals change and the client wants a new intent, follow proper workflow rules; do not mutate the old result into success.

Infrastructure failures with confirmed rollback versus uncertain commit outcomes follow different policies. Never use a single generic `FAILED` field to permit re-execution across all cases.

## 14. Retrying after rollback: under what conditions is it safe?

Retrying is not an automatic consequence of catching an exception. Before re-running, determine:

- Has the old transaction finished or could it still commit?
- Did all relevant effects stay strictly inside the aborted transaction?
- Did any external command, independent transaction, or callback already produce an effect?
- Is the same intent recognized by a stable operation ID and key?
- Does the new attempt re-check current permissions, approvals, and data?

Deadlocks or serialization failures may allow retrying the entire transaction once the database confirms that transaction was aborted. The new attempt must start from the proper boundary, not re-run just the final SQL statement using data read in the failed transaction.

Never automatically retry an entire method that both updates a database and calls an external API unless the external dispatch has proper deduplication.

### 14.1. Bounding retries

Set appropriate attempt limits, deadlines, and backoff; jitter can be added so multiple requests do not hit the same lock simultaneously. Release the transaction and connection before waiting for the next attempt.

A client-side deadline expiring does not prove the server stopped. If the first request is still processing, the new request must pass through the same claiming mechanisms and data constraints, never entering a branch that skips checks just because "this is a retry".

For uncertain commit outcomes, prefer looking up or resending the same intent through proper idempotency flows. A miss read from a lagging replica is insufficient to prove a fresh execution is safe.

## 15. Exploitable failure paths

| Weakness | How it can be abused | Protection direction |
|---|---|---|
| Unexpected autocommit | Induce an error in a later step to keep earlier changes | Verify real transaction boundaries and share the connection/context |
| Catch exception and return error response | Data mutated yet transaction still commits | Design clear rollback rules and control paths |
| Unconfigured checked exception | Business error fails to abort mandatory changes | Configure per error type and verify behavior |
| Savepoint skipping mandatory checks | Commit financial effect even after approval check fails | Allow partial success only when contract permits |
| Independent transaction records early success | Outcome state diverges from real data | Keep atomic changes in one transaction or model explicitly |
| Treating timeout as rollback | Re-send an already committed command | Look up by stable identifier and idempotency |
| Call provider then roll back database | External effect persists while internal trace is lost | Durable operation, deduplication, and reconciliation |
| Reusing entities after rollback | Decisions made on corrupt in-memory state | End failed context, re-read in an appropriate transaction |
| Multiple requests committing locally valid data | Break aggregate limits or multi-row rules | Synchronization and invariant constraints, not just rollback |

An attacker does not need database control to exploit these bugs. They only need to time requests, trigger predictable errors, or resend commands while the server is uncertain of the outcome.

## 16. Testing rollback by effects and invariants

### 16.1. Injecting faults at every mandatory boundary

In the refund flow, inject failures after every mutation: claiming rights, consuming nonce, updating total amount, creating transaction, transitioning intent state, and saving response.

After the failed transaction finishes, use an independent connection or transaction to read true state and verify changes requiring atomicity do not partially exist. Do not use the same persistence context holding modified entities to infer database state.

| Scenario | What to verify |
|---|---|
| Error after updating total amount but before inserting transaction | Total does not durably increase if transaction aborts |
| Error after consuming nonce in shared rollback model | Nonce and business mutation roll back together per policy |
| Error before commit | No durable success result if transaction was aborted |
| Lost response after commit | Retry does not create a second transaction |
| Lost commit confirmation | Outcome-resolution flow does not assume failure |
| Provider error after acceptance | Operation is not deleted to open a new command |

An exception thrown before sending `COMMIT` only tests pre-commit errors. It does not fully represent the case where the database committed but confirmation was lost; simulation or test infrastructure suited to that scenario is required.

### 16.2. Testing frameworks and propagation

Separately test runtime exceptions, checked exceptions, caught exceptions, transactions marked rollback-only, internal calls bypassing proxies, and cross-bean calls. Confirm actual results match the configuration the business flow relies on.

Test outer rollback after inner commits independently; test inner rollback to savepoint followed by outer commit; test full outer rollback after a nested scope. These tests clarify which changes survive and which are aborted.

Never wrap an entire test case in an auto-rolling-back transaction and conclude production shares the same boundary. That can hide autocommit bugs or prevent ever observing real commit timing. Explicitly designate which tests verify real commits and read results from an independent context.

### 16.3. Testing concurrency and permissions

Send two concurrent refund requests to verify aggregate limits hold when neither hits programming errors. Then inject a failure into one request while letting the other proceed to verify locks, rollbacks, and resulting data.

Modify permissions or approvals while a request waits and confirm the system's timing rules for applying permissions. Retries must re-check appropriate conditions, never reusing a stale authorization decision outside policy.

### 16.4. Checking outside the database as well

Inspect mocks or test environments for email, queues, and providers. A test showing only that tables rolled back does not prove no off-database effect occurred.

Count business transactions, total amounts, operations, and emitted events. Do not check only HTTP status codes, exception counts, or a single status flag.

## 17. Observability and incident handling

Track rolled-back transactions by root-cause category, deadlocks, serialization failures, transaction durations, and unknown commit errors. Combine with counts of operations awaiting reconciliation and mismatches between result data and business data.

Logs should correlate operations, attempts, and transaction boundaries without containing tokens, raw nonces, or full payment data. A message reading "method threw exception" should not be logged as "transaction definitely aborted" without supporting evidence.

When handling an incident:

1. Identify which transaction actually contained each change and whether independent transactions existed.
2. Find commit/rollback evidence and check whether the old transaction is still active.
3. Look up business data by stable identifiers on an authoritative source.
4. Inspect external effects, outbox/inbox, and related deliveries.
5. Choose replay, reconciliation, conditional retry, or authorized compensation commands.
6. Keep decision trails and evidence sources; never delete keys or edit state merely to re-run.

If an erroneous effect already occurred, data correction must follow an auditable, reconcilable business plan. Never pretend a manual post-commit fix is a rollback of the original transaction.

## 18. Self-check questions

1. Which changes genuinely share the same transaction, connection, and transaction manager?
2. Which exceptions trigger rollback, and which are caught or follow different rules?
3. If a method returns normally yet the transaction is already rollback-only, what will the client receive?
4. Is a savepoint skipping a mandatory step of a business invariant?
5. Does an already-committed independent inner transaction still persist when the outer transaction rolls back?
6. After rollback, which entities, caches, or events might still reflect uncommitted data?
7. If commit confirmation is lost, which identifier allows locating the outcome without creating a new effect?
8. How are off-database effects deduplicated, reconciled, or compensated?

Rollback semantics must be described in terms of mutation scope and transaction termination evidence, not merely whether a method throws an exception. Securing business logic demands proper atomic boundaries, complete permission and invariant checks, and safe recovery for committed or uncertain outcomes.
