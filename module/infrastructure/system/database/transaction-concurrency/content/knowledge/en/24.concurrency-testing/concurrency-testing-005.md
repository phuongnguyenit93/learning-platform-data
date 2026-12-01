# Testing Retries After Deadlock or Serialization Failure

In a system with many concurrent transactions, a transaction is sometimes rejected by the DBMS even when input data is completely valid. Two common causes are **deadlocks** and **serialization failures**. These can be transient contention errors: if the entire business unit of work is re-executed in a new transaction, it can succeed against the latest data state.

However, retrying is only safe when the application accurately identifies the error class, terminates the old transaction, starts a new transaction, and recomputes from fresh data. Re-running only the last SQL statement or reusing an old persistence context/snapshot can repeat the error or write stale data. If the transaction triggered external side effects—such as payments, emails, or messages—retrying can even duplicate those effects.

This lesson covers how to design and test retries after deadlocks or serialization failures: identifying which errors are retryable, placing transaction boundaries properly, applying bounded backoff, protecting idempotency, and constructing a reproducible two-session schedule to verify outcomes.

## 1. How Do Deadlocks and Serialization Failures Differ?

Both errors can prevent a transaction from committing, but the DBMS rejects them for different reasons.

A **deadlock** occurs when transactions form a resource wait cycle. For example, A holds a lock on row 1 and waits for row 2, while B holds a lock on row 2 and waits for row 1. The DBMS detects the cycle and selects one transaction as the victim to break the deadlock. The victim transaction must be terminated according to DBMS rules before retrying.

A **serialization failure** occurs when the DBMS cannot accept an execution schedule because its outcome is not equivalent to any valid serial ordering under SERIALIZABLE isolation. The DBMS may block a transaction or detect a dangerous dependency and abort it. This failure does not necessarily involve a lock-wait cycle like a deadlock.

| Criterion | Deadlock | Serialization Failure |
|---|---|---|
| Cause | Resource wait cycle | Read/write schedule cannot be serialized under required isolation level |
| Occurs when | Transactions acquire locks in conflicting orders forming a cycle | Transactions have dangerous read/write dependencies, even without long lock waits |
| DBMS handling | Chooses a victim to break the cycle | Blocks or aborts a transaction to preserve serializable semantics |
| Typical evidence | Deadlock graph, owner/waiter, resource, and victim | Serialization error, SQLSTATE, or DBMS-specific conflict info |
| Retryable? | Usually yes if the business unit is safe to re-run | Usually yes; must re-run from the beginning in a new transaction/snapshot |

Do not lump lock timeouts together with deadlocks. A transaction may wait past a lock timeout simply because a long-running blocker exists, with no cycle at all. Lock timeouts can be retried in some workloads, but require a separate policy and blocker investigation; blind retries may just worsen load.

## 2. Why Must You Re-Run the Entire Transaction?

Suppose a transaction transfers 200 from account A to B. It reads balances, checks conditions, computes fees, updates both accounts, and writes ledger entries. If the final UPDATE hits a deadlock, the transaction may already be rolled back or invalid.

Re-running only the final UPDATE with amounts computed from the old snapshot is unsafe. In the meantime, another transaction may have changed the balance or credit limit. A proper retry must:

1. Terminate the failed transaction via rollback or the DBMS's rollback mechanism.
2. Start a brand-new transaction.
3. Re-read all data that business decisions depend on.
4. Re-check invariants and business conditions.
5. Recompute amounts, fees, and limits.
6. Re-apply all database modifications.
7. Commit the new transaction.

~~~text
Attempt 1
  BEGIN
  read balance and limit
  compute
  update accounts / ledger
  DEADLOCK or SERIALIZATION FAILURE
  ROLLBACK

Attempt 2 (new transaction)
  BEGIN
  re-read balance and limit
  recompute
  update accounts / ledger
  COMMIT
~~~

The new transaction needs a fresh snapshot. If the application catches the error and keeps using the same transaction or stale entity state, it may proceed inside a transaction marked failed or compute with outdated data.

## 3. Error Classification by DBMS

The application must rely on stable driver/DBMS error codes rather than substring-matching `"deadlock"` in messages. Exact codes vary by provider, version, or wrapping exception layers.

