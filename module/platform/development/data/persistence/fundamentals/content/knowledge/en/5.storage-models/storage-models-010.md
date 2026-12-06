# Distinguishing Embedded Databases from Standalone DBMSs

> **Chapter:** Storage Models  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding principles of durable data persistence in Java applications, from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connection failures, schema evolution, security, backups, and performance.

A Java store-inventory app on a single shop computer can persist data in a database file opened by the app itself. Conversely, a multi-server e-commerce service typically connects to a database running as an independent service. Both can execute SQL statements, create tables, and run transactions, yet their **process boundaries, data-sharing capabilities, and operational responsibilities** differ sharply.

The decisive question is not "which database is more professional?", but **who owns the engine's lifecycle, how many processes need access, how application crashes affect storage, and what durability/availability levels the business requires**. This lesson contrasts the two models so Java developers pick the right persistence boundary.

After this lesson, learners will be able to:

- Explain **embedded** databases versus **standalone (client–server)** DBMSs in terms of process boundaries.
- Distinguish embedded engines from in-memory storage, disk storage, caches, and using a JDBC driver.
- Compare deployment topologies, data sharing, transactions, concurrency control, backups, security, and monitoring.
- Connect from Java to embedded H2 and standalone PostgreSQL; identify which parts of a repository are portable and which depend on the DBMS.
- Choose a model for desktop/offline apps, tests, local analytics, or multi-instance online services.
- Recognize signs requiring architectural migration, along with data migration and correctness verification steps.

## 1. Distinguishing by Process Boundary

An **embedded database** is an engine loaded into the **same process** as the application using it, typically as a library. The application invokes APIs/JDBC; the engine reads, writes, and manages data using that process's resources, usually in one or more files. When the Java process exits, the embedded engine stops too, even though durably written data may remain on disk.

A **standalone DBMS** is a process or service with a lifecycle independent of the application. The Java application uses a client library/JDBC driver to send requests over a connection protocol, typically TCP or a Unix socket; the DBMS coordinates clients, manages data files, transactions, users, and its own operational workflows.

```mermaid
flowchart TB
    subgraph E["Embedded model: single Java process"]
        EA["Controller / Service / Repository"]
        ED["JDBC + embedded engine"]
        EA --> ED
    end
    ED --> EF[("Database file on storage")]

    subgraph S["Standalone DBMS model"]
        SA["Java instance A / JDBC driver"]
        SB["Java instance B / JDBC driver"]
        DB[("DBMS server")]
        SA -->|"DB protocol over network/socket"| DB
        SB -->|"DB protocol over network/socket"| DB
    end
    DB --> SF[("Data, logs, and indexes managed by DBMS")]
```

This diagram is logical. In the embedded model, some engines still offer a server mode or special connection mechanisms; in the server model, Java still runs a driver library inside its process. **Having a JDBC driver in Java does not mean the database is embedded**: with PostgreSQL, the driver runs in the JVM while the PostgreSQL engine runs in a separate process.

Examples:

| Software | Common Deployment Form | Key Points to Understand |
| --- | --- | --- |
| **SQLite** | Embedded engine, database mainly in a file | Widely used in mobile/desktop apps; supports transactions, locking, and WAL mode; has specific concurrent-write limits |
| **H2 Database** | Embedded in Java with in-memory/file modes; also supports server mode | Useful for small Java apps, demos, and certain tests; choose the mode deliberately when deploying |
| **Apache Derby** | Supports embedded and network server modes | The same product can run in either model |
| **DuckDB** | Embedded engine for analytical processing | Optimized for analytical queries; different goal from multi-service OLTP writers |
| **RocksDB** | Embedded key–value library | Not a relational SQL DBMS; suited for certain state stores and key lookups |
| **PostgreSQL / MySQL** | Standalone relational DBMS | Serves many clients; DBMS handles concurrency, authz, backups, and operations |

Product names do not replace checking the execution mode. H2 can run embedded or as a server; SQLite can be wrapped by a service exposing a network API, in which case that wrapper service becomes the access-sharing boundary.

## 2. Two Independent Axes: Engine Location and Data Persistence

A common misconception is: **embedded = in RAM, server = on disk**. In reality, there are at least two independent choices.

| Axis | Option | Consequence |
| --- | --- | --- |
| **Engine location** | Same process as app (embedded) | Engine lifecycle tied to JVM; in-process calls, no network hop |
| | Separate process/service (server) | Multiple apps/instances share the DB endpoint; DB has independent lifecycle |
| **Storage location** | In memory | Lost when engine/process ends unless separate snapshot/persistence is configured |
| | On durable storage | Persisted per engine durability contract; can survive restarts |

