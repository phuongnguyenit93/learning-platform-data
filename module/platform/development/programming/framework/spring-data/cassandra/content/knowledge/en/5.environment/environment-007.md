# Application Accounts, Access Privileges, and Credentials in Spring Data Cassandra

When connecting **Spring Data Cassandra** to Apache Cassandra, the application must know **which identity it logs in as**, **which CQL operations it is allowed to execute**, and **how credentials are protected**. These three issues belong to environment configuration and access security, yet directly affect entity mapping, `CassandraRepository`, `CassandraTemplate`, pagination, and partition-key queries.

This lesson in the **Environment** chapter explains how to organize dedicated application accounts, grant least-privilege permissions, pass credentials into Spring Boot, configure encrypted connections, verify permissions, troubleshoot errors, and rotate secrets. Examples use self-managed Apache Cassandra with password authentication; if you use a managed Cassandra service, identity mechanisms or integration syntax may differ.

## 1. Distinguishing Authentication, Authorization, and Encryption

| Mechanism | Question Addressed | Example in Cassandra |
| --- | --- | --- |
| **Authentication** | Who does this connection represent? | The driver sends username/password of a role with `LOGIN = true`; `PasswordAuthenticator` verifies it. |
| **Authorization** | What is the authenticated identity allowed to do? | `CassandraAuthorizer` permits/denies `SELECT`, `MODIFY` on a table. |
| **Encryption in transit** | Can network traffic be read or tampered with? | TLS protects the native CQL connection between the app and Cassandra nodes. |

Logging in successfully does **not** mean the account is permitted to read all tables. Conversely, a correct GRANT setup is useless if the application cannot authenticate against the node. And even with authentication enabled, sending passwords over an unencrypted connection exposes secrets on the wire.

```mermaid
flowchart LR
    A["Spring Data Cassandra"] --> D["Java driver"]
    D -->|"CQL connection, TLS"| N["Cassandra node"]
    N --> B{"Authentication"}
    B -->|"Invalid identity"| X["Connection rejected"]
    B -->|"Valid"| C{"Authorization for CQL statement"}
    C -->|"Insufficient permissions"| U["Unauthorized"]
    C -->|"Authorized"| Q["Execute query on replicas"]
```

This diagram simplifies the flow: the node accepting the connection acts as the coordinator for the request; Cassandra still coordinates with replicas according to topology and consistency level. Permissions do not alter partition or replica selection mechanisms.

## 2. Roles and Application Accounts in Cassandra

In Cassandra using the standard role manager, a **role** is the object used to attach login capability, privileges, and role inheritance relationships. A role can have:

- `LOGIN = true`: represents an identity an application or human can use to log in, when a suitable authenticator is configured.
- `LOGIN = false`: used as a **permission group** granted to other login-enabled roles.
- `SUPERUSER = true`: holds broad administrative privileges. Normal application accounts must use `SUPERUSER = false`.

**Do not share an admin account for applications.** In development or tutorials, learners sometimes connect with an admin account for convenience. In reality, an application bug or leaked secret can give attackers power to alter schemas, read unrelated data, or modify other users' permissions.

One way to separate roles:

| Role | Responsibility | Suggested Privilege Scope |
| --- | --- | --- |
| `cassandra_admin` (illustrative name) | Operate cluster and grant permissions | Appropriate admin privileges; used strictly via admin workflows. |
| `schema_migrator` | Run controlled migrations | `CREATE`/`ALTER`/`DROP` on needed resources per workflow; not used for normal traffic. |
| `orders_api` | Query order data from REST API | `SELECT` only on the read table(s). |
| `orders_worker` | Handle background order updates | `SELECT`, `MODIFY` only on the required table(s). |
| `orders_read_access` | Shared permission group | No LOGIN; holds read privileges on order tables. |

Roles are a **cluster-wide** concept under standard role management, while data permissions can be scoped to specific keyspaces/tables. Role names should reflect service and environment, e.g., `orders_api_prod`; do not reuse the same password across environments.

