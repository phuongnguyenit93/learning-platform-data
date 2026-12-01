# READ UNCOMMITTED and the Problem of Uncommitted Data

## 1. What Is READ UNCOMMITTED?

**READ UNCOMMITTED** is the lowest transaction isolation level in the four-level isolation model commonly introduced with SQL. At this level, a transaction can read changes that another transaction has written but **has not yet committed**. The read value can be discarded by the writing transaction via `ROLLBACK`, so it is not yet a confirmed data state.

The situation where a transaction reads uncommitted changes from another transaction is called a **dirty read** (reading dirty or uncommitted data).

Suppose account A has a balance of 1,000:

- Transaction T1 subtracts 300; the balance temporarily becomes 700, but T1 has not committed.
- Transaction T2 reads the balance 700 and uses it to decide another operation.
- Afterwards, T1 encounters an error and rolls back; the balance returns to 1,000.
- T2 relied on the value 700, a value that never became a committed state.

READ UNCOMMITTED permits observing this intermediate state in DBMSs that support dirty reads. Therefore, it can cause an application to make decisions based on data that will vanish.

Two concepts should be understood accurately:

- **Uncommitted** does not mean the data was written erroneously. It can be a valid part of a running transaction.
- **Being allowed to read** an uncommitted value does not mean that value will be kept. The writing transaction can still roll back.

This isolation level can reduce some read/write waiting in lock-based DBMSs, at the trade-off that the application must tolerate temporary, unpredictable data that may not recover as expected.

## 2. Reproducing a Dirty Read with a Transaction Schedule

Using an accounts table:

| account_id | owner_name | balance |
| ---: | --- | ---: |
| 101 | An | 1000 |
| 202 | Binh | 500 |

We open two independent transactions, called T1 and T2. Consider the sequence:

```text
Time          T1                                      T2
----------------------------------------------------------------
t1            BEGIN
t2            UPDATE account 101: balance = 700
t3                                                    BEGIN
t4                                                    SELECT balance -> 700
t5            error detected
t6            ROLLBACK
t7                                                    continues using 700
```

At time t4, T2 already saw T1's change even though T1 had not committed. At t6, T1 cancels the change and the official balance returns to 1,000. T2 may continue computing from 700 and make a wrong decision.

A shorthand schedule:

```text
T1:  w1(X = 700) ------------------ a1
T2:               r2(X = 700) -------- commit or continue
```

In this notation:

- `w1(X)`: T1 writes a new value to X.
- `r2(X)`: T2 reads X.
- `a1`: T1 aborts/rolls back.

This is a **write–read (WR)** dependency between two transactions, but the specific issue is that T2 reads an uncommitted version. Not every WR relationship is a dirty read: if T1 commits before T2 reads, T2 is reading committed data, which is the normal case.

## 3. Business Example: Temporary Balance and Payment Decision

A payment system may check the balance before allowing an order to be placed. Suppose:

- The actual committed balance is 1,000.
- T1 transfers 600 out of the account and temporarily writes a balance of 400.
- T2 reads 400 and rejects a payment of 500.
- T1 rolls back because the transfer fails at the next step.

After the rollback, the balance is still 1,000. T2's decision to reject the payment was made based on uncommitted data.

Dirty reads can lead to both false positives and false negatives in business logic:

- The application thinks the balance increased due to an uncommitted deposit transaction and allows spending.
- The application thinks the balance decreased due to an uncommitted withdrawal transaction and rejects a valid transaction.
- Reports show order counts or inventory levels changed by transactions that will roll back.
- A subsequent workflow writes data based on the temporary state and creates effects that are hard to undo.

The problem is not merely "misreading a number". An uncommitted value can become input to many actions: calculating fees, granting credit limits, sending notifications, making reservations, recording results, or calling an external service.

## 4. Practicing Dirty Reads on a DBMS That Supports Them

