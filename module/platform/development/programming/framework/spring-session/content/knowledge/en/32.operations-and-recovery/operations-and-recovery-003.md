# JDBC Schema Errors, Missing Privileges, Duplicate Keys, and Connection Exhaustion

Spring Session JDBC stores HTTP sessions in shared relational tables, typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. When an application fails to start the repository, cannot create a session, or hangs while saving a session, the root cause usually lies in schema/migration, database privileges, key constraints, or the connection pool. You must inspect the exact SQLState, vendor error code, and constraint name to classify the incident; looking only at the outer `DataAccessException` is rarely sufficient.

An error in the session repository can impact nearly every request because `SessionRepositoryFilter` needs to read or save the session during the HTTP lifecycle. If every request requires a session and the database is unreachable, failures can manifest as users being repeatedly logged out, 5xx responses, latency spikes, or complete pool saturation. This lesson covers diagnosing each error category, recovering safely, and testing with a real database.

## 1. What Does Spring Session JDBC Store?

Spring Session JDBC uses a repository such as `JdbcIndexedSessionRepository` to map sessions into table rows. The standard schema typically has:

- `SPRING_SESSION`: session metadata such as internal primary key, session ID, creation time, last access time, max inactive interval, and expiry time.
- `SPRING_SESSION_ATTRIBUTES`: serialized session attributes linked to the corresponding session row.

The exact schema script depends on the Spring Session version and database engine. Columns, data types, lengths, constraint names, and indexes may vary. Always obtain the schema script matching your deployed dependency version and database; never create tables from an outdated example.

Simplified flow:

~~~mermaid
flowchart TD
    R[HTTP request] --> F[SessionRepositoryFilter]
    F --> J[JdbcIndexedSessionRepository]
    J --> P[Connection pool]
    P --> D[(Database)]
    D --> S[SPRING_SESSION]
    D --> A[SPRING_SESSION_ATTRIBUTES]
    S --> J
    A --> J
    J --> F
    F --> R
~~~

Session data is short-lived operational data, yet it still requires a stable schema, proper indexes, least-privilege permissions, and reliable connectivity. When the repository fails, distinguish session-lookup errors, session-write errors, cleanup errors, and errors accessing a database shared with business workloads.

## 2. Symptoms and Root Cause Categories

| Error category | Typical symptoms | Evidence to collect |
| --- | --- | --- |
| Missing or wrong schema | relation/table not found, invalid column, type mismatch | SQLState, SQL statement, current schema, migration version |
| Missing privileges | permission denied, not authorized, cannot insert/update/delete | DB user, role membership, schema/table/sequence privileges |
| Duplicate key | unique constraint violation, duplicate entry | Constraint name, key value, insert/update operation, and request correlation |
| Connection pool exhaustion | connection timeout, pending borrowers, rising latency | active/idle/pending/max pool stats, query/transaction duration |
| Database unavailable | connection refused, DNS/TLS/authentication failure | DB health, network, credentials, failover state |
| Lock contention | lock wait timeout, deadlock victim | transactions holding locks, query plan, transaction duration |

Do not treat every category by raising timeouts or increasing pool sizes. Wrong schemas need migrations; missing privileges need targeted grants; duplicate keys need constraint identification; pool exhaustion requires finding what holds connections or generates excessive queries.

## 3. Checking Spring Boot JDBC Session Configuration

An illustrative configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/sessiondb
    username: app_runtime
    password: injected-by-secret-manager
    hikari:
      maximum-pool-size: 20
      connection-timeout: 3000
  session:
    store-type: jdbc
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
~~~

Exact properties depend on the Spring Boot version. Some versions infer the store type when the dependency is present; verify configuration metadata and actual runtime beans rather than copying settings from another version. `table-name` typically defines the primary session table name; the attributes table is managed by the repository according to the version's naming convention/schema.

In production, the schema should be created via controlled migrations before application nodes start. `initialize-schema: never` illustrates preventing the application from creating the schema itself. Do not enable auto-schema initialization across all production instances when multiple nodes may start simultaneously or when the runtime role lacks DDL privileges.

## 4. Missing Table or Schema Mismatch Errors

Common error messages:

