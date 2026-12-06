# Environment Isolation and Tenant Isolation

## Learning Objectives

After this lesson, learners can:

1. Distinguish **environment isolation** from **tenant isolation** within a data storage platform.
2. Establish boundaries across development/test/staging/production for infrastructure accounts, service identities, data stores, secrets, encryption keys, backups, and access privileges.
3. Compare three multi-tenancy models: **separate databases**, **separate schemas**, and **shared tables with `tenant_id`**, as well as hybrid models.
4. Design tenant-aware primary/foreign keys, query predicates, authorization, and Row-Level Security (RLS) to reduce the risk of cross-tenant reads/writes.
5. Pass an authenticated tenant context through Java services to JDBC transactions without leaking state across connection pools.
6. Identify leak paths outside the database: caches, queues, object storage, search indexes, logs, traces, exports, backups, and admin tools.
7. Plan negative tests, migrations, recovery drills, monitoring, and reconciliation to prove boundaries hold as the system evolves.

This lesson belongs to the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to teach durable persistence in Java—from data models, schemas, queries, and indexes to transactions, isolation, and concurrency control—while managing connection failures, schema evolution, security, backups, and performance. Proper isolation must protect **read paths, write paths, operations, and recovery**, not merely add a `tenant_id` column.

## 1. Two Orthogonal Axes of Isolation

Suppose a company provides an order-management SaaS platform. The system has:

- **Environments:** `development`, `test`, `staging`, `production`.
- **Tenants:** Tenant A is one enterprise; Tenant B is another enterprise.

Two independent axes form a matrix:

~~~text
                         ENVIRONMENTS
             DEVELOPMENT    STAGING       PRODUCTION
           +-------------+-------------+-------------+
Tenant A   | fake data   | test data   | real data   |
           +-------------+-------------+-------------+
Tenant B   | fake data   | test data   | real data   |
           +-------------+-------------+-------------+
Tenant C   | fake data   | test data   | real data   |
           +-------------+-------------+-------------+
~~~

Every cell must satisfy two invariants:

1. **Cross-environment:** processes, credentials, or pipelines in dev/staging must never arbitrarily read, write, delete, or restore production data.
2. **Cross-tenant:** users, tokens, and jobs belonging to Tenant A must never read or modify Tenant B's data without explicit, controlled authorization.

Environment isolation does not replace tenant isolation. A production database may be isolated from staging yet still leak data between two tenants due to a missing `WHERE tenant_id = ?` predicate. Conversely, a flawless RLS policy in production does not prevent an employee from copying a full production database containing real data onto an unprotected developer laptop.

### 1.1. The Concept of a "Tenant"

A **tenant** is a product-level boundary of data ownership and access control. A tenant can be an organization, an enterprise account, or a workspace. A tenant is **not automatically synonymous** with a user, a database, a schema, or an HTTP request.

For example, a single user may hold permissions in both Tenant A and Tenant B. Even then, the user must select or be assigned a tenant context for a specific operation. The system must never infer from "is logged in" that the user can view every tenant.

Beyond tenants, there are other scopes: owner, department, project, data region, and administrative role. The system may need to verify **both tenant membership and per-resource permissions**.

## 2. Define the Threat Model and Assurance Level Before Choosing Techniques

Not every system needs a separate physical database per customer, but every system must explicitly define its risks.

| Question | Examples to answer |
| --- | --- |
| Who can be compromised? | Regular users, service accounts, operators, application containers |
| What software bugs can occur? | Forgotten tenant filter, SQL injection, misrouted token, cache key missing tenant |
| What must be prevented at all costs? | Exposing another customer's data, staging modifying production, unauthorized writes |
| What trade-offs are acceptable? | Performance, cost of extra databases, migration latency, multi-region requirements |
| Who is allowed cross-tenant access? | Support accounts under a special workflow, scoped and audited |
| Are there regional/regulatory requirements? | Data residency locations, retention and deletion policies |
| What if one control layer fails? | What defense remains at DB policy, application, network, or IAM layers? |

Isolation strength must be evaluated by **attack path and blast radius**. For example, shared-table + RLS protects well against an application `SELECT` missing a tenant filter, yet does not turn DB privileges of a fully compromised application into an absolute wall between tenants.

Design principle: **defense in depth** — authenticate the user, verify application permissions, pass a trusted tenant context, enforce DB-level restrictions, and protect auxiliary resources and operations.

## 3. Environment Isolation: More Than Just Different Database Names

A setup might place `app_dev`, `app_staging`, and `app_prod` databases on the same PostgreSQL instance. Despite different names, they can still share administrative privileges, CPU, I/O, storage, misconfigurations, backups, or cloud accounts.

For production, separation should generally be stronger according to risk:

| Component | Isolation goal | Common mistake |
| --- | --- | --- |
| Cloud account/project | Production in an account/project with separate IAM and policies | One automation token with admin rights across all environments |
| Network/VPC/subnet | Only authorized services can connect to the target database | Developer laptops accessing production directly via public endpoint |
| Database/cluster | Resources/backups/maintenance separated by risk level | Staging and prod sharing a writable cluster with overly broad roles |
| Service identity | Each environment has its own identity and least privileges | Sharing the same DB user/password across staging and production |
| Secrets and encryption keys | Secret scopes, rotation, and KMS keys separated properly | Copying production `.env` into a test container |
| Object storage | Separate buckets/containers and controlled prefixes | Staging job accidentally writing to production invoice bucket |
| Queue/event bus | Separate topics/subscriptions and publish/consume permissions | Test consumer receiving real payment events |
| Cache/search | Separate Redis namespaces/instances and search indexes | Staging invalidation deleting production cache |
| Logging/tracing | Separate datasets, read permissions, and retention | Sending production PII into test logs |
| Backup/restore | Separate policies, keys, restore targets, and permissions | Restoring full production backup into a weakly protected environment |
| CI/CD | Environment-specific approval workflows and deployment identities | Feature-branch pipeline having rights to run prod migrations |

"Isolate absolutely everything" is not always cost-effective. However, **isolating identities, privileges, and production access paths** is usually foundational; any shared component must be deliberately evaluated with safeguards against cascading failures.

### 3.1. Environment Data Flows

~~~text
                    SOURCE CODE / MIGRATIONS
                              |
             +----------------+----------------+
             |                |                |
             v                v                v
         DEV deploy       STAGING deploy     PROD deploy
             |                |                |
          IAM dev          IAM staging        IAM prod
             |                |                |
          DB dev           DB staging         DB prod
          Test data        Sanitized data     Customer data
             |                |                |
          Backup dev       Backup staging     Backup prod
~~~

**Source code and migrations** can be shared, but endpoints, principals, data, and execution permissions must be supplied per environment by the deployment system. Never let code guess production by matching similar hostnames or falling back to production when dev configuration is missing.

### 3.2. Fail Closed on Misconfiguration

A test service must never automatically connect to production if `DB_URL` is missing. Startup should be rejected when critical environment settings are invalid.

Illustrative Java startup guard:

~~~java
public final class EnvironmentGuard {
    public static void validate(String environment, String jdbcUrl) {
        if (environment == null || environment.isBlank()) {
            throw new IllegalStateException("Environment not configured");
        }
        if (jdbcUrl == null || jdbcUrl.isBlank()) {
            throw new IllegalStateException("Database endpoint missing");
        }
        if (!environment.equals("production")
                && jdbcUrl.contains("prod-db.internal")) {
            throw new IllegalStateException(
                    "Non-production service targets production database");
        }
    }
}
~~~

This is only an **illustrative guard to catch an obvious misconfiguration**; substring checks on a URL are not reliable security controls (DNS aliases, proxies, and endpoints can change). Real boundaries require independently enforced IAM, network policies, separate credentials, secret distribution workflows, and database authorization.

### 3.3. Using Production Data for Testing

Never copy real customer data to dev/staging merely for realistic test data. Prefer:

1. Generating synthetic data whose distributions, sizes, and relationships reflect the workload.
2. If production-derived data is unavoidable, requiring an approval workflow, limited purpose, and narrow scope.
3. Masking/pseudonymizing or anonymizing as required, assessing re-identification risk.
4. Stripping secrets, access tokens, real emails/addresses/phone numbers, and sensitive attachments before data leaves the trusted zone.
5. Protecting intermediate copies created during processing, including temporary dump files, object stores, logs, and secondary backups.
6. Using mock accounts and endpoints for email/SMS/payments; preventing tests from triggering real side effects.

**Pseudonymization is not synonymous with anonymization.** Data can still be linked back to individuals when identifying keys or combinations of quasi-identifying fields remain. Replacing an email with a fake string does not automatically guarantee a dataset contains no sensitive information.

## 4. Three Common Tenant Isolation Models

### 4.1. Separate Database per Tenant

~~~text
Application / Tenant Router
         |
   +-----+-----+-----+
   |           |     |
 DB Tenant A  DB B  DB C
~~~

Advantages:

- Clear logical and access-privilege boundaries at the database level.
- Backups/restores, retention, encryption, and scaling can be tailored per tenant.
- Individual tenants can have specific region or configuration requirements when supported by the architecture.

Trade-offs:

- Number of databases, connection pools, and migrations can grow with tenant count.
- Schema version management, health checks, and routing become more complex.
- Even separate databases can share an instance, storage, or admin privileges—this does not automatically yield physical isolation.
- Cross-tenant transactions/features require special workflows.

### 4.2. Separate Schema Within One Database

~~~text
Database instance
    |
    +-- schema tenant_a: orders, order_items
    +-- schema tenant_b: orders, order_items
    +-- schema tenant_c: orders, order_items
~~~

Advantages: separates SQL object namespaces, makes schema boundaries distinct, and enables per-schema privilege management.

Risks:

- Schema permissions, `search_path`, and tenant routing must all be exact.
- Shared connection pools can easily retain an earlier tenant's session state if resets are missed.
- Upgrading hundreds of schemas requires migration orchestration.
- All schemas still share CPU, I/O, backups, and database roles.

**Never rely solely on switching `search_path` on pooled connections as a security mechanism.** You must enforce database permissions and reset tenant scope per transaction/request.

### 4.3. Shared Tables with `tenant_id` on Every Row

~~~text
orders
+-----------+----------+------------+
| tenant_id | order_id | amount     |
+-----------+----------+------------+
| A         | 101      | 200000     |
| B         | 101      | 350000     |
| A         | 102      | 180000     |
+-----------+----------+------------+
~~~

In this model, `tenant_id` is part of the keys and query predicates. Advantages include fewer DB objects, uniform schema rollouts, and connections pooled efficiently across workloads. However, the risk is clear: a single SQL query missing the tenant filter can read or modify another customer's data.

When choosing shared tables, combine:

- Tenant checks at the API/service layer.
- Composite keys and foreign keys including `tenant_id`.
- RLS at the DB when suitably supported by the engine.
- Indexes designed for tenant-scoped queries.
- Cache keys, messages, and object keys containing tenant scope.
- Negative tests deliberately attempting cross-tenant access.

### 4.4. Comparison Table

| Criterion | Database-per-tenant | Schema-per-tenant | Shared tables |
| --- | --- | --- | --- |
| DB object boundary | Stronger at namespace level | Namespace separation within one DB | Shared tables, separated by row |
| Operational overhead | Grows with tenant count | Grows with schema/migration count | Typically fewer objects |
| Per-tenant backup/restore | Generally more straightforward | May require schema-filtered workflows | Requires careful row-level export/restore |
| Tenant routing | Select datasource/database | Select schema/context | Pass `tenant_id` and policies |
| Risk of missed tenant filter | Usually lower if credentials see one DB | Depends on privileges/schemas | High without RLS/defense layers |
| Noisy neighbor | Depends on infrastructure isolation | Still shares many resources | Shares many resources |
| Large-scale migrations | Many DBs | Many schemas | Fewer tables, though tables can be huge |
| Tenant portability | Move DB/route | Move schema/route | Copy and migrate row subsets |

Hybrid models are common: most tenants use shared tables, while tenants with regulatory or high-load requirements move to dedicated databases. The router must track metadata and versions to switch authority accurately, avoiding concurrent split-brain writes without a consistent protocol.

## 5. PostgreSQL Schema Design with Clear Tenant Boundaries

A shared-table example using composite keys so every reference from an order line item to an order carries the tenant:

~~~sql
CREATE TABLE tenants (
    tenant_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE orders (
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    request_key TEXT NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, order_id),
    UNIQUE (tenant_id, request_key)
);

CREATE TABLE order_items (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, order_id, line_no),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);
~~~

**Why composite keys matter:** an `order_items` row for Tenant B cannot point to an order owned by Tenant A merely by supplying the same `order_id` without matching the tenant, because the foreign key requires **both `tenant_id` and `order_id` to match a parent row**.

In this example, `order_id` is generated via identity, yet the logical primary key remains `(tenant_id, order_id)`. Global uniqueness of `order_id` alone must never be used as proof of authorization.

### 5.1. `UNIQUE` Must Reflect the Business Scope

If each tenant can use the same request key `checkout-001`, the right constraint is:

~~~sql
UNIQUE (tenant_id, request_key)
~~~

Rather than `UNIQUE (request_key)`, which causes false conflicts across tenants. However, if an identifier truly must be globally unique across the system, a global unique constraint may be needed; do not mechanically prepend `tenant_id` to every constraint.

All `INSERT ... ON CONFLICT` statements and idempotency keys must include tenant scope. A request with a duplicate key from a different tenant **must never return the other tenant's result**.

### 5.2. Queries and Indexes Align with Tenant Scope

~~~sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_tenant_recent
ON orders (tenant_id, created_at DESC, order_id DESC);
~~~

When most queries are tenant-scoped, placing `tenant_id` appropriately in a composite index helps the DB narrow scan ranges. Still, verify **EXPLAIN, actual rows, buffer hits/reads**, and write/index maintenance costs on realistic data.

**Indexes are not authorization mechanisms.** A query missing a tenant predicate can still execute quickly and leak data if the database role is unrestricted.

### 5.3. Do Not Check Tenant Only at the Start of a Query Chain

Dangerous JOIN example if keys are incomplete:

~~~sql
-- Broken for multi-tenancy if order_id can collide:
SELECT *
FROM orders o
JOIN order_items i ON i.order_id = o.order_id;
~~~

A proper JOIN carries the full tenant scope:

~~~sql
SELECT o.order_id, i.line_no, i.quantity
FROM orders o
JOIN order_items i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id
WHERE o.tenant_id = ?;
~~~

When joining parent rows to child rows, omitting tenant in the JOIN can match wrong rows and leak another tenant's information into the response. Composite foreign keys and code reviews/query tests reduce this risk.

