# Distinguishing Dynamic Database Roles from Static Account Credentials in HashiCorp Vault

> **Chapter:** Extended Engines  
> **Lesson:** Distinguishing Dynamic Database Roles from Static Account Credentials  
> **Context:** `SPRING_VAULT` uses Spring Vault and `VaultTemplate` so Java applications can access HashiCorp Vault with workload identities, Vault ACL policies, and token/lease lifecycle management. This lesson focuses on the **Database Secrets Engine**: the two approaches for issuing database login credentials—**dynamic roles** and **static roles**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between a Vault database connection, a **Vault role**, a **database user/role**, and a **Vault workload token**.
2. Distinguish dynamic credentials (accounts created on demand with a **lease**) from static credentials (pre-existing accounts that retain their name while Vault **rotates the password**).
3. Choose the right API and least-privilege permissions for each type: `database/creds/<role>` and `database/static-creds/<role>`.
4. Build a PostgreSQL example, inspect leases/TTLs, perform renew/revoke or rotate operations, and verify the impact on the database.
5. Integrate via Java `VaultTemplate`, evaluating how JDBC/DataSource connections behave when credentials change.
6. Design integration tests, failure monitoring, and password rotation workflows that avoid unexpected application disconnects.

## 2. Big Picture: A Vault Role Is Not a Database User

The HashiCorp Vault Database Secrets Engine (commonly mounted at `database/`) connects to a database using an appropriately privileged management account. Vault holds **configured roles** that specify how database identities are created or reused and govern credential lifetime policies.

```mermaid
flowchart TB
    APP["Java workload<br/>Vault token + ACL"] --> VAULT["Vault Database Secrets Engine"]
    VAULT --> CFG["database/config/orders-pg<br/>PostgreSQL connection"]
    CFG --> PG[("PostgreSQL")]
    VAULT --> DROLE["Dynamic Vault role<br/>database/roles/orders-readonly"]
    VAULT --> SROLE["Static Vault role<br/>database/static-roles/orders-app"]
    DROLE --> DCREDS["database/creds/orders-readonly<br/>Each request creates a DB user"]
    SROLE --> SCREDS["database/static-creds/orders-app<br/>Reads current password of fixed DB user"]
    DCREDS --> PG
    SCREDS --> PG
```

There are **four concepts easily lumped together as "roles"**:

| Concept | Where Is It Managed? | Function |
| --- | --- | --- |
| **Vault token / workload identity** | Vault auth method (Kubernetes Auth, AppRole, etc.) | Determines whether the application is allowed to call the credential API |
| **Vault dynamic role** | `database/roles/<name>` | Template for creating a new database user, its TTL, and SQL privilege grants on creation |
| **Vault static role** | `database/static-roles/<name>` | Binds a Vault role to **an existing database username** so Vault manages/rotates its password |
| **Database role/user** | PostgreSQL/MySQL/... | Identity that logs directly into the database with actual SQL privileges |

A Vault ACL `read` on a credential-issuing endpoint **does not automatically grant** SQL query permissions. SQL permissions are defined by the database's SQL grants/roles. Conversely, a database account granted `SELECT` cannot read a Vault secret if the workload token lacks the Vault ACL.

In this lesson we use:
- Database connection: `orders-pg`.
- Dynamic Vault role: `orders-readonly` → each credential request creates a separate read-only DB user.
- Static Vault role: `orders-app` → Vault manages the password of the PostgreSQL DB user named `orders_app`.

## 3. Comparing Dynamic Roles and Static Roles

| Criterion | Dynamic Role | Static Role |
| --- | --- | --- |
| Nature | Template generating **new credentials on demand** | Binds **a Vault role** to **a fixed DB account** |
| DB username | Usually newly created by Vault per request | Remains unchanged, e.g., `orders_app` |
| DB password | New for each issued credential | One current password; changes upon rotation |
| Prerequisite | Vault needs permission to create/grant and revoke DB users | The DB account must **exist beforehand**, and Vault needs permission to change its password |
| Vault endpoint to fetch credentials | `GET database/creds/<role>` | `GET database/static-creds/<role>` |
| Returned lifecycle metadata | `lease_id`, `lease_duration`, `renewable` in Vault response metadata | `ttl`, `rotation_period`/`rotation_schedule`, `last_vault_rotation` in `data`; **no separate dynamic lease issued per read** |
| Expiration / revocation | Lease expires/revokes → Vault attempts to revoke or disable the corresponding DB account | On schedule → Vault rotates the password of **the same DB account** |
| Impact of multiple clients | Each issuance can be a separate user → easy to attribute per instance/lease | Clients reading the same static role share one database username |
| Rotation | Issue new credentials, manage old lease, and switch connections | Rotate password via `rotation_period`, `rotation_schedule`, or `rotate-role` |
| Blast radius on leak | Can be bounded per instance/lease TTL | All clients sharing the DB account may be affected |
| Operational cost | Increases DB user/role count; requires reliable plugin create/revoke execution | Fewer DB accounts, but password rotation affects every consumer of the account |
| Best suited for | Cloud-native apps, ephemeral jobs, distinct per-workload identity | Legacy systems requiring a fixed username, DB user count limits, legacy integrations |

