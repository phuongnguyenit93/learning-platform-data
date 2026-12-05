# Separating Application, Testing, and Schema Migration Accounts in Spring Data Cassandra

## 1. Goal and Practical Scenario

A **Spring Data Cassandra** service typically uses repositories, `CassandraTemplate`, and `CqlSession` to read from and write to Apache Cassandra. The service also needs to create tables during deployment, run integration tests, and occasionally migrate data when query models change. If all of these tasks use **the same high-privilege Cassandra account**, a configuration bug or an unintended application action can affect schemas and data beyond the business scope.

For example, an orders API only needs to read from and write to `commerce.orders_by_customer`. If the API uses an account with `DROP` permission, a bug executing a table-drop command or a mis-invoked admin script will have a massive blast radius. Conversely, if the API account only has access to the exact tables it needs, out-of-scope operations will be rejected by Cassandra.

This lesson belongs to the **Security** chapter and focuses on separating permissions across three workloads:

1. **Runtime application:** serves user requests and reads/writes authorized tables.
2. **Testing:** runs tests against dedicated data and keyspaces, with just enough permissions to prepare and clean up fixtures.
3. **Schema migration:** executes DDL and data-migration steps inside a controlled, auditable deployment pipeline.

By the end of this lesson, you should be able to explain why these three accounts must not be shared; configure authentication/authorization, grant permissions via CQL, connect Spring Boot using separate secrets, test both allowed and forbidden operations, and organize migrations without breaking partition-key queries, consistency, or paging.

## 2. Distinguishing Authentication, Authorization, and Business-Layer Controls

| Mechanism | Question | Example in Cassandra | Limitation |
| --- | --- | --- | --- |
| Authentication | Who is connecting? | A role with `LOGIN = true`, authenticated via password or another supported mechanism | Successful authentication does not grant permission to read tables |
| Authorization | What is the role allowed to do on which resource? | `GRANT SELECT ON TABLE commerce.orders_by_customer ...` | Primarily controls keyspace/table/resource access; does not automatically enforce per-customer access |
| Application authorization | Whose data can the end user view? | The API extracts tenant/customer from a verified principal and builds partition-key queries | Must be implemented by the application layer and data design |
| Network and transport security | Is the connection protected? | TLS, network policies, and certificate verification | Does not replace `SELECT`/`MODIFY` permissions |
| Audit and observability | Who changed permissions, schemas, or data? | Deployment logs, auditing as supported by the system, metrics | Does not block an operation that already has permission |

**Key takeaway:** in a multi-tenant model, `GRANT SELECT ON TABLE orders_by_customer` does not mean "read orders for only one `customer_id`." An account granted permission on a table can access any rows permitted by CQL and the schema. The application must still authenticate the end user, check tenant access, construct `WHERE` clauses from verified information, and have tests preventing cross-tenant reads.

## 3. Enabling Cluster Protection Before Designing Roles

### 3.1. Cassandra May Not Enforce RBAC by Default

Apache Cassandra lets you configure authentication and authorization backends in `cassandra.yaml`. For common built-in mechanisms, the two core settings are:

```yaml
# Example Apache Cassandra cluster configuration snippet; not application.yml.
authenticator: PasswordAuthenticator
authorizer: CassandraAuthorizer
role_manager: CassandraRoleManager
```

Configuration names may need fully qualified class names depending on the version/packaging. Check your Cassandra version and cluster deployment runbook before making changes. When using `PasswordAuthenticator`, passwords are stored as hashes in Cassandra's auth infrastructure; configure appropriate availability/replication for the `system_auth` system keyspace according to operational documentation.

In some default Cassandra configurations, `AllowAllAuthenticator` does not authenticate connections and `AllowAllAuthorizer` does not check permissions. In such an environment, writing `GRANT` statements does not provide the protection layer you expect. Check the active backend and **actually test with a low-privilege account** before concluding the system enforces least privilege.

Changing authentication/authorization on a live cluster is a cluster-level operational procedure: it requires a rollout plan, fallback administrative accounts, a recovery plan, and `system_auth` availability. Never apply security changes directly to production from a YAML snippet alone.

### 3.2. Inherited Permissions by Resource Scope

Cassandra has a data resource hierarchy:

