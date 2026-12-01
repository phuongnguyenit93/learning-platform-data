# REPEATABLE READ and Differences to Check Across DBMSs

**REPEATABLE READ** is a transaction isolation level designed to ensure that repeated reads within the same transaction do not arbitrarily observe committed changes made by other transactions to data already read. However, the exact guarantees provided by REPEATABLE READ **differ across database management systems**. Some systems use a transaction-wide MVCC snapshot; some rely heavily on locks and lock ranges; and some handle phantom prevention differently.

Therefore, when porting an application across PostgreSQL, MySQL/InnoDB, SQL Server, or Oracle, do not assume identical behavior simply because they share the name REPEATABLE READ. Check at least: when snapshots are created, whether the same row can be re-read consistently, phantoms, write skew, write locks, conflicting update behavior, and how the application receives errors for retrying.

## 1. What Problem Does REPEATABLE READ Solve?

Consider two transactions T1 and T2 accessing an account. Initially, the balance is 600:

~~~text
T2: BEGIN
T2: SELECT balance -> 600

T1: UPDATE accounts SET balance = 500 WHERE id = 'A'
T1: COMMIT

T2: second SELECT balance
~~~

If T2's second read returns 500, T2 sees a different value from its first read within the same transaction. This phenomenon is a **non-repeatable read**.

REPEATABLE READ aims to prevent that phenomenon: within the same transaction, when T2 reads row A again, it continues to see a value consistent with the snapshot or locks enforced by the isolation implementation. In snapshot-based systems, the result is typically 600 if T2's snapshot was created before T1's commit.

Crucially, **REPEATABLE READ governs reads within the transaction**, not that the entire database stands still. Other transactions can still commit changes; the question is whether T2 is permitted to see those changes within the scope of its current transaction.

## 2. Four Phenomena Commonly Used to Compare Isolation

Before examining individual DBMSs, distinguish the read/write anomalies:

| Phenomenon | Meaning | Example |
| --- | --- | --- |
| **Dirty read** | Reading uncommitted changes of another transaction | T2 reads a new balance written by T1, then T1 rolls back |
| **Non-repeatable read** | Reading the same row twice and getting two different values due to an intervening commit | T2 reads A=600, T1 commits A=500, T2 reads A=500 |
| **Phantom read** | Re-running a conditional query and the set of matching rows changes | T2 counts pending orders, T1 inserts a matching order, T2 recounts and sees an extra row |
| **Write skew** | Transactions read the same consistent state but write different rows, violating a shared invariant | Two staff members both see someone else on call and each sets themselves off call |

As presented in the traditional SQL standard, REPEATABLE READ prevents dirty reads and non-repeatable reads, but may allow phantom reads. However, an isolation level name in product documentation is not enough to predict all behaviors; inspect the specific implementation, especially with MVCC.

### Phantoms Differ from Non-Repeatable Reads

For example, T2 queries orders with status PENDING:

~~~sql
SELECT order_id
FROM orders
WHERE status = 'PENDING';
~~~

Afterwards, T1 inserts a PENDING order and commits. When T2 re-runs the same predicate, it may see a new row. This is a phantom: the result set changes, even though rows T2 previously read may still retain their original values.

Non-repeatable reads concern an already-read row being modified; phantoms concern membership of the result set matching a query predicate.

## 3. Snapshot and Locking Models Create the Differences

Two common implementation approaches are:

**MVCC/snapshot:** The DBMS maintains multiple versions of rows. Reading transactions can see a version matching their snapshot instead of waiting for writers to finish. When the snapshot is fixed per transaction, multiple reads within the transaction use the same data point in time.

**Locking:** The DBMS uses shared locks, exclusive locks, or range locks to coordinate readers and writers. Locks can be held until transaction end to ensure subsequent reads still see consistent data. Predicate/range locking can also prevent new rows from appearing within a query's range.

~~~text
Transaction T2 reads A
        |
        +-- Snapshot/MVCC:
        |      reads version of A matching the snapshot
        |      T1 can write a new version in parallel
        |
        +-- Locking:
               holds appropriate read locks or range locks
               T1 may have to wait when modifying locked data
~~~

The two models can produce very different experiences in blocking, deadlocks, retention of old versions, and conflict errors, despite sharing the REPEATABLE READ label.

## 4. PostgreSQL: REPEATABLE READ Uses a Stable Snapshot

PostgreSQL implements REPEATABLE READ using snapshot isolation. Ordinary read statements within the same transaction see data as of a stable snapshot established on the first statement that needs a snapshot. Changes committed by other transactions after that snapshot normally do not appear in subsequent reads of the current transaction.