**Key takeaway:** the `ttl` returned by `static-creds` is the **remaining time until the next scheduled password rotation**, not the TTL of a dynamic lease. Do not pass this `ttl` value to `vault lease renew` or `vault lease revoke`. For dynamic credentials, store the actual `lease_id` if you need to actively renew or revoke it.

### 3.1. What Happens Across Two Calls to the Same Path?

Suppose we call just before rotation with no configuration changes:

```text
GET database/creds/orders-readonly
  → user v-orders-abc, password P1, lease L1

GET database/creds/orders-readonly
  → user v-orders-def, password P2, lease L2

GET database/static-creds/orders-app
  → user orders_app, password PS, ttl ~ 20h remaining

GET database/static-creds/orders-app
  → user orders_app, password PS, ttl ~ 19h59m remaining

[Vault rotates static role orders-app]
GET database/static-creds/orders-app
  → user orders_app, password PS2, ttl ~ 24h
```

This is **illustrative**; dynamic usernames/passwords/leases are generated at runtime, not guaranteed string formats. Two reads of the dynamic path create **two separate credentials** and **two separate leases**. Two reads of the static path return the same current credential until the password is rotated.

## 4. Lifecycles: Dynamic Leases vs. Static Password Schedules

### 4.1. Dynamic Role: Lease-Backed Credentials

```mermaid
sequenceDiagram
    participant App as Java workload
    participant Vault as Vault
    participant DB as PostgreSQL
    App->>Vault: GET database/creds/orders-readonly
    Vault->>DB: CREATE ROLE + GRANT
    Vault-->>App: DB username, password, lease_id, TTL
    App->>DB: Connect with new credential
    opt Renewable and under max TTL
        App->>Vault: Renew lease
        Vault-->>App: Updated TTL (per policy)
    end
    App->>Vault: Revoke lease / lease expires
    Vault->>DB: Revoke or disable user
    Note over App,DB: Must switch DataSource before old credential becomes invalid
```

- A lease carries `lease_id`, `lease_duration`, and a `renewable` flag (which may vary by plugin/config). The Vault dynamic role's `default_ttl` and `max_ttl` along with mount/system limits cap maximum duration; expiration or revocation of the issuing token can also trigger lease revocation.
- Renewing **does not mean the credential lives forever**. Upon reaching max TTL, you must request a new credential and switch connections.
- Lease revocation requires Vault to invoke the plugin/SQL to revoke the DB user's privileges; if Vault loses connectivity to the DB, revocation can fail and requires monitoring and reconciliation. Do not assume every DB user is deleted instantaneously during connectivity failures.
- Continuously reading `database/creds/…` as a polling mechanism is **inappropriate**: each read can create an additional account and lease; acquire them on demand with proper lifecycle management.

### 4.2. Static Role: Persistent Username, Rotated Password

```mermaid
sequenceDiagram
    participant DBA as DBA / Provisioning
    participant Vault as Vault
    participant DB as PostgreSQL
    participant App as Java workload
    DBA->>DB: Pre-create user orders_app
    DBA->>Vault: Configure database/static-roles/orders-app
    Vault->>DB: Rotate password on onboarding (default)
    App->>Vault: GET database/static-creds/orders-app
    Vault-->>App: orders_app + current password + rotation TTL
    App->>DB: Connect using that password
    Note over Vault: On schedule or manual rotate-role
    Vault->>DB: ALTER USER orders_app PASSWORD ...
    App->>Vault: Re-read static-creds
    Vault-->>App: Same username + new password
    Note over App,DB: Refresh pool; new connections use the new password
```