H2 illustrates this clearly:

```text
jdbc:h2:mem:demo              # Embedded H2, in-memory data
jdbc:h2:file:./data/catalog  # Embedded H2, file-backed on disk
jdbc:h2:tcp://localhost/~/demo  # Connecting to H2 server mode
```

With `jdbc:h2:mem:demo`, data does not become durable just because `COMMIT` succeeded. Depending on mode and settings, an in-memory database may close as soon as the last connection closes or when the process terminates. Keeping an in-memory DB alive for the JVM's lifetime still **does not make it survive JVM crashes/restarts**. Conversely, `jdbc:h2:file:` can persist on disk, yet if stored on an ephemeral container volume wiped on redeploy, data is still lost.

PostgreSQL normally manages data files and transaction logs from the server process, yet if server storage is destroyed or durability settings are relaxed, running separately does not guarantee every commit survives every failure.

**Takeaway on these axes:** ask two separate questions: "Which process runs the engine?" and "Which failure domains does the data survive?" **Availability**—how long the service stays reachable—is a third question.

## 3. Request Path of a Write/Read

In Java, services and repositories generally stay agnostic to physical DB mechanics. Still, the execution paths differ:

```mermaid
sequenceDiagram
    actor Client
    participant Java as Java service
    participant Embedded as Embedded engine
    participant Local as Local DB file
    Client->>Java: Send write request
    Java->>Embedded: In-process JDBC / API call
    Embedded->>Local: Update pages/log per config
    Local-->>Embedded: Persist bytes
    Embedded-->>Java: Result / commit
    Java-->>Client: Response
```

```mermaid
sequenceDiagram
    actor Client
    participant Java as Java service + JDBC driver
    participant DB as DBMS server
    participant Storage as DB storage/log
    Client->>Java: Send write request
    Java->>DB: Send command over socket/protocol
    DB->>Storage: Record transaction per config
    Storage-->>DB: Complete required writes
    DB-->>Java: Result / commit
    Java-->>Client: Response
```

Embedded engines avoid a network round trip to the DBMS, yet still pay CPU, disk I/O, locking, index maintenance, and logging costs. Server models add connection management, network latency, and protocol serialization, in exchange for letting multiple clients share one DBMS-coordinated source of truth.

Every write path must distinguish `COMMIT` completion from `INSERT` execution and HTTP response delivery. If the connection drops right after commit, the client cannot tell whether the transaction finished. Idempotency and request-ID status lookups are needed in **both models** whenever clients retry.

## 4. JDBC Connection Examples in Java

Java applications use the same `java.sql.Connection`, `PreparedStatement`, and `ResultSet` APIs for H2 or PostgreSQL; differences lie in JDBC URLs, drivers, credentials, and DBMS-specific SQL/transaction behaviors.

### Embedded H2 Persisted to File

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

public final class EmbeddedExample {
    public static void main(String[] args) throws Exception {
        Files.createDirectories(Path.of("data"));

        // Requires H2 JDBC dependency on classpath.
        String url = "jdbc:h2:file:./data/catalog";

        try (Connection connection = DriverManager.getConnection(url);
             Statement statement = connection.createStatement()) {
            statement.executeUpdate(
                "CREATE TABLE IF NOT EXISTS setting (" +
                "setting_key VARCHAR(80) PRIMARY KEY, " +
                "setting_value VARCHAR(400) NOT NULL)");

            statement.executeUpdate(
                "MERGE INTO setting (setting_key, setting_value) " +
                "KEY (setting_key) VALUES ('language', 'vi')");

            try (ResultSet rows = statement.executeQuery(
                    "SELECT setting_key, setting_value FROM setting")) {
                while (rows.next()) {
                    System.out.println(rows.getString("setting_key")
                        + "=" + rows.getString("setting_value"));
                }
            }
        }
    }
}
```

Here, the app opens H2 inside the same JVM, and `./data` resolves **relative to the process working directory**, not relative to the JAR file. Container deployments require persistent volumes and explicit absolute or managed paths so upgrades never silently spin up a blank database elsewhere. The example uses H2-specific `MERGE ... KEY` syntax; migrating to PostgreSQL requires switching to its upsert syntax.

Successful connection does not imply backups, disk encryption, or safe file permissions. Specifically, never let two JVMs on two machines open an H2 file over a network filesystem; file locking and multi-process access must follow engine documentation.

### Standalone PostgreSQL Service

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class ServerExample {
    public static void main(String[] args) throws Exception {
        // Example: jdbc:postgresql://db.internal:5432/catalog
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        // Requires PostgreSQL JDBC dependency and a provisioned DB.
        try (Connection connection =
                    DriverManager.getConnection(url, user, password);
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT setting_key, setting_value " +
                 "FROM setting WHERE setting_key = ?")) {
            statement.setString(1, "language");
            try (ResultSet rows = statement.executeQuery()) {
                if (rows.next()) {
                    System.out.println(rows.getString("setting_value"));
                }
            }
        }
    }
}
```

