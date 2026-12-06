# Database Integration with Dynamic Credentials

## 1. Why Should Applications Use Dynamic Credentials?

A Spring Boot application typically needs a `username` and `password` to connect to PostgreSQL, MySQL, or another database. Using the same static account for months means password leaks from environment variables, CI/CD configs, logs, or backups can grant long-lived access. Rotating a shared password is also difficult because multiple services, pods, and connection pools must be updated in sync.

**HashiCorp Vault Database secrets engine** lets a workload **request dynamically generated database credentials**. Vault communicates with the database through a plugin, creates or manages an account according to a configured role, and returns `username`/`password` alongside a time-bounded **lease**. The application uses those credentials to open connections; Vault can renew the lease when permitted and revokes the credentials upon expiration or an explicit revoke request.

In the **Spring Vault (SPRING_VAULT)** module, Java accesses Vault via `VaultTemplate`/`VaultOperations`, authenticating with a workload identity and minimal policies. When integrating with Spring Boot, you must understand both sides: **fetching and managing leases in Vault** and **managing the JDBC connection pool lifecycle in the application**.

This lesson belongs to the **Application Integration** chapter on **Database Integration with Dynamic Credentials**. Objectives:

- Distinguish Database dynamic credentials from KV secrets holding static passwords.
- Configure database connection concepts, database roles, TTLs, and policies.
- Fetch `database/creds/<role>` from Spring Vault or integrate via Spring Cloud Vault.
- Distinguish the lifecycles of **Vault auth tokens**, **database credential leases**, and **JDBC connections**.
- Handle issuance, renewal, expiration, revocation, and pool switching when credentials change.
- Design error handling, metrics, integration tests, and operational recovery procedures.

## 2. Architecture and Components

### 2.1. Vault Does Not Proxy Application Database Queries

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Spring Boot / Spring Vault
    participant Vault as Vault Database engine
    participant DB as PostgreSQL
    App->>Vault: GET database/creds/orders-readonly
    Note over App,Vault: TLS + workload Vault token
    Vault->>DB: Create temporary account + grant privileges
    DB-->>Vault: Account created
    Vault-->>App: username, password, lease_id, TTL
    App->>DB: JDBC/TLS login with temporary credentials
    DB-->>App: Valid connection
    Note over App,DB: Hikari pool holds established connections
    App->>Vault: Renew lease before expiry if allowed
    Vault-->>App: Updated lease duration (if renewal succeeds)
    Note over Vault,DB: Expiry/revoke: Vault executes plugin revocation logic
~~~

The application still sends SQL over JDBC as usual; Vault **does not** sit in the middle of every query. Vault governs **credential issuance**, manages leases, and executes database revocation logic. Therefore, post-connection query latency depends primarily on the database, driver, SQL, and pool—not on calling Vault for each statement.

### 2.2. Three Distinct Lifecycles

| Component | Example | What does it govern? | Where is it managed? |
| --- | --- | --- | --- |
| **Vault authentication token** | Kubernetes/JWT/AppRole login | Whether the workload may call Vault APIs | Spring Vault session and auth method |
| **Dynamic credential lease** | `database/creds/orders-readonly/…`, 15m TTL | How long DB credentials stay valid and whether they can renew/revoke | Vault Database engine and lease lifecycle |
| **JDBC connection / pool** | PostgreSQL connections in HikariCP | Existing connections, reuse lifetime, which credentials open new connections | JDBC driver / HikariCP / application |

For example, a service's Vault token might have a 1-hour TTL while its database credentials have a 15-minute TTL. Token expiration **does not automatically close existing JDBC connections**; conversely, revoked credentials can cause new connections to fail even while the auth token stays valid. Depending on the database and revocation statements, already-open sessions may keep running or be terminated—test against your target database engine.

**KV secrets engine** stores pre-existing passwords, optionally versioned (KV v2); re-reading KV does not create a new database user. **Database dynamic secrets** generate/register credentials per database role and lease; `lease_id` is a key identifier for renewal and revocation.

## 3. Setting Up the Database Secrets Engine and Roles

