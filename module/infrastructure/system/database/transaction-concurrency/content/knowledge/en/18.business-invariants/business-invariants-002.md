# Money Transfer: Total Balance, Lock Ordering, and Transaction Boundaries

Transferring money between two accounts is a classic example of **business invariants in concurrent transactions**. An operation must debit the source account, credit the exact same amount to the destination account, and record the history. If only part of the operation commits, the system can lose money or create money out of thin air. If two transactions both read a stale balance and then update, an account can go negative or one transfer can overwrite the other.

To transfer money safely, the application needs to coordinate three things:

1. **Data invariants:** define what must always hold, such as non-negative balances and total debits equaling total credits per currency.
2. **Lock ordering:** lock the involved accounts in the same order across all flows to reduce deadlocks.
3. **Transaction boundaries:** place validation, debit, credit, and ledger recording within the same transaction so they all commit or all roll back together.

The sections below use an internal transfer between two accounts in the same currency as an example. Currency conversion, fees, external payment systems, and distributed ledgers require additional specific rules.

## 1. Invariants of a Money Transfer

Suppose account A transfers amount (x) to account B. Before the transaction, the balances are (A_0) and (B_0). After a successful transfer:

\[
A_1 = A_0 - x, \qquad B_1 = B_0 + x
\]

For two accounts in the same currency with no fees, the total balance must be conserved:

\[
A_1 + B_1 = (A_0 - x) + (B_0 + x) = A_0 + B_0
\]

A money transfer operation typically must maintain the following invariants:

- **Value conservation:** the amount debited from the source equals the amount credited to the destination, in the same currency and under the same rounding rules.
- **Non-negativity:** the source balance must not fall below 0, unless the product permits overdraft up to a dedicated limit.
- **Atomicity:** either both the debit and credit take effect, or neither takes effect.
- **Consistency:** the accounts exist, are in a status that permits transactions, share the same currency for domestic transfers, and ledger data matches the balances.
- **No duplicate processing:** the same transfer request retried due to a timeout must not debit the account a second time.
- **Traceability:** there is a transaction ID and debit/credit entries for auditing, reconciliation, and discrepancy investigation.

You should not verify total system balance by running `SUM(balance)` before and after each transfer. That check can be expensive and does not protect the transaction from concurrent changes on its own. Instead, each transaction must record both sides atomically, while overall reconciliation is handled by the ledger and dedicated verification processes.

If there is a fee (f), the combined balance of the two customer accounts decreases by (f). To conserve value in the ledger, the fee must be credited to the corresponding fee or revenue account. If currency conversion is involved, balances of two different currencies cannot be summed directly; balanced entries per currency and appropriate clearing/FX accounts are required.

## 2. Basic Data Model

A simple example schema for accounts and transaction ledger:

```sql
CREATE TABLE account (
    account_id BIGINT PRIMARY KEY,
    currency   CHAR(3) NOT NULL,
    balance    NUMERIC(19, 4) NOT NULL,
    status     VARCHAR(20) NOT NULL,
    CONSTRAINT ck_account_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE transfer (
    transfer_id     BIGINT PRIMARY KEY,
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL REFERENCES account(account_id),
    to_account_id   BIGINT NOT NULL REFERENCES account(account_id),
    amount          NUMERIC(19, 4) NOT NULL,
    currency        CHAR(3) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    CONSTRAINT ck_transfer_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_transfer_distinct_accounts
        CHECK (from_account_id <> to_account_id)
);

CREATE TABLE ledger_entry (
    entry_id    BIGINT PRIMARY KEY,
    transfer_id BIGINT NOT NULL REFERENCES transfer(transfer_id),
    account_id  BIGINT NOT NULL REFERENCES account(account_id),
    direction   VARCHAR(6) NOT NULL,
    amount      NUMERIC(19, 4) NOT NULL,
    currency    CHAR(3) NOT NULL,
    created_at  TIMESTAMP NOT NULL,
    CONSTRAINT ck_ledger_direction
        CHECK (direction IN ('DEBIT', 'CREDIT')),
    CONSTRAINT ck_ledger_amount_positive CHECK (amount > 0)
);
```

