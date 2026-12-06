# Managing Connection Info and Secrets Outside Source Code

A Java application needs to know **where to connect to the database**, **which identity is permitted access**, and **how to prove that identity**. Writing the JDBC URL, username, and password directly inside source code may seem convenient, yet it turns every copy of the repository, build artifact, error log, and config snapshot into a potential leak of database access. Whenever a password must change, the team also has to edit code, rebuild, and redeploy simply because credentials were hardcoded into the application.

The solution is to **separate connection configuration from source code, store secrets in a dedicated system or protected store, grant least privilege, and manage the secret lifecycle from creation to revocation**. The goal is not merely "no passwords in Git", but also restricting who can read secrets, where secrets live at runtime, whether they enter logs, how they rotate, and how the app behaves when the secret source is unavailable.

Within the **Data Safety** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson connects configuration security with Java persistence boundaries, connection pools, transactions, multi-environment operations, and resilience. We focus on JDBC/Spring Boot, workload-based secret delivery, TLS channel protection, least privilege, and rotation procedures that avoid cascading failures.

## 1. Classification: Configuration, Secrets, and Identities

Not every JDBC parameter is a secret, yet **every parameter can affect safety**.

| Category | Examples | Handling |
| --- | --- | --- |
| **Connection configuration** | Host, port, database name, pool size, timeouts | Externalize per environment; validate config source and govern changes |
| **Access identity** | Database username, service account name | External config or platform-provisioned identity; scope permissions accordingly |
| **Authentication secrets** | Passwords, access tokens, private keys, client cert keys, signing secrets | Store outside source code; scope access, keep out of logs, support rotation |
| **TLS trust material** | CA certificates, truststores | Often non-secret for public CAs, yet **integrity is critical** |
| **Sensitive URL info** | Query strings with passwords/tokens, internal system names | Never embed credentials in URLs; avoid logging verbatim URLs |
| **Operational secrets** | Migration, backup, replication, DB admin accounts | Separate from application accounts; grant task-specific privileges, tightly govern |

A misconfiguration containing no password is still dangerous. For instance, pointing production at a staging DB leaks or corrupts data; using `sslmode=disable` disables transport protection; sizing a pool too large can exhaust DB sessions. Therefore, **verify both the source and values of configuration**, not just hidden passwords.

### Anti-Pattern: Connection Details Hardcoded in Java

```java
// NEVER use this pattern in a real application:
String jdbcUrl = "jdbc:postgresql://db.example.internal:5432/orders";
String username = "orders_admin";
String password = "example-hardcoded-password";

Connection connection =
        DriverManager.getConnection(jdbcUrl, username, password);
```

The strings above are **illustrative placeholders, not real credentials**. Problems include: the password lives in Git history and bytecode; old branches and artifacts retain it; the same credential can end up reused across environments; and an `orders_admin` account violates least privilege.

Merely changing it to:

```java
String password = System.getenv("DB_PASSWORD");
```

is **an improvement over hardcoding**, yet **not a complete solution**. Environment variables can still leak via process-inspection tools, crash reports, child processes, deployment specs, CI/CD logs, or privileged users on the host. Choose a secret-delivery mechanism suited to your platform and threat model.

## 2. Threat Model: Where Can Secrets Leak?

A password crosses many boundaries before the JDBC driver uses it:

```text
Authorized person/process creates secret
                  |
                  v
         Secret manager / vault
                  |
          IAM / workload identity
                  |
                  v
        Java application runtime
                  |
       +----------+-----------+
       |                      |
  Secret mount/file       JVM memory
       |                      |
       +------> Pool/Driver <-+
                    |
                    v
          TLS connection to DB

Risks along the path: Git, CI logs, environment variables,
file permissions, traces, exceptions, heap dumps,
debug endpoints, backups, internal access details.
```