Example:

~~~sql
-- Session T2
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM accounts
WHERE account_id = 'A';
-- Suppose it returns 600 and the snapshot is established.

-- In another session, T1 updates A=500 and COMMITs.

SELECT balance
FROM accounts
WHERE account_id = 'A';
-- T2 continues seeing the version in its snapshot: 600.

COMMIT;
~~~

Here, REPEATABLE READ does not necessarily lock rows to block T1 from updating. T1 can commit a new version while T2 keeps reading its older version.

### Phantoms in PostgreSQL REPEATABLE READ

Because the transaction snapshot is fixed, T1 inserting a new row and committing after the snapshot was created will not make the new row appear in T2's ordinary read queries. Thus, PostgreSQL REPEATABLE READ prevents phantoms in the sense that SELECT result sets do not change due to new commits after the snapshot.

This is stronger than the minimum REPEATABLE READ described in the classic SQL model, which permits phantoms.

### Yet Snapshot Isolation Can Still Allow Write Skew

PostgreSQL's REPEATABLE READ **is not synonymous with SERIALIZABLE**. Two transactions can read the same snapshot and update different rows, creating write skew if no constraint or lock protects the business invariant.

For example, in a team where at least one person must always be on call:

~~~text
Initially: Alice = ON, Bob = ON

T1 reads Alice=ON, Bob=ON
T2 reads Alice=ON, Bob=ON

T1 writes Alice=OFF
T2 writes Bob=OFF

T1 COMMIT
T2 COMMIT

Result: Alice=OFF, Bob=OFF
~~~

The two transactions write two different rows, so they do not conflict in the way snapshot isolation detects. Protecting this invariant may require SERIALIZABLE, locking a shared representative row, or designing appropriate data constraints.

### Update Conflicts in PostgreSQL

If T1 and T2 update the same row when T2's snapshot is older, T2 may wait for T1 to finish and then receive a serialization error when attempting to update a row modified since its snapshot. The application needs a strategy to retry the entire transaction upon encountering retryable serialization errors.

PostgreSQL typically uses SQLSTATE 40001 for serialization failures. Do not retry only the UPDATE statement: all business decisions based on the old snapshot must be re-executed in a fresh transaction.

## 5. MySQL/InnoDB: Consistent Reads and Locking Reads

InnoDB uses MVCC for consistent reads and locks for locking reads. In a REPEATABLE READ transaction, ordinary consistent read queries generally use the same read view created at the first consistent read.

Example:

~~~sql
-- MySQL/InnoDB
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT balance
FROM accounts
WHERE account_id = 'A';
-- The first consistent read establishes the read view.

-- Another session updates A=500 and COMMITs.

SELECT balance
FROM accounts
WHERE account_id = 'A';
-- Consistent read continues seeing the version per the old read view.

COMMIT;
~~~

This enables an InnoDB REPEATABLE READ transaction to repeatedly read the same version, similar to snapshot behavior, though one must not assume every kind of SELECT uses the same read path.

### Consistent Reads and Locking Reads Differ

An ordinary SELECT can be a consistent nonlocking read. However, forms such as:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 'A'
FOR UPDATE;
~~~

or:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 'A'
FOR SHARE;
~~~

are locking reads. They read according to current locking rules and can see the latest committed result after waiting on other transactions, unlike consistent reads using the old read view.

Therefore, in MySQL/InnoDB, do not lump all SELECTs under a single "snapshot read" concept. Check whether a query uses FOR UPDATE/FOR SHARE.

### Gap Locks and Next-Key Locks

At REPEATABLE READ, InnoDB can use **next-key locks** (combining a record lock with a gap lock) in certain locking reads and index-based search/update operations to prevent other transactions from inserting rows into the locked interval. This helps control phantoms on applicable access paths.

Lock scope depends on the predicate, indexes, execution plan, query type, and engine configuration. A query lacking an appropriate index may lock a wider range than expected, reducing concurrency.

An ordinary consistent read does not mean it holds range locks to block inserts. Whether a read query can see phantoms must be analyzed according to the exact read type the application performs.

### Updates and Retries

InnoDB can detect deadlocks and choose one transaction as a victim; the application must handle the error and retry the entire transaction when appropriate. Lock wait timeouts also have their own semantics per configuration and should not be treated as identical to serialization failures.

Thus, a MySQL application must distinguish:
- Consistent reads from a snapshot.
- Locking reads using current state and locks.
- Lock wait timeouts.
- Deadlock victims.
- Constraint errors or application errors.