- A static account exists **before** registering it with Vault; creating a static Vault role **is not equivalent to creating a DB user**.
- **By default**, Vault rotates the password immediately when onboarding a static role. This can prevent legacy clients from opening new connections with the old password. Coordinate cutover, or use controlled delay/import mechanisms if supported by your Vault edition and version.
- `rotation_period` defines a recurring interval; `rotation_schedule` uses a cron schedule and can pair with `rotation_window`. The two modes **cannot be used simultaneously**.
- A static credential's `ttl` represents the time remaining until rotation; **it is not a per-request renewable/revocable lease**.
- Deleting a static Vault role definition **does not automatically delete** the external PostgreSQL user; handle cleanup via a separate process.
- Never place Vault's own management account from `database/config/…` into a static role. Changing the management account's password without proper synchronization in Vault can break all roles on that connection. Use the dedicated root rotation API when managing the root credential.

## 5. Real-World Design Scenarios

**Scenario A — Reporting service:** each `report-worker` pod runs a single job with restricted `SELECT` privileges. You want per-instance traceability, short lifetimes, and revocation when the job finishes. → **Dynamic role**.

**Scenario B — Legacy accounting application:** the system requires a fixed username `ledger_app` because JDBC configs, firewall rules, or authorization mechanisms are tied to that account. The DBA wants Vault to rotate the password daily. → **Static role**.

**Scenario C — Java application with a connection pool running for weeks:** you can use a dynamic role, provided you implement the lease lifecycle and swap credentials in the DataSource before expiration; if you do not yet have a safe pool-switching mechanism, a static role still requires a password refresh flow and new connection management upon rotation. **Neither role type automatically fixes all application JDBC connection pools.**

### 5.1. Quick Selection Rules

1. Can you safely create, grant privileges to, and revoke new DB users? If yes and you want per-workload identity, prefer a dynamic role.
2. Does the system require a fixed DB username or limit user count? Consider a static role.
3. Can you manage leases, handle max TTL, and swap connection pools? If not, implement that before deploying dynamic roles to production.
4. Can you synchronize password rotation across **all** clients sharing a static account? If not, redesign or split accounts.
5. Do you need to prove who accessed the DB by username? Dynamic roles provide better isolation; static roles typically require correlating app/Vault audit logs to identify the client.

## 6. PostgreSQL Practice: Preparing the Database Secrets Engine

These examples assume PostgreSQL is running, the Vault CLI is authenticated, and the database secrets engine is mounted at `database/`. Run in a **dev/lab** environment with dummy credentials; the DBA provisions a separate management account with minimal privileges to create users, grant memberships, change passwords, and revoke accounts as required by the plugin.

### 6.1. Preparing SQL Privileges in PostgreSQL

The DBA creates a **privilege group** for read-only applications so multiple dynamic accounts can be granted consistent permissions:

```sql
-- Run by a DBA in the "orders" database (lab example only).
CREATE ROLE orders_reader NOLOGIN;
GRANT USAGE ON SCHEMA public TO orders_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO orders_reader;

-- To apply to tables created in the future,
-- the DBA must configure ALTER DEFAULT PRIVILEGES for the appropriate owner/schema.
```

`orders_reader`'s privileges only cover objects to which the GRANT statements actually apply. Operators must check owners, other schemas, row-level security, and access to newly created tables; a single `GRANT SELECT ON ALL TABLES` does not automatically guarantee access to future tables.

Create the fixed user for the static role example:

```sql
-- This user exists before registering the static role in Vault.
CREATE ROLE orders_app LOGIN;
GRANT orders_reader TO orders_app;
```

In this example, `orders_app` initially has no login password; Vault will set the password on onboarding per default behavior. If migrating a live account currently in use, plan a cutover because Vault may **rotate the password immediately upon registration**.

### 6.2. Enabling the Engine and Configuring the Connection

```bash
# Run only if the database/ mount does not already exist:
vault secrets enable database

# Illustrative parameters. Replace host, TLS certificates, and credentials
# according to your actual PostgreSQL / Vault configuration.
vault write database/config/orders-pg \
  plugin_name=postgresql-database-plugin \
  allowed_roles=orders-readonly,orders-app \
  connection_url='postgresql://{{username}}:{{password}}@db.example.internal:5432/orders?sslmode=verify-full' \
  username='vault_db_manager' \
  password='<management-password-from-secure-store>'
```

`vault_db_manager` is the **account Vault uses to manage users inside PostgreSQL**, not a dynamic user issued to apps or the static account `orders_app`. This account needs the SQL privileges required by the plugin, scoped to the target environment/database. `sslmode=verify-full` requires valid certificates/CA and hostname in your deployment environment; never disable certificate verification to "fix" production connection issues.