The examples below use PostgreSQL and illustrative names:

- Mount: `database`
- Vault database connection: `orders-postgres`
- Dynamic role: `orders-readonly`
- Table the app may read: `public.orders`
- Workload: `orders-api`

**Only infrastructure/database administrators** provision the engine and plugin. The application does not need permissions to create or modify database roles. DB admin credentials used by the plugin must be delivered through secure channels—never in source code, tutorial examples, or CI logs.

### 3.1. Enabling the Engine and Declaring the Connection

~~~bash
# Administrator: enable the engine at mount "database" (only if not yet enabled).
vault secrets enable -path=database database

# Inspect pre-configured config and roles paths.
vault list database/config
vault list database/roles
~~~

For Vault to create PostgreSQL accounts, an administrator configures the database connection at `database/config/orders-postgres` with the right plugin, connection URL, an admin account authorized to create/revoke users, and `allowed_roles`. Example payload structure (the password is supplied via secure provisioning mechanisms at deploy time, **never hard-coded into this command**):

~~~text
POST /v1/database/config/orders-postgres
  plugin_name:    postgresql-database-plugin
  allowed_roles:  orders-readonly
  connection_url: postgresql://{{username}}:{{password}}@db.internal:5432/orders?sslmode=verify-full
  username:       <VAULT_DB_ADMIN_USER>
  password:       <PROVIDED_SECURELY_AT_PROVISIONING>
~~~

The Vault Database plugin uses the admin account to connect directly to PostgreSQL and create users with configured privileges. The snippet above illustrates the API shape; **configure TLS/CA trust for PostgreSQL and secure password delivery** in real provisioning.

### 3.2. Database Role and Privilege Statements

Database role `orders-readonly` defines *how Vault creates credentials* and *what SQL privileges the new user receives*. Example PostgreSQL `creation_statements`:

~~~sql
-- Template rendered by the Vault PostgreSQL plugin when issuing credentials.
-- {{...}} placeholders belong to the plugin, not Java variables.
CREATE ROLE "{{name}}" WITH LOGIN PASSWORD '{{password}}'
    VALID UNTIL '{{expiration}}';
GRANT CONNECT ON DATABASE orders TO "{{name}}";
GRANT USAGE ON SCHEMA public TO "{{name}}";
GRANT SELECT ON TABLE public.orders TO "{{name}}";
~~~

Configuring the database role (CLI shape; SQL path read from an admin-controlled provisioning file):

~~~bash
vault write database/roles/orders-readonly \
  db_name=orders-postgres \
  creation_statements=@orders-readonly.sql \
  default_ttl=15m \
  max_ttl=1h
~~~

This example targets a test setup supporting file arguments. Verify user-creation syntax, identifier quoting, schema/table grants, and revocation statements against your PostgreSQL and Vault versions. PostgreSQL also requires handling privileges and owned objects when dropping roles; test revocation before deploying to production.

**Principle of least privilege:** a read-only role does not need `INSERT`, `UPDATE`, `DELETE`, `CREATE`, database admin rights, or access to every schema. For write APIs, define a separate database role with explicit grants.

### 3.3. Vault Policy for the Workload

The workload only needs to read credentials for its role:

~~~hcl
# orders-api-database.hcl
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}
~~~

An administrator writes the policy:

~~~bash
vault policy write orders-api-database orders-api-database.hcl
~~~

The `read` capability on `database/creds/orders-readonly` authorizes requesting **new credentials**, not reading a shared static account. Never grant `database/config/*`, `database/roles/*`, `sys/mounts/*`, or root tokens to a service. If the application must actively renew or revoke leases, grant policies on the corresponding lease endpoints **narrowly and audit separately**—avoid wildcards covering all leases.

## 4. Issuing Dynamic Credentials via Vault CLI and HTTP API

### 4.1. Fetching Credentials

~~~bash
# Run only in a test environment with a valid token.
vault read database/creds/orders-readonly
~~~

Vault returns values like the following (illustrative placeholders):

