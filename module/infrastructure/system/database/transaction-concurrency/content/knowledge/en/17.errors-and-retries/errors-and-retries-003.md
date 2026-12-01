# Why You Usually Have to Re-Execute the Entire Transaction

When a transaction encounters a deadlock, serialization failure, or update conflict, re-running only the final SQL statement is usually insufficient to guarantee correctness. Write results are normally calculated based on data the transaction read earlier. If another transaction has changed that data, old decisions may no longer be valid.

Therefore, when the database requires a transaction to be retried, the application typically needs to **roll back and re-execute the entire business unit of work**: re-read the data, re-check conditions, recompute, and rewrite changes inside a new transaction. The new transaction has a fresh snapshot and lock state, so decisions are made based on current data that it is allowed to see.

Not every SQL error forces re-running the entire transaction. Some errors only fail the current statement and the transaction can still continue. Retry scope must be based on DBMS error semantics, transaction state, and whether subsequent statements depend on previously read data.

## 1. A Transaction Is a Unit of Read, Decision, and Write

A business transaction typically consists of several related steps:

1. Read the current state.
2. Validate business rules.
3. Calculate changes.
4. Write to one or more tables.
5. Commit to publish the results.

For example, when making a sale, the application reads inventory quantity, checks if stock is sufficient, deducts the quantity, creates an order, and logs the transaction history. Together, these steps form one business unit.

~~~text
BEGIN TRANSACTION
       |
       v
Read current data
       |
       v
Check business conditions
       |
       v
Calculate changes
       |
       v
UPDATE / INSERT multiple tables
       |
       v
COMMIT
~~~

These steps are not independent. The outcome of the write step depends on data and decisions from earlier steps. If the transaction fails due to a concurrency conflict, part of the input data or assumptions the application used for calculations may already be stale.

Re-running only the final UPDATE statement with old parameters can write a result that is no longer valid for the new state. Re-running the entire transaction allows the application to rebuild its decision on fresh data.

## 2. Why Can Re-Running Only the Last Statement Be Wrong?

Suppose the Inventory table has 10 items. Two customers simultaneously order 7 items each.

Transactions A and B both read quantity 10:

~~~text
Initial state: AvailableQuantity = 10

Transaction A                       Transaction B
--------------                       --------------
Read quantity = 10
Compute remaining = 10 - 7 = 3
                                     Read quantity = 10
                                     Compute remaining = 10 - 7 = 3
Write quantity = 3
COMMIT
                                     Attempt to write quantity = 3
                                     Conflict encountered
~~~

Suppose the database aborts transaction B due to a write conflict or serialization failure. If the application only re-runs the UPDATE statement with the already-computed value of 3, it may overwrite the current state and lose track of order A. In another case, if the application only re-runs the INSERT order statement without re-checking inventory, it could create an order exceeding actual stock.

The right way is to start a new transaction and re-read:

~~~text
Transaction B retry
-------------------
BEGIN new transaction
Read current quantity = 3
Check purchase request for 7
Insufficient stock
ROLLBACK or return out-of-stock result
~~~

A retry does not merely repeat the write operation. It repeats the **business decision** based on the fresh state.

### 2.1. Example with Absolute Values

A common implementation:

~~~sql
BEGIN TRANSACTION;

SELECT AvailableQuantity
FROM dbo.Inventory
WHERE ProductId = @productId;

-- Application reads 10 and calculates @newQuantity = 3.

UPDATE dbo.Inventory
SET AvailableQuantity = @newQuantity
WHERE ProductId = @productId;

INSERT INTO dbo.Orders (ProductId, Quantity)
VALUES (@productId, 7);

COMMIT TRANSACTION;
~~~

If the transaction has to retry yet keeps `@newQuantity = 3` without re-reading inventory, the application is using an outdated decision.

For simple business logic, the condition and calculation can be moved into an atomic UPDATE:

~~~sql
UPDATE dbo.Inventory
SET AvailableQuantity = AvailableQuantity - @requestedQuantity
WHERE ProductId = @productId
  AND AvailableQuantity >= @requestedQuantity;
~~~

Then check the affected row count. If it is 1, the stock deduction succeeded; if it is 0, the product does not exist or stock is insufficient.

Atomic updates eliminate the gap between reading the quantity and writing the new value. However, if the transaction also has to check multiple tables, compute shipping fees, apply customer limits, or create related records, the entire business logic may still need to be re-run when the transaction is aborted.

