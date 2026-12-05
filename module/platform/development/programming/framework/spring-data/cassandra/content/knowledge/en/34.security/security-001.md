# Connection Authentication and Cassandra Role Management

When a **Spring Data Cassandra** application calls `CassandraRepository`, `CassandraTemplate`, or sends CQL through `CqlSession`, that connection uses an identity to access Apache Cassandra. If the cluster does not authenticate or the application logs in with an administrative account that has excessive privileges, a misconfiguration, unexpected query, or leaked connection credentials can lead to reading, modifying, or deleting data outside the intended business scope.

This article belongs to the **Security** chapter of `SPRING_DATA_CASSANDRA` and guides you through configuring authentication on the Cassandra side, creating and granting permissions to *roles*, configuring connection credentials in Spring Boot/Spring Data Cassandra, protecting secrets, verifying permissions, and handling authentication/authorization errors. The examples apply to table access models designed around queries and partition keys in a distributed database.

> **Scope:** The CQL examples use `PasswordAuthenticator`, `CassandraAuthorizer`, and the role-based access control (RBAC) mechanism of Apache Cassandra. Configuration files, caching, and security options may vary across Cassandra versions or managed Cassandra services. Check your version and operational policies before applying them to a real cluster.

## 1. Authentication, Authorization, and Encryption Are Three Distinct Layers

| Protection Layer | Question Addressed | Example in Spring Data Cassandra |
| --- | --- | --- |
| **Authentication** | Who is the connecting client? | The Java Driver sends the username/password of the `orders_api` account. |
| **Authorization** | Which operations can that account perform on which resources? | `orders_api` can `SELECT` from the orders table but cannot `DROP TABLE`. |
| **Transport encryption (TLS)** | Are credentials and CQL data protected in transit? | The client establishes TLS to Cassandra's native transport port and verifies the server certificate. |

The three layers do not replace one another: **successful login does not mean permission to read every table**; password authentication does not automatically encrypt traffic; TLS protects the connection but does not create table access policies on its own.

A connection must also satisfy conditions outside RBAC, such as network, firewall, TLS handshake, datacenter name, coordinator availability, and cluster operational policies.

```mermaid
flowchart LR
    App[Spring Data Cassandra] --> Driver[Cassandra Java Driver]
    Driver --> TLS[TLS / Network]
    TLS --> AuthN[Authenticator: verify identity]
    AuthN --> AuthZ[Authorizer: check CQL permissions]
    AuthZ --> CQL[Coordinator processes CQL]
    CQL --> Replicas[Replicas]
```

If authentication succeeds but permissions are insufficient, the error occurs at the authorization check step. If the username/password is wrong, a valid session usually cannot be created from the start. This helps guide investigation instead of increasing timeouts or changing the consistency level when encountering a permission error.

## 2. Enabling Authentication and Authorization on the Cassandra Side

Self-managed Cassandra supports the following configuration properties in `cassandra.yaml`:

```yaml
# Illustrates only the configuration keys related to authentication/authorization.
authenticator: PasswordAuthenticator
authorizer: CassandraAuthorizer
role_manager: CassandraRoleManager
```

Meaning:

- `PasswordAuthenticator` requires clients to authenticate with a username/password managed by the role system.
- `CassandraAuthorizer` checks permissions on CQL resources, such as keyspaces, tables, and roles.
- `CassandraRoleManager` stores and manages roles, including login capability, superuser status, and role inheritance relationships.

The short class names above are common configuration values; depending on the version and distribution, some other options may vary. With managed Cassandra services, authentication mechanisms may be managed by the provider, and you might not be allowed to edit `cassandra.yaml` directly.

**Operational notes when enabling on a running cluster:**

1. Identify the current mechanism and migration plan. Switching from open access to `PasswordAuthenticator`/`CassandraAuthorizer` is a change that affects **every connecting application**, not just the Spring application under development.
2. Prepare administrative accounts, application roles, secret storage, uniform configuration rollout across nodes, and an access recovery plan.
3. Check the replication and availability of the internal `system_auth` keyspace. In a multi-node/multi-datacenter cluster, configuring replication too low for authentication data can create risks when a node fails. Changing replication must follow appropriate operational/repair procedures.
4. Test in an equivalent environment first. During deployment, follow a controlled node restart procedure and verify each step; config file changes typically do not apply automatically to already-running processes.
5. Verify connections with actual application accounts, including invalid login and denied permission cases; only then shift all traffic.