## 6. Row-Level Security: Adding a Control Layer in PostgreSQL

PostgreSQL supports **Row-Level Security (RLS)** to enforce policies on which rows may be read, updated, deleted, and inserted. With shared tables, RLS provides an important safeguard if a query accidentally omits a tenant filter.

Assume runtime role `app_runtime` was created by an administrator with least privileges; this role **is not a superuser, does not have `BYPASSRLS`, and does not own the tables**.

Example:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
FOR ALL TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
);

ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items FORCE ROW LEVEL SECURITY;

CREATE POLICY order_items_tenant_policy
ON order_items
FOR ALL TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
);
~~~

Meaning:

- `USING` restricts rows visible/modifiable per operation.
- `WITH CHECK` validates the new row after `INSERT` or `UPDATE` against the active tenant.
- `current_setting('app.tenant_id', true)` reads a custom setting; when unset, it can return NULL so the comparison allows no rows.
- `NULLIF(..., '')` handles empty settings; values that cannot cast to BIGINT raise an error rather than falling back to another tenant.
- `FORCE ROW LEVEL SECURITY` subjects normal table owners to policies as well, though **superusers and roles with `BYPASSRLS` can still bypass RLS** per PostgreSQL rules.

RLS applies only to enabled tables and matching roles. The `tenants` table, audit tables, aggregates, views, functions, and other data sources must have their own access controls; **enabling RLS on `orders` does not automatically protect every table in the database**.

### 6.1. RLS Does Not Replace Tenant Authentication

Tenant context must come from an **authenticated principal authorized for that tenant**, never trusting a `tenant_id` sent by an HTTP client as proof of access. A client can send `tenant_id=999` in a URL or JSON body; the service must verify membership and role before accessing data.

More importantly, if the application DB role can run arbitrary SQL and change `app.tenant_id`, an attacker with full control over a connection under that role can set another tenant. Thus **RLS backed by a session variable set by the application role itself is defense in depth**, not a hard security boundary against a runtime compromised with arbitrary SQL execution. For stronger isolation requirements, consider per-tenant credentials/DBs, role-specific policies, trusted gateways, or other infrastructure models.

### 6.2. Exceptions and Shortcuts to Control

- Superusers and `BYPASSRLS` must never be used for normal application traffic.
- Table owners can bypass RLS without `FORCE`; understand ownership and deploy/migration roles.
- Functions running as owner (`SECURITY DEFINER`), views, or extensions can create special access paths depending on configuration; verify privileges and `search_path`.
- Constraints like UNIQUE/FK are enforced for integrity; do not assume RLS prevents all side-channel inference via constraint errors or timing.
- Maintenance, backup, ETL, and migration jobs often have higher privileges and need separate auditing and environment/tenant checks.

RLS must be **tested using the exact role used by the production application**, not only a DBA account.

## 7. Java/JDBC: Tenant Context Scoped to a Specific Transaction

With connection pools, requests from different tenants can borrow **the same physical connection** at different times. If `SET app.tenant_id = '42'` is executed at session scope and the connection is returned, the next request risks inheriting stale state if the pool does not reset custom settings.

A better design for PostgreSQL sets the parameter at **transaction scope** using `set_config(..., true)` (matching the idea of `SET LOCAL`), letting commit/rollback end that scope.