- Table/relation `SPRING_SESSION` does not exist.
- Invalid object name or table not found.
- Column not found, unknown column, or invalid identifier.
- Data truncation/type mismatch when writing attributes or session IDs.

Common causes:

1. Migration has not run or ran against a different database/schema.
2. Application uses a different `search_path`/current schema than the migration account.
3. Table name casing differs between DDL and configuration.
4. Schema script was taken from a different Spring Session version.
5. Attributes table was not created even though the session table exists.
6. Partial migration failed or rolled back unexpectedly.

Diagnostic procedure:

1. Record the sanitized JDBC URL, database name, and active schema.
2. Identify the exact DB principal used by the application runtime.
3. Query database catalog metadata to confirm both tables, columns, keys, and indexes.
4. Compare the actual schema against the script bundled with the exact Spring Session version.
5. Check migration history and deployment logs.
6. Check the `table-name` and schema qualification used by the repository.

Do not create tables manually directly in production just to make requests work again. First identify the schema version and missing migrations; if a table is created with the wrong structure, adding a new table can mask the bug and produce incompatible data.

## 5. Managing Schema with Flyway or Liquibase

The Spring Session schema is part of your database contract. Manage it with versioned migrations that are reviewed and tested before deployment. Migrations should run once under a deployment account with DDL privileges; the application runtime should use a lower-privilege account.

A deployment workflow:

1. Select the exact Spring Session schema script for your database and dependency version.
2. Turn the script into a versioned migration, preserving required constraints and indexes.
3. Run the migration on test/staging databases.
4. Start the matching application version and verify session create, read, update, and delete.
5. Deploy migrations ahead of time or follow an expand/contract strategy compatible with rolling deployments.
6. Start application nodes using a runtime account restricted to necessary DML privileges.
7. Monitor SQL errors post-deploy and keep a rollback/forward-fix plan ready.

When upgrading Spring Session, compare the new schema script with the current schema. Never assume the schema is invariant across versions. If table changes are required, use migrations compatible with both old and new nodes during rolling deployments.

## 6. Table Names, Schemas, and Case Sensitivity

Some database engines normalize unquoted identifiers; others treat quoted identifiers as case-sensitive. For example, a migration creating a quoted lowercase table name while the repository queries an uppercase name can yield "table not found" even when the names look nearly identical.

Check:

- Actual table names in the database catalog.
- Schema/`search_path`/`currentSchema` in the JDBC URL.
- Spring Session `table-name` configuration.
- How migrations quote identifiers.
- Privileges on the exact schema and exact tables.

Avoid renaming tables arbitrarily while sessions are actively stored. If a rename is necessary, plan data copy/migration and coordinated deployment. Both the session table and attributes table names must match the repository convention.

## 7. Missing Database Privileges Errors

The application runtime generally needs to read, insert, update, and delete session data. Depending on the database and custom schema, required privileges typically include:

- `SELECT` on the session and attributes tables.
- `INSERT` to create session and attribute rows.
- `UPDATE` to update session metadata/attributes.
- `DELETE` to invalidate sessions, remove attributes, and run cleanup.
- `USAGE` on the schema or equivalent permission to access objects.
- Sequence privileges if a custom schema uses sequences/identities requiring separate grants.

Do not grant `CREATE`, `ALTER`, `DROP`, or database admin privileges to the application runtime merely to work around a missing-table error. DDL privileges belong on a separate migration account.

Illustrative PostgreSQL example assuming schema `app_session` and role `app_runtime`:

~~~sql
GRANT USAGE ON SCHEMA app_session TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE app_session.spring_session,
         app_session.spring_session_attributes
TO app_runtime;
~~~

Actual table names may be uppercase or quoted depending on the migration. Adjust syntax to match the database catalog and naming. If using the standard schema with differently named tables, the grant above will not automatically apply.

Some databases require separate sequence grants or database connect privileges. Verify against catalog metadata and grant the minimum required permissions. Never grant `ALL PRIVILEGES` across an entire database when only DML on two session tables is needed.

## 8. Separating Runtime and Migration Privileges

Use two separate database identities:

| Account | Responsibility | Privileges |
| --- | --- | --- |
| `migration_user` | Create/alter schemas and indexes | Controlled DDL on the session schema |
| `app_runtime` | Read/write/delete sessions | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and required schema access |

This reduces blast radius if application credentials are leaked. It also clarifies permission failures: if migration succeeds but the app fails, check runtime grants; if migration fails, check the migration principal and DDL.

After changing grants, existing pooled connections may retain old role/session state depending on the database. Verify with a fresh connection and a real repository operation rather than relying solely on a DBA confirming `GRANT` was executed.

## 9. Diagnosing Duplicate Keys

A duplicate key means a write operation violated a primary key or unique constraint. In the standard Spring Session schema, keys generally involve:

- The session row's internal primary key.
- The session ID with a unique constraint.
- The key pair linking an attribute row to a session and attribute name.

Exact column and constraint names must be verified from the actual schema. Do not assume every duplicate key error is a colliding session ID; duplicates can arise in the attributes table or from custom schemas/indexes.

Information to gather:

1. SQLState and vendor error code.
2. Violated table and constraint name.
3. Repository operation in progress: creating a session, saving a session, updating attributes, or cleanup.
4. Request correlation ID, application node, and timestamp.
5. Whether retries, duplicate requests, or multiple nodes are processing the same session concurrently.
6. Whether a schema migration created duplicate unique indexes or misconfigured keys.

Spring may translate JDBC errors into `DataIntegrityViolationException` or `DuplicateKeyException` depending on the driver, exception translator, and version. Always inspect the root cause to identify the exact constraint.

## 10. Duplicates in the Session Table and Attributes Table

If the constraint on `SESSION_ID` is violated, check whether the same ID is being inserted multiple times. Causes include a custom ID generator that does not guarantee uniqueness, request retries re-creating the same session, stale rows lingering after flawed rotation logic, or custom code calling create/save outside the contract.

If the constraint on `PRIMARY_ID` is violated, check the internal key generator, migration/schema, and concurrent row creation. With a high-entropy UUID, natural collisions are extremely rare; if they happen frequently, suspect a hardcoded test ID generator, a buggy custom implementation, or flawed data copy/restore.

If the constraint on attributes is violated, check concurrent operations inserting the same attribute row, delete/insert update logic, transaction boundaries, and custom schemas. Two requests may update a session simultaneously; never assume the repository merges attributes automatically. Test concurrency against the exact target database and Spring Session version.

Do not delete a colliding row manually before knowing which session owns it and whether it is still active. Deleting the wrong row can log out another user or leave orphaned attribute rows.

## 11. How to Handle Duplicate Key Retries

Never retry every `DuplicateKeyException` blindly. Duplicate keys are usually data or logic errors, not transient errors like network resets. Retrying the exact same insert will likely repeat the same failure.

A safe approach:

1. Identify the violated constraint.
2. Determine whether the operation is idempotent and whether the prior attempt may have committed.
3. For session creation with a freshly generated ID, re-create per repository semantics only when you know the previous write did not succeed and without reusing the colliding ID.
4. For attribute updates, reload state and resolve versioning/concurrency per business rules.
5. If commit outcome is unknown, check state before retrying.
6. Emit metrics and cap retries; never retry unboundedly on a request thread.

For business actions like payments or orders triggered from a session-backed request, the idempotency key belongs in the business/database layer. The session repository does not replace business idempotency.

## 12. Duplicate Keys in Test Environments

Tests can trigger false duplicate keys due to fixed IDs, shared databases across parallel tests, or missing cleanup between tests. Prevention practices:

- Use isolated databases, schemas, or table prefixes per test run.
- Generate unique test session IDs; never mock the generator to return one static ID across tests.
- Clean up sessions/attributes after tests via the repository or appropriate transaction handling.
- Never run full-table cleanup while parallel tests share the database.
- Run concurrency tests with explicit synchronization barriers to reproduce races rather than arbitrary sleeps.
- Test real unique constraints rather than disabling constraints to make tests pass.

H2 is useful for fast tests, but it can differ from production in SQL dialect, identifier casing, locking, isolation, unique constraints, schema privileges, and connection behavior. Use Testcontainers or a test database running the same engine/version close to production to test duplicate keys and migrations.