PostgreSQL does not auto-create databases from a JDBC URL if missing; the `setting` schema must be initialized via migrations beforehand. These are **two independent snippets**: the PostgreSQL example queries an already-provisioned schema rather than reading the H2 file created earlier.

In real services, use a `DataSource` with an application/framework connection pool configured with connection limits and timeouts. Load credentials from a secrets manager and transmit over protected channels; never hardcode passwords or log them. Networked DBMS access also introduces firewalls/network policies, TLS, least-privilege roles, and monitoring.

## 5. Transactions and Concurrency: Similarities and Differences

Both embedded databases and standalone DBMSs **can support ACID** to the degree documented by each engine and configuration. Transactions, rollbacks, isolation, and constraints are not exclusive to server DBs. Differences usually center on **how the engine permits concurrent connections/processes** and resource limits.

| Aspect | Embedded Database | Standalone DBMS |
| --- | --- | --- |
| Multiple threads in one JVM | Typically opens multiple connections; engine manages locks per product design | Each thread/request borrows a pooled connection; server coordinates |
| Multiple independent Java processes | Often restricted by file locks and access protocols; engine-dependent | Multiple clients share one server and schema |
| Concurrent writes | SQLite uses a **single writer at a time** per database file; H2 has its own locking/tx modes | Server RDBMSs support many concurrent transactions with locks/MVCC and managed contention |
| Isolation | Support and semantics depend on engine/mode | Support and semantics depend on DBMS; identical level names do not guarantee identical behavior |
| Deadlocks / lock timeouts | Lock contention or busy errors can still occur | Deadlocks, serialization failures, and lock waits can occur |
| Sharing across instances | Hard if instances keep separate files; network-mounted files need extreme caution | Multiple instances share one server source with built-in coordination |

For example, enabling SQLite WAL mode lets readers and a writer coexist better than legacy journal modes, yet it **does not turn SQLite into an unbounded multi-writer system**. Embedded H2 file databases also enforce file locks; opening the file from another process while active fails unless an appropriate server/mode is used.

Concurrency errors still require business-layer handling. Suppose transferring money between two accounts: both `UPDATE` statements must share **one transaction**, checking sufficient balance atomically in the DB.

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance_minor BIGINT NOT NULL CHECK (balance_minor >= 0)
);

-- Execute within one transaction:
UPDATE account
SET balance_minor = balance_minor - ?
WHERE id = ? AND balance_minor >= ?;

UPDATE account
SET balance_minor = balance_minor + ?
WHERE id = ?;
```

After debiting, verify affected row count equals 1; after crediting, verify 1 as well. Roll back everything if either fails. For money, guard against integer overflow, verify currency units, and use request IDs/idempotency on uncertain commit retries rather than re-running both `UPDATE`s blindly.

### A JDBC Transaction Works Across Both Models

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

final class AccountTransfer {
    private final DataSource dataSource;

    AccountTransfer(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void transfer(long fromId, long toId, long amountMinor)
            throws SQLException {
        if (fromId == toId || amountMinor <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                try (PreparedStatement debit = conn.prepareStatement(
                        "UPDATE account SET balance_minor = balance_minor - ? " +
                        "WHERE id = ? AND balance_minor >= ?")) {
                    debit.setLong(1, amountMinor);
                    debit.setLong(2, fromId);
                    debit.setLong(3, amountMinor);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient balance");
                    }
                }

                try (PreparedStatement credit = conn.prepareStatement(
                        "UPDATE account SET balance_minor = balance_minor + ? " +
                        "WHERE id = ?")) {
                    credit.setLong(1, amountMinor);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account not found");
                    }
                }

                conn.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

This code underscores that transactions remain a **database boundary**, whether the DB runs inside the JVM or on a separate host. The example intentionally omits full financial safeguards such as authorization checks, retry deduplication, overflow protection, deadlock-safe retries, and ledger history inserted in the same transaction.

## 6. Data Sharing and Multi-Instance Deployment

Suppose a Java API scales out to three pods:

```text
Pod A + H2 file /data/orders.mv.db
Pod B + H2 file /data/orders.mv.db
Pod C + H2 file /data/orders.mv.db
```

Identical file paths **do not prove the pods share one file**: each pod usually has an isolated volume. Even if mounted on a shared network volume, most embedded engines are not designed for multi-host concurrent file writes like a distributed DBMS; you risk file-lock failures, corruption, or severe performance degradation.

A standard topology for multi-instance online services:

```mermaid
flowchart TB
    LB["Load balancer"] --> A["Java instance A"]
    LB --> B["Java instance B"]
    LB --> C["Java instance C"]
    A --> P[("DBMS primary")]
    B --> P
    C --> P
    P -. "Configured replication" .-> R[("Standby / read replica")]
    P -. "Backup / WAL archiving" .-> BK[("Backup storage")]
