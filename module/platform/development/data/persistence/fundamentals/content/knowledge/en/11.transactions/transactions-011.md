# Distinguishing Read-Only Transactions from Actual Storage Guarantees

## 1. The Problem: Does Read-Only Mean Data Is Always Consistent and Fresh?

A Java API uses a read-only transaction to fetch balances, reports, order lists, or user profiles. A developer may mark `readOnly = true` and expect three things:

1. The transaction is forbidden from modifying data.
2. Multiple queries inside the transaction observe the same state.
3. Returned results are always the latest data just written.

These three are **three different guarantees**. Depending on the driver, transaction manager, DBMS, isolation level, replica topology, and connection configuration, **none of them automatically implies the other two**.

This lesson belongs to the **Transactions** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Within Java persistence design, we need to distinguish an *application's read-only intent* from the actual guarantees provided by the storage system regarding operation restrictions, snapshots, freshness, concurrency, availability, and durability.

## 2. What Is a Read-Only Transaction Actually?

A **read-only transaction** is a transaction declared or used with the intent of reading data without modifying business data state within the specified scope.

At the protocol level, it is still a **transaction**: it has a start point, an observation boundary, an end via commit/rollback, and can hold resources while running. The absence of `INSERT`, `UPDATE`, or `DELETE` issued by application code **does not mean** the DB enforces a write ban across every execution path.

There are at least four ways the phrase "read-only" is used:

| Usage | What It Actually Says | What Is Not Guaranteed |
| --- | --- | --- |
| Function only runs `SELECT` | By design, the code does not actively issue write DML | DB does not automatically block SQL functions, triggers, or other paths with side effects |
| JDBC `Connection.setReadOnly(true)` | Application hints to driver/DB that the connection is intended for reading | Not a security mechanism or universal proof that all writes are blocked |
| SQL `BEGIN ... READ ONLY` or `SET TRANSACTION READ ONLY` | Asks the DBMS to enforce read-only rules per DBMS semantics | Does not imply a stable snapshot, reading latest data, or granting access permissions |
| Connecting to a read replica | Reading from a node not typically used for direct writes | Replica may lag behind primary data source; failover policies must also be considered |

**Distinguish two boundaries:** (a) *application intent* at the service/repository layer and (b) *enforcement at storage*. When a requirement truly needs write prevention, verify whether the DBMS supports an enforced read-only mode and configure DB account privileges under least privilege. `setReadOnly(true)` alone does not replace access permissions.

For SQL commands, details also depend on the DBMS: some allow certain operations involving temporary tables, and engines classify function calls, DDL, or locks differently. Do not infer a universal rule for all databases solely from the `READ ONLY` keyword.

## 3. Separating the Guarantees to Ask About

A read-only transaction can be evaluated along the following dimensions:

| Guarantee | Question to Answer | Primary Determining Source |
| --- | --- | --- |
| **Write prohibition** | Does the DB reject modifications to protected data? | DB privileges, transaction mode, SQL execution mechanics |
| **Isolation** | How can the transaction observe concurrent changes? | Isolation level and specific DBMS semantics |
| **Consistent snapshot** | Do two queries observe the same logical version of data? | MVCC, snapshot transactions, and query structure |
| **Freshness** | Does the result include records committed at the source? | Read target, replication lag, synchronization rules |
| **Read-your-writes** | After a user writes successfully, does the next read see that change? | Session routing, commit version, primary/replica |
| **Linearizability** (real-time order) | Does a read starting after a write completed reflect that write per published bounds? | Read/write protocols and storage coordination mechanisms |
| **Durability** | Is confirmed written data retained per guarantees when failures occur? | Write logs, sync settings, backups, and failover policy |

For example: a transaction may **perform no writes** and have a **stable snapshot**, yet that snapshot was read from a replica lagging by two seconds. It is *internally* consistent while failing *freshness* requirements. Conversely, a transaction reading from the primary may see newly committed data between two `SELECT` statements if the isolation level allows, even though it writes nothing itself.

In ACID, **Atomicity** and **Durability** are usually discussed for writes; a read-only transaction is still affected by **Isolation**. The **Consistency** letter in ACID refers to preserving data constraints across committed states, not "every read result is the newest" or "every replica syncs instantaneously."

