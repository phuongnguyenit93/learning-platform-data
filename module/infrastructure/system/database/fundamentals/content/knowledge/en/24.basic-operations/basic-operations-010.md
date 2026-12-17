# Basic Troubleshooting: Missing Privileges, Misconfiguration, Disk Full, and Lock Waits

An application suddenly cannot read the customers table. A service fails to connect to the database after deploying new configuration. A write fails because the disk is full. An `UPDATE` hangs for a long time despite low CPU. These are common operational incidents; they stem from different causes, yet initial symptoms look alike: applications throw errors, requests slow down, or operations fail to finish.

Database troubleshooting must follow evidence. First identify the blast radius and exact error message; next check the corresponding privileges, configurations, resources, or locks; finally remediate the root cause, verify recovery, and document lessons learned. Actions like granting `SUPERUSER`, deleting data files, restarting the database, or killing sessions arbitrarily can worsen the incident.

This lesson belongs to the **Basic Operations** chapter of the `DATABASE_FUNDAMENTALS` module. Examples focus on PostgreSQL and host operating systems; diagnostic principles apply across many database management systems.

## 1. Learning Objectives

After this lesson, you can:

1. Collect essential information before changing system state.
2. Recognize missing-privilege errors and distinguish database, schema, table, sequence, function, and row-level security privileges.
3. Diagnose connection errors caused by configuration, authentication, networking, or connection exhaustion.
4. Inspect full disks, tablespaces, WAL, logs, and temporary file storage.
5. Distinguish lock waits from deadlocks and identify blocking sessions.
6. Use PostgreSQL system views to gather evidence.
7. Select minimal-scope, verifiable remediations with rollback plans.
8. Recognize when DBA or OS administrator intervention is required.
9. Establish monitoring and preventive habits to stop recurring incidents.

## 2. Systematic Troubleshooting Workflow

Do not start by randomly tweaking multiple settings. Follow this short workflow.

### 2.1. Identify Symptoms and Scope

Record:

- Start timestamp and timezone.
- Affected application, environment, database, role, and host.
- One user or all users impacted.
- One table, one schema, or the entire database.
- Reads only, writes only, connections, or all operations failing.
- Continuous error or occurring only under high load.
- Any recent deployments, password rotations, privilege changes, config edits, data spikes, or batch runs.

Scope narrows the search. If only one role fails to read one table, privileges are more likely than networking. If all clients fail to connect after a host reboot, check the service, listener, and configuration.

### 2.2. Preserve Verbatim Error Messages

Error messages typically include SQLSTATE (SQL status code), object names, roles, or OS errors. Examples:

| SQLSTATE | Common Meaning | Diagnostic Direction |
|---|---|---|
| `42501` | `insufficient_privilege` | Privileges, role membership, RLS |
| `3D000` | `invalid_catalog_name` | Whether requested database exists |
| `28P01` | `invalid_password` | Password/authentication |
| `28000` | `invalid_authorization_specification` | Role or authentication config |
| `53300` | `too_many_connections` | Connection pool and connection limit |
| `53100` | `disk_full` | Filesystem, tablespace, WAL, or temp files |
| `53200` | `out_of_memory` | Memory and queries |
| `55P03` | `lock_not_available` | Unable to acquire lock or lock timeout |
| `40P01` | `deadlock_detected` | Circular lock-wait cycle |
| `57014` | `query_canceled` | Timeout, cancel, or query abort |

An SQLSTATE points the direction rather than always revealing the complete cause. Read `DETAIL`, `HINT`, server logs, and statement context as well.

### 2.3. Collect Evidence Before Making Changes

In PostgreSQL, start with session details:

```sql
SELECT
    version(),
    current_database(),
    session_user,
    current_user,
    current_setting('server_encoding') AS server_encoding,
    current_setting('TimeZone') AS timezone,
    current_setting('search_path') AS search_path;
```

Check settings and file locations:

```sql
SHOW config_file;
SHOW hba_file;
SHOW data_directory;
SHOW port;
SHOW listen_addresses;
SHOW max_connections;
```

Check server status:

```sql
SELECT
    now() AS checked_at,
    pg_postmaster_start_time() AS server_started_at,
    pg_is_in_recovery() AS is_standby;
```

Record the failing statement, timestamp, application name, and PID if available. Avoid pasting passwords, tokens, or customer data into shared tickets/logs.

### 2.4. Do Not Fix by Broadening Privileges or Deleting Files Arbitrarily

Common dangerous workarounds:

- Granting `SUPERUSER` to an application account to "make permission denied go away."
- Opening `ALL` privileges to `PUBLIC`.
- Manually deleting files in the data directory or `pg_wal`.
- Killing all active sessions without identifying the blocker.
- Restarting the database without checking transactions, replication, and service impact.
- Changing multiple config parameters simultaneously and losing track of which one mattered.

