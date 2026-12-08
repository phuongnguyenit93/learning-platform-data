# Database Credential Rotation and Application Updates on Alibaba Cloud

## 1. Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning VPC, ECS, RDS, containers, serverless, monitoring, and security. This lesson belongs to the **Data and Secrets Protection** chapter and focuses on a security operation with direct availability impact: **rotating database credentials and making applications adopt the new credential without service disruption**.

After this lesson, learners can:

1. Explain the difference between storing credentials in a secrets vault, updating a secret value, and changing the actual password on the database.
2. Design integration between **Key Management Service (KMS) Secrets Manager** and **ApsaraDB RDS**, for applications running on ECS or Container Service for Kubernetes (ACK).
3. Compare **single-account rotation** and **dual-account rotation**; select a strategy based on availability requirements.
4. Handle secret versions, caching, connection pool lifecycles, and application configuration updates when accounts or passwords change.
5. Plan testing, monitoring, recovery, and incident response when rotation fails to complete or causes connection errors.

## 2. The Problem: Password Changed, Application Still Uses the Old One

An ordering application uses MySQL on ApsaraDB RDS. Initially, the deployment team puts login credentials into a configuration file:

~~~yaml
# Example NOT recommended for production
spring:
  datasource:
    url: jdbc:mysql://rds.example.internal:3306/orders
    username: orders_app
    password: DO_NOT_USE_HARDCODED_PASSWORD
~~~

The risk does not stop at passwords appearing in source code, build artifacts, logs, or config backups. When the security team resets the password in RDS, running processes may still hold the old password in memory. Already-open connections may keep working for a while, but when the connection pool opens a new connection, the application suffers authentication failures.

Timeline example:

| Time | Database | Application | Outcome |
| --- | --- | --- | --- |
| T0 | Accepts password P1 | Using P1 | Normal |
| T1 | Changed from P1 to P2 | Still holds P1 in memory | Some already-open connections may still work |
| T2 | Needs to open a new connection | Sends P1 | Authentication error, requests fail |
| T3 | App fetches P2 and replaces connections | Uses P2 | Recovers after pool/process updates |

**Complete rotation** requires at least three conditions: the actual credential on the database changes properly, the secret is updated properly, and the application uses the new secret to establish subsequent connections. Completing only one of the three cannot be considered a successful rotation.

### Essential Terminology

- **Database credential:** username and password or authentication method accepted by the DB.
- **Secret:** an object holding sensitive data protected by KMS, with a name, versions, and access permissions.
- **Secret value:** content such as an `AccountName` / `AccountPassword` pair.
- **Version / staging label:** secret version and label indicating the active version, such as `ACSCurrent`, `ACSPrevious`, and `ACSPending`.
- **Rotation:** the workflow of changing credentials, updating secret state, and verifying synchronization.
- **Credential consumer:** an application, worker, migration job, or operational tool retrieving credentials to connect to the DB.
- **Credential refresh:** the application fetching the new value and applying it to new connection creation.
- **Connection pool:** a set of reusable connections; authentication data used at connection creation time may outlive the moment a secret changes.

## 3. Alibaba Cloud Components

### 3.1. KMS Secrets Manager and ApsaraDB RDS

**Alibaba Cloud Key Management Service (KMS)** includes **Secrets Manager**, enabling encryption, storage, authorization, versioning, and rotation of secrets. With managed **database secrets**, KMS can coordinate with ApsaraDB RDS to change DB account passwords and update the secret. Applications retrieve secrets through supported interfaces such as **GetSecretValue**, **Secrets Manager Client**, or **Secrets Manager JDBC Client**.

Distinguish two common categories:

| Secret Type | How It Rotates | When to Use |
| --- | --- | --- |
| **KMS-managed database secret** for RDS (and supported DB services) | KMS coordinates with the DB service to change credentials; supports scheduled or immediate rotation per secret-type capabilities | RDS used by apps on ECS/ACK needing centralized management |
| **Generic secret** | Stores a new version; changing the actual DB password requires a custom workflow (e.g., Function Compute + CloudFlow) | Self-managed DBs, DBs without built-in integration, or custom workflows |

**Warning:** Writing a new password into a generic secret **does not** change the password in MySQL/PostgreSQL. If the DB has not been updated accordingly, the new secret will break application logins.

Related services:

- **RAM:** grants permissions for ECS instance roles, pod/workload identities, or service roles to call KMS; scopes secret read permissions.
- **ECS:** hosts Spring Boot apps or other services; can use instance RAM roles to access KMS without embedding AccessKeys.
- **ACK:** hosts application pods; requires selecting workload identity attachment and secret distribution suited to the environment.
- **Function Compute + CloudFlow:** can schedule/run rotation functions for generic secrets and self-managed DBs.
- **CloudMonitor + ActionTrail:** provides operational events, error monitoring, and resource action auditing; correlate with application and DB logs.
- **Simple Log Service (SLS):** centralizes app/workflow logs to detect spikes in authentication errors—not a place to log plaintext passwords.

### 3.2. Secrets Must Have Both Storage and Consumption Mechanisms

~~~mermaid
flowchart LR
    S["Security/Platform team"] -->|"Create policy, rotation schedule"| K["KMS Secrets Manager<br/>ACSCurrent version"]
    K <-->|"Rotate credential<br/>via RDS API"| R["ApsaraDB RDS"]
    W["ECS / ACK App"] -->|"RAM role + GetSecretValue<br/>or Secrets Manager Client"| K
    W -->|"Connect to DB using<br/>current credential"| R
    K -->|"Admin events/logs"| O["CloudMonitor / ActionTrail"]
    W -->|"DB error rate, pool metrics"| M["SLS / app metrics"]
    R -->|"DB connection/auth metrics"| M
~~~

Access paths must traverse VPC and appropriate network policies. Applications must be **granted permission to read only the exact secret**, while the rotation mechanism needs permission to modify the exact DB account. These two permissions should be separated.

## 4. Single-Account vs. Dual-Account Rotation

### 4.1. Single-Account: Changing the Password for One Username

With one account `orders_app`:

1. Before rotation, RDS accepts `orders_app/P1`.
2. KMS or the rotation mechanism changes the account password to `P2`.
3. The secret switches its current version to `orders_app/P2`.
4. Unrefreshed consumers still try `orders_app/P1` and may receive login errors.

A brief window can occur where the old password is invalid while the application has not yet updated to the new password. This is why **bounded retries**, fast credential refresh, and connection pool lifecycle management are necessary.

Pros: simple, needs only one DB account. Cons: if strict *zero disruption* is required, changing the password directly can cause some new connections to fail.

### 4.2. Dual-Account: Two Equivalent Accounts Alternating

In RDS secret **dual-account managed** mode, KMS manages two DB accounts with identical privileges, such as `orders_app_a` and `orders_app_b` (actual names depend on service configuration/mechanics). While account A serves traffic:

1. B is maintained ready to receive a new password.
2. KMS rotates B's credential and promotes its version to **ACSCurrent**.
3. A remains usable during an appropriate transition window, allowing apps to refresh and open new connections using B.
4. In the next cycle, the system rotates A's password and swaps roles.

~~~mermaid
sequenceDiagram
    participant App as App and pool
    participant K as KMS Secrets Manager
    participant DB as ApsaraDB RDS
    Note over App,DB: Before rotation: A/P1 is current
    K->>DB: Prepare / update credential B/P2
    DB-->>K: Confirm account B valid
    K->>K: Switch ACSCurrent label to B/P2
    App->>K: Refresh new secret
    K-->>App: B/P2
    App->>DB: Open new connections with B/P2
    DB-->>App: Connection succeeds
    Note over App,DB: Next cycle can alternate back to A
~~~

Dual-account's non-disruptive capability depends on **the application genuinely adopting both the new username and password**, cache duration, pool behavior, and keeping the old account valid across transition windows. Even though KMS aims to maintain availability, test with your specific application and deployment pipeline; zero errors cannot be guaranteed if an application hardcodes the username.

### 4.3. Selection Matrix

| Criterion | Single-Account | Dual-Account |
| --- | --- | --- |
| DB Accounts | One username | Two usernames with equivalent privileges |
| On rotation | Changes password of the active username | Prepares credentials on the alternating account |
| Auth failure risk at switch | Higher if consumers refresh slowly | Usually lower if consumers adopt the new account properly |
| App requirement | Update password and pool | Update **both username, password**, and pool |
| Best suited for | Labs, workloads tolerating brief disruption | Production apps requiring high availability |
| Complexity | Lower | Must maintain identical privileges and test switching |