~~~text
Key                Value
---                -----
lease_id           database/creds/orders-readonly/abcd...
lease_duration     15m
lease_renewable    true
username           v-orders-ro-xyz
password           <SECRET>
~~~

The corresponding HTTP API is `GET /v1/database/creds/orders-readonly`. The JSON response typically looks like:

~~~json
{
  "lease_id": "database/creds/orders-readonly/abcd...",
  "renewable": true,
  "lease_duration": 900,
  "data": {
    "username": "v-orders-ro-xyz",
    "password": "<REDACTED_PASSWORD>"
  }
}
~~~

**Note:** reading this endpoint a second time issues **different** credentials, a new lease, and a new DB user. Do not treat it as `getCurrentPassword()` returning the same value. Your code must track the exact lease of the account currently used by the pool.

### 4.2. Using the Credentials

A Java application receives username/password from Spring Vault and configures a TLS-enabled JDBC `DataSource`:

~~~text
Vault: database/creds/orders-readonly
          |
          v
username + password + lease metadata
          |
          v
Spring DataSource / HikariCP
          |
          v
JDBC connections -> PostgreSQL
~~~

If the pool reads credentials only once at startup, it keeps using those same credentials whenever it opens additional connections. Once the lease expires and Vault revokes the user, opening new connections fails. Thus **configuring a datasource once does not mean the system rotates credentials automatically**.

## 5. Reading Credentials with Spring Vault

Spring Vault offers `VaultOperations` for API calls, implemented by `VaultTemplate`. The Java 17+ example below reads the database endpoint and retains lease metadata.

### 5.1. Safe Data Structure

~~~java
package com.example.orders.security;

public record LeasedDbCredentials(
        String username,
        String password,
        String leaseId,
        long leaseSeconds,
        boolean renewable) {}
~~~

In production, never let this record get logged via `toString()`, JSON serialization, or debug/trace output. Using `record` here is strictly pedagogical; for sensitive credentials, prefer a dedicated class that redacts its string representation.

### 5.2. Service to Issue a New Lease

~~~java
package com.example.orders.security;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseCredentialService {

    private static final String PATH = "database/creds/orders-readonly";

    private final VaultOperations vault;

    public DatabaseCredentialService(VaultOperations vault) {
        this.vault = vault;
    }

    public LeasedDbCredentials issue() {
        VaultResponse response = vault.read(PATH);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("No database credentials");
        }

        Map<String, Object> data = response.getData();

        String username = requireString(data, "username");
        String password = requireString(data, "password");

        String leaseId = response.getLeaseId();
        if (leaseId == null || leaseId.isBlank()) {
            throw new IllegalStateException("Missing database lease");
        }

        long leaseSeconds = response.getLeaseDuration();
        if (leaseSeconds <= 0L) {
            throw new IllegalStateException("Invalid database lease duration");
        }

        return new LeasedDbCredentials(
                username,
                password,
                leaseId,
                leaseSeconds,
                response.isRenewable());
    }

    private static String requireString(
            Map<String, Object> data, String key) {
        Object value = data.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Missing database credential field: " + key);
        }
        return text;
    }
}
~~~

This example illustrates only the **issuance phase**. Never call `issue()` on every HTTP request or every SQL query: every read can create a brand-new DB user and lease. Use **one managed lease per connection-pool generation**, aligned with your HA design and policy.

If the application uses Spring Vault's higher-level lease lifecycle APIs, wire them into issuance from the start rather than running two competing lease managers.

### 5.3. Initializing a Pool from Issued Credentials

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

static HikariDataSource newPool(LeasedDbCredentials c) {
    HikariConfig config = new HikariConfig();
    config.setJdbcUrl(
            "jdbc:postgresql://db.internal:5432/orders?sslmode=verify-full");
    config.setUsername(c.username());
    config.setPassword(c.password());
    config.setPoolName("orders-readonly-pool");
    config.setMaximumPoolSize(10);

    // Connection age limit only; does not renew the DB lease.
    config.setMaxLifetime(300_000L);

    return new HikariDataSource(config);
}
~~~

