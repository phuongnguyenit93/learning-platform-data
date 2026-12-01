# Building a Guarantee Matrix by Version, Storage Engine, and Effective Configuration

The DBMS name and isolation level listed in documentation are not enough to conclude which concurrency guarantees an application actually receives. The same product can change behavior depending on version, storage engine, table type, database-level configuration, session isolation level, and the actual statement executed. A connection in a connection pool can also have its isolation level set by the application to something different from the server default.

Therefore, when designing or investigating concurrency bugs, build a **guarantee matrix for the exact deployment environment**. The matrix records the running version and engine, effective configuration, prevented anomalies, required conditions, and verification evidence. It helps the engineering team answer concrete questions: do read queries use a snapshot or shared locks, can phantoms appear, is write skew prevented, how are lookups for non-existent rows protected, and which error types must the application retry.

## 1. Why Is Listing Only the Database Name and Isolation Level Not Enough?

Names such as READ COMMITTED, REPEATABLE READ, and SERIALIZABLE are starting points for describing behavior. They are not complete specifications of every internal mechanism in each product.

For example:

- PostgreSQL uses MVCC. READ UNCOMMITTED is treated like READ COMMITTED; REPEATABLE READ uses snapshot isolation and prevents phantom reads in PostgreSQL's implementation, yet write skew can still occur. SERIALIZABLE adds Serializable Snapshot Isolation (SSI) and can abort a transaction when it detects a non-serializable execution schedule.
- MySQL 8.4 defaults to REPEATABLE READ for InnoDB. A locking read on a unique index with a unique search condition locks a different scope than a range scan. MySQL also has other storage engines; MyISAM does not support transactions, savepoints, or XA like InnoDB.
- SQL Server can run READ COMMITTED using shared locks or row versioning depending on the database's READ_COMMITTED_SNAPSHOT option. SNAPSHOT is a separate level and requires ALLOW_SNAPSHOT_ISOLATION to be enabled. The defaults on on-premises SQL Server, Azure SQL Managed Instance, and Azure SQL Database are not completely identical.
- Oracle Database defaults to READ COMMITTED with statement-level snapshots. Oracle supports SERIALIZABLE and READ ONLY; it does not provide READ UNCOMMITTED or a separate REPEATABLE READ level like many other DBMSs.

As a result, a line such as "MySQL REPEATABLE READ prevents phantoms" or "SQL Server READ COMMITTED uses locks" can omit critical conditions. You must know the actual engine, indexes, database configuration, and running transactions.

## 2. Defining the Scope of the Matrix

Before recording guarantees, lock down the scope that the matrix describes. At a minimum, include:

| Component | Information to Record |
|---|---|
| Product | PostgreSQL, MySQL, SQL Server, Oracle, or compatible service |
| Version | Major, minor, patch/build, cumulative update, or release update |
| Edition/service | Community/Enterprise, SQL Server boxed, Azure SQL Database, Managed Instance, other cloud service |
| Storage engine/table type | InnoDB, MyISAM, NDB; disk-based or memory-optimized; table access method or special table type |
| Database configuration | Default isolation, row-versioning options, durability options, lock/predicate settings |
| Session configuration | Isolation level, autocommit, session variables, transaction options |
| Transaction configuration | SET TRANSACTION statements, locking hints, read-only/read-write, timeouts |
| Schema and indexes | Primary key, unique index, composite index, partitioning, foreign keys, constraints |
| Access path | Index seek, index range scan, table scan, execution plan |
| Application | Driver, connection pool, ORM, middleware that can alter isolation or retries |

The scope should specify the database, schema, or table group being examined. In MySQL, a single database can contain tables using different engines. In SQL Server, disk-based tables and memory-optimized tables have different concurrency mechanisms. For PostgreSQL, record the table access method or special extensions if present; do not treat it as equivalent to MySQL's pluggable storage engine model.

The version must also be sufficiently detailed. Writing "PostgreSQL 18" is better than "PostgreSQL", but production environments also need the minor release and update timestamp. For SQL Server, record the build/CU; for Oracle, record the release and Release Update; for MySQL, record the exact server version and the storage engine of each key table.