Specific behavior depends on the DBMS. Some DBMSs implement READ UNCOMMITTED with mechanisms that allow reading uncommitted changes; others may not actually support dirty reads or may map this level to a higher isolation level.

### 4.1. Preparing the Practice Table

The SQL example below uses common syntax. In a test database:

```sql
DROP TABLE IF EXISTS lab_accounts;

CREATE TABLE lab_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name VARCHAR(50) NOT NULL,
    balance INTEGER NOT NULL
);

INSERT INTO lab_accounts (account_id, owner_name, balance)
VALUES
    (101, 'An', 1000),
    (202, 'Binh', 500);
```

Do not run `DROP TABLE` on a database containing data you need to keep. Use a dedicated database for the exercise.

Open two separate connection windows. To verify, run in each window:

```sql
SELECT CURRENT_DATABASE();
```

The database name must be the same. For DBMSs with a session identification function, verify that the two connections have different session/connection IDs.

### 4.2. Test Sequence

Use this procedure only on a DBMS where READ UNCOMMITTED actually allows observing uncommitted data. First, set T2's isolation level:

```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
BEGIN;
```

The syntax for setting the level and statement ordering may differ by DBMS. Some systems require setting the isolation level before `BEGIN`; use the correct syntax for the DBMS you are practicing on.

In **session T1**:

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 700
WHERE account_id = 101;

-- Do not COMMIT yet. Keep the transaction open.
```

Switch to **session T2**:

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 101;
```

If the DBMS actually supports dirty reads at READ UNCOMMITTED, T2 can read `700`. Keep T2 open to observe the situation. Return to T1:

```sql
ROLLBACK;
```

In T2, read again:

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 101;
```

The committed value must be `1000`. If the first read returned 700 and the second returned 1000, you have observed uncommitted data that was later rolled back.

If T2 had to wait or read 1000 instead of 700, do not immediately conclude the experiment failed. The DBMS may map READ UNCOMMITTED to a stronger level, use MVCC that disallows reading uncommitted versions, or apply a different locking mechanism. Record the DBMS name, storage engine, actual isolation level, and configuration before explaining the result.

## 5. PostgreSQL: READ UNCOMMITTED Does Not Produce Dirty Reads

PostgreSQL has an important distinction: although it accepts the statement setting isolation level `READ UNCOMMITTED`, the DBMS **treats it as READ COMMITTED**. Consequently, ordinary queries cannot read uncommitted changes from another transaction.

In PostgreSQL, you can check:

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SHOW transaction_isolation;

COMMIT;
```

PostgreSQL still displays:

```text
read uncommitted
```

The reported level name may be `read uncommitted`, but the behavior regarding dirty reads is identical to READ COMMITTED: uncommitted changes of other transactions are not read. PostgreSQL uses MVCC to provide a snapshot of committed data to ordinary queries.

### 5.1. Illustration with Two PostgreSQL Sessions

In T1:

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 700
WHERE account_id = 101;

-- Not committed yet.
```

In T2:

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT balance
FROM lab_accounts
WHERE account_id = 101;
```

T2 reads `1000`, not `700`. When T1 rolls back:

```sql
-- T1
ROLLBACK;
```

T2 still reads `1000`. That is PostgreSQL's READ COMMITTED behavior, even though T2 requested READ UNCOMMITTED.

This illustrates a core principle when learning isolation levels: **do not infer DBMS behavior solely from the isolation level name**. Always look up and test the specific implementation. Two DBMSs accepting the same name READ UNCOMMITTED can have different execution and storage mechanisms.

## 6. READ UNCOMMITTED Among the Four Isolation Levels

The four isolation levels are typically presented from lowest to highest:

1. READ UNCOMMITTED
2. READ COMMITTED
3. REPEATABLE READ
4. SERIALIZABLE

Isolation levels describe the phenomena a transaction can observe when running concurrently. The classic phenomena include dirty read, non-repeatable read, and phantom read. The table below is a general conceptual comparison; actual implementations may provide stronger guarantees than the minimum standard.