| DBMS | Common Deadlock Code | Serialization Failure / Related Contention Code | Notes |
|---|---|---|---|
| PostgreSQL | SQLSTATE 40P01 (`deadlock_detected`) | SQLSTATE 40001 (`serialization_failure`) | After a statement error inside a transaction, the transaction enters an aborted state until ROLLBACK or ROLLBACK TO SAVEPOINT. |
| SQL Server | Error 1205 | May encounter serialization/transaction retry errors depending on mechanism and isolation; classify app-specific codes | The deadlock victim transaction is rolled back; `XACT_STATE()` and `XACT_ABORT` govern transaction cleanup in other scenarios. |
| MySQL/InnoDB | Error 1213 (`ER_LOCK_DEADLOCK`) | Separate serialization failures do not share the same code; lock wait timeout is 1205 | InnoDB usually rolls back the entire transaction on deadlock. Lock wait timeout by default rolls back only the statement; `innodb_rollback_on_timeout` can alter this. |
| Oracle | ORA-00060 | Isolation/transaction errors have distinct situation-specific codes | Deadlock detection typically rolls back only the statement causing the deadlock; never assume the whole transaction rolled back. Handle transaction state explicitly. |
| SQLite | `SQLITE_BUSY`/`SQLITE_LOCKED` in contention scenarios | `SQLITE_BUSY_SNAPSHOT` can occur when a read snapshot cannot upgrade to a writer | Usually requires ending the transaction and starting fresh if decisions depended on the old snapshot. |

The codes above are a starting point for classification, not a substitute for your running driver/DBMS documentation. For example, a framework may wrap SQLSTATE 40001 into a generic exception; use an exception translator or inspect vendor codes to classify accurately.

### Do Not Retry Every SQL Error

Normally, do not automatically retry these errors with the same input:

- CHECK, NOT NULL, FOREIGN KEY violations, or invalid data.
- Unique key violations caused by another entity already claiming the business key, unless business rules define it as convertible to a read/update.
- SQL syntax errors, missing columns/tables, data type mismatches.
- Permission or configuration errors.
- Business errors like out-of-stock, exceeded credit limits, or disallowed order state transitions.

These errors will not disappear when re-running the same transaction. Unconditional retries only amplify load and mask genuine bugs.

## 4. Rules of a Safe Retry Loop

A retry loop needs the following properties:

1. **Retry only classified errors:** deadlocks and serialization failures are common candidates; lock timeouts need a separate policy.
2. **Fresh transaction per attempt:** the previous transaction must be completely rolled back/terminated.
3. **Re-read and recompute:** never reuse snapshots, read values, or computed results that may be stale.
4. **Bound attempt count:** prevent infinite loops and starvation.
5. **Backoff:** wait briefly before the next attempt so competing transactions do not immediately collide again.
6. **Idempotency:** the same business request must not duplicate side effects when an earlier attempt may have produced external effects.
7. **Observability:** log attempt number, error type, wait duration, transaction boundary, and final outcome.

Pseudocode:

~~~text
for attempt = 1 .. MAX_ATTEMPTS:
    try:
        start new transaction
        read required data
        check invariants
        recompute changes
        write all changes in transaction
        commit
        return success

    catch error:
        rollback/end current transaction

        if error is not retryable:
            rethrow error to caller

        if attempt == MAX_ATTEMPTS:
            throw classified error

        sleep backoff with jitter

return final error
~~~

Never sleep or wait for backoff inside a transaction holding locks. The transaction must end before waiting.

## 5. Backoff, Jitter, and Retry Limits

If two transactions deadlock and both retry immediately, they may recreate the exact same contention sequence and fail again. Backoff staggers retry timing; randomized jitter reduces the chance that multiple workers wake up simultaneously.

A common formula:

~~~text
cap = min(max_delay, base_delay * 2^(attempt - 1))
delay = random(0, cap)       -- full jitter
~~~

Example starter configuration for an internal API:

| Parameter | Illustrative Value | Meaning |
|---|---:|---|
| maxAttempts | 3 or 4 | Total execution count, including initial attempt |
| baseDelay | 20 ms | Initial backoff baseline |
| maxDelay | 250 ms | Ceiling on delay between attempts |
| requestDeadline | 2 s | Overall request time limit |

These are illustrative values only. Tune according to target latency, lock durations, connection pool timeouts, and real contention levels. Background jobs can allow longer deadlines than synchronous APIs.

Do not increase retry counts to hide a design that deadlocks constantly. If the same pair of transactions deadlocks hundreds of times, inspect the deadlock graph, standardize lock ordering, shorten lock hold times, or tune queries/indexes.