## 3. Distinguishing the Types of Guarantees to Include in the Matrix

Do not lump all concurrency anomalies into a single "ACID" column. Record each property or execution schedule that the business logic needs to protect.

| Anomaly/Guarantee | Question to Answer |
|---|---|
| Dirty read | Can a transaction read uncommitted changes from another transaction? |
| Non-repeatable read | Can re-reading the same row within the same transaction see a newly committed value? |
| Phantom | Can re-running the same predicate see additional or missing rows? |
| Lost update | Can two transactions updating based on the same old value overwrite and lose one change? |
| Write skew | Can two transactions reading the same multi-row condition and writing different rows both commit and violate an invariant? |
| Read-your-writes | Does a transaction see changes that it performed itself? |
| Missing-row race | Are two transactions that both check for a non-existent row and then both insert coordinated? |
| Same-row write conflict | When two transactions modify the same row, how is it handled—waiting, conflict detection, or abort? |
| Predicate/range protection | Are new rows matching a query condition blocked, or do they cause the transaction to abort? |
| Deadlock | How does the DBMS detect wait cycles and choose a victim? |
| Commit durability | When commit returns success, under what configuration is data flushed or replicated? |

The anomalies above are not interchangeable. For example, preventing dirty reads does not mean preventing write skew. Preventing phantoms in one type of read also does not mean every aggregate invariant is protected. Crash recovery is a different axis from isolation between concurrent transactions.

## 4. Status Conventions in the Matrix

Use a clear set of statuses instead of a simple "yes/no" mark:

- **Guaranteed:** the behavior is protected by the engine under the documented configuration and scope.
- **Conditional:** holds only when conditions are met, such as the right storage engine, index, isolation level, locking hint, or all write paths following the same protocol.
- **Not guaranteed:** a transaction can encounter that anomaly; additional constraints, locks, or application-level design are required.
- **Not applicable:** the feature does not exist in the engine or table type under consideration.
- **Unverified:** no evidence yet from actual configuration or testing. Never change this status to "Guaranteed" on assumption.

For example, "conditional range lock" must include the conditions: SQL Server SERIALIZABLE with an appropriate access path; or InnoDB REPEATABLE READ with a locking read and an appropriate index. Do not write generally that "the database has range locks" while omitting the specific scope.

## 5. Reference Matrix by Product

The table below is a **reference baseline for starting an investigation**, based on current product documentation listed in the references section. It does not replace inspecting the actual version and configuration of the running environment.

| Product/Reference Scope | Default and Read Model | Locking/Range and SERIALIZABLE | Items to Verify |
|---|---|---|---|
| MySQL 8.4, InnoDB tables | InnoDB defaults to REPEATABLE READ. A consistent nonlocking read in a transaction uses a read view according to the isolation level rules. | Locking reads/DML on a unique index with a unique search condition normally lock the found record; other conditions can lock an index range using gap/next-key locks. SERIALIZABLE increases protection and changes how SELECTs are handled in a transaction. | Engine of each table; transaction_isolation; autocommit; indexes/access paths; gap-lock behavior; InnoDB version. |
| MySQL 8.4, MyISAM tables | No transaction semantics like InnoDB. | No InnoDB-style row-level transactional locking or transaction rollback. | SHOW ENGINES and ENGINE of each table. Do not apply the InnoDB matrix to MyISAM. |
| PostgreSQL 18 | Defaults to READ COMMITTED; each statement gets its own snapshot. READ UNCOMMITTED is treated as READ COMMITTED. REPEATABLE READ uses a transaction-level snapshot. | REPEATABLE READ prevents phantoms under PostgreSQL's implementation but can allow write skew. SERIALIZABLE uses SSI; predicate tracking may result in a serialization failure rather than blocking all writes. | Transaction isolation; table access method/extensions; execution plans; predicate-lock promotion and max_pred_locks_*; whether the application retries SQLSTATE 40001. |
| SQL Server (Database Engine) | READ COMMITTED is the default. With READ_COMMITTED_SNAPSHOT OFF, reads use shared locks; when ON, READ COMMITTED uses statement-level row versions. SNAPSHOT uses transaction-level row versions. | REPEATABLE READ holds read locks on read rows, yet phantoms can still occur. SERIALIZABLE uses key-range locks. | Build/CU; is_read_committed_snapshot_on; snapshot_isolation_state_desc; table type; optimized locking/ADR if supported by the version. |
| Azure SQL Database | READ_COMMITTED_SNAPSHOT defaults to ON; SNAPSHOT may be enabled by service default. | Still verify the actual transaction level and database options; do not carry boxed SQL Server defaults over to Azure SQL Database. | Service/region/tier, database options, and current configuration via sys.databases. |
| Oracle Database 26 | READ COMMITTED is the default and provides statement-level read consistency. Oracle does not allow dirty reads; there is no READ UNCOMMITTED or separate REPEATABLE READ level. | SERIALIZABLE and READ ONLY provide transaction-level read consistency. Writing to a row already modified and committed by another transaction after start time may raise ORA-08177. | Release Update; COMPATIBLE; transaction type; how the application sets SET TRANSACTION; undo capacity/retention and how serialization errors are handled. |