The CLI snippet is illustrative: passing a literal password on the command line can expose credentials via shell history or process lists. Real workflows must use secure credential injection (protected automation/IaC, secret-managed APIs/clients) and restrict access to database configs and Vault audit logs.

`allowed_roles` lists Vault roles permitted to use this connection; avoid `*` unless required. Verify the mount/path and role names before putting workloads into service.

## 7. Creating a **Dynamic Role**: Issuing a New Database User on Each Read

### 7.1. Defining Creation SQL

In a lab environment, prepare a SQL input file for the Vault CLI named `create-orders-readonly.sql`:

```sql
CREATE ROLE "{{name}}" WITH LOGIN PASSWORD '{{password}}'
    VALID UNTIL '{{expiration}}';
GRANT orders_reader TO "{{name}}";
```

Placeholders such as `{{name}}`, `{{password}}`, and `{{expiration}}` are substituted by the Vault PostgreSQL plugin with generated values. `orders_reader` is the DB role created in the previous step. Never allow workloads to dictate the SQL template; this content is sensitive configuration controlled by operators/DBAs.

### 7.2. Registering the Dynamic Role

```bash
vault write database/roles/orders-readonly \
  db_name=orders-pg \
  creation_statements=@create-orders-readonly.sql \
  default_ttl=1h \
  max_ttl=24h

# Only admins should be allowed to read role metadata:
vault read database/roles/orders-readonly
```

`default_ttl=1h` is the default requested TTL for new credentials; `max_ttl=24h` caps renewal subject to other Vault limits. Depending on the DB/plugin, you may also need `revocation_statements`, `renew_statements`, or `rollback_statements`; verify the SQL and revocation behavior before deploying.

### 7.3. Fetching Dynamic Credentials and Inspecting the Lease

```bash
# Call with a workload token that has read ACL on this path.
vault read database/creds/orders-readonly
```

Illustrative output format, **not real credentials**:

```text
Key                Value
---                -----
lease_id           database/creds/orders-readonly/...
lease_duration     1h
lease_renewable    true
username           v-orders-readonly-abc123
password           <generated-password>
```

In the JSON API, `username` and `password` sit inside `data`; `lease_id`, `lease_duration`, and `renewable` are outer response metadata. Calling `vault read database/creds/orders-readonly` a second time usually creates a different DB user with a different lease. Therefore, **never poll this endpoint for health checks**.

### 7.4. Renewing, Revoking, and Lease Limits

```bash
# Use the ACTUAL lease_id returned by the read operation.
vault lease lookup <actual-lease-id>

# Renew only if the lease is renewable and policy/TTL allow:
vault lease renew <actual-lease-id>

# Revoke a credential early in a lab environment:
vault lease revoke <actual-lease-id>
```

`vault lease revoke` does not delete the Vault dynamic role. It revokes **an issued lease/DB credential**. Deleting the role definition is a separate administrative operation on `database/roles/orders-readonly`; deleting the role definition does not replace revoking existing issued credentials.

If plugin/SQL revocation succeeds, the user is disabled or its privileges are revoked accordingly. Depending on the DB and open transactions/connections, the application must be tested against real DB behavior for how existing connections react; **do not** assume all JDBC sessions are immediately severed the moment Vault returns an ACK.

**Security note:** the token used to read credentials can expire on its own, and associated leases can be revoked when the parent token is revoked. Lease duration and token duration must be designed together; never extend token life by hardcoding credentials into config files.

## 8. Creating a **Static Role**: Managing an Existing Database User's Password

### 8.1. Defining Rotation SQL

Prepare a SQL file named `rotate-orders-app.sql` in your lab environment:

```sql
ALTER ROLE "{{name}}" WITH PASSWORD '{{password}}';
```

Here `{{name}}` maps to the **existing username** (`orders_app`), not a newly generated username. Vault needs appropriate `ALTER ROLE` privileges. Avoid using root/superuser database accounts for application static roles.

### 8.2. Registering and Inspecting

```bash
# Run with an authorized admin token.
vault write database/static-roles/orders-app \
  db_name=orders-pg \
  username=orders_app \
  rotation_statements=@rotate-orders-app.sql \
  rotation_period=24h

# Configuration metadata (not the password):
vault read database/static-roles/orders-app

# Fetch the current credential using an authorized workload token:
vault read database/static-creds/orders-app
```

Example `static-creds` output (password redacted):