## 3. Enabling Authentication and Authorization on the Cassandra Side

A self-managed Cassandra installation may default to allowing connections without authentication or authorization. Thus, simply adding username/password to Spring Boot **does not enable security on the server**.

Example key settings in `cassandra.yaml` (illustrative; check version and rollout procedure before deploying):

```yaml
# Authentication: verify username/password
authenticator: PasswordAuthenticator

# Authorization: check GRANT/REVOKE on resources
authorizer: CassandraAuthorizer

# Standard role management
role_manager: CassandraRoleManager
```

Meaning:

- `PasswordAuthenticator` validates credentials supplied by CQL clients.
- `CassandraAuthorizer` enforces privileges on Cassandra resources via GRANT/REVOKE.
- `CassandraRoleManager` stores and manages roles; supports `CREATE ROLE`, `ALTER ROLE`, and `GRANT role`.

These settings must be configured **consistently across nodes** following the cluster version's operations guide. Enabling authentication/authorization on a live cluster requires planning admin identity bootstrapping, updating clients, testing, and rollback readiness; enabling one side before clients are ready can cause service outages.

### Protecting Authentication Data in `system_auth`

With standard authenticators/roles, Cassandra stores security metadata in the **`system_auth`** system keyspace. When a cluster spans multiple nodes or datacenters, design a fault-tolerant **replication strategy** for this keyspace. Relying on a single replica can turn one failed node into login/authorization failures for many services.

Example for a DC genuinely having at least three suitable nodes and DC name `dc1`:

```sql
-- Administrator example only; verify actual topology.
ALTER KEYSPACE system_auth
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

After changing replication, run the appropriate data/repair process so new replicas receive `system_auth` data, and verify authentication across multiple nodes. If there are multiple DCs, configure the right replica count for each DC. **Do not copy this example to a production cluster without checking topology, version, and maintenance plans.**

## 4. Granting Least-Privilege Permissions with CQL

Suppose keyspace `commerce` and table `orders_by_customer` already exist:

```sql
CREATE TABLE commerce.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

With an access pattern keyed by `customer_id`, an API reading orders only needs `SELECT` on the table; a worker updating statuses needs `MODIFY`. Granting permissions **does not** make queries missing the partition key valid or faster.

### 4.1. Using a Non-Login Role to Group Read Privileges

```sql
-- Run by an admin account with permissions to create roles and grant privileges.
CREATE ROLE orders_read_access
WITH LOGIN = false
AND SUPERUSER = false;

GRANT SELECT ON TABLE commerce.orders_by_customer
TO orders_read_access;

-- Create application identity. Password value below is a placeholder only!
CREATE ROLE orders_api
WITH PASSWORD = '<inject-strong-secret-during-provisioning>'
AND LOGIN = true
AND SUPERUSER = false;

-- orders_api inherits SELECT privileges from the group role.
GRANT orders_read_access TO orders_api;
```

This syntax illustrates the role-creation workflow. **Do not write real passwords into repositories, committed SQL migrations, chats, logs, or shell history.** In real operations, provisioning tools pull secrets from a secure vault and avoid logging them.

The `orders_api` role can execute:

```sql
SELECT created_at, order_id, status
FROM commerce.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;
```

However, with only the privileges above, this role **cannot execute** `INSERT`, `UPDATE`, or `DELETE` on the table.

### 4.2. Role for a Process with Write Access

```sql
CREATE ROLE orders_worker
WITH PASSWORD = '<inject-different-strong-secret>'
AND LOGIN = true
AND SUPERUSER = false;

-- Worker needs read access to decide updates and write status.
GRANT SELECT ON TABLE commerce.orders_by_customer TO orders_worker;
GRANT MODIFY ON TABLE commerce.orders_by_customer TO orders_worker;
```