### 5.1. MySQL: The Engine Is Part of the Contract

In MySQL, do not record only the server version. Record the engine of every table participating in the transaction.

InnoDB supports transactions, row-level locking, foreign keys, and savepoints. MyISAM does not support transactions, XA, or savepoints. MySQL also has NDB and other specialized engines with their own models.

You can gather initial information with:

~~~sql
SELECT
    VERSION() AS server_version,
    @@version_comment AS distribution,
    @@transaction_isolation AS session_isolation,
    @@global.transaction_isolation AS global_isolation,
    @@default_storage_engine AS default_engine,
    @@autocommit AS autocommit,
    @@innodb_flush_log_at_trx_commit AS innodb_flush_log_at_trx_commit,
    @@sync_binlog AS sync_binlog;

SHOW ENGINES;

SELECT TABLE_SCHEMA, TABLE_NAME, ENGINE
FROM information_schema.tables
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_TYPE = 'BASE TABLE';
~~~

The value of default_storage_engine only indicates the default engine when creating new tables. It does not prove that older tables use that engine. Check the ENGINE column of the exact tables involved in the transaction.

For InnoDB, record both the isolation level and the statement type. Under REPEATABLE READ, a plain SELECT typically uses a snapshot; SELECT ... FOR UPDATE and UPDATE/DELETE use locking mechanisms on indexes. Unique equality lookups, range scans, and queries missing an index can have different locking scopes. Under READ COMMITTED, InnoDB generally does not use gap locks for normal index searches/scans, except in cases such as foreign key checks and duplicate key checks.

### 5.2. PostgreSQL: Distinguishing Snapshot from SSI

PostgreSQL does not have per-table storage engine choices in the InnoDB/MyISAM style. The transaction manager, MVCC, and locking are server-wide mechanisms. The default table access method is heap; if the environment installs an extension or another access method, record it because it affects how data is stored and must be verified against the extension's documentation.

Retrieve relevant session and configuration details:

~~~sql
SELECT version();

SHOW default_transaction_isolation;
SHOW transaction_isolation;
SHOW synchronous_commit;
SHOW fsync;

SHOW max_pred_locks_per_transaction;
SHOW max_pred_locks_per_relation;
SHOW max_pred_locks_per_page;
~~~

default_transaction_isolation is the default for new transactions; transaction_isolation reflects the current transaction/session in the execution context. Inspect this on an actual connection that the application obtains from the pool, after any interceptors or initialization SQL have run.

In PostgreSQL 18, READ COMMITTED creates a snapshot per statement. REPEATABLE READ holds a transaction-level snapshot; this implementation prevents phantom reads but can still allow write skew. SERIALIZABLE tracks read-write dependencies with SSI and may abort a transaction with a serialization failure. SIREAD predicate locks are tracking metadata for SSI, not gap locks that block inserts the way InnoDB does.