**Rule of thumb:** for applications reading credentials dynamically that need minimal disruption, prefer dual-account managed mode if the RDS/KMS version and database engine support it. For self-managed DBs, an equivalent strategy can be implemented, provided account update ordering and rollback are explicitly defined.

## 5. Secret Versions and Update Principles

KMS uses standard version labels:

- `ACSCurrent`: current version; default secret retrieval calls typically return this version.
- `ACSPrevious`: version prior to the update.
- `ACSPending`: version being prepared during certain rotation workflows.

Progression example:

| Stage | Secret version | Label |
| --- | --- | --- |
| Initial | v10: A/P1 | ACSCurrent |
| Preparing | v11: B/P2 | ACSPending (if workflow uses it) |
| Verified | v11: B/P2 | ACSCurrent |
| After switch | v10: A/P1 | ACSPrevious |

**Key distinction:** `ACSPrevious` does not mean *the credential is still valid on the DB*. With single-account, the old password is typically invalidated right after reset. With dual-account, the old account may remain valid during a transition window depending on mechanics. Never attempt to use the old value as a default rollback without verifying the DB still accepts it.

Nor should you keep a static password outside KMS as an emergency fallback. Fallback mechanisms require controlled emergency access, auditing, and credential rotation after use.

## 6. Preparing the System Before Enabling Rotation

Example system assumptions:

- RDS MySQL in an appropriate region and VPC.
- **orders-api** application running on ECS with Spring Boot, connecting to the `orders` DB.
- KMS instance and database secret logically named `prod/orders/rds-app`.
- Application account has only required DML permissions on the `orders` schema; schema migrations use a separate account and pipeline.

Preparation prerequisites:

1. **Inventory consumers:** web apps, background workers, batch jobs, scheduled tasks, migration pipelines, dashboards, and operational tools. Any consumer still holding static credentials must be migrated before enabling rotation.
2. **Audit DB privileges:** do not use root/administrator accounts; separate read/write, read-only, and schema migration privileges.
3. **Check instance & accounts:** RDS is healthy, accounts belong to the right instance; never manually delete or change passwords of KMS-managed accounts outside KMS.
4. **Prepare KMS:** purchase/enable an appropriate KMS instance, secret quota, encryption key, and KMS gateway access path.
5. **Network design:** ECS/ACK to RDS via private endpoints and security groups; workloads to KMS gateway per chosen shared/dedicated mode and access method.
6. **RAM permissions:** app role reads only required secrets; admin/automation role may create or rotate within scope. Restrict human operators from reading plaintext secrets.
7. **Set SLO metrics:** connection failure rate, 5xx rate, recovery time, age of active secret version, connection creation time, and endpoint latency.
8. **Rehearse rollback:** prepare safe actions if the app cannot fetch secrets or rotation stalls mid-way, before changing real production credentials.

### Access Permissions by Responsibility

| Principal | Minimum Permissions to Consider | Avoid Granting by Default |
| --- | --- | --- |
| `orders-api` app | Read secret `prod/orders/rds-app`; decrypt if API/policy requires | Create, delete, modify, or rotate any secret |
| Rotation automation | Execute rotation on the exact secret and minimal DB actions per integration | Administering unrelated RDS instances |
| Security team | View metadata, configure schedules, audit, and handle exceptions per role | Reading plaintext of all passwords unnecessarily |
| Development team | View status and redacted logs | Direct access to production DB via application accounts |

Exact RAM actions and resource ARNs must match KMS docs and the gateway type used; avoid wildcard `Resource: "*"` whenever scoping per secret is possible.

## 7. Creating an RDS Secret and Configuring Rotation in KMS

Console UI may vary by version. General workflow in the **KMS console**:

### Step 1 — Choose KMS Instance and Network Mechanism

Identify the KMS instance region, an encryption key in the same KMS instance, and the gateway access path. For VPC workloads with strict security requirements, consider a dedicated gateway over private networking; shared gateways fit other cases per service policy.

### Step 2 — Create the Database Secret

Navigate to **Resources → Secrets → Database Secrets** (new console path), choose **ApsaraDB RDS** and the target instance. Specify a region-unique secret name, e.g., `prod/orders/rds-app`, and select the account mode:

- **Manage Single Account:** binds one RDS account; requires the application to tolerate password changes.
- **Manage Dual Accounts:** configures two KMS-managed accounts; suited for dynamic-fetching workloads needing high availability.