## 4. Two SELECTs in One Read-Only Transaction Can Still Disagree

Suppose the system has an accounts table where the total balance of two accounts is always 200 units. A transaction transferring 50 units from account A to B executes both updates and commits atomically:

| Time | A | B | Total |
| --- | ---: | ---: | ---: |
| Before transfer | 100 | 100 | 200 |
| After transfer | 50 | 150 | 200 |

A report-reading transaction runs two separate queries. In an MVCC DBMS at **READ COMMITTED** with statement-level snapshots (such as PostgreSQL), the execution schedule can be:

```mermaid
sequenceDiagram
    participant R as Read transaction
    participant DB as Database
    participant W as Transfer transaction
    R->>DB: BEGIN READ ONLY, READ COMMITTED
    R->>DB: SELECT balance WHERE id = 'A'
    DB-->>R: A = 100
    W->>DB: BEGIN
    W->>DB: UPDATE A = 50; UPDATE B = 150
    W->>DB: COMMIT
    R->>DB: SELECT balance WHERE id = 'B'
    DB-->>R: B = 150
    Note over R: Sum of both results = 250 (phantom total)
    R->>DB: COMMIT
```

No committed point in time ever had a sum of 250. Each `SELECT` read valid data from *its own statement's* snapshot, yet combining two statements from two different points in time produced a report matching no single state.

**The cause is isolation level and snapshot scope**, not whether the transaction wrote data or not. To obtain a consistent report, you can:

- Use a single aggregate query `SELECT SUM(balance) FROM accounts WHERE ...` so values are computed in the **same statement** when the DBMS supports statement-level consistent snapshots.
- Use a transaction with a **shared snapshot** across multiple queries, such as `REPEATABLE READ` in PostgreSQL. Verify exact DBMS semantics, since identically named isolation levels do not behave identically across all engines.
- Use **SERIALIZABLE** isolation when results must be proven equivalent to a serial transaction order, handling conflicts/retries as required by the DBMS.

Never conclude "`REPEATABLE READ` everywhere guarantees all queries share one snapshot" or "`SERIALIZABLE` always returns the newest state as of response time." Those claims go beyond general guarantees unless you know the DBMS and read protocol.

## 5. Snapshots, Isolation Levels, and Consistency Types

### READ COMMITTED

This isolation level prevents reading uncommitted data per the standard definition. However, **non-repeatable reads** and **phantoms** can occur depending on the system. In PostgreSQL, each normal `SELECT` statement sees a snapshot of transactions committed when the statement starts; thus two `SELECT`s in the same transaction can observe two different versions.

### REPEATABLE READ and Snapshot Isolation

In MVCC systems, a transaction can read from a fixed snapshot, keeping queries consistent with the same data point. In PostgreSQL, `REPEATABLE READ` uses a stable snapshot for queries within the transaction. In other DBMSs, however, `REPEATABLE READ` semantics, locking reads, and snapshot consistency must be verified against the engine.

A consistent snapshot **does not require** it to be the latest state. A report that started before a new write may continue seeing pre-write data until it finishes, which is completely faithful to the chosen snapshot.

### SERIALIZABLE

**Serializability** guarantees that transaction outcomes can be explained as if they ran in some serial order. It is stronger than merely holding a snapshot fixed when concurrent write transactions exist, though it typically introduces the requirement to handle serialization errors and retry the entire transaction.

**Strict serializability** adds the requirement of respecting real-time ordering between completed transactions and transactions starting afterward. Thus a schedule can be serializable without meeting real-time constraints required for a "read immediately after confirmation" API.

### A Read-Only Transaction Can Still Need Strong Isolation

Reading solely for **informational display** may tolerate lag or an older snapshot. Conversely, reading to generate **reconciliation reports**, verify cross-table relationships, produce audit evidence, or make binding decisions may require a transaction snapshot or serializability.

Even so, **checking a condition in a read transaction and closing it before writing does not protect business invariants**. If two requests both read "one seat remaining" and then write in two separate transactions, both may believe they are allowed to book. To prevent contention bugs, the **check-and-write** step must be atomic via constraints, conditional updates, locks, or sufficiently isolated transactions on the authoritative source.