```text
Key                  Value
---                  -----
username             orders_app
password             <current-password>
last_vault_rotation  2026-11-25T03:00:00Z
rotation_period      24h
ttl                  23h59m
```

In HTTP JSON, `ttl` is typically the remaining number of seconds, which may differ in formatting from the CLI. In this example:

- `username` **stays the same** across reads.
- `password` stays the same until Vault performs a successful rotation.
- `ttl` indicates the time until the scheduled rotation; **it is not a per-read lease**, and there is no corresponding `lease_id` to renew or revoke individually.
- By default, registering a static role may **rotate the password immediately**, so do not onboard directly in production while legacy clients are still using the previous password.

### 8.3. Manual and Scheduled Rotation

```bash
# Rotate the password for this specific static role; may impact active apps:
vault write -f database/rotate-role/orders-app

# Re-read after rotation to verify the new password and rotation timestamp:
vault read database/static-creds/orders-app
```

Besides `rotation_period=24h`, you can configure a cron-style `rotation_schedule` (such as `0 0 * * SAT`); depending on your Vault version, the schedule is interpreted according to the timezone rules documented for that version. `rotation_window` (when using a schedule) limits the window during which rotation is permitted. **Do not** set `rotation_period` and `rotation_schedule` simultaneously.

Options to delay the initial rotation or import an initial password (`skip_import_rotation`, etc.) depend on the specific Vault version/edition. If you need a smooth migration for an active account, consult the documentation for your deployed version and test the procedure on staging before cutover.

**Distinguishing the two rotation APIs:**

| API | Meaning |
| --- | --- |
| `POST database/rotate-role/orders-app` | Rotates the password for the **static application account** managed by the Vault role |
| `POST database/rotate-root/orders-pg` | Rotates the password for **Vault's own management account** in the connection config, controlled by operations |

Do not put Vault's management account into a static role just for "convenient" rotation. If the management account loses login access, Vault will fail to create, revoke, or rotate all other credentials tied to that database connection.

### 8.4. Rotation Failure Scenario

Suppose `orders_app` is used by three pods simultaneously. Vault rotates the password at 02:00:

1. Pod A still holds the old password in its JDBC pool.
2. Pod B re-reads `static-creds` and receives the new password.
3. Pod A opens a new connection using the old password and gets an authentication failure.
4. Existing connections may stay alive depending on the driver/database, but you should not rely on that for service continuity.
5. Every client must be updated, pools refreshed in a controlled manner, and login failures monitored.

This is a **client synchronization problem during password rotation**, not a bug in Vault static roles. The rotation schedule must align with how applications refresh their JDBC/DataSource configuration.

## 9. Policies and Workload Authentication

Vault policies control **who can call an endpoint**, while SQL roles control **what the returned credential can do in the database**. Never grant engine administrative privileges to a workload that only needs to retrieve a username/password.

### 9.1. Workload Using Dynamic Credentials

Policy `orders-report-worker.hcl`:

```hcl
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}
```

Each time the workload uses this token to call `GET /v1/database/creds/orders-readonly`, Vault generates a credential using the corresponding dynamic role. The workload does not need permissions on `database/roles/...`, `database/config/...`, or to list all roles.

### 9.2. Workload Using Static Credentials

Policy `orders-legacy-app.hcl`:

```hcl
path "database/static-creds/orders-app" {
  capabilities = ["read"]
}
```

Any workload token with `read` on this static path can retrieve the **current password of the same DB account**. Therefore, strictly control identities and the number of people/services permitted to read it, avoiding overly broad account sharing.

### 9.3. Separating Administrative Permissions

Illustrative policy for an operator managing **only these two Vault roles**:

```hcl
# Adjust dynamic user template and TTL.
path "database/roles/orders-readonly" {
  capabilities = ["create", "read", "update"]
}

# Adjust static role, username, and rotation schedule.
path "database/static-roles/orders-app" {
  capabilities = ["create", "read", "update"]
}

# Allow manually triggering password rotation for the static role.
path "database/rotate-role/orders-app" {
  capabilities = ["update"]
}
```

This is only a scoped example; permissions to create/edit connections, rotate root credentials, delete roles, manage mounts, and bulk-revoke leases must be granted separately under operational procedures. The policies above **do not** include credential read capabilities: role administration can be separated from account consumers.

Save the policies in Vault (executed by an authorized operator):

```bash
vault policy write orders-report-worker orders-report-worker.hcl
vault policy write orders-legacy-app orders-legacy-app.hcl
vault policy write orders-db-operator orders-db-operator.hcl
```

