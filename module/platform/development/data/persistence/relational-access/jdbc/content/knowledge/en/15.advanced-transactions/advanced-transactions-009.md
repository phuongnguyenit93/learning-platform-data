# Distinguishing Single-Connection Transactions from Changes Across Multiple Data Sources

In JDBC, a **local transaction** is normally tied to **one `java.sql.Connection` connection** to a single transaction-supporting database resource. If an application uses a `DataSource` to open two connections, calling `commit()` on the first connection does **not** simultaneously confirm changes on the second connection. This distinction determines how far an application can guarantee "all succeed together or all fail together."

This lesson belongs to the **Advanced Transactions** chapter of JDBC, focusing on identifying transaction boundaries, coordinating CRUD with `PreparedStatement`, managing `Connection`s from a `DataSource`, error handling, and choosing mechanisms when a business operation modifies data across **multiple sources**. It also lays the foundation for understanding why distributed transactions, `XA`, `JTA`, *sagas*, and *transactional outbox* solve different needs.

## 1. Starting from the Meaning of a Transaction

Suppose a user transfers 250,000 VND from account A to account B. The business operation has two mandatory changes:

1. Deduct 250,000 VND from account A.
2. Add 250,000 VND to account B.

If both accounts reside in the same database and are updated using **the same `Connection`**, we can run two `UPDATE` statements in one transaction:

```text
Single Connection
  ├── setAutoCommit(false)
  ├── UPDATE account A: deduct funds
  ├── UPDATE account B: add funds
  └── commit()           ← confirms both UPDATEs
      or rollback()      ← asks to discard both unconfirmed UPDATEs
```

This approach can provide atomicity for both operations, **provided** the tables/engine support transactions and the application does not insert an operation causing an implicit commit. By itself, `commit()` only confirms the transaction on the connection it was called on; it does not "know" what other resources belong to the application's overall business flow.

If A is in source DB X and B is in source DB Y, we have two local transactions:

```text
DataSource X                              DataSource Y
    │                                         │
Connection X                               Connection Y
    │                                         │
UPDATE account A                          UPDATE account B
    │                                         │
commit X                                  commit Y
    └──── no shared atomicity guarantee ──────┘
```

Putting both lines in the same Java method, the same `try` block, or the same execution thread **does not create a shared transaction** between them.

## 2. Three Commonly Confused Concepts: DataSource, Connection, and Data Resource

| Concept | Role in JDBC | Relation to transaction boundaries |
|---|---|---|
| `DataSource` | Supplies connections; may be configured with a connection pool. | Not a transaction itself. Calling `getConnection()` multiple times usually yields independent connection sessions. |
| `Connection` | JDBC object executing SQL statements and controlling `setAutoCommit`, `commit`, `rollback`. | The object controlling one local transaction against the corresponding DB resource. |
| Database / transactional resource | The DBMS and actual data being updated. | Defines ACID capabilities, isolation, locks, recovery mechanisms, and distributed transaction support. |
| `PreparedStatement` | Executes parameterized SQL on the `Connection` that created it. | Participates in that exact connection's transaction; has no separate transaction. |
| Connection pool | Allocates and reclaims connections for reuse. | Does not merge separately borrowed connections into one transaction. |

There are two critical traps:

**Same `DataSource` does not imply same transaction.**

```java
Connection c1 = dataSource.getConnection();
Connection c2 = dataSource.getConnection();

// c1 and c2 have independent transaction lifecycles.
// c1.commit() does not confirm statements executed through c2.
```

Two borrows may point to the same server, the same database name, and the same login account, yet each connection's transaction remains independent. With a pool, `Connection` may be a proxy representing a physical session; transaction rules still follow the borrowed connection and any transaction manager in place.

**Two `DataSource`s do not necessarily mean two different databases.** They can be configured for the same DB while producing separate connections, so calling `commit()` once still won't handle both. Conversely, a single `Connection` can sometimes access multiple schemas or catalogs, or even multiple databases via DBMS-specific mechanisms; whether those changes share one atomic transaction must be checked against **DBMS/driver** capabilities, not inferred from schema or database names.

## 3. Local Transactions: Multiple Operations, One Connection

### Illustrative Schema

Suppose both accounts live in the same relational database, where the `account` table uses a transaction-supporting engine:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL CHECK (balance >= 0)
);
```

`CHECK` constraints and decimal handling can differ across DBMSs; adjust DDL for your database. Here `DECIMAL(19, 2)` avoids floating-point numbers for money.

We update balances using parameterized SQL:

```sql
UPDATE account
SET balance = balance - ?
WHERE id = ? AND balance >= ?;