Fix the exact failing layer, keep changes narrowly scoped, and document every modification.

## 3. Diagnosing Missing-Privilege Errors

### 3.1. Distinguishing Privilege Layers

In PostgreSQL, privileges apply across distinct object layers. Holding privileges at one layer does not imply privileges at another.

| Object | Common Privileges | Example Error |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Cannot connect to database or cannot create schema |
| Schema | `USAGE`, `CREATE` | Cannot access table names inside schema |
| Table/View | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | `permission denied for table` |
| Column | `SELECT`, `INSERT`, `UPDATE` on columns | Only certain columns are denied |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Error fetching next sequence value |
| Function/Procedure | `EXECUTE` | Cannot invoke function |
| Large object | Read/write privileges on large objects | Cannot read or write content |
| Row-level security | Per-row policies | Query runs yet returns no rows or rejects writes |

Beyond object privileges, a role may need membership in another role, or be restricted by attributes or authentication rules.

### 3.2. Checking Current Role

In `psql`:

```text
\conninfo
\du+
```

SQL to check active roles:

```sql
SELECT
    session_user,
    current_user,
    current_role,
    current_database();
```

`session_user` is the initial login identity; `current_user` is the active identity used for privilege checks. They can differ after `SET ROLE` or inside `SECURITY DEFINER` functions.

Check whether roles are superusers or have special attributes:

```sql
SELECT
    rolname,
    rolsuper,
    rolinherit,
    rolcreatedb,
    rolcreaterole,
    rolcanlogin
FROM pg_roles
WHERE rolname IN ('app_reader', 'app_writer');
```

Do not grant administrative attributes just to solve a specific read/write error.

### 3.3. Checking Database and Schema Privileges

A role with `SELECT` on a table can still lack `USAGE` on the schema or `CONNECT` on the database.

Check with privilege functions:

```sql
SELECT
    has_database_privilege('app_reader', current_database(), 'CONNECT')
        AS can_connect,
    has_schema_privilege('app_reader', 'public', 'USAGE')
        AS can_use_public_schema;
```

Grant least privileges if confirmed as root cause and approved by the data administrator:

```sql
GRANT CONNECT ON DATABASE appdb TO app_reader;
GRANT USAGE ON SCHEMA reporting TO app_reader;
```

`USAGE` on a schema allows resolving and accessing object names inside the schema once object-level privileges exist. It does not automatically grant `SELECT` on every table.

### 3.4. Checking Table Privileges

View privileges in `psql`:

```text
\dp reporting.*
```

Or query directly:

```sql
SELECT
    has_table_privilege('app_reader', 'reporting.monthly_sales', 'SELECT')
        AS can_select,
    has_table_privilege('app_writer', 'reporting.monthly_sales', 'INSERT')
        AS can_insert,
    has_table_privilege('app_writer', 'reporting.monthly_sales', 'UPDATE')
        AS can_update;
```

Example granting read access to one table:

```sql
GRANT SELECT ON TABLE reporting.monthly_sales TO app_reader;
```

Example allowing an application role to read specific reporting tables:

```sql
GRANT USAGE ON SCHEMA reporting TO app_reader;
GRANT SELECT ON TABLE
    reporting.monthly_sales,
    reporting.monthly_targets
TO app_reader;
```

Never use `GRANT ALL ON ALL TABLES IN SCHEMA ... TO PUBLIC` as a default fix. Privileges should be granted to the exact role, schema, and action needed.

### 3.5. Sequence Errors During INSERT

For columns backed by `SERIAL` sequences, an application may have `INSERT` on the table yet lack permission on the sequence. An `INSERT` omitting an explicit ID can then fail when invoking `nextval`.

Check:

```sql
SELECT has_sequence_privilege(
    'app_writer',
    'reporting.orders_order_id_seq',
    'USAGE'
) AS can_use_sequence;
```

If missing privilege is confirmed, a DBA can grant minimal access:

```sql
GRANT USAGE ON SEQUENCE reporting.orders_order_id_seq TO app_writer;
```

The sequence name here is illustrative; determine the real name via catalogs or describe commands in `psql`. `IDENTITY` columns may follow different privilege rules when system-generated; do not grant broad sequence privileges without checking how the application writes.

### 3.6. Default Privileges for Future Objects

`GRANT SELECT ON ALL TABLES IN SCHEMA` applies only to tables existing at execution time. It does not grant privileges on tables created later.