Cassandra uses **`MODIFY`** for `INSERT`, `UPDATE`, and `DELETE`; this privilege covers multiple write operations, so scope it to the exact table. If a worker only writes without needing reads, do not grant `SELECT` mechanically.

### 4.3. Inspecting and Adjusting Privileges

```sql
-- Executed with an admin account permitted to inspect roles and permissions.
LIST ROLES OF orders_api;
LIST ALL PERMISSIONS OF orders_api;

-- When revoking a direct privilege from a role:
REVOKE MODIFY ON TABLE commerce.orders_by_customer FROM orders_worker;
```

The `REVOKE` command only illustrates revocation; running it will prevent the worker in this example from writing to the table. When auditing effective permissions, account for **inherited roles**, direct grants, and higher-level grants such as keyspace-wide permissions.

| Permission | Typical Application | Caution |
| --- | --- | --- |
| `SELECT` | Read data in the granted keyspace/table. | No automatic row-level filtering by `tenant_id`. |
| `MODIFY` | Insert, update, delete data in granted scope. | Does not distinguish "INSERT-only" vs. "DELETE-only" at this permission level. |
| `CREATE`, `ALTER`, `DROP` | Manage schemas and corresponding resources. | For migrations/admins; scope depends on resource type. |
| `AUTHORIZE` | Grant/revoke permissions on authorized resources. | Never grant to ordinary application accounts. |

**Grant at table level or keyspace level?** If an application only reads one table, `GRANT SELECT ON TABLE ...` narrows scope much better. `GRANT SELECT ON KEYSPACE commerce ...` grants broader access across tables in that keyspace, including future tables as schemas evolve. Review future schemas before choosing broad grants.

### 4.4. Cassandra Authorization Does Not Replace Business Authorization

If a table stores orders for thousands of customers and role `orders_api` has `SELECT` on the table, Cassandra does not automatically know that an HTTP request from customer A should only read customer A's partition. Ownership/tenant checks belong in the application layer or an appropriate data-isolation architecture.

For example, the application must authenticate the HTTP user, verify the requested `customer_id` belongs to that user, and only then invoke the repository. **A partition key is a data-routing mechanism, not a per-customer authorization boundary.**

## 5. Configuring Credentials in Spring Boot

Spring Data Cassandra relies on the **Java driver** to create and manage CQL sessions. Once authenticated, `CassandraRepository`, `CassandraTemplate`, and CQL queries run with the permissions of the connected identity.

Example `application.yml` for **Spring Boot 3.x**:

```yaml
spring:
  cassandra:
    contact-points: 10.10.0.11:9042,10.10.0.12:9042
    local-datacenter: dc1
    keyspace-name: commerce
    username: ${CASSANDRA_APP_USERNAME}
    password: ${CASSANDRA_APP_PASSWORD}
```

- `contact-points`: initial endpoints for the driver to discover the cluster, not necessarily the full node list.
- `local-datacenter`: exact logical DC name matching Cassandra topology; tells the driver which DC to prefer.
- `keyspace-name`: default keyspace for the session; table/keyspace privileges must still be granted on the server.
- `username` and `password`: read from environment variables injected by the deployment system, avoiding placing secrets in source code.

Example runtime environment for the application:

```text
CASSANDRA_APP_USERNAME=orders_api
CASSANDRA_APP_PASSWORD=<secret supplied securely at runtime>
```

The password line only illustrates the **variable name**, not a usable value. Real environments should obtain secrets from a secret manager, orchestrator, or organizational secret injection mechanism. Restrict who can read process environment variables and runtime configuration; prevent secrets from appearing in logs, crash reports, or diagnostic endpoints.

**Avoid hardcoding directly like this:**

```yaml
# Do not use this approach in committed configuration:
spring:
  cassandra:
    username: orders_api
    password: my-real-password
```

Having `application.yml` reference variables does not by itself guarantee secrets stay protected: you must manage secret-vault access controls, CI/CD pipelines, runtime secret injection, and logging policies.