| Leak surface | Common failure | Mitigation |
| --- | --- | --- |
| Repository and commit history | `application-prod.yml` holds a password; deleted in a later commit yet remains in history | Never commit in the first place; secret scanning, pre-commit/CI checks, and revocation workflow on exposure |
| Artifacts and images | Build bakes credentials into resources/classes, Docker `ARG`/`ENV`, or layers | Never bake secrets into JARs/images; supply at runtime |
| CI/CD | Commands echoing variables, command logs, task output, config artifacts | Secret masking is only secondary; avoid echoing/printing, restrict runner permissions, separate deploy roles |
| Secret files on host/container | Overly permissive file mode, copied into logs/backups | Mount read-only, tighten file mode/UID, host permissions, manage lifecycle |
| Environment variables | Inherited by child processes or captured in diagnostics | Restrict process access, never dump full env; prefer file/secret APIs where feasible |
| Logs, metrics, exceptions | Printing full JDBC URLs, `Properties`, pool configs, HTTP headers | Log only safe logical database/host names and error codes; redact and restrict access |
| Heap dumps, thread/debug endpoints | Secrets exist as `String` in JVM heap | Restrict dumps/debug endpoints, protect storage and retention; clear where possible |
| Network connections | JDBC connects without TLS or without hostname checks | TLS with cert/hostname verification and proper trust anchors |

**No single trick makes a secret "vanish from memory".** Most JDBC drivers and connection pools ultimately require credentials as `String` or `Properties`; Java strings are immutable, so immediate erasure from the heap cannot be guaranteed. Consequently, restricting runtime access and blocking diagnostic leaks are just as important as where secrets are stored.

## 3. Three Strategies for Delivering Secrets at Runtime

| Strategy | Usage | Strengths | Risks / limitations |
| --- | --- | --- | --- |
| **Environment variables** | Platform injects `DB_PASSWORD` into process | Simple, widely supported by frameworks | Easy to leak via process tools/diagnostics; changes often require restart |
| **Mounted secret files** | Runtime mounts read-only file from Secret/volume | Keeps password out of app config/env; contents can update per platform | Still plaintext inside container scope; must manage permissions, symlinks/rotation, formatting, reload timing |
| **Secret manager API** | App uses workload identity to fetch secret on startup/refresh | IAM, audit, versioning, rotation, workload-scoped access | Adds network/API dependency; needs caching, TTL, retry, and bootstrap access policies |

Well-designed systems often combine a **secret manager as source of truth** with **platform-appropriate runtime delivery**. For instance, the platform syncs an approved secret version into a container volume, or the application calls the secret manager using a platform-issued workload identity.

### Solving the "Secret Zero" Problem

If an app needs a hardcoded password to log into the secret manager, you have only **moved the problem**. Prefer infrastructure-verified workload identities:

- Platform-supported managed identity / instance identity / service account.
- Short-lived tokens or identity exchange via metadata/identity services.
- IAM policies allowing a specific workload to read **only its permitted secret path/version**.
- Auditing secret retrieval and alerting on anomalous fetches.

Access to the secret manager **does not imply** arbitrary database access. Separate duties: one workload role permitted to fetch the secret, and one database role holding only required SQL privileges. Applications do not need vault admin rights or permission to modify secrets.

### What to Do When Secrets Cannot Be Retrieved

At **startup**, if a critical secret is missing, the application should **fail closed**: abort persistence initialization or mark itself unready, logging an error *free of secret values*, rather than silently falling back to a dev password or another DB.

At **runtime**, if the secret manager is temporarily unreachable while existing connections still work, keep serving safely per policy, retry fetching updates with backoff, and report health accurately. Never call the secret manager on **every SQL statement**; doing so puts the secret service on the hot path, adding latency and outage risk. Use controlled caching/refreshing and never hold a DB connection while waiting on network calls to the secret manager.

## 4. Java/JDBC Configuration: Separating Secret Paths from Values

Example using PostgreSQL, Java 17+, and a HikariCP connection pool. The app receives three settings **from deployment configuration**:

```text
DB_JDBC_URL=jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full
DB_USERNAME=orders_app
DB_PASSWORD_FILE=/var/run/secrets/orders-db/password
```