## 13. Connection Exhaustion: Connection Pool Exhaustion

Spring Session JDBC needs a connection to query or save sessions. HikariCP caps the maximum number of connections. When every connection is in use and a new request needs one, it waits up to `connectionTimeout`. If the wait exceeds the timeout, the application fails with errors like "connection is not available", request latency spikes, and worker thread pools gradually saturate.

Common causes:

- Pool sized too small for concurrency and connection hold times.
- Slow queries or an overloaded database.
- Long-running transactions or held locks.
- Connection leaks where code borrows connections without closing them.
- Deadlocks/lock waits holding connections open.
- Combined pools across all application nodes exceeding database capacity.
- Session repository and business queries sharing one pool, letting one traffic spike starve the other.

Do not increase `maximumPoolSize` blindly. If the database only permits 100 connections and 8 application nodes each allow up to 30, theoretical demand can far exceed the database limit.

## 14. Reading HikariCP Metrics

Key metrics:

| Metric | Meaning | Warning sign to investigate |
| --- | --- | --- |
| `active` | Connections currently borrowed | Constantly near `maximumPoolSize` |
| `idle` | Connections currently idle | Zero for extended periods |
| `pending` | Threads waiting for a connection | Continuously rising |
| `max` | Connection pool ceiling | Sum of node pools exceeds DB budget |
| connection acquisition time | Time spent obtaining a connection | Sharp rise in P95/P99 |
| usage duration | Time a connection is held | Abnormally high compared to actual queries |

If `active` equals `max`, `idle` is 0, and `pending` rises, the pool is saturated. Next find why connections are held: slow queries, lock waits, long transactions, leaks, or pool sizing. Increasing `connectionTimeout` alone only makes requests wait longer; it creates no new connections and can keep threads pinned even longer.

HikariCP can expose metrics via Micrometer/Actuator when configured. Exact metric names depend on version and registry. Enable leak detection thresholds only at appropriate levels for investigation; too low a threshold generates false alarms on valid queries.

## 15. Estimating Pool Size Across Multiple Application Nodes

Pool sizing must be calculated across all nodes combined, not per single JVM:

~~~text
total_app_connections =
    number_of_nodes * maximum_pool_size_per_node

database_budget =
    max_connections
    - admin_reserve
    - migration_reserve
    - other_service_connections
~~~

The maximum total connections across application nodes must fit within the database budget, leaving headroom for failover, scheduled jobs, and administrative operations. If multiple datasources or read replicas exist, calculate each endpoint separately.

For example, if the database budgets 120 connections for the application across 6 nodes, setting each node's max pool to 15 caps the total at 90, leaving 30 in reserve. This is an illustrative calculation, not a universal pool size recommendation. Actual sizing depends on throughput, query latency, transaction duration, and database capacity.

Little's Law helps estimate concurrency: average connections needed roughly equals throughput multiplied by connection hold duration. Measure under real workloads rather than blindly setting pool size equal to HTTP thread count.

## 16. Separating Session and Business Connection Pools?

If the session repository experiences high traffic or different latency characteristics from business queries, consider a dedicated datasource/pool for sessions. This reduces the risk of session lookups exhausting the business pool or vice versa. However, two pools pointing to the same database still consume from the same database connection limit.

Before splitting pools:

- Verify whether your repository version supports configuring a dedicated datasource.
- Sum connections across all pools and all nodes.
- Avoid pushing total connections over the database budget.
- Configure separate timeouts, metrics, and alerts.
- Define behavior when the session pool is exhausted while the business pool is healthy, and vice versa.

Splitting pools does not fix slow queries or lock-holding transactions. It only isolates a slice of resources and must be evaluated under realistic load.

## 17. Transactions, Locks, and Connection Leaks

Session saves/deletes may occur inside transactions or via repository operations managed transactionally by the implementation. Business code may also hold transactions open across request processing. While a transaction remains open, its connection stays borrowed even when the database is not actively running a query.

Principles:

- Keep transactions short and scope them tightly to the code requiring atomicity.
- Do not call external APIs, wait on user input, or process large files while holding a DB transaction.
- Check query plans and indexes for session lookup and expiry cleanup.
- Monitor lock waits and deadlocks.
- Always close `Connection`/`Statement`/`ResultSet` when managing JDBC manually; prefer `JdbcTemplate` or a transaction manager.
- Never store a connection in a singleton field or inside a session attribute.

If Hikari leak detection reports a long-held connection, the stack trace can reveal where it was borrowed. Still, a warning does not always prove a leak; legitimate slow queries or transactions can exceed the threshold. Correlate the stack trace with DB activity and usage duration.

## 18. Cleanup Jobs and Session Table Growth

Spring Session JDBC must purge expired sessions to bound table size. Cleanup queries typically delete based on `EXPIRY_TIME` or the version's equivalent mechanism. If cleanup stops running, lacks `DELETE` privileges, or lacks proper indexes, tables can grow unboundedly and slow down both lookups and cleanup.

Check:

- Whether the cleanup job is enabled per your configuration and version.
- Whether the runtime role has `DELETE` privileges on both related tables.
- Whether indexes supporting expiry queries exist per the schema script.
- Whether cleanup runs in batches without holding overly long locks.
- Whether session attributes become orphaned if custom deletes fail to cascade or delete the child table.

Do not run full-table `DELETE` commands manually during peak hours. Use the repository's cleanup mechanism or tested batch jobs. If manual cleanup is unavoidable, filter precisely by expiry time, limit batch sizes, monitor lock/replication lag, and obtain backups and approvals per operational policy.

## 19. Schema Error Runbook

When encountering table/column not found errors:

1. Identify application version, Spring Session version, and DB engine/version.
2. Identify database, schema, `table-name`, and runtime DB user.
3. Read the root SQL exception, SQLState, and vendor code.
4. Inspect migration history and the catalog for that exact schema.
5. Compare the live schema with the version-matched script.
6. If a migration is missing, run the reviewed migration using the deployment account.
7. Verify with a session create/read/update/delete cycle from the application.
8. Monitor errors after all application nodes are updated.

If the schema is wrong due to a prior migration, prefer a controlled forward-fix. Never drop and recreate session tables while users are logged in; doing so invalidates every session and can discard user state.

## 20. Permission Denied Runbook

When the database reports missing privileges:

1. Identify the actual principal from the application's live connection rather than inferring from a secrets file.
2. Identify the failing operation: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or DDL.
3. Check privileges on the schema, tables, and sequences if any.
4. Compare runtime privileges against migration privileges.
5. Grant the minimum required privileges on the exact objects.
6. Open new connections or recycle the pool per procedure if needed.
7. Test full create, read, update, logout/delete, and expiry cleanup flows.

Do not solve this by granting DBA/superuser rights to the application. Overly broad privileges expand the blast radius if credentials are compromised.

## 21. Duplicate Key Runbook

When encountering duplicate keys:

1. Preserve the root exception, SQLState, vendor code, and constraint name.
2. Identify the violated table and column/constraint.
3. Distinguish session ID, internal primary key, and attribute key collisions.
4. Check request retries, concurrency, node IDs, and the ID generator.
5. Verify migrations did not create duplicate constraints or import/restore duplicate rows.
6. Inspect affected rows with read-only queries while protecting sensitive data.
7. Choose remediation: fix ID generation, handle concurrency, fix migration, or perform controlled data recovery.
8. Retry only when the operation is known to be safe and commit outcome is verified.

Never swallow the exception and continue as if the session were saved. If saving failed, the request may have returned a response without durable session state; establish clear semantics and error handling.

## 22. Pool Exhaustion Runbook

When Hikari connection timeouts spike:

1. Inspect `active`, `idle`, `pending`, and maximum pool size across all nodes.
2. Inspect DB connection counts and `max_connections` limits.
3. Inspect query latency, lock waits, deadlocks, and transaction ages.
4. Check leak detection/connection usage stack traces if available.
5. Determine whether the pool is saturated by session operations or business operations.
6. Shed load or scale within database limits; never push total pools beyond the DB budget.
7. Optimize queries/indexes and shorten transactions.
8. Adjust pool size/timeout only after re-measuring concurrency and DB capacity.
9. Verify `pending` drops and acquisition latency returns within thresholds.

