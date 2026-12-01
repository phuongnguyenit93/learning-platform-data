# Designing Money Transfers with Lock Ordering and Safe Retries

A money transfer operation must update at least two accounts: debiting the source account and crediting the destination account. Both changes must succeed together or fail together. When multiple transfers run concurrently, they can lock the same accounts in opposite orders and trigger deadlocks. When the database aborts a transaction, the application also needs to know when it can safely re-run the entire operation without debiting or crediting twice.

A reliable design combines four mechanisms:

1. **Business invariants:** non-negative balances, valid amounts, eligible accounts, and conservation of total changes.
2. **Consistent lock ordering:** every transaction locks accounts in the same deterministic order, such as ascending `account_id`.
3. **Atomicity and ledgering:** debit, credit, transfer record, and two ledger entries commit in the same transaction.
4. **Idempotency and retry:** each request carries a stable unique key; on deadlock or ambiguous COMMIT outcomes, the application can re-execute safely.

This lesson builds a money transfer flow from scratch, explains deadlocks between opposing transfer directions, and then presents error handling and result verification.

## 1. Define Business Rules Before Writing SQL

Suppose the system has accounts A and B. A user requests transferring an amount from A to B.

A valid operation must satisfy these conditions:

- Source and destination accounts exist.
- The two accounts are distinct.
- Both accounts are in a status that permits transactions.
- Amount is greater than 0.
- Both accounts use the same currency, unless the system has a dedicated currency-conversion workflow.
- The source account has sufficient available balance.
- Source balance after debit is non-negative.
- Destination balance after credit does not exceed storage limits or business limits.
- One request creates at most one transfer.
- Debit and credit entries either both appear or both do not appear.

For a same-currency transfer, the fundamental invariants are:

\[
Balance_{source}^{after}
=
Balance_{source}^{before} - Amount
\]

\[
Balance_{destination}^{after}
=
Balance_{destination}^{before} + Amount
\]

And the total balance of the two accounts remains constant:

\[
Balance_{source}^{after}
+
Balance_{destination}^{after}
=
Balance_{source}^{before}
+
Balance_{destination}^{before}
\]

This is the invariant for the two accounts alone in a zero-fee transaction. If there is a fee, the fee account or fee ledger must be included in the same conservation model.

Do not use floating-point types such as FLOAT or REAL to store money. Use DECIMAL/NUMERIC with precision and scale suited to the currency unit. Do not compare monetary amounts using floating-point arithmetic.

### 1.1. Distinguishing Stored Balance and Ledger

You can store balance directly on the Account table for fast reads while maintaining an immutable ledger to record every change.

- `Account.balance` is the current balance maintained within transactions.
- Ledger records two entries per transfer: one negative debit and one positive credit.
- Transfer records the request, sender, receiver, amount, and outcome.
- Idempotency key links retries of the same business intent.

Balance and ledger must be updated in the same transaction. If balance changes without recording the ledger, the system loses auditability. If the ledger is written without updating balance, the displayed balance no longer matches the ledger.

For critical financial systems, the ledger is often the immutable source of truth; balance can be a synchronously maintained projection or cache. Whichever model you choose, recording the debit and credit must be atomic.

## 2. Illustrative Data Model

The examples below use PostgreSQL as the primary syntax. They can be adapted to SQL Server, MySQL InnoDB, or Oracle with corresponding syntax.

### 2.1. Account Table

~~~sql
CREATE TABLE account
(
    account_id bigint PRIMARY KEY,
    currency char(3) NOT NULL,
    status varchar(20) NOT NULL,
    balance numeric(19, 4) NOT NULL,
    CONSTRAINT ck_account_balance_nonnegative
        CHECK (balance >= 0),
    CONSTRAINT ck_account_status
        CHECK (status IN ('ACTIVE', 'FROZEN', 'CLOSED'))
);
~~~

A primary key on `account_id` enables fast lookup and locking of a single account. This index is also important for bounding lock scope when many transactions are active concurrently.

### 2.2. Transfer Table

~~~sql
CREATE TABLE transfer
(
    transfer_id uuid PRIMARY KEY,
    idempotency_key varchar(100) NOT NULL UNIQUE,
    request_fingerprint varchar(128) NOT NULL,
    source_account_id bigint NOT NULL,
    destination_account_id bigint NOT NULL,
    currency char(3) NOT NULL,
    amount numeric(19, 4) NOT NULL,
    status varchar(20) NOT NULL,
    rejection_code varchar(40),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    CONSTRAINT ck_transfer_amount
        CHECK (amount > 0),
    CONSTRAINT ck_transfer_accounts
        CHECK (source_account_id <> destination_account_id),
    CONSTRAINT ck_transfer_status
        CHECK (status IN ('PENDING', 'COMPLETED', 'REJECTED'))
);
~~~