This is an illustrative model; ID types, timestamps, monetary precision, and ledger structure must be adapted to the DBMS and business requirements. `NUMERIC`/`DECIMAL` is better suited for monetary amounts than binary floating-point types like `FLOAT` or `DOUBLE`, because monetary calculations require predictable decimal rules.

`CHECK (balance >= 0)` is an additional row-level guardrail. It does not replace locking and verifying sufficient funds before writing. A `CHECK` constraint also cannot ensure that the sum of two entries across multiple rows equals 0; that must be enforced by transactions, ledger design, and possibly reconciliation processes.

In financial systems, balances may be an aggregated projection from the ledger rather than the source of truth. Even when storing current balances for fast reads, the ledger must keep immutable entries or adjust via reversing entries rather than arbitrarily editing history.

## 3. Why Must Both Sides Be in One Transaction?

Suppose A has a balance of 500, B has a balance of 200, and A transfers 100 to B. If the application runs two statements outside a transaction:

```sql
UPDATE account SET balance = balance - 100 WHERE account_id = 1;
UPDATE account SET balance = balance + 100 WHERE account_id = 2;
```

After the first statement, A has 400 while B still has 200. If the process crashes, loses connection, or the second statement fails, a half-completed state can be persisted. Total balance drops from 700 to 600.

The transaction boundary must cover the entire operation:

```text
BEGIN
  lock source and destination accounts
  validate accounts and balance
  debit source
  credit destination
  record transfer and both ledger entries
COMMIT
```

If any step fails before commit:

```text
ROLLBACK
  undo source debit
  undo destination credit (if already executed)
  undo uncommitted transfer and ledger records
```

Other transactions only observe committed state according to the DBMS's isolation semantics. A normal reading transaction must never see an intermediate state with only the debit and not yet the credit.

Do not commit after debiting the source and then open a new transaction to credit the destination if the business requires an atomic internal transfer. Two separate transactions create a window where money has left the source account without arriving at the destination account.

## 4. Risks of Not Locking or Not Performing Conditional Updates

### 4.1. Two Withdrawals Reading the Same Stale Balance

Account A has 100. Two concurrent transactions want to transfer 80 and 50 respectively:

```text
Initial: A.balance = 100

T1: SELECT balance -> 100
T2: SELECT balance -> 100

T1: checks 100 >= 80 -> true
T2: checks 100 >= 50 -> true

T1: UPDATE balance = 20 -> COMMIT
T2: UPDATE balance = 50 -> COMMIT
```

If T2 writes a value computed from the stale snapshot, T1's deduction can be overwritten. If T2 subtracts from the current value without a sufficient-balance condition, the balance can become negative. Both cases show that reading a balance and deciding in the application must be coordinated with the write operation.

### 4.2. Locking Only the Source Account

Locking the source prevents two withdrawals from the same account from passing validation at the same time, but the destination account can still be updated by multiple transactions concurrently. The DBMS will typically serialize writes on the same destination row, yet the application still has to enforce rules regarding status, currency, receiving limits, and the ledger. A clearer and more consistent approach is to lock all involved accounts within the same transaction.

### 4.3. Unconditional Updates

The statement:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id;
```

does not guarantee sufficient funds on its own. Place the condition directly in the statement:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND status = 'ACTIVE'
  AND balance >= :amount;
```

The application must verify that exactly one row was updated. If zero rows were affected, the account may not exist, may not be active, or may lack sufficient funds; the transaction must roll back and return an appropriate business result. Locking and reading the account beforehand allows the application to clearly distinguish the cause.

## 5. Locking Both Accounts in the Same Order

A transfer transaction needs to lock both source and destination accounts to validate and mutate state consistently. If transactions acquire locks in different orders, deadlocks can occur.

Suppose T1 transfers from A to B and T2 transfers from B to A:

```text
T1                              T2
---------------------------     ---------------------------
LOCK(A)                         LOCK(B)
                                LOCK(A) -> must wait for T1
LOCK(B) -> must wait for T2
```

T1 holds A and waits for B; T2 holds B and waits for A. Each transaction waits for a resource held by the other, forming a deadlock cycle. The DBMS must pick one transaction as a victim and roll it back.