Map these policies to Kubernetes Auth, AppRole, or real workload identities. Verify token capabilities using the actual runtime role. A token can hold multiple policies whose permissions are generally unioned; **adding a narrow policy does not shrink an already-attached broad policy**.

### 9.4. Expected Authorization Matrix

| Endpoint | `report-worker` | `legacy-app` | `db-operator` |
| --- | :---: | :---: | :---: |
| `GET database/creds/orders-readonly` | Allowed | Denied | Denied |
| `GET database/static-creds/orders-app` | Denied | Allowed | Denied |
| `POST database/roles/orders-readonly` | Denied | Denied | Allowed |
| `POST database/static-roles/orders-app` | Denied | Denied | Allowed |
| `POST database/rotate-role/orders-app` | Denied | Denied | Allowed |
| `POST database/rotate-root/orders-pg` | Denied | Denied | Denied |

This matrix reflects **three independent example policies**, excluding any system policies. To test, issue tokens for each workload role and verify both **allowed calls** and **HTTP 403 when permissions are lacking**.

## 10. Calling the Database Secrets Engine from Spring Vault Using `VaultTemplate`

Spring Boot/Java applications can call permitted paths directly. The example uses Java 17+ and a `VaultTemplate` bean already configured with an HTTPS endpoint and workload authentication. Never configure Vault tokens in source code.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseCredentialsClient {

    private final VaultTemplate vaultTemplate;

    public DatabaseCredentialsClient(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public record DynamicCredential(
            String username, String password, String leaseId) {}

    public record StaticCredential(
            String username, String password, long secondsToRotation) {}

    public DynamicCredential issueDynamicReadonlyCredential() {
        VaultResponse response = requireData(
                vaultTemplate.read("database/creds/orders-readonly"));

        String leaseId = response.getLeaseId();
        if (leaseId == null || leaseId.isBlank()) {
            throw new IllegalStateException(
                    "Dynamic credential response missing lease id");
        }

        return new DynamicCredential(
                requiredText(response.getData(), "username"),
                requiredText(response.getData(), "password"),
                leaseId);
    }

    public StaticCredential readStaticOrdersCredential() {
        VaultResponse response = requireData(
                vaultTemplate.read("database/static-creds/orders-app"));

        Object ttl = response.getData().get("ttl");
        if (!(ttl instanceof Number)) {
            throw new IllegalStateException(
                    "Static credential response missing rotation TTL");
        }

        return new StaticCredential(
                requiredText(response.getData(), "username"),
                requiredText(response.getData(), "password"),
                ((Number) ttl).longValue());
    }

    private static VaultResponse requireData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Vault database credential response has no data");
        }
        return response;
    }

    private static String requiredText(
            Map<String, Object> data, String key) {
        Object value = data.get(key);
        if (!(value instanceof String)
                || ((String) value).isBlank()) {
            throw new IllegalStateException(
                    "Vault response missing required field: " + key);
        }
        return (String) value;
    }
}
```

**Understanding the Java output:**

- `issueDynamicReadonlyCredential()` calls `database/creds/...` and **issues a new credential on every call**. Never invoke this method before every SQL query, on every HTTP request, or on every health check.
- `DynamicCredential.leaseId()` is for credential lifecycle management; never write raw usernames/passwords/leases into logs. Lease IDs are operationally sensitive metadata and require restricted access.
- `readStaticOrdersCredential()` reads the current password of `orders_app`; `secondsToRotation` is the rotation schedule TTL—**do not** treat it as a dynamic lease ID.
- The two methods require **two separate policies**. A workload with access only to the dynamic path cannot read the static path; if both permissions exist, that must be an intentional policy choice.
- In real environments, validate data types/response versions carefully and use an error handler that never exposes passwords. `VaultTemplate` can throw exceptions on missing permissions, connection failures, or Vault errors.

### 10.1. Why Simply Fetching Credentials Is Not Enough for a JDBC Pool

Suppose you read a dynamic credential and configure a `DataSource` at startup. Initially, connections use dynamic user v1. When max TTL ends, Vault can revoke v1; if the application **only retains the initial user/password**, the pool will not automatically switch to v2.

With a static role, the username stays the same, but the password can rotate on schedule, which also causes new connections using the old password to fail.

Required workflow:

```mermaid
flowchart LR
    A["Vault issues credential"] --> B["Application holds in memory"]
    B --> C["DataSource / connection pool"]
    C --> D{"Lease expired<br/>or password rotated?"}
    D -- "No" --> C
    D -- "Approaching/Done" --> E["Fetch valid credential"]
    E --> F["Update pool config<br/>and open new connections"]
    F --> G["Let old connections finish<br/>per cutover policy"]
    G --> C