## 6. SQL Illustration: Changing Read Mode Does Not Change All Guarantees

The examples below use **PostgreSQL** to illustrate syntax and semantics cleanly. This SQL cannot be copied verbatim to every DBMS.

**Read-only, READ COMMITTED:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED READ ONLY;

SELECT balance FROM accounts WHERE id = 'A';
SELECT balance FROM accounts WHERE id = 'B';

COMMIT;
```

The database restricts data modification per PostgreSQL's `READ ONLY` mode. Yet the two `SELECT` statements can still observe different snapshots if another transaction commits in between.

**Read-only, stable snapshot in PostgreSQL:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT balance FROM accounts WHERE id = 'A';
SELECT balance FROM accounts WHERE id = 'B';

COMMIT;
```

In this case, normal reads share one transaction snapshot, avoiding the error of summing balances from two points in time as in the prior example. The snapshot can still be older than writes completed after the snapshot formed.

**Long report needing serializable guarantees in PostgreSQL:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE;

SELECT region, SUM(amount)
FROM ledger_entries
GROUP BY region;

COMMIT;
```

In PostgreSQL, the `SERIALIZABLE READ ONLY DEFERRABLE` combination lets the read transaction wait until a safe snapshot is available before executing. This helps some long read-only reports by reducing the risk of restarting due to serialization conflicts; in exchange, starting the read may wait. `DEFERRABLE` has specific meaning in that supported combination, not as a standalone option guaranteeing correctness in all modes.

## 7. JDBC: Placing Read-Only Intent and Transaction Boundaries Properly

In Java, `Connection.setReadOnly(true)` is usually called before starting a transaction. Per the JDBC contract, this is a **hint** for the driver and DB to optimize access when the connection is in read-only mode; it **must not be used as an authorization barrier**. Some drivers/DBMSs enforce it more strictly, yet application code cannot assume that without testing.

Example reading two balances using one connection and one transaction:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class BalanceReportRepository {
    private final DataSource dataSource;

    public BalanceReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record Balances(BigDecimal accountA, BigDecimal accountB) {
        public BigDecimal total() {
            return accountA.add(accountB);
        }
    }

    public Balances loadConsistentBalances() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Configure before starting the transaction.
            connection.setReadOnly(true);
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
            connection.setAutoCommit(false);

            try {
                BigDecimal a = getBalance(connection, "A");
                BigDecimal b = getBalance(connection, "B");
                connection.commit();
                return new Balances(a, b);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static BigDecimal getBalance(Connection connection, String id)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "SELECT balance FROM accounts WHERE id = ?")) {
            statement.setString(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Account not found: " + id);
                }
                return rows.getBigDecimal(1);
            }
        }
    }
}
```

The example has assumptions that must be verified in a real environment:

1. The driver supports `TRANSACTION_REPEATABLE_READ` and the DBMS executes the appropriate read semantics. Otherwise, requesting that isolation level may fail or behave differently from expectations.
2. **Both queries must use the same connection and the same transaction.** Calling two repositories using independent connections does not create a shared snapshot.
3. `dataSource` points to a data source meeting freshness requirements. Using `REPEATABLE READ` on a lagging replica only keeps the **replica's stale state** stable.
4. When using a pool, verify how connections are reset to their initial configuration (read-only, isolation, autocommit). The example relies on connection closing being handled properly by the pool; never assume all pools share the same reset policy.
5. If queries run long, configure appropriate timeouts. An open transaction can hold snapshots, memory, locks, or impede old-version cleanup in MVCC DBMSs.

Note: `connection.commit()` is how a transaction finishes even when read-only; it does not mean the transaction wrote data. If the DBMS must **reject write statements**, additionally configure the transaction mode and DB privileges rather than merely calling `setReadOnly(true)`.

### With Spring Framework