The max_pred_locks_* parameters affect the number of predicate locks and when the system merges tracked scopes. When predicate locks are promoted from page/tuple to relation level, the serialization failure rate can rise due to the broader tracked scope. This is why configuration and access paths must be recorded in the matrix; an increase in aborts should not be interpreted as SERIALIZABLE losing its guarantee.

### 5.3. SQL Server: Two Row-Versioning Options Must Be Recorded Separately

In SQL Server, READ COMMITTED can use locking or row versioning. Record separately:

- READ_COMMITTED_SNAPSHOT (RCSI): READ COMMITTED reads row versions at the statement level.
- ALLOW_SNAPSHOT_ISOLATION: allows transactions to request SNAPSHOT with transaction-level snapshots.

These are two distinct options. Enabling RCSI does not automatically mean the application is running SNAPSHOT; enabling ALLOW_SNAPSHOT_ISOLATION also does not automatically switch every READ COMMITTED transaction to snapshot.

You can inspect the current database with:

~~~sql
SELECT
    name,
    compatibility_level,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc,
    is_accelerated_database_recovery_on
FROM sys.databases
WHERE name = DB_NAME();
~~~

On versions that support optimized locking, you can also check the is_optimized_locking_on column or the corresponding database property. Do not run a query referencing columns that do not exist on older builds; determine the version first and then use the matching catalog schema.

Key points:

- Boxed SQL Server and Azure SQL Managed Instance default to RCSI OFF; Azure SQL Database defaults to RCSI ON according to service documentation. Read the actual database values.
- SNAPSHOT requires ALLOW_SNAPSHOT_ISOLATION ON; user database defaults differ across services.
- REPEATABLE READ holds locks on data already read, but does not prevent all new rows matching a predicate.
- SERIALIZABLE uses key-range locks to protect locked ranges.
- Memory-optimized tables have a different concurrency model and isolation enforcement than disk-based tables; do not apply conclusions about traditional row locks directly to them.
- Optimized locking is a version- and configuration-dependent feature; current documentation requires ADR before enabling it, and RCSI enables full use of certain components such as lock-after-qualification.

### 5.4. Oracle: Different Isolation Levels and Snapshot Scope

Oracle Database defaults to READ COMMITTED. Each query sees data committed before the query began. When a transaction sets SERIALIZABLE, statements use a snapshot of the data as of the transaction's start time, plus changes made by that transaction itself. Oracle also has a READ ONLY mode for read-only transactions.

Oracle does not provide READ UNCOMMITTED and does not have a separate REPEATABLE READ level like some other DBMSs. When a SERIALIZABLE transaction attempts to update a row already modified and committed by another transaction after its start time, Oracle can return ORA-08177.

With Oracle, do not look for a single configuration variable representing the effective isolation level. Inspect how the application starts transactions, SET TRANSACTION/ALTER SESSION statements, the framework transaction manager, and the actual transaction type. SET TRANSACTION ISOLATION LEVEL must be executed at a valid point according to Oracle's transaction rules.

In addition to isolation, record the release/update, COMPATIBLE, undo configuration, and the undo retention capacity needed for consistent reads. Undo retention and undo space affect the ability to reconstruct older versions; they are not another isolation level.

## 6. Phenomenon-by-Phenomenon Matrix: Example of Recording Results

The table below illustrates how to record guarantees at a conceptual level. Each cell still needs to be confirmed against the real system's version and configuration.

