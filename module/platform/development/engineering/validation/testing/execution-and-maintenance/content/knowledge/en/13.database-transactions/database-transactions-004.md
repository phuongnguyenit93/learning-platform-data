# Separating Databases, Schemas, or Tenants for Concurrent Tests

When multiple tests or CI workers write to the same database concurrently, they can read or alter each other's data. One test deleting records another test is asserting on, two workers creating the same fixed order code, or one job's migration running while another job executes can all make results flaky. Scaling up worker counts without designing isolated data regions typically causes this class of failure to surface more frequently.

**Database isolation for concurrent tests** means partitioning storage and data scope so each test, worker, or test run sees and mutates only the resources it owns. Isolation can be achieved via dedicated databases, dedicated schemas, or dedicated tenants. Each option differs in isolation strength, provisioning cost, permission requirements, and operational complexity.

Within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, this choice must tie into the test run lifecycle: creating namespaces, running migrations, seeding data, issuing connections, executing in parallel, collecting evidence, and cleaning up. The goal is enabling concurrent test execution while preserving deterministic initial states, eliminating data contention, and maintaining traceability when a worker fails.

## 1. Why Sharing a Database Causes Failures

Suppose two workers simultaneously run an order creation test. Both use tenant `qa`, customer ID `1001`, and order code `ORDER-001`. When run sequentially, tests may pass because data is cleared before the next test starts. When run concurrently, the following scenarios can happen:

- Worker A creates `ORDER-001`; worker B hits a unique constraint error creating the same code.
- Worker A deletes the customer during cleanup while worker B is inspecting that customer.
- Worker A updates order status to `CANCELLED`; worker B expects `PENDING`.
- One test re-seeds a lookup table while another test is reading it.
- Two jobs run migrations or reset the schema concurrently, causing the other job's transaction to fail.
- A test retry reuses data from the previous attempt and misreads stale state.

These are forms of **data race** and **state leakage** at the data layer. They manifest as assertion failures, deadlocks, timeouts, unique violations, or tests failing only under parallel execution. A suite that passes individually yet fails concurrently should be investigated for ownership and isolation before increasing timeouts or adding retries.

## 2. Three Common Isolation Scopes

| Strategy | Organization | Relative Isolation Level | Operational Cost |
|---|---|---|---|
| Dedicated database per worker/run | Each worker or run gets its own database, with separate schema and data | High | Higher in provisioning, migrations, connections, and storage |
| Dedicated schema per worker/run | Shared database server/database, but each worker gets its own schema | Medium to high if all queries route to the right schema | Medium |
| Dedicated tenant per worker/run | Shared database/schema; business records partitioned by tenant ID | Depends on all queries and access controls enforcing tenant isolation | Lower provisioning cost, but demands strict query controls |

No single approach is optimal for every system. Dedicated databases fit when testing migrations, database-level settings, or needing strong cross-impact isolation. Dedicated schemas often balance isolation and overhead. Dedicated tenants can work well when the application already has solid multi-tenant design and tests primarily cover tenant-scoped business flows.

## 3. Choosing Scope Based on What Needs Isolation

Before deciding between database, schema, or tenant, identify which resources tests can mutate:

- Business tables and data relationships.
- Sequences, identity counters, unique keys, and reference data.
- Schema migrations, extensions, stored procedures, triggers, and database permissions.
- Connections, transactions, locks, and session settings.
- Tenant configurations, roles, accounts, and feature flags.
- Queues, outboxes, audit records, or data written by asynchronous workers.

If tests verify schema upgrades, dedicated tenants are insufficient because tenants share the same schema and migrations. If tests only create orders in a multi-tenant application that enforces tenant filtering on every query, dedicated tenants may suffice. If tests modify global reference data, dedicated schemas or databases are usually more appropriate.

## 4. Dedicated Database per Worker or Test Run

With this strategy, each worker or run receives an independent database. Example:

```text
ci_run_8421_worker_1
ci_run_8421_worker_2
ci_run_8421_worker_3
```

Each database can be created from a template/snapshot or initialized fresh, then migrated and seeded as needed. Each worker receives only the connection string for the database it owns.

**Advantages**

- Clear separation of data and schema.
- Tests can reset their database without impacting other workers.
- Suitable for migration tests, database-level settings, and tests altering global state.
- Easy to trace resources by run ID and worker ID.