When importing an existing account, verify the username/password match the DB. Confirm `DBName` and access privileges per engine. For RDS PostgreSQL, some secret creation flows may require entering `DBName` manually.

KMS may create a **service-linked role** to manage and rotate RDS secrets. Never grant equivalently broad permissions to application roles.

### Step 3 — Configure Secret Policies

Select the key encrypting the secret, attach environment and owner tags, and set a policy limiting which roles can read the secret. Check both secret read permissions and key usage permissions if the access mechanism requires them. Never export secret values to config files or logs.

### Step 4 — Enable Scheduled Rotation

In secret settings or **Details → Versions → Configure Rotation**, enable **Automatic Rotation** and set the interval. According to Alibaba Cloud RDS secret documentation in 2026, configurable intervals range from **6 hours to 365 days**; actual cadence should derive from risk classification and consumer refresh capability. Use **Rotate Now** for immediate rotation when needed.

Do not enable short intervals on initial rollout. Start in lab/staging, measure execution time, refresh lag, and connection error counts, then decide production cadence.

### Step 5 — Verify Status and Accounts

- Confirm the secret is active and linked to the right RDS instance.
- Use **Check Account** if available to verify the account belongs to the right instance and qualifies for rotation.
- Inspect **LastRotationDate**, **NextRotationDate**, rotation status, and version labels.
- Read **ACSCurrent** using a test application identity; confirm DB connectivity using the current account. Never print secret values to stdout, issue trackers, or pipeline logs.

> **Important constraint:** never assign the same RDS account to multiple independent RDS secrets. Rotating secret A can make the password in secret B stale. If multiple services share an account, consider one shared secret and RAM policies, or separate accounts per service.

## 8. How Must the Application Fetch New Secrets?

Storing credentials in KMS is only step one. What decides success is how the application **loads, caches, refreshes, and applies** them.

### 8.1. Approach A: Secrets Manager Client + Connection Provider Layer

For applications permitted to call KMS:

1. The application initializes **Secrets Manager Client** using workload identity (e.g., ECS instance RAM role).
2. Reads the secret by name and current version, receiving account/password (without logging values).
3. Uses those credentials to create DB connections or a refresh-capable DataSource.
4. Client/SDK caches secrets with a configured TTL; detects and reloads on change.
5. When the secret changes, code updates how **new connections** are created; the old pool is drained and closed per policy, avoiding killing active transactions abruptly.
6. Upon authentication failure with the recently used credential, perform bounded refresh retries after distinguishing auth errors from network or SQL errors.

**Pseudocode** illustrating the credential-swap contract, independent of a specific SDK version:

~~~java
record DbCredentials(String username, String password, String version) {}

interface SecretProvider {
    // Fetch current version from KMS or cache with refresh policy.
    DbCredentials current(String secretName);

    // Refresh via SDK mechanism; never log passwords.
    DbCredentials refresh(String secretName);
}

final class RefreshingDataSourceManager {
    // In real systems, manages HikariDataSource or equivalent pool.
    // Code below shows ordering only, not a ready-to-compile class.

    void onCredentialChanged(DbCredentials next) {
        // 1) Build a NEW pool using both username and password from next.
        // 2) Test connection + SELECT 1 on the new pool with a timeout.
        // 3) Switch new requests to the new pool in a thread-safe manner.
        // 4) Allow in-flight requests/transactions to finish on the old pool.
        // 5) Close the old pool within a bounded drain timeout.
        // 6) Log version ID and rollout outcome; never log the password.
    }
}
~~~

In Spring Boot applications using HikariCP, mutating `spring.datasource.password` in memory **does not guarantee** existing or newly created pool connections automatically adopt the new credential. You need a supported and tested rotation integration, or you must create a new pool and switch cleanly. Never blindly replay entire business operations after an auth error if a transaction may have partially committed.

### 8.2. Approach B: Secrets Manager JDBC Client for Java Applications

Alibaba Cloud provides **Secrets Manager JDBC Client** to retrieve credentials via JDBC and support credential updates per its SDK. Per documentation, this SDK works with **RDS credentials** and **generic credentials** formatted as JSON containing `AccountName` and `AccountPassword`; on Java 8+, it integrates with documented JDBC connection pools/frameworks.