## 6. Place Retries Outside Transaction Boundaries

A common mistake is placing the retry loop inside a method that already opened a transaction. When the first attempt fails, subsequent attempts end up reusing the same transaction or persistence context.

Architecturally sound pattern:

~~~text
Retry coordinator (does NOT open an enclosing transaction around the loop)
  attempt 1 -> call transactional worker -> transaction T1
  if retryable error: T1 has ended
  backoff
  attempt 2 -> call transactional worker -> transaction T2
  if success: return result
~~~

Each worker invocation must start a new transaction. In Spring, watch proxy boundaries: calling another `@Transactional` method through a Spring proxy creates a transaction per configured propagation; self-invocation inside the same object bypasses the proxy. Split the retry coordinator and transactional service into two beans to keep boundaries clear.

### 6.1. Spring/JPA Example

An illustrative structure:

~~~java
@Service
public class TransferRetryService {
    private final TransferTransactionService transactionService;

    public TransferRetryService(TransferTransactionService transactionService) {
        this.transactionService = transactionService;
    }

    public TransferResult transfer(TransferCommand command) {
        int maxAttempts = 3;

        for (int attempt = 1; ; attempt++) {
            try {
                return transactionService.execute(command);
            } catch (RuntimeException ex) {
                if (!isRetryableConcurrencyFailure(ex) || attempt >= maxAttempts) {
                    throw ex;
                }
                sleepWithBackoff(attempt);
            }
        }
    }
}

@Service
public class TransferTransactionService {
    @Transactional
    public TransferResult execute(TransferCommand command) {
        // Re-read balances, check limits, and apply all updates.
        // Each proxy invocation creates a separate transaction.
        return performTransfer(command);
    }
}
~~~

This is an illustrative structure, not copy-paste production code. `isRetryableConcurrencyFailure` must inspect the cause chain, SQLSTATE, or vendor code of your driver. Do not classify every `DataAccessException` or `RuntimeException` as retryable.

`sleepWithBackoff` must handle interruptions properly and never run inside a transaction. When using Spring Retry or Resilience4j, verify the retry interceptor wraps outside the transaction interceptor so every attempt enters a fresh transaction boundary. Advisor/interceptor ordering matters.

### 6.2. Rollback-Only and Swallowed Exceptions

If code catches an exception inside a `@Transactional` method, does not rethrow it, and continues, the transaction may already be marked rollback-only. Upon commit, the application can receive `UnexpectedRollbackException` or equivalent. Never swallow deadlock/serialization errors and re-run statements inside that same transaction.

Let the exception exit the transactional method, end the transaction, and let the retry coordinator decide whether to call again.

### 6.3. EF Core

With EF Core, each attempt should use a fresh transaction and typically a new `DbContext` or a context recreated after errors. The change tracker can hold stale entity state; reusing a context after a failed transaction makes retries unpredictable.

When using EF Core's retrying execution strategy, manual transaction creation must live inside the delegate so the execution strategy can replay the entire unit of work. Do not retry only `SaveChanges()` when preceding reads, calculations, and writes together enforce an invariant.

## 7. Testing Deadlock Retries with Two Sessions

To test retry mechanics, induce an intentional deadlock and verify the victim transaction is retried inside a fresh transaction.

Use two account rows:

| account_id | balance |
|---:|---:|
| 1 | 1000.00 |
| 2 | 1000.00 |

Both transactions update both rows, acquiring locks in opposite orders.

### Schedule to Induce Deadlock

**Session A — Step A1**

~~~sql
BEGIN;
UPDATE lab_account
SET balance = balance - 10
WHERE account_id = 1;
~~~

**Session B — Step B1**

~~~sql
BEGIN;
UPDATE lab_account
SET balance = balance - 20
WHERE account_id = 2;
~~~

**Session A — Step A2**

~~~sql
UPDATE lab_account
SET balance = balance + 10
WHERE account_id = 2;
~~~

A waits on the lock on row 2 held by B.

**Session B — Step B2**

~~~sql
UPDATE lab_account
SET balance = balance + 20
WHERE account_id = 1;
~~~

The DBMS detects the cycle and picks a victim. Record which session received the error, the error code, and the transaction state afterward.

### Results to Observe