### 5.1. Global Ordering Rule

The standard solution is to lock accounts in ascending order of `account_id`, regardless of which account is the source or destination.

```text
T1 transfers A -> B, suppose A.id = 10 and B.id = 20:
  LOCK(10)
  LOCK(20)

T2 transfers B -> A:
  LOCK(10)
  LOCK(20)
```

T2 also locks 10 first and then 20. It may wait immediately at account 10, but it does not hold account 20 while waiting for 10. Thanks to the consistent ordering, wait cycles caused by this pair of accounts are significantly reduced.

This rule must be applied across every flow that can lock the same set of resources: transfers, refunds, balance adjustments, account closures, status changes, or administrative tasks. If one flow locks the account and then the transfer record, while another locks the transfer record and then the account, deadlocks can still occur between the two resource types.

### 5.2. Locking by Sorted IDs

An easy-to-control implementation computes a list of unique IDs and locks each account in ascending order. Pseudocode:

```text
ids = sort(unique([source_account_id, destination_account_id]))

for id in ids:
    SELECT account_id, balance, currency, status
    FROM account
    WHERE account_id = :id
    FOR UPDATE
```

This is pseudocode; `FOR UPDATE` is common syntax in PostgreSQL and MySQL InnoDB. Other DBMSs have corresponding locking syntax. If both IDs are identical, `unique` keeps only one ID, though transfer business logic should usually reject self-transfers or handle them as a clearly defined no-op.

Do not rely solely on the source/destination order sent by the client. If T1 locks source then destination and T2 locks source then destination in the reverse transfer direction, the actual resource locking order is still opposite. Ordering must be based on a stable key, such as the account ID.

### 5.3. Is `ORDER BY ... FOR UPDATE` Always Enough?

Some DBMSs allow multi-row queries with `ORDER BY account_id FOR UPDATE`. This is often useful, but exact lock acquisition order and interactions with execution plans vary by product. When strict lock ordering is required, check the DBMS documentation and lock behavior for the specific version in use. An explicit loop locking each ID in order makes intent clearer, even though it adds a round trip unless optimized via a stored procedure or appropriate batching.

## 6. Transaction Boundary of a Transfer Operation

A safe transaction typically includes the following steps:

1. Begin transaction.
2. Identify the request by idempotency key and ensure it has not already been processed.
3. Lock source and destination accounts in ascending ID order.
4. Verify both accounts exist, are active, have compatible currencies, and have no transaction restrictions.
5. Confirm the amount is positive, valid in precision/scale, and the source has sufficient balance.
6. Debit the source with `balance >= amount`; verify affected row count.
7. Credit the destination.
8. Insert the transfer record, debit/credit ledger entries, and an outbox event if event emission is needed.
9. Commit.
10. After commit, return the result and let a separate worker publish events from the outbox.

```text
BEGIN TRANSACTION
       |
       v
Check idempotency key
       |
       v
Lock lower account ID
       |
       v
Lock higher account ID
       |
       v
Validate status, currency, balance
       |
       v
DEBIT source + CREDIT destination
       |
       v
Write transfer + ledger + outbox
       |
       v
COMMIT
       |
       v
Publish event after commit
```

Any failure before commit must trigger a rollback. Do not return success to the client before the commit is confirmed.

## 7. SQL Example with Explicit Locking

The example below uses PostgreSQL-like syntax. The application has already performed basic input validation and computed `low_id` and `high_id` by sorting the two account IDs. All statements must run on the same connection and within the same transaction.

```sql
BEGIN;

-- Step 1: lock in ascending ID order.
SELECT account_id, currency, balance, status
FROM account
WHERE account_id = :low_id
FOR UPDATE;

SELECT account_id, currency, balance, status
FROM account
WHERE account_id = :high_id
FOR UPDATE;

-- Step 2: application checks:
--   * both accounts exist
--   * both are ACTIVE
--   * same currency
--   * amount > 0 and valid for currency scale
--   * source balance >= amount

-- Step 3: conditional debit as a final guardrail.
UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND status = 'ACTIVE'
  AND balance >= :amount;

-- Application requires row count = 1; if not 1, ROLLBACK.

-- Step 4: credit destination account.
UPDATE account
SET balance = balance + :amount
WHERE account_id = :destination_id
  AND status = 'ACTIVE';

-- Application requires row count = 1; if not 1, ROLLBACK.

-- Step 5: write transfer and two ledger entries in the same transaction.
INSERT INTO ledger_entry (...)
VALUES (...), (...);

COMMIT;
```