This snippet is a technical illustration, not a pool setup that runs forever on its own. The driver needs environment-appropriate CA/database TLS trust configuration, and username/password remain in pool configuration and JVM memory.

**Core takeaway:** setting `maxLifetime` shorter than the lease TTL limits how long connections are reused, but **does not update Hikari's username/password**. Once the old credential is revoked, the pool must **switch to new credentials** or renew the existing lease. Open connections may or may not drop immediately depending on the database/plugin. Never cite `maxLifetime` as proof that rotation is handled.

## 6. Integrating via Spring Cloud Vault

Spring Cloud Vault can load secrets from Vault into Spring `Environment` at startup. With the database backend, it can map `username` and `password` to Spring datasource properties.

Illustrative example for a Spring Boot app with compatible Spring Cloud Vault using Kubernetes auth:

~~~yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
        kubernetes-path: kubernetes
      database:
        enabled: true
        backend: database
        role: orders-readonly
        username-property: spring.datasource.username
        password-property: spring.datasource.password
  datasource:
    url: "jdbc:postgresql://db.internal:5432/orders?sslmode=verify-full"
    driver-class-name: org.postgresql.Driver
~~~

This is a **conditional configuration template**: property names, import mechanisms, starter versions, and Vault bootstrap behavior can differ across Spring Cloud Vault and Spring Boot releases. Verify pinned project dependencies, confirm the Kubernetes ServiceAccount is authorized by the Vault auth role, and ensure Vault/database TLS certificates are trusted.

**Runtime update warning:** having Spring Cloud Vault read secrets and manage leases does not mean a running `HikariDataSource` automatically rebuilds itself with a new account. Updating Spring `Environment` properties **does not guarantee** an already-initialized datasource bean switches credentials or retires old connections. Verify property refresh, lease manager, and pool behavior in your exact version; without a safe pool-recreation mechanism, either **renew the lease to keep using it** or **perform coordinated pool rotation/recreation**.

### 6.1. Two Common Management Strategies

| Strategy | How it works | Best fit when | Risks to verify |
| --- | --- | --- | --- |
| **Keep credentials and renew lease** | Pool keeps using the account; lease manager renews before TTL | Long-running services/jobs where DB plugin allows renewal | Renewal failure, hitting max TTL, Vault/DB outage |
| **Issue new credentials and swap pool** | Issuer creates a new user, app builds a new pool, shifts traffic, drains old pool | Avoiding long-lived accounts; HA setups with connection coordination | Dual-pool resource spike, in-flight queries, rollback and premature revocation |

Both strategies can be combined: renew up to a limit and proactively rotate at max TTL or on a security schedule. For every newly issued credential, track its exact lease; never drop an old lease before cleanup completes.

## 7. Lease Lifecycle: Renew, Revoke, and Expiration

### 7.1. Renewing a Lease

When the response has `renewable: true`, the consumer can request renewal while valid, within role/engine limits:

~~~http
POST /v1/sys/leases/renew
X-Vault-Token: <AUTHORIZED_TOKEN>
Content-Type: application/json

{
  "lease_id": "database/creds/orders-readonly/abcd...",
  "increment": "15m"
}
~~~

Vault may cap the actual extension, reject expired/revoked leases, or deny renewal per role settings. **Never assume the requested TTL equals the granted TTL**: read the returned duration from the response and schedule the next renewal accordingly.

Example using `VaultOperations` on a managed lease:

~~~java
VaultResponse renewed = vaultOperations.write(
        "sys/leases/renew",
        Map.of(
                "lease_id", leaseId,
                "increment", "15m"));

if (renewed == null
        || renewed.getLeaseId() == null
        || renewed.getLeaseDuration() <= 0L) {
    throw new IllegalStateException("Database lease renewal not confirmed");
}
// Record the new duration; never log leaseId or credentials.
~~~

Access to lease APIs must match least-privilege policies and assigned identities—never grant broad lease-management rights over all leases to an application. Spring Vault also offers **`SecretLeaseContainer`** and Spring Cloud Vault lease lifecycles for tracking renewal/rotation. When using them, keep **one** lease manager in charge rather than adding a competing custom scheduler.

