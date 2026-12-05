# Granting Permissions by Keyspace, Table, and Required Operations

When an application accesses Apache Cassandra with **Spring Data Cassandra**, connecting with a username/password only proves the *service's* identity. An order-management application typically only needs to read from or write to a few specific tables; it does not need to create keyspaces, drop tables, or grant permissions to other accounts. If an application account has excessive privileges, a CQL bug, an accidental administrative operation, or a credential leak can affect unrelated data as well.

This article belongs to the **Security** chapter of the **SPRING_DATA_CASSANDRA** module. You will learn how to grant permissions by **keyspace**, **table**, and **actual operations**; design roles following the *least privilege* principle; configure applications to use dedicated credentials; and verify both allowed and denied cases. The examples apply conceptually to repositories, `CassandraTemplate`, and CQL queries. Exact syntax and permissions should be verified against your Apache Cassandra version and deployment environment (self-managed or managed service).

## 1. Distinguishing Authentication, Authorization, and Business Access Control

Three concerns are frequently confused:

| Concern | Question to Answer | Example |
| --- | --- | --- |
| **Authentication** | Which client is connecting to Cassandra? | The Spring Boot application logs in with the `orders_api` role. |
| **Cassandra authorization** | What operations can that role perform on which resources? | `orders_api` can `SELECT` on `shop.orders_by_customer`. |
| **Business authorization** | Which customer orders is this HTTP user allowed to view? | Staff members only view orders belonging to their assigned organization. |

An application may use **a single shared Cassandra login role** for many HTTP users. Cassandra only sees the application's login role; it does not automatically know which end user is sending the request. Therefore, Cassandra RBAC does not replace authorization checks in Spring Security or the service layer.

```mermaid
flowchart LR
    A[HTTP caller] --> B[Spring Security: authenticate user]
    B --> C[Service: check business / tenant permissions]
    C --> D[Spring Data Cassandra: repository / CassandraTemplate]
    D --> E[Driver: authenticate connection role]
    E --> F[Cassandra Authorizer: keyspace/table permissions]
    F --> G[Read/write replicas]
```

**Partition keys are for data routing and scoping, not per-user authorization boundaries.** If `SELECT` is granted on a table containing multiple tenants, the Cassandra role can generally read data for **any tenant in the table**, as long as the CQL statement is valid. A `WHERE tenant_id = ?` clause that is efficient for queries does not automatically become a row-level security policy.

## 2. Resources and Permission Types in Cassandra

### 2.1. Resource Scopes

For standard CQL data, you can visualize the scopes as follows:

```text
ALL KEYSPACES
  └── KEYSPACE shop
        ├── TABLE orders_by_customer
        ├── TABLE orders_by_id
        └── TABLE order_status_by_day
```

Cassandra evaluates permissions by **resource scope**. Permissions granted at the keyspace level can apply to tables within that keyspace; granting at the table level is narrower. This means:

- `GRANT SELECT ON TABLE shop.orders_by_id ...`: serves read requirements for a **specific table**.
- `GRANT SELECT ON KEYSPACE shop ...`: has a **broader** scope, covering tables in the keyspace. Adding new tables may expand the effective read scope automatically.
- Permissions on `ALL KEYSPACES` are far too broad for a regular API runtime account.

Not every permission type is valid on every resource type. Cassandra also has resources for roles, functions, and other objects depending on the version. For the purposes of this lesson, focus on **keyspace/table** resources and separating administrative accounts from runtime accounts.

### 2.2. Permissions Commonly Needed When Working with Tables

| Cassandra Permission | Main Effect | Who Might Need It? |
| --- | --- | --- |
| `SELECT` | Read data on the granted resource; includes valid `SELECT` queries. | Read APIs, reporting jobs, data verification jobs. |
| `MODIFY` | Modify data using supported CQL operations such as `INSERT`, `UPDATE`, `DELETE`. | Write APIs/workers. |
| `CREATE` | Create schema objects within the appropriate scope (e.g., creating tables in a keyspace). | Migrations / schema owner. |
| `ALTER` | Alter the granted schema/resource. | Migrations / schema owner. |
| `DROP` | Drop schema objects within the granted scope. | Migrations / schema owner, under controlled procedures. |
| `AUTHORIZE` | Manage/grant permissions on resources eligible for delegation. | Security admin / role owner. |