The `INSERT INTO ledger_entry` part is a placeholder because ID generation, direction, reference, and entry count depend on the actual schema. If the source update succeeds but the destination update fails, the application must roll back the entire transaction; never commit only the debit.

When source and destination are the same account, two lock queries would lock the same row twice within the same transaction, though a self-transfer makes no sense. Reject it early via validation and add `CHECK (from_account_id <> to_account_id)` on the transfer table for extra protection.

## 8. Conditional Updates Instead of Blind Read-Then-Write

Even when using `SELECT ... FOR UPDATE`, a conditional `UPDATE` remains valuable. It ensures that the “sufficient balance and active account” check is evaluated at the point of write, where the DBMS coordinates row updates.

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount
  AND status = 'ACTIVE';
```

If the affected row count is 0, the credit must not proceed. Roll back and return a business error such as insufficient funds, locked account, or account not found. Having locked and read the state earlier lets the application distinguish the cause without opening a new race window.

With multiple types of limits—such as daily transfer limits—you must also protect the data representing used limits. Locking the two accounts does not automatically lock a daily aggregate record if it resides in another table. Identify all resources participating in the invariant and lock them in a global order.

## 9. Total Balance and Double-Entry Ledger

In a same-currency transfer example, the two entries must balance:

| Account | Direction | Amount |
|---|---|---:|
| A | DEBIT | 100 |
| B | CREDIT | 100 |
| **Total debits / credits** | | **100 / 100** |

If amounts are represented as signed values, the sum of the two entries equals 0:

\[
-100 + 100 = 0
\]

A double-entry ledger provides traceability for value movement. Account balances can be updated simultaneously as a projection for fast reads, while ledger entries serve as the business proof of the transfer. If the system treats the ledger as the source of truth, balances are derived from ledger entries or reconciled snapshots.

A solid design ensures a unique transfer ID and links both entries to the same transfer. Constraints can prevent a transfer from having multiple entries of the same type for the same account—for example, `UNIQUE(transfer_id, account_id, direction)` where appropriate for the business domain. The rule that total debits equal total credits across multiple rows generally requires transaction logic, stored procedures, or ledger verification processes; a single-row `CHECK` constraint cannot check the sum of other rows on its own.

Periodic reconciliation can compare:

- Materialized balances of each account.
- Sum of ledger entries by account and currency.
- Sum of debits and credits per transfer or batch.
- Total balances by currency and matching clearing accounts.

Reconciliation detects errors or discrepancies; it does not replace an atomic transaction during the transfer itself.

## 10. Isolation Levels and the Role of Row Locks

For two known accounts, a transaction at `READ COMMITTED` combined with explicit locks on the account rows is usually sufficient to serialize transfers involving the same accounts, provided all update flows follow the same protocol and conditions are properly checked.

`SELECT ... FOR UPDATE` locks the selected rows until the transaction ends. Other transactions wanting to update or acquire conflicting locks on those rows must wait. Once T1 commits, T2 proceeds and evaluates the current balance according to the DBMS's isolation behavior.

`SERIALIZABLE` can offer stronger protection for multi-row or predicate-dependent rules, but may abort transactions due to serialization failures. The application must support retrying the entire transaction. Choosing `SERIALIZABLE` does not eliminate the need for proper transaction boundaries, unique constraints, or deadlock handling.

Do not assume `REPEATABLE READ` behaves identically across all DBMSs. Database systems differ in how they use MVCC, range locks, or SSI mechanisms. For transfers between two known IDs, explicit row locking is usually easier to reason about and less dependent on guessing whether a snapshot automatically preserves the invariant.

## 11. Deadlocks Can Still Happen

Locking in ascending ID order reduces deadlocks caused by two transactions locking an account pair in opposite directions, but it does not guarantee the entire system will never deadlock. Deadlocks can still occur due to:

- Another flow locking resources in a different order.
- Triggers or foreign keys causing the DBMS to lock additional rows or index entries.
- One transaction locking accounts and then a limits table, while another locks the limits table and then accounts.
- Multiple transfers locking overlapping sets of accounts while also using auxiliary resources.
- Lock escalation or internal DBMS mechanisms changing the lock footprint.

Therefore:

1. Define a global locking order across all resource types involved in transfers.
2. Keep transactions short and avoid waiting on external services while holding locks.
3. Handle deadlock victims by rolling back and retrying the entire transaction up to a limit.
4. Monitor deadlock graphs or deadlock reports to identify actual conflicting lock orders.
5. Never retry infinitely; use backoff with jitter so transactions do not collide again simultaneously.

Deadlocks differ from insufficient funds. A deadlock is a transient coordination conflict that can be retried; insufficient funds is a business outcome that should be returned rather than retried pointlessly.

## 12. Idempotency: Preventing Double Transfers on Client Retries

A difficult failure mode occurs when the server commits a transfer but the response is lost on the network. The client does not know whether the transaction succeeded and resends the same request. If the server creates a new transfer, the source account can be debited twice.

The application should require a unique **idempotency key** for each transfer intent. This key must be stored with a unique constraint in the same transaction as the transfer and ledger.

Processing flow:

```text
Client sends transfer with idempotency_key = K
                 |
                 v
