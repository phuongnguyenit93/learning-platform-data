# Managing Passwords and Credentials Outside Source Code in JDBC

## Learning Objectives

In **JDBC**, a Java application connects to a relational database via a driver and `DataSource` or `DriverManager`, then interacts with `Connection`, `PreparedStatement`, and `ResultSet`. To authenticate to the database, some systems require a username and password; others use short-lived tokens, client certificates, or workload identities. **Credentials are operational secrets** and must never be written directly in Java code, configuration files committed to Git, documentation examples, or build commands.

A secure design must address **where secrets are stored**, **how they are supplied to the application at startup**, **who has read access**, **how to prevent leaks via logs**, **how to rotate them on expiration or compromise**, and **how the connection pool reacts when credentials change**. Moving a password from a `String` constant into another file is insufficient if that file remains in the repository or is copied verbatim into deployment artifacts.

This lesson in the **Access Security** chapter helps you:

- Identify credential leak channels across code, repositories, builds, logs, monitoring, and runtime environments.
- Distinguish **environment variables**, **external configuration files outside repositories**, **secret managers**, and **workload-identity-based authentication**.
- Design the persistence layer so services receive a preconfigured `DataSource` instead of knowing database passwords directly.
- Write JDBC examples using parameterized SQL without hard-coding or printing secrets.
- Apply **least privilege**, TLS, and per-environment access separation.
- Plan **rotation** and verify connection pools after credential changes.
- Design testing, CI/CD checks, and incident response when credentials are exposed.

## 1. Why Not Put Passwords in Java Code?

A snippet like this may seem convenient for testing:

```java
// ANTI-PATTERN: do not do this in a real project.
String url = "jdbc:vendor://db.internal:5432/app";
String user = "app_user";
String password = "example-password-in-source"; // Dummy value!
Connection connection =
    java.sql.DriverManager.getConnection(url, user, password);
```

The problem is not just others reading the source. A credential committed to Git can persist in **commit history, branches, repository clones, CI artifacts, code reviews, caches, and team members' machines**, even after you delete it in a later commit. Anyone holding the credential can also access the database **outside the application** if network and DBMS privileges permit.

Common leak paths:

| Location | Risk indicator | Safeguard |
| --- | --- | --- |
| Java code or tests | `PASSWORD = "..."`, JDBC URL strings containing passwords | Supply secrets at runtime; use dummy credentials for examples |
| Git and Git history | Committed `application.properties` containing real passwords | Never commit secrets; if exposed, revoke/rotate |
| `.env` files on dev machines | File gets committed or shared over chat | Add to `.gitignore`, control file permissions and lifecycle |
| CI/CD | Secrets printed in command logs, test reports, environment dumps | Use secret injection, masking, restrict job permissions |
| Command line | `--db-password=...` or `-Ddb.password=...` | Avoid putting secrets in arguments visible in process lists/history |
| Stack traces and exceptions | Logging raw JDBC URLs, `Properties`, or messages with sensitive data | Log only error codes and safe metadata |
| Metrics/health endpoints | Returning connection config, username, internal endpoints | Report status only; never expose credentials |
| Container images | Copying secret files into image layers | Never bake secrets into images; mount/inject at runtime |
| Backups and crash dumps | Credentials sitting in heap, temp files, logs | Control access, encryption, and retention |

**Encrypting a string and committing the decryption key to the repository as well does not solve the problem.** Likewise, Base64 is a data encoding, not secret protection.

## 2. Architecture: The Application Needs a DataSource, Not the Secret Source

Design should separate the **business layer** from the **credential-provisioning layer**.

```mermaid
flowchart LR
    A["Java application: repository/service"] -->|"getConnection()"| B["DataSource / connection pool"]
    C["Runtime/Deployment config"] --> B
    D["Secret manager or workload identity"] --> C
    B -->|"TLS, provisioned DB identity"| E["DBMS"]
    F["IAM/RBAC + audit + rotation"] -. "Access governance" .-> D
```

In this model:

1. **Repository** receives a `DataSource` and executes only SQL/transaction operations; it holds no passwords.
2. **Bootstrap/deployment** configures the pool and credential source in the runtime environment.
3. **Secret manager or identity mechanism** controls who can fetch secrets and how they are issued/rotated.
4. **DBMS** enforces an account with least privilege on the required schemas/tables.
5. **Monitoring** records successful/failed connections, connection acquisition times, and error counts, without logging secret values.

`DataSource` is JDBC's **standard interface**, yet **there is no single standard API to configure host, URL, username, and password across all DataSource implementations**. Configuration depends on the application server, framework, pool, or driver. Therefore, make business classes depend on the `DataSource` interface while handling configuration in a dedicated layer.

### 2.1. Example Repository Containing No Credentials

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.Objects;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<String> findDisplayName(long customerId)
            throws SQLException {

        String sql = """
            SELECT display_name
              FROM customers
             WHERE customer_id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                // Example assumes display_name is NOT NULL.
                return Optional.of(rs.getString("display_name"));
            }
        }
    }
}
```

This class uses **Java 15+** for text blocks and can be changed to regular strings on Java 8/11. It does not know whether the password comes from environment variables, a secret manager, or a token. As a result, different connection sources can be configured for development, staging, and production without changing business code.

**Separating secrets from source code does not replace parameterized SQL**: `PreparedStatement` with `?` is still required to mitigate SQL injection when parameters originate from users.

## 3. Comparing Credential Provisioning Approaches

| Method | Strengths | Limitations to know | Best suited for |
| --- | --- | --- | --- |
| Startup environment variables | Simple, portable across platforms | Can leak via debug, crash dumps, process inspection, or child processes depending on OS; hard to rotate without restart | Local dev, small controlled environments |
| Config file outside repository | Config independent of source; mountable read-only | Must control file permissions, backups, copies, and cleanup | Servers with strong filesystem administration |
| Secret manager | Access control, audit, versioning, rotation, per-workload secret issuance | Must protect identity accessing secret manager and handle caching/failures | Production, multi-service systems |
| Kubernetes Secret/secret volume (or equivalent) | Integrates with deployment, separates image from secret | Secrets still need RBAC, channel protection, and storage controls; mounted secret updates differ from env vars | Controlled container deployments |
| Workload identity + short-lived tokens / mTLS | Reduces need for long-lived passwords; per-service identity | Driver/DBMS/proxy must support it; token expiry affects pools | Infrastructures with identity federation |
| Human password vaults | Key distribution and MFA for staff | Never turn personal accounts into service runtime accounts | Admin, DBA human operations |

No single option is universally bulletproof. **A secret manager is not a silver bullet** if every workload shares read access to every secret; an external file can still be safe when properly locked down; environment variables may suit development yet should not be treated as durable secret storage with full audit/rotation.

### 3.1. Environment Variables: Convenient But Not Magical

A deployment-layer convention might look like:

```text
APP_DB_JDBC_URL=<JDBC URL without user/password>
APP_DB_USER=<environment-specific account>
APP_DB_PASSWORD=<supplied via secret injection>
```

These are **placeholders**, not real values. Never commit files holding real values; never send screenshots of configuration or these environment variables over unauthorized channels. Avoid putting passwords into the JDBC URL even if the driver supports it, because URLs frequently appear in logs and configuration dumps.

If using a `.env` file for development, keep it **outside Git**, restrict file permissions to only the needed user, and load it only into the process at runtime. The name `.env` itself provides no security mechanism and does not automatically prevent committing the file.

### 3.2. Secret Manager in Production

Typical flow:

1. Create the secret in a managed secret store, scoped to the exact environment.
2. Grant **read-only access to that secret** for the specific workload identity; do not share admin keys.
3. Runtime fetches the secret using the workload's identity, or the platform injects the secret into a file/environment variable at startup.
4. Configure the `DataSource`/pool with the credentials in memory without logging values.
5. Apply refresh/rotation policies aligned with the pool lifecycle.
6. Monitor secret-read events and authentication failures without emitting secrets in telemetry.

If the secret manager returns an error or loses connectivity at startup, the application should follow an appropriate **fail-closed policy**: never fall back to a hard-coded password, another environment's password, or a DBA account. It may mark the instance *not ready* and retry with limits, but must never run the service with unintended elevated privileges.

## 4. Local Development Example: DriverManager Reading Runtime Config

For small tools or exercises, `DriverManager` illustrates reading configuration from environment variables. This pattern **does not replace a production connection pool**; the goal is keeping passwords out of source code.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class LocalJdbcConnection {
    private LocalJdbcConnection() {}

    public static Connection open() throws SQLException {
        String url = requiredEnvironment("APP_DB_JDBC_URL");
        String user = requiredEnvironment("APP_DB_USER");
        String password = requiredEnvironment("APP_DB_PASSWORD");

        // user/password keys are common across JDBC drivers,
        // while extra properties like TLS depend on the specific driver.
        Properties props = new Properties();
        props.setProperty("user", user);
        props.setProperty("password", password);

        try {
            return DriverManager.getConnection(url, props);
        } finally {
            // Drop references in Properties as early as possible.
            // This does NOT mean the password String was erased from heap.
            props.clear();
        }
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            // Report only the missing variable name, never values.
            throw new IllegalStateException(
                "Missing required environment variable: " + name
            );
        }
        return value;
    }
}
```

Usage:

```java
try (java.sql.Connection connection = LocalJdbcConnection.open()) {
    // Execute only needed queries.
    // Never System.out.println(connection) or log full config.
}
```

Limitations to understand:

- `System.getenv(...)` reads only the **process environment**; it does not automatically fetch secrets from a secret manager or `.env` file. The deployment layer must supply variables before Java starts.
- `DriverManager.getConnection(...)` opens a connection on each call; it is **not inherently pooled**. Server applications should configure a `DataSource`/pool in the bootstrap layer.
- `Properties.clear()` removes entries from the `Properties` object, **without guaranteeing erasure of the password string from the JVM**. Standard JDBC APIs typically use `String`, so `char[]` cannot promise complete protection of secrets from heap dumps; process and dump access must still be locked down.
- Some drivers require or support custom authentication properties. Do not assemble `password=...` parameters into URLs or pass credentials through SQL strings.
- TLS/certificate verification settings must follow **specific driver and DBMS documentation**; `DriverManager` does not automatically guarantee the channel is authenticated and encrypted.
- If the URL or secret is invalid, avoid logging the entire `Properties` or appending passwords to exception messages.

### 4.1. Never Log Full Configuration at Startup

Anti-pattern:

```java
// DO NOT do this in production:
System.out.println(System.getenv());
System.out.println("JDBC config: " + props);
// Never include JDBC URLs containing credentials in logs.
```

You may log **non-sensitive** operational data from an allowlist: environment name, pool name, driver version, connection status, and error category. Host/database names can also be internal info; log them only when policy permits and keep them out of public responses.

## 5. Preferred Approach: Let the Runtime Provide the DataSource

In some application servers with JNDI, the runtime manages the `DataSource` resource and its credentials. Java simply looks up the resource by name.

```java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class DataSourceLookup {
    private DataSourceLookup() {}

    public static DataSource fromContainer() throws NamingException {
        InitialContext context = new InitialContext();
        try {
            Object value = context.lookup(
                "java:comp/env/jdbc/ApplicationDb"
            );
            if (!(value instanceof DataSource dataSource)) {
                throw new NamingException(
                    "JDBC resource is not a DataSource"
                );
            }
            return dataSource;
        } finally {
            context.close();
        }
    }
}
```

**Precondition:** this example applies to a runtime that **actually provides** a JNDI resource under that name, such as a Jakarta EE environment or configured application server. Running a standalone Java SE app without a JNDI provider/resource will not work automatically merely because `InitialContext` exists in the JDK.

The application can use it as:

```java
DataSource dataSource = DataSourceLookup.fromContainer();
CustomerRepository repository = new CustomerRepository(dataSource);

repository.findDisplayName(1001L);
// No password is ever passed to the repository.
```

In dependency-injection frameworks, the idea is similar: inject `DataSource` via the container. Configuration code still needs permission to receive secrets, but the business layer has no dependency on how secrets are fetched. Pool configuration may use library- or driver-specific properties; **there is no universal set of setters across all DataSources** outside the JDBC interface.

### 5.1. Who Has Permission to Read Secrets in This Architecture?

Minimum conditions to enforce:

- A production service identity may only fetch the **production database secret dedicated to that service**.
- Staging/dev services have **different secrets and DBMS accounts from production**.
- Developers do not have read access to production passwords by default.
- Runtime can manage connection pools without putting credential values in application code or logs.
- Permission to read secrets and permission to **write/rotate** secrets should be separated by role.
- Secret access events and permission changes have appropriate audit logs.

Even if the application "does not know the password" at the repository layer, an overly broad IAM configuration can still expose credentials through other components.

## 6. Strong Passwords Are Not Enough: Least Privilege at the Database

If a service only reads the `products` table, its JDBC account needs no privileges to create tables, drop schemas, or manage users. If a service writes orders, grant only the needed privileges on the exact tables/sequences/procedures rather than DBA rights.

| Workload type | Appropriate privileges to consider | Privileges generally not granted by default |
| --- | --- | --- |
| Read lookup API | `SELECT` on required tables/views | `DROP`, `ALTER`, creating users |
| Business CRUD API | Scoped `SELECT/INSERT/UPDATE/DELETE` | Database-wide schema admin privileges |
| Migration | DDL privileges in controlled deployment pipelines | Sharing migration account across normal requests |
| Reporting job | Read access to reporting views or schemas | Writing/deleting transactional data |
| Backup/maintenance | Dedicated privileges per tool/process | Regular application accounts used as substitutes |

DBMSs differ in grant syntax and grantable objects. **There is no universal `GRANT` statement** across all systems; rely on documentation and privilege reviews for the actual DBMS.

### Separate Accounts per Environment and Purpose

Never reuse the same password across dev, staging, and production. A credential leaked on a developer workstation must have no direct path to the production database. Separating read-only and read-write accounts where architecture fits also reduces blast radius if one component is compromised.

**Least privilege also applies at the application layer:** a JDBC account having `SELECT` on many records does not mean every HTTP client may read all of them. The application still must enforce user authentication and authorization; the service's DB account does not replace business authorization.

## 7. Securing the JDBC Channel Properly with TLS

Removing credentials from source code solves storage/repo exposure risks, but **does not protect** passwords in transit on the network. Where supported by the driver, configure TLS with **server certificate and endpoint identity verification**, rather than enabling encryption while skipping validation.

A checklist:

1. Verify the DBMS and JDBC driver support TLS and appropriate protocol versions.
2. Configure the client trust store or trusted CA per the architecture.
3. Require server certificate and hostname checks; avoid enabling "trust all" options.
4. When using mutual TLS/client certificates, place the private key and certificate in an appropriate store with restricted read permissions.
5. Verify TLS details using inspection tools and driver documentation; do not infer security merely because TCP connects.
6. When rotating certificates, deploy in a sequence that does not cause all new connections to fail simultaneously.

Property names for verify-full, encrypt, trust certificate, or keystore **vary across drivers**. Never present an example property from PostgreSQL/MySQL/SQL Server/Oracle as if it were a universal JDBC property applying to every driver.

If there is a proxy or connection broker between the application and the database, inspect protection on each hop and the proxy's trust boundary rather than assuming TLS from application to proxy means the whole path is protected.

## 8. Rotation: New Credentials Do Not Automatically Reach the Connection Pool

When a password is updated in a secret manager or DBMS, many JDBC pools **do not automatically notice** the value changed. A pool may continue using the old credential to open **new connections**, while previously authenticated physical connections stay alive until the server closes them or security policy forces disconnection.

Steps that typically need coordination:

```mermaid
sequenceDiagram
    participant Ops as Ops / secret manager
    participant App as Application + pool
    participant DB as DBMS
    Ops->>DB: Provision new credential/identity
    Ops->>Ops: Update secret version
    Ops->>App: Deploy/refresh secret via runtime
    App->>App: Create or replace pool/connections per contract
    App->>DB: New connection uses new credential
    DB-->>App: Authentication succeeds
    Ops->>DB: Revoke old credential after transition window
    Note over Ops,DB: Monitor connection errors and rollback plan
```

**There is no single sequence** for all DBMSs. Some systems allow two credentials or two users to coexist during a transition window; others replace passwords immediately. With short-lived tokens, token re-issuance and connection lifetimes must be controlled. The goal is avoiding mass disconnection of valid connections while not leaving old secrets active for too long.

### 8.1. Types of Rotation

| Type | Goal | Impact on application |
| --- | --- | --- |
| Scheduled | Reduce lifetime of long-lived credentials | Refresh pool and monitor authentication |
| Personnel/access change | Revoke unneeded access | Review owners, service accounts, and audits |
| Suspected secret leak | Cut off reuse of compromised credential | Revoke early, handle incident, trace remaining copies |
| Short-lived tokens | Replace static passwords with time-limited credentials | Supply fresh token at connection creation time |
| Certificate/CA replacement | Protect transport identity | Update trust store/client certs and verify TLS |

### 8.2. Controlled Pool Replacement Plan

When a pool configuration does not support safe dynamic credential updates, you can:

1. Provision the new secret/identity in the management plane.
2. Initialize a **new pool** with the new credential and verify health through a real connection.
3. Route new requests to the new pool.
4. Wait for in-flight transactions on the old pool to complete within an allowed drain window.
5. Close the old pool, then revoke the old credential per security policy.

This is a **conceptual** pattern; exact code and rollback ordering depend on the framework, pool, and DBMS. Never share an active `Connection` between old and new pools; never swap credentials inside a session mid-transaction assuming consistent state.

If a restart is required to pick up new environment variables, use a controlled rollout and verify ready instance counts, avoiding simultaneous restarts when the database is near connection limits. Updating a secret in the secret manager before the application refreshes **does not mean rotation is complete**.

## 9. Preparing for Authentication Failures and Secret Service Outages

Distinguish potential failure modes:

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Missing config variable | Runtime didn't inject or variable name typo | Fail startup/readiness, log missing **variable name** |
| Secret manager returns 403/Access Denied | Workload identity lacks permissions or policy changed | Check IAM; never use an admin account as a "quick fix" |
| DBMS rejects user/password | Secret out of sync with DBMS, expired credential, locked user | Check secret version and DB audit |
| Existing connections work, new ones fail | Pool still uses old credential after rotation | Controlled pool refresh/recreate |
| TLS handshake error | Invalid CA/certificate/hostname or bad TLS config | Fix trust/cert, never disable hostname verification |
| Frequent connection timeouts | Overloaded DB, network, or saturated pool | Separate from password errors; inspect pool metrics |
| Commit failure during disconnect | Transaction outcome may be unknown | Reconcile by request ID; never blindly retry |

### Do Not Retry Authentication Failures Infinitely

If a service repeatedly attempts to open connections with an old password thousands of times, you can overload the DBMS or trigger account lockouts. Limit retries with backoff and alerting. A configuration error cannot fix itself by calling `getConnection()` in a tight loop.

Similarly, a secret manager outage or expired token **must not** cause the application to fall back to a "backup" hard-coded secret in source code.

### Failure Inside a Transaction Does Not Imply Safe Retry

Authentication failures typically happen before a connection is handed out, but network/token/certificate errors can happen at many stages. If `commit()` throws `SQLException`, the database may have already committed while the response was lost. Do not automatically re-run an order-creation or money-transfer request with a new ID just because a message contains the word "connection." Idempotency and transaction reconciliation are required.

## 10. Be Careful with Logs, Tracing, and SQLException

JDBC messages can expose `SQLState`, `getErrorCode()`, and `getNextException()` chains. This is valuable for diagnosing authentication and connection failures, yet logging must enforce policies protecting sensitive info.

Example helper logging **structured fields**:

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class SafeJdbcErrorLog {
    private static final Logger LOG =
        Logger.getLogger(SafeJdbcErrorLog.class.getName());

    private SafeJdbcErrorLog() {}

    public static void record(String operation, SQLException first) {
        int index = 0;

        for (SQLException current = first;
             current != null;
             current = current.getNextException()) {

            LOG.log(Level.WARNING,
                "operation={0}, chainIndex={1}, type={2}, "
              + "sqlState={3}, vendorCode={4}",
                new Object[] {
                    operation, index++,
                    current.getClass().getSimpleName(),
                    current.getSQLState(),
                    current.getErrorCode()
                }
            );
        }
    }
}
```

The `operation` argument should be a static value chosen by code (such as `"customerLookup"`), **not a user input string**. The helper intentionally avoids logging `getMessage()` because driver messages sometimes contain environment details or SQL. For privileged deep diagnostics, filtering rules and restricted access may allow collecting more info, but never rely on "masking passwords via regex" as the sole barrier: drivers and secret formats can change.

**Never log full `Throwable` objects or stack traces to public sinks without assessing leak paths**; stack traces can include exception messages holding endpoints, SQL, or internal info. Security logs should have defined retention, restricted viewers, and auditing.

### 10.1. Avoid Secrets in Metric Labels

Metrics like `jdbc_pool_active{pool="orders"}` are far safer than labels containing full JDBC URLs, usernames, or passwords. High-variance label values also explode cardinality. Emit only approved and security-reviewed attributes.

## 11. CI/CD and Development Environments: Prevent Leaks Upfront

### 11.1. Developer Workflow

- Provide template files **without secrets**, e.g., `.env.example` containing **variable names** and placeholder values.
- Put local secret-bearing config files in `.gitignore`, and run secret scanners pre-commit and in CI.
- Use a development database or local container with separate accounts and test data; never copy production passwords for convenient debugging.
- Never share passwords in issues, code comments, emails, terminal screenshots, or public docs.
- Never put credentials in commands where shell history or process viewers can capture them.
- If production DB access is needed for incident support, use a least-privilege, time-bound break-glass/audit workflow.

**`.gitignore` does not protect files already tracked by Git.** If a password appeared in an earlier commit, treat it as a secret exposure incident; adding an ignore rule afterward does not revoke the credential.

### 11.2. CI/CD Workflow

- Provide secrets only to jobs needing integration DBs or deployment; PR jobs from untrusted sources should not automatically read production secrets.
- Prefer **identity federation / short-lived credentials** to secret managers over long-lived admin tokens in CI variables.
- Disable echo/verbose output on steps that could print secrets; keep secrets out of CLI arguments and test artifacts.
- Never store secrets in dependency caches, build artifacts, container images, or test reports.
- Configure rapid revocation if a runner is compromised.
- Separate integration-test secrets from production and restrict network access from runners to DBs.
- Record success/failure status without printing secret contents.

### 11.3. Testing JDBC Configuration Security

| Test case | Expected result |
| --- | --- |
| Missing `APP_DB_PASSWORD` | Startup or connect action fails safely without printing other passwords |
| Wrong credential | DBMS rejects; no fallback to high-privilege account |
| DB server has invalid certificate | Connection fails if policy requires TLS verification |
| Secret is rotated | New connections use new secret per plan; old pool drains |
| Service only has SELECT privilege | `SELECT` succeeds, `DROP/ALTER` rejected by DBMS |
| Secret manager temporarily unavailable | Bounded retries, readiness reflects failure, no secret leaked in logs |
| Driver throws `SQLException` | Log contains safe SQLState/vendor code; no credentials printed |
| Multiple replicas deploy simultaneously | Total connections stay within DB budget |
| Credential revoked | Instances cannot continue opening new connections with old secret |
| Backups, logs, artifacts | Contain no real passwords or tokens |

## 12. Responding When a Credential Leak Is Discovered

If a password was placed into a repository or log, **do not merely delete the string and consider it done**. A typical response requires:

1. **Scope assessment:** which credential, which environment, what privileges, and how long it could have been viewed or copied.
2. **Immediate revocation or rotation** per emergency procedure; stop the system from relying on the exposed secret.
3. **Investigate anomalous activity** across DBMS audits, secret manager, network, and CI during the relevant window.
4. **Remove controllable copies** from logs, caches, artifacts, tickets, and repositories per process; recognize that Git history or external copies may still exist.
5. **Update deployment mechanism** so the app receives the new secret and refreshes pools without further log leaks.
6. **Narrow privileges** if the prior credential held excessive rights, while improving secret scanning and testing.
7. **Document the incident and remediation** per organizational security policy.

**Key point:** rewriting Git history does not revoke a credential. If a credential was genuinely valid and potentially exposed, **revocation/rotation** is what invalidates reuse. Cleaning history, if done, is a supplementary step to reduce spread, not a replacement.

## 13. Quick Decision Table by Environment

| Context | Sound approach | What not to do |
| --- | --- | --- |
| JDBC exercises on personal machine | Env vars or uncommitted local secret file; dedicated test DB | Put real passwords in articles/source |
| Production backend with connection pool | Runtime injects `DataSource`; secret manager/workload identity; monitor rotation | Let repository read passwords and hold them globally |
| CI job running integration tests | Ephemeral test credentials, least privilege, secret injection | Allow arbitrary PRs to read production secrets |
| Multiple Kubernetes replicas | Per-workload secrets, RBAC, controlled rollout/pool refresh | Assume updating a Secret updates env vars of running processes |
| DB supports only long-lived user/password | Per-service passwords, rotation, TLS, least privilege | Share one admin account across all services |
| DB supports short-lived tokens/mTLS | Verify driver/pool supports refresh, expiry, and reauthentication | Reuse expired tokens for new connections |
| Production incident support needed | Temporary identity, time-bound privileges, audit | Share service passwords via chat/tickets |

Not all drivers accept tokens, certificates, or credential providers identically. For specialized mechanisms, verify **DBMS, driver version, and how the pool creates new connections** before selecting an approach.

## 14. Practice Exercises

**Exercise 1 — Moving secrets out of source.** A project has `private static final String PASSWORD = "..."`. You move the string into `db.properties` but still commit that file. Is the risk resolved?

*Answer:* No. The secret remains in the repository and history and can be copied. Supply credentials at runtime or use an access-controlled secret store.

**Exercise 2 — Environment variables.** A service calls `System.getenv("APP_DB_PASSWORD")`. Does that mean the password can never leak via debug, crash dumps, or process inspection?

*Answer:* No. Environment variables separate passwords from source code, not an absolute shield; runtime environment, log, and dump access controls are still required.

**Exercise 3 — DataSource.** Why pass `DataSource` into `CustomerRepository` instead of having the repository call the secret manager directly?

*Answer:* Reduces coupling to the secret-fetching mechanism, allows swapping auth/pool sources via configuration, and centralizes access control and rotation in one layer.

**Exercise 4 — Pool rotation.** The secret manager holds a new password, but the pool still uses the old password when creating connections. Can rotation be considered complete?

*Answer:* No. The app/pool must refresh or be replaced per contract, new connections must be verified with the new credential, and only then should the old credential be fully revoked.

**Exercise 5 — Least privilege.** An API only reads a product list. Does the JDBC account need `DROP TABLE` privilege?

*Answer:* No. Grant `SELECT` on needed objects; a separate migration account handles DDL.

**Exercise 6 — TLS.** A JDBC connection uses TLS but skips verifying the server certificate. Is the password fully protected from a rogue server?

*Answer:* No. Without verifying the server properly, connections may go to an imposter endpoint depending on the threat model. Proper certificate/hostname validation is needed.

**Exercise 7 — Password previously in Git.** You delete the password in a new commit and add `db.properties` to `.gitignore`. What else must be considered?

*Answer:* Revoke/rotate the secret, check for copies elsewhere, and audit access. Simply deleting the file or rewriting Git history does not invalidate the old password.

**Exercise 8 — Commit failure.** An order-write request used a valid connection, but `commit()` threw a network error. Should you automatically create a new order with a different ID?

*Answer:* No. The commit outcome may be unknown; reconcile using request ID/idempotency before retrying.

## Conclusion

**Securing JDBC credentials starts with keeping real passwords and tokens out of source code and shared artifacts, but does not stop there.** A solid design lets `DataSource`/pools be configured by a controlled runtime, secret manager, or workload identity, while repositories only receive connections and run parameterized SQL. Grant least privilege in the DBMS, protect connections with TLS verifying server identity, avoid logging credentials, separate secrets by environment, and govern CI/CD. During rotation, ensure pools open new connections with new credentials and plan old-credential revocation. If a secret leaks, revoke/rotate and investigate rather than merely deleting strings in Git. These principles help Java applications use JDBC with sound operational security while preserving testability, deployability, and configurability.