These are **illustrative values**, not commands for a real system. The password **does not** appear in those three lines: only the path to a file mounted by the deployment platform. By this example's configuration contract, the secret file contains **a single-line password with no trailing newline**. If real secrets can include newlines, define a different format; never blindly call `trim()` or `strip()`, which could silently alter a valid password.

### Java/HikariCP Example Reading Password from a Secret File

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SecureDataSourceFactory {
    private SecureDataSourceFactory() {}

    public static HikariDataSource create() throws IOException {
        String jdbcUrl = requiredEnv("DB_JDBC_URL");
        String username = requiredEnv("DB_USERNAME");
        Path passwordPath = Path.of(requiredEnv("DB_PASSWORD_FILE"));

        // Accept only reasonably sized secret files.
        // Input check only; DOES NOT replace file permissions.
        long size = Files.size(passwordPath);
        if (size < 1 || size > 4096) {
            throw new IllegalStateException(
                    "Secret file missing or invalid size");
        }

        String password = Files.readString(
                passwordPath, StandardCharsets.UTF_8);
        // Example contract: single-line password, no newlines.
        if (password.isEmpty() ||
                password.indexOf('\n') >= 0 ||
                password.indexOf('\r') >= 0) {
            throw new IllegalStateException(
                    "Invalid secret file format");
        }

        HikariConfig config = new HikariConfig();
        config.setPoolName("orders-db-pool");
        config.setJdbcUrl(jdbcUrl);
        config.setUsername(username);
        config.setPassword(password);
        config.setMaximumPoolSize(12);
        config.setConnectionTimeout(5_000);

        // Deployment platform must validate URL/host/TLS policy.
        // Never log jdbcUrl or password at DEBUG level.
        return new HikariDataSource(config);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            // Print ONLY the missing variable NAME, never config contents.
            throw new IllegalStateException("Missing configuration: " + key);
        }
        return value;
    }
}
```

Usage within an application-owned lifecycle:

```java
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

try (HikariDataSource dataSource = SecureDataSourceFactory.create()) {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT count(*) FROM orders")) {
        try (ResultSet rows = ps.executeQuery()) {
            if (rows.next()) {
                System.out.println("Order count: " + rows.getLong(1));
            }
        }
    }
}
```

In web applications, `HikariDataSource` normally lives for the process lifetime and is closed by Spring/the container on shutdown; **never** create/close a pool per request. Each request or transaction only borrows a `Connection` and returns it promptly. Environment variable names and secret paths are illustrative; the platform must enforce permissions and integrity on injected values. The code above does not itself verify the URL points only to approved hosts.

**Limitations of the example:** `Files.size()` followed by `Files.readString()` is not atomic with file replacement; during rotation, the platform must provide consistent secret updates, and the app needs a controlled pool reload/swap strategy. The password remains a `String` because JDBC/pool APIs require it; never print `HikariConfig` or dump all config properties. Validating file permissions, ownership, mount paths, or symlink safety depends on OS/orchestrator specifics—never assume `Files.isReadable()` implies security.

## 5. Spring Boot: Externalized Configuration and Config Tree

Spring Boot supports external config from many sources, including properties/env vars and *config trees* that map filenames to property values. Source code can retain **only references to secrets**, without passwords.

Example `application.properties`:

```properties
# Directory /run/secrets/ contains file named db.password.
# Omit optional: here so startup fails if the file is missing.
spring.config.import=configtree:/run/secrets/

# URL and username are non-password config, still managed by deployment.
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${db.password}