### 7.2. Revoking When No Longer Needed

Once an older pool generation is completely drained, you can actively revoke its lease if authorized:

~~~http
POST /v1/sys/leases/revoke
X-Vault-Token: <AUTHORIZED_TOKEN>
Content-Type: application/json

{
  "lease_id": "database/creds/orders-readonly/abcd..."
}
~~~

In production, the sequence is: stop routing new queries to the old pool → wait for or finish in-flight queries within timeout/SLA → close the old pool → revoke the old lease once safe. **Never revoke credentials currently used by an active pool** and hope queries keep succeeding.

### 7.3. Renewal Can Fail

Leases are not guaranteed to renew indefinitely: `max_ttl`, system configuration, token state, policies, or the database plugin can block renewal. If renewal fails near expiration, prepare a replacement account/pool or shed traffic and fail cleanly.

Never treat expired credentials as a fallback during Vault outages. Some open connections may keep running, but there is no guarantee of validity or security, and continuing past TTL may violate operational policy.

## 8. HikariCP Lifecycle When Credentials Change

This is the most commonly overlooked part of database dynamic secret integration.

### 8.1. Existing Connections vs. New Connections

When building a pool, HikariCP uses the username/password to **open JDBC connections** and reuses those connections. After Vault renews or revokes the account:

- **Lease renewed:** extends the validity of the DB user the current pool uses, if the plugin/database supports it and renewal succeeds.
- **Lease revoked:** new connections with that user generally fail authentication; existing sessions may continue or drop depending on the database and revocation statements.
- **New username/password issued:** the running pool does not automatically adopt the new user just because Spring `Environment` properties changed.
- **Credential rotation:** requires building a new pool or updating datasource configuration in sync with connection lifecycles.

### 8.2. Safe Pool Rotation Workflow

~~~mermaid
flowchart TD
    A[Pool A uses lease A] --> B{Near expiry or forced rotate?}
    B -- No --> C[Renew lease A and keep monitoring]
    B -- Yes --> D[Issue new credentials lease B]
    D --> E[Create Pool B, verify TLS + SELECT 1]
    E --> F{Pool B healthy?}
    F -- No --> G[Keep A if lease still valid; alert]
    F -- Yes --> H[Route new requests to Pool B]
    H --> I[Drain old requests or timeout]
    I --> J[Close Pool A]
    J --> K[Revoke lease A safely]
    K --> L[Emit audit and metrics]
~~~

The diagram shows logical flow; real implementations require a **routing datasource** or compatible lifecycle/rolling deployment mechanism. Swapping a `DataSource` bean mid-transaction from an arbitrary thread can break in-flight queries.

In multi-pod deployments, two patterns are common:

- Each Pod/instance owns its own credentials/lease and pool, provisioned and revoked with the Pod lifecycle.
- Use rolling restarts so new Pods receive fresh credentials while old Pods drain and stop before their leases expire.

Both patterns must bound the total DB roles/connections created, since rolling out many instances simultaneously can stress PostgreSQL and Vault.

## 9. Practical Error Handling

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `403` from `database/creds/...` | Wrong Vault token/policy or expired token | Check auth role and workload policy; never grant root as a workaround |
| `404` | Wrong mount/role or not yet configured | Verify database engine and role provisioning |
| `400/5xx` from Vault Database | Plugin error, user-creation SQL failed, or backend down | Inspect health, audit, and plugin logs; halt bulk issuance |
| Hikari reports authentication failed | DB credential revoked/expired, missing grants, or misconfig | Check lease state, database role, and pool creation time |
| Old pool ran fine then suddenly fails | Lease expired, plugin revoked user, or DB restarted | Perform controlled pool switch; monitor connection errors |
| Lease renewal failed | Lease non-renewable, max TTL hit, policy or Vault error | Issue replacement credentials/pool if permitted, shed traffic if needed |
| Timeout during credential issuance | Unknown whether Vault already created user/lease | Reconcile via audit/leases; avoid infinite retries creating orphan users |
| Database rejects `SELECT` | Role SQL grants incomplete | Fix database role/grant statements; never grant admin to the app |