**Trade-offs**

- Time spent creating databases, running migrations, and seeding.
- Increases connection pool count, storage footprint, and server resource usage.
- CI account needs database create/drop privileges or a dedicated provisioner service.
- Worker count is bounded by quotas, storage, and database server capacity.

Dedicated databases do not automatically eliminate every conflict. If workers call a shared external API, write to shared object storage, or publish to the same queue, those resources still require dedicated namespaces. Also ensure connection strings are never misconfigured to point at a shared database.

## 5. Example: Provisioning a Dedicated Database

Provisioning can be orchestrated by CI or a session-level fixture:

```text
run_id = 8421
worker_id = 2
database_name = ci_run_8421_worker_2

1. Verify database name belongs to an allowed namespace.
2. Create database or clone from an approved template.
3. Run migrations matching the application version.
4. Seed reference data and baseline fixtures.
5. Issue dedicated connection string to the worker.
6. Run tests and collect reports.
7. Close connection pool.
8. Drop database once owner and run state are verified.
```

The SQL example below illustrates PostgreSQL. Database names are pipeline-generated identifiers; check naming rules and CI account privileges before use:

```sql
CREATE DATABASE ci_run_8421_worker_2;
```

After connecting to the new database, run migrations and seeds. Run the drop command only after all worker connections are closed and you have verified the database belongs to the finished run:

```sql
DROP DATABASE ci_run_8421_worker_2;
```

Never run drop commands with names concatenated from unvalidated input. Do not grant broad database administration privileges to test code; let a provisioner or CI service account manage database creation/deletion while the test process receives only required privileges on its database.

## 6. Dedicated Schema per Worker or Run

Dedicated schemas separate table and object namespaces within a shared database. PostgreSQL example:

```sql
CREATE SCHEMA ci_run_8421_worker_2;

CREATE TABLE ci_run_8421_worker_2.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_ref TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);
```

Another worker uses another schema, such as `ci_run_8421_worker_3`. The database server, database, and certain settings are shared, while business tables and data are separated by schema.

**Advantages**

- Faster and lighter to provision than dedicated databases on many systems.
- Each worker can run migrations against its own schema.
- Can share the database server, extensions, and some baseline data.
- Cleanup by schema and owner is straightforward with consistent naming/tagging.

**Trade-offs**

- Every connection must target the correct schema.
- Migrations, ORM mappings, sequences, and stored procedures must be schema-aware.
- Connection pools may reuse connections carrying leftover session settings.
- Certain objects or extensions belong to the database scope, not individual schemas.
- Tests may accidentally query the default schema if search path or mappings are wrong.

Dedicated schemas isolate effectively only when all queries and created objects target the right schema. An unqualified SQL query can accidentally read tables in `public` or the default schema if connection settings are incorrect.

## 7. Routing Connections to the Right Schema

In PostgreSQL, you can use schema-qualified names or configure `search_path` on the connection. Routing must stay consistent across the application, migration tool, ORM, and test fixtures.

Example using explicit schema qualification:

```sql
SELECT id, external_ref, status
FROM ci_run_8421_worker_2.orders
WHERE external_ref = 'order-run-8421-worker-2-001';
```

Or configure `search_path` for a worker-dedicated connection:

```sql
SET search_path TO ci_run_8421_worker_2;
```

When using a connection pool, never alter session settings and return the connection to the pool without resetting them. Another worker could borrow that connection and continue hitting the previous schema. Use a separate pool per schema, set the schema on borrow and reset on release, or use `SET LOCAL` inside a transaction when all operations reside within that transaction.

`SET LOCAL` example:

```sql
BEGIN;
SET LOCAL search_path TO ci_run_8421_worker_2;

SELECT id, status
FROM orders
WHERE external_ref = 'order-run-8421-worker-2-001';

COMMIT;
```

`SET LOCAL` applies only to the current transaction. Do not rely on this pattern for operations executed on other connections or transactions without setting the corresponding schema. Verify how your framework manages transactions and connection pools before selecting a routing approach.

## 8. Dedicated Tenant per Worker or Test Run

In a multi-tenant system, each worker can use a dedicated tenant ID while sharing the database and schema. The application partitions records by `tenant_id`.