```text
ALL KEYSPACES
└── KEYSPACE commerce
    ├── TABLE orders_by_customer
    ├── TABLE order_events
    └── TABLE customer_profiles
```

Permissions granted on `KEYSPACE commerce` apply to child tables according to authorization rules; permissions granted directly on a `TABLE` are restricted to that table. Therefore:

- `GRANT SELECT ON TABLE commerce.orders_by_customer` is narrower than `GRANT SELECT ON KEYSPACE commerce`.
- `GRANT MODIFY ON KEYSPACE commerce` allows modifying data across all applicable tables in the keyspace, including tables created later.
- `GRANT ALL PERMISSIONS` on a keyspace is usually far broader than runtime needs.
- `SUPERUSER = true` bypasses normal permission checks; never attach it to service connections.

Common permissions:

| Permission | Scope of Use | Notes |
| --- | --- | --- |
| `SELECT` | Read tables via CQL | Does not guarantee tenant filtering or efficient queries |
| `MODIFY` | `INSERT`, `UPDATE`, `DELETE`, and also `TRUNCATE` on the granted table | Cassandra does not separate "INSERT only, no DELETE/TRUNCATE" via this basic permission |
| `CREATE` | Create matching resources, e.g., tables in a keyspace | Intended for migrations / schema provisioning |
| `ALTER` | Alter schema/keyspace/table within the granted scope | Not intended for runtime APIs |
| `DROP` | Drop resources within the granted scope | Grant only for controlled steps, avoid granting by default |
| `AUTHORIZE` | Grant/revoke corresponding permissions | Usually reserved for permission administrators |
| `SUPERUSER` | Highest special privilege | Reserved for strict administrative channels, never application accounts |

This table describes permissions on data resources; Cassandra also has permissions for roles, functions, MBeans, and other resources. A permission does not always apply to every resource type. When granting at a parent scope, inspect inherited permissions and roles `GRANT`ed to login roles.

**Important note on `MODIFY`:** if runtime is allowed to write to a table, Cassandra native RBAC also permits destructive data commands such as `TRUNCATE` on that table. Separating accounts only limits access scope; preventing accidental data deletion still requires restricting code paths, operational procedures, backup/restore practices, and deployment permissions.

## 4. Designing an Account Matrix by Workload

Suppose the system has a production keyspace `commerce` and a testing keyspace `commerce_it`.

| Identity / Login Role | Environment | Expected Minimum Permissions | Should Not Have |
| --- | --- | --- | --- |
| `orders_runtime` | Production | `SELECT`, `MODIFY` on required order tables | `CREATE`, `ALTER`, `DROP`, `AUTHORIZE`, `SUPERUSER` |
| `orders_report_reader` | Production | `SELECT` on approved reporting or projection tables | `MODIFY` and DDL |
| `orders_test_runner` | Integration | `SELECT`/`MODIFY` on test tables; fixture setup permissions as needed | Permissions on production `commerce` |
| `orders_schema_migrator` | Production via CI/CD | `CREATE`/`ALTER` in required scope; additional `SELECT`/`MODIFY` only for backfills | Superuser; default `DROP` |
| `security_admin` | Admin channel | Create roles, grant/revoke, bootstrap resources | Credentials embedded in apps or images |

The runtime and migrator accounts have different lifecycles. Runtime runs continuously, so it holds the fewest privileges; the migrator runs in a **short-lived release job**, holding planned DDL permissions. The test account cleans up fixtures and tests denied permissions, so it exists only in an isolated environment.

You can use a **non-login permission role** as a permission group, then grant that role to login roles. This helps when multiple services share the same permissions, though you must review inheritance to avoid unintentional privilege expansion. Example:

```sql
-- Permission-group role; LOGIN and SUPERUSER are both false by default.
CREATE ROLE commerce_orders_rw WITH LOGIN = false
    AND SUPERUSER = false;

GRANT SELECT ON TABLE commerce.orders_by_customer
    TO commerce_orders_rw;
GRANT MODIFY ON TABLE commerce.orders_by_customer
    TO commerce_orders_rw;

-- Executed by an account with appropriate administrative privileges.
GRANT commerce_orders_rw TO orders_runtime;
```