| Phenomenon | READ UNCOMMITTED | READ COMMITTED | REPEATABLE READ | SERIALIZABLE |
| --- | --- | --- | --- | --- |
| Dirty read | Possible in the model | No | No | No |
| Non-repeatable read | Possible | Possible | Prevented in standard model | Prevented |
| Phantom read | Possible | Possible | Possible per SQL standard | Prevented per SQL standard |
| Serial-equivalent schedule | Not guaranteed | Not guaranteed | Not guaranteed by minimum standard | Guaranteed |

Do not treat this table as an absolute description of every engine. For example, PostgreSQL implements REPEATABLE READ using snapshot isolation, preventing ordinary phantom reads more strongly than the SQL standard minimum, yet write skew can still occur. PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation to detect dangerous dependency structures and may abort a transaction that needs retrying.

### 6.1. READ UNCOMMITTED

Allows reading uncommitted data in the classic model. Readers may see a temporary state that is later reversed when the writing transaction rolls back.

A commonly cited advantage is reducing some read/write blocking in lock-based models. The trade-off is that the application must accept dirty reads and decisions based on unconfirmed data. On MVCC systems, a READ UNCOMMITTED request may be handled identically to READ COMMITTED, so the expected performance benefit does not materialize.

### 6.2. READ COMMITTED

Allows queries to read only committed data at the moment the statement starts. If another transaction is writing without having committed, the query does not see those changes.

However, two separate SELECT statements in the same transaction may see two different committed states if another transaction commits between them. This is the source of non-repeatable reads.

### 6.3. REPEATABLE READ

Ensures a transaction has a more stable view of the data it has read. Conceptually, re-reading the same row does not change within the scope of the transaction. Some DBMSs implement this with snapshots; others use range locks or other mechanisms.

This level does not automatically solve all multi-row invariants. Under snapshot isolation, two transactions can read a shared condition and then update different rows, leading to write skew.

### 6.4. SERIALIZABLE

The goal is that the effects of committed transactions must be equivalent to a valid serial execution order. The DBMS may lock, detect conflicts, or abort a transaction if serializability cannot be guaranteed.

Applications must be ready to retry the entire transaction upon receiving a serialization error, while keeping external side effects outside the database safe under retries.

## 7. What Consequences Can Uncommitted Data Cause?

Dirty reads are a data-layer issue that can propagate through multiple business steps.

### 7.1. Wrong Decisions and Data Propagation

Suppose T1 updates an order status from `PENDING` to `PAID` without committing. T2 reads `PAID` and starts shipping. Then T1 rolls back because the payment was declined. The system has shipped goods based on a state that was never confirmed.

Propagation scenario:

```text
T1: UPDATE order.status = 'PAID' (uncommitted)
                 |
                 v
T2: reads 'PAID' via dirty read
                 |
                 v
T2: creates shipping order / sends notification
                 |
                 v
T1: ROLLBACK -> status reverts to 'PENDING'
                 |
                 v
T2's actions have already occurred and do not automatically disappear
```

Rollback only undoes changes inside transaction T1. It cannot automatically recall sent emails, reverse API calls, retrieve shipped goods, or undo decisions made by other services.

### 7.2. Cascading Rollback

A transaction can continue operating based on dirty data written by another transaction. If the source transaction rolls back, the dependent transaction may also need to roll back. This chain of cascading undos is called **cascading rollback** or cascading abort.

Example:

```text
T1 writes uncommitted X
    |
    v
T2 reads X and writes uncommitted Y
    |
    v
T3 reads Y and writes Z
    |
    v
T1 rolls back
    |
    +--> T2 must roll back because Y depends on X
            |
            +--> T3 must roll back because Z depends on Y
```

If the DBMS allows chains of dirty reads and dependent transactions have already committed before the source transaction, recovery becomes complex or the schedule cannot be recovered properly. Therefore, transactional systems usually strive to prevent dirty reads and control the commit order of data-dependent transactions.