spring.datasource.hikari.maximum-pool-size=12
spring.datasource.hikari.connection-timeout=5000
```

Deployment contract: a file is mounted at `/run/secrets/db.password`; Spring imports property `db.password` and binds it to `spring.datasource.password`. Restrict file permissions strictly to the target workload and mount read-only. Depending on framework version, property-source precedence and refresh behavior have specific rules; verify how the framework actually loads values and when a restart/pool recreation is required.

**Never store real passwords in committed `application.properties`, `application.yml`, or `application-prod.yml` profiles.** A reference like `${db.password}` is configuration, not a secret. However, Actuator/config endpoints can expose resolved values if poorly secured; lock down access, apply masking, and never expose `/env`, `/configprops`, or diagnostics publicly.

If your app integrates directly with a cloud vault, use the corresponding property source/integration rather than copying secrets into files via startup scripts. What matters is a **deliberate, access-controlled delivery mechanism that fails safely**.

## 6. Containers/Kubernetes: Mounted Secret Volumes Can Still Leak

A container can mount a Secret at a fixed path without baking values into the image:

```yaml
# Illustrative container config snippet;
# Secret app-db-credentials must be provisioned separately.
containers:
  - name: orders-api
    image: example/orders-api:stable
    env:
      - name: DB_PASSWORD_FILE
        value: /var/run/secrets/orders-db/password
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders-db
        readOnly: true
volumes:
  - name: db-credentials
    secret:
      secretName: app-db-credentials
      defaultMode: 0400
```

This is a **fragment**, not a complete Deployment manifest; real containers require additional config and security contexts. `defaultMode: 0400` helps only when the file owner/process UID is configured properly; never rely on it instead of RBAC, container isolation, or encryption.

A **Kubernetes Secret object** encodes values in Base64 in manifests/APIs—**Base64 is not encryption**. Never commit YAML with Base64-encoded secrets thinking they are safe. In real clusters, govern Secret reads with RBAC, configure encryption at rest, protect etcd access, audit reads, and provision/rotate from an approved source.

Mounted files may be updated via symlink/volume swaps; re-reading files on **every connection open** is also poor practice if it adds I/O and races. Typically, a watcher or app observes secret versions, validates them, and swaps/reconfigures the pool safely. With `subPath` mounts or copy-on-start mechanisms, update behavior differs; verify against your orchestrator version.

## 7. DB Connection Authentication: Protect the Transport Channel Too

Hiding a password in a secret manager yet sending it over an unverified connection is insufficient. With the PostgreSQL JDBC driver, a sample URL requires **TLS and hostname verification**:

```text
jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full
```

PostgreSQL JDBC's `verify-full` mode verifies a trusted server certificate chain and matching hostname; configure appropriate trust anchors/CAs per environment. Never downgrade to `require` or skip hostname checks **just to silence a certificate error** without understanding the risk. When using DB proxies/managed services, know which endpoints use TLS and where TLS terminates.

Key rules:

- **Never put passwords in JDBC URLs**, including `?password=...` query parameters; URLs are frequently logged on connection errors and in metrics.
- **Public CA certificates** are not necessarily secrets, yet you must never automatically trust forged CAs. Version truststores and CA rotation procedures.
- **Client private keys**, when using mTLS, are secrets that must be provisioned, access-restricted, and rotated like credentials.
- **Database identity** must bind to the real host/instance: TLS encrypts traffic, yet stops server impersonation only with proper identity verification.
- **Never use `trustAll`, `sslmode=disable`, or flags disabling hostname checks in production** to work around config errors.

Connection pools recreate connections after failures; older connections established prior to a secret change may keep running for a while. That does not mean rotation is complete or new connections authenticate with updated credentials.

## 8. Least Privilege: Right Secret, Over-Privileged Role Is Still Dangerous

If an application suffers SQL injection, a password for an account with `SUPERUSER` or `DROP TABLE` makes blast radius vastly worse. Runtime DB accounts should hold only the privileges needed for business logic.

Illustrative PostgreSQL policy (executed by a DBA in a configured environment; check exact syntax and objects against your real schema):

```sql
-- Example: app role created by DBA with credentials
-- provisioned via a separate secret-provisioning workflow.
GRANT CONNECT ON DATABASE orders_db TO orders_app;
GRANT USAGE ON SCHEMA public TO orders_app;
GRANT SELECT, INSERT, UPDATE ON TABLE public.orders TO orders_app;