| Phenomenon | InnoDB REPEATABLE READ | PostgreSQL REPEATABLE READ | SQL Server REPEATABLE READ | Oracle READ COMMITTED |
|---|---|---|---|---|
| Dirty read | Guaranteed not to read uncommitted data | Guaranteed; READ UNCOMMITTED also maps to READ COMMITTED | Guaranteed | Guaranteed |
| Re-reading the same row | Consistent read uses snapshot; locking read has separate rules | Transaction snapshot is stable | Read locks are held until end of transaction on rows read | Each query has its own snapshot; a later query can see new commits |
| Phantoms on repeated reads | Consistent read keeps snapshot; locking range read uses gap/next-key under conditions | REPEATABLE READ does not see phantoms under PostgreSQL's implementation | Can occur | Can occur between two queries |
| Write skew on different rows | Can occur under snapshot isolation without coordination | Can occur | SNAPSHOT also requires reviewing multi-row invariants; REPEATABLE READ is insufficient to protect all predicates | READ COMMITTED can encounter races when checking aggregates then writing |
| Predicate protection | Conditional on index, locking read, and isolation | SSI only at SERIALIZABLE; predicate tracking may abort | Key-range locks at SERIALIZABLE | SERIALIZABLE or appropriate application/constraint mechanism |
| Non-existent row | Gap scope depends on index, search condition, and isolation | FOR UPDATE does not lock non-existent rows; SERIALIZABLE SSI tracks predicates | SERIALIZABLE can lock key ranges | Row locks do not lock non-existent rows; requires constraints or other coordination |
| Retry after conflict | Deadlock/timeout per InnoDB error; aborted transaction must be re-run | Serialization failure 40001; retry entire transaction | Deadlock victim/update conflict per error number; new transaction | ORA-08177 for serialization conflict; handle transaction per policy |

Do not compare cells by counting checkmarks. Ask which guarantee the business logic needs and identify the actual mechanism providing that guarantee. For example, PostgreSQL REPEATABLE READ and SQL Server REPEATABLE READ share a name but do not share the same phantom behavior. Oracle READ COMMITTED and PostgreSQL READ COMMITTED both have statement-level snapshots, yet locking details and writer interactions differ.

## 7. Do Not Conflate Isolation with Durability and Replication

A complete matrix can contain multiple groups of guarantees, but they must be kept separate:

**Isolation/concurrency:** what data a transaction sees, what it locks, which anomalies are prevented, and which conflict errors can be returned.

**Atomicity:** changes of a transaction are committed or rolled back together within the scope of engines participating in the transaction. With MySQL, confirm that the involved tables use a transactional engine; an operation touching a nontransactional table does not have the same rollback semantics as InnoDB.

**Durability:** how durably a commit is persisted. For example, MySQL has innodb_flush_log_at_trx_commit and sync_binlog; PostgreSQL has fsync and synchronous_commit; SQL Server has delayed durability and ADR; Oracle has commit write options and redo/standby configuration. Do not infer commit durability solely from SERIALIZABLE.

**Replication/failover:** confirming whether a commit on the primary means the data is already on a synchronous replica. Synchronous/asynchronous replication policies, failover, and replication lag need their own section in the matrix.

If a business requirement states "once committed, data is not lost on power outage" or "once acknowledged, a replica failover must also have the data," record that requirement separately and verify the exact durability/replication options. Isolation level does not answer this question.

## 8. Collect Effective Configuration, Not Just Intended Configuration

Configuration in deployment files or IaC shows how the system is intended to run. Runtime configuration shows how the instance is actually running. Both must be reconciled.

Collection procedure:

1. Record server version, edition, patch/build, and deployment service.
2. Read the engine of each involved table.
3. Read global and database-level configuration.
4. Open a connection through the application's actual path and read session settings.
5. Start a sample transaction and confirm the effective isolation level.
6. Check whether the ORM, driver, connection pool, middleware, or SQL hints alter configuration.
7. Record schema, indexes, constraints, and execution plans of critical queries.
8. Save results together with timestamp, environment, and query execution privileges.

Do not run checks only on an administrative connection. A connection pool may initialize sessions with custom SQL, reuse connections carrying stale state, or set isolation levels at transaction boundaries. Inspect a connection obtained from the pool after the application has applied all initialization rules.

## 9. Record Evidence for Each Cell

Each guarantee in the matrix should have verifiable evidence:

| Evidence Type | Example |
|---|---|
| Version documentation | Documentation page for the exact major/minor release, without assuming newer-version docs apply unverified |
| Runtime config | Output from SHOW, @@variable, sys.databases, catalog views, or Oracle parameters |
| Schema | DDL, storage engine, primary/unique keys, foreign keys, check constraints |
| Execution plan | Index seek/scan, range scan, table scan, predicate used |
| Lock/version evidence | Lock waits, deadlock graphs, pg_locks, performance_schema.data_locks, sys.dm_tran_locks, corresponding diagnostic tools |
| Concurrency test | Two or more sessions synchronized with barriers, recording commit/abort outcomes and final state |
| Application evidence | Framework-configured isolation, retry policy, connection pool initialization, and transaction boundaries |

Record the collection date and exact build. When upgrading the database, changing engines, modifying indexes, or editing configuration, mark the matrix as needing re-verification. An outdated matrix does not automatically remain valid after environment changes.

## 10. Designing Test Cases for Each Guarantee

You cannot confirm write skew with a unit test that calls a service twice sequentially. You must create a reproducible concurrent schedule.

Example write skew test:

1. Create two doctor rows both currently on call.
2. Open two independent connections.
3. Set the isolation level matching the configuration being verified.
4. Both T1 and T2 read the count of on-call doctors before either transaction commits.
5. T1 updates doctor row 1; T2 updates doctor row 2.
6. Synchronize commit timing or let the engine coordinate.
7. Record which transaction commits and which is aborted.
8. Verify the invariant after both finish.

Other schedules to test separately:

- **Dirty read:** T1 updates without committing; T2 attempts to read.
- **Non-repeatable read:** T1 reads a row twice, T2 updates and commits in between.
- **Phantom:** T1 reads a predicate, T2 inserts a new row matching the predicate, T1 reads again.
- **Missing-row race:** T1 and T2 both look up a non-existent key and then both insert.
- **Lost update:** two transactions read the same value, compute a new value, and write.
- **Deadlock:** two transactions lock resources in opposite orders.
- **Durability:** commit, then verify recovery under a controlled crash/failover scenario.

Every test must record the engine, isolation level, session settings, indexes, and execution plan. Otherwise, the result only describes a single run without proving which configuration produced it.

## 11. Deployment Matrix Template to Fill for Real Environments

Use the template below for each environment (development, staging, production). Split rows by database/schema or table group if engines or configurations differ.

~~~text
ENVIRONMENT:
COLLECTION TIMESTAMP:
DATABASE/CLUSTER:
PRODUCT:
VERSION / PATCH / BUILD:
EDITION / CLOUD SERVICE:
DATABASE / SCHEMA:
STORAGE ENGINE / TABLE TYPE:
TABLE ACCESS METHOD:
DEFAULT ISOLATION:
EFFECTIVE SESSION ISOLATION:
TRANSACTION OVERRIDES:
AUTOCOMMIT:
ROW VERSIONING OPTIONS:
LOCK/PREDICATE OPTIONS:
DURABILITY OPTIONS:
REPLICATION / FAILOVER MODE:
SCHEMA / INDEX / CONSTRAINT:
APPLICATION DRIVER / ORM / POOL:
QUERY PLAN EVIDENCE:
TEST RUN ID:

GUARANTEES:
- Dirty read:
- Non-repeatable read:
- Phantom:
- Lost update:
- Write skew:
- Missing-row race:
- Same-row write conflict:
- Predicate/range protection:
- Deadlock behavior:
- Serialization failure behavior:
- Commit durability:
- Replica/failover guarantee:

STATUS PER GUARANTEE:
- Guaranteed / Conditional / Not guaranteed / Not applicable / Unverified

CONDITIONS AND EVIDENCE:
- Configuration:
- Schema/index:
- Version documentation:
- Test results:
- Limitations:
- Re-verification due date:
~~~

Do not fill in "Guaranteed" if you have only read general documentation without verifying the engine and configuration. If you lack permission to view runtime config, mark "Unverified" and clearly state what is missing.

## 12. Updating the Matrix When the Environment Changes

The matrix must be maintained as part of operational and data design documentation.

Changes that must trigger re-verification:

- Upgrading major/minor versions or installing patches/CUs/RUs.
- Migrating from MyISAM to InnoDB or changing storage engines.
- Enabling/disabling RCSI, SNAPSHOT, optimized locking, or changing default isolation.
- Changing autocommit or transaction settings in the connection pool.
- Changing indexes, partitioning, table types, or execution plans.
- Switching from self-managed to a managed database service.
- Changing synchronous/asynchronous replication or durability policy.
- Updating an ORM, driver, or framework that may set isolation/hints.

When upgrading, do not merely compare release notes. Re-run critical concurrency schedules in a production-like environment and compare against previous results. Record the differences: which changes are new defaults, which come from configuration, and which come from access paths.

## 13. Conclusions You Should Not Draw from the Matrix

- Do not conclude two DBMSs provide the same guarantees just because both list REPEATABLE READ.
- Do not conclude an entire MySQL database uses InnoDB just because InnoDB is the default engine.
- Do not conclude SQL Server READ COMMITTED always uses shared locks when RCSI might be enabled.
- Do not conclude PostgreSQL REPEATABLE READ is equivalent to SERIALIZABLE just because phantom reads are prevented.
- Do not conclude SELECT ... FOR UPDATE protects non-existent rows in every engine.
- Do not conclude SERIALIZABLE will never deadlock or never require retries.
- Do not conclude a committed transaction is durable on replicas solely from the isolation level.
- Do not conclude global configuration equals the effective configuration of connections used by the application.

A good matrix states clearly which guarantee is provided, where, under what conditions, and which evidence proves it. If a cell depends on an index, transaction hint, storage engine, or database option, record it directly in the cell or in its accompanying conditions.

## 14. Guarantee Matrix Completion Checklist

- [ ] Record the exact product, version, patch/build, and edition/service.
- [ ] Identify the engine or table type of each table in the transaction.
- [ ] Distinguish default isolation from effective session and transaction isolation.
- [ ] Record relevant row versioning, gap/key-range/predicate locking configurations.
- [ ] Record schema, unique constraints, indexes, partitions, and execution plans.
- [ ] Separate dirty read, non-repeatable read, phantom, lost update, and write skew.
- [ ] Evaluate lookups for non-existent rows and predicate reads separately.
- [ ] Record deadlock, serialization failure, lock timeout, and retry policies.
- [ ] Separate isolation from atomicity, durability, and replication.
- [ ] Provide runtime evidence and concurrency tests for every critical guarantee.
- [ ] Label "Unverified" whenever evidence is missing.
- [ ] Define triggers to update the matrix after every version, engine, or configuration change.

Building a guarantee matrix turns vague assumptions about a database into a verifiable engineering contract. Version identifies the product's feature set and changes; storage engine or table type determines how transactions and locks are applied; database, session, and transaction configurations determine the active mode; schema and access path determine which resources are read or locked. Only when all these dimensions are recorded and confirmed through concurrency testing can a team rely on the matrix to design transactions, choose constraints, handle retries, and assess the impact of an upgrade.

## Official Reference Documentation

- [MySQL 8.4 — InnoDB Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)
- [MySQL 8.4 — InnoDB Locking](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html)
- [MySQL 8.4 — Alternative Storage Engines](https://dev.mysql.com/doc/refman/8.4/en/storage-engines.html)
- [PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html)
- [PostgreSQL 18 — Lock Management](https://www.postgresql.org/docs/18/runtime-config-locks.html)
- [SQL Server — Transaction Locking and Row Versioning Guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-transaction-locking-and-row-versioning-guide?view=sql-server-ver17)
- [SQL Server — SET TRANSACTION ISOLATION LEVEL](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql?view=sql-server-ver17)
- [SQL Server — Optimized Locking](https://learn.microsoft.com/en-us/sql/relational-databases/performance/optimized-locking?view=sql-server-ver17)
- [Oracle Database 26 — Data Concurrency and Consistency](https://docs.oracle.com/en/database/oracle/oracle-database/26/cncpt/data-concurrency-and-consistency.html)
- [Oracle Database 26 — Database Development Guide](https://docs.oracle.com/en/database/oracle/oracle-database/26/adfns/database-development-guide.html)