**There is no standard Cassandra permission that separates `INSERT` from `DELETE` on the same table**: if a role has `MODIFY`, do not expect the database to block data deletion through RBAC rules alone. If an application must only append data, combine business logic, separate write paths/tables, and endpoint controls.

Some Cassandra versions provide additional permissions such as `DESCRIBE`, `EXECUTE`, or extended security mechanisms. Grant them only when verified as necessary for your running version and features. **Do not use `ALL PERMISSIONS` as a quick fix** for a runtime account.

### 2.3. Keyspace-Level or Table-Level Permissions?

Suppose an API needs to view orders by customer from `shop.orders_by_customer`:

```sql
GRANT SELECT ON TABLE shop.orders_by_customer TO orders_reader;
```

This is a narrow scope. In contrast:

```sql
GRANT SELECT ON KEYSPACE shop TO orders_reader;
```

The second command may allow reading multiple tables in `shop`, including tables not used by the API. Only choose keyspace-level permissions when the actor genuinely needs to cover most or all tables and you have evaluated the impact on tables created in the future. If only a single table needs to be managed, **table-level grants** are easier to control.

## 3. Prerequisite: Enable Real Access Controls

`GRANT`/`REVOKE` statements only matter when the cluster is configured with appropriate authentication/authorization. For a **self-managed Apache Cassandra** cluster, check `cassandra.yaml` (conceptual example, not a config to copy blindly to production):

```yaml
authenticator: PasswordAuthenticator
authorizer: CassandraAuthorizer
role_manager: CassandraRoleManager
```

Distributions/versions may have different defaults; configurations like `AllowAllAuthenticator` or `AllowAllAuthorizer` do **not** provide equivalent login/permission controls. A managed Cassandra environment may use external authentication/authorization mechanisms or restrict role-management syntax; read the provider's documentation before applying changes.

Before enabling/switching authentication mechanisms on a running cluster:

1. Inventory clients, background jobs, administrative accounts, drivers, and connections across all datacenters.
2. Establish a safe mechanism to bootstrap administrative roles so you do not lock yourself out of cluster operations.
3. Prepare a secret manager, credential rotation, and secret access controls.
4. Verify replication, availability, and recovery procedures for the keyspace storing authentication/role data (typically `system_auth` on self-managed Cassandra).
5. Enable **TLS for client–node connections** with proper certificate verification; password authentication does not automatically encrypt CQL traffic over the network.
6. Test step by step in a staging environment with rollback and rolling restarts following the cluster runbook.

Enabling authentication is only the baseline. TLS connections, network access restrictions, selective logging/auditing, backups, and superuser governance remain independent controls. **Do not deploy placeholder passwords or untested authentication configs to production.**

## 4. From Business Queries to a Permission Matrix

Consider an order-processing application with tables designed around queries:

```sql
CREATE TABLE shop.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

CREATE TABLE shop.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);
```

These are two data projections serving two access patterns: reading orders by customer/time range and reading an order by ID. Denormalizing data across two tables means the **permission policy** must cover every table an operation accesses.

| Actor / Program | CQL Task | Resource | Typical Minimum Permission |
| --- | --- | --- | --- |
| `orders_query_api` | Find orders by customer/time | `shop.orders_by_customer` | `SELECT` |
| `orders_query_api` | Find a single order by ID | `shop.orders_by_id` | `SELECT` |
| `orders_write_worker` | Write/update order projections | Both tables above | `MODIFY` on each table |
| `orders_report_job` | Read reporting summary table | `shop.order_status_by_day` (if present) | `SELECT` only on the reporting table |
| `schema_migrator` | Create/alter tables, indexes, or schema | Corresponding keyspace/table | Specific DDL permissions needed for migrations |
| `security_admin` | Grant/revoke access | Managed resources | `AUTHORIZE` and appropriate administrative permissions |

This table is a **requirements inventory**, not a claim that every CQL statement requires only one exact permission in every version. For instance, certain conditional writes/LWTs and schema operations may carry additional conditions/permissions; always test with real accounts and check your current version's rules.