## 3. Errors That Usually Require Retrying the Entire Transaction

Certain errors indicate that the current execution schedule cannot safely proceed with the data already read.

### 3.1. Deadlock Victim

A deadlock occurs when transactions wait on each other's resources in a cycle.

Example:

~~~text
T1                                  T2
--                                  --
Lock row A
                                    Lock row B
Request lock on row B
                                    Request lock on row A
Wait for T2                         Wait for T1

Wait cycle detected.
Database selects one transaction as victim.
~~~

The victim transaction must be aborted, or at least the deadlocking operation rolled back according to DBMS rules. If prior reads and calculations depended on locks or data that changed, the application should roll back the business unit and re-run from the beginning.

Retrying only the deadlocked statement may be insufficient because prior decisions might have relied on stale state. Re-executing the entire transaction also allows locks to be acquired under a new schedule.

### 3.2. Serialization Failure

At the SERIALIZABLE isolation level, the DBMS must ensure committed transactions are equivalent to a valid serial execution order. If it detects an execution schedule that could produce an anomaly, the database may abort a transaction.

For example, PostgreSQL may report SQLSTATE 40001:

~~~text
ERROR: could not serialize access due to read/write dependencies among transactions
SQLSTATE: 40001
~~~

The failed transaction may have read multiple rows, checked a predicate, and calculated changes. A new transaction must take a new snapshot and re-execute those steps.

If only the final UPDATE is re-run, the application could reuse read results from the old snapshot and recreate the exact anomaly that SERIALIZABLE just prevented.

### 3.3. Optimistic Concurrency Conflict

An application might read a row with Version = 5, and the user spends a few minutes editing it. Another request already updated that row to Version = 6.

The conditional UPDATE statement:

~~~sql
UPDATE Product
SET Price = @newPrice,
    Version = Version + 1
WHERE ProductId = @productId
  AND Version = @versionRead;
~~~

updates zero rows because the version no longer matches. This is not necessarily a database error to auto-retry. The application must re-read the data, compare changes, and decide whether the user's intent can be reapplied or if they need to resolve the conflict.

If the entire business operation depended on the old version, it must be recomputed from the start. For edit forms, do not automatically overwrite someone else's newer changes simply by resubmitting the same payload.

### 3.4. Constraint Violations Are Not Automatically Retryable Errors

For example, two transactions attempt to create the same username simultaneously. A unique constraint lets one succeed and rejects the other.

This is usually a business outcome: the name is already taken. Immediately retrying with the same data will continue to fail.

Similarly, a CHECK constraint, foreign key violation, or exclusion constraint may indicate invalid input data or an already booked resource. Only retry when the error can be transient and the application can re-read state to make a new decision.

## 4. Why Snapshots and Previously Read Data Cannot Be Arbitrarily Reused

A transaction may read multiple pieces of data from the same snapshot. Subsequent decisions rely on relationships between those values.

For example, an application transfers money between two accounts:

1. Read account A balance.
2. Read account B balance.
3. Check if A has sufficient funds.
4. Calculate fee based on account B's type.
5. Deduct funds from A.
6. Credit funds to B.
7. Record transfer history.

If the transaction is aborted due to deadlock or serialization failure, do not simply re-run the debit/credit steps using the already-calculated numbers. Balances, account statuses, fees, or limits may have changed.

~~~text
First run
---------
Snapshot S1
Read A = 1,000
Read B = 500
Calculate fee = 10
Calculate amount received = 490
Write changes
Transaction aborted

Retry run
---------
Snapshot S2
Re-read A, B, and current rules
Recalculate fee and amount received
Write new changes
COMMIT
~~~

The new snapshot may return different values. Retrying the entire transaction guarantees that checks and calculations are both based on a single valid state under the chosen isolation level.

This is especially critical for multi-row rules such as:

- Aggregate limit across a group of accounts.
- Remaining seats for an event.
- Minimum number of staff required on duty.
- Condition that a customer has only one active order in progress.
- States of multiple records that must transition together.

## 5. Retry Scope Depends on Error Type and DBMS

Not every error causes the entire transaction to roll back. Some DBMSs mark the transaction as uncontinuable; others only roll back the failing statement. The application must know this state accurately.