-- If a reporting-only endpoint is needed:
GRANT CONNECT ON DATABASE orders_db TO orders_reader;
GRANT USAGE ON SCHEMA public TO orders_reader;
GRANT SELECT ON TABLE public.orders TO orders_reader;
```

This is an **additive privilege example**, not a complete policy: existing grants via `PUBLIC`, role memberships, default privileges, sequences, other schemas, and row-level security must be checked separately. `GRANT` does not revoke existing broad privileges; proactively audit and revoke as needed.

| Identity | Privileges to consider | Privileges typically unnecessary |
| --- | --- | --- |
| Order-writing runtime service | `SELECT`/`INSERT`/`UPDATE` per table and action | Schema-wide DDL, role management, full-DB backups |
| Read-only reporting | `SELECT` on appropriate views; restrict sensitive columns | `INSERT`/`UPDATE`/`DELETE`, `ALTER`/`DROP` |
| Migration runner | Schema-scoped DDL during approved CI/CD windows | Ongoing runtime traffic with DDL credentials |
| Backup/restore operator | DB-supported backup/restore privileges | Sharing credentials with HTTP services |

A **database role** is only one layer. Multi-tenant systems still require tenant authorization at the app layer or proper row-level security, prepared statements against SQL injection, and log minimization. Externalizing secrets alone does not solve business authorization or query controls.

## 9. Rotation: Changing Credentials Without Breaking the Connection Pool

Rotation means **issuing a new credential, migrating all legitimate consumers to it, and revoking the old credential**. Saving a new version in a secret manager does not complete rotation: JVMs may still cache the old password, pools hold open connections, and some instances may not have refreshed.

```text
T0: Secret version A -> App replicas use A -> DB accepts A
T1: Create B, prepare DB to accept B
T2: Secret manager/volume delivers B
T3: App replicas switch to B; open new connections to verify
T4: Confirm all instances/pools switched, A no longer needed
T5: Revoke A; monitor auth errors and keep rollback plan ready
```

**PostgreSQL note:** a normal role does not natively support **two independent active passwords simultaneously** via a simple password change. Changing the password of **the same role** can immediately fail new connections still using the old password while existing connections keep running. When an A/B overlap window is required, consider **two database roles with controlled equivalent grants** or a DB-supported token/identity mechanism. Never assume a "DB accepts both A and B" workflow unless your DB actually supports it.

Safe rotation procedure:

1. **Inventory consumers:** APIs, workers, batch jobs, migrations, dashboards, read replicas, and ops tools; miss no consumer sharing credentials.
2. **Issue new version:** generate secrets from an approved system; never send via chat, tickets, email, or shell command history.
3. **Prepare overlap or cutover:** according to DB capabilities; if using two roles, grant equivalent least privileges and restrict access.
4. **Coordinate application switch:** refresh secrets and **recreate/drain pools** or rolling-restart per design; never assume `HikariDataSource` re-reads secret files automatically.
5. **Verify:** do new connections succeed, do transactions proceed normally, and are auth failures/pool timeouts flat?
6. **Revoke:** disable old credentials/roles once no legitimate consumer needs them; purge obsolete secret copies per retention policy.
7. **Audit and rehearse:** record timestamp, scope, affected systems, and test results. Prepare a plan if a subset of instances fails to switch.

With workload identities or short-lived tokens, the JDBC driver/pool must still be configured so **every new connection** receives a valid non-expired credential. Expired tokens fail new connection creation if the pool caches only the startup token. Cloud/proxy integrations can assist refresh; verify against your exact provider.

### Revoking a Leaked Secret

If a password ever appeared in Git, CI logs, or public artifacts:

- **Revoke/rotate the credential immediately** via incident response; deleting the line in a new commit is insufficient because history and clones persist.
- Determine exposure scope: authentication logs, DB audits, anomalous queries, and the window of potential misuse.
- Restrict access/isolate systems per incident plan; roll out updated secrets to legitimate consumers.
- Scrub repository history, caches, artifacts, CI logs, and copies where permitted/feasible **after** revoking; rewriting history cannot guarantee every clone disappears.
- Address root cause: pre-commit secret scanning, user permissions, rotation workflows, and diagnostic hardening.

## 10. Keep Sensitive Information Out of Logs, Errors, and Observability

Connection errors arise when secret manager permissions expire, certificates fail, DB login rejects credentials, or pools time out. Logs must aid troubleshooting **without recording secrets**.

Target log structure:

```text
WARN persistence_connection_failed
  service=orders-api
  pool=orders-db-pool
  stage=connect
  sqlstate_class=28
  attempt=2
  credential_version=opaque-version-id
  password=[REDACTED]