`idempotency_key` has a UNIQUE constraint. If the same request is sent again, the database allows only one transfer with that key.

`request_fingerprint` represents the normalized request payload, such as source account, destination account, currency, and amount. When a key already exists but the new payload differs from the original payload, the application must return an idempotency conflict error rather than mistakenly returning the result of a different transaction.

In this example, the Transfer table does not place a direct foreign key to Account so that it can also record REJECTED outcomes for non-existent or invalid accounts. The Ledger table below still references valid accounts. If the system only stores successful transfers, a different schema can be chosen.

### 2.3. Ledger Table

~~~sql
CREATE TABLE ledger_entry
(
    ledger_entry_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transfer_id uuid NOT NULL REFERENCES transfer(transfer_id),
    account_id bigint NOT NULL REFERENCES account(account_id),
    currency char(3) NOT NULL,
    entry_type varchar(10) NOT NULL,
    amount numeric(19, 4) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT ck_ledger_entry_type
        CHECK (entry_type IN ('DEBIT', 'CREDIT')),
    CONSTRAINT uq_ledger_transfer_side
        UNIQUE (transfer_id, entry_type)
);
~~~

A successful transfer has exactly two entries:

| Entry | Account | Amount |
|---|---|---:|
| DEBIT | Source account | -Amount |
| CREDIT | Destination account | +Amount |

The UNIQUE constraint on `(transfer_id, entry_type)` prevents creating two DEBIT entries or two CREDIT entries for the same transfer. The application still needs to write both entries in the same transaction.

You can add constraints or verification procedures to ensure the ledger sum per transfer equals 0 for same-currency transfers. A standard single-row CHECK cannot verify sums across multiple rows; multi-row invariants must be protected within the transaction and can be verified via reconciliation.

## 3. Why Can Opposing Transfers Deadlock?

A deadlock can occur when two transactions lock the same resources in opposite orders.

Suppose accounts have IDs 10 and 20. Two concurrent requests arrive:

- T1 transfers from 10 to 20.
- T2 transfers from 20 to 10.

If each transaction locks the source account first and then the destination account, the schedule can look like:

~~~text
Transaction T1                  Transaction T2
--------------                  --------------
Lock account 10
                                Lock account 20
Request lock on account 20
                                Request lock on account 10
Wait for T2                     Wait for T1

T1 holds 10, waits for 20.
T2 holds 20, waits for 10.
Both transactions form a wait cycle.
Database detects deadlock and aborts a victim.
~~~

This is not a random database glitch. Each transaction is holding a lock that the other needs. Without a shared lock-ordering rule, the system can repeatedly hit deadlocks whenever opposing transfers occur concurrently.

### 3.1. Global Lock Ordering

Choose a fixed ordering, such as locking the smaller `account_id` first and then the larger `account_id`.

For accounts 10 and 20:

- Transfer 10 → 20: lock 10 then 20.
- Transfer 20 → 10: still lock 10 then 20.

Both transactions request locks in the same order. One transaction may wait for the other on account 10, but neither can hold account 20 while waiting for account 10. Thus, opposite-order wait cycles on these two rows are eliminated.

~~~text
Standard lock order: ascending account_id

T1: 10 -> 20       T2: 20 -> 10
     |                  |
     v                  v
   lock 10            lock 10
     |                  |
   lock 20            wait 10
     |                  |
   commit             T1 finishes
                        |
                      lock 10
                        |
                      lock 20
                        |
                      commit
~~~

Lock ordering must be applied across every write path touching accounts: transfers, fee collection, refunds, balance adjustments, account freezes, and batch settlements. If any other flow still locks source before destination, deadlocks can still appear.

### 3.2. Extending the Rule to Multiple Resources

If a transaction locks multiple types of resources, define a global order, for example:

1. Idempotency/Transfer request key.
2. Accounts in ascending `account_id` order.
3. Secondary records in ascending primary key order.
4. Ledger entries and Outbox events.
5. Other resources in an agreed order.

The exact order depends on the schema and business flow. What matters is that every code path follows the same rule. Triggers, foreign keys, unique indexes, and stored procedures can also acquire locks; account for them when investigating deadlocks.

## 4. Locking Accounts in a Deterministic Order

Do not write logic that "locks source first, destination second". Compute the two IDs in ascending order, lock them sequentially, and then map the read rows back to source/destination roles.