UPDATE account
SET balance = balance + ?
WHERE id = ?;
```

The condition `balance >= ?` prevents overdrawing the current balance directly inside the update. Checking affected row counts is part of business logic: if the source account is missing, funds are insufficient, or the target account is missing, do not commit the transaction.

### Complete JDBC Code

Example using an application-configured `DataSource` and two `executeUpdate()` calls on **the same `Connection`**:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountTransfer {
    private AccountTransfer() {
    }

    public static void transfer(
            DataSource dataSource,
            long sourceId,
            long targetId,
            BigDecimal amount
    ) throws SQLException {
        if (sourceId == targetId) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must differ");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Transfer amount must be greater than 0");
        }

        // Do not silently round the requested amount.
        BigDecimal exactAmount =
                amount.setScale(2, RoundingMode.UNNECESSARY);

        String debitSql = "UPDATE account SET balance = balance - ? "
                + "WHERE id = ? AND balance >= ?";
        String creditSql = "UPDATE account SET balance = balance + ? "
                + "WHERE id = ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql);
                     PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {

                    debit.setBigDecimal(1, exactAmount);
                    debit.setLong(2, sourceId);
                    debit.setBigDecimal(3, exactAmount);
                    if (debit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source account missing or insufficient funds");
                    }

                    credit.setBigDecimal(1, exactAmount);
                    credit.setLong(2, targetId);
                    if (credit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Destination account not found");
                    }
                }

                // Only one point confirming both changes.
                connection.commit();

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
}
```

**Explanation of each boundary:**

1. `dataSource.getConnection()` acquires one connection to carry out the **entire** operation.
2. `setAutoCommit(false)` lets the application decide when to end the transaction. If default auto-commit remained active, the debit statement could commit before the credit statement failed.
3. Both `PreparedStatement`s receive the same `connection` variable. Each SQL statement executes in that connection's active transaction.
4. Only after both statements report exactly one affected row does the application call `connection.commit()`.
5. If either statement fails, `rollback()` is called to ask the DBMS to discard uncommitted changes.
6. `try-with-resources` closes statements and connection; closing a connection **does not replace** an explicit commit/rollback call.

This illustrates transaction mechanics, not the full logic of a transfer system: a real system may require ledgers, transfer-request ID keys, auditing, limits, and procedures for handling uncertain `commit()` outcomes. Using a local transaction also does not eliminate deadlocks or serialization errors when multiple transactions contend on the same accounts. Applications must have a retry policy for the **entire transaction** on DBMS-retryable errors and avoid resending side-effectful requests when commit outcome is uncertain.

### Designing DAOs to Avoid Accidentally Opening Extra Connections

A clean structure lets the business layer own the transaction and pass the same `Connection` down to DAO methods:

```java
// In the service layer:
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        accountDao.debit(connection, sourceId, amount);
        accountDao.credit(connection, targetId, amount);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

`accountDao.debit(...)` and `accountDao.credit(...)` are application-defined methods, not built-in JDBC APIs. Each method must execute SQL through the **passed-in connection**, never calling `dataSource.getConnection()` to start a new transaction.

## 4. When Changes Span Two Independent Data Sources

Suppose a store records orders in database `sales_db` and deducts stock in database `inventory_db`. The two sources use two `DataSource`s:

- `salesDataSource` to insert orders.
- `inventoryDataSource` to deduct inventory.

Each source yields a separate `Connection`. Suppose we turn off auto-commit on both, run the SQL successfully, and then commit each connection.

**The snippet below is a warning example, not a solution guaranteeing cross-DB atomicity:**

```java
// orderConnection and stockConnection are open, both SQLs ran.
// Both connections are in setAutoCommit(false) mode.