When only one service exists, granting table permissions directly to the login role can be simpler. Whether using groups or direct grants, check the **total effective permissions** of the login role, including inherited permissions.

## 5. Provisioning Accounts and Permissions with CQL

### 5.1. Initializing Roles via an Admin Channel

The snippet below illustrates defining three login roles. Run it using a protected administrative account, and **never put real passwords into Git, CI logs, or documentation**. The strings below are placeholders, not usable passwords:

```sql
-- Illustrative role bootstrap; use a secure provisioning tool
-- to issue actual passwords or credentials.
CREATE ROLE orders_runtime
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = '<PROVISION_AT_RUNTIME>';

CREATE ROLE orders_test_runner
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = '<PROVISION_IN_TEST_ENV>';

CREATE ROLE orders_schema_migrator
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = '<PROVISION_FOR_MIGRATION_JOB>';
```

`CREATE ROLE` requires appropriate role-management permissions. In a system with a secret manager, let the provisioning workflow generate secure passwords and deliver credentials via a controlled channel; avoid static SQL scripts containing credentials. Do not rely on `CREATE ROLE IF NOT EXISTS` to rotate passwords: when a role already exists, the command does not automatically synchronize passwords or permissions to the expected state.

### 5.2. Granting Runtime Permissions on the Exact Tables

Suppose the API reads and writes a table designed for the "orders by customer" query:

```sql
CREATE TABLE IF NOT EXISTS commerce.orders_by_customer (
    customer_id text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

-- Executed by an operator or pipeline with grant permissions.
GRANT SELECT ON TABLE commerce.orders_by_customer
    TO orders_runtime;

GRANT MODIFY ON TABLE commerce.orders_by_customer
    TO orders_runtime;
```

In a real environment, the table must be created via a **schema migration job** before running the grant step. The `CREATE TABLE` statement here only describes the example fixture. Do not configure runtime to recreate tables from entity mappings.

If an application only reads data, grant only `SELECT`. If an endpoint only needs to read `customer_profiles`, do not grant `MODIFY` on that table. When a service uses multiple tables for different query patterns, list each table and its required CQL operations individually.

Do not use `GRANT ALL PERMISSIONS ON ALL KEYSPACES` or `GRANT ALL ON KEYSPACE commerce` as a quick fix for permission errors. Broad grants defeat the purpose of account separation.

### 5.3. Granting Controlled Schema Migration Permissions

The migrator only needs permissions on the keyspace it manages. The following examples allow creating tables and altering schemas in `commerce`:

```sql
GRANT CREATE ON KEYSPACE commerce
    TO orders_schema_migrator;

GRANT ALTER ON KEYSPACE commerce
    TO orders_schema_migrator;

-- Do not grant DROP by default.
-- Only add SELECT/MODIFY on specific tables if the migration
-- genuinely needs to read or backfill data.
```

You can grant `ALTER` on specific tables instead of the entire keyspace if migrations only alter a known set of resources. However, creating **new tables** requires `CREATE` on the target keyspace; therefore, the migration job's permissions must reflect the exact change type. When a role creates a new resource, Cassandra automatically grants corresponding permissions on that resource to the creating role. After each migration, inspect effective permissions to prevent unintended privilege accumulation.

`DROP` should only be granted temporarily for a release with an approved destructive schema step; for incompatible changes, prefer creating a new table, migrating data, and dropping the old table in a later release.

### 5.4. Granting Test Permissions on a Dedicated Keyspace

In an integration test environment, grant permissions to `orders_test_runner` on the **test keyspace created by the bootstrap process**:

```sql
GRANT SELECT ON KEYSPACE commerce_it
    TO orders_test_runner;
GRANT MODIFY ON KEYSPACE commerce_it
    TO orders_test_runner;

-- If the test runner itself needs to create fixture tables:
GRANT CREATE ON KEYSPACE commerce_it
    TO orders_test_runner;
GRANT ALTER ON KEYSPACE commerce_it
    TO orders_test_runner;
```

If tests only execute repositories against pre-created tables, `CREATE`/`ALTER` are unnecessary. When a test runner has permission to prepare schemas, restrict that account to a test cluster or test keyspace—**never** reuse production credentials. Cassandra authorization has no concept of "this is a test account so its CQL is safe"; safety comes from enforced permissions and environment boundaries.