Example configuration using an **ECS instance RAM role**:

~~~properties
# secretsmanager.properties — stores access config only; NO DB password
credentials_type=ecs_ram_role
credentials_role_name=orders-api-ecs-role
cache_client_region_id=[{"regionId":"cn-hangzhou"}]
# Milliseconds: 6 hours. Ensure cache policy fits rotation interval.
refresh_secret_ttl=21600000
~~~

Example using Alibaba Cloud's dedicated driver; add dependencies matching SDK documentation and the MySQL JDBC driver:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class DbHealthCheck {
    public static void main(String[] args) throws Exception {
        Class.forName("com.aliyun.kms.secretsmanager.MysqlSecretsManagerSimpleDriver");

        String url = "secrets-manager:mysql://YOUR_RDS_PRIVATE_ENDPOINT:3306/orders";
        String secretName = "prod/orders/rds-app";

        // Second argument is the KMS secret name, NOT the DB username.
        try (Connection connection =
                     DriverManager.getConnection(url, secretName, "");
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                System.out.println("DB health check OK");
            }
        }
    }
}
~~~

This is an example connection check following Alibaba Cloud documentation patterns, **not** a template to copy verbatim as a production connection layer. Before applying to Spring Boot, verify SDK version, driver, URL format, identity provider method, refresh mechanism, and supported connection pools. Never assume every JDBC pool will automatically pick up new credentials without explicit integration configuration.

### 8.3. Approach C: Configuration Updates and Rolling Restarts

When runtime refresh is not yet feasible, use a controlled config-update pipeline:

1. The application configures only a **secret reference**; a controller/sidecar/CI integration authorized to read KMS distributes new credentials where the application can consume them.
2. When the secret changes, update runtime config over a secure channel; never expose plaintext in artifacts or pipeline logs.
3. Redeploy instances/pods sequentially via a rolling update with health checks and spare capacity.
4. After each batch, run connection and business-request checks; proceed only if criteria pass.

On Kubernetes/ACK:

- Secrets injected as **environment variables** normally do not update inside running processes when the Kubernetes Secret changes; new pods must be created or a custom reload mechanism used.
- Secrets mounted as volumes can update on the filesystem after a propagation delay depending on mount type; the application must also support reloading. Mounting via `subPath` generally does not receive automatic updates.
- If using external secrets/CSI or a controller syncing from KMS, verify the exact controller, version, refresh interval, and permissions. Enabling secret sync in Kubernetes does not automatically refresh Java DB connection pools.
- During rolling updates, configure `readinessProbe`, `maxUnavailable`, `maxSurge`, and an appropriate disruption budget. With a single replica, zero-downtime rollouts cannot be expected.

## 9. Connection Pools, Caches, and Transition Windows

This is where production incidents happen most often.

### 9.1. Different Cache Layers

| Layer | What It Stores | What Must Happen on Rotation |
| --- | --- | --- |
| **Secrets Manager Client** | Secret value/metadata in memory | Refresh by TTL, event, or auth error; rate-limit KMS calls |
| **Application/DataSource** | Username/password used at connection creation | Apply new credentials to factory/pool |
| **DB connection pool** | Open connections authenticated with prior credentials | Stop reusing broken connections; drain/refresh pool cleanly |
| **Kubernetes env/volume** | Snapshot or file from Secret | Verify propagation behavior and app reload/restart |
| **Sidecar/controller** | Secret synced to workload | Monitor sync failures and lag between KMS and workload |

**Longer TTLs** reduce KMS call volume but widen lag before adopting new secrets. **Overly short TTLs** add unnecessary load and KMS gateway dependency. Balance TTL, rotation cadence, recovery requirements, SDK quotas, and gateway availability.

### 9.2. Tested Zero-Disruption Cutover Plan

~~~mermaid
flowchart TD
    A["Rotation scheduled"] --> B["Verify DB/secret and health pre-change"]
    B --> C{"Single or dual account?"}
    C -->|"Dual"| D["Create/update standby account<br/>and switch ACSCurrent"]
    C -->|"Single"| E["Change password on same account<br/>possible brief error window"]
    D --> F["App refreshes username + password"]
    E --> F
    F --> G["Open/test new connections"]
    G --> H{"Connections + sample requests pass?"}
    H -->|"Yes"| I["Update pool / rollout<br/>drain old connections"]
    H -->|"No"| J["Alert, halt rollout<br/>recover per runbook"]
    I --> K["Verify SLOs, versions, and audit"]
