# Comparing Data Lost on Process Shutdown vs. Durably Stored Data

## Learning Objectives

After completing this practice lab, learners can:

1. Distinguish between data residing in the **JVM heap**, data whose **write statement has been executed**, data that has been **COMMITted**, and data **protected against a specific type of failure**.
2. Experiment with losing `HashMap` data when the JVM exits and verify that committed data in PostgreSQL can still be read back from a new JVM.
3. Distinguish between graceful JVM shutdown, abrupt termination, closing a JDBC connection, a PostgreSQL crash, storage loss, and failover.
4. Execute an `INSERT` inside a transaction followed by `ROLLBACK`, confirming that a successful SQL statement does not equate to durable persistence.
5. Explain the roles of PostgreSQL WAL, flush, `synchronous_commit`, replication, and backups in durability, RPO, and RTO.
6. Handle lost `COMMIT` responses using an idempotency key, reconciliation, and controlled retries.
7. Design a test matrix, observable evidence, and acceptance criteria to distinguish a cache miss from source data loss.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module helps learners design persistence boundaries in Java and master data modeling, schemas, queries, indexes, transactions, isolation, concurrency control, connection errors, schema evolution, security, backups, and performance tuning. This lesson connects those topics around a single question:

> If an application logs “saved” and the process is then stopped, what evidence proves that the data still exists upon restart?

The answer depends on **where it was written, whether the transaction committed, which DB/storage remains alive, and which failure scenario is being tested**.

## 1. There Is No Single Meaning of “Stop”

| Scenario | Component Losing Execution Capability | What May Remain Intact | Verification Test |
| --- | --- | --- | --- |
| Java exits normally | Application JVM | Independently running PostgreSQL | Start a new JVM, read the DB |
| Java stops abruptly | JVM does not run normal shutdown hooks | Independent DB; committed rows | Check using a new connection |
| Java container is destroyed | Container process and ephemeral filesystem | DB elsewhere or on a persistent volume | Identify topology/storage |
| JDBC session ends before COMMIT | DB session and uncommitted transaction | Other committed transactions | Query the table after session close |
| PostgreSQL process crash/restart | DB process | WAL/storage if still intact | DB recovery and readback |
| DB host power loss | Volatile RAM and caches | Data properly protected by storage | Flush/storage fault model |
| Loss of primary node/volume | Primary compute and/or storage | Replica/backup in another failure domain | Failover/restore drill |
| Async standby failover | Primary changes | Data that reached the promoted standby | RPO and WAL progress |

**Killing a Java application is not killing PostgreSQL.** A database on a separate server does not automatically lose committed records when the JVM calling it stops. Conversely, if a database stores data on an ephemeral filesystem that gets deleted when its container is replaced, you cannot promise the data is still there.

### 1.1. Four Distinct States

- **In memory:** data lives in a `Map`, heap object, or local cache; there is no durable copy by default.
- **Statement executed:** PostgreSQL has executed a command such as `INSERT` or `UPDATE`; the transaction may not be committed yet.
- **Committed:** the database has accepted the transaction and sent confirmation according to its protocol/configuration; the case of a lost ACK must be considered.
- **Durable under fault model:** data survives when **a defined set of failures** occurs, such as a JVM crash, a PostgreSQL process crash, or an entire zone outage.

Do not phrase something as “durably saved” when the only evidence is calling `map.put` or `executeUpdate` inside an uncommitted transaction.

## 2. Two-Storage Model

This practice uses the same key and value in two places:

- `HashMap<String,String>` holds a copy in the **heap of a specific JVM**.
- A PostgreSQL table holds a copy in an **independent database**, via a JDBC transaction.

~~~text
                      Java Process P1
                  +------------------------+
Request --------> | Heap Map               |
                  | key -> value            |   lost when P1 exits
                  +-----------+------------+
                              |
                              | JDBC
                              v
                  +------------------------+
                  | PostgreSQL             |
                  | durability_lab.records |
                  | transaction + WAL      |   outside P1's heap
                  +------------------------+

                    Stop P1, start P2

                  +------------------------+
                  | Java Process P2        |
                  | New Heap Map: empty    |
                  +-----------+------------+
                              |
                              | JDBC
                              v
                  +------------------------+
                  | PostgreSQL             |
                  | COMMITted records      |
                  +------------------------+
~~~

**Important assumptions:** PostgreSQL and its data directory are not stopped or deleted along with the application JVM, the data directory has durable storage by design, the database is not reset between the two runs, and no other task deletes the rows during the test.

Do not use this JVM restart experiment to draw conclusions about surviving disk loss or data loss after failover.

## 3. Prediction Table Before Running