During an incident, temporarily throttling request rates or disabling non-essential endpoints can free resources. Never restart all nodes simultaneously without coordination; that can trigger a connection storm as every pool reconnects at once.

## 23. Testing Against a Real Database

H2 is helpful for quick tests, but it can differ from production in SQL dialect, identifier casing, locking, isolation, unique constraints, schema privileges, and connection behavior. For JDBC operational issues, prefer Testcontainers running the exact target engine or a production-like staging database.

Test matrix:

| Scenario | How to trigger | Expected result |
| --- | --- | --- |
| Missing table | Skip running migrations | Startup/requests report clear schema error |
| Wrong schema/table | Point datasource to a different schema | Error is accurately classified, no unintended table created |
| Missing `SELECT` | Runtime role lacks read privilege | Repository reports permission error |
| Missing `INSERT`/`UPDATE` | Revoke write privileges | Save/create fails clearly |
| Missing `DELETE` | Revoke delete privilege | Logout/cleanup logs error and emits metric |
| Duplicate key | Induce controlled constraint violation | Root constraint identified; no infinite retry |
| Pool exhaustion | Small pool with controlled held connections | Pending/timeouts observed and test enforces deadline |
| Lock contention | Test transaction holds row/table lock | Latency/lock timeout classified properly |
| Cleanup | Create an expired session | Repository does not restore it; cleanup deletes per policy |

Never run privilege-breaking or table-locking tests on production databases. Use isolated test databases/containers and ensure tests clean up resources upon completion.

## 24. Observability and Alerting

Maintain dashboards separating the session repository from the database:

Spring Session/application:

- Success and failure rates for session create/find/save/delete.
- Repository latency at p50/p95/p99.
- Counts of `DataAccessException`, `DuplicateKeyException`, and serialization errors.
- Anomalous spikes in new sessions created after repository failures.
- Node ID, application version, and datasource name.

HikariCP:

- `active`, `idle`, `pending`, `max`.
- Connection acquisition time and usage duration.
- Timeout counts and leak detection events.

Database:

- Connection count and remaining available connections.
- Query latency, lock waits, deadlocks, and slow queries.
- Session/attributes table size and growth rate.
- Cleanup duration, rows deleted, and index health.
- Migration version and schema drift.

Never log session IDs, cookies, or serialized session payloads. When correlation is needed, use request IDs and fingerprints that cannot be reused as credentials.

## 25. Prevention Checklist

- [ ] Schema is taken from the exact Spring Session version and matching DB dialect.
- [ ] Migrations are versioned/managed and run before the application needs the tables.
- [ ] Runtime role is separated from migration role and holds only required DML privileges.
- [ ] Datasource URL, schema, `table-name`, and `search_path` are consistent across all nodes.
- [ ] Primary keys, unique constraints, and indexes match the schema script.
- [ ] Duplicate keys are diagnosed by constraint; no blind retries.
- [ ] Test ID generators never return static IDs across requests.
- [ ] Hikari `active`/`idle`/`pending`/`max` metrics are monitored and alerted on.
- [ ] Total pool sizes across all nodes fit within the database connection budget.
- [ ] Queries and transactions are short; connections are never held across non-DB work.
- [ ] Expired session cleanup has `DELETE` privileges, proper indexes, and an appropriate batch policy.
- [ ] Integration tests use a database engine matching production.
- [ ] Log redaction prevents leaking session IDs or attributes.

## 26. Conclusion

Spring Session JDBC failures must be classified by root cause. Missing/mismatched schemas require version-matched migrations; permission denied errors require least-privilege grants on the relevant schema, tables, and sequences; duplicate keys require identifying the exact constraint and conflicting operation; pool exhaustion requires measuring connection usage, queries, locks, and total connection limits across all application nodes.

Because Spring Session sits directly on the HTTP request path, a repository failure can cascade into login failures, lost state, or thread exhaustion. Stable operations require versioned schemas, low-privilege runtime accounts, connection pools sized across all nodes, controlled cleanup, safe retries, and integration tests against production-equivalent databases. During incidents, capture the root SQL error and metric evidence before altering schemas, deleting data, or resizing pools.