Configure default privileges for objects created by a specific role:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE report_owner
IN SCHEMA reporting
GRANT SELECT ON TABLES TO app_reader;
```

This applies only to future objects created by `report_owner` in schema `reporting`, and does not alter existing objects. If tables are created by a different owner, configure default privileges for that owner as well.

### 3.7. Role Membership and Inherited Privileges

A role can receive privileges via membership. Check in `psql` via `\du+` and membership catalog views; check the `INHERIT` attribute and membership options for your PostgreSQL version.

If an account lacks expected privileges:

- Verify the actual login role.
- Check membership in the granting role.
- Check whether `SET ROLE` or `RESET ROLE` ran.
- Verify the session reconnected after membership changes if needed.
- Check whether privileges were revoked on a specific object or the role has `NOINHERIT`.

Never add an administrative role just to avoid investigating existing memberships.

### 3.8. Row-Level Security (RLS)

Row-Level Security restricts which rows a role can read or modify. When RLS is enabled, a role with `SELECT` on the table may see zero rows due to a policy.

Check RLS status:

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS rls_forced
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'sales'
  AND c.relname = 'orders';
```

Inspect policies:

```text
\d+ sales.orders
```

```sql
SELECT *
FROM pg_policies
WHERE schemaname = 'sales'
  AND tablename = 'orders';
```

Policies use `USING` to filter visible rows or `UPDATE`/`DELETE` targets, and `WITH CHECK` to validate rows on `INSERT`/`UPDATE`. Table owners normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is enabled; superusers and roles with `BYPASSRLS` also bypass RLS. Always check using the real execution role and active policies.

Never disable RLS just to "make the query return rows." Verify tenant/user context and fix the policy or context passing according to the security model.

### 3.9. Search Path and Ambiguous Object Names

A query running `SELECT * FROM orders` can resolve a table in an unexpected schema due to `search_path`. This can be a configuration bug or a security risk.

Check:

```sql
SHOW search_path;

SELECT current_schemas(true);
```

Use schema-qualified names during diagnosis:

```sql
SELECT *
FROM sales.orders
LIMIT 5;
```

If the qualified query succeeds while the unqualified query fails or returns different data, check `search_path`, `USAGE` privileges, and duplicate object names. Never add untrusted schemas to the `search_path` of privileged roles.

## 4. Diagnosing Configuration and Connection Errors

A connection error can occur before the database receives any SQL. In that case, `GRANT` statements on tables will not fix it.

### 4.1. Distinguishing Connection Errors

| Symptom | Likely Cause | First Check |
|---|---|---|
| Connection refused | No listener, wrong port, or firewall reject | Service, port, `listen_addresses` |
| Connection timed out | Network path, dropped firewall packet, DNS, or wrong host | DNS, route, firewall, address |
| No route to host | Network or routing cannot reach host | Network route and host status |
| No `pg_hba.conf` entry | No matching rule for client/database/role/SSL | `pg_hba.conf` and rule ordering |
| Password authentication failed | Wrong password, wrong role, or auth method | Secret, role, auth method |
| Database does not exist | Wrong database name or environment | Connection string |
| Role does not exist | Wrong username or uncreated role | Role catalog and app config |
| Too many connections | Exhausted slots or oversized pool | `pg_stat_activity`, pool, `max_connections` |
| SSL required / certificate error | TLS config mismatch | `sslmode`, CA, cert, hostname |

### 4.2. Verifying Host, Port, Database, and Role

From the application host or `psql`, check readiness:

```text
pg_isready -h db.example.internal -p 5432 -d appdb -U app_reader
```

`pg_isready` tells whether the server is responding to connections; it does not prove username/password or application access privileges are valid.

Test connecting with the exact same host, port, database, role, and SSL mode as the application. Never pass passwords directly on the command line or in tickets. Use a secret manager or secure environment credential mechanism.

### 4.3. Checking Listener and Port

Once connected via an administrative session:

```sql
SHOW listen_addresses;
SHOW port;
SHOW ssl;
```

- `listen_addresses` specifies which IP addresses PostgreSQL binds to.
- `port` specifies the listening port.
- Changing parameters like `listen_addresses` and `port` requires a server restart.
- Opening a firewall port is insufficient if PostgreSQL is not listening on that address.
- Listen only on necessary addresses; avoid binding the database to all interfaces unnecessarily.

Check from the host using OS tools and from the client to distinguish listener issues from firewall/network blocks.

### 4.4. Checking pg_hba.conf

`pg_hba.conf` controls which clients can connect to which databases using which authentication methods. PostgreSQL uses the first matching rule; subsequent rules are ignored once a line matches.

Check the active file:

```sql
SHOW hba_file;
```

On versions supporting this view, inspect rules and parse errors:

```sql
SELECT
    line_number,
    type,
    database,
    user_name,
    address,
    auth_method,
    error
FROM pg_hba_file_rules
ORDER BY line_number;
```

If `error` is non-NULL, fix syntax or invalid entries. Verify rule ordering, connection type (`host`/`hostssl`), client CIDR, database, and role. Never add overly broad rules allowing every host and user just to get connected.

After editing `pg_hba.conf`, reload configuration, check logs, and test a new connection. Existing sessions are not necessarily disconnected by HBA edits.

### 4.5. Reload or Restart?