- One transaction is selected as victim; do not assume A or B is always the victim.
- The victim transaction must not continue using its old snapshot/transaction.
- The surviving transaction proceeds or commits once the wait cycle breaks.
- The application retries the victim in a new transaction and re-reads data.
- Transaction A transfers 10 from account 1 to account 2; transaction B transfers 20 from account 2 to account 1. Once both finish, final balances must be `account 1 = 1010.00` and `account 2 = 990.00`; the initial sum of `2000.00` must remain unchanged.

### Do Not Rely on Two Static Scripts to Simulate Application Retries

Two manual sessions prove a deadlock can occur. To prove the application retries properly, use a test harness or integration test driving the transaction service, catching the victim error, and re-invoking the service. A raw SQL script alone cannot verify your application's retry interceptor, connection pool, and persistence context work properly.

## 8. Testing Retries After Serialization Failure

A serialization failure requires a schedule whose read/write dependencies cannot be serialized. Example invariant: department 10 must always have at least one doctor on call.

Initial state:

| doctor_id | on_call |
|---:|---|
| 1 | TRUE |
| 2 | TRUE |
| 3 | FALSE |

Two transactions under PostgreSQL SERIALIZABLE:

**A1 — Session A**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*)
FROM lab_doctor_duty
WHERE department_id = 10 AND on_call = TRUE;
~~~

A reads 2.

**B1 — Session B**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*)
FROM lab_doctor_duty
WHERE department_id = 10 AND on_call = TRUE;
~~~

B also reads 2.

**A2 and B2 — Update Two Distinct Rows**

~~~sql
-- Session A
UPDATE lab_doctor_duty
SET on_call = FALSE
WHERE doctor_id = 1;

-- Session B
UPDATE lab_doctor_duty
SET on_call = FALSE
WHERE doctor_id = 2;
~~~

When both attempt to commit, PostgreSQL SSI allows one transaction to commit and aborts the other with SQLSTATE 40001. Which transaction becomes the victim depends on the runtime schedule.

### Expected Results

- A state with 0 doctors on call must never commit.
- One transaction commits; the other receives a serialization failure.
- Retrying the failed transaction must re-read the on-call count under a fresh snapshot.
- After the first transaction took one doctor off call, the retried transaction sees only one remaining on-call doctor and must reject taking the last doctor off call.
- Final state has at least one doctor with `on_call = TRUE`.

When writing an integration test, use a barrier/latch to synchronize both transactions after SELECT and before UPDATE/COMMIT. Do not rely on `sleep(100)` since timing depends on machine, load, and scheduler.

## 9. Designing Reproducible Integration Tests

A reliable retry test must control when two transactions interleave. Common ingredients:

- A real database or DBMS container matching the target engine/version.
- Two independent connections; never share one connection across two transactions.
- Deterministic fixtures reset before each test.
- Barriers/latches so A and B both finish reading before writing.
- Hooks or test doubles to observe attempt counts and exception classes.
- Assertions on final database state, not just method return values.
- Deadlines so tests never hang indefinitely if a session blocks.

Logical test pattern:

~~~text
Arrange:
  reset database to S0
  create barrier for A and B
  configure retry maxAttempts = 3

Act:
  run transactions A and B on two connections
  let both read the same state
  control write order to induce deadlock or serialization conflict
  let retry coordinator re-run the aborted transaction

Assert:
  at least one attempt received a retryable error
  attempt count <= maxAttempts
  subsequent attempt used a new transaction
  business invariant still holds
  business result applied exact expected number of times
  no dangling transactions or locks remain
~~~

### Do Not Assert Only That a Retry Happened

A test can show attempt count rose from 1 to 2 and still write corrupt data if the retry reused an old snapshot or ran an external side effect twice. Verify all of:

1. Initial error had the right classification.
2. Old transaction rolled back/terminated.
3. New transaction read fresh data.
4. Business rules were re-evaluated.
5. Final state satisfies invariants.
6. External side effects were deduplicated or not repeated.

## 10. Use Barriers Instead of Sleep to Control Interleaving

A test using `Thread.sleep(100)` is unreliable. 100 ms might suffice on a laptop but fail under CI or production-like load. Nor does it guarantee the other transaction reached the intended step.

Use `CountDownLatch`, `CyclicBarrier`, `Phaser`, or equivalent synchronization primitives to create rendezvous points:

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrites = new CountDownLatch(1);

// Inside each transaction:
readRequiredRows();
bothRead.countDown();
bothRead.await(timeout);
allowWrites.await(timeout);
performWrites();
~~~