orderConnection.commit(); // May already have committed in sales_db.
stockConnection.commit(); // If an error happens here, sales_db is still modified.
```

Once `orderConnection.commit()` succeeds, calling `orderConnection.rollback()` afterward **cannot undo** the confirmed order transaction. Even if you reverse the commit order, a gap still exists between the two calls; it only changes which source is at risk of committing first.

| Timing of failure | Possible state | Impact |
|---|---|---|
| Before either source commits | If both connections remain usable, you can attempt to roll back each local transaction. | Usually avoids partial changes, though rollback itself can fail. |
| After committing source A, before committing source B | A is confirmed; B is unconfirmed or will roll back. | Data can diverge: order exists without deducted inventory. |
| When source B reports a commit error | A is confirmed; B's commit outcome may be unknown if communication dropped. | Cannot conclude with certainty whether B committed based solely on the exception. |
| After both commits succeed | Both sources reported confirmation. | Does not mean the two commits occurred as a single atomic operation while in progress. |

**Two separate transactions do not automatically become one distributed transaction.** Placing them in one Java method, running on the same thread, same HTTP request, or managing both via `try-with-resources` does not eliminate the gap between the two `commit()` calls.

### `rollback()` and `Savepoint` Share Similar Limits

`connection.rollback()` and `connection.rollback(savepoint)` apply only to **that connection's transaction**. A `Savepoint` on connection A does not mark state on connection B; you cannot create a shared savepoint across two `DataSource`s with local JDBC APIs.

Closing both connections is not a coordination mechanism either: behavior when closing a connection with an active transaction varies by driver/pool. Every transaction must be ended explicitly when possible, leaving cross-resource transactions to higher-level coordination mechanisms.

## 5. Distinguishing "Two Connections" from "Two Resources"

To choose the right architecture, look at **who actually holds authority to confirm data**:

| Scenario | Can a single local JDBC transaction guarantee it? | How to think about it |
|---|---|---|
| Multiple `UPDATE`s on same table, same `Connection` | Yes, if DBMS/engine supports transactions. | One connection, one transaction. |
| `INSERT` table A + `UPDATE` table B, same `Connection` and same transactional DB | Yes, within the resource scope guaranteed by the DBMS. | Independent of table count. |
| Two `getConnection()` calls from the same `DataSource` | No, if merely calling `commit()` on each `Connection`. | Two independent transaction sessions. |
| Two different `DataSource`s pointing to the same DB | Not automatically; still separate connections. | Must organize a shared connection or use an appropriate transaction manager. |
| One `Connection` accessing multiple schemas/catalogs | Depends on DBMS capability and operation type. | Must verify actual DBMS/driver atomicity. |
| Two independent DBs/engines, one connection each | No via local `Connection.commit()`. | Consider XA/JTA or eventual consistency models. |
| DB + message queue across separate resources | No via single JDBC commit, unless using a distributed transaction supported by all parties. | Outbox or distributed transaction depending on requirements. |

Some DBMSs support updating multiple databases/schemas over **one connection session** with specific guarantees; the number of database names in SQL is insufficient to conclude. Some DDL operations cause implicit commits, and some table engines lack transaction support. Therefore, besides counting `Connection`s, always check the **resource's transaction contract** and vendor documentation.

## 6. When You Truly Need All Sources to Confirm Together: XA and JTA

In Java systems, a **distributed transaction** is one way to coordinate multiple transactional resources, such as two independent databases that both support XA. Related components:

- `javax.sql.XADataSource`: factory providing connections capable of participating in XA transactions, driver-dependent.
- `javax.sql.XAConnection`: an XA connection from which you can obtain a JDBC `Connection` and an `XAResource`.
- `javax.transaction.xa.XAResource`: interface communicating with the *transaction coordinator*, providing XA protocol operations such as `prepare`, `commit`, and `rollback`.
- **Transaction manager** (often via JTA in suitable Java platforms): coordinates resources and manages global transaction boundaries. In Jakarta EE, modern JTA package names may differ from `javax.transaction`, depending on platform version.

A coordinator can use the **two-phase commit (2PC)** protocol:

```mermaid
sequenceDiagram
    participant App as Application
    participant TM as Transaction manager
    participant A as DB A (XA)
    participant B as DB B (XA)
    App->>TM: Begin global transaction
    TM->>A: Allow work in XA transaction
    TM->>B: Allow work in XA transaction
    App->>TM: Request commit
    TM->>A: prepare
    TM->>B: prepare
    alt Both prepare succeed
        TM->>A: commit
        TM->>B: commit
        TM-->>App: Confirm global outcome
    else One resource fails prepare
        TM->>A: rollback if needed
        TM->>B: rollback if needed
        TM-->>App: Report failure
    end