Not all config changes take effect the same way.

- Reloadable changes: typically send SIGHUP or run `SELECT pg_reload_conf();` after saving the file.
- Restart-required changes: parameters with `context = postmaster` or `pending_restart = true` in `pg_settings` require a server restart.
- Some settings only apply to new sessions or new transactions.

Check:

```sql
SELECT
    name,
    setting,
    unit,
    context,
    source,
    pending_restart
FROM pg_settings
WHERE name IN (
    'listen_addresses',
    'port',
    'max_connections',
    'shared_buffers',
    'work_mem',
    'statement_timeout'
)
ORDER BY name;
```

`pg_reload_conf()` requires appropriate privileges. After reloading, inspect logs to confirm the file loaded cleanly; returning `true` only indicates the reload signal was sent, not that every config line is valid.

Never restart production for a minor config edit without checking downtime requirements, failover options, and connection impact.

### 4.6. Checking Application Config and Connection Pools

If `psql` connects while the application fails:

- Compare the live connection string against the intended environment.
- Check host, port, database, username, SSL mode, and CA certificate.
- Check if a secret expired or was updated in one place but missed in another.
- Check DNS caching and service discovery.
- Check whether the pool is holding stale connections after a password change or failover.
- Check pool limits, idle timeouts, connection lifetimes, and retry policies.
- Check whether the app selects the right database/schema/`search_path`.

Avoid infinite tight-loop retries when the database is down; aggressive retries can overwhelm a recovering system. Use backoff and bounded retries.

### 4.7. Too Many Connections

Count connections by state:

```sql
SELECT
    datname,
    usename,
    application_name,
    state,
    count(*) AS connection_count
FROM pg_stat_activity
GROUP BY datname, usename, application_name, state
ORDER BY connection_count DESC;
```

Compare against the limit:

```sql
SHOW max_connections;

SELECT count(*) AS current_connections
FROM pg_stat_activity;
```

Remediation typically involves tuning pool sizes, closing leaked connections, capping workers, or introducing an appropriate pooler. Never blindly raise `max_connections`: each connection consumes resources and increases server overhead. Reserve slots for administration/replication per version and config.

## 5. Diagnosing Disk-Full Errors

### 5.1. Recognizing Symptoms

PostgreSQL can return SQLSTATE `53100` or OS errors like `No space left on device`. Writes, index creation, sorts, or WAL writes may fail. The system may also stop accepting new transactions or fail to write logs.

Not every "disk full" occurs on the same filesystem. Identify the exact location that ran out of space:

- Volume holding the data directory.
- Volume holding `pg_wal`.
- Dedicated tablespaces.
- Temporary file area for sorts/hashes.
- Filesystem storing PostgreSQL logs.
- Backup/archive volume.
- User or container disk quotas.
- Inode exhaustion even while free bytes remain.

### 5.2. Checking at the OS Level

On Linux:

```bash
df -h
df -i
du -xhd1 /var/lib/postgresql
```

- `df -h` shows byte usage.
- `df -i` shows inode usage.
- `du` locates large directories; run with verified paths and proper privileges.

On Windows PowerShell:

```powershell
Get-Volume
Get-PSDrive -PSProvider FileSystem
```

To inspect log or backup folders, use verified paths and OS storage tools. Never delete a file merely because its name or modified date looks old.

### 5.3. Checking Database and Tablespace Sizes

In PostgreSQL:

```sql
SELECT
    datname,
    pg_size_pretty(pg_database_size(datname)) AS database_size
FROM pg_database
ORDER BY pg_database_size(datname) DESC;
```

Inspect tablespaces:

```sql
SELECT
    spcname,
    pg_size_pretty(pg_tablespace_size(oid)) AS tablespace_size
FROM pg_tablespace
ORDER BY pg_tablespace_size(oid) DESC;
```

Database size does not reveal which filesystem is full when data, WAL, logs, and tablespaces live on different volumes. Combine SQL with OS-level checks.

### 5.4. Abnormal WAL Growth

Write-Ahead Log (WAL) is required for crash recovery and replication. WAL can be retained longer than normal when:

- `archive_command` fails and archiving falls behind.
- A replication slot retains WAL because a subscriber/consumer stopped advancing.
- A replica is down or severely lagging.
- Backup/replication workflows fail.
- Write load surges abruptly.

Check archive status:

```sql
SELECT
    archived_count,
    failed_count,
    last_archived_wal,
    last_archived_time,
    last_failed_wal,
    last_failed_time
FROM pg_stat_archiver;
```