### 7.3. The Concept of a Recoverable Schedule

A schedule is called **recoverable** if whenever Tj reads a value written by Ti, Tj does not commit before Ti. In other words, if Tj depends on Ti's change, Ti must commit before Tj commits.

Condition:

\[
w_i(X) \rightarrow r_j(X)
\quad \Rightarrow \quad
c_i \text{ must precede } c_j
\]

If Ti rolls back, Tj has not committed yet and can be aborted along with it. This condition does not by itself prevent dirty reads, but ensures commit ordering does not leave a committed transaction dependent on an uncommitted source transaction.

A **cascadeless schedule** is stronger: Tj is only allowed to read data produced by Ti after Ti has committed. Thus, there are no dirty reads and no cascading rollbacks due to reading uncommitted data.

## 8. Comparing Dirty Reads with Other Concurrency Anomalies

| Phenomenon | Progression | Consequence |
| --- | --- | --- |
| Dirty read | Reading uncommitted changes of another transaction | Read data may disappear after rollback |
| Non-repeatable read | Reading the same row twice with an intervening committed update | Observed value changes within one transaction |
| Phantom read | Re-running a conditional query; matching row count/set changes | Set query result changes |
| Lost update | Two transactions read stale values and write absolute values | One update overwrites the other |
| Write skew | Reading a shared condition, writing different rows | Multi-row invariant is broken |

Dirty reads focus on the **uncommitted origin of the read version**. The remaining phenomena can still occur even when every read sees only committed data. Hence, avoiding dirty reads does not mean all concurrency anomalies are solved.

## 9. When Is READ UNCOMMITTED Considered?

READ UNCOMMITTED is sometimes mentioned for informational queries that tolerate short-term inaccuracy and prioritize reducing read waits. For instance, an approximate internal report of ongoing activity might not need to reflect strictly committed state.

However, consider carefully:

- Is the read data used for business decisions or purely for observation?
- If the value disappears after a rollback, what is the impact?
- Could the query read partially updated intermediate data when multiple rows are modified?
- Does the report need to reproduce the exact same result?
- Does the actual DBMS have dirty reads or map READ UNCOMMITTED to another level?
- Do locking/MVCC mechanisms mean this choice yields none of the expected performance gains?

Do not use READ UNCOMMITTED for critical decisions such as computing available balance, confirming payment, granting credit limits, deducting inventory, final reservations, or irreversible state transitions. Those flows require confirmed data and proper synchronization mechanisms.

If the goal is near-real-time reporting under heavy read load, consider read replicas, reporting snapshots, summary tables, or dedicated event streams. Such solutions must clearly document data staleness and must not pretend approximate data is confirmed transactional data.

## 10. Analyzing a Schedule: Can the Reading Transaction Commit First?

Consider the schedule:

```text
S = w1(X), r2(X), w2(Y), c2, a1
```

T2 read X written by T1 before T1 committed. T2 then wrote Y and committed. Finally, T1 aborted.

Analysis:

1. `w1(X)` precedes `r2(X)`, so T2 depends on T1's change.
2. `c2` occurs before `a1`, meaning T2 committed while the source transaction T1 was still unconfirmed.
3. When T1 aborts, the value of X is undone.
4. T2 already committed Y based on uncommitted X. This schedule is **non-recoverable** and can leave inconsistent data.

If the schedule is:

```text
S = w1(X), r2(X), w2(Y), c1, c2
```

then T1 commits before T2. The schedule reads data before the source commits, but the commit order is recoverable. Still, if T1 rolls back instead of committing, T2 must be rolled back; the schedule still risks cascading aborts.

If the schedule is:

```text
S = w1(X), c1, r2(X), w2(Y), c2
```

T2 reads X only after T1 commits. This is a cascadeless schedule with respect to the dependency under consideration.

These examples emphasize that transaction analysis must examine both operation order and commit/abort order, not merely whether SELECT or UPDATE statements exist.

## 11. Designing Applications Not to Depend on Uncommitted Data