```

**A sound strategy for dynamic credentials:**

1. Request credentials from Vault once per workload lifecycle.
2. Track the lease and renew before TTL if allowed.
3. When approaching max TTL or needing rotation, fetch new credentials and verify login.
4. Update/swap the pool so new connections use the new credentials; allow in-flight requests to finish per policy.
5. Revoke old credentials after a successful cutover (or handle automatic lease expiration).
6. Monitor connection errors and active credential counts in the database.

**A sound strategy for static credentials:** monitor rotation TTL and prepare to refresh/swap pools across all clients using `orders_app`. Never let N independent clients assume the password is immutable or read static credentials only at startup.

### 10.2. Spring Vault Lease Management and Spring Cloud Vault

Spring Vault provides **`SecretLeaseContainer`**, along with secret lifecycle mechanisms such as `ManagedSecret` in supported versions, to track leases, renew them, and emit events when credentials change. For dynamic credentials, prefer managed lifecycle mechanisms rather than spawning custom threads polling `database/creds/...`. Events such as lease renewed, expired, or rotated should be wired by the application to update the JDBC pool.

In Spring Cloud Vault, you can enable the database backend to inject dynamic credentials into Spring configuration:

```yaml
spring:
  cloud:
    vault:
      database:
        enabled: true
        backend: database
        role: orders-readonly
        username-property: spring.datasource.username
        password-property: spring.datasource.password
