# Default Levels Do Not Replace Reading Your DBMS Documentation

When an application opens a transaction without declaring an isolation level, it is tempting to assume the database will always use a familiar default like `READ COMMITTED` or `REPEATABLE READ`. That assumption is not safe enough. **The default isolation depends on the DBMS, version, database/session configuration, driver, and how the framework manages transactions.** Even when two DBMSs both report `REPEATABLE READ`, how they create snapshots, handle locks, phantoms, and write conflicts can still differ.

Therefore, when designing or investigating a concurrency bug, you cannot rely solely on an isolation level name in code, an outdated config value, or knowledge of another DBMS. You must identify the actual database, read the documentation for that exact version, check the effective configuration on the running connection, and verify behavior against business invariants.

## 1. What Is the Default Isolation Level?

An isolation level specifies how a transaction observes and interacts with changes made by other transactions. It is part of the concurrency contract between the application and the database management system.

The **default isolation level** is the level applied by the DBMS when a transaction does not request another level within the effective configuration scope. The applied level can be influenced by:

- The built-in default of the DBMS or running version.
- Settings at the database, server, session, or connection level.
- Configuration commands sent by the application when opening or starting a transaction.
- A connection pool reusing a session and leftover transaction state.
- A framework/transaction manager specifying a concrete isolation or using `DEFAULT` to inherit from the resource.
- The driver and how integration passes transaction attributes to the server.

There is no rule that every database must choose `READ COMMITTED`, or that every Java application has the same isolation simply because it uses JDBC or Spring.

### Distinguish Three Concepts

| Concept | Meaning | Example Question to Answer |
| --- | --- | --- |
| **DBMS default** | Default defined by engine/configuration when no override exists | What level does this database use by default? |
| **Session/connection setting** | Current level of the executing connection | What level is this pooled connection currently using? |
| **Effective transaction isolation** | Level applied to a specific transaction after commands and framework settings | What snapshot semantics does this running transaction actually have? |

The three values may match, but do not assume they do. For instance, a database might default to `READ COMMITTED`, a session might be configured to `REPEATABLE READ`, and a specific transaction might set `SERIALIZABLE`. When a transaction finishes, how session settings are restored also depends on how the DBMS and driver manage them.

## 2. Why a Default Level Is Not Sufficient as a Design Basis

Isolation levels have standardized names, yet implementations across DBMSs can differ. A level name is a starting point for reading documentation, not sufficient proof of which transaction schedules are allowed.

For example, the same name `REPEATABLE READ` may be implemented using locking, snapshot isolation, or a hybrid mechanism. These questions must be answered using the engine's documentation:

- Do two `SELECT`s of the same row within one transaction see the same version?
- Can a transaction see newly inserted rows matching a predicate after the first read?
- Does a read query hold locks until commit or use a lock-free snapshot?
- Can two transactions writing different rows while violating an aggregate invariant both commit?
- When a transaction updates a row already modified by another transaction, does the engine wait, re-evaluate the condition, raise an error, or abort the transaction?
- Does isolation apply identically to locking reads, nonlocking reads, DDL, sequences, or queries routed to replicas?

Knowing only the default level will not answer all of these questions.

### An Isolation Name Does Not Imply a Single Algorithm

For instance, PostgreSQL implements `REPEATABLE READ` using snapshot isolation. Ordinary queries in the same transaction use a consistent snapshot, yet write skew can still occur if two transactions update different rows based on the same aggregate condition. PostgreSQL's `SERIALIZABLE` adds dependency detection to ensure serial-equivalent outcomes and may abort transactions requiring retry.

MySQL/InnoDB has locking reads, consistent nonlocking reads, undo versions, and its own next-key/gap locking rules. InnoDB's `REPEATABLE READ` is often the default in common installations, yet plain `SELECT` behaves differently from locking reads (`SELECT ... FOR UPDATE` or `FOR SHARE`).

SQL Server has options based on locking or row versioning; `READ COMMITTED` can use locking or row-versioned reads depending on the `READ_COMMITTED_SNAPSHOT` setting. `SNAPSHOT` isolation also must be enabled at the database level before a transaction can use it.