Example:

```text
ci-8421-worker-1
  tenant_id = qa_8421_1

ci-8421-worker-2
  tenant_id = qa_8421_2
```

Worker 2's tests only create and read data under tenant `qa_8421_2`. Tenants can share tables like `orders`, `customers`, and `products`.

**Advantages**

- Creating a tenant is typically faster than creating a database or schema.
- Matches the application's actual multi-tenant architecture.
- Easy to parallelize tests if queries, permissions, and data are properly partitioned.
- Enables testing cross-tenant authorization rules simultaneously.

**Trade-offs**

- A single query missing a tenant predicate can read or alter another tenant's data.
- Global tables or shared configurations remain points of contention.
- Migrations and schemas are shared; migrations cannot be tested independently per tenant.
- Must ensure every job carries the right tenant context, including async tasks and background workers.
- Without genuine tenant isolation in the system, merely adding a `tenant_id` column to fixtures creates no safe boundary.

Tenant isolation must be enforced at the query layer, repository layer, database row-level security, or equivalent mechanism. Tests should verify tenant A cannot read, update, or delete tenant B's data rather than merely assuming the context was attached properly.

## 9. Ensuring Tenant Context Does Not Leak

Tenant context is typically passed via request context, security principal, transaction/session, or an ORM mechanism. During parallel execution, avoid storing tenant IDs in static variables or mutable singletons that can be overwritten across threads.

Checkpoints to verify:

- Tenant ID is resolved from an authenticated identity or context, never blindly trusted from arbitrary request fields.
- Repositories and queries consistently apply tenant scoping.
- Background jobs, event consumers, and scheduled tasks carry required tenant context.
- Connections/sessions are reset when returned to the pool.
- Cache keys include tenant ID if cached data is tenant-scoped.
- Unique constraints are scoped properly: global vs. unique per tenant.
- Cleanup deletes only data belonging to tenants from the current run.

If the database supports row-level security, policies can add a protective layer. However, policies only work when properly enabled on tables, roles, and sessions; also check owner/bypass-policy privileges on test connections. Never treat row-level security as a substitute for testing tenant boundaries.

## 10. Detailed Comparison and Selection Guide

| Question | Dedicated Database | Dedicated Schema | Dedicated Tenant |
|---|---|---|---|
| Need independent schema/migration changes? | Best fit | Fits if migration tool supports schema targets | Unsuitable when schema is shared |
| Need to test database-level settings? | Suitable | Limited because database is shared | Limited |
| Need fast spin-up of many workers? | More resource intensive | Usually balanced | Usually lightest if app supports it well |
| Need to prevent cross-queries? | Clear database boundary | Schema boundary; requires accurate routing | Depends on tenant enforcement across all access paths |
| Need to test tenant authorization? | Testable, though tenant isolation isn't shared | Testable | Direct fit |
| Cleanup method? | Drop database | Drop schema | Delete tenant data and tenant metadata |
| Misconfiguration risk | Connection points to wrong DB | Search path/ORM mapping points to wrong schema | Missing tenant filter or leaked context |

A practical selection rule:

- Choose **dedicated database** when tests require strong isolation, independent migrations, or mutating global database state.
- Choose **dedicated schema** when isolating tables and migrations per worker while sharing a database server/database.
- Choose **dedicated tenant** when the application already provides reliable multi-tenant enforcement and tests mainly mutate business data.
- Choose **sequential execution or locks** when resources cannot be safely partitioned and tests must modify global state.

## 11. Combining Scopes by Test Type

Not every test in a suite has to use the same scope. Example:

| Test Type | Suggested Isolation | Rationale |
|---|---|---|
| Unit test with fake repository | No real database needed | Test focuses on component logic. |
| Repository integration test | Dedicated database or schema per worker | Needs SQL and constraint verification without data collisions. |
| Migration test | Dedicated database per scenario/version | Can upgrade from older schemas without impacting other suites. |
| Multi-tenant API test | Dedicated tenant per worker plus cross-tenant access checks | Verifies data and authorization per tenant. |
| Tests using immutable reference data | Can share read-only baseline | Avoids repeated seeding if no test is allowed to mutate it. |
| Tests modifying global configuration | Dedicated database/schema or serialized via lock | Global state is not partitioned by tenant. |