```

This configuration depends on your Spring Cloud Vault version and corresponding dependencies; it illustrates the **dynamic database backend**. For static roles, the endpoint is `static-creds/…`, so do not assume the dynamic config above automatically switches to static roles merely by changing `role`.

Documentation for some Spring Cloud Vault versions also notes a limitation: when dynamic credentials reach **max TTL**, the framework does not automatically reconfigure `DataSource` with new credentials in all cases. Therefore, **verify end-to-end** on your exact Java, Spring Vault/Spring Cloud Vault, JDBC driver, and pool (e.g., HikariCP) versions.

## 11. Common Errors and How to Handle Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| HTTP 403 fetching `database/creds/...` | Workload token lacks `read` on the right role/path | Check auth role, mount path, effective ACLs; never use a root token as a "fix" |
| HTTP 404 / role does not exist | Wrong Vault role name or mixing up `creds` vs `static-creds` | Check `database/roles/...` vs `database/static-roles/...` and runtime path |
| Dynamic read reports DB permission error | Vault management account lacks CREATE/GRANT privileges, or bad SQL template | DBA checks grants, query, PostgreSQL logs, and database plugin |
| Too many unnecessary dynamic users | App reads `database/creds` per request/health check | Manage credentials per lifecycle; renew/rotate in a controlled way |
| Pool starts failing logins after max TTL | Dynamic user revoked while `DataSource` still uses old credentials | Implement pool rotation before max TTL and health check with new connections |
| Legacy app loses login right after static role creation | Password rotated immediately on onboarding | Test on staging, plan cutover, check supported onboarding options |
| Static role keeps same username but password changed | Normal rotation behavior | Fetch new password, update pool, minimize retention of old credentials |
| Static role rotation fails | Vault cannot run `ALTER USER`, DB down, or invalid SQL template | Monitor rotation errors, latency, and retry windows; coordinate with DBA |
| Revoking dynamic lease fails to drop user | Temporary DB error or faulty revocation SQL/plugin | Track errors, reconcile users/leases, and resolve manually per runbook |
| Static credential has `ttl` but no `lease_id` | `ttl` is time until rotation | Do not call lease renew; use re-read and client synchronization |
| SQL still runs with overly broad privileges | Wrong GRANT or database role even though Vault ACL is right | Test DB privileges directly using issued credentials |
| Vault 5xx/timeout | Connectivity or Vault/backend health issue | Bounded retries for transient errors, monitor availability; never fall back to hardcoded passwords |

**Never implement a fallback like "if Vault fails, use an old password committed to Git."** Secure flows must fail gracefully and observably. Never print passwords into exceptions, traces, metric labels, debug SQL logs, or support tickets.

Useful operational metrics: dynamic credential issuance failure rate, active leases, time to max TTL, revocation failure rate, orphaned DB user count, pool swap duration, static rotation login failures, failed rotations, Vault 403/5xx counts, and API latency.

## 12. Practice Exercise and Evaluation Criteria

**Problem Statement:** An order system has a reporting worker (`report-worker`) and a legacy application (`legacy-app`). Both only need to read the `orders` table. The worker runs as jobs; the legacy app must use a fixed database account name.

**Part A — Preparation**

1. Create the SQL privilege role `orders_reader` and the fixed account `orders_app` in lab PostgreSQL.
2. Mount `database/`, configure `orders-pg` using `postgresql-database-plugin`, and restrict `allowed_roles`.
3. Verify that Vault's management credential has the required privileges and valid TLS connectivity.

**Part B — Dynamic Role**

1. Create `database/roles/orders-readonly` with `CREATE ROLE` and `GRANT orders_reader` SQL, 1h TTL, and 24h max TTL.
2. Log in with the `report-worker` token and call `vault read database/creds/orders-readonly` **twice**.
3. Compare the two usernames and two `lease_id` values; verify the accounts exist in PostgreSQL with read-only permissions.
4. Renew one lease if permitted; revoke the remaining lease and observe the DB account being disabled/revoked.
5. Using the `report-worker` token, try reading `database/static-creds/orders-app` and confirm HTTP 403.

**Part C — Static Role**

1. Create `database/static-roles/orders-app` mapping username `orders_app` with `rotation_period=24h`.
2. Log in with the `legacy-app` token, read `static-creds` **twice**, and verify username/password remain unchanged before rotation.
3. With an operator token, call `database/rotate-role/orders-app`; re-read `static-creds` and verify the password changed while the username remained identical.
4. Verify PostgreSQL accepted the new password; prove the old password can no longer open new connections.
5. Using the `legacy-app` token, try reading the dynamic path and confirm HTTP 403.

**Part D — Java and Lifecycle**

1. Call `DatabaseCredentialsClient` using the respective workload tokens.
2. Use a dynamic credential to open a JDBC connection and execute a valid `SELECT` query; attempt `INSERT/UPDATE` and verify it is rejected if prohibited by SQL policy.
3. Run a scenario where credentials change while the connection pool is live; observe new connections, exceptions, and the refresh procedure.
4. Ensure logs expose no passwords, tokens, or sensitive database data.
5. Simulate DB unavailability during Vault issuance/revocation/rotation, and record logs/metrics and recovery steps.

**Completion Criteria:** the dynamic role issues a fresh credential with a lease per request; the static role preserves the username and rotates the password; Vault ACLs are isolated and SQL privileges are strictly read-only; the pool handles credential changes as planned; revocation/rotation tests show evidence in both Vault and PostgreSQL.

## 13. Production Adoption Checklist

- [ ] Decide between dynamic and static roles based on **username and account lifecycle requirements**, not just the label "secret".
- [ ] Vault connection uses a dedicated management account with least-privilege SQL permissions; TLS verifies certificates.
- [ ] `allowed_roles` is strictly scoped, and dynamic creation/revocation SQL has been tested.
- [ ] Dynamic role defines `default_ttl`, `max_ttl`, and a plan for renewal, rotation, revocation, and DB user cleanup.
- [ ] Static role uses **an existing account**; onboarding/initial rotation has an approved cutover plan.
- [ ] Static role has an appropriate rotation schedule, and clients/pools are designed to refresh passwords.
- [ ] Do not call `lease renew/revoke` APIs for `static-creds.ttl`; distinguish rotation TTL from lease duration.
- [ ] Vault ACL `read` matches the exact path and DB GRANT matches the exact tables/schemas; negative cases tested.
- [ ] Workload tokens come from Kubernetes Auth/AppRole or an appropriate mechanism with independent TTL/renewal and no hardcoding.
- [ ] Monitoring covers temporary DB user counts, revocation errors, rotation errors, Vault 403/5xx, timeouts, and JDBC authentication failures.
- [ ] No sensitive usernames/passwords/lease IDs printed in logs, and no long-lived passwords stored in repositories.
- [ ] DataSource refresh behavior verified end-to-end on the exact Java, Spring Vault, and JDBC driver versions.

## 14. References

- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Database Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/databases)
- [HashiCorp Vault — PostgreSQL Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases/postgresql)
- [HashiCorp Vault — Dynamic Secrets for Database Credential Management](https://developer.hashicorp.com/vault/tutorials/db-credentials/database-secrets)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [Spring Vault — Credentials Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — VaultResponse Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html)
- [Spring Cloud Vault — Secret Backends: Database](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