| Operation | Running JVM Heap | DB Seen from Another Connection | After JVM Restart |
| --- | --- | --- | --- |
| `map.put(k,v)` only | Has k=v | Does not have k | New heap is empty; DB still does not have k |
| Successful `INSERT; COMMIT` | May cache k=v | Has k=v | New heap is empty; DB still has k=v |
| `INSERT` then `ROLLBACK` | Should not treat as successful write | No committed row from transaction | Row does not exist |
| `INSERT` then session closes before COMMIT | SQL may have run | No uncommitted row remains after session ends | No committed row from transaction |
| COMMIT sent, ACK lost | Java is unsure of outcome | Row may or may not exist | Reconcile by key |
| Loss of DB storage | Unrelated to old JVM heap | Depends on replica/backup | Requires RPO/RTO evaluation |

Making predictions beforehand helps clarify what the test proves and avoids over-interpreting a single “success” log line.

## 4. Preparing a Safe Lab Environment

You need JDK 17, PostgreSQL in a test environment, the PostgreSQL JDBC driver on the classpath, and a single test database to which multiple JVMs can connect. Do not use a production DB or real customer data.

### 4.1. Keep Java and PostgreSQL Lifecycles Independent

If using containers, a sensible layout is:

~~~text
Container/Process A: Java application lab
Container/Service B: PostgreSQL lab
Persistent volume:   PostgreSQL data directory
~~~

The main exercise only asks you to stop **Java A**; do not delete container/volume B. Without a persistent volume mounted, replacing the database container can erase data due to ephemeral storage, turning this into a **completely different** test.

### 4.2. Access Configuration

The Java program reads:

~~~text
LAB_JDBC_URL=jdbc:postgresql://localhost:5432/durability_lab
LAB_DB_USER=<lab-only account>
LAB_DB_PASS=<lab account secret>
~~~

Do not place passwords in source code, Git, or command-line arguments. Keep database/schema privileges just sufficient for the experiment. Verify the JDBC URL points to the lab database before running DDL.

## 5. Creating the Test Table

Execute on an **authorized, isolated lab database**:

~~~sql
CREATE SCHEMA IF NOT EXISTS durability_lab;