| DBMS | Common error | Processing scope to note |
|---|---|---|
| PostgreSQL | 40001 serialization failure | Must roll back and re-run entire transaction on a new snapshot |
| PostgreSQL | 40P01 deadlock detected | Transaction is aborted; roll back and retry entire business unit |
| SQL Server | 1205 deadlock victim | SQL Server rolls back the victim transaction; retry entire transaction |
| SQL Server | 1222 lock request timeout | Statement timed out; remaining transaction state depends on context and config, check XACT_STATE and handle rollback appropriately |
| MySQL InnoDB | 1213 deadlock found | InnoDB rolls back entire victim transaction; retry transaction |
| MySQL InnoDB | 1205 lock wait timeout | Default usually rolls back timed-out statement; innodb_rollback_on_timeout setting can change this to full transaction rollback |
| Oracle | ORA-08177 cannot serialize access | SERIALIZABLE transaction cannot continue on snapshot; roll back and retry entire transaction |
| Oracle | ORA-00060 deadlock detected | Oracle usually rolls back the deadlocked statement; transaction may still be active, but the application should re-evaluate the entire unit of work before continuing |

This table describes common behaviors and does not replace documentation for your specific version and configuration. For example, SQL Server can use SET XACT_ABORT to alter how certain errors are handled; MySQL has its own configuration for lock wait timeout. The application must know whether the transaction is still active, already rolled back, or in an uncommittable state.

### 5.1. PostgreSQL: Transaction Marked as Aborted

After an error inside a PostgreSQL transaction, subsequent statements typically return errors until the transaction is ROLLED BACK or rolled back to a valid savepoint.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 1;

-- If the transaction hits a serialization failure or deadlock,
-- the transaction cannot proceed normally.

ROLLBACK;
~~~

You cannot simply resend the next UPDATE statement on the same aborted transaction. You must roll back and open a new transaction.

### 5.2. SQL Server: Checking Transaction State

With some errors, the transaction may remain active; with others, it may no longer be committable. Use XACT_STATE() to check:

~~~sql
SELECT XACT_STATE();
~~~

Common values:

- 1: transaction is active and committable if logic permits.
- 0: no active transaction.
- -1: transaction is in an uncommittable state; can only read or roll back the entire transaction.

When handling errors, the application should roll back the transaction if it is no longer safe or able to proceed. Never assume every exception leaves the transaction in the same state.

### 5.3. MySQL: Distinguishing Deadlock from Lock Wait Timeout

InnoDB normally rolls back the entire transaction when a deadlock is detected. For a lock wait timeout, by default only the timed-out statement is rolled back; the transaction may remain open. The `innodb_rollback_on_timeout` setting changes this behavior.

Even when the database only rolls back the statement, the application can still choose to roll back the entire transaction if the failed statement invalidates earlier decisions. This decision must be based on business dependencies, not merely on whether the transaction is still open.

## 6. When Is Retrying Only a Single Statement Sufficient?

Retrying a single statement may be appropriate when all of the following conditions are met:

- The DBMS confirms only that statement was rolled back and the transaction remains valid.
- The statement does not depend on a snapshot or read result that has become stale.
- Prior statements in the transaction do not need to be recalculated.
- Re-running does not produce duplicate side effects.
- Business rules remain valid after the statement is re-executed.

For example, a standalone UPDATE statement incrementing a counter via an atomic operation can be retried after a transient error if the transaction is still valid and the application knows the previous attempt was not applied.

Conversely, if the application read a balance, calculated a new amount, and then updated it, retrying only the UPDATE with the old value can produce incorrect results.

A statement can be retried individually only when it is genuinely an independent unit. If it is the final step of a read-check-write sequence, re-evaluate the entire sequence.

### 6.1. Savepoints Are Not a Way to Keep an Old Snapshot Past a Serialization Failure

Savepoints allow rolling back a portion of operations within a transaction:

~~~sql
BEGIN;

SAVEPOINT before_optional_step;

-- Execute an operation that might fail.

ROLLBACK TO SAVEPOINT before_optional_step;

-- Continue remaining valid operations.
COMMIT;
~~~

This mechanism is useful when part of the business logic is optional and its failure does not invalidate prior decisions.

However, a savepoint does not turn a transaction that hit a serialization failure into one that can continue with the same old data. Nor does it automatically refresh prior reads. When the DBMS requires a transaction retry, a new transaction must be started.