### 4.1. PostgreSQL: Two Sequential Locking Reads

Inside one transaction:

~~~sql
BEGIN;

-- :first_account_id is LEAST(source_id, destination_id)
-- :second_account_id is GREATEST(source_id, destination_id)

SELECT account_id, currency, status, balance
FROM account
WHERE account_id = :first_account_id
FOR UPDATE;

SELECT account_id, currency, status, balance
FROM account
WHERE account_id = :second_account_id
FOR UPDATE;

-- Application maps the two rows back to source and destination,
-- checks business rules, and performs debit/credit.

COMMIT;
~~~

Both SELECT statements run on the same connection and transaction. The first locks the smaller account ID. The second runs only after the first lock has been acquired.

You could use a single `SELECT ... ORDER BY account_id FOR UPDATE` to lock a set of rows, but two sequential locking reads make the ordering rule explicit at the application layer. Use primary keys so each query locates exactly one row, and never mutate `account_id` over an account's lifetime.

### 4.2. SQL Server: UPDLOCK and HOLDLOCK

With SQL Server, you can use two point-lookup queries in ascending order:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Currency, Status, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = @firstAccountId;

SELECT AccountId, Currency, Status, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = @secondAccountId;

-- Validate and update both accounts.

COMMIT TRANSACTION;
~~~

UPDLOCK requests an update lock on read; HOLDLOCK applies SERIALIZABLE semantics to that table reference in the statement. With primary-key lookups, the goal is to lock the target account rows and hold the locks until the end of the transaction.

Verify actual execution plans, indexes, and lock behavior. Hints do not replace a consistent locking rule across all write paths. If a transaction accesses additional tables, resource ordering must still be consistent system-wide.

### 4.3. MySQL InnoDB and Oracle

InnoDB:

~~~sql
START TRANSACTION;

SELECT account_id, currency, status, balance
FROM account
WHERE account_id = ?
FOR UPDATE;

-- Execute query for the remaining account_id in ascending order.
-- After locking both rows, validate and update.

COMMIT;
~~~

Oracle also supports `SELECT ... FOR UPDATE`. For both DBMSs, the application must send the query for the smaller ID first and the larger ID second within the same transaction/connection.

Do not rely on source/destination parameter order to choose lock order. Sort the IDs before querying.

## 5. Money Transfer Workflow in a Single Transaction

A transfer flow should have clear boundaries:

~~~text
Receive request and idempotency key
             |
             v
Check if request was already processed
             |
             v
BEGIN new transaction
             |
             v
Register key or retrieve existing result
             |
             v
Lock both accounts in ascending ID order
             |
             v
Check status, currency, balance
             |
       +-----+------+
       |            |
    Invalid       Valid
       |            |
       v            v
Mark REJECTED    Debit source
       |         Credit destination
       |         Insert two ledger entries
       |         Insert outbox event
       |         Mark COMPLETED
       +-----+------+
             |
             v
           COMMIT
             |
             v
        Return result
~~~

Related changes must commit together. If the debit ran but the credit or ledger insert fails, ROLLBACK undoes all changes made in the transaction.

Never call email services, webhooks, payment providers, or message brokers while holding locks on both accounts. Network calls with unbounded duration prolong transactions and increase contention.

## 6. Idempotency: One Request Executes at Most One Transfer

A request may be resent because the user clicked twice, a gateway retried, or the client lost connection after the database already committed. If each retry creates a new transfer, the account could be debited multiple times.

Use a stable idempotency key for each transfer intent. That key is generated at the client or service boundary and remains unchanged across all retries of the same request.

### 6.1. Record the Key Before Locking Accounts

In PostgreSQL, you can attempt to insert the transfer request first:

~~~sql
INSERT INTO transfer
(
    transfer_id,
    idempotency_key,
    request_fingerprint,
    source_account_id,
    destination_account_id,
    currency,
    amount,
    status
)
VALUES
(
    :transfer_id,
    :idempotency_key,
    :request_fingerprint,
    :source_account_id,
    :destination_account_id,
    :currency,
    :amount,
    'PENDING'
)
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING transfer_id;
~~~

There are two outcomes:

- One row returned: this transaction just registered the key and owns processing the request.
- No rows returned: the key has already been used. Read the existing transfer by key, compare the fingerprint/payload, and return the stored result.

If two requests with the same key run concurrently, the unique index coordinates them. One request may wait for the other to commit or roll back. If the first commits, the second reads the existing outcome. If the first rolls back, the second can register the key and execute the transfer.