Server begins transaction
                 |
                 v
Attempt to create transfer request with K
                 |
       +---------+----------+
       |                    |
       v                    v
   K is new             K already exists
       |                    |
       v                    v
Lock accounts         Read existing transfer status
       |                    |
Debit/credit + ledger   Return stored result
       |
COMMIT
```

If another transaction is currently processing the same key, the unique constraint coordinates the contention. The second request must wait for the first request's outcome or handle the conflict according to transaction semantics. When the key already exists, the application should verify the payload fingerprint: the same key with different accounts or amounts must be rejected rather than returning the result of a different request.

PostgreSQL example for the identification step:

```sql
INSERT INTO transfer (
    transfer_id, idempotency_key,
    from_account_id, to_account_id,
    amount, currency, status, created_at
)
VALUES (
    :transfer_id, :key,
    :from_id, :to_id,
    :amount, :currency, 'PENDING', CURRENT_TIMESTAMP
)
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING transfer_id;
```

If `RETURNING` yields a row, this transaction has claimed ownership of processing the new request and can proceed to lock accounts, update balances, write the ledger, and transition the status to `COMPLETED`. If no row is returned, read the stored transfer and compare payloads. Never proceed to debit again.

Creating the transfer, updating accounts, writing the ledger, and marking completion must reside in the same transaction. If the debit/credit step fails and the transaction rolls back, the idempotency record also rolls back; a subsequent attempt can then process the request cleanly.

## 13. Boundaries with External Services and Transactional Outbox

If a transfer only updates tables within a single database, one database transaction can cover all changes. However, if the operation must also call a partner bank, send an email, publish a message, or update another system, do not hold the transaction and account locks open across network calls.

External calls can be slow, time out, or return ambiguous outcomes. A database transaction cannot automatically roll back funds already received by a partner bank without a compensating protocol.

For internal events, you can write an outbox event within the same transaction:

```sql
BEGIN;

-- Lock accounts, validate, debit, and credit.
-- Write transfer and ledger entries.