Common code:

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.REPEATABLE_READ
)
public BalanceReport loadReport() {
    return reportRepository.loadReport();
}
```

`@Transactional(readOnly = true)` expresses intent and can be used by the transaction manager or ORM to optimize, such as adjusting flush behavior. **It does not prove every write statement will be rejected by the DB**, nor does it guarantee reading the newest data or routing connections to a replica. Effectiveness depends on transaction manager, ORM, driver, and database configuration.

With Spring-managed transactions, repository operations must actually participate in that managed transaction. Internal method calls bypassing the proxy in certain Spring configurations can prevent the annotation from taking effect as intended. If strong isolation is needed, verify actual SQL/transactions and run concurrency tests on the target DBMS.

## 8. Read-Only Transactions on a Replica Can Read Stale Data

Suppose a user updates their shipping address; the application writes to the primary and receives commit confirmation. Then the confirmation page reads from a replica:

```mermaid
sequenceDiagram
    participant U as User
    participant P as Primary
    participant R as Read replica
    U->>P: Update new address
    P->>P: COMMIT version v18
    P-->>U: Updated
    Note over P,R: Replica is at version v17
    U->>R: Read address (read-only transaction)
    R-->>U: Old address (v17)
    P-->>R: Replicate and apply v18
    U->>R: Next read
    R-->>U: New address (v18)