### Example Repository Running Under an Application Role

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository extends CassandraRepository<Order, OrderKey> {

    @Query("SELECT * FROM orders_by_customer WHERE customer_id = ?0 LIMIT 20")
    List<Order> findRecentOrders(UUID customerId);
}
```

This example assumes an `Order` entity and `OrderKey` class matching the schema already exist; `OrderRepository` only illustrates the access path. Calling `findRecentOrders` executes `SELECT` using the `orders_api` identity from configuration. If the role lacks `SELECT`, Cassandra rejects the query even if entity mapping is valid.

Conversely, if the application calls `save(order)` while the role only has `SELECT`, the write is rejected for lacking `MODIFY`. Do not react by turning the application account into a superuser; verify whether the business flow truly needs writes, then grant the specific table privilege to the proper role.

## 6. Securing Connections with TLS

Username/password authentication does not encrypt CQL traffic. Beyond isolated developer machines, protect **client-to-node** connections with TLS, and verify server identity using appropriate truststores/certificates.

On the Cassandra side, an illustrative configuration in `cassandra.yaml`:

```yaml
client_encryption_options:
    enabled: true
    optional: false
    # Configure keystore and certificates per Cassandra version.
```

On the Spring Boot/Java driver side, enable TLS and configure trust material according to your framework/driver version. On some Spring Boot 3.x setups you can declare:

```yaml
spring:
  cassandra:
    ssl:
      enabled: true
```

Enabling TLS on the client is **not enough** if the server does not support TLS, certificates are untrusted, or certificate hostnames fail server verification policies. Real systems may require SSL bundles, truststores, or custom driver settings for mutual TLS. Never disable certificate verification as a "quick fix" for handshake errors in production.

Distinguish **client-to-node TLS** from **node-to-node encryption**: the latter protects internal traffic between Cassandra nodes and is configured separately. Managed Cassandra services may also require provider-specific connection mechanisms.

## 7. Lifecycle of Passwords and Application Roles

Security does not end at `CREATE ROLE`. A long-lived application role should have an operational lifecycle:

1. **Provisioning:** create a separate account per service/environment with `LOGIN = true`, `SUPERUSER = false`; grant only required permissions.
2. **Secret distribution:** store in a secret manager; restrict who/what can read it, and never transmit via public config files or logs.
3. **Deployment:** inject secrets at runtime and ensure TLS is active; monitor authentication errors after release.
4. **Rotation:** generate a new secret and update applications in a controlled manner; keep in mind existing connection pools/sessions may remain active.
5. **Revocation:** strip privileges or disable the old role once certain no clients remain on it; re-verify connections and audits.

For systems that must avoid downtime during credential rotation, you can use **two temporary equivalent identities** (e.g., `orders_api_v1` and `orders_api_v2`): create the new role, assign identical permissions, roll instances over to the new secret, verify healthy operation, and only then disable the old role. This allows rollback during the transition window, at the cost of temporarily tracking two identities.

If you merely change the password in place via `ALTER ROLE ... WITH PASSWORD ...`, new connections immediately require the new secret while some existing pools still hold old sessions; errors can occur when applications open fresh connections. Pick a strategy suited to your rollout capabilities and driver session management.

If a secret exposure is detected, **rotate or revoke immediately** per incident response procedures, assess the role's permission blast radius, and audit related logs. Removing a secret from Git HEAD does not remove it from Git history or places it was already copied.

## 8. Troubleshooting Common Deployment Errors

| Symptom | Possible Cause | How to Verify / Fix |
| --- | --- | --- |
| Connection fails due to authentication | Wrong username/password, role lacks LOGIN, secret not injected, unexpected server config. | Check variable names, role privileges, driver error messages, and cluster authenticator; never print passwords to logs. |
| `Unauthorized` when calling repository | Role logs in, but lacks `SELECT`/`MODIFY` on table, or inherited role grant is missing. | Run `LIST ALL PERMISSIONS OF <role>` via admin account; compare actual CQL against GRANTs. |
| TLS handshake fails | Server/client TLS mismatch, expired certificate, wrong truststore, hostname verification failure. | Inspect handshake logs, certificate chain, and endpoint; do not disable certificate verification. |
| Migration fails while API reads fine | API role has data permissions only, lacking schema creation/alter permissions. | Run migrations under a separate identity with appropriately scoped schema privileges; do not elevate the API role. |
| Only a few nodes fail authentication unpredictably | Inconsistent authenticator/authorizer configs, `system_auth` issues, or metadata cache. | Check config uniformity, node status, and `system_auth` replication/repair. |
| Intermittent errors right after secret rotation | Some instances still use the old secret or pools open new connections at staggered times. | Audit instance rollout, rotation timing, and session states; finish rollout before revoking old role. |
| Able to read another tenant's orders | App lacks business authorization check on `customer_id`. | Enforce authorization at API/service layer; do not mistake Cassandra's `SELECT` privilege for row-level security. |

When diagnosing, always separate three layers:

```mermaid
flowchart TB
    A{"TLS connection established?"}
    A -->|No| B["Check network, port 9042, certificates"]
    A -->|Yes| C{"Authentication succeeded?"}
    C -->|No| D["Check role, secret, authenticator"]
    C -->|Yes| E{"CQL authorized?"}
    E -->|No| F["Check resource and GRANT/role hierarchy"]
    E -->|Yes| G["Check schema, partition key, CL, timeout"]