A "write-only" API must still be reviewed if the code performs a read-before-write; conversely, a job running only `SELECT` does not need `MODIFY`. **Trace from actual executed code and generated CQL**, do not guess from the service name.

## 5. Creating Roles by Responsibility and Granting Specific Tables

### 5.1. Separating Login Roles from Permission Roles

Cassandra supports **roles** and allows granting one role to another. An easy-to-manage organization is:

- **Permission role**, `LOGIN = false`: groups permissions for a set of tasks.
- **Login role**, `LOGIN = true`: connection identity for an application/job, receiving the appropriate permission roles.

The example below assumes execution from an **administrative account allowed to create roles and grant permissions**. Role names are illustrative, and the keyspace/tables already exist:

```sql
-- Roles that only hold permissions, no login.
CREATE ROLE IF NOT EXISTS orders_read_policy WITH LOGIN = false;
CREATE ROLE IF NOT EXISTS orders_write_policy WITH LOGIN = false;

-- Grant read permission only on the two tables that need to be read.
GRANT SELECT ON TABLE shop.orders_by_customer TO orders_read_policy;
GRANT SELECT ON TABLE shop.orders_by_id TO orders_read_policy;

-- Write job can modify data on the two relevant tables.
GRANT MODIFY ON TABLE shop.orders_by_customer TO orders_write_policy;
GRANT MODIFY ON TABLE shop.orders_by_id TO orders_write_policy;

-- Login role for read API: password is only a PLACEHOLDER in the example.
CREATE ROLE IF NOT EXISTS orders_query_api
WITH LOGIN = true AND PASSWORD = '<generate-and-store-in-secret-manager>';
GRANT orders_read_policy TO orders_query_api;

-- Separate login role for write job.
CREATE ROLE IF NOT EXISTS orders_write_worker
WITH LOGIN = true AND PASSWORD = '<different-generated-secret>';
GRANT orders_write_policy TO orders_write_worker;
```

**The two password strings above are not usable passwords in production.** During actual provisioning, generate random secrets via a secure administrative channel, avoiding writing commands containing passwords into repositories, logs, terminal history, or issue trackers. Role creation/updates may need to follow your environment's secret injection and rotation mechanisms.

The `IF NOT EXISTS` syntax does not prove an existing role is already in the desired state. Deployment processes still need to **compare effective permissions** and remediate drift if an existing role has broader permissions.

### 5.2. When an API Genuinely Needs Both Read and Write

Suppose a service both reads and writes; you can assign both permission roles if you have inventoried that it genuinely needs both:

```sql
GRANT orders_read_policy TO orders_main_api;
GRANT orders_write_policy TO orders_main_api;
```

The statements above assume `orders_main_api` already exists. **Do not treat this example as the default configuration for every API**; a read-only endpoint should run with read-only credentials or through a service with matching scope.

### 5.3. Why Not Grant Broad Permissions Up Front?

Avoid patterns such as:

```sql
-- Scope is far too broad for an API reading a single table:
GRANT ALL PERMISSIONS ON KEYSPACE shop TO orders_query_api;

-- Also too broad if the API only needs two tables:
GRANT SELECT ON KEYSPACE shop TO orders_query_api;
```

A keyspace often holds data for multiple features; permissions granted at the keyspace level can cover tables added later. `ALL PERMISSIONS` also brings privileges beyond simple CRUD into the account's scope.

**Choose the narrowest resource that satisfies the actual CQL queries.** When a job needs access to multiple tables, list grants per table for easier auditing; only escalate to keyspace scope when that expansion is confirmed as sound security design.

## 6. Revoking Permissions, Inspecting Roles, and Avoiding Inherited Privilege Bloat

Changing code does not automatically revoke old permissions. After separating a write job from a read API, revoke redundant roles or permissions:

```sql
-- Remove indirect write permission from a login role (if previously granted).
REVOKE orders_write_policy FROM orders_query_api;

-- Revoke permission on a single table from a permission role.
REVOKE MODIFY ON TABLE shop.orders_by_id FROM orders_write_policy;
```

**Note:** the second line changes the permissions of *every login role inheriting* `orders_write_policy`; if the worker still needs to write `orders_by_id`, do not run that command. Review the impact matrix before revoking shared permissions.