A fresh Cassandra cluster may come with a pre-initialized superuser account such as `cassandra` with default credentials depending on configuration/version. **Do not use default credentials in applications or keep default passwords in deployed environments**; change and safeguard administrative accounts through a separate procedure.

## 3. The Role Model and Least Privilege Principle

In Cassandra, a **role** can represent a login account or an inherited permission group. Key attributes:

| Attribute / Relationship | Meaning | How to Use |
| --- | --- | --- |
| `LOGIN = true` | The role can be used to log in, if a corresponding authentication mechanism is enabled. | Technical application accounts such as `orders_api`. |
| `LOGIN = false` | The role is not used for direct login. | Permission group roles such as `orders_readers`. |
| `SUPERUSER = true` | Broad administrative privileges, capable of bypassing normal authorization checks. | Only strictly managed operational accounts; never grant to applications. |
| `GRANT child_role TO login_role` | The login role inherits permissions from the granted role. | Assign a read-permission group to an application account. |
| CQL permissions on resources | Specify which objects can be read/written or managed. | Grant `SELECT` only on tables that need to be read; `MODIFY` when writes are needed. |

The **least privilege** principle means an application only has the permissions required to execute its expected queries. An account that reads data does not need permissions to alter schemas; a normal transaction-processing account does not need `AUTHORIZE`, `DROP`, `ALTER`, or `SUPERUSER`.

Commonly used CQL permissions:

| Permission | Main Effect | Risk When Granted Too Broadly |
| --- | --- | --- |
| `SELECT` | Read data on appropriate tables/objects. | Reading data outside the service's scope. |
| `MODIFY` | Perform data-modification operations such as `INSERT`, `UPDATE`, `DELETE`. | Can delete or alter data, not just append records. |
| `CREATE`, `ALTER`, `DROP` | Create, alter, or drop schema objects on appropriate resources. | The application can impact database structure. |
| `AUTHORIZE` | Grant or revoke applicable permissions on resources. | Allows expanding the privileges of other identities. |

The exact permission set and resource scope depend on the Cassandra version. In particular, `MODIFY` is **not** an append-only permission: if `MODIFY` is granted on a table, you cannot assume the role can only `INSERT` and cannot `DELETE`. If business rules require finer-grained restrictions, controls must be designed at the application, service, or data-architecture layer.

## 4. Example: Creating Roles and Granting Table-Level Permissions

Suppose an application has keyspace `orders_app`, and table `orders_by_customer` uses `customer_id` as the partition key and `created_at`, `order_id` as clustering keys. The business domain only needs to read order lists by customer and write order status in certain workflows.

**Prerequisites:** the keyspace and table have already been created by an account with schema administration privileges. Run role-management CQL using an administrative account in a controlled environment; do not put CQL containing passwords into public migrations, Git repositories, or application logs.

### Step 1: Create a Read-Permission Group Role

```sql
CREATE ROLE IF NOT EXISTS orders_readers
WITH LOGIN = false
AND SUPERUSER = false;

GRANT SELECT ON TABLE orders_app.orders_by_customer
TO orders_readers;
```

`orders_readers` is not a login account. This role merely represents the granted set of read permissions. If another readable table needs to be added, grant permission specifically on that table; **avoid** switching to `GRANT SELECT ON KEYSPACE orders_app` just to fix a missing-permission error, because keyspace-level permissions broaden the access scope.

### Step 2: Create an Application Account with Its Own Secret

```sql
-- Syntax illustration only. This placeholder value is NOT a usable password.
-- In practice, provisioning retrieves the password from a secret manager over a trusted channel.
CREATE ROLE IF NOT EXISTS orders_api
WITH PASSWORD = '<SECRET_FROM_SECURE_PROVISIONING>'
AND LOGIN = true
AND SUPERUSER = false;

GRANT orders_readers TO orders_api;
```

Running `GRANT orders_readers TO orders_api` lets the login role inherit read permissions from the group. When the set of readable tables changes, permissions can be managed centrally on `orders_readers` and applied to accounts inheriting this role.

If another service only reads data, create a **separate login role** and grant `orders_readers` to it; do not share the `orders_api` password across multiple systems. This lets you revoke or rotate secrets per service without affecting every client.

### Step 3: Grant Write Permissions Only as Needed

For example, if the `orders_api` service creates/updates orders:

```sql
GRANT MODIFY ON TABLE orders_app.orders_by_customer
TO orders_api;
```