INSERT INTO outbox_event (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :transfer_id, 'TransferCompleted', :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

A separate worker reads the outbox and publishes events after commit. Consumers must be idempotent because messages may be redelivered. Thus, transfer data and the intent to emit an event commit together; there is no case where money is transferred while the event is lost because a process crashed between the two operations.

For external payment systems, you need a state machine such as `PENDING`, `SUBMITTED`, `CONFIRMED`, `FAILED`, along with a partner-side idempotency key, timeouts/reconciliation, and compensating actions if necessary. Never pretend a single SQL transaction can provide an atomic commit across multiple independent organizations or systems.

## 14. Error Handling and Retries

Not all transfer errors should be handled the same way:

| Situation | Typically Appropriate Handling |
|---|---|
| Insufficient balance | Roll back and return business error; do not auto-retry |
| Inactive account or currency mismatch | Roll back and return business error |
| Unique conflict on idempotency key | Read stored result, verify payload, and return the previous result |
| Deadlock victim | Roll back and retry the entire transaction up to a limit |
| Serialization failure | Roll back and retry the entire transaction if the operation is still valid |
| Lock timeout | Depending on load policy: bounded retry or return transient error |
| Connection lost before knowing COMMIT result | Outcome may be ambiguous; query by idempotency key before deciding to retry |
| Constraint violation due to invalid data | Investigate / return error; do not retry indefinitely |

A retry must re-run from the beginning in a new transaction: check the idempotency key, re-lock accounts, read fresh state, validate balances, and recalculate. Never resume from the last statement of a rolled-back transaction, as prior decisions may already be stale.

If the client loses connection right while sending `COMMIT`, you cannot conclude from the network error alone that the transaction rolled back. The server may have committed while the response failed to reach the client. An idempotency key allows the client to query the outcome of the same transfer without creating a second one.

## 15. Edge Cases to Handle

### 15.1. Transferring from an Account to Itself

Normally, reject `source_account_id = destination_account_id`. If allowed, clearly define it as a no-op, whether history is created, and whether fees apply. Do not let two update statements subtract and add on the same row and obfuscate the logic.

### 15.2. Zero or Negative Amount

Reject amounts less than or equal to 0. If fractional amounts are allowed, validate scale against the currency and rounding rules. Never use floating-point numbers for balances.

### 15.3. Accounts with Different Currencies

Never add 100 USD directly to a VND balance. You need an exchange rate, effective timestamp, fees, rounding rules, and balanced entries through FX/clearing accounts. Total balance is only meaningful per currency or when converted under an explicit valuation policy.

### 15.4. Account Locked Mid-Validation

Account status must be checked inside the same transaction after locking the account row. If an administrative operation can change status, it must also coordinate via the same row lock or an equivalent protocol. Never check status from a cache and rely on stale results to execute a transfer.

### 15.5. Daily Transfer Amount or Count Limits

If the rule is “total amount transferred per day must not exceed X,” locking the two accounts may not suffice. You need a resource representing the account/day limit, conditional counter updates, or appropriate predicate/serializability protection. This resource must also participate in the global lock ordering.

## 16. How to Review a Money Transfer Design

When reviewing a money transfer flow, trace the entire path:

1. Which invariants must hold after commit: non-negativity, balanced ledger, same currency, daily limits?
2. Which constraints protect each invariant at the database level?
3. Before which read/check does the transaction start, and after which write does it end?
4. Are all involved accounts and resources locked?
5. Do all flows lock in the same stable order?
6. Does the debit include `balance >= amount` and verify the affected row count?
7. Are the credit, transfer record, ledger entries, and outbox in the same transaction?
8. Is there a unique idempotency key with payload verification on retries?
9. Are deadlocks/serialization failures retried across the full transaction with a cap?
10. When the COMMIT outcome is ambiguous, does the application re-query by idempotency key or risk transferring twice?
11. Are external service calls happening while locks are held?
12. Are there metrics and reconciliation processes to detect balance/ledger discrepancies?

A good design does more than work for a single request. It must preserve invariants when two or more transfers run simultaneously, when a transaction rolls back, when a deadlock occurs, and when a client retries after a timeout.

## 17. Summary of the Safe Flow

Same-currency transfers require debiting and crediting within the same transaction. Account rows must be locked in a stable ID order to reduce deadlocks; the source balance must be re-checked at the point of write via `balance >= amount`; and the transfer and ledger must commit alongside the balance changes. A unique idempotency key protects against retried requests, while an outbox allows emitting events after commit without holding locks during external service calls.

Total balance is conserved by opposing ledger entries, not by running a `SUM` before the transaction. The transaction protects the atomic boundary; lock ordering coordinates competing transactions; constraints and the ledger enforce data-level invariants. When these three pillars are designed consistently, money transfers remain accurate even under heavy concurrency.