Inventory queries from a role with appropriate administrative privileges:

```sql
LIST ROLES;
LIST ROLES OF orders_query_api;
LIST ALL PERMISSIONS OF orders_query_api;
LIST ALL PERMISSIONS ON TABLE shop.orders_by_customer;
```

Output and syntax depend on the version/authorizer, but these are common inventory operations in Apache Cassandra. When auditing, distinguish **directly granted permissions** from **effective permissions inherited through roles**, and check whether the role holds grants at the keyspace scope or broader.

Permission revocation may **not take observable effect immediately across all nodes** due to role/permission caches and propagation behavior in your running version. Re-test against relevant connections and nodes, and check TTL/cache/invalidation behavior per your runbook. In a credential compromise incident, besides `REVOKE`, rotate/lock the secret, terminate existing sessions, and follow incident response procedures.

Do not arbitrarily drop shared roles to "clean up" without checking every inheriting login role; role management operations must go through change management.
## 7. Configuring Spring Data Cassandra with Properly Scoped Credentials

### 7.1. Each Component Uses Its Own Database Identity

With Spring Boot 3, standard Cassandra properties are configured under the `spring.cassandra.*` namespace. Example `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: shop
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
```

The read-only application receives the username/password of `orders_query_api`; the write worker receives the identity of `orders_write_worker`. Secret values must come from a **secret manager or protected configuration source**—never committed to Git, printed in logs, or returned via debug APIs. Older Spring Boot versions or applications constructing `CqlSession` manually configure properties differently; verify against the exact version in use.

**Setting `keyspace-name: shop` does not lock permissions to the `shop` keyspace.** If a role has grants in another keyspace, it can still use fully qualified keyspace names in CQL to access it. Conversely, having the right keyspace name does not help a role that lacks `SELECT`/`MODIFY`.

TLS and certificate verification must be configured via the Java driver/SSL context and an appropriate truststore. Do not treat username/password in a configuration file as proof that the connection is encrypted. If using mTLS or cloud-provider-managed identities, configuration may differ.

### 7.2. Repositories and CassandraTemplate Use the Login Role's Permissions

Suppose entity `OrderByCustomer` along with `OrderKey` properly maps to table `shop.orders_by_customer`:

```java
public interface OrdersByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderKey> {

    @Query("SELECT * FROM orders_by_customer " +
           "WHERE customer_id = ?0 " +
           "AND created_at >= ?1 AND created_at < ?2")
    List<OrderByCustomer> findOrders(
            UUID customerId, Instant fromInclusive, Instant toExclusive);
}
```

This `SELECT` query requires `SELECT` permission on `orders_by_customer`. Calling `repository.save(entity)` executes a write statement requiring data-modification permission; a read-only role will be denied even though the code can invoke the Java method.

Similarly, `CassandraTemplate` can query using criteria:

```java
Query query = Query.query(Criteria.where("customer_id").is(customerId))
    .and(Criteria.where("created_at").gte(fromInclusive))
    .and(Criteria.where("created_at").lt(toExclusive));

List<OrderByCustomer> orders =
    cassandraTemplate.select(query, OrderByCustomer.class);
```

This `WHERE` clause matches partition key `customer_id` and clustering key `created_at`. **Both APIs share the same Cassandra permissions when using the same `CqlSession`/login role**: swapping a repository for a template does not elevate privileges and does not fix missing grants. For large result sets requiring paging/fetch size, account for partition size, consistency, and execution time.

A repository method may generate CQL statements different from what you infer from its name: for example, save, delete, field queries, or batches. Inspect the **actual statements** and test with a restricted account. If a service writes to two denormalized tables (`orders_by_customer` and `orders_by_id`), inventory both tables as well as retry/conditional-write flows.

## 8. Cassandra RBAC Does Not Replace Per-HTTP-User Authorization

Suppose role `orders_query_api` has `SELECT` on a table holding orders for multiple customers. User A calls:

```http
GET /customers/{customerId}/orders?from=...&to=...
Authorization: Bearer <access-token>
```

If the controller passes the client-supplied `customerId` straight to the repository, Cassandra can read customer B's orders **validly according to the database role**. This is a business authorization flaw at the API layer.

You must check permissions based on the authenticated identity along with a trusted ACL/membership source before querying:

```java
public List<OrderByCustomer> listOrders(
        Authentication authenticatedUser,
        UUID requestedCustomerId,
        Instant fromInclusive,
        Instant toExclusive) {

    customerAccessPolicy.requireCanReadOrders(
            authenticatedUser, requestedCustomerId);

    return repository.findOrders(
            requestedCustomerId, fromInclusive, toExclusive);
}
```

This is **illustrative code**: `customerAccessPolicy` and `repository` are dependencies; `requireCanReadOrders` must enforce server-side business checks, not merely trust a field in the request. When supporting multiple tenants, export jobs, search endpoints, reports, and pagination endpoints must all enforce the same access boundaries.

### 8.1. Should You Use a Separate Keyspace per Tenant?

A dedicated keyspace/table can create resource-level tenant permission boundaries, but the number of schema objects, migrations, roles/grants, and operational costs increase. Standard Cassandra RBAC grants permissions per resource and **does not automatically create row-level policies** based on `tenant_id`. A multi-tenant table queried with `WHERE tenant_id = ?` still requires tenant authorization in the application. Partition keys distribute and query data; they do not replace ACLs.

### 8.2. Paging State Is Not an Authorization Token

When a client receives a paging token from an API, never allow user A's token to be reused arbitrarily in user B's query session. Protect or sign tokens bound to identity, tenant, and query criteria; re-check permissions on **every request fetching the next page**. Paging state is a cursor to resume reading data, not proof of read authorization.

## 9. Separating DDL and Admin Permissions from Runtime