### 5.5. Inspecting and Revoking Permissions

An administrator with appropriate privileges can inspect:

```sql
LIST ALL PERMISSIONS OF orders_runtime;
LIST ALL PERMISSIONS OF orders_test_runner;
LIST ALL PERMISSIONS OF orders_schema_migrator;
```

Review permissions inherited from group roles as well. To revoke a directly granted permission:

```sql
REVOKE ALTER ON KEYSPACE commerce
    FROM orders_schema_migrator;
```

Do not revoke a permission and assume every active connection immediately sees the new permission state: authorization caching and propagation timing depend on cluster configuration. During rotation or emergency revocation, account for existing login sessions, caches, and transition windows.

## 6. Using Runtime Credentials in Spring Boot and Spring Data Cassandra

### 6.1. Configuring the Application Not to Modify Schemas

Example with Spring Boot 3.x using username/password provided via a secret manager or environment variables:

```yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal.example
      - cassandra-2.internal.example
    port: 9042
    local-datacenter: dc1
    keyspace-name: commerce
    username: ${CASSANDRA_RUNTIME_USERNAME}
    password: ${CASSANDRA_RUNTIME_PASSWORD}
    schema-action: NONE
    ssl:
      enabled: true
      verify-hostname: true
```

Hostnames and datacenter names are examples only. Enabling TLS requires **trusting the proper CA/certificate** and matching server TLS configuration; setting a client flag alone is not enough. Modern Spring Boot versions can use SSL bundles when trust material must be supplied. Do not disable hostname verification to "fix" certificate errors in production.

`schema-action: NONE` tells the application not to perform schema operations on startup. This is a framework-level defense; **Cassandra permissions are the actual enforcement layer**. If configuration is accidentally changed to create/modify schemas, a runtime account lacking DDL privileges will still be rejected by the server.

Repositories and `CassandraTemplate` use the Spring-managed `CqlSession`. If an application can manually construct additional sessions with different credentials, audit all code paths to ensure no "hidden" connection uses an admin account.

### 6.2. Never Store Secrets in Source Code or Logs

Runtime, test, and migrator credentials should be managed separately; pipelines should receive only the environment-appropriate secret for the duration required. Avoid:

- Committing passwords into `application.yml`, migration files, unit tests, or container images.
- Printing raw usernames/passwords in exceptions, debug output, or trace variables.
- Passing secrets as command-line arguments easily exposed via process listings or shell history.
- Using the same secret across all environments and services.

You can use environment variables, secret volumes, or a secret manager supported by your infrastructure; choose an option matching your team's secret-protection policies. Restrict read access to secrets and retain an audit trail for reads and changes.

### 6.3. Zero-Downtime Credential Rotation

A rollout approach that is generally safer than changing the password on a single account is using **two alternating login roles**:

1. Provision `orders_runtime_v2` with the same permissions as the old role, verify permissions, and test connectivity.
2. Update secret configuration so new instances log in with role v2; roll out incrementally.
3. Monitor authentication error rates, read/write queries, latency, and connection pool health.
4. Confirm instances using the old role have stopped and no jobs still depend on it.
5. Revoke permissions/login ability on the old role and clean up credentials per procedure, accounting for caches and old connections.

If policy requires keeping a single username, you can use password rotation with rolling reconnects, provided you understand driver re-authentication behavior and when new configurations take effect. Either way, do not declare rotation complete merely because the secret manager updated; test connections and queries over a new login session.

## 7. Separating Schema Migration from Application Startup

### 7.1. Why Not Let Every Instance Run DDL?

Suppose 10 pods start concurrently and all 10 run `CREATE TABLE` or `ALTER TABLE`. Even when some statements support `IF NOT EXISTS`, this easily causes contention, inconsistent states during deployment, and overly broad runtime privileges. DDL in Cassandra must account for schema agreement and multiple application versions accessing the table concurrently.

A proper pipeline typically follows this sequence:

```mermaid
flowchart TD
    A[Review migration and required permissions] --> B[Provision required schema/roles]
    B --> C[Run migration once per release]
    C --> D[Verify schema agreement and metadata]
    D --> E[Run smoke tests with runtime role]
    E --> F[Deploy/allow new instances to receive traffic]
    F --> G[Observe CQL errors, latency, data, and paging]
    G --> H[Revoke temporary permissions and close migration job]
```

Not every system must use the exact same migration tool. What is mandatory is **versioning, applied state tracking, failure detection, dedicated credentials, and outcome verification**. Tools common in SQL databases do not automatically support all Cassandra features; only use a runner/migration tool verified compatible with your cluster and CQL version.

### 7.2. Example Schema-Expansion Migration

Suppose you need to add a `source` column to `commerce.orders_by_customer`:

```sql
-- Migration V002, executed by orders_schema_migrator.
ALTER TABLE commerce.orders_by_customer
ADD source text;
```

Inspect the initial schema, migration history, and re-run conditions before executing. If a migration applied partially, the pipeline must detect and handle that state per procedure. Do not use `CREATE TABLE IF NOT EXISTS` as a schema correctness check: the command does not verify that all columns, types, and clustering orders match the entity.

Compatible rollout workflow:

1. **Expand:** add the new column while current code can still run with the column `null`.
2. **Deploy:** new application version knows how to read the optional column and can begin writing the new field.
3. **Backfill:** if needed, migrate data partition by partition with checkpoints and rate limiting.
4. **Verify:** compare old/new data samples, error rates, paging, and consistency per use case.
5. **Contract:** only after all old versions are retired do you enforce new business constraints or drop compatibility with legacy data.

Cassandra does not provide multi-step transactional DDL as expected in some SQL databases. A migration that succeeds on an early step and fails on a later step needs a **step-by-step resume/recovery plan**—never assume automatic rollback of the entire schema.

### 7.3. When Changing Partition Keys or Clustering Keys

In Cassandra, table design starts from queries. If an API shifts from "list by customer" to "list by status within a time range," editing the repository or `@Query` is not enough. You typically need a new query table, such as `orders_by_status_day`, with partition keys and clustering keys tailored to that query.

Careful workflow:

- Create the new table using the migration role, with an appropriate primary key and reviewed TTL/replication policies.
- Add an update path for the new table (dual-write or a reconciled pipeline), handling retries and idempotency.
- Backfill historical data across bounded partitions, avoiding full scans that overload the cluster.
- Verify `@Query` statements, repositories, paging state, clustering order, and consistency on the new table.
- Gradually shift read traffic, monitor data quality and latency, and only clean up the old table once all dependencies are gone.

Do not add `ALLOW FILTERING` to dodge designing a new table. It may permit certain queries, but provides no guarantee of low cost, especially on large tables or queries missing a partition key.

### 7.4. Schema Permissions Do Not Imply Backfill Permissions

A migrator granted `CREATE`/`ALTER` on a keyspace does not necessarily have permission to read/write **every existing table**. If a backfill job needs:

```sql
SELECT * FROM commerce.orders_by_customer
WHERE customer_id = ?;
```

you must evaluate granting appropriate `SELECT`; writing to a target table requires `MODIFY` on that target table. Do not grant `SELECT` and `MODIFY` across the whole keyspace if only two specific tables are needed. Likewise, dropping an old table at the end of the lifecycle requires approval and appropriate `DROP` permission, potentially run by a separate maintenance job.

Beyond permissions, backfills must manage throughput and paging: read by partition/paging state rather than assuming SQL offsets, avoid accidentally creating oversized partitions, and monitor consistency, timeouts, and retries so the cluster is not overloaded.

## 8. Security Tests Must Run Against Real Authorization

### 8.1. Why Mock Repositories Cannot Verify Permissions

A test like:

```java
when(repository.findByKeyCustomerId("KH-01"))
    .thenReturn(List.of(order));
```

does not log in to Cassandra and does not send CQL through the driver; it cannot prove `SELECT` is allowed or `CREATE TABLE` is blocked.

A security test suite should run against real Cassandra with authentication and authorization **enabled**. Testcontainers is a viable option for isolating environments, but a **Cassandra container using default settings may not enable RBAC**. Start the test cluster with `PasswordAuthenticator`/`CassandraAuthorizer` and bootstrap roles, keyspaces, and tables via a controlled fixture before running negative tests. Skipping this step allows forbidden operations to succeed and creates a false sense of security.