CREATE TABLE IF NOT EXISTS durability_lab.records (
    request_key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The schema is intentionally simple:

- `request_key` is the logical operation identifier, preventing duplicate-key rows.
- `payload` is the content to compare between the heap and DB.
- `created_at` is the timestamp PostgreSQL assigns by default, **not a precisely measured COMMIT timestamp**.
- Using a single table lets you clearly understand the difference between `INSERT`, `ROLLBACK`, and `COMMIT` before moving to multi-table examples.

Independent observation queries:

~~~sql
SELECT request_key, payload, created_at
FROM durability_lab.records
ORDER BY request_key;

SELECT COUNT(*) AS committed_rows
FROM durability_lab.records;
~~~

If you ran the lab previously, use new keys for each run; **do not TRUNCATE a shared database**.

## 6. Java 17: Console Program Writing to Both Heap and Database

This example runs a command loop in a **separate JVM**, allowing the same process to receive multiple operations and then be stopped. Data in the Map lives only in that process; PostgreSQL data is read through a new connection.

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class DurableVsHeapLab {
    private static final Map<String, String> HEAP = new HashMap<>();

    private static Connection connect() throws SQLException {
        String url = System.getenv("LAB_JDBC_URL");
        String user = System.getenv("LAB_DB_USER");
        String pass = System.getenv("LAB_DB_PASS");
        if (url == null || user == null || pass == null
                || !url.startsWith("jdbc:postgresql:")) {
            throw new IllegalStateException(
                    "Missing or invalid lab database configuration");
        }
        return DriverManager.getConnection(url, user, pass);
    }

    private static String readDb(Connection c, String key)
            throws SQLException {
        try (PreparedStatement p = c.prepareStatement("""
                SELECT payload FROM durability_lab.records
                WHERE request_key = ?
                """)) {
            p.setString(1, key);
            try (ResultSet rows = p.executeQuery()) {
                return rows.next() ? rows.getString(1) : null;
            }
        }
    }

    private static String readCommitted(String key)
            throws SQLException {
        try (Connection c = connect()) {
            return readDb(c, key);
        }
    }

    private static void commitRecord(String key, String value)
            throws SQLException {
        try (Connection c = connect()) {
            c.setAutoCommit(false);
            boolean commitAttempted = false;
            try {
                int inserted;
                try (PreparedStatement p = c.prepareStatement("""
                        INSERT INTO durability_lab.records
                            (request_key, payload)
                        VALUES (?, ?)
                        ON CONFLICT (request_key) DO NOTHING
                        """)) {
                    p.setString(1, key);
                    p.setString(2, value);
                    inserted = p.executeUpdate();
                }

                if (inserted == 0) {
                    String existing = readDb(c, key);
                    if (!Objects.equals(existing, value)) {
                        throw new IllegalArgumentException(
                                "Same key used with different payload");
                    }
                }

                commitAttempted = true;
                c.commit();
                // Cache updated only after COMMIT returned successfully.
                HEAP.put(key, value);
                System.out.println("COMMIT ACK for " + key);
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                if (commitAttempted) {
                    System.err.println(
                            "Commit outcome may be UNKNOWN for " + key);
                }
                throw failure;
            }
        }
    }

    private static void rollbackRecord(String key, String value)
            throws SQLException {
        try (Connection c = connect()) {
            c.setAutoCommit(false);
            try (PreparedStatement p = c.prepareStatement("""
                    INSERT INTO durability_lab.records
                        (request_key, payload)
                    VALUES (?, ?)
                    """)) {
                p.setString(1, key);
                p.setString(2, value);
                p.executeUpdate();
                System.out.println("INSERT executed but not committed");
            }
            c.rollback();
            System.out.println("Transaction rolled back");
        }
    }

    private static void require(String[] args, int n) {
        if (args.length < n || args[1].isBlank()
                || (n == 3 && args[2].isBlank())) {
            throw new IllegalArgumentException(
                    "Expected command, key and optional value");
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("""
            Commands:
              memory <key> <value>   store in heap only
              write  <key> <value>   commit to PostgreSQL, cache in heap
              rollback <key> <value> INSERT then rollback
              show   <key>           compare heap and committed DB
              crash                  abruptly halt this lab JVM
              exit                   exit normally
            """);

        BufferedReader in = new BufferedReader(
                new InputStreamReader(System.in));
        while (true) {
            System.out.print("lab> ");
            String line = in.readLine();
            if (line == null) {
                return;
            }
            String[] parts = line.trim().split("\\s+", 3);
            String command = parts[0];

            try {
                switch (command) {
                    case "memory" -> {
                        require(parts, 3);
                        HEAP.put(parts[1], parts[2]);
                        System.out.println("Heap only");
                    }
                    case "write" -> {
                        require(parts, 3);
                        commitRecord(parts[1], parts[2]);
                    }
                    case "rollback" -> {
                        require(parts, 3);
                        rollbackRecord(parts[1], parts[2]);
                    }
                    case "show" -> {
                        require(parts, 2);
                        System.out.println("HEAP=" + HEAP.get(parts[1]));
                        System.out.println(
                                "DB=" + readCommitted(parts[1]));
                    }
                    case "crash" -> {
                        System.err.println("Stopping lab JVM abruptly");
                        Runtime.getRuntime().halt(9);
                    }
                    case "exit" -> {
                        return;
                    }
                    default -> System.out.println("Unknown command");
                }
            } catch (SQLException | IllegalArgumentException failure) {
                System.err.println(
                        "Operation failed: "
                        + failure.getClass().getSimpleName());
            }
        }
    }
}
~~~

### 6.1. Limitations to Understand

- This program is a **lab snippet**, not a production repository. Only run it against a test database/process.
- `Runtime.getRuntime().halt(9)` immediately halts **the JVM running the lab program**, bypassing normal shutdown hooks. Never type `crash` in a server JVM running other tasks or in a real system.
- `HashMap` is only used inside the single-threaded command loop; it provides no cross-JVM data-sharing guarantees and is not thread-safe.
- `HEAP.put` happens after `COMMIT` returns successfully, but it is **not atomic** with the DB; a process crash between those two steps can leave the cache missing an entry while the DB still has the data.
- If `COMMIT` throws an exception, the program classifies the outcome as `UNKNOWN`. Calling rollback afterward is best effort and **cannot reverse an already-committed transaction**.
- `ON CONFLICT DO NOTHING` prevents duplicate-key records, while `readDb` and `Objects.equals` verify that a different payload is not accepted as an equivalent retry.
- The test uses the authoritative PostgreSQL primary; reading from a lagging replica may return results that differ from the committed state.
- The program does not create the table itself; run the DDL in section 5 first.
- `show` opens a separate connection to read committed data, avoiding false assumptions from the local cache or current transaction.

### 6.2. Running Instructions

Compile and run the Java 17 class with the PostgreSQL JDBC driver on your lab classpath:

~~~text
java -cp "<classpath of .class and PostgreSQL JDBC driver>" DurableVsHeapLab
~~~

The actual classpath, environment variables, and launch method depend on your OS/IDE. Keep the program open to issue multiple commands; after `exit` or `crash`, start **a new JVM** connected to the **same PostgreSQL database**. You do not need to stop PostgreSQL for the first three experiments.

## 7. Experiment A: Storing Only in the Heap

In the first JVM:

~~~text
lab> memory only-memory-001 alpha
Heap only

lab> show only-memory-001
HEAP=alpha
DB=null
~~~

Type `crash` in the lab process. Start a new JVM connected to the same DB:

~~~text
lab> show only-memory-001
HEAP=null
DB=null
~~~

**Conclusion:** `HashMap` data resides only in the address space of the first JVM. `static final` does not mean persistent; new objects/fields are created in the new JVM. Because there was no `INSERT` into the DB, the DB contains no row.

If you try a normal `exit` and open a new JVM, the Map is also lost. However, a real application with a shutdown hook or file snapshot may produce a different outcome; that is a **separate persistence mechanism** that must be verified on its own. Do not rely on shutdown hooks to promise safety against abrupt crashes.

## 8. Experiment B: COMMIT Before Stopping the JVM

In the first JVM, using a nonexistent key:

~~~text
lab> write durable-001 beta
COMMIT ACK for durable-001

lab> show durable-001
HEAP=beta
DB=beta
~~~

Type `crash`; start the second JVM:

~~~text
lab> show durable-001
HEAP=null
DB=beta
~~~

Cross-check via an independent SQL client:

~~~sql
SELECT request_key, payload
FROM durability_lab.records
WHERE request_key = 'durable-001';
~~~

What has been proven is that **restarting the application JVM does not delete committed data in an independent PostgreSQL instance**. What has *not* been proven: that data survives a database process crash, storage loss, power loss, or failover to a replica.

### 8.1. Distinguishing Lost Data from an Unpopulated Cache

After a restart, an empty cache can cause an API reading from the Map to report “not found” even though the database has the row. That is a **read-path/caching** bug, not evidence that the durable source was lost.

~~~text
PostgreSQL: durable-001 -> beta
New JVM cache: not yet populated
Cache-only API: wrong result if cache is treated as source of truth
Cache-aside API: cache miss -> read PostgreSQL -> repopulate
~~~

Cache repopulation must account for stampedes, TTL, invalidation races, and tenant permissions, and **a cache never replaces the source of truth's WAL/backups**.

## 9. Experiment C: INSERT Executed but Rolled Back

With a new key:

~~~text
lab> rollback rollback-001 gamma
INSERT executed but not committed
Transaction rolled back

lab> show rollback-001
HEAP=null
DB=null
~~~

Separate query:

~~~sql
SELECT COUNT(*)
FROM durability_lab.records
WHERE request_key = 'rollback-001';
~~~

Expected result `0`, assuming a new key and no other writer. `executeUpdate()` ran successfully, but the transaction was rolled back so no row was committed.

### 9.1. Lessons About `autoCommit`

- `autoCommit=true`: a successful statement may be auto-committed; a network error after the write statement can create an **unknown outcome** even though code never called `commit()`.
- `autoCommit=false`: statements inside a transaction require `COMMIT`; `executeUpdate() == 1` does not prove the transaction was durably persisted.
- `rollback()` discards the uncommitted part of the transaction. Once `COMMIT` has completed, a subsequent rollback does not erase the committed transaction.
- Do not split an operation requiring atomicity across two independent autocommit connections just because each statement runs quickly.

With multiple tables, stock updates, order creation, and outbox writes must be placed in the **same transaction** to avoid partially committed states.

## 10. Experiment D: Closing the Session Before COMMIT

To distinguish an explicit rollback from a session termination, you can open a direct physical connection, run an `INSERT`, and close it before `COMMIT`:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UncommittedSessionDemo {
    static Connection open() throws SQLException {
        return DriverManager.getConnection(
                System.getenv("LAB_JDBC_URL"),
                System.getenv("LAB_DB_USER"),
                System.getenv("LAB_DB_PASS"));
    }

    static void insertWithoutCommit(String key, String value)
            throws SQLException {
        try (Connection c = open()) {
            c.setAutoCommit(false);
            try (PreparedStatement p = c.prepareStatement("""
                    INSERT INTO durability_lab.records
                        (request_key, payload)
                    VALUES (?, ?)
                    """)) {
                p.setString(1, key);
                p.setString(2, value);
                p.executeUpdate();
                // Intentionally omit c.commit().
            }
            // JDBC physical session ends; uncommitted tx is rolled back.
        }
    }

    static boolean exists(String key) throws SQLException {
        try (Connection c = open();
             PreparedStatement p = c.prepareStatement("""
                    SELECT 1 FROM durability_lab.records
                    WHERE request_key = ?
                    """)) {
            p.setString(1, key);
            try (ResultSet rs = p.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

After calling `insertWithoutCommit("no-commit-001", "delta")` with a new key, verify `exists("no-commit-001") == false` from another connection.

Limitations to keep in mind:

- `DriverManager.getConnection` here creates a direct connection. With HikariCP, `Connection.close()` usually returns the handle to the pool; you must verify that the pool properly rolls back/resets state.
- If the **network drops** before PostgreSQL detects the dead connection, the transaction may remain open temporarily. “Java timed out” does not prove the DB has already rolled back immediately.
- In real programs, when canceling a transaction, always call `rollback()` explicitly; this example intentionally closes without committing to verify session cleanup.
- This experiment differs from a **lost COMMIT response** after the server has already committed.

## 11. A Lost COMMIT Response Is Not a Guaranteed Rollback

Two different histories produce the exact same socket error symptom:

~~~text
History A                      History B
Java sends COMMIT              Java sends COMMIT
COMMIT never reaches DB        DB COMMITs successfully
Connection breaks              ACK is lost on the return path
Java sees SQLException         Java sees SQLException
DB has no row                  DB has the row
~~~

The application only knows that **it did not receive a reliable answer over the old connection**. It cannot determine A versus B from the exception alone.

### 11.1. Fault Injection at the Application Boundary

A hook dedicated to integration tests can perform a real COMMIT and then cause the caller to observe a failure:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;

public final class CommitFailureHook {
    @FunctionalInterface
    public interface CommitAction {
        void commit(Connection c) throws SQLException;
    }

    public static CommitAction commitThenLoseAck() {
        return c -> {
            c.commit();
            throw new SQLTransientConnectionException(
                    "Synthetic lost COMMIT response", "08006");
        };
    }
}
~~~

This **simulates what the caller observes**, not real TCP packet loss, because `c.commit()` already returned successfully in the JVM before the hook threw the exception.

Checks to verify:

1. The database has exactly one committed row for the request key.
2. The caller reports status `UNKNOWN`, without claiming a rollback.
3. Retrying with **the same key and same payload** does not write twice.
4. Retrying with the same key but a **different payload** is rejected.
5. Calling `rollback()` after a lost ACK must not be treated as reversing the prior COMMIT.

### 11.2. Reconciling Against the Authoritative Source

~~~text
COMMIT response unknown
        |
        v
Open a new connection to the appropriate primary/authority
        |
        +-- Row exists with same key and payload
        |       -> return stored outcome
        |
        +-- Row exists with same key, different payload
        |       -> conflict, do not write duplicate
        |
        +-- No row found
                -> do not conclude rollback solely from missing row
                -> consider old transaction, lag/failover
                -> retry same key with UNIQUE and transaction
                   under deadline/reconciliation protocol
~~~

Reading from a lagging replica is not a reliable way to decide whether a recent COMMIT failed. If a new primary lost an ACKed commit due to async failover, external/partner evidence is needed according to the RPO plan.

## 12. PostgreSQL WAL: Why Can a COMMIT Be Durable Before Table Pages Flush?

**WAL (Write-Ahead Log)** allows PostgreSQL to record recovery information before modified data pages are written to storage. Under an appropriate durability configuration, the WAL commit record is flushed according to policy before COMMIT returns an ACK.

~~~text
Java transaction
      |
      v
PostgreSQL executes SQL inside transaction
      |
      v
WAL record / commit record
      |
      v
Flush per durability policy
      |
      v
COMMIT ACK
      |
      v
Data pages may continue to be written afterward
~~~

Distinctions to keep clear:

- Java/JDBC buffers != PostgreSQL shared buffers != OS page cache != non-volatile storage.
- COMMIT does not require every table data page to be flushed immediately when returning ACK; WAL can be used for redo during crash recovery.
- `fsync`, storage flush integrity, filesystem, and hardware devices all affect durability after power loss.
- `synchronous_commit=on` typically waits for local WAL flush; when synchronous standby is properly configured, it also waits for the corresponding standby ACK level.
- `synchronous_commit=off` can ACK before the commit WAL record is flushed locally, opening a window for losing recent commits near a crash.
- A JVM shutdown experiment does **not** measure or prove these storage details.

**Never disable `fsync`, delete WAL, or change durability settings in production** to run a test. Testing power loss requires a lab with a safe, appropriate fault model.

## 13. Stopping Java, Crashing PostgreSQL, and Losing Storage Are Three Different Tests

### 13.1. Stopping Java Only

- P1's heap is lost.
- PostgreSQL process and data directory remain intact.
- Committed rows are readable from a new connection if the DB continues operating normally.
- Uncommitted transactions on the terminated session roll back.

This is the primary focus of this lesson.

### 13.2. PostgreSQL Process Crash and Restart

If durable storage and WAL remain intact, PostgreSQL can recover transactions according to their protected commit status. Check recovery logs and read data from the DB after restart.

However, restarting a container with a persistent volume **does not fully simulate physical power loss or hardware failure**. Results must be reported within the exact scope tested.

### 13.3. Loss of Volume or Entire Primary Node

If the primary data directory cannot be recovered, you must rely on a replica or backup in another failure domain. A locally committed transaction can still be lost if it was not yet replicated and primary storage is gone.

**Durability must be described relative to a failure class**, e.g., “survives a single-process crash with intact volume” differs from “survives a full-zone outage.”

## 14. Async Replication and RPO

~~~text
Java         PostgreSQL primary              Standby
 |                  |                            |
 |-- COMMIT ------->|                            |
 |                  | Flush WAL locally          |
 |<-- COMMIT OK ----|                            |
 |                  |--- WAL in transit -------->|
 |                  X primary lost               |
 |                                               |
 |                         Standby may be missing commit
~~~

When PostgreSQL uses asynchronous replication, the primary can return `COMMIT OK` before the standby receives or flushes the data. If the primary is lost, promoting a lagging standby can lose **already-ACKed commits**.

Synchronous replication reduces the risk of losing ACKed writes under the supported failure model, in exchange for commit latency and availability when required standbys are absent. You must check `synchronous_standby_names`, `synchronous_commit`, standby state, promotion/fencing, and failover policy.

- **RPO:** maximum acceptable data loss measured in time upon recovery.
- **RTO:** maximum acceptable time to restore service operation.
- **Retention:** how long backups/WAL are kept.
- **Replica lag:** how far behind a replica is—only one signal, not sole proof of RPO.

A Java restart test does not answer whether **RPO is met if the entire database node is lost**.

## 15. Backup/PITR and Logical Data Corruption

Replication does not replace backups. If an application runs a bad `DELETE` and commits the transaction, replication can propagate the deletion very quickly; both primary and standby remain “consistent,” yet business data is no longer as desired.

For PostgreSQL, PITR requires a valid physical base backup, continuous WAL, access/decryption keys, and a tested restore procedure. A standalone logical `pg_dump` does not arbitrarily combine with WAL for PITR.

Example:

~~~text
01:00 base backup
13:59 last WAL protected in off-zone storage
14:00 primary lost

If the backup/WAL chain is complete and restorable:
  recoverable point approaches around 13:59.
Time-based data-loss window may be about 1 minute.
~~~

This is a theoretical example. Claiming an RPO requires measuring a **verified recoverable point**, not merely relying on backup file timestamps.

When logical corruption starts at 09:00 and is discovered at 14:00, PITR back to before 09:00 could discard nearly 5 hours of valid changes. Selective recovery/reconciliation is required; do not claim a 1-minute RPO for every form of corruption.

## 16. Multi-Table Transactions and Outbox

A “successful order placement” business action is not just a single row. It may require:

~~~text
BEGIN
  conditional UPDATE inventory
  INSERT order with unique request_key
  INSERT outbox_event
COMMIT
        |
        v
Worker sends event via message broker
        |
        v
Idempotent consumer processing
~~~

If all three DB changes share the same transaction, they commit or roll back together; if the third SQL statement fails, the first two must not be committed on their own.

Illustrative example, **assuming tables already exist**:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE tenant_id = 42
  AND product_id = 101
  AND available >= 1;

INSERT INTO orders (tenant_id, request_key, status)
VALUES (42, 'checkout-001', 'CONFIRMED');

INSERT INTO outbox_events (tenant_id, request_key, event_type)
VALUES (42, 'checkout-001', 'OrderConfirmed');

COMMIT;
~~~

This example does not check that `UPDATE` affected exactly one row, so **do not use it verbatim in production**. A real service must verify affected row counts, inventory constraints, unique keys, and transaction boundaries before committing.

An outbox is only meaningful if persisted in the same transaction as the business operation. If the worker sends an event and crashes before marking it completed, it may resend; consumers must prevent duplicate side effects. A PostgreSQL rollback does not automatically roll back sent emails, payments, or outbound HTTP requests.

## 17. Logging “Success” Does Not Prove COMMIT

A Java sequence might look like:

~~~java
logger.info("Start saving order");
repository.insertOrder(...);
logger.info("INSERT finished");
connection.commit();
logger.info("COMMIT acknowledged");
~~~

If the JVM crashes after logging “INSERT finished” but before `COMMIT`, the transaction may roll back. Conversely, the DB may have committed while the JVM crashed before the “COMMIT acknowledged” log was flushed.

Things that are not equivalent:

~~~text
INSERT executed      !=  transaction committed
Console output       !=  durable database record
COMMIT ACKed local   !=  WAL on every replica
HTTP response sent   !=  client has received it
Cache entry missing  !=  database record missing
DB restored          !=  external side effects undone
~~~

Record the acquire/execute/commit/respond phases, request/correlation key, SQLSTATE, and reconciliation result. Do not log PII, secrets, or customer payloads to prove durability.

## 18. Integrated Test Matrix

| ID | Scenario | Result to Verify |
| --- | --- | --- |
| T01 | `memory k v` then JVM crash | New Map is empty, DB does not have k |
| T02 | `write k v` COMMIT OK then JVM crash | New Map is empty, DB still has k=v |
| T03 | `write k v` then normal exit | New Map is empty, DB still has k=v |
| T04 | `rollback k v` | DB has no committed row for k |
| T05 | INSERT in uncommitted transaction | Another connection does not see uncommitted row at READ COMMITTED |
| T06 | Close session before COMMIT | Uncommitted transaction rolls back when session ends |
| T07 | COMMIT succeeds, simulate lost ACK | Caller unknown, DB has k, retry does not add a second row |
| T08 | Same key/same payload | Returns old result, does not write duplicate |
| T09 | Same key/different payload | Conflict, old data preserved |
| T10 | Two threads same key | UNIQUE prevents two duplicate rows from committing |
| T11 | Crash after COMMIT before cache update | DB has data, new cache lacks entry |
| T12 | DB process restart, persistent volume intact | Recovery per WAL/config; verify data |
| T13 | Loss of DB storage, only async standby left | May be missing unreplicated commits |
| T14 | Restore from backup+WAL | Verify actual recovery point |
| T15 | DB has data, cache cleared | Cache miss must safely fall back |
| T16 | Crash after DB commit before publish | Outbox row persists if committed |
| T17 | HTTP response lost after COMMIT | Client retries same key, no duplicate side effects |
| T18 | Concurrent inventory with two different keys | Transaction/conditional UPDATE keeps stock non-negative |

### 18.1. Definition of a Passing Test

A test must include:

1. Initial state: key, payload, source values, version, session.
2. Defined stop point: JVM exit/halt, rollback, session close, commit ACK loss, or DB failover.
3. Post-failure read source: **new JVM and new DB connection**; not just an old Map.
4. Business assertions: row presence/absence, record counts, no duplicate side effects.
5. Evidence: SQLSTATE, queries, timestamps, transaction status.
6. Scope: verified JVM crash vs. DB power loss—do not conflate them.
7. Cleanup: prevent the test from affecting other environments.

A single Java process crash test **cannot prove the entire fault model of a distributed system**.

## 19. Observing PostgreSQL and the JVM

### 19.1. Open Sessions and Transactions

~~~sql
SELECT pid,
       application_name,
       state,
       xact_start,
       wait_event_type
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY pid;
~~~

`idle in transaction` means the session still holds an open transaction—**not that the transaction has committed**. Observation privileges may restrict visibility into other sessions; do not log raw queries containing PII.

### 19.2. Durability-Related Settings

~~~sql
SELECT name, setting, unit, source, pending_restart
FROM pg_settings
WHERE name IN (
    'fsync',
    'synchronous_commit',
    'full_page_writes',
    'wal_level',
    'archive_mode'
)
ORDER BY name;
~~~

Observe only; **do not alter durability settings in production**. `synchronous_commit=on` in a single session does not prove a synchronous standby is protecting every commit.

### 19.3. Replication and WAL Archiving

~~~sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;
~~~

~~~sql
SELECT archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time
FROM pg_stat_archiver;
~~~

Do not directly infer RPO seconds from LSN differences (log byte units). Even an archive reporting “success” does not prove the entire backup/WAL chain can be restored.

### 19.4. Useful Java Metrics

- JVM uptime and restart count.
- Cache entry count, cache hit/miss, and warm-up duration.
- Pool active/idle/pending counts and acquisition timeout.
- Transaction duration, rollback count, JDBC SQLSTATE.
- Commit attempt/ACK/unknown outcome by security-scoped request key.
- Retry attempts, idempotency conflicts, and reconciliation backlog.
- API p95/p99, business success rate, and duplicate effects.
- Replication lag, WAL archiver health, and restore drill outcomes.

Do not attach raw request keys, usernames, or secrets to high-cardinality metric labels.

## 20. Common Mistakes

**“`static final` means data survives restarts.”** It only describes a field within a single JVM/classloader, not durable data.

**“Calling `map.put` means the data is saved.”** A Map does not automatically write to a DB or disk.

**“`executeUpdate() == 1` proves the transaction committed.”** With autocommit off, the transaction can still roll back.

**“A printed success log is enough.”** Logging before `COMMIT` does not guarantee changes were committed.

**“COMMIT forces all data pages to disk immediately.”** PostgreSQL can rely on durable WAL for recovery.

**“Killing the JVM is like powering off PostgreSQL.”** Different processes, storage, and failure domains.

**“Closing a pooled connection definitely closes the physical session.”** Pools usually just reclaim the logical handle.

**“An SQLException on COMMIT means a rollback.”** The ACK may have been lost after the server already committed.

**“Retrying with a new key makes the request succeed.”** It can create duplicate side effects.

**“Having a standby means every ACKed commit is on the standby.”** Async replication has lag.

**“Replication replaces backups.”** Logical errors get replicated too; PITR needs backups/WAL.

**“A missing cache entry means source data was lost.”** The cache may be cold or evicted.

**“You can check results on the old JVM to prove restart survival.”** You must start a new process.

**“A successful PostgreSQL restart proves data survives any storage loss.”** It only proves the specific failure model tested.

**“A DB rollback undoes sent emails or payments.”** External side effects require idempotency and reconciliation.

## 21. Practice Exercises

**Exercise 1 — Prediction.** Run `memory k1 alpha`, `write k2 beta`, then `crash`. Predict `HEAP/DB` for each key in the new JVM. Explain the mechanism.

**Exercise 2 — Rollback.** INSERT with autocommit=false then roll back. Check with a new connection; why does a successful update row count not equate to committed?

**Exercise 3 — Session.** Compare closing a `DriverManager` connection versus returning a `HikariCP` pooled connection while a transaction is uncommitted. What state must the pool guarantee?

**Exercise 4 — Race.** Java updates the heap cache before writing to the DB, then the DB INSERT fails. Redesign the update and invalidation order so uncommitted data is never exposed.

**Exercise 5 — Lost ACK.** Use the “commit for real then throw” commit hook. Write assertions for the `UNKNOWN` state, result lookup, and retry with the same idempotency key.

**Exercise 6 — WAL.** Explain why PostgreSQL can recover via WAL even when data pages have not flushed, and the impact of `fsync`/`synchronous_commit`.

**Exercise 7 — Failover.** An async primary ACKed a commit before the standby received the WAL. When the primary is lost, what can happen and what does RPO depend on?

**Exercise 8 — PITR.** You have a base backup at 01:00 and WAL up to 13:59, with an outage at 14:00. State the restore target, how to measure the valid recovery point, and limitations of time-based metrics.

**Exercise 9 — Outbox.** Design a transaction creating an order, decrementing stock, and writing an outbox event; crash after COMMIT before publishing. Define a reprocessing flow that avoids issuing side effects twice.

**Exercise 10 — Cache.** A new JVM starts with an empty Map while the DB still holds rows. Design cache-miss handling and guard against cache stampedes and stale repopulation.

**Exercise 11 — Fault model.** Distinguish JVM halt, DB process crash, volume loss, zone loss, and logical corruption. What test does each require?

**Exercise 12 — Integration test.** Write a JUnit 5/Testcontainers suite for commit/rollback/lost ACK hooks. Specify conditions for isolating the test DB and avoiding production data.

**Exercise 13 — Multi-tenancy.** Extend the key to `(tenant_id, request_key)`; verify the same request key across two tenants neither collides nor leaks data.

**Exercise 14 — Runbook.** After a restart, the API returns an empty list. Check in order: cache, JDBC URL, tenant context/RLS, replica lag, transaction rollback, before concluding real data loss.

## 22. Acceptance Checklist

- [ ] Lab PostgreSQL runs independently from the JVM with appropriate storage.
- [ ] Heap-only `memory` data is lost after starting a new JVM.
- [ ] `write` data that was COMMITted exists in the DB after JVM restart.
- [ ] DB state is verified through an independent connection.
- [ ] `rollback` leaves no committed rows from that transaction.
- [ ] Pre-COMMIT tests and lost-COMMIT-ACK tests are separated.
- [ ] Retries preserve the same request key/payload and do not write duplicates.
- [ ] Cache misses are not mistaken for source data loss.
- [ ] WAL/flush/storage/replication assumptions and the fault model are stated clearly.
- [ ] No destructive operations on production and no real data used.
- [ ] Results include timeline, expectations, observations, SQL/metrics, and limitations.
- [ ] The report can be reproduced by someone else on a clean lab database.

## Key Takeaways

**Data residing solely in the JVM heap is lost when the process ends**, unless the application has an independent write and reload mechanism. **Data committed by PostgreSQL under an appropriate durability policy can survive after the application JVM stops**, because the database does not depend on the Java heap's lifecycle. However, executed SQL that has not been COMMITted can still roll back; and a network error while waiting for COMMIT can leave the outcome **unknown**.

To design reliable persistence, compare using a **new JVM and connection**, verify transaction boundaries, observe the source of truth rather than a cache, use idempotency on retries, and clearly state **which failure classes are covered**. Restarting Java is only the first test; WAL, replication, backup/PITR, RPO, and restore drills are broader layers of evaluation. **Only claim data is durably saved when you have evidence of the commit point and the scope of data protection.**