Oracle Database uses a consistent read model and its default transaction isolation is typically `READ COMMITTED`; `SERIALIZABLE` and read-only transactions have their own semantics. Do not carry PostgreSQL terminology or commands over to Oracle unchanged.

These differences show that the same label does not guarantee the same actual behavior. Read the sections on transaction isolation, concurrency control, locking, row versioning, and recovery in the documentation for your exact DBMS/version.

## 3. Examples of Different Defaults Across DBMSs

This table serves as a high-level orientation for common relational DBMSs. Defaults can be altered by configuration, version, managed services, or how the application starts transactions; always verify on the running environment.

| DBMS | Common Default Level | Points to Check in Documentation |
| --- | --- | --- |
| **PostgreSQL** | `READ COMMITTED` | Each statement usually takes a new snapshot; `REPEATABLE READ` uses a transaction snapshot; `READ UNCOMMITTED` behaves like `READ COMMITTED`. |
| **MySQL / InnoDB** | `REPEATABLE READ` in typical InnoDB configurations | Distinguish consistent reads from locking reads; check `transaction_isolation`, table engine, and gap/next-key locking. |
| **SQL Server** | `READ COMMITTED` | Check `READ_COMMITTED_SNAPSHOT`, `ALLOW_SNAPSHOT_ISOLATION`, and session isolation. |
| **Oracle Database** | `READ COMMITTED` | Understand statement-level consistent reads, transaction-level `SERIALIZABLE`, and read-only transactions. |
| **SQLite** | Should not be mapped simply onto the same isolation matrix as server DBMSs | Read journal/WAL mode, transaction mode, and locking/snapshot behavior for your SQLite version. |

Do not use this overview table as deployment configuration. Treat it as an initial checklist for opening the official documentation and confirming active settings.

## 4. Defaults Can Be Overridden at Multiple Levels

The default isolation is not necessarily a single immutable constant. A system can change it at different levels.

### Server/Database Level

A DBA or deployment configuration can set default behavior for new connections or a specific database. Some settings only enable/disable the ability to use a certain isolation rather than changing the default level. For example, SQL Server requires enabling `ALLOW_SNAPSHOT_ISOLATION` before a session can select `SNAPSHOT`; this does not mean the server automatically switches all transactions to snapshot.

### Session/Connection Level

A connection can alter its isolation level using DBMS statements or the JDBC API. That setting can persist for the rest of the session if not reset. In a connection pool, one physical connection is reused across many requests; if session state leaks from a prior request, a subsequent request may run with an unexpected isolation level.

### Transaction Level

A transaction can specify its own level if the DBMS permits it. In PostgreSQL, `SET TRANSACTION ISOLATION LEVEL ...` must be set before any query/statement affecting the transaction. Other DBMSs have their own timing and syntax rules.

### Framework Level

Spring `@Transactional` has an `isolation` attribute. The value `Isolation.DEFAULT` instructs it to use the datastore/connection's default isolation. If explicitly declared, the transaction manager attempts to set that level according to resource capabilities. A framework cannot invent semantics that the DBMS does not support.

Example:

~~~java
@Transactional
public OrderSummary loadSummary(long orderId) {
    // Isolation not declared: framework uses DEFAULT.
    // Must verify the actual connection/DBMS default.
    return repository.loadSummary(orderId);
}

@Transactional(isolation = Isolation.REPEATABLE_READ, readOnly = true)
public AuditReport loadConsistentReport(long reportId) {
    // Requests transaction manager to set REPEATABLE_READ.
    // Actual behavior still depends on DBMS and transaction context.
    return reportRepository.load(reportId);
}
~~~

The annotation above does not prove by itself that a new transaction was created. If the method joins an outer transaction via propagation, the existing transaction's attributes and how the transaction manager handles overrides determine the result. With typical Spring proxies, self-invocation can also bypass the proxy so the annotation is not applied as expected.

## 5. Identify the DBMS and Version Before Reading Documentation

Before reading the isolation section, know precisely what the system is connecting to. A local configuration may differ from staging, production, or a managed database. A driver may also connect to a proxy, cluster endpoint, or replica rather than the instance a developer thinks is being used.

Information to verify:

1. Engine name and edition/service (PostgreSQL, MySQL, SQL Server, Oracle, SQLite, or compatible service).
2. Exact server version, not just driver version.
3. Storage engine of the relevant tables, such as InnoDB in MySQL.
4. Database-level settings affecting isolation or row versioning.
5. Connection/session settings at the time the request runs.
6. Transaction manager, propagation, and isolation configured in the application.
7. Whether the connection pool resets state when a connection is returned.
8. Routing: whether queries are routed to a primary, replica, or proxy endpoint.

Do not deduce the DBMS from dependencies in a build file. An application with a PostgreSQL JDBC library could still use another driver under a different profile or connect to a compatible service. Reliable verification comes from the active connection's metadata and the deployed environment configuration.

## 6. How to Check the Current Level by DBMS

The commands below are diagnostic examples, not universal configuration scripts. Metadata access permissions vary; some values report the current session while others report the default for new connections. Cross-check against documentation for the running version.

### PostgreSQL

Check the session's current isolation level and the configured default value:

~~~sql
SHOW transaction_isolation;
SHOW default_transaction_isolation;

SELECT current_setting('transaction_isolation') AS current_level,
       current_setting('default_transaction_isolation') AS configured_default;
~~~

`SHOW transaction_isolation` reports the setting applying to the current transaction/session context per server state. `default_transaction_isolation` is the default configuration for new transactions when no override exists. When inspecting inside an already-started transaction, make sure the diagnostic query is not accidentally executed on a different session/connection.

### MySQL / InnoDB

On modern MySQL versions, check the isolation variables:

~~~sql
SELECT @@transaction_isolation AS session_isolation,
       @@global.transaction_isolation AS global_isolation;
~~~

The compatibility variable in some older versions is named `tx_isolation`. Use the variable name matching your version. The global value normally affects new sessions; the current session may have been overridden. Also verify that tables actually use InnoDB, as isolation and concurrency behavior depend on the storage engine.

### SQL Server

In SQL Server, view the session's current isolation via:

~~~sql
DBCC USEROPTIONS;
~~~

To check database-level row-versioning options, users with appropriate privileges can query metadata:

~~~sql
SELECT name,
       is_read_committed_snapshot_on,
       snapshot_isolation_state_desc
FROM sys.databases
WHERE name = DB_NAME();
~~~

`DBCC USEROPTIONS` reports active options in the session. The columns in `sys.databases` show whether the database has read-committed snapshot enabled or snapshot isolation allowed; they do not prove a specific transaction used `SNAPSHOT`.

### Oracle Database

Oracle requires distinguishing transaction isolation levels from consistent-read attributes. A transaction can use `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` or `SET TRANSACTION READ ONLY` using Oracle syntax. Configuration verification should consult documentation for the exact version and metadata views accessible to your account. Do not mistake PostgreSQL/MySQL `SHOW` commands for Oracle syntax.

In Oracle, a `READ ONLY` transaction has its own transaction-snapshot semantics; it is not an alias for read-only mechanisms in other DBMSs.

### SQLite

SQLite does not provide isolation levels on the same configuration matrix as server DBMSs. SQLite documentation describes isolation, transactions, and locking in terms of journal mode, WAL mode, transaction mode, and connections. Commands such as `PRAGMA journal_mode;` can identify the journal mode, but do not mechanically translate the result into `READ COMMITTED`/`REPEATABLE READ` labels.

## 7. Verifying Isolation in JDBC and Spring

In Java, you can read the isolation reported by a JDBC connection:

~~~java
try (Connection connection = dataSource.getConnection()) {
    int level = connection.getTransactionIsolation();
    System.out.println("JDBC isolation = " + level);
}
~~~

