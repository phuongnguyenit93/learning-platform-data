# Managing Credentials, Resource Cleanup, and Errors During Hibernate Startup

## 1. Why Must the Startup Phase Be Designed Explicitly?

Bootstrapping Hibernate ORM is not just calling `buildSessionFactory()`. The application must load database connection configuration, authenticate with valid credentials, set up JDBC `Connection` acquisition, read entity mappings, construct Hibernate services, verify schema compatibility, and only then allow requests to access data. A failure at any stage can leave the application half-started: the pool open without a `SessionFactory`, partially initialized resources lingering, or an HTTP server accepting traffic before Hibernate is usable.

In **Hibernate bootstrap and configuration**, three problems must be solved together:

1. **Credentials and sensitive config:** obtain from managed sources, enforce least privilege, and keep passwords out of source code and logs.
2. **Resource ownership and cleanup:** define who creates and who closes `SessionFactory`, the connection pool, `Session` instances, and partially created resources when startup fails.
3. **Startup error detection, classification, and handling:** distinguish configuration errors fixable via deployment from transient database outages; report errors clearly without leaking secrets.

A desired lifecycle flow:

```text
Load configuration + secrets
        │
        ▼
Validate required parameters
        │
        ▼
Create DataSource / JDBC connection pool
        │
        ▼
Verify connectivity and required permissions
        │
        ▼
Create ServiceRegistry → Metadata → SessionFactory
        │
        ▼
Validate schema / mappings; confirm readiness
        │
        ▼
Allow business logic to access data
        │
        ├── Per unit of work: Session + Transaction → close/commit/rollback
        │
        ▼
Shutdown: stop accepting new work → wait for in-flight work
        │
        ▼
Close SessionFactory → close application-owned pool

FAILURE AT ANY STAGE:
        └── Release resources already created
            → report error sanitized of sensitive details
            → application is not ready to serve
```

**Overarching principle:** whatever resource is allocated at one step must have a matching cleanup path if a subsequent step fails. In particular, building `SessionFactory` is relatively expensive; it should normally run once per persistence configuration at application startup.

## 2. Distinguishing Credentials, Connection Config, and Access Privileges

Connection configuration comprises several distinct categories of data:

| Component | Example | Sensitivity and Management |
|---|---|---|
| JDBC URL | `jdbc:postgresql://db.internal:5432/library` | Usually environment config; can expose internal topology, avoid arbitrary logging |
| Username | `library_app` | Service account identity; managed with runtime config |
| DB password or token | Value retrieved from secret manager | **Secret**; never hard-code, never include in logs, formatted exceptions, crash dumps, or docs |
| TLS/SSL settings | `sslmode=verify-full`, trust store path | Secures transport and verifies server identity; certificates/private keys may also require protection |
| Pool settings | Maximum pool size, timeouts | Operational parameters; safe in standard configuration |
| Schema/migration settings | `hibernate.hbm2ddl.auto=validate` | Governs mapping-vs-schema verification; can impact data if misconfigured |

Credentials answer "which **identity** does the application log in as?", whereas database permissions answer "what is that identity **allowed to do**?". A valid login lacking `SELECT`, `INSERT`, or schema privileges will still cause startup or business operations to fail.

### Credential Sources

Common options, ranging from simple setups to large operational systems:

- **Local development:** environment variables or local config files excluded from version control; mock/dedicated secrets for an isolated local database.
- **Container/orchestrator:** inject credentials via platform secret mounts or secret environment variables. Restrict secret read permissions and avoid printing values in diagnostic commands.
- **Secret manager:** application or platform retrieves credentials from a secret service using workload identity/roles, supporting automated rotation.
- **Workload/identity-based authentication:** some databases and platforms issue short-lived tokens instead of static passwords. Ensure the pool can acquire fresh credentials before tokens expire.

Environment variables are convenient yet **do not automatically qualify as a secret manager**: values can still be inspected via host tooling, process dumps, or OS permissions. In production, injection and access controls must match platform security standards.

Never put passwords in:

```properties
# DO NOT do this in files committed to Git:
hibernate.connection.url=jdbc:postgresql://db.internal:5432/library
hibernate.connection.username=library_app
hibernate.connection.password=real-production-password
```

And avoid embedding secrets directly inside the URL:

```text
# Do not store or log URLs containing credentials:
jdbc:postgresql://db.internal:5432/library?user=library_app&password=secret
```

Instead, pass URL, username, and password separately into runtime configuration objects, hand them to the pool/JDBC driver, and govern logging at those layers.

### Validating Inputs Before Allocating Resources

For required settings, **fail fast** with a message naming only the *missing variable*:

```java
static String requiredEnv(String key) {
    String value = System.getenv(key);
    if (value == null || value.isBlank()) {
        throw new IllegalStateException(
                "Missing required configuration: " + key);
    }
    return value;
}
```

This method never outputs secret values. Never run `System.out.println(System.getenv())` or log full Hibernate `Properties`/`Map` objects because they may contain passwords. Audit log collectors, diagnostics, actuator/config endpoints, and error payloads returned to HTTP clients.

### Least-Privilege Database Permissions

For an application needing only business data reads and writes:

- Use a dedicated **service account** per application or workload.
- Grant permissions only on required schemas/tables/sequences. Avoid superuser or database-owner accounts for normal traffic.
- Separate the **DDL migration** identity from the **DML runtime** identity when using a migration pipeline.
- Separate credentials across dev, test, staging, and production; never reuse passwords across environments.
- Maintain a revocation and rotation procedure if a secret is suspected compromised or an account is disabled.

In PostgreSQL, account configuration must consider `CONNECT` on the database, `USAGE` on schemas, table permissions, and sequence permissions if mappings use sequences. `GRANT` policies should match your actual schema model.

## 3. TLS, Timeouts, and Pool Sizing Are Also Safe Configuration

Successful authentication does not guarantee a secure transport channel. The application must verify it is talking to the **authentic database server**, especially over a network.

With PostgreSQL JDBC, an example URL enforcing full TLS verification is:

```text
jdbc:postgresql://db.internal.example:5432/library?sslmode=verify-full
```

`verify-full` requires valid certificates/trust anchors and matching hostnames. This syntax is PostgreSQL-specific; other drivers/databases use different parameters. Never disable hostname verification or switch to unverified TLS modes just to "work around" TLS configuration issues in production.

Timeouts must have clear, distinct meanings:

| Timeout | Protects Against What? | Where Configured? |
|---|---|---|
| Connection acquisition timeout | Waiting indefinitely when pool is exhausted or cannot supply a connection | Pool, e.g., HikariCP `connectionTimeout` |
| Connection/login timeout | Hanging during TCP handshake or DB login | JDBC driver, network, and/or DataSource |
| Socket/read timeout | Unresponsive DB statement or socket read | JDBC driver parameters, coordinated with query timeout |
| Validation timeout | Checking whether a pooled connection is alive | Pool/JDBC validation |
| Transaction/query timeout | Runaway business operation or SQL | Transaction manager/Session/query; DB may enforce statement timeout |
| Shutdown/grace period | Waiting for active requests to finish and return connections | HTTP server, orchestrator, pool lifecycle |

Do not set every timeout to the same arbitrary number. For instance, pool acquisition timeout caps **waiting to borrow a connection**, not how long an already-started query runs. Choose values based on SLOs, latencies, and application retry policies.

Pool size is also a bounded resource: if 20 instances each allow 30 connections, theoretical peak demand hits 600 connections—excluding migrations, admin sessions, and other services. Oversized pools push databases toward connection limits and trigger cascading startup failures during multi-instance rollouts.

## 4. Resource Ownership During Bootstrap

Hibernate components involved:

| Resource | Typical Creator | Who Closes? | What to Remember on Failure |
|---|---|---|---|
| `StandardServiceRegistry` | Hibernate bootstrap code | Once factory succeeds: lifecycle tied to Hibernate/`SessionFactory`; if earlier steps fail: bootstrap code destroys registry | Do not leak partially constructed registries |
| `SessionFactory` | Application root or framework | Factory owner: application lifecycle or container | Close at shutdown or if a subsequent init step fails |
| `DataSource`/Hikari pool | Application or DI framework | **Whoever owns the pool closes the pool** | Hibernate does not automatically own an externally injected pool |
| `Session` | Per-operation code or framework transaction manager | Opener or framework | Use `try-with-resources` for manually managed sessions |
| `Transaction` | Business code/transaction manager | Creator must explicitly commit or roll back | `Session.close()` does not substitute for rollback |
| Pooled JDBC `Connection` | Pool supplying session or JDBC code | Returned via `close()` / framework | Closing a logical connection usually **returns it to the pool**, not closing the socket |

**Single-owner rule:** if Spring Boot created and manages `DataSource`/`EntityManagerFactory`, business code must never call `dataSource.close()` or `sessionFactory.close()` during request handling. Conversely, a Java SE application creating its own pool and factory must close both on exit. Never close shared resources immediately after creation, or every subsequent request fails.

Contrast between startup lifecycle and request lifecycle:

```text
Entire process:
┌────────────────────────── SessionFactory ─────────────────────────┐
│                                                                   │
│ ┌──────────────────── DataSource / pool ────────────────────────┐  │
│ │                                                               │  │
│ │  Request A: Session A + Transaction A → close                 │  │
│ │  Request B: Session B + Transaction B → close                 │  │
│ │  Batch C:   Session C + Transaction C → close                 │  │
│ │                                                               │  │
│ └───────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────┘
          Shutdown: stop workload → factory.close → pool.close
```

`SessionFactory` is safe to share across threads; `Session` is not thread-safe. Never build a `SessionFactory` per request, never store a `Session` in a singleton, and never let a `Session` escape its owning lifecycle.

## 5. Plain Java Example: Bootstrap with Failure Cleanup

The following example uses **Hibernate ORM with `jakarta.persistence`**, PostgreSQL JDBC, and HikariCP in a *resource-local* self-managed setup. Assume compatible dependencies are present and table `books(id BIGINT PRIMARY KEY)` already exists. In real projects, schemas are managed by migrations rather than having Hibernate create them at startup.

Configuration injected into the process:

```text
DB_JDBC_URL=jdbc:postgresql://localhost:5432/library
DB_USERNAME=library_app
DB_PASSWORD=(supplied by the environment's secret mechanism)
```