### 11.1. Placing Related Operations in an Appropriate Transaction

If a decision requires committed data, use an isolation level that disallows dirty reads. In PostgreSQL, READ COMMITTED already prevents ordinary queries from reading uncommitted changes.

Account check example:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM lab_accounts
WHERE account_id = 101;

-- Check and perform updates within the same appropriate transaction.

COMMIT;
```

If business logic requires protecting multiple read–write steps, add appropriate locks or a higher isolation level; setting READ COMMITTED alone does not protect every invariant.

### 11.2. Do Not Perform External Side Effects Before Commit

A common design mistake:

```text
1. UPDATE order status = PAID (uncommitted)
2. Send "Payment successful" email
3. Call shipping API
4. COMMIT
```

If step 4 fails and rolls back, the email and shipping request have already been sent. Even without internal dirty reads, side effects occurred before the result was confirmed.

A common design pattern is the **transactional outbox**:

- Within the same transaction, update the business state and write an event into an outbox table.
- Commit the transaction.
- A separate worker reads committed events from the outbox and performs email sending/API calls.
- The worker handles idempotency to avoid duplicate side effects on retry.

Thus, events are emitted only from committed business state. An outbox does not make external services part of the database transaction itself, but keeps state writes and event-emission intent synchronized.

### 11.3. Do Not Confuse In-Progress Displayed Data with Confirmed Data

A UI may show an "in progress" indicator while a transaction has not committed. Represent states clearly:

- `PENDING`: request accepted but not yet completed.
- `COMMITTED` or successful business status: change has been confirmed.
- `FAILED` or `CANCELLED`: must not be treated as a successful outcome.

Exact status names and workflows depend on the domain. The principle is never to advertise an unconfirmed change as a final result.

## 12. Self-Practice Questions and Scenarios

### Exercise 1: Dirty Read

Initial balance is 2,000. T1 subtracts 500 without committing. T2 reads 1,500 and calculates the remaining spending limit. T1 rolls back.

**Question:** What is the committed balance after rollback? What kind of data did T2 rely on?

**Hint:** Distinguish the temporary value T1 wrote from the committed version.

### Exercise 2: Distinguishing Normal WR from Dirty Read

T1 writes X = 15 and commits. Afterwards, T2 reads X = 15.

**Question:** Is this a dirty read?

**Hint:** Check T1's commit time relative to T2's read time.

### Exercise 3: Recoverability

```text
S = w1(X), r2(X), c2, a1
```

**Question:** Why is this schedule non-recoverable? If T1 aborts, what has happened to T2's result?

### Exercise 4: PostgreSQL

A developer runs:

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SELECT balance FROM lab_accounts WHERE account_id = 101;
```

While another transaction is updating without committing, can this query see the uncommitted value?

**Hint:** Distinguish the requested isolation level name from the behavior PostgreSQL implements.

### Exercise 5: Side Effects

An application sends a confirmation email before the transaction commits. The database subsequently rolls back.

**Question:** Why does the rollback not recall the email? Propose a way to ensure emails are sent only from committed requests.

## 13. Key Takeaways When Using READ UNCOMMITTED

READ UNCOMMITTED permits reading uncommitted changes in DBMSs that truly support this isolation level. The central risk is **dirty read**: a reading transaction may use data that the writing transaction later rolls back. If the reading transaction has already committed or caused external side effects outside the database, consequences can spread and become difficult to recover from.

Analyze along three points: **whether the read value originates from a committed transaction; whether a dependent transaction can commit before its source; and whether the application triggers irreversible side effects before state is confirmed**. Check your specific DBMS behavior instead of relying on the isolation level name; PostgreSQL is a clear example because READ UNCOMMITTED is handled like READ COMMITTED and does not allow ordinary dirty reads.

When data drives important business decisions, prefer reading confirmed data, establish clear transaction boundaries, coordinate access when necessary, and emit external side effects only after commit via an appropriate mechanism.