~~~

If immediate updates are required, apps should react to rotation events or support a safe manual refresh trigger. Always pair event triggers with periodic refresh and real state checks in case events are delayed or lost.

### 9.3. Example Lag Calculation

Suppose policy rotates credentials at 02:00 while the application refreshes its cache every 30 minutes. In the worst case, a process that refreshed right before 02:00 may continue using old credentials until nearly 02:30; additional lag comes from sync controllers, rollout schedules, and new pool warm-up.

This calculation is illustrative only, not a KMS SLA. If single-account mode resets the password immediately, that lag causes new connection failures. Therefore, refresh intervals must be chosen alongside the rotation strategy, never independently.

## 10. Operating Rotation in Real Environments

### Phase A — Preparation

1. Open a change ticket specifying DB/secret, owner, consumers, strategy, schedule, acceptance criteria, and recovery plan.
2. Confirm ECS/ACK workloads, migration jobs, and batches read secrets dynamically or have safe rolling restart paths.
3. Verify capacity headroom for extra replicas, rolling updates, and connection draining.
4. Audit RAM permissions, DB account privileges, networking to KMS/RDS, role-based secret access, and KMS billing status.
5. Define rollback/halt thresholds if DB errors rise, requests fail, or latency exceeds targets.

### Phase B — Staging Validation

1. Use staging with RDS mirroring production and DB users with matching privileges.
2. Run continuous simulated traffic mixing reads, writes, and short queries through the connection pool.
3. Trigger **Rotate Now** on the test secret.
4. Confirm the new `ACSCurrent` version, app fetching new credentials, opening new connections, and serving uninterrupted traffic.
5. Monitor newly opened/failed connections and request error rates over at least one full cache/rollout cycle.

### Phase C — Production Rollout

1. Schedule a change window and designate an approver per process.
2. Record baselines for 5xx rate, connection wait time, active/idle connections, RDS CPU, and KMS latency.
3. Trigger rotation or await schedule; monitor KMS progress and secret state.
4. Trigger app refresh or rolling updates if architecture requires it. Roll out gradually rather than all at once.
5. Verify read/write queries and business transactions across replicas; watch for new errors, retries, and pool exhaustion.
6. Once stable, confirm all consumers updated and close the change ticket with redacted evidence.

### Phase D — Post-Rotation

- Review who called secret update/read APIs and timestamps in ActionTrail as supported.
- Confirm no legacy apps, old pods, or workers still use stale credentials.
- Compare privileges of both accounts in dual-account mode to prevent privilege drift.
- Confirm no plaintext credentials remain in config files, container images, tickets, or logs.

## 11. Generic Secrets and Self-Managed Databases

When running self-installed MySQL on ECS or a database without built-in managed rotation, operations teams can use **generic secrets**. You must implement the actual DB password-change workflow and manage labels/versions yourself.

A typical Alibaba Cloud solution uses **CloudFlow** scheduling and **Function Compute** executing idempotent steps:

| Step | Action | Goal |
| --- | --- | --- |
| `new` | Generate random password, write pending version | Prepare new credential without publishing yet |
| `set` | Create/update standby DB account or reset chosen account password | Sync DB with pending version |
| `test` | Open DB connection using pending and run read-only query | Verify the value actually works |
| `end` | Promote pending version label to current | Publish new credential to applications |

~~~mermaid
sequenceDiagram
    participant F as CloudFlow Scheduler
    participant C as Function Compute
    participant K as KMS Generic Secret
    participant D as Self-managed MySQL
    F->>C: Step = new
    C->>K: Write ACSPending
    F->>C: Step = set
    C->>D: Update corresponding account
    F->>C: Step = test
    C->>D: Verify connection
    D-->>C: Success
    F->>C: Step = end
    C->>K: Promote ACSPending -> ACSCurrent
~~~

The workflow must be **idempotent** so retrying individual steps does not rotate passwords repeatedly by accident. Verify account, endpoint, and version before modifying the DB. Separate rotation account privileges (high privilege) from application runtime accounts (low privilege). If `test` fails, never promote `ACSCurrent` to an unverified credential.

The Function Compute runtime must reach both KMS and the database over the network, protect DB admin credentials, log without exposing passwords, and monitor step failures. Never deploy a sample function directly to production without verifying engine/version compatibility and rollback strategy.