This snippet illustrates the sync point. A deadlock requires a specific locking order, so the test may need an additional barrier between locking the first resource and requesting the second. Every wait in tests must have a timeout so tests fail clearly instead of hanging.

On PostgreSQL, you can pair two sessions with `pg_stat_activity`/`pg_locks` or inspect SQLSTATE exceptions. On SQL Server, collect Extended Events `xml_deadlock_report`. On MySQL, inspect `SHOW ENGINE INNODB STATUS` or Performance Schema. Enable just enough observation to prove the schedule occurred; avoid cluttering every test with production diagnostic queries.

## 11. Testing Repeated Failures Until Exhaustion

Do not test only the case where the second attempt succeeds. Test what happens when every attempt hits a retryable error.

Scenario:

1. Configure `maxAttempts = 3`.
2. Stub the transaction service to always throw a classified deadlock/serialization error.
3. Invoke the retry coordinator.
4. Verify exactly three attempts were executed.
5. Verify the final error is propagated.
6. Verify no transaction remains open and no external side effect was duplicated.

Assertions to include:

| Condition | Expected Outcome |
|---|---|
| First attempt fails retryably | Eligible for retry |
| Second attempt fails retryably | Eligible for retry if within limit |
| Final attempt fails retryably | Stop and return/throw error |
| Non-retryable error | Only one attempt, propagate immediately |
| Total elapsed time exceeds request deadline | Stop retrying per overall deadline |
| Thread interrupted during backoff | Restore interrupt flag or propagate interruption per framework convention |

Does the attempt limit include the initial attempt or only retries? Define it explicitly. In this lesson, `maxAttempts = 3` means at most three total executions—i.e., at most two retries.

## 12. Testing Idempotency and Side Effects

Retrying database transactions does not automatically protect external emails, payments, messages, or HTTP calls. Test failure windows around commit.

### Case A: Transaction Rolls Back Before Side Effects

If all changes are strictly inside the database, rolling back and running a new transaction is safe as long as read/recompute logic is sound.

### Case B: Side Effect Happened, ACK/Response Lost

For example, a payment provider already charged the card but the client timed out. Retrying with a new idempotency key would charge twice. The same business intent must reuse a stable key, such as `charge:order-123`.

### Case C: Database Write and Message Publish

Never execute database COMMIT followed by message publish as two uncoordinated steps without recovery. Use a transactional outbox to write domain changes and events in the same transaction; since the publisher can send duplicates, consumers must use inbox/unique event IDs.

### Idempotency Test Scenario

1. Send the same command twice with the same idempotency key.
2. Simulate the first attempt committing its effect while the response is lost.
3. Resend the command.
4. Verify the provider/consumer returns the saved outcome without applying a new effect.
5. Verify exactly one business record or payment effect exists for that key.

Never generate a new UUID on every retry if that UUID acts as the idempotency key. Attempt tokens may change; the business key representing the same intent must stay constant.

## 13. Transactional Outbox When Retries Emit Events

If a transaction writes data and emits events, write to the outbox within the same transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id;

INSERT INTO outbox_event (event_id, aggregate_id, event_type, payload)
VALUES (:stable_event_id, :order_id, 'OrderConfirmed', :payload);

COMMIT;
~~~

If the transaction hits a deadlock or serialization failure before commit, neither the UPDATE nor the outbox INSERT commits. On retry, the application runs both again in the new transaction. `event_id` should be deterministically derived or guarded by a unique constraint to avoid emitting multiple business events for a single state transition.

A publisher reads the outbox and emits events after commit. If the publisher sends successfully and crashes before marking sent, the event may be resent. Consumers require idempotency. This decouples database transaction retries from message delivery retries.

## 14. Lock Timeouts: Should You Retry Them?

A lock timeout does not prove a deadlock. It may simply mean a long-running blocker exists. Retrying immediately may queue the request behind the exact same blocker and waste connections.

Before retrying lock timeouts, evaluate:

- Is the blocker still actively working or `idle in transaction`?
- Is lock hold duration abnormal?
- Does the request deadline allow another attempt?
- Can lock scope or hold duration be reduced?
- Is the system overloaded such that retries will amplify congestion?

If policy permits retries, use a small retry cap, backoff, and separate metrics for lock timeouts. Distinguish lock timeout error codes from deadlock victims in your classifier. Never bump timeouts upward merely to mask a hung transaction.

## 15. DBMS-Specific Transaction Differences to Watch