After this command, the role can perform write operations covered by `MODIFY` across the **entire table**. If a service only needs to read, **omit the `MODIFY` grant completely**. If business logic only allows changing the `status` field, you cannot rely on a single `MODIFY` permission in Cassandra to restrict by column or statement type in general; input and write paths must be validated and controlled by the service.

### Step 4: Verify Effective Roles and Permissions

```sql
-- Run with an administrative account that has permission to view roles/permissions.
LIST ROLES;
LIST ROLES OF orders_api;
LIST ALL PERMISSIONS OF orders_api;
```

When evaluating the output, check both **direct permissions** and permissions inherited from granted roles. Then test logging in as `orders_api` itself and running a valid query, because reading `GRANT` output alone does not replace an end-to-end test.

## 5. Connecting Spring Boot with a Cassandra Role

Spring Data Cassandra applications typically use a `CqlSession` configured by Spring Boot and pass this session to repositories and `CassandraTemplate`. With Spring Boot 3.x, connection properties can be declared in `application.yml` as follows:

```yaml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: orders_app
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
```

In a real runtime environment:

- `CASSANDRA_USERNAME` can be `orders_api` or a dedicated service role.
- `CASSANDRA_PASSWORD` is supplied at runtime from a secret manager or the platform's secret management mechanism; do not write real values into `application.yml`, `.properties`, Docker images, or Git.
- `CASSANDRA_LOCAL_DC` must match the datacenter the driver uses to select appropriate nodes. Example names such as `dc1` or `datacenter1` are **not universal values for every cluster**.
- Connection configuration and role permissions are independent of entity mapping: `@Table`, `@PrimaryKey`, `@Column`, and `@UserDefinedType` map data, but **do not automatically grant Cassandra permissions**.
- TLS for the connection must be configured compatibly with the cluster in addition to username/password (see the next section).

When you have multiple profiles (`dev`, `test`, `prod`), use the **corresponding accounts and keyspaces**, avoiding giving lower-environment applications production secrets. A common mistake is tests passing with a local cluster's superuser while production uses a restricted role and gets denied for `SELECT` or schema-creation operations.

### Using the Java Driver Directly to Verify Connectivity

The example below demonstrates the essence of authentication at the driver layer. This is illustrative code for connection verification and **does not replace** the Spring-managed `CqlSession` in a real application:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.net.InetSocketAddress;
import java.util.Objects;
import java.util.UUID;