## 6. SQL Server: REPEATABLE READ Uses Shared Locks Held Until Transaction End

SQL Server implements locking REPEATABLE READ by holding shared locks on read rows until the transaction completes. This prevents other transactions from modifying or deleting rows T2 has read, but does not necessarily lock the entire predicate range to prevent a new row from being inserted.

Conceptual example:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT balance
FROM dbo.Accounts
WHERE AccountId = 'A';

-- Another transaction wanting to UPDATE row A may have to wait.

SELECT balance
FROM dbo.Accounts
WHERE AccountId = 'A';

COMMIT TRANSACTION;
~~~

If T1 wants to modify row A while T2 holds a shared lock, T1 may have to wait until T2 commits/rolls back. T2 re-reading A still sees the value read earlier.

### Phantoms Can Still Occur

SQL Server's REPEATABLE READ does not hold range locks solely to stop new rows matching a predicate from appearing. For example, T2 queries PENDING orders; T1 inserts a PENDING order and commits; when T2 re-runs the query, the new row can appear.

If preventing phantoms is required in SQL Server's locking model, SERIALIZABLE can use key-range locks to protect predicates given suitable indexes and execution plans.

### READ_COMMITTED_SNAPSHOT and SNAPSHOT Are Separate Options

SQL Server also provides row-versioning mechanisms:

- **READ_COMMITTED_SNAPSHOT (RCSI):** READ COMMITTED uses row versioning with statement-level snapshots.
- **SNAPSHOT isolation:** transactions use a transaction-level snapshot, requiring ALLOW_SNAPSHOT_ISOLATION enabled on the database.

Do not equate SQL Server's SNAPSHOT with the REPEATABLE READ label simply because both can read older versions. Their isolation names and configuration mechanisms differ.

### Write Conflicts in SNAPSHOT

SQL Server SNAPSHOT checks for same-row update conflicts; a transaction can be rejected if a row was modified by another transaction since its snapshot. Nevertheless, snapshot isolation can still permit write skew across different rows. SERIALIZABLE or additional locking/constraint design may be necessary to protect cross-row invariants.

## 7. Oracle: Different Isolation Level Names and Mechanisms

Oracle Database has an MVCC model and provides READ COMMITTED, SERIALIZABLE, and READ ONLY in transaction contexts; it does not provide a level named REPEATABLE READ in the way JDBC/SQL typically expects from PostgreSQL or InnoDB.

At READ COMMITTED, Oracle guarantees statement-level read consistency: each SQL statement reads a consistent image as of when the statement began. Two SELECTs in the same transaction can see two different snapshots if a commit occurs in between.

With SERIALIZABLE, a transaction gets a transaction-level consistent snapshot, and conflicting updates can raise an error, such as ORA-08177 when unable to serialize under Oracle's rules. A READ ONLY transaction also provides transaction-level consistent reads while disallowing data modifications.

The takeaway when porting an application from a DBMS supporting REPEATABLE READ to Oracle is to map the **required semantics** to a transaction mode/level Oracle supports, rather than just changing a configuration string by name. If the goal is multiple queries reading the same snapshot, evaluate a READ ONLY transaction or SERIALIZABLE according to actual requirements.

## 8. General Comparison Table

The table below outlines common differences under default/standard configurations. It does not replace version-specific documentation, because database options, engines, isolation settings, hints, and drivers can alter behavior.

| DBMS | Has a level named REPEATABLE READ? | Typical model at corresponding level | Phantoms | Points to Check |
| --- | --- | --- | --- | --- |
| **PostgreSQL** | Yes | Transaction-level snapshot isolation | Ordinary SELECTs do not see rows committed after snapshot | Write skew; serialization errors when updating modified rows |
| **MySQL/InnoDB** | Yes | MVCC consistent read; locking reads use locks | Consistent read has a stable read view; locking reads may use next-key/gap locks | Distinguish consistent reads from FOR UPDATE/FOR SHARE; indexes and gap locks |
| **SQL Server** | Yes | Shared locks held until transaction end | Can occur; SERIALIZABLE uses appropriate key-range locks | RCSI and SNAPSHOT are separate row-versioning options |
| **Oracle Database** | No REPEATABLE READ name in standard isolation set | Statement-level READ COMMITTED; transaction-level SERIALIZABLE/READ ONLY | READ COMMITTED can see statement-level changes; SERIALIZABLE uses transaction snapshot | Map repeatable-read goal to a supported transaction mode |

Do not read the "Phantoms" column in isolation from the query type. In InnoDB, consistent read and locking read outcomes differ; in SQL Server, predicates, indexes, and key-range locks affect phantoms; in PostgreSQL, a fixed snapshot yields behavior different from the classic locking model.