Every code path must use the same order: register or check the idempotency key first, then lock accounts. If another flow locks accounts first and checks the key afterward, a deadlock can occur between the unique-key wait and account locks.

### 6.2. Same Key with Different Payload Must Be Rejected

For example, key X was used to transfer 100 from A to B. A new request arrives with key X attempting to transfer 500 from C to D. You must not return the old result as if the new request succeeded.

Compare key fields:

- source account.
- destination account.
- currency.
- amount.
- transaction type or tenant if applicable.

If they differ, return an idempotency conflict error. Do not execute a new transaction under the same key.

### 6.3. Store REJECTED Result or Roll Back?

There are two policies:

**Persist rejection results.** If the source has insufficient funds, update the transfer to REJECTED, record `rejection_code`, and commit the transaction without changing balances. Resending the same key returns the original rejection result. If the user wants to try again after depositing funds, they must generate a new idempotency key because it is a new intent.

**Persist only successful transfers.** If funds are insufficient, roll back the entire transfer request. A later request with the same key may be re-evaluated. This approach has different semantics and must be explicitly defined.

The examples in this lesson choose the first policy: the key represents a single business attempt and REJECTED outcomes are persisted. Technical errors that cause a transaction rollback do not persist a final outcome; the same key can be retried.

## 7. PostgreSQL SQL Workflow Example

This is an illustrative template for the service layer or a stored procedure. The application must keep the same connection and transaction from registering the idempotency key through COMMIT. Placeholders are replaced with bound parameters; never concatenate SQL strings from user input.

### 7.1. Start Transaction and Register Request

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

INSERT INTO transfer
(
    transfer_id,
    idempotency_key,
    request_fingerprint,
    source_account_id,
    destination_account_id,
    currency,
    amount,
    status
)
VALUES
(
    :transfer_id,
    :idempotency_key,
    :request_fingerprint,
    :source_account_id,
    :destination_account_id,
    :currency,
    :amount,
    'PENDING'
)
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING transfer_id;
~~~

If insertion failed because the key already exists, read the existing transfer:

~~~sql
SELECT
    transfer_id,
    request_fingerprint,
    status,
    rejection_code,
    source_account_id,
    destination_account_id,
    currency,
    amount
FROM transfer
WHERE idempotency_key = :idempotency_key;
~~~

Compare the fingerprint and return the stored result if it matches. If it differs, roll back the transaction and return a key conflict error. Do not proceed to lock accounts for duplicate requests.

Under READ COMMITTED, the subsequent SELECT gets a fresh snapshot and can see the committed transfer from the competing request after `INSERT ... ON CONFLICT` finishes waiting. Under SERIALIZABLE, you may need to handle serialization failures and retry the entire transaction.

### 7.2. Lock Both Accounts in Ascending ID Order

The application computes:

~~~text
first_id  = min(source_account_id, destination_account_id)
second_id = max(source_account_id, destination_account_id)
~~~

Then executes sequentially:

~~~sql
SELECT account_id, currency, status, balance
FROM account
WHERE account_id = :first_id
FOR UPDATE;

SELECT account_id, currency, status, balance
FROM account
WHERE account_id = :second_id
FOR UPDATE;
~~~

The application retains both rows, maps them back to source and destination by original ID, and checks:

- Both rows exist.
- Both have status ACTIVE.
- Currencies of both accounts and the request match.
- Amount is greater than 0.
- Source balance is sufficient.
- Destination balance does not exceed limits.

If any business condition fails, update the transfer to REJECTED with the corresponding `rejection_code` and COMMIT. Do not modify accounts or ledger.

### 7.3. Conditional Debit and Credit

Even after all validations pass, keep protective conditions in the UPDATE statements rather than relying solely on application logic:

~~~sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_account_id
  AND status = 'ACTIVE'
  AND currency = :currency
  AND balance >= :amount
RETURNING account_id;
~~~

Exactly one row must be returned. If no row is returned, treat the business condition as invalid or changed; do not proceed to credit.

Credit the destination account:

~~~sql
UPDATE account
SET balance = balance + :amount
WHERE account_id = :destination_account_id
  AND status = 'ACTIVE'
  AND currency = :currency
RETURNING account_id;
~~~

Exactly one row must be returned. If credit fails after debit, roll back the entire transaction so the debit is also undone.

If the destination account has a maximum balance limit, add the corresponding condition to the UPDATE and handle zero rows updated.

### 7.4. Insert Two Ledger Entries and Complete Transfer

~~~sql
INSERT INTO ledger_entry
    (transfer_id, account_id, currency, entry_type, amount)