## 12. Troubleshooting and Recovery Procedures

| Symptom | Possible Cause | Verification / Recovery Steps |
| --- | --- | --- |
| `AccessDenied` when app calls KMS | Wrong RAM role/policy/KMS key policy or gateway | Check actual identity, secret ARN, action, region, endpoint, network path |
| KMS returns new secret but DB connection fails | DB rotation incomplete, wrong DBName, wrong account or privileges | Check rotation status, RDS accounts, test new login in controlled environment |
| App works then fails intermittently after rotation | Pool still creates connections with old password | Inspect credential factory, pool refresh, pool age, retry logic |
| Only some ACK pods fail | Pods hold stale env; Secret sync delayed; rollout incomplete | Compare non-sensitive secret versions across pods, rollout status, reload logic |
| Dual-account yet app still fails | Username hardcoded, second account lacks privileges, unsynced consumer refresh | Verify both account/password update, GRANTs on both accounts, per-replica connectivity |
| KMS rotation fails | RDS instance/account deleted, broken resource binding, or abnormal KMS state | Run Check Account, DescribeSecret/rotation logs, resource health; fix root cause then retry carefully |
| App cannot fetch secret during flaky KMS gateway | Endpoint, routing, DNS, role, quota, or service availability | Check network and KMS; use policy-bounded caching and monitor stale secret age |
| Suspected credential leak | Secret may have been copied; access unrevoked | Trigger incident response, isolate leak source, urgent rotation, revoke permissions, audit logs |

### 12.1. Rollback Is Not Simply Re-Selecting the Old Version

When rotation fails, **never** automatically set `ACSPrevious` back to current and let apps read the old password if the DB already changed it. Distinguish cases:

- **Application-side failure:** current secret and DB are aligned; recover by fixing permissions/connection pool, refreshing, or rolling back the build while continuing to read `ACSCurrent`.
- **Credential-change failure:** secret and DB are out of sync. Recover via administrative procedure: verify which credential the DB actually accepts, resync KMS and DB, verify privileges, and only then reopen traffic.
- **Compromised password:** never roll back to a suspected-leaked password. Prioritize invalidating the compromised credential via approved process and replacing it with a fresh value.

With dual-account, the still-valid standby account may be used temporarily once permissions, policies, and expiry are verified; never assume the old account is always valid.

### 12.2. Retries Must Be Bounded and Properly Placed

- Retry only on secret retrieval or **opening new connections**, with timeouts, max attempts, and exponential backoff with jitter.
- On DB auth failure, trigger at most **one** controlled refresh; avoid thousands of pods storming KMS simultaneously.
- Never automatically retry a business write transaction if commit state is unknown.
- Never print requests/responses containing passwords in debug logs, traces, or exceptions; log only secret name (if policy permits), version ID, error codes, and correlation IDs.

## 13. Hands-on Lab: Safe RDS Credential Transition

### Purpose and Prerequisites

Build a lab on Alibaba Cloud test resources with **RDS MySQL**, **KMS Secrets Manager**, an application using a connection pool, and a workload running on **ECS or ACK**. Never use production databases, real customer data, or accounts shared with other services.

### Requirements

- Application contains no static DB password in Git, config artifacts, or Docker images.
- Application reads account/password from KMS; operators may view metadata without needing to read passwords.
- After rotation, the application opens new connections using `ACSCurrent`.
- Detect and record a simulated refresh/rotation failure without leaking secrets.
- Capture metrics proving error rates before, during, and after rotation.

### Lab Procedure

1. Create a test RDS MySQL instance, schema `orders_lab`, and users with minimal privileges sufficient for `SELECT 1` and lab queries.
2. Create an RDS secret in KMS; configure dual-account if supported by engine and KMS capabilities.
3. Attach a RAM role to ECS or an appropriate workload identity on ACK; grant read permission only to the lab secret.
4. Configure the app to use Secrets Manager Client/JDBC; add a DB health endpoint and pool metrics.
5. Run steady background load opening new connections continuously. Record baseline error rates and connection counts.
6. Run `Rotate Now`, observing status and when version labels switch.
7. Confirm the pool creates new connections with both the new username and password; if using rollout, confirm new pods reach readiness.
8. Verify no logs contain passwords. Collect evidence containing only secret version, switch timestamp, and health metrics.
9. Simulate a consumer retaining the old password in memory; observe new connection failures. Re-enable refresh and verify recovery.
10. If testing single-account, compare short-term error rates with dual-account under the same lab conditions.
11. Wrap up: revoke lab access, delete test resources per policy, and confirm no plaintext credentials remain.