public final class CassandraAuthenticationSmokeTest {
    public static void main(String[] args) {
        String host = Objects.requireNonNull(System.getenv("CASSANDRA_HOST"));
        String dc = Objects.requireNonNull(System.getenv("CASSANDRA_LOCAL_DC"));
        String username = Objects.requireNonNull(System.getenv("CASSANDRA_USERNAME"));
        String password = Objects.requireNonNull(System.getenv("CASSANDRA_PASSWORD"));

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(host, 9042))
                .withLocalDatacenter(dc)
                .withKeyspace(CqlIdentifier.fromCql("orders_app"))
                .withAuthCredentials(username, password)
                // Appropriate TLS/truststore configuration must be added for real environments.
                .build()) {

            UUID customerId = UUID.fromString("2b06b38a-3d2c-4aad-93c2-95bd8bac960b");
            SimpleStatement query = SimpleStatement.builder("""
                    SELECT order_id, created_at, status
                    FROM orders_by_customer
                    WHERE customer_id = ?
                    """)
                .addPositionalValue(customerId)
                .setIdempotent(true)
                .build();

            Row row = session.execute(query).one();
            System.out.println(row == null ? "No sample order" : "Read access OK");
        }
    }
}
```

The query above assumes the `orders_by_customer` table has `customer_id` as its partition key. It uses **parameter binding** instead of concatenating user data into CQL strings. This approach avoids injecting input values directly into CQL syntax. When table/keyspace names must vary dynamically (identifiers cannot be bound as values), they must be restricted via an allowlist at the application layer.

The code snippet does not print the password to logs, but reading secrets via environment variables **does not automatically guarantee** secret safety if the environment allows reading process metadata or is misconfigured for logging. Prefer platform-supported secret sources, restrict read access, and enforce periodic rotation policies.

## 6. Protecting Credentials with TLS and Secret Management

`PasswordAuthenticator` verifies identity; if the driver connects without encryption, credentials and data in transit can be exposed depending on network/authentication configuration. In real deployments, use **client-to-node TLS** with proper server identity verification and trust policies.

Items to confirm with the Cassandra operations team:

| Component | Security Check |
| --- | --- |
| Cassandra native transport | Client port is open only to authorized application networks, not exposed unnecessarily. |
| `client_encryption_options` | The server supports/enforces TLS according to the running configuration/version. |
| Java Driver / Spring | Enable SSL/TLS, verify the certificate chain and server hostname appropriately; use a managed truststore/CA. |
| TLS mutual authentication (if used) | Manage client certificates and private keys separately; do not confuse with CQL role permissions. |
| Secrets | Retrieve username/password and key material from a secret manager with least-privilege access and auditing. |

**Do not** create an SSL context that trusts all certificates (`trust-all`), arbitrarily disable hostname verification, or commit a truststore containing private keys/passwords into a repository. Depending on the Spring Boot and Java Driver versions, TLS can be configured via properties or via a custom `CqlSessionBuilderCustomizer`/driver configuration. Check the integration mechanism for your **exact version** rather than copying SSL configs between projects.

Note also that TLS protects data **in transit**; role permissions restrict **CQL operations**; encryption at rest and backup access policies are complementary controls and are not automatically enabled when the two features above are enabled.

## 7. Separating Migration Permissions from Runtime Accounts

A common design mistake is granting `CREATE`, `ALTER`, and `DROP` to `orders_api` because a framework or schema initializer needs to create tables. This widens the blast radius of an incident from data to the entire database structure.

Recommended separation:

| Identity | Responsibility | Typical Permissions |
| --- | --- | --- |
| `orders_api` | Read/write data while serving requests | `SELECT`, `MODIFY` on only the required tables. |
| `orders_readonly` | Read-only reporting jobs | `SELECT` on approved tables. |
| `orders_migrator` | Run controlled DDL/migrations | Schema creation/modification permissions scoped to the target keyspace; used only in pipelines. |
| Operations admin | Manage roles, cluster policies, and incidents | Special administrative privileges, strictly audited. |

At runtime, the application uses only the runtime role; schema deployment pipelines run under a separate identity. If Spring Data Cassandra is configured to auto-create tables/UDTs during startup, clearly decide who owns the schema and disable runtime auto-schema modification when adopting this model. Never fix an `Unauthorized` error by granting superuser to the application.

A migration role also does not need default permissions across **every keyspace**. Check the syntax and scope of `CREATE`/`ALTER`/`DROP` permissions for your Cassandra version, and grant them on the narrowest resource supported for that pipeline.

## 8. Role Inheritance, Revoking Permissions, and Verification Principles

If a read-only service has been granted `orders_readers`, changing the group's permissions can affect multiple login roles. Before revoking or transferring permissions, identify all dependent roles.

For example, when an account no longer needs read access:

```sql
-- Revoke the read-role inheritance relationship from a specific account.
REVOKE orders_readers FROM orders_api;