```

The read transaction on the replica can completely obey `READ ONLY` and return a consistent snapshot of **version v17**. Yet the "read-your-writes" experience is violated on the first read. From `readOnly = true`, you cannot deduce synchronization policies across nodes.

Options depending on product requirements:

- **Read from primary** immediately after writes for screens needing confirmation of results, provided the primary read path meets required guarantees.
- **Carry a version token or commit position**; serve from a replica only once it has applied at least that version, if supported by the storage system. Define timeouts and fallbacks when replicas lag behind.
- **Accept stale reads** for catalogs, analytics, or delay-tolerant content; show last-updated timestamps and monitor replication lag.
- **Session consistency** for users moving across replicas, so subsequent reads do not move backward to an older version than already observed.

Never assume "reading from primary" or "quorum read" equals linearizability across all products. Inspect guarantees and configurations of the specific technology, including primary failover scenarios.

### Snapshot Consistency Does Not Equal Freshness

To clarify, consider three cases:

| Case | Can Share Snapshot? | Can Be Latest? | Assessment |
| --- | --- | --- | --- |
| Two `SELECT`s on primary under READ COMMITTED | Not guaranteed: snapshots can differ per statement | Each statement can see commits prior to its start time | Suits simple reads; insufficient for combining multi-statement reports |
| One REPEATABLE READ transaction on primary | Yes, per DBMS supporting snapshot transactions | Not necessarily: snapshot may form before newer writes | Suits reports needing unified state; watch snapshot age |
| One REPEATABLE READ transaction on a lagging replica | Can have stable internal snapshot | May miss commits already completed on primary | Suits lag-tolerant cases; insufficient for read-your-writes without extra mechanisms |

## 9. Read-Only Does Not Mean Free, Lock-Free, or Always Safe

- **Resources:** a long read-only transaction can hold an old snapshot, causing the DBMS to delay data-version cleanup, increasing storage pressure or impacting vacuum. On lock-based engines, read queries may hold shared or range locks depending on DBMS and SQL.
- **Performance:** `readOnly` does not make queries fast automatically. Performance depends on indexes, execution plans, scanned data volume, connections, I/O, caching, and system load. A read query can overload a system even without writing.
- **Security:** marking a service read-only does not replace least-privilege `SELECT` permissions, account separation, restricting sensitive tables, RLS when needed, or query parameterization.
- **Side effects:** a Java method annotated read-only can still call HTTP APIs, emit events, or mutate caches outside the DB. DB transactions do not automatically roll back those effects.
- **Errors and availability:** replicas can drop out, queries can be canceled, time out, or fail over. Retrying a read is usually easier than retrying a write, yet consistency between the read and any action depending on its result still requires care.
- **Durability:** a read-only transaction does not prove a prior commit was durably replicated across all nodes. Write durability, RPO, and failover policy are separate guarantees.

An important case: reading a credit limit and answering "payment possible" is only valid at read time. If the system intends to **reserve the limit**, the decision and reservation write must happen in one concurrency-controlled transaction. Changing `readOnly` to `false` on the service is **not enough** if check-and-write remain two non-atomic steps.

## 10. Choosing Guarantees by Business Goal

| Requirement | Use a Read-Only Transaction? | Additional Guarantees and Techniques to Consider |
| --- | --- | --- |
| Browse product catalog | Yes; typically one or a few independent queries | Tolerance for lag, cache/replica lag, resource limits |
| Order detail page right after placement | Yes when only reading, though choose read source carefully | Read-your-writes, primary routing, or waiting for replica catch-up |
| Multi-query reconciliation report | Yes | Shared snapshot, shortest possible transaction, sometimes serializable |
| Reading data to update balances or reserve slots | Read-only is insufficient to decide and commit changes | Constraints, conditional updates, locks, or sufficiently isolated write transactions |
| Report from a replica as of a data point | Yes | Watermark/version or timestamp, snapshot and sync-scope guarantees |
| Checking recently revoked permissions | May involve read queries | Freshness and policy security needs; avoid sources stale beyond budget |

Before picking configurations, write out two separate contracts:

1. **Transaction contract:** are writes permitted; must multiple statements read the same snapshot; which isolation level and error handling are required?
2. **Data contract:** which node is read; must prior writes be visible, real-time order preserved, or what maximum staleness is tolerated?

Then verify those contracts against the deployed database, driver, and framework rather than inferring from annotation names or isolation level names.

## 11. Testing Actual Guarantees

A good test must give expected behavior a chance to be **disproved**, not merely confirm that a `SELECT` query returns rows.

**Testing write prohibition:** start a transaction configured as read-only, attempt DML on a test table, and observe whether the DB rejects it at the statement or at commit. Also verify DB account permissions. If calling `setReadOnly(true)` still lets the driver write, document that configuration result rather than treating API names as proof writes are blocked.

**Testing snapshots:** have a transaction read A then B; between the two `SELECT`s, let another transaction atomically transfer funds from A to B. Run separately under `READ COMMITTED` and the target snapshot level, observing whether the report sees two mismatched versions. Use explicit synchronization barriers in tests to force concurrent interleaving deterministically.

**Testing freshness:** after committing on primary, read immediately from each replica; measure elapsed time until the new version appears and verify read-your-writes for user sessions. Test replica switching, high lag, and failover scenarios.

**Testing load and resources:** measure transaction duration, snapshot/lock wait times, query latency, replication lag, timeout events, and growth of old row versions in MVCC DBMSs. Configure timeouts and page sizes to prevent unnecessarily long read transactions.

No single test proves every form of consistency; tie each test to one specific promise, such as "two balance reads in the report use the same snapshot" or "the user always sees the version they just updated."

## 12. Self-Check Scenarios

**Question 1.** A Spring service uses `@Transactional(readOnly = true)`. Inside the same method, it reads the order count at the start and end of a short interval. The results differ even though the method issues no write statements. Is that necessarily a bug in the annotation?

**Question 2.** A query on a replica at `REPEATABLE READ` returns an old order status while the primary has confirmed order completion. Does that read transaction necessarily violate snapshot consistency? Which guarantee is the user missing?

**Question 3.** A team wants to prevent all writes on a dedicated reporting connection. Is calling `setReadOnly(true)` alone enough? What extra protections should be added?

**Question 4.** Two requests both run read-only transactions to check "one ticket left," then each runs a write transaction creating a ticket. Both succeed and total tickets exceed the limit. Why didn't read-only configuration prevent the bug?

**Suggested answers:**

1. No. The isolation level may allow `SELECT` statements to see different snapshots; verify the transaction manager, actual connection, and DBMS semantics.
2. Not necessarily; the replica's snapshot can be internally consistent yet stale. Read-your-writes or stronger freshness guarantees are needed.
3. Not enough as a general guarantee. Restrictive DB privileges, enforced SQL read-only mode if supported, and testing on the target DBMS/driver are needed.
4. Read-only governs read behavior only; checking and booking were split into separate transactions, leaving a race between check time and write time. Protect invariants at write time via constraints, conditional updates, or sufficiently isolated transactions.

## Conclusion

A **read-only transaction** expresses intent or operation limits for a transaction. **Isolation level and snapshots** determine whether that transaction combines read results from a single logical state. **Read paths and synchronization mechanisms** determine how fresh returned data is. **DB privileges and execution modes** determine whether writes are actually blocked. When building persistence boundaries in Java, verify each guarantee individually against your actual driver, framework, and storage system; only then does the `readOnly` label have concrete meaning for business requirements.