```

A query error from a missing partition key can still happen when the account has full permissions; a slow query at `LOCAL_QUORUM` is not necessarily an authentication issue either. Read the exact error type and request context before altering permission settings.

## 9. Scenario-Based Practice

**Context:** An e-commerce application has two components: a REST API that only reads recent orders by `customer_id`, and a worker that updates order statuses. Both connect to the same `commerce` keyspace using Spring Data Cassandra, but have independent deployment lifecycles.

**Recommended Design:**

- The REST API uses `orders_api` inheriting from `orders_read_access` with only `SELECT` on `orders_by_customer`.
- The worker uses `orders_worker` with `SELECT` (if checking status first) and `MODIFY` on that exact table.
- The migration pipeline uses a separate role with sufficient permissions to manage schemas within its assigned scope.
- Each role has its own secret injected from a secret manager; the driver connects to the right local DC over TLS.
- The application validates user/tenant ownership before calling the repository, since Cassandra does not restrict `SELECT` per `customer_id`.

**Self-Check Exercises:**

1. Why shouldn't a superuser role be used for `CassandraRepository` in a production application?
2. When `orders_api` can read orders yet `save()` fails with `Unauthorized`, which permission should you inspect?
3. If `username`/`password` are set in `application.yml` while the server runs `AllowAllAuthenticator` and `AllowAllAuthorizer`, do you have real access control yet?
4. Why doesn't `GRANT SELECT ON TABLE commerce.orders_by_customer` automatically prevent user A from requesting user B's partition?
5. During password rotation, why must you account for instances/pools opening connections at different times?
6. Why must you secure connections with TLS even though Cassandra authenticates username/password?

**Suggested Answers:** (1) Limits blast radius if the app or secret is compromised. (2) `MODIFY` on the target table. (3) No: the server must enable an appropriate identity authenticator and authorizer. (4) This GRANT applies at table scope, while per-customer access belongs to business authorization checks. (5) New connections use credentials at initialization time, requiring a controlled cutover. (6) Authentication verifies identity but does not encrypt data or credentials in transit.

**Remember:** With **Spring Data Cassandra**, identity and access control are enforced by Cassandra and the Java driver. Application configuration must supply secrets safely, use TLS, apply least-privilege grants on the right tables, keep migration accounts separate, and always enforce business authorization before querying a user's partition.