```

In the **prepare phase**, the coordinator asks each resource whether it can commit the transaction. If all participating resources are ready, the coordinator proceeds to the **commit phase**. This coordination solves the "commit A first then commit B" gap in a way separate `Connection.commit()` calls cannot.

However, XA/2PC carries practical costs and limitations:

1. **Not every driver, DBMS, or external service supports XA.** You must configure compatible `XADataSource`s and a transaction manager for each resource.
2. **Connections enlisted in an XA transaction** must be orchestrated by the transaction manager; never manually call local commit/rollback commands on an XA-enlisted connection.
3. 2PC adds round trips and may hold locks and prepared states longer; if the coordinator or network fails, transactions can enter states requiring recovery.
4. In exceptional failures, *heuristic* or unknown outcomes can occur; the system still needs monitoring, recovery, and reconciliation. XA does not make distributed systems immune to network failures.
5. XA's goal is consistent coordination across capable resources; it does not replace lock design, isolation, duplicate prevention, or business rules.

**Key distinction:** Plain JDBC with `Connection` manages local transactions. XA/JTA requires a coordinator and supporting resources—it cannot be achieved merely by calling `setAutoCommit(false)` on two connections and calling `commit()` sequentially.

## 7. Without XA: Eventual Consistency Designs

Many applications access multiple databases, HTTP services, or message brokers without shared XA or prefer not to accept 2PC's complexity. Here the goal usually shifts to **eventual consistency**: each step commits locally, then the system ensures continued processing, controlled retries, and reconciliation so sources eventually converge.

### Transactional Outbox

Suppose an application creates an order in DB A and must sync it to DB B. If the application simply runs `INSERT order` in A, calls `commit`, and then sends a message, the process can crash between the two steps: the order exists, yet the message is lost.

*Transactional outbox* places **business data** and **the event-to-publish record** inside **the same local transaction of A**:

```text
DB A (one transaction)
    ├── INSERT orders(...)
    ├── INSERT outbox(event_id, payload, status)
    └── commit()
            │
            ▼
     Worker reads outbox
            │
            ▼
      Publish message
            │
            ▼
DB B: consumer processes in a local transaction
      checks event_id to prevent duplicate application