### 9.1. Uncertain State After a Timeout

A `GET database/creds/orders-readonly` call can **create a new DB user** right before the connection drops and the app misses the response. Immediate retries can mint extra users and leases. Therefore:

1. Cap retries, use backoff, and rate-limit issuance over a window.
2. Reconcile anomalies using Vault and DB audit logs.
3. Monitor active lease counts and cleanup health.
4. Design cleanup/revocation for orphaned credentials based on observability, never putting unknown accounts into a pool.

### 9.2. Keep Secrets Out of Logs and Minimize Exposure

Never log `password`, Vault tokens, secret-bearing request/response payloads, password-containing SQL, or `LeasedDbCredentials.toString()`. Log only role names, statuses, error categories, timestamps, request IDs, or approved audit fields.

Use TLS for both **application → Vault** and **application → PostgreSQL** with proper certificate verification; protect the plugin's DB admin account and avoid granting broad privileges to the service. Never expose Actuator endpoints or Spring `Environment` dumps that leak datasource passwords.

## 10. Monitoring and Operational Readiness

Monitor Vault, the database, and the connection pool together. An application dashboard might include:

| Metric / Event | Meaning |
| --- | --- |
| `vault_db_credentials_issued_total` | Credential issuances by role/workload |
| `vault_db_lease_renew_success_total` | Successful lease renewals |
| `vault_db_lease_renew_failure_total` | Renewal failures requiring alerts before TTL expires |
| `vault_db_lease_seconds_remaining` | Remaining lifetime of active lease |
| `vault_db_pool_rotation_total` | Pool switches and outcomes |
| Hikari active/idle/pending connections | Pool utilization and connection wait pressure |
| PostgreSQL authentication failures | Failed logins from user/TTL/grant issues |
| Vault HTTP latency and 4xx/5xx | Policy, config, network, or backend errors |

The `vault_db_*` metric names are **application-defined suggestions**, not built-in metrics emitted automatically by Vault. Never attach passwords, tokens, or randomized per-credential usernames to metric labels due to sensitivity and high cardinality.

Useful alerts: lease nearing expiration without confirmed renewal; spike in credential issuances during retries; pool unable to open new connections; Vault Database plugin failing to reach backend; unexpectedly growing count of leftover DB roles.

## 11. Integration Testing with Real Vault and PostgreSQL

Unit tests verify error classification, state machines, and response mapping, but **isolated integration tests** are essential to validate how the database plugin creates users, renews, revokes, and interacts with JDBC pools.

A test harness can run a test Vault alongside a test PostgreSQL instance (e.g., containers with explicit lifecycles), provisioning a test database mount/connection/role and issuing a policy-scoped token. Never use production databases or real credentials in fixtures.

Key scenarios:

1. **Issuance:** read `database/creds/orders-readonly`, obtain username/password/lease_id/TTL, connect via JDBC, and `SELECT` permitted rows.
2. **Least privilege:** attempt `INSERT`, `DROP TABLE`, or reading tables outside grants; confirm rejection.
3. **Re-issuance:** read the endpoint twice, verify distinct lease/user, and ensure old and new credentials aren't confused.
4. **Renewal:** renew while renewable, read actual TTL from response, and confirm new connections still succeed during the extended window.
5. **Revocation:** close the old pool, revoke the lease, and confirm new connections with old credentials fail per plugin behavior.
6. **Lease expiration:** use a short TTL in test, verify authentication failure and how the app switches or closes the pool.
7. **Vault token expiration:** verify the app re-authenticates via its auth method, distinct from the still-living database lease.
8. **Vault/DB outage:** stop PostgreSQL or block network in test, confirm layered error reporting and zero secret logging.
9. **Pool rotation:** build Pool A, issue new credentials for Pool B, run `SELECT` on B, switch traffic, and safely close A.
10. **Concurrency:** multiple pods/jobs issuing credentials concurrently; verify connection/role limits and cleanup.