### 8.2. Integration Test Matrix by Role

| Role | Operation | Expected Result to Verify |
| --- | --- | --- |
| Runtime read/write | `SELECT` on allowed table | Succeeds |
| Runtime read/write | `INSERT` on allowed table | Succeeds |
| Runtime read/write | `CREATE TABLE` in test keyspace | Denied |
| Runtime read/write | `ALTER TABLE`/`DROP TABLE` on fixture table | Denied |
| Runtime read/write | `SELECT` on ungranted sensitive table | Denied |
| Reader | `SELECT` on granted table | Succeeds |
| Reader | `INSERT`/`DELETE` on read-only granted table | Denied |
| Test runner | Read/write and clean up fixtures in `commerce_it` | Succeeds within granted scope |
| Test runner | Access production keyspace | Denied / does not exist in test environment |
| Migrator | `CREATE`/`ALTER` on authorized test schema | Succeeds |
| Migrator | `DROP` if not granted | Denied |

Every test must verify the **cause** of failure. A statement can fail due to syntax errors, missing columns, broken connections, or a wrong datacenter; those errors do not prove authorization. When the driver returns an authorization error (such as `UnauthorizedException`), inspect the cause chain appropriate for your Spring Data and Cassandra Java Driver versions.

### 8.3. Example Testing Directly with `CqlSession`

The following example illustrates part of a test using Java Driver 4, JUnit 5, and AssertJ. The session connects to a **dedicated test cluster** where role `runtime_it` only has `SELECT`/`MODIFY` on `commerce_it.orders_by_customer`:

```java
@Test
void runtimeRoleCannotCreateTable() {
    try (CqlSession session = CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress(testHost, testPort))
            .withLocalDatacenter(testDatacenter)
            .withAuthCredentials(
                testRuntimeUsername, testRuntimePassword)
            .build()) {

        assertThatThrownBy(() -> session.execute("""
            CREATE TABLE commerce_it.forbidden_by_runtime (
                id text PRIMARY KEY
            )
            """))
            .isInstanceOf(UnauthorizedException.class);
    }
}
```

Main imports are `com.datastax.oss.driver.api.core.CqlSession`, `com.datastax.oss.driver.api.core.servererrors.UnauthorizedException`, `java.net.InetSocketAddress`, and `org.assertj.core.api.Assertions.assertThatThrownBy`. Variables `testHost`, `testPort`, `testDatacenter`, and test credentials come from test fixtures/config, not hardcoded source literals.

If the test goes through a Spring Data Repository or `CassandraTemplate`, the framework may translate/wrap the exception. In that case, assertions must walk `getCause()` to verify the driver's authorization error rather than checking only the outermost class.

**Never run this example against a production keyspace.** Negative DDL tests must use only test resources or integration environments. Every statement intentionally probing permission limits needs a clear scope.

### 8.4. Also Test Allowed Permissions

Checking only that "`CREATE` is denied" is not enough: an overly restricted role will also fail real requests. Always test the happy path:

```java
@Test
void runtimeRoleCanReadItsAllowedTable() {
    try (CqlSession session = connectAsTestRuntimeRole()) {
        PreparedStatement query = session.prepare("""
            SELECT customer_id, created_at, order_id
            FROM commerce_it.orders_by_customer
            WHERE customer_id = ?
            """);

        ResultSet result = session.execute(query.bind("KH-01"));
        assertThat(result.all()).hasSize(2);
    }
}
```

In a real test, the `connectAsTestRuntimeRole()` helper must build a session with the exact credentials under test; fixtures must seed two rows in partition `KH-01` beforehand. Similarly, write tests should `INSERT` with bound parameters and read back to verify the data, rather than concluding success merely because no exception was thrown.

Having a partition key in the query is part of test design: if you write `SELECT * FROM table` and Cassandra rejects it due to query structure or filtering cost, that is a **CQL pattern error**, not necessarily a permission error.

### 8.5. Test Isolation and Limiting Side Effects

When running multiple tests in parallel:

- Create dedicated fixture keyspaces/tables per suite or limit concurrency.
- Never use `TRUNCATE` on any table outside a test environment. Remember that `MODIFY` may include `TRUNCATE`.
- Seed deterministic data across at least two partitions when testing key-based queries.
- Run a bootstrap script to provision permissions before the suite; do not let tests connect arbitrarily as superuser.
- Clean up resources via a dedicated-scope job after the suite; never reuse production accounts.

This both protects data and keeps test results deterministic. In CI/CD, block test jobs from reaching production clusters at the network/secret-provisioning layer, not just by trusting test code.

## 9. Table Permissions Do Not Replace Cross-Tenant Data-Leak Testing

Suppose an API exposes the endpoint:

```text
GET /customers/KH-02/orders
```

The runtime account is allowed to `SELECT` from `orders_by_customer`. If a user only owns `KH-01`, yet the API takes `KH-02` straight from the URL and passes it to the repository, Cassandra can still return KH-02's data because native permissions operate at the **table** level, not per customer ID.

A safer service pattern:

```java
public List<OrderByCustomer> ordersForCurrentCustomer(
        AuthenticatedPrincipal principal,
        String requestedCustomerId) {

    if (!principal.canAccessCustomer(requestedCustomerId)) {
        throw new AccessDeniedException("Customer access denied");
    }

    return repository.findByKeyCustomerId(requestedCustomerId);
}
```

This example uses an illustrative `AuthenticatedPrincipal` domain interface; replace it with your real principal/authorization service and derive tenant permissions from a verified source. You can omit `requestedCustomerId` from the input entirely if the API only serves the current customer.

Test both directions: (1) user KH-01 succeeds reading KH-01, and (2) user KH-01 cannot read KH-02. Do not test only the Cassandra role, because both requests traverse the same valid runtime account.

At the same time, `customer_id` must be bound in CQL; avoid direct string concatenation:

```java
@Query("""
    SELECT * FROM orders_by_customer
    WHERE customer_id = ?0
    """)
List<OrderByCustomer> findByCustomerId(String customerId);
```

Parameter binding protects query structure; whether reading that customer ID is permitted remains the responsibility of application authorization.

## 10. Common Incidents and How to Diagnose Them

| Symptom | Causes to Check | Correct Action |
| --- | --- | --- |
| Connection fails after enabling auth | Wrong username/password, role has `LOGIN = false`, wrong TLS or local DC | Verify driver config and login session with the matching role |
| Connects successfully but `SELECT` is denied | Missing `SELECT` on table/keyspace, role grant not inherited as expected | Check `LIST ALL PERMISSIONS OF ...` and role hierarchy |
| App fails to start after schema change | Runtime tried to run DDL or schema migration has not finished | Keep `schema-action: NONE`, run dedicated migration job, and verify schema |
| Migrator created table but cannot backfill | Has `CREATE` but lacks source `SELECT` or target `MODIFY` | Grant exact data permissions needed for the backfill step |
| Test "cannot CREATE" unexpectedly passes | Test container lacks `CassandraAuthorizer`; role received broad grants | Inspect RBAC backend and effective permissions |
| Runtime write fails on new schema | Table/column not deployed, schema agreement unstable, or keyspace mismatch | Halt rollout, compare actual CQL schema and migration history |
| Only one service fails after rotation | Instance still uses old secret, pool did not reconnect, or old role revoked too soon | Check release, credentials, reconnect behavior, and auth cache |
| Query times out despite having `SELECT` | Large partition, poorly designed query, insufficient replicas for consistency, paging/load | Investigate CQL/cluster/latency; never grant extra permissions to "fix" timeouts |
| User reads wrong tenant | API missing tenant authorization step | Fix service-layer permission check and add cross-tenant tests |

### Runbook When a Release Fails Due to Permissions