```

The DB server acts as a **shared source of truth**. This alone does not make the system HA: a lone primary without recovery is a single point of failure. Design pooling, timeouts, failover, backups, and consistency policies. Still, requests across all Java instances observe a unified store coordinated by the DBMS.

Conversely, an offline desktop app can keep **one embedded database per device**. When connectivity returns, a sync service ships changes to a central server. This architecture works well if equipped with event IDs, conflict resolution, retries, and versioned sync. Never assume "committed to the local embedded DB" means data has reached the central system.

## 7. Durability, Backups, and Recovery

Writing to a file does not mean data survives every failure. Distinguish:

1. **Committed transaction:** the engine acknowledges per its journal/WAL, flush, and storage policies.
2. **Surviving app restarts:** requires storage to persist across restarts at the expected path and format.
3. **Surviving disk/hardware failure:** requires backups or off-node replicas in another fault domain plus tested restores.
4. **Surviving a node outage with continued service:** requires HA/failover or fast recovery meeting RTO.
5. **Reverting logic bugs or accidental deletes:** requires backups/PITR; replication usually propagates mistakes to replicas too.

| Operational Item | Embedded Database | Standalone DBMS |
| --- | --- | --- |
| Data location | App manages file paths, volumes, and locations | DBA/platform manages DBMS data directories/storage |
| Backups | Use engine backup APIs or safe snapshots; avoid naive copying of live files | Logical backups, physical backups, WAL/binlog, and PITR per DBMS |
| Restores | Verify reopening files, integrity, and app/engine version compatibility | Verify cluster/schema restore, roles/privileges, transaction logs, and app connectivity |
| HA/failover | Custom app/device-level design or specialized product features | Built-in replication, promotion, and orchestration tooling |
| RTO/RPO | Measured until device/app resumes and data-loss window | Measured from API perspective post-failover/restore and data-loss window |

For example, copying a live SQLite file while writes occur **without engine-safe backup/snapshot APIs** can produce a corrupted copy, especially in WAL mode. H2 file DBs likewise require engine-supported backup procedures. In PostgreSQL, `pg_dump` gives logical backups, whereas point-in-time recovery typically combines base backups with retained WAL; pick tools to match RPO/RTO, dataset size, and restore speed.

If an embedded app stores files on a laptop disk, the app or user may trigger periodic backups. If a DB server holds company orders, centralized ops owns backups, permissions, and monitoring. **Different ownership does not make one model inherently safer.**

## 8. Security and Trust Boundaries

For embedded databases, the security boundary is the **OS and application process**. Anyone able to read the file or compromise the process can access data; filesystem permissions, encryption at rest, key protection, and export/backup policies matter. Desktop apps on user machines must never assume hiding the DB file path protects secrets.

For standalone DBMSs, there is an additional **network and DB-account boundary**: authentication, TLS, firewalls, role-based `SELECT/INSERT/UPDATE` grants, auditing, and secret rotation. Meanwhile, the network-exposed DB port and admin surfaces require hardening.

Shared principles across both models:

- Use `PreparedStatement` to bind **values**; never concatenate user input into SQL.
- Enforce authorization in business logic and DB constraints; never let tenant A read/modify tenant B rows just because they share a server.
- Encrypt sensitive data appropriately; restrict backup and key access; keep passwords/tokens out of logs.
- Validate client inputs, schema versions, and migrations before adding sensitive columns.
- Never expose admin consoles, the H2 web console, or public DB ports in production for debugging convenience.

A misconfigured DB server with overly broad roles can still leak data; an encrypted, well-backed-up, tightly scoped embedded DB can securely serve an offline product. Evaluate the real **threat model** and access paths.

## 9. Performance: Compare by Workload Rather Than Architectural Label

Embedded engines eliminate network round trips and protocol overhead for local calls. Yet when a single JVM handles API requests, SQL execution, page caches, and disk I/O, those workloads compete for the same CPU and RAM. A standalone DBMS adds a network hop, while dedicating isolated CPU/RAM/storage and serving many clients.

| Factor | Questions to Measure |
| --- | --- |
| Latency | How much time goes to JDBC, network, SQL execution, lock waits, and disk I/O? |
| Concurrency | How many true concurrent readers/writers exist? Is there single-writer or row-level contention? |
| Data size | Do hot data and indexes fit in memory cache, or do queries thrash disk pages? |
| Query pattern | Point lookups, OLTP transactions, or columnar scans/aggregations? |
| Multi-consumer access | Does one process own the data, or do multiple APIs/workers/reporting tools need access? |
| Backups and maintenance | Do backups, vacuum/compaction, migrations, or index rebuilds disrupt live traffic? |
| Reliability | After crashes, how much data is lost and how long does recovery take? |

For instance, embedded DuckDB suits local analytical scans and aggregations; a PostgreSQL server suits an OLTP API serving transactions from multiple services. That choice **does not rest solely on DuckDB being embedded or PostgreSQL being a server**, but on storage layout, optimizer, indexing, isolation, and workload.

Connection tuning differs too. In server mode, connection pools amortize connection setup and cap concurrent load; oversized pools can choke the DB. In embedded mode, opening excessive connections/transactions still increases contention without creating unlimited write throughput.

## 10. Choosing a Model for Real-World Scenarios

### Scenario A: Single-Machine Desktop/Offline App

A point-of-sale app runs on one terminal and must record sales and print receipts even offline. A file-backed embedded database is usually sensible if transaction support, capacity, and writer concurrency fit. Define storage paths, protect access keys, automate backups, test crash recovery, and build sync logic for when connectivity returns.

If multiple cashiers share one inventory simultaneously, decide: connect terminals to a central DB server, or give each terminal a local DB with sync? The second choice requires global IDs, change logs, conflict resolution, deduplication, and rules when two terminals sell the last unit in stock.

### Scenario B: Multi-Replica Spring Boot API

Multiple Java pods handle orders with thousands of concurrent reads/writes, needing shared state and failover when a node dies. A standalone DBMS is the natural choice for **shared business state**. Evaluate constraints, isolation, connection pooling, replicas/HA, backups, and migration tooling before rollout.

Embedded H2 may still hold ephemeral per-pod data or local caches, but separate per-pod DB files must never be treated as a unified source of truth without explicit sync.

### Scenario C: Unit and Integration Tests

In-memory H2 boots quickly for lightweight repository tests or basic SQL checks. However, **H2 is not behaviorally identical to PostgreSQL**: SQL dialect, data types, isolation, locking, migrations, query planners, indexes, and error behavior differ even in compatibility mode.

For logic relying heavily on PostgreSQL semantics, run integration tests against real PostgreSQL in isolation (e.g., via test containers in CI)—especially for constraints, transactions, concurrency, migrations, and timeouts. Never assume production works merely because in-memory H2 tests pass.

### Scenario D: Local Data Analytics

A Java laptop tool analyzing Parquet/CSV files—mostly scans and aggregations with minimal concurrent writes—suits an embedded analytical engine well. Once results must be shared concurrently across users with independent permissions, a centralized data service or controlled publication workflow may be needed.

## 11. Migrating from Embedded to Standalone DBMS: More Than Changing the JDBC URL

As a product grows from one JVM to multiple instances, storage may need to migrate. A safe migration plan covers:

1. **Inventory data and schema:** numeric types, strings, `NULL`s, timestamps/timezones, IDs, relationships, `UNIQUE`, `FOREIGN KEY`, schema versions, and dirty existing data.
2. **Define source of truth and cutover window:** when legacy writes stop, whether dual-write or incremental sync is needed, acceptable RPO/RTO.
3. **Author schema and migrations for target DB:** check type limits, SQL dialect, identity/sequences, indexes, isolation levels, and constraints.
4. **Export/import data:** use reliable tools or streaming ETL; preserve exact IDs, monetary units, timestamps, and encodings; handle invalid legacy rows.
5. **Reconcile:** verify row counts, business totals, checksums/IDs, and relationships; test key queries and concurrent updates.
6. **Switch application:** configure DataSource, pool, TLS, secrets, timeouts; rehearse migrations and rollback plans.
7. **Post-cutover verification:** monitor connection errors, latency, lock/index health, read/write correctness, and restores from fresh backups.

**SQL dialect difference example:** H2 `MERGE ... KEY` will not run verbatim on PostgreSQL; PostgreSQL typically uses `INSERT ... ON CONFLICT ...` for upserts. Review `TIMESTAMP` columns, date functions, `BOOLEAN` handling, string bounds, and generated-ID mechanisms too. A `DataSource` abstraction swaps connections, not dialect or concurrency assumptions.

Moving to a server DB also shifts operational duties: connection pools, role grants, secret storage, monitoring, backups, failover, and rolling schema upgrades across app versions. Conversely, moving from server DB to embedded offline files requires intentional sync and conflict design.

## 12. Decision Workflow and Exercises

Before choosing an engine, work through these steps:

```mermaid
flowchart TD
    A["Identify data and transaction requirements"] --> B{"How many processes read/write the same data?"}
    B -- "Single process/device" --> C{"Need offline operation / local data?"}
    C -- "Yes" --> D["Consider embedded engine + durable file"]
    C -- "No" --> E["Benchmark embedded vs. server on ops/load"]
    B -- "Multiple instances/services" --> F["Consider standalone DBMS / shared source of truth"]
    D --> G["Verify transactions, concurrency, backup, and restore"]
    E --> G
    F --> G
    G --> H["Measure RTO/RPO, security, performance, and cost"]