A JUnit 5 / AssertJ test skeleton:

~~~java
@Test
void issuedDatabaseCredentialsCanReadButNotWrite() throws Exception {
    LeasedDbCredentials issued = credentialService.issue();

    HikariDataSource pool = newPool(issued);
    try (pool; var connection = pool.getConnection();
         var stmt = connection.createStatement()) {

        try (var rs = stmt.executeQuery("SELECT count(*) FROM public.orders")) {
            assertThat(rs.next()).isTrue();
        }

        assertThatThrownBy(() ->
                stmt.executeUpdate(
                        "DELETE FROM public.orders WHERE id = -1"))
                .isInstanceOf(java.sql.SQLException.class);

    } finally {
        // Fixture/lease manager revokes the lease after the pool closes,
        // following proper permissions and test cleanup rules.
        testLeaseManager.revokeWhenSafe(issued.leaseId());
    }
}
~~~

This is a **skeleton**: `credentialService`, `newPool`, and `testLeaseManager` require corresponding fixtures; the `orders` table and test PostgreSQL config must exist. Never run destructive tests against a real DB. In PostgreSQL, permission errors inside a transaction mark the transaction as aborted; use separate test connections/transactions when testing multiple cases.

## 12. Hands-On Exercise: Orders Service Reading Data with Dynamic Credentials

**Context:** `orders-api` uses Spring Boot to read order status from PostgreSQL. Requirements: no long-lived passwords stored in the repo, `SELECT`-only access, and rotating accounts without API downtime.

Steps in a test environment:

1. Set up the Vault Database engine, PostgreSQL connection, and database role `orders-readonly` with `default_ttl=15m`, `max_ttl=1h`; secure the plugin's admin credentials.
2. Create a Vault policy allowing only `read` on `database/creds/orders-readonly` and workload auth for `orders-api`.
3. Configure an HTTPS Spring Vault client and retrieve dynamic credentials via `VaultOperations`; verify `lease_id` and `lease_duration`.
4. Build a Hikari pool with the issued account; run a successful `SELECT` and attempt a write to verify least privilege.
5. Renew the lease when allowed, or issue new credentials for Pool B, shift traffic, and retire Pool A.
6. Test expired tokens, expired leases, Vault timeouts, PostgreSQL downtime, and a failed renewal.
7. Add metrics for credential issuance counts, lease state, pool rotation, authentication failures, and query error rates.
8. Verify no passwords or tokens appear in logs, shared config dumps, or metric labels.

**Self-check questions:**

1. Why can reading `database/creds/orders-readonly` create a brand-new account each time?
2. How do a Vault authentication token, a DB lease, and a JDBC connection differ?
3. Why does updating `spring.datasource.password` in `Environment` not guarantee the Hikari pool switches accounts?
4. When should you renew a lease versus issuing new credentials and a new pool?
5. Why must you drain the old pool before revoking its lease?
6. Why must you test actual `SELECT`/`INSERT` permissions against PostgreSQL?
7. If Vault times out after a credential request, can you assume no user was created?
8. What should you monitor to catch a lease nearing expiration when renewal fails?

## 13. Summary

**Vault Database dynamic credentials** let Java applications obtain role-scoped usernames/passwords with bounded leases, eliminating long-lived database passwords. Spring Vault provides `VaultTemplate`/`VaultOperations` to fetch credentials and interact with Vault; Spring Cloud Vault integrates secrets into Spring configuration depending on version and bootstrap mode.

For reliable operations, treat the **Vault token, database credential lease, and JDBC connection pool** as three separate lifecycles. A sound design pairs workload-scoped policies, minimal SQL grants, coordinated renewal or pool rotation, timeout handling and lease cleanup, unified Hikari/Vault/DB observability, and integration testing against a real PostgreSQL instance.

**References:** [HashiCorp Vault Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases) and [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/). Cross-check plugin syntax, Spring Boot/Spring Vault APIs, and database driver settings with your deployed versions.