JDBC constants include `TRANSACTION_READ_UNCOMMITTED`, `TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, `TRANSACTION_SERIALIZABLE`, and `TRANSACTION_NONE`. The value from JDBC is useful connection info, yet insufficient to prove all engine semantics, especially if a framework alters transaction settings after acquiring the connection.

With Spring, verify:

- Which transaction manager is injected (JDBC, JPA, JTA, or a custom manager).
- Whether `@Transactional` is actually applied via proxy/interceptor on real calls.
- Whether the method joins an existing transaction or creates a new one.
- Whether the annotation's isolation is `DEFAULT` or an explicit level.
- Whether the driver/manager successfully passes the isolation to the connection/server.
- Whether the connection pool resets isolation and session state when connections are returned.

Do not log sensitive information or print full URLs containing credentials just to check settings. Log only database name, version, isolation, and safe connection identifiers per your system's observability policy.

## 8. Same Level Name Can Yield Different Outcomes

Consider a transaction T1 reading the count of `OPEN` orders twice. In between, T2 inserts an `OPEN` order and commits.

~~~text
T1: SELECT COUNT(*) WHERE status = 'OPEN'  -> 5
T2: INSERT order(status = 'OPEN')
T2: COMMIT
T1: SELECT COUNT(*) WHERE status = 'OPEN'  -> ?
~~~

In an environment where each statement takes a new snapshot, T1 may see 6. In an environment with a fixed transaction snapshot, T1 may continue seeing 5. The same business question and the same isolation name in documentation do not guarantee identical behavior if underlying mechanisms and semantics differ.

### Another Example: Write Skew

Suppose every shift needs at least one doctor. T1 and T2 both read that doctors A and B are on call. T1 updates A to off call; T2 updates B to off call. Two transactions writing two different rows and committing can leave nobody on call.

Snapshot isolation, such as how PostgreSQL implements `REPEATABLE READ`, can still allow write skew. Serializable isolation can detect dependencies and abort one transaction. Another DBMS might use predicate/range locking or another mechanism to prevent that schedule.

What needs verification is not merely "the server reports REPEATABLE READ", but **whether the engine protects the application's specific invariant**.

## 9. Which Sections of Official Documentation Should You Read?

Once you know the engine and version, open the official documentation for that exact version and read the directly relevant sections:

1. **Transaction isolation levels:** level definitions and which anomalies are prevented/permitted.
2. **Concurrency control / locking:** row locks, table locks, gap/next-key/predicate locks, lock waits, and deadlocks.
3. **MVCC / consistent reads / row versioning:** when snapshots are created and how readers see versions.
4. **Transaction statements:** syntax of `BEGIN`, `START TRANSACTION`, `SET TRANSACTION`, `COMMIT`, `ROLLBACK`, and restrictions on when isolation can change.
5. **Session/database configuration:** default isolation, overrides at session, database, or server level.
6. **Replication and read replicas:** data freshness, read-your-writes, and failover behavior.
7. **Driver/framework integration:** transaction manager, auto-commit, connection pools, and isolation propagation.
8. **Version-specific notes:** default changes, algorithm changes, bug fixes, or edition differences.

Prefer reference documentation from the DBMS vendor. Blog posts, forum answers, or old examples should only serve as hints; verify them against official documentation for your system's version.

### What Does Reading the Right Version Mean?

Suppose production runs MySQL 8.x, while internal documentation was written for MySQL 5.7. Configuration variable names, syntax, defaults, observability tools, or behavioral details may have changed. Consult documentation matching the server version, record the verified version, and check upgrade/release notes if the application recently changed engines or upgraded.

Do not rely on a single line in a sample config file if deployment uses environment variables, parameter groups, managed database settings, or startup flags that override it.

## 10. How to Test Semantics Instead of Only Reading Config Names

Reading documentation and checking settings are mandatory steps, but a minimal workload confirms the system behaves as expected. Open two separate sessions to the same test environment and control operation timing using barriers or manual commands.

### Checking Snapshots Across Multiple SELECTs

Session A:

~~~sql
BEGIN;
-- If needed, set the isolation level under test before the first query.
SELECT balance FROM accounts WHERE id = 1;
-- Pause to let Session B update and commit.
SELECT balance FROM accounts WHERE id = 1;
COMMIT;
~~~

Session B:

~~~sql
BEGIN;
UPDATE accounts SET balance = balance + 10 WHERE id = 1;
COMMIT;
~~~

If A sees the new value on the second read, that indicates a statement-level snapshot or corresponding semantics. If A continues seeing the old value, the transaction may be using a stable snapshot. Do not conclude from a single run alone; cross-reference with actual isolation and DBMS behavior.

### Checking Predicates/Phantoms

Session A runs a query `status = 'OPEN'`, Session B inserts a new row matching the condition and commits, then A re-runs the query. Record row counts and values. Distinguish changes in result-set membership from an existing row changing value.

### Checking Write Conflicts

Session A updates a row without committing; Session B attempts to update the same row. Observe whether B waits, times out, or errors. Then test A committing and A rolling back to see what state B proceeds on.

### Checking Write Skew

Create two sessions that both read a multi-row invariant such as "at least one person on call", then have each session update a separate row. Test at the isolation level the application intends to use. Determine whether one transaction aborts or whether both commit and break the invariant. Perform this only in a recoverable test database.

### Testing Requires Controlled Conditions

- Each session must use its own connection; accidentally sharing a connection does not represent concurrency.
- Explicitly set transaction isolation when testing a specific level; record the active session/transaction value.
- Use barriers or timing coordination so schedules are reproducible.
- Define initial state and expected outcomes before running.
- Record commit/rollback, wait times, SQLSTATE/error codes, and final results.
- Re-run multiple times if schedules depend on the scheduler, though this does not replace reading official semantics.
- Clean up test data and never run tests on production if they could alter business data.

## 11. Defaults and Connection Pools Can Cause Subtle Bugs

Connection pools reuse physical connections to save connection establishment cost. Session settings can persist after a request completes, depending on the driver/pool and how the transaction manager resets resources.

For example, one request changes session-level isolation without restoring it as expected. The connection returns to the pool. The next request receives that exact physical connection and runs with an unexpected isolation level.

~~~text
Request A acquires connection C1
Request A: changes session isolation -> REPEATABLE READ
Request A: completes and returns connection
Request B receives connection C1
Request B: assumes DB default READ COMMITTED is active
Reality: session setting may still be REPEATABLE READ if not reset
~~~

This is why you must understand the pool's reset contract and how the transaction manager restores connection state. Do not arbitrarily send `SET SESSION` commands in request code without reliable restoration mechanisms.

With JDBC, `Connection.setTransactionIsolation(...)` is the API to change a connection's isolation level when supported by the driver/database. Connection pools usually track and restore managed state, but do not assume a pool cleans up every arbitrary session-specific SQL command sent directly by application code. Read the pool/driver documentation and test actual behavior.

## 12. When a Framework Says DEFAULT, What Does That Mean?

In Spring, `Isolation.DEFAULT` does not specify a new concrete level. It lets the transaction manager use the default of the resource or transaction context. If you need to guarantee a specific snapshot requirement, explicitly configure an isolation level supported by the DBMS and confirm it is applied on real transactions.

Example:

~~~java
@Transactional(isolation = Isolation.DEFAULT)
public Report load() {
    // Uses the default provided by the transaction manager/resource.
    return repository.readReport();
}

@Transactional(isolation = Isolation.REPEATABLE_READ, readOnly = true)
public Report loadSnapshot() {
    // Requests a specific level; still must verify DBMS semantics.
    return repository.readReport();
}
~~~

Specifying the level in an annotation also has limits:

- Not every manager/resource supports every isolation level.
- An existing transaction may already have determined isolation before the current method joins.
- `REQUIRED` typically joins an existing transaction; isolation cannot implicitly change mid-transaction.
- `REQUIRES_NEW` can create an independent transaction, but connection cost and semantics must be weighed.
- If a method call does not pass through a transaction proxy, the annotation may not apply.
- Setting higher isolation can increase blocking, aborts/retries, or impact throughput.

Therefore, framework defaults, JDBC defaults, and DBMS defaults must be connected through configuration and observation, not treated as a single uniform value.

## 13. Process for Choosing an Isolation Level for a Business Flow

Do not start by asking "What is the DB's default?" and blindly using it. Start from business requirements:

**Step 1 — Describe the invariant.** For example, non-negative balance, one seat held by at most one person, unchanged total balance across accounts after a transfer, or at least one person on every shift.

**Step 2 — List possible schedules.** Determine how read/write operations of two transactions can interleave; look for dirty reads, lost updates, read skew, phantoms, or write skew.

**Step 3 — Choose required mechanisms.** This might include unique/check constraints, conditional updates, row locks, version checks, snapshots, or serializable. Isolation is part of the solution, not all of it.

**Step 4 — Verify DBMS semantics.** Read documentation for the exact engine/version regarding isolation levels, locking, MVCC, and conflict behavior.

**Step 5 — Decide configuration.** Choose between using a documented, controlled default or explicitly specifying the level at the transaction. Document rationale and scope.

**Step 6 — Inspect actual connections.** Verify server version, session settings, transaction manager, connection pool, and routing.

**Step 7 — Write concurrency tests.** Use two connections to reproduce critical schedules and assert final state.

**Step 8 — Handle errors deliberately.** Prepare for lock waits, deadlocks, timeouts, optimistic conflicts, and serialization failures; retry the entire transaction when semantics require it.

**Step 9 — Observe production.** Monitor lock waits, deadlocks, transaction durations, retry rates, timeouts, and consistency errors. Never log sensitive data solely for diagnostics.

## 14. Checklist When Switching Environments or Upgrading DBMS

When moving from local to staging/production, changing providers, or upgrading server versions, re-verify:

- Actual database engine and server version.
- Storage engine of relevant tables.
- Server/database and session isolation defaults.
- Row-versioning or snapshot settings requiring explicit opt-in.
- Connection/session initialization commands sent by the application or pool.
- Whether framework isolation is `DEFAULT` or explicitly specified.
- Whether transaction propagation causes methods to join outer transactions.
- Whether queries route to replicas; replica lag and read-your-writes guarantees.
- Whether critical concurrent schedules remain protected.
- Whether retries/deadlocks/serialization failures are handled properly.
- Whether official documentation and migration notes for that exact version were reviewed.

Do not treat successful application startup as proof that isolation semantics match the old environment. A new configuration may run smoothly while changing how transactions interact.

## 15. Common Misconceptions

- **"The SQL standard mandates that all DBMSs share the same default."** SQL defines levels and standard requirements; default configurations and specific implementations still vary.
- **"The previous project used READ COMMITTED, so this one does too."** Defaults can differ by engine, version, storage engine, and deployment.
- **"The same REPEATABLE READ prevents phantoms/write skew identically."** You cannot infer that; read the specific semantics.
- **"`Isolation.DEFAULT` means READ COMMITTED."** It means the framework uses the resource/transaction manager's default, not a fixed label.
- **"A single session check query proves a specific transaction's behavior."** Check whether the transaction manager overrides it, a transaction already exists, or connections are routed differently.
- **"Connection pools always reset all session state."** Check the pool/driver contract and any changes sent directly by the application.
- **"Setting SERIALIZABLE eliminates error handling."** Serializable can abort transactions; the application must retry at the right scope and preserve idempotency.
- **"Strongest isolation is always best."** Stronger isolation can raise contention and cost; choose based on invariants and workload.

## 16. Example of Recording Technical Decisions

A development team can document isolation decisions using the short template below in the system design doc:

| Item | Value to Record |
| --- | --- |
| Engine/version | DBMS name and version from an actual connection |
| Default | Verified server/database/session values |
| Framework | Transaction manager, propagation, `Isolation.DEFAULT` or explicit level |
| Workload | Multi-query reporting, single-row update, or multi-row invariant |
| Required semantics | Statement-level snapshot, transaction-level snapshot, or serializable |
| Supporting mechanisms | Constraints, conditional updates, row locks, versioning |
| Potential errors | Deadlocks, timeouts, serialization failures, stale replica reads |
| Retry strategy | Attempt count, backoff, retry scope, idempotency |
| Evidence | Version-accurate doc links, check queries, and two-session test results |

Example decision: "Reconciliation reports require queries within the same snapshot. The application uses verified PostgreSQL version X, opens a read-only transaction at REPEATABLE READ, keeps the transaction open only for short query execution, and reads from the primary. Two-session tests confirm the second read continues seeing the initial snapshot."

This is a far more concrete decision than "the database defaults to REPEATABLE READ". It ties isolation to the engine, requirements, and evidence.

## Conclusion

The default isolation level is only a starting point. Actual behavior depends on the DBMS, version, server/database/session configuration, connection pool, driver, framework, and transaction context. Identical isolation names do not necessarily deliver identical snapshots, locks, or conflict handling across engines.

When designing concurrency, first describe the invariants and transaction schedules that need protection; then read the official documentation for your running DBMS, inspect isolation on real connections/transactions, and verify with coordinated tests. **Never substitute assumptions about default values for understanding your DBMS's semantics.**