Check replication slots:

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;
```

An inactive slot can retain vital WAL. Before altering or dropping a slot, verify its consumer, recovery workflow, and replication consequences. Dropping a slot can force the replica/consumer to be rebuilt or resynced.

**Never manually delete files inside `pg_wal`.** PostgreSQL manages WAL lifecycles; deleting files can corrupt recovery or prevent the server from starting. Fix archiving/replication or expand disk per DBA procedures.

### 5.5. Temporary Files and Heavy Queries

Large sorts, hashes, materializations, or queries spill temporary files to disk when exceeding memory budgets. Inspect temp-file stats per database:

```sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written
FROM pg_stat_database
ORDER BY temp_bytes DESC;
```

These statistics are cumulative since the last stats reset, not current disk occupancy. Inspect slow query logs, execution plans, and temp directories.

Never globally raise `work_mem` to cure disk full; `work_mem` applies per operation and multiplies across sort/hash nodes and concurrent sessions.

### 5.6. Safe Mitigation Steps

Follow this priority order:

1. Identify the exact volume or quota that is full.
2. Pause or throttle non-essential import/export jobs generating extra data.
3. Inspect logs, backups, staging files, and temp files per retention policies.
4. Use official log rotation/retention mechanisms to purge expired logs.
5. Offload older backups/archives to approved storage after confirming valid copies exist.
6. Remediate stalled archiving or replication consumers holding WAL.
7. Expand the volume or raise quotas if necessary.
8. Verify the database can write again and monitor capacity post-fix.

Never delete files in the data directory, `base`, `pg_xact`, `pg_multixact`, `pg_wal`, or tablespaces using standard file utilities. Never delete the sole backup or unverified archives.

### 5.7. Does VACUUM Free Disk Space?

`VACUUM` cleans dead tuples so space can be reused internally within the relation. It usually does not shrink the relation's OS file size. `VACUUM FULL` can shrink files, yet requires heavy locks, creates a new copy, and demands extra temporary disk space; running it while disk is nearly full can worsen the outage.

Do not treat `VACUUM FULL` as an emergency "free disk" button. Assess remaining space, locks, runtime, downtime, and DBA plans first.

## 6. Diagnosing Lock Waits and Deadlocks

### 6.1. What Are Locks?

Databases use locks to coordinate transactions accessing shared data or objects. For example:

- A transaction updates a row and holds a row lock until commit/rollback.
- Another transaction wanting to update the same row must wait.
- An `ALTER TABLE` needing a strong lock may wait behind active table readers/writers.
- Two transactions acquiring locks in opposite orders can cause a deadlock.

A lock wait occurs when an operation waits for a lock held by another transaction. A deadlock is a circular wait cycle where no transaction can proceed without aborting one participant.

### 6.2. Lock Waits vs. Deadlocks

| Aspect | Lock Wait | Deadlock |
|---|---|---|
| Wait relationship | One transaction waits on a blocker | Transactions form a cycle |
| Self-resolving? | Yes, once blocker commits/rolls back or releases lock | Cannot resolve without aborting one side |
| PostgreSQL handling | Waits unless timeout/cancel hits | Detects cycle and aborts one transaction |
| Common SQLSTATE | May be `55P03` if lock cannot be acquired | `40P01` |
| Diagnostic focus | Find blocker and transaction age | Inspect deadlock logs and lock ordering |

Not every slow query is waiting on a lock. Check `wait_event_type` and `wait_event` before concluding.

### 6.3. Finding Lock-Waiting Sessions

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.xact_start,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock'
ORDER BY a.xact_start NULLS LAST;
```

`pg_blocking_pids(pid)` returns PIDs blocking that backend. To see both blocked and blocker sessions:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.usename AS blocked_user,
    blocked.application_name AS blocked_app,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event,
    blocked.query AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.usename AS blocker_user,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    now() - blocker.xact_start AS blocker_xact_age,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL
    unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid
ORDER BY blocker.xact_start NULLS LAST;
```

Query info may contain sensitive data. Viewing full details of other sessions may require a monitoring role such as `pg_monitor` or admin privileges. Share output only with authorized staff.

### 6.4. Idle-in-Transaction Sessions

A frequent cause is an application opening a transaction without committing or rolling back:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100;

-- Application leaves the transaction open without ending it
```

If the client hangs or forgets to close the transaction, locks remain held even while the session executes no queries. Find those sessions:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS xact_age,
    state_change,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start NULLS LAST;
```

An `idle in transaction` session is not always an error, yet prolonged transactions hold locks and snapshots, block vacuum, and increase bloat. Identify the owning application and why the transaction failed to end.

### 6.5. Inspecting Active Locks

`pg_locks` shows currently held or requested locks:

```sql
SELECT
    locktype,
    database,
    relation::regclass AS relation_name,
    page,
    tuple,
    virtualxid,
    transactionid,
    mode,
    granted,
    pid