VALUES
    (:transfer_id, :source_account_id, :currency, 'DEBIT', -:amount),
    (:transfer_id, :destination_account_id, :currency, 'CREDIT', :amount);

UPDATE transfer
SET status = 'COMPLETED',
    completed_at = clock_timestamp()
WHERE transfer_id = :transfer_id
  AND status = 'PENDING';
~~~

Verify the transfer UPDATE modified exactly one row. Then you can insert an event into the Outbox in the same transaction:

~~~sql
INSERT INTO outbox_event
    (event_id, aggregate_id, event_type, payload, created_at)
VALUES
    (:event_id, :transfer_id, 'TransferCompleted', :payload,
     clock_timestamp());
~~~

Finally:

~~~sql
COMMIT;
~~~

When COMMIT succeeds, balances, both ledger entries, transfer status, and the outbox event all become durable together. If any write fails before commit, ROLLBACK cancels all changes in the transaction.

## 8. Why Must You Retry the Entire Transaction?

A deadlock victim or serialization failure can roll back the current transaction. Any balance values the application previously read are no longer reliable inputs for a new attempt.

Example:

1. T1 reads source balance = 500.
2. T1 prepares to transfer 300.
3. T1 hits a deadlock and is aborted.
4. Another transaction transfers money out of source and commits.
5. The application merely re-runs the UPDATE assuming the old balance.
6. The check for sufficient funds could be wrong.

A proper retry must start a new transaction, re-read both accounts, re-check status and balances, recompute results, and then write.

~~~text
Attempt 1
  BEGIN
  Register/check idempotency
  Lock accounts in order
  Read balances
  Validate
  Debit + credit + ledger
  DEADLOCK -> ROLLBACK

Backoff

Attempt 2
  BEGIN new transaction
  Resolve same idempotency key
  Lock accounts in same order
  Read balances again
  Validate again
  Debit + credit + ledger
  COMMIT
~~~

Do not reuse Account objects or balances loaded outside the retry loop. Each attempt needs a fresh transaction and freshly read data.

## 9. Error Classification: Which Errors to Retry vs. Return as Business Outcomes?

Do not retry every exception. Some errors are stable business outcomes; some are transient conflicts; some leave the commit outcome uncertain.

| Error type | Examples | Handling strategy |
|---|---|---|
| Deadlock victim | SQL Server 1205, PostgreSQL 40P01, InnoDB 1213, Oracle ORA-00060 | Roll back transaction and retry the whole unit with a limit |
| Serialization failure | PostgreSQL 40001, Oracle ORA-08177 | Roll back and re-run the entire transaction on a fresh snapshot |
| Snapshot update conflict | SQL Server 3960 | Roll back transaction and re-evaluate the entire workflow |
| Lock wait timeout | SQL Server 1222, MySQL 1205 | Check rollback scope and transaction state; retry whole unit if transaction is cleanly restarted |
| Insufficient balance | Business rule | Mark REJECTED or return error; do not auto-retry with the same data |
| Frozen account | Business rule | Reject; retry only upon a new business request |
| Invalid currency or amount | Validation | Return error; fix request before resending |
| Duplicate idempotency key, identical payload | Already processed request | Return stored result, do not create a new transfer |
| Duplicate idempotency key, different payload | Client reused key improperly | Return conflict; do not retry under that key |
| Disconnection during COMMIT | Ambiguous commit outcome | Look up by the same idempotency key before deciding |
| Constraint error from bug or bad data | Unique/FK/CHECK outside expected idempotency case | Investigate; do not blindly retry |

Exact error codes and rollback scopes depend on the DBMS, version, and configuration. For instance, MySQL InnoDB typically rolls back the entire transaction when choosing a deadlock victim, whereas a lock wait timeout by default usually rolls back only the timed-out statement unless configured otherwise. SQL Server lock timeouts do not automatically roll back every transaction. The application must properly terminate the old transaction before retrying.

## 10. Bounded Retry Policy and Backoff

A retry loop should have a maximum attempt count and increasing wait durations so contending requests do not keep colliding immediately.

Illustrative formula:

\[
delay = \min(maxDelay,\ baseDelay \times 2^{attempt-1})
\]

Add random jitter:

\[
actualDelay = random(0, delay)
\]

Example:

| Attempt | Maximum wait time |
|---:|---:|
| 1 | 40 ms |
| 2 | 80 ms |
| 3 | 160 ms |
| 4 | 320 ms |

These are illustrative values only. Choose them based on latency, request deadlines, contention rates, and system limits.

Retry procedure:

1. Catch an error classified as retryable.
2. Roll back or close the old transaction to release locks.
3. Sleep with jittered backoff outside any transaction.
4. Start a new transaction on a valid connection.
5. Reuse the exact idempotency key of the request.
6. Re-read the current transfer and account balances.
7. Lock accounts in the same order.
8. Re-validate all conditions.
9. Commit or return the business outcome.

Never sleep while still holding a transaction and row locks. Never retry infinitely. When attempts are exhausted, return a temporary failure so the caller can retry later with the same idempotency key.

### 10.1. Service-Layer Pseudocode

~~~java
public TransferResult transfer(TransferCommand command) {
    int maxAttempts = 4;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionRunner.execute(status -> {
                // Register or look up idempotency key inside the transaction.
                TransferRequest request =
                    transferRepository.beginOrFind(command);

                if (request.isExisting()) {
                    return request.resultFor(command);
                }

                long firstId = Math.min(
                    command.sourceAccountId(),
                    command.destinationAccountId()
                );
                long secondId = Math.max(
                    command.sourceAccountId(),
                    command.destinationAccountId()
                );

                // Both queries use the same transaction/connection.
                Account first = accountRepository.lockById(firstId);
                Account second = accountRepository.lockById(secondId);

                Account source = command.sourceAccountId() == firstId
                    ? first : second;
                Account destination = command.destinationAccountId() == firstId
                    ? first : second;

                validateAccounts(source, destination, command);

                if (source.balance().compareTo(command.amount()) < 0) {
                    transferRepository.markRejected(
                        request.id(), "INSUFFICIENT_FUNDS"
                    );
                    return TransferResult.rejected(
                        request.id(), "INSUFFICIENT_FUNDS"
                    );
                }

                accountRepository.debitConditionally(
                    source.id(), command.amount()
                );
                accountRepository.creditConditionally(
                    destination.id(), command.amount()
                );

                ledgerRepository.insertPair(request.id(), command);
                transferRepository.markCompleted(request.id());
                outboxRepository.insertTransferCompleted(request.id());

                return TransferResult.completed(request.id());
            });
        } catch (RuntimeException error) {
            if (!isRetryableConcurrencyError(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            sleepWithExponentialBackoffAndJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

This is pseudocode, not a complete framework-specific implementation. `transactionRunner` must ensure each `execute` call starts a fresh physical transaction and rolls back the old transaction before the exception is handled in the loop. Repositories must share the same connection managed by the transaction manager.

If the framework itself retries transaction callbacks, do not wrap another retry loop around it without understanding how the two layers interact. Avoid nested retries, as attempt counts can multiply and cause load spikes.

## 11. Ambiguous COMMIT Outcomes and Idempotency

A tricky scenario occurs when the client sends COMMIT but the connection drops before receiving the response.

~~~text
Application                      Database
---------                        --------
Send COMMIT
                                 Commit transfer succeeds
                                 Balances and ledger saved
Connection drops
No ACK received
Application sees timeout
~~~

The client does not know whether the transaction committed. A timeout does not prove rollback.

Recovery procedure:

1. Keep the original request's idempotency key unchanged.
2. Reconnect to the database.
3. Look up the transfer by idempotency key.
4. If status is COMPLETED, return the stored result.
5. If status is REJECTED, return the stored rejection result.
6. If no record is found because the earlier transaction rolled back, it can be re-executed with the same key.
7. If the request is in an intermediate state from a multi-step workflow, resume according to the designed state machine.

A unique idempotency key is the safeguard allowing clients to query outcomes without executing a second transfer. Never generate a new key just because the previous call timed out.

## 12. External Side Effects: Use a Transactional Outbox

Do not send emails, SMS, webhooks, or messages to a broker directly inside the transaction holding locks on both accounts. A network call can be slow or time out, causing the transaction to hold locks much longer.

Instead, write an outbox event inside the same transaction as the transfer:

~~~text
Database transaction
  Lock accounts
  Debit source
  Credit destination
  Insert ledger entries
  Mark transfer COMPLETED
  Insert Outbox event
  COMMIT
          |
          v
Outbox publisher
  Read committed event
  Send message
  Mark as sent
          |
          v
Consumer
  Deduplicate by EventId
  Process notifications or secondary workflows
~~~

If the publisher sends the message successfully but crashes before marking the event as sent, the event may be redelivered. Consumers must be idempotent by `EventId`.

The outbox guarantees that intent to publish an event commits atomically with the account changes. It usually provides at-least-once delivery, not automatic exactly-once delivery at the consumer.

## 13. Testing Deadlocks and Lock Ordering with Two Sessions

You can reproduce a deadlock using two connections and two accounts. The experiment below uses SQL Server. Prepare two accounts with sufficiently large balances that are isolated from real data.

### 13.1. Wrong Schedule: Each Transaction Locks Source First

Session A:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 20;

COMMIT TRANSACTION;
~~~

Session B running nearly concurrently:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 20;

WAITFOR DELAY '00:00:05';

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

A holds account 10 and requests 20. B holds account 20 and requests 10. If both initial SELECT statements finish before either second statement runs, the database can detect a deadlock and choose one transaction as victim. The victim session receives a deadlock error; its transaction must be handled according to SQL Server's rollback state.

`WAITFOR` durations are purely for synchronizing the experiment. Exact interleaving depends on scheduler timing; if it does not reproduce, re-run and adjust the delay window.

### 13.2. Correct Schedule: Both Lock Account 10 Then 20

Session A:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 20;

COMMIT TRANSACTION;
~~~

Session B, even though its business request is transferring 20 → 10, still locks in ascending ID order:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

SELECT AccountId, Balance
FROM dbo.Account WITH (UPDLOCK, HOLDLOCK)
WHERE AccountId = 20;

COMMIT TRANSACTION;
~~~

One session acquires the lock on account 10 first. The other waits at account 10 without holding account 20. Once the first session commits, the waiting session proceeds to acquire 10 then 20. This schedule creates no opposite-order wait cycle between the two accounts.

Consistent lock ordering eliminates deadlocks caused by account pairs, though it does not eliminate all deadlocks that may originate from triggers, indexes, foreign keys, ledgers, or other resources.

## 14. Additional Safeguards Beyond Lock Ordering

### 14.1. Do Not Lock and Then Call External Services

After locking accounts, perform only the required database operations. Do not call external APIs, send messages directly, or wait for user input. If notifications must be emitted, use an Outbox.

### 14.2. Lock via Indexed Primary Keys

Lock account queries by primary key to minimize search scope. Without a suitable index, the DBMS may scan many rows and lock much more broadly than intended, increasing contention.

### 14.3. Every Balance-Updating Flow Must Follow the Same Protocol

If transfers lock accounts in ascending ID order while a balance adjustment flow locks in a different order, deadlocks can still happen. The rule should be shared in a repository, stored procedure, or common data access layer.

### 14.4. Check Affected Row Counts

After every conditional UPDATE, verify exactly one row was affected. If not, roll back or record a REJECTED result according to policy. Do not proceed to create ledger entries when debit or credit fails.

### 14.5. Disallow Arbitrary Editing/Deleting of Ledger Entries

The ledger should be immutable. If a refund or adjustment is needed, create a new transfer or reversing entry referencing the original transaction. Never mutate an old entry and erase history.

## 15. Diagnosing Deadlocks and Contention

Log these fields:

- `transfer_id` and a hashed or protected idempotency key.
- source/destination account IDs.
- attempt number.
- transaction start and end timestamps.
- retry count and database error code.
- lock wait duration.
- final outcome COMPLETED/REJECTED/UNKNOWN.
- request correlation ID.

Do not log sensitive data such as authentication credentials or full financial payloads unnecessarily.

Tools by DBMS:

| DBMS | Investigation tools |
|---|---|
| PostgreSQL | Log SQLSTATE 40P01/40001, `pg_stat_activity`, `pg_locks`, `pg_blocking_pids`, and deadlock logs |
| SQL Server | Extended Events deadlock graph, error 1205, `sys.dm_tran_locks`, `sys.dm_exec_requests` |
| MySQL InnoDB | `SHOW ENGINE INNODB STATUS`, Performance Schema `data_locks`/`data_lock_waits` |
| Oracle | Alert log, deadlock trace, ORA-00060, and session waits |

Deadlock graphs reveal the actual resources and wait order involved. Do not merely look at error codes and increase retries. If the same pair of tables or the same flow keeps appearing, fix the access order or shorten lock hold times.

## 16. Post-Transfer Reconciliation

A successful transaction must have two balanced ledger entries:

~~~sql
SELECT
    transfer_id,
    currency,
    SUM(amount) AS net_amount,
    COUNT(*) AS entry_count
FROM ledger_entry
GROUP BY transfer_id, currency
HAVING COUNT(*) <> 2
    OR SUM(amount) <> 0;
~~~

For same-currency transfers without fees, the query above must return zero rows for completed transfers. If fees or FX are involved, the balancing rule must include fee accounts, clearing accounts, and corresponding exchange rates.

Find COMPLETED transfers missing ledger entries:

~~~sql
SELECT t.transfer_id, t.status
FROM transfer AS t
LEFT JOIN ledger_entry AS l
    ON l.transfer_id = t.transfer_id
WHERE t.status = 'COMPLETED'
GROUP BY t.transfer_id, t.status
HAVING COUNT(l.ledger_entry_id) <> 2;
~~~

Check duplicate idempotency keys if the schema lacks a UNIQUE constraint or when reconciling legacy data:

~~~sql
SELECT idempotency_key, COUNT(*)
FROM transfer
GROUP BY idempotency_key
HAVING COUNT(*) > 1;
~~~

Reconciling balances against the ledger requires accounting for opening balances and all included entry types. You cannot simply SUM the ledger and compare with balance if the system started with opening balances or historical data has not been fully imported.

## 17. Design and Testing Checklist

When implementing money transfers, verify each item in turn:

1. **Invariants:** positive amount, matching currency, active accounts, sufficient source funds, and non-negative balances.
2. **Schema:** NUMERIC/DECIMAL for money, primary keys on accounts, and unique idempotency key.
3. **Lock order:** all transfers lock ascending account IDs regardless of transfer direction.
4. **Transaction boundary:** request registration, account locks, debit, credit, ledger, status, and outbox in a single transaction.
5. **Atomicity:** failure at any write step rolls back all financial changes.
6. **Idempotency:** same key and payload returns stored result; same key with different payload is rejected.
7. **Retry:** retry only transient concurrency errors; each attempt opens a new transaction and re-reads data.
8. **Backoff:** bounded attempt count, jitter, and deadline.
9. **Ambiguous commit:** timeout during COMMIT is resolved using the same idempotency key.
10. **External side effects:** publish events via Outbox; consumers deduplicate.
11. **Observability:** log attempts, lock waits, deadlocks, SQLSTATE/error codes, and outcomes.
12. **Reconciliation:** verify two ledger entries, zero sum, and balances matching the ledger model.

### 17.1. Minimum Test Matrix

| Scenario | Expected outcome |
|---|---|
| Transfer A → B with sufficient funds | Debit A, credit B, and two ledger entries commit together |
| Transfer A → B with insufficient funds | REJECTED; balances unchanged; no ledger entries |
| Two requests with same idempotency key | Only one transfer executes; second receives the same result |
| Same key with different amount | Idempotency conflict; no second transfer executed |
| A → B concurrently with B → A | Locked in ascending account ID order; one may wait, but pair-based deadlock is avoided |
| Deadlock from another resource | One transaction aborted; full unit retried with same key |
| Error after debit but before credit | Rollback; both balances and ledger remain unchanged |
| Disconnection after COMMIT | Look up with same key; no second transfer created |
| Outbox publisher duplicates delivery | Consumer deduplicates by `EventId` |
| Many requests from one source account | Balance remains non-negative; throughput may be bounded by the hot account |

## 18. Key Principles to Remember

- A money transfer is an atomic business unit: debit, credit, ledger, and transfer status must commit or roll back together.
- Use NUMERIC/DECIMAL for monetary amounts; never use FLOAT/REAL.
- Two opposing transfer transactions can deadlock if each locks its source account first.
- Lock all accounts in the same deterministic order, typically ascending `account_id`.
- Every flow that updates accounts must follow the same lock-ordering rule, including refunds, fees, and batch jobs.
- Lock ordering reduces deadlocks but does not eliminate deadlocks caused by triggers, indexes, or other resources.
- Use `balance >= amount` predicates in UPDATE to enforce invariants in the database and verify exactly one row is updated.
- Write both ledger entries in the same transaction; never send emails or call external services while holding locks.
- A stable idempotency key ensures retries do not duplicate transfers; reusing a key with a different payload must be rejected.
- Deadlocks and serialization failures require rolling back and re-executing the entire transaction on freshly read data.
- Use bounded retries, exponential backoff, and jitter; never retry business errors like insufficient funds.
- Timeouts during COMMIT can leave outcomes uncertain; look up using the same idempotency key before retrying.
- Use a Transactional Outbox and idempotent consumers for post-commit notifications or side effects.
- Reconcile ledger and balances after testing to catch missing entries, duplicates, or counter drift.

A safe money transfer does not rely on the application hoping two UPDATE statements execute in a lucky order. The database must lock both accounts under a unified ordering rule, commit all changes within a single transaction, and persist a reusable request identifier. When a transaction is aborted, the application restarts from fresh data using the same idempotency key. As a result, the system both minimizes opposite-order deadlocks and recovers cleanly from contention without transferring money twice.