```

This is an **illustrative example, not a mandatory format**. If a version ID itself encodes sensitive info or reveals secret paths, replace it with a non-secret monitoring identifier. In real systems, **omit the `password` field entirely** rather than emitting `[REDACTED]`. Inspect driver and library exception messages: never assume frameworks strip every URL, header, or parameter automatically before logging.

Never write:

```java
// AVOID:
System.out.println(System.getenv());
logger.info("database properties: {}", connectionProperties);
logger.error("DB auth failed; password={}", password);
```

Also protect error pages, Spring Actuator endpoints, metric labels, tracing baggage, debugger snapshots, profiling/heap dumps, support bundles, and crash uploads. Secrets can propagate into centralized organizational platforms readable by far more people than the application hosts.

### Protect URLs Too, Not Just Passwords

Even a URL without a password can expose internal topology, database names, or TLS settings. When a URL carries credentials as query parameters, logging it verbatim is a direct leak. Log only an **approved logical data source name** or policy-approved host.

Ensure observability pipelines do not capture full JDBC bind values in production when handling PII, payment cards, tokens, or secrets. For query debugging, prefer query fingerprints, durations, row counts, and standardized error codes.

## 11. Development, Test, and Production Must Be Isolated

Code can be shared across environments while **identities and data remain separate**:

| Environment | Config source | Privilege / characteristics |
| --- | --- | --- |
| Local development | Uncommitted local secret file, dev vault tool, or disposable DB container with fake credentials | Local/test DB only; never reuse production passwords |
| CI/test | Short-lived secrets or disposable DB provisioned per job | Short-lived; never print env vars; never touch production DB |
| Staging | Separate secret paths and DB; synthetic/sanitized data respecting privacy | Config may mirror prod yet never shares accounts |
| Production | Governed secret manager/identity; workload-scoped DB privileges | Audited, rotated, network-isolated, backed up, alerted |

An uncommitted `.env` or local config file can still leak if synced to cloud drives or shared insecurely; enforce file permissions and lifecycles. `.gitignore` helps **yet does not protect files already committed**. Never hand production credentials to developers for "quick debugging" of a JDBC bug; use test data and test roles.

Starting up with empty or default passwords like `password=postgres` when production config is missing is dangerous **fail-open** behavior. Enforce startup validation so failures trigger clearly at bootstrap without revealing missing secret values.

## 12. Testing and Monitoring Secret Management

You do not need elaborate penetration tests to catch basic flaws. Test each layer:

| Test | Expectation |
| --- | --- |
| Missing secret on startup | App refuses to connect via fallback; prints no secret values |
| Secret file unreadable or bad permissions | Startup fails safely on config error, never outputs file contents |
| Wrong password / revoked role | New connections fail cleanly; health/readiness reflects state |
| Bad DB cert / hostname mismatch | Handshake rejected when TLS verification is enabled |
| Rotate secret under live traffic | Pool transitions cleanly to new credentials without exceeding outage budget |
| Secret manager temporary outage | Retry/backoff/cache policy works without holding DB connections |
| Logs/traces/exceptions on connect error | Zero passwords/tokens/private keys, sensitive JDBC URLs, or secret files |
| Scan repo/images/CI output | Zero real auth secrets committed or baked into artifacts |
| Runtime app privileges | App role lacks unnecessary DDL/admin; read-only roles cannot write |

Useful metrics/alerts: DB auth failure rate, secret fetch failures, active secret age/version, refresh latency, TLS handshake errors, connection creation failures, active/pending pool counts, and instances lagging behind rotation. Never put **secret values** into metric labels or trace attributes.

When testing rotation, use a dedicated environment with isolated DBs and secret paths, simulating overlapping old/new app instances. Specifically test one pod holding old connections while another opens new ones: temporary success on old connections does not prove the new credential works.

## 13. Practice Exercises

### Exercise 1: Identify What Is a Secret

A service has `DB_HOST`, `DB_PORT`, `DB_USERNAME`, `DB_PASSWORD`, and `DB_CA_CERTIFICATE`. Which is definitely a secret? Which is non-secret yet integrity-critical?

**Hint:** The password is a secret. Host/port/username are configuration that may still be sensitive depending on organization and require change control. Public CA certificates are usually non-secret, yet their integrity is vital. If a client private key exists, that private key is a secret.

### Exercise 2: Are Environment Variables Enough?

A developer moves a password from a Java string literal to `DB_PASSWORD`, then enables logging of all environment variables for debugging. Can the secret still leak?

**Hint:** Yes. Secrets end up in logs even though removed from Git. Restrict env read access, never dump full config, apply masking, and consider mounted secret files or secret managers.

### Exercise 3: Single Role During Rotation

PostgreSQL has only role `orders_app` with password A. Ops changes the role immediately to password B before updating secrets on 20 Java instances. What happens?

**Hint:** Instances still holding A fail to open new connections even while some existing connections survive. Coordinate cutover, or use a two-role/grace-period model if supported; verify pools and new connections before revoking the old path.

### Exercise 4: "Fixing" TLS Errors the Wrong Way

An app reports a hostname certificate mismatch, so a developer switches the URL from `sslmode=verify-full` to `sslmode=disable` to clear the error. Is this safe?

**Hint:** No. The error indicates mismatched host, CA, or certificate config. Fix the certificate, truststore, or valid endpoint; disabling verification weakens protection of credentials and transmitted data.

### Exercise 5: Runtime Account Privileges

An API only reads orders and updates status yet connects using a credential able to create roles, alter schemas, and drop any table. If the password leaks, how does the impact change?

**Hint:** Attackers can act far beyond normal use cases. Restrict the DB role to needed tables and actions, separate migration/backup/reporting roles, revoke unneeded rights, and audit inherited grants.

### Exercise 6: Verifying Secret Rotation

The secret manager records version B, yet 10% of instances log authentication failures when pools open new connections while existing queries succeed. Can rotation be declared complete?

**Hint:** Not yet. Verify **every** instance reads the new version and opens new connections cleanly, investigate config/permissions on the failing subset, monitor pool timeouts, and revoke A only via approved workflow.

### Pre-Production Persistence Checklist

- Are JDBC URLs, usernames, passwords, and private keys **supplied from config/secret sources outside source code and images**?
- Have secrets been kept out of Git, commit history, docs, tickets, CI logs, env dumps, and diagnostic endpoints?
- Do workloads have authenticated identities, least-privilege secret manager access, auditing, and secure storage?
- Is TLS server/hostname verification enforced, with zero passwords in URLs, logs, or metrics?
- Do DB roles enforce least SQL privilege, with migration/backup/reader accounts separated by duty?
- Does a missing/invalid secret **fail closed**, with no default passwords or cross-environment fallbacks?
- Are rotation, pool refresh/recreation, new-connection verification, and old-credential revocation workflows in place?
- Have tests covered secret manager outages, bad certs, file permissions, log leaks, and restarts after rotation?
- Is there an incident plan for credential leaks covering revocation/auditing and reviewing artifacts and backups?

**Conclusion:** Keeping passwords out of source code is **the starting point**, not the finish line. Secure Java persistence requires governed config sources, workload identities, properly permissioned secret managers/mounted files, TLS-verified JDBC channels, least-privilege DB roles, and testable rotation/revocation processes. Secret protection spans the entire lifecycle—build, deploy, runtime, logs, backups, and incident response—while keeping transaction boundaries and connection pools stable.