FROM pg_locks
ORDER BY granted, pid;
```

Not every lock ties to a relation; some columns may be NULL. Locks with `granted = false` are waiting. Combine with `pg_stat_activity` and `pg_blocking_pids` for context.

### 6.6. Common Causes

- Long-open or `idle in transaction` sessions.
- Application holding transactions open during external service calls.
- Jobs updating the same subset of rows.
- DDL waiting for locks on active tables.
- Concurrent batches locking rows in conflicting orders.
- Transactions running `SELECT FOR UPDATE` and never closing.
- Admin sessions forgetting to commit/rollback in SQL tools.

### 6.7. Safely Handling Blockers

Before terminating a session, determine:

- Which app/job owns the PID.
- User, database, `application_name`, and client.
- When the transaction started.
- Whether current and recent queries are related.
- Whether the blocker is a backup, migration, replication, or vital admin task.
- Whether the service owner approves canceling/terminating.

If the blocker is an application transaction, asking the application to finish or roll back is usually best. When DBA intervention is required, two distinct functions exist:

```sql
SELECT pg_cancel_backend(12345);
```

`pg_cancel_backend` requests canceling the current query. The session remains alive; the transaction may enter an error state requiring client rollback.

```sql
SELECT pg_terminate_backend(12345);
```

`pg_terminate_backend` terminates the session and PostgreSQL rolls back its uncommitted transaction. This is harsher, discarding uncommitted work and failing in-flight requests.

Substitute the verified PID for the example PID. Never kill someone else's session based purely on query age or application name. Never arbitrarily terminate postmaster, autovacuum, or system processes.

### 6.8. Timeouts and Logging Lock Waits

You can bound lock wait and statement duration per transaction or session:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100;

COMMIT;
```

`lock_timeout` limits how long a statement waits to acquire locks; `statement_timeout` limits total statement execution time. These values are examples. If a timeout occurs inside a transaction, roll back before reusing the transaction.

To aid investigations, DBAs can enable lock-wait logging:

```ini
log_lock_waits = on
deadlock_timeout = '1s'
```

`log_lock_waits` logs waits exceeding `deadlock_timeout`. Config changes require assessing log volume and authorization; never adjust `deadlock_timeout` merely to mask symptoms.

### 6.9. Deadlocks and Prevention

Example of two transactions updating two rows in reverse order:

```sql
-- Transaction A
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 10 WHERE account_id = 2;
COMMIT;

-- Transaction B may run concurrently
BEGIN;
UPDATE accounts SET balance = balance - 20 WHERE account_id = 2;
UPDATE accounts SET balance = balance + 20 WHERE account_id = 1;
COMMIT;
```

A may lock row 1 and wait on row 2; B locks row 2 and waits on row 1. PostgreSQL detects the cycle and aborts one transaction with `deadlock detected`.

Prevention:

- Update multiple rows in a consistent lock order, e.g., ascending by primary key.
- Keep transactions short.
- Never invoke HTTP or wait on user input while holding a transaction.
- Use reasonable batch sizes.
- Handle SQLSTATE `40P01` by retrying the entire transaction when idempotent/safe.
- Maintain idempotency and cap retries with backoff.

Never retry only the last statement. After a deadlock, the transaction is aborted; roll back and retry the entire unit of work per application logic.

## 7. Quick Diagnostic Matrix

| Symptom | Evidence to Collect | Common Cause | Direction |
|---|---|---|---|
| `permission denied for table` | SQLSTATE `42501`, role, object, GRANT | Missing object or schema privilege | Grant exact least privilege |
| Sequence error on `INSERT` | `nextval`/sequence permission error | Missing `USAGE` on sequence | Inspect sequence and grant right privilege |
| Query returns no rows | RLS, `current_user`, policies | Policy filtering rows or wrong tenant context | Fix verified policy/context |
| Connection refused | Host/port/listener | Stopped service, wrong port, listener/firewall | Check service and listener |
| No `pg_hba.conf` entry | Client IP, database, role, SSL | Missing rule or wrong order | Tighten rule, reload, retest |
| Password authentication failed | Role, secret version, auth method | Wrong/expired secret or wrong role | Sync secret and verify |
| Too many connections | `pg_stat_activity`, pool metrics | Oversized pool or leak | Tune pools and connection lifecycles |
| Disk full | SQLSTATE `53100`, `df`, tablespaces, WAL | Volume/quota/inode/WAL full | Identify volume and clean/expand safely |
| Query waiting long on Lock | `wait_event`, blocking PIDs | Another transaction holding lock | Identify blocker and handle safely |
| Deadlock detected | SQLSTATE `40P01`, deadlock log | Circular lock ordering | Standardize lock order and retry transaction |

## 8. Practice Scenarios

### 8.1. Application Cannot Read Table After Deploy

**Symptom:** `psql` as DBA reads the table; application gets `permission denied`.

**Workflow:**

1. Extract database, role, and SQLSTATE from the error.
2. Check `current_user` in the application session.
3. Check `CONNECT`, schema `USAGE`, and table `SELECT`.
4. Check role membership and RLS.
5. Grant least privileges to the exact role if missing privileges are confirmed.
6. Open a fresh connection and retest.