## 9. JDBC: An Isolation Level Name Is Not an Absolute Uniform Contract

JDBC provides standard constants:

~~~java
Connection.TRANSACTION_READ_UNCOMMITTED
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
~~~

An application can request:

~~~java
connection.setTransactionIsolation(
    Connection.TRANSACTION_REPEATABLE_READ
);
~~~

Before using it, verify:
- Whether the driver supports this level.
- Whether the DBMS supports the corresponding name/level.
- Which DBMS feature the driver maps the JDBC level to.
- Whether configuration occurs before the transaction begins.
- Whether a framework transaction manager owns the connection.
- Whether errors or transaction boundary changes occur when requesting an unsupported level.

DatabaseMetaData can provide information about supported isolation levels:

~~~java
DatabaseMetaData metadata = connection.getMetaData();

boolean supportsRepeatableRead =
    metadata.supportsTransactionIsolationLevel(
        Connection.TRANSACTION_REPEATABLE_READ
    );
~~~

This indicates support capability, not a complete specification of every phenomenon and algorithm. If you need a guarantee like "same snapshot across the whole transaction" or "prevent phantoms on this predicate", write integration tests against the actual DBMS and read the official documentation.

### Distinguishing Serialization Errors from Deadlocks

A transaction can fail due to:
- Serialization conflict.
- Deadlock.
- Lock wait timeout.
- Optimistic locking/version check.
- Constraint violation.
- Connection loss or client-side timeout.

Not every error should be retried the same way. For example, a serialization failure usually requires re-running the **entire transaction** so all reads and business decisions are evaluated from a new snapshot. Constraint violations caused by invalid input data generally should not be retried indefinitely.

## 10. Spring: Declaring Isolation Requires Checking Propagation

Spring allows declaring:

~~~java
@Transactional(isolation = Isolation.REPEATABLE_READ)
public Report loadReport() {
    // Reads must participate in the same managed transaction.
    return reportRepository.load();
}
~~~

However, when the method is called inside an existing transaction with REQUIRED propagation, the inner method typically joins the outer transaction. The existing transaction's isolation takes effect; declaring REPEATABLE_READ inside does not create a new snapshot or override the running isolation level.

A few notes:
- The call must actually pass through the transaction proxy/interceptor.
- Repositories must share the same transaction manager and enlisted resources.
- If there are multiple datasources, a single annotation does not create a distributed transaction.
- REQUIRES_NEW can start an independent transaction, but consumes an extra connection and changes commit boundaries.
- Read-only does not replace isolation.
- Long transactions holding snapshots or locks for extended periods can degrade performance.

## 11. Which Level to Choose for Each Need?

| Need | Option to Evaluate | Caveats |
| --- | --- | --- |
| Only need each statement to read committed data | READ COMMITTED | Multiple SELECTs may see different points in time |
| Re-reading the same row / reading multiple parts in one snapshot | REPEATABLE READ or appropriate snapshot transaction | Mechanism and phantom behavior vary by DBMS |
| Only need to lock read rows so they cannot be modified | Locking REPEATABLE READ on supporting systems | Can cause blocking; not guaranteed to prevent phantoms |
| Prevent phantoms on a predicate | SERIALIZABLE or appropriate range locking | Depends on indexes, DBMS, and execution plan |
| Protect cross-row invariants against write skew | SERIALIZABLE, shared locks, or data constraints | Pure snapshot isolation may be insufficient |
| Long read reports accepting data as of a point in time | Snapshot/READ ONLY transaction | Holding snapshots long incurs version retention costs |
| Application must run across multiple DBMSs | Abstract by semantic requirements and test each DB | Do not merely map a JDBC enum by name |

Do not escalate every transaction to SERIALIZABLE just to avoid one reporting bug. Identify the consistency scope genuinely required, then choose the mechanism and measure its cost.

## 12. How to Verify Differences on Target DBMSs

When in doubt across DBMSs, open two sessions and execute a controlled schedule:

1. Create two rows A, B and record initial values.
2. Open T2 at REPEATABLE READ.
3. Have T2 read A or run an initial predicate query.
4. In T1, modify or insert related data and COMMIT.
5. Have T2 re-read the same row or re-run the predicate.
6. Observe values, wait times, and errors.
7. Repeat with ordinary SELECT, SELECT FOR UPDATE/FOR SHARE, and SERIALIZABLE if supported by the DBMS.
8. Reset data between runs so results do not depend on prior attempts.