### PostgreSQL

- SQLSTATE `40P01` is deadlock detected; `40001` is serialization failure.
- After a statement error in a transaction, the transaction enters an aborted state. Subsequent statements fail until `ROLLBACK` or rolling back to a savepoint.
- Under SERIALIZABLE, the application must be ready to retry the whole transaction on `40001`.
- REPEATABLE READ uses snapshot isolation; do not assume it prevents write skew.
- In tests, use a fresh connection or roll back the old transaction before retrying.

### SQL Server

- Error `1205` indicates the transaction was chosen as deadlock victim.
- SQL Server rolls back the victim transaction to break the deadlock; the application must open a new transaction for the next attempt.
- Use Extended Events to capture deadlock graphs rather than logging only exception strings.
- `XACT_STATE()` determines whether a transaction remains active in error-handling branches; never attempt to commit an invalid transaction.
- When using framework retry execution strategies, ensure the full transactional unit executes inside the delegate.

### MySQL/InnoDB

- Error `1213` indicates deadlock; InnoDB normally rolls back the entire victim transaction.
- Error `1205` is lock wait timeout, not deadlock. By default only the statement rolls back; `innodb_rollback_on_timeout` can force full transaction rollback.
- After a deadlock, start a new transaction and re-read data.
- Inspect isolation level, indexes, and next-key/gap locks during investigation.

### Oracle

- `ORA-00060` indicates deadlock detected. Oracle typically rolls back only the deadlocking statement—never assume the whole transaction rolled back.
- The application must explicitly roll back the current transaction before retrying the entire business unit so earlier changes do not linger in a partial transaction.
- Never retry only the deadlocking statement if earlier steps and business decisions must be recomputed.

### SQLite

- `SQLITE_BUSY` and `SQLITE_LOCKED` reflect lock contention; `SQLITE_BUSY_SNAPSHOT` can occur when an older snapshot read attempts to upgrade to a writer.
- If write decisions depended on an old snapshot, rolling back and starting a fresh transaction is usually safest.
- `busy_timeout` only tunes wait duration; it does not replace retry logic or invariant enforcement.

## 16. Testing Consistent Lock Ordering After Adding Retries

Retries help transactions recover, yet they are not a root fix for recurring deadlocks. If two code paths consistently acquire locks in opposite orders, the system will keep generating victims and retries.

A standard improvement is canonicalizing resource lock order. For example, all transfers lock accounts in ascending `account_id` order:

~~~text
accounts = sort([sourceAccountId, destinationAccountId])
lock/update accounts in ascending order
apply debit and credit according to business direction
~~~

After applying the fix, re-test with two transactions having reversed source/destination accounts. The expected result is that cycles caused by account ordering disappear, though brief lock waits can still occur. Do not assert the system can never deadlock if other tables, indexes, or flows also participate.

Retries remain necessary for rare residual contention, yet deadlock rates and average attempt counts should drop once root causes are eliminated.

## 17. Minimum Test Matrix

An integration test suite should include these cases:

| Test Case | How to Induce | Expected Outcome |
|---|---|---|
| Deadlock followed by successful retry | Two sessions lock two rows in opposite orders; victim retried | New transaction completes; invariants hold |
| Serialization failure followed by successful retry | Induce write skew under SERIALIZABLE | One attempt aborts; retry reads fresh state and re-decides |
| Retry exhaustion | Every attempt throws retryable error | Stops at `maxAttempts`, returns final error |
| Non-retryable error | Trigger constraint violation or validation error | Only one attempt, no backoff |
| Lock timeout | Hold blocker longer than timeout | Classified separately, retried per policy or returns timeout |
| Retry does not repeat side effects | Simulate lost response after external effect | Same idempotency key returns same result, no duplication |
| New transaction per attempt | Log transaction ID or connection context | Later attempts never reuse aborted transaction |
| Data re-read | Mutate data between attempt 1 and 2 | Attempt 2 computes from fresh state |
| Canonicalized lock order | Two threads update same row set in identical order | Ordering deadlock disappears; lock waits may still happen |
| Deadline exceeded | Backoff/DB calls exhaust deadline | Retries stop cleanly with controlled error |

## 18. Observing Retries in Production

Logs and metrics should show whether retries help the system recover or merely mask heavy contention.

Useful log fields:

- `request_id` or `job_id` to correlate attempts.
- `transaction_attempt` and `max_attempts`.
- Classified error category: deadlock, serialization failure, lock timeout.
- SQLSTATE/vendor error code and DBMS name.
- Transaction duration before failure and backoff duration.
- Final outcome: success, exhausted, non-retryable.
- Transaction ID/session ID if provided by the DBMS and permitted by logging policy.

Metrics to track:

- Ratio of retried transactions to total transactions.
- Success rate on attempt 2/3.
- Average retry count and p95 attempt count.
- Deadlock rate, serialization failure rate, and lock timeout rate separately.
- Lock wait time and transaction duration.
- Requests hitting deadline exhaustion or retry exhaustion.
- Duplicate suppression counts from idempotency/inbox tables.

Avoid logging sensitive payloads or raw SQL parameters. Use correlation IDs and statement templates to link events without leaking data.

## 19. Common Mistakes When Testing Retries

| Mistake | Why It Is Unsafe | How to Fix |
|---|---|---|
| Retrying only the last SQL statement instead of the full transaction | Reuses data and decisions from a stale snapshot | Re-read, recompute, and re-run the entire unit of work |
| Retrying inside an already-failed transaction | Transaction may already be aborted/rollback-only | Place the retry coordinator outside the transactional method |
| Reusing an old persistence context | Entity state and versions may be stale | Create a fresh context or clear/reload at boundaries |
| Retrying every exception | Repeats data, permission, or business errors | Classify by SQLSTATE/vendor code and cause chain |
| Unbounded retry counts | Can trigger retry storms or starvation | Enforce max attempts, deadline, and backoff |
| Using fixed sleeps in tests | Non-reproducible timing | Use barriers/latches and explicit timeouts |
| Asserting only that the method returned success | Final data may be wrong or side effects duplicated | Assert invariants, row counts, attempt counts, and idempotency |
| Triggering side effects before commit and then retrying | May send emails or charge cards multiple times | Outbox, idempotency, or compensation |
| Confusing lock timeouts with deadlocks | Applies wrong policy and hides long blockers | Classify error codes separately, inspect wait graphs |
| Increasing retries to mask frequent deadlocks | Amplifies load without removing the cycle | Fix lock order, transaction duration, and query plans |

## 20. Process for Executing a Retry Test

1. **Prepare fixtures:** reset data, record initial state, and verify no stale transactions remain.
2. **Record DBMS context:** version, engine, isolation level, autocommit, and relevant settings.
3. **Create interleaving:** use two independent connections and barriers to induce deadlock or serialization conflict.
4. **Collect evidence:** capture error codes, victim, transaction/session, statements, and resources.
5. **Verify cleanup:** confirm old transaction rolled back/ended; never keep connections in an error state.
6. **Observe retry:** confirm the new attempt opens a fresh transaction and re-reads data.
7. **Check outcomes:** assert invariants and final state, not just absence of exceptions.
8. **Check side effects:** use idempotency keys/inbox/outbox to prove zero duplicate effects.
9. **Test exhaustion bounds:** induce repeated errors until attempts exhaust and verify deadline compliance.
10. **Evaluate root cause:** if failure rates are high, fix resource access ordering, shorten lock duration, or review queries.

## 21. Test Result Record Sheet

~~~text
Test ID:
DBMS / version / engine:
Isolation level:
Autocommit:
Fixture version:

Business operation:
Invariant before:
Invariant after:

Attempt 1:
  transaction/session:
  SQLSTATE/vendor code:
  deadlock victim or serialization error:
  transaction rolled back/ended:

Attempt 2:
  new transaction/context:
  data re-read:
  result:

Retry policy:
  maxAttempts:
  backoff/jitter:
  total deadline:

Final database state:
Side effects / idempotency result:
Observed lock/deadlock metrics:
Conclusion:
~~~

## 22. Conclusion Principles

A retry test succeeds only when it proves far more than "the second call did not throw". You must verify the old transaction ended, the new attempt used a fresh transaction and snapshot, all business decisions were recomputed, invariants still hold, and external side effects did not duplicate. Deadlocks and serialization failures are typically recoverable contention errors, yet you should retry only when error codes are classified and the business unit is safe to re-execute.

Keep retries outside transaction boundaries, use bounded backoff, and monitor attempt counts. If deadlocks recur frequently, fix resource access order, shorten lock hold times, or tune queries. Retries are a recovery mechanism for residual contention; they do not replace sound transaction design and invariant enforcement.