Never grant `SUPERUSER` to the application and never open access to `PUBLIC`.

### 8.2. Application Cannot Connect After Config Change

**Symptom:** `psql` on the database host connects locally, while remote application servers time out.

**Workflow:**

1. Verify host/port/DNS used by the application.
2. Check whether PostgreSQL listens on the required network interface.
3. Check firewall and routing between client and server.
4. Check HBA rules for IP, database, role, and SSL.
5. Inspect server logs and test connecting from the actual client machine.
6. Reload/restart only when changes are necessary and planned.

Local connection success does not prove remote connectivity is open.

### 8.3. Import Fails Due to Disk Full

**Symptom:** `COPY` fails with disk full while loading a large file.

**Workflow:**

1. Stop automatic retries to prevent additional writes.
2. Identify the full volume with OS tools.
3. Check data, WAL, temp, logs, backups, and tablespaces.
4. Check archiving/replication slots if WAL grew.
5. Purge expired logs/backups via approved mechanisms or expand the volume.
6. Verify the database accepts writes and reconcile the batch before rerunning.

Never manually delete files inside `pg_wal` or the data directory.

### 8.4. UPDATE Hangs

**Symptom:** an `UPDATE` request shows `active` with `wait_event_type = Lock`.

**Workflow:**

1. Find the waiting session's PID.
2. Use `pg_blocking_pids` to locate the blocker.
3. Check the blocker's transaction age and state.
4. Identify the owning app/job and termination impact.
5. Ask the blocker to commit/rollback or have a DBA cancel/terminate per procedure.
6. Fix the application to use shorter transactions and timeouts.

Do not declare the database "hung" simply because one query is waiting on a lock.

## 9. Prevention and Monitoring

### 9.1. Privileges and Roles

- Use separate roles for read, write, migrations, and administration.
- Grant privileges by schema/object and business need.
- Audit memberships periodically.
- Verify default privileges when adding new tables.
- Enable tested RLS policies when row-level isolation is required.
- Never put superuser in application connection strings.

### 9.2. Configuration and Connections

- Manage configs via version control or controlled config management.
- Log changes, approvers, and reload/restart requirements.
- Verify effective settings via `pg_settings` rather than reading files alone.
- Enforce TLS per security mandates.
- Cap connection pools across total instances/workers.
- Configure timeouts, retry backoff, and health checks properly.

### 9.3. Storage Capacity

- Set alerts on both percentages and absolute free space.
- Monitor data, WAL, logs, temp, backups, and tablespaces separately.
- Monitor `pg_stat_archiver` and replication slots.
- Verify backup storage capacity and retention duration.
- Rehearse volume expansion and recovery procedures.
- Prevent single export/import jobs from exhausting shared volumes.

### 9.4. Locks and Transactions

- Keep transactions short and close them explicitly.
- Update multiple rows in consistent order.
- Avoid waiting on external services while holding transactions.
- Set workload-appropriate `lock_timeout`/`statement_timeout`.
- Monitor `idle in transaction` and lock waits.
- Enable `log_lock_waits` when investigating.
- Implement bounded retries for deadlocks and serialization failures.

### 9.5. Metrics to Monitor

| Category | Metrics |
|---|---|
| Connections | Total connections, connections by app/user/state, pool waits, connection errors |
| Privileges | Permission denied, auth failures, role/GRANT changes |
| Capacity | Free bytes, filesystem/inodes, database/table sizes, retained WAL, temp bytes |
| Locks | Lock wait count/duration, deadlock count, idle-in-transaction age |
| Queries | Query duration, timeouts, rows returned, slow queries, buffer reads |
| Recoverability | Archive success/failure, replication lag, backup/restore tests |

Never track only disk percentage. On a huge volume, 5% may still equal terabytes; on a tiny volume, space can run out at similar percentages. Track both free bytes and growth rate.

## 10. Incident Intake Checklist

- [ ] Record timestamp, environment, database, role, application, and SQLSTATE.
- [ ] Determine scope: single user, single service, or system-wide.
- [ ] Capture logs and state before making changes.
- [ ] Verify `session_user`/`current_user` and connection string.
- [ ] If missing privileges, check database, schema, object, sequence, membership, and RLS.
- [ ] If connection failure, check listener, port, DNS, firewall, HBA, SSL, and pools.
- [ ] If disk full, identify the exact volume, tablespace, WAL, temp, log, backup, or quota.
- [ ] If lock wait, identify blocker and transaction age; distinguish from deadlock.
- [ ] Pick the smallest, authorized, reversible action.
- [ ] Verify resolution using actual queries or requests.
- [ ] Monitor to confirm the error does not recur.
- [ ] Document root cause, changes made, and preventive actions.

## 11. Self-Check Exercises

### Exercise 1. Missing Schema Privilege