1. **Isolate the identity:** confirm which role and keyspace the failing instance uses via safe config/metadata; never print passwords.
2. **Find the root cause:** distinguish auth failure, permission denial, invalid CQL/schema, and timeout; inspect the driver/Spring Data root cause.
3. **Check effective permissions:** via an admin channel, inspect permissions and inherited roles of the actual identity, not just a single `GRANT` in a script.
4. **Cross-check migrations:** has the new schema been applied to the right cluster? Are new `CREATE/ALTER/SELECT/MODIFY` permissions required?
5. **Fix in the right place:** if runtime genuinely needs a valid data permission, add the narrow grant and review it; if runtime is attempting DDL, move DDL to the migrator instead of granting `ALTER` to runtime.
6. **Verify:** run smoke tests as the actual runtime role, executing a representative read/write query and confirming a DDL operation is denied in a test environment.
7. **Close the incident:** monitor error rates, latency, auth failures, and audit trails; revoke temporary permissions if any were used.

**Never resolve an incident by granting superuser to a service.** Authorization errors signal that security boundaries are active; identify which permission change is genuinely valid by design.

## 11. Case Study Exercise

A team is deploying two changes:

- A new endpoint reads order lists from `commerce.orders_by_customer`; the table already exists.
- The release needs to create `commerce.orders_by_status_day` to support queries by status/day, backfill data from the old table, and then update the write path.

An initial proposal suggests granting:

```sql
GRANT ALL PERMISSIONS ON KEYSPACE commerce TO orders_runtime;
```

Because "that way there won't be permission errors."

**Analysis:** this grant is inappropriate because runtime receives schema permissions and broader access than the required tables. A better split:

1. Runtime keeps only `SELECT`/`MODIFY` on the tables it actually uses; grant access to the new table after its schema exists and before releasing code that reads/writes it.
2. The migration job holds `CREATE` on `commerce` plus the specific data permissions to read the old table and write the target table; grant `ALTER` only when the script needs it.
3. Backfill partition by partition with rate limiting and checkpoints; verify counts and consistency before switching reads.
4. Integration tests must run under the respective roles, verifying partition-key queries and paging on the new table.
5. `DROP` permission on the old table is considered only in a cleanup release after confirming no code uses it; never grant it permanently to runtime.

Once complete, the team has both clear permission boundaries and a migration path aligned with Cassandra's query-driven table design.

## 12. Security and Release Checklist

- [ ] Cluster truly enables authentication and authorization; verified using a low-privilege login role.
- [ ] Runtime, testing, and schema migration use separate identities/credentials.
- [ ] Runtime does not have `SUPERUSER`, `CREATE`, `ALTER`, `DROP`, or `AUTHORIZE`.
- [ ] `SELECT`/`MODIFY` permissions are scoped to only the tables actually required.
- [ ] Noted that `MODIFY` covers operations such as `TRUNCATE`; extra non-RBAC safeguards exist.
- [ ] Test runner accesses only test keyspaces/clusters; tests run with real authentication/authorization.
- [ ] Migrator holds targeted DDL permissions, backfill data permissions only when required, and runs only inside a controlled pipeline.
- [ ] Spring Boot sets `schema-action: NONE`, runtime secrets come from a secret manager, and TLS verifies the server.
- [ ] Versioned migration workflow includes schema verification, compatibility, backfill, and step-by-step rollback/roll-forward.
- [ ] Tests verify allowed **and** denied operations with the right exception types.
- [ ] API checks tenant/customer permissions in addition to Cassandra permissions; CQL parameters are bound.
- [ ] Auditing/monitoring covers role, permission, and schema changes, auth failures, and performance.
- [ ] Credential rotation is verified with a new session, not merely by updating the secret store.
- [ ] Temporary permissions are revoked after migration; effective permissions are reviewed periodically.

## 13. Official Documentation for Version Reference

- [Apache Cassandra — Database Roles and CQL Permissions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/security.html): syntax for `CREATE ROLE`, `GRANT`, `REVOKE`, resource scopes, and inherited roles.
- [Apache Cassandra — Security Operations](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/security.html): authenticator/authorizer configuration and operational notes when enabling RBAC on a cluster.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.cassandra.username`, `password`, `schema-action`, SSL, and connection properties.

**Remember:** with **Spring Data Cassandra**, "the application can connect" only proves a login session exists; "can read/write a table" is a Cassandra permission; "can read a specific customer's orders" is a business permission. Separating runtime, testing, and schema migration accounts limits the blast radius of each workload. Combining properly scoped RBAC, secrets/TLS, integration tests against real authorization, and migration pipelines aligned with query-driven table design makes your service both safer and easier to operate as schemas evolve.