```

An illustrative outbox table (adjust syntax for your DBMS):

```sql
CREATE TABLE outbox_event (
    event_id VARCHAR(64) PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload VARCHAR(4000) NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE
);
```

Both `INSERT orders` and `INSERT outbox_event` must use **the same `Connection`** and transaction in A. After commit, a worker reads the outbox and publishes events; the worker can retry on failure.

Understand the limitation: an event **can be published more than once** if the worker sends successfully yet fails before marking it published. Hence the consumer in B must process **idempotently** using `event_id` or a business key, usually storing the processed marker in **the same local transaction of B** as the data update. Outbox prevents losing events from a "commit then crash," but **does not automatically provide exactly-once delivery at the receiver**; there is a window during which B is not yet synchronized.

### Saga and Compensating Transactions

A *saga* structures a business process as a sequence of local transactions, for example:

1. Create order in A (transaction A).
2. Reserve inventory in B (transaction B).
3. Confirm order in A (subsequent transaction A).

If reserving inventory fails, the system can run a **compensating transaction** to cancel the created order. A compensating transaction is a **new business action**, not a `rollback()` of the old transaction. Because the old transaction already committed, data cannot be rewound via an ordinary JDBC rollback.

Designing a saga requires defining intermediate states, retry rules, idempotency, out-of-order message handling, and reconciliation. Some external actions (email sent, goods shipped, payment captured) cannot be reversed cleanly; compensation must reflect business logic. Do not choose a saga if immediate atomic writes across all resources are strictly mandatory and the system can genuinely fulfill that with a single real transaction.

### Choosing the Appropriate Mechanism

| Requirement | Usually appropriate approach | Limitations to accept |
|---|---|---|
| Multiple SQL statements in one transactional DB | One `Connection`, `setAutoCommit(false)`, `commit()/rollback()`. | Must share connection, handle deadlocks/isolation. |
| Multiple services redesignable to share one DB | Consider consolidating changes into one local transaction if architecture boundaries allow. | Depends on data ownership, coupling, and deployment. |
| Multiple XA-supporting DBs needing atomic commit | XA/JTA with transaction manager. | Coordination overhead, driver/DBMS support, recovery. |
| Syncing orders to another system, latency acceptable | Transactional outbox + idempotent consumer. | Eventual consistency, possible duplicate delivery. |
| Multiple independent business steps that can be compensated | Saga + local transactions + compensating actions. | Intermediate states, compensation, and monitoring. |

## 8. Common Mistakes

| Mistake | Why it is problematic | Fix |
|---|---|---|
| "Both DAOs use the same `DataSource`, so they share one transaction." | Each DAO may open its own new `Connection`. | Orchestrator passes the same `Connection` or uses a verified transaction manager mechanism. |
| "Disabling auto-commit on two connections is a distributed transaction." | The two `commit()` calls remain independent. | Use XA/JTA if atomic cross-resource commit is truly required. |
| "Commit A succeeded, commit B failed, so roll back A." | Transaction A already confirmed; rollback cannot reverse it. | Design proper coordination or intentional compensating transactions. |
| "Two sources are on the same server, so their transaction must be one." | Transaction scope depends on connection, engine, and DBMS. | Verify the actual transactional behavior of the resources. |
| "DB write succeeded, so sending the message afterward will definitely happen." | Process can die between commit and send. | Use outbox or a reliable publishing mechanism. |
| "Since we use an outbox, consumers don't need duplicate protection." | Retries can publish the same event multiple times. | Design idempotent consumers with a unique event key. |
| "One `@Transactional` call guarantees two DBs roll back together." | Annotations/frameworks enforce only what the configured transaction manager and enlisted resources support; they do not conjure XA. | Verify manager, enlistment, and distributed transaction support; do not guess from annotation names. |
| "Any `commit()` error means nothing was written." | Network loss can happen after DB confirmation. | Use unique request IDs, idempotency, and a reconciliation process. |

## 9. Practice Experiments to See Transaction Boundaries

Experiment on a **test database**; never run intentional failure tests against real data.

**Experiment A — one connection, two statements**

1. Create two accounts A and B, each with a specific balance.
2. Open one `Connection`, call `setAutoCommit(false)`, and run two successful `UPDATE`s.
3. Call `rollback()` instead of `commit()`; read back via a new transaction to see neither unconfirmed change was saved.
4. Run again and `commit()`; read back via a new transaction to see both updates persisted. Observing from a second connection must account for isolation and read snapshot timing.

**Experiment B — same DataSource, two connections**

1. Open `c1` and `c2` from the same `DataSource`, disabling auto-commit on both.
2. Have `c1` update one record and `c2` update another record without lock contention.
3. Call `c1.commit()` then `c2.rollback()`.
4. Inspect: `c1`'s change is kept, while `c2`'s uncommitted change is discarded. Those are **two transactions** despite sharing a DataSource.

**Experiment C — two independent sources**

1. Use two independent test databases or transactional resources.
2. Commit on source A, then intentionally trigger an error during source B's operation/commit.
3. Inspect actual state: source A may have changed while source B did not.
4. Repeat with an outbox approach or a configured XA coordinator and compare the **guarantees** of each approach; do not assume either "always succeeds" when network failures occur.

**Questions to explain to yourself after the experiments:**

- Why does passing the same `Connection` to DAOs allow a single `rollback()` to cover all updates?
- Why does `Connection.commit()` on `c1` not affect `c2`'s transaction?
- If business rules require "never create an order unless stock is confirmed," can the application redesign resources to use one local transaction? If not, is XA supported and is its cost acceptable?
- If updating across two HTTP services without XA, what pending states, idempotency, and compensation workflows does the application need?
- If resource B's `commit()` throws a network error, can you conclude B definitely did not commit? Why is reconciliation required?

## 10. Pre-Deployment Checklist

1. **Identify data boundaries:** which SQL statements must be atomic, and which resources and connections do they belong to?
2. **Local transactions:** do all statements in one business operation share the same `Connection`, use a transaction-supporting engine, and set `setAutoCommit(false)` before writing?
3. **Clear completion:** only `commit()` after verifying all steps; on failure, roll back if feasible, never treating connection close as rollback.
4. **Multiple resources:** if cross-DB atomicity is needed, are a transaction manager and XA support in place? If not, are eventual consistency and compensation designed?
5. **Unknown errors:** do retries carry a unique business code or idempotency key; are reconciliation and alerts configured for stuck transactions or inconsistent states?
6. **Concurrency and performance:** keep transactions short, manage deadlocks/isolation, and avoid long network waits while holding DB locks whenever possible.
7. **Integration verification:** simulate errors before commit, between two commits, during commit, and after publishing events; verify data across independent transactions.

**Key takeaway:** In JDBC, `Connection.commit()` confirms the local transaction of **the connection on which it is called**. Multiple `PreparedStatement`s or DAOs can share one transaction when using the same connection, whereas two connections—even from the same `DataSource`—have independent transaction boundaries. When a business operation updates multiple sources, the application must choose explicitly between **distributed transaction coordination** (if supported and atomicity is needed) and **eventual consistency workflows** (outbox, saga, retries, compensation). This is a decision about system data guarantees, not merely where to place the `commit()` call.