## 7. Safe Retry Procedure

A safe retry requires clearly defining business boundaries, classifying errors, and always creating a new transaction when the old one was aborted.

General flow:

~~~text
attempt = 1

Loop up to MAX_RETRIES:
    BEGIN new transaction

    Re-read required data
    Validate business rules
    Recalculate changes
    Write changes
    COMMIT

    If successful:
        Return result

    If error:
        ROLLBACK if transaction still exists
        Classify error

        If error is retryable:
            Wait with bounded backoff and jitter
            Increment attempt
            Start new transaction
        Else:
            Return error to caller
~~~

The key point is that reading, checking, and calculating must sit inside the boundary being re-executed. If input data is loaded before the transaction and reused across multiple retries, the application may still rely on stale state.

### 7.1. Service-Layer Pseudocode

~~~java
public Result executeBusinessOperation(Command command) {
    int maxAttempts = 4;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionRunner.execute(status -> {
                // Re-read data inside the new transaction.
                Account source = accountRepository.findForUpdate(
                    command.sourceAccountId()
                );
                Account target = accountRepository.findForUpdate(
                    command.targetAccountId()
                );

                // Validate and recalculate on current data.
                validateTransfer(source, target, command);
                TransferPlan plan = calculateTransfer(
                    source, target, command
                );

                // Write all changes belonging to the same business unit.
                applyTransfer(plan);
                transferRepository.insert(plan.toRecord());

                return plan.toResult();
            });
        } catch (RuntimeException error) {
            if (!isRetryableTransactionError(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            sleepWithBackoffAndJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

This is conceptual pseudocode using a transaction callback. API names and error detection depend on the framework. Ensure each callback invocation genuinely creates a new transaction, and an exception rolls back the old transaction before the loop starts the next iteration.

Do not catch and retry every RuntimeException. Invalid data errors, authorization errors, business constraint errors, or programming bugs do not disappear on their own when re-run.

### 7.2. Do Not Place Previously Read Data Outside the Retry Loop

Incorrect boundary example:

~~~java
Account account = accountRepository.findById(accountId);

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        transactionRunner.execute(status -> {
            // Reuses account read before retry attempts.
            account.debit(amount);
            accountRepository.save(account);
            return null;
        });
    } catch (RetryableException error) {
        // Retries, but input data is still stale.
    }
}
~~~

This example reads Account once and reuses the old object. Even if the callback runs again in a new transaction, in-memory data is not automatically refreshed.

The correct approach is to reload data inside the callback:

~~~java
transactionRunner.execute(status -> {
    Account account = accountRepository.findForUpdate(accountId);
    validateBalance(account, amount);
    account.debit(amount);
    accountRepository.save(account);
    return null;
});
~~~

If the callback is re-executed, the query is also re-executed on the new transaction.

## 8. Backoff, Jitter, and Retry Limits

If multiple transactions encounter a deadlock or serialization failure together, they may all retry simultaneously and contend over the same resources again. This is the retry storm phenomenon.

A common policy is exponential backoff with jitter:

~~~text
delay = min(maxDelay, baseDelay * 2^(attempt - 1))
actualDelay = random(0, delay)
~~~

Illustrative example:

| Attempt | Maximum wait before next attempt |
|---:|---:|
| 1 | 50 ms |
| 2 | 100 ms |
| 3 | 200 ms |
| 4 | 400 ms |

Actual values must be tuned to system latency, error types, and request timeouts. Jitter prevents clients from waking up and retrying at the exact same moment.

Principles:

- Set a maximum number of retries.
- Ensure total retry time does not exceed the request or job deadline.
- Only retry recognized transient errors.
- Apply backoff and jitter when workloads have multiple concurrent clients.
- Record retry counts, error types, and success rates.
- If a resource is constantly contested, consider serializing by business key or changing the design instead of endlessly increasing retry counts.

Retry is a recovery mechanism, not a substitute for fixing a transaction that holds locks too long or a query that consistently causes deadlocks.

## 9. Idempotency: A Critical Requirement When Re-Running

A transaction can be retried after the database rolls back. However, if the operation has side effects outside the database, re-running can repeat the action.

Example:

1. The application calls the Payment Provider and the provider captures funds.
2. The application writes the PAID status in the database.
3. The database deadlocks or the connection drops before the application receives the COMMIT response.
4. The application retries and calls the provider again.

If the provider does not recognize duplicate requests, the customer may be charged twice.

**Idempotency** is the ability to execute the same request multiple times without causing additional unintended business effects.

### 9.1. Using a Unique Request Key

The application can generate a stable RequestId for the business operation and store it in the same transaction as the outcome:

~~~sql
CREATE TABLE PaymentOperation
(
    RequestId       varchar(100) PRIMARY KEY,
    OrderId         bigint NOT NULL,
    Status          varchar(30) NOT NULL,
    ProviderTxnId   varchar(100) NULL
);
~~~

When processing a request, the application checks if the RequestId already exists. If a completed result exists, return the previous result. If not, create the operation and process according to state.

A unique constraint on RequestId protects against two requests creating the same business operation concurrently. On conflict, the application reads the current operation instead of creating a new transaction.

RequestId must represent the same business intent across retry attempts. If every retry generates a new key, deduplication stops working.

### 9.2. Decoupling Side Effects from the Transaction with an Outbox

When messages need to be sent or external services called after a database commit, the Transactional Outbox pattern lets events be written inside the business transaction. A worker dispatches events afterward, and the consumer processes them idempotently.

~~~text
Database transaction
  UPDATE Order
  INSERT Outbox(EventId, PaymentRequested)
  COMMIT

Worker
  Read Outbox
  Send message with stable EventId
  Mark as sent

Consumer
  Check if EventId has already been processed
  If not: execute business logic and record EventId
~~~

If the worker stops after sending but before marking as sent, the message may be redelivered. The consumer must recognize already-processed EventIds so it does not create a side effect a second time.

Outbox ensures events are durably persisted alongside database changes. It typically provides at-least-once delivery, so idempotency is still needed in publishers/consumers.

## 10. Timeout During COMMIT: Outcomes May Be Unknown

A tricky scenario occurs when the network connection drops right when the application sends COMMIT.

~~~text
Application                       Database
-----------                       --------
Send COMMIT
                                  COMMIT succeeds
Connection lost before receiving ACK
Receive timeout
~~~

The application does not know whether the transaction committed or not. This is an **ambiguous commit outcome**. You cannot conclude the transaction rolled back just because the client received no response.

If the application resends the entire operation with a new RequestId, the business action may be executed twice. Safe handling:

1. Use a stable idempotency key for the business intent.
2. After reconnecting, query the operation status using that key.
3. If the operation already completed, return the stored result.
4. If it does not exist yet or is still in an intermediate state, proceed according to the designed recovery workflow.
5. Do not automatically create a new operation just because the client timed out during COMMIT.

For database-only operations, a unique request key and operation state can help determine the outcome. For external side effects, you additionally need the provider's idempotency key, an outbox, or a reconciliation process.

## 11. Retries and Non-Idempotent Operations

Not all logic is safe to execute multiple times. The following operations require special design:

- Sending emails or SMS.
- Charging or refunding payments.
- Sending push notifications.
- Calling APIs that create resources in external services.
- Writing files or uploading documents.
- Publishing messages to systems without deduplication support.
- Incrementing counters outside the database.
- Writing business logs where every write generates a new event.

If a side effect must occur exactly once by business rules, do not place it inside a transaction callback that frameworks may automatically retry unless that side effect is idempotent.

Some mitigation approaches:

**Idempotency key:** use the same key across all retries so the service recognizes the same request.

**Transactional Outbox:** record the intent to emit an event inside the database transaction, then let a worker safely dispatch it later.

**Inbox/deduplication:** the consumer stores processed EventIds in the same transaction as its business state changes.

**Saga/compensation:** if one step succeeded and a later step fails, execute an identifiable, retryable compensating action.

**Reconciliation:** for payments or external systems, query transaction status before deciding to resend or refund.

## 12. When to Auto-Retry vs. When User Decision Is Needed?

| Scenario | Handling approach |
|---|---|
| Deadlock victim and operation can be safely repeated | Roll back and retry entire transaction with limits |
| Serialization failure | Roll back, re-read snapshot, and re-run entire transaction |
| Lock wait timeout | Check whether DBMS rolled back statement or transaction; decide retry based on state and logic |
| Optimistic version conflict in a form | Reload data, merge if safe, or prompt user to resolve |
| Unique constraint because someone just created the same value | Return business error or read current result; do not retry blindly |
| CHECK/foreign key violation due to input data | Return validation error; fix input before retrying |
| Timeout during COMMIT | Determine outcome via idempotency key or operation status; do not assume rollback |
| HTTP timeout when calling an external service | Look up status via request key; retry with same key if service supports it |

Automatic retry suits transient conflicts that the application can resolve by re-reading and recalculating. If reapplying a change could alter the user's intent, the application must notify about the conflict instead of silently overwriting.

## 13. Reducing the Need for Retries Through Better Transaction Design

Retries are necessary, but they should not be the only way to tolerate contention.

**Keep transactions short.** Do not wait for user input, HTTP, RPC, or message brokers while a transaction is open.

**Access resources in a consistent order.** If transactions consistently update Account A then Account B, the risk of deadlocks from opposing lock orders decreases compared to each transaction picking a different order.

**Use atomic statements.** Combine the condition and update into a single UPDATE when business logic can be expressed that way.

**Create appropriate indexes.** Indexes can reduce scan ranges and the number of locks required, though extra indexes also increase write overhead.

**Batch appropriately.** For bulk operations, COMMITting per batch can reduce lock hold duration; ensure business rules tolerate partial processing.

**Protect invariants with constraints or guard rows.** Do not simply read COUNT and assume the result still holds during writes. Use database mechanisms that enforce concurrency control.

**Do not hold snapshots too long.** Long-running read transactions can retain old row versions and increase MVCC overhead, in addition to conflict risks.

## 14. Monitoring and Verifying Retries

To know whether retries are helping the system recover or masking a design flaw, track:

- Total transaction count and percentage of transactions requiring retries.
- Counts of deadlocks, serialization failures, lock wait timeouts, and optimistic conflicts.
- Error types by DBMS and specific error codes.
- Average and maximum retry counts per request.
- Retry success rate.
- Additional latency introduced by backoff and re-execution.
- Transactions or queries frequently appearing in deadlocks.
- Number of duplicate operations deduplicated.
- Cases of COMMIT with unknown outcomes.

DBMS-specific tools can be used:

| DBMS | Diagnostic sources |
|---|---|
| PostgreSQL | Log SQLSTATE 40001/40P01, pg_stat_activity, pg_locks, and deadlock logs |
| SQL Server | Extended Events deadlock graph, error 1205, sys.dm_tran_locks, and sys.dm_exec_requests |
| MySQL InnoDB | SHOW ENGINE INNODB STATUS, Performance Schema data_locks/data_lock_waits, and error logs |
| Oracle | Alert log, deadlock trace, ORA-08177/ORA-00060 details, and session waits |

Do not merely count retries. If retry rates spike suddenly, investigate which transactions are contending, which data is frequently updated concurrently, and whether lock scope or transaction duration can be reduced.

## 15. Principles to Remember

- A transaction is typically a dependent unit of read, validation, calculation, and write steps.
- When a deadlock or serialization failure aborts a transaction, previous reads and calculations may no longer be valid.
- Retrying only the last SQL statement can use stale data, overwrite newer changes, or violate invariants.
- Retrying the entire transaction means rolling back, opening a new transaction, re-reading data, re-validating rules, recalculating, and rewriting.
- Not every error requires retrying the entire transaction; rollback scope depends on the DBMS and error type.
- PostgreSQL serialization failure 40001 and deadlock 40P01 require a new transaction; SQL Server deadlock victim 1205 and InnoDB deadlock 1213 usually roll back the victim transaction.
- Lock wait timeout and deadlock do not necessarily share the same rollback scope across every DBMS.
- Only retry recognized transient errors; do not blindly retry constraint violations or validation errors.
- Use retry limits, exponential backoff, and jitter to prevent retry storms.
- Data that needs re-reading must reside inside the callback or retry boundary; do not reuse old objects from before the loop.
- Use idempotency keys, Outbox, Inbox, or Sagas to protect external side effects.
- A timeout during COMMIT can leave an unknown outcome; query by request key rather than assuming rollback.

Re-executing the entire transaction restores the consistency of a business decision after the initial execution schedule encounters a conflict. A new transaction reads fresh state, re-checks conditions, and applies changes consistent with data protected by the database. With properly designed retry boundaries and idempotency, applications can recover from deadlocks or serialization failures without losing updates or repeating side effects.