For production PostgreSQL, add appropriate TLS and timeout settings to JDBC driver/DataSource config. The variable names above are strictly this example's contract and can be adapted to your project's config binding.

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.sql.Connection;
import java.sql.SQLException;
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public final class HibernateRuntime implements AutoCloseable {
    private final SessionFactory sessionFactory;
    private final HikariDataSource pool;

    private HibernateRuntime(SessionFactory sessionFactory,
                             HikariDataSource pool) {
        this.sessionFactory = sessionFactory;
        this.pool = pool;
    }

    public SessionFactory sessionFactory() {
        return sessionFactory;
    }

    public static HibernateRuntime start() {
        // Read/validate credentials before allocating resources.
        String url = requiredEnv("DB_JDBC_URL");
        String username = requiredEnv("DB_USERNAME");
        String password = requiredEnv("DB_PASSWORD");

        HikariDataSource pool = null;
        StandardServiceRegistry registry = null;
        SessionFactory factory = null;

        try {
            HikariConfig poolConfig = new HikariConfig();
            poolConfig.setPoolName("library-db");
            poolConfig.setJdbcUrl(url);
            poolConfig.setUsername(username);
            poolConfig.setPassword(password);
            poolConfig.setMaximumPoolSize(8);
            poolConfig.setConnectionTimeout(5_000);
            poolConfig.setValidationTimeout(2_000);
            poolConfig.setInitializationFailTimeout(10_000);

            pool = new HikariDataSource(poolConfig);

            // Explicitly verify at startup that a valid connection can be borrowed.
            try (Connection connection = pool.getConnection()) {
                if (!connection.isValid(3)) {
                    throw new IllegalStateException(
                            "Unable to verify database connection");
                }
            } catch (SQLException ex) {
                throw new IllegalStateException(
                        "Unable to verify database connection", ex);
            }

            registry = new StandardServiceRegistryBuilder()
                    .applySetting("hibernate.connection.datasource", pool)
                    .applySetting("hibernate.hbm2ddl.auto", "validate")
                    .applySetting("hibernate.show_sql", false)
                    .build();

            factory = new MetadataSources(registry)
                    .addAnnotatedClass(Book.class)
                    .buildMetadata()
                    .buildSessionFactory();

            // Transfer resource ownership to HibernateRuntime.
            // On success, registry lifecycle belongs to factory.
            return new HibernateRuntime(factory, pool);
        } catch (RuntimeException | Error startupFailure) {
            // Clean up only already-created resources; preserve original failure.
            try {
                if (factory != null) {
                    factory.close();
                } else if (registry != null) {
                    StandardServiceRegistryBuilder.destroy(registry);
                }
            } catch (RuntimeException | Error cleanupFailure) {
                startupFailure.addSuppressed(cleanupFailure);
            }

            if (pool != null) {
                try {
                    pool.close();
                } catch (RuntimeException | Error cleanupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
            }
            throw startupFailure;
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required configuration: " + key);
        }
        return value;
    }

    @Override
    public void close() {
        RuntimeException firstFailure = null;

        try {
            sessionFactory.close();
        } catch (RuntimeException ex) {
            firstFailure = ex;
        }

        try {
            pool.close();
        } catch (RuntimeException ex) {
            if (firstFailure == null) {
                firstFailure = ex;
            } else {
                firstFailure.addSuppressed(ex);
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }

    @Entity
    @Table(name = "books")
    public static class Book {
        @Id
        private Long id;

        protected Book() {
        }
    }
}
```

Here `HibernateRuntime` is the **owner** of both `SessionFactory` and the Hikari pool it created. If `pool` opened successfully yet metadata mapping fails, the `catch` block destroys the registry and closes the pool. If the factory already built and a later step fails, cleanup closes the factory before closing the pool. Using `addSuppressed()` preserves the **initial startup failure** as the primary exception even if cleanup itself throws.

Usage at the application root:

```java
public static void main(String[] args) {
    try (HibernateRuntime runtime = HibernateRuntime.start()) {
        // Start application components requiring SessionFactory.
        // On shutdown, ensure all requests/workers have finished
        // before exiting the try block to close resources.
        runApplication(runtime.sessionFactory());
    }
}
```

`runApplication(...)` is an illustrative method for the application's service lifecycle. With an asynchronous HTTP server, use shutdown signals / graceful stop so `runApplication(...)` does not return immediately upon starting the server; returning immediately would cause `try-with-resources` to close Hibernate prematurely.

### Why Not Let Hibernate Create Connections via DriverManager in Production?

Hibernate includes a built-in JDBC connection mechanism for simple bootstrapping; it works well for lessons and local development. For multi-request workloads, prefer a properly configured, monitored, and owned `DataSource`/connection pool, typically provided by a framework or infrastructure layer. A pool handles connection reuse, connection caps, validation, and metrics. Hibernate does not replace these operational responsibilities.

### Creation Order and Closing Order

A general rule: **create in dependency order, close in reverse order**. Because the factory depends on the pool, close the factory before closing the pool. Database migrations and the HTTP server also have explicit ordering: migrations complete before Hibernate validates, and the HTTP server accepts traffic only after core dependencies are ready. During shutdown, stop accepting new work first, then close the resources those tasks used.

## 6. Failure Paths Are a Mandatory Part of Bootstrap

Writing "happy path" startup code without cleanup lets secondary errors obscure root causes. For example:

```java
// Incomplete error handling, solely illustrating the problem:
HikariDataSource pool = new HikariDataSource(config);
SessionFactory factory = createFactory(pool); // May throw
startServer(factory);                         // May throw
```

If `createFactory(pool)` throws, the created pool may leave threads/connections dangling. If `startServer(factory)` throws, both factory and pool must be closed. Wrap ownership of the **entire** startup chain inside a lifecycle class or proper try/finally blocks.

### Possible Failure Points

| Failure Point | What Was Created? | Action |
|---|---|---|
| Missing environment variable/secret | No pool yet | Report missing key name; abort initialization |
| Invalid Hikari config | Pool not created | Surface config error; do not start Hibernate |
| DB authentication failure | Pool may be partially initialized | Close pool if created; verify identity/secret |
| Network timeout or unresolvable DNS | Background pool/services may exist | Clean up pool; classify as infrastructure failure |
| Incompatible JDBC driver or dialect | Registry or pool may exist | Destroy registry/factory and pool; fix dependencies/config |
| Duplicate, mistyped, or ID-less entity mapping | Partial registry/metadata | Destroy registry; prevent application readiness |
| Schema validation failure | Pool/registry exist, factory incomplete | Clean up resources; fix migrations/schema |
| HTTP server/startup hook fails after Hibernate ready | Factory and pool exist | Stop started components, close factory, close pool |

Handling rule: preserve the original exception so operations can trace the root cause, yet **never echo raw stack traces containing secrets** into HTTP responses or user UIs. Internal logs must enforce access controls and sensitive-value redaction.

### Never Treat "Factory Built" as Proof the DB Is Always Ready

Some initialization modes defer borrowing connections or skip schema validation. An application might build a factory while the database is unavailable, only failing on the first request. When a system requires *fail-fast* startup if the DB is unreachable, implement **explicit connectivity/health checks** and schema validation as shown in the example rather than inferring readiness solely from `SessionFactory` creation. Even when startup checks pass, connectivity can drop later; runtime health checks and business retries are separate concerns.

## 7. Identifying and Classifying Startup Errors

Actual exceptions vary across Hibernate, JDBC drivers, databases, and frameworks; classify by **root cause** rather than matching exception class names alone.

| Error Category | Symptoms | What to Inspect |
|---|---|---|
| Config/secret missing | `IllegalStateException` reading config; null/empty password | Required variables, secret injection, key names, secret read permissions |
| Authentication/authorization | Login/permission SQLState, authentication failed messages | Username, password, secret version, CONNECT/USAGE/DML privileges |
| Network/DB availability | Connection refused, DNS error, timeout, pool init failure | Host/port, network policies, service endpoint, DB running status |
| TLS/certificate | Handshake failure, hostname mismatch, certificate path error | CA, trust store, hostname, expiry, TLS mode |
| Hibernate mapping | `MappingException`/`AnnotationException` or metadata errors | `@Entity`, `@Id`, associations, types, dialect, package scan |
| Schema mismatch | Schema validation failure, missing table/column/sequence | Run right migrations, schema/`search_path`, metadata privileges |
| Driver/dependency | Driver not found, `NoClassDefFoundError`, incompatibility | JDBC driver, Hibernate/Jakarta versions, classpath |
| Resource exhaustion | DB "too many connections", pool timeout, out of file descriptors | Total pool sizes, instance count, leaks, capacity |
| Database state | DB restarting, read-only, maintenance, failover | DB readiness, writeability, failover mechanisms |

JDBC `SQLException` exposes `getSQLState()` and `getErrorCode()` for standardized diagnostics. In PostgreSQL, commonly referenced SQLState classes include `08xxx` (connection exception), `28xxx` (invalid authorization specification), `42xxx` (syntax/access rule violation), and specific codes for missing databases. Look up codes for your **actual driver and database**; never build retry logic around English error text that may change.

Example extracting SQLState from a cause chain:

```java
import java.sql.SQLException;

static String findSqlState(Throwable problem) {
    Throwable current = problem;
    while (current != null) {
        if (current instanceof SQLException sql) {
            return sql.getSQLState();
        }
        current = current.getCause();
    }
    return null;
}
```

In production, exception chains may also hold linked exceptions (`getNextException()`), so dedicated diagnostics should traverse them if present. When logging, emit safe metadata such as failure category, SQLState, elapsed time, DB alias (without secrets), and correlation ID. Avoid printing full URLs/secret payloads. Never forward passwords automatically into telemetry or error trackers.

### Safer Log Message Examples

```text
ERROR startup.database category=AUTHENTICATION
      db_alias=primary sql_state=28P01
      message="Database authentication failed; check workload credentials"
```

```text
ERROR startup.hibernate category=SCHEMA_VALIDATION
      persistence_unit=library
      message="Schema differs from Hibernate mapping; check migrations"
```

The examples above are **illustrative log formats**. PostgreSQL code `28P01` indicates password authentication failure; not every database uses this code. Emit logs to access-controlled operational channels and never reflect sensitive details directly to clients.

## 8. Responding to Errors: Fail Fast, Bounded Retries, and Readiness

Not every failure calls for the same policy.

**Errors that almost certainly require fixing configuration**—such as missing secrets, wrong passwords, invalid mappings, missing drivers, mismatched schema versions, or missing required privileges—should not be retried repeatedly inside the same process. Retrying cannot fix misconfiguration; it merely floods logs, hammers connections, and can lock out accounts.

**Transient errors** such as a database still starting during deployment, a brief DNS glitch, or failover windows can be handled with:

- **Bounded** retries with exponential backoff and jitter at startup, or letting the orchestrator restart the workload.
- Explicit per-attempt timeouts; avoid hanging startup indefinitely.
- Total retry budget aligned with startup timeouts and rollout windows.
- Retrying only recognized transient cases; structured logging recording attempt counts and durations.

Never infinitely retry every `HibernateException`, as most mapping/schema errors never resolve on their own. Nor should hundreds of instances retry simultaneously on a fixed 100 ms interval: that creates a thundering herd against a recovering database.

### Readiness and Liveness

- **Readiness** indicates whether an instance is eligible to receive traffic. If the database is a mandatory dependency, mark ready only after Hibernate bootstrap and required checks pass.
- **Liveness** indicates whether the process is healthy or needs restarting. Do not let a brief database outage immediately fail every liveness probe and trigger cascading restart loops.
- **Startup probe** (where supported by the platform) gives the application sufficient time to bootstrap/migrate before liveness probes begin.

Post-startup, readiness may drop if a critical dependency fails; however, health checks must enforce timeouts and reasonable intervals while avoiding expensive queries. Dropping DB connectivity mid-run cannot be prevented by startup checks alone.

### Schema Migrations and Startup Ordering

A common sequence:

```text
Load configuration/credentials
        ↓
Verify DB connectivity
        ↓
Run migrations (Flyway/Liquibase or separate deploy step)
        ↓
Initialize Hibernate with hbm2ddl.auto=validate
        ↓
Check health → ready for traffic
```

Never casually set `hibernate.hbm2ddl.auto=create` or `create-drop` in production, as that can drop and recreate tables and wipe data. When multiple instances start concurrently, coordinate migrations to avoid uncontrolled parallel execution. If migrations run in a separate job, application instances simply wait for the expected schema version and validate.

## 9. Rotating Credentials While the Application Is Running

Secrets do not live forever. Updating a password in a secret manager **does not guarantee** an already-running `HikariDataSource` picks up the new password automatically. The pool may retain credentials passed at creation; existing open connections may keep running or be closed by the database depending on server policy.

A safe rotation workflow considers:

1. Issue new credentials and distribute them to workloads via supported mechanisms; if possible, allow an overlap window where both old and new credentials are valid.
2. Ensure the pool **opens new connections using new credentials**: via credential-rotation APIs supported by the pool/driver or by spinning up a replacement pool and factory per architecture.
3. Mark the new workload ready, shift traffic, and let in-flight transactions complete.
4. Close the old factory/pool according to ownership, revoke old credentials, and verify no connections remain using the revoked secret.

With short-lived tokens or IAM database auth, credential acquisition must match token lifetimes and new-connection creation; fetching a token once at startup and caching it forever in pool config breaks rotation.

Never log new passwords to "verify configuration"; cross-check secret version IDs, environment identifiers, or low-privilege connection checks. Never keep a hard-coded "fallback password" in code in case the secret store hiccups.

## 10. Differences Under Spring Boot or Managed Containers

With Spring Boot/JPA, applications normally declare connection settings and let the container create `DataSource`, `EntityManagerFactory`, and the transaction manager. Typical properties:

```properties
# Example environment variables bound by Spring to properties:
spring.datasource.url=jdbc:postgresql://db.internal:5432/library
spring.datasource.username=library_app
spring.datasource.password=(injected from secret, never commit real value)

spring.jpa.hibernate.ddl-auto=validate
spring.datasource.hikari.maximum-pool-size=8
spring.datasource.hikari.connection-timeout=5000
```

In Spring, supply the password via the deployment platform's environment/config binding rather than storing it in a committed `application.properties` file. For instance, deployment can inject:

```text
SPRING_DATASOURCE_URL
SPRING_DATASOURCE_USERNAME
SPRING_DATASOURCE_PASSWORD
```

These names illustrate Spring Boot's environment-binding convention. Advanced setups may use secret manager integrations or Kubernetes Secret mounts instead.

Example service using a Spring-managed persistence context:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookLookupService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public boolean exists(Long id) {
        return entityManager.find(HibernateRuntime.Book.class, id) != null;
    }
}
```

Here `@Transactional`, `EntityManager`/Hibernate `Session`, and connection participation are coordinated by Spring's transaction manager. Service code **must not call** `entityManager.close()`, `sessionFactory.close()`, or manually close the pool. Resources owned by Spring's `ApplicationContext` are closed on context shutdown; if application startup fails, Spring also cleans up initialized beans per its lifecycle. For custom resources created outside the context, register proper destroy callbacks/`AutoCloseable` or `@PreDestroy` instead of relying on garbage collection.

Some Spring Boot startup failures surface externally as `BeanCreationException` or `entityManagerFactory` initialization errors; trace down to the root cause (DataSource/JDBC, mapping, migration, permissions) instead of treating the outer wrapper message. Do not blindly add retries or disable schema validation before understanding the cause.

If using native Hibernate directly inside Spring, avoid creating an extra `SessionFactory` inside a controller/service when a context-managed factory already exists. Two factories waste resources and introduce divergent persistence contexts/caches/configs that complicate transaction consistency.

## 11. Graceful Shutdown to Prevent Lost Work and Connection Leaks

When a process receives a termination signal, shutdown ordering matters as much as startup:

```text
Receive SIGTERM / stop event
        │
        ▼
Mark not ready, stop accepting new requests / messages
        │
        ▼
Wait for in-flight requests and transactions to finish
        │
        ├── success → commit
        └── failure/timeout → rollback
        ▼
Stop consumers, schedulers, manually managed sessions
        │
        ▼
SessionFactory.close()
        │
        ▼
DataSource / pool.close() if application-owned
        │
        ▼
Process exits
```

Signs a resource is not closing cleanly:

- After soft restarts or context refreshes, open database connection counts climb steadily.
- Pool threads stay alive even after the module stops.
- An idle instance with zero traffic holds many idle connections.
- "Too many connections" errors appear sooner after every deployment.
- Process shutdown hangs because background workers still hold sessions or pool connections.

Track Hikari metrics (active, idle, pending, total connections), connection acquisition time, timeouts, queued transactions, and DB connection counts. Avoid metric labels containing credentials or full JDBC URLs, which expose configuration and inflate metric cardinality.

**Note:** closing Hibernate's `SessionFactory` does not automatically synchronize arbitrary transactions still running on other threads. Stop dispatching new work and wait for or cancel active work within a deadline first. Framework-owned sessions are closed by the framework; self-managed sessions must use `try-with-resources` or `finally` within the business unit of work.

## 12. Transaction Failure Differs from Startup Failure

A business error occurring after the application is ready **must not** cause code to shut down the application-wide `SessionFactory`:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

public static void renameBook(SessionFactory factory,
                              Long bookId,
                              String title) {
    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            BookEntity book = session.get(BookEntity.class, bookId);
            if (book == null) {
                throw new IllegalArgumentException("Book not found");
            }
            book.setTitle(title);
            tx.commit();
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        }
    }
}
```

`BookEntity` in this business snippet represents an entity with full mapping and `setTitle()`, distinct from the minimal `Book` class used to explain bootstrap. After a Hibernate/JDBC error inside a transaction, roll back and discard that session; a `Session` may no longer be in a consistent state to continue. The shared factory and pool remain alive to serve other requests unless the system intentionally triggers a graceful shutdown due to a global infrastructure failure.

When Hibernate is managed by Spring, rollback and session cleanup follow `@Transactional` and the transaction manager; never copy resource-local management patterns verbatim into Spring methods.

## 13. Real-World Scenarios for Choosing the Right Response

### Scenario A: Secret Not Injected

Startup reports `Missing required configuration: DB_PASSWORD`. Do not try an empty password, sample password, or credentials from another environment. Fix the deployment/secret mapping, verify secret read permissions, and restart. Because the error occurs before creating the pool, no factory/pool cleanup is needed.

### Scenario B: DB Recently Restarted, Connection Refused

Startup may fail inside the Hikari pool or the explicit `getConnection()` check. Close any created pool, log the connection failure category, and then apply bounded retries or let the orchestrator restart per policy. Once the database recovers, the next startup verifies connectivity and initializes Hibernate.

### Scenario C: Password Valid, Yet Hibernate Cannot Find the Table

Connection succeeds, yet `validate` reports table `books` is missing. Causes may include unrun migrations, connecting to the wrong database/schema, wrong `search_path`, or missing metadata privileges. Diagnose via schema version and privileges; **never** switch to `hbm2ddl.auto=create` as a "quick fix" in an environment containing data.

### Scenario D: Invalid Entity Mapping

The DB is healthy, yet `MetadataSources.buildMetadata()` or `buildSessionFactory()` fails due to invalid annotations/mappings. Do not retry over the network. Fix the mapping or library versions and redeploy. Any registry and pool created earlier must be released.

### Scenario E: Application Server Fails After Factory Succeeds

Code must close already-initialized components, `SessionFactory`, and the pool in proper reverse order. Wrapping only `buildSessionFactory()` in try/catch is insufficient when startup executes additional subsequent steps.

### Scenario F: Secret Rotated Mid-Run

Existing physical connections may stay alive, while creating new connections fails because the pool holds stale credentials. Support credential updates via pool mechanisms or replace the pool/factory per lifecycle; check readiness and close old resources once active transactions drain. Do not silently expect updating an environment variable inside a container to mutate already-initialized Java objects.

## 14. Deployment Checklist Template for a Hibernate Application

| Stage | What to Verify |
|---|---|
| Before deploy | Secret source, DB account permissions, TLS, JDBC driver, network policy, and connection quotas |
| Before creating pool | All required configs present; no secret logging; justified timeout and pool-size values |
| Pool creation | Fail-fast policy, connection verification, cleanup path on exception |
| Hibernate creation | Entity mappings, dialect/driver, registry lifecycle, schema validation, migration ordering |
| Startup completion | Health/readiness reflects required dependencies; block traffic during partial initialization |
| Runtime | Clear session/transaction scopes, pool metrics, timeouts, rollback/close on errors |
| Secret rotation | Pool picks up new credentials, old connections drain, monitor auth failures |
| Shutdown | Stop new work, wait for active transactions, close factory, close pool per ownership |

When these stages are designed consistently, the system restarts cleanly under control, catches misconfigurations early, prevents connection leaks, and keeps authentication secrets out of source code, logs, and error responses.