Java 17 example:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class TenantOrdersRepository {
    public record TenantContext(long tenantId) {}

    public record OrderSummary(
            long orderId, String status, BigDecimal totalAmount) {}

    private final DataSource dataSource;

    public TenantOrdersRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> recent(
            TenantContext authorizedTenant, int requestedLimit)
            throws SQLException {

        if (authorizedTenant == null || authorizedTenant.tenantId() <= 0) {
            throw new IllegalArgumentException(
                    "Trusted tenant context is required");
        }
        int limit = Math.max(1, Math.min(requestedLimit, 100));
        List<OrderSummary> results = new ArrayList<>();

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Bind tenant scope strictly to the current transaction.
                try (PreparedStatement scope = connection.prepareStatement(
                        "SELECT set_config('app.tenant_id', ?, true)")) {
                    scope.setString(
                            1, Long.toString(authorizedTenant.tenantId()));
                    try (ResultSet ignored = scope.executeQuery()) {
                        if (!ignored.next()) {
                            throw new SQLException("Tenant scope not set");
                        }
                    }
                }

                String sql = """
                    SELECT order_id, status, total_amount
                    FROM orders
                    WHERE tenant_id = ?
                    ORDER BY created_at DESC, order_id DESC
                    LIMIT ?
                    """;

                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setLong(1, authorizedTenant.tenantId());
                    statement.setInt(2, limit);

                    try (ResultSet rows = statement.executeQuery()) {
                        while (rows.next()) {
                            results.add(new OrderSummary(
                                    rows.getLong("order_id"),
                                    rows.getString("status"),
                                    rows.getBigDecimal("total_amount")));
                        }
                    }
                }

                connection.commit();
                return results;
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
~~~

**Mandatory assumption:** `TenantContext` must be constructed by the authentication/authorization layer and passed through the service; the repository does not verify membership itself. A record constructor alone does not make a value trustworthy, so never let an HTTP controller construct the record directly from a header without verification.

In this example:

1. Borrow a `Connection` from `DataSource`.
2. `setAutoCommit(false)` starts the transaction boundary required for local settings.
3. `set_config(..., true)` sets the tenant ID within the same transaction and connection.
4. The query also includes `WHERE tenant_id = ?` for clarity and index usage even when RLS checks it.
5. Read all of `ResultSet`, then commit to end the tenant scope.
6. On failure, roll back and close resources via `try-with-resources`.

The example deliberately **avoids any `static` variable holding the current tenant** and avoids storing tenant state on singleton repositories. When a framework provides a transaction manager, set tenant scope at the start of the **real framework-managed transaction**, avoiding accidentally opening a separate JDBC transaction outside it.

### 7.1. Why Transaction-Scoped Settings Beat Session-Scoped Settings

~~~text
Tenant A request:
  Connection #7
    BEGIN
    SET LOCAL app.tenant_id = 42
    SELECT/UPDATE ...
    COMMIT

Connection #7 returns to the pool.

Tenant B request:
  Connection #7
    BEGIN
    SET LOCAL app.tenant_id = 77
    SELECT/UPDATE ...
    COMMIT
~~~

After commit/rollback, local settings expire with the transaction. This reduces the chance of Tenant A's state remaining on a session serving B.

Even so, verify actual behavior of your connection pool, transaction manager, thread hopping, and any queries running outside transactions. Under a proper fail-closed policy, a query executed **before tenant scope is set** must see zero tenant data; this is a vital negative test.

## 8. Transactions, Concurrency, and Idempotency per Tenant

Tenant isolation is not just blocking `SELECT`. Every write path must preserve invariants at the source of truth.

### 8.1. Placing Orders and Avoiding Duplicate Requests

~~~sql
INSERT INTO orders (
    tenant_id, request_key, status, total_amount
)
VALUES (?, ?, 'PENDING', ?)
ON CONFLICT (tenant_id, request_key) DO NOTHING
RETURNING order_id;
~~~

Idempotency keys must include **tenant scope**. If the same `request_key` is retried after a timeout/uncertain `COMMIT`, the system must look up and match the existing order by `tenant_id + request_key`, neither creating a duplicate order nor returning another tenant's order.

A `UNIQUE` constraint is foundational, while business logic must also verify the original payload, status, and external side effects. An `SQLException` after `COMMIT` does not prove the transaction failed; reconciliation workflows must use a fresh connection with the proper tenant scope.

### 8.2. Do Not Rely on Cache to Preserve Invariants

Per-tenant inventory example:

~~~sql
UPDATE inventory
SET available = available - ?
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?;
~~~

This is a conditional update pattern; create the `inventory` table, `available >= 0` constraint, and suitable indexes before using it. Check affected rows to confirm validity. If creating an order simultaneously, place the stock update and order insert **in the same transaction**.

If the system puts a tenant ID in a cache key yet omits the tenant ID in the SQL `UPDATE`, caching cannot save correctness. **Database constraints, transactions, and RLS must be independent of cache paths.**

### 8.3. Contention on Shared Resources

Two tenants may share physical DB resources and affect each other's performance (noisy neighbor), yet must never share out-of-scope business objects. Transactions sharing a table can still contend on rows/pages/indexes; measure lock waits, pool usage, and tenant index selectivity.

If a product has **genuinely cross-tenant shared resources**, such as a shared supplier warehouse, model ownership and permission rules explicitly. Never remove tenant filters just to accommodate one shared use case.

## 9. Beyond PostgreSQL: Every Data Copy Needs Boundaries

Data can flow through many systems:

~~~text
Java service
    |
    +-- PostgreSQL (source of truth)
    +-- Redis / near cache
    +-- Search index
    +-- Queue / outbox / event bus
    +-- Object storage / attachments
    +-- Analytics / warehouse
    +-- Logs / traces / exports
    +-- Backup / replicas
~~~

Each layer must encode **environment** and **tenant** clearly enough to prevent misusing data.

| Layer | Risk | Control |
| --- | --- | --- |
| Redis/cache | Key has only `order_id`, tenant A reads B's cache | Keys include env/tenant/object; namespace/IAM limits, TTL, invalidation |
| Search | Query omits tenant filter; search index mixes customers | Index/tenant authorization, trusted server-side filters, cross-tenant tests |
| Message/event | Consumer receives events from another env/tenant | Separate namespaces/topics/credentials, trusted metadata, authorization |
| Outbox | Worker runs global query and publishes wrong tenant | Outbox carries tenant ID, handler validates scope, per-tenant idempotency |
| Object storage | Two tenants collide on filenames or mis-scoped presigned URLs | Proper buckets/prefixes and IAM, object ownership, scoped/short-lived URLs |
| Export/report | CSV includes multiple tenants sent to one customer | Tenant/auth-bound export jobs, verification before release |
| Logs/traces | Recording raw SQL/payloads/PII or tenant tokens | Redaction, env-scoped access, retention, avoid sensitive data |
| Backup/restore | Restoring prod data into staging or overwriting another tenant | Target restore policies, data scrubbing, encryption, identity verification |
| Metrics | Labels hold secret IDs or explode cardinality | Safe aggregation, dashboard permissions, cardinality caps |

A key prefix like `prod:tenant42:order101` avoids collisions, yet **does not create authorization** if every app holds credentials able to read all of Redis. Separate Redis instances/ACLs when risk demands, and verify tenant server-side before reading/writing.

### 9.1. Events Must Carry Provenance and Version

Example message:

~~~json
{
  "environment": "production",
  "tenantId": 42,
  "eventId": "order-created-9c1e",
  "eventType": "OrderCreated",
  "orderId": 101,
  "schemaVersion": 2
}
~~~

Fields above are illustrative. Consumers **must never blindly trust** tenant/environment fields in payloads from untrusted sources; authenticate source, topic permissions, schema, and verify tenant context.

On at-least-once retries, deduplication must consider `tenantId` and `eventId` per contract. Never write an event received from staging into production merely because its payload declares `environment: production`.

### 9.2. Cache Invalidation and Multi-Tenancy

Suppose Tenant A updates order `101`. If invalidation issues `DEL order:101` while the cache shares IDs across tenants, it can evict or refresh the wrong tenant. Keys and events must share the exact same scope definition, e.g.:

~~~text
production:tenant:42:order:101
staging:tenant:42:order:101
production:tenant:77:order:101
~~~

You still need protection against cache-aside races, TTLs, versioning, or generation guards when high freshness is required; **a properly scoped key alone does not guarantee cache freshness**.

## 10. Backup, Restore, and Deletion per Tenant/Environment

Durability matters only if you can restore **the right dataset to the right place**.

### 10.1. Backups by Tenancy Model

| Model | Typically convenient backup | Challenge when restoring one tenant |
| --- | --- | --- |
| Database-per-tenant | Back up/restore per database | Managing copy count and tenant access |
| Schema-per-tenant | Can export single schema depending on tool | Cross-schema dependencies, grants, extensions, consistency |
| Shared-table | Whole-database backup | Restoring one tenant requires extracting matching rows/relations, reconciling FKs and auxiliary data |

With shared tables, running `DELETE WHERE tenant_id = ?` does not erase all tenant data: copies remain in search, caches, object storage, queues, warehouses, logs, and backups kept per retention.

### 10.2. Restore Drills Without Exposing Production

When rehearsing a production restore:

1. Choose a restore target protected equivalently to the source data.
2. Create principals and network policies strictly for authorized personnel/automation.
3. Disable or sandbox outbound email, payment, and event integrations.
4. Prevent the restore endpoint from being mistaken for the live serving primary.
5. Verify consistency, schema versions, WAL/backup chains, and data integrity.
6. If the destination is a lower-trust environment, **de-identify appropriately before granting broad access**.
7. Destroy temporary datasets and secrets after the drill via an audited workflow.

Recovery objectives must specify **RPO** (acceptable data loss) and **RTO** (acceptable recovery time). Per-tenant backups do not imply RPO = 0; replication does not replace historical backups for accidental deletions or logic bugs.

## 11. Migrations and Multi-Tenant Scaling

In multi-tenant environments, schema changes may run across many databases/schemas or on one very large shared table.

Principles:

- Use **expand–contract** so old and new application versions can run concurrently during rollout.
- With database-per-tenant, track migration versions per tenant individually; never assume all finish simultaneously.
- With shared tables, watch indexes, locks, WAL, replication lag, and large-tenant skew, avoiding uncontrolled full table scans.
- When adding a new tenant column, plan backfill and constraint tightening; never treat `NULL` as a "shared" tenant by default.
- When adding RLS, test every query, job, and role touching the table; privileged migration roles need separate controls.
- When migrating a tenant from a shared DB to a dedicated DB, establish authority, copy data consistently, catch up changes, and switch routing with fencing/single-writer rules.
- Never run production migrations using staging credentials or share secrets across environments for CI/CD convenience.

### 11.1. Moving a Tenant to a Dedicated Database Risks Split Writes

Example moving Tenant A:

~~~text
T0: Tenant A in shared DB
T1: Copy snapshot to dedicated DB
T2: App still writes to shared DB
T3: Router switches reads to dedicated DB too early
T4: Dedicated DB misses changes from T2
~~~

Safe migration requires change-data catch-up from the snapshot, checksum/version verification, blocking or coordinating writes during cutover, updating routing from one trusted configuration source, and a rollback plan. Never treat "table copy finished" as proof the replica/dedicated DB has caught up.

A large tenant may need dedicated resources to prevent noisy neighbors, yet that never justifies bypassing security boundaries or idempotency during migration.

## 12. Identities, Privileges, and Special Administrative Actions

Applications may need support accounts to troubleshoot customer issues. That does not justify granting `SELECT *` across all tenants to every employee or leaving admin access unaudited.

A sound support mechanism needs:

1. Strong authentication, least privilege, and mandatory access justification.
2. Specific tenant/case scope, short expiration, and approval workflows when needed.
3. Auditing of who accessed what, when, and why.
4. Controls preventing bulk data exports outside approved scope.
5. Separating migration/backup admin roles from application runtime roles.
6. An audited, post-reviewed **break-glass** process for emergencies.

In PostgreSQL, a role with `BYPASSRLS` or superuser privileges can bypass RLS walls. It must remain a **special operational role**, never a credential embedded in a normal Java application.

Also handle permissions cached in tokens: when a user loses membership in a tenant, do not allow stale cached permissions to authorize sensitive actions beyond policy limits.

## 13. Observability: Proving Boundaries Actually Hold

A system reporting "no incidents" does not prove zero cross-tenant access. Actively record test results, audits, and anomaly signals.

| Metric/check | Purpose |
| --- | --- |
| Queries rejected or returning empty under RLS due to missing tenant context | Detect code paths failing to set scope |
| Queries missing tenant predicates where required | Catch regressions in repositories/native SQL |
| FK/UNIQUE errors involving `tenant_id` | Detect mis-keyed writes or idempotency scope errors |
| Connection pool active/idle counts, transaction age | Detect leaked session state and long transactions |
| Cross-tenant access attempts in audit logs | Alert on unauthorized access or routing bugs |
| Deployments/services with mismatched environment identity | Prevent hitting production endpoints by mistake |
| Publish errors to out-of-environment topics/buckets | Catch cross-environment integration misconfigurations |
| Restore drills, RPO/RTO, count of lingering test copies | Control sensitive data lifecycle |
| Noisy-neighbor metrics per tenant or workload group | Manage quotas and infrastructure capacity |
| Data deletion latency across DB, cache, search, backups | Track retention and erasure obligations |

In logs/tracing, tenant ID can be a useful trace attribute, yet avoid logging sensitive data, emails, tokens, or raw SQL parameters. In metrics, per-tenant IDs create high-cardinality labels; consider sampling, bucketing, or appropriate analytics systems instead of creating millions of metric series.

## 14. Mandatory Negative Test Scenarios

In a test environment with two tenants A and B, seed deliberately confusing data—such as **identical `request_key`**, similar filenames, or matching order IDs.

### 14.1. Test Matrix

| Scenario | Expected result |
| --- | --- |
| A reads B's `order_id` | Never returns B's data; return 403/404 per policy to avoid leaking existence |
| A modifies B's order via forged URL | Zero rows belonging to B are modified |
| A inserts `order_items` referencing B's order | Blocked by composite FK or policy |
| Query missing `WHERE tenant_id` | Runtime RLS still prevents leaking another tenant |
| Transaction missing `app.tenant_id` | Fail closed: cannot view or write tenant rows |
| Connection serves A then B | B does not inherit A's tenant scope |
| Parallel A/B requests across multiple JVMs | Zero cross-tenant data or session leakage |
| Same `request_key` in A and B | No false conflict, never returns other tenant's result |
| Cache keys with same object ID across tenants | Independent keys, zero cross-tenant cache hits |
| Tenant B event routed to Tenant A consumer | Rejected or routed strictly by contract |
| Staging job holds hypothetical prod secret | Rejected by IAM/network policy |
| Staging tries sending real email/payment | Blocked or routed to sandbox |
| Prod backup restored to test target | Allowed only via approved workflow/scope with data protection |
| Under-privileged admin tries reading all tenants | Denied and audited |
| New tenant created/migrated across DBs | Router, migrations, and data boundaries remain intact |
| Tenant deleted per policy | Zero remaining data across layers within committed retention scope |

RLS does not automatically return HTTP 403. A filtered `SELECT` may simply return an empty list; the API layer must define appropriate responses without using error messages or latency as side channels revealing whether another tenant's resource exists.

### 14.2. Connection Pool Test with Two Tenants

An integration test can deliberately configure a pool with a maximum of one physical connection:

~~~text
Request A:
  borrow Connection #1
  BEGIN
  SET LOCAL app.tenant_id = 42
  SELECT -> sees only A
  COMMIT / close handle

Request B:
  borrow Connection #1 again
  BEGIN
  SET LOCAL app.tenant_id = 77
  SELECT -> sees only B
  COMMIT / close handle

Request missing tenant:
  borrow Connection #1
  BEGIN
  no SET LOCAL
  SELECT -> sees neither A nor B
  ROLLBACK / close handle
~~~

Run against a real database using a runtime role without `BYPASSRLS`. Never only mock `EntityManager`: mocks do not prove DB policies are enabled, other queries/callbacks do not bypass them, or the pool resets state properly.

Another test should simulate a **connection dropped mid-transaction**, rollbacks, retries, and subsequent requests: tenant context must never live in a shared global variable or replay Tenant A's SQL inside Request B.

## 15. Common Pitfalls

**"Staging has a different database name, so it's isolated from production."** If privileged credentials and networks are shared, a single misconfiguration can still modify production.

**"Using production data on laptops makes testing easier."** Real data must be protected by access rules, purpose limits, retention, and de-identification workflows; uncontrolled copies pose severe risks.

**"Every row having `tenant_id` makes it safe."** Queries, JOINs, FKs, caches, and background jobs can still omit tenant scope. Multiple layers of defense are required.

**"A composite index on `tenant_id` automatically blocks cross-tenant access."** Indexes serve query performance; they do not enforce authorization.

**"Enabling RLS means every role is filtered."** Superusers/`BYPASSRLS`, table owners, views/functions, and tables without policies must all be checked.

**"RLS with a session variable protects against a compromised application DB role."** If the role can set another tenant itself, stronger auth/role/infrastructure layers are needed.

**"Setting `SET app.tenant_id` once for the connection pool is enough."** Session state can leak to other requests; use transaction-local scope and test resets.

**"JOIN queries only need a tenant filter on the parent table."** JOINs missing tenant in the key can join wrong rows and risk data leaks.

**"Each tenant just needs a Redis key prefix."** Correct keys do not replace ACLs or cache authorization; invalidation and TTLs also matter.

**"Shared-table database backups automatically support single-tenant restore."** Restoring one tenant requires extracting matching rows and relations alongside auxiliary systems.

**"Deleting rows in the DB deletes all tenant data."** Data can persist in object storage, search, logs, events, replicas, and backups per retention.

**"Testing as a DBA role proves RLS works."** DBAs can bypass policies; test with the production runtime role.

**"`TenantContext` is a Java class, so clients cannot forge it."** Values can still originate from untrusted input; verify authorization before constructing the context.

## 16. Practice Exercises

**Exercise 1 — Two-axis analysis.** A team shares one PostgreSQL cluster across dev/staging/prod with three differently named databases using the same superuser account. Production is a shared-table SaaS. List how a deployment bug and a missing-tenant-filter bug could leak data, and design independent blocking layers.

**Exercise 2 — Choosing a tenancy model.** Compare database-per-tenant, schema-per-tenant, and shared-table for a product with 500 small tenants and 3 very large tenants, each with different retention policies. Choose a model or hybrid approach; explain migration cost, backups, isolation, and noisy neighbors.

**Exercise 3 — Fixing a schema.** Table `order_items(order_id, line_no, tenant_id)` has an FK only on `order_id`. Design composite keys and constraints so a Tenant B item can never reference a Tenant A order. Show the correct JOIN query.

**Exercise 4 — RLS.** On a test PostgreSQL instance, enable a policy using `app.tenant_id` with a runtime role lacking `BYPASSRLS`. Run three transactions: tenant A, tenant B, and no tenant scope. Verify `SELECT`/`INSERT`/`UPDATE` affect only permitted tenants.

**Exercise 5 — Connection pool.** Suppose a pool has max 1 connection; request A finishes and B borrows it. Analyze the risk if code uses session-wide `SET` instead of transaction-local `set_config(..., true)`. Design a test verifying no stale scope remains after rollback/commit.

**Exercise 6 — Leaks via cache and queue.** An `OrderCreated` event missing a tenant ID causes a consumer to index into search solely by `orderId`; Redis also uses `order:{id}`. Fix the event schema, keys, topic permissions, and consumer validation workflow.

**Exercise 7 — Production data for staging.** QA needs realistic data for benchmarking. Propose a workflow using synthetic data or de-identified data, protecting temporary dumps, preventing real email/SMS delivery, restricting access, and purging the dataset post-test.

**Exercise 8 — Per-tenant backup restore.** A shared-table system wants to restore one accidentally deleted tenant without rolling back other tenants. List dependent tables and services, point-in-time consistency needs, FK verification, auxiliary data, and idempotency during re-import.

**Exercise 9 — Finding bypass paths.** A DBA tests RLS and sees all rows despite having created a policy. Explain the roles of owner, superuser, `BYPASSRLS`, `FORCE ROW LEVEL SECURITY`, and how to write an integration test using the runtime role to prove real boundaries.

## Key Takeaways

**Environment isolation** prevents dev/test/staging from accessing or impacting production outside authorized workflows; it requires boundaries across IAM, networks, credentials, data, backups, and integrations. **Tenant isolation** prevents one tenant from reading/writing another's data; it requires proper application authentication and authorization, suitable schemas/constraints, DB tenant context and defenses, and enforcement across caches, events, search, object storage, and logs.

In Java applications, pass a **verified** tenant context, bind scope to transactions on real connections, close resources properly, test with runtime roles, and actively test cross-tenant read/write paths. Choose a tenancy model suited to risk and cost, and never let the convenience of shared infrastructure erase the data boundaries users and organizations trust you to uphold.