Runtime APIs/workers should primarily hold `SELECT`/`MODIFY` permissions. Schema-change operations (such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`) should run from a separate **migration role** inside a controlled pipeline.

Directional example assuming role `schema_migrator` already exists:

```sql
-- Permission to create objects in the shop keyspace.
GRANT CREATE ON KEYSPACE shop TO schema_migrator;

-- Permission to alter a selected table.
GRANT ALTER ON TABLE shop.orders_by_customer TO schema_migrator;
```

Permissions for specific DDL, index creation, and new objects may depend on version, resource, and CQL statement type. **Do not routinely grant `DROP` across an entire keyspace** just to run migrations. When a pipeline creates a new table, verify runtime principals' permissions on that table after the migration; do not assume runtime automatically gains access to new tables.

| Identity | Permissions Needed for the Job | Permissions Not Needed by Default |
| --- | --- | --- |
| Read API | `SELECT` on tables serving API queries | `MODIFY`, DDL, granting roles |
| Write worker | `MODIFY` on exact tables being updated | Creating keyspaces, granting roles |
| Reporting | `SELECT` on required summary tables | All operational tables |
| Migration pipeline | Approved DDL per deployment step | Runtime API credentials |
| Security administrator | Manage roles and grants within delegated scope | Using admin credentials for web APIs |

For administrative and pipeline accounts, audit **who can access secrets, who can modify roles, who controls logs, and who approves migrations**. Effective authorization encompasses the credential lifecycle and change-management workflow.

## 10. Testing Allowed and Denied Permissions

A test matrix must include both **positive** and **negative cases**. Running a single successful `SELECT` does not prove the API lacks write or table-creation permissions.

| Role | Operation | Expected Result |
| --- | --- | --- |
| `orders_query_api` | Valid `SELECT` on `shop.orders_by_customer` | Allowed; result set may be empty. |
| `orders_query_api` | `SELECT` on `shop.order_status_by_day` (if table exists and role lacks grant) | Permission denied. |
| `orders_query_api` | `UPDATE` data in `orders_by_customer` | Denied due to missing `MODIFY`. |
| `orders_query_api` | `CREATE TABLE` in `shop` | Denied due to missing `CREATE`. |
| `orders_write_worker` | Write test data to the two granted tables | Succeeds when CQL/inputs are valid. |
| `orders_write_worker` | Read table if it only has `MODIFY` and inherits no read role | Denied. |
| `schema_migrator` | Intentionally granted DDL | Succeeds if permissions and schema are valid. |
| HTTP user in another tenant | Calls `GET /customers/{id}/orders` | Denied at the service layer, typically HTTP `403`. |

Run data-modifying tests **in a test environment** using dedicated test data. For negative read tests, the CQL query must be valid with respect to partition keys/indexes/data types; otherwise you might receive a CQL syntax/validation error instead of a permission error. Never attempt `DROP` on production tables just to confirm permission denial.

Example of a valid key-based read query:

```sql
SELECT order_id, created_at, status
FROM shop.orders_by_customer
WHERE customer_id = 00000000-0000-0000-0000-000000000001
LIMIT 1;
```

The UUID here is test data. A query returning empty rows can still prove a role is allowed to `SELECT`, provided the CQL statement is accepted by the server. For `MODIFY` tests, use cleanable test data and a staging environment so real orders are never altered.

When adding a reporting table `shop.order_status_by_day`, verify that the reporting account gets appropriate `SELECT` access while regular API roles **do not automatically expand** to the new table if they previously only held table-level grants. A role granted `SELECT ON KEYSPACE shop` behaves differently; review permissions whenever the schema expands.
## 11. Classifying Permission Errors and Safe API Responses

Cassandra rejecting a login or CQL statement **does not necessarily** mean the HTTP caller lacks permission. Two identity systems must be kept distinct:

| Situation | Where Detected | Appropriate Response / Handling |
| --- | --- | --- |
| HTTP user is unauthenticated or token is invalid | Spring Security / gateway | `401 Unauthorized` per API contract. |
| Valid HTTP user cannot view another tenant's orders | Business policy / service layer | Typically `403 Forbidden` or `404` per resource-existence disclosure policy. |
| Cassandra username/password wrong, expired, or revoked | Session initialization / driver / cluster | Service identity config incident; investigate secret/rotation, typically respond `500` or `503` depending on nature. |
| Cassandra role lacks `SELECT` or `MODIFY` | Cassandra authorizer during CQL execution | Server-side grant/deployment issue; do not blindly map to HTTP `403`. |
| Cassandra unavailable or timed out | Driver / cluster / load / consistency | Classify separately, respond safely, retry with limits if operation permits. |

Depending on the driver version and Spring Data exception translation, errors may surface as `UnauthorizedException` from the Cassandra driver, an authentication error when building `CqlSession`, or an outer `DataAccessException`. Inspect the **root cause, CQL operation, role, and resource** to identify the actual situation.

Do not return raw driver exceptions, CQL, usernames, keyspace lists, or node details to clients. Responses should have a stable error code, concise message, and correlation ID; internal logs should record the operation name, exception type, and resource (if permitted by data policy), never passwords or sensitive bound values.

When encountering a missing-permission error, **do not automatically grant broader permissions in a catch block or auto-remediation pipeline**. Additional grants must occur only after reviewing against the matrix and proper change approval.

## 12. Security Boundaries to Remember When Optimizing Cassandra

### 12.1. Prepared Statements and Input Controls

Repositories/`CassandraTemplate` should bind values with proper types rather than concatenating CQL from user-controlled strings:

```java
// Do not do this: CQL string directly embeds untrusted input.
String cql = "SELECT * FROM orders_by_customer WHERE status = '"
        + untrustedStatus + "'";
```

Besides injection risk, the query above also filters on `status`, which is not a partition key in the example schema. Parameter binding applies only to **values** and cannot substitute arbitrary keyspace/table names; if table names are chosen dynamically, enforce a server-side allowlist. Prepared statements do not replace tenant checks or `SELECT` permissions.

### 12.2. Indexes, ALLOW FILTERING, Consistency, and Paging

- **Secondary indexes / SAI** can help specific query patterns, but do not automatically grant table read permissions or create per-row ACLs.
- **`ALLOW FILTERING`** can permit expensive filtering when supported by Cassandra, but does not bypass the authorizer.
- **Consistency** (`LOCAL_ONE`, `LOCAL_QUORUM`, etc.) controls replica participation and affects latency/availability, not authorization.
- **Paging** limits data per fetch; paging state must be protected in the API and business permissions must be re-evaluated on page transitions.

### 12.3. Environments and Operations

Do not use a Cassandra superuser as the default credential for web APIs. Separate roles/secrets across dev, staging, and production, schedule rotation, and manage permission lifecycles. When changing/revoking permissions, account for permission caches and when live clients observe updates; verify across required nodes/connections.

Also monitor auditing (if supported by version/infrastructure), login failures, permission-denied counts, secret exposure, `system_auth` health on self-managed clusters, and access via technical support tools. Do not turn UUIDs, individual usernames, or raw query parameters into high-cardinality metrics labels.

## 13. Workflow for Implementing Least Privilege

Apply this process for every new application:

1. **Inventory actual access:** from HTTP endpoints/services down to repositories/`CassandraTemplate`, identify CQL, keyspaces, and tables touched on happy paths as well as error/retry branches.
2. **Group roles:** read API, write worker, reporting, migration, admin; separate login roles from permission roles.
3. **Build an actor–action–resource matrix:** document why each permission is needed and grant at table level wherever possible. Account for permissions inherited from other roles.
4. **Provision securely:** create roles through an admin channel, distribute secrets via protected infrastructure, enforce TLS, and verify replication/availability of the auth system.
5. **Test in both directions:** verify the role can perform required operations and cannot perform out-of-scope operations; test with real identities from Spring Data.
6. **Verify HTTP user permissions:** validate tenant/owner using server-side data, including pagination, export, and background job endpoints.
7. **Monitor and review:** record auth/authorization failures without leaking secrets, investigate role drift, and audit whenever tables are added or services change.
8. **Prepare rollback/rotation:** plan for cases where revocation caches have not yet updated or secrets need urgent rotation; never resolve issues by recklessly escalating privileges.

Checklist for reviewing a read-only API:

| Question | Passing Criterion |
| --- | --- |
| Have all tables used by the API been listed? | CQL and keyspace/table inventory exists for every flow. |
| Does the role only have `SELECT` on required tables? | Both direct and inherited grants have been verified. |
| Does runtime lack DDL/`AUTHORIZE` permissions? | Verified via role inspection and negative tests. |
| Are credentials absent from Git/logs and protected by TLS? | Managed secret source and proper connection verification exist. |
| Is it blocked from reading other tables or writing/dropping tables? | Negative tests pass in a safe environment. |
| Is every request checked by tenant/owner? | Server-side policy exists independently of partition keys. |
| Do new schemas trigger permission reviews? | Reviews are part of the migration and deployment workflow. |

## 14. Practical Scenario: Order-Read API Accidentally Using Admin Account

A team builds the `GET /customers/{id}/orders` endpoint. Initially, the service connects with admin credentials to avoid startup errors. When switching to `orders_query_api` with only `SELECT ON TABLE shop.orders_by_customer`, read queries still run, but a `CREATE TABLE` command executed automatically by the application on startup is rejected.

**Diagnosis:** the old setup mixed two responsibilities: **schema migration** and **runtime querying**. The DDL rejection under read-only permissions shows that schema initialization must be moved out of runtime; it does not prove the API account needs `CREATE` permission.

**Resolution:** move schema changes into a migration pipeline with dedicated credentials; verify tables are ready before routing traffic to the service. Keep `orders_query_api` read-only. Test `SELECT` by partition key, negative-test `MODIFY`/`CREATE`, and verify that an HTTP user cannot view another tenant's orders.

**Target outcome:** the API runs with minimal credentials, schemas are managed by a dedicated pipeline, secrets are absent from configs/logs, tenant authorization is enforced in the application, and grant review processes are clear whenever tables are added.

## Remember

- **Authentication** identifies the Cassandra login role; **Cassandra authorization** restricts operations on resources; **business authorization** decides which business resources an HTTP user can access.
- Grant `SELECT`/`MODIFY` per **individual table** whenever possible. Keyspace-level grants and `ALL PERMISSIONS` have broader effects, including when schemas grow.
- Separate **permission roles**, **login roles**, **migration roles**, and **admins**; inspect inherited permissions as well as direct grants.
- Repositories and `CassandraTemplate` execute with the permissions of the same Cassandra session; changing the Java API does not change database permissions.
- Partition keys, indexes, consistency, paging, and prepared statements solve different problems and **do not create** row-level/tenant policies.
- Prove permission boundaries with both **positive** and **negative tests**; failures from the service's Cassandra authorizer must be investigated as server config/permission issues, not conflated with HTTP `403` errors for end users.