-- If login with this role itself must be stopped:
ALTER ROLE orders_api WITH LOGIN = false;
```

When removing a permission from the entire group:

```sql
REVOKE SELECT ON TABLE orders_app.orders_by_customer
FROM orders_readers;
```

The two statements have different scopes: `REVOKE orders_readers FROM orders_api` only removes inheritance for **one account**, whereas `REVOKE SELECT ... FROM orders_readers` changes the permissions of **every role inheriting that group**. Review the impact on other services before using the second approach.

**Warning about immediacy:** Cassandra caches authentication/permissions/roles to reduce check overhead. When a change takes effect on each node or on open connections depends on cache settings and connection state. An already-authenticated session does not prove that a newly disabled role immediately loses all usability. During emergency incident response, coordinate permission revocation, connection termination, secret management, network policies, and verification using a **new connection** with timeouts matching operational requirements.

## 9. Changing Passwords and Rotating Accounts Safely

Passwords should not remain unchanged forever in deployment configs. Two common strategies exist:

**Changing the password on the same role:**

```sql
-- Syntax illustration only; real secrets are managed by provisioning.
ALTER ROLE orders_api
WITH PASSWORD = '<NEW_SECRET_FROM_SECURE_PROVISIONING>';
```

After changing the password, new connections must use the new secret. Already logged-in sessions might not be disconnected immediately, so you need a plan to refresh connection pools/sessions and test both new and old connections. Changing a password is not atomic across all application instances.

**Two-role rotation (suitable for multi-instance deployments):**

1. Create a new login role, such as `orders_api_v2`, with a new secret and minimum permissions equivalent to the old role.
2. Roll out application configuration using the new role in batches; verify authentication, required `SELECT`/`MODIFY` operations, errors, latency, and new connection state.
3. Confirm no instances/jobs still rely on the old role; disable login on the old role and revoke permissions after an appropriate transition window.
4. Ensure monitoring/auditing detects any connections still attempting the old role; then retire the old secret per policy.

This approach reduces the gap between when a role/password changes and when applications update their secrets, though it requires managing two identities clearly during the transition. If a change fails, the rollback plan must rely on still-authorized roles and secrets rather than restoring default passwords.

## 10. Cassandra RBAC Does Not Replace Business-Layer Authorization

Suppose a table stores data for multiple customers:

```sql
CREATE TABLE orders_app.orders_by_customer (
    tenant_id uuid,
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
);
```

The partition key `(tenant_id, customer_id)` enables efficient queries by tenant and customer, but a role with `SELECT` on the table can in principle query **any partition** in that table. Cassandra RBAC **does not automatically enforce tenant-based row-level security** as some other database systems do.

Therefore, the Spring application must:

- Derive `tenant_id` from authenticated and verified identity/claims, **never** directly trust an arbitrary `tenant_id` sent by the client.
- Enforce tenant boundaries in the service/query gateway before calling `Repository` or `CassandraTemplate`.
- Use parameter binding for values in CQL and validate inputs / allowed identifier lists.
- When stronger isolation is mandatory, consider separate keyspaces/roles or isolation mechanisms suited to system requirements, evaluating operational overhead and schema count.

`@PrimaryKey`, `@PartitionKey`, and query-driven table design ensure **efficient storage/querying**; they do not replace end-user authentication or per-business-object authorization.

## 11. Diagnosing Login and Permission Errors

When an application cannot access Cassandra, first determine whether the error lies in **network/TLS**, **authentication**, **authorization**, or **schema/CQL**. These are distinct root-cause categories.

| Symptom | Common Causes | How to Check |
| --- | --- | --- |
| Connection refused or TLS handshake fails | Port/firewall, invalid CA or certificate, server does not support the TLS protocol used by client | Check network, native transport, certificates, and client/server TLS logs. |
| Authentication error or invalid credentials message | Wrong username/password; role has `LOGIN=false`; unexpected auth configuration | Verify secret and role with a new connection; avoid printing passwords to logs. |
| Authorization/permission error on `SELECT` | Missing `SELECT` permission on the table or incorrect role inheritance | Check `LIST ROLES OF ...`, `LIST ALL PERMISSIONS OF ...` as admin and test logging in with the application role. |
| Application can read but writes are denied | Role only has `SELECT`, missing `MODIFY` | Verify whether the business logic truly needs writes; grant `MODIFY` only on required tables. |
| Spring startup fails on `CREATE TABLE`/`CREATE TYPE` | Runtime role lacks DDL permissions, or schema has not been created by migrations | Check schema ownership; separate migrations from application startup. |
| Connects successfully but queries fail after deploy | Table/UDT does not exist, wrong keyspace name, query does not match primary key | Check schema and CQL; do not assume every query failure is a permission issue. |
| After revoking permissions, some requests still succeed | Role/permission caches and already-authenticated sessions | Check cache settings, TTL, new connections, and session termination plan. |
| Works locally, fails in production | Local has auth disabled, overly broad role, or different TLS/namespace | Make test configs match prod for auth/role/SSL settings. |

Specific exceptions and messages depend on the Java Driver and Spring versions. Driver 4.x may wrap multiple connection errors in `AllNodesFailedException`; inspect per-node causes (and root cause details) rather than concluding that every node is actually down. Do not send full connection strings or secrets to logging systems while investigating.

### Workflow for Handling a Missing-Permission Error

1. Identify the `operation`, keyspace, table, CQL shape, and Cassandra identity that the **active session is using**; the role in a planned config file is not necessarily the one loaded by the process.
2. Distinguish whether the error occurs at login or during CQL execution. Timeout/naming/consistency errors do not automatically mean permission issues.
3. Inspect the role's direct and inherited permissions, then re-test using the **actual application account** in a test environment.
4. Grant only the narrowest additional permission needed; re-test both operations that should succeed and operations that should be blocked.
5. Record the change in configuration/infra/migration pipelines and audit trails; avoid untracked manual edits that cause drift across environments.

## 12. Security Testing with Spring Data Cassandra

Unit tests mocking repositories can verify service logic, but they do not prove that the Cassandra role actually has the right permissions. The following checks require a **Cassandra test instance with authentication and authorization enabled**, such as a dedicated test cluster or properly configured Testcontainers.

| Test Case | Expected Behavior |
| --- | --- |
| Log in as `orders_api` and read an allowed table | Connection succeeds; `SELECT` returns expected results from fixtures. |
| Log in with a wrong password | Authentication is rejected; data cannot be accessed. |
| Log in with a `LOGIN=false` role | Cannot use the permission-group role to log in directly. |
| Read-only account attempts `INSERT`/`UPDATE`/`DELETE` | Rejected due to missing `MODIFY`. |
| Runtime role attempts `CREATE TABLE` or `DROP TABLE` on test | Rejected due to missing DDL permissions (executed on a test keyspace). |
| Reporting account queries an ungranted table | `SELECT` is rejected even if the table name is known. |
| Role inherits `orders_readers`, then inheritance is revoked | Effective permissions change as expected after cache/system synchronization. |
| Spring `Repository`/`CassandraTemplate` with runtime role | Entity mapping, partition-key queries, and CRUD operate strictly within actual permissions. |

Note: A default Cassandra container in a test environment may allow access **without authentication enabled**. If tests still pass with a dummy password and no `PasswordAuthenticator` configuration, that is not evidence the system tested authentication. Initialize schemas and roles using a **separate admin session**, then run assertions using the application role's session. Do not use the admin session as a substitute for authorization test results.

For permission revocation and password rotation tests, create a **new connection** after changes and account for caching and propagation; do not rely solely on a fixed `Thread.sleep(...)` to determine pass/fail. Tests must use dedicated keyspaces/accounts to avoid touching permissions serving real traffic.

## 13. Auditing, Observability, and Role Operations

For long-term operations, you must not only ensure initial configuration is correct, but also detect anomalous changes:

- Record **who** created/modified/deleted roles, granted/revoked permissions, and **when**, using audit mechanisms appropriate for your Cassandra/distribution and infrastructure platform.
- Monitor authentication failures, authorization failures, TLS connection errors, and anomalies after every deployment or rotation.
- Restrict access to logs, metrics, secret managers, and backups; prevent log readers from extracting passwords or reusable tokens.
- Periodically reconcile login roles and effective permissions against active services, removing unused roles via a dependency-checked process.
- Monitor `system_auth` as a critical cluster component, especially replication, node availability, and cache impact during permission changes.

**Do not assume every Cassandra version provides identical audit logging.** Audit logging capabilities depend on the version and distribution; where strict compliance auditing is required, verify actual feature support and retention. Diagnostic logs should record the operation name, error type, and correlation ID—**never** full passwords, private keys, or CQL containing literal secrets.

## 14. Pre-Production Checklist

- [ ] Cluster enables authentication and authorization per policy, with uniform configuration and a node-failure operations plan.
- [ ] Default administrative credentials have been rotated/secured; applications never use superuser.
- [ ] Each service/environment has its own login role with `SUPERUSER = false` and permissions limited to required tables only.
- [ ] `LOGIN = false` group roles are used to reuse permissions where appropriate; role inheritance has been verified.
- [ ] Runtime roles do not have `CREATE`/`ALTER`/`DROP`/`AUTHORIZE`; migrations use a separate identity.
- [ ] `spring.cassandra.username/password` are sourced from a managed secret store, never committed to Git, images, logs, or public configs.
- [ ] Java Driver connections use proper TLS/trust configuration; native transport is open only to authorized networks.
- [ ] Tenant/ownership checks are enforced at the application layer; partition keys and table-level roles are not treated as row-level authorization.
- [ ] Integration tests cover both allow and deny cases, including wrong password, missing `SELECT`, missing `MODIFY`, and missing DDL permissions.
- [ ] Procedures exist for password/role rotation, verifying new sessions, revoking old roles, and accounting for cache/propagation.
- [ ] Auditing for role/permission changes and monitoring for auth/authz failures are in place without exposing secrets.

**Remember:** securing Spring Data Cassandra connections starts with **proper identity authentication**, continues with **least-privilege permissions on CQL resources**, and is reinforced by **TLS, secret management, real permission testing, and role operational procedures**. `Repository` and `CassandraTemplate` only use the permissions of the configured session; they do not replace Cassandra RBAC policies or application-level tenant authorization.