```

**Exercise A — Identify the model.** Three Java apps all bundle the PostgreSQL JDBC driver and connect to `db.internal:5432`. Where does the engine run? Why does bundling the driver in each JVM not mean there are three embedded databases?

**Exercise B — Choose a model.** A laptop work-journal app must work offline for a single user and stores critical data. Propose storage, backup, recovery, and online sync timing.

**Exercise C — Scaling to multiple pods.** A Spring Boot API uses `jdbc:h2:file:./data/orders`. When scaled to three pods, what data and file risks arise? Describe migrating to a standalone DBMS or explicit sync architecture.

**Exercise D — Transactions.** Two concurrent requests withdraw from one account, each exceeding the remaining combined balance. Write `UPDATE ... WHERE balance_minor >= ?`, check affected rows, and explain why checking balance in Java prior to `UPDATE` fails in both models.

**Exercise E — Backups.** A SQLite DB runs in WAL mode; an admin copies only the main file with a standard file copy command. What can go wrong? Design a safe backup and restore workflow using engine features.

**Exercise F — Testing.** Tests run on H2 while production uses PostgreSQL. List areas that must be re-verified on real PostgreSQL: upsert syntax, transaction isolation, `TIMESTAMPTZ`, unique constraints, migrations, and concurrency.

## 13. Selection Checklist

- [ ] Clearly distinguished whether the engine runs **in-process** or as an **independent service**, and whether storage is RAM or durable disk.
- [ ] Identified how many processes/instances share data and what write concurrency the engine supports.
- [ ] Defined data bounds, tables/keys/indexes, transactions, isolation, and integrity constraints.
- [ ] Provisioned paths/volumes/permissions for embedded DB files, or networking/TLS/secrets/pools for server DBs.
- [ ] Rehearsed restarts, crashes, disk loss, commit timeouts, and backup restores; measured RPO/RTO per scenario.
- [ ] Planned schema migrations, driver/dialect compatibility, backups, and version rollback.
- [ ] Measured latency, throughput, lock contention, data size, and backup/maintenance impact on real workloads.
- [ ] Enforced security policies, encryption as needed, access control, and SQL injection defenses in both models.
- [ ] Across multiple services or offline devices, established the **source of truth**, sync, idempotency, and conflict resolution.

**Selection principle:** embedded vs. standalone is primarily a question of **whose lifecycle and access boundary own the engine**. Choose based on data sharing, concurrency, recovery, security, and operations; then verify on real data and workloads. An on-disk embedded database can be a solid durable store for local applications; a standalone DBMS is usually better when multiple Java processes share business data requiring centralized management and recovery.