### Acceptance Criteria

| Criterion | How to Verify |
| --- | --- |
| No credentials in repository/image | Inspect build config and run secret scanning |
| Workload reads exact secret | Verify RAM identity and version ID without printing plaintext |
| Rotation syncs DB/KMS | Check status and DB connectivity using current version |
| App updates on new secret | After rotation, opens connections and executes sample requests |
| Recoverable | On stale cache/pool, alerts fire and recovery follows runbook |
| Auditable | Record change ticket, KMS rotation event, and time-series app metrics |
| Disruption within thresholds | Compare against pre-defined lab SLOs/criteria |

## 14. Design Principles to Remember

1. **Separate secret storage from actual password changes:** synchronize KMS, database, and all consuming applications.
2. **Prefer workload identities:** ECS RAM roles or appropriate ACK identities for KMS access; avoid long-lived AccessKeys in apps.
3. **Scope permissions per layer:** secret-reading roles, rotation roles, DB accounts, and KMS admins should not share one identity.
4. **Treat rotation as a distributed state change:** versions, caches, connection pools, pods, and batch jobs each have distinct latencies and lifecycles.
5. **Shrink lag windows:** design refresh and pool cutover/rolling deploy before enabling automated rotation schedules.
6. **Test every consumer:** even a weekly job holding an old password can fail days after rotation.
7. **Ensure observability:** alert on failed rotations, rising DB auth errors, lingering old secret versions, and KMS unreachability.
8. **Maintain emergency procedures:** break-glass access requires approval; after incidents, resync and re-rotate credentials rather than keeping permanent exceptions.

## 15. Self-Check Questions

1. Why is updating a generic secret in KMS alone insufficient for an application to connect to the DB?
2. How do single-account and dual-account modes differ in disruption risk? Which information must the application update?
3. Why might HikariCP or another connection pool continue reporting authentication failed even after `GetSecretValue` returns new credentials?
4. An ACK Deployment reads its password via environment variables. After the Kubernetes Secret updates, what must happen for pods to use the new value?
5. Even if `ACSPrevious` still holds the old value, why can't it be assumed valid for rollback?
6. Why must batch jobs, migration jobs, and low-traffic services be identified before enabling rotation?
7. Which metrics must be watched when executing `Rotate Now` in production?

**Hints:** (1) Password must change on the actual DB. (2) Single changes the same username's password; dual alternates two accounts, so consumers must update both username and password. (3) Pools cache credentials from initialization; connection creation and pool draining must refresh. (4) Rolling restart or a verified active reload mechanism. (5) Old password may already be invalidated by the DB. (6) Infrequent consumers can retain stale credentials and fail days later when triggered. (7) Auth error rate, connection failures, pool metrics, request errors, version IDs, rotation status, and latency.

## 16. References

Official Alibaba Cloud documentation referenced as published in 2026. Menu names, quotas, DB types, and SDK features depend on region, KMS instance, and product version; cross-check the current console when deploying.

1. [KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview): secret types, version labels, rotation, and access control.
2. [KMS — Manage and use ApsaraDB RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets): single/dual account, Check Account, Configure Rotation, Rotate Now, and caveats.
3. [KMS — Create and manage secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager): creating database secrets and setting rotation schedules.
4. [KMS — Credentials SDK](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/): Secrets Manager Client, Secrets JDBC Client, and authentication mechanisms.
5. [KMS — Use an instance RAM role to access KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/access-kms-from-an-ecs-instance-in-a-secure-manner): `secretsmanager.properties` and JDBC examples using ECS RAM roles.
6. [KMS — Rotate generic secrets using Function Compute](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-function-compute-to-rotate-generic-secrets): CloudFlow/Function Compute workflow, dual-account, and `new/set/test/end` steps.
7. [KMS — GetSecretValue API](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/api-kms-2016-01-20-getsecretvalue): retrieving secret values and metadata.
8. [KMS — Secrets FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secrets-faq): multiple secrets managing one account, rotation errors, and diagnostics.