An effective hybrid model uses dedicated databases/schemas per worker, dedicated tenants per test or scenario, and read-only reference data seeded once. Mutable data is created per test so cleanup stays small and exact.

## 12. Generating Stable, Unique Namespaces

Every data resource needs a name that is traceable and collision-free across concurrent runs. A namespace can be constructed from:

```text
<environment>-<pipeline-id>-<job-id>-<worker-id>

Example:
ci-8421-job-3-worker-2
```

Names must respect the database engine's character and length limits. If limits are short, combine a partial identifier with a deterministic hash to avoid collisions. Never include emails, usernames, or personal data in database/schema/tenant names.

Values to store in run metadata:

- Run ID, job ID, worker/shard ID, and attempt ID.
- Provisioned database/schema/tenant.
- Selected connection profile or endpoint (no secrets).
- Migration version and seed version.
- Creation timestamp, TTL, owner, and cleanup status.
- Related test reports and resource IDs.

Retries need clear rules. You can reuse the same namespace if state is completely reset and attempts are tracked separately, or allocate a fresh namespace per attempt to avoid reading leftover data. Never let retries silently reuse data of unknown origin.

## 13. Migrations Under Concurrent Workers

Migrations are a common source of contention. If multiple workers run migrations against a shared schema/database simultaneously, they can contend on locks, execute duplicate DDL, or record inconsistent migration versions.

Common strategies:

- **Dedicated database/schema:** each worker migrates its own isolated region. Suitable for testing migrations in parallel.
- **Tenants sharing a schema:** run migrations once before opening the test gate; workers seed only their own tenant data.
- **Shared database baseline:** a provisioner creates, migrates, and seeds the baseline beforehand; workers receive connections only once ready.
- **Dedicated migration tests:** use isolated databases to stand up older schema versions, upgrade, and validate post-migration data.

Do not let individual test methods run migrations against a shared schema. If migrations must be tested, separate them into a job/suite with its own lifecycle and avoid running concurrently with suites using that schema.

After migration, record the applied version and verify schema compatibility before tests begin. If migration fails, mark a setup/migration failure and preserve logs; never run business tests against a half-migrated schema.

## 14. Data Seeding and Reference Data

Seeding must align with the isolation scope. Dedicated databases/schemas can seed the entire baseline; dedicated tenants may seed only tenant-owned data. Shared reference data should be immutable or read-only.

Principles:

1. Separate reference data from mutable scenario data.
2. Version seed datasets and record them in run metadata.
3. Use namespace-unique identifiers for test-created data.
4. Never depend on leftover data from prior runs.
5. Run seeding before opening the execution gate and verify required counts/states.
6. Never allow one worker to refresh/truncate a shared table while another worker is reading it.

If baseline data is large, create a read-only template/snapshot and clone or copy-on-write per database/schema. Verify how your database engine handles snapshots and storage quotas; do not assume cloning is free or completely shares zero physical resources.

## 15. Transaction Rollback Does Not Fully Replace Database Isolation

Some tests open a transaction and roll it back to clean up afterward. This is useful, yet it does not solve all problems of concurrent testing.

Rollback may fit when:

- The test and code under test use the same connection/transaction.
- All write operations occur inside that transaction.
- No background worker or separate service needs to see uncommitted data.
- The test does not need to verify real commit behavior or transaction boundaries.

Rollback is insufficient when:

- The application opens separate connections and commits independently.
- The test calls an API over HTTP to another service process.
- Messages/events are published to a broker or async jobs run outside the transaction.
- Side effects hit caches, object storage, email sinks, or external providers.
- The test must verify isolation levels, locking, real commits, or migrations.
- Sequences/identities or non-transactional resources do not revert as the test expects.

If two tests share the same database and record, rollback does not prevent concurrent reads/writes from interfering prior to rollback. Transaction isolation levels affect observed phenomena but do not replace isolated data design. Under parallel execution, prefer dedicated namespaces or records; use rollback as supplementary cleanup where appropriate.

## 16. Isolating Connection Pools and Transaction Contexts

Connection pools reduce connection setup overhead, yet can leak session state if workers share a pool or connections are returned without resetting.

Operational principles:

- Configure pools for the right database/schema/tenant scope; never share one pool carrying mutable session state across multiple namespaces without guaranteed reset.
- Return connections to the pool after transactions complete or roll back.
- Reset session settings like `search_path`, role, timezone, and isolation level before connection reuse.
- Never store tenant context in global variables shared across threads.
- Cap total connections across all workers so they do not exceed `max_connections` or equivalent quotas.
- During teardown, stop async workers/tasks before closing pools and dropping databases/schemas.

If each worker creates its own pool, calculate total expected connections: worker count multiplied by pool maximum, plus connections for the application, migrations, and monitoring. Scaling workers without budgeting pool sizes can trigger "too many connections" errors even when data is well isolated.

## 17. Avoiding Contention on Shared Locks and Data

Even when each worker has its own database/schema/tenant, certain resources may remain shared: global catalogs, central sequence tables, business locks, counters, schedulers, or configuration tables. Identify these resources in suite design.

Common measures:

- Use read-only reference data.
- Create dedicated records instead of updating a fixed record.
- Use unique keys namespaced by run/worker.
- Allocate shared resources via an allocator/lease if safe creation isn't possible.
- Use bounded-timeout locks for genuinely exclusive operations.
- Serialize only the test group that must mutate global state.
- Do not use sleeps or blind retries to mask data contention.

Locks should protect only non-partitionable resources. If a suite routinely serializes many tests because they write the same record, revisit fixture and namespace design.

## 18. Example: Organizing Parallel Tests by Worker

Suppose CI runs four workers for an order service integration suite. Each worker gets its own database and may run multiple test methods concurrently within the worker.

```text
Pipeline run: ci-8421

Worker 1 -> database ci_8421_w1 -> seed v12
Worker 2 -> database ci_8421_w2 -> seed v12
Worker 3 -> database ci_8421_w3 -> seed v12
Worker 4 -> database ci_8421_w4 -> seed v12

Each test:
  - creates customer/order with a unique external_ref
  - records test_id and attempt_id in metadata
  - cleans up test-owned data

Worker teardown:
  - stops async tasks and closes connection pool
  - collects reports/logs
  - provisioner verifies owner then drops database
```

If the four workers use dedicated schemas instead of dedicated databases, they can share a database server/database; each connection must route to its assigned schema. If using dedicated tenants, all queries and background jobs must enforce tenant scoping. Choose the option based on what the tests verify and the application's proven isolation capabilities.

## 19. Verifying That Isolation Actually Works

Do not trust database/schema/tenant names blindly. Include checks confirming one worker cannot see or alter data belonging to another worker.

Example tenant boundary check:

1. Worker A creates a customer in tenant A.
2. Worker B creates another customer in tenant B.
3. Worker A queries tenant A's customer and receives its own record.
4. Worker A attempts to access tenant B's customer ID via the tested API path.
5. The system rejects or hides the record per defined policy.
6. Both workers update their own data concurrently and verify no overwrites occur.

For schema isolation, verify queries from worker A's connection cannot read worker B's tables under normal application configuration. For database isolation, verify worker A's connection string and credentials target only its database and cannot access worker B's database beyond granted privileges.

Run isolation checks both concurrently and repeatedly. Timing-sensitive bugs can be missed if isolation tests always run sequentially.

## 20. Cleanup, Ownership, and Interrupted Runs

Ephemeral databases/schemas/tenants need an owner, run ID, and TTL. Cleanup must run even when assertions fail, tests time out, or pipelines are canceled. A janitor can reclaim resources past TTL, but only after verifying the run has ended and the resource falls within managed scope.

Cleanup workflow:

1. Stop test workers and background processes that might still hold connections.
2. Collect reports, logs, migration versions, and required metadata.
3. Close transactions and connection pools.
4. Verify the database/schema/tenant belongs to the finished run.
5. Delete exact resource IDs or namespaces; never use broad wipe commands.
6. Re-check inventory and record cleanup status.
7. If deletion fails, log owner, resource ID, error, and retry/TTL timestamp.

For dedicated tenants in a shared database, clean up by verified tenant ID. Never `TRUNCATE` shared tables or delete with broad predicates that could affect other tenants. For schemas, drop only the worker-owned schema after confirming no active connections remain. For databases, close connections before dropping and use restricted provisioner credentials.