When comparing, record the DBMS version, storage engine, isolation level, autocommit, indexes, row-versioning configuration, driver, and transaction manager. Do not use H2 or an in-memory mock database as sole proof of PostgreSQL/MySQL/SQL Server/Oracle behavior when verifying production semantics.

### Basic Phantom Scenario

~~~sql
-- T2: open REPEATABLE READ transaction and query
SELECT order_id
FROM orders
WHERE status = 'PENDING';

-- T1: another session
INSERT INTO orders(order_id, status)
VALUES (9001, 'PENDING');
COMMIT;

-- T2: re-query the same predicate
SELECT order_id
FROM orders
WHERE status = 'PENDING';
~~~

If row 9001 appears on the second read, that implementation/read type permits phantoms in this scenario. If it does not appear, understand why: fixed snapshot, key-range lock, predicate lock, or another reason. Observing a single trial is not enough to deduce the full semantics of an isolation level.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "REPEATABLE READ is the same across all DBMSs." | The level name may appear the same, but implementation, phantoms, and write skew differ |
| "No non-repeatable reads means it is serializable." | No. Write skew can still happen under snapshot isolation |
| "REPEATABLE READ always locks rows." | MVCC can allow reading older versions without locking readers/writers in the traditional locking sense |
| "REPEATABLE READ always prevents phantoms." | Classic SQL allows phantoms; some implementations are stronger, others need SERIALIZABLE/range locking |
| "READ COMMITTED prevents dirty reads, so multi-statement reports are always consistent." | Statements may use different snapshots |
| "JDBC setTransactionIsolation guarantees identical semantics across all drivers." | JDBC provides an abstraction level; verify mapping and support of the driver/DBMS |
| "An inner Spring annotation always overrides the outer transaction." | REQUIRED typically joins the existing transaction; inner attributes may not take new effect |
| "Retrying only the failed SQL statement is enough." | Serialization failures usually require retrying the entire transaction and related read logic |
| "A stale snapshot is always a bug." | A stale snapshot is intentional for consistent reads; evaluate business freshness requirements |

## 14. Self-Check

**Question 1.** T2 reads A=600 in a REPEATABLE READ transaction. T1 commits A=500. T2 reads A again. What can happen?

**Answer:** In PostgreSQL snapshot-based and MySQL/InnoDB consistent reads via read views, T2 typically continues seeing the old version 600. With SQL Server's locking REPEATABLE READ, T1 may have to wait due to T2's shared lock.

**Question 2.** Does REPEATABLE READ always prevent phantoms?

**Answer:** One cannot conclude from the name alone. PostgreSQL transaction snapshots prevent rows committed after the snapshot from appearing in ordinary SELECTs; SQL Server locking REPEATABLE READ can permit phantoms; InnoDB requires distinguishing consistent reads from locking reads and next-key locks.

**Question 3.** Does PostgreSQL REPEATABLE READ protect all rules involving multiple rows?

**Answer:** No. Write skew can still occur. SERIALIZABLE or appropriate constraints/locks may be required.

**Question 4.** In MySQL/InnoDB, do ordinary SELECT and SELECT FOR UPDATE necessarily read from the same read view?

**Answer:** No. Ordinary SELECT is a consistent read, whereas FOR UPDATE is a locking/current read with different semantics.

**Question 5.** In SQL Server, if you want to protect a query range against phantoms in the locking model, which level should be evaluated?

**Answer:** SERIALIZABLE with key-range locks when the predicate/indexes and execution plan allow protecting the corresponding range.

**Question 6.** Oracle does not provide a level named REPEATABLE READ like PostgreSQL. What should you do when porting an application?

**Answer:** Identify the actual requirement (re-reading the same snapshot, preventing write skew, read-only vs. updating), map it to READ ONLY or SERIALIZABLE as appropriate, and then test on Oracle.

## 15. Key Takeaways

REPEATABLE READ is a useful isolation choice when reads within the same transaction must remain stable. However, **the level of stability provided depends on the DBMS mechanism**: snapshots can hold a view until transaction end; locks can prevent modifying already-read rows without necessarily preventing new rows from appearing; locking reads and consistent reads can differ within the same product.

When designing or migrating between DBMSs, do not just ask "Does the DB have REPEATABLE READ?". Ask explicitly:
- Do SELECTs within the same transaction use the same snapshot?
- Can queries observe phantoms?
- Can read skew or write skew occur?
- Will updates on already-modified rows wait, be rejected, or be handled some other way?
- Which error types must the application retry, and at the statement level or entire-transaction level?

**The answers to these questions, verified against the actual DBMS and version, are the true basis for choosing the right isolation level.**