A role has `SELECT` on a table yet errors when accessing the relation inside a schema.

**Question:** Which privileges besides table `SELECT` must be checked?

**Answer:** Check schema `USAGE`, database `CONNECT`, active role, and `search_path`. Table privileges do not replace schema privileges.

### Exercise 2. Sequence Error

An application runs `INSERT` without providing an ID, and fails with `permission denied` calling `nextval`.

**Question:** Should `SUPERUSER` be granted?

**Answer:** No. Identify the sequence used and grant minimal `USAGE` to the application role if missing privilege is confirmed.

### Exercise 3. Has Privileges Yet Sees No Rows

A role can `SELECT` from `orders`, yet the query returns zero rows for the tenant.

**Question:** Which control layer should be inspected?

**Answer:** Check Row-Level Security, `USING`/`WITH CHECK` policies, active role, and tenant context. Do not disable RLS arbitrarily.

### Exercise 4. Connection Refused

An application receives `connection refused` for the database host and port.

**Question:** Should `GRANT CONNECT` be run first?

**Answer:** No. The error occurs at the connection layer. Check service/listener, port, host, and firewall first; `GRANT` does not start a listener.

### Exercise 5. No pg_hba.conf Entry

The server reports no matching rule for the client.

**Question:** What must be checked?

**Answer:** Client address/CIDR, database, role, connection type (`host`/`hostssl`), authentication method, and first-match rule order. Edit a narrow rule and reload per procedure.

### Exercise 6. Too Many Connections

Connections exceed limits after scaling up application instances.

**Question:** Is raising `max_connections` the default first step?

**Answer:** Not by default. Sum pools across all instances, inspect connection leaks, cap pools, and consider a pooler. Raising `max_connections` increases required resources.

### Exercise 7. Disk Full

The database reports SQLSTATE `53100`.

**Question:** Can old files in `pg_wal` be deleted to free disk space?

**Answer:** No. PostgreSQL manages WAL; manual deletion can corrupt recovery/replication. Inspect archiving, replication slots, volumes, and expand/clean data safely.

### Exercise 8. VACUUM FULL

Disk is nearly full and a table has many dead tuples.

**Question:** Should `VACUUM FULL` be run right away?

**Answer:** Not automatically. `VACUUM FULL` takes heavy locks and requires extra disk space for a rewrite; on a nearly full disk it may fail. Assess space and DBA plans first.

### Exercise 9. Lock Wait

An `UPDATE` shows `wait_event_type = Lock`.

**Question:** What details must be gathered before terminating the session?

**Answer:** Use `pg_blocking_pids`, check blocker PID, user/app, transaction age, state, and query; identify the owner and impact. Cancel/terminate only per procedure.

### Exercise 10. Deadlock

PostgreSQL returns SQLSTATE `40P01`.

**Question:** Should the application retry only the last statement or the entire transaction?

**Answer:** Roll back and retry the entire transaction if safe to rerun. Prevent via consistent lock ordering and short transactions.

### Exercise 11. Reloading Configuration

A DBA updates `listen_addresses` and runs `pg_reload_conf()`, yet remote apps still cannot connect.

**Question:** Why?

**Answer:** `listen_addresses` requires restarting PostgreSQL; reload does not apply postmaster-only settings. Check `pg_settings.context`/`pending_restart` and schedule an appropriate restart.

### Exercise 12. Multiple Choice

Which statement is most accurate?

A. Every connection error can be fixed with `GRANT CONNECT`.

B. Disk full can be safely fixed by manually deleting old WAL.

C. Lock wait and deadlock are the same phenomenon.

D. Diagnosis requires identifying the failing layer, collecting evidence, fixing the root cause, and verifying after changes.

**Answer:** **D**. A confuses privileges with listeners/networking; B can corrupt the database; C confuses single-lock waits with circular wait cycles.

## 12. Summary

Effective database troubleshooting starts by pinpointing the exact failing layer. Identical application error symptoms can originate from privileges, configuration, filesystems, or transactions waiting on locks.

- **Missing privileges:** inspect roles, membership, database `CONNECT`, schema `USAGE`, object/sequence/function privileges, and RLS. Grant least privileges to the exact role.
- **Misconfiguration/connection errors:** distinguish listeners, ports, networks, `pg_hba.conf`, authentication, SSL, connection strings, and pools. Know which settings reload versus restart.
- **Disk full:** identify filesystems, tablespaces, WAL, temp, logs, backups, quotas, or inodes. Never manually delete internal PostgreSQL files.
- **Lock waits:** use `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids` to locate blockers; distinguish lock waits from deadlocks; terminate sessions only after assessing impact.
- **Controlled remediation:** preserve evidence, choose minimal changes, verify outcomes, and document root cause.

A good operator does not merely make errors disappear. They determine why the failure occurred, protect data during remediation, and add monitoring so the system rarely hits the same outage twice.