## 21. Metrics to Monitor When Increasing Concurrency

When scaling worker counts, monitor both throughput and contention signals:

| Metric | Meaning | Signs to Investigate |
|---|---|---|
| Database/schema/tenant provisioning time | Time to allocate isolated storage | Spikes sharply as worker count grows |
| Migration duration | Time to bring schema to target version | Lock contention or overlapping migrations |
| Active DB connections | Connections from tests and application | Approaching connection limit |
| Lock wait/deadlock count | Lock contention | Rises with concurrency or concentrates on one table |
| Unique constraint violations | Unique key collisions | Missing run/worker namespacing on IDs/fixtures |
| Test retry/flaky rate | Rate of tests requiring retries or flaking | State leakage or race conditions |
| Cleanup failure/orphan count | Unreclaimed resources | Databases/schemas/tenants accumulating across runs |
| Test duration per worker | Runtime per worker | One worker slowed by data volume or contention |

Measure a baseline at low concurrency, then scale up gradually. If runtime stops decreasing as workers are added, bottlenecks may lie in database connections, locks, migrations, I/O, or shared resources. Do not simply add workers to cut duration; inspect total load and result stability.

## 22. Common Mistakes

- **Sharing one database and fixed data across all workers:** causes unique conflicts and state leakage.
- **Assuming tenant ID alone guarantees isolation:** queries or background jobs missing tenant scope can still access across boundaries.
- **Creating separate schemas without routing connections:** queries silently fall back to the default schema.
- **Changing `search_path` in a pooled connection without resetting it:** subsequent workers may hit the previous schema.
- **Running migrations concurrently on a shared schema:** causes locks or inconsistent version metadata.
- **Using rollback as a substitute for all isolation:** operations on other connections or external side effects are not rolled back.
- **Sharing mutable accounts or global reference records:** tests still contend even when business tables are separated.
- **Generating fixed IDs:** workers collide on unique keys or delete each other's records during cleanup.
- **Failing to budget total connection pools:** adding workers exhausts database connections.
- **Cleaning up with overly broad commands:** risks wiping data or schemas from other runs.
- **Not recording migration/seed versions:** makes initial-state failures hard to reproduce.
- **Treating zero deadlocks as proof of proper isolation:** data can still be cross-read or overwritten without triggering deadlocks.

## 23. Isolation Selection and Operations Checklist

**Scope Design**

- [ ] Identified which data, schemas, tenants, and resources tests can mutate.
- [ ] Selected dedicated database, dedicated schema, dedicated tenant, or serialization per risk.
- [ ] Defined unique namespaces by run, worker, and attempt.
- [ ] Identified which reference data is shared read-only.
- [ ] Verified all queries, background jobs, and caches enforce proper scope.

**Database Preparation**

- [ ] Provisioned database/schema/tenant before tests start.
- [ ] Migrations ran in the proper scope and version.
- [ ] Seeding completed and is versioned.
- [ ] Connection strings, search paths, or tenant contexts match the worker.
- [ ] Connection pools and transactions reset prior to reuse.
- [ ] Total connections and quotas fit the worker count.

**Execution and Verification**

- [ ] Each test uses isolated IDs/fixtures for mutable data.
- [ ] Cross-worker/tenant/schema isolation tests are executed.
- [ ] Locks, deadlocks, unique conflicts, and retries are monitored.
- [ ] No migrations/resets run on regions actively used by other workers.
- [ ] Reports record run ID, worker ID, database/schema/tenant, and seed version.

**Cleanup**

- [ ] Stopped background tasks and closed connection pools.
- [ ] Collected evidence before deleting data/environments.
- [ ] Deleted only resources with verified owner and finished run.
- [ ] Checked for orphan resources and logged cleanup failures.
- [ ] TTL/janitor enforces clear grace periods and reclamation scope.

Separating databases, schemas, or tenants lets tests run concurrently without sharing mutable state. Dedicated databases fit strong boundaries and independent migrations; dedicated schemas balance overhead and table-level scope; dedicated tenants excel when the application enforces full tenant isolation. Combining worker-scoped namespaces, versioned migrations/seeds, managed connection pools, cross-scope checks, and ownership-based cleanup keeps parallel results stable, reproducible, and traceable in CI/CD.
